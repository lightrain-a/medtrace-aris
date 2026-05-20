# T045 Claim-Narrowing Options

Date: `2026-05-10`

Purpose: prepare a safe BIBM paper path if the TrustMark `Q+BCH_5` controller redesign remains blocked. This memo is advisory only and does not change project state.

## 1. Currently Supported Claims

- **Medical ROI-aware watermark evaluation is well motivated and supported.** The project has lesion ROI, boundary/protected ROI, RONI/background, clean decode, JPEG70 decode, proxy, learned-proxy, stress, and synthetic-scope artifacts. This supports a BIBM evaluation/analysis contribution around the medical trade-off surface.
- **Legacy/P-protocol validation100 supports a bounded trade-off signal, not final fair TrustMark superiority.** Under the older implicit/P protocol, `lcdp_proxy_drop_0.005` versus `plain_mask_scaling` has paired JPEG70 decode `+0.20` CI `[+0.13,+0.29]`, clean decode `+0.00` CI `[-0.04,+0.04]`, and ROI MSE `-0.045` CI `[-0.075,-0.014]`. This can be reported only as legacy/protocol-sensitive evidence.
- **ROI/RONI cost is supported.** The same validation100 package shows BG MSE `+0.237`, PSNR `-0.703`, clean-proxy Jaccard `-0.00338`, and Jaccard-drop `+0.00060`; this supports an explicit lesion-prioritized trade-off, not global visual-quality improvement.
- **Soft lesion/JND handling has bounded ablation support.** T021 shows hard-binary selected-parameter replacement can lower ROI MSE slightly but loses JPEG70 decode and worsens BG/PSNR, supporting soft ROI boundary handling as a robustness-preserving design choice.
- **Q+BCH5 guard-ring retune is a useful negative/partial result.** T042 smoke8 is positive under explicit `Q+BCH_5`, but T042/T043 smoke32 and weak-image recovery are decode-blocked. This supports a claim about protocol sensitivity and failure modes.
- **T029 supports diagnostic visualization only.** The TinyUNet CAM artifact shows near-identical attention metrics for `plain_mask_scaling` and `lcdp_proxy_drop_0.005`, but it is legacy `P+BCH_5`, eight cases, and explicitly not clinical-safety or fair Q+BCH5 evidence.
- **Synthetic generated-image scope is bounded.** SCa-Synth `synth25` supports that the pipeline runs on generated dermoscopy-like images, with pseudo-ROI improvements and background/PSNR costs, but no public GT masks means no clinical preservation claim.

## 2. Claims Not Supported

- Do not claim `LCDP` or guard-ring LCDP beats `plain_mask_scaling` under the official-aligned TrustMark `Q+BCH_5` protocol. T041 current LCDP fails `0.75/0.75` exact clean/JPEG70 vs plain `1.0/1.0`; T042 smoke32 best LCDP is `0.875/0.844` vs plain `0.9688/0.9688`; T043 weak recovery is worse at `0.5/0.375` vs plain `1.0/1.0`.
- Do not launch or imply validation100-ready Q+BCH5 results for the current grid. T043 found five hard images with zero LCDP candidates passing clean+JPEG70 among 192 candidates/image.
- Do not claim diagnostic preservation, clinical safety, or downstream clinical non-inferiority. Deterministic proxy, T037 learned TinyUNet, and T029 CAM are all limitation/audit evidence.
- Do not claim Pareto dominance, optimal projection, universal/generic watermark superiority, or broad non-medical generalization. DIV2K32 is negative for broad generic claims because vanilla retains stronger decode.
- Do not present the old validation100 figures/tables as final main results unless the protocol is explicitly labeled legacy/implicit/P and contrasted with the failed Q+BCH5 retune.

## 3. Safer BIBM Story If Redesign Remains Blocked

Rewrite the paper as a **medical ROI-aware audit and protocol-sensitivity study of post-hoc watermark adaptation**, not as a completed superior method. The central message should be:

