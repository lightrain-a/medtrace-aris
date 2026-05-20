Use the project-local ARIS workflow to continue the BIBM mission autonomously.

Updated: `2026-05-10T15:22:35+08:00`

## Fast Start

- Use `.agents/skills/neat-freak/SKILL.md`.
- Read first: `.aris/EXECUTION_SNAPSHOT.md`, `.aris/TODO_QUEUE.md`, `.aris/remote_gpu_jobs.md`, `AGENTS.md`, and `EVALUATION_ALIGNMENT.md`.
- Then read the three helper-agent memos:
  - `.aris/agent_assist/t045_method_redesign_options.md`
  - `.aris/agent_assist/t045_claim_narrowing_options.md`
  - `.aris/agent_assist/t045_execution_parallel_plan.md`
- Do not reread long markdown files unless changing claims, method design, literature, paper structure, or experiment interpretation.

## Current Truth

- `T029` Grad-CAM-style diagnostic visualization is complete. Do not relaunch it.
- `validation100` is complete, synced, and packaged under `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/`. Do not overwrite that directory. Treat it as legacy/implicit-model evidence unless regenerated under explicit `Q+BCH_5`.
- `T041` completed under upstream TrustMark default `Q + BCH_5`: vanilla and plain mask scaling both reached clean/JPEG70 exact `1.0/1.0`, while old LCDP variants reached only `0.75/0.75`.
- `T042/T043` are complete. Smoke8 guard-ring was positive, but smoke32 and weak-image recovery remain decode-blocked under fair `Q+BCH_5`; do not launch validation100 for the current guard-ring grid.
- `EVALUATION_ALIGNMENT.md` is the active protocol for fair baseline comparison.
- Claude's prior conditional BIBM GO still applies only if background/proxy costs are explicit and no diagnostic-safety claim is made.
- 60 can run independent complete work on its three 24GB GPUs when idle. Do not split one validation set across 60 and 232 just to merge later.
- Stale `remote_status.json` files older than 15 minutes must not make the supervisor think old validation100 jobs are alive.

## Next Task: T045

Resolve the Q+BCH5 blocker from the current local/remote artifacts. Prefer a single main executor unless the launch environment explicitly supports safe helper-agent spawning.

Required first action:

- Read the three `.aris/agent_assist/t045_*.md` memos and synthesize a decision: `redesign-and-smoke`, `claim-narrow`, or `block-and-compile`.

Execution rules:

- Helper agents are optional only. If helper-agent spawning reports a full-history fork/model/type error, continue in the main executor instead of retrying or relaunching.
- Keep source edits and canonical state updates single-writer in the main executor.
- Do not relaunch completed `T029`.
- Do not launch validation100 for the current guard-ring grid.
- Do not let 60 and 232 co-author one result directory or split one validation set across hosts.
- If running a small experiment, start with the helper-recommended hard5 or smoke8 diagnostic only, in a new T045 output directory.
- If no small redesign can plausibly beat plain mask scaling on clean/JPEG70 exact recovery, choose `claim-narrow` and invoke Claude review before rewriting paper-facing claims.

Recommended minimal experiment path if choosing `redesign-and-smoke`:

```bash
CUDA_VISIBLE_DEVICES=0 /data/wyt/envs/medtrace-aris/bin/python scripts/eval_lcdp_search.py \
  --data-root /data/wyt/datasets/medtrace-aris/isic2018 \
  --split /data/wyt/datasets/medtrace-aris/isic2018/splits/t045_hard5.txt \
  --output-dir /data/wyt/datasets/medtrace-aris/eval/t045_hard5_decode_rescue \
  --device cuda \
  --trustmark-model-type Q \
  --trustmark-ecc-mode BCH_5 \
  --max-side 1024 \
  --roi-dilation-iters 16 \
  --roi-blur-sigma 5.0 \
  --hard-attacks jpeg70 \
  --proxy-aware \
  --proxy-max-jaccard-drops 0.001,0.005 \
  --betas 0.75,0.9,1.0 \
  --strengths 1.0,1.15 \
  --safe-bg-thresholds 0.1 \
  --boundary-gains 0.25,0.5,0.75 \
  --bg-gains 1.0 \
  --residual-caps 4.5,6.0 \
  --texture-gains 0.0 \
  --resume
```

Use that command only after creating the hard5 split and doing fresh process/GPU checks. Prefer 60 for this if it is idle and the code/data are synced there; otherwise use local/232 only if available. Keep the output host-owned and sync back when complete.

## Required State Updates

- Set `T045` to `DOING` when the decision work starts.
- If a helper-agent memo is used, cite it in `.aris/BIBM_STATUS.md` Round Log.
- Update `.aris/EXECUTION_SNAPSHOT.md`, `.aris/TODO_QUEUE.md`, `.aris/BIBM_STATUS.md`, and `.aris/remote_gpu_jobs.md` if any remote job is launched.
- Append a concise round log under `.aris/logs/rounds/`.

## Deferred

- `T040` paper compile remains blocked until a TeX toolchain is available.
- Paper-facing rewrite should wait for either a failed T045 diagnostic or Claude review of the narrowed claim path.
