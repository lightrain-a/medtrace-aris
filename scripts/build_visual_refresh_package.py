#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import colors as mcolors
from matplotlib.ticker import PercentFormatter
from matplotlib.patches import Patch
import numpy as np
import pandas as pd
from PIL import Image


METHOD_LABELS = {
    "vanilla_trustmark": "Vanilla TrustMark",
    "naive_mask_adaptation": "Naive Mask",
    "dwt_dct_svd": "DWT-DCT-SVD",
    "dwt_dct_svd_mask_adaptation": "DWT-DCT-SVD + Mask",
    "full_medtrace": "MedTrace",
    "full_medtrace_jpeg50_gate": "MedTrace-J50",
}

SHORT_LABELS = {
    "vanilla_trustmark": "Vanilla",
    "naive_mask_adaptation": "Naive",
    "dwt_dct_svd": "DWT",
    "dwt_dct_svd_mask_adaptation": "DWT+Mask",
    "full_medtrace": "MedTrace",
    "full_medtrace_jpeg50_gate": "MedTrace-J50",
}

METHOD_ORDER = [
    "vanilla_trustmark",
    "naive_mask_adaptation",
    "dwt_dct_svd",
    "dwt_dct_svd_mask_adaptation",
    "full_medtrace",
    "full_medtrace_jpeg50_gate",
]

