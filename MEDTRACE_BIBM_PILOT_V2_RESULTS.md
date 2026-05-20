# MedTrace BIBM Pilot v2 Results

- Timestamp: `2026-05-14 11:26 +08:00`
- Scope: ISIC validation100 pilot v2 plus Cancer-Net SCa-Synth synth25 case study.
- Default method: `full_medtrace` with clean + JPEG70 decode gate.
- Trade-off ablation: `full_medtrace_jpeg50_gate` with clean + JPEG70 + JPEG50 decode gate.
- Added traditional baselines: `dwt_dct_svd` and `dwt_dct_svd_mask_adaptation` using pip package `blind-watermark`.
- Claim boundary: these results support protected-region distortion / robustness trade-off analysis only. They do not support diagnosis-preserving or clinical-safety claims.

## Artifacts

| Bundle | Local path | Remote source |
|---|---|---|
| ISIC validation100 pilot v2 | `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/` | `60:/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/` |
| synth25 pilot v2 | `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_synth25_pilot_v2_baselines_q_bch5_60/` | `60:/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_synth25_pilot_v2_baselines_q_bch5_60/` |

Required result files exist and are non-empty in both bundles:

- `per_variant_metrics.csv`
- `candidate_metrics.csv`
- `summary.json`
- `table1_main_baselines.csv`
- `table6_candidate_selection.csv`
- `table7_jpeg50_gate_tradeoff.csv`

## ISIC Validation100

`num_images = 100`, real ISIC lesion masks are available. All default Full MedTrace candidates obey the clean + JPEG70 gate; JPEG50 is held-out unless using the explicit JPEG50-gate ablation.

### Main Baselines

| Method | Clean EDR | JPEG70 EDR | JPEG50 EDR | BER | PSNR | SSIM | ROI MSE | Boundary MSE | PDR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Vanilla TrustMark | 1.00 | 1.00 | 0.97 | 0.00 | 45.686 | 0.9960 | 3.311 | 2.383 | 0.371 |
| DWT-DCT-SVD | 1.00 | 1.00 | 0.86 | 0.00 | 37.262 | 0.9344 | 11.946 | 11.794 | 0.286 |
| DWT-DCT-SVD + Mask Adaptation | 1.00 | 1.00 | 0.76 | 0.00 | 38.871 | 0.9502 | 1.228 | 2.472 | 0.134 |
| Naive Mask Adaptation | 1.00 | 1.00 | 0.70 | 0.00 | 46.558 | 0.9968 | 1.488 | 1.463 | 0.299 |
| Full MedTrace | 1.00 | 1.00 | 0.60 | 0.00 | 46.612 | 0.9968 | 1.356 | 1.374 | 0.294 |
| Full MedTrace JPEG50 Gate | 1.00 | 1.00 | 1.00 | 0.00 | 46.406 | 0.9967 | 1.460 | 1.424 | 0.298 |

Interpretation:

- Full MedTrace keeps clean/JPEG70 exact recovery at `1.00/1.00` while reducing ROI MSE from Vanilla TrustMark `3.311` to `1.356`.
- Compared with Naive Mask Adaptation, Full MedTrace has slightly lower ROI MSE (`1.356` vs `1.488`) and boundary MSE (`1.374` vs `1.463`) at the same clean/JPEG70 EDR.
- Full MedTrace JPEG50 Gate restores JPEG50 EDR from `0.60` to `1.00`, with a modest ROI MSE increase (`1.356` to `1.460`) and PSNR decrease (`46.612` to `46.406`). This is the expected robustness/protected-distortion trade-off.
- DWT-DCT-SVD is much more visibly/distortively invasive than TrustMark/MedTrace in this setup. Its mask-adapted variant sharply reduces ROI MSE but loses JPEG50 robustness relative to unadapted DWT.

### Candidate Selection

Default Full MedTrace:

- Candidate distribution: `naive_mask_adaptation=58`, `energy_redistribution=10`, `boundary_aware=16`, `lcdp_safe_bg=11`, `lcdp_cap=5`.
- `full_medtrace_infeasible_rate = 0.0`
- `full_medtrace_safe_candidate_used_rate = 0.58`
- `full_medtrace_avg_num_candidates_pass_gate = 44.33`

JPEG50-gated Full MedTrace:

- Candidate distribution: `naive_mask_adaptation=53`, `lcdp_safe_bg=19`, `energy_redistribution=10`, `boundary_aware=13`, `lcdp_texture=1`, `lcdp_cap=4`.
- `full_medtrace_jpeg50_gate_infeasible_rate = 0.0`
- `full_medtrace_jpeg50_gate_safe_candidate_used_rate = 0.53`
- `full_medtrace_jpeg50_gate_avg_num_candidates_pass_gate = 44.33`
- `avg_num_candidates_pass_jpeg50_gate = 41.62`

This means the selector is not only falling back to the naive candidate: 42% of default Full MedTrace selections are non-naive candidates, and all selected candidates pass the hard gate.

## Synth25 Case Study

