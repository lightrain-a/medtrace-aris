# Related Work Summary

## Scope

This summary focuses on the comparison set that matters for the paper:

- robust **post-hoc** invisible watermarking
- medical-image-specific watermarking
- lesion / pathology preservation
- traceability for AI-generated medical images

## 1. General Robust Invisible Watermarking Baselines

### TrustMark

`TrustMark` is the strongest practical launch baseline in the public-code set for this mission.

Relevant properties:

- post-hoc image watermarking
- robust decode under common perturbations
- explicit removal / re-watermarking support
- arbitrary-resolution support

Its limitation here is that it is **not medical-aware**. It optimizes generic visual quality and robustness, but does not distinguish lesion ROI from background anatomy.

That creates a clean opening:

- keep the robust post-hoc backbone
- add lesion-aware residual control
- evaluate medical fidelity explicitly

Sources:

- paper: <https://arxiv.org/abs/2311.18297>
- code: <https://github.com/adobe/trustmark>

### invisible-watermark

`invisible-watermark` is a useful classical comparator based on DWT/DCT-style embedding, with an optional RivaGAN path.

Strengths:

- easy to run
- cheap CPU-based baseline
- clear frequency-domain behavior

Weaknesses:

- weaker robustness than modern learned robust watermarking
- no medical awareness
- weaker provenance story for a modern BIBM paper

Current project use:

- `T025` now includes a bounded DWT-DCT-SVD `smoke8` sanity baseline
- the result is useful for checking whether proxy-aware residual control is obviously `TrustMark`-specific
- it should remain secondary because `TrustMark` is the stronger modern primary backbone

Source:

- code: <https://github.com/ShieldMnt/invisible-watermark>

### InvisMark

`InvisMark` is directly motivated by AI-image provenance and robust invisible watermarking. It is more modern than classical frequency methods and conceptually close to traceability goals, but it appears heavier for first reproduction.

For this project, `InvisMark` is best treated as:

- an adjacent provenance family
- a reference point for robustness expectations
- not the cheapest first implementation path

Sources:

- paper: <https://arxiv.org/abs/2411.07795>
- code: <https://github.com/microsoft/InvisMark>

## 2. Medical-Image-Specific Watermarking Work

It is important to acknowledge that **ROI-aware medical watermarking is not new**. Classical medical watermarking literature has long used ROI / RONI separation, often in reversible or fragile integrity settings.

That means the novelty claim for this project must be narrow:

- not "first ROI-aware medical watermarking"
- instead, a **post-hoc robust traceability adapter** for modern invisible watermarking in the AI-generated medical-image setting

### MIAD-MARK

`MIAD-MARK` matters because it explicitly targets medical-image protection, but its objective is substantially different.

Its central idea is adversarial:

- watermark the image so unauthorized AI diagnosis becomes unreliable
- allow authorized recovery through key-based removal

That is useful for privacy and misuse prevention, but it is **not** the same as preserving clinically relevant structure while maintaining traceable authenticity.

Why it matters for positioning:

- proves medical-image-specific watermarking is a live problem
- provides a nearby medical comparator
- but its goal conflicts with our diagnosis-preserving goal

So the paper should frame itself as:

- not anti-analysis watermarking
- not adversarially sabotaging diagnosis
- instead, lesion-preserving traceability with minimal clinical distortion

Direct empirical comparison is currently not planned because no low-cost public reproduction path was identified in this mission. That limitation should be stated directly rather than hidden.

Sources:

- earlier public abstract/version: <https://arxiv.org/abs/2303.09858>
- IEEE landing page: <https://ieeexplore.ieee.org/document/10822032>

### MedSign

`MedSign` is the most important direct conceptual comparator.

What it does:

- pathology-aware adaptive watermarking for **text-driven medical image synthesis**
- derives pathology localization from diffusion cross-attention
- fine-tunes the LDM/VAE decoder so watermarking is integrated during generation

Why it is close:

- explicitly preserves clinically significant regions
- explicitly targets generated medical images

Why it is still different:

- it is **generator-integrated**, not strictly post-hoc
- it depends on synthesis-model internals
- it is tailored to text-conditioned generation pipelines

This is the clearest positioning gap:

- MedSign: pathology-aware, but tied to generator internals
- our target: pathology-aware **post-hoc** watermarking that can be applied to already generated images without changing the generator

