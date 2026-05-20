# Initial Results Table

**Date**: 2026-05-09  
**Result type**: executable smoke-test result from runnable prototype code  
**Status**: early pilot evidence, now includes real-mask ISIC gates, but the main validation100 claim is under protocol correction

## Protocol Correction: TrustMark Q/BCH5

`T041` found an evaluation mismatch that affects paper-facing claims. The upstream TrustMark all-round baseline should use model `Q` with `BCH_5`, while earlier main runs likely used the previous wrapper default `P` unless their `summary.json` explicitly records `trustmark_model_type = Q`. Therefore the completed validation100 result below is retained as legacy/high-visual-quality evidence, not as the final fair main table.

Under the completed `smoke8` Q/BCH5 check at `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_q_bch5_bitmetrics/`, vanilla and plain mask scaling both reached clean/JPEG70 exact recovery `1.0/1.0`. Current LCDP variants reached only `0.75/0.75`, with clean bit errors `9.25` and JPEG70 bit errors `15.25`, exceeding the BCH_5 correction budget. The next required step is `T042`: retune under explicit Q/BCH5 before any final validation100 paper claim.

## Scope Of This Result

This table summarizes the first successful end-to-end prototype run using:

- frozen `TrustMark` backbone
- lesion-aware post-hoc residual redistribution
- local sample image `external_candidates/trustmark/images/ripley.jpg`
- local lesion mask asset `prototype/assets/ripley_mask.png`
- CPU-only isolated environment `.venv-medtrace`

This is not yet a paper-scale ISIC result. It is the first concrete measured output proving that:

1. the selected baseline runs locally,
2. the prototype can modify the residual post-hoc,
3. watermark decoding can remain intact after lesion-aware redistribution.

This document now also includes bounded **real-mask ISIC** results using the required control set:

- `vanilla TrustMark`
- `uniform weakening`
- `plain mask scaling`
- `ours`

It now also points to the completed `T026` scale-up package:

- completed package: `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/`
- completed larger run: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/`
- completed validation100 package: `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/`

## Main Smoke-Test Outcome

### Clean decode behavior

| System | Decode Present | Decode Match Payload | Removal After Ours Still Decodes |
|---|---:|---:|---:|
| Vanilla `TrustMark` | Yes | Yes | n/a |
| Lesion-aware prototype | Yes | Yes | No |

Interpretation:

- the post-hoc lesion-aware adjustment preserved exact payload recovery on the local smoke case
- `TrustMark.remove_watermark` suppressed decode as expected on the post-processed image

## Distortion And Energy Metrics

From `prototype/smoke/report.json`:

| Metric | Vanilla `TrustMark` | Lesion-aware prototype | Direction |
|---|---:|---:|---|
| PSNR | 51.5289 | 45.8691 | worse globally |
| SSIM | 0.999498 | 0.999264 | slightly worse globally |
| ROI MSE | 0.81034 | 0.44416 | **better** |
| Background MSE | 0.40659 | 1.86130 | worse in background |
| ROI energy fraction | 0.22481 | 0.04923 | **much better** |

## Best Valid Candidate On This Case

Among candidates that still decoded correctly, the strongest low-ROI setting was:

- `beta = 0.1`
- `wm_strength = 0.8`

Measured metrics for that candidate:

| Metric | Value |
|---|---:|
| PSNR | 52.2724 |
| SSIM | 0.999623 |
| ROI MSE | 0.01037 |
| Background MSE | 0.43919 |
| ROI energy fraction | 0.02601 |

This candidate-level result is more favorable than the top-level `ours_metrics` summary written by the prior smoke pipeline, which indicates the reporting script and candidate-selection summary should be aligned before the larger pilot.

## What This Supports

This initial result supports only bounded claims:

- the selected `TrustMark` backbone is reproducible locally
- post-hoc lesion-aware redistribution is technically feasible
- there exist parameter settings that preserve exact decoding while materially reducing lesion-region energy on the smoke case

## First Real-Mask ISIC Gate

### Gate setup

This bounded acceptance check used:

- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke1.txt`
- output: `/data/wyt/datasets/medtrace-aris/eval/isic_smoke1_fastgate/`
- lesion mask: real ISIC 2018 segmentation mask
- controls: vanilla, uniform weakening, plain mask scaling, ours
- fast attack subset: JPEG-70 only
- trimmed gate hyperparameters:
  - `beta = 0.4`
  - redistribution strength `0.8`
  - uniform weakening strength `0.8`

