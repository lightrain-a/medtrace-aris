# MedTrace ISIC500 v3 Figure/Table Manifest

- Input bundle: `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60`
- Scope: experiment result figures and LaTeX tables only; no method overview figure.

| Asset | Placement | Input file(s) | Metrics / content | Output file(s) | Clean data |
|---|---|---|---|---|---|
| `fig_residual_heatmap` | Main | `paper_visualizations/residual_samples/residual_visualization_manifest.csv; shard audit images` | Original, lesion mask, residual heatmaps for Vanilla/Naive/MedTrace/MedTrace-J50 | `paper_assets/figures/fig_residual_heatmap.pdf; paper_assets/figures/fig_residual_heatmap.png` | `paper_assets/figure_data/fig_residual_heatmap_data.csv` |
| `fig_tradeoff_scatter` | Main | `table1_main_baselines.csv; table2_region_distortion.csv` | ROI MSE vs JPEG50 EDR; arrow from MedTrace to MedTrace-J50 | `paper_assets/figures/fig_tradeoff_scatter.pdf; paper_assets/figures/fig_tradeoff_scatter.png` | `paper_assets/figure_data/fig_tradeoff_scatter_data.csv` |
| `fig_candidate_selection` | Main | `table6_candidate_selection.csv` | Full MedTrace selected candidate distribution | `paper_assets/figures/fig_candidate_selection.pdf; paper_assets/figures/fig_candidate_selection.png` | `paper_assets/figure_data/fig_candidate_selection_data.csv` |
| `fig_robustness_heatmap` | Main | `table3_heldout_robustness.csv` | Held-out attack EDR heatmap | `paper_assets/figures/fig_robustness_heatmap.pdf; paper_assets/figures/fig_robustness_heatmap.png` | `paper_assets/figure_data/fig_robustness_heatmap_data.csv` |
| `fig_jpeg50_gate_tradeoff` | Main | `table7_jpeg50_gate_tradeoff.csv` | JPEG50 EDR and ROI/Boundary MSE for default vs JPEG50 gate | `paper_assets/figures/fig_jpeg50_gate_tradeoff.pdf; paper_assets/figures/fig_jpeg50_gate_tradeoff.png` | `paper_assets/figure_data/fig_jpeg50_gate_tradeoff_data.csv` |
| `appendix_radar_normalized` | Appendix | `table1_main_baselines.csv; table2_region_distortion.csv` | Min-max normalized visualization-only radar chart | `paper_assets/figures/appendix_radar_normalized.pdf; paper_assets/figures/appendix_radar_normalized.png` | `paper_assets/figure_data/appendix_radar_normalized_data.csv` |
| `appendix_region_distortion` | Appendix | `per_variant_metrics.csv` | Per-image ROI MSE, Boundary MSE, and PDR boxplots | `paper_assets/figures/appendix_region_distortion.pdf; paper_assets/figures/appendix_region_distortion.png` | `paper_assets/figure_data/appendix_region_distortion_data.csv` |
| `table_main_baselines` | Main | `table1_main_baselines.csv; table2_region_distortion.csv` | Clean/JPEG EDR, PSNR/SSIM, ROI/Boundary/PDR | `paper_assets/tables/table_main_baselines.tex` | `paper_assets/figure_data/table_main_baselines_clean.csv` |
| `table_heldout_robustness` | Main | `table3_heldout_robustness.csv` | Held-out attack EDR values | `paper_assets/tables/table_heldout_robustness.tex` | `paper_assets/figure_data/table3_heldout_robustness.csv` |
| `table_jpeg50_gate_tradeoff` | Main | `table7_jpeg50_gate_tradeoff.csv` | Default gate vs JPEG50 gate trade-off | `paper_assets/tables/table_jpeg50_gate_tradeoff.tex` | `paper_assets/figure_data/table7_jpeg50_gate_tradeoff.csv` |
| `table_candidate_selection` | Main/Appendix | `table6_candidate_selection.csv` | Candidate generation, gate-pass, and selected counts | `paper_assets/tables/table_candidate_selection.tex` | `paper_assets/figure_data/table6_candidate_selection.csv` |

Notes: radar chart is normalized and visualization-only; prediction-consistency and clinical-safety claims are intentionally excluded from this package.
