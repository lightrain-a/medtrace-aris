#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import resource
import statistics
import sys
import time

from PIL import Image
from skimage import filters

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, pil_to_float_rgb, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.metrics import masked_mse
from src.lesionshield_trace.method import (
    CandidateResult,
    refresh_candidate_metrics,
    search_control_variants,
    search_lcdp_candidates,
)
from src.lesionshield_trace.trustmark_adapter import TrustMarkConfig, TrustMarkWrapper, import_trustmark_from_repo
from scripts.eval_lesion_proxy import fixed_lesion_proxy, jaccard


VARIANT_ORDER = ("vanilla", "plain_mask_scaling", "ours", "lcdp_search")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bounded LCDP-search prototype for lesion-aware TrustMark projection.")
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke2.txt")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2")
    parser.add_argument(
        "--trustmark-model-type",
        default="Q",
        choices=("B", "C", "P", "Q"),
        help="TrustMark model variant. Default Q matches the upstream recommended all-round baseline.",
    )
    parser.add_argument(
        "--trustmark-ecc-mode",
        default="BCH_5",
        choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"),
        help="TrustMark ECC schema. Default BCH_5 matches upstream examples and docs.",
    )
    parser.add_argument(
        "--device",
        default="auto",
        help="TrustMark device. Default `auto` uses CUDA when available; pass `cpu` only for an explicit CPU fallback.",
    )
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--audit-limit", type=int, default=2)
    parser.add_argument(
        "--max-side",
        type=int,
        default=0,
        help="If positive, resize image and mask so the longer side is at most this many pixels before evaluation.",
    )
    parser.add_argument(
        "--roi-dilation-iters",
        type=int,
        default=8,
        help="Pixel iterations used to dilate the lesion mask into a protected boundary ring before watermark control.",
    )
    parser.add_argument(
        "--roi-blur-sigma",
        type=float,
        default=3.0,
        help="Gaussian blur sigma for the dilated soft ROI map. Larger values make the protection boundary smoother.",
    )
    parser.add_argument("--betas", default="0.3,0.5,0.7")
    parser.add_argument("--strengths", default="0.8,1.0")
    parser.add_argument("--bg-gains", default="1.0,1.1")
    parser.add_argument("--residual-caps", default="0.75,1.5,3.0")
    parser.add_argument("--texture-gains", default="0.0,1.0")
    parser.add_argument(
        "--safe-bg-thresholds",
        default="0.0",
        help=(
            "Comma-separated soft-ROI thresholds below which background compensation is allowed. "
            "Values >0 create a protected lesion-boundary guard ring; 0 keeps the legacy projection."
        ),
    )
    parser.add_argument(
        "--boundary-gains",
        default="0.0",
        help="Comma-separated residual gains inside the protected boundary ring for safe-bg-threshold candidates.",
    )
    parser.add_argument("--hard-attacks", default="jpeg70")
    parser.add_argument(
        "--report-attacks",
        default="",
        help="Extra attacks to decode and report without using them as candidate-selection hard gates.",
    )
    parser.add_argument(
        "--proxy-aware",
        action="store_true",
        help="Select LCDP candidates with deterministic lesion-proxy drift gates in addition to decode gates.",
    )
    parser.add_argument(
        "--proxy-max-jaccard-drops",
        default="0.001,0.002,0.005,0.01",
        help="Comma-separated maximum allowed clean-proxy GT Jaccard drop thresholds for proxy-aware selection.",
    )
    parser.add_argument("--threshold-mode", choices=("otsu", "li"), default="otsu")
    parser.add_argument("--min-object-frac", type=float, default=0.002)
    parser.add_argument("--max-object-frac", type=float, default=0.85)
    parser.add_argument(
        "--reference-variant",
        default="plain_mask_scaling",
        choices=("plain_mask_scaling", "ours", "vanilla"),
        help="Clean-decode hard gate baseline for LCDP candidate acceptance.",
    )
    parser.add_argument(
        "--lcdp-fallback-variant",
        default="none",
        choices=("none", "plain_mask_scaling"),
        help=(
            "Optional decode-first LCDP selector fallback. When set to plain_mask_scaling, "
            "the evaluator also reports per-threshold LCDP variants that use the selected "
            "plain-mask candidate only when the selected LCDP candidate fails the clean or "
            "hard-attack exact decode gate."
        ),
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from partial CSVs in the output directory.",
    )
    return parser


def parse_float_list(value: str) -> tuple[float, ...]:
    return tuple(float(item) for item in value.split(",") if item.strip())


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def bit_accuracy(decoded: str, payload: str, present: bool) -> float:
    _ = present
    expected = str(payload)
    got = str(decoded or "")
    if not got:
        return 0.0
    if len(got) < len(expected):
        got = got + ("?" * (len(expected) - len(got)))
    got = got[: len(expected)]
    if not expected:
        return 0.0
    return sum(1 for a, b in zip(got, expected) if a == b) / len(expected)