### Quantitative result on the first real lesion image

| Variant | Clean Decode | JPEG-70 Decode | PSNR | SSIM | ROI MSE | BG MSE | ROI Energy Fraction |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vanilla `TrustMark` | 1 | 1 | 51.5042 | 0.999191 | 0.701657 | 0.455779 | 0.024607 |
| Uniform weakening | 1 | 1 | 52.0944 | 0.999291 | 0.587342 | 0.398299 | 0.023776 |
| Plain mask scaling | 1 | 1 | 52.1855 | 0.999307 | 0.098157 | 0.398148 | 0.009826 |
| Ours | 1 | 1 | 52.1515 | 0.999306 | 0.098182 | 0.401286 | 0.009711 |

### Immediate interpretation

What this result supports:

- decode preservation survives the first real-mask ISIC gate
- lesion-region distortion can be reduced sharply relative to vanilla `TrustMark`
- the control-complete evaluator is operational on real lesion masks

What this result does **not** support yet:

- that texture-guided redistribution clearly beats plain mask scaling
- that the current novelty story is already safe to scale unchanged

The key tension is simple:

- `ours` is effectively tied with `plain mask scaling` on this first real lesion image
- the tie is close enough that the stronger claim about texture-guided redistribution being necessary is not currently justified

So the real-mask gate succeeded on **feasibility**, but not yet on **novelty isolation**.

## Final `smoke32` Crossover Gate

### Gate setup

The completed hard evidence gate for redistribution used:

- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt`
- output: `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/`
- selected summary attack: JPEG-70
- candidate-surface attacks: JPEG `{70, 50, 40, 30, 20}`
- candidate sweep:
  - `beta in {0.3, 0.5, 0.7}`
  - watermark strength in `{0.6, 0.8, 1.0}`

The evaluator now records both:

- selected-point per-variant summaries
- full candidate-surface crossover logs for `plain mask scaling` and `ours`

### Final selected-point summary

The batch processed `32 / 32` real lesion images.

Selected-point summary from `summary.json`:

| Variant | Clean Decode | JPEG-70 Decode | PSNR | SSIM | ROI MSE | BG MSE | ROI Energy Fraction |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vanilla `TrustMark` | 1.0000 | 0.8438 | 49.8911 | 0.998274 | 0.884907 | 0.569798 | 0.344488 |
| Uniform weakening | 0.8750 | 0.5625 | 50.8501 | 0.998658 | 0.680875 | 0.466595 | 0.333600 |
| Plain mask scaling | 0.9062 | 0.1875 | 52.2689 | 0.998988 | 0.150482 | 0.481065 | 0.207749 |
| Ours | 0.8750 | 0.1875 | 51.4662 | 0.998919 | 0.153020 | 0.623323 | 0.166426 |

### Full frontier analysis

Artifact:

- `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_full/frontier_summary_jpeg70.md`

Final verdict from the analysis artifact:

- no clear Pareto dominance on the shared frontier
- selected-point differences must not be treated as frontier dominance without same-budget comparison
- no candidate point in this sweep reached the script's strict clean-decode frontier filter of `clean_decode_match_rate = 1.0`

Key same-point observations from the full surface:

- at `beta=0.3, strength=1.0`, both methods reach JPEG-70 decode `0.3438` at nearly identical ROI MSE
- at `beta=0.5, strength=1.0`, plain mask scaling is higher by one image (`0.5625` vs `0.5312`)
- at `beta=0.7, strength=1.0`, both methods reach JPEG-70 decode `0.7188` at nearly identical ROI MSE
- at `beta=0.5, strength=0.8` and `beta=0.7, strength=0.8`, `ours` is higher by one image, but the effect is small and accompanied by higher background distortion
- the observed same-point deltas are therefore only `-1/32`, `0/32`, or `+1/32`, not a stable redistribution advantage

### Final interpretation

What this completed `smoke32` evidence supports:

- lesion-aware ROI control is clearly useful relative to vanilla `TrustMark` for reducing lesion-region distortion
- plain mask scaling and texture-guided redistribution both sharply reduce ROI MSE relative to vanilla
- the current redistribution implementation reduces ROI energy fraction relative to plain mask scaling at the selected point, but does not improve the JPEG-70 decode rate or ROI MSE
- the batch evaluator and frontier-analysis tooling are sufficient to reject the stronger redistribution-dominance claim for this implementation and grid

What this completed `smoke32` evidence does **not** support:

- that redistribution is Pareto-dominant over plain mask scaling on the shared ROI-distortion / decode frontier
- that redistribution already deserves to be the paper’s primary novelty claim
- that the current method improves robustness at matched ROI distortion over the simpler lesion-aware scaling control

The locked claim boundary is therefore:

- the primary supported method claim is **lesion-aware post-hoc residual control** on a frozen watermarking backbone
- redistribution is demoted to a secondary/conditional analysis component
- any future redistribution claim must be tied to a new mechanism or a new surface that actually expands the feasible frontier

## Lesion-Analysis Proxy Gate

### Gate setup

`T015` completed as a bounded CPU-safe deterministic proxy gate:

- script: `scripts/eval_lesion_proxy.py`
- output: `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32_max1024/`
- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt`
- evaluation resolution: resized so the longer side is at most `1024` pixels
- proxy: fixed CIELAB-lightness / HSV-saturation thresholding, not a clinically validated segmenter
- selected watermark points: reused from the completed `smoke32` crossover gate

