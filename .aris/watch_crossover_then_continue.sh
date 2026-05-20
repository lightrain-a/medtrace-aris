#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
root="/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate"
state_file="$project_root/.aris/crossover_watch_state.json"
log_file="$project_root/.aris/crossover_watch.log"
eta_file="$project_root/.aris/crossover_eta.json"
poll_seconds="${ARIS_CROSSOVER_WATCH_POLL_SECONDS:-180}"

mkdir -p "$project_root/.aris"
echo "{\"started_at\":\"$(date -Iseconds)\",\"root\":\"$root\",\"status\":\"watching\"}" > "$state_file"

while true; do
  python "$project_root/scripts/estimate_crossover_eta.py" --root "$root" --json-out "$eta_file" >/dev/null 2>>"$log_file" || true

  if [[ -f "$root/summary.json" && -f "$root/candidate_crossover.json" ]]; then
    echo "[$(date -Iseconds)] crossover outputs complete; generating full frontier analysis" >> "$log_file"
    mkdir -p "$root/analysis_full"
    (
      cd "$project_root"
      .venv-medtrace/bin/python scripts/analyze_crossover_gate.py \
        --candidate-json "$root/candidate_crossover.json" \
        --attack jpeg70 \
        --output-dir "$root/analysis_full"
    ) >> "$log_file" 2>&1 || true

    echo "{\"finished_at\":\"$(date -Iseconds)\",\"root\":\"$root\",\"status\":\"continuing\"}" > "$state_file"
    bash "$project_root/.aris/continue_after_crossover.sh" >> "$log_file" 2>&1
    echo "{\"finished_at\":\"$(date -Iseconds)\",\"root\":\"$root\",\"status\":\"continued\"}" > "$state_file"
    exit 0
  fi

  sleep "$poll_seconds"
done
