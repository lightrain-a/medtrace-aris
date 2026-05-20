#!/usr/bin/env python3
from __future__ import annotations

import argparse
import random
import shutil
import subprocess
from pathlib import Path
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


VALIDATION_IMAGE_URL = "https://isic-archive.s3.amazonaws.com/challenges/2018/ISIC2018_Task1-2_Validation_Input.zip"
VALIDATION_MASK_URL = "https://isic-archive.s3.amazonaws.com/challenges/2018/ISIC2018_Task1_Validation_GroundTruth.zip"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prepare ISIC 2018 validation images and masks.")
    parser.add_argument("--data-root", default="/data/wyt/datasets/medtrace-aris/isic2018")
    parser.add_argument("--force-download", action="store_true")
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--smoke-count", type=int, default=32)
    parser.add_argument(
        "--downloader",
        choices=["auto", "requests", "curl", "wget"],
        default="auto",
        help="Download backend. auto prefers curl, then wget, then requests.",
    )
    return parser


def choose_downloader(preference: str) -> str:
    if preference != "auto":
        return preference
    if shutil.which("curl"):
        return "curl"
    if shutil.which("wget"):
        return "wget"
    return "requests"


def remote_content_length(url: str) -> int | None:
    try:
        import requests

        response = requests.head(url, allow_redirects=True, timeout=30)
        response.raise_for_status()
        value = response.headers.get("Content-Length")
        return int(value) if value else None
    except Exception:
        return None


def needs_download(url: str, dest: Path, force: bool = False) -> bool:
    if force:
        return True
    if not dest.exists():
        return True
    remote_size = remote_content_length(url)
    if remote_size is None:
        return False
    return dest.stat().st_size != remote_size


def download_requests(url: str, dest: Path, force: bool = False) -> None:
    if not needs_download(url, dest, force=force):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    import requests

    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        with open(tmp, "wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)
    tmp.replace(dest)


def download_curl(url: str, dest: Path, force: bool = False) -> None:
    if not needs_download(url, dest, force=force):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if force and dest.exists():
        dest.unlink()
    cmd = [
        "curl",
        "-L",
        "--fail",
        "--retry",
        "5",
        "--retry-delay",
        "2",
        "-C",
        "-",
        "-o",
        str(dest),
        url,
    ]
    subprocess.run(cmd, check=True)


def download_wget(url: str, dest: Path, force: bool = False) -> None:
    if not needs_download(url, dest, force=force):
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if force and dest.exists():
        dest.unlink()
    cmd = ["wget", "-c", "-O", str(dest), url]
    subprocess.run(cmd, check=True)


def download(url: str, dest: Path, force: bool = False, downloader: str = "auto") -> None:
    backend = choose_downloader(downloader)
    if backend == "curl":
        download_curl(url, dest, force=force)
    elif backend == "wget":
        download_wget(url, dest, force=force)
    else:
        download_requests(url, dest, force=force)


def extract(zip_path: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(out_dir)


def flatten_validation_tree(source_root: Path, target_dir: Path, suffix: str) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    for path in source_root.rglob(f"*{suffix}"):
        if path.is_file():
            shutil.copy2(path, target_dir / path.name)


def write_split(ids: list[str], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        for image_id in ids:
            handle.write(f"{image_id}\n")


def main() -> None:
    args = build_parser().parse_args()
    data_root = Path(args.data_root).expanduser()
    if not data_root.is_absolute():
        data_root = (ROOT / data_root).resolve()
    raw_root = data_root / "raw"
    extracted_root = data_root / "extracted_validation"

    image_zip = raw_root / "ISIC2018_Task1-2_Validation_Input.zip"
    mask_zip = raw_root / "ISIC2018_Task1_Validation_GroundTruth.zip"

    download(VALIDATION_IMAGE_URL, image_zip, force=args.force_download, downloader=args.downloader)
    download(VALIDATION_MASK_URL, mask_zip, force=args.force_download, downloader=args.downloader)

    extract(image_zip, extracted_root / "images")
    extract(mask_zip, extracted_root / "masks")

    flatten_validation_tree(extracted_root / "images", data_root / "images", ".jpg")
    flatten_validation_tree(extracted_root / "masks", data_root / "masks", ".png")

    ids = sorted(p.stem for p in (data_root / "images").glob("ISIC_*.jpg"))
    rng = random.Random(args.seed)
    smoke_count = min(args.smoke_count, len(ids))
    smoke_ids = sorted(rng.sample(ids, smoke_count))

    write_split(ids, data_root / "splits" / "validation100.txt")
    write_split(smoke_ids, data_root / "splits" / "smoke32.txt")

    print(f"prepared_images={len(ids)}")
    print(f"prepared_masks={len(list((data_root / 'masks').glob('ISIC_*_segmentation.png')))}")
    print(f"smoke_ids={len(smoke_ids)}")
    print(data_root / "splits" / "smoke32.txt")


if __name__ == "__main__":
    main()
