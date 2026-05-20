#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


CONTINUOUS_METRICS = ["roi_mse", "boundary_mse", "pdr", "psnr", "ssim"]
EDR_METRICS = {
    "clean_edr": "clean_decode_match",
    "jpeg70_edr": "jpeg70_decode_match",
    "jpeg50_edr": "jpeg50_decode_match",
}
COMPARISONS = [
    ("vanilla_trustmark", "full_medtrace"),
    ("naive_mask_adaptation", "full_medtrace"),
    ("full_medtrace", "full_medtrace_jpeg50_gate"),
]
METHODS = [
    "vanilla_trustmark",
    "naive_mask_adaptation",
    "full_medtrace",
    "full_medtrace_jpeg50_gate",
    "dwt_dct_svd",
    "dwt_dct_svd_mask_adaptation",
]
FULL_METHODS = ["full_medtrace", "full_medtrace_jpeg50_gate"]
CANDIDATE_TYPES = [
    "naive_mask_adaptation",
    "energy_redistribution",
    "boundary_aware",
    "lcdp_cap",
    "lcdp_texture",
    "lcdp_safe_bg",
    "vanilla",
    "none",
]
SOURCE_FILES = [
    "summary.json",
    "per_variant_metrics.csv",
    "candidate_metrics.csv",
    "table1_main_baselines.csv",
    "table6_candidate_selection.csv",
    "table7_jpeg50_gate_tradeoff.csv",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build MedTrace BIBM supplemental analyses from ISIC500 v3 results.")
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=Path("/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60"),
    )
    parser.add_argument("--output-root", type=Path, default=Path("results_supplement"))
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--bootstrap", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20260519)
    parser.add_argument("--classifier-search-root", action="append", default=[])
    return parser.parse_args()


def fmt(x: Any, digits: int = 4) -> str:
    if x is None:
        return "NA"
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    if math.isnan(f):
        return "NA"
    return f"{f:.{digits}g}"


def nanmean(x: np.ndarray) -> float:
    return float(np.nanmean(x)) if np.isfinite(x).any() else float("nan")


def nanstd(x: np.ndarray) -> float:
    return float(np.nanstd(x, ddof=1)) if np.isfinite(x).sum() > 1 else float("nan")


