# T045 Method Redesign Options for Q+BCH5 Blocker

Updated: `2026-05-10`

## 1. Why the Current Guard-Ring LCDP Fails

The blocker is decode feasibility, not just candidate ranking or proxy-threshold choice. Under the fair TrustMark `Q + BCH_5` protocol, `T042` smoke32 guard-ring LCDP improves distortion metrics but does not match the decode baseline:

- `vanilla`: clean/JPEG70 exact `1.0000/1.0000`
- `plain_mask_scaling`: clean/JPEG70 exact `0.9688/0.9688`
- best guard-ring LCDP: clean/JPEG70 exact `0.8750/0.8438`

The failure is not a harmless exact-match near miss. At `lcdp_proxy_drop_0.005`, clean bit errors average `2.625`, but JPEG70 bit errors average `9.53125`, beyond the `BCH_5` five-bit correction budget. `T043` confirms five hard smoke32 images had zero LCDP candidates passing clean+JPEG70 among the recovery-grid candidates: `ISIC_0015462`, `ISIC_0015480`, `ISIC_0016714`, `ISIC_0018248`, and `ISIC_0018375`.

The current projection in `src/lesionshield_trace/method.py::_lcdp_project_residual` multiplies the TrustMark residual by a spatial attenuation/cap map:

- lesion/soft ROI: reduced by `beta` and `lesion_cap = max(0.05, beta) * residual_cap`
- guard ring: reduced by `boundary_gain`
- safe background: scaled by `bg_gain` and capped by `residual_cap * (1 + texture_gain * texture)`

This preserves lesion/boundary ROI MSE, but on hard images it removes or clips too much decoder-useful signal before JPEG70. Because `scripts/eval_lcdp_search.py::select_evaluated_candidates` falls back to the lowest-ROI candidate when no candidate passes the hard gate, selected LCDP rows can look strong on ROI while still failing exact decode. Loosening proxy thresholds changes selected rows but does not create clean+JPEG70-valid candidates for the hard images.

## 2. Low-Cost Redesign Options

### Option A: Decode-First Fallback to Plain Scaling

Add a conservative policy variant that first searches LCDP, but if no clean+JPEG70 LCDP candidate passes, falls back to the best decode-gated `plain_mask_scaling` candidate for that image. This will not maximize ROI reduction on every image, but it can immediately test whether a hybrid controller can match the plain decode gate while preserving ROI gains on easy images.

- Entry points: `scripts/eval_lcdp_search.py::select_evaluated_candidates`, `scripts/eval_lcdp_search.py` selected-variant assembly around `selected_plain` / `selected_proxy_lcdp`.
- Knobs: add a selector flag such as `--lcdp-fallback-variant plain_mask_scaling`; keep existing `--betas`, `--hard-attacks jpeg70`, and `--proxy-max-jaccard-drops`.
- Expected result: smoke32 clean/JPEG70 should be at least plain-like if implementation is correct; the open question is whether mean lesion/boundary ROI remains better than plain.

### Option B: Add Decode-Safe Residual Mixing

Instead of projecting all the way from baseline residual to LCDP residual, interpolate between a known decode-safe candidate and the LCDP candidate:

`candidate = alpha * plain_mask_scaling + (1 - alpha) * lcdp_projected`, with `alpha in {0.25,0.5,0.75}`.

This is cheap because it reuses existing encoded residuals and the same decode gate. It directly tests whether hard images need a fraction of the plain residual field restored rather than stronger background compensation.

- Entry points: `src/lesionshield_trace/method.py::search_lcdp_candidates` and `_lcdp_project_residual`; optionally add helper `_mix_with_plain_residual`.
- Knobs: new `--mix-alphas 0.25,0.5,0.75`; existing `--betas 0.5,0.7`, `--strengths 1.0,1.15`, `--safe-bg-thresholds 0.1`, `--bg-gains 1.0,1.2`, `--residual-caps 3.0,4.5`.
- Expected result: some hard images may recover JPEG70 exact with modest ROI cost; stop if mixed candidates simply collapse to plain with no ROI advantage.

### Option C: Per-Image Decode-Rescue After ROI Selection

Keep the current LCDP grid, but for images with zero hard-pass candidates, run a second tiny rescue grid that relaxes only decoder-critical suppression:

