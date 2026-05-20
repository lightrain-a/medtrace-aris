#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np
import pandas as pd


METHODS = ["vanilla_trustmark", "naive_mask_adaptation", "full_medtrace", "full_medtrace_jpeg50_gate"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build Kvasir external-modality summary/package for MedTrace.")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--dataset-manifest", required=True)
    parser.add_argument("--package-root", default="results_supplement")
    parser.add_argument("--package-name", default="")
    parser.add_argument("--isic-reference", default="/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/table1_main_baselines.csv")
    parser.add_argument("--status-note", default="")
    parser.add_argument("--kvasir1000-status", default="")
    return parser


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def mean(values: pd.Series) -> float:
    return float(pd.to_numeric(values, errors="coerce").mean())


def summarize_method(df: pd.DataFrame, method: str, dataset: str) -> dict:
    g = df[df["variant"] == method]
    return {
        "dataset": dataset,
        "method": method,
        "num_images": int(g["image_id"].nunique()),
        "clean_edr": mean(g["clean_decode_match"]),
        "jpeg70_edr": mean(g["jpeg70_decode_match"]),
        "jpeg50_edr": mean(g["jpeg50_decode_match"]),
        "psnr": mean(g["psnr"]),
        "ssim": mean(g["ssim"]),
        "roi_mse": mean(g["roi_mse"]),
        "boundary_mse": mean(g["boundary_mse"]),
        "pdr": mean(g["pdr"]),
        "infeasible_rate": mean(g["infeasible"]),
    }


