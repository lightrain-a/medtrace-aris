#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/home/hdd/yutong/code/medtrace-aris}"
PYTHON="${PYTHON:-/home/hdd/yutong/envs/medtrace-aris/bin/python}"
DATA_ROOT="${DATA_ROOT:-/home/hdd/yutong/data/medtrace-aris}"
MODEL_ROOT="${MODEL_ROOT:-/home/hdd/yutong/models/medtrace-aris}"
RUN_ROOT="${RUN_ROOT:-$DATA_ROOT/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60}"
SYNTH_ROOT="${SYNTH_ROOT:-$DATA_ROOT/eval/medtrace_bibm_synth25_pilot_v2_baselines_q_bch5_60}"

cd "$PROJECT_DIR"
mkdir -p "$RUN_ROOT"

write_progress() {
  local status="$1"
  local reason="${2:-}"
  "$PYTHON" - "$RUN_ROOT/chain_progress.json" "$status" "$reason" <<'PY'
import json, sys
from datetime import datetime, timezone
path, status, reason = sys.argv[1:4]
payload = {
    "status": status,
    "reason": reason,
    "updated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
}
open(path, "w", encoding="utf-8").write(json.dumps(payload, indent=2))
PY
}

block() {
  write_progress "BLOCKED" "$1"
  echo "BLOCKED: $1" >&2
  exit 1
}

validate_smoke() {
  local smoke_dir="${1:-$DATA_ROOT/eval/medtrace_bibm_v2_smoke_isic_gpu0}"
  "$PYTHON" - "$smoke_dir" <<'PY'
import csv, json, sys
from pathlib import Path
root = Path(sys.argv[1])
required = [
    "per_variant_metrics.csv",
    "candidate_metrics.csv",
    "summary.json",
    "table1_main_baselines.csv",
    "table6_candidate_selection.csv",
    "table7_jpeg50_gate_tradeoff.csv",
]
for name in required:
    path = root / name
    if not path.exists() or path.stat().st_size <= 0:
        raise SystemExit(f"missing_or_empty:{path}")
rows = list(csv.DictReader(open(root / "per_variant_metrics.csv", newline="", encoding="utf-8")))
full = [row for row in rows if row.get("variant") == "full_medtrace"]
if not full:
    raise SystemExit("missing_full_medtrace")
variants = {row.get("variant") for row in rows}
for variant in ["dwt_dct_svd", "dwt_dct_svd_mask_adaptation", "full_medtrace_jpeg50_gate"]:
    if variant not in variants:
        raise SystemExit(f"missing_variant:{variant}")
for key in ["selected_candidate_type", "fallback_used", "safe_candidate_used", "infeasible"]:
    if key not in full[0]:
        raise SystemExit(f"missing_field:{key}")
json.load(open(root / "summary.json", encoding="utf-8"))
PY
}

validate_smoke || block "smoke validation failed; refusing to launch ISIC pilot"

for shard in 0 1 2; do
  session="medtrace_bibm_isic_pilot_s${shard}"
  out="$RUN_ROOT/shard${shard}"
  mkdir -p "$out"
  if tmux has-session -t "$session" 2>/dev/null; then
    echo "Session $session already exists; not duplicating."
    continue
  fi
  cmd="cd '$PROJECT_DIR' && MEDTRACE_MODEL_ROOT='$MODEL_ROOT' CUDA_VISIBLE_DEVICES=$shard '$PYTHON' scripts/eval_medtrace_bibm.py \
    --data-root '$DATA_ROOT/isic2018' \
    --split '$DATA_ROOT/isic2018/splits/validation100.txt' \
    --dataset isic \
    --output-dir '$out' \
    --device cuda \
    --trustmark-model-type Q \
    --trustmark-ecc-mode BCH_5 \
    --max-side 1024 \
    --shard-count 3 \
    --shard-index $shard \
    --alpha-grid 0.1,0.25,0.4,0.6,0.8 \
    --beta-grid 1.0 \
    --boundary-alpha-grid 0.5 \
    --strengths 1.0,1.15 \
    --lcdp-betas 0.75,0.9,1.0 \
    --bg-gains 1.0 \
    --residual-caps 4.5 \
    --texture-gains 0.0,1.0 \
    --safe-bg-thresholds 0.0,0.1 \
    --boundary-gains 0.5 \
    --report-attacks jpeg90,jpeg70,jpeg50,resize50,blur1,noise4,crop95,rotation5,rotation-5,contrast110,hist_eq \
    --audit-limit 2 \
    --resume 2>&1 | tee '$out/run.log'"
  tmux new-session -d -s "$session" "bash -lc \"$cmd\""
