#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import shutil
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


VARIANT_LABELS = {
    "vanilla": "TrustMark",
    "plain_mask_scaling": "Plain mask",
    "ours": "Redistribution",
    "lcdp_proxy_drop_0.001": "LCDP 0.001",
    "lcdp_proxy_drop_0.002": "LCDP 0.002",
    "lcdp_proxy_drop_0.005": "LCDP 0.005",
    "lcdp_proxy_drop_0.01": "LCDP 0.01",
}

VARIANT_ORDER = [
    "vanilla",
    "plain_mask_scaling",
    "ours",
    "lcdp_proxy_drop_0.001",
    "lcdp_proxy_drop_0.002",
    "lcdp_proxy_drop_0.005",
    "lcdp_proxy_drop_0.01",
]

COLORS = {
    "vanilla": "#4b5563",
    "plain_mask_scaling": "#2563eb",
    "ours": "#9333ea",
    "lcdp_proxy_drop_0.001": "#16a34a",
    "lcdp_proxy_drop_0.002": "#059669",
    "lcdp_proxy_drop_0.005": "#d97706",
    "lcdp_proxy_drop_0.01": "#dc2626",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build paper-facing figure and exact-table package for T022.")
    parser.add_argument(
        "--run-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware",
    )
    parser.add_argument(
        "--validation-package",
        default="/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package",
    )
    parser.add_argument(
        "--t021-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/t021_bounded_ablation_summary",
    )
    parser.add_argument(
        "--learned-proxy-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/learned_segmenter_proxy_validation100",
    )
    parser.add_argument(
        "--output-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/paper_figures_validation100",
    )
    return parser


def set_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
            "font.size": 13,
            "axes.titlesize": 17,
            "axes.labelsize": 15,
            "xtick.labelsize": 12,
            "ytick.labelsize": 12,
            "legend.fontsize": 11,
            "figure.dpi": 160,
            "savefig.dpi": 300,
            "axes.linewidth": 1.1,
            "mathtext.fontset": "stix",
        }
    )


def save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path.with_suffix(".png"), bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def markdown_table(df: pd.DataFrame, path: Path, float_fmt: str = ".4f") -> None:
    def fmt(value: object) -> str:
        if isinstance(value, float):
            return f"{value:{float_fmt}}"
        return str(value)

    lines = ["| " + " | ".join(df.columns) + " |", "| " + " | ".join(["---"] * len(df.columns)) + " |"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(fmt(row[col]) for col in df.columns) + " |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def ordered(df: pd.DataFrame, column: str = "variant") -> pd.DataFrame:
    out = df.copy()
    out[column] = pd.Categorical(out[column].astype(str), categories=VARIANT_ORDER, ordered=True)
    return out.sort_values(column)


def selected_summary(per_variant: pd.DataFrame) -> pd.DataFrame:
    metrics = {
        "clean_decode_match": "clean_decode",
        "jpeg70_decode_match": "jpeg70_decode",
        "roi_mse": "roi_mse",
        "bg_mse": "bg_mse",
        "psnr": "psnr",
        "jaccard_drop": "jaccard_drop",
        "clean_proxy_jaccard": "clean_proxy_jaccard",
        "candidate_count": "candidate_count",
        "candidate_hard_pass_count": "candidate_hard_pass_count",
    }
    rows = []
    for variant in VARIANT_ORDER:
        group = per_variant[per_variant["variant"].astype(str) == variant]
        if group.empty:
            continue
        row = {"variant": variant, "label": VARIANT_LABELS.get(variant, variant), "num_images": group["image_id"].nunique()}
        for col, out_col in metrics.items():
            if col in group:
                row[out_col] = float(group[col].astype(float).mean())
        rows.append(row)
    return pd.DataFrame(rows)


def plot_boundary_bubble(table: pd.DataFrame, out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.4, 5.2))
    for _, row in table.iterrows():
        variant = str(row["variant"])
        clean = float(row.get("clean_decode", 0.0))
        size = 110 + 520 * clean
        ax.scatter(
            row["roi_mse"],
            row["jpeg70_decode"],
            s=size,
            color=COLORS.get(variant, "#111827"),
            alpha=0.78,
            edgecolor="white",
            linewidth=1.1,
            label=row["label"],
        )
        ax.annotate(str(row["label"]), (row["roi_mse"], row["jpeg70_decode"]), xytext=(5, 5), textcoords="offset points")
    ax.set_xlabel("Lesion ROI MSE (lower is better)")
    ax.set_ylabel("JPEG70 decode rate (higher is better)")
    ax.set_title("Validation100 Operating Points")
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.35)
    ax.set_ylim(-0.03, 1.03)
    ax.text(0.01, -0.18, "Bubble area encodes clean decode rate. Exact values are in the companion table.", transform=ax.transAxes, fontsize=10)
    save(fig, out_dir / "fig_main_boundary_bubble")


