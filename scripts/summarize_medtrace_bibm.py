#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics

import numpy as np


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Summarize MedTrace BIBM pilot shard outputs.")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--dataset", default="isic")
    parser.add_argument("--output-dir", default="")
    return parser


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                fields.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=True), encoding="utf-8")


def to_float(row: dict, key: str, default: float = float("nan")) -> float:
    value = row.get(key, "")
    if value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def mean(values) -> float:
    vals = [float(v) for v in values if not np.isnan(float(v))]
    return float(statistics.fmean(vals)) if vals else float("nan")


def ratio(num: float, den: float) -> float:
    return float(num / den) if den else 0.0


def collect_rows(run_dir: Path, filename: str) -> list[dict]:
    direct = read_csv(run_dir / filename)
    if direct:
        return direct
    rows: list[dict] = []
    for shard in sorted(run_dir.glob("shard*")):
        rows.extend(read_csv(shard / filename))
    return rows


def attack_names(rows: list[dict]) -> list[str]:
    if not rows:
        return []
    names = sorted(
        key[: -len("_decode_match")]
        for key in rows[0]
        if key.endswith("_decode_match") and key != "clean_decode_match"
    )
    return names


def summarize_variant(rows: list[dict], variant: str, attacks: list[str]) -> dict:
    selected = [row for row in rows if row.get("variant") == variant]
    item = {
        "num_images": len(selected),
        "clean_edr": mean(to_float(row, "clean_decode_match", 0.0) for row in selected),
        "clean_ber": mean(1.0 - to_float(row, "clean_bit_accuracy", 0.0) for row in selected),
        "roi_mse": mean(to_float(row, "roi_mse") for row in selected),
        "boundary_mse": mean(to_float(row, "boundary_mse") for row in selected),
        "pdr": mean(to_float(row, "pdr") for row in selected),
        "global_mse": mean(to_float(row, "global_mse") for row in selected),
        "psnr": mean(to_float(row, "psnr") for row in selected),
        "ssim": mean(to_float(row, "ssim") for row in selected),
        "safe_candidate_used_rate": mean(to_float(row, "safe_candidate_used", 0.0) for row in selected),
        "fallback_used_rate": mean(to_float(row, "fallback_used", 0.0) for row in selected),
        "infeasible_rate": mean(to_float(row, "infeasible", 0.0) for row in selected),
        "avg_num_candidates_pass_gate": mean(to_float(row, "num_candidates_pass_gate", 0.0) for row in selected),
        "avg_num_candidates_pass_jpeg50_gate": mean(to_float(row, "num_candidates_pass_jpeg50_gate", 0.0) for row in selected),
    }
    for attack in attacks:
        item[f"{attack}_edr"] = mean(to_float(row, f"{attack}_decode_match", 0.0) for row in selected)
        item[f"{attack}_ber"] = mean(1.0 - to_float(row, f"{attack}_bit_accuracy", 0.0) for row in selected)
    return item


def table1(rows: list[dict], variants: list[str]) -> list[dict]:
    return [
        {
            "method": variant,
            "clean_edr": summarize_variant(rows, variant, ["jpeg70", "jpeg50"])["clean_edr"],
            "jpeg70_edr": summarize_variant(rows, variant, ["jpeg70", "jpeg50"]).get("jpeg70_edr"),
            "jpeg50_edr": summarize_variant(rows, variant, ["jpeg70", "jpeg50"]).get("jpeg50_edr"),
            "clean_ber": summarize_variant(rows, variant, [])["clean_ber"],
            "psnr": summarize_variant(rows, variant, [])["psnr"],
            "ssim": summarize_variant(rows, variant, [])["ssim"],
        }
        for variant in variants
    ]


def table1_main_baselines(rows: list[dict], variants: list[str]) -> list[dict]:
    preferred = [
        "vanilla_trustmark",
        "dwt_dct_svd",
        "dwt_dct_svd_mask_adaptation",
        "naive_mask_adaptation",
        "full_medtrace",
    ]
    selected = [variant for variant in preferred if variant in variants]
    return table1(rows, selected)


def table2(rows: list[dict], variants: list[str]) -> list[dict]:
    return [
        {
            "method": variant,
            "roi_mse": summarize_variant(rows, variant, [])["roi_mse"],
            "boundary_mse": summarize_variant(rows, variant, [])["boundary_mse"],
            "pdr": summarize_variant(rows, variant, [])["pdr"],
            "global_mse": summarize_variant(rows, variant, [])["global_mse"],
            "psnr": summarize_variant(rows, variant, [])["psnr"],
        }
        for variant in variants
    ]


