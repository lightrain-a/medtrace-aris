# Paper Plan

**Working title**: Lesion-Preserving Post-Hoc Watermarking for Traceable AI-Generated Medical Images  
**Venue**: IEEE BIBM  
**Type**: method / biomedical systems paper  
**Date**: 2026-05-09
**Protocol status**: final main-result claims are paused until TrustMark `Q+BCH_5` retuning is complete.

## Core Thesis

Generic robust post-hoc watermarking is not medically safe because it spends distortion budget without regard to lesion regions. A practical alternative is to keep a strong frozen watermarking backbone and add a decode-gated lesion/JND adaptation layer that searches for residual maps with lower lesion distortion while preserving clean and attacked decode.

The completed `smoke32` crossover gate locks the claim boundary: the paper should center **lesion-aware post-hoc residual control**, not texture-guided redistribution. Redistribution can appear as a studied variant and negative/conditional ablation result, because the full candidate surface did not show Pareto dominance over plain mask scaling.

The current `LCDP-search` evidence is positive for a bounded validation100 decode/ROI trade-off after adding a proxy-aware gate, but that evidence is now legacy/implicit-model evidence. `T041` aligned the baseline to upstream TrustMark `Q+BCH_5` and showed the current LCDP setting fails the fair clean/JPEG70 exact decode gate versus plain mask scaling. Do not use the old validation100 table as the final paper main result unless it is regenerated or retuned under explicit `Q+BCH_5`.

The paper-facing evidence path is now gated by `T042`: retune LCDP under explicit TrustMark `Q+BCH_5`, then scale only if the small split matches or beats plain mask scaling on clean/JPEG70 exact recovery while improving ROI MSE. The completed `T026` validation100 package remains useful for figures, ablation structure, and legacy/P-protocol signal, but not as the final fair comparison.

Claude's validation100 review gave a conditional BIBM GO only under strict wording; after T041, that GO must be treated as conditional on Q/BCH5 retuning. The paper may claim decode-gated adaptation improves JPEG-70 decode and lesion ROI MSE over plain lesion-mask scaling only if the claim is supported under the same TrustMark model/ECC protocol as the baseline. It must not claim diagnostic preservation, clinical safety, Pareto dominance, generic non-medical generalization, optimality, or projection.

The ROI/RONI framing must be explicit in the manuscript. The method prioritizes lesion ROI by allowing more watermark residual to remain or be reallocated in RONI/background regions, so background MSE and global PSNR are not secondary footnotes. They are the cost of the operating point. The main results table and figure caption should state: lower lesion ROI distortion and higher JPEG70 decode are achieved at matched clean decode, with higher background distortion and slightly worse deterministic proxy stability than plain mask scaling.

## Claims-Evidence Matrix

| Claim | Evidence | Current Status | Planned Section |
|---|---|---|---|
| C1: lesion-aware post-hoc control lowers lesion-sensitive distortion | ROI MSE and ROI energy fraction vs vanilla `TrustMark` | supported as a legacy signal; final fair status pending Q/BCH5 retune | §4 Experiments |
| C2: traceability remains partially usable after lesion-aware control | clean decode and JPEG-70 decode on validation100 | pending under explicit Q/BCH5; T041 current LCDP fails the fair decode gate | §4 Experiments |
| C3: gain is not just global weakening | comparison vs lower `WM_STRENGTH`; full crossover vs plain mask scaling; bounded T021 ablations | partly supported vs global weakening and now bounded by T021; hard-binary replacement reduces ROI MSE slightly but loses JPEG70 decode, while proxy-threshold and candidate-surface summaries explain the robustness/background/proxy trade-off | §4.3 Ablations |
| C4: biomedical proxy is preserved | deterministic/frozen lesion-analysis proxy drift on lesion images | not supported as a positive claim: proxy-aware LCDP prevents the large decode-only proxy failure, but both deterministic validation100 proxy and T037 learned TinyUNet proxy slightly worsen stability versus plain scaling | §4.2 Clinical Proxy / Limitations |
| C4b: background distortion is an explicit RONI cost | BG MSE and PSNR deltas in validation100 paired CIs plus residual histograms | supported as a limitation/trade-off, not a benefit | §4.1 Main Results and §5 Discussion |
| C5: method is relevant to generated medical imagery | small synthetic dermoscopy transfer check | bounded `synth25` scope check complete; supports only that the pipeline runs on generated dermoscopy images, not clinical preservation, because SCa-Synth provides no public GT lesion masks in the staged repo | §4.4 Synthetic Scope |
| C6: decode-gated lesion/JND adaptation beats plain scaling | non-dominated `LCDP-search` point plus acceptable proxy drift | pending Q/BCH5 retune; old validation100 is legacy/implicit-model evidence | §4.3 Ablations |
| C7: controller behavior is not obviously TrustMark-specific | low-cost DWT-DCT-SVD `invisible-watermark` sanity baseline | bounded `smoke8` sanity result available; use only as secondary evidence | §4.3 or Appendix |

