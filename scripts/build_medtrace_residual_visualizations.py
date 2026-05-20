#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


DEFAULT_VARIANTS = (
    "vanilla_trustmark",
    "naive_mask_adaptation",
    "dwt_dct_svd",
    "dwt_dct_svd_mask_adaptation",
    "full_medtrace",
    "full_medtrace_jpeg50_gate",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build residual visualization samples from MedTrace audit outputs.")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--output-dir", default="")
    parser.add_argument("--limit", type=int, default=6)
    parser.add_argument("--variants", default=",".join(DEFAULT_VARIANTS))
    parser.add_argument("--thumb-width", type=int, default=180)
    return parser


def read_image(path: Path, mode: str = "RGB") -> Image.Image:
    return Image.open(path).convert(mode)


def resize_keep(image: Image.Image, width: int) -> Image.Image:
    scale = width / float(image.width)
    height = max(1, int(round(image.height * scale)))
    return image.resize((width, height), Image.Resampling.LANCZOS)


def residual_heatmap(clean: Image.Image, watermarked: Image.Image) -> Image.Image:
    clean_arr = np.asarray(clean.convert("RGB"), dtype=np.float32)
    wm_arr = np.asarray(watermarked.convert("RGB"), dtype=np.float32)
    residual = np.abs(wm_arr - clean_arr).mean(axis=2)
    vmax = float(np.percentile(residual, 99.0))
    if vmax <= 1e-6:
        vmax = 1.0
    norm = np.clip(residual / vmax, 0.0, 1.0)
    r = (255.0 * norm).astype(np.uint8)
    g = (80.0 * (1.0 - np.abs(norm - 0.5) * 2.0)).clip(0, 80).astype(np.uint8)
    b = (255.0 * (1.0 - norm)).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b], axis=2), mode="RGB")


def label_tile(image: Image.Image, label: str, width: int) -> Image.Image:
    image = resize_keep(image, width)
    pad = 24
    tile = Image.new("RGB", (image.width, image.height + pad), "white")
    tile.paste(image, (0, pad))
    draw = ImageDraw.Draw(tile)
    draw.text((4, 5), label[:36], fill=(0, 0, 0), font=ImageFont.load_default())
    return tile


def concat_grid(rows: list[list[Image.Image]]) -> Image.Image:
    if not rows:
        return Image.new("RGB", (1, 1), "white")
    col_widths = [max(row[col].width for row in rows if col < len(row)) for col in range(max(len(row) for row in rows))]
    row_heights = [max(tile.height for tile in row) for row in rows]
    canvas = Image.new("RGB", (sum(col_widths), sum(row_heights)), "white")
    y = 0
    for row, row_h in zip(rows, row_heights):
        x = 0
        for col, tile in enumerate(row):
            canvas.paste(tile, (x, y))
            x += col_widths[col]
        y += row_h
    return canvas


def main() -> None:
    args = build_parser().parse_args()
    run_dir = Path(args.run_dir)
    out_dir = Path(args.output_dir) if args.output_dir else run_dir / "paper_visualizations" / "residual_samples"
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_dirs = [run_dir / "audit"]
    audit_dirs.extend(sorted(path / "audit" for path in run_dir.glob("shard*")))
    audit_dirs = [path for path in audit_dirs if path.exists()]
    if not audit_dirs:
        raise SystemExit(f"missing audit directory under: {run_dir}")
    variants = [item.strip() for item in args.variants.split(",") if item.strip()]
    manifest: list[dict] = []
    sample_dirs: list[Path] = []
    for audit_dir in audit_dirs:
        sample_dirs.extend(path for path in sorted(audit_dir.iterdir()) if path.is_dir())
    sample_dirs = sorted(sample_dirs, key=lambda path: path.name)[: args.limit]
    for sample_dir in sample_dirs:
        clean_path = sample_dir / "clean.png"
        mask_path = sample_dir / "mask.png"
        if not clean_path.exists():
            continue
        clean = read_image(clean_path)
        rows: list[list[Image.Image]] = []
        top = [label_tile(clean, "Original", args.thumb_width)]
        if mask_path.exists():
            top.append(label_tile(read_image(mask_path, mode="L").convert("RGB"), "Protected mask", args.thumb_width))
        rows.append(top)
        for variant in variants:
            image_path = sample_dir / f"{variant}.png"
            if not image_path.exists():
                continue
            watermarked = read_image(image_path)
            heatmap = residual_heatmap(clean, watermarked)
            heatmap_path = out_dir / f"{sample_dir.name}_{variant}_residual.png"
            heatmap.save(heatmap_path)
            rows.append(
                [
                    label_tile(watermarked, variant, args.thumb_width),
                    label_tile(heatmap, f"{variant} residual", args.thumb_width),
                ]
            )
            manifest.append(
                {
                    "image_id": sample_dir.name,
                    "variant": variant,
                    "watermarked_path": str(image_path),
                    "residual_heatmap_path": str(heatmap_path),
                }
            )
        panel = concat_grid(rows)
        panel_path = out_dir / f"{sample_dir.name}_residual_panel.png"
        panel.save(panel_path)
    with (out_dir / "residual_visualization_manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["image_id", "variant", "watermarked_path", "residual_heatmap_path"])
        writer.writeheader()
        writer.writerows(manifest)
    print(out_dir)


if __name__ == "__main__":
    main()
