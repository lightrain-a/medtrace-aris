# LCDP Claude Review

**Date**: 2026-05-09  
**Reviewer**: Claude CLI via `claude-review`  
**Thread**: `f9baa0f0-f49a-46e3-91f0-74d2a3d4662f`  
**Verdict**: `pass-with-fixes`

## Context Sent To Reviewer

The current redistribution-only method failed to show Pareto dominance over `plain_mask_scaling` on the completed `smoke32` crossover gate. The proposed pivot was `Lesion-Constrained Decode-Preserving Projection` (`LCDP`): a post-hoc TrustMark residual controller that accepts only candidates passing clean/JPEG decode gates, then chooses the candidate with lower lesion ROI distortion and lesion-proxy drift.

## Reviewer Verdict

Claude judged the direction viable for BIBM, but only with tighter framing and one clear empirical win. The key warning is that LCDP can easily look like **rebranded parameter search** unless the project demonstrates structured feasible-set search or faster/better convergence than random/grid scalar mask scaling.

## Main Critiques

- Calling the method a **projection** is risky unless there is a real projection operator, differentiable formulation, or convergence/optimality argument.
- The safer framing is **domain-constrained post-hoc watermark adaptation** or **decode-gated candidate selection with medical budget maps**.
- LCDP belongs primarily to:
  - ROI/RONI medical watermarking,
  - JND/perceptual masking watermarking,
  - post-hoc watermark strength/adaptation search.
- It should not be positioned as a formal constrained-optimization framework unless the implementation supports that claim.

## Defensible BIBM Novelty Angles

1. **Generator-agnostic + lesion-preserving** watermark adaptation.
2. **Decode-gate-constrained adaptation**: explicitly preserve robustness while minimizing lesion distortion.
3. **Diagnostic-proxy drift** as a clinically grounded metric beyond pixel distortion.
4. **Medical ROI robustness-fidelity Pareto characterization** for post-hoc watermarkers.

## Claims To Avoid

- Do not claim optimality.
- Do not call it a new constrained optimization framework without proof.
- Do not claim superiority over end-to-end trained watermarking methods on their native benchmarks.
- Do not claim first medical watermarking.
- Do not claim universal invisibility or clinical safety without task evidence.

## Minimum Low-Cost Experiment Package

| Experiment | Purpose | Cost |
|---|---|---|
| Pareto sweep over 5-10 attenuation/JND strategies on `smoke32` | Test whether LCDP finds points plain scaling cannot reach | CPU-first, hours |
| Diagnostic proxy using a frozen lesion classifier/segmenter | Test clinical relevance beyond MSE | about 1 GPU-hour if using a learned proxy |
| Ablation of binary mask vs JND map vs texture budget | Justify complexity over plain mask scaling | CPU-first |
| Robustness sweep over JPEG quality, blur, resize | Standard watermark robustness curves | CPU-first |

## Kill Criteria

Kill or demote LCDP if, on 32+ images:

- at matched JPEG70 decode rate >= 0.75, LCDP cannot reduce ROI MSE by at least 20% relative to plain mask scaling;
- or at matched ROI MSE, LCDP cannot improve decode rate by at least one meaningful step, e.g. `0.19 -> 0.35+`;
- or diagnostic-proxy accuracy/drop is statistically indistinguishable from plain scaling.

## Differentiation From MedSign / MIAD-MARK

The strongest distinction is deployment setting:

- MedSign / MIAD-MARK-style methods are white-box or generator/pipeline-coupled.
- This project targets the black-box post-hoc setting where the user cannot modify or retrain the generator.
- The differentiator should be phrased as complementarity, not superiority.

## Immediate Process Decision

Claude explicitly recommended stopping further coding and writing a claim/evidence matrix first. The matrix should decide whether LCDP is worth another implementation pass or whether the project should pivot to an analysis/benchmark paper.

