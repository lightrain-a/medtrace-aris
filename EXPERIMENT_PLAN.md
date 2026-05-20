# Experiment Plan

**Problem**: lesion-preserving invisible watermarking and traceability for AI-generated medical images  
**Method thesis**: decode-gated lesion/JND adaptation around a frozen post-hoc watermarker; texture-guided redistribution is secondary/conditional  
**Venue framing**: `IEEE_CONF` with BIBM-specific biomedical evaluation emphasis

## Claim Map

| Claim | Why It Matters | Minimum Convincing Evidence | Linked Blocks |
|---|---|---|---|
| C1 | Lesion-aware residual control reduces medically sensitive distortion | Lower ROI distortion than vanilla watermarking at similar clean decode success | B1, B2 |
| C2 | The method retains practical traceability after specified mild laundering | Decode remains competitive under fixed reproducible attacks | B1, B3 |
| C3 | The gain is due to ROI-aware placement, not just weakening the watermark globally | Better ROI-distortion / decode trade-off than uniform weakening; no current claim of redistribution superiority over plain mask scaling | B2 |
| C4 | Reduced ROI distortion translates into better lesion-analysis preservation | Smaller degradation on a fixed deterministic or pretrained lesion-analysis proxy | B4 |
| C6 | Decode-gated lesion/JND adaptation adds value beyond binary mask scaling | Non-dominated `LCDP-search` point over plain mask scaling at matched clean/JPEG decode, plus no worse lesion-proxy drift after proxy-aware selection or learned fixed-segmenter check | B2, B4, B6 |
| C5 | The framing genuinely touches AI-generated imagery | Same directional trend on a bounded synthetic lesion subset | B5 |

## 2026-05-14 BIBM Pilot Execution Update

The active rerun is an **ISIC validation100 pilot**, not an official/final BIBM main result. Output naming uses `medtrace_bibm_isic_validation100_pilot_q_bch5_60`. The purpose is to validate the corrected MedTrace code semantics and candidate-accounting tables before any larger ISIC/HAM10000 or additional-modality run.

The pilot uses clean and JPEG70 exact recovery as the only candidate-selection gates. JPEG90/JPEG50/resize/noise/blur/crop/rotation/contrast/histogram-equalization are held-out reporting attacks and must not influence candidate selection. `synth25` is chained only after the ISIC pilot shards merge successfully; its masks are treated as proxy/pseudo masks, not clinical lesion ground truth.

## 2026-05-14 BIBM v3 Scale-Up Update

The current formal scale-up is **ISIC500 v3**, output `medtrace_bibm_isic500_v3_baselines_q_bch5_60`. Core method logic is frozen from the v2 pilot; v3 only changes scale, fixed method set, table aliases, and paper-material generation.

Fixed method set:

- `vanilla_trustmark`
- `naive_mask_adaptation`
- `dwt_dct_svd`
- `dwt_dct_svd_mask_adaptation`
- `full_medtrace`
- `full_medtrace_jpeg50_gate`

Protocol:

- TrustMark uses explicit `Q + BCH_5`, shared payload, and shared decoder.
- Default Full MedTrace gate is clean + JPEG70 exact recovery.
- Full MedTrace JPEG50 Gate uses clean + JPEG70 + JPEG50 exact recovery and is only a trade-off ablation.
- JPEG90/JPEG50/resize/noise/blur/crop/rotation/contrast/histogram-equalization remain held-out reporting attacks except for the explicit JPEG50-gated ablation.
- Required outputs are `table1_main_baselines.csv`, `table2_region_distortion.csv`, `table3_heldout_robustness.csv`, `table6_candidate_selection.csv`, `table7_jpeg50_gate_tradeoff.csv`, `figure_tradeoff_data.csv`, and six residual visualization samples.

Prediction consistency, if generated, is a lightweight original-vs-watermarked audit reporting prediction flip rate, KL divergence, and top-1 consistency. It must be described as prediction consistency only, not clinical safety or diagnosis preservation.

## Paper Storyline

- Main paper must prove:
  - generic robust watermarking is not medically aware
  - lesion-aware residual control improves ROI safety
  - traceability remains practically usable
  - the improvement is not just a trivial global attenuation heuristic
  - a fixed lesion-analysis proxy is preserved better than vanilla or at least not degraded by the selected lesion-aware operating point
