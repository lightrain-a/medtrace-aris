#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.dataset import resolve_isic_sample
from src.lesionshield_trace.io_utils import load_mask_array


METRIC_COLUMNS = (
    "clean_decode_match",
    "roi_mse",
    "bg_mse",
    "roi_energy_fraction",
    "psnr",
    "ssim",
    "delta_gt_jaccard",
    "jaccard_drop",
    "clean_proxy_jaccard",
    "wall_time_s",
    "candidate_count",
    "candidate_eval_count",
    "candidate_hard_pass_count",
    "cpu_peak_rss_mb",
    "gpu_peak_allocated_mb",
    "gpu_peak_reserved_mb",
)

PLOT_VARIANT_ORDER = (
    "vanilla",
    "plain_mask_scaling",
    "ours",
    "lcdp_search",
    "lcdp_proxy_drop_0.001",
    "lcdp_proxy_drop_0.002",
    "lcdp_proxy_drop_0.005",
    "lcdp_proxy_drop_0.01",
)

VARIANT_LABELS = {
    "vanilla": "TrustMark",
    "plain_mask_scaling": "Plain mask",
    "ours": "Redistribution",
    "lcdp_search": "Decode-only LCDP",
    "lcdp_proxy_drop_0.001": "Proxy LCDP 0.001",
    "lcdp_proxy_drop_0.002": "Proxy LCDP 0.002",
    "lcdp_proxy_drop_0.005": "Proxy LCDP 0.005",
    "lcdp_proxy_drop_0.01": "Proxy LCDP 0.01",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build the proxy-aware LCDP scale-up package from run CSVs."
    )
    parser.add_argument("--run-dir", required=True, help="Directory containing per_variant_metrics.csv.")
    parser.add_argument(
        "--output-dir",
        default="",
        help="Package output directory. Defaults to <run-dir>/analysis_scaleup_package.",
    )
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="", help="Optional ISIC split path for qualitative mask overlays.")
    parser.add_argument("--primary-variant", default="lcdp_proxy_drop_0.005")
    parser.add_argument("--baseline-variant", default="plain_mask_scaling")
    parser.add_argument("--bootstrap-iters", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--audit-limit", type=int, default=4)
    return parser


def set_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif"],
            "axes.titlesize": 22,
            "axes.labelsize": 20,
            "xtick.labelsize": 18,
            "ytick.labelsize": 18,
            "legend.fontsize": 16,
            "lines.linewidth": 3.0,
            "lines.markersize": 8,
            "figure.dpi": 160,
            "savefig.dpi": 300,
            "axes.linewidth": 1.3,
        }
    )


def ordered_variants(variants: set[str]) -> list[str]:
    ordered = [variant for variant in PLOT_VARIANT_ORDER if variant in variants]
    ordered.extend(sorted(variants.difference(ordered)))
    return ordered


