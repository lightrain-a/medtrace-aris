#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
remote_host="${ARIS_REMOTE_SCALEUP_HOST:-231}"
remote_root="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware"
local_root="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware"
package_root="/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package"
state_file="$project_root/.aris/remote_231_proxy_aware_scaleup_watch_state.json"
log_file="$project_root/.aris/remote_231_proxy_aware_scaleup_watch.log"
remote_status_file="$local_root/remote_status.json"
poll_seconds="${ARIS_REMOTE_SCALEUP_WATCH_POLL_SECONDS:-${ARIS_REMOTE_231_WATCH_POLL_SECONDS:-90}}"
feishu_config="/home/wyt/.config/aris/feishu.json"
continue_script="$project_root/.aris/continue_next.sh"

json_state() {
  local status="$1"
  local detail="$2"
  python3 - "$state_file" "$status" "$detail" <<'PY'
import json
import sys
from datetime import datetime, timezone

path, status, detail = sys.argv[1:4]
payload = {
    "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    "status": status,
    "detail": detail,
}
with open(path, "w", encoding="utf-8") as handle:
    json.dump(payload, handle, indent=2)
PY
}

send_feishu() {
  local title="$1"
  local markdown="$2"
  python3 - "$feishu_config" "$title" "$markdown" <<'PY'
import json
import sys
import urllib.request

cfg_path, title, markdown = sys.argv[1:4]
try:
    with open(cfg_path, "r", encoding="utf-8") as handle:
        cfg = json.load(handle)
except FileNotFoundError:
    raise SystemExit(0)
if cfg.get("mode") != "push" or not cfg.get("webhook_url"):
    raise SystemExit(0)
body = json.dumps(
    {
        "msg_type": "interactive",
        "card": {
            "header": {"title": {"tag": "plain_text", "content": title}, "template": "green"},
            "elements": [{"tag": "markdown", "content": markdown}],
        },
    }
).encode("utf-8")
req = urllib.request.Request(
    cfg["webhook_url"],
    data=body,
    headers={"Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(req, timeout=15) as resp:
    resp.read()
PY
}

agent_is_active() {
  local latest pid session pane_dead
  latest="$(readlink -f "$project_root/.aris/runs/latest" 2>/dev/null || true)"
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

sync_running_files() {
  rsync -az \
    --include='progress.json' \
    --include='launch_metadata.json' \
    --include='run_232_validation100.log' \
    --include='run_231_validation100.log' \
    --include='nohup.out' \
    --include='summary.partial.json' \
    --include='summary.json' \
    --include='per_variant_metrics.partial.csv' \
    --include='per_variant_metrics.csv' \
    --include='candidate_metrics.partial.csv' \
    --include='candidate_metrics.csv' \
    --include='candidate_crossover.partial.json' \
    --include='candidate_crossover.json' \
    --exclude='*' \
    "$remote_host:$remote_root/" "$local_root/" >/dev/null 2>&1 || true
}

write_remote_status() {
  local status="$1"
  local processed="$2"
  local total="$3"
  local remote_process="$4"
  local gpu_status="$5"
  python3 - "$remote_status_file" "$remote_host" "$remote_root" "$status" "$processed" "$total" "$remote_process" "$gpu_status" <<'PY'
import json
import sys
from datetime import datetime, timezone

path, host, remote_root, status, processed, total, remote_process, gpu_status = sys.argv[1:9]
remote_pid = ""
remote_cmd = ""
if remote_process.strip():
    parts = remote_process.strip().split(maxsplit=1)
    remote_pid = parts[0]
    remote_cmd = parts[1] if len(parts) > 1 else ""
payload = {
    "host": host,
    "remote_root": remote_root,
    "remote_python_pid": remote_pid,
    "remote_cmdline": remote_cmd,
    "remote_process_alive": bool(remote_pid),
    "progress_status": status,
    "processed_images": processed,
    "total_images": total,
    "gpu_status": gpu_status.strip(),
    "synced_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
}
with open(path, "w", encoding="utf-8") as handle:
    json.dump(payload, handle, indent=2)
PY
}

mkdir -p "$project_root/.aris" "$local_root" "$package_root"
if [[ ! -f "$local_root/started_at" ]]; then
  date -Iseconds > "$local_root/started_at"
fi
json_state "watching" "host=$remote_host root=$remote_root"
echo "[$(date -Iseconds)] watching $remote_host:$remote_root" >> "$log_file"

while true; do
  progress="$(ssh "$remote_host" "cat '$remote_root/progress.json' 2>/dev/null" || true)"
  status="$(python3 -c 'import json,sys; data=json.load(sys.stdin); print(data.get("status",""))' <<<"$progress" 2>/dev/null || true)"
  processed="$(python3 -c 'import json,sys; data=json.load(sys.stdin); print(data.get("processed_images","?"))' <<<"$progress" 2>/dev/null || true)"
  total="$(python3 -c 'import json,sys; data=json.load(sys.stdin); print(data.get("total_images","?"))' <<<"$progress" 2>/dev/null || true)"
  remote_process="$(ssh "$remote_host" "ps -eo pid=,comm=,args= | awk '\$2 ~ /^python/ && /scripts\\/eval_lcdp_search.py/ && /lcdp_search_validation100_proxy_aware/ {sub(/^[[:space:]]+/, \"\"); print; exit}'" 2>/dev/null || true)"
  gpu_status="$(ssh "$remote_host" "nvidia-smi --query-gpu=index,utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits 2>/dev/null | head -n 1" 2>/dev/null || true)"

  sync_running_files
  write_remote_status "$status" "$processed" "$total" "$remote_process" "$gpu_status"

  if [[ "$status" == "complete" ]]; then
    echo "[$(date -Iseconds)] remote complete; syncing results" >> "$log_file"
    json_state "syncing" "complete $processed/$total; syncing results"
    rsync -az "$remote_host:$remote_root/" "$local_root/"
    python3 "$project_root/scripts/build_scaleup_package.py" \
      --run-dir "$local_root" \
      --output-dir "$package_root" \
      --split "/data/wyt/datasets/medtrace-aris/isic2018/splits/validation100.txt" \
      --primary-variant lcdp_proxy_drop_0.005 \
      --baseline-variant plain_mask_scaling \
      --bootstrap-iters 1000 \
      --audit-limit 4
    json_state "complete" "synced $processed/$total from $remote_host and rebuilt package"
    send_feishu \
      "ARIS remote ${remote_host} scale-up complete" \
      "**Experiment**: proxy-aware LCDP validation100\n**Host**: ${remote_host}\n**Progress**: ${processed}/${total}\n**Local output**: \`${local_root}\`\n**Package**: \`${package_root}\`"
    if ! agent_is_active; then
      echo "[$(date -Iseconds)] no active agent; launching continuation after remote completion" >> "$log_file"
      bash "$continue_script" >> "$log_file" 2>&1 || true
    else
      echo "[$(date -Iseconds)] active agent already present; watcher will not launch another" >> "$log_file"
    fi
    echo "[$(date -Iseconds)] synced, packaged, and notified" >> "$log_file"
    exit 0
  fi

  if [[ -n "$progress" ]]; then
    json_state "watching" "remote status=$status progress=$processed/$total"
  else
    json_state "missing" "remote progress unavailable"
  fi
  sleep "$poll_seconds"
done
