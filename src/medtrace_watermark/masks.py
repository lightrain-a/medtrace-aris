from __future__ import annotations

import cv2
import numpy as np


def mask_to_float(mask: np.ndarray) -> np.ndarray:
    if mask.ndim == 3:
        mask = mask[..., 0]
    mask = mask.astype(np.float32)
    if mask.max() > 1.0:
        mask = mask / 255.0
    return np.clip(mask, 0.0, 1.0)


def synthetic_ellipse_mask(shape: tuple[int, int]) -> np.ndarray:
    height, width = shape
    yy, xx = np.mgrid[:height, :width]
    cy = height * 0.5
    cx = width * 0.52
    ry = max(height * 0.22, 8.0)
    rx = max(width * 0.18, 8.0)
    norm = ((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2
    return (norm <= 1.0).astype(np.float32)


def build_soft_roi_mask(
    lesion_mask: np.ndarray,
    dilation_px: int = 8,
    blur_sigma: float = 5.0,
) -> np.ndarray:
    base = mask_to_float(lesion_mask)
    if dilation_px > 0:
        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE,
            (2 * dilation_px + 1, 2 * dilation_px + 1),
        )
        base = cv2.dilate((base > 0.5).astype(np.uint8), kernel).astype(np.float32)
    if blur_sigma > 0:
        base = cv2.GaussianBlur(base, (0, 0), blur_sigma)
    if base.max() > 0:
        base = base / base.max()
    return np.clip(base, 0.0, 1.0)
