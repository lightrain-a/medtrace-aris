# Background / RONI Watermarking Literature Memo

**Date**: 2026-05-10

## Why This Matters

The idea "do not add watermark noise to the diagnostic/foreground region; move the embedding budget into background or non-critical regions" is not speculative. It is a known design principle in medical-image watermarking, usually framed as ROI/RONI watermarking:

- ROI: diagnostically important region, should be preserved or minimally changed.
- RONI/NROI: region of non-interest, safer for embedding authentication bits, EHR payloads, or recovery information.

For this project, this is useful but also constraining: using a lesion mask alone is not novel. The paper contribution must be the post-hoc adaptation of a modern robust invisible watermarker under decode gates, not the basic ROI/RONI principle.

## Watermarking Papers

### 1. Scientific Reports 2025: Blind Region-Based Medical Image Watermarking

- Source: Priyanka Singh et al., "Ensuring integrity and security of medical image transmission in IoMT using highly imperceptible and robust watermarking approach", Scientific Reports 2025.
- URL: https://www.nature.com/articles/s41598-025-11023-9
- Key idea: partition medical image into ROI and RONI; embed patient EHR and tamper/recovery bits in RONI.
- Direct relevance: the paper explicitly states that no embedding is done in ROI to maintain integrity and visual quality.
- Reported result: average PSNR greater than 55 dB, SSIM approximately 1, BER approximately 0; across 40 multimodal medical images, PSNR and SSIM exceed 54 dB.
- Use in our paper: cite as recent medical watermarking evidence that diagnostic regions are conventionally protected and watermark energy is shifted to RONI/background.

### 2. MedSign / MICCAI 2025: Pathology-Aware Adaptive Watermarking

- Source: Chanyoung Kim et al., "Pathology-Aware Adaptive Watermarking for Text-Driven Medical Image Synthesis", MICCAI 2025.
- URL: https://papers.miccai.org/miccai-2025/0673-Paper0428.html
- PDF: https://papers.miccai.org/miccai-2025/paper/0428_paper.pdf
- Key idea: use pathology localization maps from diffusion cross-attention to regulate watermark placement, minimizing watermark in diagnostically important regions.
- Reported result on MIMIC-CXR-JPG: MedSign PSNR 39.71, SSIM 0.96, average bit accuracy 0.95; Stable Signature baseline PSNR 33.24, SSIM 0.92, average bit accuracy 0.89.
- Reported diagnostic impact on MIMIC-CXR-JPG: Stable Signature average diagnostic-confidence difference 5.08 percentage points; MedSign 0.59.
- Ablation insight: removing pathology preservation loss keeps bit accuracy similar but degrades PSNR and diagnostic confidence, supporting the trade-off between watermark robustness and diagnostic-region preservation.
- Use in our paper: closest modern medical-AI watermarking comparator. It supports the core principle, but differs because it modifies/fine-tunes the generation-side decoder; our method is post-hoc and generator-agnostic.

### 3. ROI-DR Ultrasound Watermarking

- Source: "Region of Interest-Based Tamper Detection and Lossless Recovery Watermarking Scheme (ROI-DR) on Ultrasound Medical Images".
- URL: https://pubmed.ncbi.nlm.nih.gov/28050716/
- Key idea: embed ROI bit information into RONI LSBs for authentication and recovery.
- Reported result: approximately 48 dB PSNR; robust to several tampering cases; tampered ROI can be recovered.
- Use in our paper: classical evidence that placing recovery/authentication payload in RONI is established and medically motivated.

### 4. Reversible RONI Watermarking for DICOM Authentication

- Source: Jasni Mohamad Zain and Malcolm Clarke, "Reversible Region of Non-Interest (RONI) Watermarking for Authentication of DICOM Images".
- URL: https://arxiv.org/abs/1101.1603
- Key idea: embed SHA-256 authentication information in RONI LSBs, then recover the original image and verify integrity.
- Use in our paper: early canonical RONI watermarking precedent.

