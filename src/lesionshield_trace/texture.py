from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter, sobel


def texture_map(image_rgb: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    gray = image_rgb.mean(axis=2)
    smoothed = gaussian_filter(gray, sigma=sigma)
    gx = sobel(smoothed, axis=0)
    gy = sobel(smoothed, axis=1)
    mag = np.hypot(gx, gy).astype(np.float32)
    mag -= mag.min()
    denom = float(mag.max())
    if denom > 0:
        mag /= denom
    return mag


def normalized_background_allocator(image_rgb: np.ndarray, soft_roi: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    tex = texture_map(image_rgb)
    alloc = (1.0 - soft_roi) * tex
    alloc += (1.0 - soft_roi) * eps
    denom = float(alloc.sum())
    if denom <= 0:
        bg = (1.0 - soft_roi).astype(np.float32)
        bg_sum = float(bg.sum())
        return bg / max(bg_sum, eps)
    return (alloc / denom).astype(np.float32)

