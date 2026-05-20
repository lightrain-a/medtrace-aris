#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Iterable

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


METHOD_LABELS = {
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

CANDIDATE_LABELS = {
    "naive_mask_adaptation": "Naive",
    "lcdp_safe_bg": "LCDP safe-bg",
    "boundary_aware": "Boundary",
    "energy_redistribution": "Energy redist.",
    "lcdp_cap": "LCDP cap",
    "vanilla": "Vanilla",
    "none": "None",
}

CANDIDATE_ORDER = [
    "naive_mask_adaptation",
    "lcdp_safe_bg",
    "boundary_aware",
    "energy_redistribution",
    "lcdp_cap",
    "vanilla",
    "none",
]

COLORS = {
    "Vanilla": "#4b5563",
    "Naive": "#2563eb",
    "DWT": "#a16207",
    "DWT+Mask": "#ca8a04",
    "MedTrace": "#059669",
    "MedTrace-J50": "#dc2626",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build MedTrace ISIC500 v3 paper figure/table assets.")
    parser.add_argument(
        "--bundle-dir",
        type=Path,
        default=Path("/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60"),
    )
    parser.add_argument("--figure-dir", type=Path, default=Path("paper_assets/figures"))
    parser.add_argument("--table-dir", type=Path, default=Path("paper_assets/tables"))
    parser.add_argument("--figure-data-dir", type=Path, default=Path("paper_assets/figure_data"))
    parser.add_argument("--num-residual-samples", type=int, default=6)
    return parser.parse_args()


def set_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "Times New Roman",
            "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
            "mathtext.fontset": "stix",
            "font.size": 15,
            "axes.labelsize": 17,
            "xtick.labelsize": 14,
            "ytick.labelsize": 14,
            "legend.fontsize": 14,
            "axes.linewidth": 1.1,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )


def save_figure(fig: plt.Figure, out_base: Path) -> None:
    out_base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_base.with_suffix(".pdf"), dpi=220, bbox_inches="tight")
    fig.savefig(out_base.with_suffix(".png"), dpi=220, bbox_inches="tight")
    plt.close(fig)


def read_csv(bundle: Path, name: str) -> pd.DataFrame:
    path = bundle / name
    if not path.exists():
        raise FileNotFoundError(path)
    return pd.read_csv(path)


def method_label(method: str) -> str:
    return METHOD_LABELS.get(str(method), str(method))


def ordered_methods(df: pd.DataFrame, method_col: str = "method") -> pd.DataFrame:
    out = df.copy()
    out[method_col] = pd.Categorical(out[method_col].astype(str), categories=METHOD_ORDER, ordered=True)
    return out.sort_values(method_col).assign(label=lambda x: x[method_col].astype(str).map(method_label))


def clean_main_table(bundle: Path) -> pd.DataFrame:
    main = read_csv(bundle, "table1_main_baselines.csv")
    region = read_csv(bundle, "table2_region_distortion.csv")
    df = main.merge(region[["method", "roi_mse", "boundary_mse", "pdr"]], on="method", how="outer")
    per_variant_path = bundle / "per_variant_metrics.csv"
    if per_variant_path.exists():
        per_variant = pd.read_csv(per_variant_path)
        metric_cols = [col for col in ["clean_edr", "jpeg70_edr", "jpeg50_edr", "psnr", "ssim"] if col not in per_variant.columns]
        per_variant = per_variant.rename(
            columns={
                "variant": "method",
                "clean_decode_match": "clean_edr",
                "jpeg70_decode_match": "jpeg70_edr",
                "jpeg50_decode_match": "jpeg50_edr",
            }
        )
        metric_cols = [col for col in ["clean_edr", "jpeg70_edr", "jpeg50_edr", "psnr", "ssim"] if col in per_variant.columns]
        per_variant_summary = per_variant.groupby("method", as_index=False)[metric_cols].mean(numeric_only=True)
    else:
        per_variant_summary = pd.DataFrame()
    gate_path = bundle / "table7_jpeg50_gate_tradeoff.csv"
    if gate_path.exists():
        gate = pd.read_csv(gate_path)
        gate_cols = ["method", "clean_edr", "jpeg70_edr", "jpeg50_edr", "psnr", "ssim"]
        gate = gate[[col for col in gate_cols if col in gate.columns]]
        df = df.set_index("method")
        for _, row in gate.iterrows():
            method = str(row["method"])
            if method not in df.index:
                df.loc[method, :] = np.nan
            for col in gate.columns:
                if col == "method":
                    continue
                if col not in df.columns:
                    df[col] = np.nan
                if pd.isna(df.loc[method, col]):
                    df.loc[method, col] = row[col]
        df = df.reset_index()
    if not per_variant_summary.empty:
        df = df.set_index("method")
        for _, row in per_variant_summary.iterrows():
            method = str(row["method"])
            if method not in df.index:
                continue
            for col in per_variant_summary.columns:
                if col == "method":
                    continue
                if col not in df.columns:
                    df[col] = np.nan
                if pd.isna(df.loc[method, col]):
                    df.loc[method, col] = row[col]
        df = df.reset_index()
    return ordered_methods(df)


