from __future__ import annotations

from io import BytesIO
from typing import Callable, Dict

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from PIL import ImageOps


def jpeg_compress(image: Image.Image, quality: int) -> Image.Image:
    buf = BytesIO()
    image.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def gaussian_blur(image: Image.Image, radius: float) -> Image.Image:
    return image.filter(ImageFilter.GaussianBlur(radius=radius))


def resize_restore(image: Image.Image, scale: float) -> Image.Image:
    w, h = image.size
    small = image.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.BILINEAR)
    return small.resize((w, h), Image.Resampling.BILINEAR)


def center_crop_restore(image: Image.Image, fraction: float) -> Image.Image:
    w, h = image.size
    nw = max(1, int(w * fraction))
    nh = max(1, int(h * fraction))
    left = (w - nw) // 2
    top = (h - nh) // 2
    cropped = image.crop((left, top, left + nw, top + nh))
    return cropped.resize((w, h), Image.Resampling.BILINEAR)


def brightness_adjust(image: Image.Image, factor: float) -> Image.Image:
    return ImageEnhance.Brightness(image).enhance(factor)


def contrast_adjust(image: Image.Image, factor: float) -> Image.Image:
    return ImageEnhance.Contrast(image).enhance(factor)


def rotate_restore(image: Image.Image, degrees: float) -> Image.Image:
    return image.rotate(degrees, resample=Image.Resampling.BILINEAR, expand=False, fillcolor=(0, 0, 0)).convert("RGB")


def histogram_equalization(image: Image.Image) -> Image.Image:
    return ImageOps.equalize(image.convert("RGB"))


def add_gaussian_noise(image: Image.Image, sigma: float) -> Image.Image:
    arr = np.asarray(image, dtype=np.float32)
    noise = np.random.default_rng(0).normal(0.0, sigma, size=arr.shape)
    arr = np.clip(arr + noise, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def default_attack_suite() -> Dict[str, Callable[[Image.Image], Image.Image]]:
    return {
        "jpeg90": lambda img: jpeg_compress(img, 90),
        "jpeg85": lambda img: jpeg_compress(img, 85),
        "jpeg80": lambda img: jpeg_compress(img, 80),
        "jpeg70": lambda img: jpeg_compress(img, 70),
        "jpeg60": lambda img: jpeg_compress(img, 60),
        "jpeg50": lambda img: jpeg_compress(img, 50),
        "jpeg40": lambda img: jpeg_compress(img, 40),
        "jpeg30": lambda img: jpeg_compress(img, 30),
        "jpeg20": lambda img: jpeg_compress(img, 20),
        "blur1": lambda img: gaussian_blur(img, 1.0),
        "blur1p5": lambda img: gaussian_blur(img, 1.5),
        "resize75": lambda img: resize_restore(img, 0.75),
        "resize50": lambda img: resize_restore(img, 0.50),
        "crop95": lambda img: center_crop_restore(img, 0.95),
        "crop90": lambda img: center_crop_restore(img, 0.9),
        "bright110": lambda img: brightness_adjust(img, 1.10),
        "contrast90": lambda img: contrast_adjust(img, 0.90),
        "contrast110": lambda img: contrast_adjust(img, 1.10),
        "rotation5": lambda img: rotate_restore(img, 5.0),
        "rotation-5": lambda img: rotate_restore(img, -5.0),
        "hist_eq": histogram_equalization,
        "noise4": lambda img: add_gaussian_noise(img, 4.0),
        "noise8": lambda img: add_gaussian_noise(img, 8.0),
    }
