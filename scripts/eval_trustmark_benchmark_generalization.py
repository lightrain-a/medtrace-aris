#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import resource
import statistics
import sys
import time

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from skimage import color, filters

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.io_utils import (
    float_rgb_to_pil,
    load_rgb_image,
    pil_to_float_rgb,
    save_image,
)
from src.lesionshield_trace.method import (
    CandidateResult,
    refresh_candidate_metrics,
    search_control_variants,
    search_lcdp_candidates,
)
from src.lesionshield_trace.trustmark_adapter import (
    TrustMarkConfig,
    TrustMarkWrapper,
    import_trustmark_from_repo,
)


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
VARIANT_ORDER = (
    "vanilla",
    "uniform_weakening",
    "plain_importance_scaling",
    "texture_redistribution",
    "lcdp_search",
)
PLOT_LABELS = {
    "vanilla": "TrustMark",
    "uniform_weakening": "Uniform",
    "plain_importance_scaling": "Plain importance",
    "texture_redistribution": "Texture redist.",
    "lcdp_search": "Decode LCDP",
}


@dataclass(frozen=True)
class GenericSample:
    dataset: str
    image_id: str
    image_path: Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "TrustMark benchmark-style generalization check with deterministic "
            "importance maps instead of medical lesion masks."
        )
    )
    parser.add_argument(
        "--dataset",
        action="append",
        default=[],
        help="Dataset spec as name=/path/to/images. Can be repeated.",
    )
    parser.add_argument(
        "--manifest",
        default="",
        help="Optional CSV manifest with dataset,image_id,image_path columns.",
    )
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument(
        "--device",
        default="auto",
        help="TrustMark device. Default `auto` uses CUDA when available; pass `cpu` only for an explicit CPU fallback.",
    )
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--trustmark-model-type", default="Q", choices=("B", "C", "P", "Q"))
    parser.add_argument("--trustmark-ecc-mode", default="BCH_5", choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"))
    parser.add_argument("--limit-per-dataset", type=int, default=32)
    parser.add_argument("--audit-limit", type=int, default=2)
    parser.add_argument(
        "--max-side",
        type=int,
        default=1024,
        help="Resize images so the longer side is at most this many pixels; 0 keeps original resolution.",
    )
    parser.add_argument(
        "--importance-mode",
        choices=("auto", "edge_jnd", "skin", "center"),
        default="auto",
        help="Deterministic no-training importance-map mode.",
    )
    parser.add_argument("--importance-top-frac", type=float, default=0.25)
    parser.add_argument("--betas", default="0.3,0.5,0.7")
    parser.add_argument("--strengths", default="0.8,1.0")
    parser.add_argument("--bg-gains", default="1.0,1.1")
    parser.add_argument("--residual-caps", default="0.75,1.5,3.0")
    parser.add_argument("--texture-gains", default="0.0,1.0")
    parser.add_argument("--safe-bg-thresholds", default="0.0")
    parser.add_argument("--boundary-gains", default="0.0")
    parser.add_argument("--hard-attacks", default="jpeg70")
    parser.add_argument(
        "--report-attacks",
        default="jpeg90,jpeg80,jpeg60,jpeg50,blur1,resize75,crop95,noise4",
        help="Extra attacks decoded for reporting but not hard-gated.",
    )
    parser.add_argument("--importance-drop-thresholds", default="0.001,0.002,0.005,0.01")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="Scan datasets and write a manifest/status file without initializing TrustMark.",
    )
    parser.add_argument(
        "--run-label",
        default="benchmark",
        help="Free-form label written to summaries, e.g. official_n32 or code_smoke_only.",
    )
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
            if key in {"dataset", "image_id", "variant", "importance_mode", "selection_label"} or value == "":
                continue
            try:
                converted[key] = float(value)
            except (TypeError, ValueError):
                converted[key] = value
        coerced.append(converted)
    return coerced


def sample_key(sample: GenericSample) -> str:
    return f"{sample.dataset}/{sample.image_id}"


def completed_sample_keys(rows: list[dict]) -> set[str]:
    completed: set[str] = set()
    keys = {
        f"{row.get('dataset')}/{row.get('image_id')}"
        for row in rows
        if row.get("dataset") and row.get("image_id")
    }
    for key in keys:
        variants = {
            row.get("variant")
            for row in rows
            if f"{row.get('dataset')}/{row.get('image_id')}" == key
        }
        required = set(VARIANT_ORDER)
        if any(str(variant).startswith("lcdp_importance_drop_") for variant in variants):
            required.discard("lcdp_search")
        if required.issubset(variants):
            completed.add(key)
    return completed


def parse_dataset_spec(spec: str) -> tuple[str, Path]:
    if "=" in spec:
        name, path = spec.split("=", 1)
        return name.strip(), Path(path).expanduser()
    path = Path(spec).expanduser()
    return path.name, path


