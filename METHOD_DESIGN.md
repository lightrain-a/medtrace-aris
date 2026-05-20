# Method Design

## Method Thesis

Build a **decode-gated lesion/JND adaptation layer** on top of a frozen post-hoc watermarking backbone so that watermark energy is suppressed inside lesion ROI while useful clean and attacked decode reliability is treated as a hard acceptance condition. Texture-guided redistribution remains an implementation variant and analysis axis, but no longer carries the primary claim.

## 2026-05-14 BIBM Pilot Semantics

The paper-facing pilot name is **MedTrace**, with **Full MedTrace** implemented as a decode-constrained candidate selector rather than an ungated fallback wrapper. Every final `full_medtrace` output must be selected from candidates that pass both clean exact recovery and JPEG70 exact recovery under frozen TrustMark `Q+BCH_5`. The candidate pool includes vanilla residual, `naive_mask_adaptation`, energy redistribution, boundary-aware adaptation, and LCDP cap/texture/safe-background candidates. If no candidate passes the clean+JPEG70 gate, the image is marked `infeasible=true`, contributes a decode failure, and its ROI/boundary/PDR/image-quality values are NaN for mean aggregation.

`naive_mask_adaptation` is now treated as a **gated safe candidate** inside the pool, not as an ungated rescue path. Legacy field `fallback_used=true` means the gated safe candidate was selected; paper-facing tables should prefer `safe_candidate_used` to avoid implying that decode constraints were bypassed.

## Working Name

**LesionShield-Trace**

This is a project-internal working name, not a final paper title.

## Dominant Contribution

The main contribution is **not** a new end-to-end watermark network and **not** the first ROI-aware medical watermarking idea in history. It is a medical-image-aware post-processing strategy that converts a modern robust post-hoc watermarker into a lesion-preserving traceability mechanism for the AI-generated-medical-image setting.

The cleanest defense is to frame this as a **domain-constrained post-hoc watermark adaptation** principle rather than as a brand-new watermark backbone or an optimal projection method. The completed `smoke32` crossover gate makes this boundary explicit: the paper should claim that lesion-aware post-hoc control can improve medical ROI safety relative to generic watermarking, not that the current texture-guided redistribution mechanism is Pareto-dominant over plain mask scaling.

The next method iteration should be evaluated under the paper-safe name **decode-gated lesion/JND adaptation**. The internal `LCDP-search` prototype is only a bounded black-box candidate-selection controller: it proposes lesion/JND budgeted residual maps, rejects candidates that fail decode gates, and selects the lowest lesion-distortion feasible point. It should not be described as an optimal projection unless a real optimizer or projection operator is added.

## Complexity Budget

### Frozen / reused

- `TrustMark` encoder
- `TrustMark` decoder
- optional `TrustMark` remover for laundering checks
- lesion masks from the public evaluation dataset

### New logic we add

- ROI-aware residual decomposition
- soft lesion-boundary attenuation map
- lesion/JND spatial budget maps for bounded candidate generation
- optional texture-guided residual-energy compensation outside the lesion
- bounded per-image search over attenuation strength, background gain, residual cap, and texture/JND gain
- decode-gated candidate selection on clean plus selected attacks

### Explicitly excluded for the first prototype

- generator retraining
- latent diffusion modification
- pathology map learning
- heavy segmentation model training
- large-scale adversarial training against removers

## System Overview

For each image `x`, payload `b`, and lesion mask `m`:

1. run the frozen baseline encoder:
   - `y_base = TrustMark.encode(x, b)`
2. compute the watermark residual:
   - `r = y_base - x`
3. convert the binary lesion mask into a soft protection map:
   - slight dilation
   - distance-based smoothing near the lesion boundary
4. build a non-lesion texture map from image gradients or local variance
5. split the residual:
   - `r_roi = s * r`
   - `r_bg = (1 - s) * r`
6. suppress lesion-region residual energy with `beta < 1`
7. optionally reallocate or cap residual energy using a non-lesion texture/JND budget
8. clip the final image to valid intensity range
9. decode with the frozen decoder on clean and selected attacked images
10. select the lowest-ROI-distortion candidate that passes the decode gates

## Core Mechanism

### 1. Soft ROI map

Instead of a hard binary mask, use a soft protection map `s in [0,1]`:

- `s ≈ 1` inside the lesion core
- `s` decays smoothly near the boundary
- `s ≈ 0` in safe background

This avoids visible ring artifacts at lesion borders.

The next Q/BCH5 retune explicitly tests a **guard-ring ROI** variant: dilate the lesion mask outward before smoothing, then treat both the lesion core and the near-boundary ring as a protected region. This addresses the user-raised failure mode that a small average residual can still flip a proxy or diagnostic segmentation when it lands on a color-threshold boundary, lesion edge, or key texture band. The evaluation must therefore report three separate quantities rather than one ambiguous ROI number:

- `lesion_roi_mse`: distortion inside the original ground-truth lesion mask
- `boundary_ring_mse`: distortion in the dilated-but-not-original lesion boundary ring
- `protected_roi_mse`: distortion inside the full guard-ring protected region

The guard ring is a medical-prior constraint, not an extra learned model. It can lower boundary/proxy drift by pushing usable watermark residual farther into RONI/background, but it may also reduce decode if the decoder relied on residuals near lesion boundaries. Therefore it must be selected under the same clean/JPEG decode hard gates as the baseline.

Implementation detail for the active `T042` retune: `safe_bg_threshold` defines where strong background compensation is permitted. Pixels with soft-ROI score below that threshold are treated as safe background; pixels above it but outside the lesion core become a protected transition ring. `boundary_gain` controls how much residual is allowed in that transition ring. This directly tests whether Jaccard/proxy drift came from small residuals on lesion edges rather than from average lesion-core distortion.

### 2. Lesion/JND Budgeted Candidate Generation

The stronger direction is not to assume that moved residual energy remains decoder useful. Instead, generate a small structured candidate set:

- lesion attenuation `beta`
- global watermark strength
- background compensation gain
- residual magnitude cap
- texture/JND gain outside lesion ROI

Each candidate is an image-space residual map around the frozen watermarker output. The candidate must stay within a bounded residual budget and respect the soft ROI protection map. This gives the paper a medical-image-specific feasible set without claiming a formal optimizer.

### 3. Texture-guided residual reallocation

Baseline watermarking gives a residual `r` but does not decide where that residual is safest medically.

Define a normalized non-lesion allocation map `a` from image texture:

`a = normalize((1 - s) * texture(x) + eps)`

Then reweight the residual so lesion suppression is paired with texture-aware redistribution:

`r' = beta * s * r + gamma * a * E_bg(r)`

where:

- `beta` suppresses lesion perturbation
- `gamma` controls compensation strength
- `E_bg(r)` denotes a scalar or channelwise summary of non-lesion residual energy being reassigned

Operationally, the implementation will preserve the original residual’s channel structure while routing compensation toward non-lesion textured regions instead of spreading it uniformly.

The final image is:

`y = clip(x + r')`

After the completed `smoke32` crossover gate, this mechanism must be described as **secondary and conditional**. It is useful as an explored compensation strategy and may reduce the fraction of residual energy inside the lesion, but the current evidence does not show that it improves JPEG-70 decode at matched ROI distortion over plain mask scaling.

### 4. Decode-gated search

If `beta` is too small, lesion preservation improves but decode may fail. The updated rule is therefore to make decode a hard gate. For each image run a bounded search over a small grid such as:

- `beta in {0.0, 0.1, 0.2, 0.4, 0.6}`
- optional global watermark strength in `{0.8, 1.0}`
- optional background gains and residual caps for `LCDP-search`
- hard attacks such as JPEG-70 for the first gate

For each candidate:

1. compute the compensation factor
2. generate `y`
3. decode using the frozen decoder on the clean candidate
4. apply the selected attack set and decode again
5. keep only candidates that pass the hard decode gates

Then choose the candidate with the lowest lesion-aware distortion score among acceptable decodes.

This keeps compute low while making the medical trade-off explicit.

### 5. Scale-Up Package Contract

The `T026` scale-up path now treats the method as a measurable package rather than another one-off smoke gate. New `LCDP-search` runs write:

- selected per-image metrics for vanilla, plain mask scaling, redistribution, and proxy-aware LCDP thresholds
- every candidate row with decode, proxy, residual-budget, and attack-report fields
- runtime and memory telemetry for overhead reporting
- hard-gate attacks separately from report-only attacks so robustness curves do not become overstrict candidate filters

`scripts/build_scaleup_package.py` converts those outputs into bootstrap confidence intervals, paired primary-vs-plain-scaling deltas, candidate ablation summaries, robustness curve data, runtime/memory tables, and qualitative residual panels. This is the artifact that decides whether the bounded `smoke32` positive signal survives enough to keep a method-paper framing.

The validation100 package is complete, but it is now legacy/implicit-model scale-up evidence rather than the final fair main result. `T041` aligned the TrustMark baseline to upstream `Q+BCH_5` and found that the current LCDP settings reduce ROI MSE but fail clean/JPEG70 exact recovery versus plain mask scaling, with bit errors beyond the BCH_5 correction budget. Therefore the next method step is `T042`: retune under explicit Q/BCH5 with clean exact and JPEG70 exact as hard gates before any paper-facing validation100 rerun. The retune should include guard-ring ROI settings such as larger dilation / smoother boundary maps and must separate original-lesion, boundary-ring, and full-protected-region metrics.

