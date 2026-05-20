from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
from PIL import Image


def load_rgb_image(path: str | Path) -> Image.Image:
    return Image.open(path).convert("RGB")


def load_mask_array(path: str | Path) -> np.ndarray:
    mask = Image.open(path).convert("L")
    arr = np.asarray(mask, dtype=np.float32) / 255.0
    return (arr > 0.5).astype(np.float32)


def save_image(image: Image.Image, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)


def pil_to_float_rgb(image: Image.Image) -> np.ndarray:
    return np.asarray(image, dtype=np.float32)


def float_rgb_to_pil(array: np.ndarray) -> Image.Image:
    clipped = np.clip(array, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(clipped, mode="RGB")


def ensure_same_hw(image: np.ndarray, mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    if image.shape[:2] != mask.shape[:2]:
        raise ValueError(f"Image shape {image.shape[:2]} and mask shape {mask.shape[:2]} do not match")
    return image, mask