- The completed `smoke32` crossover gate rejects the stronger claim that the current texture-guided redistribution variant expands the shared frontier over plain mask scaling.
- The current method-upgrade gate is conditionally positive after proxy-aware selection: decode-only LCDP failed the deterministic proxy-preservation check, but proxy-aware LCDP at max Jaccard drop `0.005` keeps proxy drift comparable to fair plain scaling while improving decode and ROI metrics on resized `smoke32`.
- Appendix can support:
  - more attack variants
  - larger parameter sweeps
  - remover / laundering stress tests
- Experiments intentionally cut from the first cycle:
  - heavy downstream model retraining
  - multi-modality expansion
  - generator retraining comparisons

## Experiment Blocks

### Block 1: Main Lesion-Preservation Result

- Claim tested: C1
- Why this block exists: it is the anchor result for the whole paper
- Dataset / split / task: ISIC 2018 Task 1, `pilot512` minimum and full training split preferred
- Compared systems:
  - clean image
  - vanilla `TrustMark`
  - lesion-aware `TrustMark` (ours)
  - classical `invisible-watermark` baseline
- Metrics:
  - clean decode success
  - PSNR / SSIM / LPIPS
  - lesion ROI MSE
  - background MSE
  - lesion-energy fraction
  - 95% bootstrap confidence intervals
- Setup details:
  - frozen pretrained watermark backbones
  - no generator
  - fixed payload length
  - fixed random seed for split and payload generation
- Success criterion:
  - ours lowers ROI distortion materially versus vanilla `TrustMark`
  - clean decode remains near-baseline
- Second-backbone sanity result:
  - `T025` implemented `invisible-watermark` DWT-DCT-SVD on resized `smoke8`
  - proxy-aware mask scaling preserved clean exact decode `1.0000`, reached JPEG-70 exact decode `0.8750` with bit accuracy `0.9961`, and reduced ROI MSE to `0.0764`
  - this is a sanity baseline only; `TrustMark` remains the primary backbone for main claims
- Failure interpretation:
  - if decode collapses, the suppression mechanism is too aggressive or the backbone is too globally distributed
- Table / figure target:
  - `Table 1`: quantitative comparison
  - `Figure 2`: residual maps and ROI overlays
- Priority: MUST-RUN

### Block 2: Novelty Isolation / Trade-off Study

- Claim tested: C3
- Why this block exists: rule out the explanation that we simply weakened the watermark globally
- Updated reviewer constraint:
  - do not assume redistribution dominance
  - explicitly test whether redistribution expands the feasible operating envelope beyond plain mask scaling
- Dataset / split / task: ISIC 2018 `pilot512`
- Compared systems:
  - vanilla `TrustMark`
  - uniformly weakened residual
  - plain mask scaling
  - gradient-weighted attenuation without lesion masks
  - lesion-aware texture-guided redistribution (ours)
  - `LCDP-search`: decode-gated lesion/JND candidate selection
- Metrics:
  - clean decode success
  - ROI MSE
  - global MSE
  - ROI/background distortion ratio
  - frontier points: ROI MSE vs JPEG-70 decode rate
  - lesion-proxy drift when available
- Setup details:
  - sweep `beta`
  - match average residual-energy budget where possible
  - for `LCDP-search`, sweep a bounded set of lesion attenuation, watermark strength, background gain, residual cap, and texture/JND gain
  - reject `LCDP-search` candidates that fail clean or selected JPEG decode gates
- Success criterion:
  - lesion-aware masking beats global weakening controls
  - redistribution only survives as a distinct claim if it expands the feasible operating envelope beyond plain mask scaling
  - `LCDP-search` only survives as a clinical-preservation method contribution if it adds non-dominated feasible points beyond plain mask scaling and does not worsen lesion-proxy drift at matched decode
- Failure interpretation:
  - if plain mask scaling matches or beats redistribution on the shared frontier, the paper should pivot to the simpler lesion-aware control story
