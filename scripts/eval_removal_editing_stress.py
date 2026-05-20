#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import resource
import statistics
import sys
import time

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, pil_to_float_rgb, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.method import search_control_variants
from src.lesionshield_trace.metrics import paired_metrics
from src.lesionshield_trace.trustmark_adapter import TrustMarkConfig, TrustMarkWrapper, import_trustmark_from_repo


VARIANT_ORDER = ("vanilla", "uniform_weakening", "plain_mask_scaling", "ours")


def parse_float_list(value: str) -> tuple[float, ...]:
    return tuple(float(item) for item in value.split(",") if item.strip())


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def bit_accuracy(decoded: str, payload: str, present: bool) -> float:
    _ = present
    expected = str(payload)
    got = str(decoded or "")
    if not got:
        return 0.0
    if len(got) < len(expected):
        got = got + ("?" * (len(expected) - len(got)))
    got = got[: len(expected)]
    if not expected:
        return 0.0
    return sum(1 for a, b in zip(got, expected) if a == b) / len(expected)


def bit_errors(decoded: str, payload: str, present: bool) -> int:
    _ = present
    expected = str(payload)
    got = str(decoded or "")
    if not got:
        return len(expected)
    if len(got) < len(expected):
        got = got + ("?" * (len(expected) - len(got)))
    got = got[: len(expected)]
    return sum(1 for a, b in zip(got, expected) if a != b)


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                fieldnames.append(key)
                seen.add(key)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def resize_image_and_mask(image, mask, max_side: int):
    if max_side <= 0:
        return image, mask
    width, height = image.size
    longest = max(width, height)
    if longest <= max_side:
        return image, mask
    scale = max_side / float(longest)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    resized_image = image.resize(new_size, Image.Resampling.LANCZOS)
    mask_img = np.asarray(mask, dtype=np.float32)
    mask_img = (mask_img * 255.0).clip(0, 255).astype("uint8")
    resized_mask = Image.fromarray(mask_img, mode="L").resize(new_size, Image.Resampling.NEAREST)
    return resized_image, (np.asarray(resized_mask, dtype=np.float32) > 127).astype(np.float32)


def peak_cpu_rss_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return usage / (1024.0 * 1024.0)
    return usage / 1024.0


def cuda_memory_mb() -> dict[str, float]:
    try:
        import torch
    except Exception:
        return {"gpu_peak_allocated_mb": 0.0, "gpu_peak_reserved_mb": 0.0}
    if not torch.cuda.is_available():
        return {"gpu_peak_allocated_mb": 0.0, "gpu_peak_reserved_mb": 0.0}
    return {
        "gpu_peak_allocated_mb": float(torch.cuda.max_memory_allocated() / (1024.0**2)),
        "gpu_peak_reserved_mb": float(torch.cuda.max_memory_reserved() / (1024.0**2)),
    }