def scan_dataset(name: str, root: Path, limit: int) -> list[GenericSample]:
    if not root.exists():
        return []
    paths = sorted(path for path in root.rglob("*") if path.suffix.lower() in IMAGE_EXTS)
    if limit > 0:
        paths = paths[:limit]
    return [GenericSample(name, path.stem, path) for path in paths]


def load_manifest(path: Path, limit_per_dataset: int) -> list[GenericSample]:
    rows = read_csv_rows(path)
    samples: list[GenericSample] = []
    seen_per_dataset: dict[str, int] = {}
    for row in rows:
        dataset = str(row["dataset"])
        if limit_per_dataset > 0 and seen_per_dataset.get(dataset, 0) >= limit_per_dataset:
            continue
        image_path = Path(row["image_path"]).expanduser()
        samples.append(GenericSample(dataset, str(row["image_id"]), image_path))
        seen_per_dataset[dataset] = seen_per_dataset.get(dataset, 0) + 1
    return samples


def collect_samples(args: argparse.Namespace) -> list[GenericSample]:
    if args.manifest:
        return load_manifest(Path(args.manifest), args.limit_per_dataset)
    samples: list[GenericSample] = []
    for spec in args.dataset:
        name, root = parse_dataset_spec(spec)
        samples.extend(scan_dataset(name, root, args.limit_per_dataset))
    return samples


def resize_image(image: Image.Image, max_side: int) -> Image.Image:
    if max_side <= 0:
        return image
    width, height = image.size
    longest = max(width, height)
    if longest <= max_side:
        return image
    scale = max_side / float(longest)
    size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    return image.resize(size, Image.Resampling.LANCZOS)