def read_summary(run_dir: Path) -> dict:
    summary_path = run_dir / "summary.json"
    if not summary_path.exists():
        return {}
    with open(summary_path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def attack_decode_columns(df: pd.DataFrame) -> list[str]:
    return [
        col
        for col in df.columns
        if col.endswith("_decode_match") and col != "clean_decode_match"
    ]


def metric_columns(df: pd.DataFrame) -> list[str]:
    cols = [col for col in METRIC_COLUMNS if col in df.columns]
    cols.extend(attack_decode_columns(df))
    return cols


def bootstrap_mean_ci(
    values: np.ndarray,
    rng: np.random.Generator,
    iters: int,
) -> tuple[float, float, float]:
    values = values.astype(float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return (float("nan"), float("nan"), float("nan"))
    if values.size == 1 or iters <= 0:
        mean = float(values.mean())
        return (mean, mean, mean)
    indices = rng.integers(0, values.size, size=(iters, values.size))
    means = values[indices].mean(axis=1)
    return (
        float(values.mean()),
        float(np.percentile(means, 2.5)),
        float(np.percentile(means, 97.5)),
    )


def bootstrap_variant_cis(
    df: pd.DataFrame,
    metrics: list[str],
    seed: int,
    iters: int,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    rng = np.random.default_rng(seed)
    for variant in ordered_variants(set(df["variant"].astype(str))):
        variant_df = df[df["variant"] == variant]
        for metric in metrics:
            mean, lo, hi = bootstrap_mean_ci(variant_df[metric].to_numpy(float), rng, iters)
            rows.append(
                {
                    "variant": variant,
                    "metric": metric,
                    "mean": mean,
                    "ci95_low": lo,
                    "ci95_high": hi,
                    "num_images": int(variant_df["image_id"].nunique()),
                }
            )
    return pd.DataFrame(rows)


def bootstrap_paired_diffs(
    df: pd.DataFrame,
    metrics: list[str],
    primary: str,
    baseline: str,
    seed: int,
    iters: int,
) -> pd.DataFrame:
    rng = np.random.default_rng(seed + 17)
    rows: list[dict[str, object]] = []
    for metric in metrics:
        pivot = df.pivot_table(index="image_id", columns="variant", values=metric, aggfunc="first")
        if primary not in pivot.columns or baseline not in pivot.columns:
            continue
        diff = (pivot[primary] - pivot[baseline]).dropna().to_numpy(float)
        mean, lo, hi = bootstrap_mean_ci(diff, rng, iters)
        rows.append(
            {
                "primary_variant": primary,
                "baseline_variant": baseline,
                "metric": metric,
                "mean_diff_primary_minus_baseline": mean,
                "ci95_low": lo,
                "ci95_high": hi,
                "num_paired_images": int(diff.size),
            }
        )
    return pd.DataFrame(rows)


def add_gate_label(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "selection_label" not in out.columns:
        out["selection_label"] = ""
    if "proxy_max_jaccard_drop" not in out.columns:
        out["proxy_max_jaccard_drop"] = np.nan
    labels = out["selection_label"].fillna("").astype(str)
    thresholds = out["proxy_max_jaccard_drop"]
    out["gate_label"] = np.where(
        labels.str.len() > 0,
        labels,
        np.where(thresholds.notna(), "proxy_drop_" + thresholds.astype(str), "decode_only"),
    )
    out["gate_label"] = out["gate_label"].replace({"": "decode_only", "nan": "decode_only"})
    return out


def build_candidate_ablation(candidate_df: pd.DataFrame) -> pd.DataFrame:
    if candidate_df.empty:
        return pd.DataFrame()
    df = add_gate_label(candidate_df)
    group_cols = [
        col
        for col in (
            "variant",
            "gate_label",
            "beta",
            "wm_strength",
            "bg_gain",
            "residual_cap",
            "texture_gain",
            "safe_bg_threshold",
            "boundary_gain",
        )
        if col in df.columns
    ]
    agg_cols = [
        col
        for col in (
            "hard_decode_pass",
            "clean_decode_match",
            "jpeg70_decode_match",
            "jpeg50_decode_match",
            "roi_mse",
            "bg_mse",
            "roi_energy_fraction",
            "delta_gt_jaccard",
            "jaccard_drop",
            "psnr",
            "ssim",
        )
        if col in df.columns
    ]
    grouped = df.groupby(group_cols, dropna=False)
    rows: list[dict[str, object]] = []
    for key, group in grouped:
        if not isinstance(key, tuple):
            key = (key,)
        row = {col: value for col, value in zip(group_cols, key)}
        row["candidate_rows"] = int(len(group))
        row["num_images"] = int(group["image_id"].nunique()) if "image_id" in group else 0
        for col in agg_cols:
            row[f"{col}_mean"] = float(group[col].astype(float).mean())
        rows.append(row)
    return pd.DataFrame(rows)


def build_component_manifest(candidate_df: pd.DataFrame) -> pd.DataFrame:
    attack_cols = attack_decode_columns(candidate_df) if not candidate_df.empty else []
    rows = [
        {
            "component": "binary lesion mask",
            "current_evidence": "covered indirectly by plain/soft mask scaling controls",
            "package_status": "needs explicit hard-binary ablation in next run",
        },
        {
            "component": "soft lesion mask",
            "current_evidence": "plain_mask_scaling candidates use the soft ROI map",
            "package_status": "available",
        },
        {
            "component": "texture/JND map",
            "current_evidence": "ours and LCDP candidates expose texture_gain",
            "package_status": "available when texture_gain has multiple values",
        },
        {
            "component": "decode gate",
            "current_evidence": "hard_decode_pass and attack decode columns are logged",
            "package_status": "available",
        },
        {
            "component": "proxy gate",
            "current_evidence": "proxy_max_jaccard_drop and gate_label are logged for proxy-aware runs",
            "package_status": "available" if "proxy_max_jaccard_drop" in candidate_df.columns else "missing",
        },
        {
            "component": "background compensation",
            "current_evidence": "bg_gain is logged for LCDP candidates",
            "package_status": "available when bg_gain has multiple values",
        },
        {
            "component": "residual cap",
            "current_evidence": "residual_cap is logged for LCDP candidates",
            "package_status": "available when residual_cap has multiple values",
        },
        {
            "component": "lesion-boundary guard ring",
            "current_evidence": "safe_bg_threshold and boundary_gain are logged for LCDP candidates",
            "package_status": "available when guard-ring parameters have multiple values"
            if {"safe_bg_threshold", "boundary_gain"}.issubset(candidate_df.columns)
            else "missing",
        },
        {
            "component": "broader attacks",
            "current_evidence": "decode columns appear for hard-gate and report-only attacks",
            "package_status": "available" if len(attack_cols) > 1 else "partial; rerun with JPEG/blur/resize/crop/noise suite",
        },
    ]
    return pd.DataFrame(rows)


def save_figure(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path.with_suffix(".png"), bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def plot_pareto(df: pd.DataFrame, out_dir: Path) -> None:
    attack_col = "jpeg70_decode_match" if "jpeg70_decode_match" in df.columns else "clean_decode_match"
    summary = df.groupby("variant", as_index=False).agg({"roi_mse": "mean", attack_col: "mean"})
    summary["variant"] = pd.Categorical(
        summary["variant"], categories=ordered_variants(set(summary["variant"].astype(str))), ordered=True
    )
    summary = summary.sort_values("variant")
    colors = plt.get_cmap("tab10")
    fig, ax = plt.subplots(figsize=(9.5, 6.8))
    for idx, row in enumerate(summary.itertuples(index=False)):
        label = VARIANT_LABELS.get(str(row.variant), str(row.variant))
        ax.scatter(row.roi_mse, getattr(row, attack_col), s=115, color=colors(idx % 10), label=label)
        ax.annotate(label, (row.roi_mse, getattr(row, attack_col)), xytext=(6, 5), textcoords="offset points", fontsize=13)
    ax.set_xlabel("Lesion ROI MSE")
    ax.set_ylabel(f"{attack_col.replace('_decode_match', '').upper()} decode rate")
    ax.set_title("ROI Distortion vs Decode Reliability")
    ax.grid(True, alpha=0.25)
    ax.set_ylim(-0.03, 1.03)
    save_figure(fig, out_dir / "plots" / "pareto_roi_decode")


def _jpeg_quality(col: str) -> int | None:
    match = re.match(r"jpeg(\d+)_decode_match", col)
    return int(match.group(1)) if match else None


def plot_robustness(df: pd.DataFrame, out_dir: Path) -> None:
    jpeg_cols = [col for col in attack_decode_columns(df) if _jpeg_quality(col) is not None]
    if not jpeg_cols:
        return
    jpeg_cols = sorted(jpeg_cols, key=lambda col: _jpeg_quality(col) or 0, reverse=True)
    variants = ordered_variants(set(df["variant"].astype(str)))
    colors = plt.get_cmap("tab10")
    fig, ax = plt.subplots(figsize=(10.5, 6.8))
    qualities = [_jpeg_quality(col) for col in jpeg_cols]
    for idx, variant in enumerate(variants):
        subset = df[df["variant"] == variant]
        values = [float(subset[col].mean()) for col in jpeg_cols]
        ax.plot(qualities, values, marker="o", color=colors(idx % 10), label=VARIANT_LABELS.get(variant, variant))
    ax.set_xlabel("JPEG quality")
    ax.set_ylabel("Decode rate")
    ax.set_title("JPEG Robustness Curve")
    ax.grid(True, alpha=0.25)
    ax.set_ylim(-0.03, 1.03)
    ax.legend(loc="best", frameon=True)
    save_figure(fig, out_dir / "plots" / "robustness_jpeg_curve")


def plot_boxplots(df: pd.DataFrame, out_dir: Path) -> None:
    variants = ordered_variants(set(df["variant"].astype(str)))
    labels = [VARIANT_LABELS.get(variant, variant) for variant in variants]
    metrics = ["roi_mse"]
    if "delta_gt_jaccard" in df.columns:
        metrics.append("delta_gt_jaccard")
    fig, axes = plt.subplots(1, len(metrics), figsize=(8.2 * len(metrics), 6.8))
    if len(metrics) == 1:
        axes = [axes]
    for ax, metric in zip(axes, metrics):
        values = [df[df["variant"] == variant][metric].astype(float).to_numpy() for variant in variants]
        ax.boxplot(values, tick_labels=labels, showfliers=False)
        ax.set_title(metric.replace("_", " ").title())
        ax.set_ylabel(metric)
        ax.tick_params(axis="x", rotation=25)
        ax.grid(True, axis="y", alpha=0.25)
    save_figure(fig, out_dir / "plots" / "roi_proxy_boxplots")


def plot_ablation_heatmap(ablation_df: pd.DataFrame, out_dir: Path, primary_gate: str) -> None:
    if ablation_df.empty or "hard_decode_pass_mean" not in ablation_df.columns:
        return
    df = ablation_df[ablation_df["variant"] == "lcdp_search"].copy()
    if df.empty:
        return
    if primary_gate in set(df["gate_label"].astype(str)):
        df = df[df["gate_label"] == primary_gate]
    elif "decode_only" in set(df["gate_label"].astype(str)):
        df = df[df["gate_label"] == "decode_only"]
    pivot = df.pivot_table(
        index="bg_gain",
        columns="residual_cap",
        values="hard_decode_pass_mean",
        aggfunc="mean",
    )
    if pivot.empty:
        return
    fig, ax = plt.subplots(figsize=(8.8, 6.8))
    im = ax.imshow(pivot.to_numpy(float), aspect="auto", origin="lower", vmin=0.0, vmax=1.0, cmap="viridis")
    ax.set_xticks(np.arange(len(pivot.columns)))
    ax.set_xticklabels([f"{value:g}" for value in pivot.columns])
    ax.set_yticks(np.arange(len(pivot.index)))
    ax.set_yticklabels([f"{value:g}" for value in pivot.index])
    ax.set_xlabel("Residual cap")
    ax.set_ylabel("Background gain")
    ax.set_title("Candidate Hard-Pass Rate")
    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label("Pass rate")
    save_figure(fig, out_dir / "plots" / "ablation_hard_pass_heatmap")


def load_image(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)


def resize_mask_to_image(mask: np.ndarray, image_shape: tuple[int, int]) -> np.ndarray:
    if mask.shape == image_shape:
        return mask.astype(bool)
    pil = Image.fromarray(mask.astype("uint8") * 255, mode="L")
    resized = pil.resize((image_shape[1], image_shape[0]), Image.Resampling.NEAREST)
    return np.asarray(resized, dtype=np.uint8) > 127


def load_resized_mask(data_root: Path, image_id: str, image_shape: tuple[int, int]) -> np.ndarray | None:
    try:
        sample = resolve_isic_sample(data_root, image_id)
        return resize_mask_to_image(load_mask_array(sample.mask_path).astype(bool), image_shape)
    except Exception:
        return None


def lesion_bbox(mask: np.ndarray, pad_frac: float = 0.25) -> tuple[int, int, int, int]:
    height, width = mask.shape
    ys, xs = np.where(mask)
    if ys.size == 0 or xs.size == 0:
        side = min(height, width)
        y0 = (height - side) // 2
        x0 = (width - side) // 2
        return y0, y0 + side, x0, x0 + side
    y0 = int(ys.min())
    y1 = int(ys.max()) + 1
    x0 = int(xs.min())
    x1 = int(xs.max()) + 1
    box_h = y1 - y0
    box_w = x1 - x0
    pad = max(12, int(round(max(box_h, box_w) * pad_frac)))
    center_y = (y0 + y1) // 2
    center_x = (x0 + x1) // 2
    side = min(max(box_h, box_w) + 2 * pad, height, width)
    y0 = max(0, min(height - side, center_y - side // 2))
    x0 = max(0, min(width - side, center_x - side // 2))
    return y0, y0 + side, x0, x0 + side


def plot_residual_grid(
    run_dir: Path,
    out_dir: Path,
    data_root: Path,
    split_path: Path | None,
    primary_variant: str,
    baseline_variant: str,
    audit_limit: int,
) -> None:
    audit_dir = run_dir / "audit"
    if not audit_dir.exists():
        return
    image_dirs = [path for path in sorted(audit_dir.iterdir()) if path.is_dir()]
    if not image_dirs:
        return
    variants = ["vanilla", baseline_variant, primary_variant]
    rows = []
    titles = ["Clean"]
    for variant in variants:
        titles.extend([f"{VARIANT_LABELS.get(variant, variant)} image", f"{VARIANT_LABELS.get(variant, variant)} residual"])
    for image_dir in image_dirs[:audit_limit]:
        clean_path = image_dir / "clean.png"
        if not clean_path.exists():
            continue
        row_items: list[tuple[str, np.ndarray, str]] = [("image", load_image(clean_path), image_dir.name)]
        clean = row_items[0][1]
        for variant in variants:
            variant_path = image_dir / f"{variant}.png"
            if not variant_path.exists():
                continue
            watermarked = load_image(variant_path)
            residual = np.abs(watermarked - clean).mean(axis=2)
            row_items.append(("image", watermarked, variant))
            row_items.append(("residual", residual, variant))
        if len(row_items) == len(titles):
            rows.append((image_dir.name, row_items))
    if not rows:
        return
    n_rows = len(rows)
    n_cols = len(titles)
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(3.0 * n_cols, 3.0 * n_rows), squeeze=False)
    max_residual = 1.0
    for _, row_items in rows:
        for kind, arr, _ in row_items:
            if kind == "residual":
                max_residual = max(max_residual, float(np.percentile(arr, 99)))
    for r_idx, (image_id, row_items) in enumerate(rows):
        mask = None
        if split_path is not None:
            mask = load_resized_mask(data_root, image_id, row_items[0][1].shape[:2])
        for c_idx, (kind, arr, _) in enumerate(row_items):
            ax = axes[r_idx, c_idx]
            if kind == "image":
                ax.imshow(np.clip(arr / 255.0, 0.0, 1.0))
            else:
                ax.imshow(arr, cmap="magma", vmin=0.0, vmax=max_residual)
            if mask is not None:
                ax.contour(mask.astype(float), levels=[0.5], colors="cyan", linewidths=1.2)
            ax.set_xticks([])
            ax.set_yticks([])
            if r_idx == 0:
                ax.set_title(titles[c_idx], fontsize=16)
            if c_idx == 0:
                ax.set_ylabel(image_id, fontsize=13)
    save_figure(fig, out_dir / "plots" / "residual_heatmap_grid")


def plot_residual_histograms(
    run_dir: Path,
    out_dir: Path,
    data_root: Path,
    primary_variant: str,
    baseline_variant: str,
    audit_limit: int,
) -> None:
    audit_dir = run_dir / "audit"
    if not audit_dir.exists():
        return
    variants = ["vanilla", baseline_variant, primary_variant]
    collected: dict[str, dict[str, list[np.ndarray]]] = {
        variant: {"roi": [], "background": []} for variant in variants
    }
    for image_dir in [path for path in sorted(audit_dir.iterdir()) if path.is_dir()][:audit_limit]:
        clean_path = image_dir / "clean.png"
        if not clean_path.exists():
            continue
        clean = load_image(clean_path)
        mask = load_resized_mask(data_root, image_dir.name, clean.shape[:2])
        if mask is None:
            continue
        bg_mask = ~mask
        for variant in variants:
            variant_path = image_dir / f"{variant}.png"
            if not variant_path.exists():
                continue
            watermarked = load_image(variant_path)
            residual = np.abs(watermarked - clean).mean(axis=2)
            if mask.any():
                collected[variant]["roi"].append(residual[mask])
            if bg_mask.any():
                collected[variant]["background"].append(residual[bg_mask])
    if not any(collected[variant]["roi"] for variant in variants):
        return
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.4), sharey=True)
    colors = plt.get_cmap("tab10")
    for idx, variant in enumerate(variants):
        label = VARIANT_LABELS.get(variant, variant)
        for ax, region in zip(axes, ("roi", "background")):
            values = np.concatenate(collected[variant][region]) if collected[variant][region] else np.array([])
            if values.size == 0:
                continue
            upper = max(1.0, float(np.percentile(values, 99.5)))
            ax.hist(
                np.clip(values, 0.0, upper),
                bins=60,
                range=(0.0, upper),
                density=True,
                histtype="step",
                linewidth=2.8,
                color=colors(idx % 10),
                label=label,
            )
    axes[0].set_title("Residual Magnitude Inside Lesion")
    axes[1].set_title("Residual Magnitude Outside Lesion")
    for ax in axes:
        ax.set_xlabel("Mean absolute residual (0-255)")
        ax.set_ylabel("Density")
        ax.grid(True, alpha=0.25)
        ax.legend(frameon=True)
    save_figure(fig, out_dir / "plots" / "residual_roi_bg_histograms")


def plot_boundary_zoom_panel(
    run_dir: Path,
    out_dir: Path,
    data_root: Path,
    primary_variant: str,
    baseline_variant: str,
    audit_limit: int,
) -> None:
    audit_dir = run_dir / "audit"
    if not audit_dir.exists():
        return
    image_dirs = [path for path in sorted(audit_dir.iterdir()) if path.is_dir()][:audit_limit]
    variants = ["clean", "vanilla", baseline_variant, primary_variant]
    titles = [
        "Clean Zoom",
        "TrustMark Zoom",
        f"{VARIANT_LABELS.get(baseline_variant, baseline_variant)} Zoom",
        f"{VARIANT_LABELS.get(primary_variant, primary_variant)} Zoom",
        "Primary Residual",
    ]
    rows: list[tuple[str, list[np.ndarray], np.ndarray | None, tuple[int, int, int, int]]] = []
    residual_max = 1.0
    for image_dir in image_dirs:
        clean_path = image_dir / "clean.png"
        primary_path = image_dir / f"{primary_variant}.png"
        if not clean_path.exists() or not primary_path.exists():
            continue
        clean = load_image(clean_path)
        mask = load_resized_mask(data_root, image_dir.name, clean.shape[:2])
        if mask is None:
            continue
        bbox = lesion_bbox(mask)
        images = [clean]
        complete = True
        for variant in variants[1:]:
            path = image_dir / f"{variant}.png"
            if not path.exists():
                complete = False
                break
            images.append(load_image(path))
        if not complete:
            continue
        residual = np.abs(images[-1] - clean).mean(axis=2)
        residual_max = max(residual_max, float(np.percentile(residual, 99)))
        rows.append((image_dir.name, [*images, residual], mask, bbox))
    if not rows:
        return
    n_rows = len(rows)
    n_cols = len(titles)
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(3.3 * n_cols, 3.2 * n_rows), squeeze=False)
    for r_idx, (image_id, arrays, mask, bbox) in enumerate(rows):
        y0, y1, x0, x1 = bbox
        mask_crop = mask[y0:y1, x0:x1] if mask is not None else None
        for c_idx, arr in enumerate(arrays):
            ax = axes[r_idx, c_idx]
            crop = arr[y0:y1, x0:x1]
            if c_idx == n_cols - 1:
                ax.imshow(crop, cmap="magma", vmin=0.0, vmax=residual_max)
            else:
                ax.imshow(np.clip(crop / 255.0, 0.0, 1.0))
            if mask_crop is not None:
                ax.contour(mask_crop.astype(float), levels=[0.5], colors="cyan", linewidths=1.3)
            ax.set_xticks([])
            ax.set_yticks([])
            if r_idx == 0:
                ax.set_title(titles[c_idx], fontsize=16)
            if c_idx == 0:
                ax.set_ylabel(image_id, fontsize=13)
    save_figure(fig, out_dir / "plots" / "lesion_boundary_zoom_panel")


def plot_attack_bars(df: pd.DataFrame, out_dir: Path) -> None:
    attack_cols = [col for col in attack_decode_columns(df) if _jpeg_quality(col) is None]
    if not attack_cols:
        return
    variants = ordered_variants(set(df["variant"].astype(str)))
    labels = [VARIANT_LABELS.get(variant, variant) for variant in variants]
    attacks = [col.replace("_decode_match", "") for col in attack_cols]
    x = np.arange(len(attacks))
    width = min(0.16, 0.78 / max(1, len(variants)))
    colors = plt.get_cmap("tab10")
    fig, ax = plt.subplots(figsize=(max(10.5, 1.1 * len(attacks)), 6.8))
    for idx, variant in enumerate(variants):
        group = df[df["variant"] == variant]
        values = [float(group[col].mean()) for col in attack_cols]
        ax.bar(
            x + (idx - (len(variants) - 1) / 2) * width,
            values,
            width=width,
            label=labels[idx],
            color=colors(idx % 10),
        )
    ax.set_xticks(x)
    ax.set_xticklabels(attacks, rotation=20, ha="right")
    ax.set_ylabel("Decode rate")
    ax.set_title("Non-JPEG Attack Decode Summary")
    ax.set_ylim(0.0, 1.03)
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(frameon=True)
    save_figure(fig, out_dir / "plots" / "robustness_attack_bars")


def write_markdown(
    out_dir: Path,
    run_dir: Path,
    summary: dict,
    ci_df: pd.DataFrame,
    diff_df: pd.DataFrame,
    component_df: pd.DataFrame,
    primary: str,
    baseline: str,
) -> None:
    key_metrics = [
        "jpeg70_decode_match",
        "clean_decode_match",
        "roi_mse",
        "bg_mse",
        "delta_gt_jaccard",
        "jaccard_drop",
        "wall_time_s",
        "gpu_peak_allocated_mb",
    ]
    lines = []
    for metric in key_metrics:
        row = diff_df[diff_df["metric"] == metric]
        if row.empty:
            continue
        item = row.iloc[0]
        lines.append(
            "| `{}` | {:+.6f} | {:+.6f} | {:+.6f} | {} |".format(
                metric,
                item["mean_diff_primary_minus_baseline"],
                item["ci95_low"],
                item["ci95_high"],
                int(item["num_paired_images"]),
            )
        )

    ci_lines = []
    for variant in ordered_variants(set(ci_df["variant"].astype(str))):
        for metric in ("jpeg70_decode_match", "clean_decode_match", "roi_mse", "delta_gt_jaccard"):
            row = ci_df[(ci_df["variant"] == variant) & (ci_df["metric"] == metric)]
            if row.empty:
                continue
            item = row.iloc[0]
            ci_lines.append(
                "| `{}` | `{}` | {:.6f} | {:.6f} | {:.6f} |".format(
                    variant,
                    metric,
                    item["mean"],
                    item["ci95_low"],
                    item["ci95_high"],
                )
            )

    component_lines = [
        f"| {row.component} | {row.package_status} | {row.current_evidence} |"
        for row in component_df.itertuples(index=False)
    ]
    plot_lines = [
        f"- `{path.relative_to(out_dir).as_posix()}`"
        for path in sorted((out_dir / "plots").glob("*.png"))
    ]
    split = summary.get("split", "unknown")
    text = f"""# Proxy-Aware LCDP Scale-Up Package

**Source run**: `{run_dir}`
**Split**: `{split}`
**Primary variant**: `{primary}`
**Baseline variant**: `{baseline}`

## Purpose

This package turns a proxy-aware LCDP run into paper-facing evidence artifacts: bootstrap confidence intervals, paired primary-vs-baseline deltas, ablation summaries, robustness curve inputs, runtime/memory fields when present, and qualitative residual panels.

## Paired Primary Minus Baseline

| Metric | Mean Diff | CI95 Low | CI95 High | Paired Images |
|---|---:|---:|---:|---:|
{chr(10).join(lines) if lines else '| n/a | n/a | n/a | n/a | n/a |'}

Positive decode differences are favorable. Negative `roi_mse`, `jaccard_drop`, and runtime differences are favorable.

## Selected Bootstrap CIs

| Variant | Metric | Mean | CI95 Low | CI95 High |
|---|---|---:|---:|---:|
{chr(10).join(ci_lines) if ci_lines else '| n/a | n/a | n/a | n/a | n/a |'}

## 2025-Literature Ablation Readiness

| Component | Package Status | Current Evidence |
|---|---|---|
{chr(10).join(component_lines)}

## Figure Artifacts

{chr(10).join(plot_lines) if plot_lines else '- n/a'}

Plots are generated only when the source run has the required columns or audit images.

## Machine-Readable Artifacts

- `bootstrap_variant_cis.csv`
- `paired_primary_vs_baseline_cis.csv`
- `candidate_ablation_summary.csv`
- `component_ablation_manifest.csv`
- `runtime_memory_profile.csv`
- `runtime_memory_profile.md`
- `robustness_curve_data.csv`
- `scaleup_manifest.json`
"""
    with open(out_dir / "PROXY_AWARE_SCALEUP_PACKAGE.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def write_runtime_profile(df: pd.DataFrame, out_dir: Path) -> None:
    cols = [
        col
        for col in (
            "wall_time_s",
            "candidate_count",
            "candidate_eval_count",
            "candidate_hard_pass_count",
            "cpu_peak_rss_mb",
            "gpu_peak_allocated_mb",
            "gpu_peak_reserved_mb",
        )
        if col in df.columns
    ]
    if not cols:
        pd.DataFrame(
            [
                {
                    "status": "missing",
                    "note": "Source run predates telemetry logging; rerun eval_lcdp_search.py to populate overhead fields.",
                }
            ]
        ).to_csv(out_dir / "runtime_memory_profile.csv", index=False)
        with open(out_dir / "runtime_memory_profile.md", "w", encoding="utf-8") as handle:
            handle.write(
                "# Runtime And Memory Profile\n\n"
                "Telemetry fields are missing because the source run predates "
                "`eval_lcdp_search.py` overhead logging.\n"
            )
        return
    agg = df.groupby("variant")[cols].agg(["mean", "std", "max"]).reset_index()
    agg.columns = ["_".join(col).rstrip("_") if isinstance(col, tuple) else str(col) for col in agg.columns]
    agg.to_csv(out_dir / "runtime_memory_profile.csv", index=False)
    lines = [
        "# Runtime And Memory Profile",
        "",
        "Telemetry is recorded per processed image by the evaluator and copied to each selected variant row. "
        "It measures the total per-image controller/evaluation cost, not a component-level profiler.",
        "",
        "| Variant | Wall Time Mean (s) | Candidates Mean | Hard-Pass Mean | CPU RSS Max (MB) | GPU Alloc Max (MB) | GPU Reserved Max (MB) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in agg.itertuples(index=False):
        variant = getattr(row, "variant")
        lines.append(
            "| `{}` | {:.3f} | {:.1f} | {:.1f} | {:.1f} | {:.1f} | {:.1f} |".format(
                variant,
                float(getattr(row, "wall_time_s_mean", float("nan"))),
                float(getattr(row, "candidate_count_mean", float("nan"))),
                float(getattr(row, "candidate_hard_pass_count_mean", float("nan"))),
                float(getattr(row, "cpu_peak_rss_mb_max", float("nan"))),
                float(getattr(row, "gpu_peak_allocated_mb_max", float("nan"))),
                float(getattr(row, "gpu_peak_reserved_mb_max", float("nan"))),
            )
        )
    with open(out_dir / "runtime_memory_profile.md", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def write_robustness_curve_data(df: pd.DataFrame, out_dir: Path) -> None:
    rows: list[dict[str, object]] = []
    for col in attack_decode_columns(df):
        for variant, group in df.groupby("variant"):
            rows.append(
                {
                    "variant": variant,
                    "attack": col.replace("_decode_match", ""),
                    "decode_rate": float(group[col].mean()),
                    "num_images": int(group["image_id"].nunique()),
                }
            )
    pd.DataFrame(rows).to_csv(out_dir / "robustness_curve_data.csv", index=False)


def write_manifest(out_dir: Path, run_dir: Path, summary: dict, primary: str, baseline: str) -> None:
    files = sorted(path.relative_to(out_dir).as_posix() for path in out_dir.rglob("*") if path.is_file())
    if "scaleup_manifest.json" not in files:
        files.append("scaleup_manifest.json")
    payload = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "source_run": str(run_dir),
        "split": summary.get("split", "unknown"),
        "primary_variant": primary,
        "baseline_variant": baseline,
        "artifacts": sorted(files),
        "paper_use": {
            "bootstrap_intervals": "bootstrap_variant_cis.csv and paired_primary_vs_baseline_cis.csv",
            "robustness": "robustness_curve_data.csv plus robustness plots",
            "invisibility": "residual heatmap grid, residual histograms, and lesion-boundary zoom panel",
            "overhead": "runtime_memory_profile.csv and runtime_memory_profile.md",
        },
    }
    with open(out_dir / "scaleup_manifest.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def main() -> None:
    args = build_parser().parse_args()
    set_plot_style()
    run_dir = Path(args.run_dir)
    out_dir = Path(args.output_dir) if args.output_dir else run_dir / "analysis_scaleup_package"
    out_dir.mkdir(parents=True, exist_ok=True)

    per_variant_path = run_dir / "per_variant_metrics.csv"
    if not per_variant_path.exists():
        raise FileNotFoundError(f"Missing per-variant metrics: {per_variant_path}")
    df = pd.read_csv(per_variant_path)
    summary = read_summary(run_dir)

    metrics = metric_columns(df)
    ci_df = bootstrap_variant_cis(df, metrics, seed=args.seed, iters=args.bootstrap_iters)
    diff_df = bootstrap_paired_diffs(
        df,
        metrics,
        primary=args.primary_variant,
        baseline=args.baseline_variant,
        seed=args.seed,
        iters=args.bootstrap_iters,
    )
    ci_df.to_csv(out_dir / "bootstrap_variant_cis.csv", index=False)
    diff_df.to_csv(out_dir / "paired_primary_vs_baseline_cis.csv", index=False)

    candidate_path = run_dir / "candidate_metrics.csv"
    candidate_df = pd.read_csv(candidate_path) if candidate_path.exists() else pd.DataFrame()
    ablation_df = build_candidate_ablation(candidate_df)
    ablation_df.to_csv(out_dir / "candidate_ablation_summary.csv", index=False)
    component_df = build_component_manifest(candidate_df)
    component_df.to_csv(out_dir / "component_ablation_manifest.csv", index=False)

    write_runtime_profile(df, out_dir)
    write_robustness_curve_data(df, out_dir)

    plot_pareto(df, out_dir)
    plot_robustness(df, out_dir)
    plot_attack_bars(df, out_dir)
    plot_boxplots(df, out_dir)
    primary_gate = args.primary_variant.replace("lcdp_", "")
    plot_ablation_heatmap(ablation_df, out_dir, primary_gate=primary_gate)

    split_path = Path(args.split) if args.split else None
    if split_path is None and summary.get("split"):
        split_path = Path(str(summary["split"]))
    plot_residual_grid(
        run_dir,
        out_dir,
        data_root=Path(args.data_root),
        split_path=split_path,
        primary_variant=args.primary_variant,
        baseline_variant=args.baseline_variant,
        audit_limit=args.audit_limit,
    )
    plot_residual_histograms(
        run_dir,
        out_dir,
        data_root=Path(args.data_root),
        primary_variant=args.primary_variant,
        baseline_variant=args.baseline_variant,
        audit_limit=args.audit_limit,
    )
    plot_boundary_zoom_panel(
        run_dir,
        out_dir,
        data_root=Path(args.data_root),
        primary_variant=args.primary_variant,
        baseline_variant=args.baseline_variant,
        audit_limit=args.audit_limit,
    )

    write_markdown(
        out_dir,
        run_dir,
        summary,
        ci_df,
        diff_df,
        component_df,
        primary=args.primary_variant,
        baseline=args.baseline_variant,
    )
    write_manifest(out_dir, run_dir, summary, primary=args.primary_variant, baseline=args.baseline_variant)
    print(f"Wrote scale-up package to {out_dir}")


if __name__ == "__main__":
    main()
