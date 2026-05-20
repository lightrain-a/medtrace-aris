#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
run_root="$project_root/.aris/runs"
todo_file="$project_root/.aris/TODO_QUEUE.md"
state_file="$project_root/.aris/autopilot_supervisor_state.json"
log_file="$project_root/.aris/autopilot_supervisor.log"
sidecar_run_root="$project_root/.aris/sidecar_runs"
remote_231_progress="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/progress.json"
remote_231_status="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/remote_status.json"
remote_231_watcher_pid="$project_root/.aris/remote_231_proxy_aware_scaleup_watcher.pid"
poll_seconds="${ARIS_AUTOPILOT_POLL_SECONDS:-300}"
cooldown_seconds="${ARIS_AUTOPILOT_COOLDOWN_SECONDS:-120}"
sidecar_seconds="${ARIS_AUTOPILOT_SIDECAR_SECONDS:-1800}"
remote_status_max_age_seconds="${ARIS_REMOTE_STATUS_MAX_AGE_SECONDS:-900}"
failure_threshold="${ARIS_AUTOPILOT_FAILURE_THRESHOLD:-3}"
failure_window_seconds="${ARIS_AUTOPILOT_FAILURE_WINDOW_SECONDS:-3600}"
failure_backoff_seconds="${ARIS_AUTOPILOT_FAILURE_BACKOFF_SECONDS:-1800}"

mkdir -p "$project_root/.aris" "$run_root"

json_state() {
  local status="$1"
  local detail="$2"
  printf '{"updated_at":"%s","status":"%s","detail":"%s"}\n' "$(date -Iseconds)" "$status" "$detail" > "$state_file"
}

latest_run_dir() {
  readlink -f "$run_root/latest" 2>/dev/null || true
}

run_dir_is_active() {
  local latest pid session pane_dead
  latest="$1"
  [[ -n "$latest" ]] || return 1

  pid="$(cat "$latest/pid" 2>/dev/null || true)"
  if [[ -n "${pid:-}" ]] && ps -p "$pid" >/dev/null 2>&1; then
    return 0
  fi

  session="$(awk -F= '$1=="session"{print $2; exit}' "$latest/launch_meta.txt" 2>/dev/null || true)"
  if [[ -n "${session:-}" ]] && tmux has-session -t "$session" 2>/dev/null; then
    pane_dead="$(tmux list-panes -t "$session" -F '#{pane_dead}' 2>/dev/null | head -n 1 || true)"
    [[ "$pane_dead" != "1" ]] && return 0
  fi

  return 1
}

run_is_active() {
  run_dir_is_active "$(latest_run_dir)"
}

sidecar_run_is_active() {
  run_dir_is_active "$(readlink -f "$sidecar_run_root/latest" 2>/dev/null || true)"
}

remote_experiment_is_active() {
  local remote_alive watcher_pid

  remote_alive="$(python3 - "$remote_231_status" "$remote_231_progress" "$remote_status_max_age_seconds" <<'PY' 2>/dev/null || true
import json
import os
import sys
import time

try:
    status_path, progress_path, max_age = sys.argv[1], sys.argv[2], int(sys.argv[3])
    if not os.path.exists(status_path):
        raise SystemExit
    if time.time() - os.path.getmtime(status_path) > max_age:
        raise SystemExit
    try:
        with open(progress_path, "r", encoding="utf-8") as handle:
            progress = json.load(handle)
        if progress.get("status") == "complete":
            raise SystemExit
    except FileNotFoundError:
        pass
    with open(status_path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    print("yes" if data.get("remote_process_alive") else "")
except Exception:
    pass
PY
)"
  watcher_pid="$(cat "$remote_231_watcher_pid" 2>/dev/null || true)"

  if [[ -n "$remote_alive" ]]; then
    return 0
  fi
  if [[ -n "$watcher_pid" ]] && ps -p "$watcher_pid" >/dev/null 2>&1; then
    return 0
  fi
  return 1
}

recent_sidecar_launch() {
  local latest marker now then
  latest="$(readlink -f "$sidecar_run_root/latest" 2>/dev/null || true)"
  [[ -n "$latest" ]] || return 1
  marker="$latest/launch_meta.txt"
  [[ -f "$marker" ]] || return 1
  now="$(date +%s)"
  then="$(stat -c %Y "$marker" 2>/dev/null || echo 0)"
  (( now - then < sidecar_seconds ))
}

