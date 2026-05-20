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
from typing import Iterable

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval_learned_segmenter_proxy import (
    TinyUNet,
    load_selected_points,
    regenerate_variant_images,
    resize_image_and_mask,
)
from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, save_image
from src.lesionshield_trace.trustmark_adapter import (
    TrustMarkConfig,
    TrustMarkWrapper,
    import_trustmark_from_repo,
    resolve_device,
)


VARIANT_LABELS = {
    "clean": "Original",
    "plain_mask_scaling": "Plain mask scaling",
    "lcdp_proxy_drop_0.005": "LCDP 0.005",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build Grad-CAM-style TinyUNet attention overlays for selected "
            "validation100 watermark outputs. This is diagnostic visualization only."
        )
    )
    parser.add_argument(
        "--source-run",
        default="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware",
        help="Completed LCDP search run containing per_variant_metrics.csv.",
    )
    parser.add_argument(
        "--checkpoint",
        default=(
            "/data/wyt/datasets/medtrace-aris/eval/learned_segmenter_proxy_validation100/"
            "checkpoints/tiny_unet_train384_size192_seed20260510.pt"
        ),
        help="Fixed T037 TinyUNet checkpoint.",
    )
    parser.add_argument(
        "--output-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/t029_gradcam_attention_validation100",
    )
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/validation100.txt")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument(
        "--trustmark-model-type",
        default="auto",
        choices=("auto", "B", "C", "P", "Q"),
        help=(
            "TrustMark variant for regenerating selected outputs. `auto` uses "
            "source summary metadata when present, otherwise the legacy P fallback."
        ),
    )
    parser.add_argument(
        "--trustmark-ecc-mode",
        default="auto",
        choices=("auto", "BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"),
        help="TrustMark ECC mode for regeneration. `auto` falls back to BCH_5.",
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="TinyUNet and TrustMark device. Default uses CUDA when available.",
    )
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--segmenter-size", type=int, default=0, help="0 means infer from checkpoint metadata.")
    parser.add_argument(
        "--variants",
        default="plain_mask_scaling,lcdp_proxy_drop_0.005",
        help="Comma-separated watermarked variants shown as rows. Original CAM columns are always included.",
    )
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument(
        "--target-source",
        choices=("gt", "pred"),
        default="gt",
        help="Scalar target for CAM: mean lesion logit over resized GT mask or predicted mask.",
    )
    parser.add_argument("--overlay-alpha", type=float, default=0.48)
    parser.add_argument("--dpi", type=int, default=240)
    return parser


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_progress(out_dir: Path, status: str, processed: int, total: int, current: str) -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "current_image_id": current,
        "updated_at": now_iso(),
    }
    if total:
        payload["fraction_complete"] = processed / total
    write_json(payload, out_dir / "progress.json")


def set_style(dpi: int) -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
            "font.size": 13,
            "axes.titlesize": 15,
            "axes.labelsize": 13,
            "figure.dpi": dpi,
            "savefig.dpi": dpi,
            "axes.linewidth": 0.8,
            "mathtext.fontset": "stix",
        }
    )


def infer_protocol(source_summary: dict, model_arg: str, ecc_arg: str) -> tuple[str, str, dict]:
    source_model = source_summary.get("trustmark_model_type")
    source_ecc = source_summary.get("trustmark_ecc_mode")
    inferred_legacy_model = False
    inferred_legacy_ecc = False
    if model_arg == "auto":
        if source_model:
            model_type = str(source_model)
        else:
            model_type = "P"
            inferred_legacy_model = True
    else:
        model_type = model_arg
    if ecc_arg == "auto":
        if source_ecc:
            ecc_mode = str(source_ecc)
        else:
            ecc_mode = "BCH_5"
            inferred_legacy_ecc = True
    else:
        ecc_mode = ecc_arg
    flags = {
        "source_summary_has_trustmark_model_type": bool(source_model),
        "source_summary_has_trustmark_ecc_mode": bool(source_ecc),
        "legacy_model_fallback_used": inferred_legacy_model,
        "legacy_ecc_fallback_used": inferred_legacy_ecc,
        "q_bch5_aligned": model_type == "Q" and ecc_mode == "BCH_5",
    }
    return model_type, ecc_mode, flags


