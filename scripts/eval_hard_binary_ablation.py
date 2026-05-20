#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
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
from src.lesionshield_trace.metrics import paired_metrics
from src.lesionshield_trace.method import _lcdp_project_residual, _plain_mask_scale_residual
from src.lesionshield_trace.trustmark_adapter import TrustMarkConfig, TrustMarkWrapper, import_trustmark_from_repo


DEFAULT_VARIANTS = ("plain_mask_scaling", "lcdp_proxy_drop_0.005")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Hard-binary versus soft-ROI ablation for saved validation100 selected operating points."
    )
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/validation100.txt")
    parser.add_argument(
        "--selected-metrics",
        default="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/per_variant_metrics.csv",
    )
    parser.add_argument(
        "--output-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/hard_binary_ablation_validation100",
    )
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--trustmark-model-type", default="Q", choices=("B", "C", "P", "Q"))
    parser.add_argument("--trustmark-ecc-mode", default="BCH_5", choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"))
    parser.add_argument("--variants", default=",".join(DEFAULT_VARIANTS))
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--report-attacks", default="jpeg70,jpeg80,jpeg60,jpeg50")
    parser.add_argument("--audit-limit", type=int, default=4)
    parser.add_argument("--resume", action="store_true")
    return parser


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fields.append(key)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def coerce_loaded_rows(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        converted = dict(row)
        for key, value in list(converted.items()):
            if key in {"image_id", "variant", "mask_mode"} or value == "":
                continue
            try:
                converted[key] = float(value)
            except (TypeError, ValueError):
                converted[key] = value
        out.append(converted)
    return out


def completed_image_ids(rows: list[dict], variants: tuple[str, ...]) -> set[str]:
    completed: set[str] = set()
    needed = {f"{variant}:{mode}" for variant in variants for mode in ("soft_roi", "hard_binary")}
    for image_id in {str(row.get("image_id")) for row in rows if row.get("image_id")}:
        present = {f"{row.get('variant')}:{row.get('mask_mode')}" for row in rows if row.get("image_id") == image_id}
        if needed.issubset(present):
            completed.add(image_id)
    return completed


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def write_progress(out_dir: Path, status: str, processed: int, total: int, current: str) -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "current_image_id": current,
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    if total:
        payload["fraction_complete"] = processed / total
    write_json(payload, out_dir / "progress.json")


def resize_image_and_mask(image: Image.Image, mask: np.ndarray, max_side: int) -> tuple[Image.Image, np.ndarray]:
    if max_side <= 0:
        return image, mask
    width, height = image.size
    longest = max(width, height)
    if longest <= max_side:
        return image, mask
    scale = max_side / float(longest)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    resized_image = image.resize(new_size, Image.Resampling.LANCZOS)
    mask_img = Image.fromarray(mask.astype("uint8") * 255, mode="L")
    resized_mask = mask_img.resize(new_size, Image.Resampling.NEAREST)
    return resized_image, (np.asarray(resized_mask, dtype=np.uint8) > 127).astype(np.float32)


def load_selected_points(path: Path) -> dict[tuple[str, str], dict[str, float]]:
    selected: dict[tuple[str, str], dict[str, float]] = {}
    for row in read_csv_rows(path):
        image_id = str(row["image_id"])
        variant = str(row["variant"])
        selected[(image_id, variant)] = {
            "beta": float(row.get("beta", 1.0) or 1.0),
            "wm_strength": float(row.get("wm_strength", 1.0) or 1.0),
            "bg_gain": float(row.get("bg_gain", 0.0) or 0.0),
            "residual_cap": float(row.get("residual_cap", 0.0) or 0.0),
            "texture_gain": float(row.get("texture_gain", 0.0) or 0.0),
            "safe_bg_threshold": float(row.get("safe_bg_threshold", 0.0) or 0.0),
            "boundary_gain": float(row.get("boundary_gain", 0.0) or 0.0),
        }
    return selected


def build_candidate(
    variant: str,
    clean_rgb: np.ndarray,
    base_rgb: np.ndarray,
    roi_map: np.ndarray,
    params: dict[str, float],
) -> np.ndarray:
    if variant == "plain_mask_scaling":
        return _plain_mask_scale_residual(clean_rgb, base_rgb, roi_map, beta=params["beta"])
    if variant == "lcdp_search" or variant.startswith("lcdp_"):
        return _lcdp_project_residual(
            clean_rgb,
            base_rgb,
            roi_map,
            beta=params["beta"],
            bg_gain=params["bg_gain"],
            residual_cap=params["residual_cap"],
            texture_gain=params["texture_gain"],
            safe_bg_threshold=params["safe_bg_threshold"],
            boundary_gain=params["boundary_gain"],
        )
    raise ValueError(f"Unsupported variant for hard-binary ablation: {variant}")


def decode_fields(wrapper: TrustMarkWrapper, image: Image.Image, payload: str, attacks: dict[str, object]) -> dict[str, float]:
    row: dict[str, float] = {}
    secret, present, _ = wrapper.decode(image)
    row["clean_decode_present"] = float(present)
    row["clean_decode_match"] = float(secret == payload)
    for attack_name, attack_fn in attacks.items():
        attacked = attack_fn(image)  # type: ignore[misc]
        secret, present, _ = wrapper.decode(attacked)
        row[f"{attack_name}_decode_present"] = float(present)
        row[f"{attack_name}_decode_match"] = float(secret == payload)
    return row


def summarize(rows: list[dict], variants: tuple[str, ...], attacks: tuple[str, ...]) -> dict[str, object]:
    summary: dict[str, object] = {"num_images": len({str(row["image_id"]) for row in rows}), "variants": {}}
    variants_out: dict[str, dict[str, float]] = {}
    for variant in variants:
        for mode in ("soft_roi", "hard_binary"):
            key = f"{variant}:{mode}"
            group = [row for row in rows if row["variant"] == variant and row["mask_mode"] == mode]
            if not group:
                continue
            item = {
                "num_images": float(len(group)),
                "clean_decode_match_rate": mean([float(row["clean_decode_match"]) for row in group]),
                "roi_mse_mean": mean([float(row["roi_mse"]) for row in group]),
                "bg_mse_mean": mean([float(row["bg_mse"]) for row in group]),
                "roi_energy_fraction_mean": mean([float(row["roi_energy_fraction"]) for row in group]),
                "psnr_mean": mean([float(row["psnr"]) for row in group]),
                "ssim_mean": mean([float(row["ssim"]) for row in group]),
            }
            for attack in attacks:
                col = f"{attack}_decode_match"
                item[f"{attack}_decode_match_rate"] = mean([float(row[col]) for row in group])
            variants_out[key] = item
    summary["variants"] = variants_out

    paired: dict[str, dict[str, float]] = {}
    for variant in variants:
        by_image = {}
        for row in rows:
            if row["variant"] == variant:
                by_image.setdefault(str(row["image_id"]), {})[str(row["mask_mode"])] = row
        diffs: dict[str, list[float]] = {}
        for pair in by_image.values():
            if "hard_binary" not in pair or "soft_roi" not in pair:
                continue
            for metric in ("clean_decode_match", "jpeg70_decode_match", "roi_mse", "bg_mse", "roi_energy_fraction", "psnr"):
                if metric in pair["hard_binary"] and metric in pair["soft_roi"]:
                    diffs.setdefault(metric, []).append(float(pair["hard_binary"][metric]) - float(pair["soft_roi"][metric]))
        paired[variant] = {f"hard_minus_soft_{metric}_mean": mean(values) for metric, values in diffs.items()}
        paired[variant]["n"] = float(len(next(iter(diffs.values()))) if diffs else 0)
    summary["paired_hard_minus_soft"] = paired
    return summary


def write_markdown(summary: dict[str, object], out_dir: Path, args: argparse.Namespace) -> None:
    variants = summary["variants"]
    assert isinstance(variants, dict)
    rows = []
    for key, item in variants.items():
        assert isinstance(item, dict)
        rows.append(
            "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                key,
                float(item.get("clean_decode_match_rate", 0.0)),
                float(item.get("jpeg70_decode_match_rate", 0.0)),
                float(item.get("roi_mse_mean", 0.0)),
                float(item.get("bg_mse_mean", 0.0)),
                float(item.get("roi_energy_fraction_mean", 0.0)),
                float(item.get("psnr_mean", 0.0)),
            )
        )

    paired = summary["paired_hard_minus_soft"]
    assert isinstance(paired, dict)
    paired_rows = []
    for variant, item in paired.items():
        assert isinstance(item, dict)
        paired_rows.append(
            "| `{}` | {:+.4f} | {:+.4f} | {:+.4f} | {:+.4f} | {:+.4f} |".format(
                variant,
                float(item.get("hard_minus_soft_clean_decode_match_mean", 0.0)),
                float(item.get("hard_minus_soft_jpeg70_decode_match_mean", 0.0)),
                float(item.get("hard_minus_soft_roi_mse_mean", 0.0)),
                float(item.get("hard_minus_soft_bg_mse_mean", 0.0)),
                float(item.get("hard_minus_soft_psnr_mean", 0.0)),
            )
        )

    text = f"""# Hard-Binary Mask Ablation

**Date**: `{datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")}`
**Output directory**: `{out_dir}`
**Split**: `{args.split}`
**Selected metrics**: `{args.selected_metrics}`

## Purpose

This bounded `T021` ablation compares the saved validation100 selected operating points under two mask maps:

- `soft_roi`: the current soft lesion-boundary map used by the main method.
- `hard_binary`: the raw binary lesion mask with no boundary smoothing.

It does not rerun the full candidate search. It regenerates selected plain-mask and proxy-aware LCDP outputs with each map, then measures clean/JPEG decode and ROI/RONI distortion.

## Summary

| Variant:Mask | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | ROI Energy Fraction | PSNR |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Paired Hard Minus Soft

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | PSNR |
|---|---:|---:|---:|---:|---:|
{chr(10).join(paired_rows)}

## Interpretation Boundary

Use this as a bounded mask-shape ablation only. Because it reuses the selected operating-point parameters, it answers whether hard binary replacement changes the realized outputs at the chosen settings; it does not prove a fully retuned hard-binary search would be worse.
"""
    with open(out_dir / "HARD_BINARY_ABLATION.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    variants = parse_name_list(args.variants)
    attack_names = parse_name_list(args.report_attacks)
    attacks_all = default_attack_suite()
    attacks = {name: attacks_all[name] for name in attack_names}
    selected_points = load_selected_points(Path(args.selected_metrics))

    tm_module = import_trustmark_from_repo(ROOT / args.trustmark_repo)
    wrapper = TrustMarkWrapper(
        tm_module,
        TrustMarkConfig(
            model_type=args.trustmark_model_type,
            ecc_mode=args.trustmark_ecc_mode,
            device=args.device,
            load_remover=False,
        ),
    )
    payload = wrapper.payload_bits(seed=args.payload_seed)

    rows: list[dict] = []
    if args.resume:
        rows = coerce_loaded_rows(read_csv_rows(out_dir / "hard_binary_ablation.partial.csv"))
    completed = completed_image_ids(rows, variants)
    samples = list(iter_isic_samples(args.data_root, args.split))
    start = time.perf_counter()
    for index, sample in enumerate(samples):
        if sample.image_id in completed:
            print(f"[{index + 1}] {sample.image_id} skipped", flush=True)
            continue
        print(f"[{index + 1}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        mask = load_mask_array(sample.mask_path)
        image, mask = resize_image_and_mask(image, mask, args.max_side)
        clean_rgb = pil_to_float_rgb(image)
        maps = {
            "soft_roi": soft_roi_map(mask.astype(np.float32)),
            "hard_binary": (mask > 0.5).astype(np.float32),
        }
        encoded_cache: dict[float, np.ndarray] = {}
        for variant in variants:
            params = selected_points[(sample.image_id, variant)]
            strength = params["wm_strength"]
            if strength not in encoded_cache:
                encoded_cache[strength] = pil_to_float_rgb(wrapper.encode(image, payload, wm_strength=strength))
            for mode, roi_map in maps.items():
                candidate_rgb = build_candidate(variant, clean_rgb, encoded_cache[strength], roi_map, params)
                candidate = Image.fromarray(np.clip(candidate_rgb, 0, 255).astype("uint8"), mode="RGB")
                metrics = paired_metrics(clean_rgb, candidate_rgb, roi_map, include_ssim=True)
                row = {
                    "image_id": sample.image_id,
                    "variant": variant,
                    "mask_mode": mode,
                    "beta": params["beta"],
                    "wm_strength": strength,
                    "bg_gain": params["bg_gain"],
                    "residual_cap": params["residual_cap"],
                    "texture_gain": params["texture_gain"],
                    "safe_bg_threshold": params["safe_bg_threshold"],
                    "boundary_gain": params["boundary_gain"],
                    **metrics,
                    **decode_fields(wrapper, candidate, payload, attacks),
                    "wall_time_s_total": time.perf_counter() - start,
                }
                rows.append(row)
                if index < args.audit_limit:
                    audit = out_dir / "audit" / sample.image_id
                    save_image(candidate, audit / f"{variant}_{mode}.png")
        write_csv(rows, out_dir / "hard_binary_ablation.partial.csv")
        write_progress(
            out_dir,
            "running",
            len({str(row["image_id"]) for row in rows}),
            len(samples),
            sample.image_id,
        )

    write_csv(rows, out_dir / "hard_binary_ablation.csv")
    summary = summarize(rows, variants, attack_names)
    summary.update(
        {
            "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "split": str(args.split),
            "selected_metrics": str(args.selected_metrics),
            "report_attacks": list(attack_names),
            "max_side": args.max_side,
            "requested_device": args.device,
            "resolved_device": wrapper.config.device,
            "trustmark_model_type": wrapper.config.model_type,
            "trustmark_ecc_mode": wrapper.config.ecc_mode,
            "payload_prefix": payload[:32],
            "interpretation_flags": {
                "uses_saved_selected_parameters": True,
                "not_full_retuned_hard_binary_search": True,
            },
        }
    )
    write_json(summary, out_dir / "summary.json")
    write_markdown(summary, out_dir, args)
    write_progress(out_dir, "complete", int(summary["num_images"]), len(samples), "complete")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
