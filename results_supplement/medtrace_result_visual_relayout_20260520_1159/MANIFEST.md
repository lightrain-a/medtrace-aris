# MedTrace Result Visual Relayout Manifest

- Created: `2026-05-20T11:59:16`
- Reran main experiments: `no`
- Modified `main.tex`: `no`

## Inputs

- ISIC500 v3 result directory: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60`
- Kvasir-SEG external modality result directory: `results_supplement/medtrace_kvasir_external_modality_20260519_0748`
- Kvasir-SEG DWT/DWT+Mask result directory reused from prior completed baseline run: `/data/wyt/datasets/medtrace-aris/eval/kvasir_dwt_baseline_20260519_1046_kvasir1000`
- ISIC input files: `summary.json`, `table1_watermark_quality.csv`, `table1_main_baselines.csv`, `table2_region_distortion.csv`, `table3_heldout_robustness.csv`, `table6_candidate_selection.csv`, `table7_jpeg50_gate_tradeoff.csv`, `per_variant_metrics.csv`, `candidate_metrics.csv`
- Kvasir input files: `summary.json`, `table_kvasir_external_modality.csv`, `table_kvasir_candidate_selection.csv`, `source_copies/per_variant_metrics.csv`, `source_copies/candidate_metrics.csv`, plus Kvasir DWT shard `per_variant_metrics.csv`

## Global Visual Style

- Matplotlib only; seaborn was not used.
- Font rcParams set to `Times New Roman`.
- Background is white or very light gray; grid lines use lightweight gray.
- Figures have no plot-level title.
- PDF and PNG were exported with `bbox_inches="tight"`; PNG dpi is `220`.

## Palette

- Warning / arrow / infeasible: `#D62828`
- Light blue auxiliary: `#8ECAE6`
- Light gray background: `#F7F7F7`
- Ours highlight shade: `#EAF4F8`

## Method Colors

- Vanilla TrustMark: `#6C757D`
- Naive Mask: `#F4A261`
- DWT-DCT-SVD: `#8C6D1F`
- DWT-DCT-SVD+Mask: `#CC8B00`
- MedTrace: `#2A9D8F`
- MedTrace-J50: `#1F4E79`

## Dataset Encodings

- ISIC500: circle marker or solid fill.
- Kvasir-SEG: square marker or hatch pattern.

## Figure Recommendations

- Recommended for main paper: `fig_residual_heatmap`, `fig_tradeoff_scatter`, `fig_cross_dataset_region_reduction`.
- Optional / backup: `fig_candidate_distribution_multidataset`.
- Supplement only: `supp_robustness_heatmap`.
- `supp_robustness_heatmap` is for supplementary robustness inspection only and should not be used as the main paper figure.

## Claim Boundary

- No clinical safety claim was added.
- No diagnosis preservation claim was added.
- No all-attack robustness claim was added.
- No universal cross-modality robustness claim was added.
- This package only refreshes visual assets and clean figure data; it does not edit paper text.

## Generated Figures

- `paper_assets/figures/fig_residual_heatmap.pdf`
- `paper_assets/figures/fig_residual_heatmap.png`
- `paper_assets/figures/fig_tradeoff_scatter.pdf`
- `paper_assets/figures/fig_tradeoff_scatter.png`
- `paper_assets/figures/fig_cross_dataset_region_reduction.pdf`
- `paper_assets/figures/fig_cross_dataset_region_reduction.png`
- `paper_assets/figures/fig_candidate_distribution_multidataset.pdf`
- `paper_assets/figures/fig_candidate_distribution_multidataset.png`
- `paper_assets/figures/supp_robustness_heatmap.pdf`
- `paper_assets/figures/supp_robustness_heatmap.png`
