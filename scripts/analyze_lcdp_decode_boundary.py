#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Iterable


SELECTED_VARIANTS = (
    "vanilla",
    "plain_mask_scaling",
    "ours",
    "lcdp_proxy_drop_0.001",
    "lcdp_proxy_drop_0.002",
    "lcdp_proxy_drop_0.005",
    "lcdp_proxy_drop_0.01",
)

STRATEGIES = (
    ("plain_clean_jpeg70_min_roi", "plain_mask_scaling", "clean_jpeg70", "min_roi", "best_available"),
    ("plain_clean_jpeg70_balanced", "plain_mask_scaling", "clean_jpeg70", "balanced", "best_available"),
    ("lcdp_clean_jpeg70_min_roi", "lcdp_search", "clean_jpeg70", "min_roi", "best_available"),
    ("lcdp_clean_jpeg70_balanced", "lcdp_search", "clean_jpeg70", "balanced", "best_available"),
    ("lcdp_clean_jpeg70_max_psnr", "lcdp_search", "clean_jpeg70", "max_psnr", "best_available"),
    ("lcdp_clean_jpeg70_vanilla_fallback", "lcdp_search", "clean_jpeg70", "balanced", "vanilla"),
)

METRIC_COLS = (
    "clean_decode_match",
    "jpeg70_decode_match",
    "jpeg90_decode_match",
    "jpeg80_decode_match",
    "jpeg60_decode_match",
    "jpeg50_decode_match",
    "blur1_decode_match",
    "resize75_decode_match",
    "crop95_decode_match",
    "noise4_decode_match",
    "roi_mse",
    "bg_mse",
    "roi_energy_fraction",
    "psnr",
    "ssim",
    "gt_jaccard",
    "clean_proxy_jaccard",
    "delta_gt_jaccard",
    "jaccard_drop",
    "wall_time_s",
    "candidate_count",
    "candidate_eval_count",
    "candidate_hard_pass_count",
    "cpu_peak_rss_mb",
    "gpu_peak_allocated_mb",
    "gpu_peak_reserved_mb",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Post-hoc LCDP clean+JPEG70 boundary reselection from an existing candidate pool."
    )
    parser.add_argument("--source-run", required=True, help="Directory containing candidate/per-variant CSVs.")
    parser.add_argument("--output-dir", required=True)
    return parser


def read_csv(path: Path) -> list[dict[str, object]]:
    with open(path, "r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return [coerce_row(row) for row in rows]


def coerce_row(row: dict[str, str]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in row.items():
        if value == "":
            out[key] = value
            continue
        if key in {"image_id", "variant", "source_variant", "selection_label"}:
            out[key] = value
            continue
        try:
            out[key] = float(value)
        except ValueError:
            out[key] = value
    return out


def write_csv(rows: list[dict[str, object]], path: Path) -> None:
    if not rows:
        return
    fields: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                fields.append(key)
                seen.add(key)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def source_name(row: dict[str, object]) -> str:
    return str(row.get("source_variant") or row.get("variant") or "")


def f(row: dict[str, object], key: str, default: float = 0.0) -> float:
    value = row.get(key, default)
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def finite_value(row: dict[str, object], key: str) -> float | None:
    value = row.get(key)
    if value in (None, ""):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def mean(values: Iterable[float]) -> float:
    items = list(values)
    return sum(items) / len(items) if items else 0.0


def passes_gate(row: dict[str, object], gate: str) -> bool:
    if gate == "clean_jpeg70":
        return f(row, "clean_decode_match") >= 0.5 and f(row, "jpeg70_decode_match") >= 0.5
    if gate == "clean":
        return f(row, "clean_decode_match") >= 0.5
    return True


def objective_key(row: dict[str, object], objective: str) -> tuple[float, ...]:
    if objective == "min_roi":
        return (f(row, "roi_mse"), f(row, "bg_mse"), -f(row, "psnr"))
    if objective == "max_psnr":
        return (-f(row, "psnr"), f(row, "roi_mse"), f(row, "bg_mse"))
    if objective == "balanced":
        score = f(row, "roi_mse") + 0.25 * f(row, "bg_mse") - 0.02 * f(row, "psnr")
        score += 5.0 * f(row, "jaccard_drop")
        return (score, f(row, "roi_mse"), -f(row, "psnr"))
    raise ValueError(f"unknown objective: {objective}")


def fallback_key(row: dict[str, object], objective: str) -> tuple[float, ...]:
    return (
        1.0 - f(row, "clean_decode_match"),
        1.0 - f(row, "jpeg70_decode_match"),
        *objective_key(row, objective),
    )


def group_rows(rows: list[dict[str, object]], key: str) -> dict[str, list[dict[str, object]]]:
    grouped: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get(key, "")), []).append(row)
    return grouped


