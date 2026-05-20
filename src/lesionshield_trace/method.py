from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Mapping

import numpy as np
from PIL import Image

from .io_utils import float_rgb_to_pil, pil_to_float_rgb
from .metrics import paired_metrics
from .texture import normalized_background_allocator, texture_map


@dataclass
class CandidateResult:
    variant: str
    beta: float
    wm_strength: float
    decode_present: bool
    decode_secret: str
    image: Image.Image
    metrics: Dict[str, float]
    params: Dict[str, float] = field(default_factory=dict)


@dataclass
class VariantSearchResult:
    selected: CandidateResult
    candidates: List[CandidateResult]


def _split_residual(
    clean_rgb: np.ndarray,
    base_rgb: np.ndarray,
    soft_roi: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    residual = base_rgb.astype(np.float32) - clean_rgb.astype(np.float32)
    soft_roi_3 = soft_roi[..., None]
    roi_part = residual * soft_roi_3
    bg_part = residual * (1.0 - soft_roi_3)
    return roi_part, bg_part


def _plain_mask_scale_residual(
    clean_rgb: np.ndarray,
    base_rgb: np.ndarray,
    soft_roi: np.ndarray,
    beta: float,
) -> np.ndarray:
    roi_part, bg_part = _split_residual(clean_rgb, base_rgb, soft_roi)
    new_residual = beta * roi_part + bg_part
    return np.clip(clean_rgb + new_residual, 0.0, 255.0)


def _redistribute_residual(
    clean_rgb: np.ndarray,
    base_rgb: np.ndarray,
    soft_roi: np.ndarray,
    beta: float,
) -> np.ndarray:
    roi_part, bg_part = _split_residual(clean_rgb, base_rgb, soft_roi)
    target_removed = roi_part * (1.0 - beta)
    allocator = normalized_background_allocator(clean_rgb, soft_roi)[..., None]
    channel_energy = target_removed.sum(axis=(0, 1), keepdims=True)
    redistributed = allocator * channel_energy

    new_residual = beta * roi_part + bg_part + redistributed
    return np.clip(clean_rgb + new_residual, 0.0, 255.0)


def _lcdp_project_residual(
    clean_rgb: np.ndarray,
    base_rgb: np.ndarray,
    soft_roi: np.ndarray,
    beta: float,
    bg_gain: float,
    residual_cap: float,
    texture_gain: float,
    safe_bg_threshold: float = 0.0,
    boundary_gain: float = 0.0,
) -> np.ndarray:
    """Black-box lesion/JND projection candidate for LCDP search.

    The projection attenuates residuals inside the lesion, allows modest
    background compensation, and clips per-pixel residual magnitude according
    to a texture-weighted spatial budget. When ``safe_bg_threshold`` is
    positive, background compensation is only allowed where the soft ROI score
    is below that threshold, creating a protected guard ring around the lesion
    boundary. Decode feasibility is checked outside this function by the caller.
    """
    residual = base_rgb.astype(np.float32) - clean_rgb.astype(np.float32)
    tex = texture_map(clean_rgb).astype(np.float32)
    soft = soft_roi.astype(np.float32)

    lesion_cap = max(0.05, beta) * residual_cap
    bg_cap = residual_cap * (1.0 + texture_gain * tex)
    if safe_bg_threshold <= 0:
        attenuation = beta * soft + bg_gain * (1.0 - soft)
        cap_map = soft * lesion_cap + (1.0 - soft) * bg_cap
    else:
        threshold = max(float(safe_bg_threshold), 1e-6)
        safe_bg = np.clip((threshold - soft) / threshold, 0.0, 1.0)
        boundary = np.clip(1.0 - soft - safe_bg, 0.0, 1.0)
        boundary_gain_value = float(boundary_gain)
        boundary_cap = max(0.05, boundary_gain_value) * residual_cap
        attenuation = beta * soft + boundary_gain_value * boundary + bg_gain * safe_bg
        cap_map = soft * lesion_cap + boundary * boundary_cap + safe_bg * bg_cap

    proposed = residual * attenuation[..., None]
    projected = np.clip(proposed, -cap_map[..., None], cap_map[..., None])
    return np.clip(clean_rgb + projected, 0.0, 255.0)


def _candidate_from_array(
    clean_rgb: np.ndarray,
    candidate_rgb: np.ndarray,
    soft_roi: np.ndarray,
    tm_wrapper,
    variant: str,
    payload_bits: str,
    beta: float,
    wm_strength: float,
    params: Dict[str, float] | None = None,
    include_ssim: bool = True,
) -> CandidateResult:
    candidate_img = float_rgb_to_pil(candidate_rgb)
    secret, present, _ = tm_wrapper.decode(candidate_img)
    metrics = paired_metrics(clean_rgb, candidate_rgb, soft_roi, include_ssim=include_ssim)
    return CandidateResult(
        variant=variant,
        beta=beta,
        wm_strength=wm_strength,
        decode_present=present,
        decode_secret=secret,
        image=candidate_img,
        metrics=metrics,
        params=params or {},
    )


def _candidate_from_image(
    clean_rgb: np.ndarray,
    candidate_img: Image.Image,
    soft_roi: np.ndarray,
    tm_wrapper,
    variant: str,
    payload_bits: str,
    beta: float,
    wm_strength: float,
    params: Dict[str, float] | None = None,
    include_ssim: bool = True,
) -> CandidateResult:
    candidate_rgb = pil_to_float_rgb(candidate_img)
    secret, present, _ = tm_wrapper.decode(candidate_img)
    metrics = paired_metrics(clean_rgb, candidate_rgb, soft_roi, include_ssim=include_ssim)
    return CandidateResult(
        variant=variant,
        beta=beta,
        wm_strength=wm_strength,
        decode_present=present,
        decode_secret=secret,
        image=candidate_img,
        metrics=metrics,
        params=params or {},
    )


def refresh_candidate_metrics(
    candidate: CandidateResult,
    clean_rgb: np.ndarray,
    soft_roi: np.ndarray,
    include_ssim: bool = True,
) -> CandidateResult:
    candidate_rgb = pil_to_float_rgb(candidate.image)
    candidate.metrics = paired_metrics(clean_rgb, candidate_rgb, soft_roi, include_ssim=include_ssim)
    return candidate


def _select_best_candidate(candidates: List[CandidateResult], payload_bits: str) -> CandidateResult:
    valid = [c for c in candidates if c.decode_present and c.decode_secret == payload_bits]
    if not valid:
        return min(candidates, key=lambda c: (not c.decode_present, c.metrics["roi_mse"], -c.metrics["psnr"]))
    return min(valid, key=lambda c: (c.metrics["roi_mse"], -c.metrics["psnr"]))


def search_control_variants(
    clean_image: Image.Image,
    soft_roi: np.ndarray,
    tm_wrapper,
    payload_bits: str,
    betas: Iterable[float] = (0.0, 0.1, 0.2, 0.4, 0.6),
    redistribution_strengths: Iterable[float] = (0.8, 1.0),
    uniform_strengths: Iterable[float] = (0.6, 0.8),
    vanilla_strength: float = 1.0,
    include_candidate_ssim: bool = True,
) -> Mapping[str, VariantSearchResult]:
    clean_rgb = pil_to_float_rgb(clean_image)
    encoded_strengths = {
        vanilla_strength,
        *tuple(redistribution_strengths),
        *tuple(uniform_strengths),
    }
    encoded_images: Dict[float, tuple[Image.Image, np.ndarray]] = {}
    for strength in sorted(encoded_strengths):
        encoded = tm_wrapper.encode(clean_image, payload_bits, wm_strength=strength)
        encoded_images[strength] = (encoded, pil_to_float_rgb(encoded))

    variants: Dict[str, VariantSearchResult] = {}

    vanilla_image, _ = encoded_images[vanilla_strength]
    vanilla_candidate = _candidate_from_image(
        clean_rgb=clean_rgb,
        candidate_img=vanilla_image,
        soft_roi=soft_roi,
        tm_wrapper=tm_wrapper,
        variant="vanilla",
        payload_bits=payload_bits,
        beta=1.0,
        wm_strength=vanilla_strength,
        include_ssim=include_candidate_ssim,
    )
    variants["vanilla"] = VariantSearchResult(selected=vanilla_candidate, candidates=[vanilla_candidate])

    uniform_candidates: List[CandidateResult] = []
    for strength in uniform_strengths:
        uniform_image, _ = encoded_images[strength]
        uniform_candidates.append(
            _candidate_from_image(
                clean_rgb=clean_rgb,
                candidate_img=uniform_image,
                soft_roi=soft_roi,
                tm_wrapper=tm_wrapper,
                variant="uniform_weakening",
                payload_bits=payload_bits,
                beta=1.0,
                wm_strength=strength,
                include_ssim=include_candidate_ssim,
            )
        )
    variants["uniform_weakening"] = VariantSearchResult(
        selected=_select_best_candidate(uniform_candidates, payload_bits),
        candidates=uniform_candidates,
    )

    plain_candidates: List[CandidateResult] = []
    ours_candidates: List[CandidateResult] = []
    for strength in redistribution_strengths:
        _, base_rgb = encoded_images[strength]
        for beta in betas:
            plain_rgb = _plain_mask_scale_residual(clean_rgb, base_rgb, soft_roi, beta=beta)
            plain_candidates.append(
                _candidate_from_array(
                    clean_rgb=clean_rgb,
                    candidate_rgb=plain_rgb,
                    soft_roi=soft_roi,
                    tm_wrapper=tm_wrapper,
                    variant="plain_mask_scaling",
                    payload_bits=payload_bits,
                    beta=beta,
                    wm_strength=strength,
                    include_ssim=include_candidate_ssim,
                )
            )

            ours_rgb = _redistribute_residual(clean_rgb, base_rgb, soft_roi, beta=beta)
            ours_candidates.append(
                _candidate_from_array(
                    clean_rgb=clean_rgb,
                    candidate_rgb=ours_rgb,
                    soft_roi=soft_roi,
                    tm_wrapper=tm_wrapper,
                    variant="ours",
                    payload_bits=payload_bits,
                    beta=beta,
                    wm_strength=strength,
                    include_ssim=include_candidate_ssim,
                )
            )

    variants["plain_mask_scaling"] = VariantSearchResult(
        selected=_select_best_candidate(plain_candidates, payload_bits),
        candidates=plain_candidates,
    )
    variants["ours"] = VariantSearchResult(
        selected=_select_best_candidate(ours_candidates, payload_bits),
        candidates=ours_candidates,
    )
    return variants


def search_lcdp_candidates(
    clean_image: Image.Image,
    soft_roi: np.ndarray,
    tm_wrapper,
    payload_bits: str,
    betas: Iterable[float] = (0.3, 0.5, 0.7),
    strengths: Iterable[float] = (0.8, 1.0),
    bg_gains: Iterable[float] = (1.0, 1.1),
    residual_caps: Iterable[float] = (0.75, 1.5),
    texture_gains: Iterable[float] = (0.0, 1.0),
    safe_bg_thresholds: Iterable[float] = (0.0,),
    boundary_gains: Iterable[float] = (0.0,),
    include_candidate_ssim: bool = True,
) -> List[CandidateResult]:
    clean_rgb = pil_to_float_rgb(clean_image)
    safe_bg_threshold_values = tuple(safe_bg_thresholds) or (0.0,)
    boundary_gain_values = tuple(boundary_gains) or (0.0,)
    encoded_images: Dict[float, np.ndarray] = {}
    for strength in sorted(set(strengths)):
        encoded = tm_wrapper.encode(clean_image, payload_bits, wm_strength=strength)
        encoded_images[strength] = pil_to_float_rgb(encoded)

    candidates: List[CandidateResult] = []
    for strength in strengths:
        base_rgb = encoded_images[strength]
        for beta in betas:
            for bg_gain in bg_gains:
                for residual_cap in residual_caps:
                    for texture_gain in texture_gains:
                        for safe_bg_threshold in safe_bg_threshold_values:
                            active_boundary_gains = (0.0,) if safe_bg_threshold <= 0 else boundary_gain_values
                            for boundary_gain in active_boundary_gains:
                                projected = _lcdp_project_residual(
                                    clean_rgb,
                                    base_rgb,
                                    soft_roi,
                                    beta=beta,
                                    bg_gain=bg_gain,
                                    residual_cap=residual_cap,
                                    texture_gain=texture_gain,
                                    safe_bg_threshold=safe_bg_threshold,
                                    boundary_gain=boundary_gain,
                                )
                                candidates.append(
                                    _candidate_from_array(
                                        clean_rgb=clean_rgb,
                                        candidate_rgb=projected,
                                        soft_roi=soft_roi,
                                        tm_wrapper=tm_wrapper,
                                        variant="lcdp_search",
                                        payload_bits=payload_bits,
                                        beta=beta,
                                        wm_strength=strength,
                                        params={
                                            "bg_gain": bg_gain,
                                            "residual_cap": residual_cap,
                                            "texture_gain": texture_gain,
                                            "safe_bg_threshold": safe_bg_threshold,
                                            "boundary_gain": boundary_gain,
                                        },
                                        include_ssim=include_candidate_ssim,
                                    )
                                )
    return candidates


def search_best_candidate(
    clean_image: Image.Image,
    soft_roi: np.ndarray,
    tm_wrapper,
    payload_bits: str,
    betas: Iterable[float] = (0.0, 0.1, 0.2, 0.4, 0.6),
    strengths: Iterable[float] = (0.8, 1.0),
) -> tuple[Image.Image, Image.Image, List[CandidateResult]]:
    controls = search_control_variants(
        clean_image=clean_image,
        soft_roi=soft_roi,
        tm_wrapper=tm_wrapper,
        payload_bits=payload_bits,
        betas=betas,
        redistribution_strengths=strengths,
        uniform_strengths=tuple(strength for strength in strengths if strength < 1.0) or (0.8,),
        vanilla_strength=1.0,
    )
    baseline = controls["vanilla"].selected.image
    ours = controls["ours"].selected.image
    candidates = controls["ours"].candidates
    return baseline, ours, candidates