def format_float(value: object, digits: int = 3) -> str:
    if value is None:
        return ""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    if math.isnan(f):
        return ""
    return f"{f:.{digits}f}"


def latex_escape(value: object) -> str:
    text = str(value)
    return (
        text.replace("\\", r"\textbackslash{}")
        .replace("&", r"\&")
        .replace("%", r"\%")
        .replace("$", r"\$")
        .replace("#", r"\#")
        .replace("_", r"\_")
    )


def write_latex_table(
    df: pd.DataFrame,
    out_path: Path,
    columns: list[str],
    headers: list[str],
    digits: dict[str, int] | None = None,
) -> None:
    digits = digits or {}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    def col_align(col: str) -> str:
        return "l" if col in {"label", "candidate_label", "selection_gate"} else "r"

    lines = [
        r"\begin{tabular}{" + "".join(col_align(col) for col in columns) + "}",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
    ]
    for _, row in df.iterrows():
        cells = []
        for col in columns:
            value = row.get(col, "")
            if col == "label" or not isinstance(value, (int, float, np.integer, np.floating)):
                cells.append(latex_escape(value))
            else:
                cells.append(format_float(value, digits.get(col, 3)))
        lines.append(" & ".join(cells) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}", ""])
    out_path.write_text("\n".join(lines), encoding="utf-8")


def localize_bundle_path(path_value: str, bundle: Path) -> Path:
    path = Path(str(path_value))
    if path.exists():
        return path
    marker = "medtrace_bibm_isic500_v3_baselines_q_bch5_60"
    parts = str(path).split(marker, 1)
    if len(parts) == 2:
        candidate = bundle / parts[1].lstrip("/")
        if candidate.exists():
            return candidate
    return path


def select_residual_samples(manifest: pd.DataFrame, bundle: Path, n: int) -> list[str]:
    required = {"vanilla_trustmark", "naive_mask_adaptation", "full_medtrace", "full_medtrace_jpeg50_gate"}
    selected = []
    for image_id, group in manifest.groupby("image_id", sort=True):
        variants = set(group["variant"].astype(str))
        if required.issubset(variants):
            audit_dir = localize_bundle_path(group.iloc[0]["watermarked_path"], bundle).parent
            if (audit_dir / "clean.png").exists() and (audit_dir / "mask.png").exists():
                selected.append(str(image_id))
        if len(selected) >= n:
            break
    if not selected:
        raise RuntimeError("No residual visualization samples have all required variants.")
    return selected


