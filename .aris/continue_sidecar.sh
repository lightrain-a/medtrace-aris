#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
run_root="$project_root/.aris/sidecar_runs"
ts="$(date +%Y%m%d_%H%M%S)"
run_dir="$run_root/$ts"
prompt_file="$project_root/.aris/continue_sidecar.md"
session_name="aris_sidecar_${ts}"

mkdir -p "$run_dir"
ln -sfn "$run_dir" "$run_root/latest"

if [[ -x "$project_root/.aris/update_execution_snapshot.sh" ]]; then
  "$project_root/.aris/update_execution_snapshot.sh" >/dev/null 2>&1 || true
fi
if [[ -x "$project_root/.aris/update_sidecar_tasks.sh" ]]; then
  "$project_root/.aris/update_sidecar_tasks.sh" >/dev/null 2>&1 || true
fi

tmux new-session -d -s "$session_name" "bash -lc 'cd \"$project_root\" && ARIS_CODEX_TIMEOUT_SECONDS=\"${ARIS_SIDECAR_TIMEOUT_SECONDS:-900}\" \"$project_root/.aris/run_codex_exec_logged.sh\" \"$project_root\" \"$run_dir\" \"$prompt_file\" sidecar_continue'"

tmux_pid="$(tmux list-panes -t "$session_name" -F '#{pane_pid}' | head -n 1)"
echo "$tmux_pid" > "$run_dir/pid"
printf 'run_dir=%s\npid=%s\nsession=%s\nstarted_at=%s\ntrigger=sidecar_continue\nprompt=%s\n' "$run_dir" "$tmux_pid" "$session_name" "$(date -Iseconds)" "$prompt_file" | tee "$run_dir/launch_meta.txt"
echo "Started ARIS sidecar run in tmux session: $session_name (pid=$tmux_pid)"
