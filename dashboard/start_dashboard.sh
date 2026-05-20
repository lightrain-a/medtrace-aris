#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
log_file="$project_root/.aris/dashboard.log"
pid_file="$project_root/.aris/dashboard.pid"
meta_file="$project_root/.aris/dashboard.meta"
session_name="aris_dashboard"

tmux has-session -t "$session_name" 2>/dev/null && tmux kill-session -t "$session_name" || true

tmux new-session -d -s "$session_name" "bash -lc 'node \"$project_root/dashboard/server.js\" > \"$log_file\" 2>&1'"

pid="$(tmux list-panes -t "$session_name" -F '#{pane_pid}' | head -n 1)"
echo "$pid" > "$pid_file"
printf 'session=%s\npid=%s\nstarted_at=%s\nurl=http://127.0.0.1:3217\n' "$session_name" "$pid" "$(date -Iseconds)" > "$meta_file"
cat "$meta_file"