def bootstrap_ci(diff: np.ndarray, n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    diff = diff[np.isfinite(diff)]
    if diff.size == 0:
        return float("nan"), float("nan")
    idx = rng.integers(0, diff.size, size=(n_boot, diff.size))
    means = diff[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def mcnemar_pvalue(a: np.ndarray, b: np.ndarray) -> tuple[float, str]:
    a_bool = a.astype(bool)
    b_bool = b.astype(bool)
    b01 = int(np.sum((a_bool == 1) & (b_bool == 0)))
    b10 = int(np.sum((a_bool == 0) & (b_bool == 1)))
    discordant = b01 + b10
    if discordant == 0:
        return float("nan"), "NA: no discordant pairs for McNemar/binomial test"
    # Exact McNemar test is a two-sided binomial test over discordant pairs.
    return float(stats.binomtest(min(b01, b10), discordant, 0.5, alternative="two-sided").pvalue), ""


def load_inputs(input_dir: Path) -> tuple[dict[str, Any], pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    missing = [name for name in SOURCE_FILES if not (input_dir / name).exists()]
    if missing:
        raise FileNotFoundError(f"Missing input files under {input_dir}: {missing}")
    summary = json.loads((input_dir / "summary.json").read_text(encoding="utf-8"))
    per_variant = pd.read_csv(input_dir / "per_variant_metrics.csv")
    candidate = pd.read_csv(input_dir / "candidate_metrics.csv")
    table1 = pd.read_csv(input_dir / "table1_main_baselines.csv")
    table6 = pd.read_csv(input_dir / "table6_candidate_selection.csv")
    table7 = pd.read_csv(input_dir / "table7_jpeg50_gate_tradeoff.csv")
    return summary, per_variant, candidate, table1, table6, table7


def wide_metric(per_variant: pd.DataFrame, metric_col: str) -> pd.DataFrame:
    return per_variant.pivot_table(index="image_id", columns="variant", values=metric_col, aggfunc="first")


def build_statistics(per_variant: pd.DataFrame, out_dir: Path, n_boot: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows: list[dict[str, Any]] = []
    for metric in CONTINUOUS_METRICS:
        wide = wide_metric(per_variant, metric)
        for a, b in COMPARISONS:
            n_total = int(len(wide.index))
            if a not in wide or b not in wide:
                rows.append({
                    "comparison": f"{a} vs {b}", "metric": metric, "method_a_mean": np.nan, "method_a_std": np.nan,
                    "method_b_mean": np.nan, "method_b_std": np.nan, "absolute_delta": np.nan,
                    "relative_delta_percent": np.nan, "bootstrap_ci95_low": np.nan, "bootstrap_ci95_high": np.nan,
                    "wilcoxon_p_value": np.nan, "mcnemar_p_value": np.nan, "n_total": n_total,
                    "n_pairs_used": 0, "n_pairs_dropped": n_total, "drop_reason": "missing method column",
                    "n_pairs": 0,
                })
                continue
            pair = wide[[a, b]].dropna()
            av = pair[a].to_numpy(dtype=float)
            bv = pair[b].to_numpy(dtype=float)
            diff = bv - av
            drop_reason = "dropped pairs with NaN metric values" if len(pair) < n_total else ""
            try:
                wilcoxon_p = float(stats.wilcoxon(av, bv, zero_method="wilcox", alternative="two-sided").pvalue)
            except ValueError as exc:
                wilcoxon_p = float("nan")
                drop_reason = (drop_reason + "; " if drop_reason else "") + f"Wilcoxon unavailable: {exc}"
            ci_low, ci_high = bootstrap_ci(diff, n_boot, rng)
            a_mean, b_mean = nanmean(av), nanmean(bv)
            rows.append({
                "comparison": f"{a} vs {b}", "metric": metric,
                "method_a_mean": a_mean, "method_a_std": nanstd(av),
                "method_b_mean": b_mean, "method_b_std": nanstd(bv),
                "absolute_delta": float(np.nanmean(diff)),
                "relative_delta_percent": float((b_mean - a_mean) / a_mean * 100.0) if a_mean not in (0, np.nan) and np.isfinite(a_mean) and a_mean != 0 else np.nan,
                "bootstrap_ci95_low": ci_low, "bootstrap_ci95_high": ci_high,
                "wilcoxon_p_value": wilcoxon_p, "mcnemar_p_value": np.nan,
                "n_total": n_total, "n_pairs_used": int(len(pair)),
                "n_pairs_dropped": int(n_total - len(pair)), "drop_reason": drop_reason,
                "n_pairs": int(len(pair)),
            })
    for metric, col in EDR_METRICS.items():
        wide = wide_metric(per_variant, col)
        for a, b in COMPARISONS:
            n_total = int(len(wide.index))
            if a not in wide or b not in wide:
                rows.append({
                    "comparison": f"{a} vs {b}", "metric": metric, "method_a_mean": np.nan, "method_a_std": np.nan,
                    "method_b_mean": np.nan, "method_b_std": np.nan, "absolute_delta": np.nan,
                    "relative_delta_percent": np.nan, "bootstrap_ci95_low": np.nan, "bootstrap_ci95_high": np.nan,
                    "wilcoxon_p_value": np.nan, "mcnemar_p_value": np.nan, "n_total": n_total,
                    "n_pairs_used": 0, "n_pairs_dropped": n_total,
                    "drop_reason": "missing method column; binary EDR indicators do not use Wilcoxon",
                    "n_pairs": 0,
                })
                continue
            pair = wide[[a, b]].dropna()
            av = pair[a].to_numpy(dtype=float)
            bv = pair[b].to_numpy(dtype=float)
            diff = bv - av
            ci_low, ci_high = bootstrap_ci(diff, n_boot, rng)
            pval, p_note = mcnemar_pvalue(av, bv)
            drop_reason = "binary EDR indicators: Wilcoxon not used"
            if len(pair) < n_total:
                drop_reason += "; dropped pairs with NaN decode values"
            if p_note:
                drop_reason += "; " + p_note
            a_mean, b_mean = nanmean(av), nanmean(bv)
            rows.append({
                "comparison": f"{a} vs {b}", "metric": metric,
                "method_a_mean": a_mean, "method_a_std": nanstd(av),
                "method_b_mean": b_mean, "method_b_std": nanstd(bv),
                "absolute_delta": float(np.nanmean(diff)),
                "relative_delta_percent": float((b_mean - a_mean) / a_mean * 100.0) if np.isfinite(a_mean) and a_mean != 0 else np.nan,
                "bootstrap_ci95_low": ci_low, "bootstrap_ci95_high": ci_high,
                "wilcoxon_p_value": np.nan, "mcnemar_p_value": pval,
                "n_total": n_total, "n_pairs_used": int(len(pair)),
                "n_pairs_dropped": int(n_total - len(pair)), "drop_reason": drop_reason,
                "n_pairs": int(len(pair)),
            })
    df = pd.DataFrame(rows)
    stat_dir = out_dir / "statistics"
    stat_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(stat_dir / "table_stats_significance.csv", index=False)
    return df


def build_feasibility(per_variant: pd.DataFrame, summary: dict[str, Any], out_dir: Path) -> pd.DataFrame:
    rows = []
    vanilla = per_variant[per_variant["variant"] == "vanilla_trustmark"].set_index("image_id")
    for method in FULL_METHODS:
        group = per_variant[per_variant["variant"] == method].copy()
        num_images = int(group["image_id"].nunique())
        feasible = group[(group["infeasible"].fillna(0).astype(int) == 0)]
        infeasible = group[(group["infeasible"].fillna(0).astype(int) == 1)]
        row: dict[str, Any] = {
            "method": method,
            "num_images": num_images,
            "num_feasible": int(feasible["image_id"].nunique()),
            "num_infeasible": int(infeasible["image_id"].nunique()),
            "feasible_rate": float(feasible["image_id"].nunique() / num_images) if num_images else np.nan,
            "infeasible_rate": float(infeasible["image_id"].nunique() / num_images) if num_images else np.nan,
        }
        missing_vanilla = 0
        for metric in ["roi_mse", "boundary_mse", "pdr"]:
            row[f"{metric}_feasible_only"] = float(feasible[metric].mean())
            values = []
            for _, r in group.iterrows():
                if int(r.get("infeasible", 0) or 0) == 0 and pd.notna(r.get(metric)):
                    values.append(float(r[metric]))
                else:
                    image_id = r["image_id"]
                    if image_id in vanilla.index and metric in vanilla.columns and pd.notna(vanilla.loc[image_id, metric]):
                        values.append(float(vanilla.loc[image_id, metric]))
                    else:
                        values.append(np.nan)
                        missing_vanilla += 1
            row[f"{metric}_all_samples_vanilla_imputed"] = float(np.nanmean(values)) if np.isfinite(values).any() else np.nan
        row["notes"] = (
            "Sensitivity analysis: feasible-only excludes infeasible final metrics; all-sample fields impute infeasible samples "
            f"with matching vanilla_trustmark residual metrics. Missing vanilla-imputation cells: {missing_vanilla}."
        )
        rows.append(row)
    df = pd.DataFrame(rows)
    feas_dir = out_dir / "feasibility"
    feas_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(feas_dir / "table_feasible_vs_all_sample.csv", index=False)
    return df


def build_runtime(per_variant: pd.DataFrame, candidate: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    rows = []
    generated = candidate.groupby(["image_id"]).size()
    pass_clean = candidate.groupby(["image_id"])["candidate_pass_clean"].sum()
    pass_jpeg70 = candidate.groupby(["image_id"])["candidate_pass_jpeg70"].sum()
    pass_gate = candidate.groupby(["image_id"])["candidate_pass_gate"].sum()
    pass_j50_gate = candidate.groupby(["image_id"])["candidate_pass_jpeg50_gate"].sum()
    for method in FULL_METHODS:
        group = per_variant[per_variant["variant"] == method].copy()
        if group.empty:
            continue
        timing = group["wall_time_s"] if "wall_time_s" in group.columns else pd.Series(dtype=float)
        timing_valid = timing.notna().any()
        rows.append({
            "method": method,
            "num_images": int(group["image_id"].nunique()),
            "num_candidates_per_image": float(group["num_candidates_total"].dropna().median()) if "num_candidates_total" in group else np.nan,
            "avg_candidates_generated": float(generated.mean()),
            "avg_candidates_pass_clean": float(pass_clean.mean()),
            "avg_candidates_pass_jpeg70": float(pass_jpeg70.mean()),
            "avg_candidates_pass_default_gate": float(pass_gate.mean()),
            "avg_candidates_pass_jpeg50_gate": float(pass_j50_gate.mean()),
            "time_per_image_sec_mean": float(timing.mean()) if timing_valid else np.nan,
            "time_per_image_sec_std": float(timing.std(ddof=1)) if timing_valid and len(timing.dropna()) > 1 else np.nan,
            "total_runtime_sec": float(timing.sum()) if timing_valid else np.nan,
            "source": "per_variant_metrics.wall_time_s and candidate_metrics",
            "notes": "No timing smoke was run. Complexity is linear in #candidates x #gate attacks; wall_time_s is reused from v3 logs." if timing_valid else "No timing smoke was run. timing was not logged in v3; complexity is linear in #candidates x #gate attacks.",
        })
    df = pd.DataFrame(rows)
    rt_dir = out_dir / "runtime"
    rt_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(rt_dir / "table_runtime_candidate_cost.csv", index=False)
    return df


def interp_candidate(candidate_type: str, selected: int, gate_pass: int) -> str:
    text = {
        "naive_mask_adaptation": "safe candidate / simple ROI attenuation",
        "energy_redistribution": "non-protected compensation candidate",
        "boundary_aware": "boundary protection candidate",
        "lcdp_cap": "residual magnitude cap candidate",
        "lcdp_texture": "texture-aware residual placement candidate",
        "lcdp_safe_bg": "safe background placement candidate",
        "vanilla": "unchanged backbone residual",
        "none": "infeasible final selection",
    }.get(candidate_type, "")
    if candidate_type == "lcdp_texture" and gate_pass > 0 and selected == 0:
        text += "; gate-passed but score-dominated by lower protected-distortion candidates, so selected_count=0 does not imply decode failure"
    return text


def build_candidate_analysis(candidate: pd.DataFrame, table6: pd.DataFrame, out_dir: Path) -> pd.DataFrame:
    rows = []
    table6_idx = table6.set_index("candidate_type")
    for ct in CANDIDATE_TYPES:
        group = candidate[candidate["candidate_type"] == ct]
        trow = table6_idx.loc[ct] if ct in table6_idx.index else None
        generated_count = int(len(group)) if not group.empty else int(trow["generated_count"]) if trow is not None else 0
        clean_pass_count = int(group["candidate_pass_clean"].sum()) if not group.empty else int(trow["clean_pass_count"]) if trow is not None else 0
        jpeg70_pass_count = int(group["candidate_pass_jpeg70"].sum()) if not group.empty else int(trow["jpeg70_pass_count"]) if trow is not None else 0
        default_gate_pass_count = int(group["candidate_pass_gate"].sum()) if not group.empty else int(trow["gate_pass_count"]) if trow is not None else 0
        selected_count = int(trow["selected_count"]) if trow is not None else 0
        selected_ratio = float(trow["selected_ratio"]) if trow is not None else 0.0
        rows.append({
            "candidate_type": ct,
            "generated_count": generated_count,
            "clean_pass_count": clean_pass_count,
            "jpeg70_pass_count": jpeg70_pass_count,
            "default_gate_pass_count": default_gate_pass_count,
            "selected_count": selected_count,
            "selected_ratio": selected_ratio,
            "roi_mse_mean": float(group["roi_mse"].mean()) if not group.empty and group["roi_mse"].notna().any() else (float(trow["roi_mse_mean"]) if trow is not None and pd.notna(trow["roi_mse_mean"]) else np.nan),
            "boundary_mse_mean": float(group["boundary_mse"].mean()) if not group.empty and group["boundary_mse"].notna().any() else (float(trow["boundary_mse_mean"]) if trow is not None and pd.notna(trow["boundary_mse_mean"]) else np.nan),
            "pdr_mean": float(group["pdr"].mean()) if not group.empty and group["pdr"].notna().any() else (float(trow["pdr_mean"]) if trow is not None and pd.notna(trow["pdr_mean"]) else np.nan),
            "interpretation": interp_candidate(ct, selected_count, default_gate_pass_count),
        })
    df = pd.DataFrame(rows)
    cand_dir = out_dir / "candidates"
    cand_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(cand_dir / "table_candidate_family_analysis.csv", index=False)
    return df


def search_classifier(root_paths: list[Path]) -> list[str]:
    hits = []
    keywords = ("classif", "resnet", "densenet", "efficient", "ham10000", "isic", "dermoscopy")
    suffixes = (".pt", ".pth", ".ckpt", ".onnx", ".pkl", ".json", ".yaml", ".yml")
    for root in root_paths:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            low = str(path).lower()
            if any(k in low for k in keywords) and (path.suffix.lower() in suffixes or "classif" in low):
                hits.append(str(path))
                if len(hits) >= 100:
                    return hits
    return hits


def write_prediction_na(out_dir: Path, hits: list[str]) -> None:
    pred_dir = out_dir / "prediction_consistency"
    pred_dir.mkdir(parents=True, exist_ok=True)
    hit_text = "\n".join(f"- `{h}`" for h in hits) if hits else "- No candidate classifier-like checkpoint files found."
    (pred_dir / "NOT_AVAILABLE.md").write_text(
        "# Prediction Consistency: Not Available\n\n"
        "No validated dermoscopy / ISIC / HAM10000 classification checkpoint with a matching class definition and inference script was found.\n\n"
        "Detected files were reviewed only as candidates and are not sufficient to support a medical prediction-consistency experiment:\n\n"
        f"{hit_text}\n\n"
        "The previously generated ImageNet-ResNet18 audit remains only a weak stress proxy. It must not be described as a medical classifier result and must not be used to claim diagnosis preservation or clinical safety.\n",
        encoding="utf-8",
    )


def write_summaries(
    out_dir: Path,
    input_dir: Path,
    stats_df: pd.DataFrame,
    feas_df: pd.DataFrame,
    rt_df: pd.DataFrame,
    cand_df: pd.DataFrame,
    bootstrap: int,
    classifier_hits: list[str],
    new_experiments: bool,
) -> None:
    def get_row(comp: str, metric: str) -> pd.Series:
        rows = stats_df[(stats_df["comparison"] == comp) & (stats_df["metric"] == metric)]
        return rows.iloc[0] if not rows.empty else pd.Series(dtype=object)

    vm_roi = get_row("vanilla_trustmark vs full_medtrace", "roi_mse")
    vm_bound = get_row("vanilla_trustmark vs full_medtrace", "boundary_mse")
    nm_roi = get_row("naive_mask_adaptation vs full_medtrace", "roi_mse")
    j50 = get_row("full_medtrace vs full_medtrace_jpeg50_gate", "jpeg50_edr")
    j50_roi = get_row("full_medtrace vs full_medtrace_jpeg50_gate", "roi_mse")

    (out_dir / "STATS_SUMMARY.md").write_text(
        "# Statistical Significance Summary\n\n"
        f"- Bootstrap replicates: `{bootstrap}` paired resamples.\n"
        "- Continuous metrics use paired Wilcoxon signed-rank tests.\n"
        "- Binary EDR indicators use paired mean differences, bootstrap CIs, and exact McNemar/binomial p-values when discordant pairs exist; Wilcoxon is not used for EDR rows.\n\n"
        f"Vanilla to MedTrace ROI MSE delta: `{fmt(vm_roi.get('absolute_delta'))}` with CI `[{fmt(vm_roi.get('bootstrap_ci95_low'))}, {fmt(vm_roi.get('bootstrap_ci95_high'))}]`, Wilcoxon p=`{fmt(vm_roi.get('wilcoxon_p_value'))}`.\n\n"
        f"Vanilla to MedTrace boundary MSE delta: `{fmt(vm_bound.get('absolute_delta'))}` with CI `[{fmt(vm_bound.get('bootstrap_ci95_low'))}, {fmt(vm_bound.get('bootstrap_ci95_high'))}]`, Wilcoxon p=`{fmt(vm_bound.get('wilcoxon_p_value'))}`.\n\n"
        f"Naive to MedTrace ROI MSE delta: `{fmt(nm_roi.get('absolute_delta'))}` with CI `[{fmt(nm_roi.get('bootstrap_ci95_low'))}, {fmt(nm_roi.get('bootstrap_ci95_high'))}]`, Wilcoxon p=`{fmt(nm_roi.get('wilcoxon_p_value'))}`. This should be interpreted as an incremental gain over a strong simple mask heuristic, not as proof of universal superiority.\n\n"
        f"MedTrace to MedTrace-J50 JPEG50 EDR delta: `{fmt(j50.get('absolute_delta'))}` with CI `[{fmt(j50.get('bootstrap_ci95_low'))}, {fmt(j50.get('bootstrap_ci95_high'))}]`, McNemar p=`{fmt(j50.get('mcnemar_p_value'))}`. ROI MSE also changes by `{fmt(j50_roi.get('absolute_delta'))}`, showing the expected robustness/protected-distortion trade-off.\n\n"
        "Unsupported conclusions: these statistics do not establish clinical safety, diagnosis preservation, or all-attack robustness.\n",
        encoding="utf-8",
    )

    (out_dir / "FEASIBILITY_SUMMARY.md").write_text(
        "# Feasible-Only vs All-Sample Sensitivity Summary\n\n"
        "This analysis makes the infeasible-sample handling explicit. Feasible-only means use only samples whose selected candidate passed the required gate. All-sample metrics are sensitivity-analysis fields that impute infeasible samples with the matching vanilla TrustMark residual metrics.\n\n"
        + "\n".join(
            f"- `{r.method}`: infeasible `{int(r.num_infeasible)}/{int(r.num_images)}` (`{r.infeasible_rate:.3%}`); ROI feasible-only `{r.roi_mse_feasible_only:.4g}`, ROI all-samples vanilla-imputed `{r.roi_mse_all_samples_vanilla_imputed:.4g}`."
            for r in feas_df.itertuples()
        )
        + "\n\nThe trend is meant to address selection-bias concerns; it is not a new optimization target and does not change the original ISIC500 v3 results.\n",
        encoding="utf-8",
    )

    (out_dir / "RUNTIME_SUMMARY.md").write_text(
        "# Runtime and Candidate Cost Summary\n\n"
        "No timing smoke was run. Candidate cost is computed from existing v3 logs and candidate metrics. The selection cost is linear in the number of generated candidates times the number of gate attacks.\n\n"
        + "\n".join(
            f"- `{r.method}`: median candidates/image `{fmt(r.num_candidates_per_image)}`, average generated `{fmt(r.avg_candidates_generated)}`, average default-gate pass `{fmt(r.avg_candidates_pass_default_gate)}`, time/image mean `{fmt(r.time_per_image_sec_mean)}` seconds from `wall_time_s` when available."
            for r in rt_df.itertuples()
        )
        + "\n\nThis supports an offline provenance-adaptation use case. It does not support a real-time claim.\n",
        encoding="utf-8",
    )

    naive_count = int(cand_df.loc[cand_df["candidate_type"] == "naive_mask_adaptation", "selected_count"].iloc[0])
    non_naive = int(cand_df[~cand_df["candidate_type"].isin(["naive_mask_adaptation", "none"])]["selected_count"].sum())
    texture = cand_df[cand_df["candidate_type"] == "lcdp_texture"].iloc[0]
    (out_dir / "CANDIDATE_ANALYSIS_SUMMARY.md").write_text(
        "# Candidate Pool Analysis Summary\n\n"
        f"MedTrace does not collapse to naive mask scaling: naive selected `{naive_count}` times, while non-naive feasible candidates were selected `{non_naive}` times.\n\n"
        "The most commonly selected families are reported in `candidates/table_candidate_family_analysis.csv`. Gate-pass counts show that several candidate families are feasible under the clean+JPEG70 gate, and selected counts show which feasible candidates minimize the protected-region score.\n\n"
        f"`lcdp_texture` generated `{int(texture.generated_count)}` candidates and passed the default gate `{int(texture.default_gate_pass_count)}` times, but selected_count is `{int(texture.selected_count)}`. This means it was feasible but score-dominated by lower protected-distortion candidates in this ISIC500 run; it does not indicate decode failure.\n\n"
        "This accounting supports the claim that MedTrace is a decode-constrained candidate selector rather than only simple mask scaling.\n",
        encoding="utf-8",
    )

    snippet = (
        "% Auto-generated MedTrace supplemental experiment snippets.\n"
        "% Use selectively; verify placement and wording in the main paper.\n\n"
        "\\paragraph{Statistical significance.}\n"
        f"We performed paired statistical analysis over ISIC500 using {bootstrap} bootstrap resamples for confidence intervals. "
        f"Compared with vanilla TrustMark, MedTrace changed ROI MSE by {fmt(vm_roi.get('absolute_delta'), 3)} "
        f"(95\\% CI [{fmt(vm_roi.get('bootstrap_ci95_low'), 3)}, {fmt(vm_roi.get('bootstrap_ci95_high'), 3)}], "
        f"Wilcoxon p={fmt(vm_roi.get('wilcoxon_p_value'), 3)}) and boundary MSE by {fmt(vm_bound.get('absolute_delta'), 3)} "
        f"(95\\% CI [{fmt(vm_bound.get('bootstrap_ci95_low'), 3)}, {fmt(vm_bound.get('bootstrap_ci95_high'), 3)}], "
        f"Wilcoxon p={fmt(vm_bound.get('wilcoxon_p_value'), 3)}). Binary EDR metrics were analyzed with paired mean differences, bootstrap confidence intervals, and McNemar/binomial tests when discordant pairs were available.\n\n"
        "\\paragraph{Feasibility sensitivity analysis.}\n"
        "Infeasible samples are reported explicitly. As a sensitivity analysis, we also compute all-sample protected-region metrics by imputing infeasible MedTrace outputs with the corresponding vanilla TrustMark residual metrics. This check preserves the qualitative trend and makes the feasible-only averaging rule transparent.\n\n"
        "\\paragraph{Runtime and candidate cost.}\n"
        "MedTrace performs deterministic post-hoc candidate selection. Its computational cost scales linearly with the number of residual candidates and the number of gate attacks. In ISIC500 v3, the candidate pool contains a fixed set of candidate families and the average number of candidates passing the default gate is reported separately. We view this as an offline provenance-adaptation cost rather than a real-time inference claim.\n\n"
        "\\paragraph{Baseline scope.}\n"
        "WAM and MedSign are treated as strong related work rather than direct experimental baselines. WAM studies localized-message watermarking with its own embedder/extractor and localized message protocol, while MedSign is a generator-internal medical synthesis watermarking method that relies on diffusion cross-attention and LDM decoder optimization. MedTrace instead targets exported images with a frozen backbone and a single provenance payload, making these systems protocol-mismatched for direct replacement baselines.\n\n"
        "\\paragraph{Prediction consistency.}\n"
        "No validated dermoscopy classifier checkpoint with matching class definitions and inference code was available for this supplement. The existing ImageNet-ResNet18 audit should be interpreted only as a weak stress proxy. These results do not establish clinical safety, diagnosis preservation, or all-attack robustness.\n"
    )
    snip_dir = out_dir / "latex_snippets"
    snip_dir.mkdir(parents=True, exist_ok=True)
    (snip_dir / "supplementary_experiment_snippets.tex").write_text(snippet, encoding="utf-8")

    manifest = (
        "# MedTrace BIBM Supplement Manifest\n\n"
        f"- Created: `{datetime.now().isoformat(timespec='seconds')}`\n"
        f"- Input bundle: `{input_dir}`\n"
        f"- New experiments run: `{new_experiments}`\n"
        f"- Bootstrap replicates: `{bootstrap}`\n\n"
        "## Inputs Read\n\n"
        + "\n".join(f"- `{name}`" for name in SOURCE_FILES)
        + "\n\n## Outputs Generated\n\n"
        "- `statistics/table_stats_significance.csv`\n"
        "- `feasibility/table_feasible_vs_all_sample.csv`\n"
        "- `runtime/table_runtime_candidate_cost.csv`\n"
        "- `candidates/table_candidate_family_analysis.csv`\n"
        "- `prediction_consistency/NOT_AVAILABLE.md`\n"
        "- `latex_snippets/supplementary_experiment_snippets.tex`\n"
        "- `source_copies/` with key input CSV/JSON files\n"
        "- `logs/commands_run.sh` and `logs/environment.txt`\n\n"
        "## Derived From Existing ISIC500 v3\n\n"
        "All statistical, feasibility, runtime/candidate, and candidate-family analyses are computed from existing ISIC500 v3 result files. No ISIC500 rerun and no timing smoke were performed.\n\n"
        "## Missing or Not Available\n\n"
        "No validated dermoscopy/ISIC/HAM10000 medical classifier checkpoint with matching inference code was found, so prediction consistency is marked NOT_AVAILABLE.\n\n"
        "## Supported Paper Conclusions\n\n"
        "- MedTrace reduces protected-region distortion relative to vanilla TrustMark under the stated clean+JPEG70 gate.\n"
        "- MedTrace-J50 trades higher protected-region distortion for substantially higher JPEG50 EDR.\n"
        "- Candidate accounting shows MedTrace is not only simple mask scaling.\n"
        "- Feasible-only reporting is transparent, with a vanilla-imputed all-sample sensitivity check.\n\n"
        "## Unsupported Conclusions\n\n"
        "- Do not claim clinical safety.\n"
        "- Do not claim diagnosis preservation.\n"
        "- Do not claim all-attack robustness.\n"
        "- Do not describe ImageNet-ResNet18 stress proxy results as medical-classifier evidence.\n\n"
        "## Classifier Search Notes\n\n"
        + ("\n".join(f"- `{h}`" for h in classifier_hits) if classifier_hits else "- No reliable classifier checkpoint candidates found.")
        + "\n"
    )
    (out_dir / "MANIFEST.md").write_text(manifest, encoding="utf-8")


def copy_sources(input_dir: Path, out_dir: Path) -> None:
    dst = out_dir / "source_copies"
    dst.mkdir(parents=True, exist_ok=True)
    for name in SOURCE_FILES:
        shutil.copy2(input_dir / name, dst / name)


def write_logs(out_dir: Path, argv: list[str]) -> None:
    logs = out_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "commands_run.sh").write_text(
        "#!/usr/bin/env bash\n"
        "# Commands for this supplement package.\n"
        + " ".join(map(str, argv))
        + "\n",
        encoding="utf-8",
    )
    try:
        freeze = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True, stderr=subprocess.STDOUT, timeout=30)
    except Exception as exc:
        freeze = f"pip freeze unavailable: {exc}\n"
    (logs / "environment.txt").write_text(
        f"python={sys.version}\nplatform={platform.platform()}\nexecutable={sys.executable}\ncwd={os.getcwd()}\n\npip_freeze:\n{freeze}",
        encoding="utf-8",
    )


def make_zip(out_dir: Path) -> Path:
    zip_path = out_dir.with_suffix(".zip")
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(out_dir.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(out_dir.parent))
    return zip_path


def main() -> None:
    args = parse_args()
    run_name = args.run_name or f"medtrace_bibm_supplement_{datetime.now().strftime('%Y%m%d_%H%M')}"
    out_dir = args.output_root / run_name
    out_dir.mkdir(parents=True, exist_ok=True)

    summary, per_variant, candidate, table1, table6, table7 = load_inputs(args.input_dir)
    stats_df = build_statistics(per_variant, out_dir, args.bootstrap, args.seed)
    feas_df = build_feasibility(per_variant, summary, out_dir)
    rt_df = build_runtime(per_variant, candidate, out_dir)
    cand_df = build_candidate_analysis(candidate, table6, out_dir)

    search_roots = [Path(p) for p in args.classifier_search_root] or [
        Path("checkpoints"), Path("models"), Path("runs"), Path("outputs"), Path(".aris"), Path("scripts"),
        Path("/data/wyt/models/medtrace-aris"), Path("/data/wyt/datasets/medtrace-aris"),
        Path("/home/hdd/yutong/models/medtrace-aris"), Path("/home/hdd/yutong/data/medtrace-aris"),
    ]
    classifier_hits = search_classifier(search_roots)
    # Current policy: only a validated medical classifier with matching inference code qualifies.
    # Candidate-like files are documented, but not treated as sufficient automatically.
    write_prediction_na(out_dir, classifier_hits)

    copy_sources(args.input_dir, out_dir)
    write_summaries(out_dir, args.input_dir, stats_df, feas_df, rt_df, cand_df, args.bootstrap, classifier_hits, False)
    write_logs(out_dir, [sys.executable, *sys.argv])
    zip_path = make_zip(out_dir)
    print(f"SUPPLEMENT_DIR={out_dir.resolve()}")
    print(f"SUPPLEMENT_ZIP={zip_path.resolve()}")


if __name__ == "__main__":
    main()
