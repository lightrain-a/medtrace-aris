#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys
from typing import Callable

import cv2
import numpy as np
from PIL import Image
from skimage import filters

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import float_rgb_to_pil, load_mask_array, load_rgb_image, pil_to_float_rgb, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.metrics import paired_metrics
from scripts.eval_lesion_proxy import fixed_lesion_proxy, jaccard


VARIANT_ORDER = ("vanilla_dwt_dct_svd", "plain_mask_scaling", "proxy_aware_mask_scaling")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluate a cheap invisible-watermark DWT-DCT-SVD second post-hoc backbone sanity baseline."
    )
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt")
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8")
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--payload-bytes", type=int, default=8)
    parser.add_argument("--method", default="dwtDctSvd", choices=("dwtDctSvd", "dwtDct"))
    parser.add_argument("--base-scale", type=float, default=36.0)
    parser.add_argument("--plain-betas", default="0.0,0.3,0.5,0.7")
    parser.add_argument("--proxy-scales", default="36,48")
    parser.add_argument("--proxy-betas", default="0.0,0.3,0.5,0.7")
    parser.add_argument("--proxy-bg-gains", default="1.0")
    parser.add_argument(
        "--proxy-residual-caps",
        default="0,6",
        help="Comma-separated per-channel residual caps in pixel units; 0 disables cap.",
    )
    parser.add_argument("--proxy-max-jaccard-drop", type=float, default=0.005)
    parser.add_argument("--hard-attacks", default="jpeg70")
    parser.add_argument("--threshold-mode", choices=("otsu", "li"), default="otsu")
    parser.add_argument("--min-object-frac", type=float, default=0.002)
    parser.add_argument("--max-object-frac", type=float, default=0.85)
    parser.add_argument(
        "--max-side",
        type=int,
        default=1024,
        help="If positive, resize image and mask so the longer side is at most this many pixels before evaluation.",
    )
    parser.add_argument("--audit-limit", type=int, default=4)
    parser.add_argument("--image-subdir", default="images")
    parser.add_argument("--mask-subdir", default="masks")
    parser.add_argument("--resume", action="store_true")
    return parser


def parse_float_list(value: str) -> tuple[float, ...]:
    return tuple(float(item) for item in value.split(",") if item.strip())


def parse_name_list(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def std(values: list[float]) -> float:
    return float(statistics.pstdev(values)) if len(values) > 1 else 0.0


def payload_from_seed(seed: int, num_bytes: int) -> bytes:
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, size=num_bytes, dtype=np.uint8).tobytes()


def bytes_to_bits(value: bytes) -> np.ndarray:
    return np.unpackbits(np.frombuffer(value, dtype=np.uint8))


def bit_accuracy(decoded: bytes, payload: bytes) -> float:
    expected = bytes_to_bits(payload)
    got = bytes_to_bits(decoded[: len(payload)].ljust(len(payload), b"\x00"))
    if expected.size == 0:
        return 1.0
    return float((got[: expected.size] == expected).mean())


class InvisibleWatermarkWrapper:
    def __init__(self, payload: bytes, method: str) -> None:
        from imwatermark import WatermarkDecoder, WatermarkEncoder

        self.payload = payload
        self.method = method
        self.payload_bits = len(payload) * 8
        self._encoder_cls = WatermarkEncoder
        self._decoder_cls = WatermarkDecoder

    def _scales(self, scale: float) -> list[float]:
        # invisible-watermark DWT-DCT-SVD embeds in the YUV U channel by default.
        return [0.0, float(scale), 0.0]

    def encode(self, image: Image.Image, scale: float) -> Image.Image:
        encoder = self._encoder_cls()
        encoder.set_watermark("bytes", self.payload)
        bgr = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        encoded = encoder.encode(bgr.copy(), method=self.method, scales=self._scales(scale))
        encoded = np.clip(encoded, 0, 255).astype(np.uint8)
        rgb = cv2.cvtColor(encoded, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb, mode="RGB")

    def decode(self, image: Image.Image, scale: float) -> bytes:
        decoder = self._decoder_cls("bytes", self.payload_bits)
        bgr = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2BGR)
        decoded = decoder.decode(bgr.copy(), method=self.method, scales=self._scales(scale))
        if isinstance(decoded, bytes):
            return decoded
        return bytes(decoded)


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
    mask_img = Image.fromarray((mask.astype(np.float32) * 255.0).clip(0, 255).astype("uint8"), mode="L")
    resized_mask = mask_img.resize(new_size, Image.Resampling.NEAREST)
    return resized_image, (np.asarray(resized_mask, dtype=np.float32) > 127).astype(np.float32)


