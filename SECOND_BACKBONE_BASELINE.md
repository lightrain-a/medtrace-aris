# Second Backbone Baseline

**Date**: 2026-05-10  
**Purpose**: low-cost sanity check for whether lesion/proxy-aware residual control is specific to `TrustMark` or also appears on a classical post-hoc watermark backbone.

## Setup

This run uses `invisible-watermark==0.2.0` in DWT-DCT-SVD mode. It is intentionally a sanity baseline, not a replacement for `TrustMark`, which remains the primary strong backbone because it is the modern ICCV 2025 baseline in the current paper framing.

- script: `scripts/eval_second_backbone.py`
- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt`
- output: `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/`
- resized max side: `1024`
- payload: 8 bytes, fixed seed `1234`
- attack reported in this bounded run: JPEG-70
- selected variants:
  - vanilla DWT-DCT-SVD
  - plain lesion mask scaling
  - proxy-aware mask scaling with deterministic proxy Jaccard-drop gate

## Result

| Variant | Clean Exact | Clean Bit Acc | JPEG70 Exact | JPEG70 Bit Acc | ROI MSE | BG MSE | Delta GT Jaccard | Jaccard Drop |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Vanilla DWT-DCT-SVD | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 6.1391 | 6.7894 | +0.0235 | 0.0020 |
| Plain mask scaling | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0834 | 6.6932 | +0.0269 | 0.0020 |
| Proxy-aware mask scaling | 1.0000 | 1.0000 | 0.8750 | 0.9961 | 0.0764 | 4.9167 | -0.0007 | 0.0020 |

Candidate gate summary:

- plain mask scaling: `32` candidates, clean decode pass `32/32`, clean+proxy pass `28/32`
- proxy-aware mask scaling: `128` candidates, clean decode pass `127/128`, clean+proxy pass `112/128`

## Interpretation

This result suggests the proxy-aware controller behavior is not obviously a `TrustMark`-only artifact: on a classical DWT-DCT-SVD backbone, lesion/proxy-aware scaling also reduces lesion ROI distortion while preserving exact clean decode. It also lowers background distortion relative to vanilla and plain scaling in this bounded run.

The result should remain a sanity baseline. The JPEG-70 exact-match drop for proxy-aware scaling (`0.8750`) shows that this classical backbone has a different robustness trade-off from `TrustMark`, even though bit accuracy remains high (`0.9961`). The paper should not promote DWT-DCT-SVD as the main method unless future larger runs show it is reproducibly competitive.

## Artifacts

- `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/SECOND_BACKBONE_BASELINE.md`
- `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/summary.json`
- `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/per_variant_metrics.csv`
- `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/candidate_metrics.csv`
- `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/audit/`