- Completed gate outcome:
  - on `smoke32`, plain mask scaling and redistribution reached the same selected JPEG-70 decode rate (`0.1875`)
  - the full same-point surface showed only `-1/32`, `0/32`, or `+1/32` differences
  - no Pareto-dominant redistribution frontier was observed, so the paper has pivoted to lesion-aware post-hoc control
  - fair resized `smoke32` LCDP improved clean/JPEG-70 decode (`0.9688/0.7812`) and ROI MSE (`0.2237`) over fair plain mask scaling (`0.9062/0.6562`, ROI MSE `0.2494`)
  - the deterministic proxy join was negative for current LCDP selection: delta GT Jaccard `-0.0106` versus fair plain scaling `-0.0007`
  - proxy-aware LCDP at max Jaccard drop `0.005` reached clean/JPEG-70 decode `0.9688/0.7500`, ROI MSE `0.2255`, and delta GT Jaccard `-0.0006`, with `470/2304` accepted candidate rows
- Table / figure target:
  - `Figure 3`: trade-off curve
  - `Figure 4`: partial/full Pareto frontier for plain mask scaling vs redistribution
- Priority: MUST-RUN

### Block 3: Lightweight Robustness Check

- Claim tested: C2
- Why this block exists: traceability without robustness is not useful
- Dataset / split / task: ISIC 2018 `smoke32` first, then `pilot512`
- Compared systems:
  - vanilla `TrustMark`
  - lesion-aware `TrustMark` (ours)
  - optional `invisible-watermark`
- Metrics:
  - decode success after JPEG compression
  - decode success after Gaussian noise
  - decode success after blur
  - decode success after resize and crop
  - decode success after `TrustMark.remove_watermark`
- Setup details:
  - fixed attack severities:
    - JPEG quality `{90, 70, 50}`
    - Gaussian noise `sigma in {0.01, 0.03, 0.05}` on `[0,1]`
    - Gaussian blur kernels `{3, 5}` with sigma `{1.0, 1.5}`
    - resize factors `{0.75, 0.50}` with resize back
    - center crop ratios `{0.95, 0.90}` with resize back
    - `TrustMark.remove_watermark` or nearest available remover path if dependency/runtime is available
    - bounded local-edit / regeneration-style stress test only after the main LCDP gate is interpreted
  - no adversarial optimization in the first round
  - use VINE/W-Bench and 2025 diffusion-editing attack papers as attack-taxonomy references, but do not claim robustness to diffusion regeneration unless directly measured
- Success criterion:
  - ours stays close enough to vanilla `TrustMark` to remain practical
- Failure interpretation:
  - if robustness drops sharply, the compensation strategy needs redesign
- Table / figure target:
  - `Table 2`: attack robustness
- Priority: MUST-RUN

### Block 4: Lesion-Analysis Proxy Preservation

- Claim tested: C4
- Why this block exists: ROI MSE alone is too weak for BIBM
- Literature trigger: `BACKGROUND_RONI_WATERMARKING_LIT.md` supports ROI/RONI background embedding as established medical-watermarking practice, but background-only perturbation work shows that non-ROI changes can still affect models; therefore proxy/diagnostic stability is required, not optional.
- Dataset / split / task: ISIC 2018 `smoke32` first, then `pilot512` minimum
- Compared systems:
  - clean
  - vanilla baseline
  - plain mask scaling
  - ours
- Optional if E1 succeeds:
  - `LCDP-search`
- Metrics:
  - fixed-proxy or SkinSAM predicted-mask Jaccard against ground truth
  - fixed-proxy or SkinSAM predicted-mask Dice against ground truth
  - delta Jaccard relative to clean
  - threshold-Jaccard failure rate
  - Jaccard against the clean-image proxy prediction
  - predicted-area drift and centroid shift
- Setup details:
  - start with the CPU-safe deterministic color-contrast proxy in `scripts/eval_lesion_proxy.py`
  - upgrade to a fixed public pretrained lesion segmenter only if dependency/model download cost is acceptable
  - no segmenter or proxy retraining
- Success criterion:
  - selected lesion-aware operating point causes smaller proxy degradation than vanilla
  - if `ours` is worse than plain mask scaling, do not claim texture redistribution as clinically safer
- Failure interpretation:
  - medical-fidelity support remains image-space only, or the paper pivots to a benchmark/failure-analysis framing
- Table / figure target:
  - `Table 3`: lesion-analysis proxy preservation
- Priority: MUST-RUN

### Block 6: Decode-Gated Lesion/JND Search

- Claim tested: C6
- Why this block exists: the completed redistribution gate did not separate from plain mask scaling, and Claude warned that LCDP is only viable if it demonstrates structured feasible-set value.
- Dataset / split / task: ISIC 2018 `smoke2`/`smoke8` first, then `smoke32` if the smoke result is nontrivial
- Compared systems:
  - vanilla `TrustMark`
  - plain mask scaling
  - current texture-guided redistribution
  - `LCDP-search`
