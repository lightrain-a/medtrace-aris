# Evaluation Alignment

**Date**: 2026-05-10

## 2026-05-14 Pilot Gate Policy

The MedTrace BIBM pilot runner (`scripts/eval_medtrace_bibm.py`) enforces clean exact recovery and JPEG70 exact recovery as the only hard candidate-selection gates for `full_medtrace`. Held-out attacks are decoded and reported after selection; they must not be used to accept or reject candidates. The pilot records `selected_candidate_type`, `safe_candidate_used`, `fallback_used`, `infeasible`, `num_candidates_total`, `num_candidates_pass_gate`, and `gate_pass_rate` so the paper can explain whether Full MedTrace is selecting LCDP/boundary/redistribution candidates or mostly the gated safe candidate.

For infeasible `full_medtrace` samples, decode counts as failure and ROI/boundary/PDR/image-quality fields are NaN. Summaries must exclude those NaN values from distortion means while separately reporting `full_medtrace_infeasible_rate`.

## Baseline Configuration

Main paper-facing TrustMark comparisons must use the same configuration for
vanilla baseline, plain mask scaling, redistribution, and LCDP:

| Item | Paper-facing default | Reason |
|---|---|---|
| TrustMark model | `Q` | Upstream TrustMark config describes `Q` as the default all-rounder. |
| ECC mode | `BCH_5` | Upstream examples and docs use `BCH_5`; it protects 61 payload bits with 35 ECC bits and corrects 5 bit flips. |
| Encoding mode | `binary` | Keeps the payload bit string explicit and reproducible. |
| Payload seed | `1234` unless stated otherwise | Same payload across all variants in a run. |
| Watermark strength baseline | `1.0` | TrustMark default strength. |
| JPEG70 attack | PIL JPEG round-trip at quality `70` | Same attack function for all variants. |

The previous project default used TrustMark `P` through `TrustMarkConfig`.
Those results remain useful as high-visual-quality ablations, but the main
baseline-aligned table should be regenerated or explicitly labeled if it uses
`P`.

## Required Decode Metrics

Do not report only exact payload match.

| Metric | Meaning | Why needed |
|---|---|---|
| `*_decode_present` | TrustMark decoder reports a valid corrected payload/schema | Distinguishes no watermark from payload mismatch. |
| `*_decode_match` | decoded payload exactly equals the seeded payload | Strict recovery rate; this is the current Clean/JPEG70 decode column. |
| `*_bit_accuracy` | fraction of payload bits matching the seeded payload | Aligns with common robust watermark reporting and explains near-miss exact failures. |
| `*_bit_errors` | Hamming errors against the seeded payload | Shows whether failures are within or beyond ECC margin. |

Exact match is stricter than bit accuracy. A `clean_decode_match` of `0.93`
means 7/100 images did not recover the entire payload exactly, not that only
93% of bits were correct.

## Medical ROI Metrics

| Metric | Meaning | Paper use |
|---|---|---|
| `lesion_roi_mse` | MSE inside the original ground-truth lesion mask | Primary lesion-core preservation metric. |
| `boundary_ring_mse` | MSE in the dilated lesion boundary ring outside the original mask | Tests whether small edge/threshold perturbations explain proxy-mask drift. |
| `protected_roi_mse` / legacy `ROI MSE` | MSE inside the full soft/dilated protected ROI used by the controller | Guard-ring objective for method selection; label explicitly in tables. |
| `BG MSE` | MSE outside the lesion mask | RONI/background cost of moving residual away from lesions. |
| `Jaccard Drop` | drop in deterministic lesion-proxy agreement vs clean image | Proxy stability guardrail, not clinical validation. |
| learned segmenter `IoU Drop` | drop under a small fixed ISIC segmenter | Stronger proxy guardrail, still not diagnostic safety. |

The correct claim is a ROI/RONI trade-off: LCDP may reduce lesion-region
distortion and improve JPEG70 exact recovery over plain mask scaling, but it
can increase background distortion and proxy drift. Do not hide this cost.

For Q/BCH5 retuning, do not treat a low average lesion MSE as sufficient. A
small pixel change on the lesion boundary can still flip deterministic or
learned lesion masks. New runs should report the guard-ring parameters
(`--roi-dilation-iters`, `--roi-blur-sigma`) and separate lesion-core,
boundary-ring, and full protected-ROI MSE.

## Implementation Status

Updated scripts now expose explicit `--trustmark-model-type` and
`--trustmark-ecc-mode` where relevant:

- `scripts/eval_lcdp_search.py`
- `scripts/eval_lesion_proxy.py`
- `scripts/eval_hard_binary_ablation.py`
- `scripts/explore_lcdp_boundary.py`
- `scripts/eval_trustmark_benchmark_generalization.py`
- `scripts/eval_learned_segmenter_proxy.py`
- `scripts/eval_isic_batch.py`

`scripts/eval_lcdp_search.py` now also writes exact-match and bit-level decode
metrics for clean and attacked outputs. It additionally exposes
`--roi-dilation-iters`, `--roi-blur-sigma`, `--safe-bg-thresholds`, and
`--boundary-gains`, and writes `lesion_roi_mse`, `boundary_ring_mse`, and
`protected_roi_mse` for selected variants. The guard-ring parameters implement
the current method hypothesis: protect the original lesion plus a boundary band,
then allow stronger background compensation only in safer far-background pixels.

