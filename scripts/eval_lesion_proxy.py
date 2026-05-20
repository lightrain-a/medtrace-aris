#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys
from typing import Callable

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import color, filters, morphology

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, pil_to_float_rgb
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.method import _lcdp_project_residual, _plain_mask_scale_residual, _redistribute_residual
from src.lesionshield_trace.trustmark_adapter import TrustMarkConfig, TrustMarkWrapper, import_trustmark_from_repo


VARIANT_ORDER = ("clean", "vanilla", "plain_mask_scaling", "ours", "lcdp_search")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluate a fixed deterministic lesion-analysis proxy on watermarked ISIC images."
    )
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument(
        "--selected-metrics",
        default="/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/per_variant_metrics.csv",
        help="Existing selected-point CSV. Its chosen beta/strength values are reused to avoid another search.",
    )
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32")
    parser.add_argument(
        "--device",
        default="auto",
        help="TrustMark device. Default `auto` uses CUDA when available; pass `cpu` only for an explicit CPU fallback.",
    )
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--trustmark-model-type", default="Q", choices=("B", "C", "P", "Q"))
    parser.add_argument("--trustmark-ecc-mode", default="BCH_5", choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"))
    parser.add_argument("--threshold-mode", choices=("otsu", "li"), default="otsu")
    parser.add_argument("--min-object-frac", type=float, default=0.002)
    parser.add_argument("--max-object-frac", type=float, default=0.85)
    parser.add_argument(
        "--max-side",
        type=int,
        default=0,
        help="If positive, resize image and mask so the longer side is at most this many pixels before proxy evaluation.",
    )
    parser.add_argument("--audit-limit", type=int, default=4)
    parser.add_argument("--image-subdir", default="images")
    parser.add_argument("--mask-subdir", default="masks")
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from per_variant_proxy_metrics.partial.csv in the output directory.",
    )
    return parser


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def std(values: list[float]) -> float:
    return float(statistics.pstdev(values)) if len(values) > 1 else 0.0