def plot_residual_heatmap(bundle: Path, figure_dir: Path, data_dir: Path, n: int) -> None:
    manifest = read_csv(bundle, "paper_visualizations/residual_samples/residual_visualization_manifest.csv")
    sample_ids = select_residual_samples(manifest, bundle, n)
    rows = []
    for image_id in sample_ids:
        group = manifest[manifest["image_id"].astype(str) == image_id]
        sample = {"image_id": image_id}
        audit_dir = localize_bundle_path(group.iloc[0]["watermarked_path"], bundle).parent
        sample["Original"] = audit_dir / "clean.png"
        sample["Lesion Mask"] = audit_dir / "mask.png"
        for variant, label in [
            ("vanilla_trustmark", "Vanilla"),
            ("naive_mask_adaptation", "Naive"),
            ("full_medtrace", "MedTrace"),
            ("full_medtrace_jpeg50_gate", "MedTrace-J50"),
        ]:
            row = group[group["variant"].astype(str) == variant].iloc[0]
            sample[label] = localize_bundle_path(row["residual_heatmap_path"], bundle)
        rows.append(sample)

    clean_rows = []
    for row in rows:
        clean_rows.append({k: str(v) for k, v in row.items()})
    pd.DataFrame(clean_rows).to_csv(data_dir / "fig_residual_heatmap_data.csv", index=False)

    columns = ["Original", "Lesion Mask", "Vanilla", "Naive", "MedTrace", "MedTrace-J50"]
    fig, axes = plt.subplots(len(rows), len(columns), figsize=(2.25 * len(columns), 1.95 * len(rows)))
    if len(rows) == 1:
        axes = np.expand_dims(axes, 0)
    for col_idx, col in enumerate(columns):
        axes[0, col_idx].set_xlabel(col, fontsize=16, labelpad=8)
        axes[0, col_idx].xaxis.set_label_position("top")
    for row_idx, sample in enumerate(rows):
        for col_idx, col in enumerate(columns):
            ax = axes[row_idx, col_idx]
            img = mpimg.imread(sample[col])
            ax.imshow(img)
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_visible(False)
        axes[row_idx, 0].set_ylabel(sample["image_id"].replace("ISIC_", "#"), fontsize=13, rotation=0, labelpad=24, va="center")
    fig.subplots_adjust(wspace=0.025, hspace=0.045)
    save_figure(fig, figure_dir / "fig_residual_heatmap")


def plot_tradeoff_scatter(bundle: Path, figure_dir: Path, data_dir: Path) -> None:
    df = clean_main_table(bundle)
    data = df[["method", "label", "roi_mse", "pdr", "jpeg50_edr", "jpeg70_edr"]].copy()
    data.to_csv(data_dir / "fig_tradeoff_scatter_data.csv", index=False)
    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    for _, row in data.iterrows():
        label = row["label"]
        ax.scatter(
            row["roi_mse"],
            row["jpeg50_edr"],
            s=115,
            color=COLORS.get(label, "#111827"),
            edgecolor="white",
            linewidth=1.0,
            zorder=3,
        )
        offset = (7, 6)
        if label == "DWT":
            offset = (-40, 5)
        if label == "DWT+Mask":
            offset = (6, -15)
        ax.annotate(label, (row["roi_mse"], row["jpeg50_edr"]), xytext=offset, textcoords="offset points", fontsize=14)
    mt = data[data["method"].astype(str) == "full_medtrace"].iloc[0]
    j50 = data[data["method"].astype(str) == "full_medtrace_jpeg50_gate"].iloc[0]
    ax.annotate(
        "",
        xy=(j50["roi_mse"], j50["jpeg50_edr"]),
        xytext=(mt["roi_mse"], mt["jpeg50_edr"]),
        arrowprops={"arrowstyle": "->", "linewidth": 1.8, "color": "#991b1b"},
    )
    ax.set_xlabel("ROI MSE (lower is better)")
    ax.set_ylabel("JPEG50 EDR (higher is better)")
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.32)
    ax.set_ylim(0.55, 1.03)
    save_figure(fig, figure_dir / "fig_tradeoff_scatter")


