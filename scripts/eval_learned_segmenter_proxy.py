#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import random
import statistics
import sys
import time
from typing import Iterable
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageDraw
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, pil_to_float_rgb, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.method import _lcdp_project_residual, _plain_mask_scale_residual, _redistribute_residual
from src.lesionshield_trace.trustmark_adapter import (
    TrustMarkConfig,
    TrustMarkWrapper,
    import_trustmark_from_repo,
    resolve_device,
)


DEFAULT_VARIANTS = ("clean", "vanilla", "plain_mask_scaling", "lcdp_proxy_drop_0.005")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Train a small fixed ISIC lesion segmenter and evaluate selected "
            "validation100 watermark outputs as a learned proxy check."
        )
    )
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/validation100.txt")
    parser.add_argument(
        "--selected-metrics",
        default="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/per_variant_metrics.csv",
    )
    parser.add_argument(
        "--output-dir",
        default="/data/wyt/datasets/medtrace-aris/eval/learned_segmenter_proxy_validation100",
    )
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument(
        "--device",
        default="auto",
        help="Segmenter and TrustMark device. Default `auto` uses CUDA when available; pass `cpu` only for explicit fallback.",
    )
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--trustmark-model-type", default="Q", choices=("B", "C", "P", "Q"))
    parser.add_argument("--trustmark-ecc-mode", default="BCH_5", choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"))
    parser.add_argument("--variants", default=",".join(DEFAULT_VARIANTS))
    parser.add_argument("--max-side", type=int, default=1024)
    parser.add_argument("--segmenter-size", type=int, default=192)
    parser.add_argument("--train-limit", type=int, default=384)
    parser.add_argument("--holdout-frac", type=float, default=0.15)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=20260510)
    parser.add_argument("--audit-limit", type=int, default=8)
    parser.add_argument("--bootstrap-iters", type=int, default=2000)
    parser.add_argument("--force-train", action="store_true")
    parser.add_argument("--resume", action="store_true")
    return parser


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def resize_image_and_mask(image: Image.Image, mask: np.ndarray, max_side: int) -> tuple[Image.Image, np.ndarray]:
    if max_side <= 0:
        return image, mask
    width, height = image.size
    longest = max(width, height)
    if longest <= max_side:
        return image, mask
    scale = max_side / float(longest)
    new_size = (max(1, int(round(width * scale))), max(1, int(round(height * scale))))
    resized_image = image.resize(new_size, Image.Resampling.LANCZOS)
    mask_img = Image.fromarray(mask.astype("uint8") * 255, mode="L")
    resized_mask = mask_img.resize(new_size, Image.Resampling.NEAREST)
    return resized_image, (np.asarray(resized_mask, dtype=np.uint8) > 127)


def mean(values: Iterable[float]) -> float:
    values = list(values)
    return float(statistics.fmean(values)) if values else 0.0


def std(values: Iterable[float]) -> float:
    values = list(values)
    return float(statistics.pstdev(values)) if len(values) > 1 else 0.0


def dice(pred: np.ndarray, target: np.ndarray) -> float:
    pred = pred.astype(bool)
    target = target.astype(bool)
    denom = int(pred.sum() + target.sum())
    if denom == 0:
        return 1.0
    return float(2.0 * np.logical_and(pred, target).sum() / denom)


def jaccard(pred: np.ndarray, target: np.ndarray) -> float:
    pred = pred.astype(bool)
    target = target.astype(bool)
    union = int(np.logical_or(pred, target).sum())
    if union == 0:
        return 1.0
    return float(np.logical_and(pred, target).sum() / union)


def centroid_shift(a: np.ndarray, b: np.ndarray) -> float:
    ay, ax = np.nonzero(a)
    by, bx = np.nonzero(b)
    if len(ax) == 0 or len(bx) == 0:
        return float("nan")
    diag = float(np.hypot(a.shape[0], a.shape[1]))
    return float(np.hypot(float(ax.mean() - bx.mean()), float(ay.mean() - by.mean())) / max(diag, 1.0))


