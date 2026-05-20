# MedTrace BIBM Pilot Results

**Date**: 2026-05-14  
**Protocol**: TrustMark `Q + BCH_5`, shared payload, shared decoder, clean + JPEG70 exact recovery as selection gate  
**Status**: Pilot complete. This is not an official/final BIBM main result.

## Executive Summary

The corrected MedTrace pilot verifies the intended code semantics: `full_medtrace` selects only candidates that pass both clean exact recovery and JPEG70 exact recovery. `naive_mask_adaptation` is included as a gated safe candidate inside the candidate pool, not as an ungated fallback.

On ISIC validation100 pilot, `full_medtrace` preserves clean/JPEG70 exact recovery at `1.00 / 1.00`, reduces ROI and boundary distortion relative to both vanilla TrustMark and naive mask adaptation, and has `0.0` infeasible rate. The trade-off is weaker held-out robustness at JPEG50 and some other attacks compared with vanilla TrustMark.

## Artifacts

| Artifact | Path |
|---|---|
| ISIC pilot output | `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/` |
| Synth25 pilot output | `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_synth25_pilot_q_bch5_60/` |
| Main runner | `scripts/eval_medtrace_bibm.py` |
| Summarizer | `scripts/summarize_medtrace_bibm.py` |
| 60 chain launcher | `scripts/run_medtrace_bibm_60_chain.sh` |

## ISIC Validation100 Pilot

Dataset: ISIC validation100 with real lesion masks.  
Selection gate: clean exact recovery + JPEG70 exact recovery.  
Held-out attacks: JPEG90, JPEG50, resize50, blur1, noise4, crop95, rotation +/-5, contrast110, histogram equalization.

### Main Metrics

| Method | Clean EDR | JPEG70 EDR | JPEG50 EDR | ROI MSE | Boundary MSE | PDR | PSNR |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vanilla TrustMark | 1.00 | 1.00 | 0.97 | 3.3109 | 2.3828 | 0.3714 | 45.6855 |
| Naive mask adaptation | 1.00 | 1.00 | 0.70 | 1.4879 | 1.4633 | 0.2989 | 46.5584 |
| LCDP w/o decode gate | 0.27 | 0.27 | 0.23 | 0.4966 | 0.6865 | 0.2230 | 48.1152 |
| LCDP w/o boundary | 1.00 | 1.00 | 0.66 | 1.3937 | 1.4209 | 0.2923 | 46.3782 |
| Full MedTrace | 1.00 | 1.00 | 0.60 | 1.3561 | 1.3744 | 0.2940 | 46.6117 |

### Candidate Selection Accounting

`full_medtrace_infeasible_rate = 0.00`  
`full_medtrace_safe_candidate_used_rate = 0.58`  
`full_medtrace_avg_num_candidates_pass_gate = 44.33`

| Candidate Type | Generated | Gate Pass | Selected | Selected Ratio | ROI MSE Mean | Boundary MSE Mean | PDR Mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| naive_mask_adaptation | 1000 | 529 | 58 | 0.58 | 1.3591 | 1.3910 | 0.2735 |
| boundary_aware | 1000 | 557 | 16 | 0.16 | 1.3975 | 1.6777 | 0.2718 |
| lcdp_safe_bg | 1200 | 1078 | 11 | 0.11 | 2.6001 | 1.8702 | 0.3457 |
| energy_redistribution | 2000 | 1065 | 10 | 0.10 | 1.4021 | 1.5663 | 0.2268 |
| lcdp_cap | 600 | 552 | 5 | 0.05 | 2.6759 | 2.1875 | 0.3457 |
| lcdp_texture | 600 | 552 | 0 | 0.00 | 2.6764 | 2.1901 | 0.3457 |
| vanilla | 100 | 100 | 0 | 0.00 | 3.3109 | 2.3828 | 0.3714 |

Interpretation: Full MedTrace does not reduce to naive only. It selects naive in 58% of samples and non-naive candidates in 42% of samples.

### Held-Out Robustness

