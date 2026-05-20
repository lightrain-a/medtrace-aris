# MedTrace Supportive Experiments Manifest

- Created: `2026-05-20T12:10:58`
- Reran experiments or sweeps: `no`
- Modified `main.tex`: `no`

## Inputs

- ISIC500 v3 result directory: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60`
- Kvasir-SEG external modality result directory: `results_supplement/medtrace_kvasir_external_modality_20260519_0748`
- Kvasir DWT/DWT+Mask directory reused only for table CSV continuity: `/data/wyt/datasets/medtrace-aris/eval/kvasir_dwt_baseline_20260519_1046_kvasir1000`

## Figure Provenance

- `fig_per_image_region_improvement`: computed from existing ISIC500 and Kvasir-SEG `per_variant_metrics.csv`.
- `fig_gate_operating_curve`: computed from existing ISIC500 and Kvasir-SEG `candidate_metrics.csv`; no sweep was rerun.
- `fig_residual_localization_profile`: computed from existing ISIC500 audit clean/mask/watermarked images. Kvasir residual-map profile available: `false`.
- `fig_selector_gain_over_naive`: computed from existing ISIC500 and Kvasir-SEG `per_variant_metrics.csv`.
- `table_main_restructured` and `table_secondary_pdr`: computed from existing result CSVs only.

## Per-Image Improvement Summary

- ISIC500 / MedTrace: ROI median `50.08%`, Boundary median `32.40%`, ROI-improved fraction `0.988`, Boundary-improved fraction `0.950`.
- ISIC500 / MedTrace-J50: ROI median `47.70%`, Boundary median `28.96%`, ROI-improved fraction `0.984`, Boundary-improved fraction `0.946`.
- Kvasir-SEG / MedTrace: ROI median `80.21%`, Boundary median `61.64%`, ROI-improved fraction `1.000`, Boundary-improved fraction `0.997`.
- Kvasir-SEG / MedTrace-J50: ROI median `79.09%`, Boundary median `58.61%`, ROI-improved fraction `0.999`, Boundary-improved fraction `0.989`.

## Figure Recommendations

- Recommended for main paper: `fig_per_image_region_improvement`, `fig_gate_operating_curve`, `fig_residual_localization_profile`.
- Optional main/back-up figure: `fig_selector_gain_over_naive`.
- Not generated: full held-out robustness heatmap.

## Claim Boundary

- No clinical safety claim was added.
- No diagnosis preservation claim was added.
- No all-attack robustness claim was added.
- No universal cross-modality robustness claim was added.
- Held-out robustness weaknesses are intentionally not promoted as a main-paper figure here.

## Visual Style

- Matplotlib only; no seaborn.
- Times New Roman rcParams, large/bold labels, no plot titles, lightweight gray grid.
- Medical blue-green palette: Vanilla `#6C757D`, Naive `#F4A261`, DWT `#8C6D1F`, DWT+Mask `#CC8B00`, MedTrace `#2A9D8F`, MedTrace-J50 `#1F4E79`, warning/arrow `#D62828`, auxiliary `#8ECAE6`, background `#F7F7F7`.