def write_json(payload: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row.keys():
            if key not in seen:
                seen.add(key)
                fieldnames.append(key)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def read_csv_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def coerce_loaded_rows(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        converted = dict(row)
        for key, value in list(converted.items()):
            if key in {"image_id", "variant"} or value == "":
                continue
            try:
                converted[key] = float(value)
            except (TypeError, ValueError):
                converted[key] = value
        out.append(converted)
    return out


def completed_image_ids(rows: list[dict], variants: tuple[str, ...]) -> set[str]:
    completed: set[str] = set()
    for image_id in {str(row.get("image_id")) for row in rows if row.get("image_id")}:
        image_variants = {str(row.get("variant")) for row in rows if row.get("image_id") == image_id}
        if set(variants).issubset(image_variants):
            completed.add(image_id)
    return completed


def write_progress(
    out_dir: Path,
    status: str,
    processed_images: int,
    total_images: int,
    current_image_id: str,
) -> None:
    payload = {
        "status": status,
        "processed_images": processed_images,
        "total_images": total_images,
        "current_image_id": current_image_id,
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    if total_images:
        payload["fraction_complete"] = processed_images / total_images
    write_json(payload, out_dir / "progress.json")


def mask_to_image(mask: np.ndarray) -> Image.Image:
    return Image.fromarray(mask.astype("uint8") * 255, mode="L")


def save_mask(mask: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mask_to_image(mask).save(path)


def overlay_mask(image: Image.Image, mask: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    alpha = (mask.astype(np.uint8) * 110)
    red = Image.new("RGBA", base.size, (255, 0, 0, 0))
    red.putalpha(Image.fromarray(alpha, mode="L"))
    overlay = Image.alpha_composite(overlay, red)
    Image.alpha_composite(base, overlay).convert("RGB").save(path)


class TinyUNet(nn.Module):
    def __init__(self, base: int = 24) -> None:
        super().__init__()
        self.enc1 = self._block(3, base)
        self.enc2 = self._block(base, base * 2)
        self.enc3 = self._block(base * 2, base * 4)
        self.pool = nn.MaxPool2d(2)
        self.mid = self._block(base * 4, base * 8)
        self.up3 = nn.ConvTranspose2d(base * 8, base * 4, 2, stride=2)
        self.dec3 = self._block(base * 8, base * 4)
        self.up2 = nn.ConvTranspose2d(base * 4, base * 2, 2, stride=2)
        self.dec2 = self._block(base * 4, base * 2)
        self.up1 = nn.ConvTranspose2d(base * 2, base, 2, stride=2)
        self.dec1 = self._block(base * 2, base)
        self.out = nn.Conv2d(base, 1, 1)

    @staticmethod
    def _block(in_ch: int, out_ch: int) -> nn.Sequential:
        return nn.Sequential(
            nn.Conv2d(in_ch, out_ch, 3, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_ch, out_ch, 3, padding=1, bias=False),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool(e1))
        e3 = self.enc3(self.pool(e2))
        mid = self.mid(self.pool(e3))
        d3 = self.up3(mid)
        d3 = self.dec3(torch.cat([d3, e3], dim=1))
        d2 = self.up2(d3)
        d2 = self.dec2(torch.cat([d2, e2], dim=1))
        d1 = self.up1(d2)
        d1 = self.dec1(torch.cat([d1, e1], dim=1))
        return self.out(d1)


class CachedIsicZipDataset(Dataset):
    def __init__(
        self,
        image_zip: Path,
        mask_zip: Path,
        image_ids: list[str],
        size: int,
        augment: bool,
    ) -> None:
        self.size = size
        self.augment = augment
        self.items: list[tuple[np.ndarray, np.ndarray]] = []
        with ZipFile(image_zip) as images, ZipFile(mask_zip) as masks:
            for image_id in image_ids:
                image_name = f"ISIC2018_Task1-2_Training_Input/{image_id}.jpg"
                mask_name = f"ISIC2018_Task1_Training_GroundTruth/{image_id}_segmentation.png"
                with images.open(image_name) as image_handle:
                    image = Image.open(io.BytesIO(image_handle.read())).convert("RGB")
                with masks.open(mask_name) as mask_handle:
                    mask = Image.open(io.BytesIO(mask_handle.read())).convert("L")
                image = image.resize((size, size), Image.Resampling.BILINEAR)
                mask = mask.resize((size, size), Image.Resampling.NEAREST)
                image_arr = np.asarray(image, dtype=np.float32) / 255.0
                mask_arr = (np.asarray(mask, dtype=np.float32) > 127.0).astype(np.float32)
                self.items.append((image_arr, mask_arr))

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, index: int) -> tuple[torch.Tensor, torch.Tensor]:
        image, mask = self.items[index]
        image = np.array(image, copy=True)
        mask = np.array(mask, copy=True)
        if self.augment:
            if random.random() < 0.5:
                image = image[:, ::-1, :]
                mask = mask[:, ::-1]
            if random.random() < 0.5:
                image = image[::-1, :, :]
                mask = mask[::-1, :]
            brightness = random.uniform(0.90, 1.10)
            contrast = random.uniform(0.90, 1.10)
            image = np.clip((image - 0.5) * contrast + 0.5, 0.0, 1.0)
            image = np.clip(image * brightness, 0.0, 1.0)
        image_t = torch.from_numpy(np.ascontiguousarray(image.transpose(2, 0, 1))).float()
        mask_t = torch.from_numpy(np.ascontiguousarray(mask[None, :, :])).float()
        return image_t, mask_t


def list_training_ids(image_zip: Path, mask_zip: Path) -> list[str]:
    with ZipFile(image_zip) as images, ZipFile(mask_zip) as masks:
        image_ids = {
            Path(name).stem
            for name in images.namelist()
            if name.endswith(".jpg") and not name.endswith("ATTRIBUTION.txt")
        }
        mask_ids = {
            Path(name).stem.replace("_segmentation", "")
            for name in masks.namelist()
            if name.endswith("_segmentation.png")
        }
    return sorted(image_ids & mask_ids)


def dice_loss(logits: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    pred = torch.sigmoid(logits)
    inter = (pred * target).sum(dim=(2, 3))
    denom = pred.sum(dim=(2, 3)) + target.sum(dim=(2, 3))
    return 1.0 - ((2.0 * inter + 1.0) / (denom + 1.0)).mean()


@torch.no_grad()
def evaluate_segmenter(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    threshold: float,
) -> dict[str, float]:
    model.eval()
    dices: list[float] = []
    ious: list[float] = []
    for image, mask in loader:
        image = image.to(device)
        prob = torch.sigmoid(model(image)).cpu().numpy()[:, 0]
        target = mask.numpy()[:, 0] > 0.5
        pred = prob >= threshold
        for item_pred, item_target in zip(pred, target):
            dices.append(dice(item_pred, item_target))
            ious.append(jaccard(item_pred, item_target))
    return {"dice": mean(dices), "iou": mean(ious)}


@torch.no_grad()
def choose_threshold(model: nn.Module, loader: DataLoader, device: torch.device) -> tuple[float, dict[str, float]]:
    model.eval()
    probs: list[np.ndarray] = []
    targets: list[np.ndarray] = []
    for image, mask in loader:
        image = image.to(device)
        prob = torch.sigmoid(model(image)).cpu().numpy()[:, 0]
        probs.extend(list(prob))
        targets.extend(list(mask.numpy()[:, 0] > 0.5))
    best_threshold = 0.5
    best_dice = -1.0
    best_iou = -1.0
    for threshold in np.linspace(0.25, 0.75, 11):
        dices = [dice(prob >= threshold, target) for prob, target in zip(probs, targets)]
        ious = [jaccard(prob >= threshold, target) for prob, target in zip(probs, targets)]
        score = mean(dices)
        if score > best_dice:
            best_threshold = float(threshold)
            best_dice = score
            best_iou = mean(ious)
    return best_threshold, {"dice": best_dice, "iou": best_iou}


def train_or_load_segmenter(args: argparse.Namespace, out_dir: Path, device: torch.device) -> tuple[nn.Module, dict]:
    checkpoint_dir = out_dir / "checkpoints"
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    checkpoint_path = checkpoint_dir / (
        f"tiny_unet_train{args.train_limit}_size{args.segmenter_size}_seed{args.seed}.pt"
    )
    model = TinyUNet().to(device)
    if checkpoint_path.exists() and not args.force_train:
        payload = torch.load(checkpoint_path, map_location=device)
        model.load_state_dict(payload["model"])
        model.eval()
        return model, payload["metadata"]

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    if device.type == "cuda":
        torch.cuda.manual_seed_all(args.seed)

    data_root = Path(args.data_root)
    image_zip = data_root / "raw" / "ISIC2018_Task1-2_Training_Input.zip"
    mask_zip = data_root / "raw" / "ISIC2018_Task1_Training_GroundTruth.zip"
    all_ids = list_training_ids(image_zip, mask_zip)
    random.Random(args.seed).shuffle(all_ids)
    selected_ids = all_ids[: args.train_limit]
    holdout_count = max(1, int(round(len(selected_ids) * args.holdout_frac)))
    holdout_ids = selected_ids[:holdout_count]
    train_ids = selected_ids[holdout_count:]
    train_dataset = CachedIsicZipDataset(image_zip, mask_zip, train_ids, args.segmenter_size, augment=True)
    holdout_dataset = CachedIsicZipDataset(image_zip, mask_zip, holdout_ids, args.segmenter_size, augment=False)
    train_loader = DataLoader(train_dataset, batch_size=args.batch_size, shuffle=True, num_workers=0)
    holdout_loader = DataLoader(holdout_dataset, batch_size=args.batch_size, shuffle=False, num_workers=0)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=1e-4)
    loss_history: list[dict[str, float]] = []
    for epoch in range(1, args.epochs + 1):
        model.train()
        losses: list[float] = []
        for image, mask in train_loader:
            image = image.to(device)
            mask = mask.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(image)
            bce = nn.functional.binary_cross_entropy_with_logits(logits, mask)
            loss = bce + dice_loss(logits, mask)
            loss.backward()
            optimizer.step()
            losses.append(float(loss.item()))
        holdout = evaluate_segmenter(model, holdout_loader, device, threshold=0.5)
        record = {
            "epoch": float(epoch),
            "train_loss": mean(losses),
            "holdout_dice_at_0p5": holdout["dice"],
            "holdout_iou_at_0p5": holdout["iou"],
        }
        loss_history.append(record)
        write_json({"status": "training", "epoch": epoch, "loss_history": loss_history}, out_dir / "training_progress.json")
        print(json.dumps(record), flush=True)

    threshold, threshold_metrics = choose_threshold(model, holdout_loader, device)
    metadata = {
        "trained_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "model": "TinyUNet",
        "source_dataset": "ISIC2018 Task 1 training images/masks",
        "train_zip": str(image_zip),
        "mask_zip": str(mask_zip),
        "train_limit": args.train_limit,
        "train_count": len(train_ids),
        "holdout_count": len(holdout_ids),
        "segmenter_size": args.segmenter_size,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.learning_rate,
        "seed": args.seed,
        "threshold": threshold,
        "threshold_holdout_metrics": threshold_metrics,
        "loss_history": loss_history,
        "caveat": "Small project-trained proxy segmenter; not a clinically validated diagnostic model.",
    }
    torch.save({"model": model.state_dict(), "metadata": metadata}, checkpoint_path)
    model.eval()
    return model, metadata


def load_selected_points(path: Path) -> dict[tuple[str, str], dict[str, float]]:
    selected: dict[tuple[str, str], dict[str, float]] = {}
    for row in read_csv_rows(path):
        image_id = str(row["image_id"])
        variant = str(row["variant"])
        selected[(image_id, variant)] = {
            "beta": float(row.get("beta", row.get("chosen_beta", 1.0)) or 1.0),
            "wm_strength": float(row.get("wm_strength", 1.0) or 1.0),
            "bg_gain": float(row.get("bg_gain", 0.0) or 0.0),
            "residual_cap": float(row.get("residual_cap", 0.0) or 0.0),
            "texture_gain": float(row.get("texture_gain", 0.0) or 0.0),
            "safe_bg_threshold": float(row.get("safe_bg_threshold", 0.0) or 0.0),
            "boundary_gain": float(row.get("boundary_gain", 0.0) or 0.0),
        }
    return selected


def regenerate_variant_images(
    image: Image.Image,
    mask: np.ndarray,
    payload: str,
    wrapper: TrustMarkWrapper,
    selected_points: dict[tuple[str, str], dict[str, float]],
    image_id: str,
    variants: tuple[str, ...],
) -> dict[str, Image.Image]:
    clean_rgb = pil_to_float_rgb(image)
    soft = soft_roi_map(mask.astype(np.float32))
    images: dict[str, Image.Image] = {"clean": image}
    encoded_cache: dict[float, np.ndarray] = {}

    for variant in variants:
        if variant == "clean":
            continue
        params = selected_points.get((image_id, variant))
        if params is None:
            raise KeyError(f"Missing selected metrics for {image_id} variant {variant}")
        strength = params["wm_strength"]
        if strength not in encoded_cache:
            encoded_cache[strength] = pil_to_float_rgb(wrapper.encode(image, payload, wm_strength=strength))
        if variant == "vanilla":
            candidate_rgb = encoded_cache[strength]
        elif variant == "plain_mask_scaling":
            candidate_rgb = _plain_mask_scale_residual(clean_rgb, encoded_cache[strength], soft, params["beta"])
        elif variant == "ours":
            candidate_rgb = _redistribute_residual(clean_rgb, encoded_cache[strength], soft, params["beta"])
        elif variant == "lcdp_search" or variant.startswith("lcdp_"):
            candidate_rgb = _lcdp_project_residual(
                clean_rgb,
                encoded_cache[strength],
                soft,
                beta=params["beta"],
                bg_gain=params["bg_gain"],
                residual_cap=params["residual_cap"],
                texture_gain=params["texture_gain"],
                safe_bg_threshold=params["safe_bg_threshold"],
                boundary_gain=params["boundary_gain"],
            )
        else:
            raise ValueError(f"Unsupported selected variant: {variant}")
        images[variant] = Image.fromarray(np.clip(candidate_rgb, 0, 255).astype("uint8"), mode="RGB")
    return images


@torch.no_grad()
def predict_mask(
    model: nn.Module,
    image: Image.Image,
    device: torch.device,
    segmenter_size: int,
    threshold: float,
) -> tuple[np.ndarray, np.ndarray]:
    original_size = image.size
    resized = image.resize((segmenter_size, segmenter_size), Image.Resampling.BILINEAR)
    arr = np.asarray(resized, dtype=np.float32) / 255.0
    tensor = torch.from_numpy(arr.transpose(2, 0, 1)[None]).float().to(device)
    prob_small = torch.sigmoid(model(tensor))[0, 0].cpu().numpy()
    prob_img = Image.fromarray((prob_small * 255.0).clip(0, 255).astype("uint8"), mode="L")
    prob = np.asarray(prob_img.resize(original_size, Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    return prob >= threshold, prob


def summarize(rows: list[dict], primary: str, baseline: str, bootstrap_iters: int, seed: int) -> dict[str, object]:
    variants: dict[str, dict[str, float]] = {}
    for variant in sorted({str(row["variant"]) for row in rows}):
        variant_rows = [row for row in rows if row["variant"] == variant]
        variants[variant] = {
            "num_images": float(len(variant_rows)),
            "gt_iou_mean": mean(float(row["gt_iou"]) for row in variant_rows),
            "gt_iou_std": std(float(row["gt_iou"]) for row in variant_rows),
            "gt_dice_mean": mean(float(row["gt_dice"]) for row in variant_rows),
            "clean_iou_mean": mean(float(row["clean_iou"]) for row in variant_rows),
            "clean_dice_mean": mean(float(row["clean_dice"]) for row in variant_rows),
            "delta_gt_iou_mean": mean(float(row["delta_gt_iou"]) for row in variant_rows),
            "delta_gt_dice_mean": mean(float(row["delta_gt_dice"]) for row in variant_rows),
            "iou_drop_mean": mean(float(row["iou_drop"]) for row in variant_rows),
            "dice_drop_mean": mean(float(row["dice_drop"]) for row in variant_rows),
            "abs_area_delta_vs_clean_mean": mean(float(row["abs_area_delta_vs_clean"]) for row in variant_rows),
            "centroid_shift_vs_clean_mean": mean(
                float(row["centroid_shift_vs_clean"])
                for row in variant_rows
                if not np.isnan(float(row["centroid_shift_vs_clean"]))
            ),
            "failure_rate_iou_drop_gt_0p01": mean(float(row["iou_drop"] > 0.01) for row in variant_rows),
            "failure_rate_iou_drop_gt_0p05": mean(float(row["iou_drop"] > 0.05) for row in variant_rows),
        }

    paired: dict[str, object] = {}
    by_image_variant = {(str(row["image_id"]), str(row["variant"])): row for row in rows}
    image_ids = sorted({str(row["image_id"]) for row in rows})
    paired_rows = [
        (by_image_variant[(image_id, primary)], by_image_variant[(image_id, baseline)])
        for image_id in image_ids
        if (image_id, primary) in by_image_variant and (image_id, baseline) in by_image_variant
    ]
    rng = np.random.default_rng(seed)
    for metric in ("gt_iou", "clean_iou", "delta_gt_iou", "iou_drop", "abs_area_delta_vs_clean"):
        diffs = np.array([float(a[metric]) - float(b[metric]) for a, b in paired_rows], dtype=np.float64)
        item: dict[str, object] = {
            "metric": metric,
            "primary_minus_baseline_mean": float(diffs.mean()) if len(diffs) else 0.0,
            "n": int(len(diffs)),
        }
        if len(diffs) and bootstrap_iters > 0:
            boot = []
            for _ in range(bootstrap_iters):
                idx = rng.integers(0, len(diffs), size=len(diffs))
                boot.append(float(diffs[idx].mean()))
            item["ci95"] = [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]
        paired[metric] = item
    return {
        "num_images": len(image_ids),
        "variants": variants,
        "primary_variant": primary,
        "baseline_variant": baseline,
        "paired_primary_minus_baseline": paired,
    }


def write_markdown(summary: dict[str, object], metadata: dict, out_dir: Path, args: argparse.Namespace) -> None:
    variants = summary["variants"]
    assert isinstance(variants, dict)
    rows = []
    for variant in parse_name_list(args.variants):
        item = variants.get(variant)
        if not isinstance(item, dict):
            continue
        rows.append(
            "| `{}` | {:.4f} | {:.4f} | {:+.4f} | {:.4f} | {:.4f} | {:.4f} |".format(
                variant,
                item["gt_iou_mean"],
                item["gt_dice_mean"],
                item["delta_gt_iou_mean"],
                item["clean_iou_mean"],
                item["iou_drop_mean"],
                item["abs_area_delta_vs_clean_mean"],
            )
        )

    paired = summary["paired_primary_minus_baseline"]
    assert isinstance(paired, dict)
    paired_rows = []
    for metric, item in paired.items():
        assert isinstance(item, dict)
        ci = item.get("ci95", ["n/a", "n/a"])
        if isinstance(ci, list):
            ci_text = "[{:.4f}, {:.4f}]".format(float(ci[0]), float(ci[1]))
        else:
            ci_text = "n/a"
        paired_rows.append(
            "| `{}` | {:+.4f} | {} | {} |".format(
                metric,
                float(item["primary_minus_baseline_mean"]),
                ci_text,
                int(item["n"]),
            )
        )

    text = f"""# Learned Segmenter Proxy Check

**Date**: `{datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")}`
**Output directory**: `{out_dir}`
**Split**: `{args.split}`
**Selected metrics**: `{args.selected_metrics}`

## Purpose

This is the bounded `T037` check requested after the validation100 review. It trains a small frozen U-Net-style lesion segmenter on public ISIC2018 Task 1 training masks, then evaluates regenerated validation100 selected outputs. It is a learned proxy sanity check, not a clinical diagnostic model.

## Fixed Segmenter

- Architecture: `TinyUNet`
- Training source: `ISIC2018 Task 1 training images/masks`
- Training images used: `{metadata.get("train_count")}`
- Internal holdout images: `{metadata.get("holdout_count")}`
- Segmenter input size: `{metadata.get("segmenter_size")}`
- Epochs: `{metadata.get("epochs")}`
- Frozen threshold: `{metadata.get("threshold"):.3f}`
- Internal holdout Dice/IoU at selected threshold: `{metadata.get("threshold_holdout_metrics", {}).get("dice", 0.0):.4f}` / `{metadata.get("threshold_holdout_metrics", {}).get("iou", 0.0):.4f}`

## Validation100 Summary

| Variant | GT IoU | GT Dice | Delta GT IoU | IoU vs Clean Prediction | IoU Drop | Abs Area Delta |
|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## Primary Paired Comparison

Primary variant: `{summary["primary_variant"]}`. Baseline: `{summary["baseline_variant"]}`.

| Metric | Primary - Baseline Mean | Bootstrap 95% CI | N |
|---|---:|---:|---:|
{chr(10).join(paired_rows)}

## Interpretation Boundary

This learned proxy can reduce the deterministic-proxy concern only if the primary variant does not show a worse learned-segmenter drift than plain mask scaling. Even then, the paper must keep the validation100 claim conditional: the model is project-trained, small, and not a clinically validated downstream segmenter.

Allowed use: report as an additional frozen learned ISIC segmenter proxy over selected validation100 outputs.

Forbidden use: claim diagnostic preservation, clinical safety, or superiority on real clinical endpoints.

## Artifacts

- `per_variant_learned_segmenter_metrics.csv`
- `summary.json`
- `checkpoints/`
- `audit/` masks and overlays for the first audited images
"""
    with open(out_dir / "diagnostic_proxy_notes.md", "w", encoding="utf-8") as handle:
        handle.write(text)


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    variants = parse_name_list(args.variants)
    if "clean" not in variants:
        raise ValueError("The variants list must include clean.")
    if "plain_mask_scaling" not in variants:
        raise ValueError("The variants list must include plain_mask_scaling for the required baseline.")
    primary = "lcdp_proxy_drop_0.005" if "lcdp_proxy_drop_0.005" in variants else variants[-1]
    baseline = "plain_mask_scaling"

    resolved_device = resolve_device(args.device)
    device = torch.device(resolved_device)
    write_progress(out_dir, "starting", 0, 0, "train_or_load_segmenter")
    model, segmenter_metadata = train_or_load_segmenter(args, out_dir, device)
    threshold = float(segmenter_metadata["threshold"])
    selected_points = load_selected_points(Path(args.selected_metrics))

    tm_module = import_trustmark_from_repo(ROOT / args.trustmark_repo)
    wrapper = TrustMarkWrapper(
        tm_module,
        TrustMarkConfig(
            model_type=args.trustmark_model_type,
            ecc_mode=args.trustmark_ecc_mode,
            device=str(device),
            load_remover=False,
        ),
    )
    payload = wrapper.payload_bits(seed=args.payload_seed)

    rows: list[dict] = []
    if args.resume:
        rows = coerce_loaded_rows(read_csv_rows(out_dir / "per_variant_learned_segmenter_metrics.partial.csv"))
    completed_ids = completed_image_ids(rows, variants)
    samples = list(iter_isic_samples(args.data_root, args.split))
    audit_dir = out_dir / "audit"
    start = time.perf_counter()
    for index, sample in enumerate(samples):
        if sample.image_id in completed_ids:
            print(f"[{index + 1}] {sample.image_id} skipped", flush=True)
            continue
        print(f"[{index + 1}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        gt_mask = load_mask_array(sample.mask_path).astype(bool)
        image, gt_mask = resize_image_and_mask(image, gt_mask, args.max_side)
        variant_images = regenerate_variant_images(
            image,
            gt_mask,
            payload,
            wrapper,
            selected_points,
            sample.image_id,
            variants,
        )
        clean_pred, clean_prob = predict_mask(model, variant_images["clean"], device, args.segmenter_size, threshold)
        clean_gt_iou = jaccard(clean_pred, gt_mask)
        clean_gt_dice = dice(clean_pred, gt_mask)
        clean_area = max(float(clean_pred.mean()), 1e-8)

        if index < args.audit_limit:
            sample_dir = audit_dir / sample.image_id
            save_image(variant_images["clean"], sample_dir / "clean.png")
            save_mask(gt_mask, sample_dir / "gt_mask.png")
            save_mask(clean_pred, sample_dir / "clean_pred.png")
            Image.fromarray((clean_prob * 255.0).clip(0, 255).astype("uint8"), mode="L").save(
                sample_dir / "clean_prob.png"
            )
            overlay_mask(variant_images["clean"], gt_mask, sample_dir / "gt_overlay.png")
            overlay_mask(variant_images["clean"], clean_pred, sample_dir / "clean_pred_overlay.png")

        for variant in variants:
            pred, prob = predict_mask(model, variant_images[variant], device, args.segmenter_size, threshold)
            gt_iou = jaccard(pred, gt_mask)
            gt_dice = dice(pred, gt_mask)
            clean_iou = jaccard(pred, clean_pred)
            clean_dice = dice(pred, clean_pred)
            area = float(pred.mean())
            row = {
                "image_id": sample.image_id,
                "variant": variant,
                "gt_iou": gt_iou,
                "gt_dice": gt_dice,
                "clean_iou": clean_iou,
                "clean_dice": clean_dice,
                "delta_gt_iou": gt_iou - clean_gt_iou,
                "delta_gt_dice": gt_dice - clean_gt_dice,
                "iou_drop": max(clean_gt_iou - gt_iou, 0.0),
                "dice_drop": max(clean_gt_dice - gt_dice, 0.0),
                "prediction_area_ratio": area / clean_area,
                "abs_area_delta_vs_clean": abs(area - clean_area),
                "centroid_shift_vs_clean": centroid_shift(pred, clean_pred),
                "wall_time_s_total": time.perf_counter() - start,
            }
            rows.append(row)
            if index < args.audit_limit:
                sample_dir = audit_dir / sample.image_id
                if variant != "clean":
                    save_image(variant_images[variant], sample_dir / f"{variant}.png")
                save_mask(pred, sample_dir / f"{variant}_pred.png")
                Image.fromarray((prob * 255.0).clip(0, 255).astype("uint8"), mode="L").save(
                    sample_dir / f"{variant}_prob.png"
                )
                overlay_mask(variant_images[variant], pred, sample_dir / f"{variant}_pred_overlay.png")
        write_csv(rows, out_dir / "per_variant_learned_segmenter_metrics.partial.csv")
        write_progress(
            out_dir,
            "running",
            processed_images=len({str(row["image_id"]) for row in rows}),
            total_images=len(samples),
            current_image_id=sample.image_id,
        )

    write_csv(rows, out_dir / "per_variant_learned_segmenter_metrics.csv")
    summary = summarize(rows, primary, baseline, args.bootstrap_iters, args.seed)
    summary.update(
        {
            "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "split": str(args.split),
            "selected_metrics": str(args.selected_metrics),
            "variants_requested": list(variants),
            "max_side": args.max_side,
            "requested_device": args.device,
            "resolved_device": str(device),
            "trustmark_model_type": wrapper.config.model_type,
            "trustmark_ecc_mode": wrapper.config.ecc_mode,
            "segmenter_metadata": segmenter_metadata,
            "payload_prefix": payload[:32],
            "interpretation_flags": {
                "learned_fixed_segmenter_proxy": True,
                "project_trained_small_model": True,
                "not_clinically_validated": True,
                "selected_outputs_regenerated_from_saved_operating_points": True,
            },
        }
    )
    write_json(summary, out_dir / "summary.json")
    write_markdown(summary, segmenter_metadata, out_dir, args)
    write_progress(out_dir, "complete", int(summary["num_images"]), len(samples), "complete")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
