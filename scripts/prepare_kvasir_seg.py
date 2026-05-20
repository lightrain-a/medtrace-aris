#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare Kvasir-SEG for MedTrace external modality validation.")
    parser.add_argument("--zip-path", default="data/Kvasir-SEG/kvasir-seg.zip")
    parser.add_argument("--output-root", default="/home/hdd/yutong/data/medtrace-aris/kvasir_seg")
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--force", action="store_true")
    return parser


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def resized_size(width: int, height: int, max_side: int) -> tuple[int, int]:
    if max_side <= 0 or max(width, height) <= max_side:
        return width, height
    scale = max_side / float(max(width, height))
    return max(1, int(round(width * scale))), max(1, int(round(height * scale)))


def mask_ratio(mask: Image.Image) -> float:
    arr = np.asarray(mask.convert("L"))
    return float((arr > 127).mean())


def write_split(ids: list[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(ids) + "\n", encoding="utf-8")


def main() -> None:
    args = build_parser().parse_args()
    zip_path = Path(args.zip_path)
    out_root = Path(args.output_root)
    if not zip_path.exists():
        raise FileNotFoundError(zip_path)
    if out_root.exists() and args.force:
        shutil.rmtree(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    extract_root = out_root / "_raw_extract"
    if not extract_root.exists():
        extract_root.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path) as zf:
            bad = zf.testzip()
            if bad:
                raise RuntimeError(f"Bad zip entry: {bad}")
            zf.extractall(extract_root)
    raw_root = extract_root / "Kvasir-SEG"
    raw_images = raw_root / "images"
    raw_masks = raw_root / "masks"
    if not raw_images.exists() or not raw_masks.exists():
        raise FileNotFoundError(f"Expected {raw_images} and {raw_masks}")
    image_out = out_root / "images"
    mask_out = out_root / "masks"
    image_out.mkdir(parents=True, exist_ok=True)
    mask_out.mkdir(parents=True, exist_ok=True)
    image_files = sorted(path for path in raw_images.iterdir() if path.is_file())
    rows: list[dict[str, object]] = []
    for image_path in image_files:
        mask_path = raw_masks / image_path.name
        if not mask_path.exists():
            raise FileNotFoundError(f"Missing mask for {image_path.name}: {mask_path}")
        image_id = image_path.stem
        image = Image.open(image_path).convert("RGB")
        mask = Image.open(mask_path).convert("L")
        original_width, original_height = image.size
        if mask.size != image.size:
            mask = mask.resize(image.size, Image.Resampling.NEAREST)
        original_ratio = mask_ratio(mask)
        new_w, new_h = resized_size(original_width, original_height, args.max_side)
        if (new_w, new_h) != image.size:
            image_resized = image.resize((new_w, new_h), Image.Resampling.LANCZOS)
            mask_resized = mask.resize((new_w, new_h), Image.Resampling.NEAREST)
        else:
            image_resized = image
            mask_resized = mask
        mask_arr = (np.asarray(mask_resized, dtype=np.uint8) > 127).astype(np.uint8) * 255
        resized_ratio = float((mask_arr > 0).mean())
        if resized_ratio <= 0:
            raise ValueError(f"Empty resized mask for {image_id}")
        image_dst = image_out / f"{image_id}.jpg"
        mask_dst = mask_out / f"{image_id}.png"
        image_resized.save(image_dst, quality=95)
        Image.fromarray(mask_arr, mode="L").save(mask_dst)
        rows.append(
            {
                "image_id": image_id,
                "image_path": str(image_dst),
                "mask_path": str(mask_dst),
                "original_width": original_width,
                "original_height": original_height,
                "resized_width": new_w,
                "resized_height": new_h,
                "original_mask_area_ratio": original_ratio,
                "resized_mask_area_ratio": resized_ratio,
            }
        )
    if len(rows) != 1000:
        raise RuntimeError(f"Expected 1000 Kvasir image/mask pairs, found {len(rows)}")
    manifest = out_root / "dataset_manifest.csv"
    with manifest.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    ids = [str(row["image_id"]) for row in rows]
    split_root = out_root / "splits"
    write_split(ids[:1], split_root / "smoke1.txt")
    write_split(ids[:5], split_root / "smoke5.txt")
    write_split(ids[:300], split_root / "kvasir300.txt")
    write_split(ids[:1000], split_root / "kvasir1000.txt")
    (out_root / "source_info.txt").write_text(
        f"source=local_zip\nzip_path={zip_path.resolve()}\nzip_sha256={sha256(zip_path)}\n"
        f"entries={len(rows)}\nmax_side={args.max_side}\n",
        encoding="utf-8",
    )
    print(f"Prepared {len(rows)} Kvasir-SEG samples at {out_root}")
    print(f"Manifest: {manifest}")


if __name__ == "__main__":
    main()