- `beta in {0.75,0.9,1.0}`
- `boundary_gain in {0.25,0.5,0.75}` with `safe_bg_threshold=0.1`
- `residual_cap in {4.5,6.0}`
- `texture_gain=0.0`

This tests whether the hard images are over-suppressed near ROI/boundary rather than under-compensated in far background.

- Entry points: existing `scripts/eval_lcdp_search.py` CLI and `src/lesionshield_trace/method.py::search_lcdp_candidates`; no code changes required if run as a separate split/grid.
- Knobs: `--betas 0.75,0.9,1.0 --boundary-gains 0.25,0.5,0.75 --residual-caps 4.5,6.0 --texture-gains 0.0 --safe-bg-thresholds 0.1`.
- Expected result: if decode recovers but ROI advantage disappears, this supports narrowing the claim around plain mask scaling/analysis rather than LCDP.

### Option D: Change Selection Objective to Decode Margin Before ROI

Current accepted candidates are ranked by `(roi_mse, bg_mse, -psnr)` once exact decode passes. That ignores bit-error margin; candidates with exact JPEG70 match but fragile bit margins may not generalize. Add ranking by JPEG70 bit errors first, then ROI, or require a stricter soft margin such as `jpeg70_bit_errors <= 2`.

- Entry points: `scripts/eval_lcdp_search.py::select_evaluated_candidates`, `candidate_decode_row`.
- Knobs: new `--selection-objective roi_first|decode_margin_first`, new `--max-hard-bit-errors`.
- Expected result: this will not fix images with zero hard-pass candidates, but may prevent selecting fragile rows and expose whether the apparent smoke8 positive was margin-fragile.

## 3. Recommended Next Small Experiment

Run Option C first on only the known hard images from T043, because it requires no method-code edit and directly tests whether the blocker is over-suppression. Create a temporary split containing:

`ISIC_0015462`, `ISIC_0015480`, `ISIC_0016714`, `ISIC_0018248`, `ISIC_0018375`

Suggested command shape:

```bash
CUDA_VISIBLE_DEVICES=0 /data/wyt/envs/medtrace-aris/bin/python scripts/eval_lcdp_search.py \
  --data-root /data/wyt/datasets/medtrace-aris/isic2018 \
  --split /data/wyt/datasets/medtrace-aris/isic2018/splits/t045_hard5.txt \
  --output-dir /data/wyt/datasets/medtrace-aris/eval/t045_hard5_decode_rescue \
  --device cuda \
  --trustmark-model-type Q \
  --trustmark-ecc-mode BCH_5 \
  --max-side 1024 \
  --roi-dilation-iters 16 \
  --roi-blur-sigma 5.0 \
  --hard-attacks jpeg70 \
  --report-attacks "" \
  --proxy-aware \
  --proxy-max-jaccard-drops 0.001,0.005 \
  --betas 0.75,0.9,1.0 \
  --strengths 1.0,1.15 \
  --safe-bg-thresholds 0.1 \
  --boundary-gains 0.25,0.5,0.75 \
  --bg-gains 1.0 \
  --residual-caps 4.5,6.0 \
  --texture-gains 0.0 \
  --resume
```

This is 5 images x 72 LCDP candidates plus existing controls, so it should be quick relative to smoke32/validation100. It should be treated as diagnostic only, not as a paper result.

## 4. Risks and Stop Conditions

- Stop if hard5 LCDP still has any zero-candidate images under clean+JPEG70. That means this residual-projection family is not validation100-ready under Q+BCH5.
- Stop if recovery requires `beta=1.0` or high `boundary_gain` on most images and the ROI/boundary advantage over `plain_mask_scaling` disappears. That means the viable point is effectively plain scaling.
- Stop if JPEG70 exact recovers but bit errors remain close to the BCH5 limit; use decode-margin-first ranking before any larger run.
- Do not launch validation100 until smoke32 matches or beats `plain_mask_scaling` clean/JPEG70 exact recovery while preserving a meaningful lesion/boundary ROI advantage.
- If Options B/C fail, the lowest-risk T045 path is to narrow the BIBM package around baseline-aligned plain mask scaling plus legacy/diagnostic LCDP analysis, and explicitly report guard-ring LCDP as smoke8-positive but smoke32 decode-blocked.
