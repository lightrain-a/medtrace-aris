#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    if len(sys.argv) < 3:
        raise SystemExit("usage: log_event.py EVENTS_JSONL EVENT [key=value ...]")

    path = Path(sys.argv[1])
    event = sys.argv[2]
    payload: dict[str, object] = {
        "ts": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "event": event,
    }
    for item in sys.argv[3:]:
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        payload[key] = value

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
