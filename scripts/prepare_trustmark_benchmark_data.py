#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
DIV2K_VALID_HR_URL = "http://data.vision.ee.ethz.ch/cvl/DIV2K/DIV2K_valid_HR.zip"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Prepare small generic benchmark subsets for the TrustMark generalization check."
    )
    parser.add_argument("--root", default="/data/wyt/datasets/medtrace-aris/trustmark_benchmark_generalization")
    parser.add_argument("--output-dir", default="/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization")
    parser.add_argument("--max-per-dataset", type=int, default=32)
    parser.add_argument("--download-div2k", action="store_true")
    parser.add_argument("--div2k-url", default=DIV2K_VALID_HR_URL)
    parser.add_argument("--clic-dir", default="", help="Optional existing CLIC image directory.")
    parser.add_argument("--metface-dir", default="", help="Optional existing MetFace image directory.")
    parser.add_argument("--force-extract", action="store_true")
    return parser


def run_curl(url: str, output: Path) -> tuple[bool, str]:
    output.parent.mkdir(parents=True, exist_ok=True)
    command = ["curl", "-L", "--fail", "--continue-at", "-", "--output", str(output), url]
    try:
        completed = subprocess.run(command, check=False, text=True, capture_output=True)
    except FileNotFoundError:
        return False, "curl not found"
    if completed.returncode != 0:
        return False, (completed.stderr or completed.stdout or f"curl exited {completed.returncode}").strip()
    return True, "downloaded"


def extract_zip(zip_path: Path, extract_root: Path, force: bool) -> tuple[bool, str]:
    if not zip_path.exists():
        return False, f"missing archive: {zip_path}"
    marker = extract_root / ".extract_complete"
    if marker.exists() and not force:
        return True, "already extracted"
    if force and extract_root.exists():
        shutil.rmtree(extract_root)
    extract_root.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(extract_root)
    marker.write_text(datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"), encoding="utf-8")
    return True, "extracted"


def image_files(root: Path, max_count: int) -> list[Path]:
    if not root.exists():
        return []
    paths = sorted(path for path in root.rglob("*") if path.suffix.lower() in IMAGE_EXTS)
    if max_count > 0:
        paths = paths[:max_count]
    return paths


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["dataset", "image_id", "image_path"]
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def dataset_rows(dataset: str, root: Path, max_count: int) -> list[dict]:
    return [
        {"dataset": dataset, "image_id": path.stem, "image_path": str(path.resolve())}
        for path in image_files(root, max_count)
    ]


def main() -> None:
    args = build_parser().parse_args()
    root = Path(args.root)
    out_dir = Path(args.output_dir)
    status: dict[str, object] = {
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "root": str(root),
        "max_per_dataset": args.max_per_dataset,
        "datasets": {},
        "blockers": [],
    }

    div2k_zip = root / "div2k" / "raw" / "DIV2K_valid_HR.zip"
    div2k_extract = root / "div2k" / "extracted"
    if args.download_div2k and not div2k_zip.exists():
        ok, note = run_curl(args.div2k_url, div2k_zip)
        status["datasets"]["div2k_download"] = {"ok": ok, "note": note, "url": args.div2k_url}  # type: ignore[index]
        if not ok:
            status["blockers"].append(f"DIV2K download failed: {note}")  # type: ignore[union-attr]
    elif div2k_zip.exists():
        status["datasets"]["div2k_download"] = {"ok": True, "note": "archive already present", "url": args.div2k_url}  # type: ignore[index]
    else:
        status["blockers"].append("DIV2K archive absent; rerun with --download-div2k to fetch official validation HR zip.")  # type: ignore[union-attr]

    div2k_ok, div2k_note = extract_zip(div2k_zip, div2k_extract, force=args.force_extract)
    status["datasets"]["div2k_extract"] = {"ok": div2k_ok, "note": div2k_note}  # type: ignore[index]

    rows: list[dict] = []
    div2k_rows = dataset_rows("div2k_valid_hr", div2k_extract, args.max_per_dataset)
    rows.extend(div2k_rows)
    status["datasets"]["div2k_valid_hr"] = {"num_images": len(div2k_rows), "root": str(div2k_extract)}  # type: ignore[index]

    if args.clic_dir:
        clic_root = Path(args.clic_dir)
        clic_rows = dataset_rows("clic", clic_root, args.max_per_dataset)
        rows.extend(clic_rows)
        status["datasets"]["clic"] = {"num_images": len(clic_rows), "root": str(clic_root)}  # type: ignore[index]
        if not clic_rows:
            status["blockers"].append(f"CLIC directory has no supported images: {clic_root}")  # type: ignore[union-attr]
    else:
        status["blockers"].append("CLIC not staged; provide --clic-dir after downloading an official CLIC validation image set.")  # type: ignore[union-attr]

    if args.metface_dir:
        metface_root = Path(args.metface_dir)
        metface_rows = dataset_rows("metface", metface_root, args.max_per_dataset)
        rows.extend(metface_rows)
        status["datasets"]["metface"] = {"num_images": len(metface_rows), "root": str(metface_root)}  # type: ignore[index]
        if not metface_rows:
            status["blockers"].append(f"MetFace directory has no supported images: {metface_root}")  # type: ignore[union-attr]
    else:
        status["blockers"].append("MetFace not staged; provide --metface-dir if an accessible copy is available.")  # type: ignore[union-attr]

    manifest = out_dir / "generic_benchmark_manifest.csv"
    write_csv(rows, manifest)
    status["manifest"] = str(manifest)
    status["num_images"] = len(rows)
    status_path = out_dir / "generic_benchmark_prep_status.json"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    with open(status_path, "w", encoding="utf-8") as handle:
        json.dump(status, handle, indent=2)
    print(json.dumps(status, indent=2))
    if not rows:
        sys.exit(2)


if __name__ == "__main__":
    main()