def reset_cuda_peak_memory() -> None:
    try:
        import torch
    except Exception:
        return
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Removal/editing stress tests for selected TrustMark controls.")
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/removal_editing_stress")
    parser.add_argument(
        "--trustmark-model-type",
        default="Q",
        choices=("B", "C", "P", "Q"),
    )
    parser.add_argument(
        "--trustmark-ecc-mode",
        default="BCH_5",
        choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"),
    )
    parser.add_argument("--device", default="auto")
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--roi-dilation-iters", type=int, default=16)
    parser.add_argument("--roi-blur-sigma", type=float, default=5.0)
    parser.add_argument("--betas", default="0.5,0.7")
    parser.add_argument("--strengths", default="0.8,1.0")
    parser.add_argument("--audit-limit", type=int, default=2)
    parser.add_argument(
        "--attacks",
        default="jpeg70,jpeg50,blur1,resize75,crop95,noise4,bright110",
        help="Comma-separated report attacks from the built-in suite.",
    )
    parser.add_argument(
        "--removal-strengths",
        default="0.8,1.0,1.2",
        help="Comma-separated WM_STRENGTH values for TrustMark remove_watermark.",
    )
    parser.add_argument(
        "--shard-count",
        type=int,
        default=1,
        help="Split the input split into this many deterministic shards.",
    )
    parser.add_argument(
        "--shard-index",
        type=int,
        default=0,
        help="Which shard to process, zero-based.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    split_path = Path(args.split)
    attack_suite = default_attack_suite()
    attack_names = parse_name_list(args.attacks)
    report_attacks = {name: attack_suite[name] for name in attack_names}
    removal_strengths = parse_float_list(args.removal_strengths)

    tm_module = import_trustmark_from_repo(ROOT / args.trustmark_repo)
    wrapper = TrustMarkWrapper(
        tm_module,
        TrustMarkConfig(
            model_type=args.trustmark_model_type,
            ecc_mode=args.trustmark_ecc_mode,
            device=args.device,
            load_remover=True,
        ),
    )
    payload = wrapper.payload_bits(seed=args.payload_seed)

    samples = list(iter_isic_samples(args.data_root, split_path))
    if args.shard_count > 1:
        samples = [sample for idx, sample in enumerate(samples) if idx % args.shard_count == args.shard_index]

    selected_rows: list[dict] = []
    stress_rows: list[dict] = []

    for index, sample in enumerate(samples):
        print(f"[{index + 1}] {sample.image_id}", flush=True)
        image_start = time.perf_counter()
        reset_cuda_peak_memory()

        image = load_rgb_image(sample.image_path)
        mask = load_mask_array(sample.mask_path)
        image, mask = resize_image_and_mask(image, mask, args.max_side)
        soft = soft_roi_map(mask, dilation_iters=args.roi_dilation_iters, blur_sigma=args.roi_blur_sigma)
        clean_rgb = pil_to_float_rgb(image)

        controls = search_control_variants(
            image,
            soft,
            wrapper,
            payload,
            betas=parse_float_list(args.betas),
            redistribution_strengths=parse_float_list(args.strengths),
            uniform_strengths=(0.8,),
            include_candidate_ssim=False,
        )

        selected_by_variant = {
            "vanilla": controls["vanilla"].selected,
            "uniform_weakening": controls["uniform_weakening"].selected,
            "plain_mask_scaling": controls["plain_mask_scaling"].selected,
            "ours": controls["ours"].selected,
        }

        for variant, candidate in selected_by_variant.items():
            candidate_rgb = pil_to_float_rgb(candidate.image)
            selected_rows.append(
                {
                    "image_id": sample.image_id,
                    "variant": variant,
                    "beta": candidate.beta,
                    "wm_strength": candidate.wm_strength,
                    "clean_decode_present": int(candidate.decode_present),
                    "clean_decode_match": int(candidate.decode_secret == payload),
                    "clean_bit_accuracy": bit_accuracy(candidate.decode_secret, payload, candidate.decode_present),
                    "clean_bit_errors": bit_errors(candidate.decode_secret, payload, candidate.decode_present),
                    **paired_metrics(clean_rgb, candidate_rgb, soft),
                }
            )

            for attack_name, attack_fn in report_attacks.items():
                attacked = attack_fn(candidate.image)
                attacked_secret, attacked_present, _ = wrapper.decode(attacked)
                attacked_rgb = pil_to_float_rgb(attacked)
                stress_rows.append(
                    {
                        "image_id": sample.image_id,
                        "variant": variant,
                        "attack_name": attack_name,
                        "attack_kind": "edit",
                        "attack_strength": "",
                        "clean_decode_match": int(candidate.decode_secret == payload),
                        "attack_decode_present": int(attacked_present),
                        "attack_decode_match": int(attacked_secret == payload),
                        "attack_bit_accuracy": bit_accuracy(attacked_secret, payload, attacked_present),
                        "attack_bit_errors": bit_errors(attacked_secret, payload, attacked_present),
                        **paired_metrics(clean_rgb, attacked_rgb, soft),
                    }
                )

            for strength in removal_strengths:
                removed = wrapper.remove(candidate.image, wm_strength=strength)
                removed_secret, removed_present, _ = wrapper.decode(removed)
                removed_rgb = pil_to_float_rgb(removed)
                stress_rows.append(
                    {
                        "image_id": sample.image_id,
                        "variant": variant,
                        "attack_name": f"remove_{strength:g}",
                        "attack_kind": "remove",
                        "attack_strength": strength,
                        "clean_decode_match": int(candidate.decode_secret == payload),
                        "attack_decode_present": int(removed_present),
                        "attack_decode_match": int(removed_secret == payload),
                        "attack_bit_accuracy": bit_accuracy(removed_secret, payload, removed_present),
                        "attack_bit_errors": bit_errors(removed_secret, payload, removed_present),
                        **paired_metrics(clean_rgb, removed_rgb, soft),
                    }
                )

        if index < args.audit_limit:
            audit_dir = out_dir / "audit" / sample.image_id
            save_image(image, audit_dir / "clean.png")
            for variant, candidate in selected_by_variant.items():
                save_image(candidate.image, audit_dir / f"{variant}.png")

        with open(out_dir / "progress.json", "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "processed": index + 1,
                    "total": len(samples),
                    "current_image_id": sample.image_id,
                    "shard_count": args.shard_count,
                    "shard_index": args.shard_index,
                    "wall_time_s": time.perf_counter() - image_start,
                },
                handle,
                indent=2,
            )

    write_csv(selected_rows, out_dir / "selected_metrics.csv")
    write_csv(stress_rows, out_dir / "stress_metrics.csv")

    summary: dict[str, object] = {
        "split": str(split_path),
        "output_dir": str(out_dir),
        "requested_device": args.device,
        "resolved_device": wrapper.config.device,
        "trustmark_model_type": wrapper.config.model_type,
        "trustmark_ecc_mode": wrapper.config.ecc_mode,
        "num_images": len(samples),
        "payload_bits": len(payload),
        "payload_prefix": payload[:32],
        "shard_count": args.shard_count,
        "shard_index": args.shard_index,
        "attack_names": list(attack_names),
        "removal_strengths": list(removal_strengths),
        "selected_variants": {},
        "stress_variants": {},
    }

    for variant in VARIANT_ORDER:
        variant_selected = [row for row in selected_rows if row["variant"] == variant]
        if variant_selected:
            summary["selected_variants"][variant] = {
                "clean_decode_match_rate": mean([row["clean_decode_match"] for row in variant_selected]),
                "clean_decode_present_rate": mean([row["clean_decode_present"] for row in variant_selected]),
                "roi_mse_mean": mean([row["roi_mse"] for row in variant_selected]),
                "bg_mse_mean": mean([row["bg_mse"] for row in variant_selected]),
                "psnr_mean": mean([row["psnr"] for row in variant_selected]),
                "ssim_mean": mean([row["ssim"] for row in variant_selected]),
            }

        variant_stress = [row for row in stress_rows if row["variant"] == variant]
        if variant_stress:
            attack_summary: dict[str, object] = {}
            for attack_name in attack_names:
                attack_rows = [row for row in variant_stress if row["attack_name"] == attack_name]
                if attack_rows:
                    attack_summary[attack_name] = {
                        "decode_match_rate": mean([row["attack_decode_match"] for row in attack_rows]),
                        "decode_present_rate": mean([row["attack_decode_present"] for row in attack_rows]),
                        "roi_mse_mean": mean([row["roi_mse"] for row in attack_rows]),
                        "bg_mse_mean": mean([row["bg_mse"] for row in attack_rows]),
                    }
            for strength in removal_strengths:
                attack_name = f"remove_{strength:g}"
                attack_rows = [row for row in variant_stress if row["attack_name"] == attack_name]
                if attack_rows:
                    attack_summary[attack_name] = {
                        "decode_match_rate": mean([row["attack_decode_match"] for row in attack_rows]),
                        "decode_present_rate": mean([row["attack_decode_present"] for row in attack_rows]),
                        "roi_mse_mean": mean([row["roi_mse"] for row in attack_rows]),
                        "bg_mse_mean": mean([row["bg_mse"] for row in attack_rows]),
                    }
            summary["stress_variants"][variant] = attack_summary

    summary["cpu_peak_rss_mb"] = peak_cpu_rss_mb()
    summary["gpu_peak_allocated_mb"] = cuda_memory_mb()["gpu_peak_allocated_mb"]
    summary["gpu_peak_reserved_mb"] = cuda_memory_mb()["gpu_peak_reserved_mb"]
    with open(out_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)

    run_date = datetime.now(timezone.utc).astimezone().date().isoformat()
    lines = []
    for variant in VARIANT_ORDER:
        item = summary["selected_variants"].get(variant)
        if not isinstance(item, dict):
            continue
        lines.append(
            "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                variant,
                item["clean_decode_match_rate"],
                item["clean_decode_present_rate"],
                item["roi_mse_mean"],
                item["bg_mse_mean"],
                item["psnr_mean"],
                item["ssim_mean"],
            )
        )

    attack_lines = []
    for variant in VARIANT_ORDER:
        stress = summary["stress_variants"].get(variant)
        if not isinstance(stress, dict):
            continue
        for attack_name in list(attack_names) + [f"remove_{strength:g}" for strength in removal_strengths]:
            item = stress.get(attack_name)
            if not isinstance(item, dict):
                continue
            attack_lines.append(
                "| `{}` | `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                    variant,
                    attack_name,
                    item["decode_match_rate"],
                    item["decode_present_rate"],
                    item["roi_mse_mean"],
                    item["bg_mse_mean"],
                )
            )

    md = f"""# Removal / Editing Stress Test

**Date**: {run_date}
**Split**: `{split_path}`
**Output**: `{out_dir}`
**Shard**: `{args.shard_index}/{max(1, args.shard_count)}`

## Selected Variants

| Variant | Clean Exact | Clean Present | ROI MSE | BG MSE | PSNR | SSIM |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(lines)}

## Stress Summary

| Variant | Attack | Decode Exact | Decode Present | ROI MSE | BG MSE |
|---|---|---:|---:|---:|---:|
{chr(10).join(attack_lines)}

## Notes

- `remove_*` rows use `TrustMark.remove_watermark` at the listed strength.
- Edit attacks are deterministic wrappers over the built-in attack suite.
- Use this package as bounded stress evidence, not as a universal robustness claim.

## Files

- `selected_metrics.csv`
- `stress_metrics.csv`
- `summary.json`
- `progress.json`
"""
    with open(out_dir / "REMOVAL_EDITING_STRESS_TEST.md", "w", encoding="utf-8") as handle:
        handle.write(md)

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