### Quantitative proxy result

| Variant | GT Jaccard | GT Dice | Delta GT Jaccard | Jaccard vs Clean Proxy | Failure Rate Drop >0.01 | Abs Area Delta vs Clean |
|---|---:|---:|---:|---:|---:|---:|
| Clean | 0.6926 | 0.7849 | +0.0000 | 1.0000 | 0.0000 | 0.0000 |
| Vanilla `TrustMark` | 0.6924 | 0.7848 | -0.0002 | 0.9892 | 0.0000 | 0.0015 |
| Plain mask scaling | 0.6917 | 0.7843 | -0.0009 | 0.9907 | 0.0312 | 0.0017 |
| Ours / redistribution | 0.6806 | 0.7732 | -0.0120 | 0.9714 | 0.1250 | 0.0031 |

### Proxy interpretation

This result weakens the current redistribution variant. It does not support a clinical-proxy preservation claim for `ours`: the fixed proxy drifts more for redistribution than for vanilla or plain mask scaling. The safe wording is now image-space lesion distortion reduction for mask-aware controls, plus an explicit negative proxy finding for the current redistribution implementation.

## First `LCDP-search` Smoke Gate

### Gate setup

The first decode-gated lesion/JND candidate-selection prototype ran on a tiny resized split:

- script: `scripts/eval_lcdp_search.py`
- output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/`
- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke2.txt`
- evaluation resolution: resized so the longer side is at most `1024` pixels
- hard decode gate: clean decode match and JPEG-70 decode match
- candidate rows: `120` across fair plain-mask, redistribution, and LCDP candidate sets
- LCDP accepted hard-decode rows: `30 / 96`
- plain-mask accepted hard-decode rows: `6 / 12`

### Quantitative smoke result

| Variant | Clean Decode | JPEG-70 Decode | ROI MSE | BG MSE | ROI Energy Fraction |
|---|---:|---:|---:|---:|---:|
| Vanilla `TrustMark` | 1.0000 | 1.0000 | 0.7400 | 0.4956 | 0.0517 |
| Fair decode-gated plain mask scaling | 1.0000 | 1.0000 | 0.0826 | 0.4943 | 0.0175 |
| Fair decode-gated ours / redistribution | 1.0000 | 1.0000 | 0.0827 | 0.5030 | 0.0170 |
| `LCDP-search` | 1.0000 | 1.0000 | 0.0644 | 0.4458 | 0.0162 |

### Smoke interpretation

This is not paper-scale evidence, but it justifies continuing the decode-gated lesion/JND adaptation path. After patching the evaluator so plain mask scaling, redistribution, and `LCDP-search` are all selected under the same clean/JPEG-70 decode gate, `LCDP-search` still has lower ROI MSE than the fair plain-mask baseline on two resized images. The next required gate is `smoke8` or `smoke32` under the same decode constraints, joined with lesion-proxy drift.

## Fair `LCDP-search` Smoke8 Gate

### Gate setup

The fair decode-gated LCDP comparison was scaled to a deterministic `smoke8` split:

- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt`
- output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/`
- evaluation resolution: resized so the longer side is at most `1024` pixels
- hard decode gate: clean decode match and JPEG-70 decode match
- LCDP candidate rows: `384`
- LCDP accepted hard-decode rows: `67`

### Quantitative smoke8 result

