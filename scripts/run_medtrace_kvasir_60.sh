#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/home/hdd/yutong/code/medtrace-aris}"
PYTHON="${PYTHON:-/home/hdd/yutong/envs/medtrace-aris/bin/python}"
DATA_ROOT="${DATA_ROOT:-/home/hdd/yutong/data/medtrace-aris}"
MODEL_ROOT="${MODEL_ROOT:-/home/hdd/yutong/models/medtrace-aris}"
RUN_NAME="${RUN_NAME:-medtrace_bibm_kvasir300_external_modality_q_bch5_60}"
SPLIT_NAME="${SPLIT_NAME:-kvasir300.txt}"
EXPECTED_COUNT="${EXPECTED_COUNT:-300}"
SHARDS="${SHARDS:-3}"
SESSION_PREFIX="${SESSION_PREFIX:-medtrace_kvasir300}"

RUN_ROOT="${RUN_ROOT:-$DATA_ROOT/eval/$RUN_NAME}"
SPLIT="${SPLIT:-$DATA_ROOT/kvasir_seg/splits/$SPLIT_NAME}"
MANIFEST="${MANIFEST:-$DATA_ROOT/kvasir_seg/dataset_manifest.csv}"

cd "$PROJECT_DIR"

block() {
  echo "BLOCKED: $1" >&2
  exit 1
}

[[ -x "$PYTHON" ]] || block "missing Python env: $PYTHON"
[[ -s "$MANIFEST" ]] || block "missing Kvasir manifest: $MANIFEST"
[[ -s "$SPLIT" ]] || block "missing Kvasir split: $SPLIT"

split_count=$(wc -l < "$SPLIT" | tr -d ' ')
[[ "$split_count" == "$EXPECTED_COUNT" ]] || block "split $SPLIT has $split_count rows, expected $EXPECTED_COUNT"

mkdir -p "$RUN_ROOT"

for shard in $(seq 0 $((SHARDS - 1))); do
  session="${SESSION_PREFIX}_s${shard}"
  out="$RUN_ROOT/shard${shard}"
  mkdir -p "$out"
  cat > "$out/run_command.sh" <<EOF
#!/usr/bin/env bash
set -euo pipefail
cd "$PROJECT_DIR"
export MEDTRACE_MODEL_ROOT="$MODEL_ROOT"
export CUDA_VISIBLE_DEVICES="$shard"
"$PYTHON" scripts/eval_medtrace_bibm.py \\
  --data-root "$DATA_ROOT/kvasir_seg" \\
  --split "$SPLIT" \\
  --dataset kvasir \\
  --manifest "$MANIFEST" \\
  --output-dir "$out" \\
  --device cuda \\
  --trustmark-model-type Q \\
  --trustmark-ecc-mode BCH_5 \\
  --max-side 1024 \\
  --shard-count "$SHARDS" \\
  --shard-index "$shard" \\
  --alpha-grid 0.1,0.25,0.4,0.6,0.8 \\
  --beta-grid 1.0 \\
  --boundary-alpha-grid 0.5 \\
  --strengths 1.0,1.15 \\
  --lcdp-betas 0.75,0.9,1.0 \\
  --bg-gains 1.0 \\
  --residual-caps 4.5 \\
  --texture-gains 0.0,1.0 \\
  --safe-bg-thresholds 0.0,0.1 \\
  --boundary-gains 0.5 \\
  --report-attacks jpeg90,jpeg70,jpeg50,resize50,blur1,noise4,crop95,rotation5,rotation-5,contrast110,hist_eq \\
  --audit-limit 6 \\
  --skip-dwt-baselines \\
  --skip-lcdp-ablations \\
  --resume 2>&1 | tee "$out/run.log"
EOF
  chmod +x "$out/run_command.sh"
  if tmux has-session -t "$session" 2>/dev/null; then
    echo "Session $session already exists; not duplicating."
    continue
  fi
  tmux new-session -d -s "$session" "$out/run_command.sh"
  echo "launched $session -> $out"
done

echo "RUN_ROOT=$RUN_ROOT"