def apply_mask_scaling(clean_rgb: np.ndarray, base_rgb: np.ndarray, soft_roi: np.ndarray, beta: float) -> np.ndarray:
    residual = base_rgb.astype(np.float32) - clean_rgb.astype(np.float32)
    soft = soft_roi[..., None].astype(np.float32)
    adjusted = residual * (beta * soft + (1.0 - soft))
    return np.clip(clean_rgb + adjusted, 0.0, 255.0)


def apply_proxy_candidate(
    clean_rgb: np.ndarray,
    base_rgb: np.ndarray,
    soft_roi: np.ndarray,
    beta: float,
    bg_gain: float,
    residual_cap: float,
) -> np.ndarray:
    residual = base_rgb.astype(np.float32) - clean_rgb.astype(np.float32)
    soft = soft_roi[..., None].astype(np.float32)
    adjusted = residual * (beta * soft + bg_gain * (1.0 - soft))
    if residual_cap > 0:
        cap = soft * max(0.05, beta) * residual_cap + (1.0 - soft) * residual_cap
        adjusted = np.clip(adjusted, -cap, cap)
    return np.clip(clean_rgb + adjusted, 0.0, 255.0)


def decode_fields(
    wrapper: InvisibleWatermarkWrapper,
    image: Image.Image,
    payload: bytes,
    scale: float,
    prefix: str,
) -> dict[str, float]:
    try:
        decoded = wrapper.decode(image, scale=scale)
        return {
            f"{prefix}_decode_match": float(decoded == payload),
            f"{prefix}_bit_accuracy": bit_accuracy(decoded, payload),
        }
    except Exception:
        return {
            f"{prefix}_decode_match": 0.0,
            f"{prefix}_bit_accuracy": 0.0,
        }


def proxy_fields(
    image: Image.Image,
    gt_mask: np.ndarray,
    clean_proxy: np.ndarray,
    clean_gt_jaccard: float,
    threshold_fn: Callable[[np.ndarray], float],
    min_object_frac: float,
    max_object_frac: float,
) -> dict[str, float]:
    pred = fixed_lesion_proxy(
        image,
        threshold_fn=threshold_fn,
        min_object_frac=min_object_frac,
        max_object_frac=max_object_frac,
    )
    gt_j = jaccard(pred, gt_mask.astype(bool))
    clean_j = jaccard(pred, clean_proxy)
    return {
        "gt_jaccard": gt_j,
        "delta_gt_jaccard": gt_j - clean_gt_jaccard,
        "clean_proxy_jaccard": clean_j,
        "jaccard_drop": max(0.0, clean_gt_jaccard - gt_j),
        "prediction_area_ratio": float(pred.mean()),
    }


def evaluate_image(
    wrapper: InvisibleWatermarkWrapper,
    payload: bytes,
    clean_image: Image.Image,
    candidate_image: Image.Image,
    decode_scale: float,
    soft_roi: np.ndarray,
    attacks: dict[str, Callable[[Image.Image], Image.Image]],
    proxy_context: dict[str, object],
) -> dict[str, float]:
    clean_rgb = pil_to_float_rgb(clean_image)
    candidate_rgb = pil_to_float_rgb(candidate_image)
    row = paired_metrics(clean_rgb, candidate_rgb, soft_roi)
    row.update(decode_fields(wrapper, candidate_image, payload, decode_scale, "clean"))
    for attack_name, attack_fn in attacks.items():
        row.update(decode_fields(wrapper, attack_fn(candidate_image), payload, decode_scale, attack_name))
    row.update(
        proxy_fields(
            candidate_image,
            proxy_context["gt_mask"],  # type: ignore[arg-type]
            proxy_context["clean_proxy"],  # type: ignore[arg-type]
            float(proxy_context["clean_gt_jaccard"]),
            proxy_context["threshold_fn"],  # type: ignore[arg-type]
            float(proxy_context["min_object_frac"]),
            float(proxy_context["max_object_frac"]),
        )
    )
    return row


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row.keys():
            if key not in seen:
                fieldnames.append(key)
                seen.add(key)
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


