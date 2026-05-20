#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
session_name="aris_feishu_watcher"
log_file="$project_root/.aris/feishu_watcher.log"
meta_file="$project_root/.aris/feishu_watcher.meta"
pid_file="$project_root/.aris/feishu_watcher.pid"

tmux has-session -t "$session_name" 2>/dev/null && tmux kill-session -t "$session_name" || true

tmux new-session -d -s "$session_name" "bash -lc 'ARIS_FEISHU_FORCE_SEND_ON_START=1 node \"$project_root/.aris/feishu_watcher.js\" > \"$log_file\" 2>&1'"

pid="$(tmux list-panes -t "$session_name" -F '#{pane_pid}' | head -n 1)"
echo "$pid" > "$pid_file"
printf 'session=%s\npid=%s\nstarted_at=%s\n' "$session_name" "$pid" "$(date -Iseconds)" > "$meta_file"
cat "$meta_file"
