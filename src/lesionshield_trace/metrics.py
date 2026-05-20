from __future__ import annotations

import math
from typing import Dict

import numpy as np
from skimage.metrics import structural_similarity


def mse(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2))


def psnr(a: np.ndarray, b: np.ndarray, peak: float = 255.0) -> float:
    err = mse(a, b)
    if err <= 0:
        return float("inf")
    return 20.0 * math.log10(peak) - 10.0 * math.log10(err)


def ssim_rgb(a: np.ndarray, b: np.ndarray) -> float:
    return float(structural_similarity(a, b, channel_axis=2, data_range=255))


def masked_mse(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    diff = ((a.astype(np.float32) - b.astype(np.float32)) ** 2).mean(axis=2)
    weight = mask.astype(np.float32)
    denom = float(weight.sum())
    if denom <= 0:
        return 0.0
    return float((diff * weight).sum() / denom)


def residual_energy_fraction(original: np.ndarray, watermarked: np.ndarray, mask: np.ndarray) -> float:
    residual = np.abs(watermarked.astype(np.float32) - original.astype(np.float32)).mean(axis=2)
    total = float(residual.sum())
    if total <= 0:
        return 0.0
    return float((residual * mask.astype(np.float32)).sum() / total)


def residual_energy(original: np.ndarray, watermarked: np.ndarray, mask: np.ndarray) -> float:
    residual = np.abs(watermarked.astype(np.float32) - original.astype(np.float32)).mean(axis=2)
    return float((residual * mask.astype(np.float32)).sum())


def protected_distortion_ratio(original: np.ndarray, watermarked: np.ndarray, mask: np.ndarray) -> float:
    return residual_energy_fraction(original, watermarked, mask)


def paired_metrics(
    clean: np.ndarray,
    watermarked: np.ndarray,
    soft_roi: np.ndarray,
    include_ssim: bool = True,
) -> Dict[str, float]:
    hard_roi = (soft_roi > 0.5).astype(np.float32)
    hard_bg = 1.0 - hard_roi
    global_mse_value = mse(clean, watermarked)
    return {
        "global_mse": global_mse_value,
        "psnr": psnr(clean, watermarked),
        "ssim": ssim_rgb(clean, watermarked) if include_ssim else float("nan"),
        "roi_mse": masked_mse(clean, watermarked, hard_roi),
        "bg_mse": masked_mse(clean, watermarked, hard_bg),
        "roi_energy_fraction": residual_energy_fraction(clean, watermarked, hard_roi),
        "pdr": protected_distortion_ratio(clean, watermarked, hard_roi),
        "roi_residual_energy": residual_energy(clean, watermarked, hard_roi),
        "non_roi_residual_energy": residual_energy(clean, watermarked, hard_bg),
    }
