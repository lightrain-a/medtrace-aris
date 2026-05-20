# LCDP Validation100 Review

**Reviewer**: Claude CLI via `claude-review`  
**Thread**: `53e61082-204d-404f-bab0-4795a4f223c6`  
**Job**: `ed1b2fa2010245a58b631afb506ab518`  
**Completed**: `2026-05-10T03:01:01+08:00`  
**Verdict**: conditional GO for BIBM, with strict claim boundaries.

## Novelty

The contribution is a narrow but legitimate post-hoc residual-control layer on a frozen TrustMark backbone. Its defensible novelty is not binary mask-aware watermarking, which 2025 work already makes too broad, but the domain-constrained decode-gated candidate selection with lesion/proxy accounting.

Do not call the method an optimizer, projection, new watermark architecture, or redistribution mechanism. Claude judged the result sufficient for a BIBM domain-application method paper, not for a top-tier generic watermarking method claim.

## BIBM Fit

The fit is reasonable because lesion-region distortion, post-hoc deployment, and provenance for generated medical imagery are biomedical concerns. The weakness is clinical evidence quality: the current deterministic color-contrast proxy is not a learned clinical segmenter, and there is no downstream classification or segmentation task.

Claude expects BIBM reviewers to ask why a real fixed lesion segmenter was not used.

## Experimental Sufficiency

Validation100 establishes:

- `lcdp_proxy_drop_0.005` improves JPEG70 decode over `plain_mask_scaling` by `+0.20`, CI `[+0.13,+0.29]`.
- ROI MSE improves by `-0.045`, CI `[-0.075,-0.014]`.
- Clean decode is unchanged, CI `[-0.04,+0.04]`.

But it also establishes the main claim risk:

- BG MSE worsens by `+0.237`, CI `[+0.151,+0.327]`.
- PSNR worsens by `-0.703`, CI `[-1.058,-0.336]`.
- clean-proxy Jaccard worsens by `-0.00338`, CI `[-0.00806,-0.00019]`.
- Jaccard-drop worsens by `+0.00060`, CI `[+0.000035,+0.00135]`.

This means the paper must not claim diagnostic preservation. The proxy-aware gate constrained the damage but did not outperform plain scaling on the proxy metric.

## Difference From MIAD-MARK / MedSign

The deployment distinction is real: MedSign and MIAD-MARK are generator-integrated, while this project is post-hoc and backbone-agnostic. The evidence quality is weaker than MedSign because MedSign validates with pathology-classification evidence, while this project currently uses pixel metrics and a heuristic proxy.

## Allowed Wording

> A post-hoc, generator-agnostic decode-gated adaptation layer can reduce lesion-region distortion of a frozen robust watermarker while maintaining matched clean decode and improving JPEG-70 robustness relative to uniform mask scaling, at the cost of increased background distortion.

Use an even more conservative baseline phrase in the paper body when comparing against `plain_mask_scaling`:

> relative to plain lesion-mask scaling, the validation100 package improves JPEG-70 decode and lesion ROI MSE at matched clean decode, but increases background distortion and slightly worsens the deterministic proxy metric.

## Forbidden Wording

- Do not claim diagnostic preservation.
- Do not claim clinical safety.
- Do not claim Pareto dominance.
- Do not claim generic non-medical generalization.
- Do not call the method optimal or a projection.

## Required Follow-Up

1. Acknowledge the proxy-drift result explicitly.
2. Add a learned fixed lesion-segmenter check if a cheap public model is available.
3. Frame the background-MSE increase through an explicit ROI/RONI medical-imaging trade-off argument.
4. Complete the synthetic-scope check or remove `AI-generated` from the title.
