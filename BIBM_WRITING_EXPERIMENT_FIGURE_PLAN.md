# BIBM Writing, Experiment, And Figure Plan

**Date**: 2026-05-09  
**Purpose**: Give the ARIS agent a concrete paper-writing and experiment-layout target before drafting the BIBM manuscript.

## BIBM Reference Reading Notes

The public BIBM 2024 program uses regular technical sessions (`R`) and short papers (`S`), with a separate poster section. Session 24 is directly relevant because it is labeled **Data Mining, Machine Learning, and Artificial Intelligence - Biomedical Image Analysis** and includes regular papers such as `B1519`, `B1569`, `B1633`, and `B1719`.

BIBM 2025 pages were checked on 2026-05-09, but a stable public program / accepted-paper list was not found in the same way as BIBM 2024. Use BIBM 2024 regular technical papers as the concrete formatting/experiment-layout reference for now, and update this note if a BIBM 2025 program PDF becomes available.

Reference pages / examples checked:

- BIBM 2024 program: https://ieeebibm.org/BIBM2024/documents/BIBM2024-ProgramDec2.pdf
- BIBM 2024 accepted/publication list: https://ieeebibm.org/BIBM2024/documents/IEEE%20BIBM%202024PublicationPaperList.pdf
- BIBM 2024 call for papers: https://ieeebibm.org/BIBM2024/documents/BIBM2024-call-for-papers.pdf
- Example full BIBM 2024 paper: `Empowering Cross-Patient Epilepsy Diagnosis from Diverse-Sampling Low-Quality EEG Signals`, https://people.cs.vt.edu/~clu/Publication/2024/IEEE-BIBM-2024-Proceedings-Sun.pdf
- Example BIBM 2024 medical image segmentation paper summary: `Semi-Supervised Medical Image Segmentation using Puzzlemix Augmentation Technique`, DOI `10.1109/BIBM62325.2024.10821825`
- Example BIBM 2024 foundation-model segmentation paper summary: `SESAME: Toward Medical Image Segmentation via Foundation Model-assisted Semi-supervised Learning`, DOI `10.1109/BIBM62325.2024.10822723`
- Example BIBM 2024 medical imaging MIL paper summary: `Patch Target Guided Dual-Branch Deep Multiple Instance Learning for 3D MRI Analysis`, DOI `10.1109/BIBM62325.2024.10821985`

## Writing Pattern To Imitate

### Abstract

Use a direct 5-sentence structure:

1. Clinical / biomedical risk: AI-generated medical images need traceability, but watermarking must not disturb lesions.
2. Gap: generator-integrated methods require model access; generic post-hoc watermarks ignore diagnostic ROI.
3. Method: decode-gated lesion/JND-aware post-hoc adaptation around a frozen robust watermarker.
4. Evaluation: ISIC lesion masks, robustness attacks, lesion-proxy preservation, and ablations.
5. Main result: state only what the data supports; if LCDP wins, report the matched-decode lesion-fidelity gain; if not, frame as Pareto boundary analysis.

### Introduction

Keep the introduction concrete and BIBM-oriented:

- Paragraph 1: traceability need for AI-generated medical images.
- Paragraph 2: why medical watermarking is harder than natural image watermarking.
- Paragraph 3: why post-hoc/generator-agnostic setting matters clinically.
- Paragraph 4: key technical problem: lesion preservation under decode robustness gates.
- Paragraph 5: contributions, with no overclaiming.

### Method

The method section should be short and operational:

- Frozen TrustMark backbone.
- Residual extraction.
- Lesion/JND budget map.
- Decode-gated candidate selection.
- Hard acceptance criteria.
- Selected candidate scoring.

Do not call the method optimal unless there is proof. Use “decode-gated adaptation” or “candidate selection” rather than “projection” in paper-facing text.

### Experiments

BIBM papers tend to make empirical scope visible: datasets, baselines, metrics, and ablations must be clear enough to evaluate the claim without a long appendix. For this project, experiments must be organized around claims rather than implementation chronology.

## Required Experiment Blocks Before Paper Writing

### E1. Main Pareto Frontier

Purpose: decide whether LCDP produces non-dominated points over plain mask scaling.