def table4(rows: list[dict], variants: list[str], attacks: list[str]) -> list[dict]:
    out = []
    for variant in variants:
        item = {"method": variant}
        summary = summarize_variant(rows, variant, attacks)
        for attack in attacks:
            item[f"{attack}_edr"] = summary.get(f"{attack}_edr")
        out.append(item)
    return out


def table5(rows: list[dict], variants: list[str]) -> list[dict]:
    out = []
    for variant in variants:
        summary = summarize_variant(rows, variant, ["jpeg70"])
        out.append(
            {
                "variant": variant,
                "decode_gate": int(variant != "lcdp_without_decode_gate"),
                "energy_redistribution": int(variant in {"lcdp_without_decode_gate", "lcdp_without_boundary", "full_medtrace"}),
                "boundary_penalty": int(variant == "full_medtrace"),
                "candidate_selection": int(variant in {"lcdp_without_decode_gate", "lcdp_without_boundary", "full_medtrace", "full_medtrace_jpeg50_gate"}),
                "clean_edr": summary["clean_edr"],
                "jpeg70_edr": summary.get("jpeg70_edr"),
                "roi_mse": summary["roi_mse"],
                "boundary_mse": summary["boundary_mse"],
            }
        )
    return out


def table7_jpeg50_gate(rows: list[dict]) -> list[dict]:
    variants = [variant for variant in ["full_medtrace", "full_medtrace_jpeg50_gate"] if any(row.get("variant") == variant for row in rows)]
    out = []
    for variant in variants:
        summary = summarize_variant(rows, variant, ["jpeg70", "jpeg50"])
        out.append(
            {
                "method": variant,
                "selection_gate": "clean+jpeg70+jpeg50" if variant.endswith("jpeg50_gate") else "clean+jpeg70",
                "clean_edr": summary["clean_edr"],
                "jpeg70_edr": summary.get("jpeg70_edr"),
                "jpeg50_edr": summary.get("jpeg50_edr"),
                "roi_mse": summary["roi_mse"],
                "boundary_mse": summary["boundary_mse"],
                "pdr": summary["pdr"],
                "psnr": summary["psnr"],
                "infeasible_rate": summary["infeasible_rate"],
                "safe_candidate_used_rate": summary["safe_candidate_used_rate"],
                "avg_num_candidates_pass_gate": summary["avg_num_candidates_pass_gate"],
                "avg_num_candidates_pass_jpeg50_gate": summary["avg_num_candidates_pass_jpeg50_gate"],
            }
        )
    return out


def table6(rows: list[dict], candidate_rows: list[dict], dataset: str) -> list[dict]:
    full_rows = [row for row in rows if row.get("variant") == "full_medtrace"]
    selected_counts: dict[str, int] = {}
    for row in full_rows:
        key = row.get("selected_candidate_type", "none")
        selected_counts[key] = selected_counts.get(key, 0) + 1
    out = []
    candidate_types = sorted({row.get("candidate_type", "unknown") for row in candidate_rows}.union(selected_counts))
    total_selected = max(1, len(full_rows))
    for candidate_type in candidate_types:
        typed = [row for row in candidate_rows if row.get("candidate_type") == candidate_type]
        selected_count = selected_counts.get(candidate_type, 0)
        out.append(
            {
                "dataset": dataset,
                "variant": "full_medtrace",
                "candidate_type": candidate_type,
                "generated_count": len(typed),
                "clean_pass_count": sum(int(to_float(row, "candidate_pass_clean", 0.0)) for row in typed),
                "jpeg70_pass_count": sum(int(to_float(row, "candidate_pass_jpeg70", 0.0)) for row in typed),
                "gate_pass_count": sum(int(to_float(row, "candidate_pass_gate", 0.0)) for row in typed),
                "selected_count": selected_count,
                "selected_ratio": ratio(selected_count, total_selected),
                "roi_mse_mean": mean(to_float(row, "roi_mse") for row in typed),
                "boundary_mse_mean": mean(to_float(row, "boundary_mse") for row in typed),
                "pdr_mean": mean(to_float(row, "pdr") for row in typed),
            }
        )
    return out


