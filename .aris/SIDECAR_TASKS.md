# ARIS Sidecar Task Sheet

- Updated: `2026-05-10T14:37:02+08:00`
- Purpose: compact, bounded task sheet for sidecar Codex rounds.

## Read Budget

- Read this file and `.aris/EXECUTION_SNAPSHOT.md` first.
- Do not dump full `.aris/TODO_QUEUE.md`, `.aris/BIBM_STATUS.md`, or `.aris/remote_gpu_jobs.md`.
- If editing a state file, use targeted `rg -n` plus a small line window around the exact target.
- Apply documentation hygiene: update compact state files frequently, but edit paper-facing markdown only for material method/evidence/claim changes.
- Archive superseded status as concise round logs under `.aris/logs/rounds/`.
- For LCDP parameter work, read `LCDP_PARAMETER_BOUNDARY.md` first and avoid repeating recorded boundary reselections.
- Max one concrete action per sidecar round; no long experiments.

## Live Experiment Summary

- `validation100`: `complete` 100/100 current `complete` updated `2026-05-10T02:54:56+08:00`; session `aris_validation100_proxy_aware_232`; output `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware`
- `t030_div2k32_blur1_parallel_232`: `stale-partial/stopped` 3/32 current `div2k_valid_hr/0803` updated `2026-05-10T01:59:17+08:00`; session `aris_t030_div2k32_blur1_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_blur1_parallel_232`
- `t030_div2k32_center_jpeg70_parallel_232`: `stale-partial/stopped` 9/32 current `div2k_valid_hr/0809` updated `2026-05-10T02:01:26+08:00`; session `aris_t030_div2k32_center_jpeg70_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_center_jpeg70_parallel_232`
- `t030_div2k32_crop95_parallel_232`: `stale-partial/stopped` 3/32 current `div2k_valid_hr/0803` updated `2026-05-10T01:59:22+08:00`; session `aris_t030_div2k32_crop95_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_crop95_parallel_232`
- `t030_div2k32_edge_wide_parallel_232`: `stale-partial/stopped` 2/32 current `div2k_valid_hr/0802` updated `2026-05-10T01:56:56+08:00`; session `aris_t030_div2k32_edge_wide_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_edge_wide_parallel_232`
- `t030_div2k32_jpeg50_parallel_232`: `stale-partial/stopped` 4/32 current `div2k_valid_hr/0804` updated `2026-05-10T01:59:02+08:00`; session `aris_t030_div2k32_jpeg50_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_jpeg50_parallel_232`
- `t030_div2k32_jpeg60_parallel_232`: `stale-partial/stopped` 7/32 current `div2k_valid_hr/0807` updated `2026-05-10T02:00:36+08:00`; session `aris_t030_div2k32_jpeg60_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_jpeg60_parallel_232`
- `t030_div2k32_jpeg80_parallel_232`: `stale-partial/stopped` 8/32 current `div2k_valid_hr/0808` updated `2026-05-10T02:01:41+08:00`; session `aris_t030_div2k32_jpeg80_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_jpeg80_parallel_232`
- `t030_div2k32_parallel_232`: `complete` 32/32 current `complete` updated `2026-05-10T02:15:16+08:00`; session `aris_t030_div2k32_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232`
- `t030_div2k32_resize75_parallel_232`: `stale-partial/stopped` 3/32 current `div2k_valid_hr/0803` updated `2026-05-10T01:59:22+08:00`; session `aris_t030_div2k32_resize75_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_resize75_parallel_232`
- `t030_div2k32_top15_jpeg70_parallel_232`: `stale-partial/stopped` 4/32 current `div2k_valid_hr/0804` updated `2026-05-10T01:59:01+08:00`; session `aris_t030_div2k32_top15_jpeg70_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_top15_jpeg70_parallel_232`
- `t030_div2k32_top35_jpeg70_parallel_232`: `stale-partial/stopped` 4/32 current `div2k_valid_hr/0804` updated `2026-05-10T01:59:09+08:00`; session `aris_t030_div2k32_top35_jpeg70_232`; output `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_top35_jpeg70_parallel_232`

