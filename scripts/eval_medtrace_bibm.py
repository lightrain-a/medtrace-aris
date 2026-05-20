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
from typing import Iterable

import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, binary_erosion

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.dataset import iter_isic_samples, iter_manifest_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, pil_to_float_rgb, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.metrics import masked_mse, mse, paired_metrics, residual_energy
from src.lesionshield_trace.method import (
    CandidateResult,
    _candidate_from_array,
    _candidate_from_image,
    _lcdp_project_residual,
    _plain_mask_scale_residual,
    _redistribute_residual,
)
from src.lesionshield_trace.trustmark_adapter import TrustMarkConfig, TrustMarkWrapper, import_trustmark_from_repo


NAN = float("nan")
GATE_ATTACK = "jpeg70"


@dataclass(frozen=True)
class EvaluatedCandidate:
    candidate: CandidateResult
    candidate_type: str
    clean_secret: str
    clean_present: bool
    jpeg70_secret: str
    jpeg70_present: bool

    @property
    def clean_pass(self) -> bool:
        return self.clean_present and self.clean_secret == self.payload  # type: ignore[attr-defined]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BIBM pilot MedTrace evaluator with gate-correct candidate selection.")
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke2.txt")
    parser.add_argument("--dataset", default="isic", choices=("isic", "synth", "kvasir"))
    parser.add_argument("--manifest", default="")
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_smoke")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument("--trustmark-model-type", default="Q", choices=("B", "C", "P", "Q"))
    parser.add_argument("--trustmark-ecc-mode", default="BCH_5", choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"))
    parser.add_argument("--device", default="auto")
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--dwt-payload-bits", type=int, default=32)
    parser.add_argument("--dwt-mask-alpha", type=float, default=0.25)
    parser.add_argument("--skip-dwt-baselines", action="store_true")
    parser.add_argument("--skip-lcdp-ablations", action="store_true")
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--audit-limit", type=int, default=2)
    parser.add_argument("--roi-dilation-iters", type=int, default=16)
    parser.add_argument("--roi-blur-sigma", type=float, default=5.0)
    parser.add_argument("--alpha-grid", default="0.1,0.25,0.4,0.6,0.8")
    parser.add_argument("--beta-grid", default="1.0,1.1,1.2,1.4")
    parser.add_argument("--boundary-alpha-grid", default="0.25,0.5,0.75")
    parser.add_argument("--strengths", default="1.0,1.15")
    parser.add_argument("--lcdp-betas", default="0.75,0.9,1.0")
    parser.add_argument("--bg-gains", default="1.0")
    parser.add_argument("--residual-caps", default="4.5,6.0")
    parser.add_argument("--texture-gains", default="0.0,1.0")
    parser.add_argument("--safe-bg-thresholds", default="0.0,0.1")
    parser.add_argument("--boundary-gains", default="0.25,0.5,0.75")
    parser.add_argument(
        "--report-attacks",
        default="jpeg90,jpeg70,jpeg50,resize50,blur1,noise4,crop95,rotation5,rotation-5,contrast110,hist_eq",
    )
    parser.add_argument("--resume", action="store_true")
    return parser


def parse_float_list(value: str) -> tuple[float, ...]:
    return tuple(float(item) for item in value.split(",") if item.strip())


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=True), encoding="utf-8")


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                fields.append(key)
                seen.add(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def coerce_rows(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        item = dict(row)
        for key, value in list(item.items()):
            if key in {"image_id", "variant", "candidate_type", "selected_candidate_type", "mask_source"} or value == "":
                continue
            try:
                item[key] = float(value)
            except (TypeError, ValueError):
                pass
        out.append(item)
    return out


def mean(values: Iterable[float]) -> float:
    vals = [float(v) for v in values if not np.isnan(float(v))]
    return float(statistics.fmean(vals)) if vals else NAN


def bit_accuracy(decoded: str, payload: str, present: bool) -> float:
    _ = present
    got = decoded or ""
    if len(got) < len(payload):
        got += "?" * (len(payload) - len(got))
    got = got[: len(payload)]
    return sum(a == b for a, b in zip(got, payload)) / max(1, len(payload))


def bit_errors(decoded: str, payload: str, present: bool) -> int:
    _ = present
    got = decoded or ""
    if len(got) < len(payload):
        got += "?" * (len(payload) - len(got))
    got = got[: len(payload)]
    return sum(a != b for a, b in zip(got, payload))


def bit_accuracy_bits(decoded: Iterable[int | bool], payload: Iterable[int | bool]) -> float:
    got = [int(x) for x in decoded]
    expected = [int(x) for x in payload]
    if len(got) < len(expected):
        got.extend([-1] * (len(expected) - len(got)))
    got = got[: len(expected)]
    return sum(a == b for a, b in zip(got, expected)) / max(1, len(expected))


def bit_errors_bits(decoded: Iterable[int | bool], payload: Iterable[int | bool]) -> int:
    got = [int(x) for x in decoded]
    expected = [int(x) for x in payload]
    if len(got) < len(expected):
        got.extend([-1] * (len(expected) - len(got)))
    got = got[: len(expected)]
    return sum(a != b for a, b in zip(got, expected))


def dwt_payload_bits(length: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(0, 2, size=int(length), dtype=np.uint8)


def peak_cpu_rss_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return usage / 1024.0


def resize_image_and_mask(image: Image.Image, mask: np.ndarray, max_side: int) -> tuple[Image.Image, np.ndarray]:
    if max_side <= 0:
        return image, mask
    w, h = image.size
    longest = max(w, h)
    if longest <= max_side:
        return image, mask
    scale = max_side / float(longest)
    size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    resized_image = image.resize(size, Image.Resampling.LANCZOS)
    mask_image = Image.fromarray((mask.astype(np.float32) * 255.0).clip(0, 255).astype("uint8"), mode="L")
    resized_mask = mask_image.resize(size, Image.Resampling.NEAREST)
    return resized_image, (np.asarray(resized_mask, dtype=np.float32) > 127).astype(np.float32)


def boundary_ring(mask: np.ndarray, dilation_iters: int = 8) -> np.ndarray:
    hard = mask > 0.5
    if not hard.any():
        return np.zeros_like(mask, dtype=np.float32)
    dilated = binary_dilation(hard, iterations=max(1, dilation_iters))
    eroded = binary_erosion(hard, iterations=max(1, dilation_iters // 2))
    return (dilated & ~eroded).astype(np.float32)


def selected_region_metrics(clean_rgb: np.ndarray, image: Image.Image | None, raw_mask: np.ndarray, soft: np.ndarray) -> dict[str, float]:
    if image is None:
        return {
            "global_mse": NAN,
            "roi_mse": NAN,
            "lesion_roi_mse": NAN,
            "protected_roi_mse": NAN,
            "boundary_mse": NAN,
            "boundary_ring_mse": NAN,
            "bg_mse": NAN,
            "pdr": NAN,
            "roi_residual_energy": NAN,
            "non_roi_residual_energy": NAN,
            "psnr": NAN,
            "ssim": NAN,
        }
    watermarked = pil_to_float_rgb(image)
    lesion = (raw_mask > 0.5).astype(np.float32)
    protected = (soft > 0.5).astype(np.float32)
    boundary = boundary_ring(raw_mask).astype(np.float32)
    bg = 1.0 - protected
    paired = paired_metrics(clean_rgb, watermarked, soft, include_ssim=True)
    return {
        "global_mse": paired["global_mse"],
        "roi_mse": paired["roi_mse"],
        "lesion_roi_mse": masked_mse(clean_rgb, watermarked, lesion),
        "protected_roi_mse": masked_mse(clean_rgb, watermarked, protected),
        "boundary_mse": masked_mse(clean_rgb, watermarked, boundary),
        "boundary_ring_mse": masked_mse(clean_rgb, watermarked, boundary),
        "bg_mse": masked_mse(clean_rgb, watermarked, bg),
        "pdr": paired["pdr"],
        "roi_residual_energy": residual_energy(clean_rgb, watermarked, protected),
        "non_roi_residual_energy": residual_energy(clean_rgb, watermarked, bg),
        "psnr": paired["psnr"],
        "ssim": paired["ssim"],
    }


def dwt_embed(image: Image.Image, payload_bits: np.ndarray, password_img: int = 1, password_wm: int = 1) -> Image.Image:
    from blind_watermark import WaterMark

    bwm = WaterMark(password_img=password_img, password_wm=password_wm)
    bwm.read_img(img=np.asarray(image.convert("RGB"), dtype=np.uint8))
    bwm.read_wm(payload_bits.astype(np.uint8), mode="bit")
    embedded = bwm.embed()
    return Image.fromarray(np.clip(embedded, 0, 255).astype(np.uint8), mode="RGB")


def dwt_extract(image: Image.Image, payload_len: int, password_img: int = 1, password_wm: int = 1) -> np.ndarray:
    from blind_watermark import WaterMark

    bwm = WaterMark(password_img=password_img, password_wm=password_wm)
    extracted = bwm.extract(embed_img=np.asarray(image.convert("RGB"), dtype=np.uint8), wm_shape=(int(payload_len),), mode="bit")
    return np.asarray(extracted).astype(np.uint8).reshape(-1)


def dwt_decode_metrics(image: Image.Image, payload_bits: np.ndarray, attack_fn=None) -> dict[str, float]:
    attacked = attack_fn(image) if attack_fn is not None else image
    try:
        decoded = dwt_extract(attacked, len(payload_bits))
        acc = bit_accuracy_bits(decoded, payload_bits)
        err = bit_errors_bits(decoded, payload_bits)
        match = int(err == 0)
        present = 1
    except Exception:
        acc = 0.0
        err = len(payload_bits)
        match = 0
        present = 0
    return {
        "decode_present": present,
        "decode_match": match,
        "bit_accuracy": acc,
        "bit_errors": err,
    }


def dwt_variant_row(
    image_id: str,
    variant: str,
    image: Image.Image,
    payload_bits: np.ndarray,
    attacks: dict,
    clean_rgb: np.ndarray,
    raw_mask: np.ndarray,
    soft: np.ndarray,
    meta: dict,
) -> dict:
    row = {
        "image_id": image_id,
        "variant": variant,
        **meta,
    }
    clean = dwt_decode_metrics(image, payload_bits)
    row.update(
        {
            "clean_decode_present": int(clean["decode_present"]),
            "clean_decode_match": int(clean["decode_match"]),
            "clean_bit_accuracy": float(clean["bit_accuracy"]),
            "clean_bit_errors": int(clean["bit_errors"]),
        }
    )
    for attack_name, attack_fn in attacks.items():
        item = dwt_decode_metrics(image, payload_bits, attack_fn=attack_fn)
        row[f"{attack_name}_decode_present"] = int(item["decode_present"])
        row[f"{attack_name}_decode_match"] = int(item["decode_match"])
        row[f"{attack_name}_bit_accuracy"] = float(item["bit_accuracy"])
        row[f"{attack_name}_bit_errors"] = int(item["bit_errors"])
    row.update(selected_region_metrics(clean_rgb, image, raw_mask, soft))
    return row


def score_candidate(row: dict, include_boundary: bool = True) -> tuple[float, float, float]:
    boundary = float(row.get("boundary_mse", 0.0)) if include_boundary else 0.0
    return (
        float(row.get("roi_mse", NAN)) + 0.5 * boundary + 0.05 * float(row.get("global_mse", NAN)),
        float(row.get("bg_mse", NAN)),
        -float(row.get("psnr", 0.0)),
    )


def energy_redistribution(clean_rgb: np.ndarray, base_rgb: np.ndarray, soft: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    residual = base_rgb.astype(np.float32) - clean_rgb.astype(np.float32)
    new_residual = alpha * soft[..., None] * residual + beta * (1.0 - soft[..., None]) * residual
    return np.clip(clean_rgb + new_residual, 0.0, 255.0)


def boundary_aware(clean_rgb: np.ndarray, base_rgb: np.ndarray, raw_mask: np.ndarray, alpha: float, boundary_alpha: float, beta: float) -> np.ndarray:
    residual = base_rgb.astype(np.float32) - clean_rgb.astype(np.float32)
    lesion = (raw_mask > 0.5).astype(np.float32)
    boundary = boundary_ring(raw_mask).astype(np.float32)
    bg = np.clip(1.0 - np.maximum(lesion, boundary), 0.0, 1.0)
    gain = alpha * lesion + boundary_alpha * boundary + beta * bg
    return np.clip(clean_rgb + gain[..., None] * residual, 0.0, 255.0)


def add_candidate(candidates: list[CandidateResult], candidate: CandidateResult, candidate_type: str) -> None:
    candidate.params["candidate_type"] = candidate_type
    candidates.append(candidate)


def build_candidate_pool(
    image: Image.Image,
    raw_mask: np.ndarray,
    soft: np.ndarray,
    wrapper: TrustMarkWrapper,
    payload: str,
    args: argparse.Namespace,
) -> list[CandidateResult]:
    clean_rgb = pil_to_float_rgb(image)
    strengths = parse_float_list(args.strengths)
    alpha_grid = parse_float_list(args.alpha_grid)
    beta_grid = parse_float_list(args.beta_grid)
    boundary_alpha_grid = parse_float_list(args.boundary_alpha_grid)
    encoded: dict[float, tuple[Image.Image, np.ndarray]] = {}
    for strength in sorted(set(strengths)):
        encoded_img = wrapper.encode(image, payload, wm_strength=strength)
        encoded[strength] = (encoded_img, pil_to_float_rgb(encoded_img))

    candidates: list[CandidateResult] = []
    vanilla_img, _ = encoded[1.0 if 1.0 in encoded else strengths[0]]
    add_candidate(
        candidates,
        _candidate_from_image(clean_rgb, vanilla_img, soft, wrapper, "candidate", payload, 1.0, 1.0, include_ssim=False),
        "vanilla",
    )
    for strength, (_, base_rgb) in encoded.items():
        for alpha in alpha_grid:
            add_candidate(
                candidates,
                _candidate_from_array(
                    clean_rgb,
                    _plain_mask_scale_residual(clean_rgb, base_rgb, soft, beta=alpha),
                    soft,
                    wrapper,
                    "candidate",
                    payload,
                    alpha,
                    strength,
                    params={"alpha": alpha, "beta_bg": 1.0},
                    include_ssim=False,
                ),
                "naive_mask_adaptation",
            )
            add_candidate(
                candidates,
                _candidate_from_array(
                    clean_rgb,
                    _redistribute_residual(clean_rgb, base_rgb, soft, beta=alpha),
                    soft,
                    wrapper,
                    "candidate",
                    payload,
                    alpha,
                    strength,
                    params={"alpha": alpha, "legacy_redistribution": 1.0},
                    include_ssim=False,
                ),
                "energy_redistribution",
            )
            for beta_bg in beta_grid:
                add_candidate(
                    candidates,
                    _candidate_from_array(
                        clean_rgb,
                        energy_redistribution(clean_rgb, base_rgb, soft, alpha=alpha, beta=beta_bg),
                        soft,
                        wrapper,
                        "candidate",
                        payload,
                        alpha,
                        strength,
                        params={"alpha": alpha, "beta_bg": beta_bg},
                        include_ssim=False,
                    ),
                    "energy_redistribution",
                )
                for boundary_alpha in boundary_alpha_grid:
                    add_candidate(
                        candidates,
                        _candidate_from_array(
                            clean_rgb,
                            boundary_aware(clean_rgb, base_rgb, raw_mask, alpha=alpha, boundary_alpha=boundary_alpha, beta=beta_bg),
                            soft,
                            wrapper,
                            "candidate",
                            payload,
                            alpha,
                            strength,
                            params={"alpha": alpha, "boundary_alpha": boundary_alpha, "beta_bg": beta_bg},
                            include_ssim=False,
                        ),
                        "boundary_aware",
                    )

    for strength, (_, base_rgb) in encoded.items():
        for beta in parse_float_list(args.lcdp_betas):
            for bg_gain in parse_float_list(args.bg_gains):
                for residual_cap in parse_float_list(args.residual_caps):
                    for texture_gain in parse_float_list(args.texture_gains):
                        for safe_bg_threshold in parse_float_list(args.safe_bg_thresholds):
                            active_boundary_gains = (0.0,) if safe_bg_threshold <= 0 else parse_float_list(args.boundary_gains)
                            for boundary_gain in active_boundary_gains:
                                projected = _lcdp_project_residual(
                                    clean_rgb,
                                    base_rgb,
                                    soft,
                                    beta=beta,
                                    bg_gain=bg_gain,
                                    residual_cap=residual_cap,
                                    texture_gain=texture_gain,
                                    safe_bg_threshold=safe_bg_threshold,
                                    boundary_gain=boundary_gain,
                                )
                                if safe_bg_threshold > 0:
                                    candidate_type = "lcdp_safe_bg"
                                elif texture_gain > 0:
                                    candidate_type = "lcdp_texture"
                                else:
                                    candidate_type = "lcdp_cap"
                                add_candidate(
                                    candidates,
                                    _candidate_from_array(
                                        clean_rgb,
                                        projected,
                                        soft,
                                        wrapper,
                                        "candidate",
                                        payload,
                                        beta,
                                        strength,
                                        params={
                                            "bg_gain": bg_gain,
                                            "residual_cap": residual_cap,
                                            "texture_gain": texture_gain,
                                            "safe_bg_threshold": safe_bg_threshold,
                                            "boundary_gain": boundary_gain,
                                        },
                                        include_ssim=False,
                                    ),
                                    candidate_type,
                                )
    return candidates


def decode_attack(wrapper: TrustMarkWrapper, image: Image.Image, attack_fn) -> tuple[str, bool, int]:
    return wrapper.decode(attack_fn(image))


def candidate_row(
    image_id: str,
    candidate_index: int,
    candidate: CandidateResult,
    payload: str,
    clean_rgb: np.ndarray,
    raw_mask: np.ndarray,
    soft: np.ndarray,
    jpeg70_fn,
    jpeg50_fn,
    wrapper: TrustMarkWrapper,
) -> tuple[dict, bool, bool]:
    candidate_type = str(candidate.params.get("candidate_type", "unknown"))
    jpeg70_secret, jpeg70_present, _ = decode_attack(wrapper, candidate.image, jpeg70_fn)
    jpeg50_secret, jpeg50_present, _ = decode_attack(wrapper, candidate.image, jpeg50_fn)
    clean_pass = bool(candidate.decode_present and candidate.decode_secret == payload)
    jpeg70_pass = bool(jpeg70_present and jpeg70_secret == payload)
    jpeg50_pass = bool(jpeg50_present and jpeg50_secret == payload)
    row = {
        "image_id": image_id,
        "candidate_index": candidate_index,
        "candidate_type": candidate_type,
        "variant": "candidate",
        "clean_decode_present": int(candidate.decode_present),
        "clean_decode_match": int(clean_pass),
        "jpeg70_decode_present": int(jpeg70_present),
        "jpeg70_decode_match": int(jpeg70_pass),
        "jpeg50_decode_present": int(jpeg50_present),
        "jpeg50_decode_match": int(jpeg50_pass),
        "candidate_pass_clean": int(clean_pass),
        "candidate_pass_jpeg70": int(jpeg70_pass),
        "candidate_pass_jpeg50": int(jpeg50_pass),
        "candidate_pass_gate": int(clean_pass and jpeg70_pass),
        "candidate_pass_jpeg50_gate": int(clean_pass and jpeg70_pass and jpeg50_pass),
        "clean_bit_accuracy": bit_accuracy(candidate.decode_secret, payload, candidate.decode_present),
        "clean_bit_errors": bit_errors(candidate.decode_secret, payload, candidate.decode_present),
        "jpeg70_bit_accuracy": bit_accuracy(jpeg70_secret, payload, jpeg70_present),
        "jpeg70_bit_errors": bit_errors(jpeg70_secret, payload, jpeg70_present),
        "jpeg50_bit_accuracy": bit_accuracy(jpeg50_secret, payload, jpeg50_present),
        "jpeg50_bit_errors": bit_errors(jpeg50_secret, payload, jpeg50_present),
        "beta": candidate.beta,
        "wm_strength": candidate.wm_strength,
        **candidate.params,
    }
    row.update(selected_region_metrics(clean_rgb, candidate.image, raw_mask, soft))
    return row, clean_pass, jpeg70_pass


def clone_as_variant(candidate: CandidateResult, variant: str) -> CandidateResult:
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


def selected_decode_row(
    image_id: str,
    variant: str,
    candidate: CandidateResult | None,
    payload: str,
    wrapper: TrustMarkWrapper,
    attacks: dict,
    clean_rgb: np.ndarray,
    raw_mask: np.ndarray,
    soft: np.ndarray,
    selection_meta: dict,
) -> dict:
    row = {
        "image_id": image_id,
        "variant": variant,
        **selection_meta,
    }
    if candidate is None:
        row.update(
            {
                "clean_decode_present": 0,
                "clean_decode_match": 0,
                "clean_bit_accuracy": 0.0,
                "clean_bit_errors": len(payload),
                "jpeg70_decode_present": 0,
                "jpeg70_decode_match": 0,
                "jpeg70_bit_accuracy": 0.0,
                "jpeg70_bit_errors": len(payload),
            }
        )
        for attack_name in attacks:
            row.setdefault(f"{attack_name}_decode_present", 0)
            row.setdefault(f"{attack_name}_decode_match", 0)
            row.setdefault(f"{attack_name}_bit_accuracy", 0.0)
            row.setdefault(f"{attack_name}_bit_errors", len(payload))
        row.update(selected_region_metrics(clean_rgb, None, raw_mask, soft))
        return row

    row.update(
        {
            "clean_decode_present": int(candidate.decode_present),
            "clean_decode_match": int(candidate.decode_secret == payload),
            "clean_bit_accuracy": bit_accuracy(candidate.decode_secret, payload, candidate.decode_present),
            "clean_bit_errors": bit_errors(candidate.decode_secret, payload, candidate.decode_present),
            "beta": candidate.beta,
            "wm_strength": candidate.wm_strength,
            **candidate.params,
        }
    )
    for attack_name, attack_fn in attacks.items():
        secret, present, _ = decode_attack(wrapper, candidate.image, attack_fn)
        row[f"{attack_name}_decode_present"] = int(present)
        row[f"{attack_name}_decode_match"] = int(secret == payload)
        row[f"{attack_name}_bit_accuracy"] = bit_accuracy(secret, payload, present)
        row[f"{attack_name}_bit_errors"] = bit_errors(secret, payload, present)
    row.update(selected_region_metrics(clean_rgb, candidate.image, raw_mask, soft))
    return row


def pick_best(
    evaluated: list[tuple[CandidateResult, dict]],
    allowed_types: set[str] | None,
    require_gate: bool,
    include_boundary: bool = True,
    gate_key: str = "candidate_pass_gate",
) -> CandidateResult | None:
    items = []
    for candidate, row in evaluated:
        ctype = str(row["candidate_type"])
        if allowed_types is not None and ctype not in allowed_types:
            continue
        if require_gate and not bool(row[gate_key]):
            continue
        items.append((candidate, row))
    if not items:
        return None
    return min(items, key=lambda item: score_candidate(item[1], include_boundary=include_boundary))[0]


def progress(out_dir: Path, status: str, processed: int, total: int, current: str, reason: str = "") -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "current_image_id": current,
        "updated_at": now_iso(),
    }
    if total:
        payload["fraction_complete"] = processed / total
    if reason:
        payload["reason"] = reason
    write_json(payload, out_dir / "progress.json")


def sample_metadata(args: argparse.Namespace) -> dict:
    if args.dataset == "synth":
        return {
            "is_synthetic_or_generated": True,
            "mask_available": True,
            "mask_source": "proxy",
            "mask_note": "Cancer-Net SCa-Synth staged masks are deterministic pseudo masks, not clinical GT labels.",
        }
    if args.dataset == "kvasir":
        return {
            "is_synthetic_or_generated": False,
            "mask_available": True,
            "mask_source": "real",
            "mask_note": "Kvasir-SEG polyp segmentation masks are treated as real protected polyp masks for external modality validation.",
        }
    return {
        "is_synthetic_or_generated": False,
        "mask_available": True,
        "mask_source": "real",
        "mask_note": "ISIC segmentation masks are treated as real lesion masks for pilot evaluation.",
    }


def summarize_inline(rows: list[dict], candidate_rows: list[dict], args: argparse.Namespace) -> dict:
    variants: dict[str, dict] = {}
    for variant in sorted({str(row["variant"]) for row in rows}):
        selected = [row for row in rows if row["variant"] == variant]
        variants[variant] = {
            "num_images": len(selected),
            "clean_decode_match_rate": mean(float(row.get("clean_decode_match", 0.0)) for row in selected),
            "jpeg70_decode_match_rate": mean(float(row.get("jpeg70_decode_match", 0.0)) for row in selected),
            "jpeg50_decode_match_rate": mean(float(row.get("jpeg50_decode_match", 0.0)) for row in selected),
            "roi_mse_mean": mean(float(row.get("roi_mse", NAN)) for row in selected),
            "boundary_mse_mean": mean(float(row.get("boundary_mse", NAN)) for row in selected),
            "pdr_mean": mean(float(row.get("pdr", NAN)) for row in selected),
            "psnr_mean": mean(float(row.get("psnr", NAN)) for row in selected),
            "ssim_mean": mean(float(row.get("ssim", NAN)) for row in selected),
            "infeasible_rate": mean(float(row.get("infeasible", 0.0)) for row in selected),
            "safe_candidate_used_rate": mean(float(row.get("safe_candidate_used", 0.0)) for row in selected),
            "fallback_used_rate": mean(float(row.get("fallback_used", 0.0)) for row in selected),
            "avg_num_candidates_pass_gate": mean(float(row.get("num_candidates_pass_gate", 0.0)) for row in selected),
            "avg_num_candidates_pass_jpeg50_gate": mean(float(row.get("num_candidates_pass_jpeg50_gate", 0.0)) for row in selected),
        }
    full_rows = [row for row in rows if row["variant"] == "full_medtrace"]
    full_jpeg50_rows = [row for row in rows if row["variant"] == "full_medtrace_jpeg50_gate"]
    distribution: dict[str, int] = {}
    for row in full_rows:
        key = str(row.get("selected_candidate_type", "none"))
        distribution[key] = distribution.get(key, 0) + 1
    jpeg50_distribution: dict[str, int] = {}
    for row in full_jpeg50_rows:
        key = str(row.get("selected_candidate_type", "none"))
        jpeg50_distribution[key] = jpeg50_distribution.get(key, 0) + 1
    return {
        "created_at": now_iso(),
        "bibm_pilot_result": True,
        "official_result": False,
        "dataset": args.dataset,
        "split": args.split,
        "num_images": len({row["image_id"] for row in rows}),
        "variants": variants,
        "full_medtrace_candidate_distribution": distribution,
        "full_medtrace_safe_candidate_used_rate": variants.get("full_medtrace", {}).get("safe_candidate_used_rate", NAN),
        "full_medtrace_fallback_used_rate": variants.get("full_medtrace", {}).get("fallback_used_rate", NAN),
        "full_medtrace_infeasible_rate": variants.get("full_medtrace", {}).get("infeasible_rate", NAN),
        "full_medtrace_avg_num_candidates_pass_gate": variants.get("full_medtrace", {}).get("avg_num_candidates_pass_gate", NAN),
        "full_medtrace_jpeg50_gate_candidate_distribution": jpeg50_distribution,
        "full_medtrace_jpeg50_gate_infeasible_rate": variants.get("full_medtrace_jpeg50_gate", {}).get("infeasible_rate", NAN),
        "full_medtrace_jpeg50_gate_safe_candidate_used_rate": variants.get("full_medtrace_jpeg50_gate", {}).get("safe_candidate_used_rate", NAN),
        "full_medtrace_jpeg50_gate_avg_num_candidates_pass_gate": variants.get("full_medtrace_jpeg50_gate", {}).get(
            "avg_num_candidates_pass_jpeg50_gate", NAN
        ),
        "candidate_rows": len(candidate_rows),
        "gate_attack": GATE_ATTACK,
        "heldout_attacks": [name for name in parse_name_list(args.report_attacks) if name != GATE_ATTACK],
        "selection_policy": "full_medtrace selects the lowest score candidate among candidates passing clean and JPEG70 exact recovery; naive is a gated safe candidate, not an ungated fallback.",
        "dataset_metadata": sample_metadata(args),
    }


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    attacks_all = default_attack_suite()
    attack_names = parse_name_list(args.report_attacks)
    if GATE_ATTACK not in attack_names:
        attack_names = (GATE_ATTACK, *attack_names)
    if "jpeg50" not in attack_names:
        attack_names = (*attack_names, "jpeg50")
    attacks = {name: attacks_all[name] for name in attack_names}
    if args.dataset == "kvasir":
        samples_all = list(iter_manifest_samples(args.data_root, args.split, args.manifest or None))
    else:
        samples_all = list(iter_isic_samples(args.data_root, args.split))
    if args.shard_count < 1:
        raise ValueError("--shard-count must be >= 1")
    if args.shard_index < 0 or args.shard_index >= args.shard_count:
        raise ValueError("--shard-index must be in [0, shard-count)")
    samples = [sample for index, sample in enumerate(samples_all) if index % args.shard_count == args.shard_index]
    if args.limit > 0:
        samples = samples[: args.limit]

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
    dwt_bits = dwt_payload_bits(args.dwt_payload_bits, args.payload_seed)
    rows = coerce_rows(read_csv_rows(out_dir / "per_variant_metrics.partial.csv")) if args.resume else []
    candidate_rows = coerce_rows(read_csv_rows(out_dir / "candidate_metrics.partial.csv")) if args.resume else []
    completed = {str(row["image_id"]) for row in rows if str(row.get("variant")) == "full_medtrace"}

    for sample_index, sample in enumerate(samples):
        if sample.image_id in completed:
            print(f"[{sample_index + 1}/{len(samples)}] {sample.image_id} skipped", flush=True)
            continue
        start = time.perf_counter()
        print(f"[{sample_index + 1}/{len(samples)}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        mask = load_mask_array(sample.mask_path)
        image, mask = resize_image_and_mask(image, mask, args.max_side)
        soft = soft_roi_map(mask, dilation_iters=args.roi_dilation_iters, blur_sigma=args.roi_blur_sigma)
        clean_rgb = pil_to_float_rgb(image)
        candidates = build_candidate_pool(image, mask, soft, wrapper, payload, args)
        evaluated: list[tuple[CandidateResult, dict]] = []
        for candidate_index, candidate in enumerate(candidates):
            row, _, _ = candidate_row(
                sample.image_id,
                candidate_index,
                candidate,
                payload,
                clean_rgb,
                mask,
                soft,
                attacks[GATE_ATTACK],
                attacks["jpeg50"],
                wrapper,
            )
            evaluated.append((candidate, row))
            candidate_rows.append(row)

        num_total = len(evaluated)
        num_pass = sum(int(row["candidate_pass_gate"]) for _, row in evaluated)
        num_jpeg50_pass = sum(int(row["candidate_pass_jpeg50_gate"]) for _, row in evaluated)
        common_meta = {
            "selected_candidate_type": "",
            "fallback_used": 0,
            "safe_candidate_used": 0,
            "infeasible": 0,
            "num_candidates_total": num_total,
            "num_candidates_pass_gate": num_pass,
            "num_candidates_pass_jpeg50_gate": num_jpeg50_pass,
            "gate_pass_rate": num_pass / max(1, num_total),
            "jpeg50_gate_pass_rate": num_jpeg50_pass / max(1, num_total),
            "wall_time_s": time.perf_counter() - start,
            "cpu_peak_rss_mb": peak_cpu_rss_mb(),
            **sample_metadata(args),
        }
        type_sets = {
            "vanilla_trustmark": {"vanilla"},
            "naive_mask_adaptation": {"naive_mask_adaptation"},
            "lcdp_without_decode_gate": None,
            "lcdp_without_boundary": {"vanilla", "naive_mask_adaptation", "energy_redistribution", "lcdp_cap", "lcdp_texture"},
            "full_medtrace": None,
            "full_medtrace_jpeg50_gate": None,
        }
        if args.skip_lcdp_ablations:
            type_sets.pop("lcdp_without_decode_gate", None)
            type_sets.pop("lcdp_without_boundary", None)
        selection_modes = {
            "vanilla_trustmark": (False, True, "candidate_pass_gate"),
            "naive_mask_adaptation": (True, True, "candidate_pass_gate"),
            "lcdp_without_decode_gate": (False, True, "candidate_pass_gate"),
            "lcdp_without_boundary": (True, False, "candidate_pass_gate"),
            "full_medtrace": (True, True, "candidate_pass_gate"),
            "full_medtrace_jpeg50_gate": (True, True, "candidate_pass_jpeg50_gate"),
        }
        selected_for_audit: dict[str, CandidateResult | None] = {}
        audit_images: dict[str, Image.Image] = {}
        for variant, allowed in type_sets.items():
            require_gate, include_boundary, gate_key = selection_modes[variant]
            selected = pick_best(evaluated, allowed, require_gate=require_gate, include_boundary=include_boundary, gate_key=gate_key)
            selected_for_audit[variant] = selected
            if selected is not None:
                audit_images[variant] = selected.image
            selected_type = "none" if selected is None else str(selected.params.get("candidate_type", "unknown"))
            infeasible = int(selected is None)
            meta = dict(common_meta)
            meta.update(
                {
                    "selected_candidate_type": selected_type,
                    "fallback_used": int(selected_type == "naive_mask_adaptation"),
                    "safe_candidate_used": int(selected_type == "naive_mask_adaptation"),
                    "infeasible": infeasible,
                    "selection_gate": "clean+jpeg70+jpeg50" if variant == "full_medtrace_jpeg50_gate" else "clean+jpeg70",
                }
            )
            rows.append(
                selected_decode_row(
                    sample.image_id,
                    variant,
                    None if selected is None else clone_as_variant(selected, variant),
                    payload,
                    wrapper,
                    attacks,
                    clean_rgb,
                    mask,
                    soft,
                    meta,
                )
            )
        if not args.skip_dwt_baselines:
            dwt_meta = dict(common_meta)
            dwt_meta.update(
                {
                    "selected_candidate_type": "dwt_dct_svd",
                    "selection_gate": "none",
                    "fallback_used": 0,
                    "safe_candidate_used": 0,
                    "infeasible": 0,
                    "watermark_backbone": "blind-watermark",
                    "dwt_payload_bits": int(args.dwt_payload_bits),
                }
            )
            try:
                dwt_image = dwt_embed(image, dwt_bits)
                audit_images["dwt_dct_svd"] = dwt_image
                rows.append(dwt_variant_row(sample.image_id, "dwt_dct_svd", dwt_image, dwt_bits, attacks, clean_rgb, mask, soft, dwt_meta))
                dwt_rgb = pil_to_float_rgb(dwt_image)
                adapted_rgb = _plain_mask_scale_residual(clean_rgb, dwt_rgb, soft, beta=float(args.dwt_mask_alpha))
                adapted_image = Image.fromarray(np.clip(adapted_rgb, 0, 255).astype(np.uint8), mode="RGB")
                audit_images["dwt_dct_svd_mask_adaptation"] = adapted_image
                adapted_meta = dict(dwt_meta)
                adapted_meta.update(
                    {
                        "selected_candidate_type": "dwt_dct_svd_mask_adaptation",
                        "dwt_mask_alpha": float(args.dwt_mask_alpha),
                    }
                )
                rows.append(
                    dwt_variant_row(
                        sample.image_id,
                        "dwt_dct_svd_mask_adaptation",
                        adapted_image,
                        dwt_bits,
                        attacks,
                        clean_rgb,
                        mask,
                        soft,
                        adapted_meta,
                    )
                )
            except Exception as exc:
                failed_meta = dict(dwt_meta)
                failed_meta.update({"infeasible": 1, "dwt_error": str(exc)})
                rows.append(dwt_variant_row(sample.image_id, "dwt_dct_svd", image, dwt_bits, attacks, clean_rgb, mask, soft, failed_meta))
                failed_adapted_meta = dict(failed_meta)
                failed_adapted_meta["selected_candidate_type"] = "dwt_dct_svd_mask_adaptation"
                rows.append(
                    dwt_variant_row(
                        sample.image_id,
                        "dwt_dct_svd_mask_adaptation",
                        image,
                        dwt_bits,
                        attacks,
                        clean_rgb,
                        mask,
                        soft,
                        failed_adapted_meta,
                    )
                )
        if sample_index < args.audit_limit:
            audit_dir = out_dir / "audit" / sample.image_id
            save_image(image, audit_dir / "clean.png")
            Image.fromarray((mask.astype(np.float32) * 255.0).clip(0, 255).astype("uint8"), mode="L").save(audit_dir / "mask.png")
            for variant, audit_image in audit_images.items():
                save_image(audit_image, audit_dir / f"{variant}.png")
        write_csv(rows, out_dir / "per_variant_metrics.partial.csv")
        write_csv(candidate_rows, out_dir / "candidate_metrics.partial.csv")
        summary = summarize_inline(rows, candidate_rows, args)
        write_json(summary, out_dir / "summary.partial.json")
        progress(out_dir, "running", len({row["image_id"] for row in rows}), len(samples), sample.image_id)

    write_csv(rows, out_dir / "per_variant_metrics.csv")
    write_csv(candidate_rows, out_dir / "candidate_metrics.csv")
    summary = summarize_inline(rows, candidate_rows, args)
    summary.update(
        {
            "requested_device": args.device,
            "resolved_device": wrapper.config.device,
            "trustmark_model_type": wrapper.config.model_type,
            "trustmark_ecc_mode": wrapper.config.ecc_mode,
            "payload_bits": len(payload),
            "payload_prefix": payload[:32],
            "shard_count": args.shard_count,
            "shard_index": args.shard_index,
            "source_total_images": len(samples_all),
            "max_side": args.max_side,
            "roi_dilation_iters": args.roi_dilation_iters,
            "roi_blur_sigma": args.roi_blur_sigma,
        }
    )
    write_json(summary, out_dir / "summary.json")
    progress(out_dir, "complete", int(summary["num_images"]), len(samples), "complete")
    print(json.dumps(summary, indent=2, allow_nan=True))


if __name__ == "__main__":
    main()