- Data: `smoke32` first; expand to `validation100` or a bounded `pilot512` only if E1 shows promise.
- Methods: vanilla TrustMark, uniform weakening, plain mask scaling, current redistribution, LCDP-style decode-gated adaptation.
- Metrics: clean decode, JPEG70/JPEG50 decode, ROI MSE, ROI energy fraction, PSNR, SSIM.
- Figures: Pareto scatter/line frontier: x-axis ROI MSE or lesion-proxy drift, y-axis decode rate.

### E2. Ablation Study

Purpose: justify why the method is more than binary mask scaling.

Minimum ablations:

- binary lesion mask only
- soft lesion mask
- soft lesion + texture
- soft lesion + JND/local-contrast budget
- soft lesion + JND + decode gate
- with vs without background compensation
- with vs without residual cap

Figures:

- grouped bar chart for main metrics
- heatmap over two important knobs, e.g. `beta x wm_strength` or `bg_gain x residual_cap`
- boxplot/violin plot of per-image ROI MSE and lesion-proxy drift

### E3. Robustness Curves

Purpose: show decode behavior under attacks, not only one JPEG point.

Attacks:

- JPEG quality: `90, 80, 70, 60, 50, 40, 30`
- blur: small Gaussian blur grid
- resize: `0.75x`, `0.5x`
- crop or center crop: mild only unless already implemented
- noise: low-level Gaussian noise
- removal/editing stress tests inspired by 2025 VINE/W-Bench and diffusion-editing attack papers:
  - `TrustMark.remove_watermark` or the nearest available remover path
  - local crop/inpaint-style edit if cheap
  - diffusion regeneration/editing only as a bounded stress test, not a required success claim

Figures:

- line plot: attack severity vs decode rate
- small multiples by method
- optionally area-under-robustness-curve table

### E3B. Literature-Driven Method Ablation

Purpose: respond to the 2025 literature showing that localized and mask-guided watermarking are no longer novel by themselves.

References that motivate this block:

- MedSign / pathology-aware adaptive watermarking for medical generated images
- WAM / localized messages
- MaskWM / mask-guided watermarking
- SEAL / semantic-aware watermarking
- TrustMark ICCV 2025 and VINE/W-Bench for robustness framing

Minimum ablations:

- binary lesion mask only
- soft lesion mask only
- soft lesion + texture map
- soft lesion + JND/local contrast map
- soft lesion + JND + decode gate
- soft lesion + JND + decode gate + background compensation
- soft lesion + JND + decode gate + residual cap

Required plots:

- heatmap: two search knobs such as `lesion attenuation x background gain`
- line plot: decode rate vs attack severity
- box/violin plot: per-image ROI MSE and lesion-proxy drift
- residual heatmap grid: show clean, TrustMark, plain mask scaling, LCDP, residual magnitude, lesion mask

### E4. Lesion / Diagnostic Proxy Preservation

Purpose: make the BIBM medical relevance clear.

Metrics:

- lesion proxy Jaccard drift from clean proxy
- lesion proxy Dice drift
- mask area delta
- centroid shift
- if a frozen public segmenter/classifier is available, add learned proxy accuracy/drop

Figures:

- boxplot or violin plot of proxy drift per method
- qualitative overlay grid: clean, vanilla, plain mask scaling, LCDP, lesion mask, proxy mask
- heatmap of residual energy over lesion and background

### E5. Visual Quality And Residual Analysis

Purpose: show invisible watermarking behavior visually and quantitatively.

Metrics:

- PSNR
- SSIM
- optional LPIPS if dependency is cheap
- ROI/background MSE
- ROI residual energy fraction

Figures:

- residual heatmap
- lesion-boundary zoom-in panels
- histogram of residual magnitude in ROI vs background

### E6. Runtime And Compute

Purpose: defend low-cost post-hoc deployment.

Metrics:

- seconds/image
- candidate count/image
- CPU vs GPU runtime if available
- memory footprint
- peak GPU memory and peak CPU RSS
- wall-clock breakdown: TrustMark encode/decode, candidate search, proxy evaluation, attack evaluation

Figures:

- bar chart or table
- line plot candidate count vs runtime
- memory/time cost table for vanilla TrustMark, plain mask scaling, decode-only LCDP, and proxy-aware LCDP

### E6B. Invisibility And Diagnostic Attention Visualization

