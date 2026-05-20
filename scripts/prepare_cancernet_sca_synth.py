#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image
from skimage import filters

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval_lesion_proxy import fixed_lesion_proxy


DEFAULT_TREE_URL = "https://api.github.com/repos/catai9/Cancer-Net-SCa-Synth/git/trees/main?recursive=1"
DEFAULT_RAW_BASE = "https://raw.githubusercontent.com/catai9/Cancer-Net-SCa-Synth/main"
DEFAULT_BLOB_API_BASE = "https://api.github.com/repos/catai9/Cancer-Net-SCa-Synth/git/blobs"
IMAGE_RE = re.compile(r"^generated/(benign|melanoma)-(\d+)\.jpg$")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Prepare a bounded Cancer-Net SCa-Synth subset for the MedTrace "
            "synthetic generated-image scope check."
        )
    )
    parser.add_argument(
        "--output-root",
        default="/data/wyt/datasets/medtrace-aris/cancernet_sca_synth",
        help="Dataset root. The script writes images/, masks/, splits/, and metadata/ here.",
    )
    parser.add_argument("--count", type=int, default=25)
    parser.add_argument("--split-name", default="synth25")
    parser.add_argument(
        "--extra-class",
        choices=("benign", "melanoma"),
        default="melanoma",
        help="Class receiving the extra sample when --count is odd.",
    )
    parser.add_argument("--tree-url", default=DEFAULT_TREE_URL)
    parser.add_argument("--raw-base", default=DEFAULT_RAW_BASE)
    parser.add_argument("--blob-api-base", default=DEFAULT_BLOB_API_BASE)
    parser.add_argument(
        "--download-mode",
        choices=("blob-api", "raw"),
        default="blob-api",
        help="GitHub raw downloads can stall on some hosts; blob-api is slower but more reliable for synth25.",
    )
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--threshold-mode", choices=("otsu", "li"), default="otsu")
    parser.add_argument("--min-object-frac", type=float, default=0.002)
    parser.add_argument("--max-object-frac", type=float, default=0.85)
    return parser


def request_bytes(url: str, timeout: float, retries: int) -> bytes:
    last_error: Exception | None = None
    for attempt in range(max(1, retries)):
        try:
            req = Request(url, headers={"User-Agent": "medtrace-aris/1.0"})
            with urlopen(req, timeout=timeout) as response:
                return response.read()
        except URLError as exc:
            last_error = exc
            time.sleep(min(2.0 * (attempt + 1), 8.0))
    raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def fetch_tree(url: str, timeout: float, retries: int) -> dict:
    return json.loads(request_bytes(url, timeout=timeout, retries=retries).decode("utf-8"))


def fetch_blob(sha: str, api_base: str, timeout: float, retries: int) -> bytes:
    payload = json.loads(
        request_bytes(f"{api_base.rstrip('/')}/{sha}", timeout=timeout, retries=retries).decode("utf-8")
    )
    if payload.get("encoding") != "base64":
        raise RuntimeError(f"Unsupported blob encoding for {sha}: {payload.get('encoding')}")
    return base64.b64decode(str(payload["content"]))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def numeric_image_paths(tree: dict) -> dict[str, list[dict]]:
    by_class: dict[str, list[dict]] = {"benign": [], "melanoma": []}
    for item in tree.get("tree", []):
        if item.get("type") != "blob":
            continue
        path = str(item.get("path", ""))
        match = IMAGE_RE.match(path)
        if match is None:
            continue
        class_name = match.group(1)
        index = int(match.group(2))
        by_class[class_name].append(
            {
                "path": path,
                "class_name": class_name,
                "index": index,
                "sha": item.get("sha", ""),
                "size": item.get("size", 0),
            }
        )
    for class_name, rows in by_class.items():
        rows.sort(key=lambda row: int(row["index"]))
        if not rows:
            raise RuntimeError(f"No generated/{class_name}-*.jpg files found in source tree")
    return by_class


def evenly_select(rows: list[dict], count: int) -> list[dict]:
    if count <= 0:
        return []
    if count > len(rows):
        raise RuntimeError(f"Requested {count} rows from a class with only {len(rows)} images")
    if count == 1:
        return [rows[0]]
    indexes = np.linspace(0, len(rows) - 1, num=count)
    selected_indexes = []
    used: set[int] = set()
    for raw_index in indexes:
        index = int(round(float(raw_index)))
        while index in used and index + 1 < len(rows):
            index += 1
        while index in used and index - 1 >= 0:
            index -= 1
        used.add(index)
        selected_indexes.append(index)
    return [rows[index] for index in selected_indexes]


def class_counts(total: int, extra_class: str) -> dict[str, int]:
    if total <= 0:
        raise ValueError("--count must be positive")
    base = total // 2
    counts = {"benign": base, "melanoma": base}
    counts[extra_class] += total - (2 * base)
    return counts


