# Method Improvement Brief: Stronger Claim Path

**Date**: 2026-05-09

## Why the Current Claim Is Weak

The completed `smoke32` crossover shows that texture-guided residual redistribution does not currently dominate `plain_mask_scaling` on the shared decode/ROI frontier. It can reduce ROI energy fraction in some settings, but the decoder-relevant signal is also weakened or moved into a less robust structure. This means the paper should not claim that the existing redistribution method is superior as-is.

The next method iteration should therefore stop treating residual redistribution as the main novelty. A stronger direction is:

> **Decoder-constrained, lesion/JND-aware post-hoc watermark projection for medical images.**

This reframes the method as a constrained post-processing controller around an existing robust watermark, rather than a hand-tuned redistribution heuristic.

## Literature Anchors To Use

### General Robust Image Watermarking

- **TrustMark**: current executable baseline. Keep it as the robust post-hoc encoder/decoder backbone and compare against its unmodified output. Prefer the ICCV 2025 citation when writing, with the older arXiv and implementation pages as supporting sources. Sources: https://openaccess.thecvf.com/content/ICCV2025/html/Bui_TrustMark_Robust_Watermarking_and_Watermark_Removal_for_Arbitrary_Resolution_Images_ICCV_2025_paper.html, https://arxiv.org/abs/2311.18297, and https://opensource.contentauthenticity.org/docs/trustmark/
- **HiDDeN**: establishes encoder-decoder watermarking with differentiable distortions. Useful for explaining robustness training and why we avoid retraining in this project. Source: https://arxiv.org/abs/1807.09937
- **StegaStamp**: shows physically robust image watermarking under geometric/photometric transformations. Useful for attack taxonomy and robustness framing. Source: https://openaccess.thecvf.com/content_CVPR_2020/html/Tancik_StegaStamp_Invisible_Hyperlinks_in_Physical_Photographs_CVPR_2020_paper.html
- **Stable Signature** and **Tree-Ring Watermarks**: generator-integrated diffusion watermarking references. Use them as contrast: strong provenance, but they require generator-side access or modification, which this project avoids. Sources: https://arxiv.org/abs/2303.15435 and https://arxiv.org/abs/2305.20030
- **SynthID-style watermarking**: industry-scale generative image watermarking reference. Use only for high-level provenance motivation, not as a directly reproducible baseline unless public code/checkpoints are available.
- **WAM / MaskWM / SEAL**: 2025 localized, mask-guided, and semantic-aware watermarking references. They raise the novelty bar: MedTrace must not be written as merely "mask the lesion"; the actual contribution must be the low-cost post-hoc medical adaptation and decode-gated feasible-point selection. Sources: https://openreview.net/forum?id=IkZVDzdC8M, https://arxiv.org/abs/2504.12739, and https://arxiv.org/abs/2503.12172
- **VINE / W-Bench and diffusion-editing attacks**: 2025 robustness references for richer attack design, including editing/removal/regeneration stress tests. Sources: https://openreview.net/forum?id=16O8GCm8Wn and https://arxiv.org/abs/2410.18775

### Medical / ROI-Aware Watermarking

- **ROI/RONI medical image watermarking**: use as the medical precedent for preserving diagnostic regions while hiding payload or authentication data outside critical anatomy.
- **JND / perceptual masking watermarking**: use as the signal-processing precedent for spatially adaptive embedding strength. In this project, JND should be conditioned by lesion masks and texture, not used as a generic image-quality metric.
- **MedSign / pathology-aware adaptive watermarking**: direct medical-AI watermarking comparator. It uses pathology localization from diffusion cross-attention and LDM decoder optimization, so our differentiator must be generator-agnostic post-hoc control. Source: `Pathology-Aware Adaptive Watermarking for Text-Driven Medical Image Synthesis`, https://arxiv.org/abs/2503.08346
- **MIAD-MARK-style medical adversarial / provenance watermarking**: keep as a direct medical-AI watermarking comparator when the exact paper metadata is verified. The differentiator must be explicit: this project is post-hoc, generator-agnostic, and evaluates lesion preservation and downstream/proxy clinical stability.
- **Medical ROI/RONI requirements and reversible watermarking surveys**: use as precedent for separating protection/diagnostic zones from insertion zones. Sources: https://pmc.ncbi.nlm.nih.gov/articles/PMC3597963/ and https://pmc.ncbi.nlm.nih.gov/articles/PMC4190825/

## Proposed Method Upgrade

### Name

Working code name: `LCDP`.

Paper-safe name after Claude review: **decode-gated lesion/JND adaptation** or **domain-constrained post-hoc watermark adaptation**.

