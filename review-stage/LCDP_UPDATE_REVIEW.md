# LCDP Update Claude Review

**Date**: 2026-05-09  
**Reviewer**: Claude CLI via `claude-review`  
**Job**: `c3d5a92a5cca4f7c8f0f76a6642c4069`  
**Thread**: `eb75a78b-05bc-4a70-9cb4-a570a88b1ac2`  
**Verdict**: `pass-with-fixes`

## Context Sent To Reviewer

The current redistribution-only method failed the completed `smoke32` crossover gate against plain mask scaling. `T015` then completed a deterministic resized lesion-proxy sanity check on `smoke32`, where current redistribution drifted more than vanilla and plain mask scaling. A new `LCDP-search` prototype ran on resized `smoke2`, using clean and JPEG-70 decode as hard gates before selecting the lowest-ROI-MSE candidate.

## Reviewer Assessment

Claude judged the new direction viable only conditionally:

- `LCDP-search` is promising enough to continue.
- Current evidence is not sufficient for a method-paper claim.
- The main novelty risk is that the method can look like grid search with a medical mask.
- The strongest framing is constrained post-hoc adaptation and feasibility-boundary characterization, not a new watermark encoder or an optimal projection method.

## Four Required Axes

### Novelty

Novelty is marginal-to-acceptable only if the decode-gated lesion/JND search shows value beyond a fair simpler search baseline. The reviewer explicitly warned that this is close to parameter tuning unless the search-space structure and rejection rate are reported.

### BIBM Fit

BIBM fit is good if the work stays clinically grounded. The post-hoc, no-retraining, lesion-preserving setting is useful, but the deterministic proxy must be framed as a surrogate rather than a clinical segmenter.

### Experimental Sufficiency

Current evidence is insufficient:

- `N=2` only proves the smoke path runs.
- A fair decode-gated baseline is required.
- More attacks are needed beyond JPEG-70.
- ROI perceptual metrics and proxy validation are still weak.

### Difference From MIAD-MARK / MedSign

The strongest distinction remains deployment setting:

- MIAD-MARK / MedSign require trained or generator-coupled medical watermarking pipelines.
- This project wraps a frozen general-purpose post-hoc watermarker and adapts each image at inference time.
- This should be framed as complementary practicality, not superiority in their native setting.

## Must-Fix Items

1. Add a fair baseline: plain mask scaling must also be selected under the same clean/JPEG decode gate as `LCDP-search`.
2. Scale the fair gate to at least `smoke32` before writing any method-paper claim.
3. Add at least JPEG-50 and Gaussian noise after the first fair `smoke8`/`smoke32` gate.
4. Add ROI SSIM or LPIPS if practical.
5. Validate or replace the deterministic proxy if using clinical-proxy claims.
6. Report search cost and candidate acceptance rates.
7. Drop redistribution from the method body; keep it only as a negative ablation.

## Executor Response

The evaluator was patched after the review so `plain_mask_scaling`, `ours`, and `LCDP-search` are all selected under the same hard decode gate. The fair rerun on resized `smoke2` produced:

| Variant | Clean Decode | JPEG-70 Decode | ROI MSE | BG MSE | ROI Energy Fraction |
|---|---:|---:|---:|---:|---:|
| `vanilla` | 1.0000 | 1.0000 | 0.7400 | 0.4956 | 0.0517 |
| `plain_mask_scaling` | 1.0000 | 1.0000 | 0.0826 | 0.4943 | 0.0175 |
| `ours` | 1.0000 | 1.0000 | 0.0827 | 0.5030 | 0.0170 |
| `lcdp_search` | 1.0000 | 1.0000 | 0.0644 | 0.4458 | 0.0162 |

Artifact:

- `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/`

## Current Framing Decision

The paper remains a **conditional method paper** only if the fair `LCDP-search` gate continues to separate from fair plain mask scaling on `smoke8`/`smoke32` and does not worsen lesion-proxy drift. Otherwise, pivot to an analysis/benchmark paper on the robustness-fidelity limits of post-hoc watermarkers under medical ROI constraints.