def summarize_variant_rows(rows: list[dict[str, object]]) -> dict[str, object]:
    item: dict[str, object] = {"num_images": len(rows)}
    if rows and "selected_source" in rows[0]:
        counts: dict[str, int] = {}
        for row in rows:
            source = str(row.get("selected_source", ""))
            counts[source] = counts.get(source, 0) + 1
        item["selected_source_counts"] = counts
    for col in METRIC_COLS:
        values = [value for row in rows if (value := finite_value(row, col)) is not None]
        if values:
            item[f"{col}_mean"] = mean(values)
    if rows and "clean_decode_match" in rows[0] and "jpeg70_decode_match" in rows[0]:
        item["clean_jpeg70_joint_rate"] = mean(
            1.0 if f(row, "clean_decode_match") >= 0.5 and f(row, "jpeg70_decode_match") >= 0.5 else 0.0
            for row in rows
        )
    return item


def select_from_candidates(
    candidates: list[dict[str, object]],
    vanilla: dict[str, object],
    strategy: tuple[str, str, str, str, str],
) -> dict[str, object]:
    name, _source, gate, objective, fallback = strategy
    accepted = [row for row in candidates if passes_gate(row, gate)]
    if accepted:
        selected = min(accepted, key=lambda row: objective_key(row, objective))
        source = "candidate"
    elif fallback == "vanilla":
        selected = vanilla
        source = "vanilla_fallback"
    else:
        selected = min(candidates, key=lambda row: fallback_key(row, objective))
        source = "best_available_fallback"

    out = dict(selected)
    out["variant"] = name
    out["selected_source"] = source
    out["selection_gate"] = gate
    out["objective"] = objective
    return out


