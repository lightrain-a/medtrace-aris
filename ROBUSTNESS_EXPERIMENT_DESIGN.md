# Robustness Experiment Design

## Purpose

This document fixes the robustness package for the lesion-preserving watermarking paper so that:

- the attack set is explicit and reproducible
- robustness claims stay bounded to what is actually tested
- the medical-fidelity story remains central while traceability is stress-tested

## Threat Model Slice Covered Here

The first robustness package targets **mild to moderate laundering and routine image processing**, not a full adaptive white-box remover.

Covered attacker actions:

- JPEG recompression
- additive noise
- blur
- resize and resample
- mild crop and re-expand
- baseline watermark removal

Not covered in the first round:

- adaptive optimization against the exact decoder
- lesion-aware adversaries with mask access
- generator-in-the-loop laundering
- strong diffusion-based removal

## Evaluation Systems

Systems compared:

- vanilla `TrustMark`
- lesion-aware `TrustMark` (ours)
- optional classical `invisible-watermark`

Primary payload rule:

- fixed payload string and fixed ECC setting across all systems

## Fixed Attack Suite

### JPEG compression

- quality `90`
- quality `80`
- quality `70`
- quality `60`
- quality `50`

### Gaussian noise

- sigma `0.01`
- sigma `0.03`
- sigma `0.05`

All sigma values are defined on the normalized `[0,1]` image range.

### Gaussian blur

- kernel `3`, sigma `1.0`
- kernel `5`, sigma `1.5`

### Resize and resample

- scale factor `0.75`, then resize back to original size
- scale factor `0.50`, then resize back to original size

### Mild crop and restore

- center crop ratio `0.95`, then resize back
- center crop ratio `0.90`, then resize back

### Baseline remover

- `TrustMark.remove_watermark` applied to TrustMark-family outputs

This is not a full adversarial remover benchmark, but it is a low-cost laundering check directly relevant to the selected backbone.

### Current T026 report-only attack subset

The active `validation100` proxy-aware scale-up run keeps JPEG-70 as the hard candidate-selection gate, then reports broader non-gating attacks for robustness curves:

- JPEG `90`, `80`, `60`, `50`
- Gaussian blur `sigma=1.0`
- resize/resample `0.75`
- center crop/restore `0.95`
- low Gaussian noise level `noise4`

These report-only attacks can support plotted robustness curves, but they should not be described as hard acceptance constraints for selected candidates.

## Datasets And Splits

### Real-image robustness

- smoke stage: `data/isic2018/splits/smoke32.txt`
- measured stage: `data/isic2018/splits/pilot512.txt`

### Synthetic-image robustness

- transfer stage: `data/cancernet_sca_synth/splits/synth25.txt`

## Metrics

### Primary robustness metrics

- clean decode success rate
- attacked decode success rate per attack level
- average mild-attack decode success across the attack suite

### Supporting image-fidelity metrics

- PSNR
- SSIM
- LPIPS

### ROI-aware support metrics

- lesion ROI MSE before attack
- lesion-energy fraction before attack

These ROI-aware metrics are reported alongside robustness so that improvements are not misread as simply weakening the watermark everywhere.

## Reporting Format

### Main table

For each system, report:

- clean decode success
- JPEG-70 decode success
- noise-0.03 decode success
- blur-k5 decode success
- resize-0.75 decode success
- crop-0.95 decode success
- remover-after-encode success
- average mild-attack decode success

### Supplemental table

Report the full attack grid with all parameter levels.

### Statistics

- per-image outcomes
- 95% bootstrap confidence intervals
- exact image counts for each split

## Pass / Fail Interpretation

### Acceptable result

The method is acceptable if:

- clean decode remains near vanilla `TrustMark`
- attacked decode drops only modestly relative to vanilla
- ROI distortion is still materially lower than vanilla

### Unacceptable result

The method is not acceptable if:

- clean decode already collapses
- robustness falls sharply under mild attacks
- ROI gains exist only because the watermark becomes too weak everywhere

## Relationship To Claims

This package supports only the bounded claim that:

- traceability remains practical under **specified mild attacks**

It does **not** support claims about:

- strong adversarial removal resistance
- universal laundering resistance
- white-box robustness

## Implementation Notes

- attacks should be deterministic given a seed
- attacked outputs should be saved for auditability on at least a small subset
- attack code should be shared across real and synthetic evaluation
- the robustness runner should emit machine-readable CSV or JSON summaries