done

write_progress "running_isic_shards" "three ISIC validation100 pilot shards launched"

first_progress_deadline=$((SECONDS + 900))
while true; do
  complete=0
  failed=0
  for shard in 0 1 2; do
    p="$RUN_ROOT/shard${shard}/progress.json"
    if [[ -f "$p" ]]; then
      status=$("$PYTHON" - "$p" <<'PY'
import json, sys
print(json.load(open(sys.argv[1], encoding="utf-8")).get("status", "unknown"))
PY
)
      [[ "$status" == "complete" ]] && complete=$((complete + 1))
      [[ "$status" == "failed" || "$status" == "BLOCKED" ]] && failed=$((failed + 1))
    fi
  done
  [[ "$failed" -gt 0 ]] && block "one or more ISIC shards failed"
  [[ "$complete" -eq 3 ]] && break
  if [[ "$SECONDS" -gt "$first_progress_deadline" ]]; then
    progressed=$("$PYTHON" - "$RUN_ROOT" <<'PY'
import json
from pathlib import Path
root = Path(__import__("sys").argv[1])
total = 0
for p in root.glob("shard*/progress.json"):
    try:
        total += int(json.load(open(p, encoding="utf-8")).get("processed_images", 0))
    except Exception:
        pass
print(total)
PY
)
    [[ "$progressed" -lt 1 ]] && block "no shard processed an image within 15 minutes"
  fi
  sleep 120
done

"$PYTHON" scripts/summarize_medtrace_bibm.py --run-dir "$RUN_ROOT" --dataset isic 2>&1 | tee "$RUN_ROOT/summarize.log"
[[ -s "$RUN_ROOT/summary.json" ]] || block "ISIC summary.json missing after merge"
[[ -s "$RUN_ROOT/table1_main_baselines.csv" ]] || block "ISIC table1_main_baselines.csv missing after merge"
[[ -s "$RUN_ROOT/table6_candidate_selection.csv" ]] || block "ISIC table6_candidate_selection.csv missing after merge"
[[ -s "$RUN_ROOT/table7_jpeg50_gate_tradeoff.csv" ]] || block "ISIC table7_jpeg50_gate_tradeoff.csv missing after merge"

isic_count=$("$PYTHON" - "$RUN_ROOT/summary.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1], encoding="utf-8")).get("num_images", 0))
PY
)
[[ "$isic_count" == "100" ]] || block "merged ISIC pilot image count is $isic_count, expected 100"

if [[ ! -d "$DATA_ROOT/cancernet_sca_synth/images" || ! -d "$DATA_ROOT/cancernet_sca_synth/masks" ]]; then
  block "synth25 data or masks missing; refusing chained synth launch"
fi

mkdir -p "$SYNTH_ROOT"
write_progress "running_synth25" "ISIC pilot merged; launching synth25 case study"
MEDTRACE_MODEL_ROOT="$MODEL_ROOT" CUDA_VISIBLE_DEVICES=0 "$PYTHON" scripts/eval_medtrace_bibm.py \
  --data-root "$DATA_ROOT/cancernet_sca_synth" \
  --split "$DATA_ROOT/cancernet_sca_synth/splits/synth25.txt" \
  --dataset synth \
  --output-dir "$SYNTH_ROOT" \
  --device cuda \
  --trustmark-model-type Q \
  --trustmark-ecc-mode BCH_5 \
  --max-side 1024 \
  --alpha-grid 0.1,0.25,0.4,0.6,0.8 \
  --beta-grid 1.0 \
  --boundary-alpha-grid 0.5 \
  --strengths 1.0,1.15 \
  --lcdp-betas 0.75,0.9,1.0 \
  --bg-gains 1.0 \
  --residual-caps 4.5 \
  --texture-gains 0.0,1.0 \
  --safe-bg-thresholds 0.0,0.1 \
  --boundary-gains 0.5 \
  --report-attacks jpeg90,jpeg70,jpeg50,resize50,blur1,noise4,crop95,rotation5,rotation-5,contrast110,hist_eq \
  --audit-limit 4 \
  --resume 2>&1 | tee "$SYNTH_ROOT/run.log"
"$PYTHON" scripts/summarize_medtrace_bibm.py --run-dir "$SYNTH_ROOT" --dataset synth 2>&1 | tee "$SYNTH_ROOT/summarize.log"

write_progress "complete" "ISIC validation100 pilot and synth25 case study complete"
