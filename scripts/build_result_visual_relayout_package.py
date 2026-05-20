#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from PIL import Image


METHOD_ORDER = [
    "vanilla_trustmark",
    "naive_mask_adaptation",
    "dwt_dct_svd",
    "dwt_dct_svd_mask_adaptation",
    "full_medtrace",
    "full_medtrace_jpeg50_gate",
]

METHOD_LABELS = {
    "vanilla_trustmark": "Vanilla TrustMark",
    "naive_mask_adaptation": "Naive Mask",
    "dwt_dct_svd": "DWT-DCT-SVD",
    "dwt_dct_svd_mask_adaptation": "DWT-DCT-SVD+Mask",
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

PALETTE = {
    "vanilla_trustmark": "#6C757D",
    "naive_mask_adaptation": "#F4A261",
    "dwt_dct_svd": "#8C6D1F",
    "dwt_dct_svd_mask_adaptation": "#CC8B00",
    "full_medtrace": "#2A9D8F",
    "full_medtrace_jpeg50_gate": "#1F4E79",
    "warning": "#D62828",
    "light_blue": "#8ECAE6",
    "light_gray": "#F7F7F7",
    "ours_shade": "#EAF4F8",
}

CANDIDATE_COLORS = {
    "naive_mask_adaptation": "#F4A261",
    "energy_redistribution": "#E9C46A",
    "boundary_aware": "#8ECAE6",
    "lcdp_cap": "#2A9D8F",
    "lcdp_texture": "#4CC9F0",
    "lcdp_safe_bg": "#1F4E79",
    "vanilla": "#6C757D",
    "none": "#D62828",
    "infeasible": "#D62828",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build MedTrace result visual relayout package.")
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--isic-run", default="/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60")
    parser.add_argument("--kvasir-run", default="results_supplement/medtrace_kvasir_external_modality_20260519_0748")
    parser.add_argument("--kvasir-dwt-run", default="/data/wyt/datasets/medtrace-aris/eval/kvasir_dwt_baseline_20260519_1046_kvasir1000")
    parser.add_argument("--main-tex", default="main.tex")
    return parser.parse_args()


def set_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "Times New Roman",
            "font.size": 15,
            "axes.labelsize": 17,
            "axes.labelweight": "bold",
            "xtick.labelsize": 14,
            "ytick.labelsize": 14,
            "legend.fontsize": 13,
            "legend.title_fontsize": 14,
            "axes.facecolor": "#FFFFFF",
            "figure.facecolor": "#FFFFFF",
            "axes.edgecolor": "#B8B8B8",
            "axes.linewidth": 0.9,
            "grid.color": "#E3E6E8",
            "grid.linewidth": 0.8,
            "grid.alpha": 0.85,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def ensure_dirs(root: Path) -> tuple[Path, Path, Path]:
    figures = root / "paper_assets" / "figures"
    data = root / "paper_assets" / "figure_data"
    logs = root / "logs"
    for path in (figures, data, logs):
        path.mkdir(parents=True, exist_ok=True)
    return figures, data, logs


def write_df(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def save_fig(fig: plt.Figure, out_pdf: Path, out_png: Path) -> None:
    fig.savefig(out_pdf, bbox_inches="tight")
    fig.savefig(out_png, dpi=220, bbox_inches="tight")
    plt.close(fig)


def mean_bool(series: pd.Series) -> float:
    return pd.to_numeric(series, errors="coerce").mean()


def summarize_per_variant(rows: pd.DataFrame, dataset: str) -> pd.DataFrame:
    attacks = ["jpeg90", "jpeg70", "jpeg50", "blur1", "noise4", "resize50", "crop95", "contrast110", "hist_eq"]
    out = []
    for method in METHOD_ORDER:
        g = rows[rows["variant"] == method]
        if g.empty:
            continue
        row = {
            "dataset": dataset,
            "method": method,
            "clean_edr": mean_bool(g["clean_decode_match"]),
            "jpeg70_edr": mean_bool(g["jpeg70_decode_match"]),
            "jpeg50_edr": mean_bool(g["jpeg50_decode_match"]),
            "psnr": pd.to_numeric(g["psnr"], errors="coerce").mean(),
            "roi_mse": pd.to_numeric(g["roi_mse"], errors="coerce").mean(),
            "boundary_mse": pd.to_numeric(g["boundary_mse"], errors="coerce").mean(),
            "pdr": pd.to_numeric(g["pdr"], errors="coerce").mean(),
        }
        for attack in attacks:
            col = f"{attack}_decode_match"
            row[f"{attack}_edr"] = mean_bool(g[col]) if col in g else np.nan
        out.append(row)
    return pd.DataFrame(out)


def load_isic_table(isic_run: Path) -> pd.DataFrame:
    t1 = pd.read_csv(isic_run / "table1_watermark_quality.csv")
    t2 = pd.read_csv(isic_run / "table2_region_distortion.csv")
    t3 = pd.read_csv(isic_run / "table3_heldout_robustness.csv")
    df = t1.merge(t2[["method", "roi_mse", "boundary_mse", "pdr", "psnr"]], on="method", how="left", suffixes=("", "_region"))
    df["psnr"] = df["psnr_region"].fillna(df["psnr"])
    df = df.drop(columns=["psnr_region"])
    df = df.merge(t3, on="method", how="left", suffixes=("", "_robust"))
    df.insert(0, "dataset", "ISIC500")
    return df[df["method"].isin(METHOD_ORDER)].copy()


def load_kvasir_table(kvasir_run: Path, kvasir_dwt_run: Path) -> pd.DataFrame:
    trust = pd.read_csv(kvasir_run / "source_copies" / "per_variant_metrics.csv")
    dwt_parts = []
    direct = kvasir_dwt_run / "per_variant_metrics.csv"
    if direct.exists():
        dwt_parts.append(pd.read_csv(direct))
    for shard in sorted(kvasir_dwt_run.glob("shard*")):
        path = shard / "per_variant_metrics.csv"
        if path.exists():
            dwt_parts.append(pd.read_csv(path))
    if not dwt_parts:
        raise FileNotFoundError(f"No Kvasir DWT per_variant_metrics.csv found under {kvasir_dwt_run}")
    rows = pd.concat([trust, *dwt_parts], ignore_index=True, sort=False)
    return summarize_per_variant(rows, "Kvasir-SEG")


def add_reductions(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["gate_edr"] = out[["clean_edr", "jpeg70_edr"]].min(axis=1)
    out["roi_reduction_percent"] = np.nan
    out["boundary_reduction_percent"] = np.nan
    out["pdr_reduction_percent"] = np.nan
    for dataset, group in out.groupby("dataset"):
        v = group[group["method"] == "vanilla_trustmark"]
        if v.empty:
            continue
        v = v.iloc[0]
        mask = out["dataset"] == dataset
        out.loc[mask, "roi_reduction_percent"] = 100.0 * (float(v["roi_mse"]) - out.loc[mask, "roi_mse"]) / max(float(v["roi_mse"]), 1e-12)
        out.loc[mask, "boundary_reduction_percent"] = 100.0 * (float(v["boundary_mse"]) - out.loc[mask, "boundary_mse"]) / max(float(v["boundary_mse"]), 1e-12)
        out.loc[mask, "pdr_reduction_percent"] = 100.0 * (float(v["pdr"]) - out.loc[mask, "pdr"]) / max(float(v["pdr"]), 1e-12)
    return out


def make_main_tables(combined: pd.DataFrame, data_dir: Path) -> None:
    main_cols = [
        "dataset",
        "method",
        "clean_edr",
        "jpeg70_edr",
        "gate_edr",
        "jpeg50_edr",
        "psnr",
        "roi_mse",
        "boundary_mse",
        "roi_reduction_percent",
        "boundary_reduction_percent",
    ]
    secondary_cols = ["dataset", "method", "pdr", "pdr_reduction_percent", "notes"]
    main = combined[main_cols].copy()
    secondary = combined[["dataset", "method", "pdr", "pdr_reduction_percent"]].copy()
    secondary["notes"] = "PDR is a secondary allocation ratio and is not used alone to judge method quality."
    write_df(main, data_dir / "table_main_restructured.csv")
    write_df(secondary[secondary_cols], data_dir / "table_secondary_pdr.csv")


def plot_residual_heatmap(isic_run: Path, figures: Path, data_dir: Path) -> list[Path]:
    audit_dirs = []
    for audit in sorted(isic_run.glob("shard*/audit/*")):
        needed = ["clean.png", "mask.png", "vanilla_trustmark.png", "naive_mask_adaptation.png", "full_medtrace.png", "full_medtrace_jpeg50_gate.png"]
        if all((audit / name).exists() for name in needed):
            audit_dirs.append(audit)
    audit_dirs = audit_dirs[:4]
    if not audit_dirs:
        raise RuntimeError("No complete audit image directories found for fig_residual_heatmap.")

    cols = [
        ("Original", "clean.png"),
        ("Lesion Mask", "mask.png"),
        ("Vanilla", "vanilla_trustmark.png"),
        ("Naive", "naive_mask_adaptation.png"),
        ("MedTrace", "full_medtrace.png"),
        ("MedTrace-J50", "full_medtrace_jpeg50_gate.png"),
    ]
    residuals = []
    for audit in audit_dirs:
        clean = np.asarray(Image.open(audit / "clean.png").convert("RGB"), dtype=np.float32)
        for _, name in cols[2:]:
            img = np.asarray(Image.open(audit / name).convert("RGB"), dtype=np.float32)
            residuals.append(np.mean(np.abs(img - clean), axis=2))
    vmax = max(1.0, float(np.percentile(np.concatenate([r.ravel() for r in residuals]), 99.0)))
    mask_cmap = ListedColormap(["#2B2D42", "#FFD166"])

    fig, axes = plt.subplots(len(audit_dirs), len(cols), figsize=(8.25, 5.65))
    if len(audit_dirs) == 1:
        axes = axes[None, :]
    im = None
    records = []
    for row_idx, audit in enumerate(audit_dirs):
        clean = np.asarray(Image.open(audit / "clean.png").convert("RGB"), dtype=np.float32)
        for col_idx, (label, filename) in enumerate(cols):
            ax = axes[row_idx, col_idx]
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_color("#D9DEE2")
                spine.set_linewidth(0.75)
            if row_idx == 0:
                ax.set_title(label, fontsize=16, fontweight="bold", pad=7)
            if filename == "clean.png":
                ax.imshow(clean.astype(np.uint8))
            elif filename == "mask.png":
                mask = np.asarray(Image.open(audit / filename).convert("L"))
                ax.imshow((mask > 127).astype(int), cmap=mask_cmap, vmin=0, vmax=1)
            else:
                img = np.asarray(Image.open(audit / filename).convert("RGB"), dtype=np.float32)
                residual = np.mean(np.abs(img - clean), axis=2)
                im = ax.imshow(residual, cmap="RdBu_r", vmin=0, vmax=vmax)
                records.append(
                    {
                        "case": row_idx + 1,
                        "image_id": audit.name,
                        "method": filename.replace(".png", ""),
                        "mean_residual": float(residual.mean()),
                        "p95_residual": float(np.percentile(residual, 95)),
                        "shared_vmin": 0.0,
                        "shared_vmax": vmax,
                        "source_dir": str(audit),
                    }
                )
    fig.subplots_adjust(left=0.01, right=0.94, top=0.92, bottom=0.02, wspace=0.035, hspace=0.045)
    if im is not None:
        cbar = fig.colorbar(im, ax=axes[:, 2:].ravel().tolist(), fraction=0.018, pad=0.012)
        cbar.set_label("Mean absolute residual", fontsize=13, fontweight="bold")
        cbar.ax.tick_params(labelsize=11)
        for tick in cbar.ax.get_yticklabels():
            tick.set_fontweight("bold")
    out_pdf = figures / "fig_residual_heatmap.pdf"
    out_png = figures / "fig_residual_heatmap.png"
    save_fig(fig, out_pdf, out_png)
    write_df(pd.DataFrame(records), data_dir / "fig_residual_heatmap_data.csv")
    return [out_pdf, out_png]


def plot_tradeoff(combined: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    df = combined[combined["method"].isin(METHOD_ORDER)].copy()
    write_df(df[["dataset", "method", "roi_mse", "jpeg50_edr", "clean_edr", "jpeg70_edr", "gate_edr", "psnr"]], data_dir / "fig_tradeoff_scatter_data.csv")
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    markers = {"ISIC500": "o", "Kvasir-SEG": "s"}
    for _, row in df.iterrows():
        ax.scatter(
            row["roi_mse"],
            row["jpeg50_edr"],
            s=125,
            marker=markers[row["dataset"]],
            c=PALETTE[row["method"]],
            edgecolor="#222222",
            linewidth=0.9,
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
                arrowprops=dict(arrowstyle="-|>", lw=2.2, color=PALETTE["warning"], shrinkA=8, shrinkB=8),
                zorder=2,
            )
    ax.set_xlabel("ROI MSE (lower is better)", fontweight="bold")
    ax.set_ylabel("JPEG50 EDR (higher is better)", fontweight="bold")
    ax.grid(True, color="#E3E6E8", linewidth=0.8)
    ax.set_axisbelow(True)
    for tick in ax.get_xticklabels() + ax.get_yticklabels():
        tick.set_fontweight("bold")
    method_handles = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=PALETTE[m], markeredgecolor="#222222", markersize=9, label=METHOD_LABELS[m])
        for m in METHOD_ORDER
        if m in set(df["method"])
    ]
    dataset_handles = [
        Line2D([0], [0], marker="o", color="#333333", markerfacecolor="#FFFFFF", markeredgecolor="#333333", markersize=9, linestyle="None", label="ISIC500"),
        Line2D([0], [0], marker="s", color="#333333", markerfacecolor="#FFFFFF", markeredgecolor="#333333", markersize=9, linestyle="None", label="Kvasir-SEG"),
    ]
    leg1 = ax.legend(handles=method_handles, title="Method", frameon=True, edgecolor="#D8D8D8", loc="center left", bbox_to_anchor=(1.02, 0.58))
    leg1.get_frame().set_linewidth(0.6)
    ax.add_artist(leg1)
    ax.legend(handles=dataset_handles, title="Dataset", frameon=False, loc="center left", bbox_to_anchor=(1.02, 0.13))
    out_pdf = figures / "fig_tradeoff_scatter.pdf"
    out_png = figures / "fig_tradeoff_scatter.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def plot_region_reduction(combined: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    methods = ["naive_mask_adaptation", "full_medtrace", "full_medtrace_jpeg50_gate"]
    metrics = [("roi_reduction_percent", "ROI MSE"), ("boundary_reduction_percent", "Boundary MSE")]
    rows = []
    for _, row in combined.iterrows():
        if row["method"] not in methods:
            continue
        for col, label in metrics:
            rows.append({"dataset": row["dataset"], "method": row["method"], "metric": label, "reduction_percent": row[col]})
    df = pd.DataFrame(rows)
    write_df(df, data_dir / "fig_cross_dataset_region_reduction_data.csv")

    fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.55), sharey=True)
    datasets = ["ISIC500", "Kvasir-SEG"]
    x = np.arange(len(methods))
    width = 0.32
    hatches = {"ISIC500": "", "Kvasir-SEG": "///"}
    for ax, (_, metric_label) in zip(axes, metrics):
        for offset, dataset in [(-width / 2, "ISIC500"), (width / 2, "Kvasir-SEG")]:
            vals = [
                float(df[(df["dataset"] == dataset) & (df["method"] == method) & (df["metric"] == metric_label)]["reduction_percent"].iloc[0])
                for method in methods
            ]
            bars = ax.bar(
                x + offset,
                vals,
                width=width,
                color=[PALETTE[m] for m in methods],
                edgecolor="#333333",
                linewidth=0.7,
                hatch=hatches[dataset],
                label=dataset,
            )
            for bar, val in zip(bars, vals):
                ax.text(bar.get_x() + bar.get_width() / 2, val + 1.3, f"{val:.0f}%", ha="center", va="bottom", fontsize=11, fontweight="bold")
        ax.text(0.02, 0.96, metric_label, transform=ax.transAxes, fontsize=16, fontweight="bold", va="top")
        ax.set_xticks(x, [SHORT_LABELS[m] for m in methods], rotation=18, ha="right", fontweight="bold")
        ax.grid(True, axis="y")
        ax.set_axisbelow(True)
        for tick in ax.get_yticklabels():
            tick.set_fontweight("bold")
    axes[0].set_ylabel("Reduction vs Vanilla (%)", fontweight="bold")
    axes[1].legend(handles=[Patch(facecolor="#FFFFFF", edgecolor="#333333", hatch=hatches[d], label=d) for d in datasets], frameon=False, loc="upper right")
    out_pdf = figures / "fig_cross_dataset_region_reduction.pdf"
    out_png = figures / "fig_cross_dataset_region_reduction.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def plot_candidate_distribution(isic_run: Path, kvasir_run: Path, figures: Path, data_dir: Path) -> list[Path]:
    tables = {
        "ISIC500": pd.read_csv(isic_run / "table6_candidate_selection.csv"),
        "Kvasir-SEG": pd.read_csv(kvasir_run / "table_kvasir_candidate_selection.csv"),
    }
    rows = []
    for dataset, table in tables.items():
        total = max(1.0, float(table["selected_count"].sum()))
        for _, row in table.iterrows():
            selected = float(row["selected_count"])
            rows.append({"dataset": dataset, "candidate_type": row["candidate_type"], "selected_count": selected, "selected_ratio": selected / total})
    df = pd.DataFrame(rows)
    write_df(df, data_dir / "fig_candidate_distribution_multidataset_data.csv")
    order = ["naive_mask_adaptation", "energy_redistribution", "boundary_aware", "lcdp_cap", "lcdp_texture", "lcdp_safe_bg", "vanilla", "none"]
    labels = {
        "naive_mask_adaptation": "Naive",
        "energy_redistribution": "Energy",
        "boundary_aware": "Boundary",
        "lcdp_cap": "LCDP-cap",
        "lcdp_texture": "LCDP-texture",
        "lcdp_safe_bg": "LCDP-safe",
        "vanilla": "Vanilla",
        "none": "None",
    }
    fig, ax = plt.subplots(figsize=(8.1, 2.9))
    datasets = ["ISIC500", "Kvasir-SEG"]
    y = np.arange(len(datasets))
    left = np.zeros(len(datasets))
    for ctype in order:
        vals = np.array([df[(df["dataset"] == d) & (df["candidate_type"] == ctype)]["selected_ratio"].sum() for d in datasets], dtype=float)
        if vals.max() <= 0:
            continue
        ax.barh(y, vals, left=left, color=CANDIDATE_COLORS[ctype], edgecolor="white", linewidth=0.8, label=labels[ctype])
        for idx, val in enumerate(vals):
            if val >= 0.055:
                text_color = "white" if ctype in {"lcdp_safe_bg", "none"} else "black"
                ax.text(left[idx] + val / 2, y[idx], f"{val*100:.0f}%", ha="center", va="center", fontsize=12, fontweight="bold", color=text_color)
        left += vals
    ax.set_yticks(y, datasets, fontweight="bold")
    ax.set_xlabel("Selected candidate share", fontweight="bold")
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(PercentFormatter(xmax=1.0, decimals=0))
    ax.grid(True, axis="x")
    ax.set_axisbelow(True)
    for tick in ax.get_xticklabels():
        tick.set_fontweight("bold")
    ax.legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.24), fontsize=11)
    out_pdf = figures / "fig_candidate_distribution_multidataset.pdf"
    out_png = figures / "fig_candidate_distribution_multidataset.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def robustness_table(df: pd.DataFrame) -> pd.DataFrame:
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
        row = {"dataset": g.iloc[0]["dataset"], "method": method, "label": SHORT_LABELS[method]}
        for label, col in mapping.items():
            row[label] = float(g.iloc[0].get(col, np.nan))
        rows.append(row)
    return pd.DataFrame(rows)


