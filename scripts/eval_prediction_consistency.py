#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image


VARIANTS = (
    "vanilla_trustmark",
    "naive_mask_adaptation",
    "dwt_dct_svd",
    "dwt_dct_svd_mask_adaptation",
    "full_medtrace",
    "full_medtrace_jpeg50_gate",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lightweight prediction-consistency audit for MedTrace audit samples.")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--output-dir", default="")
    parser.add_argument("--limit", type=int, default=6)
    parser.add_argument("--device", default="auto")
    return parser


def softmax(x: np.ndarray) -> np.ndarray:
    x = x - np.max(x)
    exp = np.exp(x)
    return exp / max(float(exp.sum()), 1e-12)


def kl_divergence(p: np.ndarray, q: np.ndarray) -> float:
    eps = 1e-8
    p = np.clip(p, eps, 1.0)
    q = np.clip(q, eps, 1.0)
    return float(np.sum(p * np.log(p / q)))


def load_model(device_arg: str):
    try:
        import torch
        from torchvision.models import ResNet18_Weights, resnet18
    except Exception as exc:  # pragma: no cover - environment dependent
        return None, None, f"torchvision_unavailable:{exc}"
    device = "cuda" if device_arg == "auto" and torch.cuda.is_available() else device_arg
    if device == "auto":
        device = "cpu"
    try:
        weights = ResNet18_Weights.DEFAULT
        model = resnet18(weights=weights).to(device).eval()
        preprocess = weights.transforms()
    except Exception as exc:  # pragma: no cover - environment/cache dependent
        return None, None, f"model_load_failed:{exc}"
    return (model, preprocess, device), torch, ""


def predict(bundle, torch_mod, path: Path) -> np.ndarray:
    model, preprocess, device = bundle
    image = Image.open(path).convert("RGB")
    tensor = preprocess(image).unsqueeze(0).to(device)
    with torch_mod.no_grad():
        logits = model(tensor).detach().cpu().numpy()[0].astype(np.float64)
    return softmax(logits)


def main() -> None:
    args = build_parser().parse_args()
    run_dir = Path(args.run_dir)
    out_dir = Path(args.output_dir) if args.output_dir else run_dir / "prediction_consistency"
    out_dir.mkdir(parents=True, exist_ok=True)
    bundle, torch_mod, error = load_model(args.device)
    if bundle is None:
        summary = {
            "status": "SKIPPED",
            "reason": error,
            "note": "Prediction consistency is optional and is not clinical-safety evidence.",
        }
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return

    rows: list[dict] = []
    audit_dirs = [run_dir / "audit"]
    audit_dirs.extend(sorted(path / "audit" for path in run_dir.glob("shard*")))
    audit_dirs = [path for path in audit_dirs if path.exists()]
    if not audit_dirs:
        summary = {
            "status": "SKIPPED",
            "reason": f"missing audit directory under {run_dir}",
            "note": "Prediction consistency is optional and is not clinical-safety evidence.",
        }
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary, indent=2))
        return
    sample_dirs: list[Path] = []
    for audit_dir in audit_dirs:
        sample_dirs.extend(path for path in sorted(audit_dir.iterdir()) if path.is_dir())
    sample_dirs = sorted(sample_dirs, key=lambda path: path.name)[: args.limit]
    for sample_dir in sample_dirs:
        clean_path = sample_dir / "clean.png"
        if not clean_path.exists():
            continue
        p0 = predict(bundle, torch_mod, clean_path)
        top0 = int(np.argmax(p0))
        for variant in VARIANTS:
            path = sample_dir / f"{variant}.png"
            if not path.exists():
                continue
            p1 = predict(bundle, torch_mod, path)
            top1 = int(np.argmax(p1))
            rows.append(
                {
                    "image_id": sample_dir.name,
                    "variant": variant,
                    "top1_original": top0,
                    "top1_watermarked": top1,
                    "top1_consistent": int(top0 == top1),
                    "prediction_flip": int(top0 != top1),
                    "kl_divergence": kl_divergence(p0, p1),
                }
            )
    with (out_dir / "prediction_consistency.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["image_id", "variant", "top1_original", "top1_watermarked", "top1_consistent", "prediction_flip", "kl_divergence"],
        )
        writer.writeheader()
        writer.writerows(rows)
    by_variant: dict[str, dict] = {}
    for variant in sorted({row["variant"] for row in rows}):
        selected = [row for row in rows if row["variant"] == variant]
        by_variant[variant] = {
            "n": len(selected),
            "top1_consistency": float(np.mean([row["top1_consistent"] for row in selected])) if selected else float("nan"),
            "prediction_flip_rate": float(np.mean([row["prediction_flip"] for row in selected])) if selected else float("nan"),
            "kl_divergence_mean": float(np.mean([row["kl_divergence"] for row in selected])) if selected else float("nan"),
        }
    summary = {
        "status": "complete",
        "note": "Uses ImageNet ResNet18 as a lightweight prediction-consistency stress proxy; not clinical-safety evidence.",
        "variants": by_variant,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, allow_nan=True), encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=True))


if __name__ == "__main__":
    main()
