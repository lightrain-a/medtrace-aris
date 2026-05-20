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

from scripts.eval_medtrace_bibm import (
    dwt_embed,
    dwt_payload_bits,
    dwt_variant_row,
    parse_name_list,
    resize_image_and_mask,
)
from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.dataset import iter_manifest_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, pil_to_float_rgb
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.method import _plain_mask_scale_residual


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate only DWT-DCT-SVD baselines on manifest-backed Kvasir-SEG.")
    parser.add_argument("--data-root", default="/home/hdd/yutong/data/medtrace-aris/kvasir_seg")
    parser.add_argument("--split", default="/home/hdd/yutong/data/medtrace-aris/kvasir_seg/splits/kvasir1000.txt")
    parser.add_argument("--manifest", default="/home/hdd/yutong/data/medtrace-aris/kvasir_seg/dataset_manifest.csv")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--dwt-payload-bits", type=int, default=32)
    parser.add_argument("--dwt-mask-alpha", type=float, default=0.25)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--audit-limit", type=int, default=0)
    parser.add_argument("--roi-dilation-iters", type=int, default=16)
    parser.add_argument("--roi-blur-sigma", type=float, default=5.0)
    parser.add_argument(
        "--report-attacks",
        default="jpeg90,jpeg70,jpeg50,resize50,blur1,noise4,crop95,rotation5,rotation-5,contrast110,hist_eq",
    )
    parser.add_argument("--resume", action="store_true")
    return parser


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def peak_cpu_rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=True), encoding="utf-8")


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def to_float(row: dict, key: str, default: float = float("nan")) -> float:
    try:
        value = row.get(key, "")
        return default if value == "" else float(value)
    except Exception:
        return default


def mean(values) -> float:
    vals = [float(v) for v in values if not np.isnan(float(v))]
    return float(statistics.fmean(vals)) if vals else float("nan")


def summarize(rows: list[dict], attack_names: tuple[str, ...], args: argparse.Namespace, samples_all_count: int) -> dict:
    variants = sorted({row["variant"] for row in rows})
    out = {}
    for variant in variants:
        selected = [row for row in rows if row["variant"] == variant]
        item = {
            "num_images": len(selected),
            "clean_edr": mean(to_float(row, "clean_decode_match", 0.0) for row in selected),
            "clean_ber": mean(1.0 - to_float(row, "clean_bit_accuracy", 0.0) for row in selected),
            "roi_mse": mean(to_float(row, "roi_mse") for row in selected),
            "boundary_mse": mean(to_float(row, "boundary_mse") for row in selected),
            "pdr": mean(to_float(row, "pdr") for row in selected),
            "global_mse": mean(to_float(row, "global_mse") for row in selected),
            "psnr": mean(to_float(row, "psnr") for row in selected),
            "ssim": mean(to_float(row, "ssim") for row in selected),
            "infeasible_rate": mean(to_float(row, "infeasible", 0.0) for row in selected),
        }
        for attack in attack_names:
            item[f"{attack}_edr"] = mean(to_float(row, f"{attack}_decode_match", 0.0) for row in selected)
            item[f"{attack}_ber"] = mean(1.0 - to_float(row, f"{attack}_bit_accuracy", 0.0) for row in selected)
        out[variant] = item
    return {
        "created_at": now_iso(),
        "dataset": "kvasir",
        "dwt_baseline_only": True,
        "num_images": len({row["image_id"] for row in rows}),
        "source_total_images": samples_all_count,
        "split": args.split,
        "variants": out,
        "dwt_payload_bits": args.dwt_payload_bits,
        "dwt_mask_alpha": args.dwt_mask_alpha,
        "max_side": args.max_side,
        "shard_count": args.shard_count,
        "shard_index": args.shard_index,
        "heldout_attacks": list(attack_names),
    }


