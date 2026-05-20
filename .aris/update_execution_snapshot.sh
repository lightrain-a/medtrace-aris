#!/usr/bin/env bash
set -euo pipefail

project_root="/home/wyt/code/medtrace-aris"
snapshot="$project_root/.aris/EXECUTION_SNAPSHOT.md"
remote_host="${ARIS_REMOTE_SCALEUP_HOST:-232}"
tmp_remote="$(mktemp)"

remote_ok=0
if ssh -o BatchMode=yes -o ConnectTimeout=5 "$remote_host" 'true' >/dev/null 2>&1; then
  remote_ok=1
  ssh "$remote_host" 'python3 - <<'"'"'PY'"'"'
import json
import pathlib
import shlex
import subprocess


def active_tmux_sessions():
    try:
        raw = subprocess.check_output(["bash", "-lc", "tmux ls 2>/dev/null || true"], text=True)
    except Exception:
        return set()
    return {line.split(":", 1)[0] for line in raw.splitlines() if line.strip()}


def active_output_dirs():
    try:
        raw = subprocess.check_output(
            [
                "bash",
                "-lc",
                "ps -eo args= | grep -E \"scripts/eval_(lcdp_search|trustmark_benchmark_generalization)\\.py\" | grep -v grep || true",
            ],
            text=True,
        )
    except Exception:
        return set()
    outputs = set()
    for line in raw.splitlines():
        try:
            parts = shlex.split(line)
        except ValueError:
            continue
        for idx, token in enumerate(parts[:-1]):
            if token == "--output-dir":
                outputs.add(parts[idx + 1])
    return outputs


def expected_session(name):
    if name == "validation100":
        return "aris_validation100_proxy_aware_232"
    if name.startswith("t030_"):
        session = name
        if session.endswith("_parallel_232"):
            session = session[: -len("_parallel_232")] + "_232"
        return f"aris_{session}"
    return ""

def read_progress(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return {
            "status": data.get("status", ""),
            "processed": data.get("processed_images", data.get("processed", "")),
            "total": data.get("total_images", data.get("total", "")),
            "current": data.get("current_image_id", ""),
            "updated": data.get("updated_at", ""),
        }
    except Exception:
        return None

items = []
active_sessions = active_tmux_sessions()
active_outputs = active_output_dirs()
items.append((
    "validation100",
    "/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware",
    read_progress("/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/progress.json"),
))
base = pathlib.Path("/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization")
for progress in sorted(base.glob("t030_div2k32*_parallel_232/progress.json")):
    items.append((progress.parent.name, str(progress.parent), read_progress(progress)))

print("## Remote 232 Progress")
for name, out_dir, progress in items:
    session = expected_session(name)
    active = bool((session and session in active_sessions) or out_dir in active_outputs)
    if not progress:
        state = "active" if active else "inactive"
        print(f"- `{name}`: no progress yet, session `{state}`; output `{out_dir}`")
        continue
    raw_status = progress.get("status", "")
    if raw_status == "complete":
        status = "complete"
    elif active:
        status = raw_status or "running"
    elif raw_status in {"", "running", "active", "in_progress"}:
        status = "stale-partial/stopped"
    else:
        status = f"stale-partial/{raw_status or 'unknown'}"
    processed = progress.get("processed", "")
    total = progress.get("total", "")
    current = progress.get("current", "")
    updated = progress.get("updated", "")
    print(
        f"- `{name}`: `{status}` "
        f"{processed}/{total} "
        f"current `{current}` updated `{updated}`; session `{session or 'unknown'}`; output `{out_dir}`"
    )

print()
print("## Remote 232 Health")
for cmd in [
    ["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,power.draw", "--format=csv,noheader"],
    ["bash", "-lc", "uptime"],
]:
    try:
        print("`" + " ".join(cmd) + "`")
        print("```text")
        print(subprocess.check_output(cmd, text=True).strip())
        print("```")
    except Exception as exc:
        print(f"- failed: {exc}")

print()
print("## Remote 232 Sessions")
try:
    raw = subprocess.check_output(["bash", "-lc", "tmux ls 2>/dev/null || true"], text=True)
    out = "\n".join(
        line for line in raw.splitlines()
        if "aris_t030" in line or "aris_validation" in line
    )
    print("```text")
    print(out if out else "none")
    print("```")
except Exception as exc:
    print(f"- failed: {exc}")
PY' > "$tmp_remote" || remote_ok=0
fi

{
  echo "# ARIS Execution Snapshot"
  echo
  echo "- Updated: \`$(date -Iseconds)\`"
  echo "- Project: \`$project_root\`"
  echo "- Purpose: compact fast-start state for the ARIS Codex executor."
  echo
  echo "## Fast-Start Rule"
  echo
  echo "- Use project skill \`.agents/skills/neat-freak/SKILL.md\`."
  echo "- Read this snapshot, \`.aris/TODO_QUEUE.md\`, and \`.aris/remote_gpu_jobs.md\` before opening long research documents."
  echo "- Read long files only when changing claims, methods, literature, or paper text."
  echo "- Documentation hygiene: update state files after substantive rounds or every 2-3 completed tasks; keep paper-facing markdown as latest structured assets; archive superseded status into \`.aris/logs/rounds/\`."
  echo
  echo "## Autopilot"
  if [[ -f "$project_root/.aris/autopilot_supervisor_state.json" ]]; then
    echo '```json'
    cat "$project_root/.aris/autopilot_supervisor_state.json"
    echo
    echo '```'
  else
    echo "- No supervisor state file found."
  fi
  echo
  if [[ "$remote_ok" == "1" ]]; then
    cat "$tmp_remote"
  else
    echo "## Remote 232 Progress"
    echo
    echo "- Remote check failed for \`$remote_host\`; verify SSH before making scheduling decisions."
  fi
  echo
  echo "## Current Priority"
  echo
  echo "- Treat \`validation100\` as complete and synced; do not start another job in its output directory."
  echo "- Do not fill 232 based on low GPU utilization alone: the TrustMark evaluator is CPU-bound around PIL attacks, NumPy/scikit-image metrics, and candidate bookkeeping even when TrustMark itself uses CUDA."
  echo "- Keep at most the priority scale-up plus one bounded T030/generalization job on one host unless CPU load is clearly safe and validation progress is fresh."
  echo "- The earlier aggressive T030 wave was intentionally stopped; partial outputs can be resumed later, but not all at once."
  echo "- Do not let stale \`remote_status.json\` files mark old validation100 runs as active; require fresh process/progress evidence."
  echo "- Next normal executor action: resolve \`T045\` by reading the three helper memos under \`.aris/agent_assist/\`, then decide among \`redesign-and-smoke\`, \`claim-narrow\`, or \`block-and-compile\`."
  echo "- Do not relaunch completed \`T029\` or validation100 for the current guard-ring grid."
  echo "- If choosing a small T045 experiment, use a new host-owned output directory and update \`.aris/remote_gpu_jobs.md\` before launch."
  echo
  echo "## Key Files"
  echo
  echo "- TODO: \`.aris/TODO_QUEUE.md\`"
  echo "- Status: \`.aris/BIBM_STATUS.md\`"
  echo "- Remote jobs: \`.aris/remote_gpu_jobs.md\`"
  echo "- TrustMark generalization plan: \`TRUSTMARK_BENCHMARK_GENERALIZATION_PLAN.md\`"
  echo "- LCDP parameter boundary memo: \`LCDP_PARAMETER_BOUNDARY.md\`"
  echo "- Dashboard: \`http://127.0.0.1:3217/\`"
} > "$snapshot"

rm -f "$tmp_remote"
echo "$snapshot"
