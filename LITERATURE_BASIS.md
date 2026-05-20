# Literature Basis For MedTrace ARIS

**Date**: 2026-05-09  
**Purpose**: Keep a paper-ready list of references that justify the method pivot and comparison framing.

## Current Method Position

The defensible direction is **decode-gated, lesion/JND-aware post-hoc watermark adaptation**. It should be presented as a generator-agnostic adaptation layer around an existing robust image watermarker, not as a new end-to-end watermark network and not as a formally optimal projection method unless later evidence supports that.

## Core Backbone And Robust Watermarking References

### TrustMark

- **Use in this project**: executable robust post-hoc backbone.
- **Why it matters**: provides the frozen encoder/decoder that lets the project focus on medical adaptation instead of training a watermark model.
- **Paper/source**: ICCV 2025 `TrustMark: Robust Watermarking and Watermark Removal for Arbitrary Resolution Images`, plus earlier arXiv `2311.18297`.
- **Links**:
  - https://openaccess.thecvf.com/content/ICCV2025/html/Bui_TrustMark_Robust_Watermarking_and_Watermark_Removal_for_Arbitrary_Resolution_Images_ICCV_2025_paper.html
  - https://arxiv.org/abs/2311.18297
- **Implementation/source**: https://opensource.contentauthenticity.org/docs/trustmark/

### HiDDeN

- **Use in this project**: canonical learned encoder/decoder watermarking reference.
- **Why it matters**: supports the standard robustness framing with differentiable distortion/noise layers, but differs because it requires training a watermark model.
- **Paper/source**: `HiDDeN: Hiding Data With Deep Networks`, arXiv `1807.09937`, https://arxiv.org/abs/1807.09937

### StegaStamp

- **Use in this project**: robust invisible payload reference under physical/geometric distortions.
- **Why it matters**: useful for attack taxonomy and for explaining why robustness needs to be measured under transformations, not only clean decode.
- **Paper/source**: `StegaStamp: Invisible Hyperlinks in Physical Photographs`, CVPR 2020, https://openaccess.thecvf.com/content_CVPR_2020/html/Tancik_StegaStamp_Invisible_Hyperlinks_in_Physical_Photographs_CVPR_2020_paper.html

## Generator-Integrated Watermarking Contrast

### Stable Signature

- **Use in this project**: contrast with generator-integrated approaches.
- **Why it matters**: strong provenance for latent diffusion outputs, but requires model/generator-side access and is therefore not the same deployment setting as post-hoc watermarking.
- **Paper/source**: `The Stable Signature: Rooting Watermarks in Latent Diffusion Models`, arXiv `2303.15435`, https://arxiv.org/abs/2303.15435

### Tree-Ring Watermarks

- **Use in this project**: contrast with sampling-process / diffusion-specific watermarking.
- **Why it matters**: highlights that many high-profile AI-image watermark methods are white-box to the generator or sampling process.
- **Paper/source**: `Tree-Ring Watermarks: Fingerprints for Diffusion Images that are Invisible and Robust`, arXiv `2305.20030`, https://arxiv.org/abs/2305.20030

### VINE / W-Bench

- **Use in this project**: recent 2025 reference for robustness against image editing and regeneration-style attacks.
- **Why it matters**: W-Bench-style categories help design a richer robustness suite than JPEG-only testing. VINE itself uses generative priors and is probably too costly for the main route, but its evaluation taxonomy is valuable.
- **Paper/source**: ICLR 2025 `Robust Watermarking Using Generative Priors Against Image Editing: From Benchmarking to Advances`, arXiv `2410.18775`, https://openreview.net/forum?id=16O8GCm8Wn and https://arxiv.org/abs/2410.18775

### WAM / MaskWM / SEAL

- **Use in this project**: 2025 evidence that localized, mask-guided, and semantic/content-aware watermarking are now mainstream.
- **Why it matters**: these papers raise the novelty bar. Our paper cannot claim novelty from "using a mask" alone; it needs decode-gated medical adaptation and lesion/proxy evidence.
- **Sources**:
  - ICLR 2025 `Watermark Anything With Localized Messages`, https://openreview.net/forum?id=IkZVDzdC8M
  - NeurIPS 2025 `Mask Image Watermarking`, arXiv `2504.12739`, https://arxiv.org/abs/2504.12739
  - ICCV 2025 `SEAL: Semantic Aware Image Watermarking`, arXiv `2503.12172`, https://arxiv.org/abs/2503.12172

## Medical AI Watermarking Comparators

### MedSign / Pathology-Aware Adaptive Watermarking

- **Use in this project**: closest conceptual comparator for pathology-aware medical image watermarking.
- **Why it matters**: it uses pathology localization from diffusion cross-attention and LDM decoder optimization, whereas this project targets the black-box post-hoc setting after image generation.
- **Paper/source**: `Pathology-Aware Adaptive Watermarking for Text-Driven Medical Image Synthesis`, arXiv `2503.08346`, https://arxiv.org/abs/2503.08346
- **Venue/source note**: MICCAI 2025 open-access page is available at https://papers.miccai.org/miccai-2025/0673-Paper0428.html

### Latest 2025 Literature Tracking

- **Use in this project**: the detailed screening notes for 2025 papers are maintained separately so ARIS can update them without bloating this core reference file.
- **File**: `LATEST_2025_WATERMARKING_LIT.md`

### MIAD-MARK

- **Use in this project**: direct medical-AI watermarking / adversarial watermarking comparator, pending exact metadata verification.
- **Why it matters**: helps position the project against medical-image-specific watermarking rather than only generic watermarking.
- **Caution**: verify exact title/authors/venue before adding to BibTeX or citing in final paper text.

## Medical ROI / RONI And Diagnostic Preservation

### ROI/RONI Medical Watermarking

- **Use in this project**: medical rationale for protecting diagnostic regions while placing watermark energy in safer/non-critical regions.
- **Why it matters**: prevents overclaiming novelty; ROI/RONI is established prior art, so the novelty must be post-hoc learned-watermark adaptation under decode gates.
- **Focused memo**: `BACKGROUND_RONI_WATERMARKING_LIT.md` records recent ROI/RONI watermarking, MedSign pathology-aware watermarking, WAM/MaskWM localized watermarking, and background-only adversarial perturbation evidence.
- **Source examples**:
  - https://pmc.ncbi.nlm.nih.gov/articles/PMC3597963/
  - https://pmc.ncbi.nlm.nih.gov/articles/PMC4190825/

### JND / Perceptual Masking Watermarking

- **Use in this project**: basis for lesion/JND spatial budget maps.
- **Why it matters**: supports a more principled alternative to plain binary lesion scaling by using local perceptual capacity and texture.
- **Caution**: generic JND is not enough for BIBM. It must be conditioned by lesion/diagnostic masks and validated with lesion proxy drift.

## Paper Framing Implications

Allowed framing:

- Generator-agnostic post-hoc watermark adaptation.
- Decode-gated lesion/JND budget selection.
- Medical ROI robustness-fidelity Pareto characterization.
- Complement to white-box generator-integrated watermarking.

Avoided framing:

- First medical watermarking method.
- Optimal projection or formal constrained optimization without proof.
- Universal clinical safety.
- Superiority over generator-integrated methods in their own setting.