def completed_image_ids(rows: list[dict]) -> set[str]:
    completed: set[str] = set()
    for image_id in {str(row.get("image_id")) for row in rows if row.get("image_id")}:
        variants = {row.get("variant") for row in rows if row.get("image_id") == image_id}
        if set(VARIANT_ORDER).issubset(variants):
            completed.add(image_id)
    return completed


def write_progress(out_dir: Path, processed: int, total: int, current_image_id: str, status: str = "running") -> None:
    payload = {
        "status": status,
        "processed_images": processed,
        "total_images": total,
        "fraction_complete": processed / max(1, total),
        "current_image_id": current_image_id,
        "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    with open(out_dir / "progress.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def select_plain_candidate(rows_and_images: list[tuple[dict, Image.Image]]) -> tuple[dict, Image.Image]:
    clean_exact = [item for item in rows_and_images if item[0]["clean_decode_match"] >= 1.0]
    pool = clean_exact or rows_and_images
    return min(pool, key=lambda item: (item[0]["roi_mse"], -item[0]["clean_bit_accuracy"], item[0]["bg_mse"]))


def select_proxy_candidate(rows_and_images: list[tuple[dict, Image.Image]], max_jaccard_drop: float) -> tuple[dict, Image.Image]:
    accepted = [
        item
        for item in rows_and_images
        if item[0]["clean_decode_match"] >= 1.0 and item[0]["jaccard_drop"] <= max_jaccard_drop
    ]
    pool = accepted or rows_and_images
    return min(
        pool,
        key=lambda item: (
            item[0]["clean_decode_match"] < 1.0,
            item[0]["jaccard_drop"] > max_jaccard_drop,
            item[0]["roi_mse"],
            -item[0].get("jpeg70_bit_accuracy", 0.0),
            item[0]["bg_mse"],
        ),
    )


def summarize(rows: list[dict], candidate_rows: list[dict], attacks: tuple[str, ...], max_jaccard_drop: float) -> dict:
    variants: dict[str, dict[str, float]] = {}
    for variant in VARIANT_ORDER:
        variant_rows = [row for row in rows if row["variant"] == variant]
        if not variant_rows:
            continue
        item = {
            "num_images": float(len(variant_rows)),
            "clean_decode_match_rate": mean([row["clean_decode_match"] for row in variant_rows]),
            "clean_bit_accuracy_mean": mean([row["clean_bit_accuracy"] for row in variant_rows]),
            "roi_mse_mean": mean([row["roi_mse"] for row in variant_rows]),
            "roi_mse_std": std([row["roi_mse"] for row in variant_rows]),
            "bg_mse_mean": mean([row["bg_mse"] for row in variant_rows]),
            "roi_energy_fraction_mean": mean([row["roi_energy_fraction"] for row in variant_rows]),
            "psnr_mean": mean([row["psnr"] for row in variant_rows]),
            "ssim_mean": mean([row["ssim"] for row in variant_rows]),
            "delta_gt_jaccard_mean": mean([row["delta_gt_jaccard"] for row in variant_rows]),
            "jaccard_drop_mean": mean([row["jaccard_drop"] for row in variant_rows]),
            "clean_proxy_jaccard_mean": mean([row["clean_proxy_jaccard"] for row in variant_rows]),
        }
        for attack in attacks:
            item[f"{attack}_decode_match_rate"] = mean([row[f"{attack}_decode_match"] for row in variant_rows])
            item[f"{attack}_bit_accuracy_mean"] = mean([row[f"{attack}_bit_accuracy"] for row in variant_rows])
        variants[variant] = item

    candidate_summary: dict[str, dict[str, float]] = {}
    for variant in sorted({row["candidate_family"] for row in candidate_rows}):
        variant_rows = [row for row in candidate_rows if row["candidate_family"] == variant]
        clean_pass = [row for row in variant_rows if row["clean_decode_match"] >= 1.0]
        proxy_pass = [
            row
            for row in variant_rows
            if row["clean_decode_match"] >= 1.0 and row["jaccard_drop"] <= max_jaccard_drop
        ]
        candidate_summary[variant] = {
            "candidate_rows": float(len(variant_rows)),
            "clean_decode_pass_rows": float(len(clean_pass)),
            "clean_decode_pass_rate": len(clean_pass) / max(1, len(variant_rows)),
            "clean_proxy_pass_rows": float(len(proxy_pass)),
            "clean_proxy_pass_rate": len(proxy_pass) / max(1, len(variant_rows)),
        }

    return {
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "variants": variants,
        "candidate_summary": candidate_summary,
        "notes": {
            "backbone": "invisible-watermark",
            "method": "dwtDctSvd",
            "exact_payload_match_is_stricter_than_bit_accuracy": True,
            "purpose": "cheap second post-hoc backbone sanity baseline, not a replacement for TrustMark",
        },
    }


def write_markdown(summary: dict, out_dir: Path, split_path: Path, payload: bytes, args: argparse.Namespace) -> None:
    variants = summary["variants"]
    lines = [
        "# Second Backbone Sanity Baseline",
        "",
        "This bounded run evaluates `invisible-watermark` in DWT-DCT-SVD mode as a cheap second post-hoc backbone. Its role is a sanity check: test whether lesion-mask and proxy-aware residual control behaves similarly on a classical backbone, not replace `TrustMark` as the primary baseline.",
        "",
        "## Setup",
        "",
        f"- split: `{split_path}`",
        f"- output: `{out_dir}`",
        f"- method: `{args.method}`",
        f"- payload bytes: `{len(payload)}` (`{payload.hex()}`)",
        f"- resized max side: `{args.max_side}`",
        f"- base DWT-DCT-SVD scale: `{args.base_scale}`",
        f"- proxy max GT-Jaccard drop: `{args.proxy_max_jaccard_drop}`",
        f"- hard attacks reported: `{args.hard_attacks}`",
        "",
        "## Selected-Variant Summary",
        "",
        "| Variant | Clean Exact | Clean Bit Acc | JPEG70 Exact | JPEG70 Bit Acc | ROI MSE | BG MSE | Delta GT Jaccard | Jaccard Drop |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for variant in VARIANT_ORDER:
        item = variants.get(variant)
        if not item:
            continue
        lines.append(
            "| {} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:.4f} | {:+.4f} | {:.4f} |".format(
                variant,
                item["clean_decode_match_rate"],
                item["clean_bit_accuracy_mean"],
                item.get("jpeg70_decode_match_rate", 0.0),
                item.get("jpeg70_bit_accuracy_mean", 0.0),
                item["roi_mse_mean"],
                item["bg_mse_mean"],
                item["delta_gt_jaccard_mean"],
                item["jaccard_drop_mean"],
            )
        )
    lines.extend(
        [
            "",
            "## Candidate Gate Summary",
            "",
            f"`{json.dumps(summary['candidate_summary'], sort_keys=True)}`",
            "",
            "## Interpretation Rule",
            "",
            "Use this result only as a second-backbone sanity check. If DWT-DCT-SVD shows the same pattern as `TrustMark`, proxy drift is likely a controller-level issue. If it behaves very differently, the earlier proxy drift may be partially backbone-specific. Exact JPEG-70 recovery is expected to be much harder for this classical backbone, so bit accuracy is reported alongside exact payload match.",
            "",
            "## Artifacts",
            "",
            "- `summary.json`",
            "- `per_variant_metrics.csv`",
            "- `candidate_metrics.csv`",
            "- `audit/` selected output images for the first audited cases",
        ]
    )
    with open(out_dir / "SECOND_BACKBONE_BASELINE.md", "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def main() -> None:
    args = build_parser().parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    payload = payload_from_seed(args.payload_seed, args.payload_bytes)
    wrapper = InvisibleWatermarkWrapper(payload, method=args.method)
    attacks_all = default_attack_suite()
    attack_names = parse_name_list(args.hard_attacks)
    attacks = {name: attacks_all[name] for name in attack_names}
    threshold_fn = filters.threshold_otsu if args.threshold_mode == "otsu" else filters.threshold_li

    rows: list[dict] = []
    candidate_rows: list[dict] = []
    if args.resume:
        rows = coerce_loaded_rows(read_csv_rows(out_dir / "per_variant_metrics.partial.csv"))
        candidate_rows = coerce_loaded_rows(read_csv_rows(out_dir / "candidate_metrics.partial.csv"))
    done = completed_image_ids(rows)

    samples = list(
        iter_isic_samples(args.data_root, args.split, image_subdir=args.image_subdir, mask_subdir=args.mask_subdir)
    )
    plain_betas = parse_float_list(args.plain_betas)
    proxy_scales = parse_float_list(args.proxy_scales)
    proxy_betas = parse_float_list(args.proxy_betas)
    proxy_bg_gains = parse_float_list(args.proxy_bg_gains)
    proxy_residual_caps = parse_float_list(args.proxy_residual_caps)

    for index, sample in enumerate(samples, start=1):
        if sample.image_id in done:
            continue
        write_progress(out_dir, len(completed_image_ids(rows)), len(samples), sample.image_id)
        image, mask = resize_image_and_mask(
            load_rgb_image(sample.image_path),
            load_mask_array(sample.mask_path),
            args.max_side,
        )
        clean_rgb = pil_to_float_rgb(image)
        soft = soft_roi_map(mask.astype(np.float32))
        clean_proxy = fixed_lesion_proxy(
            image,
            threshold_fn=threshold_fn,
            min_object_frac=args.min_object_frac,
            max_object_frac=args.max_object_frac,
        )
        proxy_context = {
            "gt_mask": mask.astype(bool),
            "clean_proxy": clean_proxy,
            "clean_gt_jaccard": jaccard(clean_proxy, mask.astype(bool)),
            "threshold_fn": threshold_fn,
            "min_object_frac": args.min_object_frac,
            "max_object_frac": args.max_object_frac,
        }

        encoded_cache: dict[float, tuple[Image.Image, np.ndarray]] = {}

        def encoded_at(scale: float) -> tuple[Image.Image, np.ndarray]:
            if scale not in encoded_cache:
                encoded = wrapper.encode(image, scale=scale)
                encoded_cache[scale] = (encoded, pil_to_float_rgb(encoded))
            return encoded_cache[scale]

        vanilla_image, base_rgb = encoded_at(args.base_scale)
        vanilla_row = evaluate_image(
            wrapper,
            payload,
            image,
            vanilla_image,
            args.base_scale,
            soft,
            attacks,
            proxy_context,
        )
        vanilla_row.update(
            {
                "image_id": sample.image_id,
                "variant": "vanilla_dwt_dct_svd",
                "scale": args.base_scale,
                "beta": 1.0,
                "bg_gain": 1.0,
                "residual_cap": 0.0,
            }
        )
        rows.append(vanilla_row)

        plain_items: list[tuple[dict, Image.Image]] = []
        for beta in plain_betas:
            candidate_rgb = apply_mask_scaling(clean_rgb, base_rgb, soft, beta=beta)
            candidate_image = float_rgb_to_pil(candidate_rgb)
            row = evaluate_image(
                wrapper,
                payload,
                image,
                candidate_image,
                args.base_scale,
                soft,
                attacks,
                proxy_context,
            )
            row.update(
                {
                    "image_id": sample.image_id,
                    "candidate_family": "plain_mask_scaling",
                    "scale": args.base_scale,
                    "beta": beta,
                    "bg_gain": 1.0,
                    "residual_cap": 0.0,
                    "proxy_gate_pass": float(
                        row["clean_decode_match"] >= 1.0 and row["jaccard_drop"] <= args.proxy_max_jaccard_drop
                    ),
                }
            )
            candidate_rows.append(row)
            plain_items.append((row, candidate_image))

        selected_plain_row, selected_plain_image = select_plain_candidate(plain_items)
        selected_plain = dict(selected_plain_row)
        selected_plain["variant"] = "plain_mask_scaling"
        selected_plain.pop("candidate_family", None)
        rows.append(selected_plain)

        proxy_items: list[tuple[dict, Image.Image]] = []
        for scale in proxy_scales:
            _, proxy_base_rgb = encoded_at(scale)
            for beta in proxy_betas:
                for bg_gain in proxy_bg_gains:
                    for residual_cap in proxy_residual_caps:
                        candidate_rgb = apply_proxy_candidate(
                            clean_rgb,
                            proxy_base_rgb,
                            soft,
                            beta=beta,
                            bg_gain=bg_gain,
                            residual_cap=residual_cap,
                        )
                        candidate_image = float_rgb_to_pil(candidate_rgb)
                        row = evaluate_image(
                            wrapper,
                            payload,
                            image,
                            candidate_image,
                            scale,
                            soft,
                            attacks,
                            proxy_context,
                        )
                        row.update(
                            {
                                "image_id": sample.image_id,
                                "candidate_family": "proxy_aware_mask_scaling",
                                "scale": scale,
                                "beta": beta,
                                "bg_gain": bg_gain,
                                "residual_cap": residual_cap,
                                "proxy_gate_pass": float(
                                    row["clean_decode_match"] >= 1.0
                                    and row["jaccard_drop"] <= args.proxy_max_jaccard_drop
                                ),
                            }
                        )
                        candidate_rows.append(row)
                        proxy_items.append((row, candidate_image))

        selected_proxy_row, selected_proxy_image = select_proxy_candidate(proxy_items, args.proxy_max_jaccard_drop)
        selected_proxy = dict(selected_proxy_row)
        selected_proxy["variant"] = "proxy_aware_mask_scaling"
        selected_proxy.pop("candidate_family", None)
        rows.append(selected_proxy)

        if index <= args.audit_limit:
            audit_dir = out_dir / "audit" / sample.image_id
            save_image(image, audit_dir / "clean.png")
            save_image(vanilla_image, audit_dir / "vanilla_dwt_dct_svd.png")
            save_image(selected_plain_image, audit_dir / "plain_mask_scaling.png")
            save_image(selected_proxy_image, audit_dir / "proxy_aware_mask_scaling.png")
            Image.fromarray((mask.astype(np.uint8) * 255), mode="L").save(audit_dir / "mask.png")

        write_csv(rows, out_dir / "per_variant_metrics.partial.csv")
        write_csv(candidate_rows, out_dir / "candidate_metrics.partial.csv")

    write_csv(rows, out_dir / "per_variant_metrics.csv")
    write_csv(candidate_rows, out_dir / "candidate_metrics.csv")
    summary = summarize(rows, candidate_rows, attack_names, args.proxy_max_jaccard_drop)
    summary["config"] = {
        "split": args.split,
        "payload_seed": args.payload_seed,
        "payload_hex": payload.hex(),
        "method": args.method,
        "max_side": args.max_side,
        "base_scale": args.base_scale,
        "plain_betas": list(plain_betas),
        "proxy_scales": list(proxy_scales),
        "proxy_betas": list(proxy_betas),
        "proxy_bg_gains": list(proxy_bg_gains),
        "proxy_residual_caps": list(proxy_residual_caps),
        "proxy_max_jaccard_drop": args.proxy_max_jaccard_drop,
        "hard_attacks": list(attack_names),
    }
    with open(out_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    write_markdown(summary, out_dir, Path(args.split), payload, args)
    write_progress(out_dir, len(completed_image_ids(rows)), len(samples), "", status="done")
    print(f"Wrote second-backbone artifacts to {out_dir}", flush=True)


if __name__ == "__main__":
    main()