### 5. Fully Reversible Watermarking in Medical Imaging

- Source: Aleš Roček et al., "A new approach to fully-reversible watermarking in medical imaging with breakthrough visibility parameters", Biomedical Signal Processing and Control 2016.
- URL: https://www.sciencedirect.com/science/article/pii/S1746809416300477
- Key idea: combine reversible, zero, and RONI watermarking; keep a major part of the image unchanged while protected.
- Reported scope: evaluated on 6000 medical images; the article highlights high PSNR and SSIM.
- Use in our paper: stronger historical evidence that ROI/RONI is not a new contribution.

### 6. WAM / ICLR 2025: Watermark Anything with Localized Messages

- Source: Tom Sander et al., "Watermark Anything with Localized Messages", ICLR 2025.
- URL: https://arxiv.org/abs/2411.07231
- Code: https://github.com/facebookresearch/watermark-anything
- Key idea: localized image watermarking; extractor segments watermarked/non-watermarked regions and recovers one or multiple messages.
- Reported result: WAM can locate watermarked areas in spliced images and extract distinct 32-bit messages with less than 1 bit error from multiple small regions no larger than 10% of the image surface.
- Use in our paper: supports the feasibility of local-region watermarking. It is not medical and is trained end-to-end, so it is a conceptual comparator rather than a direct baseline.

### 7. MaskWM / NeurIPS 2025: Mask Image Watermarking

- Source: Runyi Hu et al., "Mask Image Watermarking", NeurIPS 2025.
- URL: https://arxiv.org/abs/2504.12739
- Code/weights: https://huggingface.co/Runyi-Hu/MaskWM
- Key idea: mask-guided global/local watermark extraction and local watermark embedding. MaskWM-ED explicitly uses masks in the encoding stage to embed watermarks in designated local regions.
- Reported claim: state-of-the-art global/local extraction, localization, and multi-watermark embedding; 15x compute efficiency compared with WAM according to the abstract.
- Use in our paper: reinforces that mask-guided watermarking is now mainstream, so our novelty must be medical post-hoc adaptation plus fair decode/proxy evaluation.

## Adversarial / Background-Only Evidence

### 8. Noise or Signal: Backgrounds in Object Recognition

- Source: Kai Xiao et al., "Noise or Signal: The Role of Image Backgrounds in Object Recognition", ICLR 2021.
- URL: https://arxiv.org/abs/2006.09994
- Key idea: separate foreground and background signals on ImageNet and test model reliance on backgrounds.
- Reported result: models can learn nontrivial accuracy from background alone; with adversarially chosen backgrounds, models misclassify even with correctly classified foregrounds up to 87.5% of the time.
- Use in our paper: background can strongly affect downstream models, so moving watermark energy to background may preserve ROI pixels but still needs proxy/diagnostic checks.

### 9. Localized Adversarial Training

- Source: Eitan Rothberg et al., "Localized Adversarial Training for Increased Accuracy and Robustness in Image Classification", AdvML/KDD Workshop 2019.
- URL: https://arxiv.org/abs/1909.04779
- Key idea: create adversarial examples by imperceptibly altering image backgrounds.
- Reported result: localized adversarial training decreases accuracy loss on natural images and increases robustness to adversarial inputs on MNIST and CIFAR-10.
- Use in our paper: supports the concern that background-only perturbation can still affect classifiers. This is a cautionary analogy, not watermark evidence.

## Takeaway For MedTrace

The literature supports three concrete design rules:

1. It is defensible to suppress watermark residual in lesion ROI and move capacity to RONI/background; this is established in medical watermarking.
2. It is not enough to report ROI MSE. Background/RONI perturbations can still affect model outputs, so Jaccard Drop, learned proxy IoU drop, and diagnostic confidence drift are necessary.
3. The novel angle should be: post-hoc, generator-agnostic, robust-watermark adaptation with explicit decode gates and lesion/proxy evaluation. The paper should not claim novelty for "using ROI/RONI" alone.

