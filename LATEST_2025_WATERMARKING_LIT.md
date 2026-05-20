# Latest 2025 Watermarking Literature Notes

**Date**: 2026-05-09  
**Purpose**: Track 2025 papers that should directly shape the next MedTrace-ARIS method, experiment plan, and BIBM manuscript.

## Search Scope

The local arXiv API helper hit HTTP 429 / timeout during this pass, so the screening used direct web search plus primary paper pages where available. The sources below are prioritized because they are recent and directly relevant to one of four needs:

- medical-image-specific watermarking and diagnostic-region preservation
- localized or mask-guided watermark embedding / extraction
- robustness against image editing and watermark removal
- BIBM-style experiment richness and paper-ready figures

## Highest-Priority 2025 Papers

### MedSign: Pathology-Aware Adaptive Watermarking

- **Source**: `Pathology-Aware Adaptive Watermarking for Text-Driven Medical Image Synthesis`, arXiv `2503.08346`, MICCAI 2025.
- **Links**:
  - https://arxiv.org/abs/2503.08346
  - https://papers.miccai.org/miccai-2025/0673-Paper0428.html
  - https://github.com/MICV-yonsei/MedSign
- **Key idea**: watermark strength is adjusted using pathology localization maps derived from diffusion cross-attention, and watermarking is integrated through LDM decoder optimization.
- **Use for our paper**: this is the closest 2025 medical-AI watermarking comparator. Our differentiator must be explicit: **post-hoc, generator-agnostic, no generator/decoder modification**, and evaluated with lesion masks / proxy diagnosis preservation.
- **Experiment lesson**: MICCAI reviews criticize arbitrary parameters and limited disease-impact evaluation. Our BIBM experiments should therefore include clear ablations, lesion-proxy drift, and avoid unexplained thresholds.

### WAM: Watermark Anything With Localized Messages

- **Source**: ICLR 2025, `Watermark Anything With Localized Messages`.
- **Link**: https://openreview.net/forum?id=IkZVDzdC8M
- **Key idea**: localized watermarking where the extractor can segment watermarked regions and recover hidden messages from local areas, including edited or spliced images.
- **Use for our paper**: supports the claim that watermarking should be spatially aware, not only whole-image. We should cite it to justify local/ROI-aware evaluation and partial-region robustness.
- **Boundary**: WAM is a trained model; it is not a low-cost baseline for us unless we later decide to run its released code. For now it is a conceptual and experimental-design reference.

### MaskWM: Mask Image Watermarking

- **Source**: `Mask Image Watermarking`, arXiv `2504.12739`, NeurIPS 2025.
- **Link**: https://arxiv.org/abs/2504.12739
- **Key idea**: mask-guided watermarking with global/local extraction and explicit local embedding variants.
- **Use for our paper**: strengthens the case that a binary mask alone is not enough; we need ablations separating binary lesion mask, soft lesion mask, texture/JND weighting, and decode gating.
- **Boundary**: MaskWM trains a watermark model. Our paper should not imply comparable training-scale novelty; instead, position MedTrace as a post-hoc adaptation layer around a frozen watermarker.

### TrustMark: Robust Watermarking and Watermark Removal

- **Source**: ICCV 2025 version of TrustMark.
- **Links**:
  - https://openaccess.thecvf.com/content/ICCV2025/html/Bui_TrustMark_Robust_Watermarking_and_Watermark_Removal_for_Arbitrary_Resolution_Images_ICCV_2025_paper.html
  - https://opensource.contentauthenticity.org/docs/trustmark/
- **Key idea**: robust watermarking and watermark removal for arbitrary-resolution images.
- **Use for our paper**: use as the frozen backbone and direct baseline. The ICCV 2025 version is the canonical citation, not just the older arXiv preprint.
- **Experiment lesson**: include `TrustMark.remove_watermark` or the nearest available removal path in the robustness/removal attack suite if runtime allows.

### VINE / W-Bench

- **Source**: ICLR 2025, `Robust Watermarking Using Generative Priors Against Image Editing: From Benchmarking to Advances`, arXiv `2410.18775`.
- **Links**:
  - https://openreview.net/forum?id=16O8GCm8Wn
  - https://arxiv.org/abs/2410.18775
  - https://github.com/Shilin-LU/VINE
- **Key idea**: W-Bench evaluates watermark robustness under image regeneration, global editing, local editing, image-to-video, and conventional distortions; VINE improves robustness using generative priors and frequency/editing observations.
- **Use for our paper**: adopt W-Bench-style attack categories in a bounded medical setting: JPEG, blur, resize, crop/local edit, regeneration-style attack if cheap.
- **Boundary**: VINE uses SDXL-Turbo and training/fine-tuning machinery, so it is likely too expensive as the main path. It can be a strong related-work and attack-design reference.

### SEAL: Semantic Aware Image Watermarking

- **Source**: ICCV 2025 / arXiv `2503.12172`.
- **Links**:
  - https://arxiv.org/abs/2503.12172
  - https://openaccess.thecvf.com/content/ICCV2025/papers/Arabi_SEAL_Semantic_Aware_Image_Watermarking_ICCV_2025_paper.pdf