Under the older validation100 protocol, the default proxy-aware operating point `lcdp_proxy_drop_0.005` had paired bootstrap intervals versus `plain_mask_scaling` indicating JPEG-70 decode `+0.20` with CI `[+0.13,+0.29]`, clean decode `+0.00` with CI `[-0.04,+0.04]`, and ROI MSE `-0.045` with CI `[-0.075,-0.014]`. The same result also exposed the paper boundary: background MSE increased by `+0.237`, PSNR dropped by `-0.703`, clean-proxy Jaccard dropped by `-0.00338`, and Jaccard-drop worsened by `+0.00060`. These numbers remain useful for design intuition, ablation planning, and figure scaffolding, but not as final fair baseline claims unless regenerated under Q/BCH5.

A no-new-image validation100 post-hoc boundary analysis further shows that the robustness-facing `lcdp_clean_jpeg70_balanced` strategy reaches clean/JPEG70 decode `0.97/0.80` with ROI MSE `0.2234`, BG MSE `0.5496`, and PSNR `51.5181`, versus `plain_clean_jpeg70_balanced` at `0.94/0.57`, ROI MSE `0.2585`, BG MSE `0.5831`, and PSNR `51.1341`. This is useful for parameter-boundary interpretation, but it changes the selection objective and should not be used as a medical-proxy claim until its selected outputs are proxy-audited.

## Novelty Defense Requires Control Baselines

Because the mechanism is intentionally simple, the paper must show that lesion masks add medically relevant information beyond generic attenuation heuristics.

Required controls:

- **uniform weakening**
  - lower watermark strength everywhere
- **plain mask scaling**
  - suppress inside the lesion without texture-aware redistribution
- **gradient-weighted attenuation**
  - suppress perturbation in visually busy regions without lesion masks
- **ours**
  - lesion-aware plus texture-guided residual control
- **LCDP-search**
  - decode-gated lesion/JND candidate selection over structured residual-budget maps

If the lesion-aware route does not beat these controls on the ROI-distortion / decode frontier, the paper’s novelty story weakens substantially.

The `smoke32` crossover gate now resolves this risk for the current implementation:

- lesion-aware controls reduce ROI distortion relative to vanilla `TrustMark`
- plain mask scaling matches the current redistribution variant on JPEG-70 decode at the selected operating point
- same-point differences across the full candidate surface are only `-1/32`, `0/32`, or `+1/32`
- therefore redistribution cannot be the headline novelty without a redesigned mechanism or new evidence
- the next go/no-go test is whether `LCDP-search` creates a non-dominated feasible point over plain mask scaling at matched clean/JPEG decode and lower ROI or proxy drift

## Why This Is Plausible

The watermark decoder operates on the full image, so some signal can be removed from the lesion area if enough structured residual remains elsewhere. This is plausible for a robust watermarking backbone like `TrustMark`, which is designed to survive distributed perturbations.

The method does not require access to training data or model internals beyond encode/decode. It is therefore a realistic deployment-time adapter for already generated images.

## Why This Is Different From MedSign

`MedSign` obtains pathology awareness from diffusion cross-attention and tunes the generator-side decoder. Our route is different in three ways:

1. **post-hoc instead of in-generation**
2. **mask-driven instead of generator-attention-driven**
3. **backbone-agnostic instead of tied to one text-to-image medical synthesis stack**

That matters for deployment practicality because this route can be applied to third-party images that were already generated.

## Why This Is Different From MIAD-MARK

`MIAD-MARK` uses watermarking as an adversarial control mechanism against unauthorized AI analysis. Our route is explicitly non-adversarial with respect to clinical content:

- preserve lesion information
- preserve diagnosis-relevant structure
- preserve traceability

## First Prototype Outputs

The first runnable prototype should produce per image:

- vanilla baseline watermarked image
- lesion-aware watermarked image
- decoded payloads
- global quality metrics
- lesion/background distortion metrics
- attack robustness results
- optional remover/laundering outcomes

## Anticipated Failure Modes

### Failure mode 1: decode collapses after ROI suppression

Mitigation:

- weaker suppression
- capped background compensation
- minimum clean-decode threshold

### Failure mode 2: visible halo near lesion boundary

Mitigation:

- soft distance-based masks
- mild dilation before smoothing

### Failure mode 3: texture guidance does not outperform simple controls

Mitigation:

- run direct ablations against uniform weakening and plain mask scaling
- narrow the claim if the simpler variant is all the data supports

### Failure mode 4: decode-gated search is only rebranded scalar tuning

Mitigation:

- report the structured candidate set explicitly
- compare against plain mask scaling at the same decode gates
- demote the result to a benchmark/failure analysis if no non-dominated point appears

## Minimal Claim Set

### Primary claim

A frozen generic post-hoc watermarker can be converted into a medically safer watermarking pipeline by suppressing watermark energy inside lesion ROI while preserving useful decode reliability.

### Supporting claim

The lesion-aware control strategy provides a better ROI-distortion / decode trade-off than vanilla post-hoc watermarking and generic global weakening controls.

### Conditional method-upgrade claim

Decode-gated lesion/JND adaptation is not yet locked as a final main claim after the Q/BCH5 correction. Decode-only `LCDP-search` improved clean/JPEG-70 decode and ROI MSE over fair plain mask scaling in earlier implicit-model runs, but worsened deterministic proxy drift. After adding proxy-aware selection and scaling to validation100, the max-drop `0.005` setting produced a useful legacy signal and runtime/memory evidence. The remaining weakness is now sharper: under official-aligned Q/BCH5, the current setting fails the decode gate, so the method must be retuned or demoted before paper submission.

### TrustMark Benchmark Generalization Check

`T030` now tests a separate question: whether the same decode-gated controller behaves like a broader content-aware watermark controller on TrustMark-style natural-image benchmarks. This is not medical evidence and must not be mixed with lesion/proxy claims.

The generic evaluator uses deterministic no-training importance maps:

- edge/local-contrast/JND maps for natural images such as DIV2K;
- skin/face-region maps for face-style data if a staged face dataset is available;
- center/objectness only as a weak fallback.

It compares vanilla TrustMark, uniform weakening, plain importance-map scaling, texture redistribution, decode-gated LCDP, and importance-gated LCDP thresholds. Metrics are clean/JPEG decode, important-region MSE, background MSE, important-region residual fraction, importance-map stability, runtime, memory, candidate count, and accepted-candidate rate. The first official staged subset is DIV2K validation `N=32`; it completed on `232` and is negative for a broad generic TrustMark-benchmark claim. Vanilla TrustMark kept much stronger decode (`1.0/0.9062` clean/JPEG70) while LCDP/importance-aware variants reduced important-region MSE but lost JPEG70 decode. CLIC and MetFace remain staging blockers, and the DIV2K result should be appendix/future-work evidence unless later non-medical datasets overturn it.

### Second-backbone sanity claim

A cheap DWT-DCT-SVD `invisible-watermark` sanity run on resized `smoke8` suggests the proxy-aware residual-control pattern is not obviously specific to `TrustMark`: proxy-aware mask scaling preserved exact clean decode, reached JPEG-70 exact decode `0.8750` with bit accuracy `0.9961`, and reduced ROI MSE (`0.0764`) relative to vanilla DWT-DCT-SVD (`6.1391`) and plain mask scaling (`0.0834`). This is only a low-cost sanity baseline; `TrustMark` remains the primary backbone and the classical result should not be promoted as a headline method.

### Demoted redistribution analysis

Texture-guided redistribution is now a **secondary analysis result** rather than the paper's default headline:

- the completed `smoke32` surface does not show Pareto dominance over plain mask scaling
- it may still be reported as an explored compensation strategy that lowers ROI energy fraction at some operating points
- it should not be described as improving the shared ROI-distortion / decode frontier unless a future redesigned variant proves that directly
- any paper wording should say that the hard gate **failed to justify redistribution as the primary contribution**

## Claim Restraint

The lesion-analysis proxy block is complete, but it is still only a bounded deterministic proxy. The method should therefore be described as:

- lesion-region distortion reducing
- clinically safer only in an image-space or bounded deterministic-proxy sense
- conditionally promising after proxy-aware selection, pending larger splits and stronger fixed proxy checks

It should **not** be described as fully diagnosis-preserving.

After the completed `smoke32` frontier analysis, it also should **not** be described as:

- strictly better than plain mask scaling on the shared frontier
- a Pareto-dominant redistribution mechanism

After the completed `smoke32` frontier analysis, that restraint is locked for the current implementation. The safe BIBM-facing story is now:

- post-hoc, generator-agnostic lesion-aware watermark control
- real-mask evidence that ROI distortion can be reduced while decode remains partially usable
- honest ablation evidence showing that simple mask scaling is a strong control
- decode-gated lesion/JND candidate selection can improve the resized `smoke32` decode/ROI operating point over fair plain scaling
- decode-only LCDP selection does not preserve the deterministic lesion proxy as well as plain scaling
- proxy-aware LCDP selection survives the resized `smoke32` gate and should be the method path going forward
- next validation through explicit ablations, broader attacks, and scale-up, not another redistribution-only sweep