def plot_robustness_curve(robust: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    jpeg = robust[robust["attack"].astype(str).str.startswith("jpeg")].copy()
    jpeg["quality"] = jpeg["attack"].astype(str).str.replace("jpeg", "", regex=False).astype(int)
    keep = ["vanilla", "plain_mask_scaling", "lcdp_proxy_drop_0.005", "lcdp_proxy_drop_0.01"]
    jpeg = jpeg[jpeg["variant"].isin(keep)]
    fig, ax = plt.subplots(figsize=(7.4, 5.2))
    for variant in keep:
        group = jpeg[jpeg["variant"] == variant].sort_values("quality", ascending=False)
        if group.empty:
            continue
        ax.plot(group["quality"], group["decode_rate"], marker="o", label=VARIANT_LABELS.get(variant, variant), color=COLORS.get(variant))
    ax.set_xlabel("JPEG quality")
    ax.set_ylabel("Decode rate")
    ax.set_title("JPEG Robustness Curve")
    ax.set_ylim(-0.03, 1.03)
    ax.invert_xaxis()
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.35)
    ax.legend(frameon=False)
    save(fig, out_dir / "fig_main_jpeg_robustness_curve")
    return jpeg.sort_values(["variant", "quality"], ascending=[True, False])


def plot_tradeoff_boxes(per_variant: pd.DataFrame, learned: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    keep = ["plain_mask_scaling", "lcdp_proxy_drop_0.005"]
    df = per_variant[per_variant["variant"].isin(keep)].copy()
    learned_keep = learned[learned["variant"].isin(keep)].copy() if not learned.empty else pd.DataFrame()
    fig, axes = plt.subplots(1, 3, figsize=(12.0, 4.4))
    specs = [
        ("roi_mse", "ROI MSE"),
        ("jaccard_drop", "Deterministic proxy drop"),
    ]
    labels = [VARIANT_LABELS[v] for v in keep]
    for ax, (metric, title) in zip(axes[:2], specs):
        values = [df[df["variant"] == variant][metric].astype(float).to_numpy() for variant in keep]
        ax.boxplot(values, tick_labels=labels, showfliers=False)
        ax.set_title(title)
        ax.grid(True, axis="y", linestyle="--", linewidth=0.5, alpha=0.3)
    if not learned_keep.empty:
        values = [learned_keep[learned_keep["variant"] == variant]["clean_iou"].astype(float).to_numpy() for variant in keep]
        axes[2].boxplot(values, tick_labels=labels, showfliers=False)
        axes[2].set_title("Learned segmenter IoU vs clean")
    else:
        axes[2].axis("off")
    for ax in axes:
        ax.tick_params(axis="x", rotation=18)
    save(fig, out_dir / "fig_main_roi_proxy_boxes")

    rows = []
    for variant in keep:
        group = df[df["variant"] == variant]
        row = {
            "variant": variant,
            "label": VARIANT_LABELS[variant],
            "roi_mse_mean": float(group["roi_mse"].mean()),
            "roi_mse_median": float(group["roi_mse"].median()),
            "jaccard_drop_mean": float(group["jaccard_drop"].mean()),
            "jaccard_drop_median": float(group["jaccard_drop"].median()),
        }
        if not learned_keep.empty:
            lg = learned_keep[learned_keep["variant"] == variant]
            row["learned_clean_iou_mean"] = float(lg["clean_iou"].mean())
            row["learned_clean_iou_median"] = float(lg["clean_iou"].median())
        rows.append(row)
    return pd.DataFrame(rows)


def plot_candidate_surface(surface: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    df = surface[surface["axis"] == "background_gain"].copy()
    df = df[df["gate_label"].astype(str) == "proxy_drop_0.005"]
    if df.empty:
        return df
    fig, ax = plt.subplots(figsize=(7.4, 5.2))
    sizes = 120 + 480 * df["clean_decode_match_mean"].astype(float)
    scatter = ax.scatter(
        df["roi_mse_mean"],
        df["jpeg70_decode_match_mean"],
        s=sizes,
        c=df["bg_gain"].astype(float),
        cmap="viridis",
        alpha=0.78,
        edgecolor="white",
        linewidth=1.0,
    )
    for _, row in df.iterrows():
        ax.annotate(f"bg {row['bg_gain']:g}", (row["roi_mse_mean"], row["jpeg70_decode_match_mean"]), xytext=(5, 4), textcoords="offset points", fontsize=10)
    ax.set_xlabel("Mean ROI MSE")
    ax.set_ylabel("Mean JPEG70 decode")
    ax.set_title("Candidate Surface: Background Gain")
    ax.set_ylim(-0.03, 1.03)
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.35)
    cbar = fig.colorbar(scatter, ax=ax)
    cbar.set_label("Background gain")
    ax.text(0.01, -0.18, "Bubble area encodes clean decode. Exact values are in the companion table.", transform=ax.transAxes, fontsize=10)
    save(fig, out_dir / "fig_appendix_candidate_surface_bubble")
    return df


def plot_runtime(runtime: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    keep = ["vanilla", "plain_mask_scaling", "lcdp_proxy_drop_0.005"]
    df = runtime[runtime["variant"].isin(keep)].copy()
    df = ordered(df)
    labels = [VARIANT_LABELS.get(str(v), str(v)) for v in df["variant"].astype(str)]
    fig, ax1 = plt.subplots(figsize=(7.2, 4.8))
    x = np.arange(len(df))
    ax1.bar(x - 0.18, df["wall_time_s_mean"], width=0.36, color="#2563eb", label="Wall time (s)")
    ax1.set_ylabel("Wall time per image (s)")
    ax2 = ax1.twinx()
    ax2.bar(x + 0.18, df["candidate_eval_count_mean"], width=0.36, color="#d97706", label="Candidates evaluated")
    ax2.set_ylabel("Candidate evaluations")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=15, ha="right")
    ax1.set_title("Runtime And Candidate Count")
    ax1.grid(True, axis="y", linestyle="--", linewidth=0.5, alpha=0.3)
    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(handles1 + handles2, labels1 + labels2, frameon=False, loc="upper left")
    save(fig, out_dir / "fig_appendix_runtime_candidate_count")
    return df


def copy_existing_plots(validation_package: Path, out_dir: Path) -> list[str]:
    copied: list[str] = []
    mapping = {
        "residual_heatmap_grid": "fig_main_residual_heatmap_grid",
        "lesion_boundary_zoom_panel": "fig_main_lesion_boundary_zoom_panel",
        "residual_roi_bg_histograms": "fig_appendix_residual_roi_bg_histograms",
        "ablation_hard_pass_heatmap": "fig_appendix_ablation_heatmap",
    }
    plots_dir = validation_package / "plots"
    for src_stem, dst_stem in mapping.items():
        for suffix in (".png", ".pdf"):
            src = plots_dir / f"{src_stem}{suffix}"
            if src.exists():
                dst = out_dir / f"{dst_stem}{suffix}"
                shutil.copy2(src, dst)
                copied.append(dst.name)
    return copied


def main() -> None:
    args = build_parser().parse_args()
    set_style()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    run_dir = Path(args.run_dir)
    validation_package = Path(args.validation_package)
    t021_dir = Path(args.t021_dir)
    learned_dir = Path(args.learned_proxy_dir)

    per_variant = read_csv(run_dir / "per_variant_metrics.csv")
    robust = read_csv(validation_package / "robustness_curve_data.csv")
    runtime = read_csv(validation_package / "runtime_memory_profile.csv")
    paired_ci = read_csv(validation_package / "paired_primary_vs_baseline_cis.csv")
    surface = read_csv(t021_dir / "t021_candidate_surface_summary.csv")
    proxy_threshold = read_csv(t021_dir / "t021_proxy_threshold_summary.csv")
    hard_binary = read_csv(t021_dir / "t021_hard_binary_summary.csv")
    learned = read_csv(learned_dir / "per_variant_learned_segmenter_metrics.csv")

    selected = selected_summary(per_variant)
    selected.to_csv(out_dir / "table_main_boundary_exact.csv", index=False)
    markdown_table(selected[["label", "clean_decode", "jpeg70_decode", "roi_mse", "bg_mse", "psnr", "jaccard_drop"]], out_dir / "table_main_boundary_exact.md")
    plot_boundary_bubble(selected, out_dir)

    jpeg = plot_robustness_curve(robust, out_dir)
    jpeg.to_csv(out_dir / "table_main_jpeg_robustness_exact.csv", index=False)
    markdown_table(jpeg[["variant", "attack", "decode_rate", "num_images"]], out_dir / "table_main_jpeg_robustness_exact.md")

    tradeoff = plot_tradeoff_boxes(per_variant, learned, out_dir)
    tradeoff.to_csv(out_dir / "table_main_roi_proxy_distribution.csv", index=False)
    markdown_table(tradeoff, out_dir / "table_main_roi_proxy_distribution.md")

    candidate_surface = plot_candidate_surface(surface, out_dir)
    if not candidate_surface.empty:
        candidate_surface.to_csv(out_dir / "table_appendix_candidate_surface_exact.csv", index=False)
        markdown_table(candidate_surface, out_dir / "table_appendix_candidate_surface_exact.md")

    runtime_table = plot_runtime(runtime, out_dir)
    runtime_table.to_csv(out_dir / "table_appendix_runtime_candidate_count.csv", index=False)
    markdown_table(runtime_table, out_dir / "table_appendix_runtime_candidate_count.md")

    if not paired_ci.empty:
        paired_ci.to_csv(out_dir / "table_main_paired_ci_exact.csv", index=False)
        markdown_table(paired_ci, out_dir / "table_main_paired_ci_exact.md")
    if not proxy_threshold.empty:
        proxy_threshold.to_csv(out_dir / "table_appendix_proxy_threshold_axis.csv", index=False)
        markdown_table(proxy_threshold, out_dir / "table_appendix_proxy_threshold_axis.md")
    if not hard_binary.empty:
        hard_binary.to_csv(out_dir / "table_appendix_hard_binary_axis.csv", index=False)
        markdown_table(hard_binary, out_dir / "table_appendix_hard_binary_axis.md")

    copied = copy_existing_plots(validation_package, out_dir)
    artifacts = sorted(path.name for path in out_dir.iterdir() if path.is_file())
    manifest = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "run_dir": str(run_dir),
        "validation_package": str(validation_package),
        "t021_dir": str(t021_dir),
        "learned_proxy_dir": str(learned_dir),
        "copied_existing_plots": copied,
        "artifacts": artifacts,
        "claim_boundary": "Figures support bounded decode/ROI trade-off only; exact tables must accompany bubble/scatter plots.",
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    write_notes(out_dir, manifest)
    print(json.dumps(manifest, indent=2))


def write_notes(out_dir: Path, manifest: dict[str, object]) -> None:
    text = f"""# T022 Paper Figure Package

**Date**: `{manifest["generated_at"]}`
**Output directory**: `{out_dir}`

## Main Figures

- `fig_main_boundary_bubble.png/pdf`: selected operating-point bubble scatter. X is lesion ROI MSE, Y is JPEG70 decode, bubble area is clean decode.
- `fig_main_jpeg_robustness_curve.png/pdf`: JPEG robustness curve across quality levels.
- `fig_main_roi_proxy_boxes.png/pdf`: ROI MSE, deterministic proxy drift, and learned-segmenter stability distributions.
- `fig_main_residual_heatmap_grid.png/pdf`: copied from the validation100 package.
- `fig_main_lesion_boundary_zoom_panel.png/pdf`: copied from the validation100 package.

## Appendix Figures

- `fig_appendix_candidate_surface_bubble.png/pdf`: candidate-surface bubble plot for the proxy-drop 0.005 gate.
- `fig_appendix_ablation_heatmap.png/pdf`: copied validation100 candidate hard-pass heatmap.
- `fig_appendix_runtime_candidate_count.png/pdf`: runtime and candidate-count chart.
- `fig_appendix_residual_roi_bg_histograms.png/pdf`: copied residual histogram panel.

## Exact Tables

Every bubble/scatter or distribution figure has a companion `table_*.csv` and `table_*.md`. Use those tables in the manuscript or appendix because circle area and boxplots are imprecise.

## Claim Boundary

These figures support a bounded BIBM claim: proxy-aware LCDP improves JPEG70 decode and lowers lesion ROI MSE over plain mask scaling at matched clean decode, while increasing background distortion and slightly worsening deterministic/learned proxy stability. Do not use this package to claim diagnostic preservation, clinical safety, Pareto dominance, or generic watermarking superiority.
"""
    (out_dir / "FIGURE_PACKAGE.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