def bit_errors(decoded: str, payload: str, present: bool) -> int:
    _ = present
    expected = str(payload)
    got = str(decoded or "")
    if not got:
        return len(expected)
    if len(got) < len(expected):
        got = got + ("?" * (len(expected) - len(got)))
    got = got[: len(expected)]
    return sum(1 for a, b in zip(got, expected) if a != b)


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row.keys():
            if key not in seen:
                fieldnames.append(key)
                seen.add(key)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def coerce_loaded_rows(rows: list[dict]) -> list[dict]:
    coerced: list[dict] = []
    for row in rows:
        converted = dict(row)
        for key, value in list(converted.items()):
            if key in {"image_id", "variant"} or value == "":
                continue
            try:
                converted[key] = float(value)
            except (TypeError, ValueError):
                converted[key] = value
        coerced.append(converted)
    return coerced


def completed_image_ids(rows: list[dict]) -> set[str]:
    completed: set[str] = set()
    for image_id in {str(row.get("image_id")) for row in rows if row.get("image_id")}:
        variants = {row.get("variant") for row in rows if row.get("image_id") == image_id}
        variant_order = set(VARIANT_ORDER)
        if any(str(variant).startswith("lcdp_proxy_drop_") for variant in variants):
            variant_order.remove("lcdp_search")
        if variant_order.issubset(variants):
            completed.add(image_id)
    return completed


