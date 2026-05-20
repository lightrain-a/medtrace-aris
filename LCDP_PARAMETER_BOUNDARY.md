# LCDP Parameter Boundary Attempts

Updated: `2026-05-10T02:58:47+08:00`

## Purpose

This note records the parameter-boundary attempts made after the user observed that LCDP may be failing because the current parameters over-optimize lesion/ROI preservation and weaken the watermark signal.

The question tested here is:

> Can LCDP find a point with high clean decode and high JPEG70 decode while still improving ROI MSE and PSNR over plain mask scaling?

## Artifacts

| Attempt | Output |
|---|---|
| Existing `smoke32` clean-decode reselection | `/data/wyt/datasets/medtrace-aris/eval/lcdp_boundary_existing_smoke32/` |
| New bounded `smoke2` fast-clean sweep | `/data/wyt/datasets/medtrace-aris/eval/lcdp_boundary_sweep_smoke2_fastclean/` |
| Existing `smoke32` clean+JPEG70 reselection | `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_smoke32/` |
| Existing `validation100` clean+JPEG70 reselection | `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_validation100/` |
| Boundary sweep script | `scripts/explore_lcdp_boundary.py` |
| Post-hoc validation analyzer | `scripts/analyze_lcdp_decode_boundary.py` |

## Attempt 1: Clean-Decode-Safe Reselection

Source: existing `smoke32` proxy-aware candidate pool, no new images generated.

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | PSNR | Note |
|---|---:|---:|---:|---:|---:|---|
| `vanilla` | 1.0000 | 0.8750 | 0.8959 | 0.5731 | 49.8459 | Strong decode, high lesion disturbance |
| `plain_mask_scaling` | 0.9063 | 0.6563 | 0.2494 | 0.5374 | 51.4852 | Strong baseline |
| `lcdp_proxy_drop_0.01` | 0.9688 | 0.7813 | 0.2243 | 0.5254 | 51.5749 | Current best proxy-aware tradeoff |
| `lcdp_clean_min_roi_existing` | 1.0000 | 0.1875 | 0.1825 | 0.4703 | 52.2124 | Uses LCDP on 31/32 images and vanilla fallback on 1/32 |

Interpretation: clean decode can be forced to 1.0 while improving ROI MSE and PSNR, but JPEG70 robustness collapses. This is useful as a clean-decode boundary, not as a robust-watermark claim.

## Attempt 2: New Small Fast-Clean Sweep

Source: new `smoke2` sweep on `232`.

Parameters:

- `beta`: `0.25,0.3,0.4,0.7`
- `wm_strength`: `0.8,1.0`
- `bg_gain`: `1.0,1.1`
- `residual_cap`: `0.75,1.5,3.0`
- `texture_gain`: `0.0`
- Candidate gate: clean decode only
- Report attacks: `jpeg70,jpeg80,jpeg60,blur1,resize75`

| Variant | Clean Decode | JPEG70 Decode | ROI MSE | BG MSE | PSNR | Note |
|---|---:|---:|---:|---:|---:|---|
| `vanilla` | 1.0000 | 0.5000 | 0.7444 | 0.4963 | 51.1170 | Robustness retained better than clean-gated variants |
| `plain_clean_min_roi` | 1.0000 | 0.0000 | 0.4901 | 0.4194 | 51.8843 | Clean-safe but JPEG70 fails |
| `lcdp_clean_min_roi` | 1.0000 | 0.0000 | 0.4863 | 0.3798 | 52.3245 | Slightly better than plain on ROI/BG/PSNR, still JPEG70 fails |

Interpretation: the small sweep confirms the clean-decode boundary but does not solve robustness. It also shows that the evaluator is bottlenecked by TrustMark decode calls, so future sweeps should use existing candidate pools or very small grids unless a batched decoder path is implemented.

## Attempt 3: Clean+JPEG70 Double-High Reselection

Source: existing `smoke32` proxy-aware candidate pool, no new images generated.

| Strategy | Clean Decode | JPEG70 Decode | Joint Clean+JPEG70 | ROI MSE | PSNR | Jaccard Drop | Source Counts |
|---|---:|---:|---:|---:|---:|---:|---|
| `vanilla` | 1.0000 | 0.8750 | 0.8750 | 0.8959 | 49.8459 | 0.0012 | `{"vanilla": 32}` |
| `plain_clean_jpeg70_balanced` | 0.9062 | 0.6562 | 0.6562 | 0.2449 | 51.5046 | 0.0014 | `{"candidate": 21, "best_available_fallback": 11}` |
| `lcdp_clean_jpeg70_balanced` | 0.9688 | 0.7812 | 0.7812 | 0.2228 | 51.7145 | 0.0014 | `{"candidate": 25, "best_available_fallback": 7}` |
| `lcdp_jpeg70_first_balanced` | 0.9688 | 0.7812 | 0.7812 | 0.2228 | 51.7145 | 0.0014 | `{"candidate": 31, "best_available_fallback": 1}` |
| `lcdp_clean_jpeg70_vanilla_fallback` | 1.0000 | 0.9688 | 0.9688 | 0.3769 | 51.0096 | 0.0112 | `{"candidate": 25, "vanilla_fallback": 7}` |

Candidate-level feasibility from `smoke32`:

