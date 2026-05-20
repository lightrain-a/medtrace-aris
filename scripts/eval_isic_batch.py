#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import statistics
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.attacks import default_attack_suite
from src.lesionshield_trace.dataset import iter_isic_samples
from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.method import VariantSearchResult, search_control_variants
from src.lesionshield_trace.trustmark_adapter import TrustMarkConfig, TrustMarkWrapper, import_trustmark_from_repo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Batch evaluation for lesion-aware TrustMark on ISIC.")
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--split", default="/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt")
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument("--trustmark-model-type", default="Q", choices=("B", "C", "P", "Q"))
    parser.add_argument("--trustmark-ecc-mode", default="BCH_5", choices=("BCH_SUPER", "BCH_5", "BCH_4", "BCH_3"))
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/isic_smoke32")
    parser.add_argument("--audit-limit", type=int, default=4)
    parser.add_argument("--payload-seed", type=int, default=1234)
    parser.add_argument("--betas", default="0.1,0.4")
    parser.add_argument("--redistribution-strengths", default="0.8")
    parser.add_argument("--uniform-strengths", default="0.8")
    parser.add_argument("--attacks", default="jpeg70,blur1,resize75")
    parser.add_argument(
        "--crossover-attacks",
        default="jpeg70",
        help="Attack list used for candidate-surface crossover logging on plain_mask_scaling and ours.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing partial CSV files in the output directory.",
    )
    return parser


VARIANT_ORDER = (
    "vanilla",
    "uniform_weakening",
    "plain_mask_scaling",
    "ours",
)


def mean(values: list[float]) -> float:
    return float(statistics.fmean(values)) if values else 0.0


def save_mask(mask: object, path: Path) -> None:
    import numpy as np

    clipped = (np.asarray(mask, dtype=np.float32) * 255.0).clip(0.0, 255.0).astype("uint8")
    Image.fromarray(clipped, mode="L").save(path)


def summarize_variant(rows: list[dict], variant: str, attack_names: list[str]) -> dict[str, float]:
    variant_rows = [row for row in rows if row["variant"] == variant]
    summary = {
        "num_images": len(variant_rows),
        "clean_decode_match_rate": mean([row["clean_decode_match"] for row in variant_rows]),
        "clean_decode_present_rate": mean([row["clean_decode_present"] for row in variant_rows]),
        "psnr_mean": mean([row["psnr"] for row in variant_rows]),
        "ssim_mean": mean([row["ssim"] for row in variant_rows]),
        "roi_mse_mean": mean([row["roi_mse"] for row in variant_rows]),
        "bg_mse_mean": mean([row["bg_mse"] for row in variant_rows]),
        "roi_energy_fraction_mean": mean([row["roi_energy_fraction"] for row in variant_rows]),
    }
    for attack in attack_names:
        summary[f"{attack}_decode_match_rate"] = mean([row[f"{attack}_decode_match"] for row in variant_rows])
    summary["avg_attack_decode_match_rate"] = mean(
        [row[f"{attack}_decode_match"] for row in variant_rows for attack in attack_names]
    )
    return summary


def write_csv(rows: list[dict], csv_path: Path) -> None:
    if not rows:
        raise RuntimeError("No evaluation rows produced.")
    with open(csv_path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_summary(
    rows: list[dict],
    summary_path: Path,
    attack_names: list[str],
    split_path: Path,
    payload: str,
    wrapper: TrustMarkWrapper,
) -> None:
    variant_summary = {
        variant: summarize_variant(rows, variant, attack_names)
        for variant in VARIANT_ORDER
        if any(row["variant"] == variant for row in rows)
    }
    summary = {
        "num_images": len({row["image_id"] for row in rows}),
        "variants": variant_summary,
        "attack_names": attack_names,
        "split": str(split_path),
        "trustmark_model_type": wrapper.config.model_type,
        "trustmark_ecc_mode": wrapper.config.ecc_mode,
        "payload_bits": len(payload),
        "payload_prefix": payload[:32],
    }
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)