def plot_candidate_selection(bundle: Path, figure_dir: Path, data_dir: Path) -> None:
    df = read_csv(bundle, "table6_candidate_selection.csv")
    df = df[df["variant"].astype(str) == "full_medtrace"].copy()
    df = df[df["candidate_type"].astype(str).isin(CANDIDATE_ORDER)].copy()
    df["candidate_type"] = pd.Categorical(df["candidate_type"].astype(str), categories=CANDIDATE_ORDER, ordered=True)
    df = df.sort_values("candidate_type")
    df["label"] = df["candidate_type"].astype(str).map(CANDIDATE_LABELS)
    df.to_csv(data_dir / "fig_candidate_selection_data.csv", index=False)
    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    y = np.arange(len(df))
    colors = ["#2563eb", "#059669", "#0f766e", "#65a30d", "#7c3aed", "#4b5563", "#9ca3af"]
    ax.barh(y, df["selected_ratio"], color=colors[: len(df)], edgecolor="white", linewidth=0.8)
    ax.set_yticks(y)
    ax.set_yticklabels(df["label"])
    ax.invert_yaxis()
    ax.set_xlabel("Selected ratio")
    ax.set_xlim(0, max(0.55, float(df["selected_ratio"].max()) * 1.18))
    for yi, (_, row) in zip(y, df.iterrows()):
        ax.text(row["selected_ratio"] + 0.01, yi, f"{int(row['selected_count'])} ({row['selected_ratio']:.1%})", va="center", fontsize=13)
    ax.grid(True, axis="x", linestyle="--", linewidth=0.6, alpha=0.3)
    save_figure(fig, figure_dir / "fig_candidate_selection")


def plot_robustness_heatmap(bundle: Path, figure_dir: Path, data_dir: Path) -> None:
    raw = read_csv(bundle, "table3_heldout_robustness.csv")
    raw = ordered_methods(raw)
    columns = [
        ("jpeg90_edr", "JPEG90"),
        ("jpeg70_edr", "JPEG70"),
        ("jpeg50_edr", "JPEG50"),
        ("blur1_edr", "Blur"),
        ("noise4_edr", "Noise"),
        ("resize50_edr", "Resize"),
        ("crop95_edr", "Crop"),
        ("hist_eq_edr", "HistEq"),
        ("rotation5_edr", "Rot+5"),
        ("rotation-5_edr", "Rot-5"),
    ]
    data = raw[["label"] + [c for c, _ in columns]].copy()
    data.columns = ["Method"] + [label for _, label in columns]
    data.to_csv(data_dir / "fig_robustness_heatmap_data.csv", index=False)
    values = data.drop(columns=["Method"]).to_numpy(dtype=float)
    fig, ax = plt.subplots(figsize=(10.8, 4.9))
    im = ax.imshow(values, cmap="YlGnBu", vmin=0.0, vmax=1.0, aspect="auto")
    ax.set_xticks(np.arange(len(columns)))
    ax.set_xticklabels([label for _, label in columns], rotation=35, ha="right")
    ax.set_yticks(np.arange(len(data)))
    ax.set_yticklabels(data["Method"])
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            color = "white" if values[i, j] < 0.35 or values[i, j] > 0.82 else "#111827"
            ax.text(j, i, f"{values[i, j]:.2f}", ha="center", va="center", fontsize=11, color=color)
    cbar = fig.colorbar(im, ax=ax, fraction=0.026, pad=0.018)
    cbar.set_label("EDR", fontsize=16)
    cbar.ax.tick_params(labelsize=13)
    save_figure(fig, figure_dir / "fig_robustness_heatmap")


def plot_jpeg50_gate_tradeoff(bundle: Path, figure_dir: Path, data_dir: Path) -> None:
    df = read_csv(bundle, "table7_jpeg50_gate_tradeoff.csv")
    df = ordered_methods(df)
    df.to_csv(data_dir / "fig_jpeg50_gate_tradeoff_data.csv", index=False)
    labels = df["label"].tolist()
    x = np.arange(len(labels))
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 4.7), gridspec_kw={"width_ratios": [1.0, 1.35]})
    axes[0].bar(x, df["jpeg50_edr"], color=[COLORS.get(label, "#111827") for label in labels], width=0.62)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(labels, rotation=18, ha="right")
    axes[0].set_ylabel("JPEG50 EDR")
    axes[0].set_ylim(0, 1.08)
    for xi, value in zip(x, df["jpeg50_edr"]):
        axes[0].text(xi, value + 0.025, f"{value:.2f}", ha="center", va="bottom", fontsize=13)
    axes[0].grid(True, axis="y", linestyle="--", linewidth=0.6, alpha=0.3)

    width = 0.34
    axes[1].bar(x - width / 2, df["roi_mse"], width=width, color="#047857", label="ROI MSE")
    axes[1].bar(x + width / 2, df["boundary_mse"], width=width, color="#0f766e", label="Boundary MSE")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels, rotation=18, ha="right")
    axes[1].set_ylabel("MSE (lower is better)")
    axes[1].legend(frameon=False, loc="upper left")
    axes[1].grid(True, axis="y", linestyle="--", linewidth=0.6, alpha=0.3)
    save_figure(fig, figure_dir / "fig_jpeg50_gate_tradeoff")