def threshold_fn(mode: str):
    if mode == "li":
        return filters.threshold_li
    return filters.threshold_otsu


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                fieldnames.append(key)
                seen.add(key)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def interleave(selected_by_class: dict[str, list[dict]], extra_class: str) -> list[dict]:
    first, second = (extra_class, "benign" if extra_class == "melanoma" else "melanoma")
    merged: list[dict] = []
    max_len = max(len(selected_by_class[first]), len(selected_by_class[second]))
    for index in range(max_len):
        if index < len(selected_by_class[first]):
            merged.append(selected_by_class[first][index])
        if index < len(selected_by_class[second]):
            merged.append(selected_by_class[second][index])
    return merged


def main() -> None:
    args = build_parser().parse_args()
    out_root = Path(args.output_root)
    image_dir = out_root / "images"
    mask_dir = out_root / "masks"
    split_dir = out_root / "splits"
    metadata_dir = out_root / "metadata"
    for directory in (image_dir, mask_dir, split_dir, metadata_dir):
        directory.mkdir(parents=True, exist_ok=True)

    tree = fetch_tree(args.tree_url, timeout=args.timeout, retries=args.retries)
    by_class = numeric_image_paths(tree)
    counts = class_counts(args.count, args.extra_class)
    selected_by_class = {
        class_name: evenly_select(by_class[class_name], count)
        for class_name, count in counts.items()
    }
    selected = interleave(selected_by_class, args.extra_class)
    mask_threshold = threshold_fn(args.threshold_mode)

    manifest_rows: list[dict] = []
    split_ids: list[str] = []
    for item in selected:
        source_path = str(item["path"])
        image_id = Path(source_path).stem
        split_ids.append(image_id)
        download_url = f"{args.raw_base.rstrip('/')}/{source_path}"
        local_image = image_dir / f"{image_id}.jpg"
        local_mask = mask_dir / f"{image_id}_segmentation.png"

        if args.force or not local_image.exists():
            if args.download_mode == "blob-api":
                payload = fetch_blob(
                    str(item["sha"]),
                    api_base=args.blob_api_base,
                    timeout=args.timeout,
                    retries=args.retries,
                )
            else:
                payload = request_bytes(download_url, timeout=args.timeout, retries=args.retries)
            local_image.write_bytes(payload)

        with Image.open(local_image) as handle:
            image = handle.convert("RGB")
        pseudo_mask = fixed_lesion_proxy(
            image,
            threshold_fn=mask_threshold,
            min_object_frac=args.min_object_frac,
            max_object_frac=args.max_object_frac,
        )
        Image.fromarray(pseudo_mask.astype("uint8") * 255, mode="L").save(local_mask)

        manifest_rows.append(
            {
                "image_id": image_id,
                "class_name": item["class_name"],
                "source_path": source_path,
                "source_blob_sha": item["sha"],
                "source_size": item["size"],
                "download_url": download_url,
                "download_mode": args.download_mode,
                "local_image_path": str(local_image),
                "local_mask_path": str(local_mask),
                "local_sha256": sha256_file(local_image),
                "pseudo_mask_fraction": float(pseudo_mask.mean()),
            }
        )

    split_path = split_dir / f"{args.split_name}.txt"
    split_path.write_text("\n".join(split_ids) + "\n", encoding="utf-8")
    manifest_path = metadata_dir / f"{args.split_name}_manifest.csv"
    write_csv(manifest_rows, manifest_path)

    snapshot = {
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "source_tree_url": args.tree_url,
        "source_raw_base": args.raw_base,
        "source_blob_api_base": args.blob_api_base,
        "download_mode": args.download_mode,
        "source_head_sha": tree.get("sha", ""),
        "source_tree_truncated": bool(tree.get("truncated", False)),
        "generated_image_count": sum(len(rows) for rows in by_class.values()),
        "available_by_class": {class_name: len(rows) for class_name, rows in by_class.items()},
        "selected_by_class": counts,
        "split": str(split_path),
        "manifest": str(manifest_path),
        "pseudo_mask_source": "fixed deterministic color/threshold lesion proxy; no public SCa-Synth GT masks are used",
        "interpretation": "title-scope generated-image check only; not clinical segmentation or diagnostic preservation evidence",
    }
    (metadata_dir / f"{args.split_name}_source_snapshot.json").write_text(
        json.dumps(snapshot, indent=2),
        encoding="utf-8",
    )
    notes = f"""# Cancer-Net SCa-Synth `{args.split_name}` Subset

Prepared at `{snapshot["created_at"]}` from `catai9/Cancer-Net-SCa-Synth`.

## Contents

- Images: `{image_dir}`
- Pseudo masks: `{mask_dir}`
- Split: `{split_path}`
- Manifest: `{manifest_path}`
- Source commit/tree SHA: `{snapshot["source_head_sha"]}`

## Interpretation Guardrail

The public repository exposes generated dermoscopy images but not ground-truth lesion segmentation masks. The `masks/` files here are deterministic pseudo-lesion masks generated from each clean synthetic image for a bounded watermark stress test. They must not be used as clinical labels or diagnostic-preservation evidence.
"""
    (out_root / f"{args.split_name}_NOTES.md").write_text(notes, encoding="utf-8")
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