def candidate_table(per_variant: pd.DataFrame, candidate: pd.DataFrame, dataset: str) -> pd.DataFrame:
    full = per_variant[per_variant["variant"] == "full_medtrace"]
    selected = full["selected_candidate_type"].value_counts().to_dict()
    rows = []
    types = sorted(set(candidate["candidate_type"].astype(str)).union(selected))
    total = max(1, len(full))
    for ctype in types:
        c = candidate[candidate["candidate_type"].astype(str) == ctype]
        rows.append(
            {
                "dataset": dataset,
                "variant": "full_medtrace",
                "candidate_type": ctype,
                "generated_count": int(len(c)),
                "clean_pass_count": int(pd.to_numeric(c.get("candidate_pass_clean", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()),
                "jpeg70_pass_count": int(pd.to_numeric(c.get("candidate_pass_jpeg70", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()),
                "gate_pass_count": int(pd.to_numeric(c.get("candidate_pass_gate", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()),
                "selected_count": int(selected.get(ctype, 0)),
                "selected_ratio": float(selected.get(ctype, 0) / total),
                "roi_mse_mean": mean(c["roi_mse"]) if len(c) else np.nan,
                "boundary_mse_mean": mean(c["boundary_mse"]) if len(c) else np.nan,
                "pdr_mean": mean(c["pdr"]) if len(c) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def write_latex(table: pd.DataFrame, summary_md: str, out_path: Path) -> None:
    short = {
        "vanilla_trustmark": "Vanilla",
        "naive_mask_adaptation": "Naive",
        "full_medtrace": "MedTrace",
        "full_medtrace_jpeg50_gate": "MedTrace-J50",
    }
    lines = [
        "% Auto-generated Kvasir external-modality snippet.",
        "\\paragraph{External GI endoscopy validation.}",
        "We additionally evaluate Kvasir-SEG, a gastrointestinal endoscopy polyp segmentation dataset with real protected polyp masks. This experiment tests whether the MedTrace residual-adaptation trend transfers to a second 2D RGB medical modality; it is not a full repeated baseline suite.",
        "",
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{Kvasir-SEG external-modality validation. Lower ROI MSE, boundary MSE, and PDR are better.}",
        "\\label{tab:kvasir_external}",
        "\\begin{tabular}{lcccccc}",
        "\\toprule",
        "Method & Clean & JPEG70 & JPEG50 & ROI MSE & Boundary MSE & PDR \\\\",
        "\\midrule",
    ]
    for _, row in table.iterrows():
        lines.append(
            f"{short.get(row['method'], row['method'])} & {row['clean_edr']:.3f} & {row['jpeg70_edr']:.3f} & "
            f"{row['jpeg50_edr']:.3f} & {row['roi_mse']:.3f} & {row['boundary_mse']:.3f} & {row['pdr']:.3f} \\\\"
        )
    lines.extend(
        [
            "\\bottomrule",
            "\\end{tabular}",
            "\\end{table}",
            "",
            "\\paragraph{Limitations.}",
            "If observed, Kvasir-SEG supports that the protected-region distortion reduction and gate-controlled trade-off trend also appears on GI endoscopy. It does not establish universal cross-modality robustness, clinical safety, diagnosis preservation, or all-attack robustness.",
            "",
        ]
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")


def package_dir(package_dir: Path) -> Path:
    zip_path = package_dir.with_suffix(".zip")
    if zip_path.exists():
        zip_path.unlink()
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as zf:
        for path in sorted(package_dir.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(package_dir.parent))
    return zip_path


def main() -> None:
    args = build_parser().parse_args()
    run_dir = Path(args.run_dir)
    package_name = args.package_name or f"medtrace_kvasir_external_modality_{datetime.now().strftime('%Y%m%d_%H%M')}"
    package = Path(args.package_root) / package_name
    package.mkdir(parents=True, exist_ok=True)
    per = pd.read_csv(run_dir / "per_variant_metrics.csv")
    cand = pd.read_csv(run_dir / "candidate_metrics.csv")
    with (run_dir / "summary.json").open("r", encoding="utf-8") as handle:
        summary = json.load(handle)
    dataset = "kvasir300" if int(summary.get("num_images", 0)) == 300 else f"kvasir{summary.get('num_images', 'unknown')}"
    table = pd.DataFrame([summarize_method(per, method, dataset) for method in METHODS if method in set(per["variant"])])
    ctable = candidate_table(per, cand, dataset)
    table_path = run_dir / "table_kvasir_external_modality.csv"
    ctable_path = run_dir / "table_kvasir_candidate_selection.csv"
    table.to_csv(table_path, index=False)
    ctable.to_csv(ctable_path, index=False)
    vanilla = table[table["method"] == "vanilla_trustmark"].iloc[0]
    med = table[table["method"] == "full_medtrace"].iloc[0]
    j50 = table[table["method"] == "full_medtrace_jpeg50_gate"].iloc[0]
    naive_selected = int(ctable.loc[ctable["candidate_type"] == "naive_mask_adaptation", "selected_count"].sum())
    total_selected = int(ctable["selected_count"].sum())
    non_naive_selected = total_selected - naive_selected - int(ctable.loc[ctable["candidate_type"] == "none", "selected_count"].sum())
    roi_reduced = bool(med["roi_mse"] < vanilla["roi_mse"])
    boundary_reduced = bool(med["boundary_mse"] < vanilla["boundary_mse"])
    summary_text = f"""# Kvasir-SEG External Modality Summary

- Run directory: `{run_dir}`
- Dataset rows processed: `{int(summary.get("num_images", 0))}`
- Methods: Vanilla TrustMark, Naive Mask Adaptation, Full MedTrace, MedTrace-J50.
- DWT baselines: not run by default; this is an external-modality trend validation, not a full repeated baseline suite.
- Kvasir1000 status: `{args.kvasir1000_status or "not_applicable_or_same_run"}`

## Answers

1. MedTrace ROI MSE vs Vanilla: `{med["roi_mse"]:.6g}` vs `{vanilla["roi_mse"]:.6g}`; reduced = `{roi_reduced}`.
2. MedTrace Boundary MSE vs Vanilla: `{med["boundary_mse"]:.6g}` vs `{vanilla["boundary_mse"]:.6g}`; reduced = `{boundary_reduced}`.
3. MedTrace clean/JPEG70 EDR: `{med["clean_edr"]:.4f}/{med["jpeg70_edr"]:.4f}`.
4. MedTrace-J50 JPEG50 EDR: `{j50["jpeg50_edr"]:.4f}` compared with MedTrace `{med["jpeg50_edr"]:.4f}`.
5. Candidate selection collapsed to Naive: `{naive_selected == total_selected}`. Naive selected `{naive_selected}/{total_selected}`; non-naive selected `{non_naive_selected}`.
6. Kvasir vs ISIC500 trend consistency: ROI reduction `{roi_reduced}`, boundary reduction `{boundary_reduced}`, gate recovery clean/JPEG70 `{med["clean_edr"]:.4f}/{med["jpeg70_edr"]:.4f}`. Interpret only from observed values.

## Paper-facing claim

If observed, Kvasir-SEG supports that the protected-region distortion reduction and gate-controlled trade-off trend also appears on GI endoscopy.

## Claims not supported

- Do not claim universal cross-modality robustness.
- Do not claim clinical safety.
- Do not claim diagnosis preservation.
- Do not claim all-attack robustness.
"""
    (run_dir / "Kvasir_EXTERNAL_SUMMARY.md").write_text(summary_text, encoding="utf-8")
    write_latex(table, summary_text, run_dir / "latex_snippets/kvasir_external_modality_snippet.tex")

    shutil.copy2(table_path, package / "table_kvasir_external_modality.csv")
    shutil.copy2(ctable_path, package / "table_kvasir_candidate_selection.csv")
    shutil.copy2(Path(args.dataset_manifest), package / "dataset_manifest.csv")
    shutil.copy2(run_dir / "Kvasir_EXTERNAL_SUMMARY.md", package / "Kvasir_EXTERNAL_SUMMARY.md")
    (package / "latex_snippets").mkdir(exist_ok=True)
    shutil.copy2(run_dir / "latex_snippets/kvasir_external_modality_snippet.tex", package / "latex_snippets/kvasir_external_modality_snippet.tex")
    source = package / "source_copies"
    source.mkdir(exist_ok=True)
    for name in ["summary.json", "per_variant_metrics.csv", "candidate_metrics.csv"]:
        shutil.copy2(run_dir / name, source / name)
    logs = package / "logs"
    logs.mkdir(exist_ok=True)
    command_lines = ["# Kvasir external-modality commands", ""]
    for command_path in sorted(run_dir.glob("shard*/run_command.sh")):
        command_lines.append(f"# {command_path}")
        command_lines.append(command_path.read_text(encoding="utf-8").strip())
        command_lines.append("")
    command_lines.append("# Summary/package command")
    command_lines.append(" ".join([sys.executable, *sys.argv]))
    command_lines.append("")
    (logs / "commands_run.sh").write_text("\n".join(command_lines), encoding="utf-8")
    try:
        env = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True, timeout=30)
    except Exception as exc:
        env = f"pip freeze unavailable: {exc}\n"
    (logs / "environment.txt").write_text(f"python={sys.version}\n\n{env}", encoding="utf-8")
    manifest_text = f"""# MedTrace Kvasir External Modality Manifest

- Created: `{datetime.now().isoformat(timespec='seconds')}`
- Run directory: `{run_dir}`
- Dataset manifest: `{args.dataset_manifest}`
- Source archive: user-provided `data/Kvasir-SEG/kvasir-seg.zip`, prepared into a flat image/mask paired manifest.
- Methods: TrustMark-family methods only by default.
- DWT baselines: skipped.
- Kvasir1000 status: `{args.kvasir1000_status or "not_applicable_or_same_run"}`
- Status note: `{args.status_note}`

## Outputs

- `table_kvasir_external_modality.csv`
- `table_kvasir_candidate_selection.csv`
- `Kvasir_EXTERNAL_SUMMARY.md`
- `dataset_manifest.csv`
- `latex_snippets/kvasir_external_modality_snippet.tex`
- `source_copies/summary.json`
- `source_copies/per_variant_metrics.csv`
- `source_copies/candidate_metrics.csv`

## Supported Claims

Only conditional paper-facing claims based on observed values are supported. If observed, Kvasir-SEG supports that the protected-region distortion reduction and gate-controlled trade-off trend also appears on GI endoscopy.

## Unsupported Claims

- Universal cross-modality robustness.
- Clinical safety.
- Diagnosis preservation.
- All-attack robustness.
"""
    (package / "MANIFEST.md").write_text(manifest_text, encoding="utf-8")
    zip_path = package_dir(package)
    print(f"PACKAGE_DIR={package.resolve()}")
    print(f"PACKAGE_ZIP={zip_path.resolve()}")


if __name__ == "__main__":
    main()
