from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Iterable

import cv2
import numpy as np
from PIL import Image

from .masks import build_soft_roi_mask, mask_to_float
from .metrics import masked_mse, mse, psnr, residual_energy_fraction, ssim_rgb


@dataclass
class LesionShieldConfig:
    beta_grid: tuple[float, ...] = (0.0, 0.1, 0.2, 0.4, 0.6)
    texture_gain_cap: float = 1.5
    dilation_px: int = 8
    blur_sigma: float = 5.0
    roi_weight: float = 1.0
    global_weight: float = 0.15


@dataclass
class LesionShieldResult:
    baseline_image: np.ndarray
    protected_image: np.ndarray
    chosen_beta: float
    baseline_decode_present: bool
    protected_decode_present: bool
    baseline_secret: str
    protected_secret: str
    metrics: dict[str, float]


def generate_payload(length: int, seed: int = 1234) -> str:
    rng = random.Random(seed)
    return "".join(rng.choice(["0", "1"]) for _ in range(length))


def pil_to_rgb_array(image: Image.Image) -> np.ndarray:
    return np.asarray(image.convert("RGB")).astype(np.uint8)


def rgb_array_to_pil(image: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(image, 0, 255).astype(np.uint8), mode="RGB")


def build_texture_map(image_rgb: np.ndarray, soft_mask: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    grad_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    grad_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    magnitude = np.sqrt(grad_x * grad_x + grad_y * grad_y)
    magnitude = cv2.GaussianBlur(magnitude, (0, 0), 1.0)
    background = (1.0 - soft_mask) * (magnitude + 1e-4)
    denom = float(background.sum())
    if denom <= 0:
        background = 1.0 - soft_mask
        denom = float(background.sum())
    if denom <= 0:
        background = np.ones_like(soft_mask, dtype=np.float32)
        denom = float(background.sum())
    background = background / denom
    return background.astype(np.float32)


def texture_guided_reallocate(
    original_rgb: np.ndarray,
    baseline_rgb: np.ndarray,
    lesion_mask: np.ndarray,
    beta: float,
    texture_gain_cap: float,
    dilation_px: int,
    blur_sigma: float,
) -> tuple[np.ndarray, np.ndarray]:
    original = original_rgb.astype(np.float32)
    baseline = baseline_rgb.astype(np.float32)
    residual = baseline - original
    soft_mask = build_soft_roi_mask(lesion_mask, dilation_px=dilation_px, blur_sigma=blur_sigma)
    soft_mask_3 = soft_mask[..., None]
    texture_map = build_texture_map(original_rgb, soft_mask)
    texture_map_3 = texture_map[..., None]

    bg_residual = (1.0 - soft_mask_3) * residual
    roi_residual = soft_mask_3 * residual

    removed_energy = float(np.abs((1.0 - beta) * roi_residual).sum())
    denom = float((np.abs(bg_residual) * texture_map_3).sum())
    alpha = 0.0 if denom <= 0 else min(texture_gain_cap, removed_energy / max(denom, 1e-6))
    bg_scale = 1.0 + alpha * texture_map_3

    protected_residual = beta * roi_residual + bg_scale * bg_residual
    protected = np.clip(original + protected_residual, 0, 255).astype(np.uint8)
    return protected, residual


def score_candidate(
    original_rgb: np.ndarray,
    candidate_rgb: np.ndarray,
    lesion_mask: np.ndarray,
    roi_weight: float,
    global_weight: float,
) -> float:
    mask = mask_to_float(lesion_mask)
    return roi_weight * masked_mse(candidate_rgb, original_rgb, mask) + global_weight * mse(
        candidate_rgb,
        original_rgb,
    )


def iter_beta_candidates(beta_grid: Iterable[float]) -> Iterable[float]:
    for beta in beta_grid:
        yield float(beta)


def run_lesion_shield(
    trustmark_model,
    cover_image: Image.Image,
    lesion_mask: np.ndarray,
    payload: str,
    config: LesionShieldConfig | None = None,
) -> LesionShieldResult:
    config = config or LesionShieldConfig()

    baseline_pil = trustmark_model.encode(cover_image.convert("RGB"), payload, MODE="binary")
    baseline_rgb = pil_to_rgb_array(baseline_pil)
    original_rgb = pil_to_rgb_array(cover_image)
    mask = mask_to_float(lesion_mask)

    baseline_secret, baseline_present, _ = trustmark_model.decode(
        baseline_pil.convert("RGB"),
        MODE="binary",
        DETECTFIRST=False,
        ROTATION=False,
    )

    best_rgb = baseline_rgb
    best_beta = 1.0
    best_score = score_candidate(
        original_rgb,
        baseline_rgb,
        mask,
        config.roi_weight,
        config.global_weight,
    )
    best_present = baseline_present
    best_secret = baseline_secret
    baseline_matches = baseline_present and baseline_secret == payload

    for beta in iter_beta_candidates(config.beta_grid):
        candidate_rgb, residual = texture_guided_reallocate(
            original_rgb=original_rgb,
            baseline_rgb=baseline_rgb,
            lesion_mask=mask,
            beta=beta,
            texture_gain_cap=config.texture_gain_cap,
            dilation_px=config.dilation_px,
            blur_sigma=config.blur_sigma,
        )
        candidate_pil = rgb_array_to_pil(candidate_rgb)
        secret, present, _ = trustmark_model.decode(
            candidate_pil,
            MODE="binary",
            DETECTFIRST=False,
            ROTATION=False,
        )
        matches = present and secret == payload
        if not matches and baseline_matches:
            continue
        candidate_score = score_candidate(
            original_rgb,
            candidate_rgb,
            mask,
            config.roi_weight,
            config.global_weight,
        )
        if candidate_score < best_score:
            best_score = candidate_score
            best_rgb = candidate_rgb
            best_beta = beta
            best_present = present
            best_secret = secret

    protected_residual = best_rgb.astype(np.float32) - original_rgb.astype(np.float32)
    baseline_residual = baseline_rgb.astype(np.float32) - original_rgb.astype(np.float32)

    metrics = {
        "baseline_psnr": psnr(original_rgb, baseline_rgb),
        "protected_psnr": psnr(original_rgb, best_rgb),
        "baseline_ssim": ssim_rgb(original_rgb, baseline_rgb),
        "protected_ssim": ssim_rgb(original_rgb, best_rgb),
        "baseline_mse": mse(baseline_rgb, original_rgb),
        "protected_mse": mse(best_rgb, original_rgb),
        "baseline_roi_mse": masked_mse(baseline_rgb, original_rgb, mask),
        "protected_roi_mse": masked_mse(best_rgb, original_rgb, mask),
        "baseline_bg_mse": masked_mse(baseline_rgb, original_rgb, 1.0 - mask),
        "protected_bg_mse": masked_mse(best_rgb, original_rgb, 1.0 - mask),
        "baseline_roi_energy_fraction": residual_energy_fraction(baseline_residual, mask),
        "protected_roi_energy_fraction": residual_energy_fraction(protected_residual, mask),
    }

    return LesionShieldResult(
        baseline_image=baseline_rgb,
        protected_image=best_rgb,
        chosen_beta=best_beta,
        baseline_decode_present=baseline_present,
        protected_decode_present=best_present,
        baseline_secret=baseline_secret,
        protected_secret=best_secret,
        metrics=metrics,
    )