Purpose: make visual fidelity and diagnostic-preservation claims inspectable rather than only numeric.

Invisibility artifacts:

- clean image, vanilla watermarked image, plain mask scaling, proxy-aware LCDP
- absolute residual heatmap with the same color scale across methods
- ROI/background residual histogram
- lesion-boundary zoom panels
- optional LPIPS if dependency/runtime is acceptable

Grad-CAM-style attention artifacts:

- use a cheap fixed classifier or segmenter only; do not train a new diagnostic model for this stage
- if multiple pretrained architectures are available cheaply, show rows by architecture
- for each architecture/method, use the five-row layout requested by the user:
  - watermarked/adversarial sample
  - grayscale Grad-CAM of the watermarked/adversarial sample
  - overlayed Grad-CAM of the watermarked/adversarial sample
  - grayscale Grad-CAM of the original image
  - overlayed Grad-CAM of the original image
- if no valid fixed model is available, write a clear limitation note and do not fake Grad-CAM with the deterministic proxy

### E7. Synthetic / AI-Generated Scope Check

Purpose: match the paper title’s “AI-generated medical images” scope.

Only run after E1/E2 produce a plausible method. Keep it bounded:

- small generated or synthetic-style skin lesion subset
- or a clearly labeled proxy transformation if no generator dataset is available

Figures:

- qualitative grid
- main metrics table
- robustness line plot if cheap

## Figure Inventory For The Paper

Target 6-8 paper figures/tables:

1. **Pipeline diagram**: TrustMark residual -> lesion/JND budget -> decode-gated candidate selection -> final watermark.
2. **Main Pareto plot**: ROI MSE or proxy drift vs JPEG70 decode.
3. **Robustness curves**: attack severity vs decode rate.
4. **Ablation heatmap**: two key hyperparameters vs accepted candidate score.
5. **Boxplot/violin plot**: per-image ROI MSE / proxy drift distribution.
6. **Residual heatmap qualitative grid**: clean, vanilla, plain scaling, LCDP, residual heatmap, lesion mask.
7. **Runtime/candidate analysis**: seconds per image and accepted-candidate rate.
8. **Result table**: final method comparison with confidence intervals or standard deviation.
9. **Invisibility panel**: residual maps, boundary zooms, and residual histograms.
10. **Grad-CAM / attention panel**: only if a fixed diagnostic model is available; otherwise move to limitation/future work.

## Plot Style Requirements

Reference plot copied from 67:

- `.aris/reference_plots/mistral7b_v03_noleak_current_two_methods_roc.png`
- Original remote path: `67:/home/wyt/code/trap-main/results/final_basic_results/plots/mistral7b_v03_noleak_current_two_methods_roc.png`

Use this as the visual reference: clean axes, large labels, strong line weights, readable legend.

Required plotting style:

- Font family: `Times New Roman` when available, fallback to `DejaVu Serif`.
- Title size: at least `22`.
- Axis label size: at least `20`.
- Tick size: at least `18`.
- Legend size: at least `16`.
- Line width: `2.8` to `3.5`.
- Marker size: at least `8`.
- DPI: `300` or higher for PNG; also save PDF/SVG when possible.
- Use colorblind-safe colors; avoid low-contrast pastel-only palettes.
- Avoid tiny subfigure text; if a figure is too dense, split it into multiple panels.
- Every plot should include a direct metric name and method labels, not cryptic abbreviations.

Matplotlib style snippet:

```python
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "axes.titlesize": 22,
    "axes.labelsize": 20,
    "xtick.labelsize": 18,
    "ytick.labelsize": 18,
    "legend.fontsize": 16,
    "lines.linewidth": 3.0,
    "lines.markersize": 8,
    "figure.dpi": 160,
    "savefig.dpi": 300,
    "axes.linewidth": 1.3,
})
```

## Agent Instructions

- Do not start paper drafting until the main LCDP gate is interpreted.
- Before writing the paper, generate at least:
  - one main Pareto plot,
  - one robustness curve,
  - one ablation heatmap,
  - one boxplot/violin plot,
  - one qualitative residual heatmap grid.
- Each new experiment should write machine-readable CSV/JSON so figures can be regenerated.
- If LCDP fails the kill criteria, still make plots: they become the basis for an analysis/negative-result paper.
