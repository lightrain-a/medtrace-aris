# T045 Faster Execution Plan

Updated: `2026-05-10 15:25 +08:00`

## Current T045 State

- `T045` should resolve the fair `Q+BCH_5` blocker from `T042/T043`, not relaunch completed `T029` or legacy `validation100`.
- Evidence boundary: guard-ring LCDP is positive on `smoke8`, but `smoke32` and weak-image recovery remain decode-blocked. Plain mask scaling still wins the clean/JPEG70 exact recovery gate on the failed splits.
- Paper-facing rule: new claims must use explicit `--trustmark-model-type Q --trustmark-ecc-mode BCH_5`, shared payload/decoder/attacks, exact recovery, bit accuracy, and bit errors.
- Scheduling rule: do not split one validation set across `60` and `232`. Assign a complete standalone task/output directory to each host; if `60` uses its three GPUs internally, keep all shards inside one `60`-owned result bundle and sync that finished bundle back.

## Helper-Agent Decomposition

Delegable helper tasks:

- `A1 evidence audit`: read completed `T041/T042/T043` summaries and produce a compact failure taxonomy by image/candidate condition. Inputs should be existing CSV/JSON only; no writes outside a memo.
- `A2 method redesign ideation`: inspect `src/lesionshield_trace/method.py` and `scripts/eval_lcdp_search.py` to propose low-risk controller/search changes. Output should be a patch plan, not edits, unless the main executor grants ownership.
- `A3 claim-narrowing draft`: revise the claim logic in prose only from current evidence: legacy validation100 is diagnostic/implicit-model evidence, fair Q+BCH5 evidence is blocked beyond smoke8. Output proposed wording for `METHOD_DESIGN.md`, `PAPER_PLAN.md`, `CLAIM_EVIDENCE_MATRIX.md`, and `EVALUATION_ALIGNMENT.md`.
- `A4 experiment matrix planner`: design minimal smoke-only experiments that can discriminate controller changes before any validation100 decision. Include output dirs, expected runtime, go/no-go gates, and which host owns each complete run.
- `A5 paper/figure dependency check`: verify whether existing `T022/T029/T023/T030` artifacts are usable under the narrowed claim package. No new inference.
- `A6 remote readiness checker`: when jobs are actually authorized later, run fresh `nvidia-smi`, `tmux ls`, and `pgrep -af "medtrace|lcdp|trustmark|python"` checks and report availability. This task is read-only until launch authorization.

## Single-Writer Tasks

Keep these under one main executor to avoid conflicting edits or provenance drift:

- Source edits in `src/lesionshield_trace/` and `scripts/eval_lcdp_search.py`.
- Any task that writes or resumes an experiment output directory under `/data/wyt/datasets/medtrace-aris/eval/`.
- Updates to canonical state files: `.aris/TODO_QUEUE.md`, `.aris/EXECUTION_SNAPSHOT.md`, `.aris/BIBM_STATUS.md`, `.aris/continue_next.md`, `.aris/remote_gpu_jobs.md`.
- Paper-facing markdown edits in `METHOD_DESIGN.md`, `PAPER_PLAN.md`, `CLAIM_EVIDENCE_MATRIX.md`, `EVALUATION_ALIGNMENT.md`, and any LaTeX changes under `paper/`.
- Final T045 decision: `redesign-and-smoke`, `claim-narrow`, or `block-and-compile`.

## GPU-Aware Scheduling

- `60`: preferred for independent, shardable smoke/stress/ablation jobs because it has three 24GB GPUs and a working env at `/home/hdd/yutong/envs/medtrace-aris`. Use it for complete small bundles such as a full `smoke32` redesign check if memory fits. If internally sharded, each shard writes under a `60` parent output such as `/home/hdd/yutong/data/medtrace-aris/eval/t045_<name>_smoke32_60/shard{0,1,2}` and then merges within that same parent bundle.
- `232`: use for one complete A100-owned job when idle, especially if a controller variant needs A100 memory or must reproduce prior `232` provenance. Do not run it concurrently with another CPU-heavy PIL/skimage TrustMark job unless load is safe.
- Do not run the same `smoke32` or `validation100` split partly on `60` and partly on `232`. If both hosts are used, assign different complete tasks, for example `60 = smoke32 redesign candidate A`, `232 = smoke8/smoke16 sanity for candidate B`.
- Do not launch validation100 until a complete `smoke32` fair-Q+BCH5 run matches or beats plain mask scaling on both clean and JPEG70 exact recovery while improving ROI with explicit background/proxy costs.

## Small-Experiment Pseudocommands

No jobs should be launched from this memo. If the main executor authorizes experiments later, use patterns like these after fresh host/process checks and code sync.

Preflight on each candidate host:

```bash
ssh 60 'nvidia-smi; tmux ls || true; pgrep -af "medtrace|lcdp|trustmark|python" || true'
ssh 232 'nvidia-smi; tmux ls || true; pgrep -af "medtrace|lcdp|trustmark|python" || true'
```

Single-host smoke8 sanity for a redesigned controller:

```bash
CUDA_VISIBLE_DEVICES=0 <PYTHON> scripts/eval_lcdp_search.py \
  --data-root <DATA_ROOT>/isic2018 \
  --split <DATA_ROOT>/isic2018/splits/smoke8.txt \
  --output-dir <DATA_ROOT>/eval/t045_<controller>_smoke8_q_bch5_<host> \
  --device cuda \
  --trustmark-model-type Q \
  --trustmark-ecc-mode BCH_5 \
  --max-side 1024 \
  --hard-attacks jpeg70 \
  --report-attacks jpeg90,jpeg80,jpeg60,jpeg50,blur1,resize75,crop95,noise4 \
  --proxy-aware \
  --proxy-max-jaccard-drops 0.001,0.002,0.005,0.01,0.02 \
  --audit-limit 2 \
  --resume
```

Complete `60`-owned smoke32 bundle if smoke8 passes:

```bash
# Launch three internal shards only if the evaluator supports shard flags for this path;
# otherwise run one complete smoke32 job on one GPU to avoid merge hacks.
tmux new-session -d -s aris_t045_<controller>_smoke32_60 \
  "bash -lc 'cd /home/hdd/yutong/code/medtrace-aris && \
  CUDA_VISIBLE_DEVICES=0 /home/hdd/yutong/envs/medtrace-aris/bin/python scripts/eval_lcdp_search.py \
  --data-root /home/hdd/yutong/data/medtrace-aris/isic2018 \
  --split /home/hdd/yutong/data/medtrace-aris/isic2018/splits/smoke32.txt \
  --output-dir /home/hdd/yutong/data/medtrace-aris/eval/t045_<controller>_smoke32_q_bch5_60 \
  --device cuda --trustmark-model-type Q --trustmark-ecc-mode BCH_5 \
  --max-side 1024 --hard-attacks jpeg70 \
  --report-attacks jpeg90,jpeg80,jpeg60,jpeg50,blur1,resize75,crop95,noise4 \
  --proxy-aware --proxy-max-jaccard-drops 0.001,0.002,0.005,0.01,0.02 \
  --audit-limit 4 --resume 2>&1 | tee /home/hdd/yutong/data/medtrace-aris/eval/t045_<controller>_smoke32_q_bch5_60/run_60.log'"
```

Complete `232`-owned smoke check alternative:

```bash
tmux new-session -d -s aris_t045_<controller>_smoke8_232 \
  "bash -lc 'cd /home/wyt/code/medtrace-aris && \
  CUDA_VISIBLE_DEVICES=0 /data/wyt/envs/medtrace-aris/bin/python scripts/eval_lcdp_search.py \
  --data-root /data/wyt/datasets/medtrace-aris/isic2018 \
  --split /data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt \
  --output-dir /data/wyt/datasets/medtrace-aris/eval/t045_<controller>_smoke8_q_bch5_232 \
  --device cuda --trustmark-model-type Q --trustmark-ecc-mode BCH_5 \
  --max-side 1024 --hard-attacks jpeg70 \
  --report-attacks jpeg90,jpeg80,jpeg60,jpeg50,blur1,resize75,crop95,noise4 \
  --proxy-aware --proxy-max-jaccard-drops 0.001,0.002,0.005,0.01,0.02 \
  --audit-limit 2 --resume 2>&1 | tee /data/wyt/datasets/medtrace-aris/eval/t045_<controller>_smoke8_q_bch5_232/run_232.log'"
```

Existing-output analysis only:

```bash
.venv-medtrace/bin/python scripts/analyze_lcdp_decode_boundary.py \
  --source-run /data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_q_bch5_guard_ring_t042 \
  --output-dir /data/wyt/datasets/medtrace-aris/eval/t045_existing_guard_ring_boundary_analysis
```

## Dashboard And Status Fields To Update

When T045 work actually starts or completes, update these fields:

- `.aris/TODO_QUEUE.md`: set `T045` to `DOING`, then `DONE` or `BLOCKED`; split into `T045A/T045B` if redesign and claim-narrowing proceed in parallel.
- `.aris/EXECUTION_SNAPSHOT.md`: update `Updated`, `Current Priority`, remote health/process evidence, and replace stale `T029` next-action text with T045 decision state.
- `.aris/BIBM_STATUS.md`: update `Status`, `Current phase`, `Last updated`, `Current Risks / Blockers`, `Next Concrete Action`, and append a round log.
- `.aris/remote_gpu_jobs.md`: for any later remote launch, append host, status, PID/session, exact command, log path, output dir, and notes. Record stopped/partial runs explicitly.
- `.aris/continue_next.md`: set the next executor fast start to T045, include explicit no-validation100 and no-cross-host-split rules.
- Dashboard-visible status should include `task_id`, `phase`, `decision_mode`, `host_owner`, `output_dir`, `progress current/total`, `last_progress_at`, `clean_exact`, `jpeg70_exact`, `bit_errors_mean`, `roi_mse_delta_vs_plain`, `bg_mse_delta_vs_plain`, `proxy_drop_delta_vs_plain`, `gpu_host`, `session_or_pid`, `log_path`, and `claim_impact`.

## Recommended T045 Order

1. Run helper evidence audit and claim-narrowing draft in parallel, read-only.
2. Main executor decides whether a controller redesign is plausible without broad validation.
3. If redesign is plausible, implement one controller change under single-writer control and run only `smoke8`; promote to one complete `smoke32` bundle only if `smoke8` passes exact clean/JPEG70.
4. If `smoke32` remains decode-blocked, stop experiments and narrow paper claims around legacy validation100 diagnostics, Q+BCH5 smoke8-only evidence, and explicit limitations.
5. Only after a passing `smoke32`, consider a new validation100 plan with a fresh memo and explicit output directory; do not reuse legacy validation100 directories.