- Metrics:
  - clean decode match
  - JPEG-70 decode match
  - original lesion ROI MSE
  - boundary-ring MSE
  - full protected-ROI MSE
  - background MSE
  - ROI energy fraction
  - accepted-candidate rate
  - lesion-proxy drift when joined with Block 4
- Setup details:
  - bounded black-box candidate search only; no gradient through `TrustMark`
  - hard decode gate on clean plus JPEG-70 for the first pass
  - explicitly sweep guard-ring protection maps, e.g. `--roi-dilation-iters {8,16,24}` and `--roi-blur-sigma {3,4,5}` on small splits before scaling
  - guard-ring search tests the hypothesis that proxy/Jaccard drift is caused by small residuals landing on lesion boundaries, color-threshold frontiers, or diagnostically relevant edge textures
  - the active `T042` guard-ring implementation also sweeps `safe_bg_threshold` and `boundary_gain`, so background compensation can be pushed farther away from the lesion boundary instead of merely lowering average ROI MSE
  - write all candidate rows to `candidate_metrics.csv`
  - ablation must separate binary mask, soft mask, texture/JND map, decode gate, background compensation, and residual cap because 2025 WAM/MaskWM/SEAL make generic localized or mask-aware watermarking insufficient as a standalone novelty claim
- Success criterion:
  - `LCDP-search` contributes at least one non-dominated point over plain mask scaling at matched clean/JPEG decode
  - and proxy-aware `LCDP-search` does not worsen lesion-proxy drift at matched decode without unacceptable background distortion
- Failure interpretation:
  - if `LCDP-search` improves image-space metrics but worsens proxy drift, the method paper should become a medical ROI robustness-fidelity benchmark and failure analysis unless proxy-aware selection fixes the drift
  - the proxy-aware `smoke32` gate fixed the deterministic proxy drift in pilot form, so the next failure criterion moves to scale-up: if the effect disappears with confidence intervals, broader attacks, or a learned fixed segmenter, pivot to analysis
- Priority: P0 before expanding beyond `smoke32`

### Block 7: Paper-Ready Ablations, Cost, And Visualization

- Claim tested: C1, C2, C4, C6
- Why this block exists: BIBM reviewers need evidence that the method is not just a tuned threshold search and that it is practically deployable.
- Dataset / split / task: completed `smoke32` first, then a larger split on 232 GPU if the scale-up gate remains positive
- Compared systems:
  - vanilla `TrustMark`
  - plain mask scaling
  - decode-only `LCDP-search`
  - proxy-aware `LCDP-search`
  - second post-hoc backbone if `T025` is implemented
- Component ablations:
  - binary lesion mask only
  - soft lesion mask
  - texture/JND map
  - decode gate only
  - proxy gate only
  - decode + proxy gate
  - background compensation on/off
  - residual cap on/off
- Parameter ablations:
  - proxy max Jaccard drop `{0.001, 0.002, 0.005, 0.01}`
  - JPEG gate severity `{90, 80, 70, 60, 50}` if runtime allows
  - candidate search size / threshold grid size
  - residual cap and background gain
- Time/memory overhead:
  - seconds/image
  - peak GPU memory
  - peak CPU RSS
  - TrustMark encode/decode time
  - proxy evaluation time
  - attack evaluation time
- Invisibility:
  - PSNR/SSIM and optional LPIPS
  - residual heatmaps
  - ROI/background residual histograms
  - lesion-boundary zooms
- Grad-CAM-style attention visualization:
  - only use a fixed public classifier/segmenter or cheap pretrained model
  - show watermarked/adversarial sample, grayscale CAM, overlay CAM, original grayscale CAM, and original overlay CAM
  - include multiple architectures only if already available or cheap; otherwise record as future work
- Success criterion:
  - proxy-aware LCDP maintains proxy drift near plain mask scaling while improving ROI/decode on the same split
  - overhead is bounded and explainable
  - figures visually support invisibility and lesion-region stability
- Failure interpretation:
  - if Grad-CAM is not feasible, keep it out of the main claim rather than fabricating an attention proxy
  - if overhead is large, frame the method as offline provenance control rather than real-time deployment