This should be described as a **complementary deployment paradigm**, not as a claim that pathology-aware reasoning originated here. Direct empirical comparison is again limited by the lack of a public low-cost reproduction path for this mission.

Sources:

- arXiv: <https://arxiv.org/abs/2503.08346>
- MICCAI PDF: <https://papers.miccai.org/miccai-2025/paper/0428_paper.pdf>

## 3. Why Medical Image Watermarking Is Harder Than Generic Image Watermarking

Medical images are not just another image domain. Small perturbations can matter if they overlap clinically meaningful regions.

This concern is supported by the broader medical image synthesis literature. Cohen et al. showed that distribution-matching losses can hallucinate or suppress medically relevant features, underscoring that fidelity to pathology matters more than generic perceptual realism.

For this project, that implies:

- global PSNR/SSIM alone are insufficient
- watermark energy must be analyzed inside lesion ROI specifically
- a downstream lesion-analysis proxy is necessary

Source:

- Cohen et al. 2018: <https://arxiv.org/abs/1805.08841>

## 4. ROI/RONI And JND Budgeting As Method Context

Classical medical watermarking already separates diagnostically important regions from safer embedding regions. That prior art prevents overclaiming: lesion masks are not novel by themselves. The narrower contribution must be the post-hoc adaptation setting around a robust learned watermarker, with explicit decode gates and lesion/JND budget maps.

This separation also creates a reporting obligation. ROI/RONI methods do not make distortion disappear; they move more embedding energy into the region of non-interest so the diagnostically prioritized ROI is less perturbed. Therefore the validation100 result must report background MSE and PSNR beside ROI MSE and decode, and the main text should describe the improvement as an explicit **ROI-prioritized trade-off**. In the current package, proxy-aware LCDP reduces lesion ROI MSE and improves JPEG70 decode relative to plain mask scaling, but background MSE increases and global PSNR drops. That is acceptable only if the paper says the method reallocates distortion away from the lesion, not that it improves overall image quality.

A focused literature memo now records the closest supporting papers and numbers in `BACKGROUND_RONI_WATERMARKING_LIT.md`. The key evidence is: modern medical watermarking still embeds in RONI to protect ROI; MedSign 2025 adapts watermark placement away from pathology regions and reports lower diagnostic-confidence drift than Stable Signature; WAM and MaskWM show localized/mask-guided watermarking is feasible but also raise the novelty bar. The adversarial-background literature is a caution: background-only perturbations can still change model outputs, so our paper must keep lesion-proxy and learned-proxy checks rather than treating low ROI MSE as diagnostic safety.

JND and perceptual-masking watermarking provide the signal-processing precedent for spatially adaptive embedding strength. In this project, generic JND is not enough; it has to be conditioned by the lesion ROI and validated through ROI metrics plus a lesion-analysis proxy.

This framing supports the `LCDP-search` direction as **decode-gated lesion/JND candidate selection**, not as an optimal projection method. The current resized `smoke32` evidence shows a better decode/ROI operating point than plain mask scaling, but the deterministic lesion proxy drifts more. That means the literature-facing claim should emphasize a medical robustness-fidelity trade-off unless proxy-aware selection or a stronger fixed segmenter check closes the clinical-preservation gap.

## 5. Synthetic Dermoscopy As Evaluation Context

The current paper is not a medical generator paper, but it still needs a credible path for evaluating watermarking on **AI-generated** lesion images.

Relevant background:

- public synthetic dermoscopy resources now exist
- at least one recent open-access dataset, Cancer-Net SCa-Synth, is explicitly built from generative AI for skin-lesion classification support

This matters because it gives a practical bridge between:

- real-image ROI-supervised validation
- generated-image scope validation needed by the paper framing

Sources:

- Cancer-Net SCa-Synth paper: <https://arxiv.org/abs/2411.05269>
- Cancer-Net SCa-Synth project: <https://github.com/catai9/Cancer-Net-SCa-Synth>

## 6. Gap Statement

The literature leaves a useful opening:

1. Generic robust watermarking methods are strong on robustness, but not lesion-aware.
2. Medical-specific methods exist, but nearby examples either:
   - intentionally disrupt unauthorized AI analysis (`MIAD-MARK`), or
   - require generator-integrated decoder tuning (`MedSign`).
