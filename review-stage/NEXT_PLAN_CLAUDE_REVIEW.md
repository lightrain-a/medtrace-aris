# Next Plan Claude Review

Date: `2026-05-10T03:05:00+08:00`

## Context Sent To Claude

The review focused on the next BIBM execution and paper plan after the completed `validation100` scale-up.

Key evidence:

- `lcdp_proxy_drop_0.005` vs `plain_mask_scaling`, paired `N=100`.
- JPEG70 decode: `+0.200`, CI95 `[+0.130, +0.290]`.
- Clean decode: `+0.000`, CI95 `[-0.040, +0.040]`.
- ROI MSE: `-0.04517`, CI95 `[-0.07498, -0.01427]`.
- BG MSE: `+0.23705`, CI95 `[+0.15132, +0.32690]`.
- PSNR: `-0.70289`, CI95 `[-1.05752, -0.33563]`.
- Jaccard drop: `+0.000597`, CI95 `[+0.000035, +0.001355]`.
- Multi-attack validation100 data exists for `jpeg90`, `jpeg80`, `jpeg70`, `jpeg60`, `jpeg50`, `blur1`, `resize75`, `crop95`, and `noise4`.

## Review 1 Verdict

Claude verdict: `PASS-WITH-FIXES`.

Main points:

- The core operating-point claim is supported: JPEG70 decode and ROI MSE improve over plain mask scaling with paired CIs excluding zero.
- The paper must not imply that the method beats vanilla TrustMark; vanilla remains stronger on decode but has much higher ROI distortion.
- Multi-attack robustness is required before writing. This requirement is already satisfied by the validation100 package, though attack-specific CIs may still be useful.
- The main figure should use an operating-point Pareto/bubble plot, but exact numbers must also be in a table.
- Candidate-surface bubble plots are useful for appendix/ablation, not as the only main result.

Recommended wording:

> A post-hoc lesion/proxy-aware decode-gated controller improves the robustness-vs-lesion-distortion operating point relative to naive mask scaling.

Avoid:

- `preserves diagnostic quality`
- `clinically safe`
- `outperforms TrustMark`
- `Pareto-dominant`
- `optimal projection`
- `negligible overhead`

## Review 2 Verdict

Claude verdict: `Conditional GO` for BIBM.

More conservative critique:

- Novelty is narrow but defensible for BIBM as a post-hoc, generator-agnostic medical-domain adapter around a frozen robust watermarker.
- The strongest risk is that proxy Jaccard metrics are slightly worse than plain scaling, even if the magnitude is small.
- BG MSE and PSNR worsen versus plain scaling, so the method must be presented as an ROI-prioritized tradeoff, not a free improvement.
- T030 DIV2K32 is negative for a broad TrustMark-benchmark / CVPR-style claim; keep it as appendix or future work.
- The phrase `AI-generated medical images` requires either a bounded synthetic-scope check or a careful explanation that real ISIC is a post-hoc proxy stage.

Minimum fixes before submission:

- Add or plan a learned frozen lesion segmenter check if feasible.
- Acknowledge the proxy Jaccard direction honestly.
- Frame background distortion as an explicit ROI/RONI medical-image tradeoff.
- Complete a synthetic-scope check or soften the title/claim.

## Execution Implications

Proceed with a focused BIBM paper path, but do not draft as a clinical-safety paper yet.

Next ARIS priorities:

1. Lock validation100 claim/evidence text and figures.
2. Add learned frozen segmenter proxy check if a low-cost ISIC segmenter is available.
3. Add synthetic generated-image scope check or revise title away from direct generated-image validation.
4. Generate the main figure set: selected Pareto/bubble, robustness curve, ROI/proxy distribution, residual/lesion-boundary zoom, runtime table.
5. Keep DIV2K32 generalization as negative appendix/future work.

