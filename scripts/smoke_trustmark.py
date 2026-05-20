from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.lesionshield_trace.io_utils import load_mask_array, load_rgb_image, save_image
from src.lesionshield_trace.masks import soft_roi_map
from src.lesionshield_trace.method import search_best_candidate
from src.lesionshield_trace.metrics import paired_metrics
from src.lesionshield_trace.trustmark_adapter import TrustMarkWrapper, import_trustmark_from_repo


def synthetic_mask_for_image(image) -> "np.ndarray":
    import numpy as np

    width, height = image.size
    yy, xx = np.mgrid[:height, :width]
    cy = height * 0.52
    cx = width * 0.5
    ry = max(height * 0.18, 6.0)
    rx = max(width * 0.15, 6.0)
    mask = (((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2 <= 1.0).astype(np.float32)
    return mask


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--image",
        default="external_candidates/trustmark/images/ripley.jpg",
        help="Input RGB image for the smoke test.",
    )
    parser.add_argument(
        "--mask",
        default="/data/wyt/datasets/medtrace-aris/prototype_assets/ripley_mask.png",
        help="Binary lesion mask aligned to the input image.",
    )
    parser.add_argument("--trustmark-repo", default="external_candidates/trustmark")
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/prototype_smoke")
    return parser


def main() -> None:
    args = build_parser().parse_args()

    image = load_rgb_image(args.image)
    mask_path = Path(args.mask)
    if mask_path.exists():
        mask = load_mask_array(mask_path)
    else:
        mask = synthetic_mask_for_image(image)
    soft = soft_roi_map(mask)

    tm_module = import_trustmark_from_repo(args.trustmark_repo)
    wrapper = TrustMarkWrapper(tm_module)
    payload = wrapper.payload_bits(seed=1234)

    baseline, ours, candidates = search_best_candidate(image, soft, wrapper, payload)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    save_image(image, out_dir / "clean.png")
    save_image(baseline, out_dir / "baseline.png")
    save_image(ours, out_dir / "ours.png")
    from PIL import Image as PILImage
    PILImage.fromarray((mask * 255).astype("uint8"), mode="L").save(out_dir / "mask.png")

    base_secret, base_present, _ = wrapper.decode(baseline)
    our_secret, our_present, _ = wrapper.decode(ours)
    removed = wrapper.remove(ours)
    rm_secret, rm_present, _ = wrapper.decode(removed)
    save_image(removed, out_dir / "removed.png")

    clean_arr = __import__("numpy").asarray(image, dtype="float32")
    baseline_arr = __import__("numpy").asarray(baseline, dtype="float32")
    ours_arr = __import__("numpy").asarray(ours, dtype="float32")

    report = {
        "payload_bits_prefix": payload[:32],
        "baseline_decode_present": base_present,
        "baseline_decode_match": base_secret == payload,
        "ours_decode_present": our_present,
        "ours_decode_match": our_secret == payload,
        "removed_decode_present": rm_present,
        "removed_decode_match": rm_secret == payload,
        "mask_source": str(mask_path) if mask_path.exists() else "synthetic_ellipse_fallback",
        "baseline_metrics": paired_metrics(clean_arr, baseline_arr, soft),
        "ours_metrics": paired_metrics(clean_arr, ours_arr, soft),
        "num_candidates": len(candidates),
        "candidate_grid": [
            {
                "beta": c.beta,
                "wm_strength": c.wm_strength,
                "decode_present": c.decode_present,
                "decode_match": c.decode_secret == payload,
                **c.metrics,
            }
            for c in candidates
        ],
    }

    with open(out_dir / "report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