| Source | Candidate Rows | Clean Pass | JPEG70 Pass | Joint Clean+JPEG70 Pass | ROI MSE Mean | PSNR Mean |
|---|---:|---:|---:|---:|---:|---:|
| `lcdp_search` | 2304 | 0.4392 | 0.2335 | 0.2335 | 0.1590 | 53.3108 |
| `plain_mask_scaling` | 192 | 0.6563 | 0.3229 | 0.3229 | 0.2265 | 51.8331 |
| `ours` | 192 | 0.6042 | 0.3021 | 0.3021 | 0.2279 | 50.9711 |

Interpretation:

- The best pure LCDP balanced double-decode strategy is `lcdp_clean_jpeg70_balanced`: it improves over `plain_clean_jpeg70_balanced` on clean decode, JPEG70 decode, ROI MSE, and PSNR.
- It still does not beat `vanilla` on JPEG70 decode, but it reduces ROI MSE by about 75.1% versus `vanilla`.
- The safety strategy `lcdp_clean_jpeg70_vanilla_fallback` reaches clean decode `1.0000` and JPEG70 decode `0.9688`, but ROI MSE rises to `0.3769` and proxy Jaccard drop worsens. This is a deployable safety policy, not a pure LCDP superiority claim.

## Current Boundary

## Attempt 4: Validation100 Clean+JPEG70 Reselection

Source: existing `validation100` proxy-aware candidate pool, no new images generated.

| Strategy | Clean Decode | JPEG70 Decode | Joint Clean+JPEG70 | ROI MSE | BG MSE | PSNR | Source Counts |
|---|---:|---:|---:|---:|---:|---:|---|
| `vanilla` | 0.9900 | 0.8400 | 0.8400 | 0.8916 | 0.6286 | 49.6293 | `{"vanilla": 100}` |
| `plain_clean_jpeg70_balanced` | 0.9400 | 0.5700 | 0.5700 | 0.2585 | 0.5831 | 51.1341 | `{"candidate": 57, "best_available_fallback": 43}` |
| `lcdp_clean_jpeg70_balanced` | 0.9700 | 0.8000 | 0.8000 | 0.2234 | 0.5496 | 51.5181 | `{"candidate": 80, "best_available_fallback": 20}` |
| `lcdp_clean_jpeg70_vanilla_fallback` | 0.9900 | 0.9200 | 0.9200 | 0.3616 | 0.5801 | 50.8226 | `{"candidate": 80, "vanilla_fallback": 20}` |

Candidate-level feasibility from `validation100`:

| Source | Candidate Rows | Clean Pass | JPEG70 Pass | Joint Clean+JPEG70 Pass | ROI MSE Mean | BG MSE Mean | PSNR Mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `lcdp_search` | 36000 | 0.4290 | 0.2071 | 0.2058 | 0.1583 | 0.4278 | 53.1437 |
| `plain_mask_scaling` | 600 | 0.6533 | 0.2567 | 0.2550 | 0.2254 | 0.5620 | 51.5874 |
| `ours` | 600 | 0.6117 | 0.2367 | 0.2350 | 0.2267 | 0.8962 | 50.6558 |

Interpretation:

- `lcdp_clean_jpeg70_balanced` preserves the smoke32 advantage on validation100 for clean decode, JPEG70 decode, ROI MSE, BG MSE, and PSNR versus the analogous plain-scaling balanced strategy.
- This is a post-hoc boundary strategy, not the default proxy-aware selected point. It changes the selection objective and must not be used as a clinical-proxy claim until the selected outputs receive a bounded proxy audit.
- `lcdp_clean_jpeg70_vanilla_fallback` again behaves like an engineering safety policy, not a pure LCDP method.

## Current Boundary

The evidence suggests four operating points:

| Operating Point | Recommended Use | Claim Status |
|---|---|---|
| Clean-only LCDP | Study ROI/PSNR upper bound under clean decode preservation | Not robust enough |
| Balanced clean+JPEG70 LCDP | Main candidate for paper-facing tradeoff | Promising but needs validation100 confirmation |
| LCDP with vanilla fallback | Safety policy for high decode reliability | Useful engineering control, but weakens novelty/purity |
| Proxy-aware validation100 LCDP | Main audited medical setting | Supported for decode/ROI, bounded by background/proxy costs |

## Instructions For ARIS Executor

1. Do not repeat clean-only or clean+JPEG70 post-hoc reselection from the same `smoke32` or `validation100` candidate pool unless the candidate CSV changes.
2. Before launching any new LCDP parameter sweep, read this file and check whether the desired operating point is already covered.
3. Treat `lcdp_clean_jpeg70_balanced` as the next comparison candidate, not `lcdp_clean_min_roi`, when the question is robustness.
4. Treat `lcdp_clean_jpeg70_vanilla_fallback` as a safety policy. Do not describe it as a pure LCDP method.
5. `validation100` is complete; the next claim decision must integrate the Claude review of the completed scale-up and boundary evidence.
6. If results remain positive after Claude review, lock paper wording around bounded decode-gated lesion/JND adaptation, not clinical safety or generic watermarking superiority.

## Open Questions

- Does a proxy audit of `lcdp_clean_jpeg70_balanced` preserve enough lesion-proxy stability to make it more than a boundary strategy?
- Can the 7 fallback images in the double-decode gate be improved by a targeted local search around their failed parameter regions?
- Is the proxy Jaccard drop of the high-decode fallback strategy acceptable for a medical-image paper, or should it be framed only as an engineering safety variant?
