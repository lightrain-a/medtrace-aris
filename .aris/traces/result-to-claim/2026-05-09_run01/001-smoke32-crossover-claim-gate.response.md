# Result-To-Claim Verdict: Smoke32 Crossover

- claim_supported: no
- confidence: high
- integrity_status: unavailable

## What Results Support

The completed `smoke32` gate supports a narrower lesion-aware post-hoc residual control claim. Relative to vanilla `TrustMark`, both plain mask scaling and the current redistribution variant sharply reduce lesion ROI MSE while retaining some clean/JPEG-70 decode utility.

Final selected-point summary on `N=32`:

- plain mask scaling: clean decode `0.90625`, JPEG-70 decode `0.1875`, ROI MSE `0.150482`, BG MSE `0.481065`, ROI energy fraction `0.207749`
- ours: clean decode `0.875`, JPEG-70 decode `0.1875`, ROI MSE `0.153020`, BG MSE `0.623323`, ROI energy fraction `0.166426`

## What Results Do Not Support

The results do not support the stronger redistribution claim. The full frontier artifact reports no clear Pareto dominance on the shared frontier. Same-point JPEG-70 differences across the candidate surface are only `-1/32`, `0/32`, or `+1/32`, and the selected operating point ties plain mask scaling on JPEG-70 decode while having slightly higher ROI MSE.

## Missing Evidence

The paper still lacks BIBM-facing clinical-proxy evidence and synthetic generated-image scope evidence. ROI MSE alone is not enough to support diagnosis-preservation or generated-medical-image scope.

## Suggested Claim Revision

Primary claim should be revised to lesion-aware post-hoc residual control on a frozen watermarking backbone. Texture-guided redistribution should be demoted to a secondary/conditional analysis result and should not be described as Pareto-dominant or frontier-improving for the current implementation.

## Next Experiments Needed

Proceed to the cheap bounded lesion-analysis proxy (`T015`) on the existing ISIC validation subset before any further heavy watermark sweeps. Keep synthetic scope check (`T016`) queued after that if the generated-image framing remains in the title.

## Routing Action

Mark crossover tasks `T017C`, `T017E`, and `T017F` done. Move `T015` to doing.