## Completed Baseline-Aligned Smoke Check

`T041` completed on `232` and was synced locally:

- Output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_q_bch5_bitmetrics/`
- Protocol: TrustMark `Q`, `BCH_5`, binary payload, 61 payload bits, shared payload/decoder/attacks.
- Key result: vanilla and plain mask scaling both reached clean/JPEG70 exact recovery `1.0/1.0`.
- Current LCDP variants reached only clean/JPEG70 exact recovery `0.75/0.75`.
- Current LCDP clean bit errors averaged `9.25`, and JPEG70 bit errors averaged `15.25`; this is beyond the BCH_5 five-bit correction budget, so the failures are not harmless exact-match near-misses.
- LCDP still reduced ROI MSE versus plain mask scaling on this small split, but it failed the fair decode gate and cannot be scaled as a paper-facing main result without retuning.

Important parameter note:

- `lcdp_proxy_drop_0.005` is a proxy-drift threshold inherited from the older implicit/P-protocol validation100 run. It is not an optimized Q/BCH5 operating point.
- In the T041 Q/BCH5 smoke check, increasing the proxy threshold alone did not fix decode: thresholds `0.002` through `0.02` selected the same mean operating point and stayed at clean/JPEG70 exact `0.75/0.75`.
- The likely retuning axis is not the proxy threshold by itself, but the residual-control grid: less aggressive ROI suppression, larger residual cap, watermark strength, background gain, and texture/JND gain, all under the same Q/BCH5 decode gates.
- Add guard-ring ROI retuning to that grid. Sweep larger dilation/smoother boundaries plus `safe_bg_threshold` / `boundary_gain` on `smoke8` first to test whether protecting lesion-adjacent threshold/texture bands reduces proxy drift without losing clean/JPEG70 exact recovery.

## T042 Guard-Ring Smoke8 Result

Completed on `232` at `2026-05-10 11:14:59 +08:00` and synced locally:

- Output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_q_bch5_guard_ring_t042/`
- Log: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_q_bch5_guard_ring_t042/run_232_t042_guard_ring.log`
- Protocol: TrustMark `Q`, `BCH_5`, `smoke8`, `max-side 1024`, CUDA, hard gate `jpeg70`, proxy-aware thresholds `0.001,0.002,0.005,0.01,0.02`
- Guard-ring grid: `roi_dilation_iters=16`, `roi_blur_sigma=5.0`, `safe_bg_thresholds=0.0,0.1,0.2`, `boundary_gains=0.0,0.25`
- Residual grid: `betas=0.5,0.7,0.9`, `strengths=1.0,1.15`, `bg_gains=1.0,1.2`, `residual_caps=3.0,4.5`, `texture_gains=0.0,1.0`
- Result: guard-ring LCDP recovered clean/JPEG70 exact `1.0/1.0`, matching vanilla and plain mask scaling.
- At `lcdp_proxy_drop_0.005`, guard-ring LCDP improved lesion ROI MSE `1.5904` vs plain `1.7819`, boundary-ring MSE `1.0879` vs plain `1.9641`, protected ROI MSE `1.5609` vs plain `1.8081`, and Jaccard drop `0.000607` vs plain `0.001652`.
- Cost: BG MSE increased to `1.6218` vs plain `1.2840`.

This is a bounded positive method check, not a paper-scale result. It justifies
the narrowed smoke32 run currently active on `232`:

- Session: `aris_t042_guard_ring_smoke32_q_bch5`
- Output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_q_bch5_guard_ring_t042/`
- Log: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_q_bch5_guard_ring_t042/run_232_t042_guard_ring_smoke32.log`
- Grid change: narrowed from 240 to 96 candidates/image by using `betas=0.5,0.7`, `boundary_gains=0.0`, and retaining `safe_bg_thresholds=0.0,0.1,0.2`.

## Next Required Run

Before locking the main table, retune under the same baseline-aligned protocol.
Use clean exact and JPEG70 exact as hard gates, then search a small grid around
watermark strength, background compensation, residual cap, and texture/JND
terms. Do not scale to validation100 unless the small split matches or beats
plain mask scaling on exact recovery while improving ROI MSE.

The completed smoke command was:

```bash
CUDA_VISIBLE_DEVICES=0 /data/wyt/envs/medtrace-aris/bin/python scripts/eval_lcdp_search.py \
  --data-root /data/wyt/datasets/medtrace-aris/isic2018 \
  --split /data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt \
  --output-dir /data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_q_bch5_bitmetrics \
  --device cuda \
  --trustmark-model-type Q \
  --trustmark-ecc-mode BCH_5 \
  --max-side 1024 \
  --roi-dilation-iters 8 \
  --roi-blur-sigma 3.0 \
  --hard-attacks jpeg70 \
  --report-attacks jpeg90,jpeg80,jpeg60,jpeg50,blur1,resize75,crop95,noise4 \
  --proxy-aware \
  --proxy-max-jaccard-drops 0.001,0.002,0.005,0.0075,0.01,0.02 \
  --resume
```

If clean exact failures remain, inspect `clean_bit_accuracy` and
`clean_bit_errors` before changing the method. If bit accuracy is high but
exact match is lower, report both and consider `BCH_SUPER` as an ablation. If
bit accuracy is also low, increase the candidate search around watermark
strength and background compensation rather than merely increasing the proxy
drop threshold.