def load_tiny_unet(checkpoint: Path, device: torch.device) -> tuple[TinyUNet, dict]:
    payload = torch.load(checkpoint, map_location=device)
    model = TinyUNet().to(device)
    state = payload["model"] if isinstance(payload, dict) and "model" in payload else payload
    model.load_state_dict(state)
    model.eval()
    metadata = payload.get("metadata", {}) if isinstance(payload, dict) else {}
    return model, metadata


def image_to_tensor(image: Image.Image, size: int, device: torch.device) -> torch.Tensor:
    resized = image.resize((size, size), Image.Resampling.BILINEAR)
    arr = np.asarray(resized, dtype=np.float32) / 255.0
    return torch.from_numpy(arr.transpose(2, 0, 1)[None]).float().to(device)


def mask_to_small(mask: np.ndarray, size: int) -> np.ndarray:
    img = Image.fromarray(mask.astype("uint8") * 255, mode="L")
    return np.asarray(img.resize((size, size), Image.Resampling.NEAREST), dtype=np.uint8) > 127


def forward_with_features(model: TinyUNet, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    e1 = model.enc1(x)
    e2 = model.enc2(model.pool(e1))
    e3 = model.enc3(model.pool(e2))
    mid = model.mid(model.pool(e3))
    d3 = model.up3(mid)
    d3 = model.dec3(torch.cat([d3, e3], dim=1))
    d2 = model.up2(d3)
    d2 = model.dec2(torch.cat([d2, e2], dim=1))
    d1 = model.up1(d2)
    features = model.dec1(torch.cat([d1, e1], dim=1))
    logits = model.out(features)
    return logits, features


def normalized_cam(cam: np.ndarray) -> np.ndarray:
    cam = np.nan_to_num(cam.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    cam -= float(cam.min())
    denom = float(cam.max())
    if denom <= 1e-8:
        return np.zeros_like(cam, dtype=np.float32)
    return cam / denom


def gradcam_for_image(
    model: TinyUNet,
    image: Image.Image,
    gt_mask: np.ndarray,
    device: torch.device,
    segmenter_size: int,
    target_source: str,
    threshold: float,
) -> dict[str, object]:
    model.zero_grad(set_to_none=True)
    x = image_to_tensor(image, segmenter_size, device)
    logits, features = forward_with_features(model, x)
    features.retain_grad()
    logits_2d = logits[0, 0]
    prob_2d = torch.sigmoid(logits_2d)
    gt_small = mask_to_small(gt_mask, segmenter_size)
    gt_target = torch.from_numpy(gt_small).to(device)
    if target_source == "pred":
        target_mask = prob_2d.detach() >= threshold
        if not bool(target_mask.any()):
            target_mask = gt_target
    else:
        target_mask = gt_target
    if bool(target_mask.any()):
        target = logits_2d[target_mask].mean()
    else:
        target = logits_2d.mean()
    target.backward()
    gradients = features.grad
    if gradients is None:
        raise RuntimeError("TinyUNet feature gradients were not retained.")
    weights = gradients.mean(dim=(2, 3), keepdim=True)
    cam_small = torch.relu((weights * features).sum(dim=1))[0].detach().cpu().numpy()
    cam_small = normalized_cam(cam_small)
    cam_img = Image.fromarray((cam_small * 255.0).clip(0, 255).astype("uint8"), mode="L")
    cam = np.asarray(cam_img.resize(image.size, Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    cam = normalized_cam(cam)
    prob_small = prob_2d.detach().cpu().numpy()
    pred_small = prob_small >= threshold
    return {
        "cam": cam,
        "cam_small": cam_small,
        "target_logit": float(target.detach().cpu().item()),
        "prob_gt_mean": float(prob_small[gt_small].mean()) if gt_small.any() else float(prob_small.mean()),
        "prob_bg_mean": float(prob_small[~gt_small].mean()) if (~gt_small).any() else float(prob_small.mean()),
        "pred_area_frac": float(pred_small.mean()),
        "target_mask_area_frac": float(target_mask.detach().float().mean().cpu().item()),
    }


def cam_to_gray_image(cam: np.ndarray) -> Image.Image:
    arr = (normalized_cam(cam) * 255.0).clip(0, 255).astype("uint8")
    return Image.fromarray(arr, mode="L").convert("RGB")


def cam_overlay(image: Image.Image, cam: np.ndarray, alpha: float) -> Image.Image:
    base = np.asarray(image.convert("RGB"), dtype=np.float32)
    colors = plt.get_cmap("magma")(normalized_cam(cam))[..., :3].astype(np.float32) * 255.0
    blended = np.clip((1.0 - alpha) * base + alpha * colors, 0, 255).astype("uint8")
    return Image.fromarray(blended, mode="RGB")


def cam_metrics(cam: np.ndarray, clean_cam: np.ndarray, gt_mask: np.ndarray) -> dict[str, float]:
    gt = gt_mask.astype(bool)
    bg = ~gt
    total = float(cam.sum())
    if total <= 1e-8:
        roi_fraction = 0.0
    else:
        roi_fraction = float(cam[gt].sum() / total) if gt.any() else 0.0
    flat = cam.reshape(-1)
    clean_flat = clean_cam.reshape(-1)
    if float(flat.std()) <= 1e-8 or float(clean_flat.std()) <= 1e-8:
        corr = 0.0
    else:
        corr = float(np.corrcoef(flat, clean_flat)[0, 1])
    return {
        "cam_roi_mean": float(cam[gt].mean()) if gt.any() else 0.0,
        "cam_bg_mean": float(cam[bg].mean()) if bg.any() else 0.0,
        "cam_roi_fraction": roi_fraction,
        "cam_mae_vs_clean": float(np.abs(cam - clean_cam).mean()),
        "cam_corr_vs_clean": corr,
    }


def mean(values: Iterable[float]) -> float:
    values = list(values)
    return float(statistics.fmean(values)) if values else 0.0


def build_grid(rows: list[dict], out_dir: Path, dpi: int) -> None:
    if not rows:
        raise RuntimeError("No rows available for Grad-CAM grid.")
    columns = [
        "Selected Image",
        "Selected CAM",
        "Selected Overlay",
        "Original CAM",
        "Original Overlay",
    ]
    nrows = len(rows)
    fig_width = 15.0
    fig_height = max(4.5, 2.25 * nrows + 0.7)
    fig, axes = plt.subplots(nrows, len(columns), figsize=(fig_width, fig_height), squeeze=False)
    for col, title in enumerate(columns):
        axes[0, col].set_title(title, pad=10, fontweight="bold")
    for row_idx, row in enumerate(rows):
        images = [
            row["variant_image"],
            row["variant_cam_image"],
            row["variant_overlay"],
            row["clean_cam_image"],
            row["clean_overlay"],
        ]
        for col_idx, item in enumerate(images):
            ax = axes[row_idx, col_idx]
            ax.imshow(item)
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_visible(False)
        label = f"{row['image_id']}\n{row['variant_label']}"
        axes[row_idx, 0].set_ylabel(label, rotation=0, ha="right", va="center", labelpad=58, fontsize=11)
    fig.suptitle(
        "TinyUNet Grad-CAM-Style Attention: Validation100 Legacy Selected Outputs",
        y=0.998,
        fontsize=18,
        fontweight="bold",
    )
    fig.text(
        0.5,
        0.004,
        "Diagnostic visualization only. Original CAM/overlay columns use the clean image; selected columns use regenerated watermarked outputs.",
        ha="center",
        va="bottom",
        fontsize=12,
    )
    fig.tight_layout(rect=(0.06, 0.02, 1.0, 0.985), h_pad=0.5, w_pad=0.2)
    fig.savefig(out_dir / "gradcam_attention_grid.png", bbox_inches="tight", dpi=dpi)
    fig.savefig(out_dir / "gradcam_attention_grid.pdf", bbox_inches="tight")
    plt.close(fig)


def write_notes(out_dir: Path, summary: dict, manifest: dict) -> None:
    variant_rows = []
    for variant, item in summary.get("variants", {}).items():
        variant_rows.append(
            "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                variant,
                float(item.get("cam_roi_fraction_mean", 0.0)),
                float(item.get("cam_mae_vs_clean_mean", 0.0)),
                float(item.get("cam_corr_vs_clean_mean", 0.0)),
                float(item.get("prob_gt_mean_mean", 0.0)),
            )
        )
    protocol = manifest["regeneration_protocol"]
    text = f"""# T029 Grad-CAM-Style Diagnostic Attention

**Generated**: `{manifest["generated_at"]}`
**Output directory**: `{out_dir}`
**Source run**: `{manifest["source_run"]}`
**Checkpoint**: `{manifest["checkpoint"]}`

## Purpose

This artifact visualizes attention-like regions from the fixed `T037` TinyUNet segmenter on original and selected validation100 watermark outputs. It is a diagnostic visualization only.

## Protocol Boundary

- Regenerated selected outputs with TrustMark `{protocol["trustmark_model_type"]}` and `{protocol["trustmark_ecc_mode"]}`.
- Legacy fallback used for missing source-run protocol metadata: `{protocol["legacy_model_fallback_used"] or protocol["legacy_ecc_fallback_used"]}`.
- Q+BCH5 aligned: `{protocol["q_bch5_aligned"]}`.

The completed validation100 source run is legacy/implicit-model evidence unless regenerated under explicit `Q+BCH_5`. These CAM panels must not be used as clinical preservation, diagnostic safety, or final fair baseline evidence.

## Summary

Grad-CAM target: mean TinyUNet lesion logit over the resized `{manifest["target_source"]}` mask.

| Variant | CAM ROI Fraction | CAM MAE vs Original | CAM Corr vs Original | Mean Prob in GT |
|---|---:|---:|---:|---:|
{chr(10).join(variant_rows)}

## Artifacts

- `gradcam_attention_grid.png`
- `gradcam_attention_grid.pdf`
- `cam_metrics.csv`
- `summary.json`
- `manifest.json`
- `audit/<image_id>/`
"""
    (out_dir / "diagnostic_proxy_notes.md").write_text(text, encoding="utf-8")


def main() -> None:
    args = build_parser().parse_args()
    set_style(args.dpi)
    source_run = Path(args.source_run)
    checkpoint = Path(args.checkpoint)
    out_dir = Path(args.output_dir)
    if source_run.resolve() == out_dir.resolve():
        raise SystemExit("Refusing to write T029 outputs into the source validation100 directory.")
    selected_metrics = source_run / "per_variant_metrics.csv"
    if not selected_metrics.exists():
        raise FileNotFoundError(f"Missing selected metrics: {selected_metrics}")
    if not checkpoint.exists():
        raise FileNotFoundError(f"Missing TinyUNet checkpoint: {checkpoint}")
    out_dir.mkdir(parents=True, exist_ok=True)
    write_progress(out_dir, "starting", 0, 0, "initializing")

    source_summary = read_json(source_run / "summary.json")
    source_progress = read_json(source_run / "progress.json")
    model_type, ecc_mode, protocol_flags = infer_protocol(
        source_summary,
        args.trustmark_model_type,
        args.trustmark_ecc_mode,
    )
    device = torch.device(resolve_device(args.device))
    model, checkpoint_metadata = load_tiny_unet(checkpoint, device)
    segmenter_size = args.segmenter_size or int(checkpoint_metadata.get("segmenter_size", 192))
    threshold = float(checkpoint_metadata.get("threshold", 0.5))
    row_variants = parse_name_list(args.variants)
    variants_for_regen = tuple(dict.fromkeys(("clean", *row_variants)))
    selected_points = load_selected_points(selected_metrics)

    tm_module = import_trustmark_from_repo(ROOT / args.trustmark_repo)
    wrapper = TrustMarkWrapper(
        tm_module,
        TrustMarkConfig(
            model_type=model_type,
            ecc_mode=ecc_mode,
            device=str(device),
            load_remover=False,
        ),
    )
    payload = wrapper.payload_bits(seed=args.payload_seed)

    samples = []
    for sample in iter_isic_samples(args.data_root, args.split):
        if len(samples) >= args.limit:
            break
        if all((sample.image_id, variant) in selected_points for variant in row_variants):
            samples.append(sample)
    if not samples:
        raise RuntimeError("No split samples had selected metrics for all requested variants.")

    metrics_rows: list[dict] = []
    grid_rows: list[dict] = []
    audit_dir = out_dir / "audit"
    start = time.perf_counter()
    for index, sample in enumerate(samples):
        print(f"[{index + 1}/{len(samples)}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        gt_mask = load_mask_array(sample.mask_path).astype(bool)
        image, gt_mask = resize_image_and_mask(image, gt_mask, args.max_side)
        variant_images = regenerate_variant_images(
            image,
            gt_mask,
            payload,
            wrapper,
            selected_points,
            sample.image_id,
            variants_for_regen,
        )
        clean_cam_info = gradcam_for_image(
            model,
            variant_images["clean"],
            gt_mask,
            device,
            segmenter_size,
            args.target_source,
            threshold,
        )
        clean_cam = clean_cam_info["cam"]
        assert isinstance(clean_cam, np.ndarray)
        clean_cam_image = cam_to_gray_image(clean_cam)
        clean_overlay = cam_overlay(variant_images["clean"], clean_cam, args.overlay_alpha)
        sample_dir = audit_dir / sample.image_id
        save_image(variant_images["clean"], sample_dir / "clean.png")
        clean_cam_image.save(sample_dir / "clean_cam.png")
        clean_overlay.save(sample_dir / "clean_overlay.png")

        clean_metric = {
            "image_id": sample.image_id,
            "variant": "clean",
            "variant_label": VARIANT_LABELS["clean"],
            **cam_metrics(clean_cam, clean_cam, gt_mask),
            "target_logit": float(clean_cam_info["target_logit"]),
            "prob_gt_mean": float(clean_cam_info["prob_gt_mean"]),
            "prob_bg_mean": float(clean_cam_info["prob_bg_mean"]),
            "pred_area_frac": float(clean_cam_info["pred_area_frac"]),
            "target_mask_area_frac": float(clean_cam_info["target_mask_area_frac"]),
            "wall_time_s_total": time.perf_counter() - start,
        }
        metrics_rows.append(clean_metric)

        for variant in row_variants:
            cam_info = gradcam_for_image(
                model,
                variant_images[variant],
                gt_mask,
                device,
                segmenter_size,
                args.target_source,
                threshold,
            )
            cam = cam_info["cam"]
            assert isinstance(cam, np.ndarray)
            cam_image = cam_to_gray_image(cam)
            overlay = cam_overlay(variant_images[variant], cam, args.overlay_alpha)
            save_image(variant_images[variant], sample_dir / f"{variant}.png")
            cam_image.save(sample_dir / f"{variant}_cam.png")
            overlay.save(sample_dir / f"{variant}_overlay.png")
            row = {
                "image_id": sample.image_id,
                "variant": variant,
                "variant_label": VARIANT_LABELS.get(variant, variant),
                **cam_metrics(cam, clean_cam, gt_mask),
                "target_logit": float(cam_info["target_logit"]),
                "prob_gt_mean": float(cam_info["prob_gt_mean"]),
                "prob_bg_mean": float(cam_info["prob_bg_mean"]),
                "pred_area_frac": float(cam_info["pred_area_frac"]),
                "target_mask_area_frac": float(cam_info["target_mask_area_frac"]),
                "wall_time_s_total": time.perf_counter() - start,
            }
            metrics_rows.append(row)
            grid_rows.append(
                {
                    "image_id": sample.image_id,
                    "variant": variant,
                    "variant_label": VARIANT_LABELS.get(variant, variant),
                    "variant_image": variant_images[variant],
                    "variant_cam_image": cam_image,
                    "variant_overlay": overlay,
                    "clean_cam_image": clean_cam_image,
                    "clean_overlay": clean_overlay,
                }
            )
        write_csv(metrics_rows, out_dir / "cam_metrics.partial.csv")
        write_progress(out_dir, "running", index + 1, len(samples), sample.image_id)

    write_csv(metrics_rows, out_dir / "cam_metrics.csv")
    build_grid(grid_rows, out_dir, args.dpi)

    summary_variants: dict[str, dict[str, float]] = {}
    for variant in row_variants:
        rows = [row for row in metrics_rows if row["variant"] == variant]
        summary_variants[variant] = {
            "num_images": float(len(rows)),
            "cam_roi_fraction_mean": mean(float(row["cam_roi_fraction"]) for row in rows),
            "cam_roi_mean_mean": mean(float(row["cam_roi_mean"]) for row in rows),
            "cam_bg_mean_mean": mean(float(row["cam_bg_mean"]) for row in rows),
            "cam_mae_vs_clean_mean": mean(float(row["cam_mae_vs_clean"]) for row in rows),
            "cam_corr_vs_clean_mean": mean(float(row["cam_corr_vs_clean"]) for row in rows),
            "prob_gt_mean_mean": mean(float(row["prob_gt_mean"]) for row in rows),
            "pred_area_frac_mean": mean(float(row["pred_area_frac"]) for row in rows),
        }
    summary = {
        "generated_at": now_iso(),
        "num_images": len(samples),
        "row_variants": list(row_variants),
        "variants": summary_variants,
        "interpretation_flags": {
            "gradcam_style_visualization": True,
            "fixed_t037_tiny_unet_proxy": True,
            "not_clinically_validated": True,
            "not_diagnostic_safety_evidence": True,
            "source_validation100_is_legacy_unless_q_bch5": not protocol_flags["q_bch5_aligned"],
        },
    }
    manifest = {
        "generated_at": summary["generated_at"],
        "source_run": str(source_run),
        "selected_metrics": str(selected_metrics),
        "checkpoint": str(checkpoint),
        "output_dir": str(out_dir),
        "data_root": str(args.data_root),
        "split": str(args.split),
        "limit": args.limit,
        "processed_image_ids": [sample.image_id for sample in samples],
        "requested_device": args.device,
        "resolved_device": str(device),
        "segmenter_size": segmenter_size,
        "segmenter_threshold": threshold,
        "target_source": args.target_source,
        "source_progress": source_progress,
        "checkpoint_metadata": checkpoint_metadata,
        "regeneration_protocol": {
            "trustmark_model_type": wrapper.config.model_type,
            "trustmark_ecc_mode": wrapper.config.ecc_mode,
            "payload_seed": args.payload_seed,
            "payload_prefix": payload[:32],
            **protocol_flags,
        },
        "claim_boundary": (
            "Diagnostic visualization only; do not claim clinical preservation, "
            "diagnostic safety, or final fair Q+BCH5 baseline evidence from this artifact."
        ),
        "artifacts": [
            "gradcam_attention_grid.png",
            "gradcam_attention_grid.pdf",
            "cam_metrics.csv",
            "summary.json",
            "manifest.json",
            "diagnostic_proxy_notes.md",
            "audit/",
        ],
    }
    write_json(summary, out_dir / "summary.json")
    write_json(manifest, out_dir / "manifest.json")
    write_notes(out_dir, summary, manifest)
    write_progress(out_dir, "complete", len(samples), len(samples), "complete")
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
