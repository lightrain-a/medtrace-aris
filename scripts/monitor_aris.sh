#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/wyt/code/medtrace-aris"
RUN_META="$PROJECT_ROOT/.aris/runs/latest/launch_meta.txt"
RUN_PID_FILE="$PROJECT_ROOT/.aris/runs/latest/pid"
STATUS_FILE="$PROJECT_ROOT/.aris/BIBM_STATUS.md"
EVENTS_FILE="$PROJECT_ROOT/.aris/runs/latest/events.jsonl"
STDERR_FILE="$PROJECT_ROOT/.aris/runs/latest/stderr.log"

echo "=== ARIS Process ==="
if [[ -f "$RUN_PID_FILE" ]]; then
  pid="$(cat "$RUN_PID_FILE" 2>/dev/null || true)"
  echo "latest pid: ${pid:-<empty>}"
  if [[ -n "${pid:-}" ]] && ps -p "$pid" >/dev/null 2>&1; then
    ps -p "$pid" -o pid=,stat=,etime=,cmd=
  else
    echo "ARIS main process is not running."
  fi
else
  echo "No pid file found."
fi

echo
echo "=== tmux Sessions ==="
tmux ls 2>/dev/null || echo "No tmux sessions."

echo
echo "=== Latest Run Meta ==="
if [[ -f "$RUN_META" ]]; then
  sed -n '1,80p' "$RUN_META"
else
  echo "No launch_meta.txt found."
fi

echo
echo "=== Status Summary ==="
python3 - <<'PY'
from pathlib import Path
path = Path("/home/wyt/code/medtrace-aris/.aris/BIBM_STATUS.md")
if not path.exists():
    print("No BIBM_STATUS.md found.")
    raise SystemExit(0)
text = path.read_text()
for line in text.splitlines():
    if line.startswith("- Status:") or line.startswith("- Current phase:") or line.startswith("- Last updated:"):
        print(line)
PY

echo
echo "=== Latest Events (tail) ==="
if [[ -f "$EVENTS_FILE" ]]; then
  tail -n 12 "$EVENTS_FILE"
else
  echo "No events file found."
fi

echo
echo "=== Latest stderr (tail) ==="
if [[ -f "$STDERR_FILE" ]]; then
  tail -n 12 "$STDERR_FILE"
else
  echo "No stderr file found."
fi

echo
echo "=== GPU Processes ==="
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader,nounits 2>/dev/null || echo "No GPU processes or nvidia-smi unavailable."
