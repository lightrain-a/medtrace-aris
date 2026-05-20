#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
pid_file="$project_root/.aris/remote_231_proxy_aware_scaleup_watcher.pid"
log_file="$project_root/.aris/remote_231_proxy_aware_scaleup_watch.log"

mkdir -p "$project_root/.aris"
if [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
  echo "Watcher already running with PID $(cat "$pid_file")"
  exit 0
fi

setsid bash "$project_root/.aris/watch_remote_231_proxy_aware_scaleup.sh" >> "$log_file" 2>&1 < /dev/null &
echo "$!" > "$pid_file"
sleep 1
if kill -0 "$(cat "$pid_file")" 2>/dev/null; then
  echo "Started watcher PID $(cat "$pid_file")"
else
  echo "Watcher failed to stay running; see $log_file" >&2
  exit 1
fi