def plot_radar(bundle: Path, figure_dir: Path, data_dir: Path) -> None:
    df = clean_main_table(bundle)
    df = df[df["method"].astype(str).isin(["vanilla_trustmark", "naive_mask_adaptation", "full_medtrace", "full_medtrace_jpeg50_gate"])].copy()
    metrics = [
        ("clean_edr", "Clean EDR", False),
        ("jpeg70_edr", "JPEG70 EDR", False),
        ("jpeg50_edr", "JPEG50 EDR", False),
        ("psnr", "PSNR", False),
        ("ssim", "SSIM", False),
        ("roi_mse", "Inv. ROI MSE", True),
        ("boundary_mse", "Inv. Boundary MSE", True),
        ("pdr", "Inv. PDR", True),
    ]
    radar = pd.DataFrame({"label": df["label"]})
    for col, label, invert in metrics:
        values = df[col].astype(float)
        if invert:
            values = -values
        denom = float(values.max() - values.min())
        radar[label] = 1.0 if denom == 0 else (values - values.min()) / denom
    radar.to_csv(data_dir / "appendix_radar_normalized_data.csv", index=False)
    labels = [label for _, label, _ in metrics]
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    angles += angles[:1]
    fig = plt.figure(figsize=(7.0, 6.2))
    ax = fig.add_subplot(111, polar=True)
    for _, row in radar.iterrows():
        values = [row[label] for label in labels]
        values += values[:1]
        ax.plot(angles, values, linewidth=2.0, label=row["label"], color=COLORS.get(row["label"], None))
        ax.fill(angles, values, alpha=0.07, color=COLORS.get(row["label"], None))
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=12)
    ax.set_yticks([0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0.25", "0.50", "0.75", "1.00"], fontsize=11)
    ax.set_ylim(0, 1)
    ax.legend(loc="upper right", bbox_to_anchor=(1.28, 1.12), frameon=False)
    save_figure(fig, figure_dir / "appendix_radar_normalized")


def plot_region_distortion(bundle: Path, figure_dir: Path, data_dir: Path) -> None:
    per_image = bundle / "per_variant_metrics.csv"
    if per_image.exists():
        df = pd.read_csv(per_image)
        df = df[df["variant"].astype(str).isin(METHOD_ORDER)].copy()
        df = df[df["roi_mse"].notna()]
        df["label"] = df["variant"].astype(str).map(method_label)
        data = df[["image_id", "variant", "label", "roi_mse", "boundary_mse", "pdr"]].copy()
        data.to_csv(data_dir / "appendix_region_distortion_data.csv", index=False)
        fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.6))
        metrics = [("roi_mse", "ROI MSE"), ("boundary_mse", "Boundary MSE"), ("pdr", "PDR")]
        labels = [METHOD_LABELS[m] for m in METHOD_ORDER]
        for ax, (metric, ylabel) in zip(axes, metrics):
            values = [data[data["variant"].astype(str) == method][metric].astype(float).to_numpy() for method in METHOD_ORDER]
            ax.boxplot(values, tick_labels=labels, showfliers=False, patch_artist=True)
            ax.set_ylabel(ylabel)
            ax.tick_params(axis="x", rotation=32)
            ax.grid(True, axis="y", linestyle="--", linewidth=0.6, alpha=0.3)
    else:
        data = read_csv(bundle, "table2_region_distortion.csv")
        data = ordered_methods(data)
        data.to_csv(data_dir / "appendix_region_distortion_data.csv", index=False)
        fig, axes = plt.subplots(1, 3, figsize=(13.8, 4.6))
        metrics = [("roi_mse", "ROI MSE"), ("boundary_mse", "Boundary MSE"), ("pdr", "PDR")]
        for ax, (metric, ylabel) in zip(axes, metrics):
            ax.bar(data["label"], data[metric], color=[COLORS.get(label, "#111827") for label in data["label"]])
            ax.set_ylabel(ylabel)
            ax.tick_params(axis="x", rotation=32)
            ax.grid(True, axis="y", linestyle="--", linewidth=0.6, alpha=0.3)
    fig.tight_layout(w_pad=2.0)
    save_figure(fig, figure_dir / "appendix_region_distortion")


