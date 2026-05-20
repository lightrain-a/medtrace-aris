# ARIS Execution Snapshot

- Updated: `2026-05-19T15:50:50+08:00`
- Project: `/home/wyt/code/medtrace-aris`
- Purpose: compact fast-start state for the ARIS Codex executor.

## Fast-Start Rule

- Use project skill `.agents/skills/neat-freak/SKILL.md`.
- Read this snapshot, `.aris/TODO_QUEUE.md`, and `.aris/remote_gpu_jobs.md` before opening long research documents.
- Read long files only when changing claims, methods, literature, or paper text.
- Documentation hygiene: update state files after substantive rounds or every 2-3 completed tasks; keep paper-facing markdown as latest structured assets; archive superseded status into `.aris/logs/rounds/`.

## Autopilot
```json
{"updated_at":"2026-05-13T15:03:52+08:00","status":"paused","detail":"paused by user before Codex API address change; do not auto-launch"}
```

## Active Experiments

- None.
- `T050` Kvasir-SEG external-modality validation is complete.
- Autopilot remains paused; do not auto-launch unrelated jobs.

## Latest Completed T050 Evidence

- `Kvasir300` completed on `60`, merged, and packaged:
  - Remote output: `60:/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_kvasir300_external_modality_q_bch5_60/`
  - Remote zip: `60:/home/hdd/yutong/data/medtrace-aris/eval/medtrace_kvasir_external_modality_20260519_0540.zip`
  - Merged `summary.json` reports `num_images=300`.
- `Kvasir1000` completed on `60`, merged, packaged, synced locally, and audited:
  - Remote output: `60:/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_kvasir1000_external_modality_q_bch5_60/`
  - Local package: `results_supplement/medtrace_kvasir_external_modality_20260519_0748/`
  - Local zip: `results_supplement/medtrace_kvasir_external_modality_20260519_0748.zip`
  - Audit: `results_supplement/medtrace_kvasir_external_modality_20260519_0748/logs/completion_audit.md`
  - `summary.json` reports `num_images=1000` and variants `vanilla_trustmark`, `naive_mask_adaptation`, `full_medtrace`, `full_medtrace_jpeg50_gate`.
  - Full MedTrace clean/JPEG70/JPEG50 EDR `0.998/0.998/0.739`, ROI MSE `1.20118`, Boundary MSE `1.09976`.
  - MedTrace-J50 clean/JPEG70/JPEG50 EDR `0.997/0.997/0.997`, ROI MSE `1.28832`, Boundary MSE `1.15356`.
  - Vanilla TrustMark ROI MSE `4.79850`, Boundary MSE `2.80329`.
  - Candidate selection did not collapse to Naive: Full MedTrace selected Naive on `773/1000`, non-Naive on `225/1000`, and was infeasible on `2/1000`.
  - Final `unzip -t` passed and found no compressed-data errors.

## Latest Completed T049 Evidence

- `ISIC500 v3` completed on `60` and synced locally:
  - Local output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/`
  - Result note: `MEDTRACE_BIBM_V3_ISIC500_RESULTS.md`
  - `summary.json` reports `num_images=500`.
  - Full MedTrace clean/JPEG70/JPEG50 EDR `0.994/0.994/0.600`, ROI MSE `1.6556`, boundary MSE `1.5334`, PDR `0.3418`, PSNR `46.4980`, infeasible rate `0.006`.
  - Full MedTrace JPEG50 Gate clean/JPEG70/JPEG50 EDR `0.992/0.992/0.992`, ROI MSE `1.7743`, boundary MSE `1.6136`, PDR `0.3448`, PSNR `46.2893`, infeasible rate `0.008`.
  - Vanilla TrustMark clean/JPEG70/JPEG50 EDR `1.000/0.986/0.982`, ROI MSE `3.5043`, boundary MSE `2.5212`, PDR `0.4231`, PSNR `45.4321`.
  - Required tables and artifacts exist: `table1_main_baselines.csv`, `table2_region_distortion.csv`, `table3_heldout_robustness.csv`, `table6_candidate_selection.csv`, `table7_jpeg50_gate_tradeoff.csv`, `figure_tradeoff_data.csv`, residual visualization manifest, and prediction-consistency summary.

## Latest Completed T048 Evidence

- `ISIC validation100 pilot v2 baselines` completed on `60` and synced locally:
  - Local output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/`
  - `summary.json` reports `num_images=100`, `full_medtrace_infeasible_rate=0.0`, `full_medtrace_safe_candidate_used_rate=0.58`, `full_medtrace_jpeg50_gate_infeasible_rate=0.0`, and `full_medtrace_jpeg50_gate_safe_candidate_used_rate=0.53`.
  - Full MedTrace clean/JPEG70/JPEG50 EDR `1.0/1.0/0.60`, ROI MSE `1.3561`, boundary MSE `1.3744`, PDR `0.2940`, PSNR `46.6117`.
  - Full MedTrace JPEG50 Gate clean/JPEG70/JPEG50 EDR `1.0/1.0/1.0`, ROI MSE `1.4598`, boundary MSE `1.4242`, PDR `0.2985`, PSNR `46.4064`.
  - DWT-DCT-SVD clean/JPEG70/JPEG50 EDR `1.0/1.0/0.86`, ROI MSE `11.9457`, PSNR `37.2624`; DWT-DCT-SVD + Mask Adaptation reached `1.0/1.0/0.76`, ROI MSE `1.2280`, PSNR `38.8708`.
  - Required tables exist: `table1_main_baselines.csv`, `table6_candidate_selection.csv`, and `table7_jpeg50_gate_tradeoff.csv`.
