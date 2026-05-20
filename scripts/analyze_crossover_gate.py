#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Analyze plain-mask vs redistribution crossover surfaces.")
    parser.add_argument(
        "--candidate-json",
        required=True,
        help="Path to candidate_crossover.json or candidate_crossover.partial.json",
    )
    parser.add_argument(
        "--attack",
        default="jpeg70",
        help="Attack name to analyze, without the _decode_match_rate suffix.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory to write markdown/json/plot artifacts.",
    )
    return parser


def load_points(candidate_json: Path) -> dict:
    with open(candidate_json, "r", encoding="utf-8") as handle:
        return json.load(handle)


def parse_point_key(key: str) -> tuple[float, float]:
    parts = dict(item.split("=") for item in key.split("|"))
    return float(parts["beta"]), float(parts["wm_strength"])


def frontier_points(points: dict[str, dict], attack_field: str) -> list[dict]:
    rows = []
    for key, values in points.items():
        beta, wm_strength = parse_point_key(key)
        rows.append(
            {
                "key": key,
                "beta": beta,
                "wm_strength": wm_strength,
                "clean_decode_match_rate": values["clean_decode_match_rate"],
                "roi_mse_mean": values["roi_mse_mean"],
                "bg_mse_mean": values["bg_mse_mean"],
                "psnr_mean": values["psnr_mean"],
                "ssim_mean": values["ssim_mean"],
                "attack_decode_match_rate": values[attack_field],
            }
        )
    rows.sort(key=lambda row: (row["roi_mse_mean"], -row["attack_decode_match_rate"]))
    return rows


def nondominated(rows: list[dict]) -> list[dict]:
    frontier: list[dict] = []
    best_decode = -1.0
    for row in rows:
        if row["clean_decode_match_rate"] < 1.0:
            continue
        decode = row["attack_decode_match_rate"]
        if decode > best_decode:
            frontier.append(row)
            best_decode = decode
    return frontier


def compare_at_roi_budget(rows: list[dict], roi_budget: float) -> float:
    eligible = [row["attack_decode_match_rate"] for row in rows if row["clean_decode_match_rate"] >= 1.0 and row["roi_mse_mean"] <= roi_budget + 1e-12]
    return max(eligible) if eligible else -1.0


def write_json(obj: dict, path: Path) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(obj, handle, indent=2)