- **Key idea**: watermark verification is conditioned on image semantics, helping resist forgery or content-insertion attacks.
- **Use for our paper**: justifies the broader direction of content-aware watermarking. For MedTrace, the content-aware signal should be medical: lesion masks, diagnostic regions, and lesion-proxy stability.
- **Boundary**: SEAL is generator-oriented and semantic-key-based; do not present it as a direct post-hoc medical baseline.

### WaterFlow

- **Source**: `WaterFlow: Learning Fast & Robust Watermarks using Stable Diffusion`, arXiv `2504.12354`.
- **Link**: https://arxiv.org/abs/2504.12354
- **Key idea**: uses stable-diffusion latent/frequency mechanisms for fast robust visual watermarking.
- **Use for our paper**: compare against the broader trend of using pretrained generative priors for watermarking.
- **Boundary**: it is not aligned with the user constraint to avoid high-cost generator-family routes as the primary method.

### Diffusion Editing Attacks Against Robust Watermarks

- **Sources**:
  - `Diffusion-Based Image Editing for Breaking Robust Watermarks`, arXiv `2510.05978`, https://arxiv.org/abs/2510.05978
  - `Diffusion-Based Image Editing: An Unforeseen Adversary to Robust Invisible Watermarks`, arXiv `2511.05598`, https://arxiv.org/abs/2511.05598
  - `On the Information-Theoretic Fragility of Robust Watermarking under Diffusion Editing`, arXiv `2511.10933`, https://arxiv.org/abs/2511.10933
- **Key idea**: diffusion-based regeneration/editing can erase or severely degrade robust invisible watermarks while preserving visual content.
- **Use for our paper**: add diffusion editing / regeneration as a **stress-test**, not a guaranteed pass criterion for the first BIBM submission.
- **Boundary**: if we include this, report it as a hard attack frontier. Do not claim robustness against diffusion regeneration unless data supports it.

## 2025 Medical Watermarking Context

### Encrypted / Zero-Watermarking Medical Images

- **Source example**: `A watermarking framework for encrypted medical images via HC chaotic system and deep learning`, Scientific Reports 2025.
- **Link**: https://www.nature.com/articles/s41598-025-19790-1
- **Use for our paper**: cite as evidence that medical watermarking remains active in 2025, but distinguish it from AI-generated-image provenance and post-hoc robust invisible watermarking.

### Secure Medical Image Fusion / Dual Watermarking

- **Source example**: `Secure healthcare data management using multimodal image fusion and dual watermarking`, Scientific Reports 2025.
- **Link**: https://www.nature.com/articles/s41598-025-93544-x
- **Use for our paper**: background only. It supports medical data integrity motivation but does not address lesion-preserving AI-image provenance.

### ROI/RONI Medical Image Transmission

- **Source example**: `Ensuring integrity and security of medical image transmission in IoMT using highly imperceptible and robust watermarking approach`, Scientific Reports 2025.
- **Link**: https://www.nature.com/articles/s41598-025-11023-9
- **Use for our paper**: supports the diagnostic-region preservation convention. This is useful for motivating lesion/RONI-style constraints in the medical domain.

## Method Implications

The 2025 literature supports a stronger method direction than residual redistribution:

1. **Medical pathology preservation is now a known reviewer expectation** because MedSign explicitly frames watermarking around disease-region preservation.
2. **Localized/mask-aware watermarking is now mainstream** via WAM and MaskWM, so our novelty cannot be merely "use a mask."
3. **Decode-gated candidate selection is defensible** if presented as low-cost post-hoc adaptation, but it needs empirical separation from plain mask scaling.
4. **Robustness should include editing/removal-style attacks** inspired by W-Bench and diffusion-editing attack papers, but those can be staged after the main lesion/ROI gate.

## Experiment Additions To Request From ARIS

Add these before paper drafting:

- **Ablation grid**: binary mask, soft mask, texture/JND map, decode gate, background compensation, residual cap.
- **Robustness curves**: JPEG quality series, blur series, resize/crop series, and a bounded regeneration/editing stress test if feasible.
- **Localized evidence**: residual heatmaps, ROI/background residual histograms, lesion-boundary zooms.
- **Distribution plots**: per-image ROI MSE / lesion-proxy drift box or violin plots, not only mean tables.
- **Frontier plots**: decode rate vs ROI MSE or proxy drift, with plain mask scaling and LCDP-search on the same axes.

## Writing Implications

Recommended paper claim:

> A low-cost, generator-agnostic post-hoc controller can adapt a frozen robust watermark to medical images by using lesion/JND constraints and decode-gated candidate selection, reducing diagnostic-region distortion under matched decode gates.

Claims to avoid unless later experiments support them:

- "Residual redistribution is the core contribution."
- "The method is clinically safe."
- "The method is robust to diffusion regeneration attacks."
- "The method is superior to MedSign, WAM, MaskWM, SEAL, or VINE in their own settings."