3. A practical post-hoc method for **already generated** medical images that preserves lesion regions and still supports robust traceability remains underdeveloped.
4. The literature also lacks a lightweight evaluation recipe tying robust watermarking to **decode-gated ROI/proxy safety metrics**.
5. The current evidence shows that simple mask scaling is a strong control, so any stronger adaptation claim must demonstrate value beyond binary ROI attenuation.

That is the gap this mission should target.

## 7. Positioning For A BIBM Paper

The BIBM-friendly contribution is not "another watermark model" in the abstract. It is a biomedical-AI systems contribution with:

- a clinically motivated threat model
- lesion-aware embedding constraints
- robust post-hoc traceability
- downstream lesion-analysis proxy evidence
- explicit differentiation from medical watermarking that disrupts diagnosis
- explicit go/no-go evidence against plain mask scaling when claiming lesion/JND candidate search as a method

That framing is stronger than a generic multimedia security paper because it ties the method to a biomedical failure mode.

## 8. Experiment-Design Update From 2025 Literature

The 2025 watermarking literature raises the bar for the experiment section. MedSign means pathology-aware watermarking is now a direct medical comparator, while WAM, MaskWM, and SEAL mean localized or mask-aware embedding is not novel by itself. Therefore the next results package must show more than "use the lesion mask":

- binary/soft mask controls versus lesion/JND budgeted candidate search
- decode-gated acceptance rather than unconstrained residual suppression
- proxy-gated selection to avoid the decode-only LCDP proxy failure observed on `smoke32`
- robustness curves beyond a single JPEG-70 point
- candidate acceptance/search cost, runtime, and memory overhead
- residual/invisibility panels with lesion overlays

The current implementation reflects this: `scripts/build_scaleup_package.py` turns proxy-aware LCDP runs into bootstrap CIs, ablation summaries, robustness-curve data, runtime profiles, residual plots, residual ROI/background histograms, and lesion-boundary zoom panels. This keeps the comparison to MedSign, MaskWM, WAM, SEAL, and TrustMark honest: MedTrace is not claiming first mask-aware watermarking, but testing whether a low-cost post-hoc medical adapter can find better decode/proxy operating points around a frozen robust backbone.

## 9. Generic TrustMark Benchmark Sanity Check

The T030 generalization check is intentionally separated from the BIBM medical claim. It asks whether the decode-gated controller might also improve a generic important-region distortion / decode trade-off on TrustMark-style natural-image benchmarks.

Current status:

- implemented `scripts/eval_trustmark_benchmark_generalization.py`
- implemented `scripts/prepare_trustmark_benchmark_data.py`
- staged official DIV2K validation HR `N=32` locally and on `232`
- completed and synced the DIV2K32 job under `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/`
- initial result is negative for a broad generic-vision claim: vanilla TrustMark keeps clean/JPEG70 decode `1.0/0.9062`, while LCDP/importance-aware variants reduce important-region MSE but lose JPEG70 decode

Interpretation boundary:

- deterministic edge/JND or skin maps are generic importance maps, not diagnostic proxies
- the negative DIV2K result keeps the paper firmly BIBM-focused and treats generic generalization as appendix/future-work evidence

## Sources

- TrustMark paper: <https://arxiv.org/abs/2311.18297>
- TrustMark code: <https://github.com/adobe/trustmark>
- InvisMark paper: <https://arxiv.org/abs/2411.07795>
- InvisMark code: <https://github.com/microsoft/InvisMark>
- invisible-watermark code: <https://github.com/ShieldMnt/invisible-watermark>
- MIAD-MARK public abstract: <https://arxiv.org/abs/2303.09858>
- MIAD-MARK IEEE landing page: <https://ieeexplore.ieee.org/document/10822032>
- MedSign arXiv: <https://arxiv.org/abs/2503.08346>
- MedSign MICCAI PDF: <https://papers.miccai.org/miccai-2025/paper/0428_paper.pdf>
- Coatrieux et al. PubMed entry: <https://pubmed.ncbi.nlm.nih.gov/18003295/>
- ROI/RONI medical watermarking context: <https://link.springer.com/article/10.1186/s12938-015-0101-x>
- ISIC 2018 challenge: <https://challenge.isic-archive.com/landing/2018/>
- Cohen et al. 2018: <https://arxiv.org/abs/1805.08841>
- Cancer-Net SCa-Synth paper: <https://arxiv.org/abs/2411.05269>
