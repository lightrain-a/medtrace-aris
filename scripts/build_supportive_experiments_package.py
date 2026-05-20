#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import datetime
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd
from PIL import Image

try:
    from scipy.ndimage import distance_transform_edt
except Exception:  # pragma: no cover
    distance_transform_edt = None


METHODS = ["naive_mask_adaptation", "full_medtrace", "full_medtrace_jpeg50_gate"]
ALL_METHODS = [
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
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build MedTrace supportive experiment figures from existing results.")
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


def ensure_dirs(root: Path) -> tuple[Path, Path, Path, Path]:
    figures = root / "paper_assets" / "figures"
    data = root / "paper_assets" / "figure_data"
    tables = root / "paper_assets" / "tables"
    logs = root / "logs"
    for path in (figures, data, tables, logs):
        path.mkdir(parents=True, exist_ok=True)
    return figures, data, tables, logs


def save_fig(fig: plt.Figure, out_pdf: Path, out_png: Path) -> None:
    fig.savefig(out_pdf, bbox_inches="tight")
    fig.savefig(out_png, dpi=220, bbox_inches="tight")
    plt.close(fig)


def write_df(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def load_kvasir_per_variant(kvasir_run: Path) -> pd.DataFrame:
    return pd.read_csv(kvasir_run / "source_copies" / "per_variant_metrics.csv")


def load_kvasir_candidates(kvasir_run: Path) -> pd.DataFrame:
    return pd.read_csv(kvasir_run / "source_copies" / "candidate_metrics.csv")


def summarize_per_variant(rows: pd.DataFrame, dataset: str) -> pd.DataFrame:
    out = []
    for method in ALL_METHODS:
        g = rows[rows["variant"] == method]
        if g.empty:
            continue
        out.append(
            {
                "dataset": dataset,
                "method": method,
                "clean_edr": pd.to_numeric(g["clean_decode_match"], errors="coerce").mean(),
                "jpeg70_edr": pd.to_numeric(g["jpeg70_decode_match"], errors="coerce").mean(),
                "jpeg50_edr": pd.to_numeric(g["jpeg50_decode_match"], errors="coerce").mean(),
                "psnr": pd.to_numeric(g["psnr"], errors="coerce").mean(),
                "roi_mse": pd.to_numeric(g["roi_mse"], errors="coerce").mean(),
                "boundary_mse": pd.to_numeric(g["boundary_mse"], errors="coerce").mean(),
                "pdr": pd.to_numeric(g["pdr"], errors="coerce").mean(),
            }
        )
    return pd.DataFrame(out)


def load_combined_table(isic_run: Path, kvasir_run: Path, kvasir_dwt_run: Path) -> pd.DataFrame:
    isic = summarize_per_variant(pd.read_csv(isic_run / "per_variant_metrics.csv"), "ISIC500")
    kvasir_trust = load_kvasir_per_variant(kvasir_run)
    dwt_parts = []
    direct = kvasir_dwt_run / "per_variant_metrics.csv"
    if direct.exists():
        dwt_parts.append(pd.read_csv(direct))
    for shard in sorted(kvasir_dwt_run.glob("shard*")):
        path = shard / "per_variant_metrics.csv"
        if path.exists():
            dwt_parts.append(pd.read_csv(path))
    kvasir_rows = pd.concat([kvasir_trust, *dwt_parts], ignore_index=True, sort=False) if dwt_parts else kvasir_trust
    kvasir = summarize_per_variant(kvasir_rows, "Kvasir-SEG")
    combined = pd.concat([isic, kvasir], ignore_index=True, sort=False)
    combined["gate_edr"] = combined[["clean_edr", "jpeg70_edr"]].min(axis=1)
    for dataset, group in combined.groupby("dataset"):
        vanilla = group[group["method"] == "vanilla_trustmark"]
        if vanilla.empty:
            continue
        vanilla = vanilla.iloc[0]
        mask = combined["dataset"] == dataset
        combined.loc[mask, "roi_reduction_percent"] = 100 * (float(vanilla["roi_mse"]) - combined.loc[mask, "roi_mse"]) / max(float(vanilla["roi_mse"]), 1e-12)
        combined.loc[mask, "boundary_reduction_percent"] = 100 * (float(vanilla["boundary_mse"]) - combined.loc[mask, "boundary_mse"]) / max(float(vanilla["boundary_mse"]), 1e-12)
        combined.loc[mask, "pdr_reduction_percent"] = 100 * (float(vanilla["pdr"]) - combined.loc[mask, "pdr"]) / max(float(vanilla["pdr"]), 1e-12)
    return combined


def per_image_reductions(isic_rows: pd.DataFrame, kvasir_rows: pd.DataFrame) -> pd.DataFrame:
    records = []
    for dataset, rows in [("ISIC500", isic_rows), ("Kvasir-SEG", kvasir_rows)]:
        cols = ["image_id", "variant", "roi_mse", "boundary_mse"]
        sub = rows[rows["variant"].isin(["vanilla_trustmark", *METHODS])][cols].copy()
        for col in ["roi_mse", "boundary_mse"]:
            sub[col] = pd.to_numeric(sub[col], errors="coerce")
        pivot = sub.pivot_table(index="image_id", columns="variant", values=["roi_mse", "boundary_mse"], aggfunc="first")
        for image_id, row in pivot.iterrows():
            try:
                v_roi = float(row[("roi_mse", "vanilla_trustmark")])
                v_boundary = float(row[("boundary_mse", "vanilla_trustmark")])
            except Exception:
                continue
            if not np.isfinite(v_roi) or not np.isfinite(v_boundary) or v_roi <= 0 or v_boundary <= 0:
                continue
            for method in METHODS:
                if ("roi_mse", method) not in pivot.columns:
                    continue
                roi = row.get(("roi_mse", method), np.nan)
                boundary = row.get(("boundary_mse", method), np.nan)
                if not np.isfinite(roi) or not np.isfinite(boundary):
                    continue
                records.append(
                    {
                        "dataset": dataset,
                        "image_id": image_id,
                        "method": method,
                        "roi_reduction_percent": 100 * (v_roi - float(roi)) / v_roi,
                        "boundary_reduction_percent": 100 * (v_boundary - float(boundary)) / v_boundary,
                        "roi_improved": float(roi) < v_roi,
                        "boundary_improved": float(boundary) < v_boundary,
                    }
                )
    return pd.DataFrame(records)


def plot_per_image_distribution(df: pd.DataFrame, figures: Path, data_dir: Path, tables: Path) -> tuple[list[Path], pd.DataFrame]:
    write_df(df, data_dir / "fig_per_image_region_improvement_data.csv")
    metrics = [("roi_reduction_percent", "ROI reduction vs Vanilla (%)"), ("boundary_reduction_percent", "Boundary reduction vs Vanilla (%)")]
    datasets = ["ISIC500", "Kvasir-SEG"]
    offsets = {"naive_mask_adaptation": -0.24, "full_medtrace": 0.0, "full_medtrace_jpeg50_gate": 0.24}
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 4.15), sharey=False)
    for ax, (metric, ylabel) in zip(axes, metrics):
        positions, data, colors = [], [], []
        for base, dataset in enumerate(datasets):
            for method in METHODS:
                vals = df[(df["dataset"] == dataset) & (df["method"] == method)][metric].dropna().to_numpy()
                positions.append(base + offsets[method])
                data.append(vals)
                colors.append(PALETTE[method])
        parts = ax.violinplot(data, positions=positions, widths=0.20, showmeans=False, showmedians=False, showextrema=False)
        for body, color in zip(parts["bodies"], colors):
            body.set_facecolor(color)
            body.set_edgecolor("#333333")
            body.set_alpha(0.34)
            body.set_linewidth(0.7)
        box = ax.boxplot(data, positions=positions, widths=0.12, patch_artist=True, showfliers=False, medianprops={"color": "#111111", "linewidth": 1.8})
        for patch, color in zip(box["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.82)
            patch.set_edgecolor("#333333")
        for x, vals in zip(positions, data):
            if len(vals) == 0:
                continue
            med = float(np.median(vals))
            ax.text(x, med + 2.0, f"{med:.0f}", ha="center", va="bottom", fontsize=10.5, fontweight="bold")
        ax.axhline(0, color=PALETTE["warning"], lw=1.1, ls="--")
        ax.set_xticks(range(len(datasets)), datasets, fontweight="bold")
        ax.set_ylabel(ylabel, fontweight="bold")
        ax.grid(True, axis="y")
        ax.set_axisbelow(True)
        for tick in ax.get_yticklabels():
            tick.set_fontweight("bold")
    handles = [Patch(facecolor=PALETTE[m], edgecolor="#333333", label=SHORT_LABELS[m]) for m in METHODS]
    axes[1].legend(handles=handles, frameon=False, loc="lower right")
    out_pdf = figures / "fig_per_image_region_improvement.pdf"
    out_png = figures / "fig_per_image_region_improvement.png"
    save_fig(fig, out_pdf, out_png)

    summary = (
        df.groupby(["dataset", "method"])
        .agg(
            roi_reduction_mean=("roi_reduction_percent", "mean"),
            roi_reduction_median=("roi_reduction_percent", "median"),
            boundary_reduction_mean=("boundary_reduction_percent", "mean"),
            boundary_reduction_median=("boundary_reduction_percent", "median"),
            fraction_roi_improved=("roi_improved", "mean"),
            fraction_boundary_improved=("boundary_improved", "mean"),
        )
        .reset_index()
    )
    tex = summary.copy()
    tex["method"] = tex["method"].map(SHORT_LABELS)
    tex["dataset"] = tex["dataset"].astype(str)
    latex = tex.to_latex(index=False, float_format=lambda x: f"{x:.2f}", escape=False)
    (tables / "table_region_reduction_summary.tex").write_text(latex, encoding="utf-8")
    return [out_pdf, out_png], summary


def simulate_gate_curve(isic_candidates: pd.DataFrame, kvasir_candidates: pd.DataFrame) -> pd.DataFrame:
    gates = [
        ("clean_only", "Clean only", ["candidate_pass_clean"]),
        ("clean_jpeg70", "Clean+JPEG70", ["candidate_pass_clean", "candidate_pass_jpeg70"]),
        ("clean_jpeg70_jpeg50", "Clean+JPEG70+JPEG50", ["candidate_pass_clean", "candidate_pass_jpeg70", "candidate_pass_jpeg50"]),
    ]
    rows = []
    for dataset, candidates in [("ISIC500", isic_candidates), ("Kvasir-SEG", kvasir_candidates)]:
        cand = candidates.copy()
        for col in ["roi_mse", "boundary_mse", "clean_decode_match", "jpeg70_decode_match", "jpeg50_decode_match"]:
            cand[col] = pd.to_numeric(cand[col], errors="coerce")
        for gate_id, gate_label, gate_cols in gates:
            selected = []
            fallback_count = 0
            for image_id, group in cand.groupby("image_id"):
                mask = np.ones(len(group), dtype=bool)
                for col in gate_cols:
                    mask &= pd.to_numeric(group[col], errors="coerce").fillna(0).to_numpy() > 0.5
                pool = group[mask]
                if pool.empty:
                    pool = group
                    fallback_count += 1
                pick = pool.sort_values(["roi_mse", "boundary_mse"], ascending=True).iloc[0]
                selected.append(pick)
            sel = pd.DataFrame(selected)
            rows.append(
                {
                    "dataset": dataset,
                    "gate_id": gate_id,
                    "gate_label": gate_label,
                    "roi_mse": sel["roi_mse"].mean(),
                    "boundary_mse": sel["boundary_mse"].mean(),
                    "clean_edr": sel["clean_decode_match"].mean(),
                    "jpeg70_edr": sel["jpeg70_decode_match"].mean(),
                    "gate_edr": min(sel["clean_decode_match"].mean(), sel["jpeg70_decode_match"].mean()),
                    "jpeg50_edr": sel["jpeg50_decode_match"].mean(),
                    "fallback_fraction": fallback_count / max(1, sel.shape[0]),
                    "num_images": sel.shape[0],
                }
            )
    return pd.DataFrame(rows)


def plot_gate_curve(df: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    write_df(df, data_dir / "fig_gate_operating_curve_data.csv")
    fig, ax = plt.subplots(figsize=(6.6, 4.25))
    markers = {"ISIC500": "o", "Kvasir-SEG": "s"}
    colors = {"ISIC500": PALETTE["full_medtrace"], "Kvasir-SEG": PALETTE["full_medtrace_jpeg50_gate"]}
    order = ["clean_only", "clean_jpeg70", "clean_jpeg70_jpeg50"]
    for dataset, sub in df.groupby("dataset"):
        sub = sub.set_index("gate_id").loc[order].reset_index()
        ax.plot(sub["roi_mse"], sub["jpeg50_edr"], color=colors[dataset], lw=2.4, marker=markers[dataset], markersize=8.5, label=dataset)
        for i in range(len(sub) - 1):
            ax.annotate(
                "",
                xy=(sub.iloc[i + 1]["roi_mse"], sub.iloc[i + 1]["jpeg50_edr"]),
                xytext=(sub.iloc[i]["roi_mse"], sub.iloc[i]["jpeg50_edr"]),
                arrowprops=dict(arrowstyle="-|>", color=PALETTE["warning"], lw=1.7, shrinkA=8, shrinkB=8),
            )
        for _, row in sub.iterrows():
            ax.text(row["roi_mse"] + 0.03, row["jpeg50_edr"] + 0.012, row["gate_label"].replace("+", "+\n"), fontsize=10.5, fontweight="bold")
    ax.set_xlabel("Selected ROI MSE (lower is better)", fontweight="bold")
    ax.set_ylabel("JPEG50 EDR (higher is better)", fontweight="bold")
    ax.grid(True)
    ax.set_axisbelow(True)
    for tick in ax.get_xticklabels() + ax.get_yticklabels():
        tick.set_fontweight("bold")
    ax.legend(frameon=False, loc="lower right")
    out_pdf = figures / "fig_gate_operating_curve.pdf"
    out_png = figures / "fig_gate_operating_curve.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def residual_bin_masks(mask: np.ndarray) -> dict[str, np.ndarray]:
    if distance_transform_edt is None:
        raise RuntimeError("scipy.ndimage.distance_transform_edt is required for residual localization.")
    mask = mask.astype(bool)
    dist_in = distance_transform_edt(mask)
    dist_out = distance_transform_edt(~mask)
    boundary = ((mask & (dist_in <= 3)) | ((~mask) & (dist_out <= 3)))
    inside = mask & ~boundary
    near = (~mask) & (dist_out > 3) & (dist_out <= 16)
    far = (~mask) & (dist_out > 16)
    return {
        "inside ROI": inside,
        "boundary band": boundary,
        "near outside": near,
        "far outside": far,
    }


def residual_profile(isic_run: Path) -> pd.DataFrame:
    rows = []
    method_files = {
        "vanilla_trustmark": "vanilla_trustmark.png",
        "naive_mask_adaptation": "naive_mask_adaptation.png",
        "full_medtrace": "full_medtrace.png",
        "full_medtrace_jpeg50_gate": "full_medtrace_jpeg50_gate.png",
    }
    audits = []
    for audit in sorted(isic_run.glob("shard*/audit/*")):
        required = ["clean.png", "mask.png", *method_files.values()]
        if all((audit / name).exists() for name in required):
            audits.append(audit)
    audits = audits[:24]
    for audit in audits:
        clean = np.asarray(Image.open(audit / "clean.png").convert("RGB"), dtype=np.float32)
        mask = np.asarray(Image.open(audit / "mask.png").convert("L")) > 127
        bins = residual_bin_masks(mask)
        for method, filename in method_files.items():
            img = np.asarray(Image.open(audit / filename).convert("RGB"), dtype=np.float32)
            energy = np.sum((img - clean) ** 2, axis=2)
            total = float(energy.sum())
            if total <= 0:
                continue
            for region, region_mask in bins.items():
                rows.append(
                    {
                        "dataset": "ISIC500",
                        "image_id": audit.name,
                        "method": method,
                        "distance_region": region,
                        "residual_energy": float(energy[region_mask].sum()),
                        "fraction_residual_energy": float(energy[region_mask].sum() / total),
                        "num_pixels": int(region_mask.sum()),
                        "source_dir": str(audit),
                    }
                )
    rows.append(
        {
            "dataset": "Kvasir-SEG",
            "image_id": "NOT_AVAILABLE",
            "method": "NOT_AVAILABLE",
            "distance_region": "NOT_AVAILABLE",
            "residual_energy": np.nan,
            "fraction_residual_energy": np.nan,
            "num_pixels": 0,
            "source_dir": "No saved residual-map/audit image directory was present in the Kvasir package.",
        }
    )
    return pd.DataFrame(rows)


def plot_residual_profile(df: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    write_df(df, data_dir / "fig_residual_localization_profile_data.csv")
    plot_df = df[df["dataset"] == "ISIC500"].copy()
    summary = plot_df.groupby(["method", "distance_region"])["fraction_residual_energy"].mean().reset_index()
    bins = ["inside ROI", "boundary band", "near outside", "far outside"]
    x = np.arange(len(bins))
    fig, ax = plt.subplots(figsize=(7.0, 4.15))
    for method in ["vanilla_trustmark", "naive_mask_adaptation", "full_medtrace", "full_medtrace_jpeg50_gate"]:
        vals = [float(summary[(summary["method"] == method) & (summary["distance_region"] == b)]["fraction_residual_energy"].iloc[0]) for b in bins]
        ax.plot(x, vals, marker="o", lw=2.4, markersize=7.5, color=PALETTE[method], label=SHORT_LABELS[method])
    ax.set_xticks(x, bins, rotation=15, ha="right", fontweight="bold")
    ax.set_ylabel("Fraction of residual energy", fontweight="bold")
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=1.0))
    ax.grid(True, axis="y")
    ax.set_axisbelow(True)
    for tick in ax.get_yticklabels():
        tick.set_fontweight("bold")
    ax.legend(frameon=False, loc="upper right")
    out_pdf = figures / "fig_residual_localization_profile.pdf"
    out_png = figures / "fig_residual_localization_profile.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def selector_gain(isic_rows: pd.DataFrame, kvasir_rows: pd.DataFrame) -> pd.DataFrame:
    records = []
    non_naive = {"boundary_aware", "energy_redistribution", "lcdp_cap", "lcdp_texture", "lcdp_safe_bg"}
    for dataset, rows in [("ISIC500", isic_rows), ("Kvasir-SEG", kvasir_rows)]:
        sub = rows[rows["variant"].isin(["naive_mask_adaptation", "full_medtrace"])].copy()
        for image_id, group in sub.groupby("image_id"):
            naive = group[group["variant"] == "naive_mask_adaptation"]
            med = group[group["variant"] == "full_medtrace"]
            if naive.empty or med.empty:
                continue
            med_row = med.iloc[0]
            if str(med_row.get("selected_candidate_type", "")) not in non_naive:
                continue
            naive_row = naive.iloc[0]
            records.append(
                {
                    "dataset": dataset,
                    "image_id": image_id,
                    "selected_candidate_type": med_row["selected_candidate_type"],
                    "gain_roi": float(naive_row["roi_mse"]) - float(med_row["roi_mse"]),
                    "gain_boundary": float(naive_row["boundary_mse"]) - float(med_row["boundary_mse"]),
                    "naive_roi_mse": float(naive_row["roi_mse"]),
                    "medtrace_roi_mse": float(med_row["roi_mse"]),
                    "naive_boundary_mse": float(naive_row["boundary_mse"]),
                    "medtrace_boundary_mse": float(med_row["boundary_mse"]),
                }
            )
    return pd.DataFrame(records)


def plot_selector_gain(df: pd.DataFrame, figures: Path, data_dir: Path) -> list[Path]:
    write_df(df, data_dir / "fig_selector_gain_over_naive_data.csv")
    fig, axes = plt.subplots(1, 2, figsize=(8.1, 3.8), sharey=False)
    metrics = [("gain_roi", "ROI MSE gain over Naive"), ("gain_boundary", "Boundary MSE gain over Naive")]
    datasets = ["ISIC500", "Kvasir-SEG"]
    colors = {"ISIC500": PALETTE["full_medtrace"], "Kvasir-SEG": PALETTE["full_medtrace_jpeg50_gate"]}
    for ax, (metric, ylabel) in zip(axes, metrics):
        data = [df[df["dataset"] == d][metric].dropna().to_numpy() for d in datasets]
        parts = ax.violinplot(data, positions=np.arange(len(datasets)), widths=0.55, showmeans=False, showmedians=False, showextrema=False)
        for body, dataset in zip(parts["bodies"], datasets):
            body.set_facecolor(colors[dataset])
            body.set_alpha(0.35)
            body.set_edgecolor("#333333")
        box = ax.boxplot(data, positions=np.arange(len(datasets)), widths=0.26, showfliers=False, patch_artist=True, medianprops={"color": "#111111", "linewidth": 1.8})
        for patch, dataset in zip(box["boxes"], datasets):
            patch.set_facecolor(colors[dataset])
            patch.set_alpha(0.82)
        for idx, vals in enumerate(data):
            n = len(vals)
            if n:
                med = float(np.median(vals))
                ax.text(idx, med, f"n={n}\nmed={med:.2f}", ha="center", va="bottom", fontsize=11, fontweight="bold")
        ax.axhline(0, color=PALETTE["warning"], lw=1.1, ls="--")
        ax.set_xticks(np.arange(len(datasets)), datasets, fontweight="bold")
        ax.set_ylabel(ylabel, fontweight="bold")
        ax.grid(True, axis="y")
        ax.set_axisbelow(True)
    out_pdf = figures / "fig_selector_gain_over_naive.pdf"
    out_png = figures / "fig_selector_gain_over_naive.png"
    save_fig(fig, out_pdf, out_png)
    return [out_pdf, out_png]


def write_main_tables(combined: pd.DataFrame, data_dir: Path) -> None:
    write_df(
        combined[
            [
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
        ],
        data_dir / "table_main_restructured.csv",
    )
    secondary = combined[["dataset", "method", "pdr", "pdr_reduction_percent"]].copy()
    secondary["notes"] = "PDR is a secondary allocation ratio and should not be used alone as a method-quality judgment."
    write_df(secondary, data_dir / "table_secondary_pdr.csv")


def write_logs(logs: Path) -> None:
    (logs / "commands_run.sh").write_text(" ".join([sys.executable, *sys.argv]) + "\n", encoding="utf-8")
    try:
        env = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True, timeout=30)
    except Exception as exc:
        env = f"pip freeze unavailable: {exc}\n"
    (logs / "environment.txt").write_text(f"python={sys.version}\n\n{env}", encoding="utf-8")


def write_manifest(root: Path, inputs: dict[str, Path], summary: pd.DataFrame, main_changed: bool, residual_available: bool) -> None:
    med_rows = summary[summary["method"].isin(["full_medtrace", "full_medtrace_jpeg50_gate"])]
    metric_lines = []
    for _, row in med_rows.iterrows():
        metric_lines.append(
            f"- {row['dataset']} / {SHORT_LABELS[row['method']]}: ROI median `{row['roi_reduction_median']:.2f}%`, "
            f"Boundary median `{row['boundary_reduction_median']:.2f}%`, ROI-improved fraction `{row['fraction_roi_improved']:.3f}`, "
            f"Boundary-improved fraction `{row['fraction_boundary_improved']:.3f}`."
        )
    text = f"""# MedTrace Supportive Experiments Manifest

- Created: `{datetime.now().isoformat(timespec='seconds')}`
- Reran experiments or sweeps: `no`
- Modified `main.tex`: `{'yes' if main_changed else 'no'}`

## Inputs

- ISIC500 v3 result directory: `{inputs['isic_run']}`
- Kvasir-SEG external modality result directory: `{inputs['kvasir_run']}`
- Kvasir DWT/DWT+Mask directory reused only for table CSV continuity: `{inputs['kvasir_dwt_run']}`

## Figure Provenance

- `fig_per_image_region_improvement`: computed from existing ISIC500 and Kvasir-SEG `per_variant_metrics.csv`.
- `fig_gate_operating_curve`: computed from existing ISIC500 and Kvasir-SEG `candidate_metrics.csv`; no sweep was rerun.
- `fig_residual_localization_profile`: computed from existing ISIC500 audit clean/mask/watermarked images. Kvasir residual-map profile available: `{str(residual_available).lower()}`.
- `fig_selector_gain_over_naive`: computed from existing ISIC500 and Kvasir-SEG `per_variant_metrics.csv`.
- `table_main_restructured` and `table_secondary_pdr`: computed from existing result CSVs only.

## Per-Image Improvement Summary

{chr(10).join(metric_lines)}

## Figure Recommendations

- Recommended for main paper: `fig_per_image_region_improvement`, `fig_gate_operating_curve`, `fig_residual_localization_profile`.
- Optional main/back-up figure: `fig_selector_gain_over_naive`.
- Not generated: full held-out robustness heatmap.

## Claim Boundary

- No clinical safety claim was added.
- No diagnosis preservation claim was added.
- No all-attack robustness claim was added.
- No universal cross-modality robustness claim was added.
- Held-out robustness weaknesses are intentionally not promoted as a main-paper figure here.

## Visual Style

- Matplotlib only; no seaborn.
- Times New Roman rcParams, large/bold labels, no plot titles, lightweight gray grid.
- Medical blue-green palette: Vanilla `#6C757D`, Naive `#F4A261`, DWT `#8C6D1F`, DWT+Mask `#CC8B00`, MedTrace `#2A9D8F`, MedTrace-J50 `#1F4E79`, warning/arrow `#D62828`, auxiliary `#8ECAE6`, background `#F7F7F7`.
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

    isic_rows = pd.read_csv(isic_run / "per_variant_metrics.csv")
    kvasir_rows = load_kvasir_per_variant(kvasir_run)
    combined = load_combined_table(isic_run, kvasir_run, kvasir_dwt_run)
    write_main_tables(combined, data_dir)

    generated: list[Path] = []
    improvement = per_image_reductions(isic_rows, kvasir_rows)
    figs, summary = plot_per_image_distribution(improvement, figures, data_dir, tables)
    generated += figs

    gate_df = simulate_gate_curve(pd.read_csv(isic_run / "candidate_metrics.csv"), load_kvasir_candidates(kvasir_run))
    generated += plot_gate_curve(gate_df, figures, data_dir)

    residual_df = residual_profile(isic_run)
    generated += plot_residual_profile(residual_df, figures, data_dir)

    gain_df = selector_gain(isic_rows, kvasir_rows)
    generated += plot_selector_gain(gain_df, figures, data_dir)

    write_logs(logs)
    main_after = main_tex.read_bytes() if main_tex.exists() else b""
    main_changed = main_before != main_after
    write_manifest(
        root,
        {"isic_run": isic_run, "kvasir_run": kvasir_run, "kvasir_dwt_run": kvasir_dwt_run},
        summary,
        main_changed,
        residual_available=False,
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
    print(f"RERAN_EXPERIMENTS=no")
    print(f"MAIN_TEX_MODIFIED={'yes' if main_changed else 'no'}")


if __name__ == "__main__":
    main()
