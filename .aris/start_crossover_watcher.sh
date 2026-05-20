#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
session_name="aris_crossover_watcher"
log_file="$project_root/.aris/crossover_watch.log"
pid_file="$project_root/.aris/crossover_watcher.pid"

tmux has-session -t "$session_name" 2>/dev/null && tmux kill-session -t "$session_name" || true
tmux new-session -d -s "$session_name" "bash -lc 'cd \"$project_root\" && bash \"$project_root/.aris/watch_crossover_then_continue.sh\" >> \"$log_file\" 2>&1'"
pid="$(tmux list-panes -t "$session_name" -F '#{pane_pid}' | head -n 1)"
echo "$pid" > "$pid_file"
printf 'session=%s\npid=%s\nstarted_at=%s\nlog=%s\n' "$session_name" "$pid" "$(date -Iseconds)" "$log_file"
