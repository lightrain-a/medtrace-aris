from __future__ import annotations

from dataclasses import dataclass
import csv
from pathlib import Path
from typing import Iterable, List


@dataclass(frozen=True)
class IsicSample:
    image_id: str
    image_path: Path
    mask_path: Path


def _read_split_ids(split_path: str | Path) -> List[str]:
    ids: List[str] = []
    with open(split_path, "r", encoding="utf-8") as handle:
        for line in handle:
            image_id = line.strip()
            if image_id:
                ids.append(image_id)
    return ids


def resolve_isic_sample(
    data_root: str | Path,
    image_id: str,
    image_subdir: str = "images",
    mask_subdir: str = "masks",
) -> IsicSample:
    root = Path(data_root)
    image_path = root / image_subdir / f"{image_id}.jpg"
    mask_path = root / mask_subdir / f"{image_id}_segmentation.png"
    if not image_path.exists():
        raise FileNotFoundError(f"Missing image for {image_id}: {image_path}")
    if not mask_path.exists():
        raise FileNotFoundError(f"Missing mask for {image_id}: {mask_path}")
    return IsicSample(image_id=image_id, image_path=image_path, mask_path=mask_path)


def load_isic_split(
    data_root: str | Path,
    split_path: str | Path,
    image_subdir: str = "images",
    mask_subdir: str = "masks",
) -> List[IsicSample]:
    return [
        resolve_isic_sample(data_root, image_id, image_subdir=image_subdir, mask_subdir=mask_subdir)
        for image_id in _read_split_ids(split_path)
    ]


def iter_isic_samples(
    data_root: str | Path,
    split_path: str | Path,
    image_subdir: str = "images",
    mask_subdir: str = "masks",
) -> Iterable[IsicSample]:
    for image_id in _read_split_ids(split_path):
        yield resolve_isic_sample(data_root, image_id, image_subdir=image_subdir, mask_subdir=mask_subdir)


def iter_manifest_samples(
    data_root: str | Path,
    split_path: str | Path,
    manifest_path: str | Path | None = None,
) -> Iterable[IsicSample]:
    root = Path(data_root)
    manifest = Path(manifest_path) if manifest_path is not None else root / "dataset_manifest.csv"
    wanted = set(_read_split_ids(split_path))
    with manifest.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_id = {str(row["image_id"]): row for row in rows}
    missing = sorted(wanted.difference(by_id))
    if missing:
        raise FileNotFoundError(f"Missing manifest rows for ids: {missing[:5]}")
    for image_id in _read_split_ids(split_path):
        row = by_id[image_id]
        image_path = Path(row["image_path"])
        mask_path = Path(row["mask_path"])
        if not image_path.is_absolute():
            image_path = root / image_path
        if not mask_path.is_absolute():
            mask_path = root / mask_path
        if not image_path.exists():
            raise FileNotFoundError(f"Missing image for {image_id}: {image_path}")
        if not mask_path.exists():
            raise FileNotFoundError(f"Missing mask for {image_id}: {mask_path}")
        yield IsicSample(image_id=image_id, image_path=image_path, mask_path=mask_path)
