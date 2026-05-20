# LCDP Smoke32 Claude Review

**Date**: 2026-05-09  
**Reviewer**: Claude CLI via `claude-review`  
**Job**: `677eeb75ba10417793e7152d08d05971`  
**Thread**: `8c1cd334-9c75-457d-ae44-aa680c090fc4`  
**Verdict**: `blocked`

## Context Sent To Reviewer

The fair resized `smoke32` LCDP gate improved image-space robustness/fidelity against fair plain mask scaling:

| Variant | Clean Decode | JPEG-70 Decode | ROI MSE | BG MSE |
|---|---:|---:|---:|---:|
| Fair plain mask scaling | 0.9062 | 0.6562 | 0.2494 | 0.5374 |
| `LCDP-search` | 0.9688 | 0.7812 | 0.2237 | 0.5272 |

However, the deterministic proxy join was negative:

| Variant | Delta GT Jaccard | Failure Drop >0.01 |
|---|---:|---:|
| Vanilla | -0.0002 | 0.0000 |
| Fair plain mask scaling | -0.0007 | 0.0312 |
| `LCDP-search` | -0.0106 | 0.0625 |
| Redistribution | -0.0118 | 0.0938 |

## Reviewer Verdict

Claude blocked the current method claim. The key issue is not that LCDP failed to improve decode/ROI metrics; it did. The blocker is that the selected LCDP outputs worsen deterministic lesion-proxy drift by roughly an order of magnitude relative to fair plain mask scaling.

## Four Required Axes

### Novelty

Novelty remains weak-to-marginal because the current LCDP controller is still a bounded grid search with a decode feasibility filter around a frozen encoder. The reviewer warned that the "JND" framing is not defensible unless the implemented selection criterion actually includes a JND/proxy/perceptual term.

### BIBM Fit

BIBM fit is negative for the current claim because a lesion-preserving paper cannot use a method whose proxy drift is much worse than the fair lesion-mask baseline. The reviewer accepted the post-hoc medical watermarking problem as relevant, but not the current preservation claim.

### Experimental Sufficiency

The reviewer judged the evidence insufficient: `smoke32` is a development gate, only JPEG-70 is tested, no confidence intervals are reported, and the deterministic proxy is not clinically validated.

### Difference From MIAD-MARK / MedSign

The deployment distinction remains useful: this project is post-hoc and generator-agnostic, while nearby medical watermarking methods are more generator-coupled or trained. The reviewer asked for an explicit comparison table or shared-metric evaluation before paper drafting.

## Must-Fix Items

1. Do not proceed to synthetic generated-image scope check yet.
2. Implement proxy-aware LCDP selection: add deterministic proxy drift as a hard gate alongside clean/JPEG decode.
3. Sweep proxy thresholds such as max Jaccard drop `{0.001, 0.002, 0.005, 0.01}` on `smoke32`.
4. If acceptance is above about 5% at max drop `0.005` while decode remains above fair plain scaling, scale up.
5. If acceptance collapses below about 2%, pivot to a robustness-fidelity benchmark / failure-analysis paper.
6. Keep the method strictly post-hoc/search-based for now; do not add a learned selector unless the project scope changes.

## Safe Current Claim

The reviewer considered the following wording safe:

> On a 32-image ISIC2018 pilot, decode-gated parameter selection from a frozen TrustMark encoder achieved higher JPEG-70 decode and lower ROI MSE than fair binary mask scaling, but this came with increased deterministic lesion-proxy drift. This suggests a robustness-preservation trade-off that requires proxy-aware selection before clinical-preservation claims.

## Executor Response

The queue now routes through `T024`: proxy-aware LCDP candidate selection or explicit analysis pivot. `T016` synthetic scope remains queued behind that decision.
