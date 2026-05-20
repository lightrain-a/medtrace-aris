# Problem Definition

## Problem Anchor

### Bottom-line problem

Embed an invisible, robust, decodable watermark into **AI-generated medical images** in a way that preserves lesion regions and diagnostically relevant structure, while still supporting traceability after common laundering or image-processing attacks.

### Must-solve bottleneck

Generic robust watermarking methods treat all pixels as roughly equivalent. In medical images, that is unsafe because the distortion budget should not be spent uniformly:

- perturbing lesion ROI is more clinically dangerous than perturbing benign background
- a watermark that remains robust but alters lesion appearance is not acceptable
- a watermark that is lesion-safe but too fragile is also not useful for traceability

The bottleneck is therefore the **trade-off between watermark robustness and lesion-sensitive distortion placement**.

### Non-goals

This project does **not** aim to:

- retrain the base image generator
- build a new text-to-image medical generator
- sabotage unauthorized diagnosis in the style of adversarial anti-analysis watermarking
- solve full provenance infrastructure deployment

### Hard constraints

- post-hoc embedding is preferred
- low-cost pilot first
- no reuse of existing user conda environments
- no environment bootstrap before baseline selection and dependency inspection
- avoid generator finetuning, pruning, distillation, or heavy retraining unless clearly justified later

### Success condition

A first-stage success is a method that, relative to vanilla post-hoc watermarking:

- reduces lesion-region perturbation materially
- preserves clean-image decode success
- retains useful robustness under specified mild attacks
- keeps global visual quality competitive
- preserves a fixed lesion-analysis proxy better than vanilla watermarking

## Formal Task

Let:

- `x` be a medical image
- `m` be a lesion / ROI mask, where `m = 1` denotes clinically sensitive pixels
- `b` be a payload bit string
- `W(x, b)` be a baseline post-hoc watermarking function
- `D(y)` be the decode function applied to a candidate watermarked image `y`

We seek a post-processor `G` such that:

`y = G(x, W(x, b), m)`

and the resulting `y` satisfies:

1. **Traceability**: `D(y)` recovers `b` with high probability
2. **Lesion preservation**: distortion inside `m` is lower than a generic baseline
3. **Visual quality**: global image quality remains high
4. **Robustness**: decode remains reliable after practical image transformations

## Threat Model

### Protected asset

- AI-generated medical images that may be redistributed, screenshotted, recompressed, or lightly edited

### Intended verifier

- a party with access to the decoding algorithm and expected payload structure

### Adversary

The adversary may:

- strip metadata
- recompress images
- resize, blur, or add noise
- crop margins or make mild photometric adjustments
- attempt laundering through generic watermark-removal or image-restoration steps

The adversary is **not** assumed, in the first pilot, to have:

- lesion masks
- control over the original generator
- unlimited white-box optimization against the exact deployed system

## Biomedical Rationale

The paper is motivated by a biomedical failure mode rather than a generic multimedia one.

Key point:

- in medical imaging, invisible does not imply clinically safe

Even small perturbations can be unacceptable when they overlap:

- lesion boundaries
- pigment structures
- opacity patterns
- diagnostically meaningful texture

Therefore the core evaluation unit is not only whole-image fidelity but also **ROI-aware fidelity** plus a fixed clinical proxy.

## Pilot Assumptions

The first pilot makes the following assumptions explicit:

1. lesion masks are available at evaluation time from a public dataset
2. the watermarking step is post-hoc and independent of generator internals
3. real lesion images are an acceptable first proxy for testing lesion-aware embedding behavior
4. a bounded synthetic-image subset is still needed before claiming direct generated-image relevance
5. robustness can first be tested under specified mild laundering attacks before broader stress testing
6. a fixed public lesion segmenter can serve as the first clinical proxy

These assumptions are acceptable for the initial BIBM-oriented prototype because they directly test whether lesion-aware residual placement is technically viable.

## Evaluation Criteria

### Primary criteria

- decode success / bit recovery on clean images
- decode success after JPEG, blur, noise, resize, crop, and baseline-removal variants
- lesion-region distortion metrics
- background-region distortion metrics
- lesion-analysis proxy preservation

### Secondary criteria

- global PSNR / SSIM / LPIPS
- confidence intervals or paired significance summaries on per-image differences
- synthetic-scope validation on a public AI-generated lesion subset

## Claim Discipline

The paper must keep claim levels separate:

1. **Supported after the image-space pilot**
   - lesion-region distortion is reduced
   - clean decode remains usable
   - mild-attack traceability remains usable
2. **Supported only after the lesion-analysis proxy block**
   - lesion structure is better preserved for downstream lesion analysis
3. **Not supported without additional evidence**
   - full diagnostic safety
   - robustness against adaptive white-box laundering
   - generator-family generalization beyond the tested synthetic path

## Failure Criteria

The method should be considered inadequate if:

- decode fails on clean images too often
- robustness collapses relative to the baseline
- lesion-region distortion is not materially lower than vanilla watermarking
- improvements come only from making the watermark weak everywhere

## Positioning Against Nearby Work

### Versus `MIAD-MARK`

`MIAD-MARK` protects medical images by misleading unauthorized AI analysis. Our target is different:

- preserve diagnosis and lesion integrity
- enable traceability rather than adversarial degradation

### Versus `MedSign`

`MedSign` is pathology-aware but generator-integrated. Our target is:

- post-hoc
- generator-agnostic
- cheaper to deploy on already generated images

This is a deployment distinction, not a claim that pathology-aware protection itself is unique here.

## Immediate Design Implication

The method should not begin with a new watermark backbone. It should begin with a strong existing **post-hoc** watermark encoder/decoder and add a lesion-aware residual control layer on top.

That is why `TrustMark` was selected as the primary code path.