## Section Plan

### §1 Introduction

- Motivate AI-generated medical images entering data pipelines and archives.
- State the tension: provenance is useful, but lesion corruption is clinically dangerous.
- Position the contribution as post-hoc and generator-agnostic.
- End with 3 contributions:
  - decode-gated lesion/JND post-hoc adaptation on a frozen robust watermarking backbone
  - biomedical ROI-aware evaluation protocol
  - practical post-hoc deployment story distinct from `MIAD-MARK` and `MedSign`

### §2 Related Work

Subsections:

- robust post-hoc watermarking: `TrustMark`, `invisible-watermark`, `InvisMark`
- medical-image watermarking and ROI/RONI-aware embedding; cite the classical ROI/RONI medical watermarking line as prior art and state that distortion is deliberately shifted toward RONI/background regions
- medical image authenticity / synthesis protection: `MIAD-MARK`, `MedSign`

Key positioning sentence:

- this paper is not the first ROI-aware medical watermarking idea in general, but targets the specific open gap of **post-hoc lesion-preserving traceability** for already generated medical images

### §3 Method

- define original image `x`, lesion mask `m`, payload `b`, baseline watermarked image `W(x,b)`
- define residual decomposition and lesion-aware suppression
- describe soft ROI and lesion/JND budget maps
- describe decode-gated candidate search over attenuation, background gain, residual cap, and texture/JND gain
- present texture-guided redistribution as an optional compensation variant, not as the primary mechanism
- include one concise algorithm box

### §4 Experiments

Planned organization:

- §4.1 Main lesion-preservation result on ISIC
- §4.2 Clinical-proxy preservation
- §4.3 Decode-gated lesion/JND search and matched-distortion ablation
- §4.4 Robustness and laundering
- §4.5 Synthetic-scope validation

### §5 Discussion

- practical deployment advantage over generator-integrated methods
- limitations of post-hoc approaches versus generator-side methods like `MedSign`
- current data bottlenecks and modality limitations

### §6 Conclusion

- restate the practical contribution
- emphasize traceability without generator retraining
- call out future work on richer clinical validation and broader modalities

## Figure And Table Plan

