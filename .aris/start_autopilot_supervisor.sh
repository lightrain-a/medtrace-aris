#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
session_name="aris_autopilot_supervisor"

tmux kill-session -t "$session_name" 2>/dev/null || true
tmux new-session -d -s "$session_name" "bash -lc 'cd \"$project_root\" && ARIS_AUTOPILOT_POLL_SECONDS=\"${ARIS_AUTOPILOT_POLL_SECONDS:-300}\" ARIS_AUTOPILOT_SIDECAR_SECONDS=\"${ARIS_AUTOPILOT_SIDECAR_SECONDS:-1800}\" bash .aris/autopilot_supervisor.sh >> .aris/autopilot_supervisor.log 2>&1'"

pid="$(tmux list-panes -t "$session_name" -F '#{pane_pid}' | head -n 1)"
echo "$pid" > "$project_root/.aris/autopilot_supervisor.pid"
printf 'session=%s\npid=%s\nstarted_at=%s\npoll_seconds=%s\nsidecar_seconds=%s\nsidecar_timeout_seconds=%s\n' "$session_name" "$pid" "$(date -Iseconds)" "${ARIS_AUTOPILOT_POLL_SECONDS:-300}" "${ARIS_AUTOPILOT_SIDECAR_SECONDS:-1800}" "${ARIS_SIDECAR_TIMEOUT_SECONDS:-900}" | tee "$project_root/.aris/autopilot_supervisor.meta"