def write_markdown(
    path: Path,
    *,
    source_path: Path,
    attack: str,
    plain_rows: list[dict],
    ours_rows: list[dict],
    plain_frontier: list[dict],
    ours_frontier: list[dict],
    matched_rows: list[dict],
) -> None:
    lines: list[str] = []
    lines.append("# Crossover Frontier Analysis")
    lines.append("")
    lines.append(f"- Source: `{source_path}`")
    lines.append(f"- Attack focus: `{attack}`")
    lines.append(f"- Plain-mask points: `{len(plain_rows)}`")
    lines.append(f"- Ours points: `{len(ours_rows)}`")
    lines.append("")
    lines.append("## Frontier Verdict")
    lines.append("")

    strict_ours = False
    strict_plain = False
    for row in matched_rows:
        if row["ours_clean"] >= 1.0 and row["plain_clean"] >= 1.0:
            if row["ours_attack"] > row["plain_attack"] and row["ours_roi"] <= row["plain_roi"] + 1e-12:
                strict_ours = True
            if row["plain_attack"] > row["ours_attack"] and row["plain_roi"] <= row["ours_roi"] + 1e-12:
                strict_plain = True

    if strict_ours and not strict_plain:
        verdict = "partial evidence that ours improves the feasible frontier"
    elif strict_plain and not strict_ours:
        verdict = "partial evidence that plain mask scaling matches or exceeds ours on the shared frontier"
    else:
        verdict = "no clear Pareto dominance on the shared frontier from the current surface data"
    lines.append(f"- Verdict: {verdict}")
    lines.append("- Interpretation: selected-point differences should not be treated as frontier dominance without a same-budget comparison.")
    lines.append("")

    lines.append("## Clean-Decode Frontier")
    lines.append("")
    lines.append("| Variant | Point | ROI MSE | Attack Decode | Clean Decode | BG MSE |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for variant, frontier in (("plain_mask_scaling", plain_frontier), ("ours", ours_frontier)):
        for row in frontier:
            lines.append(
                f"| {variant} | `{row['key']}` | {row['roi_mse_mean']:.6f} | {row['attack_decode_match_rate']:.4f} | {row['clean_decode_match_rate']:.4f} | {row['bg_mse_mean']:.6f} |"
            )
    lines.append("")

    lines.append("## Same-Point Comparison")
    lines.append("")
    lines.append("| Point | Plain ROI | Plain Attack | Plain Clean | Ours ROI | Ours Attack | Ours Clean | Delta Attack |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in matched_rows:
        lines.append(
            f"| `{row['key']}` | {row['plain_roi']:.6f} | {row['plain_attack']:.4f} | {row['plain_clean']:.4f} | {row['ours_roi']:.6f} | {row['ours_attack']:.4f} | {row['ours_clean']:.4f} | {row['ours_attack'] - row['plain_attack']:+.4f} |"
        )
    lines.append("")

    lines.append("## Envelope Check")
    lines.append("")
    candidate_roi_budgets = sorted(
        {
            round(row["roi_mse_mean"], 6)
            for row in plain_rows + ours_rows
            if row["clean_decode_match_rate"] >= 1.0
        }
    )
    lines.append("| ROI Budget | Best Plain Attack | Best Ours Attack | Difference |")
    lines.append("|---|---:|---:|---:|")
    for budget in candidate_roi_budgets[:12]:
        plain_best = compare_at_roi_budget(plain_rows, budget)
        ours_best = compare_at_roi_budget(ours_rows, budget)
        lines.append(f"| {budget:.6f} | {plain_best:.4f} | {ours_best:.4f} | {ours_best - plain_best:+.4f} |")

    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def plot_frontier(
    *,
    path: Path,
    attack: str,
    plain_rows: list[dict],
    ours_rows: list[dict],
) -> None:
    plt.figure(figsize=(7.5, 5.5))
    for rows, label, color, marker in (
        (plain_rows, "Plain mask scaling", "#1f77b4", "o"),
        (ours_rows, "Ours", "#d62728", "s"),
    ):
        x = [row["roi_mse_mean"] for row in rows if row["clean_decode_match_rate"] >= 1.0]
        y = [row["attack_decode_match_rate"] for row in rows if row["clean_decode_match_rate"] >= 1.0]
        plt.scatter(x, y, label=label, color=color, marker=marker, s=65, alpha=0.85)

    plt.xlabel("Mean ROI MSE")
    plt.ylabel(f"{attack} decode match rate")
    plt.title(f"ROI-distortion vs {attack} decode frontier")
    plt.grid(alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=180)
    plt.close()


def main() -> None:
    args = build_parser().parse_args()
    candidate_json = Path(args.candidate_json)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    obj = load_points(candidate_json)
    attack_field = f"{args.attack}_decode_match_rate"

    plain_points = obj["variants"]["plain_mask_scaling"]["points"]
    ours_points = obj["variants"]["ours"]["points"]
    plain_rows = frontier_points(plain_points, attack_field)
    ours_rows = frontier_points(ours_points, attack_field)
    plain_frontier = nondominated(plain_rows)
    ours_frontier = nondominated(ours_rows)

    matched_rows: list[dict] = []
    for key in sorted(set(plain_points) & set(ours_points)):
        plain = plain_points[key]
        ours = ours_points[key]
        matched_rows.append(
            {
                "key": key,
                "plain_roi": plain["roi_mse_mean"],
                "plain_attack": plain[attack_field],
                "plain_clean": plain["clean_decode_match_rate"],
                "ours_roi": ours["roi_mse_mean"],
                "ours_attack": ours[attack_field],
                "ours_clean": ours["clean_decode_match_rate"],
            }
        )

    summary = {
        "source": str(candidate_json),
        "attack": args.attack,
        "plain_frontier": plain_frontier,
        "ours_frontier": ours_frontier,
        "matched_rows": matched_rows,
    }
    write_json(summary, output_dir / f"frontier_summary_{args.attack}.json")
    write_markdown(
        output_dir / f"frontier_summary_{args.attack}.md",
        source_path=candidate_json,
        attack=args.attack,
        plain_rows=plain_rows,
        ours_rows=ours_rows,
        plain_frontier=plain_frontier,
        ours_frontier=ours_frontier,
        matched_rows=matched_rows,
    )
    plot_frontier(
        path=output_dir / f"frontier_summary_{args.attack}.png",
        attack=args.attack,
        plain_rows=plain_rows,
        ours_rows=ours_rows,
    )


if __name__ == "__main__":
    main()