- Current implementation status:
  - `scripts/build_scaleup_package.py` now builds this block from any `eval_lcdp_search.py` output directory
  - completed `smoke32` package: `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/`
  - the `smoke32` package now includes a `scaleup_manifest.json`, residual ROI/background histograms, lesion-boundary zoom panels, and a runtime/memory markdown placeholder in addition to the original Pareto, robustness, heatmap, boxplot, and residual-grid artifacts
  - completed `validation100` package: `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/`
  - the completed `232` run used JPEG-70 as the hard gate and reports JPEG-90/80/60/50, blur, resize, crop, and noise for robustness curves
  - validation100 result: `lcdp_proxy_drop_0.005` versus `plain_mask_scaling` gives paired JPEG70 decode `+0.20` CI `[+0.13,+0.29]`, clean decode `+0.00` CI `[-0.04,+0.04]`, ROI MSE `-0.045` CI `[-0.075,-0.014]`, but BG MSE `+0.237`, PSNR `-0.703`, clean-proxy Jaccard `-0.00338`, and Jaccard-drop `+0.00060`
  - validation100 boundary result: `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_validation100/` shows `lcdp_clean_jpeg70_balanced` at clean/JPEG70 `0.97/0.80`, ROI MSE `0.2234`, and PSNR `51.5181`, but this post-hoc strategy needs proxy audit before becoming medical-proxy evidence

### Block 8: TrustMark Benchmark Generalization Check

- Claim tested: whether the method is a medical-only post-hoc adaptation or a broader content-aware watermark controller.
- Why this block exists: the positive ISIC `smoke32` proxy-aware LCDP result raises the possibility of a stronger CVPR/ICCV-style story, but that cannot be claimed from medical lesion masks alone.
- Execution directive:
  - run on `232`
  - do not interrupt the active `validation100` scale-up
  - prepare code/data first, then queue or wait for 232 GPU availability
- Dataset / split / task:
  - CLIC or CLIC-like validation subset
  - DIV2K validation subset
  - MetFace or another face/image benchmark used or cited around TrustMark
  - start with `N=32` per dataset, scale to `N=100` on at least two datasets only if the first result is positive
- Compared systems:
  - vanilla `TrustMark`
  - uniform weakening
  - plain importance-map scaling
  - decode-gated LCDP
  - proxy/importance-aware LCDP
- Generic importance maps:
  - face/skin map for face images if a cheap fixed detector is available
  - deterministic saliency/edge/JND map for natural images
  - center/objectness fallback only if no better no-training map is available, labeled as weak
- Metrics:
  - clean decode exact match
  - JPEG-70 decode exact match
  - bit accuracy if exact match is brittle
  - PSNR / SSIM
  - important-region MSE
  - background MSE
  - important-region residual energy fraction
  - runtime seconds/image and peak GPU memory
  - candidate count and accepted-candidate rate
- Success criterion:
  - proxy-aware LCDP improves the decode/important-region-distortion trade-off over plain importance-map scaling on at least two non-medical datasets
  - confidence intervals support the effect after scale-up
  - the claim remains content-aware post-hoc control, not generic superiority over TrustMark
- Failure interpretation:
  - if gains disappear without lesion masks, retain the BIBM medical framing and treat the generic benchmark as appendix/future-work evidence
- Target artifact:
  - `TRUSTMARK_BENCHMARK_GENERALIZATION_RESULTS.md`
  - `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/`
- Current implementation status:
  - `scripts/eval_trustmark_benchmark_generalization.py` implements the generic evaluator using deterministic no-training importance maps and the same frozen TrustMark/LCDP residual-control machinery
  - `scripts/prepare_trustmark_benchmark_data.py` stages generic benchmark manifests under `/data/wyt/datasets/medtrace-aris`
  - DIV2K validation HR `N=32` is staged locally and on `232`
  - a CPU-only code smoke ran on bundled TrustMark example images and wrote CSV/JSON/plots under `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/code_smoke_trustmark_examples/`; this is not benchmark evidence
  - the DIV2K `N=32` GPU command completed on `232` and was synced locally to `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/`
  - DIV2K32 interpretation: negative for a generic TrustMark-benchmark claim because vanilla keeps clean/JPEG70 decode `1.0/0.9062`, while LCDP/importance-aware variants reduce important-region MSE at the cost of much lower JPEG70 decode
  - CLIC and MetFace staging remain explicit blockers; do not scale generic checks unless there is a concrete reason to revisit the negative DIV2K signal