def main() -> None:
    args = build_parser().parse_args()
    run_dir = Path(args.run_dir)
    out_dir = Path(args.output_dir) if args.output_dir else run_dir
    rows = collect_rows(run_dir, "per_variant_metrics.csv")
    if not rows:
        rows = collect_rows(run_dir, "per_variant_metrics.partial.csv")
    candidate_rows = collect_rows(run_dir, "candidate_metrics.csv")
    if not candidate_rows:
        candidate_rows = collect_rows(run_dir, "candidate_metrics.partial.csv")
    if not rows:
        raise RuntimeError(f"No per-variant rows found under {run_dir}")
    if not candidate_rows:
        raise RuntimeError(f"No candidate rows found under {run_dir}")
    variants = [
        "vanilla_trustmark",
        "dwt_dct_svd",
        "dwt_dct_svd_mask_adaptation",
        "naive_mask_adaptation",
        "lcdp_without_decode_gate",
        "lcdp_without_boundary",
        "full_medtrace",
        "full_medtrace_jpeg50_gate",
    ]
    variants = [variant for variant in variants if any(row.get("variant") == variant for row in rows)]
    attacks = attack_names(rows)
    variant_summaries = {variant: summarize_variant(rows, variant, attacks) for variant in variants}
    full_rows = [row for row in rows if row.get("variant") == "full_medtrace"]
    distribution: dict[str, int] = {}
    for row in full_rows:
        key = row.get("selected_candidate_type", "none")
        distribution[key] = distribution.get(key, 0) + 1

    write_csv(rows, out_dir / "per_variant_metrics.csv")
    write_csv(candidate_rows, out_dir / "candidate_metrics.csv")
    write_csv(table1(rows, variants), out_dir / "table1_watermark_quality.csv")
    write_csv(table1_main_baselines(rows, variants), out_dir / "table1_main_baselines.csv")
    write_csv(table2(rows, variants), out_dir / "table2_medical_region.csv")
    write_csv(table2(rows, variants), out_dir / "table2_region_distortion.csv")
    write_csv(table4(rows, variants, attacks), out_dir / "table4_heldout_robustness.csv")
    write_csv(table4(rows, variants, attacks), out_dir / "table3_heldout_robustness.csv")
    write_csv(table5(rows, variants), out_dir / "table5_ablation.csv")
    write_csv(table6(rows, candidate_rows, args.dataset), out_dir / "table6_candidate_selection.csv")
    write_csv(table7_jpeg50_gate(rows), out_dir / "table7_jpeg50_gate_tradeoff.csv")
    write_csv(
        [
            {
                "method": variant,
                "roi_mse": variant_summaries[variant]["roi_mse"],
                "jpeg70_edr": variant_summaries[variant].get("jpeg70_edr"),
                "infeasible_rate": variant_summaries[variant]["infeasible_rate"],
            }
            for variant in variants
        ],
        out_dir / "figure_tradeoff_data.csv",
    )
    full_summary = variant_summaries.get("full_medtrace", {})
    full_jpeg50_summary = variant_summaries.get("full_medtrace_jpeg50_gate", {})
    jpeg50_rows = [row for row in rows if row.get("variant") == "full_medtrace_jpeg50_gate"]
    jpeg50_distribution: dict[str, int] = {}
    for row in jpeg50_rows:
        key = row.get("selected_candidate_type", "none")
        jpeg50_distribution[key] = jpeg50_distribution.get(key, 0) + 1
    summary = {
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "bibm_pilot_result": True,
        "official_result": False,
        "run_dir": str(run_dir),
        "dataset": args.dataset,
        "num_images": len({row.get("image_id") for row in rows}),
        "variants": variant_summaries,
        "gate_attack": "jpeg70",
        "heldout_attacks": [attack for attack in attacks if attack != "jpeg70"],
        "full_medtrace_candidate_distribution": distribution,
        "full_medtrace_safe_candidate_used_rate": full_summary.get("safe_candidate_used_rate"),
        "full_medtrace_fallback_used_rate": full_summary.get("fallback_used_rate"),
        "full_medtrace_infeasible_rate": full_summary.get("infeasible_rate"),
        "full_medtrace_avg_num_candidates_pass_gate": full_summary.get("avg_num_candidates_pass_gate"),
        "full_medtrace_jpeg50_gate_candidate_distribution": jpeg50_distribution,
        "full_medtrace_jpeg50_gate_safe_candidate_used_rate": full_jpeg50_summary.get("safe_candidate_used_rate"),
        "full_medtrace_jpeg50_gate_fallback_used_rate": full_jpeg50_summary.get("fallback_used_rate"),
        "full_medtrace_jpeg50_gate_infeasible_rate": full_jpeg50_summary.get("infeasible_rate"),
        "full_medtrace_jpeg50_gate_avg_num_candidates_pass_gate": full_jpeg50_summary.get("avg_num_candidates_pass_jpeg50_gate"),
        "nan_policy": "Infeasible full_medtrace samples count as decode failures; NaN ROI/Boundary/PDR/image-quality values are excluded from means.",
    }
    write_json(summary, out_dir / "summary.json")
    print(json.dumps(summary, indent=2, allow_nan=True))


if __name__ == "__main__":
    main()