def plot_supp_robustness(combined: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    data = pd.concat([robustness_table(g) for _, g in combined.groupby("dataset")], ignore_index=True)
    write_df(data, data_dir / "supp_robustness_heatmap_data.csv")
    cols = ["JPEG90", "JPEG70", "JPEG50", "Blur", "Noise", "Resize", "Crop", "Contrast", "HistEq"]
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 4.35), sharey=False)
    cmap = LinearSegmentedColormap.from_list("medtrace_robust", ["#FFFFFF", "#EAF4F8", "#8ECAE6", "#2A9D8F", "#1F4E79"])
    last_im = None
    for ax, dataset, panel in zip(axes, ["ISIC500", "Kvasir-SEG"], ["A", "B"]):
        sub = data[data["dataset"] == dataset]
        matrix = sub[cols].astype(float).to_numpy()
        last_im = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=1, aspect="auto")
        ax.set_xticks(np.arange(len(cols)), cols, rotation=38, ha="right", fontweight="bold")
        ax.set_yticks(np.arange(len(sub)), sub["label"], fontweight="bold")
        ax.text(-0.10, 1.05, panel, transform=ax.transAxes, fontsize=18, fontweight="bold")
        ax.text(0.02, 1.05, dataset, transform=ax.transAxes, fontsize=16, fontweight="bold")
        for i in range(matrix.shape[0]):
            for j in range(matrix.shape[1]):
                val = matrix[i, j]
                ax.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=10.5, fontweight="bold", color=("white" if val >= 0.62 else "black"))
    cbar = fig.colorbar(last_im, ax=axes.ravel().tolist(), fraction=0.024, pad=0.02)
    cbar.set_label("Exact decode rate", fontsize=14, fontweight="bold")
    cbar.ax.tick_params(labelsize=12)
    for tick in cbar.ax.get_yticklabels():
        tick.set_fontweight("bold")
    fig.subplots_adjust(left=0.11, right=0.91, bottom=0.25, top=0.88, wspace=0.31)
    out_pdf = figures / "supp_robustness_heatmap.pdf"
    out_png = figures / "supp_robustness_heatmap.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def write_logs(logs: Path) -> None:
    command = " ".join([sys.executable, *sys.argv])
    (logs / "commands_run.sh").write_text(command + "\n", encoding="utf-8")
    try:
        pip_freeze = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True, timeout=30)
    except Exception as exc:
        pip_freeze = f"pip freeze unavailable: {exc}\n"
    (logs / "environment.txt").write_text(f"python={sys.version}\n\n{pip_freeze}", encoding="utf-8")