> Generic post-hoc robust watermarking creates medically relevant ROI/RONI trade-offs. Lesion-aware post-hoc control can reduce lesion distortion under a legacy high-visual-quality TrustMark protocol, but fair upstream-aligned `Q+BCH_5` testing exposes decode fragility against a strong plain mask-scaling control. Therefore, medical watermark papers must report exact recovery, bit errors, ROI/RONI costs, and proxy audits under matched watermark protocol.

Recommended contribution wording:

- Contribution 1: a BIBM-oriented evaluation protocol for lesion ROI, boundary/protected ROI, RONI/background cost, exact clean/JPEG recovery, bit errors, learned proxy audit, and stress tests.
- Contribution 2: a lesion-aware post-hoc controller family studied as a case study, with positive legacy/P evidence and smoke8-positive Q+BCH5 guard-ring evidence.
- Contribution 3: a negative but important protocol-alignment result showing that the current controller does not scale to smoke32 under `Q+BCH_5`, preventing overclaiming and motivating future controller redesign.
- Contribution 4: bounded generated-dermoscopy and second-backbone sanity checks as scope/appendix evidence only.

Tone change: replace "lesion-preserving watermarking method" with "lesion-aware post-hoc watermark adaptation: evidence, limits, and protocol alignment." The abstract should say "we find" and "we audit" more than "we achieve."

## 4. Exact Files And Sections To Edit Next

- `PAPER_PLAN.md`: update Core Thesis, Claims-Evidence Matrix, Current Writing Constraint, and Immediate Writing Handoff Condition so Q+BCH5 decode blockage is the current paper boundary, not merely pending retune.
- `CLAIM_EVIDENCE_MATRIX.md`: change "pending T042 retuning" to "blocked for current guard-ring/search design"; add a supported analysis-paper path and kill the Q+BCH5 method-superiority claim for the current grid.
- `METHOD_DESIGN.md`: reframe LCDP/guard-ring as a studied controller family and failure-analysis case study; remove any language implying final projection, optimal feasible selection, or validation100-ready Q+BCH5 policy.
- `EVALUATION_ALIGNMENT.md`: add T042/T043 post-alignment outcomes and the rule that final paper claims must separate legacy/P validation100 from explicit `Q+BCH_5` smoke evidence.
- `paper/sections/0_abstract.tex`: rewrite from method-success framing to audit/protocol-sensitivity framing.
- `paper/sections/1_introduction.tex`: change contributions to evaluation protocol, controller case study, and negative Q+BCH5 alignment finding.
- `paper/sections/3_method.tex`: keep the controller description but describe it as the evaluated adaptation family, not a proven final method.
- `paper/sections/4_experiments.tex`: split results into legacy/P validation100 trade-off, explicit Q+BCH5 retune failure on smoke8/smoke32/weak images, proxy/CAM limitations, stress tests, and synthetic scope.
- `paper/sections/5_discussion.tex`: foreground why strong plain mask scaling and exact decode gates are necessary controls; state that redesign is future work.
- `paper/sections/6_conclusion.tex`: conclude with audit/protocol lessons, not clinical preservation or superior robustness.

Do not edit validation100 artifacts or relaunch validation100 for the current guard-ring grid.

## 5. Claude Review Recommendation

Invoke Claude review **before** rewriting the paper if the executor chooses the narrowed analysis-paper path. This is a major claim-boundary change from conditional method paper to protocol-sensitivity/negative-result BIBM paper, and it needs an external check for BIBM fit, novelty, and whether the negative Q+BCH5 result is strong enough as a publishable story.

Suggested prompt focus: "Given legacy/P validation100 positive evidence, Q+BCH5 smoke32/weak-image decode blockage, proxy/CAM limitations, and no diagnostic-safety claim, review whether the paper should be framed as a BIBM medical ROI watermark audit/protocol-sensitivity paper and identify minimum edits needed to avoid overclaiming."