open_work_exists() {
  [[ -f "$todo_file" ]] || return 1
  awk -F'|' '
    NR > 2 {
      status=$4
      gsub(/^[ \t]+|[ \t]+$/, "", status)
      if (status == "DOING" || status == "TODO") found=1
    }
    END { exit found ? 0 : 1 }
  ' "$todo_file"
}

blocked_work_exists() {
  [[ -f "$todo_file" ]] || return 1
  awk -F'|' '
    NR > 2 {
      status=$4
      gsub(/^[ \t]+|[ \t]+$/, "", status)
      if (status == "BLOCKED") found=1
    }
    END { exit found ? 0 : 1 }
  ' "$todo_file"
}

recent_launch() {
  local latest marker now then
  latest="$(latest_run_dir)"
  [[ -n "$latest" ]] || return 1
  marker="$latest/launch_meta.txt"
  [[ -f "$marker" ]] || return 1
  now="$(date +%s)"
  then="$(stat -c %Y "$marker" 2>/dev/null || echo 0)"
  (( now - then < cooldown_seconds ))
}

recent_failure_count() {
  python3 - "$run_root" "$failure_window_seconds" <<'PY' 2>/dev/null || echo 0
import glob
import os
import sys
import time

run_root = sys.argv[1]
window_seconds = int(sys.argv[2])
cutoff = time.time() - window_seconds
failure_markers = (
    '"turn.failed"',
    "unexpected status 422",
    "Full-history forked agents inherit",
)

count = 0
for run_dir in glob.glob(os.path.join(run_root, "20*")):
    if not os.path.isdir(run_dir):
        continue
    marker = os.path.join(run_dir, "launch_meta.txt")
    try:
        launched_at = os.path.getmtime(marker)
    except OSError:
        launched_at = os.path.getmtime(run_dir)
    if launched_at < cutoff:
        continue

    tail = ""
    for filename in ("events.jsonl", "stderr.log"):
        path = os.path.join(run_dir, filename)
        try:
            size = os.path.getsize(path)
            with open(path, "rb") as handle:
                handle.seek(max(0, size - 65536))
                tail += handle.read().decode("utf-8", "replace")
        except OSError:
            pass
    if any(marker in tail for marker in failure_markers):
        count += 1

print(count)
PY
}

recent_failure_backoff() {
  local count
  count="$(recent_failure_count)"
  [[ "$count" =~ ^[0-9]+$ ]] || return 1
  (( count >= failure_threshold ))
}

echo "[$(date -Iseconds)] ARIS autopilot supervisor started" >> "$log_file"
json_state "started" "poll=${poll_seconds}s cooldown=${cooldown_seconds}s"

while true; do
  if run_is_active; then
    json_state "watching" "agent already active"
  elif remote_experiment_is_active; then
    if sidecar_run_is_active; then
      json_state "sidecar-active" "remote validation100 active; sidecar already running"
    elif recent_sidecar_launch; then
      json_state "experiment-running" "remote validation100 active; sidecar cooldown"
    elif open_work_exists; then
      echo "[$(date -Iseconds)] remote experiment active but sidecar work exists; launching sidecar round" >> "$log_file"
      json_state "launching-sidecar" "remote validation100 active; starting sidecar"
      bash "$project_root/.aris/continue_sidecar.sh" >> "$log_file" 2>&1 || true
      json_state "sidecar-launched" "sidecar round launched while experiment continues"
    else
      json_state "experiment-running" "remote validation100 experiment is active; no sidecar work"
    fi
  elif blocked_work_exists; then
    json_state "blocked" "TODO queue contains BLOCKED work; not relaunching automatically"
  elif ! open_work_exists; then
    json_state "complete" "no DOING or TODO rows remain"
  elif recent_failure_backoff; then
    failure_count="$(recent_failure_count)"
    echo "[$(date -Iseconds)] recent ARIS executor failures detected (${failure_count} in ${failure_window_seconds}s); backing off for ${failure_backoff_seconds}s" >> "$log_file"
    json_state "backoff" "recent executor failures=${failure_count}; suppressing relaunch for ${failure_backoff_seconds}s"
    sleep "$failure_backoff_seconds"
    continue
  elif recent_launch; then
    json_state "cooldown" "recent run launch detected"
  else
    echo "[$(date -Iseconds)] no active agent and open work exists; launching next ARIS round" >> "$log_file"
    json_state "launching" "starting .aris/continue_next.sh"
    bash "$project_root/.aris/continue_next.sh" >> "$log_file" 2>&1 || true
    json_state "launched" "next ARIS round launched; waiting for next health poll"
  fi

  sleep "$poll_seconds"
done
