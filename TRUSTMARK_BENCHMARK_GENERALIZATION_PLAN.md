# TrustMark Benchmark Generalization Plan

**Purpose**: test whether the proxy-aware decode-gated controller is only a medical-ROI method, or whether it generalizes to TrustMark-style natural/face/image-quality benchmarks strongly enough to justify a broader CVPR/ICCV direction.

## Current Trigger

The ISIC `smoke32` proxy-aware LCDP result is positive:

- `lcdp_proxy_drop_0.01` JPEG-70 decode: `0.78125`
- `plain_mask_scaling` JPEG-70 decode: `0.65625`
- `lcdp_proxy_drop_0.01` ROI MSE: `0.22434`
- `plain_mask_scaling` ROI MSE: `0.24939`
- `lcdp_proxy_drop_0.01` proxy drift: `-0.00061`
- `plain_mask_scaling` proxy drift: `-0.00070`

This is not enough to claim a generic watermarking contribution because the current evidence is medical-mask-specific and only `N=32`. The sanity check is whether the same controller improves the robustness/important-region distortion trade-off on TrustMark benchmark-style data.

## Execution Directive

- Executor: ARIS Codex CLI.
- Target host: `232`.
- Environment: `232:/data/wyt/envs/medtrace-aris`, Python `/data/wyt/envs/medtrace-aris/bin/python`.
- Code root: `232:/home/wyt/code/medtrace-aris`.
- Data/output root: `/data/wyt/datasets/medtrace-aris`.
- The initial DIV2K32 benchmark has already completed; do not relaunch it or resume the stopped secondary wave unless the selection objective is revised.
- Runtime guardrail before any future T030 launch: check `nvidia-smi`, `tmux ls`, and `pgrep -af "eval_lcdp_search|eval_trustmark_benchmark"` immediately before starting. Use separate output directories and record host/command/PID/log/output metadata.
- Do not launch the same benchmark on `231` unless the user explicitly changes this directive.

## Current Preparation Status

- Evaluator implemented: `scripts/eval_trustmark_benchmark_generalization.py`.
- Dataset helper implemented: `scripts/prepare_trustmark_benchmark_data.py`.
- Local code-smoke output exists at `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/code_smoke_trustmark_examples/`; this used bundled TrustMark example images and is **not** benchmark evidence.
- Official DIV2K validation HR was downloaded and extracted under `/data/wyt/datasets/medtrace-aris/trustmark_benchmark_generalization/div2k/`.
- Initial manifest: `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/prep_official_div2k/generic_benchmark_manifest.csv` with 32 DIV2K validation images.
- The evaluator, helper, manifest, and DIV2K images are synced to `232`; the main DIV2K32 job completed and was synced locally to `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/`.
- Initial DIV2K32 result: vanilla TrustMark remains strongest for decode (`1.0/0.9062` clean/JPEG70). `plain_importance_scaling` reduces important-region MSE to `0.4237` with JPEG70 decode `0.7500`; `lcdp_search` reduces important-region MSE further to `0.2782` but drops JPEG70 decode to `0.4375`; importance-gated LCDP drops JPEG70 further. This is negative for a broad CVPR/ICCV-style generalization claim.
- CLIC and MetFace remain staging blockers until official accessible image directories are provided or downloaded through a verified route.

## Dataset Targets

Use small subsets first, in this order:

1. `CLIC` or a CLIC-like validation subset.
2. `DIV2K` validation subset.
3. `MetFace` or another face/image benchmark used or cited around TrustMark.

If official download is blocked, record the blocker and use the smallest reproducible public fallback. Do not silently substitute ISIC or project-local smoke images as the generalization result.

## Generic Importance Maps

TrustMark benchmark datasets do not have lesion masks, so the medical `ROI/proxy drift` metrics cannot be copied directly. The first generic evaluation should define deterministic, no-training importance maps:

- face/skin region for face images if a cheap fixed detector is already available;
- saliency/edge/JND-style map for natural images;
- center/objectness fallback only if saliency/face detection is unavailable, clearly labeled as weak.

Report these as **important-region distortion**, not clinical proxy preservation.

## Compared Variants

Minimum:

- vanilla `TrustMark`;
- uniform weakening;
- plain importance-map scaling;
- decode-gated LCDP;
- proxy/importance-aware LCDP with thresholds analogous to `{0.001, 0.002, 0.005, 0.01}` where applicable.

## Metrics

- clean decode exact match;
- JPEG-70 decode exact match;
- bit accuracy if exact match is too brittle;
- PSNR / SSIM;
- important-region MSE;
- background MSE;
- important-region residual energy fraction;
- runtime seconds/image;
- peak GPU memory;
- candidate count and accepted-candidate rate.

## Initial Scale

- Start with `N=32` per dataset.
- Do not scale DIV2K further unless a revised generic selection objective directly addresses the observed decode collapse. If a future result is positive and runtime is acceptable, scale to `N=100` for at least two datasets.
- Use bootstrap confidence intervals before claiming generalization.

## Decision Gate

Continue toward a generic CVPR/ICCV-style direction only if:

- the controller improves the decode/important-region-distortion trade-off over plain importance-map scaling on at least two non-medical datasets;
- confidence intervals support the effect at `N=100` or larger;
- vanilla TrustMark remains a strong baseline, and the paper claim is not just "parameter search is useful."

Otherwise, keep the main paper as BIBM-focused medical post-hoc watermark adaptation, and treat this benchmark as an appendix/future-work sanity check.

## Expected Artifacts

- `scripts/eval_trustmark_benchmark_generalization.py` or equivalent.
- `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/`
- `TRUSTMARK_BENCHMARK_GENERALIZATION_RESULTS.md`
- CSV/JSON tables for per-image, per-variant, and candidate-level metrics.
- Plots: Pareto curve, robustness line plot, important-region boxplot, residual heatmap examples.