def load_selected_points(path: Path) -> dict[tuple[str, str], dict[str, float]]:
    points: dict[tuple[str, str], dict[str, float]] = {}
    with open(path, "r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            variant = row["variant"]
            if variant not in {"vanilla", "plain_mask_scaling", "ours", "lcdp_search"} and not variant.startswith("lcdp_"):
                continue
            beta = row.get("chosen_beta", row.get("beta", "1.0"))
            points[(row["image_id"], variant)] = {
                "beta": float(beta),
                "wm_strength": float(row["wm_strength"]),
                "bg_gain": float(row.get("bg_gain", 0.0) or 0.0),
                "residual_cap": float(row.get("residual_cap", 0.0) or 0.0),
                "texture_gain": float(row.get("texture_gain", 0.0) or 0.0),
                "safe_bg_threshold": float(row.get("safe_bg_threshold", 0.0) or 0.0),
                "boundary_gain": float(row.get("boundary_gain", 0.0) or 0.0),
            }
    return points


def largest_component(mask: np.ndarray) -> np.ndarray:
    labeled, count = ndi.label(mask)
    if count == 0:
        return mask.astype(bool)
    sizes = ndi.sum(mask, labeled, index=np.arange(1, count + 1))
    label = int(np.argmax(sizes) + 1)
    return labeled == label


def fixed_lesion_proxy(
    image: Image.Image,
    threshold_fn: Callable[[np.ndarray], float],
    min_object_frac: float,
    max_object_frac: float,
) -> np.ndarray:
    rgb = pil_to_float_rgb(image) / 255.0
    lab = color.rgb2lab(rgb)
    lightness = lab[..., 0] / 100.0
    saturation = color.rgb2hsv(rgb)[..., 1]

    candidate_scores = [
        1.0 - lightness,
        saturation,
        0.70 * (1.0 - lightness) + 0.30 * saturation,
    ]
    target_low = min_object_frac
    target_high = max_object_frac
    best_mask: np.ndarray | None = None
    best_score = float("inf")

    for score in candidate_scores:
        smoothed = filters.gaussian(score, sigma=1.2, preserve_range=True)
        try:
            threshold = threshold_fn(smoothed)
        except ValueError:
            threshold = float(np.mean(smoothed))
        for polarity in (1, -1):
            if polarity > 0:
                mask = smoothed >= threshold
            else:
                mask = smoothed <= threshold
            mask = morphology.remove_small_holes(mask, area_threshold=max(16, int(mask.size * 0.001)))
            mask = morphology.remove_small_objects(mask, min_size=max(16, int(mask.size * min_object_frac)))
            mask = morphology.binary_closing(mask, morphology.disk(3))
            mask = largest_component(mask)
            frac = float(mask.mean())
            if target_low <= frac <= target_high:
                size_penalty = 0.0
            else:
                size_penalty = min(abs(frac - target_low), abs(frac - target_high)) * 5.0
            border_penalty = float(
                mask[0, :].mean() + mask[-1, :].mean() + mask[:, 0].mean() + mask[:, -1].mean()
            )
            score_value = size_penalty + 0.05 * border_penalty
            if score_value < best_score:
                best_score = score_value
                best_mask = mask

    if best_mask is None:
        return np.zeros(image.size[::-1], dtype=bool)
    return best_mask.astype(bool)


def dice(pred: np.ndarray, target: np.ndarray) -> float:
    pred = pred.astype(bool)
    target = target.astype(bool)
    denom = int(pred.sum() + target.sum())
    if denom == 0:
        return 1.0
    return float(2 * np.logical_and(pred, target).sum() / denom)


def jaccard(pred: np.ndarray, target: np.ndarray) -> float:
    pred = pred.astype(bool)
    target = target.astype(bool)
    union = int(np.logical_or(pred, target).sum())
    if union == 0:
        return 1.0
    return float(np.logical_and(pred, target).sum() / union)


def mask_centroid(mask: np.ndarray) -> tuple[float, float]:
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return (float("nan"), float("nan"))
    return (float(xs.mean()), float(ys.mean()))


def centroid_shift(a: np.ndarray, b: np.ndarray) -> float:
    ax, ay = mask_centroid(a)
    bx, by = mask_centroid(b)
    if np.isnan(ax) or np.isnan(bx):
        return float("nan")
    diag = float(np.hypot(a.shape[0], a.shape[1]))
    return float(np.hypot(ax - bx, ay - by) / max(diag, 1.0))


def save_mask(mask: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(mask.astype("uint8") * 255, mode="L").save(path)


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
    return resized_image, (np.asarray(resized_mask, dtype=np.uint8) > 127)


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        raise RuntimeError("No lesion proxy rows produced.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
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
            if key in {"image_id", "variant"} or value == "":
                continue
            try:
                converted[key] = float(value)
            except (TypeError, ValueError):
                converted[key] = value
        out.append(converted)
    return out


def completed_image_ids(rows: list[dict]) -> set[str]:
    completed: set[str] = set()
    for image_id in {str(row.get("image_id")) for row in rows if row.get("image_id")}:
        variants = {row.get("variant") for row in rows if row.get("image_id") == image_id}
        if set(VARIANT_ORDER).issubset(variants):
            completed.add(image_id)
    return completed


def write_progress(
    out_dir: Path,
    processed: int,
    total: int | None,
    current_image_id: str,
    status: str = "running",
) -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "current_image_id": current_image_id,
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    if total:
        payload["fraction_complete"] = processed / total
    with open(out_dir / "progress.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def summarize(rows: list[dict]) -> dict[str, object]:
    clean_rows = [row for row in rows if row["variant"] == "clean"]
    clean_jaccards = [row["gt_jaccard"] for row in clean_rows]
    variants: dict[str, dict[str, float]] = {}
    for variant in VARIANT_ORDER:
        variant_rows = [row for row in rows if row["variant"] == variant]
        if not variant_rows:
            continue
        variants[variant] = {
            "num_images": float(len(variant_rows)),
            "gt_jaccard_mean": mean([row["gt_jaccard"] for row in variant_rows]),
            "gt_jaccard_std": std([row["gt_jaccard"] for row in variant_rows]),
            "gt_dice_mean": mean([row["gt_dice"] for row in variant_rows]),
            "clean_jaccard_mean": mean([row["clean_jaccard"] for row in variant_rows]),
            "clean_dice_mean": mean([row["clean_dice"] for row in variant_rows]),
            "delta_gt_jaccard_mean": mean([row["delta_gt_jaccard"] for row in variant_rows]),
            "delta_gt_dice_mean": mean([row["delta_gt_dice"] for row in variant_rows]),
            "prediction_area_ratio_mean": mean([row["prediction_area_ratio"] for row in variant_rows]),
            "abs_area_delta_vs_clean_mean": mean([row["abs_area_delta_vs_clean"] for row in variant_rows]),
            "centroid_shift_vs_clean_mean": mean(
                [row["centroid_shift_vs_clean"] for row in variant_rows if not np.isnan(row["centroid_shift_vs_clean"])]
            ),
            "failure_rate_jaccard_drop_gt_0p01": mean(
                [float(row["delta_gt_jaccard"] < -0.01) for row in variant_rows]
            ),
            "failure_rate_jaccard_drop_gt_0p05": mean(
                [float(row["delta_gt_jaccard"] < -0.05) for row in variant_rows]
            ),
        }
    return {
        "num_images": len({row["image_id"] for row in rows}),
        "variants": variants,
        "clean_proxy_gt_jaccard_mean": mean(clean_jaccards),
        "interpretation_flags": {
            "proxy_is_fixed_and_deterministic": True,
            "proxy_is_not_a_clinically_validated_segmenter": True,
            "watermark_points_reuse_existing_selected_operating_points": True,
        },
    }


def write_markdown(summary: dict[str, object], out_dir: Path, split_path: Path, selected_metrics: Path) -> None:
    variants = summary["variants"]
    assert isinstance(variants, dict)
    rows = []
    for variant in VARIANT_ORDER:
        item = variants.get(variant)
        if not isinstance(item, dict):
            continue
        rows.append(
            "| `{}` | {:.4f} | {:.4f} | {:+.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                variant,
                item["gt_jaccard_mean"],
                item["gt_dice_mean"],
                item["delta_gt_jaccard_mean"],
                item["clean_jaccard_mean"],
                item["failure_rate_jaccard_drop_gt_0p01"],
                item["abs_area_delta_vs_clean_mean"],
            )
        )

    vanilla = variants.get("vanilla", {})
    ours = variants.get("ours", {})
    plain = variants.get("plain_mask_scaling", {})
    lcdp = variants.get("lcdp_search", {})
    if isinstance(vanilla, dict) and isinstance(ours, dict):
        ours_minus_vanilla = float(ours["delta_gt_jaccard_mean"]) - float(vanilla["delta_gt_jaccard_mean"])
    else:
        ours_minus_vanilla = 0.0
    if isinstance(plain, dict) and isinstance(ours, dict):
        ours_minus_plain = float(ours["delta_gt_jaccard_mean"]) - float(plain["delta_gt_jaccard_mean"])
    else:
        ours_minus_plain = 0.0
    if isinstance(plain, dict) and isinstance(lcdp, dict):
        lcdp_minus_plain = float(lcdp["delta_gt_jaccard_mean"]) - float(plain["delta_gt_jaccard_mean"])
    else:
        lcdp_minus_plain = 0.0

    text = f"""# Lesion Analysis Proxy

**Date**: 2026-05-09
**Output directory**: `{out_dir}`
**Split**: `{split_path}`
**Selected watermark operating points**: `{selected_metrics}`
**Evaluation max side**: `{summary.get("max_side", 0)}` pixels (`0` means original resolution)

## Purpose

This block implements `T015`: a bounded clinical-preservation sanity check for the locked lesion-aware post-hoc watermarking claim. It uses a fixed deterministic color-contrast lesion proxy rather than a learned segmenter because the A100 was occupied during this round and the next useful test needed to be CPU-safe and reproducible.

If `max_side` is positive, the result is a resized CPU-safe proxy gate rather than a full-resolution clinical-proxy result.

The proxy is not presented as a clinically validated lesion segmenter. Its role is narrower: test whether the watermark perturbation changes a lesion-analysis output less under lesion-aware residual control than under vanilla `TrustMark`.

## Method

For each ISIC image, the script:

1. computes a deterministic lesion proxy mask from CIELAB lightness and HSV saturation using a fixed threshold rule;
2. evaluates the proxy against the ISIC ground-truth mask on the clean image;
3. regenerates the selected watermark images using the operating points in the selected-metrics CSV; this can include `vanilla`, `plain_mask_scaling`, `ours`, and `lcdp_search`;
4. recomputes the proxy masks and measures drift relative to both ground truth and the clean proxy prediction.

## Summary Table

| Variant | GT Jaccard | GT Dice | Delta GT Jaccard | Jaccard vs Clean Proxy | Failure Rate Drop >0.01 | Abs Area Delta vs Clean |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Interpretation

- `ours - vanilla` mean delta-Jaccard margin: `{ours_minus_vanilla:+.4f}`.
- `ours - plain_mask_scaling` mean delta-Jaccard margin: `{ours_minus_plain:+.4f}`.
- `lcdp_search - plain_mask_scaling` mean delta-Jaccard margin: `{lcdp_minus_plain:+.4f}`.
- The fixed proxy's clean-image GT Jaccard mean is `{summary["clean_proxy_gt_jaccard_mean"]:.4f}`, so this is a sanity check, not final clinical evidence.

The result should be used to support or weaken the BIBM claim only as a bounded proxy. If a lesion-aware variant improves ROI/decode metrics but increases proxy drift versus plain mask scaling, the safe claim is a robustness-fidelity trade-off, not clinical-proxy preservation. A stronger method claim needs proxy-aware candidate selection or a learned fixed segmenter check.

## Artifacts

- `per_variant_proxy_metrics.csv`
- `summary.json`
- `audit/` proxy masks for the first audited images
"""
    with open(out_dir / "LESION_ANALYSIS_PROXY.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def main() -> None:
    args = build_parser().parse_args()
    data_root = Path(args.data_root)
    split_path = Path(args.split)
    out_dir = Path(args.output_dir)
    selected_metrics = Path(args.selected_metrics)
    out_dir.mkdir(parents=True, exist_ok=True)

    threshold_fn = filters.threshold_otsu if args.threshold_mode == "otsu" else filters.threshold_li
    selected_points = load_selected_points(selected_metrics)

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
    audit_dir = out_dir / "audit"
    samples = list(
        iter_isic_samples(data_root, split_path, image_subdir=args.image_subdir, mask_subdir=args.mask_subdir)
    )
    completed_ids: set[str] = set()
    if args.resume:
        rows = coerce_loaded_rows(read_csv_rows(out_dir / "per_variant_proxy_metrics.partial.csv"))
        completed_ids = completed_image_ids(rows)
        if completed_ids:
            print(f"Resuming with {len(completed_ids)} completed images already present.", flush=True)

    for index, sample in enumerate(samples):
        if sample.image_id in completed_ids:
            print(f"[{index + 1}] {sample.image_id} skipped", flush=True)
            continue
        print(f"[{index + 1}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        gt_mask = load_mask_array(sample.mask_path).astype(bool)
        image, gt_mask = resize_image_and_mask(image, gt_mask, args.max_side)
        clean_rgb = pil_to_float_rgb(image)
        soft = soft_roi_map(gt_mask.astype(np.float32))

        clean_proxy = fixed_lesion_proxy(
            image,
            threshold_fn=threshold_fn,
            min_object_frac=args.min_object_frac,
            max_object_frac=args.max_object_frac,
        )
        clean_gt_jaccard = jaccard(clean_proxy, gt_mask)
        clean_gt_dice = dice(clean_proxy, gt_mask)
        clean_area = max(float(clean_proxy.mean()), 1e-8)

        variants: dict[str, Image.Image] = {"clean": image}
        vanilla_params = selected_points[(sample.image_id, "vanilla")]
        vanilla_strength = vanilla_params["wm_strength"]
        variants["vanilla"] = wrapper.encode(image, payload, wm_strength=vanilla_strength)

        encoded_cache: dict[float, np.ndarray] = {
            vanilla_strength: pil_to_float_rgb(variants["vanilla"]),
        }
        for variant in ("plain_mask_scaling", "ours", "lcdp_search"):
            if (sample.image_id, variant) not in selected_points:
                continue
            params = selected_points[(sample.image_id, variant)]
            beta = params["beta"]
            strength = params["wm_strength"]
            if strength not in encoded_cache:
                encoded_cache[strength] = pil_to_float_rgb(wrapper.encode(image, payload, wm_strength=strength))
            if variant == "plain_mask_scaling":
                watermarked = _plain_mask_scale_residual(clean_rgb, encoded_cache[strength], soft, beta=beta)
            elif variant == "ours":
                watermarked = _redistribute_residual(clean_rgb, encoded_cache[strength], soft, beta=beta)
            else:
                watermarked = _lcdp_project_residual(
                    clean_rgb,
                    encoded_cache[strength],
                    soft,
                    beta=beta,
                    bg_gain=params["bg_gain"],
                    residual_cap=params["residual_cap"],
                    texture_gain=params["texture_gain"],
                    safe_bg_threshold=params["safe_bg_threshold"],
                    boundary_gain=params["boundary_gain"],
                )
            variants[variant] = Image.fromarray(np.clip(watermarked, 0.0, 255.0).astype("uint8"), mode="RGB")

        if index < args.audit_limit:
            sample_audit = audit_dir / sample.image_id
            save_mask(gt_mask, sample_audit / "gt_mask.png")
            save_mask(clean_proxy, sample_audit / "clean_proxy.png")

        for variant in VARIANT_ORDER:
            if variant not in variants:
                continue
            pred = fixed_lesion_proxy(
                variants[variant],
                threshold_fn=threshold_fn,
                min_object_frac=args.min_object_frac,
                max_object_frac=args.max_object_frac,
            )
            gt_j = jaccard(pred, gt_mask)
            gt_d = dice(pred, gt_mask)
            clean_j = jaccard(pred, clean_proxy)
            clean_d = dice(pred, clean_proxy)
            pred_area = float(pred.mean())
            row = {
                "image_id": sample.image_id,
                "variant": variant,
                "gt_jaccard": gt_j,
                "gt_dice": gt_d,
                "clean_jaccard": clean_j,
                "clean_dice": clean_d,
                "delta_gt_jaccard": gt_j - clean_gt_jaccard,
                "delta_gt_dice": gt_d - clean_gt_dice,
                "prediction_area_ratio": pred_area / clean_area,
                "abs_area_delta_vs_clean": abs(pred_area - clean_area),
                "centroid_shift_vs_clean": centroid_shift(pred, clean_proxy),
            }
            rows.append(row)
            if index < args.audit_limit:
                save_mask(pred, audit_dir / sample.image_id / f"{variant}_proxy.png")
        write_csv(rows, out_dir / "per_variant_proxy_metrics.partial.csv")
        partial_summary = summarize(rows)
        partial_summary.update(
            {
                "split": str(split_path),
                "selected_metrics": str(selected_metrics),
                "threshold_mode": args.threshold_mode,
                "max_side": args.max_side,
                "payload_prefix": payload[:32],
                "partial": True,
            }
        )
        with open(out_dir / "summary.partial.json", "w", encoding="utf-8") as handle:
            json.dump(partial_summary, handle, indent=2)
        write_progress(
            out_dir,
            processed=len({row["image_id"] for row in rows}),
            total=len(samples),
            current_image_id=sample.image_id,
        )

    write_csv(rows, out_dir / "per_variant_proxy_metrics.csv")
    summary = summarize(rows)
    summary.update(
        {
            "split": str(split_path),
            "selected_metrics": str(selected_metrics),
            "threshold_mode": args.threshold_mode,
            "max_side": args.max_side,
            "requested_device": args.device,
            "resolved_device": wrapper.config.device,
            "trustmark_model_type": wrapper.config.model_type,
            "trustmark_ecc_mode": wrapper.config.ecc_mode,
            "payload_prefix": payload[:32],
        }
    )
    with open(out_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    write_markdown(summary, out_dir, split_path, selected_metrics)
    write_progress(
        out_dir,
        processed=len({row["image_id"] for row in rows}),
        total=len(samples),
        current_image_id="complete",
        status="complete",
    )
    print(f"Wrote lesion proxy artifacts to {out_dir}", flush=True)


if __name__ == "__main__":
    main()