COLORS = {
    "vanilla_trustmark": "#4B5563",
    "naive_mask_adaptation": "#2563EB",
    "dwt_dct_svd": "#7C3AED",
    "dwt_dct_svd_mask_adaptation": "#A855F7",
    "full_medtrace": "#059669",
    "full_medtrace_jpeg50_gate": "#D97706",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build refreshed MedTrace paper figures/tables package.")
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--isic-run", default="/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60")
    parser.add_argument("--kvasir-run", default="results_supplement/medtrace_kvasir_external_modality_20260519_0748")
    parser.add_argument("--kvasir-dwt-run", required=True)
    parser.add_argument("--main-tex", default="paper/main.tex")
    return parser.parse_args()


def ensure_dirs(root: Path) -> tuple[Path, Path, Path, Path]:
    figures = root / "paper_assets" / "figures"
    data = root / "paper_assets" / "figure_data"
    tables = root / "updated_tables"
    logs = root / "logs"
    for path in [figures, data, tables, logs]:
        path.mkdir(parents=True, exist_ok=True)
    return figures, data, tables, logs


def set_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "Times New Roman",
            "font.size": 14,
            "axes.labelsize": 16,
            "axes.labelweight": "bold",
            "axes.titlesize": 16,
            "axes.titleweight": "bold",
            "xtick.labelsize": 13,
            "ytick.labelsize": 13,
            "legend.fontsize": 12,
            "legend.title_fontsize": 13,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_df(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def save_fig(fig, out_pdf: Path, out_png: Path) -> None:
    fig.savefig(out_pdf, bbox_inches="tight")
    fig.savefig(out_png, dpi=220, bbox_inches="tight")
    plt.close(fig)


def load_summary(run_dir: Path) -> dict:
    with (run_dir / "summary.json").open("r", encoding="utf-8") as handle:
        return json.load(handle)


def summarize_rows(rows: pd.DataFrame) -> pd.DataFrame:
    out = []
    attacks = ["jpeg90", "jpeg70", "jpeg50", "blur1", "noise4", "resize50", "crop95", "contrast110", "hist_eq"]
    for method in METHOD_ORDER:
        g = rows[rows["variant"] == method]
        if g.empty:
            continue
        item = {
            "method": method,
            "clean_edr": g["clean_decode_match"].astype(float).mean(),
            "jpeg70_edr": g["jpeg70_decode_match"].astype(float).mean(),
            "jpeg50_edr": g["jpeg50_decode_match"].astype(float).mean(),
            "roi_mse": g["roi_mse"].astype(float).mean(),
            "boundary_mse": g["boundary_mse"].astype(float).mean(),
            "pdr": g["pdr"].astype(float).mean(),
            "psnr": g["psnr"].astype(float).mean(),
            "ssim": g["ssim"].astype(float).mean(),
            "infeasible_rate": g.get("infeasible", pd.Series([0] * len(g))).astype(float).mean(),
        }
        for attack in attacks:
            col = f"{attack}_decode_match"
            if col in g:
                item[f"{attack}_edr"] = g[col].astype(float).mean()
        out.append(item)
    return pd.DataFrame(out)


def isic_table(run_dir: Path) -> pd.DataFrame:
    t1 = pd.read_csv(run_dir / "table1_watermark_quality.csv")
    t2 = pd.read_csv(run_dir / "table2_region_distortion.csv")
    t3 = pd.read_csv(run_dir / "table3_heldout_robustness.csv")
    df = t1.merge(t2[["method", "roi_mse", "boundary_mse", "pdr", "global_mse"]], on="method", how="left")
    df = df.merge(t3, on="method", how="left", suffixes=("", "_robust"))
    df.insert(0, "dataset", "ISIC500")
    return df


def kvasir_combined_table(kvasir_dir: Path, dwt_run: Path) -> pd.DataFrame:
    trust = pd.read_csv(kvasir_dir / "source_copies" / "per_variant_metrics.csv")
    dwt_parts = []
    direct = dwt_run / "per_variant_metrics.csv"
    if direct.exists():
        dwt_parts.append(pd.read_csv(direct))
    for shard in sorted(dwt_run.glob("shard*")):
        path = shard / "per_variant_metrics.csv"
        if path.exists():
            dwt_parts.append(pd.read_csv(path))
    if not dwt_parts:
        raise RuntimeError(f"No DWT per_variant_metrics.csv found under {dwt_run}")
    dwt = pd.concat(dwt_parts, ignore_index=True)
    combined = pd.concat([trust, dwt], ignore_index=True)
    table = summarize_rows(combined)
    table.insert(0, "dataset", "Kvasir-SEG")
    return table, combined


def robustness_from_table(df: pd.DataFrame) -> pd.DataFrame:
    mapping = {
        "JPEG90": "jpeg90_edr",
        "JPEG70": "jpeg70_edr",
        "JPEG50": "jpeg50_edr",
        "Blur": "blur1_edr",
        "Noise": "noise4_edr",
        "Resize": "resize50_edr",
        "Crop": "crop95_edr",
        "Contrast": "contrast110_edr",
        "HistEq": "hist_eq_edr",
    }
    rows = []
    for method in METHOD_ORDER:
        g = df[df["method"] == method]
        if g.empty:
            continue
        row = {"method": method, "Method": SHORT_LABELS[method]}
        for label, col in mapping.items():
            row[label] = float(g.iloc[0].get(col, np.nan))
        rows.append(row)
    return pd.DataFrame(rows)


def plot_residual_heatmap(isic_run: Path, figures: Path, data_dir: Path) -> list[Path]:
    audit_dirs = []
    for shard in sorted(isic_run.glob("shard*/audit/*")):
        required = ["clean.png", "mask.png", "vanilla_trustmark.png", "naive_mask_adaptation.png", "full_medtrace.png", "full_medtrace_jpeg50_gate.png"]
        if all((shard / name).exists() for name in required):
            audit_dirs.append(shard)
    audit_dirs = audit_dirs[:5]
    if not audit_dirs:
        raise RuntimeError("No complete audit dirs for residual heatmap.")

    methods = [
        ("Original", "clean.png"),
        ("Lesion Mask", "mask.png"),
        ("Vanilla", "vanilla_trustmark.png"),
        ("Naive", "naive_mask_adaptation.png"),
        ("MedTrace", "full_medtrace.png"),
        ("MedTrace-J50", "full_medtrace_jpeg50_gate.png"),
    ]
    residual_values = []
    for d in audit_dirs:
        clean = np.asarray(Image.open(d / "clean.png").convert("RGB"), dtype=np.float32)
        for _, name in methods[2:]:
            img = np.asarray(Image.open(d / name).convert("RGB"), dtype=np.float32)
            residual_values.append(np.mean(np.abs(img - clean), axis=2))
    vmax = float(np.percentile(np.concatenate([x.ravel() for x in residual_values]), 99.2))
    vmax = max(vmax, 1.0)

    fig, axes = plt.subplots(len(audit_dirs), len(methods), figsize=(8.2, 6.6), constrained_layout=False)
    manifest_rows = []
    im = None
    for r, d in enumerate(audit_dirs):
        clean = np.asarray(Image.open(d / "clean.png").convert("RGB"), dtype=np.float32)
        for c, (label, name) in enumerate(methods):
            ax = axes[r, c]
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_linewidth(0.8)
                spine.set_edgecolor("#D1D5DB")
            if r == 0:
                ax.set_title(label, fontweight="bold", pad=8, fontsize=15)
            if name == "clean.png":
                ax.imshow(np.asarray(Image.open(d / name).convert("RGB")))
            elif name == "mask.png":
                ax.imshow(np.asarray(Image.open(d / name).convert("L")), cmap="gray", vmin=0, vmax=255)
            else:
                img = np.asarray(Image.open(d / name).convert("RGB"), dtype=np.float32)
                residual = np.mean(np.abs(img - clean), axis=2)
                im = ax.imshow(residual, cmap="magma", vmin=0, vmax=vmax)
        manifest_rows.append(
            {
                "case": r + 1,
                "image_id": d.name,
                "audit_dir": str(d),
                "shared_residual_vmax": vmax,
            }
        )
    fig.subplots_adjust(left=0.01, right=0.94, top=0.94, bottom=0.02, wspace=0.035, hspace=0.045)
    if im is not None:
        cbar = fig.colorbar(im, ax=axes[:, 2:].ravel().tolist(), fraction=0.018, pad=0.012)
        cbar.set_label("Mean |residual|", fontweight="bold", fontsize=13)
        cbar.ax.tick_params(labelsize=11)
    out_pdf = figures / "fig_residual_heatmap.pdf"
    out_png = figures / "fig_residual_heatmap.png"
    save_fig(fig, out_pdf, out_png)
    write_df(pd.DataFrame(manifest_rows), data_dir / "fig_residual_heatmap_data.csv")
    return [out_pdf, out_png]


def plot_tradeoff(combined_main: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    df = combined_main[combined_main["method"].isin(METHOD_ORDER)].copy()
    write_df(df[["dataset", "method", "roi_mse", "jpeg50_edr", "jpeg70_edr", "pdr", "psnr"]], data_dir / "fig_tradeoff_scatter_data.csv")
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    markers = {"ISIC500": "o", "Kvasir-SEG": "s"}
    for _, row in df.iterrows():
        ax.scatter(
            row["roi_mse"],
            row["jpeg50_edr"],
            s=105,
            marker=markers.get(row["dataset"], "o"),
            color=COLORS[row["method"]],
            edgecolor="black",
            linewidth=0.8,
            zorder=3,
        )
    for dataset, group in df.groupby("dataset"):
        a = group[group["method"] == "full_medtrace"]
        b = group[group["method"] == "full_medtrace_jpeg50_gate"]
        if not a.empty and not b.empty:
            ax.annotate(
                "",
                xy=(float(b.iloc[0]["roi_mse"]), float(b.iloc[0]["jpeg50_edr"])),
                xytext=(float(a.iloc[0]["roi_mse"]), float(a.iloc[0]["jpeg50_edr"])),
                arrowprops=dict(arrowstyle="->", color="#111827", lw=1.8, shrinkA=6, shrinkB=6),
                zorder=2,
            )
    ax.set_xlabel("ROI MSE (lower is better)", fontweight="bold")
    ax.set_ylabel("JPEG50 EDR (higher is better)", fontweight="bold")
    ax.grid(True, color="#E5E7EB", linewidth=0.8)
    ax.set_axisbelow(True)
    method_handles = [Patch(facecolor=COLORS[m], edgecolor="black", label=METHOD_LABELS[m]) for m in METHOD_ORDER if m in set(df["method"])]
    dataset_handles = [
        plt.Line2D([0], [0], marker=markers[d], color="w", markerfacecolor="#9CA3AF", markeredgecolor="black", label=d, markersize=9)
        for d in ["ISIC500", "Kvasir-SEG"]
        if d in set(df["dataset"])
    ]
    leg1 = ax.legend(handles=method_handles, title="Method", loc="center left", bbox_to_anchor=(1.02, 0.58), frameon=False)
    ax.add_artist(leg1)
    ax.legend(handles=dataset_handles, title="Dataset", loc="center left", bbox_to_anchor=(1.02, 0.14), frameon=False)
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontweight("bold")
    out_pdf = figures / "fig_tradeoff_scatter.pdf"
    out_png = figures / "fig_tradeoff_scatter.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def plot_robustness(isic_df: pd.DataFrame, kvasir_df: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    isic = robustness_from_table(isic_df)
    isic.insert(0, "dataset", "ISIC500")
    kvasir = robustness_from_table(kvasir_df)
    kvasir.insert(0, "dataset", "Kvasir-SEG")
    data = pd.concat([isic, kvasir], ignore_index=True)
    write_df(data, data_dir / "fig_robustness_heatmap_data.csv")
    cols = ["JPEG90", "JPEG70", "JPEG50", "Blur", "Noise", "Resize", "Crop", "Contrast", "HistEq"]
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 4.2), sharex=False, sharey=False)
    cmap = plt.get_cmap("YlGnBu")
    for ax, dataset in zip(axes, ["ISIC500", "Kvasir-SEG"]):
        sub = data[data["dataset"] == dataset].copy()
        matrix = sub[cols].astype(float).to_numpy()
        im = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=1, aspect="auto")
        ax.set_xticks(np.arange(len(cols)), labels=cols, rotation=35, ha="right", fontweight="bold")
        ax.set_yticks(np.arange(len(sub)), labels=sub["Method"], fontweight="bold")
        ax.text(-0.08, 1.05, "A" if dataset == "ISIC500" else "B", transform=ax.transAxes, fontsize=18, fontweight="bold")
        ax.text(0.02, 1.05, dataset, transform=ax.transAxes, fontsize=16, fontweight="bold")
        for i in range(matrix.shape[0]):
            for j in range(matrix.shape[1]):
                val = matrix[i, j]
                color = "white" if val >= 0.62 else "black"
                ax.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=10.5, fontweight="bold", color=color)
    cbar = fig.colorbar(im, ax=axes.ravel().tolist(), fraction=0.024, pad=0.02)
    cbar.set_label("Exact decode rate", fontweight="bold", fontsize=14)
    cbar.ax.tick_params(labelsize=12)
    fig.subplots_adjust(left=0.13, right=0.91, bottom=0.25, top=0.9, wspace=0.32)
    out_pdf = figures / "fig_robustness_heatmap.pdf"
    out_png = figures / "fig_robustness_heatmap.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def plot_region_reduction(combined_main: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    rows = []
    for dataset, group in combined_main.groupby("dataset"):
        vanilla = group[group["method"] == "vanilla_trustmark"].iloc[0]
        for method in ["full_medtrace", "full_medtrace_jpeg50_gate"]:
            g = group[group["method"] == method]
            if g.empty:
                continue
            row = g.iloc[0]
            for metric in ["roi_mse", "boundary_mse", "pdr"]:
                reduction = 100.0 * (float(vanilla[metric]) - float(row[metric])) / max(1e-9, float(vanilla[metric]))
                rows.append({"dataset": dataset, "method": method, "metric": metric, "reduction_percent": reduction})
    df = pd.DataFrame(rows)
    write_df(df, data_dir / "fig_cross_dataset_region_reduction_data.csv")
    metrics = [("roi_mse", "ROI MSE"), ("boundary_mse", "Boundary MSE"), ("pdr", "PDR")]
    fig, axes = plt.subplots(1, 3, figsize=(8.8, 3.3), sharey=True)
    x = np.arange(2)
    width = 0.34
    datasets = ["ISIC500", "Kvasir-SEG"]
    for ax, (metric, label) in zip(axes, metrics):
        for offset, method in [(-width / 2, "full_medtrace"), (width / 2, "full_medtrace_jpeg50_gate")]:
            vals = [
                float(df[(df["dataset"] == d) & (df["method"] == method) & (df["metric"] == metric)]["reduction_percent"].iloc[0])
                for d in datasets
            ]
            ax.bar(x + offset, vals, width=width, label=SHORT_LABELS[method], color=COLORS[method], edgecolor="black", linewidth=0.7)
        ax.set_xticks(x, datasets, fontweight="bold", rotation=12)
        ax.text(0.02, 1.04, label, transform=ax.transAxes, fontsize=15, fontweight="bold")
        ax.grid(True, axis="y", color="#E5E7EB")
        ax.set_axisbelow(True)
    axes[0].set_ylabel("Reduction vs Vanilla (%)", fontweight="bold")
    axes[-1].legend(frameon=False, loc="lower right")
    out_pdf = figures / "fig_cross_dataset_region_reduction.pdf"
    out_png = figures / "fig_cross_dataset_region_reduction.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def plot_candidate_distribution(isic_run: Path, kvasir_dir: Path, figures: Path, data_dir: Path) -> list[Path]:
    isic = pd.read_csv(isic_run / "table6_candidate_selection.csv")
    kvasir = pd.read_csv(kvasir_dir / "table_kvasir_candidate_selection.csv")
    rows = []
    for dataset, table in [("ISIC500", isic), ("Kvasir-SEG", kvasir)]:
        table = table.copy()
        total = max(1, int(table["selected_count"].sum()))
        for _, row in table.iterrows():
            ctype = str(row["candidate_type"])
            selected = int(float(row["selected_count"]))
            if selected <= 0:
                continue
            rows.append({"dataset": dataset, "candidate_type": ctype, "selected_count": selected, "selected_ratio": selected / total})
    df = pd.DataFrame(rows)
    write_df(df, data_dir / "fig_candidate_distribution_multidataset_data.csv")
    order = ["naive_mask_adaptation", "boundary_aware", "energy_redistribution", "lcdp_safe_bg", "lcdp_cap", "lcdp_texture", "vanilla", "none"]
    labels = {
        "naive_mask_adaptation": "Naive",
        "boundary_aware": "Boundary",
        "energy_redistribution": "Energy",
        "lcdp_safe_bg": "LCDP-safe",
        "lcdp_cap": "LCDP-cap",
        "lcdp_texture": "LCDP-texture",
        "vanilla": "Vanilla",
        "none": "None",
    }
    palette = {
        "naive_mask_adaptation": "#2563EB",
        "boundary_aware": "#059669",
        "energy_redistribution": "#10B981",
        "lcdp_safe_bg": "#D97706",
        "lcdp_cap": "#F59E0B",
        "lcdp_texture": "#FBBF24",
        "vanilla": "#6B7280",
        "none": "#111827",
    }
    fig, ax = plt.subplots(figsize=(8.0, 2.8))
    datasets = ["ISIC500", "Kvasir-SEG"]
    y = np.arange(len(datasets))
    left = np.zeros(len(datasets))
    for ctype in order:
        vals = []
        for d in datasets:
            g = df[(df["dataset"] == d) & (df["candidate_type"] == ctype)]
            vals.append(float(g["selected_ratio"].sum()) if not g.empty else 0.0)
        if max(vals) <= 0:
            continue
        ax.barh(y, vals, left=left, color=palette[ctype], edgecolor="white", linewidth=0.7, label=labels[ctype])
        for i, val in enumerate(vals):
            if val >= 0.055:
                ax.text(left[i] + val / 2, y[i], f"{val*100:.0f}%", ha="center", va="center", color="white", fontsize=11, fontweight="bold")
        left += np.asarray(vals)
    ax.set_yticks(y, datasets, fontweight="bold")
    ax.set_xlim(0, 1)
    ax.set_xlabel("Selected candidate share", fontweight="bold")
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=1.0, decimals=0))
    ax.grid(True, axis="x", color="#E5E7EB")
    ax.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.22), fontsize=10.5)
    out_pdf = figures / "fig_candidate_distribution_multidataset.pdf"
    out_png = figures / "fig_candidate_distribution_multidataset.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def write_manifest(root: Path, generated_figures: list[Path], dwt_complete: bool, main_tex_changed: bool, inputs: dict) -> None:
    text = f"""# MedTrace Visual Refresh Manifest

- Created: `{datetime.now().isoformat(timespec='seconds')}`
- Kvasir DWT / DWT+Mask completed: `{dwt_complete}`
- Kvasir1000 completed: `yes`
- Modified `main.tex`: `{'yes' if main_tex_changed else 'no'}`

## Inputs

- ISIC500 run: `{inputs['isic_run']}`
- Kvasir TrustMark-family package: `{inputs['kvasir_run']}`
- Kvasir DWT baseline run: `{inputs['kvasir_dwt_run']}`

## Figures

- Recommended for paper: `fig_residual_heatmap`, `fig_tradeoff_scatter`, `fig_robustness_heatmap`, `fig_cross_dataset_region_reduction`.
- Backup / optional: `fig_candidate_distribution_multidataset`.
- All figures use matplotlib, Times New Roman rcParams, larger labels, no figure titles, and PDF/PNG export with `bbox_inches="tight"`; PNG dpi is `220`.

## Figure Inputs

- `fig_residual_heatmap`: ISIC500 audit clean/mask/watermarked images under `shard*/audit/*`.
- `fig_tradeoff_scatter`: ISIC500 summary tables plus Kvasir TrustMark-family rows plus Kvasir DWT baseline rows.
- `fig_robustness_heatmap`: ISIC500 robustness table plus merged Kvasir robustness metrics.
- `fig_cross_dataset_region_reduction`: combined ISIC500/Kvasir main result table.
- `fig_candidate_distribution_multidataset`: ISIC500 `table6_candidate_selection.csv` plus Kvasir `table_kvasir_candidate_selection.csv`.

## Claim Boundary

- No clinical safety claim was added.
- No diagnosis preservation claim was added.
- No universal cross-modality robustness claim was added.
- These outputs are figure/table assets only; `main.tex` was not modified.

## Generated Figures

{chr(10).join(f'- `{path.relative_to(root)}`' for path in generated_figures)}
"""
    (root / "MANIFEST.md").write_text(text, encoding="utf-8")