| Variant | Clean Decode | JPEG-70 Decode | ROI MSE | BG MSE | ROI Energy Fraction | PSNR | SSIM |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vanilla `TrustMark` | 1.0000 | 1.0000 | 0.8044 | 0.5014 | 0.2793 | 50.4448 | 0.997340 |
| Fair decode-gated plain mask scaling | 0.8750 | 0.8750 | 0.1672 | 0.4842 | 0.1813 | 52.1747 | 0.997910 |
| Fair decode-gated ours / redistribution | 0.8750 | 0.8750 | 0.1514 | 0.6531 | 0.1228 | 51.1131 | 0.997877 |
| `LCDP-search` | 0.8750 | 0.8750 | 0.1442 | 0.4024 | 0.1882 | 53.1772 | 0.998319 |

### Smoke8 interpretation

This strengthens but does not settle the LCDP path. At the same clean/JPEG-70 decode rate as the fair lesion-aware controls, `LCDP-search` has the lowest ROI MSE, lowest background MSE, highest PSNR, and highest SSIM on `N=8`. However, all lesion-aware variants drop to `7/8` clean/JPEG-70 decode, and lesion-proxy drift has not yet been measured on the selected LCDP outputs. The next gate is fair `smoke32` plus proxy drift, not paper drafting.

## Fair `LCDP-search` Smoke32 Gate And Proxy Join

### Gate setup

The fair decode-gated comparison was scaled to the full deterministic resized `smoke32` split:

- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt`
- LCDP output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/`
- proxy output: `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/`
- evaluation resolution: resized so the longer side is at most `1024` pixels
- hard decode gate: clean decode match and JPEG-70 decode match
- LCDP candidate rows: `2304`
- LCDP accepted hard-decode rows: `538` (`0.2335`)

### Quantitative smoke32 result

| Variant | Clean Decode | JPEG-70 Decode | ROI MSE | BG MSE | ROI Energy Fraction | PSNR | SSIM |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vanilla `TrustMark` | 1.0000 | 0.8750 | 0.8959 | 0.5731 | 0.3494 | 49.8459 | 0.996912 |
| Fair decode-gated plain mask scaling | 0.9062 | 0.6562 | 0.2494 | 0.5374 | 0.2467 | 51.4852 | 0.997859 |
| Fair decode-gated ours / redistribution | 0.8750 | 0.6562 | 0.2480 | 0.6839 | 0.2024 | 50.8662 | 0.997820 |
| `LCDP-search` | 0.9688 | 0.7812 | 0.2237 | 0.5272 | 0.2415 | 51.5581 | 0.998008 |

### LCDP proxy result

| Variant | GT Jaccard | GT Dice | Delta GT Jaccard | Jaccard vs Clean Proxy | Failure Rate Drop >0.01 | Abs Area Delta vs Clean |
|---|---:|---:|---:|---:|---:|---:|
| Clean | 0.6926 | 0.7849 | +0.0000 | 1.0000 | 0.0000 | 0.0000 |
| Vanilla `TrustMark` | 0.6924 | 0.7848 | -0.0002 | 0.9892 | 0.0000 | 0.0015 |
| Fair plain mask scaling | 0.6919 | 0.7844 | -0.0007 | 0.9905 | 0.0312 | 0.0016 |
| Fair ours / redistribution | 0.6808 | 0.7733 | -0.0118 | 0.9715 | 0.0938 | 0.0030 |
| `LCDP-search` | 0.6821 | 0.7743 | -0.0106 | 0.9704 | 0.0625 | 0.0032 |

### Smoke32 interpretation

This is the strongest LCDP evidence so far on image-space and decode metrics: `LCDP-search` beats fair plain mask scaling on clean decode, JPEG-70 decode, ROI MSE, background MSE, PSNR, and SSIM on resized `smoke32`. However, the deterministic lesion proxy does **not** support a clinical-proxy preservation claim: LCDP proxy drift (`-0.0106`) is much worse than fair plain mask scaling (`-0.0007`) and closer to redistribution (`-0.0118`). The safe conclusion is that decode-gated lesion/JND candidate selection improves the robustness-fidelity operating point, but it needs proxy-aware selection or a learned fixed segmenter check before it can be claimed as clinically safer than binary mask scaling.

## Proxy-Aware `LCDP-search` Smoke32 Gate

### Gate setup

Claude blocked the previous LCDP claim and required proxy-aware candidate selection before synthetic scope. The evaluator now supports a joint hard gate: clean decode, JPEG-70 decode, and deterministic proxy Jaccard-drop threshold.

