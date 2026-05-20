#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
out="$project_root/.aris/SIDECAR_TASKS.md"
snapshot="$project_root/.aris/EXECUTION_SNAPSHOT.md"
todo="$project_root/.aris/TODO_QUEUE.md"

{
  echo "# ARIS Sidecar Task Sheet"
  echo
  echo "- Updated: \`$(date -Iseconds)\`"
  echo "- Purpose: compact, bounded task sheet for sidecar Codex rounds."
  echo
  echo "## Read Budget"
  echo
  echo "- Read this file and \`.aris/EXECUTION_SNAPSHOT.md\` first."
  echo "- Do not dump full \`.aris/TODO_QUEUE.md\`, \`.aris/BIBM_STATUS.md\`, or \`.aris/remote_gpu_jobs.md\`."
  echo "- If editing a state file, use targeted \`rg -n\` plus a small line window around the exact target."
  echo "- Apply documentation hygiene: update compact state files frequently, but edit paper-facing markdown only for material method/evidence/claim changes."
  echo "- Archive superseded status as concise round logs under \`.aris/logs/rounds/\`."
  echo "- For LCDP parameter work, read \`LCDP_PARAMETER_BOUNDARY.md\` first and avoid repeating recorded boundary reselections."
  echo "- Max one concrete action per sidecar round; no long experiments."
  echo
  echo "## Live Experiment Summary"
  echo
  if [[ -f "$snapshot" ]]; then
    grep -E '^- `(validation100|t030_)' "$snapshot" | sed -n '1,16p' || true
  else
    echo "- Snapshot missing; run \`.aris/update_execution_snapshot.sh\` first."
  fi
  echo
  echo "## Preferred Sidecar Actions"
  echo
  if [[ -f "$todo" ]]; then
    awk -F'|' '
      function trim(s){gsub(/^[ \t]+|[ \t]+$/, "", s); return s}
      NR > 2 {
        id=trim($2); status=trim($4); task=trim($6); target=trim($8)
        if (id ~ /^(T021|T022|T023|T027|T028|T029|T030)$/) {
          printf("- `%s` `%s`: %s Target: %s\n", id, status, task, target)
        }
      }
    ' "$todo"
  else
    echo "- TODO queue missing."
  fi
  echo
  echo "## Hard Stops"
  echo
  echo "- Do not start/stop/migrate GPU jobs from sidecar."
  echo "- Do not read more than 100 lines from any one long markdown file."
  echo "- End after updating state or one lightweight artifact."
} > "$out"

echo "$out"
