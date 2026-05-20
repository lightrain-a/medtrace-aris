#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Callable

import numpy as np
from PIL import Image
from skimage import filters

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval_lesion_proxy import fixed_lesion_proxy, jaccard
from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, pil_to_float_rgb, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.method import (
    CandidateResult,
    refresh_candidate_metrics,
    search_control_variants,
    search_lcdp_candidates,
)
from src.lesionshield_trace.trustmark_adapter import TrustMarkConfig, TrustMarkWrapper, import_trustmark_from_repo


Selection = tuple[str, str, str, str]


SELECTIONS: tuple[Selection, ...] = (
    ("vanilla", "vanilla", "none", "identity"),
    ("plain_clean_min_roi", "plain_mask_scaling", "clean", "min_roi"),
    ("plain_clean_jpeg70_min_roi", "plain_mask_scaling", "clean_jpeg70", "min_roi"),
    ("lcdp_clean_min_roi", "lcdp_search", "clean", "min_roi"),
    ("lcdp_clean_max_psnr", "lcdp_search", "clean", "max_psnr"),
    ("lcdp_clean_balanced", "lcdp_search", "clean", "balanced"),
    ("lcdp_clean_vanilla_fallback", "lcdp_search", "clean", "min_roi_vanilla_fallback"),
    ("lcdp_clean_jpeg70_min_roi", "lcdp_search", "clean_jpeg70", "min_roi"),
    ("lcdp_clean_jpeg70_balanced", "lcdp_search", "clean_jpeg70", "balanced"),
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Small deterministic boundary sweep for LCDP parameters. The goal is "
            "to find whether clean-decode-safe LCDP points can beat plain mask scaling "
            "on ROI MSE / PSNR before launching larger runs."
        )
    )
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/lcdp_boundary_sweep_smoke4")
    parser.add_argument(
        "--device",
        default="auto",
        help="TrustMark device. Default `auto` uses CUDA when available; pass `cpu` only for an explicit CPU fallback.",
    )
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--trustmark-model-type", default="Q", choices=("B", "C", "P", "Q"))
    parser.add_argument("--trustmark-ecc-mode", default="BCH_5", choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"))
    parser.add_argument("--limit-images", type=int, default=4)
    parser.add_argument("--audit-limit", type=int, default=4)
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--betas", default="0.25,0.3,0.4,0.5,0.65,0.8,1.0")
    parser.add_argument("--strengths", default="0.8,0.9,1.0,1.1")
    parser.add_argument("--bg-gains", default="1.0,1.1,1.2")
    parser.add_argument("--residual-caps", default="0.75,1.0,1.5,2.0,3.0,4.5")
    parser.add_argument("--texture-gains", default="0.0,1.0")
    parser.add_argument("--safe-bg-thresholds", default="0.0")
    parser.add_argument("--boundary-gains", default="0.0")
    parser.add_argument(
        "--candidate-attacks",
        default="",
        help=(
            "Attacks evaluated for every candidate and usable as selection gates. "
            "Leave empty for fast clean-decode boundary search."
        ),
    )
    parser.add_argument(
        "--report-attacks",
        default="jpeg70,jpeg80,jpeg60,blur1,resize75",
        help="Attacks evaluated only for the small set of selected strategy outputs.",
    )
    parser.add_argument("--proxy-aware", action="store_true")
    parser.add_argument("--threshold-mode", choices=("otsu", "li"), default="otsu")
    parser.add_argument("--min-object-frac", type=float, default=0.002)
    parser.add_argument("--max-object-frac", type=float, default=0.85)
    parser.add_argument("--resume", action="store_true")
    return parser


def parse_float_list(value: str) -> tuple[float, ...]:
    return tuple(float(item) for item in value.split(",") if item.strip())


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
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


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def coerce_rows(rows: list[dict]) -> list[dict]:
    text_cols = {"image_id", "variant", "source_variant", "selection_gate", "objective", "selected_source"}
    out: list[dict] = []
    for row in rows:
        item = dict(row)
        for key, value in list(item.items()):
            if key in text_cols or value == "":
                continue
            try:
                item[key] = float(value)
            except (TypeError, ValueError):
                item[key] = value
        out.append(item)
    return out


def completed_image_ids(rows: list[dict], selections: tuple[Selection, ...]) -> set[str]:
    image_ids = {str(row.get("image_id")) for row in rows if row.get("image_id")}
    completed: set[str] = set()
    required = {name for name, _, _, _ in selections}
    for image_id in image_ids:
        variants = {str(row.get("variant")) for row in rows if row.get("image_id") == image_id}
        if required.issubset(variants):
            completed.add(image_id)
    return completed


def resize_image_and_mask(image: Image.Image, mask: np.ndarray, max_side: int) -> tuple[Image.Image, np.ndarray]:
    if max_side <= 0:
        return image, mask
    width, height = image.size
    longest = max(width, height)
    if longest <= max_side:
        return image, mask
    scale = max_side / float(longest)
    size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    resized = image.resize(size, Image.Resampling.LANCZOS)
    mask_img = Image.fromarray((mask.astype(np.float32) * 255.0).clip(0, 255).astype("uint8"), mode="L")
    resized_mask = mask_img.resize(size, Image.Resampling.NEAREST)
    return resized, (np.asarray(resized_mask, dtype=np.float32) > 127).astype(np.float32)


def proxy_context_for(
    image: Image.Image,
    mask: np.ndarray,
    threshold_fn: Callable,
    min_object_frac: float,
    max_object_frac: float,
) -> dict[str, object]:
    clean_proxy = fixed_lesion_proxy(
        image,
        threshold_fn=threshold_fn,
        min_object_frac=min_object_frac,
        max_object_frac=max_object_frac,
    )
    return {
        "threshold_fn": threshold_fn,
        "min_object_frac": min_object_frac,
        "max_object_frac": max_object_frac,
        "gt_mask": mask.astype(bool),
        "clean_proxy": clean_proxy,
        "clean_gt_jaccard": jaccard(clean_proxy, mask.astype(bool)),
    }


def proxy_drift(candidate: CandidateResult, proxy_context: dict[str, object] | None) -> dict[str, float]:
    if proxy_context is None:
        return {}
    pred = fixed_lesion_proxy(
        candidate.image,
        threshold_fn=proxy_context["threshold_fn"],  # type: ignore[arg-type]
        min_object_frac=float(proxy_context["min_object_frac"]),
        max_object_frac=float(proxy_context["max_object_frac"]),
    )
    gt_mask = proxy_context["gt_mask"]
    clean_proxy = proxy_context["clean_proxy"]
    assert not isinstance(gt_mask, float)
    assert not isinstance(clean_proxy, float)
    gt_j = jaccard(pred, gt_mask)  # type: ignore[arg-type]
    clean_j = jaccard(pred, clean_proxy)  # type: ignore[arg-type]
    clean_gt_j = float(proxy_context["clean_gt_jaccard"])
    return {
        "gt_jaccard": gt_j,
        "clean_proxy_jaccard": clean_j,
        "delta_gt_jaccard": gt_j - clean_gt_j,
        "jaccard_drop": max(0.0, clean_gt_j - gt_j),
    }


def candidate_row(
    candidate: CandidateResult,
    payload: str,
    wrapper: TrustMarkWrapper,
    attacks: dict[str, Callable[[Image.Image], Image.Image]],
    proxy_context: dict[str, object] | None,
    include_proxy: bool,
) -> dict:
    row = {
        "source_variant": candidate.variant,
        "beta": candidate.beta,
        "wm_strength": candidate.wm_strength,
        "bg_gain": candidate.params.get("bg_gain", 0.0),
        "residual_cap": candidate.params.get("residual_cap", 0.0),
        "texture_gain": candidate.params.get("texture_gain", 0.0),
        "safe_bg_threshold": candidate.params.get("safe_bg_threshold", 0.0),
        "boundary_gain": candidate.params.get("boundary_gain", 0.0),
        "clean_decode_present": int(candidate.decode_present),
        "clean_decode_match": int(candidate.decode_secret == payload),
        "roi_mse": candidate.metrics["roi_mse"],
        "bg_mse": candidate.metrics["bg_mse"],
        "roi_energy_fraction": candidate.metrics["roi_energy_fraction"],
        "psnr": candidate.metrics["psnr"],
        "ssim": candidate.metrics["ssim"],
    }
    for attack_name, attack_fn in attacks.items():
        secret, present, _ = wrapper.decode(attack_fn(candidate.image))
        row[f"{attack_name}_decode_present"] = int(present)
        row[f"{attack_name}_decode_match"] = int(secret == payload)
    if include_proxy:
        row.update(proxy_drift(candidate, proxy_context))
    return row


def passes_gate(row: dict, gate: str) -> bool:
    if gate == "none":
        return True
    if gate == "clean":
        return bool(row.get("clean_decode_match", 0))
    if gate == "clean_jpeg70":
        return bool(row.get("clean_decode_match", 0)) and bool(row.get("jpeg70_decode_match", 0))
    raise ValueError(f"Unknown gate: {gate}")


def objective_key(row: dict, objective: str) -> tuple:
    if objective in {"min_roi", "min_roi_vanilla_fallback"}:
        return (float(row["roi_mse"]), float(row["bg_mse"]), -float(row["psnr"]))
    if objective == "max_psnr":
        return (-float(row["psnr"]), float(row["roi_mse"]), float(row["bg_mse"]))
    if objective == "balanced":
        score = float(row["roi_mse"]) + 0.25 * float(row["bg_mse"]) - 0.02 * float(row["psnr"])
        if "jaccard_drop" in row:
            score += 5.0 * float(row["jaccard_drop"])
        return (score, float(row["roi_mse"]), -float(row["psnr"]))
    if objective == "identity":
        return (0.0,)
    raise ValueError(f"Unknown objective: {objective}")


def select_row(
    evaluated: list[tuple[CandidateResult, dict]],
    vanilla: tuple[CandidateResult, dict],
    gate: str,
    objective: str,
) -> tuple[CandidateResult, dict, str]:
    accepted = [(candidate, row) for candidate, row in evaluated if passes_gate(row, gate)]
    if accepted:
        candidate, row = min(accepted, key=lambda item: objective_key(item[1], objective))
        return candidate, row, "candidate"
    if objective == "min_roi_vanilla_fallback":
        return vanilla[0], vanilla[1], "vanilla_fallback"
    candidate, row = min(evaluated, key=lambda item: (not bool(item[1].get("clean_decode_match", 0)), *objective_key(item[1], "min_roi")))
    return candidate, row, "best_available_fallback"


def summarize(rows: list[dict], candidate_rows: list[dict]) -> dict[str, object]:
    variants = sorted({str(row["variant"]) for row in rows})
    attack_cols = sorted(
        col for col in rows[0] if col.endswith("_decode_match") and col != "clean_decode_match"
    )
    summary_variants: dict[str, dict[str, object]] = {}
    metric_cols = [
        "clean_decode_match",
        *attack_cols,
        "roi_mse",
        "bg_mse",
        "roi_energy_fraction",
        "psnr",
        "ssim",
        "gt_jaccard",
        "clean_proxy_jaccard",
        "delta_gt_jaccard",
        "jaccard_drop",
    ]
    for variant in variants:
        variant_rows = [row for row in rows if row["variant"] == variant]
        item: dict[str, object] = {
            "num_images": len(variant_rows),
            "selected_source_counts": {
                source: sum(1 for row in variant_rows if row.get("selected_source") == source)
                for source in sorted({str(row.get("selected_source", "")) for row in variant_rows})
            },
        }
        for col in metric_cols:
            values = [float(row[col]) for row in variant_rows if col in row and str(row[col]) != "nan"]
            if values:
                item[f"{col}_mean"] = mean(values)
        summary_variants[variant] = item
    candidate_summary: dict[str, dict[str, object]] = {}
    if candidate_rows:
        for source_variant in sorted({str(row["source_variant"]) for row in candidate_rows}):
            source_rows = [row for row in candidate_rows if row["source_variant"] == source_variant]
            candidate_summary[source_variant] = {
                "candidate_rows": len(source_rows),
                "clean_pass_rate": mean([float(row["clean_decode_match"]) for row in source_rows]),
                "clean_jpeg70_pass_rate": mean(
                    [
                        float(row["clean_decode_match"]) * float(row.get("jpeg70_decode_match", 0))
                        for row in source_rows
                    ]
                ),
                "roi_mse_mean": mean([float(row["roi_mse"]) for row in source_rows]),
                "psnr_mean": mean([float(row["psnr"]) for row in source_rows]),
            }
    return {
        "num_images": len({row["image_id"] for row in rows}),
        "variants": summary_variants,
        "candidate_summary": candidate_summary,
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "interpretation_flags": {
            "deterministic_small_boundary_sweep": True,
            "not_a_paper_scale_result": True,
            "vanilla_fallback_is_a_safety_policy_not_pure_lcdp": True,
        },
    }


def write_markdown(summary: dict[str, object], out_dir: Path) -> None:
    variants = summary["variants"]
    assert isinstance(variants, dict)
    rows = []
    preferred = [name for name, _, _, _ in SELECTIONS]
    for variant in preferred:
        item = variants.get(variant)
        if not isinstance(item, dict):
            continue
        rows.append(
            "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | `{}` |".format(
                variant,
                float(item.get("clean_decode_match_mean", 0.0)),
                float(item.get("jpeg70_decode_match_mean", 0.0)),
                float(item.get("roi_mse_mean", 0.0)),
                float(item.get("bg_mse_mean", 0.0)),
                float(item.get("psnr_mean", 0.0)),
                float(item.get("jaccard_drop_mean", 0.0)),
                json.dumps(item.get("selected_source_counts", {}), sort_keys=True),
            )
        )
    text = f"""# LCDP Boundary Sweep

**Created**: `{summary["created_at"]}`
**Output directory**: `{out_dir}`

## Scope

This is a deterministic small-sample parameter-boundary sweep. It is designed to test whether a clean-decode-safe LCDP point can beat the plain mask-scaling baseline on ROI MSE and PSNR before launching larger runs.

## Selected-Point Summary

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | PSNR | Jaccard Drop | Source Counts |
|---|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(rows)}

## Reading Rules

- `lcdp_clean_*` variants select per-image LCDP candidates under a clean-decode gate.
- `lcdp_clean_vanilla_fallback` uses LCDP when a clean-pass LCDP candidate exists, otherwise falls back to vanilla TrustMark to force clean decode to 1.0.
- `lcdp_clean_jpeg70_*` variants require both clean and JPEG70 decode when possible.
- This run is not a final paper-scale result; it is a boundary-finding sweep for parameter design.

## Artifacts

- `per_variant_metrics.csv`
- `candidate_metrics.csv`
- `candidate_param_summary.csv`
- `summary.json`
- `audit/<image_id>/*.png`
"""
    with open(out_dir / "LCDP_BOUNDARY_SWEEP.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def write_param_summary(candidate_rows: list[dict], out_path: Path) -> None:
    if not candidate_rows:
        return
    groups: dict[tuple, list[dict]] = {}
    keys = (
        "source_variant",
        "beta",
        "wm_strength",
        "bg_gain",
        "residual_cap",
        "texture_gain",
        "safe_bg_threshold",
        "boundary_gain",
    )
    for row in candidate_rows:
        key = tuple(row.get(col, "") for col in keys)
        groups.setdefault(key, []).append(row)
    rows: list[dict] = []
    for key, group in groups.items():
        item = {col: value for col, value in zip(keys, key)}
        item["candidate_rows"] = len(group)
        item["clean_decode_match_rate"] = mean([float(row["clean_decode_match"]) for row in group])
        item["jpeg70_decode_match_rate"] = mean([float(row.get("jpeg70_decode_match", 0)) for row in group])
        item["roi_mse_mean"] = mean([float(row["roi_mse"]) for row in group])
        item["bg_mse_mean"] = mean([float(row["bg_mse"]) for row in group])
        item["psnr_mean"] = mean([float(row["psnr"]) for row in group])
        rows.append(item)
    rows.sort(key=lambda row: (-float(row["clean_decode_match_rate"]), float(row["roi_mse_mean"]), -float(row["psnr_mean"])))
    write_csv(rows, out_path)


def write_progress(out_dir: Path, processed: int, total: int, current: str, status: str = "running") -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "current_image_id": current,
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    if total:
        payload["fraction_complete"] = processed / total
    with open(out_dir / "progress.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    attacks_all = default_attack_suite()
    candidate_attack_names = parse_name_list(args.candidate_attacks)
    report_attack_names = parse_name_list(args.report_attacks)
    candidate_attacks = {name: attacks_all[name] for name in candidate_attack_names}
    report_attacks = {name: attacks_all[name] for name in report_attack_names}
    active_selections = tuple(
        selection
        for selection in SELECTIONS
        if selection[2] != "clean_jpeg70" or "jpeg70" in candidate_attack_names
    )
    threshold_fn = filters.threshold_otsu if args.threshold_mode == "otsu" else filters.threshold_li

    tm_module = import_trustmark_from_repo(ROOT / args.trustmark_repo)
    wrapper = TrustMarkWrapper(
        tm_module,
        TrustMarkConfig(
            model_type=args.trustmark_model_type,
            ecc_mode=args.trustmark_ecc_mode,
            device=args.device,
            load_remover=False,
        ),
    )
    payload = wrapper.payload_bits(seed=args.payload_seed)

    samples = list(iter_isic_samples(args.data_root, Path(args.split)))
    if args.limit_images > 0:
        samples = samples[: args.limit_images]

    rows: list[dict] = []
    candidate_rows: list[dict] = []
    completed = set()
    if args.resume:
        rows = coerce_rows(read_csv_rows(out_dir / "per_variant_metrics.partial.csv"))
        candidate_rows = coerce_rows(read_csv_rows(out_dir / "candidate_metrics.partial.csv"))
        completed = completed_image_ids(rows, active_selections)

    for index, sample in enumerate(samples):
        if sample.image_id in completed:
            print(f"[{index + 1}/{len(samples)}] {sample.image_id} skipped", flush=True)
            continue
        start = time.perf_counter()
        print(f"[{index + 1}/{len(samples)}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        mask = load_mask_array(sample.mask_path)
        image, mask = resize_image_and_mask(image, mask, args.max_side)
        soft = soft_roi_map(mask)
        proxy_context = (
            proxy_context_for(image, mask, threshold_fn, args.min_object_frac, args.max_object_frac)
            if args.proxy_aware
            else None
        )

        controls = search_control_variants(
            image,
            soft,
            wrapper,
            payload,
            betas=parse_float_list(args.betas),
            redistribution_strengths=parse_float_list(args.strengths),
            uniform_strengths=tuple(strength for strength in parse_float_list(args.strengths) if strength < 1.0) or (0.8,),
            include_candidate_ssim=False,
        )
        lcdp_candidates = search_lcdp_candidates(
            image,
            soft,
            wrapper,
            payload,
            betas=parse_float_list(args.betas),
            strengths=parse_float_list(args.strengths),
            bg_gains=parse_float_list(args.bg_gains),
            residual_caps=parse_float_list(args.residual_caps),
            texture_gains=parse_float_list(args.texture_gains),
            safe_bg_thresholds=parse_float_list(args.safe_bg_thresholds),
            boundary_gains=parse_float_list(args.boundary_gains),
            include_candidate_ssim=False,
        )
        source_candidates = {
            "vanilla": [controls["vanilla"].selected],
            "plain_mask_scaling": controls["plain_mask_scaling"].candidates,
            "ours": controls["ours"].candidates,
            "lcdp_search": lcdp_candidates,
        }

        evaluated_by_source: dict[str, list[tuple[CandidateResult, dict]]] = {}
        for source, candidates in source_candidates.items():
            evaluated = []
            for candidate in candidates:
                refresh_candidate_metrics(candidate, pil_to_float_rgb(image), soft, include_ssim=True)
                row = candidate_row(
                    candidate,
                    payload,
                    wrapper,
                    candidate_attacks,
                    proxy_context,
                    include_proxy=False,
                )
                row["image_id"] = sample.image_id
                evaluated.append((candidate, row))
                if source != "vanilla":
                    candidate_rows.append(dict(row))
            evaluated_by_source[source] = evaluated

        vanilla = evaluated_by_source["vanilla"][0]
        selected_by_variant: dict[str, tuple[CandidateResult, dict, str, str, str]] = {}
        for variant, source, gate, objective in active_selections:
            if source == "vanilla":
                candidate, row = vanilla
                selected_source = "vanilla"
            else:
                candidate, row, selected_source = select_row(
                    evaluated_by_source[source],
                    vanilla,
                    gate=gate,
                    objective=objective,
                )
            selected_by_variant[variant] = (candidate, row, selected_source, gate, objective)

        for variant, (candidate, base_row, selected_source, gate, objective) in selected_by_variant.items():
            refresh_candidate_metrics(candidate, pil_to_float_rgb(image), soft, include_ssim=True)
            row = candidate_row(
                candidate,
                payload,
                wrapper,
                report_attacks,
                proxy_context,
                include_proxy=args.proxy_aware,
            )
            row.update(
                {
                    "image_id": sample.image_id,
                    "variant": variant,
                    "selection_gate": gate,
                    "objective": objective,
                    "selected_source": selected_source,
                    "source_variant": base_row.get("source_variant", candidate.variant),
                    "wall_time_s": time.perf_counter() - start,
                    "candidate_count_lcdp": len(lcdp_candidates),
                    "candidate_count_plain": len(controls["plain_mask_scaling"].candidates),
                }
            )
            rows.append(row)

        if index < args.audit_limit:
            audit_dir = out_dir / "audit" / sample.image_id
            save_image(image, audit_dir / "clean.png")
            for variant, (candidate, _, _, _, _) in selected_by_variant.items():
                save_image(candidate.image, audit_dir / f"{variant}.png")

        write_csv(rows, out_dir / "per_variant_metrics.partial.csv")
        write_csv(candidate_rows, out_dir / "candidate_metrics.partial.csv")
        write_param_summary(candidate_rows, out_dir / "candidate_param_summary.partial.csv")
        write_progress(out_dir, len({row["image_id"] for row in rows}), len(samples), sample.image_id)

    write_csv(rows, out_dir / "per_variant_metrics.csv")
    write_csv(candidate_rows, out_dir / "candidate_metrics.csv")
    write_param_summary(candidate_rows, out_dir / "candidate_param_summary.csv")
    summary = summarize(rows, candidate_rows)
    summary.update(
        {
            "split": str(args.split),
            "limit_images": args.limit_images,
            "max_side": args.max_side,
            "betas": list(parse_float_list(args.betas)),
            "strengths": list(parse_float_list(args.strengths)),
            "bg_gains": list(parse_float_list(args.bg_gains)),
            "residual_caps": list(parse_float_list(args.residual_caps)),
            "texture_gains": list(parse_float_list(args.texture_gains)),
            "candidate_attacks": list(candidate_attack_names),
            "report_attacks": list(report_attack_names),
            "requested_device": args.device,
            "resolved_device": wrapper.config.device,
            "trustmark_model_type": wrapper.config.model_type,
            "trustmark_ecc_mode": wrapper.config.ecc_mode,
            "payload_prefix": payload[:32],
        }
    )
    with open(out_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    write_markdown(summary, out_dir)
    write_progress(out_dir, int(summary["num_images"]), len(samples), "complete", status="complete")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