| Method | JPEG90 | JPEG70 | JPEG50 | Blur | Noise | Resize50 | Crop95 | Contrast | HistEq | Rot +/-5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Vanilla TrustMark | 1.00 | 1.00 | 0.97 | 1.00 | 1.00 | 1.00 | 1.00 | 0.98 | 0.68 | 0.00 |
| Naive mask adaptation | 0.95 | 1.00 | 0.70 | 1.00 | 0.97 | 1.00 | 0.98 | 0.96 | 0.30 | 0.00 |
| Full MedTrace | 0.92 | 1.00 | 0.60 | 0.99 | 0.94 | 0.97 | 0.98 | 0.93 | 0.25 | 0.00 |

Interpretation: Full MedTrace improves protected-region distortion while matching the predefined clean/JPEG70 gate. It does not improve broad held-out robustness over vanilla TrustMark. JPEG50, histogram equalization, and rotation should be presented as limitations/trade-offs.

## Synth25 Generated-Image Pilot

Dataset: Cancer-Net SCa-Synth `synth25`.  
Mask status: generated/synthetic images with deterministic proxy masks, not real clinical lesion masks.  
Use: generated-image scope check only.

### Main Metrics

| Method | Clean EDR | JPEG70 EDR | JPEG50 EDR | ROI/Pseudo-ROI MSE | Boundary MSE | PDR | PSNR |
|---|---:|---:|---:|---:|---:|---:|---:|
| Vanilla TrustMark | 1.00 | 0.92 | 0.92 | 2.2238 | 1.5094 | 0.4112 | 47.1153 |
| Naive mask adaptation | 0.84 | 0.84 | 0.56 | 1.0384 | 0.9335 | 0.3188 | 47.9110 |
| Full MedTrace | 0.92 | 0.92 | 0.48 | 0.9906 | 0.8688 | 0.3125 | 48.0373 |

### Candidate Selection Accounting

`full_medtrace_infeasible_rate = 0.08`  
`full_medtrace_safe_candidate_used_rate = 0.48`  
`full_medtrace_avg_num_candidates_pass_gate = 38.44`

| Candidate Type | Generated | Gate Pass | Selected | Selected Ratio |
|---|---:|---:|---:|---:|
| naive_mask_adaptation | 250 | 107 | 12 | 0.48 |
| lcdp_safe_bg | 300 | 241 | 5 | 0.20 |
| boundary_aware | 250 | 122 | 3 | 0.12 |
| vanilla | 25 | 23 | 2 | 0.08 |
| lcdp_cap | 150 | 123 | 1 | 0.04 |
| none | 0 | 0 | 2 | 0.08 |

Interpretation: Synth25 supports that the pipeline runs on generated dermoscopy images. Because masks are proxy/pseudo masks, do not use this as clinical lesion-preservation evidence.

## Claim Boundary

Supported by this pilot:

- MedTrace is a training-free post-hoc adaptation layer over frozen TrustMark.
- Full MedTrace enforces clean+JPEG70 exact recovery as a hard gate.
- On ISIC validation100 pilot, Full MedTrace lowers ROI MSE, boundary MSE, and PDR versus vanilla TrustMark and naive mask adaptation while matching clean/JPEG70 exact recovery.
- Candidate accounting shows Full MedTrace is not simply always selecting naive mask adaptation.

Not supported:

- Do not claim improved broad robustness over vanilla TrustMark.
- Do not claim clinical safety.
- Do not claim diagnosis preservation.
- Do not claim final BIBM-scale evidence from validation100 alone.
- Do not treat Synth25 pseudo-mask ROI metrics as real lesion-mask evidence.

## Suggested Paper Wording

Safe wording:

> MedTrace is a training-free, post-hoc medical adaptation layer over a frozen robust watermarking backbone. In an ISIC validation100 pilot under TrustMark Q+BCH5, MedTrace preserves clean and JPEG70 exact recovery while reducing protected-region and boundary distortion relative to vanilla TrustMark and a naive mask-adaptation candidate. Held-out attacks reveal a robustness trade-off, especially under JPEG50, histogram equalization, and rotation.

Avoid:

> MedTrace improves TrustMark robustness.

> MedTrace guarantees diagnosis preservation.

> MedTrace is clinically safe.

> Validation100 is the final BIBM main result.

## Next Steps

1. Treat this as a clean pilot result and use it to refine paper tables/figures.
2. If time allows, scale to a larger ISIC/HAM10000 split.
3. Add one extra medical dataset or a stronger generated-CXR case study.
4. Add downstream diagnostic consistency metrics before using any “diagnosis-preserving” language.