## Preferred Sidecar Actions

- `T021` `DONE`: Run a bounded validation100 ablation package separating hard-binary vs soft mask, proxy threshold, JPEG gate, residual cap, background gain, texture/JND gain, and candidate count; hard-binary selected-parameter ablation shows slightly lower ROI MSE but worse JPEG70 decode, supporting the soft boundary map as a robustness-preserving choice Target: `scripts/eval_hard_binary_ablation.py + scripts/summarize_t021_ablation.py + /data/wyt/datasets/medtrace-aris/eval/hard_binary_ablation_validation100/ + /data/wyt/datasets/medtrace-aris/eval/t021_bounded_ablation_summary/`
- `T022` `DONE`: Build the validation100 paper figure/table package from existing outputs: boundary bubble with exact table, JPEG robustness curve, ROI/proxy/learned-proxy boxplots, residual heatmap, lesion-boundary zooms, candidate-surface bubble, ablation heatmap, runtime/candidate chart, residual histograms, and exact companion CSV/Markdown tables Target: `scripts/build_paper_figure_package.py + /data/wyt/datasets/medtrace-aris/eval/paper_figures_validation100/`
- `T027` `DONE`: Run time/memory overhead profiling for vanilla TrustMark, plain mask scaling, LCDP, and proxy-aware LCDP on smoke32 and validation100; validation100 telemetry is populated and included in the T022 runtime/candidate-count figure/table Target: `runtime_memory_profile.csv + runtime_memory_profile.md + /data/wyt/datasets/medtrace-aris/eval/paper_figures_validation100/table_appendix_runtime_candidate_count.csv`
- `T028` `DONE`: Run invisibility evaluation beyond PSNR/SSIM: residual magnitude maps, ROI/background residual histograms, lesion-boundary zoom panels, and optional LPIPS if dependency cost is acceptable; validation100 package now includes residual heatmaps, ROI/background histograms, and lesion-boundary zoom panels in the T022 figure package Target: `/data/wyt/datasets/medtrace-aris/eval/paper_figures_validation100/fig_main_residual_heatmap_grid.png + fig_main_lesion_boundary_zoom_panel.png + fig_appendix_residual_roi_bg_histograms.png`
- `T029` `TODO/preflight-ready`: Fixed TinyUNet checkpoint from `T037` exists; next normal executor round can build Grad-CAM-style diagnostic overlays for original vs selected validation100 outputs in an isolated output directory. Report only as diagnostic visualization, not clinical-preservation evidence. Target: `scripts/build_gradcam_attention_grid.py + /data/wyt/datasets/medtrace-aris/eval/t029_gradcam_attention_validation100/gradcam_attention_grid.* + diagnostic_proxy_notes.md`
- `T023` `DONE`: Add bounded removal/editing stress tests inspired by TrustMark ICCV 2025, VINE/W-Bench, and 2025 diffusion-editing attack papers; report as stress tests, not guaranteed robustness. Completed on `60` as three conda-backed GPU shards over `smoke32`; merged outputs live under `/data/wyt/datasets/medtrace-aris/eval/t023_removal_editing_smoke32_60/`. Target: `/data/wyt/datasets/medtrace-aris/eval/t023_removal_editing_smoke32_60/`
- `T030` `DONE`: Run a TrustMark benchmark-style generalization sanity check on `232`: main DIV2K32 result is synced locally and is negative for a broad CVPR/ICCV-style claim because vanilla keeps much stronger decode; keep as appendix/future-work unless CLIC/MetFace are later staged and positive. Target: `scripts/eval_trustmark_benchmark_generalization.py + scripts/prepare_trustmark_benchmark_data.py + /data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/`

## Hard Stops

- Do not start/stop/migrate GPU jobs from sidecar.
- Do not read more than 100 lines from any one long markdown file.
- End after updating state or one lightweight artifact.