- `synth25 pilot v2 case study` completed on `60` and synced locally:
  - Local output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_synth25_pilot_v2_baselines_q_bch5_60/`
  - `summary.json` reports `num_images=25`, `full_medtrace_infeasible_rate=0.08`, `full_medtrace_safe_candidate_used_rate=0.48`, `full_medtrace_jpeg50_gate_infeasible_rate=0.08`, and `full_medtrace_jpeg50_gate_safe_candidate_used_rate=0.44`.
  - Masks are proxy/pseudo; use synth25 only for generated-image scope and robustness/distortion trade-off, not clinical mask evidence.
- Result note: `MEDTRACE_BIBM_PILOT_V2_RESULTS.md`.

## Latest Completed T047 Evidence

- `ISIC validation100 pilot` completed on `60` and synced locally:
  - Local output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/`
  - `summary.json` reports `num_images=100`, `full_medtrace_infeasible_rate=0.0`, `full_medtrace_safe_candidate_used_rate=0.58`.
  - `full_medtrace_candidate_distribution`: `naive_mask_adaptation=58`, `energy_redistribution=10`, `boundary_aware=16`, `lcdp_safe_bg=11`, `lcdp_cap=5`.
  - Main pilot means: Full MedTrace clean/JPEG70/JPEG50 EDR `1.0/1.0/0.6`, ROI MSE `1.3561`, boundary MSE `1.3744`, PDR `0.2940`, PSNR `46.6117`.
  - Vanilla TrustMark clean/JPEG70/JPEG50 EDR `1.0/1.0/0.97`, ROI MSE `3.3109`, boundary MSE `2.3828`, PDR `0.3714`, PSNR `45.6855`.
  - Naive mask adaptation clean/JPEG70/JPEG50 EDR `1.0/1.0/0.7`, ROI MSE `1.4879`, boundary MSE `1.4633`, PDR `0.2989`, PSNR `46.5584`.
