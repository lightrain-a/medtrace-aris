#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
run_root="$project_root/.aris/runs"
ts="$(date +%Y%m%d_%H%M%S)"
run_dir="$run_root/$ts"
prompt_file="$project_root/.aris/continue_after_crossover.md"
session_name="aris_after_crossover_${ts}"

mkdir -p "$run_dir"
ln -sfn "$run_dir" "$run_root/latest"

tmux new-session -d -s "$session_name" "bash -lc 'cd \"$project_root\" && codex exec -C \"$project_root\" --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox --json -o \"$run_dir/last_message.txt\" - < \"$prompt_file\" > \"$run_dir/events.jsonl\" 2> \"$run_dir/stderr.log\"'"

tmux_pid="$(tmux list-panes -t "$session_name" -F '#{pane_pid}' | head -n 1)"
echo "$tmux_pid" > "$run_dir/pid"
printf 'run_dir=%s\npid=%s\nsession=%s\nstarted_at=%s\ntrigger=after_crossover\n' "$run_dir" "$tmux_pid" "$session_name" "$(date -Iseconds)" | tee "$run_dir/launch_meta.txt"
echo "Started after-crossover Codex run in tmux session: $session_name (pid=$tmux_pid)"
