#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import time


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Estimate finish time for the smoke32 crossover evaluator.")
    parser.add_argument("--root", default="/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate")
    parser.add_argument("--total", type=int, default=32)
    parser.add_argument("--json-out", default="")
    return parser


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def parse_datetime(value: str) -> datetime | None:
    if not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip())
    except ValueError:
        return None


def estimate(root: Path, total: int) -> dict:
    final_summary = read_json(root / "summary.json")
    partial_summary = read_json(root / "summary.partial.json")
    summary = final_summary or partial_summary
    processed = int(summary.get("num_images") or 0)
    started_at = parse_datetime(read_text(root / "started_at"))
    finished_at = read_text(root / "finished_at").strip()
    exit_code = read_text(root / "exit_code").strip()
    log_text = read_text(root / "run.log")
    resume_match = re.search(r"Resuming with (\d+) completed images", log_text)
    initial_completed = int(resume_match.group(1)) if resume_match else 0

    now = datetime.now(started_at.tzinfo) if started_at else datetime.now().astimezone()
    active_processed = max(processed - initial_completed, 0)
    elapsed_seconds = max((now - started_at).total_seconds(), 0.0) if started_at else 0.0
    seconds_per_image = elapsed_seconds / active_processed if active_processed else None
    remaining = max(total - processed, 0)
    eta_at = None
    if finished_at:
        eta_at = finished_at
    elif seconds_per_image and remaining:
        eta_at = datetime.fromtimestamp(time.time() + remaining * seconds_per_image, now.tzinfo).isoformat(timespec="seconds")

    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "root": str(root),
        "started_at": started_at.isoformat(timespec="seconds") if started_at else "",
        "finished_at": finished_at,
        "exit_code": exit_code,
        "processed": processed,
        "total": total,
        "initial_completed": initial_completed,
        "active_processed": active_processed,
        "remaining": remaining,
        "elapsed_seconds": round(elapsed_seconds, 3),
        "seconds_per_image": round(seconds_per_image, 3) if seconds_per_image else None,
        "eta_at": eta_at,
        "complete": bool(final_summary),
    }


def main() -> None:
    args = build_parser().parse_args()
    payload = estimate(Path(args.root), args.total)
    text = json.dumps(payload, indent=2)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