- output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/`
- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt`
- evaluation resolution: resized so the longer side is at most `1024` pixels
- thresholds: max Jaccard drop `{0.001, 0.002, 0.005, 0.01}`
- LCDP candidate rows: `11520`

### Threshold-sweep result

| Variant | Clean Decode | JPEG-70 Decode | ROI MSE | BG MSE | Delta GT Jaccard | Jaccard Drop | Acceptance |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fair plain mask scaling | 0.9062 | 0.6562 | 0.2494 | 0.5374 | -0.0007 | 0.0014 | n/a |
| `LCDP proxy drop 0.001` | 0.9688 | 0.6562 | 0.2175 | 0.4972 | -0.0002 | 0.0010 | 0.1215 |
| `LCDP proxy drop 0.002` | 0.9688 | 0.7188 | 0.2259 | 0.5005 | -0.0004 | 0.0012 | 0.1628 |
| `LCDP proxy drop 0.005` | 0.9688 | 0.7500 | 0.2255 | 0.5163 | -0.0006 | 0.0014 | 0.2040 |
| `LCDP proxy drop 0.01` | 0.9688 | 0.7812 | 0.2243 | 0.5254 | -0.0006 | 0.0014 | 0.2144 |

### Proxy-aware interpretation

The proxy-aware gate does **not** collapse. At the reviewer-recommended `0.005` threshold, accepted LCDP candidates keep proxy drift comparable to fair plain mask scaling while improving clean decode (`0.9688` vs `0.9062`), JPEG-70 decode (`0.7500` vs `0.6562`), ROI MSE (`0.2255` vs `0.2494`), and background MSE (`0.5163` vs `0.5374`). This revives the method path as a bounded pilot, but it remains smoke-scale evidence and still needs ablations, broader attacks, confidence intervals, and ideally a fixed learned segmenter check before paper drafting.

## T026 Scale-Up Package

### Completed smoke32 package

The first package was generated from the completed proxy-aware `smoke32` run:

- package: `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/`
- source run: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/`
- primary comparison: `lcdp_proxy_drop_0.005` versus `plain_mask_scaling`

Key paired mean deltas from `paired_primary_vs_baseline_cis.csv`:

| Metric | Mean Diff | CI95 Low | CI95 High | Interpretation |
|---|---:|---:|---:|---|
| JPEG-70 decode | +0.093750 | +0.000000 | +0.187500 | favorable but still touches zero |
| Clean decode | +0.062500 | +0.000000 | +0.156250 | favorable but still touches zero |
| ROI MSE | -0.023851 | -0.076789 | +0.038776 | favorable mean, not yet decisive |
| BG MSE | -0.021131 | -0.050056 | +0.009142 | favorable mean, not yet decisive |
| Delta GT Jaccard | +0.000138 | -0.000680 | +0.001050 | comparable proxy drift |
| Jaccard drop | +0.000001 | -0.000697 | +0.000711 | no meaningful separation |

The package also produced the first paper-style Pareto plot, JPEG robustness curve, ablation heatmap, ROI/proxy boxplots, and residual heatmap grid. The current smoke32 result remains supportive but statistically underpowered, so it should not be treated as paper-scale proof.

### Completed validation100 run

The larger `validation100` proxy-aware scale-up completed on remote host `232` and was synced locally:

- run output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/`
- package: `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/`
- hard gate: JPEG-70
- report-only attacks: JPEG-90/80/60/50, blur, resize, crop, and Gaussian noise

This run populated the runtime/memory telemetry fields added to `scripts/eval_lcdp_search.py`; the detailed validation100 quantitative result is summarized below.

## T030 TrustMark Benchmark Generalization Preparation

This is preparation and code-smoke evidence only; it is not part of the BIBM medical claim.

- evaluator: `scripts/eval_trustmark_benchmark_generalization.py`
- dataset helper: `scripts/prepare_trustmark_benchmark_data.py`
- official staged subset: DIV2K validation HR `N=32`
- manifest: `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/prep_official_div2k/generic_benchmark_manifest.csv`
- local code smoke: `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/code_smoke_trustmark_examples/`
- queued remote output target: `232:/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/div2k_n32/`

The code-smoke ran on one bundled TrustMark example image and produced `summary.json`, `per_variant_metrics.csv`, `candidate_metrics.csv`, audit images, and plots. Because it used example images, not CLIC/DIV2K/MetFace data, it only verifies that the generic importance-map evaluator executes end to end. The DIV2K `N=32` job is queued on `232` behind the active `validation100` scale-up and is recorded in `.aris/remote_gpu_jobs.md`.

