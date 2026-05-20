#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


METRICS = (
    "clean_decode_match",
    "clean_bit_accuracy",
    "clean_bit_errors",
    "jpeg70_decode_match",
    "jpeg70_bit_accuracy",
    "jpeg70_bit_errors",
    "lesion_roi_mse",
    "protected_roi_mse",
    "boundary_ring_mse",
    "roi_mse",
    "bg_mse",
    "psnr",
    "ssim",
    "delta_gt_jaccard",
    "jaccard_drop",
    "clean_proxy_jaccard",
)


def read_rows(path: Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def f(row: dict[str, str], key: str) -> float:
    return float(row[key])


def mean(rows: list[dict[str, str]], key: str) -> float:
    return sum(f(row, key) for row in rows) / max(1, len(rows))


def decode_passes(row: dict[str, str]) -> bool:
    return row["clean_decode_match"] == "1" and row["jpeg70_decode_match"] == "1"


def summarize(label: str, rows: list[dict[str, str]], fallback_used: list[str] | None = None) -> dict[str, object]:
    item: dict[str, object] = {"variant": label, "num_images": len(rows)}
    for key in METRICS:
        item[f"{key}_mean"] = mean(rows, key)
    fallback_ids = fallback_used or []
    item["plain_fallback_count"] = len(fallback_ids)
    item["plain_fallback_rate"] = len(fallback_ids) / max(1, len(rows))
    item["plain_fallback_image_ids"] = fallback_ids
    return item


def delta_row(candidate: dict[str, object], plain: dict[str, object]) -> dict[str, object]:
    row: dict[str, object] = {"variant": candidate["variant"], "baseline": plain["variant"]}
    for key in METRICS:
        ckey = f"{key}_mean"
        row[f"{key}_delta_vs_plain"] = float(candidate[ckey]) - float(plain[ckey])
    row["plain_fallback_rate"] = candidate["plain_fallback_rate"]
    row["plain_fallback_image_ids"] = ",".join(candidate["plain_fallback_image_ids"])  # type: ignore[arg-type]
    return row


def write_markdown(out_dir: Path, source_run: Path, summary_rows: list[dict[str, object]], delta_rows: list[dict[str, object]]) -> None:
    lines = [
        "# T045 Decode-First Selector Analysis",
        "",
        f"Source run: `{source_run}`",
        "",
        "This is an existing-output analysis only. It does not rerun TrustMark or create new watermarked images.",
        "",
        "## Summary",
        "",
        "| Variant | Clean Exact | JPEG70 Exact | JPEG70 Bit Errors | Lesion ROI MSE | Boundary MSE | Protected ROI MSE | BG MSE | Jaccard Drop | Plain Fallback Rate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary_rows:
        lines.append(
            "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.6f} | {:.4f} |".format(
                row["variant"],
                row["clean_decode_match_mean"],
                row["jpeg70_decode_match_mean"],
                row["jpeg70_bit_errors_mean"],
                row["lesion_roi_mse_mean"],
                row["boundary_ring_mse_mean"],
                row["protected_roi_mse_mean"],
                row["bg_mse_mean"],
                row["jaccard_drop_mean"],
                row["plain_fallback_rate"],
            )
        )
    lines.extend(
        [
            "",
            "## Deltas Vs Plain",
            "",
            "| Variant | JPEG70 Exact Delta | JPEG70 Bit Error Delta | Lesion ROI Delta | Boundary Delta | Protected ROI Delta | BG Delta | Jaccard Drop Delta | Fallback Images |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for row in delta_rows:
        lines.append(
            "| `{}` | {:+.4f} | {:+.4f} | {:+.4f} | {:+.4f} | {:+.4f} | {:+.4f} | {:+.6f} | `{}` |".format(
                row["variant"],
                row["jpeg70_decode_match_delta_vs_plain"],
                row["jpeg70_bit_errors_delta_vs_plain"],
                row["lesion_roi_mse_delta_vs_plain"],
                row["boundary_ring_mse_delta_vs_plain"],
                row["protected_roi_mse_delta_vs_plain"],
                row["bg_mse_delta_vs_plain"],
                row["jaccard_drop_delta_vs_plain"],
                row["plain_fallback_image_ids"],
            )
        )
    lines.extend(
        [
            "",
            "## Decision Rule",
            "",
            "A decode-first selector is validation100-eligible only after an implemented smoke32 run reproduces clean/JPEG70 exact recovery at least matching `plain_mask_scaling`, zero mean bit errors, a small fallback rate, and lower lesion/protected/boundary MSE with explicit BG/proxy reporting.",
            "",
        ]
    )
    (out_dir / "T045_DECODE_FIRST_SELECTOR_ANALYSIS.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze T045 decode-first LCDP selector from existing selected rows.")
    parser.add_argument("--source-run", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--thresholds", default="0.001,0.005")
    args = parser.parse_args()

    rows = read_rows(args.source_run / "per_variant_metrics.csv")
    by_variant: dict[str, dict[str, dict[str, str]]] = {}
    for row in rows:
        by_variant.setdefault(row["variant"], {})[row["image_id"]] = row

    image_ids = sorted(by_variant["plain_mask_scaling"])
    summary_rows: list[dict[str, object]] = []
    plain_rows = [by_variant["plain_mask_scaling"][image_id] for image_id in image_ids]
    plain_summary = summarize("plain_mask_scaling", plain_rows)
    summary_rows.append(plain_summary)

    thresholds = [item.strip() for item in args.thresholds.split(",") if item.strip()]
    for threshold in thresholds:
        variant = f"lcdp_proxy_drop_{float(threshold):g}"
        selected_rows = [by_variant[variant][image_id] for image_id in image_ids]
        summary_rows.append(summarize(variant, selected_rows))

        hybrid_rows: list[dict[str, str]] = []
        fallback_ids: list[str] = []
        for image_id in image_ids:
            lcdp_row = by_variant[variant][image_id]
            if decode_passes(lcdp_row):
                hybrid_rows.append(lcdp_row)
            else:
                hybrid_rows.append(by_variant["plain_mask_scaling"][image_id])
                fallback_ids.append(image_id)
        summary_rows.append(summarize(f"{variant}_plain_fallback", hybrid_rows, fallback_ids))

    delta_rows = [delta_row(row, plain_summary) for row in summary_rows if row["variant"] != "plain_mask_scaling"]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_rows(args.output_dir / "selector_summary.csv", summary_rows)
    write_rows(args.output_dir / "selector_deltas_vs_plain.csv", delta_rows)
    with open(args.output_dir / "selector_summary.json", "w", encoding="utf-8") as handle:
        json.dump({"source_run": str(args.source_run), "summary": summary_rows, "deltas_vs_plain": delta_rows}, handle, indent=2)
    write_markdown(args.output_dir, args.source_run, summary_rows, delta_rows)


if __name__ == "__main__":
    main()