def progress(out_dir: Path, status: str, processed: int, total: int, current: str) -> None:
    write_json(
        {
            "status": status,
            "processed_images": processed,
            "total_images": total,
            "current_image_id": current,
            "updated_at": now_iso(),
            "fraction_complete": processed / total if total else 0.0,
        },
        out_dir / "progress.json",
    )


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    attack_names = parse_name_list(args.report_attacks)
    attacks_all = default_attack_suite()
    attacks = {name: attacks_all[name] for name in attack_names}
    samples_all = list(iter_manifest_samples(args.data_root, args.split, args.manifest))
    if args.shard_count < 1:
        raise ValueError("--shard-count must be >= 1")
    if args.shard_index < 0 or args.shard_index >= args.shard_count:
        raise ValueError("--shard-index must be in [0, shard-count)")
    samples = [sample for index, sample in enumerate(samples_all) if index % args.shard_count == args.shard_index]
    if args.limit > 0:
        samples = samples[: args.limit]

    rows = read_csv(out_dir / "per_variant_metrics.csv") if args.resume else []
    completed = {row["image_id"] for row in rows if row.get("variant") == "dwt_dct_svd_mask_adaptation"}
    payload_bits = dwt_payload_bits(args.dwt_payload_bits, args.payload_seed)

    for index, sample in enumerate(samples):
        if sample.image_id in completed:
            print(f"[{index + 1}/{len(samples)}] {sample.image_id} skipped", flush=True)
            continue
        start = time.perf_counter()
        print(f"[{index + 1}/{len(samples)}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        mask = load_mask_array(sample.mask_path)
        image, mask = resize_image_and_mask(image, mask, args.max_side)
        soft = soft_roi_map(mask, dilation_iters=args.roi_dilation_iters, blur_sigma=args.roi_blur_sigma)
        clean_rgb = pil_to_float_rgb(image)
        meta = {
            "selected_candidate_type": "dwt_dct_svd",
            "selection_gate": "none",
            "fallback_used": 0,
            "safe_candidate_used": 0,
            "infeasible": 0,
            "watermark_backbone": "blind-watermark",
            "dwt_payload_bits": int(args.dwt_payload_bits),
            "wall_time_s": 0.0,
            "cpu_peak_rss_mb": peak_cpu_rss_mb(),
            "is_synthetic_or_generated": False,
            "mask_available": True,
            "mask_source": "real",
            "mask_note": "Kvasir-SEG polyp segmentation masks are treated as real protected polyp masks for external modality validation.",
        }
        try:
            dwt_image = dwt_embed(image, payload_bits)
            meta["wall_time_s"] = time.perf_counter() - start
            rows.append(dwt_variant_row(sample.image_id, "dwt_dct_svd", dwt_image, payload_bits, attacks, clean_rgb, mask, soft, meta))
            dwt_rgb = pil_to_float_rgb(dwt_image)
            adapted_rgb = _plain_mask_scale_residual(clean_rgb, dwt_rgb, soft, beta=float(args.dwt_mask_alpha))
            adapted_image = Image.fromarray(np.clip(adapted_rgb, 0, 255).astype(np.uint8), mode="RGB")
            adapted_meta = dict(meta)
            adapted_meta.update(
                {
                    "selected_candidate_type": "dwt_dct_svd_mask_adaptation",
                    "dwt_mask_alpha": float(args.dwt_mask_alpha),
                    "wall_time_s": time.perf_counter() - start,
                }
            )
            rows.append(
                dwt_variant_row(
                    sample.image_id,
                    "dwt_dct_svd_mask_adaptation",
                    adapted_image,
                    payload_bits,
                    attacks,
                    clean_rgb,
                    mask,
                    soft,
                    adapted_meta,
                )
            )
        except Exception as exc:
            failed_meta = dict(meta)
            failed_meta.update({"infeasible": 1, "dwt_error": str(exc), "wall_time_s": time.perf_counter() - start})
            rows.append(dwt_variant_row(sample.image_id, "dwt_dct_svd", image, payload_bits, attacks, clean_rgb, mask, soft, failed_meta))
            failed_adapted = dict(failed_meta)
            failed_adapted["selected_candidate_type"] = "dwt_dct_svd_mask_adaptation"
            rows.append(
                dwt_variant_row(
                    sample.image_id,
                    "dwt_dct_svd_mask_adaptation",
                    image,
                    payload_bits,
                    attacks,
                    clean_rgb,
                    mask,
                    soft,
                    failed_adapted,
                )
            )
        write_csv(rows, out_dir / "per_variant_metrics.csv")
        write_json(summarize(rows, attack_names, args, len(samples_all)), out_dir / "summary.partial.json")
        progress(out_dir, "running", len({row["image_id"] for row in rows}), len(samples), sample.image_id)

    write_csv(rows, out_dir / "per_variant_metrics.csv")
    summary = summarize(rows, attack_names, args, len(samples_all))
    write_json(summary, out_dir / "summary.json")
    progress(out_dir, "complete", int(summary["num_images"]), len(samples), "complete")
    print(json.dumps(summary, indent=2, allow_nan=True))


if __name__ == "__main__":
    main()
