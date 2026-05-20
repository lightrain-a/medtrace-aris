from __future__ import annotations

import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity


def image_to_float(image: np.ndarray) -> np.ndarray:
    return image.astype(np.float32)


def mse(a: np.ndarray, b: np.ndarray) -> float:
    diff = image_to_float(a) - image_to_float(b)
    return float(np.mean(diff * diff))


def masked_mse(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    if mask.ndim == 2:
        mask = mask[..., None]
    diff = image_to_float(a) - image_to_float(b)
    weight = mask.astype(np.float32)
    denom = float(np.sum(weight))
    if denom <= 0:
        return 0.0
    return float(np.sum((diff * diff) * weight) / denom)


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    return float(peak_signal_noise_ratio(a, b, data_range=255))


def ssim_rgb(a: np.ndarray, b: np.ndarray) -> float:
    return float(structural_similarity(a, b, channel_axis=2, data_range=255))


def residual_energy_fraction(residual: np.ndarray, mask: np.ndarray) -> float:
    if mask.ndim == 3:
        mask = mask[..., 0]
    abs_residual = np.abs(residual).mean(axis=2)
    total = float(abs_residual.sum())
    if total <= 0:
        return 0.0
    return float((abs_residual * mask.astype(np.float32)).sum() / total)
