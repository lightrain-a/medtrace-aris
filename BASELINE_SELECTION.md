# Baseline Selection

## Decision

**Primary baseline/code path: `TrustMark`** (`external_candidates/trustmark`, upstream: <https://github.com/adobe/trustmark>)

**Secondary lightweight fallback / classical ablation baseline: `invisible-watermark`** (`external_candidates/invisible-watermark`, upstream: <https://github.com/ShieldMnt/invisible-watermark>)

The project will launch from `TrustMark` because it is the strongest public **post-hoc** invisible watermarking implementation that already exposes:

- frozen encode / decode / removal functionality
- explicit Python dependencies via `pyproject.toml` and `requirements.txt`
- no generator retraining requirement
- arbitrary-resolution image support
- a clean residual insertion point for lesion-aware post-processing

This satisfies the brief better than generator-integrated medical methods and better than fragile classical-only watermarking.

## Selection Constraints

The research brief requires:

- post-hoc watermarking whenever possible
- no retraining or modification of the base image generator
- low-cost pilot execution first
- explicit dependency inspection before environment bootstrap
- a code path that can accept lesion-aware constraints with limited surgery

## Candidate Shortlist

| Candidate | Public code | Medical relevance | Post-hoc | Easy lesion-aware insertion | Dependency clarity | Low-cost first run | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| `TrustMark` | Yes | Indirect | Yes | **High** | **High** | Medium | Strong robust encode/decode/removal stack; pretrained; residual can be spatially reweighted after encoding |
| `invisible-watermark` | Yes | Indirect | Yes | **High** | Medium | **High** | Very cheap classical frequency baseline; useful as fallback and ablation, but weaker robustness |
| `InvisMark` | Yes | Indirect | Yes | Medium | Medium | Low | Robust provenance-oriented watermarking, but practical first use depends on external checkpoints and a heavier torch stack |
| `MedSign` | No public code found | **High** | No | Low | Low | Low | Medical-specific and pathology-aware, but embeds during text-driven synthesis by tuning the decoder; violates the preferred post-hoc route |
| `MIAD-MARK` | No public code found | **High** | Yes-ish | Low | Low | Low | Goal is adversarially disrupting unauthorized AI diagnosis, not preserving diagnosis and traceability |

## Why `TrustMark` Wins

### 1. Best match to the hard constraints

`TrustMark` is the only shortlisted option that combines:

- public code
- explicit install metadata
- pretrained inference usage
- robust decode and removal support
- no need to alter or retrain a generator

That makes it the cleanest launch point for a BIBM paper whose novelty should come from **medical lesion preservation and traceability constraints**, not from rebuilding the watermark backbone from scratch.

### 2. Clean lesion-preserving insertion point

`TrustMark` returns a watermarked image directly. That lets us define:

- original image `x`
- baseline watermarked image `y_base`
- residual watermark signal `r = y_base - x`

Our method can then modulate `r` using lesion masks without retraining the encoder:

- suppress watermark energy inside lesion ROI
- reallocate some residual energy to non-lesion background
- search the smallest lesion-region perturbation that still preserves decode success

This is exactly the kind of low-cost post-hoc mechanism the brief prefers.

### 3. Better paper story than starting from a classical frequency-only baseline

Starting from `invisible-watermark` would make the prototype easy, but the paper story would be weaker:

- weaker robustness ceiling
- less provenance credibility
- less direct relevance to modern AI-generated image traceability

`TrustMark` provides a stronger robust-watermark backbone, while `invisible-watermark` remains useful as:

- a cheap sanity-check baseline
- a classical non-medical comparator
- a fallback if `TrustMark` environment setup or model download fails

## Rejected as Primary Baselines

### `MedSign`

`MedSign` is the closest conceptual paper, but it is not the right implementation launch point here:

- it is designed for **text-driven medical image synthesis**
- it uses diffusion cross-attention and **fine-tunes the LDM/VAE decoder**
- it is not a pure post-hoc embedding route

That makes it more relevant as a **related-work comparator** than as the baseline codebase for this mission.

### `MIAD-MARK`

`MIAD-MARK` is medical-image specific, but its objective is different:

- it intentionally degrades unauthorized AI analysis
- it emphasizes copyright/privacy protection through adversarial effects
- it does not align with our target of preserving lesion integrity and downstream diagnosis

So it is important for positioning, but it should not anchor the prototype.

## Baseline-First Dependency Inspection

The selected baseline was inspected before any environment creation.

### `TrustMark` dependency evidence

From `external_candidates/trustmark/python/pyproject.toml` and `requirements.txt`:

- `python >= 3.8.5`
- `torch >= 2.1.2`
- `torchvision >= 0.16.2`
- `lightning >= 2.0`
- `omegaconf >= 2.1`
- `numpy >= 1.20.0,<2.0.0`
- `einops >= 0.4.0`
- `six >= 1.9`

### Additional project-side utilities likely needed

These are not baseline requirements, but are expected for our pilot tooling:

- `scikit-image`
- `opencv-python`
- `pandas`
- `scipy`
- `matplotlib`

Environment creation will happen only after this artifact is accepted as the explicit code-path decision.

## Prototype Implication

The first implementation-oriented prototype will be:

1. load an ISIC lesion image and mask
2. apply frozen `TrustMark` encode to obtain `y_base`
3. compute watermark residual `r = y_base - x`
4. attenuate residual energy in lesion ROI using a soft mask
5. compensate on non-lesion regions to preserve decode reliability
6. decode the final image with the same frozen `TrustMark` decoder
7. compare against:
   - vanilla `TrustMark`
   - classical `invisible-watermark`

## Sources

- `TrustMark` repo: <https://github.com/adobe/trustmark>
- `TrustMark` paper: <https://arxiv.org/abs/2311.18297>
- `InvisMark` repo: <https://github.com/microsoft/InvisMark>
- `invisible-watermark` repo: <https://github.com/ShieldMnt/invisible-watermark>
- `MedSign` paper: <https://arxiv.org/abs/2503.08346>
- `MIAD-MARK` / earlier arXiv version: <https://arxiv.org/abs/2303.09858>
