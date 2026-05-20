# Claim / Evidence Matrix

**Date**: 2026-05-09  
**Purpose**: Decide whether the LCDP direction is a defensible BIBM method contribution or should be demoted to an analysis result.

**Latest external review**: `review-stage/LCDP_VALIDATION100_REVIEW.md` gives a conditional GO for BIBM only if the paper explicitly frames LCDP as a decode/lesion-ROI trade-off with background and proxy costs. It forbids claims of diagnostic preservation, clinical safety, Pareto dominance, generic generalization, optimality, or projection.

**Protocol correction**: `T041` completed an upstream-aligned TrustMark `Q+BCH_5` smoke check. It showed that the current LCDP setting improves ROI MSE but fails the fair clean/JPEG70 exact decode gate versus plain mask scaling (`0.75/0.75` vs `1.0/1.0`), with bit errors beyond the BCH_5 correction budget. The older validation100 evidence is therefore legacy/implicit-model evidence unless regenerated under explicit `Q+BCH_5`; final method claims require `T042` retuning.

**2026-05-14 pilot correction**: `T047` implements a gate-correct MedTrace selector and candidate-accounting output. `full_medtrace` is allowed to select only candidates passing clean+JPEG70 exact recovery; `naive_mask_adaptation` is a gated safe candidate, not an ungated fallback. Validation100 is currently labeled as a pilot only. Until a larger run and downstream diagnostic consistency tests exist, claims must stay at protected-region / diagnosis-sensitive-region distortion reduction and must not claim diagnosis preservation or clinical safety.

**2026-05-14 v3 scale-up status**: `T049` completed ISIC500 under the fixed six-method v3 set with explicit `Q + BCH_5`. Core method logic is unchanged from v2. Full MedTrace reached clean/JPEG70/JPEG50 EDR `0.994/0.994/0.600` with ROI MSE `1.6556`, versus Vanilla TrustMark `1.000/0.986/0.982` with ROI MSE `3.5043`. The JPEG50-gated ablation reached JPEG50 EDR `0.992` with ROI MSE `1.7743`. This supports protected-region distortion / robustness trade-off wording. `full_medtrace_jpeg50_gate` remains a trade-off ablation, not the main method. Optional prediction consistency is an audit only and must not be converted into clinical-safety or diagnosis-preservation language.

## Matrix