def main() -> None:
    args = parse_args()
    root = Path(args.output_root)
    figures, data_dir, tables, logs = ensure_dirs(root)
    set_style()
    main_tex = Path(args.main_tex)
    main_before = main_tex.read_bytes() if main_tex.exists() else b""

    isic_run = Path(args.isic_run)
    kvasir_run = Path(args.kvasir_run)
    kvasir_dwt_run = Path(args.kvasir_dwt_run)

    isic = isic_table(isic_run)
    kvasir, kvasir_rows = kvasir_combined_table(kvasir_run, kvasir_dwt_run)
    kvasir_table = kvasir[
        [
            "dataset",
            "method",
            "clean_edr",
            "jpeg70_edr",
            "jpeg50_edr",
            "psnr",
            "ssim",
            "roi_mse",
            "boundary_mse",
            "pdr",
            "infeasible_rate",
        ]
    ].copy()
    write_df(kvasir_table, tables / "table_kvasir_external_modality.csv")
    combined_main = pd.concat([isic, kvasir], ignore_index=True, sort=False)
    write_df(combined_main, tables / "combined_main_result_data.csv")

    generated = []
    generated += plot_residual_heatmap(isic_run, figures, data_dir)
    generated += plot_tradeoff(combined_main, figures, data_dir)
    generated += plot_robustness(isic, kvasir, figures, data_dir)
    generated += plot_region_reduction(combined_main, figures, data_dir)
    generated += plot_candidate_distribution(isic_run, kvasir_run, figures, data_dir)

    dwt_rows = kvasir[kvasir["method"].isin(["dwt_dct_svd", "dwt_dct_svd_mask_adaptation"])].copy()
    lines = ["# Kvasir Baseline Update Summary", ""]
    lines.append("- Added methods: `dwt_dct_svd`, `dwt_dct_svd_mask_adaptation`.")
    lines.append("- Dataset/split: Kvasir-SEG Kvasir1000.")
    lines.append("- Recommendation: include both in the cross-dataset main table because they materially contextualize traditional watermarking trade-offs on Kvasir.")
    lines.append("")
    lines.append("| Method | Clean | JPEG70 | JPEG50 | ROI MSE | Boundary MSE | PDR | PSNR |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for _, row in dwt_rows.iterrows():
        lines.append(
            f"| {METHOD_LABELS[row['method']]} | {row['clean_edr']:.3f} | {row['jpeg70_edr']:.3f} | {row['jpeg50_edr']:.3f} | "
            f"{row['roi_mse']:.4f} | {row['boundary_mse']:.4f} | {row['pdr']:.4f} | {row['psnr']:.3f} |"
        )
    (root / "KVASIR_BASELINE_UPDATE_SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    try:
        env = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True, timeout=30)
    except Exception as exc:
        env = f"pip freeze unavailable: {exc}\n"
    (logs / "environment.txt").write_text(f"python={sys.version}\n\n{env}", encoding="utf-8")
    command = " ".join([sys.executable, *sys.argv])
    (logs / "commands_run.sh").write_text(command + "\n", encoding="utf-8")

    main_after = main_tex.read_bytes() if main_tex.exists() else b""
    main_tex_changed = main_before != main_after
    write_manifest(
        root,
        generated,
        dwt_complete=len(dwt_rows) == 2 and set(dwt_rows["method"]) == {"dwt_dct_svd", "dwt_dct_svd_mask_adaptation"},
        main_tex_changed=main_tex_changed,
        inputs={"isic_run": isic_run, "kvasir_run": kvasir_run, "kvasir_dwt_run": kvasir_dwt_run},
    )

    zip_path = root.with_suffix(".zip")
    if zip_path.exists():
        zip_path.unlink()
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as zf:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(root.parent))
    print(f"PACKAGE_DIR={root.resolve()}")
    print(f"PACKAGE_ZIP={zip_path.resolve()}")
    print(f"MAIN_TEX_MODIFIED={'yes' if main_tex_changed else 'no'}")


if __name__ == "__main__":
    main()