def normalize01(values: np.ndarray) -> np.ndarray:
    values = values.astype(np.float32)
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return np.zeros_like(values, dtype=np.float32)
    lo = float(np.percentile(finite, 2.0))
    hi = float(np.percentile(finite, 98.0))
    if hi <= lo:
        lo = float(finite.min())
        hi = float(finite.max())
    if hi <= lo:
        return np.zeros_like(values, dtype=np.float32)
    return np.clip((values - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)


def center_prior(height: int, width: int) -> np.ndarray:
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    x = (xx - (width - 1) / 2.0) / max(width, 1)
    y = (yy - (height - 1) / 2.0) / max(height, 1)
    sigma_x = 0.22
    sigma_y = 0.26
    return normalize01(np.exp(-0.5 * ((x / sigma_x) ** 2 + (y / sigma_y) ** 2)))


def edge_jnd_importance(image: Image.Image) -> np.ndarray:
    arr = np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0
    gray = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    edge = normalize01(filters.sobel(gray))
    local_mean = gaussian_filter(gray, sigma=2.0)
    local_sq_mean = gaussian_filter(gray * gray, sigma=2.0)
    local_std = normalize01(np.sqrt(np.maximum(local_sq_mean - local_mean * local_mean, 0.0)))
    saturation = normalize01(arr.max(axis=2) - arr.min(axis=2))
    score = 0.50 * edge + 0.35 * local_std + 0.15 * saturation
    return normalize01(gaussian_filter(score, sigma=1.0))


def skin_importance(image: Image.Image) -> np.ndarray:
    arr = np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0
    rgb255 = arr * 255.0
    r = rgb255[..., 0]
    g = rgb255[..., 1]
    b = rgb255[..., 2]
    ycbcr = color.rgb2ycbcr(arr)
    cb = ycbcr[..., 1]
    cr = ycbcr[..., 2]
    hsv = color.rgb2hsv(arr)
    hue = hsv[..., 0]
    sat = hsv[..., 1]
    rgb_rule = (r > 95) & (g > 40) & (b > 20) & ((r - np.minimum(g, b)) > 15) & (np.abs(r - g) > 15) & (r > g) & (r > b)
    ycbcr_rule = (cb >= 77) & (cb <= 127) & (cr >= 133) & (cr <= 173)
    hsv_rule = ((hue <= 0.13) | (hue >= 0.95)) & (sat >= 0.08)
    skin = (rgb_rule & ycbcr_rule) | (ycbcr_rule & hsv_rule)
    if float(skin.mean()) < 0.01:
        return 0.65 * center_prior(arr.shape[0], arr.shape[1]) + 0.35 * edge_jnd_importance(image)
    return normalize01(gaussian_filter(skin.astype(np.float32), sigma=4.0))


def choose_importance_mode(requested: str, dataset_name: str) -> str:
    if requested != "auto":
        return requested
    lowered = dataset_name.lower()
    if any(token in lowered for token in ("metface", "face", "ffhq", "celeba")):
        return "skin"
    return "edge_jnd"


def importance_map(image: Image.Image, mode: str, dataset_name: str) -> tuple[str, np.ndarray]:
    resolved = choose_importance_mode(mode, dataset_name)
    if resolved == "skin":
        return resolved, np.clip(skin_importance(image), 0.0, 1.0).astype(np.float32)
    if resolved == "center":
        width, height = image.size
        return resolved, center_prior(height, width).astype(np.float32)
    return resolved, np.clip(edge_jnd_importance(image), 0.0, 1.0).astype(np.float32)


def hard_importance_mask(importance: np.ndarray, top_frac: float) -> np.ndarray:
    top_frac = min(max(top_frac, 0.01), 0.90)
    threshold = float(np.quantile(importance, 1.0 - top_frac))
    hard = importance >= threshold
    if not hard.any():
        hard = importance >= float(importance.max())
    return hard


def jaccard(a: np.ndarray, b: np.ndarray) -> float:
    a_bool = a.astype(bool)
    b_bool = b.astype(bool)
    union = np.logical_or(a_bool, b_bool).sum()
    if union == 0:
        return 1.0
    return float(np.logical_and(a_bool, b_bool).sum() / union)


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


def attach_decoder(candidate: CandidateResult, wrapper: TrustMarkWrapper) -> CandidateResult:
    setattr(candidate, "tm_wrapper", wrapper)
    return candidate


def clone_selected(candidate: CandidateResult, variant: str) -> CandidateResult:
    return CandidateResult(
        variant=variant,
        beta=candidate.beta,
        wm_strength=candidate.wm_strength,
        decode_present=candidate.decode_present,
        decode_secret=candidate.decode_secret,
        image=candidate.image,
        metrics=dict(candidate.metrics),
        params=dict(candidate.params),
    )


def importance_drift_row(candidate: CandidateResult, context: dict[str, object]) -> dict[str, float]:
    mode = str(context["importance_mode"])
    dataset = str(context["dataset"])
    clean_map = context["clean_map"]
    clean_hard = context["clean_hard"]
    assert isinstance(clean_map, np.ndarray)
    assert isinstance(clean_hard, np.ndarray)
    _, candidate_map = importance_map(candidate.image, mode, dataset)
    candidate_hard = hard_importance_mask(candidate_map, float(context["importance_top_frac"]))
    jac = jaccard(candidate_hard, clean_hard)
    return {
        "importance_jaccard": jac,
        "importance_jaccard_drop": max(0.0, 1.0 - jac),
        "importance_map_mae": float(np.mean(np.abs(candidate_map - clean_map))),
        "candidate_important_fraction": float(candidate_hard.mean()),
    }


def skipped_importance_drift_row() -> dict[str, float]:
    return {
        "importance_jaccard": float("nan"),
        "importance_jaccard_drop": float("nan"),
        "importance_map_mae": float("nan"),
        "candidate_important_fraction": float("nan"),
    }


def row_hard_decode_pass(row: dict, hard_attack_names: tuple[str, ...]) -> bool:
    return bool(row["clean_decode_match"]) and all(
        bool(row.get(f"{attack_name}_decode_match", 0)) for attack_name in hard_attack_names
    )


def candidate_decode_row(
    candidate: CandidateResult,
    payload: str,
    wrapper: TrustMarkWrapper,
    attacks: dict,
    context: dict[str, object],
    hard_attack_names: tuple[str, ...] | None = None,
    skip_importance_on_hard_fail: bool = False,
) -> dict:
    attach_decoder(candidate, wrapper)
    row = {
        "variant": candidate.variant,
        "beta": candidate.beta,
        "wm_strength": candidate.wm_strength,
        "clean_decode_present": int(candidate.decode_present),
        "clean_decode_match": int(candidate.decode_secret == payload),
        "psnr": candidate.metrics["psnr"],
        "ssim": candidate.metrics["ssim"],
        "important_mse": candidate.metrics["roi_mse"],
        "background_mse": candidate.metrics["bg_mse"],
        "important_energy_fraction": candidate.metrics["roi_energy_fraction"],
        "roi_mse": candidate.metrics["roi_mse"],
        "bg_mse": candidate.metrics["bg_mse"],
        "roi_energy_fraction": candidate.metrics["roi_energy_fraction"],
        "bg_gain": candidate.params.get("bg_gain", 0.0),
        "residual_cap": candidate.params.get("residual_cap", 0.0),
        "texture_gain": candidate.params.get("texture_gain", 0.0),
        "safe_bg_threshold": candidate.params.get("safe_bg_threshold", 0.0),
        "boundary_gain": candidate.params.get("boundary_gain", 0.0),
    }
    for attack_name, attack_fn in attacks.items():
        secret, present, _ = wrapper.decode(attack_fn(candidate.image))
        row[f"{attack_name}_decode_present"] = int(present)
        row[f"{attack_name}_decode_match"] = int(secret == payload)
    if skip_importance_on_hard_fail and hard_attack_names is not None:
        if row_hard_decode_pass(row, hard_attack_names):
            row.update(importance_drift_row(candidate, context))
        else:
            row.update(skipped_importance_drift_row())
    else:
        row.update(importance_drift_row(candidate, context))
    return row


def evaluate_candidates(
    candidates: list[CandidateResult],
    payload: str,
    wrapper: TrustMarkWrapper,
    attacks: dict,
    context: dict[str, object],
    hard_attack_names: tuple[str, ...] | None = None,
    skip_importance_on_hard_fail: bool = False,
) -> list[tuple[CandidateResult, dict]]:
    return [
        (
            candidate,
            candidate_decode_row(
                candidate,
                payload,
                wrapper,
                attacks,
                context,
                hard_attack_names=hard_attack_names,
                skip_importance_on_hard_fail=skip_importance_on_hard_fail,
            ),
        )
        for candidate in candidates
    ]


def select_evaluated_candidates(
    evaluated: list[tuple[CandidateResult, dict]],
    hard_attack_names: tuple[str, ...],
    max_importance_drop: float | None = None,
    row_label: str = "",
) -> tuple[CandidateResult, list[dict]]:
    rows: list[dict] = []
    accepted: list[tuple[CandidateResult, dict]] = []
    for candidate, base_row in evaluated:
        row = dict(base_row)
        decode_pass = bool(row["clean_decode_match"]) and all(
            bool(row.get(f"{attack_name}_decode_match", 0)) for attack_name in hard_attack_names
        )
        importance_pass = True
        if max_importance_drop is not None:
            importance_pass = float(row.get("importance_jaccard_drop", float("inf"))) <= max_importance_drop
            row["importance_max_jaccard_drop"] = max_importance_drop
            row["importance_hard_pass"] = int(importance_pass)
        if row_label:
            row["selection_label"] = row_label
        hard_pass = decode_pass and importance_pass
        row["hard_decode_pass"] = int(hard_pass)
        rows.append(row)
        if hard_pass:
            accepted.append((candidate, row))
    if accepted:
        selected, _ = min(
            accepted,
            key=lambda item: (
                item[1]["important_mse"],
                item[1]["importance_jaccard_drop"],
                item[1]["background_mse"],
                -item[1]["psnr"],
            ),
        )
        return selected, rows
    candidates = [candidate for candidate, _ in evaluated]
    fallback = min(candidates, key=lambda c: (not c.decode_present, c.metrics["roi_mse"], -c.metrics["psnr"]))
    return fallback, rows


def selected_rows_for_sample(
    sample: GenericSample,
    image: Image.Image,
    soft_importance: np.ndarray,
    context: dict[str, object],
    wrapper: TrustMarkWrapper,
    payload: str,
    attacks: dict,
    hard_attack_names: tuple[str, ...],
    args: argparse.Namespace,
) -> tuple[list[dict], list[dict], dict[str, CandidateResult]]:
    controls = search_control_variants(
        image,
        soft_importance,
        wrapper,
        payload,
        betas=parse_float_list(args.betas),
        redistribution_strengths=parse_float_list(args.strengths),
        uniform_strengths=(0.8,),
        include_candidate_ssim=False,
    )
    lcdp_candidates = search_lcdp_candidates(
        image,
        soft_importance,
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

    selected_uniform, uniform_rows = select_evaluated_candidates(
        evaluate_candidates(
            controls["uniform_weakening"].candidates,
            payload,
            wrapper,
            attacks,
            context,
            hard_attack_names=hard_attack_names,
            skip_importance_on_hard_fail=True,
        ),
        hard_attack_names=hard_attack_names,
    )
    selected_plain, plain_rows = select_evaluated_candidates(
        evaluate_candidates(
            controls["plain_mask_scaling"].candidates,
            payload,
            wrapper,
            attacks,
            context,
            hard_attack_names=hard_attack_names,
            skip_importance_on_hard_fail=True,
        ),
        hard_attack_names=hard_attack_names,
    )
    selected_redistribution, redistribution_rows = select_evaluated_candidates(
        evaluate_candidates(
            controls["ours"].candidates,
            payload,
            wrapper,
            attacks,
            context,
            hard_attack_names=hard_attack_names,
            skip_importance_on_hard_fail=True,
        ),
        hard_attack_names=hard_attack_names,
    )
    evaluated_lcdp = evaluate_candidates(
        lcdp_candidates,
        payload,
        wrapper,
        attacks,
        context,
        hard_attack_names=hard_attack_names,
        skip_importance_on_hard_fail=True,
    )
    selected_lcdp, lcdp_rows = select_evaluated_candidates(
        evaluated_lcdp,
        hard_attack_names=hard_attack_names,
    )

    selected_by_variant: dict[str, CandidateResult] = {
        "vanilla": clone_selected(controls["vanilla"].selected, "vanilla"),
        "uniform_weakening": clone_selected(selected_uniform, "uniform_weakening"),
        "plain_importance_scaling": clone_selected(selected_plain, "plain_importance_scaling"),
        "texture_redistribution": clone_selected(selected_redistribution, "texture_redistribution"),
        "lcdp_search": clone_selected(selected_lcdp, "lcdp_search"),
    }
    threshold_rows: list[dict] = []
    for threshold in parse_float_list(args.importance_drop_thresholds):
        label = f"importance_drop_{threshold:g}"
        selected_threshold, rows_for_threshold = select_evaluated_candidates(
            evaluated_lcdp,
            hard_attack_names=hard_attack_names,
            max_importance_drop=threshold,
            row_label=label,
        )
        variant = f"lcdp_{label}"
        selected_by_variant[variant] = clone_selected(selected_threshold, variant)
        threshold_rows.extend(rows_for_threshold)

    selected_rows: list[dict] = []
    candidate_rows: list[dict] = []
    image_start = float(context["image_start"])
    clean_rgb_for_metrics = pil_to_float_rgb(image)
    for variant, candidate in selected_by_variant.items():
        refresh_candidate_metrics(candidate, clean_rgb_for_metrics, soft_importance, include_ssim=True)
        row = candidate_decode_row(candidate, payload, wrapper, attacks, context)
        row["variant"] = variant
        row["dataset"] = sample.dataset
        row["image_id"] = sample.image_id
        row["source_path"] = str(sample.image_path)
        row["importance_mode"] = context["importance_mode"]
        row["wall_time_s"] = time.perf_counter() - image_start
        row["candidate_count"] = len(lcdp_candidates)
        row["candidate_eval_count"] = len(uniform_rows) + len(plain_rows) + len(redistribution_rows) + len(lcdp_rows) + len(threshold_rows)
        row["candidate_hard_pass_count"] = sum(
            int(candidate_row.get("hard_decode_pass", 0))
            for candidate_row in uniform_rows + plain_rows + redistribution_rows + lcdp_rows + threshold_rows
        )
        row["cpu_peak_rss_mb"] = peak_cpu_rss_mb()
        row.update(cuda_memory_mb())
        selected_rows.append(row)

    for row in uniform_rows + plain_rows + redistribution_rows + lcdp_rows + threshold_rows:
        row["dataset"] = sample.dataset
        row["image_id"] = sample.image_id
        row["source_path"] = str(sample.image_path)
        row["importance_mode"] = context["importance_mode"]
        if row["variant"] == "plain_mask_scaling":
            row["variant"] = "plain_importance_scaling"
        elif row["variant"] == "ours":
            row["variant"] = "texture_redistribution"
        candidate_rows.append(row)
    return selected_rows, candidate_rows, selected_by_variant


def attack_decode_columns(rows: list[dict]) -> list[str]:
    cols: set[str] = set()
    for row in rows:
        cols.update(key for key in row if key.endswith("_decode_match") and key != "clean_decode_match")
    return sorted(cols)


def ordered_variants(rows: list[dict]) -> list[str]:
    variants = {str(row["variant"]) for row in rows}
    ordered = [variant for variant in VARIANT_ORDER if variant in variants]
    ordered.extend(sorted(variant for variant in variants if variant.startswith("lcdp_importance_drop_")))
    ordered.extend(sorted(variants.difference(ordered)))
    return ordered


def summarize(rows: list[dict], candidate_rows: list[dict], args: argparse.Namespace) -> dict[str, object]:
    variants: dict[str, object] = {}
    attack_cols = attack_decode_columns(rows)
    for variant in ordered_variants(rows):
        variant_rows = [row for row in rows if row["variant"] == variant]
        item: dict[str, object] = {
            "num_images": len(variant_rows),
            "num_datasets": len({row["dataset"] for row in variant_rows}),
            "clean_decode_match_rate": mean([float(row["clean_decode_match"]) for row in variant_rows]),
            "important_mse_mean": mean([float(row["important_mse"]) for row in variant_rows]),
            "background_mse_mean": mean([float(row["background_mse"]) for row in variant_rows]),
            "important_energy_fraction_mean": mean([float(row["important_energy_fraction"]) for row in variant_rows]),
            "importance_jaccard_drop_mean": mean([float(row["importance_jaccard_drop"]) for row in variant_rows]),
            "importance_map_mae_mean": mean([float(row["importance_map_mae"]) for row in variant_rows]),
            "psnr_mean": mean([float(row["psnr"]) for row in variant_rows]),
            "ssim_mean": mean([float(row["ssim"]) for row in variant_rows]),
            "wall_time_s_mean": mean([float(row.get("wall_time_s", 0.0)) for row in variant_rows]),
            "gpu_peak_allocated_mb_mean": mean([float(row.get("gpu_peak_allocated_mb", 0.0)) for row in variant_rows]),
            "cpu_peak_rss_mb_mean": mean([float(row.get("cpu_peak_rss_mb", 0.0)) for row in variant_rows]),
        }
        for col in attack_cols:
            item[f"{col[:-len('_decode_match')]}_decode_match_rate"] = mean([float(row[col]) for row in variant_rows])
        variants[variant] = item

    by_dataset: dict[str, object] = {}
    for dataset in sorted({row["dataset"] for row in rows}):
        dataset_rows = [row for row in rows if row["dataset"] == dataset]
        by_dataset[dataset] = {
            "num_images": len({row["image_id"] for row in dataset_rows}),
            "variants": {
                variant: variants_for_dataset(dataset_rows, variant, attack_cols)
                for variant in ordered_variants(dataset_rows)
            },
        }

    candidate_pass_summary: dict[str, object] = {}
    for variant in sorted({row["variant"] for row in candidate_rows}):
        variant_rows = [row for row in candidate_rows if row["variant"] == variant]
        accepted = [row for row in variant_rows if int(float(row.get("hard_decode_pass", 0))) == 1]
        candidate_pass_summary[variant] = {
            "candidate_rows": len(variant_rows),
            "hard_decode_pass_rows": len(accepted),
            "hard_decode_pass_rate": len(accepted) / max(1, len(variant_rows)),
        }

    return {
        "run_label": args.run_label,
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "num_images": len({f"{row['dataset']}/{row['image_id']}" for row in rows}),
        "datasets": sorted({row["dataset"] for row in rows}),
        "variants": variants,
        "by_dataset": by_dataset,
        "candidate_pass_summary": candidate_pass_summary,
        "hard_attacks": list(parse_name_list(args.hard_attacks)),
        "report_attacks": list(dict.fromkeys((*parse_name_list(args.hard_attacks), *parse_name_list(args.report_attacks)))),
        "importance_mode": args.importance_mode,
        "importance_top_frac": args.importance_top_frac,
        "importance_drop_thresholds": list(parse_float_list(args.importance_drop_thresholds)),
        "max_side": args.max_side,
        "interpretation_flags": {
            "generic_importance_maps_not_clinical_proxy": True,
            "no_training_importance_maps": True,
            "black_box_decode_gated_search": True,
            "not_a_medical_generalization_result": True,
        },
    }


def variants_for_dataset(rows: list[dict], variant: str, attack_cols: list[str]) -> dict[str, float]:
    variant_rows = [row for row in rows if row["variant"] == variant]
    item = {
        "clean_decode_match_rate": mean([float(row["clean_decode_match"]) for row in variant_rows]),
        "important_mse_mean": mean([float(row["important_mse"]) for row in variant_rows]),
        "importance_jaccard_drop_mean": mean([float(row["importance_jaccard_drop"]) for row in variant_rows]),
        "psnr_mean": mean([float(row["psnr"]) for row in variant_rows]),
    }
    for col in attack_cols:
        item[f"{col[:-len('_decode_match')]}_decode_match_rate"] = mean([float(row[col]) for row in variant_rows])
    return item


def write_progress(out_dir: Path, processed: int, total: int, current_key: str, status: str = "running") -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "current_image_id": current_key,
        "fraction_complete": processed / total if total else 0.0,
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    with open(out_dir / "progress.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def save_map_image(array: np.ndarray, path: Path) -> None:
    save_image(Image.fromarray((np.clip(array, 0.0, 1.0) * 255.0).astype(np.uint8), mode="L"), path)


def save_residual_heatmap(clean: Image.Image, candidate: Image.Image, path: Path) -> None:
    clean_arr = pil_to_float_rgb(clean)
    cand_arr = pil_to_float_rgb(candidate)
    residual = np.abs(cand_arr - clean_arr).mean(axis=2)
    normalized = normalize01(residual)
    save_map_image(normalized, path)


def set_plot_style() -> None:
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif"],
            "axes.titlesize": 22,
            "axes.labelsize": 20,
            "xtick.labelsize": 18,
            "ytick.labelsize": 18,
            "legend.fontsize": 16,
            "lines.linewidth": 3.0,
            "lines.markersize": 8,
            "figure.dpi": 160,
            "savefig.dpi": 300,
            "axes.linewidth": 1.3,
        }
    )


def save_figure(fig, path: Path) -> None:
    import matplotlib.pyplot as plt

    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path.with_suffix(".png"), bbox_inches="tight")
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def make_plots(rows: list[dict], out_dir: Path) -> None:
    if not rows:
        return
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return
    set_plot_style()
    variants = ordered_variants(rows)
    colors = {
        "vanilla": "#1f77b4",
        "uniform_weakening": "#9467bd",
        "plain_importance_scaling": "#2ca02c",
        "texture_redistribution": "#ff7f0e",
        "lcdp_search": "#d62728",
    }

    fig, ax = plt.subplots(figsize=(8.0, 6.2))
    for variant in variants:
        variant_rows = [row for row in rows if row["variant"] == variant]
        x = mean([float(row["important_mse"]) for row in variant_rows])
        y = mean([float(row.get("jpeg70_decode_match", 0.0)) for row in variant_rows])
        ax.scatter(
            [x],
            [y],
            s=120,
            color=colors.get(variant, "#4c78a8"),
            label=PLOT_LABELS.get(variant, variant.replace("_", " ")),
        )
    ax.set_xlabel("Important-region MSE")
    ax.set_ylabel("JPEG-70 Decode Rate")
    ax.set_title("Generic Importance Trade-off")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="best")
    save_figure(fig, out_dir / "plots" / "pareto_important_mse_jpeg70")

    attack_cols = [col for col in attack_decode_columns(rows) if col.startswith("jpeg")]
    attack_cols = sorted(attack_cols, key=lambda col: int(col.split("_")[0].replace("jpeg", "")), reverse=True)
    if attack_cols:
        fig, ax = plt.subplots(figsize=(9.0, 6.2))
        x = [int(col.split("_")[0].replace("jpeg", "")) for col in attack_cols]
        for variant in variants:
            variant_rows = [row for row in rows if row["variant"] == variant]
            y = [mean([float(row[col]) for row in variant_rows]) for col in attack_cols]
            ax.plot(x, y, marker="o", color=colors.get(variant), label=PLOT_LABELS.get(variant, variant))
        ax.set_xlabel("JPEG Quality")
        ax.set_ylabel("Decode Rate")
        ax.set_title("Generic Robustness Curve")
        ax.grid(True, alpha=0.25)
        ax.legend(loc="best")
        save_figure(fig, out_dir / "plots" / "robustness_jpeg_curve")

    fig, ax = plt.subplots(figsize=(10.0, 6.2))
    data = [[float(row["important_mse"]) for row in rows if row["variant"] == variant] for variant in variants]
    ax.boxplot(data, tick_labels=[PLOT_LABELS.get(v, v.replace("_", " ")) for v in variants], showfliers=False)
    ax.set_ylabel("Important-region MSE")
    ax.set_title("Per-image Important-region Distortion")
    ax.tick_params(axis="x", rotation=25)
    ax.grid(True, axis="y", alpha=0.25)
    save_figure(fig, out_dir / "plots" / "important_mse_boxplot")