def write_candidate_csv(rows: list[dict], csv_path: Path) -> None:
    if not rows:
        return
    with open(csv_path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def read_csv_rows(csv_path: Path) -> list[dict]:
    if not csv_path.exists():
        return []
    with open(csv_path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def coerce_loaded_rows(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        converted = dict(row)
        for key, value in list(converted.items()):
            if value == "":
                continue
            if key == "image_id" or key == "variant":
                continue
            try:
                if key.endswith("_present") or key.endswith("_match"):
                    converted[key] = int(float(value))
                else:
                    converted[key] = float(value)
            except (TypeError, ValueError):
                converted[key] = value
        out.append(converted)
    return out


def write_candidate_summary(
    rows: list[dict],
    summary_path: Path,
    attack_names: list[str],
    split_path: Path,
) -> None:
    if not rows:
        return

    def summarize_for_variant(variant: str) -> dict[str, object]:
        variant_rows = [row for row in rows if row["variant"] == variant]
        grouped: dict[str, list[dict]] = {}
        for row in variant_rows:
            key = f"beta={row['beta']:.3f}|wm_strength={row['wm_strength']:.3f}"
            grouped.setdefault(key, []).append(row)

        point_summary: dict[str, dict[str, float]] = {}
        for key, point_rows in grouped.items():
            item: dict[str, float] = {
                "num_images": float(len(point_rows)),
                "clean_decode_match_rate": mean([row["clean_decode_match"] for row in point_rows]),
                "roi_mse_mean": mean([row["roi_mse"] for row in point_rows]),
                "bg_mse_mean": mean([row["bg_mse"] for row in point_rows]),
                "roi_energy_fraction_mean": mean([row["roi_energy_fraction"] for row in point_rows]),
                "psnr_mean": mean([row["psnr"] for row in point_rows]),
                "ssim_mean": mean([row["ssim"] for row in point_rows]),
            }
            for attack in attack_names:
                item[f"{attack}_decode_match_rate"] = mean([row[f"{attack}_decode_match"] for row in point_rows])
            point_summary[key] = item
        return {
            "num_rows": len(variant_rows),
            "points": point_summary,
        }

    summary = {
        "split": str(split_path),
        "attack_names": attack_names,
        "variants": {
            variant: summarize_for_variant(variant)
            for variant in ("plain_mask_scaling", "ours")
            if any(row["variant"] == variant for row in rows)
        },
    }
    with open(summary_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)


def main() -> None:
    args = build_parser().parse_args()
    data_root = Path(args.data_root)
    split_path = Path(args.split)
    trustmark_repo = ROOT / args.trustmark_repo
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    tm_module = import_trustmark_from_repo(trustmark_repo)
    wrapper = TrustMarkWrapper(
        tm_module,
        TrustMarkConfig(
            model_type=args.trustmark_model_type,
            ecc_mode=args.trustmark_ecc_mode,
        ),
    )
    payload = wrapper.payload_bits(seed=args.payload_seed)
    attack_suite = default_attack_suite()
    selected_attack_names = [name.strip() for name in args.attacks.split(",") if name.strip()]
    attacks = {name: attack_suite[name] for name in selected_attack_names}
    attack_names = list(attacks.keys())
    crossover_attack_names = [name.strip() for name in args.crossover_attacks.split(",") if name.strip()]
    crossover_attacks = {name: attack_suite[name] for name in crossover_attack_names}
    betas = tuple(float(x) for x in args.betas.split(",") if x.strip())
    redistribution_strengths = tuple(float(x) for x in args.redistribution_strengths.split(",") if x.strip())
    uniform_strengths = tuple(float(x) for x in args.uniform_strengths.split(",") if x.strip())

    rows: list[dict] = []
    candidate_rows: list[dict] = []
    audit_root = out_dir / "audit"
    audit_root.mkdir(parents=True, exist_ok=True)

    if args.resume:
        rows = coerce_loaded_rows(read_csv_rows(out_dir / "per_variant_metrics.partial.csv"))
        candidate_rows = coerce_loaded_rows(read_csv_rows(out_dir / "candidate_crossover.partial.csv"))
        completed_ids = {
            image_id
            for image_id in {row.get("image_id") for row in rows}
            if sum(1 for row in rows if row.get("image_id") == image_id) >= len(VARIANT_ORDER)
        }
        if completed_ids:
            print(f"Resuming with {len(completed_ids)} completed images already present.", flush=True)
    else:
        completed_ids = set()

    for index, sample in enumerate(iter_isic_samples(data_root, split_path)):
        if sample.image_id in completed_ids:
            print(f"[{index + 1}] {sample.image_id} skipped", flush=True)
            continue
        print(f"[{index + 1}] {sample.image_id}", flush=True)
        image = load_rgb_image(sample.image_path)
        mask = load_mask_array(sample.mask_path)
        soft = soft_roi_map(mask)
        variants = search_control_variants(
            image,
            soft,
            wrapper,
            payload,
            betas=betas,
            redistribution_strengths=redistribution_strengths,
            uniform_strengths=uniform_strengths,
        )

        if index < args.audit_limit:
            audit_dir = audit_root / sample.image_id
            audit_dir.mkdir(parents=True, exist_ok=True)
            save_image(image, audit_dir / "clean.png")
            save_mask(mask, audit_dir / "mask.png")

        for variant in VARIANT_ORDER:
            result: VariantSearchResult = variants[variant]
            selected = result.selected
            clean_secret, clean_present, _ = wrapper.decode(selected.image)
            row = {
                "image_id": sample.image_id,
                "variant": variant,
                "clean_decode_present": int(clean_present),
                "clean_decode_match": int(clean_secret == payload),
                "chosen_beta": selected.beta,
                "wm_strength": selected.wm_strength,
                "psnr": selected.metrics["psnr"],
                "ssim": selected.metrics["ssim"],
                "roi_mse": selected.metrics["roi_mse"],
                "bg_mse": selected.metrics["bg_mse"],
                "roi_energy_fraction": selected.metrics["roi_energy_fraction"],
            }

            for attack_name, attack_fn in attacks.items():
                attacked = attack_fn(selected.image)
                attack_secret, attack_present, _ = wrapper.decode(attacked)
                row[f"{attack_name}_decode_present"] = int(attack_present)
                row[f"{attack_name}_decode_match"] = int(attack_secret == payload)
                if index < args.audit_limit:
                    audit_dir = audit_root / sample.image_id
                    save_image(selected.image, audit_dir / f"{variant}.png")
                    save_image(attacked, audit_dir / f"{variant}_{attack_name}.png")

            rows.append(row)

        for variant in ("plain_mask_scaling", "ours"):
            for candidate in variants[variant].candidates:
                candidate_row = {
                    "image_id": sample.image_id,
                    "variant": variant,
                    "beta": candidate.beta,
                    "wm_strength": candidate.wm_strength,
                    "clean_decode_present": int(candidate.decode_present),
                    "clean_decode_match": int(candidate.decode_secret == payload),
                    "psnr": candidate.metrics["psnr"],
                    "ssim": candidate.metrics["ssim"],
                    "roi_mse": candidate.metrics["roi_mse"],
                    "bg_mse": candidate.metrics["bg_mse"],
                    "roi_energy_fraction": candidate.metrics["roi_energy_fraction"],
                }
                for attack_name, attack_fn in crossover_attacks.items():
                    attacked = attack_fn(candidate.image)
                    attack_secret, attack_present, _ = wrapper.decode(attacked)
                    candidate_row[f"{attack_name}_decode_present"] = int(attack_present)
                    candidate_row[f"{attack_name}_decode_match"] = int(attack_secret == payload)
                candidate_rows.append(candidate_row)

        if rows:
            write_csv(rows, out_dir / "per_variant_metrics.partial.csv")
            write_summary(
                rows,
                out_dir / "summary.partial.json",
                attack_names=attack_names,
                split_path=split_path,
                payload=payload,
                wrapper=wrapper,
            )
        if candidate_rows:
            write_candidate_csv(candidate_rows, out_dir / "candidate_crossover.partial.csv")
            write_candidate_summary(
                candidate_rows,
                out_dir / "candidate_crossover.partial.json",
                attack_names=crossover_attack_names,
                split_path=split_path,
            )

    csv_path = out_dir / "per_variant_metrics.csv"
    write_csv(rows, csv_path)
    write_summary(
        rows,
        out_dir / "summary.json",
        attack_names=attack_names,
        split_path=split_path,
        payload=payload,
        wrapper=wrapper,
    )
    write_candidate_csv(candidate_rows, out_dir / "candidate_crossover.csv")
    write_candidate_summary(
        candidate_rows,
        out_dir / "candidate_crossover.json",
        attack_names=crossover_attack_names,
        split_path=split_path,
    )

    with open(out_dir / "summary.json", "r", encoding="utf-8") as handle:
        print(handle.read())


if __name__ == "__main__":
    main()