| Claim | Required Evidence | Current Status | Minimal Experiment | Kill If |
|---|---|---|---|---|
| Domain-constrained post-hoc adaptation can improve lesion fidelity at matched robustness | Pareto frontier where LCDP has non-dominated points over `plain_mask_scaling` at matched clean/JPEG decode | Legacy/P-protocol validation100 supports this signal, but T041 shows the current LCDP setting does not survive the official-aligned `Q+BCH_5` smoke gate. The claim is pending T042 retuning. | Retune under explicit `Q+BCH_5`, then rerun a small gate before any validation100 scale-up | No ROI MSE gain at matched clean/JPEG70 exact recovery under Q+BCH5, or bit errors remain beyond BCH_5 budget |
| Decode-gated adaptation is safer than unconstrained lesion suppression | Clean/JPEG decode remains above hard acceptance threshold while ROI distortion drops | Pending under fair protocol. Legacy validation100 suggests decode/ROI gain, but T041 shows Q/BCH5 decode failures dominate for the current LCDP setting. | Compare vanilla, uniform weakening, plain scaling, redistribution, decode-only LCDP, proxy-aware LCDP, and clean+JPEG70 boundary strategies under identical Q/BCH5 gates | Decode falls to the same low frontier as plain mask scaling or proxy drift dominates the improvement |
| Lesion/JND budget adds value beyond binary mask scaling | Ablation shows JND/texture/frequency budget improves over binary lesion mask | Partially supported as a bounded selected-parameter ablation. Hard-binary replacement slightly lowers ROI MSE but reduces JPEG70 decode (`-0.04` for plain scaling, `-0.06` for `lcdp_proxy_drop_0.005`) and slightly worsens BG MSE/PSNR. Existing candidate summaries cover proxy threshold, JPEG gate, residual cap, background gain, texture gain, and candidate count. | Use the bounded T021 package for explanation; do not claim a fully retuned hard-binary search was beaten | A reviewer requires a fully retuned hard-binary search and current bounded result is deemed insufficient |
| The method preserves diagnostic/proxy behavior | Frozen lesion proxy or segmenter output drifts less than baselines | Not supported as a positive claim. Decode-only LCDP was negative (`-0.0106` on smoke32). Proxy-aware LCDP prevents that collapse, but validation100 `lcdp_proxy_drop_0.005` slightly worsens deterministic proxy stability versus plain scaling. The T037 learned TinyUNet proxy check is also mildly negative on selected validation100 outputs: learned clean-IoU delta `-0.0041` CI `[-0.0056,-0.0028]` and IoU-drop delta `+0.0005` CI `[+0.0003,+0.0007]` versus plain scaling; GT-IoU delta is tiny and crosses zero. | Treat proxy preservation as a limitation/audit, not a safety guarantee; use the learned segmenter check only to show the proxy drift is small in magnitude and bounded | Learned proxy or deterministic proxy drift is used to claim diagnostic preservation or clinical safety |
| Generator-agnostic post-hoc setting is a real differentiator | Clear comparison against generator-integrated methods and at least one post-hoc backbone result | Strengthened by bounded DWT-DCT-SVD sanity baseline: proxy-aware mask scaling on `smoke8` preserved clean exact decode and reduced ROI MSE, but JPEG-70 exact decode dropped to `0.8750`; TrustMark remains primary | Scale TrustMark first; use second backbone as appendix sanity unless larger runs justify more | Claim is written as superiority over generator-integrated methods instead of complementarity |
| Generated-image scope is not purely rhetorical | Bounded run on public synthetic dermoscopy images | Supported only as a scope check. Cancer-Net SCa-Synth `synth25` is staged and evaluated; `lcdp_proxy_drop_0.005` versus plain scaling has clean decode `+0.04`, JPEG70 decode `+0.08`, pseudo-ROI MSE `-0.0156`, background MSE `+0.6106`, and PSNR `-1.6266`. The public repo has no GT lesion masks, so pseudo-mask metrics are not clinical evidence. | Use as Table 4 / scope paragraph, with explicit pseudo-mask limitation | The title/abstract claims generated-image clinical preservation rather than bounded generated-image applicability |
| BIBM relevance is stronger than generic watermarking | Lesion-region metrics and clinical/proxy preservation are central in results and figures | Partially supported by ROI metrics | Main figures must include ROI/proxy/robustness tradeoff, not only PSNR/SSIM | Results are only image-quality and decode metrics |

## Naming Decision

Use **decode-gated lesion/JND adaptation** or **domain-constrained post-hoc watermark adaptation** in the paper draft.

Avoid **projection** unless a true projection operator, formal feasible set, or optimizer with convergence/selection rationale is added and validated.

## Go / No-Go Criteria

### Continue As Method Paper If

- LCDP-like adaptation adds at least one meaningful non-dominated point over plain mask scaling on `smoke32`;
- and lesion-proxy drift improves at matched decode or matched ROI distortion;
- and the story is framed as post-hoc generator-agnostic adaptation, not universal watermark superiority.

Current status: pause final method-paper claims until T042. Proxy-aware LCDP has nonzero bootstrap support for JPEG70 decode and ROI MSE versus plain scaling under the older implicit/P protocol, but T041 shows the current setting fails official-aligned Q/BCH5 decode. The method-paper claim must be rebuilt under Q/BCH5 or demoted to an analysis/benchmark claim. The prior Claude review and proxy limitations still apply if the retuned method survives.

### Pivot To Analysis Paper If

- all structured maps collapse to the same frontier as plain mask scaling;
- or decode loss remains the dominant failure mode;
- or diagnostic proxy drift does not separate.

In that case, the main paper contribution should become a **medical ROI robustness-fidelity benchmark and failure analysis for post-hoc image watermarking**, with TrustMark as the case study.