## Validation100 Proxy-Aware LCDP Scale-Up

### Gate setup

The current scale-up package completed on remote host `232` and was synced locally:

- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/validation100.txt`
- run output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/`
- package: `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/`
- boundary analysis: `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_validation100/`
- hard gate: JPEG-70 decode
- report attacks: JPEG-90/80/60/50, blur1, resize75, crop95, noise4

### Selected variant summary

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | PSNR | Jaccard Drop |
|---|---:|---:|---:|---:|---:|---:|
| Vanilla `TrustMark` | 0.9900 | 0.8400 | 0.8916 | 0.6286 | 49.6293 | 0.0009 |
| Plain mask scaling | 0.9300 | 0.5700 | 0.4244 | 0.5817 | 50.7964 | 0.0011 |
| `lcdp_proxy_drop_0.005` | 0.9300 | 0.7700 | 0.3793 | 0.8188 | 50.0935 | 0.0017 |
| `lcdp_proxy_drop_0.01` | 0.9300 | 0.8000 | 0.3809 | 0.8487 | 49.9526 | 0.0019 |

Paired bootstrap result for `lcdp_proxy_drop_0.005` minus plain mask scaling:

| Metric | Mean Diff | 95% CI |
|---|---:|---:|
| JPEG70 decode | +0.2000 | [+0.1300, +0.2900] |
| Clean decode | +0.0000 | [-0.0400, +0.0400] |
| ROI MSE | -0.0452 | [-0.0750, -0.0143] |
| BG MSE | +0.2370 | [+0.1513, +0.3269] |
| PSNR | -0.7029 | [-1.0575, -0.3356] |
| Clean-proxy Jaccard | -0.0034 | [-0.0081, -0.0002] |
| Jaccard drop | +0.0006 | [+0.0000, +0.0014] |

Interpretation:

- validation100 supports a bounded legacy/P-protocol method signal that proxy-aware LCDP can improve JPEG70 decode and reduce lesion ROI MSE over plain mask scaling at the same clean decode rate
- this cannot be the final fair main claim until the same comparison is regenerated or retuned under explicit TrustMark `Q+BCH_5`
- it does not support a clinical-safety claim because background distortion rises and deterministic proxy stability is slightly worse than plain scaling
- the post-hoc clean+JPEG70 boundary result (`lcdp_clean_jpeg70_balanced`: clean/JPEG70 `0.97/0.80`, ROI MSE `0.2234`) is useful for parameter-boundary discussion but needs proxy audit before becoming medical-proxy evidence

## Learned Segmenter Proxy Check On Validation100

`T037` added a bounded learned proxy check under:

- output: `/data/wyt/datasets/medtrace-aris/eval/learned_segmenter_proxy_validation100/`
- script: `scripts/eval_learned_segmenter_proxy.py`
- segmenter: small frozen `TinyUNet`, trained from ISIC2018 Task 1 training masks (`326` train images, `58` internal holdout images)
- internal holdout Dice/IoU at selected threshold: `0.6043 / 0.4778`
- evaluated selected variants: clean, vanilla, plain mask scaling, `lcdp_proxy_drop_0.005`

| Variant | Learned GT IoU | Learned GT Dice | Delta GT IoU | IoU vs Clean Pred | IoU Drop | Abs Area Delta |
|---|---:|---:|---:|---:|---:|---:|
| Clean | 0.5037 | 0.6392 | +0.0000 | 1.0000 | 0.0000 | 0.0000 |
| Vanilla | 0.5032 | 0.6388 | -0.0005 | 0.9888 | 0.0013 | 0.0015 |
| Plain mask scaling | 0.5033 | 0.6389 | -0.0004 | 0.9883 | 0.0013 | 0.0016 |
| `lcdp_proxy_drop_0.005` | 0.5030 | 0.6386 | -0.0007 | 0.9842 | 0.0018 | 0.0021 |

Paired learned-proxy result for `lcdp_proxy_drop_0.005` minus plain mask scaling:

| Metric | Mean Diff | 95% CI |
|---|---:|---:|
| GT IoU | -0.0003 | [-0.0007, +0.0002] |
| IoU vs clean prediction | -0.0041 | [-0.0056, -0.0028] |
| Delta GT IoU | -0.0003 | [-0.0007, +0.0002] |
| IoU drop | +0.0005 | [+0.0003, +0.0007] |
| Abs area delta vs clean | +0.0006 | [+0.0004, +0.0008] |