| ID | Type | Description | Current Status |
|---|---|---|---|
| Fig 1 | method schematic | clean image -> baseline watermark -> lesion-aware control -> decode | planned |
| Fig 2 | residual heatmap figure | clean vs baseline residual vs ours with lesion-mask overlay | partially available from smoke outputs |
| Table 1 | main quantitative table | ROI MSE, ROI energy fraction, PSNR, SSIM, decode success | smoke structure ready, dataset results pending |
| Table 2 | robustness table | clean and attacked decode rates | planned |
| Table 3 | clinical-proxy table | deterministic proxy drift plus T037 learned TinyUNet segmenter drift | available; both show proxy-aware LCDP has slightly worse proxy stability than plain scaling, so this belongs in limitations rather than contribution claims |
| Table 4 | synthetic-scope mini-study | transfer to synthetic dermoscopy subset | available from `/data/wyt/datasets/medtrace-aris/eval/synthetic_scope_cancernet_synth25/SYNTHETIC_SCOPE_RESULT.md`; use as title/scope evidence only |
| Fig 3 | crossover frontier | ROI MSE vs JPEG-70 decode for plain mask scaling and redistribution on `smoke32` | available from `analysis_full/frontier_summary_jpeg70.png` |
| Fig 4 | LCDP search frontier | accepted `LCDP-search` points vs plain mask scaling under clean/JPEG gates | resized `smoke32` selected summary available; full frontier/ablation plot still needed |
| Table A1 | second-backbone sanity | DWT-DCT-SVD vanilla, plain scaling, proxy-aware scaling on `smoke8` | available from `SECOND_BACKBONE_BASELINE.md`; appendix/sanity only |
| Fig 5 | scale-up package plots | Pareto plot, JPEG robustness curve, ablation heatmap, ROI/proxy boxplots, residual heatmap grid, residual histograms, lesion-boundary zooms | validation100 package available at `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/` |
| Table 5 | bootstrap CIs and overhead | paired proxy-aware LCDP vs plain scaling CIs, runtime/memory telemetry, candidate counts | validation100 CIs and telemetry available |
| Table 6 | ROI/RONI trade-off table | ROI MSE, BG MSE, PSNR, clean/JPEG70 decode, deterministic proxy drop with paired CIs | validation100 CIs available; should accompany bubble/scatter plots |
| Table 7 | bounded ablation table | proxy threshold, hard-binary vs soft ROI, residual cap/background gain/texture surface, candidate count | T021 package available under `/data/wyt/datasets/medtrace-aris/eval/t021_bounded_ablation_summary/` |
| Appendix Fig/Table G | generic TrustMark benchmark sanity | DIV2K/CLIC/MetFace-style important-region distortion and decode trade-off | DIV2K32 result available and negative for broad generic claim; CLIC/MetFace staging pending |

## Current Writing Constraint

The paper can be drafted under a conditional BIBM method/application framing. The synthetic-scope check is complete: on Cancer-Net SCa-Synth `synth25`, `lcdp_proxy_drop_0.005` improves JPEG70 decode and pseudo-ROI MSE over plain scaling, but increases background MSE and lowers PSNR. Because the public staged SCa-Synth source has no GT lesion masks, this supports only generated-image scope wording, not clinical preservation. The T037 learned fixed-segmenter check should be used as a conservative limitation: proxy-aware LCDP improves decode/ROI, but does not improve learned segmenter stability over plain mask scaling. The T021 bounded ablation package is also complete enough for paper planning; present hard-binary as a selected-parameter ablation, not as a fully retuned search.

Drafting rule for the main result paragraph: never report ROI MSE and JPEG70 gains without the paired background-MSE/PSNR cost in the same paragraph or table. The validation100 operating point should be written as an ROI-prioritized traceability trade-off, not as a global visual-quality improvement.

The earlier redistribution-forward storyline is no longer defensible. The main text should state that simple lesion-aware mask scaling is a strong control and that the current texture-guided redistribution variant did not expand the shared frontier on `smoke32`.

The second-backbone DWT-DCT-SVD result can be used as a sanity check that proxy-aware control is not obviously a `TrustMark` artifact, but it should not dilute the main method story or imply broad backbone generality.

If a learned fixed segmenter check fails or cannot be run, the safer BIBM paper must stay very explicit: post-hoc medical watermarking can reduce lesion ROI distortion and recover stronger decode/ROI operating points, but current evidence does not prove diagnostic preservation.

## Immediate Writing Handoff Condition

Before full paper drafting, the following should exist:

1. lesion-analysis proxy result on the existing ISIC validation subset
2. small real-image pilot table under the locked lesion-aware-control claim
3. learned fixed-segmenter check if a cheap public model is available, or an explicit limitation if not feasible
4. bounded robustness table
5. synthetic-scope result with explicit pseudo-mask limitation
