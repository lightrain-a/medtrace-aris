#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
remote_host="232"
remote_root="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware"
local_root="/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware"
state_file="$project_root/.aris/remote_232_proxy_aware_watch_state.json"
log_file="$project_root/.aris/remote_232_proxy_aware_watch.log"
poll_seconds="${ARIS_REMOTE_232_WATCH_POLL_SECONDS:-60}"
feishu_config="/home/wyt/.config/aris/feishu.json"

json_state() {
  local status="$1"
  local detail="$2"
  python3 - "$state_file" "$status" "$detail" <<'PY'
import json
import sys
from datetime import datetime, timezone

path, status, detail = sys.argv[1:4]
payload = {
    "updated_at": datetime.now(timezone.utc).astimezone().isoformat(),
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

mkdir -p "$project_root/.aris" "$local_root"
json_state "watching" "host=$remote_host root=$remote_root"
echo "[$(date -Iseconds)] watching $remote_host:$remote_root" >> "$log_file"

while true; do
  progress="$(ssh "$remote_host" "cat '$remote_root/progress.json' 2>/dev/null" || true)"
  status="$(python3 -c 'import json,sys; data=json.load(sys.stdin); print(data.get("status",""))' <<<"$progress" 2>/dev/null || true)"
  processed="$(python3 -c 'import json,sys; data=json.load(sys.stdin); print(data.get("processed_images","?"))' <<<"$progress" 2>/dev/null || true)"
  total="$(python3 -c 'import json,sys; data=json.load(sys.stdin); print(data.get("total_images","?"))' <<<"$progress" 2>/dev/null || true)"

  if [[ "$status" == "complete" ]]; then
    echo "[$(date -Iseconds)] remote complete; syncing results" >> "$log_file"
    json_state "syncing" "complete $processed/$total; syncing results"
    rsync -az "$remote_host:$remote_root/" "$local_root/"
    json_state "complete" "synced $processed/$total from $remote_host"
    send_feishu \
      "ARIS remote 232 experiment complete" \
      "**Experiment**: proxy-aware LCDP smoke32\n**Host**: 232\n**Progress**: ${processed}/${total}\n**Local output**: \`${local_root}\`\n**Next**: ARIS can analyze the summary and continue T024/T025."
    echo "[$(date -Iseconds)] synced and notified" >> "$log_file"
    exit 0
  fi

  if [[ -n "$progress" ]]; then
    json_state "watching" "remote status=$status progress=$processed/$total"
  else
    json_state "missing" "remote progress unavailable"
  fi
  sleep "$poll_seconds"
done