Interpretation:

- the learned segmenter check does not rescue a diagnostic-preservation claim; it is mildly negative versus plain mask scaling on prediction stability
- the GT-IoU difference is very small and crosses zero, so the learned-proxy result is best reported as a limitation/audit rather than a method win
- the paper can still use the main validation100 claim if it stays as decode/ROI trade-off evidence with explicit background and proxy costs

## Bounded T021 Ablation Package

`T021` now has a bounded validation100 ablation package under:

- hard-binary output: `/data/wyt/datasets/medtrace-aris/eval/hard_binary_ablation_validation100/`
- combined summary: `/data/wyt/datasets/medtrace-aris/eval/t021_bounded_ablation_summary/`
- scripts: `scripts/eval_hard_binary_ablation.py`, `scripts/summarize_t021_ablation.py`

Primary selected operating points remain:

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | Jaccard Drop |
|---|---:|---:|---:|---:|---:|
| Plain mask scaling | 0.9300 | 0.5700 | 0.4244 | 0.5817 | 0.0011 |
| `lcdp_proxy_drop_0.005` | 0.9300 | 0.7700 | 0.3793 | 0.8188 | 0.0017 |

Proxy-threshold axis:

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | Jaccard Drop |
|---|---:|---:|---:|---:|---:|
| `lcdp_proxy_drop_0.001` | 0.9300 | 0.5800 | 0.3785 | 0.7442 | 0.0014 |
| `lcdp_proxy_drop_0.002` | 0.9300 | 0.6800 | 0.3885 | 0.7656 | 0.0014 |
| `lcdp_proxy_drop_0.005` | 0.9300 | 0.7700 | 0.3793 | 0.8188 | 0.0017 |
| `lcdp_proxy_drop_0.01` | 0.9300 | 0.8000 | 0.3809 | 0.8487 | 0.0019 |

Hard-binary selected-parameter ablation:

| Variant | Hard - Soft JPEG70 Decode | Hard - Soft ROI MSE | Hard - Soft BG MSE | Hard - Soft PSNR |
|---|---:|---:|---:|---:|
| Plain mask scaling | -0.0400 | -0.0087 | +0.0090 | -0.0606 |
| `lcdp_proxy_drop_0.005` | -0.0600 | -0.0083 | +0.0087 | -0.0645 |

Interpretation:

- stricter proxy thresholds reduce background distortion/proxy drift but give weaker JPEG70 robustness
- looser proxy thresholds recover JPEG70 decode but increase background/proxy cost
- hard binary masks slightly reduce ROI MSE at the saved operating points, but they reduce JPEG70 decode and worsen background/global quality; the soft boundary map is therefore justified as a robustness-preserving mask-shape choice
- this is a bounded ablation, not a full retuned hard-binary search

## DIV2K32 TrustMark Generalization Sanity Check

The T030 generic benchmark check completed on `232` and was synced locally:

- output: `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/`
- dataset: DIV2K validation HR `N=32`
- importance maps: deterministic no-training generic maps, not clinical proxies

Key result:

- vanilla TrustMark clean/JPEG70 decode: `1.0000 / 0.9062`
- plain importance scaling: important-region MSE `0.4237`, JPEG70 decode `0.7500`
- `lcdp_search`: important-region MSE `0.2782`, JPEG70 decode `0.4375`

Interpretation: this is negative for a broad CVPR/ICCV-style generalization claim. It should remain appendix/future-work evidence unless later CLIC/MetFace runs overturn the decode-collapse pattern.

## What This Does Not Yet Support

This result does **not** yet support:

- clinical-proxy preservation claims for the current redistribution variant
- clinical-proxy preservation claims for decode-only `LCDP-search` versus plain mask scaling
- dataset-level significance claims
- robustness claims beyond the local smoke run
- broad claims about AI-generated medical images
- superiority of `ours` over plain mask scaling on real lesion masks
- method-paper claims for `LCDP-search` that imply clinical safety rather than an image-space decode/ROI trade-off

## Second Post-Hoc Backbone Sanity Baseline

### Gate setup

`T025` added a low-cost `invisible-watermark` / DWT-DCT-SVD sanity evaluator:

- script: `scripts/eval_second_backbone.py`
- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt`
- output: `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/`
- evaluation resolution: resized so the longer side is at most `1024` pixels
- payload: 8 bytes, fixed seed `1234`
- hard attack reported: JPEG-70
- selected variants: vanilla DWT-DCT-SVD, plain mask scaling, proxy-aware mask scaling

### Quantitative smoke8 result

| Variant | Clean Exact | Clean Bit Acc | JPEG70 Exact | JPEG70 Bit Acc | ROI MSE | BG MSE | Delta GT Jaccard | Jaccard Drop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Vanilla DWT-DCT-SVD | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 6.1391 | 6.7894 | +0.0235 | 0.0020 |
| Plain mask scaling | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0834 | 6.6932 | +0.0269 | 0.0020 |
| Proxy-aware mask scaling | 1.0000 | 1.0000 | 0.8750 | 0.9961 | 0.0764 | 4.9167 | -0.0007 | 0.0020 |

### Sanity interpretation

This suggests the proxy-aware residual-control pattern is not obviously specific to `TrustMark`: on a classical DWT-DCT-SVD backbone, proxy-aware scaling preserved exact clean decode, kept deterministic proxy drift near zero, and reduced lesion ROI distortion relative to both vanilla and plain mask scaling. However, exact JPEG-70 decode dropped to `0.8750`, so this remains secondary evidence only. The main paper should keep `TrustMark` as the strong primary backbone and use DWT-DCT-SVD as a bounded sanity baseline.

## Current Blocking Issue For The Next Real-Data Gate

The blocker has shifted from redistribution novelty to proxy-aware biomedical validation.

The ISIC validation subset under `/data/wyt/datasets/medtrace-aris/isic2018` is now usable, and the first bounded real-mask gate has run successfully.

The completed crossover gate shows that:

1. `ours` did not separate from plain mask scaling on real lesion masks
2. the stronger redistribution-novelty claim should not be scaled unchanged
3. decode-only `LCDP-search` separates from fair plain mask scaling on decode/ROI metrics but not on the deterministic lesion proxy
4. proxy-aware `LCDP-search` survives the `smoke32` threshold sweep and should now be tested with ablations, broader attacks, and uncertainty estimates

## Artifact Paths

- smoke report: `prototype/smoke/report.json`
- first real-mask gate:
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke1_fastgate/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke1_fastgate/per_variant_metrics.csv`
- completed `smoke32` crossover gate:
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/candidate_crossover.json`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_full/frontier_summary_jpeg70.md`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_full/frontier_summary_jpeg70.png`
- completed lesion-proxy gate:
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32_max1024/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32_max1024/per_variant_proxy_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32_max1024/LESION_ANALYSIS_PROXY.md`
- first LCDP-search smoke gate:
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/candidate_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/LCDP_SEARCH_SMOKE.md`
- fair LCDP-search smoke8 gate:
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/candidate_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/LCDP_SEARCH_SMOKE.md`
- fair LCDP-search smoke32 gate:
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/candidate_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/LCDP_SEARCH_SMOKE.md`
- LCDP-selected lesion-proxy join:
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/per_variant_proxy_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/LESION_ANALYSIS_PROXY.md`
- proxy-aware LCDP smoke32 threshold sweep:
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/candidate_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/LCDP_SEARCH_SMOKE.md`
- T026 scale-up package:
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/PROXY_AWARE_SCALEUP_PACKAGE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/bootstrap_variant_cis.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/paired_primary_vs_baseline_cis.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/candidate_ablation_summary.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/plots/`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/PROXY_AWARE_SCALEUP_PACKAGE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_validation100/LCDP_VALIDATION100_DECODE_BOUNDARY.md`
- T030 DIV2K32 generalization sanity:
  - `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/TRUSTMARK_BENCHMARK_GENERALIZATION_RESULTS.md`
  - `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/summary.json`
- T016 synthetic generated-image scope:
  - `/data/wyt/datasets/medtrace-aris/cancernet_sca_synth/splits/synth25.txt`
  - `/data/wyt/datasets/medtrace-aris/cancernet_sca_synth/metadata/synth25_manifest.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/synthetic_scope_cancernet_synth25/SYNTHETIC_SCOPE_RESULT.md`
  - `/data/wyt/datasets/medtrace-aris/eval/synthetic_scope_cancernet_synth25/summary.json`
- second post-hoc backbone sanity baseline:
  - `SECOND_BACKBONE_BASELINE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/SECOND_BACKBONE_BASELINE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/candidate_metrics.csv`
- output images:
  - `prototype/smoke/clean.png`
  - `prototype/smoke/baseline.png`
  - `prototype/smoke/ours.png`
  - `prototype/smoke/removed.png`
  - `prototype/smoke/mask.png`
