# MedTrace BIBM v3 ISIC500 Results

- Timestamp: `2026-05-14 15:43 +08:00`
- Scope: formal ISIC500 scale-up with fixed six-method comparison.
- Output: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/`
- Remote source: `60:/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/`
- Protocol: TrustMark `Q + BCH_5`, shared payload, shared decoder.
- Main method: `full_medtrace`, clean + JPEG70 gate.
- Trade-off ablation: `full_medtrace_jpeg50_gate`, clean + JPEG70 + JPEG50 gate.
- Claim boundary: protected-region distortion / robustness trade-off only. No clinical-safety or diagnosis-preserving claim.

## Completion

ISIC500 v3 completed on `60` using three shard sessions. The merged result contains `num_images = 500` and the required files:

- `summary.json`
- `table1_main_baselines.csv`
- `table2_region_distortion.csv`
- `table3_heldout_robustness.csv`
- `table6_candidate_selection.csv`
- `table7_jpeg50_gate_tradeoff.csv`
- `figure_tradeoff_data.csv`
- `paper_visualizations/residual_samples/residual_visualization_manifest.csv`
- `prediction_consistency/summary.json`

Final 60 check: no MedTrace tmux sessions, no MedTrace Python processes, GPUs idle.

## Main Results

| Method | Clean EDR | JPEG70 EDR | JPEG50 EDR | BER | PSNR | SSIM | ROI MSE | Boundary MSE | PDR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Vanilla TrustMark | 1.000 | 0.986 | 0.982 | 0.000 | 45.432 | 0.9962 | 3.504 | 2.521 | 0.423 |
| DWT-DCT-SVD | 1.000 | 0.996 | 0.854 | 0.000 | 37.158 | 0.9284 | 12.203 | 12.043 | 0.318 |
| DWT-DCT-SVD + Mask Adaptation | 1.000 | 0.992 | 0.810 | 0.000 | 38.889 | 0.9466 | 1.220 | 2.473 | 0.143 |
| Naive Mask Adaptation | 0.970 | 0.970 | 0.644 | 0.030 | 46.458 | 0.9970 | 1.710 | 1.612 | 0.338 |
| Full MedTrace | 0.994 | 0.994 | 0.600 | 0.006 | 46.498 | 0.9970 | 1.656 | 1.533 | 0.342 |
| Full MedTrace JPEG50 Gate | 0.992 | 0.992 | 0.992 | 0.008 | 46.289 | 0.9969 | 1.774 | 1.614 | 0.345 |

Key reading:

- Full MedTrace reduces ROI MSE versus Vanilla TrustMark from `3.504` to `1.656`, and boundary MSE from `2.521` to `1.533`.
- Full MedTrace preserves high clean/JPEG70 recovery at `0.994/0.994`, close to Vanilla TrustMark `1.000/0.986`.
- Full MedTrace improves over Naive Mask Adaptation on clean/JPEG70 EDR (`0.994/0.994` vs `0.970/0.970`) and slightly improves ROI/boundary distortion.
- JPEG50 Gate restores JPEG50 EDR from `0.600` to `0.992`, at the expected cost of higher ROI MSE (`1.656` to `1.774`) and lower PSNR (`46.498` to `46.289`).
- DWT-DCT-SVD + Mask Adaptation has the lowest ROI MSE, but its global image quality is much worse (`PSNR 38.889`, `SSIM 0.9466`, global MSE `8.837`) and JPEG50 EDR is lower than Vanilla TrustMark. It is a useful traditional baseline, not a stronger overall method.

## Candidate Selection

Default Full MedTrace selected:

- `naive_mask_adaptation = 250`
- `lcdp_safe_bg = 100`
- `boundary_aware = 60`
- `energy_redistribution = 58`
- `lcdp_cap = 26`
- `vanilla = 3`
- `none = 3`

Rates:

- `full_medtrace_infeasible_rate = 0.006`
- `full_medtrace_safe_candidate_used_rate = 0.500`
- `full_medtrace_avg_num_candidates_pass_gate = 39.902`

Interpretation:

- The selector is not merely collapsing to naive scaling: 49.4% of images selected non-naive feasible candidates, 50.0% selected the gated safe candidate, and 0.6% had no feasible candidate.
- Infeasible samples are counted as decode failures, and their region-quality metrics are excluded as NaN from distortion means.

## Held-Out Robustness

Full MedTrace is optimized for clean + JPEG70 gate, not all attacks:

- JPEG90/JPEG70/JPEG50 EDR: `0.894 / 0.994 / 0.600`
- Blur / crop / resize EDR: `0.970 / 0.958 / 0.962`
- Rotation ±5 remains unsupported: `0.000 / 0.000`
- Histogram equalization remains weak: `0.188`

JPEG50-gated Full MedTrace trades slightly higher protected-region distortion for stronger robustness:

- JPEG90/JPEG70/JPEG50 EDR: `0.936 / 0.992 / 0.992`
- Blur / crop / resize EDR: `0.982 / 0.982 / 0.980`
- ROI MSE increases from `1.656` to `1.774`.

This directly supports the paper’s trade-off framing.

## Prediction Consistency Audit

Optional lightweight audit output:

- Path: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/prediction_consistency/summary.json`
- Model: ImageNet ResNet18 proxy over six audited residual-visualization samples.
- Scope: prediction consistency stress proxy only, not clinical safety evidence.

Summary:

| Method | n | Top-1 Consistency | Flip Rate | KL Mean |
|---|---:|---:|---:|---:|
| Vanilla TrustMark | 6 | 0.667 | 0.333 | 0.0421 |
| Naive Mask Adaptation | 5 | 0.800 | 0.200 | 0.0300 |
| DWT-DCT-SVD | 6 | 1.000 | 0.000 | 0.1624 |
| DWT-DCT-SVD + Mask Adaptation | 6 | 1.000 | 0.000 | 0.1310 |
| Full MedTrace | 6 | 0.833 | 0.167 | 0.0246 |
| Full MedTrace JPEG50 Gate | 6 | 0.833 | 0.167 | 0.0254 |

This can be mentioned only as a small prediction-consistency audit. Do not turn it into a diagnostic preservation claim.

## Paper-Facing Takeaway

The v3 ISIC500 result preserves the v2 trend at larger scale:

- Full MedTrace provides a better protected-region distortion / clean-JPEG70 recovery trade-off than Vanilla TrustMark and Naive Mask Adaptation.
- The JPEG50-gated ablation demonstrates controllable robustness: JPEG50 robustness can be recovered by tightening the gate, with measured ROI/boundary cost.
- Traditional DWT-DCT-SVD baselines are useful controls but are not competitive overall because their image-quality cost is large.

Safe wording:

> On ISIC500, MedTrace reduces protected-region and boundary distortion while preserving the predefined clean/JPEG70 recovery constraint, and a stricter JPEG50-gated variant exposes a controllable robustness-distortion trade-off.

Avoid:

- Do not claim clinical safety.
- Do not claim diagnosis preservation.
- Do not claim all-attack robustness.
- Do not claim superiority under rotation or histogram equalization.
