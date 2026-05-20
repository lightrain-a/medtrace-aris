# Final Stage Report

**Date**: 2026-05-09  
**Mission**: lesion-preserving invisible watermarking and traceability for AI-generated medical images  
**Current stage**: prototype runnable, full `smoke32` crossover frontier interpreted, lesion-proxy gate completed, fair LCDP `smoke32` gate and proxy join completed

## What Exists Now

The mission has produced substantive content for:

- `RELATED_WORK_SUMMARY.md`
- `PROBLEM_DEFINITION.md`
- `METHOD_DESIGN.md`
- `EXPERIMENT_PLAN.md`
- `ROBUSTNESS_EXPERIMENT_DESIGN.md`
- `PAPER_PLAN.md`
- runnable prototype code and smoke-test outputs
- `INITIAL_RESULTS_TABLE.md`
- `review-stage/INITIAL_GATE_REVIEW.md`

Concrete runnable assets:

- environment bootstrap: `scripts/bootstrap_env.sh`
- smoke test: `scripts/smoke_trustmark.py`
- implemented prototype package: `src/lesionshield_trace/`
- smoke outputs: `prototype/smoke/`

## Current Best Evidence

The first successful local smoke test shows:

- frozen `TrustMark` runs successfully in the isolated environment
- lesion-aware post-hoc residual redistribution preserves exact payload recovery on the tested case
- ROI energy fraction and ROI MSE can be reduced substantially relative to vanilla `TrustMark`

Most concrete smoke evidence from `prototype/smoke/report.json`:

- vanilla decode match: `true`
- lesion-aware decode match: `true`
- ROI MSE: `0.81034 -> 0.44416`
- ROI energy fraction: `0.22481 -> 0.04923`

This is enough to justify continuing with the selected method direction.

The first bounded real-mask ISIC gate adds a more important update:

- decode preservation survives on a real lesion mask
- lesion ROI distortion drops sharply relative to vanilla `TrustMark`
- but `ours` is effectively tied with `plain mask scaling` on the first measured ISIC lesion image

That means the feasibility story improved, while the novelty story became riskier.

The completed `smoke32` crossover gate locks that diagnosis:

- selected-point summaries on `32 / 32` images show the same JPEG-70 decode rate for `plain mask scaling` and `ours` (`0.1875` each)
- `ours` has slightly higher ROI MSE than plain mask scaling at the selected point (`0.153020` vs `0.150482`)
- `ours` has lower ROI energy fraction (`0.166426` vs `0.207749`) but higher background MSE (`0.623323` vs `0.481065`)
- the full same-point candidate surface shows only tiny JPEG-70 differences of `-1/32`, `0/32`, or `+1/32`
- the direct frontier analysis reports no clear Pareto dominance for redistribution

So the evidence supports the **lesion-aware post-hoc control** story, while the **redistribution novelty** story is demoted to secondary/conditional analysis.

The lesion-analysis proxy gate adds a stricter biomedical warning. On resized `smoke32` with a deterministic CIELAB/HSV lesion proxy:

- vanilla `TrustMark` caused almost no mean GT-Jaccard drift (`-0.0002`)
- plain mask scaling also caused little drift (`-0.0009`)
- current redistribution caused larger drift (`-0.0120`) and a higher drop-failure rate (`0.1250`)

So the current redistribution variant should not be described as preserving lesion-analysis behavior.

The first fair `LCDP-search` smoke gate provides the next possible method path. On resized `smoke2`, the evaluator was patched so plain mask scaling, redistribution, and `LCDP-search` are all selected under the same clean/JPEG-70 decode gate. Under that fair gate, decode-gated lesion/JND candidate selection found candidates with:

- clean decode `1.0000`
- JPEG-70 decode `1.0000`
- ROI MSE `0.0644`

Fair decode-gated plain mask scaling also kept clean/JPEG-70 decode at `1.0000 / 1.0000`, but with higher ROI MSE (`0.0826`). The follow-up fair resized `smoke8` gate remained directionally positive: `LCDP-search` and fair plain scaling both reached clean/JPEG-70 decode `0.875 / 0.875`, while ROI MSE was `0.1442` for LCDP versus `0.1672` for plain scaling.

The fair resized `smoke32` LCDP gate is now complete:

- output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/`
- `LCDP-search`: clean/JPEG-70 decode `0.9688 / 0.7812`, ROI MSE `0.2237`, BG MSE `0.5272`
- fair plain mask scaling: clean/JPEG-70 decode `0.9062 / 0.6562`, ROI MSE `0.2494`, BG MSE `0.5374`
- LCDP accepted `538 / 2304` hard-decode candidate rows

This is positive evidence for a decode/ROI robustness-fidelity operating point.

The LCDP-selected deterministic proxy join is also complete:

- output: `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/`
- fair plain mask scaling delta GT Jaccard: `-0.0007`
- redistribution delta GT Jaccard: `-0.0118`
- `LCDP-search` delta GT Jaccard: `-0.0106`

This is negative evidence for a clinical-proxy preservation claim. Current LCDP selection improves decode/ROI metrics, but it does not preserve the deterministic lesion proxy as well as plain mask scaling.

The proxy-aware LCDP gate is now also complete:

- output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/`
- at max Jaccard drop `0.005`: clean/JPEG-70 decode `0.9688 / 0.7500`, ROI MSE `0.2255`, BG MSE `0.5163`
- fair plain mask scaling: clean/JPEG-70 decode `0.9062 / 0.6562`, ROI MSE `0.2494`, BG MSE `0.5374`
- proxy-aware LCDP delta GT Jaccard `-0.0006`, comparable to fair plain scaling `-0.0007`
- accepted candidates at max drop `0.005`: `470 / 2304` (`0.2040`)

This means the method did not collapse under the reviewer-required joint decode/proxy gate. It remains a bounded pilot result, not a paper-scale claim.

The second-backbone sanity baseline is now complete:

- script: `scripts/eval_second_backbone.py`
- summary: `SECOND_BACKBONE_BASELINE.md`
- output: `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/`
- backbone: `invisible-watermark` DWT-DCT-SVD
- result on resized `smoke8`: proxy-aware mask scaling kept clean exact decode `1.0000`, JPEG-70 exact decode `0.8750` with bit accuracy `0.9961`, ROI MSE `0.0764`, BG MSE `4.9167`, and delta GT Jaccard `-0.0007`
- interpretation: the controller behavior is not obviously `TrustMark`-specific, but this is only a sanity baseline and `TrustMark` remains the primary backbone

## Current Blocker

The main blocker is no longer raw data access for the first pilot. A usable ISIC validation subset now exists under `/data/wyt/datasets/medtrace-aris/isic2018`, and the first real-mask gate has already run.

The claim boundary has now been resolved for the old method:

- primary claim: frozen post-hoc watermarking can be made more lesion-aware through ROI residual control
- supporting claim: lesion-aware controls reduce lesion distortion relative to vanilla `TrustMark`
- demoted claim: texture-guided redistribution is an explored variant, not a proven frontier improvement over plain mask scaling

The active method question is now narrower:

- can proxy-aware decode-gated lesion/JND candidate selection keep the `smoke32` decode/ROI/proxy gain under scale-up, broader attacks, ablations, and stronger proxy checks?

There is also a practical runtime issue:

- the full control-complete evaluator is slower than expected because repeated `TrustMark` decodes dominate runtime, especially on full-resolution 6k-pixel ISIC validation images
- the evaluator has therefore been patched to support trimmed gate settings and per-image partial checkpointing
- a new analysis script now converts partial/full candidate-surface logs into explicit Pareto/frontier artifacts:
  - `scripts/analyze_crossover_gate.py`
- `scripts/eval_lesion_proxy.py` and `scripts/eval_lcdp_search.py` now support `--max-side` for explicitly labeled resized CPU-safe gates

The remaining blocker is no longer implementing proxy-aware selection; it is scaling and stress-testing the positive proxy-aware pilot before claiming clinical preservation.

## Reviewer Status

Claude review status is now:

- initial package gate: `pass-with-fixes`
- first real-mask gate: `blocked`
- partial `smoke32` follow-up gate: `blocked`
- LCDP/proxy update review: `pass-with-fixes`, job `c3d5a92a5cca4f7c8f0f76a6642c4069`, thread `eb75a78b-05bc-4a70-9cb4-a570a88b1ac2`

Key follow-up reviewer conclusion:

- the candidate surface currently supports a simpler lesion-aware control paper more strongly than a redistribution-novelty paper
- redistribution remains viable only as a possible **feasible-envelope expansion** claim
- if the full `smoke32` frontier keeps overlapping, the main paper contribution should pivot accordingly

Executor action after the completed gate:

- the full frontier remained overlapping
- the paper framing has been pivoted accordingly
- no third reviewer cycle was invoked because the uncertainty is no longer material: the hard gate directly answers the redistribution question and the prior reviewer already prescribed this pivot condition

## What Remains To Reach The Full Deliverable Set

1. scale proxy-aware LCDP beyond resized `smoke32` with confidence intervals
2. run the 2025-literature-driven ablation grid separating binary mask, soft mask, texture/JND, decode gate, proxy gate, background compensation, and residual cap
3. generate the first broader robustness table under the locked lesion-aware-control claim
4. add the synthetic-scope transfer check if the generated-image framing remains in the title
5. convert the result package into a fuller evidence-backed narrative/paper handoff

## Recommended Immediate Next Action

Keep monitoring the active `232` `validation100` scale-up and package it when complete. T030 generic TrustMark benchmark preparation now exists with a DIV2K validation `N=32` subset staged locally and on `232`; launch that queued job only after the active `232` validation run is complete or the user explicitly changes priority. Keep synthetic scope behind the proxy-aware scale-up gate. Treat the DWT-DCT-SVD result as a completed sanity baseline, not a reason to replace the primary TrustMark track.
