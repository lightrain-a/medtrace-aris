# Data Plan

## Decision

**Primary real-image evaluation dataset: ISIC 2018 Task 1 lesion segmentation**

**Secondary synthetic-image scope check: Cancer-Net SCa-Synth synthetic dermoscopy subset**

Primary references:

- ISIC 2018 landing page: <https://challenge.isic-archive.com/landing/2018/>
- ISIC 2018 challenge paper: <https://arxiv.org/abs/1902.03368>

Synthetic references:

- Cancer-Net SCa-Synth paper: <https://arxiv.org/abs/2411.05269>
- Cancer-Net SCa-Synth project page: <https://github.com/catai9/Cancer-Net-SCa-Synth>

This plan keeps the low-cost lesion-mask-supervised path as the main evaluation route while explicitly covering the reviewer’s valid concern that the paper title targets **AI-generated medical images**.

## Why ISIC 2018 Task 1 Is The Primary Launch Dataset

The project needs:

- clinically meaningful lesion content
- explicit ROI supervision
- low-cost local feasibility
- compatibility with lesion-preservation and robustness metrics

ISIC 2018 Task 1 remains the cleanest first-stage choice because the challenge ecosystem provides around:

- `~2,594` training images with lesion masks
- a standard biomedical benchmark context
- direct lesion-boundary supervision

That is far more suitable for validating the lesion-preservation claim than a natural-image watermarking benchmark.

## Real-Image Evaluation Protocol

### Phase A: smoke test

- `n = 32` images
- goal: validate ingestion, mask alignment, encode/decode, residual metrics, and attack code

### Phase B: first quantitative pilot

- target: `n >= 512`
- preferred extension: full Task 1 training split once runtime is stable
- fixed random seed with a published image ID list

Outputs to measure:

- global PSNR / SSIM / LPIPS
- lesion-region MSE / PSNR
- background-region MSE
- residual energy fraction inside lesion mask
- clean decode success
- attacked decode success
- 95% bootstrap confidence intervals over images

### Phase C: segmentation-preservation proxy

Use a fixed public lesion segmenter on clean and watermarked images, then report:

- predicted-mask Jaccard against ground truth
- predicted-mask Dice against ground truth
- delta Jaccard / delta Dice relative to clean images
- threshold-Jaccard failure rate

Current preferred model:

- `SkinSAM`, because its public model card states the mask decoder was fine-tuned on combined ISIC and PH2 lesion masks

This block is part of the main package, not a deferred nice-to-have.

## Synthetic-Image Scope Check

The title-level framing needs at least one bounded evaluation on AI-generated dermoscopy-like images. The cheapest adequate route is to use a **public synthetic lesion dataset**, not to train a generator.

### Current preferred synthetic path

- Cancer-Net SCa-Synth subset, `n = 20-50`
- same post-hoc watermarking and decode protocol
- same mild-attack suite

### Metrics on the synthetic subset

- clean decode success
- attacked decode success
- global PSNR / SSIM / LPIPS
- optional segmentation-proxy drift if synthetic masks or reliable pseudo-masks are available

This block is a **scope check**, not the main lesion-preservation evidence source.

## Why Real Images Are Still Acceptable For The Main Mechanism Test

The end goal is watermarking **AI-generated** medical images, but the main mechanism can and should first be validated on real lesion images because:

- the watermarking step is strictly post-hoc
- lesion preservation is easiest to validate where trusted lesion masks already exist
- the first question is whether ROI-aware residual control works at all

The synthetic subset is therefore added as a bounded transfer check, not as a replacement for ROI-supervised real-image evaluation.

## Dataset Layout Plan

Canonical storage root:

- `/data/wyt/datasets/medtrace-aris`

Planned local structure:

```text
/data/wyt/datasets/medtrace-aris/
  isic2018/
    images/
    masks/
    metadata/
    splits/
  cancernet_sca_synth/
    images/
    masks/
    metadata/
    splits/
```

Planned split files:

- `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke32.txt`
- `/data/wyt/datasets/medtrace-aris/isic2018/splits/pilot512.txt`
- `/data/wyt/datasets/medtrace-aris/isic2018/splits/full_train.txt`
- `/data/wyt/datasets/medtrace-aris/cancernet_sca_synth/splits/synth25.txt`

## Fallbacks

### Fallback 1: ISIC 2017 / 2016 segmentation data

If ISIC 2018 retrieval fails or the current links are inconsistent, use the nearest official ISIC segmentation release with masks.

### Fallback 2: PH2

If the ISIC path is blocked entirely, use PH2 or the nearest public dermoscopy dataset with lesion masks and document the substitution.

### Fallback 3: alternate public synthetic dermoscopy source

If Cancer-Net SCa-Synth is unavailable, use the nearest public synthetic dermoscopy source strictly as a title-scope check and document the swap explicitly.

## Risks

### Risk: real dermoscopy is not the same as AI-generated medical imagery

Correct. That is why the package now has two layers:

- real masked dermoscopy for the main lesion-preservation evidence
- a bounded synthetic dermoscopy subset for generated-image scope support

### Risk: synthetic ROI information may be weak

Accepted. Synthetic conclusions should remain narrower than the real-image ROI conclusions unless reliable masks are available.

### Risk: `n = 512` still looks smaller than the full dataset

That is acceptable for the first measured table if the pipeline is still stabilizing, but the preferred endpoint remains the full Task 1 training split because the method is inference-only.

## Immediate Implication

Prototype execution should start on **ISIC 2018 Task 1**, then add the smallest viable **Cancer-Net SCa-Synth** subset before making any broad claim about AI-generated medical images.

Current SCa-Synth status: `synth25` is staged under `/data/wyt/datasets/medtrace-aris/cancernet_sca_synth` with 25 generated dermoscopy images, deterministic pseudo masks, a source manifest, and source tree SHA `f6b7c320815d1efa93a5c79a989a8461bd89dcc8`. The public staged repository exposes generated images but not GT lesion segmentation masks, so synthetic ROI metrics are title/scope evidence only.

## Sources

- ISIC 2018 landing page: <https://challenge.isic-archive.com/landing/2018/>
- ISIC challenge stats page: <https://challenge.isic-archive.com/stats/>
- ISIC 2018 challenge paper: <https://arxiv.org/abs/1902.03368>
- SkinSAM model card: <https://huggingface.co/ahishamm/skinsam>
- Cancer-Net SCa-Synth paper: <https://arxiv.org/abs/2411.05269>
