#!/usr/bin/env python3
"""Plot LCDP boundary-search tradeoffs from existing candidate CSV files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


SELECTED_VARIANTS = [
    "vanilla",
    "plain_clean_jpeg70_balanced",
    "lcdp_clean_jpeg70_balanced",
    "lcdp_jpeg70_first_balanced",
    "lcdp_clean_jpeg70_vanilla_fallback",
]

LABELS = {
    "vanilla": "Vanilla TrustMark",
    "plain_clean_jpeg70_balanced": "Plain mask scaling",
    "lcdp_clean_jpeg70_balanced": "LCDP balanced",
    "lcdp_jpeg70_first_balanced": "LCDP JPEG-first",
    "lcdp_clean_jpeg70_vanilla_fallback": "LCDP + safety fallback",
    "plain_mask_scaling": "Plain mask scaling",
    "lcdp_search": "LCDP candidates",
    "ours": "Redistribution",
}

COLORS = {
    "vanilla": "#0b1220",  # black/navy
    "plain": "#1d4ed8",  # blue
    "lcdp": "#d4a017",  # gold
    "ours": "#64748b",
    "safety": "#b45309",
}


def set_plot_style() -> None:
    import matplotlib as mpl

    mpl.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
            "font.size": 15,
            "axes.labelsize": 17,
            "axes.titlesize": 18,
            "xtick.labelsize": 14,
            "ytick.labelsize": 14,
            "legend.fontsize": 13,
            "figure.dpi": 160,
            "savefig.dpi": 320,
            "savefig.bbox": "tight",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.18,
            "mathtext.fontset": "stix",
        }
    )


def family(name: str) -> str:
    if name == "vanilla":
        return "vanilla"
    if name.startswith("plain"):
        return "plain"
    if "vanilla_fallback" in name:
        return "safety"
    if name.startswith("lcdp"):
        return "lcdp"
    return "ours"


def save(fig, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out.with_suffix(".png"))
    fig.savefig(out.with_suffix(".pdf"))


def selected_summary(per_variant: pd.DataFrame) -> pd.DataFrame:
    required = {"variant", "clean_decode_match", "jpeg70_decode_match", "roi_mse", "psnr"}
    missing = required.difference(per_variant.columns)
    if missing:
        raise ValueError(f"per_variant_metrics.csv missing columns: {sorted(missing)}")
    rows = []
    for variant in SELECTED_VARIANTS:
        sub = per_variant[per_variant["variant"] == variant]
        if sub.empty:
            continue
        row = {
            "variant": variant,
            "label": LABELS.get(variant, variant.replace("_", " ")),
            "clean_decode": float(sub["clean_decode_match"].mean()),
            "jpeg70_decode": float(sub["jpeg70_decode_match"].mean()),
            "roi_mse": float(sub["roi_mse"].mean()),
            "psnr": float(sub["psnr"].mean()),
            "num_images": int(sub["image_id"].nunique()) if "image_id" in sub.columns else int(len(sub)),
        }
        if "jaccard_drop" in sub.columns:
            row["jaccard_drop"] = float(sub["jaccard_drop"].mean())
        rows.append(row)
    return pd.DataFrame(rows)


def plot_selected_bubble(summary: pd.DataFrame, out_dir: Path) -> None:
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9.8, 7.1))
    for row in summary.itertuples(index=False):
        fam = family(row.variant)
        size = 170 + 850 * float(row.clean_decode)
        edge_width = 1.2 + 180.0 * max(float(getattr(row, "jaccard_drop", 0.0)), 0.0)
        ax.scatter(
            row.roi_mse,
            row.jpeg70_decode,
            s=size,
            color=COLORS[fam],
            edgecolor="#ffffff",
            linewidth=min(edge_width, 3.0),
            alpha=0.9,
            label=row.label,
            zorder=3,
        )
        ax.annotate(
            row.label,
            (row.roi_mse, row.jpeg70_decode),
            xytext=(8, 8),
            textcoords="offset points",
            fontsize=13,
            weight="bold" if "LCDP balanced" in row.label else "normal",
        )

    ax.annotate(
        "better",
        xy=(0.08, 0.96),
        xytext=(0.22, 0.82),
        arrowprops={"arrowstyle": "->", "lw": 2.0, "color": COLORS["gold"] if "gold" in COLORS else "#d4a017"},
        color="#0b1220",
        fontsize=14,
        weight="bold",
    )
    ax.set_xlabel("Lesion ROI MSE (lower is better)")
    ax.set_ylabel("JPEG70 decode rate (higher is better)")
    ax.set_title("Boundary Search: Decode Robustness vs Lesion Distortion")
    ax.set_ylim(-0.03, 1.04)
    ax.set_xlim(left=0)
    legend_note = "Bubble area encodes clean decode rate; white edge grows with proxy Jaccard drop."
    ax.text(0.01, -0.17, legend_note, transform=ax.transAxes, fontsize=12, color="#334155")
    save(fig, out_dir / "boundary_selected_bubble")


def pareto_mask(df: pd.DataFrame, x_col: str, y_col: str) -> np.ndarray:
    keep = []
    values = df[[x_col, y_col]].to_numpy(float)
    for i, (x_i, y_i) in enumerate(values):
        dominated = False
        for j, (x_j, y_j) in enumerate(values):
            if i == j:
                continue
            if x_j <= x_i and y_j >= y_i and (x_j < x_i or y_j > y_i):
                dominated = True
                break
        keep.append(not dominated)
    return np.asarray(keep, dtype=bool)


def plot_candidate_surface(param_df: pd.DataFrame, out_dir: Path) -> None:
    import matplotlib.pyplot as plt

    required = {"source_variant", "clean_rate", "jpeg70_rate", "roi_mse_mean"}
    missing = required.difference(param_df.columns)
    if missing:
        return

    fig, ax = plt.subplots(figsize=(10.2, 7.2))
    for source, sub in param_df.groupby("source_variant", sort=False):
        fam = family(str(source))
        sizes = 45 + 520 * sub["clean_rate"].astype(float).clip(0, 1)
        ax.scatter(
            sub["roi_mse_mean"],
            sub["jpeg70_rate"],
            s=sizes,
            color=COLORS[fam],
            alpha=0.46 if source == "lcdp_search" else 0.74,
            edgecolor="#111827",
            linewidth=0.35,
            label=LABELS.get(str(source), str(source)),
        )

    frontier = param_df[pareto_mask(param_df, "roi_mse_mean", "jpeg70_rate")].sort_values("roi_mse_mean")
    if not frontier.empty:
        ax.plot(
            frontier["roi_mse_mean"],
            frontier["jpeg70_rate"],
            color="#0b1220",
            lw=2.4,
            marker="o",
            ms=4,
            label="Empirical Pareto envelope",
            zorder=4,
        )

    ax.set_xlabel("Mean ROI MSE (lower is better)")
    ax.set_ylabel("JPEG70 decode rate (higher is better)")
    ax.set_title("Candidate Surface: Where the Decode/ROI Boundary Lives")
    ax.set_ylim(-0.03, 1.04)
    ax.set_xlim(left=0)
    ax.legend(loc="lower right", frameon=True)
    ax.text(0.01, -0.17, "Bubble area encodes clean decode rate.", transform=ax.transAxes, fontsize=12, color="#334155")
    save(fig, out_dir / "boundary_candidate_surface_bubble")


def plot_summary_bars(summary: pd.DataFrame, out_dir: Path) -> None:
    import matplotlib.pyplot as plt

    display = summary[summary["variant"].isin(SELECTED_VARIANTS)].copy()
    display["short"] = display["variant"].map(
        {
            "vanilla": "Vanilla",
            "plain_clean_jpeg70_balanced": "Plain",
            "lcdp_clean_jpeg70_balanced": "LCDP",
            "lcdp_jpeg70_first_balanced": "LCDP-J",
            "lcdp_clean_jpeg70_vanilla_fallback": "Safety",
        }
    )
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.1))
    specs = [
        ("clean_decode", "Clean decode", "higher"),
        ("jpeg70_decode", "JPEG70 decode", "higher"),
        ("roi_mse", "ROI MSE", "lower"),
    ]
    x = np.arange(len(display))
    bar_colors = [COLORS[family(v)] for v in display["variant"]]
    for ax, (metric, title, direction) in zip(axes, specs):
        vals = display[metric].astype(float).to_numpy()
        ax.bar(x, vals, color=bar_colors, edgecolor="#0b1220", linewidth=0.6)
        ax.set_title(f"{title} ({direction})")
        ax.set_xticks(x)
        ax.set_xticklabels(display["short"], rotation=20, ha="right")
        if "decode" in metric:
            ax.set_ylim(0, 1.05)
        for i, val in enumerate(vals):
            ax.text(i, val + (0.025 if "decode" in metric else max(vals) * 0.02), f"{val:.2f}", ha="center", va="bottom", fontsize=12)
    fig.suptitle("Operating-Point Summary", y=1.04, fontsize=19, weight="bold")
    save(fig, out_dir / "boundary_operating_point_bars")


def write_notes(summary: pd.DataFrame, param_df: pd.DataFrame | None, out_dir: Path, source_dir: Path) -> None:
    note = {
        "source_dir": str(source_dir),
        "plots": [
            "boundary_selected_bubble.png",
            "boundary_candidate_surface_bubble.png",
            "boundary_operating_point_bars.png",
        ],
        "recommended_paper_use": {
            "main": "Use selected-bubble Pareto as the main boundary-search figure.",
            "support": "Use candidate-surface bubble as appendix or ablation figure; it explains why the selected operating point is not arbitrary.",
            "table": "Keep a small operating-point table next to the figure because bubble area is not precise enough for claims.",
        },
        "selected_summary": summary.to_dict(orient="records"),
    }
    if param_df is not None and not param_df.empty:
        note["candidate_surface_rows"] = int(len(param_df))
        note["candidate_surface_pareto_rows"] = int(pareto_mask(param_df, "roi_mse_mean", "jpeg70_rate").sum())
    with open(out_dir / "boundary_figure_notes.json", "w", encoding="utf-8") as handle:
        json.dump(note, handle, ensure_ascii=False, indent=2)

    lines = [
        "# LCDP Boundary Figure Notes",
        "",
        f"Source: `{source_dir}`",
        "",
        "## Generated Figures",
        "",
        "- `boundary_selected_bubble.png/pdf`: recommended main boundary figure.",
        "- `boundary_candidate_surface_bubble.png/pdf`: candidate-surface appendix/ablation figure.",
        "- `boundary_operating_point_bars.png/pdf`: compact metric summary for slides or supplement.",
        "",
        "## Reading Guide",
        "",
        "- In the bubble figures, the x-axis is lesion ROI MSE, so left is better.",
        "- The y-axis is JPEG70 decode rate, so up is better.",
        "- Bubble area encodes clean decode rate; this avoids hiding clean-decode failures behind a good JPEG70/ROI point.",
        "- The selected operating point should still be reported in a table because bubble area is not precise enough for numerical claims.",
    ]
    with open(out_dir / "BOUNDARY_FIGURE_NOTES.md", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=Path("/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_smoke32"),
        help="Directory containing per_variant_metrics.csv and candidate_param_joint_summary.csv.",
    )
    parser.add_argument("--output-dir", type=Path, default=None, help="Plot output directory.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_dir = args.source_dir
    out_dir = args.output_dir or source_dir / "plots"
    out_dir.mkdir(parents=True, exist_ok=True)
    set_plot_style()

    per_variant = pd.read_csv(source_dir / "per_variant_metrics.csv")
    summary = selected_summary(per_variant)
    if summary.empty:
        raise SystemExit("No selected variants found in per_variant_metrics.csv")
    summary.to_csv(out_dir / "boundary_selected_summary.csv", index=False)

    plot_selected_bubble(summary, out_dir)
    plot_summary_bars(summary, out_dir)

    param_path = source_dir / "candidate_param_joint_summary.csv"
    param_df = pd.read_csv(param_path) if param_path.exists() else pd.DataFrame()
    if not param_df.empty:
        plot_candidate_surface(param_df, out_dir)

    write_notes(summary, param_df, out_dir, source_dir)
    print(f"Wrote boundary figures to {out_dir}")


if __name__ == "__main__":
    main()
