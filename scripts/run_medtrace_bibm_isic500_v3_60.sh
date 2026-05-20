#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/home/hdd/yutong/code/medtrace-aris}"
PYTHON="${PYTHON:-/home/hdd/yutong/envs/medtrace-aris/bin/python}"
DATA_ROOT="${DATA_ROOT:-/home/hdd/yutong/data/medtrace-aris}"
MODEL_ROOT="${MODEL_ROOT:-/home/hdd/yutong/models/medtrace-aris}"
RUN_ROOT="${RUN_ROOT:-$DATA_ROOT/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60}"
SMOKE_ROOT="${SMOKE_ROOT:-$DATA_ROOT/eval/medtrace_bibm_v3_smoke_isic_gpu0}"
SPLIT="${SPLIT:-$DATA_ROOT/isic2018/splits/isic500_v3.txt}"
SHARDS="${SHARDS:-3}"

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
  "$PYTHON" - "$SMOKE_ROOT" <<'PY'
import csv, json, sys
from pathlib import Path
root = Path(sys.argv[1])
required = [
    "per_variant_metrics.csv",
    "candidate_metrics.csv",
    "summary.json",
    "table1_main_baselines.csv",
    "table2_region_distortion.csv",
    "table3_heldout_robustness.csv",
    "table6_candidate_selection.csv",
    "table7_jpeg50_gate_tradeoff.csv",
]
for name in required:
    path = root / name
    if not path.exists() or path.stat().st_size <= 0:
        raise SystemExit(f"missing_or_empty:{path}")
rows = list(csv.DictReader(open(root / "per_variant_metrics.csv", newline="", encoding="utf-8")))
variants = {row.get("variant") for row in rows}
expected = {
    "vanilla_trustmark",
    "naive_mask_adaptation",
    "dwt_dct_svd",
    "dwt_dct_svd_mask_adaptation",
    "full_medtrace",
    "full_medtrace_jpeg50_gate",
}
missing = expected - variants
if missing:
    raise SystemExit(f"missing_variants:{sorted(missing)}")
unexpected = {"lcdp_without_decode_gate", "lcdp_without_boundary"} & variants
if unexpected:
    raise SystemExit(f"unexpected_v3_ablation_variants:{sorted(unexpected)}")
json.load(open(root / "summary.json", encoding="utf-8"))
PY
}

[[ -s "$SPLIT" ]] || block "missing ISIC500 split: $SPLIT"
split_count=$(wc -l < "$SPLIT" | tr -d ' ')
[[ "$split_count" == "500" ]] || block "ISIC500 split has $split_count lines, expected 500"
validate_smoke || block "v3 smoke validation failed; refusing to launch ISIC500"

for shard in $(seq 0 $((SHARDS - 1))); do
  session="medtrace_bibm_v3_isic500_s${shard}"
  out="$RUN_ROOT/shard${shard}"
  mkdir -p "$out"
  if tmux has-session -t "$session" 2>/dev/null; then
    echo "Session $session already exists; not duplicating."
    continue
  fi
  cmd="cd '$PROJECT_DIR' && MEDTRACE_MODEL_ROOT='$MODEL_ROOT' CUDA_VISIBLE_DEVICES=$shard '$PYTHON' scripts/eval_medtrace_bibm.py \
    --data-root '$DATA_ROOT/isic2018' \
    --split '$SPLIT' \
    --dataset isic \
    --output-dir '$out' \
    --device cuda \
    --trustmark-model-type Q \
    --trustmark-ecc-mode BCH_5 \
    --max-side 1024 \
    --shard-count $SHARDS \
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
    --audit-limit 6 \
    --skip-lcdp-ablations \
    --resume 2>&1 | tee '$out/run.log'"
  tmux new-session -d -s "$session" "bash -lc \"$cmd\""
done

write_progress "running_isic500_shards" "three ISIC500 v3 shards launched"

first_progress_deadline=$((SECONDS + 900))
while true; do
  complete=0
  failed=0
  for shard in $(seq 0 $((SHARDS - 1))); do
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
  [[ "$failed" -gt 0 ]] && block "one or more ISIC500 shards failed"
  [[ "$complete" -eq "$SHARDS" ]] && break
  if [[ "$SECONDS" -gt "$first_progress_deadline" ]]; then
    progressed=$("$PYTHON" - "$RUN_ROOT" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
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
  sleep 180
done

"$PYTHON" scripts/summarize_medtrace_bibm.py --run-dir "$RUN_ROOT" --dataset isic 2>&1 | tee "$RUN_ROOT/summarize.log"
[[ -s "$RUN_ROOT/summary.json" ]] || block "summary.json missing after merge"
[[ -s "$RUN_ROOT/table1_main_baselines.csv" ]] || block "table1_main_baselines.csv missing"
[[ -s "$RUN_ROOT/table2_region_distortion.csv" ]] || block "table2_region_distortion.csv missing"
[[ -s "$RUN_ROOT/table3_heldout_robustness.csv" ]] || block "table3_heldout_robustness.csv missing"
[[ -s "$RUN_ROOT/table6_candidate_selection.csv" ]] || block "table6_candidate_selection.csv missing"
[[ -s "$RUN_ROOT/table7_jpeg50_gate_tradeoff.csv" ]] || block "table7_jpeg50_gate_tradeoff.csv missing"

count=$("$PYTHON" - "$RUN_ROOT/summary.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1], encoding="utf-8")).get("num_images", 0))
PY
)
[[ "$count" == "500" ]] || block "merged ISIC500 image count is $count, expected 500"

"$PYTHON" scripts/build_medtrace_residual_visualizations.py --run-dir "$RUN_ROOT" --limit 6 2>&1 | tee "$RUN_ROOT/residual_visualizations.log"
"$PYTHON" scripts/eval_prediction_consistency.py --run-dir "$RUN_ROOT" --limit 6 --device auto 2>&1 | tee "$RUN_ROOT/prediction_consistency.log" || true

write_progress "complete" "ISIC500 v3 complete with tables and residual visualization samples"
