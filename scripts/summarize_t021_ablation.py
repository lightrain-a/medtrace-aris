#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import pandas as pd


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize bounded T021 ablation evidence from existing CSV outputs.")
    parser.add_argument(
        "--source-run",
        default="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware",
    )
    parser.add_argument(
        "--package-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package",
    )
    parser.add_argument(
        "--hard-binary-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/hard_binary_ablation_validation100",
    )
    parser.add_argument(
        "--output-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/t021_bounded_ablation_summary",
    )
    return parser


def rate(series: pd.Series) -> float:
    return float(series.astype(float).mean()) if len(series) else 0.0


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def add_gate_label(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    if "selection_label" in out:
        labels = out["selection_label"].fillna("")
        out["gate_label"] = labels.where(labels.astype(str).str.len() > 0, "decode_only")
    elif "proxy_max_jaccard_drop" in out:
        out["gate_label"] = out["proxy_max_jaccard_drop"].map(lambda x: f"proxy_drop_{x:g}" if pd.notna(x) else "decode_only")
    else:
        out["gate_label"] = "decode_only"
    return out


def summarize_selected(per_variant: pd.DataFrame) -> pd.DataFrame:
    metrics = [
        "clean_decode_match",
        "jpeg70_decode_match",
        "jpeg80_decode_match",
        "jpeg60_decode_match",
        "jpeg50_decode_match",
        "roi_mse",
        "bg_mse",
        "psnr",
        "jaccard_drop",
        "clean_proxy_jaccard",
        "candidate_count",
        "candidate_eval_count",
        "candidate_hard_pass_count",
    ]
    rows = []
    for variant, group in per_variant.groupby("variant"):
        row = {"axis": "selected_operating_point", "variant": variant, "rows": len(group)}
        for metric in metrics:
            if metric in group:
                row[f"{metric}_mean"] = rate(group[metric])
        rows.append(row)
    return pd.DataFrame(rows)


def summarize_proxy_thresholds(per_variant: pd.DataFrame) -> pd.DataFrame:
    rows = []
    threshold_variants = [v for v in sorted(per_variant["variant"].astype(str).unique()) if v.startswith("lcdp_proxy_drop_")]
    for variant in threshold_variants:
        group = per_variant[per_variant["variant"] == variant]
        rows.append(
            {
                "axis": "proxy_threshold",
                "variant": variant,
                "clean_decode": rate(group["clean_decode_match"]),
                "jpeg70_decode": rate(group["jpeg70_decode_match"]),
                "roi_mse": rate(group["roi_mse"]),
                "bg_mse": rate(group["bg_mse"]),
                "psnr": rate(group["psnr"]),
                "jaccard_drop": rate(group["jaccard_drop"]),
                "clean_proxy_jaccard": rate(group["clean_proxy_jaccard"]),
            }
        )
    return pd.DataFrame(rows)


def summarize_jpeg_gate(per_variant: pd.DataFrame) -> pd.DataFrame:
    rows = []
    jpeg_cols = [col for col in ("jpeg90_decode_match", "jpeg80_decode_match", "jpeg70_decode_match", "jpeg60_decode_match", "jpeg50_decode_match") if col in per_variant]
    for variant, group in per_variant.groupby("variant"):
        for col in jpeg_cols:
            rows.append(
                {
                    "axis": "jpeg_robustness",
                    "variant": variant,
                    "attack": col.replace("_decode_match", ""),
                    "decode_rate": rate(group[col]),
                }
            )
    return pd.DataFrame(rows)


def summarize_candidate_surface(candidate: pd.DataFrame) -> pd.DataFrame:
    df = add_gate_label(candidate)
    rows = []
    lcdp = df[df["variant"] == "lcdp_search"].copy()
    for axis, cols in {
        "background_gain": ["gate_label", "bg_gain"],
        "residual_cap": ["gate_label", "residual_cap"],
        "texture_gain": ["gate_label", "texture_gain"],
        "safe_bg_threshold": ["gate_label", "safe_bg_threshold"],
        "boundary_gain": ["gate_label", "boundary_gain"],
        "candidate_count": ["gate_label"],
    }.items():
        if not set(cols).issubset(lcdp.columns):
            continue
        for keys, group in lcdp.groupby(cols, dropna=False):
            if not isinstance(keys, tuple):
                keys = (keys,)
            row = {"axis": axis, "candidate_rows": len(group), "num_images": group["image_id"].nunique()}
            row.update({col: value for col, value in zip(cols, keys)})
            for metric in ("hard_decode_pass", "clean_decode_match", "jpeg70_decode_match", "roi_mse", "bg_mse", "psnr", "jaccard_drop"):
                if metric in group:
                    row[f"{metric}_mean"] = rate(group[metric])
            rows.append(row)
    return pd.DataFrame(rows)


def summarize_hard_binary(hard_dir: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    summary_path = hard_dir / "summary.json"
    if not summary_path.exists():
        return pd.DataFrame(), {"status": "missing"}
    data = json.loads(summary_path.read_text())
    rows = []
    variants = data.get("variants", {})
    if isinstance(variants, dict):
        for key, item in variants.items():
            if isinstance(item, dict):
                row = {"axis": "hard_binary_vs_soft", "variant_mask": key}
                row.update({k: v for k, v in item.items() if isinstance(v, (int, float))})
                rows.append(row)
    paired = data.get("paired_hard_minus_soft", {})
    if isinstance(paired, dict):
        for variant, item in paired.items():
            if isinstance(item, dict):
                row = {"axis": "hard_minus_soft", "variant": variant}
                row.update({k: v for k, v in item.items() if isinstance(v, (int, float))})
                rows.append(row)
    return pd.DataFrame(rows), {"status": "available", "source": str(summary_path)}


def write_markdown(
    out_dir: Path,
    selected: pd.DataFrame,
    proxy: pd.DataFrame,
    jpeg: pd.DataFrame,
    surface: pd.DataFrame,
    hard: pd.DataFrame,
    hard_status: dict[str, object],
) -> None:
    primary = selected[selected["variant"].isin(["plain_mask_scaling", "lcdp_proxy_drop_0.005"])]
    proxy_rows = []
    for row in proxy.itertuples(index=False):
        proxy_rows.append(
            f"| `{row.variant}` | {row.clean_decode:.4f} | {row.jpeg70_decode:.4f} | {row.roi_mse:.4f} | {row.bg_mse:.4f} | {row.jaccard_drop:.4f} |"
        )

    primary_rows = []
    for row in primary.itertuples(index=False):
        primary_rows.append(
            "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                row.variant,
                float(getattr(row, "clean_decode_match_mean", 0.0)),
                float(getattr(row, "jpeg70_decode_match_mean", 0.0)),
                float(getattr(row, "roi_mse_mean", 0.0)),
                float(getattr(row, "bg_mse_mean", 0.0)),
                float(getattr(row, "jaccard_drop_mean", 0.0)),
            )
        )

    hard_lines = []
    paired = hard[hard.get("axis", pd.Series(dtype=str)) == "hard_minus_soft"] if not hard.empty else pd.DataFrame()
    if not paired.empty:
        for row in paired.itertuples(index=False):
            hard_lines.append(
                "| `{}` | {:+.4f} | {:+.4f} | {:+.4f} | {:+.4f} |".format(
                    row.variant,
                    float(getattr(row, "hard_minus_soft_jpeg70_decode_match_mean", 0.0)),
                    float(getattr(row, "hard_minus_soft_roi_mse_mean", 0.0)),
                    float(getattr(row, "hard_minus_soft_bg_mse_mean", 0.0)),
                    float(getattr(row, "hard_minus_soft_psnr_mean", 0.0)),
                )
            )
    else:
        hard_lines.append(f"| pending | n/a | n/a | n/a | n/a |")

    text = f"""# T021 Bounded Ablation Summary

**Date**: `{datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")}`
**Output directory**: `{out_dir}`

## Scope

This summary uses existing validation100 candidate and selected-output CSVs, plus the hard-binary selected-parameter ablation when available. It is intentionally bounded to the paper claim: hard-binary mask, proxy threshold, JPEG gate, residual cap, background gain, texture/JND gain, and candidate count.

## Primary Selected Operating Points

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | Jaccard Drop |
|---|---:|---:|---:|---:|---:|
{chr(10).join(primary_rows)}

## Proxy Threshold Axis

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | Jaccard Drop |
|---|---:|---:|---:|---:|---:|
{chr(10).join(proxy_rows)}

## Hard-Binary Axis

Hard-binary source status: `{hard_status.get("status")}`.

| Variant | Hard - Soft JPEG70 Decode | Hard - Soft ROI MSE | Hard - Soft BG MSE | Hard - Soft PSNR |
|---|---:|---:|---:|---:|
{chr(10).join(hard_lines)}

## Other Axes

- JPEG gate/robustness data: `t021_jpeg_gate_summary.csv`
- Residual cap, background gain, texture/JND, and candidate count surface: `t021_candidate_surface_summary.csv`
- Selected operating point table: `t021_selected_operating_points.csv`

## Interpretation Boundary

Use these ablations to explain the validation100 operating point. They do not support diagnostic preservation or a claim that LCDP is an optimal projection. Hard-binary rows, if present, reuse selected parameters and therefore are a selected-parameter mask-shape ablation, not a fully retuned hard-binary search.
"""
    (out_dir / "T021_BOUNDED_ABLATION_SUMMARY.md").write_text(text, encoding="utf-8")


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    source = Path(args.source_run)
    package = Path(args.package_dir)

    candidate = read_csv(source / "candidate_metrics.csv")
    per_variant = read_csv(source / "per_variant_metrics.csv")
    selected = summarize_selected(per_variant)
    proxy = summarize_proxy_thresholds(per_variant)
    jpeg = summarize_jpeg_gate(per_variant)
    surface = summarize_candidate_surface(candidate)
    hard, hard_status = summarize_hard_binary(Path(args.hard_binary_dir))

    selected.to_csv(out_dir / "t021_selected_operating_points.csv", index=False)
    proxy.to_csv(out_dir / "t021_proxy_threshold_summary.csv", index=False)
    jpeg.to_csv(out_dir / "t021_jpeg_gate_summary.csv", index=False)
    surface.to_csv(out_dir / "t021_candidate_surface_summary.csv", index=False)
    if not hard.empty:
        hard.to_csv(out_dir / "t021_hard_binary_summary.csv", index=False)
    component = read_csv(package / "component_ablation_manifest.csv")
    if not component.empty:
        component.to_csv(out_dir / "t021_component_ablation_manifest.csv", index=False)

    manifest = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "source_run": str(source),
        "package_dir": str(package),
        "hard_binary_dir": str(args.hard_binary_dir),
        "hard_binary_status": hard_status,
        "artifacts": sorted(path.name for path in out_dir.iterdir() if path.is_file()),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    write_markdown(out_dir, selected, proxy, jpeg, surface, hard, hard_status)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
