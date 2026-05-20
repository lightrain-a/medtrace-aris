# Next Execution And Paper Plan

Updated: `2026-05-10T03:12:00+08:00`

## Current Decision

The project should proceed as a BIBM-style medical imaging paper, not a generic CVPR/ICCV watermarking paper yet.

The validation100 package is now positive on the core BIBM tradeoff against plain mask scaling: `lcdp_proxy_drop_0.005` improves JPEG70 decode by `+0.20` and ROI MSE by `-0.045` on paired `N=100` ISIC images, while clean decode is tied. The safe claim is therefore:

> A frozen robust watermarker can be post-hoc adapted with lesion/proxy-aware decode-gated candidate selection to improve the robustness-vs-lesion-distortion operating point for medical images.

Do not claim clinical safety. Do not claim generic watermarking superiority. Do not claim texture-guided residual redistribution as the main innovation.

## Next Code Tasks

| ID | Priority | Task | Output |
|---|---|---|---|
| T037 | P0 | Add or explicitly rule out a cheap fixed learned ISIC lesion-segmenter check for validation100 selected outputs, because Claude flagged the deterministic proxy as insufficient for BIBM clinical relevance. | `learned_segmenter_proxy_validation100/`, `diagnostic_proxy_notes.md` |
| T038 | P0 | Add paper-facing ROI/RONI trade-off wording and citations so the validation100 background-MSE increase is framed as an explicit clinical-prioritization trade-off, not hidden. | `RELATED_WORK_SUMMARY.md`, `PAPER_PLAN.md`, manuscript text |
| T021 | P0 | Finish the ablation gap: hard-binary ablation plus sensitivity over proxy threshold, JPEG gate, residual cap, background gain, and candidate count. Avoid broad sweeps unless a small pilot changes the claim. | ablation CSV/table/heatmap |
| T022 | P1 | Turn existing result CSVs into paper figures: selected operating-point Pareto bubble, robustness curve, ROI/proxy box or violin, residual/zoom panel, runtime/candidate chart. | `plots/*.pdf`, figure notes |
| T016A | P1 | Verify or acquire a bounded public synthetic dermoscopy subset under `/data/wyt`, only after T037/T038 lock the claim wording. | synthetic split manifest |
| T016 | P1 | Run the bounded synthetic generated-image scope check; use it to justify or soften the phrase `AI-generated medical images`. | synthetic-scope outputs |

Execution rule: use CUDA for every TrustMark encode/decode evaluation, learned segmenter proxy, classifier/Grad-CAM check, or image-model inference whenever CUDA is available. The project scripts default `--device auto`, which resolves to CUDA before CPU; pass `--device cpu` only as an explicit fallback and record why. Use 232 for GPU-backed evaluation unless a fresh check shows 231/67/69 are clearly better. Do not fill 232 with many TrustMark evaluator jobs just because GPU utilization is low; the evaluator is partly CPU/I/O/decode-call bound. Prefer one priority run plus one bounded sidecar analysis job, each with isolated output directories.

## Chapter Plan

### 1. Introduction

Frame the clinical/biomedical problem: generated medical images need traceability, but watermarking must not perturb lesion regions or downstream diagnostic proxies. Emphasize generator-agnostic post-hoc deployment.

### 2. Related Work

Organize by:

- robust invisible watermarking for generated images, with TrustMark as the strong frozen backbone;
- localized and mask-aware watermarking, including WAM-style localized messages;
- medical image watermarking and ROI-aware preservation;
- watermark removal/stress testing and why we report bounded robustness rather than unconditional security.

### 3. Problem Definition

Define the post-hoc setting: input image, lesion mask/proxy, frozen watermark encoder/decoder, message, allowed perturbation budget, attacks, and accepted operating point. State that the goal is a tradeoff improvement under decode gates, not perfect robustness.

### 4. Method

Describe a controller around a frozen watermarker:

- extract the TrustMark residual;
- construct lesion/proxy/JND budget maps;
- generate candidate residual placements with residual caps and background compensation;
- decode-gate under clean/JPEG70 attacks;
- proxy-gate by lesion segmentation drift;
- select the lowest lesion-distortion candidate among feasible candidates.

### 5. Experiments

Use claim-driven blocks:

- validation100 main result and bootstrap CIs;
- robustness curves across JPEG/blur/resize/crop/noise;
- ablations for binary mask, soft mask, JND/texture, decode gate, proxy gate, residual cap, and background compensation;
- invisibility and lesion-region visual analysis;
- runtime/memory overhead;
- second-backbone and DIV2K sanity checks as secondary evidence.

### 6. Discussion And Limitations

State the limits clearly: validation is on real medical images as a proxy for post-hoc generated images; clinical safety is not proven; generic natural-image generalization is not yet established; the method trades background distortion/runtime for lesion protection and decode robustness.

## Figure Plan

The boundary-search experiment should not be shown as a long table only.

Recommended main paper figure:

- Panel A: Pareto/bubble scatter, x = ROI MSE lower is better, y = JPEG70 decode higher is better, bubble size = clean decode rate, color = method family.
- Panel B: JPEG robustness curve across JPEG90/80/70/60/50 for vanilla, plain, LCDP.
- Panel C: ROI/proxy drift box or violin plot.
- Panel D: qualitative residual/lesion-boundary zoom panel.

Recommended appendix figure:

- Candidate-surface bubble plot, x = ROI MSE, y = JPEG70 decode, bubble size = clean decode, color = candidate family, black line = empirical Pareto envelope.
- Parameter heatmap over residual cap and background gain.
- Runtime/candidate-count chart.

Different circle sizes are useful for boundary exploration, but they should encode a third gate such as clean decode or proxy drift. They should not replace exact result tables, because area perception is imprecise.

## 232 Scheduling Plan

Current state at `2026-05-10T02:56+08:00`:

- `validation100` completed `100/100`.
- Remote package exists at `232:/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package_remote`.
- Local package exists at `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package`.
- 232 GPU is idle, but this workload has shown low GPU utilization because most cost is repeated decoding, PIL attacks, image metrics, and bookkeeping.

Next use of 232:

1. Do not relaunch validation100.
2. If ARIS needs a new job, first run lightweight analysis/figure generation from existing outputs.
3. Only after Claude review, launch a bounded missing-ablation or learned-segmenter job on 232 with `CUDA_VISIBLE_DEVICES=0` and script default `--device auto` or explicit `--device cuda`.
4. Keep partial T030 secondary-wave outputs stopped unless explicitly resumed one at a time.

## Paper Claim Gate

The validation100 result is strong enough to write a BIBM-focused results section if Claude agrees with the claim boundary:

- supported: improved robustness-vs-lesion-distortion operating point over plain mask scaling on ISIC validation100;
- supported: post-hoc and frozen-backbone control, no generator training;
- partially supported: lesion proxy preservation, because the paired proxy deltas are small but not all intervals are cleanly favorable;
- not supported: broad clinical non-inferiority;
- not supported: generic CVPR-level watermarking superiority;
- not supported: residual redistribution alone as the central novelty.

## ARIS Executor Directive

Read this file before the next autonomous round. The next executor round should follow the live `.aris/TODO_QUEUE.md` task IDs, with `T037` and `T038` as the next P0 gates. Do not relaunch `validation100`; do not resume the stopped T030 wave all at once. Update `.aris/TODO_QUEUE.md`, `.aris/BIBM_STATUS.md`, `.aris/EXECUTION_SNAPSHOT.md`, and `.aris/remote_gpu_jobs.md` if any remote status changes.