def write_manifest(root: Path, inputs: dict[str, Path], figures: list[Path], main_changed: bool) -> None:
    method_lines = "\n".join(f"- {METHOD_LABELS[m]}: `{PALETTE[m]}`" for m in METHOD_ORDER)
    text = f"""# MedTrace Result Visual Relayout Manifest

- Created: `{datetime.now().isoformat(timespec='seconds')}`
- Reran main experiments: `no`
- Modified `main.tex`: `{'yes' if main_changed else 'no'}`

## Inputs

- ISIC500 v3 result directory: `{inputs['isic_run']}`
- Kvasir-SEG external modality result directory: `{inputs['kvasir_run']}`
- Kvasir-SEG DWT/DWT+Mask result directory reused from prior completed baseline run: `{inputs['kvasir_dwt_run']}`
- ISIC input files: `summary.json`, `table1_watermark_quality.csv`, `table1_main_baselines.csv`, `table2_region_distortion.csv`, `table3_heldout_robustness.csv`, `table6_candidate_selection.csv`, `table7_jpeg50_gate_tradeoff.csv`, `per_variant_metrics.csv`, `candidate_metrics.csv`
- Kvasir input files: `summary.json`, `table_kvasir_external_modality.csv`, `table_kvasir_candidate_selection.csv`, `source_copies/per_variant_metrics.csv`, `source_copies/candidate_metrics.csv`, plus Kvasir DWT shard `per_variant_metrics.csv`

## Global Visual Style

- Matplotlib only; seaborn was not used.
- Font rcParams set to `Times New Roman`.
- Background is white or very light gray; grid lines use lightweight gray.
- Figures have no plot-level title.
- PDF and PNG were exported with `bbox_inches="tight"`; PNG dpi is `220`.

## Palette

- Warning / arrow / infeasible: `{PALETTE['warning']}`
- Light blue auxiliary: `{PALETTE['light_blue']}`
- Light gray background: `{PALETTE['light_gray']}`
- Ours highlight shade: `{PALETTE['ours_shade']}`

## Method Colors

{method_lines}

## Dataset Encodings

- ISIC500: circle marker or solid fill.
- Kvasir-SEG: square marker or hatch pattern.

## Figure Recommendations

- Recommended for main paper: `fig_residual_heatmap`, `fig_tradeoff_scatter`, `fig_cross_dataset_region_reduction`.
- Optional / backup: `fig_candidate_distribution_multidataset`.
- Supplement only: `supp_robustness_heatmap`.
- `supp_robustness_heatmap` is for supplementary robustness inspection only and should not be used as the main paper figure.

## Claim Boundary

- No clinical safety claim was added.
- No diagnosis preservation claim was added.
- No all-attack robustness claim was added.
- No universal cross-modality robustness claim was added.
- This package only refreshes visual assets and clean figure data; it does not edit paper text.

## Generated Figures

{chr(10).join(f'- `{p.relative_to(root)}`' for p in figures)}
"""
    (root / "MANIFEST.md").write_text(text, encoding="utf-8")