Avoid emphasizing the word **projection** unless the implementation adds a true projection operator, differentiable relaxation, or optimizer with a defensible selection/convergence rationale. Otherwise reviewers may correctly interpret it as rebranded parameter search.

### Core Idea

Given a base watermark output `I_w = TrustMark(I, payload)`, compute residual `r = I_w - I`. Instead of simply scaling `r` in lesion regions or redistributing it by texture, solve a bounded projection problem:

```text
minimize     D_lesion(I + r', I) + lambda_bg * D_visible_bg(I + r', I)
subject to   Decode(I + r') passes clean decode gate
             Decode(A_k(I + r')) passes selected robustness gates
             |r'| <= epsilon and r' obeys a lesion/JND spatial budget
```

In practice, avoid differentiating through TrustMark unless feasible. Use a low-cost black-box candidate-selection controller:

1. Start from the TrustMark residual.
2. Apply lesion/JND masks to propose candidate attenuation/projection maps.
3. Evaluate decode on clean plus a small attack set such as JPEG70/JPEG50.
4. Accept only candidates that preserve decode above the hard gate.
5. Among accepted candidates, choose the one minimizing lesion ROI distortion and lesion-analysis proxy drift.

### Why This Is Stronger Than Current Redistribution

- Decode preservation becomes a hard constraint, addressing the concern that residual movement destroys the watermark signal.
- The method searches for feasible operating points instead of assuming texture redistribution is automatically beneficial.
- The lesion/JND map gives a medical-image-specific reason for where distortion is allowed.
- The paper claim can become: **we characterize and find the best lesion-preserving feasible point under a fixed robust watermark decoder**, not “our heuristic always dominates.”

Claude review verdict on this pivot: `pass-with-fixes`. The direction is credible only if it demonstrates separation from plain mask scaling or is honestly reframed as an analysis/benchmark result.

## Immediate Experiments

### E1: Decode-Constrained Projection Gate

Run on `smoke32` first:

- Baselines:
  - vanilla TrustMark
  - uniform weakening
  - plain mask scaling
  - current texture redistribution
- New method:
  - `LCDP-search`: black-box search over lesion attenuation, background compensation, JND cap, and optional low-frequency preservation
- Hard acceptance:
  - clean decode must not fall below selected baseline by more than a small tolerance
  - JPEG70 decode must remain above the same selected baseline or explicitly report the tradeoff frontier
- Metrics:
  - ROI MSE
  - ROI energy fraction
  - lesion proxy Jaccard drift
  - PSNR/SSIM
  - clean/JPEG decode match

### E2: Crossover Frontier Re-analysis

Use the existing frontier tooling, but evaluate feasible-envelope expansion with decode constraints:

- Compare accepted candidate sets only.
- Report whether `LCDP-search` adds new Pareto points where decode is preserved and lesion/proxy drift is lower.
- If no new point exists, write the paper as a negative/diagnostic boundary result rather than overclaiming.

### E2B: 2025-Literature Ablation Grid

Run only after the current `smoke32` LCDP gate finishes. The goal is to show that our improvement is not simply another mask-aware heuristic, given 2025 WAM/MaskWM/SEAL and MedSign.

Minimum variants:

- binary lesion mask only
- soft lesion mask
- soft lesion + texture/JND
- soft lesion + texture/JND + decode gate
- full LCDP with background compensation
- full LCDP with residual cap

Required outputs:

- `candidate_metrics.csv` for every candidate
- ablation heatmap over two knobs
- per-image ROI/proxy box or violin plot
- residual heatmap grid with lesion overlays

### E3: Synthetic Scope Check

Use a small generated-medical-image or synthetic-style subset only after E1 shows a feasible point. If no generated dataset is local, create a bounded style-transfer/synthetic proxy and clearly label it as scope-limited.

## Remote GPU 232 Deployment Plan

`232` can execute SSH commands and has an A100, but it currently lacks the project tree, data, conda, and the dedicated environment. Use it only after preparing:

1. Sync the project code excluding `.venv-medtrace`, large eval outputs, and caches.
2. Sync only the required ISIC split/images/masks first (`smoke32`, then `validation100` if needed).
3. Create an isolated environment on 232, preferably under `/data/wyt/envs/medtrace-aris`.
4. Verify TrustMark encode/decode smoke on 232.
5. Launch only one GPU job at a time because 232 has one visible A100.

## Claim Boundary After Upgrade

Allowed if E1 succeeds:

> A generator-agnostic post-hoc controller can find decode-preserving watermark residual projections that reduce lesion-region distortion and lesion-proxy drift relative to unmodified robust watermarking, under bounded attacks and fixed public data.

Not allowed without more evidence:

> The method is clinically safe.
> The method universally outperforms all mask scaling baselines.
> The method works for all AI-generated medical images.
> Residual redistribution alone is the key innovation.
