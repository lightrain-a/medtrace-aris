# MedTrace Visual Refresh Manifest

- Created: `2026-05-20T10:18:29`
- Kvasir DWT / DWT+Mask completed: `True`
- Kvasir1000 completed: `yes`
- Modified `main.tex`: `no`

## Inputs

- ISIC500 run: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60`
- Kvasir TrustMark-family package: `results_supplement/medtrace_kvasir_external_modality_20260519_0748`
- Kvasir DWT baseline run: `/data/wyt/datasets/medtrace-aris/eval/kvasir_dwt_baseline_20260519_1046_kvasir1000`

## Figures

- Recommended for paper: `fig_residual_heatmap`, `fig_tradeoff_scatter`, `fig_robustness_heatmap`, `fig_cross_dataset_region_reduction`.
- Backup / optional: `fig_candidate_distribution_multidataset`.
- All figures use matplotlib, Times New Roman rcParams, larger labels, no figure titles, and PDF/PNG export with `bbox_inches="tight"`; PNG dpi is `220`.

## Figure Inputs

- `fig_residual_heatmap`: ISIC500 audit clean/mask/watermarked images under `shard*/audit/*`.
- `fig_tradeoff_scatter`: ISIC500 summary tables plus Kvasir TrustMark-family rows plus Kvasir DWT baseline rows.
- `fig_robustness_heatmap`: ISIC500 robustness table plus merged Kvasir robustness metrics.
- `fig_cross_dataset_region_reduction`: combined ISIC500/Kvasir main result table.
- `fig_candidate_distribution_multidataset`: ISIC500 `table6_candidate_selection.csv` plus Kvasir `table_kvasir_candidate_selection.csv`.

## Claim Boundary

- No clinical safety claim was added.
- No diagnosis preservation claim was added.
- No universal cross-modality robustness claim was added.
- These outputs are figure/table assets only; `main.tex` was not modified.

## Generated Figures

- `paper_assets/figures/fig_residual_heatmap.pdf`
- `paper_assets/figures/fig_residual_heatmap.png`
- `paper_assets/figures/fig_tradeoff_scatter.pdf`
- `paper_assets/figures/fig_tradeoff_scatter.png`
- `paper_assets/figures/fig_robustness_heatmap.pdf`
- `paper_assets/figures/fig_robustness_heatmap.png`
- `paper_assets/figures/fig_cross_dataset_region_reduction.pdf`
- `paper_assets/figures/fig_cross_dataset_region_reduction.png`
- `paper_assets/figures/fig_candidate_distribution_multidataset.pdf`
- `paper_assets/figures/fig_candidate_distribution_multidataset.png`