def main() -> None:
    args = parse_args()
    root = Path(args.output_root)
    figures_dir, data_dir, logs_dir = ensure_dirs(root)
    set_style()

    main_tex = Path(args.main_tex)
    main_before = main_tex.read_bytes() if main_tex.exists() else b""

    isic_run = Path(args.isic_run)
    kvasir_run = Path(args.kvasir_run)
    kvasir_dwt_run = Path(args.kvasir_dwt_run)

    isic = load_isic_table(isic_run)
    kvasir = load_kvasir_table(kvasir_run, kvasir_dwt_run)
    combined = add_reductions(pd.concat([isic, kvasir], ignore_index=True, sort=False))
    make_main_tables(combined, data_dir)

    generated: list[Path] = []
    generated += plot_residual_heatmap(isic_run, figures_dir, data_dir)
    generated += plot_tradeoff(combined, figures_dir, data_dir)
    generated += plot_region_reduction(combined, figures_dir, data_dir)
    generated += plot_candidate_distribution(isic_run, kvasir_run, figures_dir, data_dir)
    generated += plot_supp_robustness(combined, figures_dir, data_dir)

    write_logs(logs_dir)
    main_after = main_tex.read_bytes() if main_tex.exists() else b""
    main_changed = main_before != main_after
    write_manifest(
        root,
        {"isic_run": isic_run, "kvasir_run": kvasir_run, "kvasir_dwt_run": kvasir_dwt_run},
        generated,
        main_changed,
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
    print(f"MAIN_TEX_MODIFIED={'yes' if main_changed else 'no'}")


if __name__ == "__main__":
    main()
