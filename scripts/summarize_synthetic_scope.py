#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics


PREFERRED_ORDER = (
    "vanilla",
    "plain_mask_scaling",
    "ours",
    "lcdp_proxy_drop_0.001",
    "lcdp_proxy_drop_0.002",
    "lcdp_proxy_drop_0.005",
    "lcdp_proxy_drop_0.01",
    "lcdp_search",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Write a paper-safe summary for the bounded SCa-Synth generated-image scope check."
    )
    parser.add_argument(
        "--run-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/synthetic_scope_cancernet_synth25",
    )
    parser.add_argument(
        "--manifest",
        default="/data/wyt/datasets/medtrace-aris/cancernet_sca_synth/metadata/synth25_manifest.csv",
    )
    parser.add_argument(
        "--source-snapshot",
        default="/data/wyt/datasets/medtrace-aris/cancernet_sca_synth/metadata/synth25_source_snapshot.json",
    )
    parser.add_argument("--primary", default="lcdp_proxy_drop_0.005")
    parser.add_argument("--baseline", default="plain_mask_scaling")
    return parser


def read_csv(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def to_float(row: dict, key: str, default: float = 0.0) -> float:
    value = row.get(key, "")
    if value == "":
        return default
    return float(value)


def summarize_variant(rows: list[dict], variant: str) -> dict[str, float]:
    selected = [row for row in rows if row.get("variant") == variant]
    return {
        "n": float(len(selected)),
        "clean_decode": mean([to_float(row, "clean_decode_match") for row in selected]),
        "jpeg90_decode": mean([to_float(row, "jpeg90_decode_match") for row in selected]),
        "jpeg80_decode": mean([to_float(row, "jpeg80_decode_match") for row in selected]),
        "jpeg70_decode": mean([to_float(row, "jpeg70_decode_match") for row in selected]),
        "jpeg60_decode": mean([to_float(row, "jpeg60_decode_match") for row in selected]),
        "jpeg50_decode": mean([to_float(row, "jpeg50_decode_match") for row in selected]),
        "pseudo_roi_mse": mean([to_float(row, "roi_mse") for row in selected]),
        "background_mse": mean([to_float(row, "bg_mse") for row in selected]),
        "psnr": mean([to_float(row, "psnr") for row in selected]),
        "ssim": mean([to_float(row, "ssim") for row in selected]),
        "proxy_jaccard_drop": mean([to_float(row, "jaccard_drop") for row in selected]),
        "clean_proxy_jaccard": mean([to_float(row, "clean_proxy_jaccard") for row in selected]),
    }


def paired_delta(rows: list[dict], primary: str, baseline: str, key: str) -> float | None:
    by_variant: dict[str, dict[str, dict]] = {}
    for row in rows:
        by_variant.setdefault(str(row["variant"]), {})[str(row["image_id"])] = row
    primary_rows = by_variant.get(primary, {})
    baseline_rows = by_variant.get(baseline, {})
    shared = sorted(set(primary_rows).intersection(baseline_rows))
    if not shared:
        return None
    return mean([to_float(primary_rows[image_id], key) - to_float(baseline_rows[image_id], key) for image_id in shared])


def ordered_variants(rows: list[dict]) -> list[str]:
    variants = {str(row["variant"]) for row in rows}
    ordered = [variant for variant in PREFERRED_ORDER if variant in variants]
    ordered.extend(sorted(variants.difference(ordered)))
    return ordered


def write_json(payload: dict, path: Path) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main() -> None:
    args = build_parser().parse_args()
    run_dir = Path(args.run_dir)
    rows = read_csv(run_dir / "per_variant_metrics.csv")
    manifest_rows = read_csv(Path(args.manifest)) if Path(args.manifest).exists() else []
    source_snapshot = {}
    if Path(args.source_snapshot).exists():
        source_snapshot = json.loads(Path(args.source_snapshot).read_text(encoding="utf-8"))

    variants = {variant: summarize_variant(rows, variant) for variant in ordered_variants(rows)}
    deltas = {
        "clean_decode": paired_delta(rows, args.primary, args.baseline, "clean_decode_match"),
        "jpeg70_decode": paired_delta(rows, args.primary, args.baseline, "jpeg70_decode_match"),
        "pseudo_roi_mse": paired_delta(rows, args.primary, args.baseline, "roi_mse"),
        "background_mse": paired_delta(rows, args.primary, args.baseline, "bg_mse"),
        "psnr": paired_delta(rows, args.primary, args.baseline, "psnr"),
        "proxy_jaccard_drop": paired_delta(rows, args.primary, args.baseline, "jaccard_drop"),
    }
    summary = {
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "run_dir": str(run_dir),
        "num_images": len({row["image_id"] for row in rows}),
        "manifest_images": len(manifest_rows),
        "primary": args.primary,
        "baseline": args.baseline,
        "variants": variants,
        "paired_primary_minus_baseline": deltas,
        "source_snapshot": source_snapshot,
        "interpretation_flags": {
            "synthetic_generated_images": True,
            "pseudo_masks_only": True,
            "not_clinical_segmentation_evidence": True,
            "not_diagnostic_preservation_evidence": True,
            "title_scope_check_only": True,
        },
    }
    write_json(summary, run_dir / "synthetic_scope_summary.json")

    table_lines = []
    for variant, item in variants.items():
        table_lines.append(
            "| `{}` | {:.0f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                variant,
                item["n"],
                item["clean_decode"],
                item["jpeg70_decode"],
                item["pseudo_roi_mse"],
                item["background_mse"],
                item["proxy_jaccard_drop"],
                item["psnr"],
            )
        )
    delta_lines = []
    for key, value in deltas.items():
        if value is None:
            delta_lines.append(f"- `{key}`: unavailable")
        else:
            delta_lines.append(f"- `{key}`: `{value:+.4f}`")

    text = f"""# Synthetic Generated-Image Scope Check

**Date**: `{summary["created_at"]}`  
**Run directory**: `{run_dir}`  
**Dataset**: Cancer-Net SCa-Synth bounded `synth25` subset  
**Primary comparison**: `{args.primary}` minus `{args.baseline}`

## Scope

This is a bounded generated-dermoscopy transfer check. The public SCa-Synth repository exposes generated images but not lesion segmentation masks, so the ROI columns below use deterministic pseudo-lesion masks derived from the clean synthetic images. These numbers can support only title/scope wording that the pipeline executes on generated dermoscopy images. They do not support diagnostic preservation, clinical safety, or learned segmentation preservation.

## Variant Means

| Variant | N | Clean Decode | JPEG70 Decode | Pseudo-ROI MSE | Background MSE | Proxy Drop | PSNR |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(table_lines)}

## Paired Primary Minus Baseline

{chr(10).join(delta_lines)}

## Interpretation Guardrails

- Use this result only as a bounded synthetic-image scope check.
- Keep validation100 as the evidence source for the BIBM lesion-ROI claim.
- Do not describe pseudo-mask ROI metrics as clinical labels.
- If this result is weak or negative, soften generated-image wording in the title/abstract rather than launching broad synthetic sweeps.

## Provenance

- Source tree SHA: `{source_snapshot.get("source_head_sha", "unknown")}`
- Source URL: `https://github.com/catai9/Cancer-Net-SCa-Synth`
- Split manifest: `{args.manifest}`
"""
    (run_dir / "SYNTHETIC_SCOPE_RESULT.md").write_text(text, encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
