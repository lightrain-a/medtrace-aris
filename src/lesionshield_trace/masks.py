from __future__ import annotations

import numpy as np
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter


def soft_roi_map(mask: np.ndarray, dilation_iters: int = 8, blur_sigma: float = 3.0) -> np.ndarray:
    lesion = mask > 0.5
    if lesion.sum() == 0:
        return np.zeros_like(mask, dtype=np.float32)

    expanded = binary_dilation(lesion, iterations=dilation_iters)
    dist_inside = distance_transform_edt(lesion)
    dist_outside = distance_transform_edt(~lesion)

    soft = np.zeros_like(mask, dtype=np.float32)
    soft[lesion] = 1.0

    ring = expanded & (~lesion)
    if ring.any():
        ring_scale = max(float(dist_outside[ring].max()), 1.0)
        soft[ring] = np.clip(1.0 - dist_outside[ring] / ring_scale, 0.0, 1.0)

    soft = gaussian_filter(soft, sigma=blur_sigma)
    if soft.max() > 0:
        soft /= float(soft.max())
    return soft.astype(np.float32)