- `synth25 pilot case study` completed on `60`, rerun after fixing vanilla baseline infeasible semantics, and synced locally:
  - Local output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_synth25_pilot_q_bch5_60/`
  - `summary.json` reports `num_images=25`, `full_medtrace_infeasible_rate=0.08`, `full_medtrace_safe_candidate_used_rate=0.48`.
  - Dataset metadata records `is_synthetic_or_generated=true`, `mask_available=true`, `mask_source=proxy`; use only as generated-image scope evidence, not clinical mask evidence.

## Latest Completed T045 Evidence

- `T045 hard5_decode_rescue`: complete and synced under `/data/wyt/datasets/medtrace-aris/eval/t045_hard5_decode_rescue/`.
  - Result: five T043 blocker images recovered clean/JPEG70 exact `1.0/1.0` under explicit `Q+BCH_5`, zero mean bit errors, lower mean lesion/protected/boundary MSE than `plain_mask_scaling`.
- `T045 decode-first fallback smoke32`: complete and synced under `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_smoke32_q_bch5_60/`.
  - `lcdp_proxy_drop_0.005_plain_fallback` matched `plain_mask_scaling` clean/JPEG70 exact `1.0/1.0`, zero mean bit errors, lower mean lesion ROI MSE by `0.128`, protected ROI MSE by `0.161`, boundary-ring MSE by `0.563`, and used plain fallback on `1/32` images.
- `T045 decode-first fallback validation100`: complete and synced under `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_validation100_q_bch5_60/`.
  - Protocol: explicit `--trustmark-model-type Q --trustmark-ecc-mode BCH_5`, `--hard-attacks jpeg70`, shared payload, `max-side 1024`, ROI dilation `16`, blur sigma `5.0`, proxy thresholds `0.001,0.005`, and `--lcdp-fallback-variant plain_mask_scaling`.
  - At `lcdp_proxy_drop_0.005_plain_fallback`, clean/JPEG70 exact is `1.0/1.0`, clean/JPEG70 bit errors mean `0.0/0.0`, lesion ROI MSE `2.1465` vs plain `2.3670`, protected ROI MSE `2.0939` vs `2.3473`, boundary-ring MSE `1.5057` vs `2.1184`, BG MSE `1.2418` vs `1.3282`, PSNR `46.5450` vs `46.2736`, Jaccard drop `0.000738` vs `0.000949`, and fallback rate `1/100`.
  - Non-fallback LCDP variants keep stronger ROI means but do not fully match JPEG70 exact (`0.97` at proxy drop `0.001`, `0.99` at `0.005`), so claim wording should focus on the decode-first fallback selector.

## Current Priority

- `T050` is complete. Next priority returns to paper-facing claim/review work (`T046`) or paper integration if requested.
- T049 is complete and T040 is now complete.
- Isolated TinyTeX was installed under `/data/wyt/envs/medtrace-aris-tinytex`; do not reuse user envs such as `wmrt*`.
- Current PDF: `paper/main.pdf`, built at `2026-05-19 12:49:29 +08:00`, 8 pages, 3.43 MB.
- Compile log: `paper/compile.log`.
- Audit note: `paper/COMPILE_AUDIT.md`.
- Final audit: no PDF text `TODO`, `[VERIFY]`, `FIXME`, `??`, `Citation`, `undefined`, or `Placeholder`; no undefined refs/citations in the final compile log; embedded Type 1 fonts only; key ISIC500 numerical claims match generated CSV/JSON artifacts.
- Paper package hygiene completed: removed unused placeholder `paper/refs.bib`, synchronized `paper/tables/table_heldout_robustness.tex`, generated `paper/paper_assets/figures/fig1_method_overview.pdf`, switched generated plot includes to PNG to avoid Type 3 fonts, and removed the appendix block from `paper/main.tex` to fit 8 pages.
- T046 claim-boundary review remains blocked by reviewer infrastructure: Claude-review jobs `98c44c0f65b94421ad8630ee21dd185f` and `34fb4a1518b44a09862188104b202425` both failed with upstream `502`.
- Retry external claim-boundary review when `claude-review` is healthy before rewriting paper-facing claims.
- Do not relaunch completed `T029`.
- Do not overwrite legacy validation100 at `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/`; it remains legacy/implicit-model evidence.
- Do not relaunch completed T049 output directories unless a specific bug is identified.
- Next paper-facing edits, if approved by review, should update `EVALUATION_ALIGNMENT.md`, `CLAIM_EVIDENCE_MATRIX.md`, `PAPER_PLAN.md`, `METHOD_DESIGN.md`, and the relevant LaTeX sections to distinguish the decode-first fallback selector from non-fallback LCDP.

## Known Blockers

- Paper-facing claim updates are blocked until external T046 claim-boundary review succeeds.

## Key Files

- TODO: `.aris/TODO_QUEUE.md`
- Status: `.aris/BIBM_STATUS.md`
- Remote jobs: `.aris/remote_gpu_jobs.md`
- T048 v2 result note: `MEDTRACE_BIBM_PILOT_V2_RESULTS.md`
- T048 ISIC v2 output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/`
- T048 synth25 v2 output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_synth25_pilot_v2_baselines_q_bch5_60/`
- T049 v3 result note: `MEDTRACE_BIBM_V3_ISIC500_RESULTS.md`
- T049 v3 output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/`
- T045 result: `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_validation100_q_bch5_60/summary.json`
- T045 review blocker: `review-stage/T045_QBCH5_FALLBACK_CLAIM_REVIEW.md`
- T040 current PDF: `paper/main.pdf`
- T040 compile audit: `paper/COMPILE_AUDIT.md`
- T040 TeX toolchain: `/data/wyt/envs/medtrace-aris-tinytex`
- T045 helper memos: `.aris/agent_assist/t045_method_redesign_options.md`, `.aris/agent_assist/t045_claim_narrowing_options.md`, `.aris/agent_assist/t045_execution_parallel_plan.md`
- Evaluation protocol: `EVALUATION_ALIGNMENT.md`
- Dashboard: `http://127.0.0.1:3217/`