def write_progress(
    out_dir: Path,
    processed: int,
    total: int | None,
    current_image_id: str,
    status: str = "running",
) -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "current_image_id": current_image_id,
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    if total:
        payload["fraction_complete"] = processed / total
    with open(out_dir / "progress.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def peak_cpu_rss_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return usage / (1024.0 * 1024.0)
    return usage / 1024.0


def cuda_memory_mb() -> dict[str, float]:
    try:
        import torch
    except Exception:
        return {"gpu_peak_allocated_mb": 0.0, "gpu_peak_reserved_mb": 0.0}
    if not torch.cuda.is_available():
        return {"gpu_peak_allocated_mb": 0.0, "gpu_peak_reserved_mb": 0.0}
    return {
        "gpu_peak_allocated_mb": float(torch.cuda.max_memory_allocated() / (1024.0**2)),
        "gpu_peak_reserved_mb": float(torch.cuda.max_memory_reserved() / (1024.0**2)),
    }


def reset_cuda_peak_memory() -> None:
    try:
        import torch
    except Exception:
        return
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()


def proxy_drift_row(candidate: CandidateResult, proxy_context: dict[str, object] | None) -> dict[str, float]:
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


def skipped_proxy_drift_row() -> dict[str, float]:
    return {
        "gt_jaccard": float("nan"),
        "clean_proxy_jaccard": float("nan"),
        "delta_gt_jaccard": float("nan"),
        "jaccard_drop": float("nan"),
    }


def selected_region_metrics(
    clean_rgb,
    candidate: CandidateResult,
    raw_mask,
    protected_soft_roi,
) -> dict[str, float]:
    watermarked_rgb = pil_to_float_rgb(candidate.image)
    lesion_roi = (raw_mask > 0.5).astype("float32")
    protected_roi = (protected_soft_roi > 0.5).astype("float32")
    boundary_ring = ((protected_roi > 0.5) & ~(lesion_roi > 0.5)).astype("float32")
    return {
        "lesion_roi_mse": masked_mse(clean_rgb, watermarked_rgb, lesion_roi),
        "protected_roi_mse": masked_mse(clean_rgb, watermarked_rgb, protected_roi),
        "boundary_ring_mse": masked_mse(clean_rgb, watermarked_rgb, boundary_ring),
    }


def row_hard_decode_pass(row: dict, hard_attack_names: tuple[str, ...]) -> bool:
    return bool(row["clean_decode_match"]) and all(
        bool(row.get(f"{attack_name}_decode_match", 0)) for attack_name in hard_attack_names
    )


def resize_image_and_mask(image: Image.Image, mask, max_side: int):
    if max_side <= 0:
        return image, mask
    import numpy as np

    width, height = image.size
    longest = max(width, height)
    if longest <= max_side:
        return image, mask
    scale = max_side / float(longest)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    resized_image = image.resize(new_size, Image.Resampling.LANCZOS)
    mask_img = Image.fromarray((np.asarray(mask, dtype=np.float32) * 255.0).clip(0, 255).astype("uint8"), mode="L")
    resized_mask = mask_img.resize(new_size, Image.Resampling.NEAREST)
    return resized_image, (np.asarray(resized_mask, dtype=np.float32) > 127).astype(np.float32)


def candidate_decode_row(
    candidate: CandidateResult,
    payload: str,
    attacks: dict,
    proxy_context: dict[str, object] | None = None,
    hard_attack_names: tuple[str, ...] | None = None,
    skip_proxy_on_hard_fail: bool = False,
) -> dict:
    row = {
        "variant": candidate.variant,
        "beta": candidate.beta,
        "wm_strength": candidate.wm_strength,
        "clean_decode_present": int(candidate.decode_present),
        "clean_decode_match": int(candidate.decode_secret == payload),
        "clean_bit_accuracy": bit_accuracy(candidate.decode_secret, payload, candidate.decode_present),
        "clean_bit_errors": bit_errors(candidate.decode_secret, payload, candidate.decode_present),
        "psnr": candidate.metrics["psnr"],
        "ssim": candidate.metrics["ssim"],
        "roi_mse": candidate.metrics["roi_mse"],
        "bg_mse": candidate.metrics["bg_mse"],
        "roi_energy_fraction": candidate.metrics["roi_energy_fraction"],
        "bg_gain": candidate.params.get("bg_gain", 0.0),
        "residual_cap": candidate.params.get("residual_cap", 0.0),
        "texture_gain": candidate.params.get("texture_gain", 0.0),
        "safe_bg_threshold": candidate.params.get("safe_bg_threshold", 0.0),
        "boundary_gain": candidate.params.get("boundary_gain", 0.0),
        "decode_fallback_used": int(float(candidate.params.get("decode_fallback_used", 0.0))),
        "decode_fallback_source": candidate.params.get("decode_fallback_source", ""),
    }
    for attack_name, attack_fn in attacks.items():
        secret, present, _ = candidate_decode_cache(candidate, attack_name, attack_fn, payload)
        row[f"{attack_name}_decode_present"] = int(present)
        row[f"{attack_name}_decode_match"] = int(secret == payload)
        row[f"{attack_name}_bit_accuracy"] = bit_accuracy(secret, payload, present)
        row[f"{attack_name}_bit_errors"] = bit_errors(secret, payload, present)
    if proxy_context is not None and skip_proxy_on_hard_fail and hard_attack_names is not None:
        if row_hard_decode_pass(row, hard_attack_names):
            row.update(proxy_drift_row(candidate, proxy_context))
        else:
            row.update(skipped_proxy_drift_row())
    else:
        row.update(proxy_drift_row(candidate, proxy_context))
    return row


def candidate_decode_cache(candidate: CandidateResult, attack_name: str, attack_fn, payload: str) -> tuple[str, bool, int]:
    # Kept as a small function so the row-building logic remains explicit.
    _ = attack_name
    _ = payload
    return candidate.tm_wrapper.decode(attack_fn(candidate.image))  # type: ignore[attr-defined]


def attach_decoder(candidate: CandidateResult, wrapper: TrustMarkWrapper) -> CandidateResult:
    # CandidateResult stays lightweight for existing callers; this script attaches
    # the wrapper only for attack-row generation.
    setattr(candidate, "tm_wrapper", wrapper)
    return candidate


def select_lcdp_candidate(
    candidates: list[CandidateResult],
    payload: str,
    wrapper: TrustMarkWrapper,
    attacks: dict,
    hard_attack_names: tuple[str, ...],
) -> tuple[CandidateResult, list[dict]]:
    return select_decode_gated_candidate(candidates, payload, wrapper, attacks, hard_attack_names=hard_attack_names)


def select_decode_gated_candidate(
    candidates: list[CandidateResult],
    payload: str,
    wrapper: TrustMarkWrapper,
    attacks: dict,
    hard_attack_names: tuple[str, ...],
    proxy_context: dict[str, object] | None = None,
    max_jaccard_drop: float | None = None,
    row_label: str = "",
) -> tuple[CandidateResult, list[dict]]:
    return select_evaluated_candidates(
        evaluate_candidates(
            candidates,
            payload,
            wrapper,
            attacks,
            proxy_context=proxy_context,
            hard_attack_names=hard_attack_names,
            skip_proxy_on_hard_fail=proxy_context is not None,
        ),
        hard_attack_names=hard_attack_names,
        max_jaccard_drop=max_jaccard_drop,
        row_label=row_label,
    )


def evaluate_candidates(
    candidates: list[CandidateResult],
    payload: str,
    wrapper: TrustMarkWrapper,
    attacks: dict,
    proxy_context: dict[str, object] | None = None,
    hard_attack_names: tuple[str, ...] | None = None,
    skip_proxy_on_hard_fail: bool = False,
) -> list[tuple[CandidateResult, dict]]:
    evaluated: list[tuple[CandidateResult, dict]] = []
    for candidate in candidates:
        attach_decoder(candidate, wrapper)
        evaluated.append(
            (
                candidate,
                candidate_decode_row(
                    candidate,
                    payload,
                    attacks,
                    proxy_context=proxy_context,
                    hard_attack_names=hard_attack_names,
                    skip_proxy_on_hard_fail=skip_proxy_on_hard_fail,
                ),
            )
        )
    return evaluated


def clone_selected(candidate: CandidateResult, variant: str, extra_params: dict | None = None) -> CandidateResult:
    params = dict(candidate.params)
    if extra_params:
        params.update(extra_params)
    return CandidateResult(
        variant=variant,
        beta=candidate.beta,
        wm_strength=candidate.wm_strength,
        decode_present=candidate.decode_present,
        decode_secret=candidate.decode_secret,
        image=candidate.image,
        metrics=dict(candidate.metrics),
        params=params,
    )


def select_evaluated_candidates(
    evaluated: list[tuple[CandidateResult, dict]],
    hard_attack_names: tuple[str, ...],
    max_jaccard_drop: float | None = None,
    row_label: str = "",
) -> tuple[CandidateResult, list[dict]]:
    rows: list[dict] = []
    accepted: list[tuple[CandidateResult, dict]] = []
    for candidate, base_row in evaluated:
        row = dict(base_row)
        decode_pass = bool(row["clean_decode_match"]) and all(
            bool(row.get(f"{attack_name}_decode_match", 0)) for attack_name in hard_attack_names
        )
        proxy_pass = True
        if max_jaccard_drop is not None:
            proxy_pass = float(row.get("jaccard_drop", float("inf"))) <= max_jaccard_drop
            row["proxy_max_jaccard_drop"] = max_jaccard_drop
            row["proxy_hard_pass"] = int(proxy_pass)
        if row_label:
            row["selection_label"] = row_label
        hard_pass = decode_pass and proxy_pass
        row["hard_decode_pass"] = int(hard_pass)
        rows.append(row)
        if hard_pass:
            accepted.append((candidate, row))
    if accepted:
        selected, _ = min(accepted, key=lambda item: (item[1]["roi_mse"], item[1]["bg_mse"], -item[1]["psnr"]))
        return selected, rows
    candidates = [candidate for candidate, _ in evaluated]
    fallback = min(candidates, key=lambda c: (not c.decode_present, c.metrics["roi_mse"], -c.metrics["psnr"]))
    return fallback, rows


def selected_decode_passes(row: dict, hard_attack_names: tuple[str, ...]) -> bool:
    return bool(row["clean_decode_match"]) and all(
        bool(row.get(f"{attack_name}_decode_match", 0)) for attack_name in hard_attack_names
    )


def summarize(rows: list[dict], candidate_rows: list[dict]) -> dict[str, object]:
    variants: dict[str, object] = {}
    attack_names = sorted(
        key[: -len("_decode_match")]
        for key in rows[0].keys()
        if key.endswith("_decode_match") and key != "clean_decode_match"
    )
    ordered_variants = list(VARIANT_ORDER)
    ordered_variants.extend(sorted({row["variant"] for row in rows if str(row["variant"]).startswith("lcdp_proxy_drop_")}))
    for variant in ordered_variants:
        variant_rows = [row for row in rows if row["variant"] == variant]
        if not variant_rows:
            continue
        item = {
            "num_images": float(len(variant_rows)),
            "clean_decode_present_rate": mean([row["clean_decode_present"] for row in variant_rows]),
            "clean_decode_match_rate": mean([row["clean_decode_match"] for row in variant_rows]),
            "clean_bit_accuracy_mean": mean([row["clean_bit_accuracy"] for row in variant_rows]),
            "clean_bit_errors_mean": mean([row["clean_bit_errors"] for row in variant_rows]),
            "roi_mse_mean": mean([row["roi_mse"] for row in variant_rows]),
            "bg_mse_mean": mean([row["bg_mse"] for row in variant_rows]),
            "roi_energy_fraction_mean": mean([row["roi_energy_fraction"] for row in variant_rows]),
            "psnr_mean": mean([row["psnr"] for row in variant_rows]),
            "ssim_mean": mean([row["ssim"] for row in variant_rows]),
        }
        for region_key in ("lesion_roi_mse", "protected_roi_mse", "boundary_ring_mse"):
            region_values = [
                float(row[region_key])
                for row in variant_rows
                if str(row.get(region_key, "")).strip()
            ]
            if region_values:
                item[f"{region_key}_mean"] = mean(region_values)
        if "delta_gt_jaccard" in variant_rows[0]:
            item["delta_gt_jaccard_mean"] = mean([row["delta_gt_jaccard"] for row in variant_rows])
            item["jaccard_drop_mean"] = mean([row["jaccard_drop"] for row in variant_rows])
            item["clean_proxy_jaccard_mean"] = mean([row["clean_proxy_jaccard"] for row in variant_rows])
        if "decode_fallback_used" in variant_rows[0]:
            item["decode_fallback_used_rate"] = mean([row["decode_fallback_used"] for row in variant_rows])
        for telemetry_key in (
            "wall_time_s",
            "candidate_count",
            "candidate_eval_count",
            "candidate_hard_pass_count",
            "cpu_peak_rss_mb",
            "gpu_peak_allocated_mb",
            "gpu_peak_reserved_mb",
        ):
            if telemetry_key in variant_rows[0]:
                item[f"{telemetry_key}_mean"] = mean([row[telemetry_key] for row in variant_rows])
        for attack in attack_names:
            item[f"{attack}_decode_match_rate"] = mean([row[f"{attack}_decode_match"] for row in variant_rows])
            present_key = f"{attack}_decode_present"
            bit_acc_key = f"{attack}_bit_accuracy"
            bit_err_key = f"{attack}_bit_errors"
            if present_key in variant_rows[0]:
                item[f"{attack}_decode_present_rate"] = mean([row[present_key] for row in variant_rows])
            if bit_acc_key in variant_rows[0]:
                item[f"{attack}_bit_accuracy_mean"] = mean([row[bit_acc_key] for row in variant_rows])
            if bit_err_key in variant_rows[0]:
                item[f"{attack}_bit_errors_mean"] = mean([row[bit_err_key] for row in variant_rows])
        variants[variant] = item

    lcdp_candidates = [row for row in candidate_rows if row["variant"] == "lcdp_search"]
    accepted = [row for row in lcdp_candidates if row["hard_decode_pass"]]
    candidate_pass_summary: dict[str, object] = {}
    for variant in sorted({row["variant"] for row in candidate_rows}):
        variant_candidate_rows = [row for row in candidate_rows if row["variant"] == variant]
        variant_accepted = [row for row in variant_candidate_rows if row["hard_decode_pass"]]
        candidate_pass_summary[variant] = {
            "candidate_rows": len(variant_candidate_rows),
            "hard_decode_pass_rows": len(variant_accepted),
            "hard_decode_pass_rate": len(variant_accepted) / max(1, len(variant_candidate_rows)),
        }
    proxy_threshold_summary: dict[str, object] = {}
    threshold_values = sorted(
        {
            float(row["proxy_max_jaccard_drop"])
            for row in candidate_rows
            if str(row.get("proxy_max_jaccard_drop", "")).strip()
        }
    )
    for threshold in threshold_values:
        threshold_rows = [
            row
            for row in candidate_rows
            if str(row.get("proxy_max_jaccard_drop", "")).strip()
            and float(row["proxy_max_jaccard_drop"]) == threshold
        ]
        threshold_accepted = [row for row in threshold_rows if row["hard_decode_pass"]]
        proxy_threshold_summary[str(threshold)] = {
            "candidate_rows": len(threshold_rows),
            "hard_decode_pass_rows": len(threshold_accepted),
            "hard_decode_pass_rate": len(threshold_accepted) / max(1, len(threshold_rows)),
        }
    return {
        "num_images": len({row["image_id"] for row in rows}),
        "variants": variants,
        "lcdp_candidate_rows": len(lcdp_candidates),
        "lcdp_hard_decode_pass_rows": len(accepted),
        "lcdp_hard_decode_pass_rate": len(accepted) / max(1, len(lcdp_candidates)),
        "candidate_pass_summary": candidate_pass_summary,
        "proxy_threshold_summary": proxy_threshold_summary,
        "interpretation_flags": {
            "bounded_smoke_prototype": True,
            "black_box_decode_constrained_search": True,
            "controls_selected_with_same_decode_gate": True,
            "not_a_paper_scale_result": True,
        },
    }


def write_markdown(summary: dict[str, object], out_dir: Path, split_path: Path) -> None:
    variants = summary["variants"]
    assert isinstance(variants, dict)
    lines = []
    run_date = datetime.now(timezone.utc).astimezone().date().isoformat()
    ordered_variants = list(VARIANT_ORDER)
    ordered_variants.extend(sorted(name for name in variants if str(name).startswith("lcdp_proxy_drop_")))
    for variant in ordered_variants:
        item = variants.get(variant)
        if not isinstance(item, dict):
            continue
        lines.append(
        "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                variant,
                item["clean_decode_match_rate"],
                item.get("clean_bit_accuracy_mean", 0.0),
                item.get("jpeg70_decode_match_rate", 0.0),
                item.get("jpeg70_bit_accuracy_mean", 0.0),
                item.get("lesion_roi_mse_mean", item["roi_mse_mean"]),
                item.get("boundary_ring_mse_mean", 0.0),
                item.get("protected_roi_mse_mean", item["roi_mse_mean"]),
                item["roi_mse_mean"],
                item["bg_mse_mean"],
            )
        )
    proxy_lines = []
    fallback_lines = []
    for variant in ordered_variants:
        item = variants.get(variant)
        if not isinstance(item, dict) or "delta_gt_jaccard_mean" not in item:
            continue
        proxy_lines.append(
            "| `{}` | {:+.4f} | {:.4f} | {:.4f} |".format(
                variant,
                item["delta_gt_jaccard_mean"],
                item["jaccard_drop_mean"],
                item["clean_proxy_jaccard_mean"],
            )
        )
        if "decode_fallback_used_rate" in item and float(item["decode_fallback_used_rate"]) > 0:
            fallback_lines.append(
                "| `{}` | {:.4f} |".format(
                    variant,
                    item["decode_fallback_used_rate"],
                )
            )
    text = f"""# LCDP Search Smoke Result

**Date**: {run_date}
**Output directory**: `{out_dir}`
**Split**: `{split_path}`
**Evaluation max side**: `{summary.get("max_side", 0)}` pixels (`0` means original resolution)
**ROI protection map**: dilation `{summary.get("roi_dilation_iters", 8)}` iterations, blur sigma `{summary.get("roi_blur_sigma", 3.0)}`
**Guard-ring search**: safe background thresholds `{summary.get("safe_bg_thresholds", [0.0])}`, boundary gains `{summary.get("boundary_gains", [0.0])}`

## Scope

This is a bounded `LCDP-search` prototype. It treats clean and selected attacked decode as hard gates, then chooses the accepted candidate with the lowest protected-ROI MSE. The implementation is a black-box controller around frozen `TrustMark`; it does not retrain or modify the encoder/decoder. If `max_side` is positive, the run is a resized CPU-safe smoke gate.

## Summary

| Variant | Clean Exact | Clean Bit Acc. | JPEG-70 Exact | JPEG-70 Bit Acc. | Lesion ROI MSE | Boundary Ring MSE | Protected ROI MSE | Legacy ROI MSE | BG MSE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(lines)}

LCDP candidate rows: `{summary["lcdp_candidate_rows"]}`
LCDP hard-decode accepted rows: `{summary["lcdp_hard_decode_pass_rows"]}`
LCDP hard-decode pass rate: `{summary["lcdp_hard_decode_pass_rate"]:.4f}`
Proxy threshold summary: `{json.dumps(summary.get("proxy_threshold_summary", {}), sort_keys=True)}`

## Proxy-Aware Metrics

| Variant | Delta GT Jaccard | Jaccard Drop | Jaccard vs Clean Proxy |
|---|---:|---:|---:|
{chr(10).join(proxy_lines) if proxy_lines else '| n/a | n/a | n/a | n/a |'}

## Decode-First Fallback Metrics

| Variant | Plain fallback rate |
|---|---:|
{chr(10).join(fallback_lines) if fallback_lines else '| n/a | 0.0000 |'}

## Interpretation

Use this only as a bounded smoke result. `plain_mask_scaling`, `ours`, and `LCDP-search` are selected with the same clean/attack decode gate. If this run is already on `smoke32`, the next claim gate is not another redistribution-only sweep; it is a proxy-aware LCDP check and an ablation that separates binary mask scaling from lesion/JND budget terms.

## Artifacts

- `per_variant_metrics.csv`
- `candidate_metrics.csv`
- `summary.json`
- `audit/`
"""
    with open(out_dir / "LCDP_SEARCH_SMOKE.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    split_path = Path(args.split)
    attacks_all = default_attack_suite()
    hard_attack_names = parse_name_list(args.hard_attacks)
    report_attack_names = parse_name_list(args.report_attacks)
    all_attack_names = tuple(dict.fromkeys((*hard_attack_names, *report_attack_names)))
    report_attacks = {name: attacks_all[name] for name in all_attack_names}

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
    proxy_thresholds = parse_float_list(args.proxy_max_jaccard_drops)
    threshold_fn = filters.threshold_otsu if args.threshold_mode == "otsu" else filters.threshold_li

    rows: list[dict] = []
    candidate_rows: list[dict] = []
    samples = list(iter_isic_samples(args.data_root, split_path))
    completed_ids: set[str] = set()
    if args.resume:
        rows = coerce_loaded_rows(read_csv_rows(out_dir / "per_variant_metrics.partial.csv"))
        candidate_rows = coerce_loaded_rows(read_csv_rows(out_dir / "candidate_metrics.partial.csv"))
        completed_ids = completed_image_ids(rows)
        if completed_ids:
            print(f"Resuming with {len(completed_ids)} completed images already present.", flush=True)

    for index, sample in enumerate(samples):
        if sample.image_id in completed_ids:
            print(f"[{index + 1}] {sample.image_id} skipped", flush=True)
            continue
        print(f"[{index + 1}] {sample.image_id}", flush=True)
        image_start = time.perf_counter()
        reset_cuda_peak_memory()
        image = load_rgb_image(sample.image_path)
        mask = load_mask_array(sample.mask_path)
        image, mask = resize_image_and_mask(image, mask, args.max_side)
        soft = soft_roi_map(mask, dilation_iters=args.roi_dilation_iters, blur_sigma=args.roi_blur_sigma)
        proxy_context: dict[str, object] | None = None
        if args.proxy_aware:
            clean_proxy = fixed_lesion_proxy(
                image,
                threshold_fn=threshold_fn,
                min_object_frac=args.min_object_frac,
                max_object_frac=args.max_object_frac,
            )
            proxy_context = {
                "threshold_fn": threshold_fn,
                "min_object_frac": args.min_object_frac,
                "max_object_frac": args.max_object_frac,
                "gt_mask": mask.astype(bool),
                "clean_proxy": clean_proxy,
                "clean_gt_jaccard": jaccard(clean_proxy, mask.astype(bool)),
            }

        controls = search_control_variants(
            image,
            soft,
            wrapper,
            payload,
            betas=parse_float_list(args.betas),
            redistribution_strengths=parse_float_list(args.strengths),
            uniform_strengths=(0.8,),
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
        selected_plain, plain_rows = select_decode_gated_candidate(
            controls["plain_mask_scaling"].candidates,
            payload,
            wrapper,
            report_attacks,
            hard_attack_names=hard_attack_names,
            proxy_context=proxy_context,
        )
        selected_ours, ours_rows = select_decode_gated_candidate(
            controls["ours"].candidates,
            payload,
            wrapper,
            report_attacks,
            hard_attack_names=hard_attack_names,
            proxy_context=proxy_context,
        )
        if args.proxy_aware:
            evaluated_lcdp_candidates = evaluate_candidates(
                lcdp_candidates,
                payload,
                wrapper,
                report_attacks,
                proxy_context=proxy_context,
                hard_attack_names=hard_attack_names,
                skip_proxy_on_hard_fail=True,
            )
            selected_lcdp, lcdp_rows = select_evaluated_candidates(
                evaluated_lcdp_candidates,
                hard_attack_names=hard_attack_names,
            )
            proxy_lcdp_items: list[tuple[str, CandidateResult]] = []
            proxy_lcdp_rows: list[dict] = []
            for threshold in proxy_thresholds:
                label = f"proxy_drop_{threshold:g}"
                selected_proxy_lcdp, threshold_rows = select_evaluated_candidates(
                    evaluated_lcdp_candidates,
                    hard_attack_names=hard_attack_names,
                    max_jaccard_drop=threshold,
                    row_label=label,
                )
                proxy_variant = f"lcdp_{label}"
                proxy_lcdp_items.append((proxy_variant, clone_selected(selected_proxy_lcdp, proxy_variant)))
                if args.lcdp_fallback_variant == "plain_mask_scaling":
                    selected_proxy_row = candidate_decode_row(
                        selected_proxy_lcdp,
                        payload,
                        report_attacks,
                        proxy_context=proxy_context,
                    )
                    selected_proxy_passes = selected_decode_passes(selected_proxy_row, hard_attack_names)
                    fallback_variant = f"{proxy_variant}_plain_fallback"
                    if selected_proxy_passes:
                        fallback_candidate = clone_selected(
                            selected_proxy_lcdp,
                            fallback_variant,
                            extra_params={
                                "decode_fallback_used": 0.0,
                                "decode_fallback_source": "lcdp",
                            },
                        )
                    else:
                        fallback_candidate = clone_selected(
                            selected_plain,
                            fallback_variant,
                            extra_params={
                                "decode_fallback_used": 1.0,
                                "decode_fallback_source": "plain_mask_scaling",
                            },
                        )
                    proxy_lcdp_items.append((fallback_variant, fallback_candidate))
                proxy_lcdp_rows.extend(threshold_rows)
        else:
            selected_lcdp, lcdp_rows = select_lcdp_candidate(
                lcdp_candidates,
                payload,
                wrapper,
                report_attacks,
                hard_attack_names=hard_attack_names,
            )
            proxy_lcdp_items = []
            proxy_lcdp_rows = []

        selected_by_variant = {
            "vanilla": controls["vanilla"].selected,
            "plain_mask_scaling": selected_plain,
            "ours": selected_ours,
            "lcdp_search": selected_lcdp,
        }
        if args.proxy_aware:
            selected_by_variant.pop("lcdp_search")
            for variant, candidate in proxy_lcdp_items:
                selected_by_variant[variant] = candidate
        clean_rgb_for_metrics = pil_to_float_rgb(image)
        for variant, candidate in selected_by_variant.items():
            refresh_candidate_metrics(candidate, clean_rgb_for_metrics, soft, include_ssim=True)
            attach_decoder(candidate, wrapper)
            row = candidate_decode_row(candidate, payload, report_attacks, proxy_context=proxy_context)
            row.update(selected_region_metrics(clean_rgb_for_metrics, candidate, mask, soft))
            row["image_id"] = sample.image_id
            row["roi_dilation_iters"] = args.roi_dilation_iters
            row["roi_blur_sigma"] = args.roi_blur_sigma
            row["wall_time_s"] = time.perf_counter() - image_start
            row["candidate_count"] = len(lcdp_candidates)
            row["candidate_eval_count"] = len(plain_rows) + len(ours_rows) + len(lcdp_rows) + len(proxy_lcdp_rows)
            row["candidate_hard_pass_count"] = sum(
                int(candidate_row.get("hard_decode_pass", 0))
                for candidate_row in plain_rows + ours_rows + lcdp_rows + proxy_lcdp_rows
            )
            row["cpu_peak_rss_mb"] = peak_cpu_rss_mb()
            row.update(cuda_memory_mb())
            rows.append(row)
        for row in plain_rows + ours_rows + lcdp_rows + proxy_lcdp_rows:
            row["image_id"] = sample.image_id
            row["roi_dilation_iters"] = args.roi_dilation_iters
            row["roi_blur_sigma"] = args.roi_blur_sigma
            candidate_rows.append(row)

        if index < args.audit_limit:
            audit_dir = out_dir / "audit" / sample.image_id
            save_image(image, audit_dir / "clean.png")
            for variant, candidate in selected_by_variant.items():
                save_image(candidate.image, audit_dir / f"{variant}.png")

        write_csv(rows, out_dir / "per_variant_metrics.partial.csv")
        write_csv(candidate_rows, out_dir / "candidate_metrics.partial.csv")
        write_progress(
            out_dir,
            processed=len({row["image_id"] for row in rows}),
            total=len(samples),
            current_image_id=sample.image_id,
        )

    write_csv(rows, out_dir / "per_variant_metrics.csv")
    write_csv(candidate_rows, out_dir / "candidate_metrics.csv")
    summary = summarize(rows, candidate_rows)
    summary.update(
        {
            "split": str(split_path),
            "requested_device": args.device,
            "resolved_device": wrapper.config.device,
            "trustmark_model_type": wrapper.config.model_type,
            "trustmark_ecc_mode": wrapper.config.ecc_mode,
            "trustmark_encoding_mode": wrapper.config.encoding_mode,
            "hard_attacks": list(hard_attack_names),
            "report_attacks": list(all_attack_names),
            "max_side": args.max_side,
            "roi_dilation_iters": args.roi_dilation_iters,
            "roi_blur_sigma": args.roi_blur_sigma,
            "safe_bg_thresholds": list(parse_float_list(args.safe_bg_thresholds)),
            "boundary_gains": list(parse_float_list(args.boundary_gains)),
            "proxy_aware": args.proxy_aware,
            "proxy_max_jaccard_drops": list(proxy_thresholds) if args.proxy_aware else [],
            "lcdp_fallback_variant": args.lcdp_fallback_variant,
            "payload_bits": len(payload),
            "payload_prefix": payload[:32],
            "baseline_alignment": {
                "trustmark_default_q_bch5": args.trustmark_model_type == "Q" and args.trustmark_ecc_mode == "BCH_5",
                "shared_payload_for_all_variants": True,
                "shared_decoder_for_all_variants": True,
                "exact_payload_match_is_stricter_than_bit_accuracy": True,
                "jpeg70_attack": "PIL JPEG quality=70 round-trip",
            },
        }
    )
    with open(out_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    write_markdown(summary, out_dir, split_path)
    write_progress(
        out_dir,
        processed=int(summary["num_images"]),
        total=len(samples),
        current_image_id="complete",
        status="complete",
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
