#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 4 ]]; then
  echo "usage: run_codex_exec_logged.sh PROJECT_ROOT RUN_DIR PROMPT_FILE SOURCE" >&2
  exit 2
fi

project_root="$1"
run_dir="$2"
prompt_file="$3"
source="$4"
model="${ARIS_CODEX_MODEL:-gpt-5.5}"
timeout_seconds="${ARIS_CODEX_TIMEOUT_SECONDS:-}"
events_file="$project_root/.aris/meta/events.jsonl"
session="$(basename "$run_dir")"

mkdir -p "$run_dir" "$project_root/.aris/meta"

python3 "$project_root/.aris/log_event.py" "$events_file" session_start \
  "session=$session" \
  "source=$source" \
  "model=$model" \
  "prompt=$prompt_file"
python3 "$project_root/.aris/log_event.py" "$events_file" skill_invoke \
  "session=$session" \
  "source=$source" \
  "skill=neat-freak"

# `codex exec` is non-interactive JSON mode. When launched inside a detached
# tmux pane, inherited tmux variables can trigger terminal/client probes that
# are useless here and occasionally fragile.
unset TMUX TMUX_PANE
export TERM=dumb
export NO_COLOR=1

set +e
codex_cmd=(
  codex exec
  -C "$project_root"
  --model "$model"
  --skip-git-repo-check
  --dangerously-bypass-approvals-and-sandbox
  --json
  -o "$run_dir/last_message.txt"
  -
)
if [[ -n "$timeout_seconds" ]]; then
  timeout --preserve-status --kill-after=30s "$timeout_seconds" "${codex_cmd[@]}" < "$prompt_file" > "$run_dir/events.jsonl" 2> "$run_dir/stderr.log"
else
  "${codex_cmd[@]}" < "$prompt_file" > "$run_dir/events.jsonl" 2> "$run_dir/stderr.log"
fi
rc=$?
set -e

python3 "$project_root/.aris/log_event.py" "$events_file" session_end \
  "session=$session" \
  "source=$source" \
  "model=$model" \
  "exit_code=$rc"

exit "$rc"