`num_images = 25`, generated/synthetic dermoscopy images. Mask metadata is proxy/pseudo, so ROI/Boundary/PDR should be treated as case-study diagnostics, not clinical lesion-mask evidence.

### Main Baselines

| Method | Clean EDR | JPEG70 EDR | JPEG50 EDR | BER | PSNR | SSIM | ROI MSE | Boundary MSE | PDR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Vanilla TrustMark | 1.00 | 0.92 | 0.92 | 0.00 | 47.115 | 0.9961 | 2.224 | 1.509 | 0.411 |
| DWT-DCT-SVD | 1.00 | 1.00 | 0.88 | 0.00 | 36.614 | 0.9185 | 13.875 | 13.911 | 0.338 |
| DWT-DCT-SVD + Mask Adaptation | 1.00 | 0.96 | 0.72 | 0.00 | 38.611 | 0.9422 | 1.502 | 2.673 | 0.173 |
| Naive Mask Adaptation | 0.84 | 0.84 | 0.56 | 0.16 | 47.911 | 0.9969 | 1.038 | 0.934 | 0.319 |
| Full MedTrace | 0.92 | 0.92 | 0.48 | 0.08 | 48.037 | 0.9969 | 0.991 | 0.869 | 0.312 |
| Full MedTrace JPEG50 Gate | 0.92 | 0.92 | 0.92 | 0.08 | 47.764 | 0.9969 | 1.094 | 0.978 | 0.318 |

Interpretation:

- Default Full MedTrace has lower proxy ROI and boundary distortion than Vanilla TrustMark, but `infeasible_rate = 0.08`; infeasible samples count as decode failures and their distortion metrics are excluded as NaN.
- JPEG50-gated Full MedTrace improves JPEG50 EDR from `0.48` to `0.92`, with ROI MSE increasing from `0.991` to `1.094`.
- Synth25 supports generated-image scope and trade-off behavior only. Because the masks are proxy/pseudo, do not use these ROI metrics as clinical preservation evidence.

### Candidate Selection

Default Full MedTrace:

- Candidate distribution: `naive_mask_adaptation=12`, `lcdp_safe_bg=5`, `boundary_aware=3`, `vanilla=2`, `lcdp_cap=1`, `none=2`.
- `full_medtrace_infeasible_rate = 0.08`
- `full_medtrace_safe_candidate_used_rate = 0.48`
- `full_medtrace_avg_num_candidates_pass_gate = 38.44`

JPEG50-gated Full MedTrace:

- Candidate distribution: `naive_mask_adaptation=11`, `boundary_aware=3`, `lcdp_safe_bg=4`, `lcdp_cap=2`, `vanilla=2`, `energy_redistribution=1`, `none=2`.
- `full_medtrace_jpeg50_gate_infeasible_rate = 0.08`
- `full_medtrace_jpeg50_gate_safe_candidate_used_rate = 0.44`
- `avg_num_candidates_pass_jpeg50_gate = 34.96`

## Held-Out Robustness Notes

On ISIC validation100:

- Vanilla TrustMark remains strongest on JPEG50 among non-JPEG50-gated methods (`0.97`).
- Full MedTrace is intentionally optimized for clean + JPEG70 gate and protected-region distortion, not JPEG50; its JPEG50 EDR is `0.60`.
- Full MedTrace JPEG50 Gate reaches JPEG50 EDR `1.00`, confirming that the stricter gate can buy robustness at a measured protected-region cost.
- Rotation ±5 remains a failure mode for all current variants (`0.0` EDR), so no rotation robustness claim should be made.
- Histogram equalization remains weak for all methods, especially adapted methods.

## Acceptance Checks

- Local `python -m compileall src scripts`: passed.
- Local script `--help` checks: passed.
- Local one-image smoke: passed.
- Remote one-image smoke on `60`: passed.
- Remote ISIC validation100 v2: complete, merged, synced locally.
- Remote synth25 v2: complete, synced locally.
- `60` final process check: no active MedTrace tmux sessions or Python processes; GPUs idle.
- ARIS autopilot state remains paused.

## Paper-Facing Takeaway

The v2 pilot gives a cleaner BIBM comparison package:

- TrustMark is the strong frozen backbone.
- DWT-DCT-SVD is a weak traditional baseline and confirms that simple traditional watermarking is not competitive on image quality.
- Mask-adapted DWT shows the same general trade-off pattern: protected-region distortion can be reduced, but robustness may drop.
- Full MedTrace improves protected-region distortion under the predefined clean + JPEG70 deployment gate.
- Full MedTrace JPEG50 Gate demonstrates that robustness can be increased by tightening the gate, at a small cost in ROI/boundary distortion.

Safe claim:

> MedTrace provides a decode-constrained, training-free adaptation layer for frozen watermark backbones that exposes a controllable trade-off between protected-region distortion and watermark robustness in medical-image provenance settings.

Unsafe claims to avoid:

- Do not claim clinical safety.
- Do not claim diagnosis preservation.
- Do not claim all-attack robustness.
- Do not claim DWT-DCT-SVD is a strong baseline.