def write_tables(bundle: Path, table_dir: Path) -> None:
    main = clean_main_table(bundle)
    write_latex_table(
        main,
        table_dir / "table_main_baselines.tex",
        ["label", "clean_edr", "jpeg70_edr", "jpeg50_edr", "psnr", "ssim", "roi_mse", "boundary_mse", "pdr"],
        ["Method", "Clean EDR", "JPEG70 EDR", "JPEG50 EDR", "PSNR", "SSIM", "ROI MSE", "Boundary MSE", "PDR"],
        {"clean_edr": 3, "jpeg70_edr": 3, "jpeg50_edr": 3, "psnr": 2, "ssim": 4, "roi_mse": 3, "boundary_mse": 3, "pdr": 3},
    )

    robust = read_csv(bundle, "table3_heldout_robustness.csv")
    robust = ordered_methods(robust)
    robust_cols = [
        "label",
        "jpeg90_edr",
        "jpeg70_edr",
        "jpeg50_edr",
        "blur1_edr",
        "noise4_edr",
        "resize50_edr",
        "crop95_edr",
        "hist_eq_edr",
        "rotation5_edr",
        "rotation-5_edr",
    ]
    write_latex_table(
        robust,
        table_dir / "table_heldout_robustness.tex",
        robust_cols,
        ["Method", "JPEG90", "JPEG70", "JPEG50", "Blur", "Noise", "Resize", "Crop", "HistEq", "Rot+5", "Rot-5"],
        {col: 3 for col in robust_cols if col != "label"},
    )

    gate = read_csv(bundle, "table7_jpeg50_gate_tradeoff.csv")
    gate = ordered_methods(gate)
    write_latex_table(
        gate,
        table_dir / "table_jpeg50_gate_tradeoff.tex",
        ["label", "selection_gate", "clean_edr", "jpeg70_edr", "jpeg50_edr", "roi_mse", "boundary_mse", "pdr", "psnr", "infeasible_rate"],
        ["Method", "Gate", "Clean EDR", "JPEG70 EDR", "JPEG50 EDR", "ROI MSE", "Boundary MSE", "PDR", "PSNR", "Infeasible"],
        {"clean_edr": 3, "jpeg70_edr": 3, "jpeg50_edr": 3, "roi_mse": 3, "boundary_mse": 3, "pdr": 3, "psnr": 2, "infeasible_rate": 3},
    )

    cand = read_csv(bundle, "table6_candidate_selection.csv")
    cand = cand[cand["variant"].astype(str) == "full_medtrace"].copy()
    cand = cand[cand["candidate_type"].astype(str).isin(CANDIDATE_ORDER)].copy()
    cand["candidate_type"] = pd.Categorical(cand["candidate_type"].astype(str), categories=CANDIDATE_ORDER, ordered=True)
    cand = cand.sort_values("candidate_type")
    cand["candidate_label"] = cand["candidate_type"].astype(str).map(CANDIDATE_LABELS)
    write_latex_table(
        cand,
        table_dir / "table_candidate_selection.tex",
        ["candidate_label", "selected_count", "selected_ratio", "gate_pass_count", "roi_mse_mean", "boundary_mse_mean", "pdr_mean"],
        ["Candidate", "Selected", "Ratio", "Gate Pass", "ROI MSE", "Boundary MSE", "PDR"],
        {"selected_count": 0, "gate_pass_count": 0, "selected_ratio": 3, "roi_mse_mean": 3, "boundary_mse_mean": 3, "pdr_mean": 3},
    )