def candidate_feasibility(candidate_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    by_source: dict[str, list[dict[str, object]]] = {}
    for row in candidate_rows:
        by_source.setdefault(source_name(row), []).append(row)
    for source, group in sorted(by_source.items()):
        rows.append(
            {
                "source_variant": source,
                "candidate_rows": len(group),
                "num_images": len({str(row.get("image_id")) for row in group}),
                "clean_pass_rate": mean(f(row, "clean_decode_match") for row in group),
                "jpeg70_pass_rate": mean(f(row, "jpeg70_decode_match") for row in group),
                "joint_clean_jpeg70_pass_rate": mean(
                    1.0
                    if f(row, "clean_decode_match") >= 0.5 and f(row, "jpeg70_decode_match") >= 0.5
                    else 0.0
                    for row in group
                ),
                "roi_mse_mean": mean(f(row, "roi_mse") for row in group),
                "bg_mse_mean": mean(f(row, "bg_mse") for row in group),
                "psnr_mean": mean(f(row, "psnr") for row in group),
            }
        )
    return rows


def param_joint_summary(candidate_rows: list[dict[str, object]]) -> list[dict[str, object]]:
    groups: dict[tuple[object, ...], list[dict[str, object]]] = {}
    keys = (
        "source_variant",
        "variant",
        "beta",
        "wm_strength",
        "bg_gain",
        "residual_cap",
        "texture_gain",
        "safe_bg_threshold",
        "boundary_gain",
    )
    for row in candidate_rows:
        normalized = dict(row)
        normalized["source_variant"] = source_name(row)
        key = tuple(normalized.get(col, "") for col in keys)
        groups.setdefault(key, []).append(normalized)
    rows: list[dict[str, object]] = []
    for key, group in groups.items():
        item = {field: value for field, value in zip(keys, key)}
        item["candidate_rows"] = len(group)
        item["clean_pass_rate"] = mean(f(row, "clean_decode_match") for row in group)
        item["jpeg70_pass_rate"] = mean(f(row, "jpeg70_decode_match") for row in group)
        item["joint_clean_jpeg70_pass_rate"] = mean(
            1.0 if f(row, "clean_decode_match") >= 0.5 and f(row, "jpeg70_decode_match") >= 0.5 else 0.0
            for row in group
        )
        item["roi_mse_mean"] = mean(f(row, "roi_mse") for row in group)
        item["bg_mse_mean"] = mean(f(row, "bg_mse") for row in group)
        item["psnr_mean"] = mean(f(row, "psnr") for row in group)
        rows.append(item)
    rows.sort(
        key=lambda row: (
            -float(row["joint_clean_jpeg70_pass_rate"]),
            -float(row["clean_pass_rate"]),
            float(row["roi_mse_mean"]),
        )
    )
    return rows


def format_summary_row(name: str, item: dict[str, object]) -> str:
    counts = item.get("selected_source_counts", {})
    jaccard = item.get("jaccard_drop_mean")
    jaccard_text = "n/a" if jaccard is None else f"{float(jaccard):.4f}"
    return (
        f"| `{name}` | {float(item.get('clean_decode_match_mean', 0.0)):.4f} "
        f"| {float(item.get('jpeg70_decode_match_mean', 0.0)):.4f} "
        f"| {float(item.get('clean_jpeg70_joint_rate', 0.0)):.4f} "
        f"| {float(item.get('roi_mse_mean', 0.0)):.4f} "
        f"| {float(item.get('bg_mse_mean', 0.0)):.4f} "
        f"| {float(item.get('psnr_mean', 0.0)):.4f} "
        f"| {jaccard_text} "
        f"| `{json.dumps(counts, sort_keys=True)}` |"
    )


def write_markdown(summary: dict[str, object], out_dir: Path) -> None:
    variants = summary["variants"]
    assert isinstance(variants, dict)
    selected_names = [name for name in SELECTED_VARIANTS if name in variants]
    strategy_names = [name for name, *_rest in STRATEGIES if name in variants]
    feasibility = summary["candidate_feasibility"]

    selected_rows = [format_summary_row(name, variants[name]) for name in selected_names]
    strategy_rows = [format_summary_row(name, variants[name]) for name in strategy_names]

    text = f"""# LCDP Validation100 Decode/JPEG70 Boundary

**Created**: `{summary["created_at"]}`
**Source run**: `{summary["source_run"]}`
**Output directory**: `{out_dir}`
**Scope**: post-hoc reselection from completed `validation100` candidate metrics. No new images were generated.

## Existing Selected Variants

| Variant | Clean Decode | JPEG70 Decode | Joint Clean+JPEG70 | ROI MSE | BG MSE | PSNR | Jaccard Drop | Source Counts |
|---|---:|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(selected_rows)}

## Clean+JPEG70 Boundary Strategies

| Strategy | Clean Decode | JPEG70 Decode | Joint Clean+JPEG70 | ROI MSE | BG MSE | PSNR | Jaccard Drop | Source Counts |
|---|---:|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(strategy_rows)}

## Candidate Feasibility

```json
{json.dumps(feasibility, indent=2)}
```

## Interpretation

- This validates the parameter-boundary memo on the larger `validation100` candidate pool without launching another sweep.
- `lcdp_clean_jpeg70_balanced` is the pure LCDP robustness-facing operating point; compare it against `plain_clean_jpeg70_balanced`.
- `lcdp_clean_jpeg70_vanilla_fallback` is a safety policy because it uses vanilla TrustMark when no LCDP candidate passes both decode gates.
- Existing proxy-aware thresholds remain useful for a lesion-preservation trade-off; double-high decode strategies should be reported separately because they change the selection objective.
- `n/a` proxy values mean the post-hoc candidate row did not carry audited proxy metrics. Use proxy-aware selected variants for proxy-drift claims, or rerun a bounded proxy audit for a chosen double-high strategy before using it as medical evidence.

## Artifacts

- `per_variant_metrics.csv`
- `candidate_feasibility_summary.csv`
- `candidate_param_joint_summary.csv`
- `summary.json`
"""
    with open(out_dir / "LCDP_VALIDATION100_DECODE_BOUNDARY.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def main() -> None:
    args = build_parser().parse_args()
    source_run = Path(args.source_run)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    candidate_rows = read_csv(source_run / "candidate_metrics.csv")
    per_variant_rows = read_csv(source_run / "per_variant_metrics.csv")

    selected_rows = [row for row in per_variant_rows if str(row.get("variant")) in SELECTED_VARIANTS]
    by_image_variant: dict[tuple[str, str], dict[str, object]] = {}
    for row in per_variant_rows:
        by_image_variant[(str(row.get("image_id")), str(row.get("variant")))] = row

    candidate_by_image_source: dict[tuple[str, str], list[dict[str, object]]] = {}
    for row in candidate_rows:
        candidate_by_image_source.setdefault((str(row.get("image_id")), source_name(row)), []).append(row)

    strategy_rows: list[dict[str, object]] = []
    image_ids = sorted({str(row.get("image_id")) for row in per_variant_rows})
    for image_id in image_ids:
        vanilla = by_image_variant.get((image_id, "vanilla"))
        if vanilla is None:
            continue
        for strategy in STRATEGIES:
            _name, source, _gate, _objective, _fallback = strategy
            candidates = candidate_by_image_source.get((image_id, source), [])
            if not candidates:
                continue
            strategy_rows.append(select_from_candidates(candidates, vanilla, strategy))

    all_variant_rows = [*selected_rows, *strategy_rows]
    summary_variants: dict[str, object] = {}
    for variant, rows in group_rows(all_variant_rows, "variant").items():
        summary_variants[variant] = summarize_variant_rows(rows)

    feasibility = candidate_feasibility(candidate_rows)
    summary = {
        "source_run": str(source_run),
        "num_images": len(image_ids),
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "variants": summary_variants,
        "candidate_feasibility": feasibility,
        "interpretation_flags": {
            "posthoc_reselection_only": True,
            "no_new_images_generated": True,
            "validation100_boundary": True,
        },
    }

    write_csv(all_variant_rows, out_dir / "per_variant_metrics.csv")
    write_csv(feasibility, out_dir / "candidate_feasibility_summary.csv")
    write_csv(param_joint_summary(candidate_rows), out_dir / "candidate_param_joint_summary.csv")
    with open(out_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    write_markdown(summary, out_dir)


if __name__ == "__main__":
    main()
