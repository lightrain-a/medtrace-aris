# T045 Q+BCH5 Fallback Claim Review

**Date**: `2026-05-13`

## Status

`BLOCKED`: no external reviewer verdict was obtained.

Two Claude review attempts were made through the `claude-review` MCP bridge:

| Attempt | Job ID | Outcome |
|---|---|---|
| 1 | `98c44c0f65b94421ad8630ee21dd185f` | Failed with upstream `502` after starting |
| 2 | `34fb4a1518b44a09862188104b202425` | Failed with upstream `502`; one status poll also timed out while the job was running |

Both failures were server-side API errors, not research feedback. Therefore this file does **not** contain a claim-boundary verdict.

## Evidence Submitted For Review

- T045 hard5, smoke32, and validation100 completed under explicit TrustMark `Q + BCH_5`.
- Main T045 result: `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_validation100_q_bch5_60/`
- Primary variant: `lcdp_proxy_drop_0.005_plain_fallback`
- Exact recovery: clean/JPEG70 `1.0/1.0`, matching `plain_mask_scaling`.
- Mean bit errors: clean/JPEG70 `0.0/0.0`, matching `plain_mask_scaling`.
- Paired deltas versus `plain_mask_scaling`:
  - Lesion ROI MSE: `-0.2206`
  - Protected ROI MSE: `-0.2535`
  - Boundary-ring MSE: `-0.6127`
  - BG MSE: `-0.0864`
  - PSNR: `+0.2714`
  - Jaccard drop: `-0.000211`
- Plain fallback use: `1/100` image, `ISIC_0021449`.

## Interim Claim Boundary

Until external review succeeds:

- Treat T045 as an experimentally positive result for a **decode-first fallback selector**, not as a blanket non-fallback LCDP superiority claim.
- Do not rewrite the paper abstract, introduction, or main method claims as if an external reviewer has accepted this claim boundary.
- Do not use legacy/P validation100 as the main fair evidence.
- Do not claim clinical safety, diagnostic preservation, Pareto dominance, or broad non-medical generalization.

## Required Next Action

Retry the claim-boundary review when `claude-review` is healthy. If the review returns `go-method-with-fixes`, update `EVALUATION_ALIGNMENT.md`, `CLAIM_EVIDENCE_MATRIX.md`, `PAPER_PLAN.md`, `METHOD_DESIGN.md`, and the relevant LaTeX sections to distinguish:

- non-fallback LCDP,
- decode-first fallback selector,
- legacy/P validation100 evidence,
- proxy/diagnostic-only evidence.