def copy_clean_data(bundle: Path, data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    clean_main_table(bundle).to_csv(data_dir / "table_main_baselines_clean.csv", index=False)
    for name in [
        "summary.json",
        "table1_main_baselines.csv",
        "table2_region_distortion.csv",
        "table3_heldout_robustness.csv",
        "table6_candidate_selection.csv",
        "table7_jpeg50_gate_tradeoff.csv",
        "figure_tradeoff_data.csv",
    ]:
        src = bundle / name
        if src.exists():
            dst = data_dir / name
            if src.suffix == ".json":
                dst.write_text(json.dumps(json.loads(src.read_text(encoding="utf-8")), indent=2), encoding="utf-8")
            else:
                pd.read_csv(src).to_csv(dst, index=False)


def write_manifest(bundle: Path, figure_dir: Path, table_dir: Path, data_dir: Path) -> None:
    rows = [
        (
            "fig_residual_heatmap",
            "Main",
            "paper_visualizations/residual_samples/residual_visualization_manifest.csv; shard audit images",
            "Original, lesion mask, residual heatmaps for Vanilla/Naive/MedTrace/MedTrace-J50",
            "paper_assets/figures/fig_residual_heatmap.pdf; paper_assets/figures/fig_residual_heatmap.png",
            "paper_assets/figure_data/fig_residual_heatmap_data.csv",
        ),
        (
            "fig_tradeoff_scatter",
            "Main",
            "table1_main_baselines.csv; table2_region_distortion.csv",
            "ROI MSE vs JPEG50 EDR; arrow from MedTrace to MedTrace-J50",
            "paper_assets/figures/fig_tradeoff_scatter.pdf; paper_assets/figures/fig_tradeoff_scatter.png",
            "paper_assets/figure_data/fig_tradeoff_scatter_data.csv",
        ),
        (
            "fig_candidate_selection",
            "Main",
            "table6_candidate_selection.csv",
            "Full MedTrace selected candidate distribution",
            "paper_assets/figures/fig_candidate_selection.pdf; paper_assets/figures/fig_candidate_selection.png",
            "paper_assets/figure_data/fig_candidate_selection_data.csv",
        ),
        (
            "fig_robustness_heatmap",
            "Main",
            "table3_heldout_robustness.csv",
            "Held-out attack EDR heatmap",
            "paper_assets/figures/fig_robustness_heatmap.pdf; paper_assets/figures/fig_robustness_heatmap.png",
            "paper_assets/figure_data/fig_robustness_heatmap_data.csv",
        ),
        (
            "fig_jpeg50_gate_tradeoff",
            "Main",
            "table7_jpeg50_gate_tradeoff.csv",
            "JPEG50 EDR and ROI/Boundary MSE for default vs JPEG50 gate",
            "paper_assets/figures/fig_jpeg50_gate_tradeoff.pdf; paper_assets/figures/fig_jpeg50_gate_tradeoff.png",
            "paper_assets/figure_data/fig_jpeg50_gate_tradeoff_data.csv",
        ),
        (
            "appendix_radar_normalized",
            "Appendix",
            "table1_main_baselines.csv; table2_region_distortion.csv",
            "Min-max normalized visualization-only radar chart",
            "paper_assets/figures/appendix_radar_normalized.pdf; paper_assets/figures/appendix_radar_normalized.png",
            "paper_assets/figure_data/appendix_radar_normalized_data.csv",
        ),
        (
            "appendix_region_distortion",
            "Appendix",
            "per_variant_metrics.csv",
            "Per-image ROI MSE, Boundary MSE, and PDR boxplots",
            "paper_assets/figures/appendix_region_distortion.pdf; paper_assets/figures/appendix_region_distortion.png",
            "paper_assets/figure_data/appendix_region_distortion_data.csv",
        ),
        (
            "table_main_baselines",
            "Main",
            "table1_main_baselines.csv; table2_region_distortion.csv",
            "Clean/JPEG EDR, PSNR/SSIM, ROI/Boundary/PDR",
            "paper_assets/tables/table_main_baselines.tex",
            "paper_assets/figure_data/table_main_baselines_clean.csv",
        ),
        (
            "table_heldout_robustness",
            "Main",
            "table3_heldout_robustness.csv",
            "Held-out attack EDR values",
            "paper_assets/tables/table_heldout_robustness.tex",
            "paper_assets/figure_data/table3_heldout_robustness.csv",
        ),
        (
            "table_jpeg50_gate_tradeoff",
            "Main",
            "table7_jpeg50_gate_tradeoff.csv",
            "Default gate vs JPEG50 gate trade-off",
            "paper_assets/tables/table_jpeg50_gate_tradeoff.tex",
            "paper_assets/figure_data/table7_jpeg50_gate_tradeoff.csv",
        ),
        (
            "table_candidate_selection",
            "Main/Appendix",
            "table6_candidate_selection.csv",
            "Candidate generation, gate-pass, and selected counts",
            "paper_assets/tables/table_candidate_selection.tex",
            "paper_assets/figure_data/table6_candidate_selection.csv",
        ),
    ]
    lines = [
        "# MedTrace ISIC500 v3 Figure/Table Manifest",
        "",
        f"- Input bundle: `{bundle}`",
        "- Scope: experiment result figures and LaTeX tables only; no method overview figure.",
        "",
        "| Asset | Placement | Input file(s) | Metrics / content | Output file(s) | Clean data |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append("| " + " | ".join(f"`{x}`" if i in {0, 2, 4, 5} else x for i, x in enumerate(row)) + " |")
    lines.append("")
    lines.append("Notes: radar chart is normalized and visualization-only; prediction-consistency and clinical-safety claims are intentionally excluded from this package.")
    manifest_path = Path("paper_assets/FIGURE_TABLE_MANIFEST.md")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def assert_inputs(bundle: Path) -> None:
    required = [
        "summary.json",
        "table1_main_baselines.csv",
        "table2_region_distortion.csv",
        "table3_heldout_robustness.csv",
        "table6_candidate_selection.csv",
        "table7_jpeg50_gate_tradeoff.csv",
        "figure_tradeoff_data.csv",
        "paper_visualizations/residual_samples/residual_visualization_manifest.csv",
    ]
    missing = [name for name in required if not (bundle / name).exists()]
    if missing:
        raise FileNotFoundError("Missing required inputs: " + ", ".join(missing))


def main() -> None:
    args = parse_args()
    set_style()
    assert_inputs(args.bundle_dir)
    args.figure_dir.mkdir(parents=True, exist_ok=True)
    args.table_dir.mkdir(parents=True, exist_ok=True)
    args.figure_data_dir.mkdir(parents=True, exist_ok=True)

    copy_clean_data(args.bundle_dir, args.figure_data_dir)
    plot_residual_heatmap(args.bundle_dir, args.figure_dir, args.figure_data_dir, args.num_residual_samples)
    plot_tradeoff_scatter(args.bundle_dir, args.figure_dir, args.figure_data_dir)
    plot_candidate_selection(args.bundle_dir, args.figure_dir, args.figure_data_dir)
    plot_robustness_heatmap(args.bundle_dir, args.figure_dir, args.figure_data_dir)
    plot_jpeg50_gate_tradeoff(args.bundle_dir, args.figure_dir, args.figure_data_dir)
    plot_radar(args.bundle_dir, args.figure_dir, args.figure_data_dir)
    plot_region_distortion(args.bundle_dir, args.figure_dir, args.figure_data_dir)
    write_tables(args.bundle_dir, args.table_dir)
    write_manifest(args.bundle_dir, args.figure_dir, args.table_dir, args.figure_data_dir)
    print(f"Wrote figures to {args.figure_dir}")
    print(f"Wrote tables to {args.table_dir}")
    print(f"Wrote clean figure data to {args.figure_data_dir}")
    print("Wrote paper_assets/FIGURE_TABLE_MANIFEST.md")


if __name__ == "__main__":
    main()