### Block 5: Synthetic Scope Check

- Claim tested: C5
- Why this block exists: the project explicitly targets AI-generated medical images
- Dataset / split / task: `synth25` or the nearest public synthetic lesion subset
- Compared systems:
  - vanilla `TrustMark`
  - ours
- Metrics:
  - clean decode success
  - attacked decode success
  - global PSNR / SSIM / LPIPS
  - optional pseudo-mask drift if reliable synthetic masks are available
- Setup details:
  - synthetic dataset only; no generator training
  - this block is intentionally bounded in size
- Success criterion:
  - the synthetic subset shows no catastrophic transfer failure relative to the real-image pilot
- Failure interpretation:
  - claims must be narrowed from generated-image framing
- Table / figure target:
  - `Table 4`: synthetic scope check
- Priority: MUST-RUN for title-level support

## Run Order And Milestones

| Milestone | Goal | Runs | Decision Gate | Cost | Risk |
|---|---|---|---|---|---|
| M0 | Environment + smoke test | 1-3 images | Can encode/decode end-to-end | Low | dependency/model download issues |
| M1 | Dataset ingestion + mask metrics | 32 images | Are ROI metrics correct | Low | alignment bugs |
| M2 | Main pilot comparison | 512 images minimum | Is ROI improvement visible without decode collapse | Low-Medium | method too weak |
| M3 | Robustness + remover laundering | 32 then 512 images x attacks | Is traceability still practical | Medium | robustness regression |
| M4 | Lesion-analysis proxy | existing validation subset first, then 512 images minimum | Is BIBM fit defensible | Medium | segmenter integration |
| M5 | Synthetic scope check | 20-50 images | Can we keep the generated-image framing | Medium | synthetic data access |
| M6 | Decode-gated lesion/JND search | `smoke2`/`smoke8`, then `smoke32` | Does LCDP separate from plain mask scaling | Low-Medium | rebranded search / no non-dominated points |
| M7 | Second-backbone sanity | `invisible-watermark` DWT-DCT-SVD on `smoke8` | Is proxy drift obviously TrustMark-specific | Low | classical backbone not competitive enough for main claims |
| M8 | Proxy-aware scale-up package | `smoke32` package, then `validation100` on 232 | Do bootstrap intervals, runtime telemetry, invisibility panels, and broader attacks preserve the proxy-aware LCDP signal | Medium | CI includes zero or robustness collapses under report attacks |
| M9 | TrustMark benchmark generalization | CLIC/DIV2K/MetFace-style `N=32`, then `N=100` if positive | Does the controller generalize beyond medical lesion masks | Medium | generic importance maps are weak or gains disappear |

## Compute And Data Budget

- total estimated GPU-hours for the first pilot: very low
- CPU feasibility: yes for initial tests; GPU only if `TrustMark` or the segmenter benefits materially
- data preparation:
  - download ISIC images and masks
  - build deterministic splits
  - retrieve a bounded synthetic subset
- biggest bottleneck:
  - proving biomedical proxy preservation after the redistribution claim was demoted

## Risks And Mitigations

- Risk: `TrustMark` model download or dependency resolution fails
- Mitigation: temporarily fall back to `invisible-watermark` so the ROI-aware evaluation path still exists

- Risk: ROIs are too central and background compensation is insufficient
- Mitigation: bounded parameter search plus explicit failure-case reporting

- Risk: BIBM reviewers may see the paper as too multimedia-oriented
- Mitigation: keep lesion-preservation and lesion-analysis proxy metrics central

- Risk: novelty is seen as only masked residual scaling
- Mitigation: include direct controls against uniform weakening, plain mask scaling, and gradient-weighted attenuation

- Risk: decode-gated lesion/JND search looks like rebranded parameter search
- Mitigation: keep the candidate set bounded and explicit, require non-dominated points over plain mask scaling, and pivot to analysis if that gate fails

## Final Checklist

- [x] Main paper tables are conceptually covered
- [x] Novelty is isolated
- [x] Simplicity is defended
- [x] Generator retraining is explicitly avoided
- [x] Must-run versus nice-to-have runs are separated
- [x] Attack severities are explicit
- [x] 2025 literature now motivates extra ablations, robustness curves, heatmaps, box/violin plots, residual maps, and removal/editing stress tests