def write_markdown(summary: dict[str, object], out_dir: Path) -> None:
    variants = summary["variants"]
    assert isinstance(variants, dict)
    lines = []
    for variant in variants:
        item = variants[variant]
        assert isinstance(item, dict)
        lines.append(
            "| `{}` | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                variant,
                float(item["clean_decode_match_rate"]),
                float(item.get("jpeg70_decode_match_rate", 0.0)),
                float(item["important_mse_mean"]),
                float(item["background_mse_mean"]),
                float(item["importance_jaccard_drop_mean"]),
                float(item["psnr_mean"]),
            )
        )
    text = f"""# TrustMark Benchmark Generalization Result

**Date**: {summary["created_at"]}  
**Run label**: `{summary["run_label"]}`  
**Output directory**: `{out_dir}`  
**Datasets**: `{", ".join(summary["datasets"])}`  

## Scope

This is a TrustMark benchmark-style generalization check for the decode-gated controller. It uses deterministic no-training importance maps on non-medical images, so the metrics below are **important-region distortion** metrics, not clinical proxy preservation. Do not use this result as evidence about lesion safety.

## Summary

| Variant | Clean Decode | JPEG-70 Decode | Important MSE | Background MSE | Importance Drop | PSNR |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(lines)}

## Interpretation Guardrails

- `plain_importance_scaling` is the direct binary/soft importance-map control.
- `lcdp_search` is decode-gated only.
- `lcdp_importance_drop_*` variants add a deterministic importance-map stability gate.
- If this run used local example images or fallback data, it is a code smoke only and not official CLIC/DIV2K/MetFace evidence.

## Artifacts

- `dataset_manifest.csv`
- `per_variant_metrics.csv`
- `candidate_metrics.csv`
- `summary.json`
- `plots/`
- `audit/`
"""
    with open(out_dir / "TRUSTMARK_BENCHMARK_GENERALIZATION_RESULTS.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def write_prepare_status(out_dir: Path, samples: list[GenericSample], args: argparse.Namespace) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_rows = [
        {"dataset": sample.dataset, "image_id": sample.image_id, "image_path": str(sample.image_path)}
        for sample in samples
    ]
    write_csv(manifest_rows, out_dir / "dataset_manifest.csv")
    by_dataset: dict[str, int] = {}
    for sample in samples:
        by_dataset[sample.dataset] = by_dataset.get(sample.dataset, 0) + 1
    status = {
        "status": "prepared" if samples else "no_generic_datasets_found",
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "run_label": args.run_label,
        "num_images": len(samples),
        "by_dataset": by_dataset,
        "dataset_specs": args.dataset,
        "manifest": args.manifest,
        "note": "This only records generic benchmark data preparation; it is not an experiment result.",
    }
    with open(out_dir / "prep_status.json", "w", encoding="utf-8") as handle:
        json.dump(status, handle, indent=2)


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    samples = collect_samples(args)
    write_prepare_status(out_dir, samples, args)
    if args.prepare_only:
        print(json.dumps({"prepared_images": len(samples), "output_dir": str(out_dir)}, indent=2))
        return
    if not samples:
        raise SystemExit("No generic benchmark images found. Provide --dataset name=/path or --manifest.")

    attacks_all = default_attack_suite()
    hard_attack_names = parse_name_list(args.hard_attacks)
    report_attack_names = parse_name_list(args.report_attacks)
    all_attack_names = tuple(dict.fromkeys((*hard_attack_names, *report_attack_names)))
    missing_attacks = [name for name in all_attack_names if name not in attacks_all]
    if missing_attacks:
        raise SystemExit(f"Unknown attack names: {missing_attacks}")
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

    rows: list[dict] = []
    candidate_rows: list[dict] = []
    completed_keys: set[str] = set()
    if args.resume:
        rows = coerce_loaded_rows(read_csv_rows(out_dir / "per_variant_metrics.partial.csv"))
        candidate_rows = coerce_loaded_rows(read_csv_rows(out_dir / "candidate_metrics.partial.csv"))
        completed_keys = completed_sample_keys(rows)
        if completed_keys:
            print(f"Resuming with {len(completed_keys)} completed images already present.", flush=True)

    for index, sample in enumerate(samples):
        key = sample_key(sample)
        if key in completed_keys:
            print(f"[{index + 1}] {key} skipped", flush=True)
            continue
        print(f"[{index + 1}] {key}", flush=True)
        reset_cuda_peak_memory()
        image_start = time.perf_counter()
        image = resize_image(load_rgb_image(sample.image_path), args.max_side)
        mode, soft_importance = importance_map(image, args.importance_mode, sample.dataset)
        clean_hard = hard_importance_mask(soft_importance, args.importance_top_frac)
        context: dict[str, object] = {
            "dataset": sample.dataset,
            "importance_mode": mode,
            "importance_top_frac": args.importance_top_frac,
            "clean_map": soft_importance,
            "clean_hard": clean_hard,
            "image_start": image_start,
        }
        selected_rows, new_candidate_rows, selected_by_variant = selected_rows_for_sample(
            sample,
            image,
            soft_importance,
            context,
            wrapper,
            payload,
            report_attacks,
            hard_attack_names,
            args,
        )
        rows.extend(selected_rows)
        candidate_rows.extend(new_candidate_rows)

        if index < args.audit_limit:
            audit_dir = out_dir / "audit" / sample.dataset / sample.image_id
            save_image(image, audit_dir / "clean.png")
            save_map_image(soft_importance, audit_dir / "importance_map.png")
            save_map_image(clean_hard.astype(np.float32), audit_dir / "importance_hard_mask.png")
            for variant, candidate in selected_by_variant.items():
                save_image(candidate.image, audit_dir / f"{variant}.png")
                save_residual_heatmap(image, candidate.image, audit_dir / f"{variant}_residual.png")

        write_csv(rows, out_dir / "per_variant_metrics.partial.csv")
        write_csv(candidate_rows, out_dir / "candidate_metrics.partial.csv")
        write_progress(out_dir, len({f"{row['dataset']}/{row['image_id']}" for row in rows}), len(samples), key)

    write_csv(rows, out_dir / "per_variant_metrics.csv")
    write_csv(candidate_rows, out_dir / "candidate_metrics.csv")
    summary = summarize(rows, candidate_rows, args)
    summary["requested_device"] = args.device
    summary["resolved_device"] = wrapper.config.device
    summary["trustmark_model_type"] = wrapper.config.model_type
    summary["trustmark_ecc_mode"] = wrapper.config.ecc_mode
    summary["payload_prefix"] = payload[:32]
    with open(out_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    write_markdown(summary, out_dir)
    make_plots(rows, out_dir)
    write_progress(out_dir, int(summary["num_images"]), len(samples), "complete", status="complete")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
