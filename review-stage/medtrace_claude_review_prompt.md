You are reviewing a near-submission IEEE BIBM-style paper draft.

Please act as a strict senior reviewer for biomedical AI / image watermarking. Be concrete and actionable. Focus on whether the paper's claims are supported by the evidence, whether the framing is credible, and what edits would most improve acceptance odds without running new experiments.

Context:
- Paper title: MedTrace: Training-Free Protected-Region Watermark Adaptation for AI-Generated Medical Images.
- Core idea: MedTrace is NOT a new watermark backbone. It is a training-free post-hoc residual adaptation layer over a frozen TrustMark backbone. It uses protected-region masks, generates residual candidates, gates candidates with frozen decoder exact recovery, and selects the lowest protected-region distortion candidate.
- Default gate: clean + JPEG70 exact recovery.
- JPEG50-gated variant: clean + JPEG70 + JPEG50, only as trade-off ablation.
- Main result: ISIC500 with real lesion masks.
- Main numbers: Vanilla TrustMark ROI MSE 3.504, boundary MSE 2.521, JPEG50 EDR 0.982. Full MedTrace ROI MSE 1.656, boundary MSE 1.533, clean/JPEG70/JPEG50 EDR 0.994/0.994/0.600. MedTrace-J50 clean/JPEG70/JPEG50 EDR 0.992/0.992/0.992, ROI MSE 1.774, boundary MSE 1.614.
- Candidate distribution: naive 250, lcdp_safe_bg 100, boundary_aware 60, energy_redistribution 58, lcdp_cap 26, vanilla 3, none/infeasible 3.
- Claim boundary: protected-region distortion / robustness trade-off only. No clinical safety or diagnosis-preserving claim.
- Current paper has a TikZ Figure 1, result figures, tables, and a small prediction consistency audit explicitly marked as non-clinical.

Tasks:
1. Give a mock review: summary, strengths, weaknesses, questions, likely score for BIBM-style venue, confidence.
2. Identify the top 8 issues to fix in the manuscript text/figures before submission, ordered by severity.
3. Flag any claims that sound too strong or unsupported.
4. Flag missing/weak experiments, but distinguish must-fix-with-text from optional future-work experiments.
5. Suggest concrete edits to the current draft, including section-level changes.
6. If you think the paper should de-emphasize any section or figure, say exactly which and why.

Full paper text follows.

--- PAPER TEXT START ---
MedTrace: Training-Free Protected-Region
Watermark Adaptation for AI-Generated Medical
Images
Anonymous Authors
Abstract—AI-generated medical images create a provenance
challenge: synthetic or edited images may be redistributed, mixed
with clinical datasets, or used in downstream model training
without source disclosure. Robust image watermarking provides
a practical provenance signal, but generic watermarks are usually
optimized for global imperceptibility and recovery, not for
preserving lesion regions or other diagnosis-sensitive areas. We
propose MedTrace, a training-free post-hoc adaptation layer over
a frozen robust watermarking backbone. Given a watermarked
residual, a protected-region mask, and a frozen decoder, MedTrace constructs multiple residual-adaptation candidates and
selects a feasible candidate under predefined decoding constraints
while minimizing protected-region and boundary distortion.
Instantiated with TrustMark, MedTrace does not modify the
watermark encoder, decoder, payload, or error-correction code.
On an ISIC500 evaluation with lesion masks, MedTrace reduces
ROI MSE from 3.504 to 1.656 and boundary MSE from 2.521
to 1.533 compared with vanilla TrustMark, while preserving
the clean/JPEG70 recovery constraint. A JPEG50-gated variant
recovers JPEG50 EDR from 0.600 to 0.992 at a modest protectedregion distortion cost. These results position MedTrace as a
medical-image provenance adaptation framework that exposes
a controllable robustness–distortion trade-off, not as a clinicalsafety or diagnosis-preservation guarantee.
Index Terms—medical image watermarking, AI-generated
medical images, provenance, robust watermarking, protectedregion preservation

I. I NTRODUCTION
Generative models are increasingly capable of producing
realistic medical images, including dermoscopy, radiology,
and pathology-like samples. Such images can be useful for
medical education, simulation, algorithm prototyping, and data
augmentation. At the same time, they create a provenance
problem. After generated images are exported from a synthesis pipeline, they may be redistributed, mixed with clinical
datasets, reused in downstream training, or detached from their
generation metadata. In such settings, a visual inspection alone
may be insufficient to determine whether an image is synthetic
or to identify its source. Provenance watermarking is therefore
a practical component of biomedical data governance.
Existing robust image watermarks are usually designed for
generic images. They primarily optimize global imperceptibility and payload recovery under common transformations.
Medical images impose an additional constraint: residual perturbations should not concentrate on lesion regions, anatomical
boundaries, or other diagnosis-sensitive areas. A globally small
distortion can still be undesirable if it is spatially concentrated
in the region that a clinician or downstream model relies on.

This makes medical provenance watermarking different from
ordinary image provenance watermarking.
A direct solution would be to train a medical-specific
watermark encoder and decoder or to insert a watermark inside
a medical image generator. However, these solutions are not
always available. In many practical cases, the provenance
layer is added after an image has already been generated, or
the user has no access to the generator internals, diffusion
attention maps, or the watermarking model training pipeline.
We therefore study a post-hoc setting: given a frozen robust
watermarking backbone, can we adapt its residual so that
the payload remains recoverable while less residual energy
is placed on protected medical regions?
We propose MedTrace, a decode-constrained residual adaptation framework. MedTrace first applies a frozen robust watermarking backbone to obtain a residual. It then constructs a candidate pool of residual adaptations, including naive protectedregion attenuation, energy redistribution, boundary-aware candidates, and LCDP-style candidates. A frozen decoder serves
as a feasibility oracle: candidates must recover the payload
under the predefined deployment gate. The selected candidate
minimizes protected-region and boundary distortion among
feasible candidates. This framing intentionally separates the
watermark backbone from the medical adaptation layer: MedTrace does not modify the encoder, decoder, payload, or errorcorrection mechanism.
Our contributions are summarized as follows:
We formulate protected-region watermark adaptation for
AI-generated medical-image provenance as a post-hoc
constrained selection problem over frozen watermarking
backbones.
• We introduce MedTrace, a training-free adaptation layer
that uses protected masks, candidate residual adaptation,
and decode-constrained selection without modifying the
watermark encoder, decoder, payload, or error-correction
code.
• We provide an ISIC500 evaluation with real lesion masks,
traditional DWT-DCT-SVD controls, a naive mask-only
adaptation, candidate accounting, residual heatmaps, and
held-out robustness analysis.
• We demonstrate a controllable trade-off: the default
clean+JPEG70 gate reduces protected-region distortion,
while a JPEG50-gated variant recovers stronger compression robustness at modest region-distortion cost.
•

II. R ELATED W ORK
A. Robust Image Watermarking
Digital watermarking has been studied for ownership, authentication, integrity verification, and provenance. Classical
robust methods typically embed information in transformdomain coefficients, including spread-spectrum, DCT, DWT,
and SVD-based designs [1], [2]. These approaches are attractive as training-free baselines and remain common in
medical-image watermarking studies, but they often require
a visible trade-off between payload robustness and image
distortion. Modern deep watermarking methods improve this
balance by learning an encoder–decoder pair and training
with simulated distortions. HiDDeN introduced an end-to-end
hiding framework, StegaStamp targeted robust physical-world
recovery, and MBRS improved JPEG robustness through
mixed real and simulated compression during training [3]–
[5]. TrustMark further provides a strong off-the-shelf robust
watermarking backbone for arbitrary-resolution images [6]. In
this paper, TrustMark is not treated as a competitor to be
retrained or modified. It is the frozen backbone from which we
obtain a residual and decoder; the contribution is the medical
adaptation layer placed on top of it.
B. Watermarking for AI-Generated Content
The growth of generative models has shifted watermarking
from conventional copyright marking toward provenance and
source disclosure. Several methods embed signals inside the
generation process. Stable Signature fine-tunes the latent diffusion decoder so that generated images carry a recoverable
signature [7], while Tree-Ring Watermarking modifies the
diffusion sampling process by embedding structured patterns
in the initial noise [8]. These generation-internal approaches
are well suited when the model owner controls the generator,
but they are less convenient when a hospital, curator, or
downstream service only has exported images. Localized watermarking has also emerged as an important direction; WAM
targets localized messages and edited regions, showing that
spatially aware watermarking is important when different parts
of an image may have different provenance [9]. Our setting
is complementary: we do not localize different payloads, but
instead ask how a single provenance payload can be adapted
to avoid protected medical regions after the initial watermark
has already been embedded.
C. Medical Image Watermarking and ROI Awareness
Medical watermarking differs from natural-image watermarking because diagnostic regions are not interchangeable
with background. Earlier medical watermarking studies often
separate the region of interest (ROI) from the region of noninterest (RONI), preserving the diagnostic content while embedding data in less sensitive regions [10]. This idea motivates
the naive mask-adaptation baseline in our experiments: if a
protected mask is available, one can attenuate residuals inside
that mask. However, simple attenuation can reduce redundancy
and harm recovery, especially under stronger compression.
Our experiments confirm this behavior: naive mask adaptation

reduces ROI distortion but also lowers JPEG50 recovery
relative to vanilla TrustMark. MedTrace therefore keeps the
ROI-aware intuition but wraps it inside a decode-constrained
candidate-selection framework.
D. Medical Image Provenance and Generated Medical Images
Synthetic medical images are increasingly used for augmentation, education, and simulation. GAN-based medical
image augmentation has been studied for lesion classification
[13], and recent vision-language models have been explored
for chest X-ray generation [14]. These applications make
provenance important: a generated sample may be useful in
a training set but should not be confused with a real clinical
record. Medical-image watermarking has also recently been
studied for copyright and privacy. MIAD-MARK introduces
adversarial visible watermarks to protect medical image copyright and privacy by preventing unauthorized AI over-analysis
[11]. MedSign targets text-driven medical image synthesis by
using diffusion cross-attention to localize pathology and finetuning the LDM decoder for pathology-aware watermarking
[12]. Compared with MIAD-MARK, our watermark is an
invisible provenance signal and does not aim to degrade
unauthorized analysis. Compared with MedSign, our method
is post-hoc and generator-agnostic: it does not require access
to diffusion attention maps or generator decoder training.
E. Positioning of This Work
The closest simple baseline is mask-only residual scaling:
compute the watermark residual and multiply it by a spatial
scale map that is smaller inside the protected mask. We include
this baseline explicitly because it is the most obvious regionaware heuristic. The contribution of MedTrace is not that
a mask is used, but that ROI-aware residual adaptation is
formulated as a constrained selection problem with (i) a frozen
decoder, (ii) a candidate pool containing multiple residualallocation policies, (iii) a hard recovery gate, and (iv) explicit
candidate accounting. This distinction matters in biomedical
settings: a lower ROI distortion is only useful if the provenance
payload remains recoverable under the stated deployment gate.
III. M OTIVATION AND P ROBLEM F ORMULATION
A. Why Post-Hoc Medical Provenance?
A provenance watermark for medical images has to satisfy
two requirements that are often in tension. First, the watermark
must remain recoverable after ordinary distribution transformations such as compression, resizing, or platform-side reencoding. Second, the watermark should avoid unnecessary
perturbation in protected medical regions. A small global MSE
is not sufficient in this setting: if most residual energy falls on a
lesion boundary or a diagnosis-sensitive area, the watermarked
image may be visually acceptable on average but undesirable
for biomedical use.
This tension is especially relevant for AI-generated medical
images. Generated images may be exported from a synthesis
pipeline and later circulated without metadata. The image
recipient may not know which generator produced the image,

whether it was generated at all, or whether it has been mixed
into a real clinical collection. A post-hoc provenance layer is
therefore useful when the watermarking party cannot retrain
the generator, fine-tune a diffusion decoder, or change the
watermark backbone. Our motivating question is: given a
frozen watermark residual and a protected mask, can we
reallocate the residual so that the payload is still recoverable
while less distortion is placed inside protected regions?
B. Design Goals
The desired adaptation layer should satisfy four goals. G1:
training-free integration. It should work with an off-theshelf watermarking backbone and should not require training
a medical watermark network. G2: decoder compatibility.
It should keep the original decoder and payload coding so
that provenance can be verified by the same system. G3:
protected-region awareness. It should reduce residual energy
in lesion and boundary regions, measured by ROI MSE,
boundary MSE, and protected distortion ratio (PDR). G4:
explicit robustness control. It should expose the robustness–
distortion trade-off through the gate rather than hiding failures
in aggregate averages.
C. Problem Formulation
We study a constrained post-hoc adaptation problem. The
watermark backbone first produces a watermarked image and
residual. MedTrace then generates several adapted residual
candidates. A candidate is feasible only if the frozen decoder
recovers the payload under a predefined attack gate. Among
feasible candidates, MedTrace chooses the one with the smallest protected-region distortion score. The default gate is clean
recovery plus JPEG70 recovery, representing a deployment
setting with moderate compression. A JPEG50-gated variant
is used only as an ablation to show how robustness can
be purchased by allowing slightly higher protected-region
distortion.
D. Threat and Scope
We consider provenance verification rather than watermark
removal or adversarial evasion. The verifier applies the frozen
decoder after distribution transformations and checks exact
payload recovery. The protected mask can be a real lesion
mask when available, or a proxy mask in generated-image
case studies; only real-mask experiments are used as evidence
for protected-region distortion. The method is not a clinical
safety mechanism and does not claim diagnosis preservation.
It quantifies where watermark residuals are placed and how
reliably the payload is recovered under stated gates.
IV. M ETHOD
A. Overview
MedTrace is a post-hoc adaptation layer applied after a
frozen watermarking backbone has produced an initial watermarked image. Figure 1 gives the overall workflow. The
method has three components: (i) notation and protectedregion metrics, (ii) candidate residual generation, and (iii)

decode-constrained selection. Algorithm 1 summarizes the
complete procedure after all symbols have been defined.
B. Problem Setup and Notation
Let x ∈ [0, 1]H×W ×C denote the input medical image,
where H, W , and C are image height, width, and number
of channels. Let M ∈ {0, 1}H×W denote the protected-region
mask, where Mi = 1 indicates that spatial pixel i belongs to a
lesion or diagnosis-sensitive region and Mi = 0 otherwise. Let
p denote the watermark payload bitstring. A frozen watermark
encoder E embeds p into x and produces a watermarked image
xw = E(x, p),

(1)

where xw is the backbone watermarked image. The corresponding watermark residual is
r = xw − x,

(2)

where r has the same spatial and channel dimensions as x. The
goal is to construct an adapted residual r∗ and final image
x∗ = clip(x + r∗ ), where clip(·) restricts pixel values to
the valid image range. The adapted image x∗ should recover
the same payload p under a predefined decoding gate while
reducing residual distortion in protected regions.
C. Protected and Boundary Regions
The protected mask M captures the region where watermark
residuals should be reduced. We also define a boundary band
B ∈ {0, 1}H×W to account for visually salient residual
artifacts near lesion borders. In implementation, B is obtained
by dilating and eroding M and taking the difference between
the two binary regions. For any evaluated watermarked image
x′ , we use x′i and xi to denote the RGB vectors at spatial
position i. Let |M | and |B| be the number of pixels in the
protected mask and boundary band, respectively, and let ϵ be
a small constant preventing division by zero. We compute
1 X
∥x′i − xi ∥22 ,
(3)
MSEROI (x′ , x, M ) =
|M |
i:Mi =1
1 X
∥x′i − xi ∥22 ,
(4)
MSEB (x′ , x, B) =
|B|
i:Bi =1
P
∥x′i − xi ∥22
′
PDR(x , x, M ) = Pi:Mi =1
.
(5)
′
2
i ∥xi − xi ∥2 + ϵ
Here MSEROI measures residual distortion inside the protected region, MSEB measures residual distortion on the
boundary band, and PDR is the protected distortion ratio, i.e.,
the fraction of total residual energy falling inside the protected
region.
D. Candidate Residual Pool
MedTrace constructs a candidate pool C = {(ck , rk )}K
k=1 ,
where K is the number of candidates, ck is a candidate-type
label, and rk is the adapted residual for candidate k. The pool
is generated from the original residual r and a fixed parameter
grid Θ, where each θ ∈ Θ specifies attenuation, redistribution,
or residual-cap settings. The candidate families are:

Fig. 1: Overview of MedTrace. A frozen watermark backbone first produces an initial watermarked image and residual.
MedTrace then builds a protected-region-aware candidate residual pool, applies a decode gate using the frozen decoder, and
selects the feasible candidate with the lowest protected-region distortion. The encoder, decoder, payload, and error-correction
code remain unchanged.

Vanilla residual: the unmodified backbone residual r.
Naive mask adaptation: attenuates residual energy inside M and preserves more residual outside M .
• Energy redistribution: reduces residuals inside M
while moderately compensating residual strength in nonprotected regions.
• Boundary-aware adaptation: suppresses residuals in
both M and the boundary band B.
• LCDP candidates: residual-cap, texture-aware, and safebackground variants generated by predefined post-hoc
rules.

•
•

The naive mask adaptation is not an ungated fallback. It is a
safe candidate inside C and must pass the same recovery gate
as all other candidates.

Equivalently, the default gate requires D(xk ) = p and
D(JPEG70(xk )) = p. Candidates failing the gate are discarded. For each feasible candidate, we compute a score
L(xk , x, M, B) = λ1 MSEROI +λ2 MSEB +λ3 MSEglobal +λ4 PDR,
(7)
where L is the selection objective, λ1 , λ2 , λ3 , λ4 ≥ 0 are fixed
weights, and MSEglobal denotes the mean squared error over
all image pixels. The feasible set is
F = {(ck , xk , Lk ) : D(a(xk )) = p, ∀a ∈ A},

where Lk = L(xk , x, M, B). If F is empty, the sample is
marked infeasible and counted as a recovery failure. Otherwise, the selected output is
(c∗ , x∗ ) = arg

min
(ck ,xk ,Lk )∈F

E. Decode-Constrained Selection
Let D denote the frozen watermark decoder. Let A denote
the attack gate set used during candidate selection. For the
default MedTrace configuration, A = {id, JPEG70}, where
id is the identity transform and JPEG70 is JPEG compression
at quality 70. For each candidate residual rk , we form xk =
clip(x + rk ) and require exact payload recovery under every
transform a ∈ A:
D(a(xk )) = p,

∀a ∈ A.

(6)

(8)

Lk ,

(9)

where c∗ is the selected candidate type and x∗ is the final
MedTrace image. Infeasible samples are reported separately
and their region-quality metrics are excluded from distortion
means.
F. JPEG50-Gated Variant
The default gate represents a deployment setting in which
clean and JPEG70 recovery are required. To study robustness
control, we also evaluate MedTrace-J50, a stricter variant with
A = {id, JPEG70, JPEG50}. Here JPEG50 denotes JPEG

Algorithm 1 MedTrace Decode-Constrained Residual Adaptation
Input: medical image x, protected mask M , payload p, frozen encoder E, frozen decoder D, attack gate set A, candidate
parameter grid Θ.
Output: adapted watermarked image x∗ , selected candidate type c∗ , feasibility flag.
1: Generate the backbone watermarked image xw ← E(x, p) and residual r ← xw − x.
2: Construct boundary band B from protected mask M using dilation and erosion.
3: Initialize candidate pool C ← {(VANILLA, r)}.
4: for each parameter setting θ ∈ Θ do
5:
Add a naive mask-adaptation candidate that attenuates r inside M .
6:
Add an energy-redistribution candidate that compensates residual energy outside M .
7:
Add a boundary-aware candidate that suppresses residuals in M and B.
8:
Add LCDP candidates, including residual-cap, texture-aware, and safe-background variants.
9: end for
10: Initialize feasible set F ← ∅.
11: for each candidate (ck , rk ) ∈ C do
12:
Form xk ← clip(x + rk ).
13:
if D(a(xk )) = p for every attack a ∈ A then
14:
Compute score Lk using ROI, boundary, global, and PDR terms.
15:
Add (ck , xk , Lk ) to F.
16:
end if
17: end for
18: if F = ∅ then return infeasible with c∗ = NONE.
19: Select (c∗ , x∗ ) ← arg min(ck ,xk ,Lk )∈F Lk .
20: Return x∗ , c∗ , and feasible status; report safe-candidate usage and infeasible rate separately.

compression at quality 50. MedTrace-J50 is not the default
method; it is an ablation showing how the same framework
moves along the robustness–distortion frontier.
V. E XPERIMENTS
A. Experimental Setup
Backbone and payload. We instantiate MedTrace on a
frozen TrustMark backbone using the Q+BCH5 protocol, a
shared payload, and a shared decoder. The encoder, decoder,
payload, and error-correction mechanism are not modified.
Dataset. The main evaluation uses ISIC500 with real lesion
masks. A small Cancer-Net SCa-Synth case study is used
only to verify generated-image applicability; because its masks
are proxy/pseudo masks, it is not used as clinical lesionpreservation evidence.
Baselines. We compare six methods: Vanilla TrustMark,
DWT-DCT-SVD, DWT-DCT-SVD with mask adaptation,
Naive Mask Adaptation, Full MedTrace, and MedTrace-J50.
DWT-DCT-SVD serves as a traditional training-free baseline.
Its mask-adapted version tests whether simple ROI attenuation
alone is sufficient.
Metrics. We report exact decode rate (EDR), bit error
rate (BER), PSNR, SSIM, ROI MSE, boundary MSE, and
protected distortion ratio (PDR). Clean and JPEG70 define
the default deployment gate for MedTrace. JPEG50 and
other transformations are held-out unless explicitly used in
MedTrace-J50.

B. BIBM-Style Reporting Design
Biomedical imaging papers often rely on a combination of
quantitative tables, architecture or workflow figures, and qualitative visual evidence. Following this style, our experimental
presentation emphasizes: (i) a compact main comparison table,
(ii) residual heatmaps over lesion masks, (iii) a robustness–
distortion trade-off plot, (iv) candidate selection accounting,
and (v) a held-out robustness summary. This design makes
the safety boundary explicit: we analyze protected-region
distortion and robustness, but do not claim clinical safety or
diagnosis preservation.
C. Main Baseline Comparison
Table I summarizes the ISIC500 main results. Vanilla
TrustMark has excellent robustness, including JPEG50 EDR
of 0.982, but it places more residual energy in protected
regions: ROI MSE is 3.504 and boundary MSE is 2.521. Full
MedTrace reduces ROI MSE to 1.656 and boundary MSE
to 1.533, corresponding to relative reductions of 52.7% and
39.2%, respectively, while maintaining clean/JPEG70 EDR of
0.994/0.994.
Compared with Naive Mask Adaptation, Full MedTrace
improves both recovery and protected-region distortion. Naive
Mask Adaptation reaches clean/JPEG70 EDR of 0.970/0.970,
while Full MedTrace reaches 0.994/0.994. ROI MSE and
boundary MSE are also slightly lower. This indicates that
decode-constrained selection is more reliable than a fixed
mask-scaling rule.
DWT-DCT-SVD confirms the limitation of traditional
frequency-domain watermarking in this setting. Although the

TABLE I: Main results on ISIC500. Lower ROI MSE, boundary MSE, and PDR indicate lower protected-region distortion.
Full MedTrace uses the clean+JPEG70 gate; MedTrace-J50 uses the clean+JPEG70+JPEG50 gate.
Method
Vanilla TrustMark
DWT-DCT-SVD
DWT-DCT-SVD + Mask
Naive Mask
MedTrace
MedTrace-J50

Clean EDR

JPEG70 EDR

JPEG50 EDR

BER

PSNR ↑

SSIM ↑

ROI MSE ↓

Boundary MSE ↓

PDR ↓

1.000
1.000
1.000
0.970
0.994
0.992

0.986
0.996
0.992
0.970
0.994
0.992

0.982
0.854
0.810
0.644
0.600
0.992

0.000
0.000
0.000
0.030
0.006
0.008

45.432
37.158
38.889
46.458
46.498
46.289

0.9962
0.9284
0.9466
0.9970
0.9970
0.9969

3.504
12.203
1.220
1.710
1.656
1.774

2.521
12.043
2.473
1.612
1.533
1.614

0.423
0.318
0.143
0.338
0.342
0.345

TABLE II: JPEG50 gate trade-off on ISIC500.
Method
MedTrace
MedTrace-J50

TABLE III: Candidate selection distribution for default MedTrace on ISIC500.

JPEG50 EDR

ROI MSE

Boundary MSE

PSNR

0.600
0.992

1.656
1.774

1.533
1.614

46.498
46.289

unadapted traditional baseline has high recovery, its PSNR
and SSIM are much lower than the TrustMark-based methods,
and its ROI/boundary distortion is large. The mask-adapted
DWT baseline reduces ROI MSE, but it still has worse global
quality and boundary distortion. Therefore, traditional mask
adaptation is useful as a control but is not competitive as an
overall solution.
D. Qualitative Residual Allocation
Figure 2 visualizes residual allocation on representative
ISIC samples. The comparison is designed to answer a
medical-specific question: where does the watermark residual
go relative to the lesion mask? Vanilla TrustMark does not use
lesion information. Naive Mask Adaptation reduces residuals
inside the mask, but uses a fixed rule. Full MedTrace instead
chooses among feasible candidates and tends to reduce residual energy around lesion and boundary regions while satisfying
the clean/JPEG70 gate.
E. Robustness–Distortion Trade-off
Figure 3 and Table II summarize the central trade-off. The
default MedTrace gate optimizes for clean/JPEG70 feasibility
and protected-region distortion, not for all possible attacks. As
a result, JPEG50 EDR is lower than vanilla TrustMark. When
JPEG50 is added to the gate, MedTrace-J50 recovers JPEG50
EDR from 0.600 to 0.992. The cost is modest but measurable:
ROI MSE increases from 1.656 to 1.774, boundary MSE
increases from 1.533 to 1.614, and PSNR decreases from
46.498 to 46.289.
This result is important because it shows that the proposed
framework is not tied to one fixed robustness point. Instead,
the gate can be tightened or relaxed to match a deployment
requirement. The default configuration favors lower protectedregion distortion under clean/JPEG70 recovery, while the
JPEG50-gated configuration favors stronger compression robustness.

Candidate type

Selected count

Ratio

250
100
60
58
26
3
3

0.500
0.200
0.120
0.116
0.052
0.006
0.006

Naive mask adaptation
LCDP safe background
Boundary-aware
Energy redistribution
LCDP cap
Vanilla
None / infeasible

provides the same information as a visual summary. Among
500 images, 250 select the gated safe candidate, 247 select
non-naive feasible candidates, and 3 are infeasible. Thus,
about half of the selected samples use non-naive residual
adaptations. This accounting is important because it verifies
that the candidate pool and decode gate are actively used rather
than acting as a wrapper around a fixed mask heuristic.
G. Held-Out Robustness
Table IV reports held-out attack EDRs, and Figure 6 visualizes the method-by-attack matrix. The default MedTrace
is not intended to outperform vanilla TrustMark under every
attack; it is optimized for the clean+JPEG70 deployment gate
and protected-region distortion. This explains why vanilla
TrustMark remains stronger on JPEG50 and some other
transformations. MedTrace-J50 shows that JPEG50 robustness
can be recovered by including JPEG50 in the gate. Rotation
remains a failure mode for all current variants, and histogram
equalization remains weak, especially for adapted residuals.
We therefore avoid all-attack robustness claims.
H. Generated-Image Case Study
We further evaluate a small Cancer-Net SCa-Synth case
study to verify that the pipeline can be applied to generated/synthetic dermoscopy images. Since only proxy/pseudo
masks are available, these results are treated as a generatedimage scope check rather than clinical lesion-preservation evidence. This case study is useful for demonstrating the intended
provenance setting, but the ISIC500 real-mask experiment
remains the primary evidence for protected-region distortion
analysis.

F. Candidate Selection Analysis

I. Lightweight Prediction-Consistency Audit

The selector does not collapse to naive mask scaling. Table III reports the selected candidate distribution, and Figure 5

A small auxiliary audit was conducted using an ImageNetpretrained ResNet18 proxy on six residual-visualization sam-

Original

Lesion Mask

Vanilla

Naive

MedTrace

MedTrace-J50

#0000001

#0000003

#0000004

#0000006

#0000007

Fig. 2: Qualitative residual heatmaps. The visualization shows protected-region residual allocation only; it is not a clinical
preservation evaluation.
TABLE IV: Held-out robustness on ISIC500, measured by EDR. JPEG50 is not part of the default MedTrace gate. Rotation
remains unsupported under the current protocol.
Method

JPEG90

JPEG70

JPEG50

Blur

Noise

Resize

Crop

Contrast

HistEq

Rot -5

Rot +5

Vanilla
DWT
DWT+Mask
Naive
MedTrace
MedTrace-J50

0.990
1.000
1.000
0.906
0.894
0.936

0.986
0.996
0.992
0.970
0.994
0.992

0.982
0.854
0.810
0.644
0.600
0.992

0.996
1.000
1.000
0.954
0.970
0.982

0.998
1.000
1.000
0.932
0.924
0.970

0.998
1.000
1.000
0.952
0.962
0.980

1.000
0.000
0.000
0.952
0.958
0.982

0.994
0.788
0.756
0.914
0.912
0.942

0.554
0.142
0.026
0.206
0.188
0.222

0.000
0.000
0.000
0.000
0.000
0.000

0.000
0.000
0.000
0.000
0.000
0.000

ples. Full MedTrace achieved lower flip rate and KL divergence than vanilla TrustMark in this small stress proxy.
However, this audit is not a clinical diagnosis experiment and
is not used to claim diagnostic preservation. We include it only
as a supplementary sanity check.
VI. D ISCUSSION AND L IMITATIONS
A. What the Results Support
The results support three claims. First, post-hoc residual
adaptation can significantly reduce protected-region distortion
while preserving a predefined recovery gate. Second, a fixed

mask-only heuristic is not sufficient to explain the behavior of
MedTrace, since candidate selection uses multiple non-naive
feasible candidates. Third, the robustness–distortion trade-off
is controllable through the gate: adding JPEG50 improves
JPEG50 recovery at modest region-distortion cost. These
claims are intentionally narrower than generic watermark
superiority: vanilla TrustMark remains stronger under several
held-out attacks, while MedTrace prioritizes protected-region
allocation under stated recovery constraints.

MedTrace-J50
Vanilla

100 (20.0%)

LCDP safe-bg

0.9
0.8

DWT
DWT+Mask

Boundary

60 (12.0%)

Energy redist.

58 (11.6%)
26 (5.2%)

LCDP cap

Vanilla 3 (0.6%)

0.7

None 3 (0.6%)

Naive

0.0

MedTrace

0.6

2

4

6

8

ROI MSE (lower is better)

10

12

Fig. 3: Robustness–distortion trade-off. A stricter JPEG50
gate moves MedTrace toward higher JPEG50 robustness at
a measured protected-region distortion cost.
0.99

1.0

0.6

0.60

0.4
0.2
0.0

race
MedT

1.75

MSE (lower is better)

0.8

JPEG50 EDR

250 (50.0%)

Naive

ROI MSE
Boundary MSE

1.50
1.25
1.00

0.4

0.5

1.0
0.99

0.99

0.98

1.00

1.00

1.00

1.00

0.55

0.00

0.00

Naive

0.91

0.97

0.64

0.95

0.93

0.95

0.95

0.21

0.00

0.00

DWT

1.00

1.00

0.85

1.00

1.00

1.00

0.00

0.14

0.00

0.00

0.6

DWT+Mask

1.00

0.99

0.81

1.00

1.00

1.00

0.00

0.03

0.00

0.00

0.4

MedTrace

0.89

0.99

0.60

0.97

0.92

0.96

0.96

0.19

0.00

0.00

MedTrace-J50

0.94

0.99

0.99

0.98

0.97

0.98

0.98

0.22

0.00

0.00

0
G7

JPE

0
G5

JPE

r

Blu

ise

No

ize

Res

p

Cro

tEq

His

Ro

t+5

t-5

0.8

0.2
0.0

Ro

Fig. 6: Held-out attack EDR heatmap. The plot summarizes
robustness patterns and highlights known limitations under
rotation and histogram equalization.

0.50

0.00

0.3

Selected ratio

Vanilla

0
G9

0.25

50
race-J
MedT

0.2

Fig. 5: Candidate selection distribution for default MedTrace.
Roughly half of the images select non-naive feasible candidates.

JPE

0.75

0.1

EDR

JPEG50 EDR (higher is better)

1.0

race
MedT

50
race-J
MedT

Fig. 4: Default gate versus JPEG50 gate. The stricter gate
recovers JPEG50 robustness with a small increase in protectedregion distortion.

B. What the Results Do Not Support
MedTrace should not be interpreted as a clinical safety
mechanism. Our metrics quantify residual placement and
recovery behavior; they do not prove that a clinician or
diagnostic model will be unaffected. Rotation and histogram
equalization remain failure cases under the current protocol.
Finally, MedTrace is evaluated primarily with a frozen TrustMark instance and ISIC lesion masks; future work should
test additional watermark backbones, larger generated-image
benchmarks, and task-specific clinical models.
VII. C ONCLUSION
We presented MedTrace, a training-free decode-constrained
adaptation layer for medical-image provenance watermarking.
By treating a robust watermarking model as frozen and
adapting only the residual under protected-region and recovery
constraints, MedTrace reduces lesion-region and boundary

distortion on ISIC500 while preserving the clean/JPEG70
recovery constraint. A JPEG50-gated variant demonstrates that
stronger compression robustness can be recovered at a modest
protected-region distortion cost. These results suggest that
medical-image watermarking should be evaluated not only
by global imperceptibility and recovery, but also by where
the watermark residual is placed relative to protected medical
regions.
A PPENDIX A
A DDITIONAL V ISUALIZATIONS
R EFERENCES
[1] I. J. Cox, J. Kilian, T. Leighton, and T. Shamoon, “Secure spread
spectrum watermarking for multimedia,” IEEE Transactions on Image
Processing, vol. 6, no. 12, pp. 1673–1687, 1997.
[2] R. Liu and T. Tan, “An SVD-based watermarking scheme for protecting
rightful ownership,” IEEE Transactions on Multimedia, vol. 4, no. 1, pp.
121–128, 2002.
[3] J. Zhu, R. Kaplan, J. Johnson, and L. Fei-Fei, “HiDDeN: Hiding data
with deep networks,” in Proc. ECCV, 2018.
[4] M. Tancik, B. Mildenhall, and R. Ng, “StegaStamp: Invisible hyperlinks
in physical photographs,” in Proc. CVPR, 2020.
[5] C. Jia, Z. Yin, Y. Zhang, and W. Luo, “MBRS: Enhancing robustness
of DNN-based watermarking by mini-batch of real and simulated JPEG
compression,” in Proc. ACM MM, 2021.

Vanilla
Naive
MedTrace
JPEG70 EDR MedTrace-J50

JPEG50 EDR
PSNR

1.00
0.75
0.50
0.25

SSIM

Clean EDR

Inv. ROI MSE

Inv. PDR
Inv. Boundary MSE

Fig. 7: Min–max normalized radar chart for visualization only.
This plot should not be interpreted as an absolute ranking.
14

0.8

12

8
6
4
2

10

0.6

8

PDR

Boundary MSE

10

ROI MSE

1.0

14

12

6
4

0.2

2

0

illa ive WT
ask race e-J50
Van Na D
rac
T+M edT
DW M MedT

0

0.4

0.0

illa ive WT
ask race e-J50
Van Na D
rac
T+M edT
DW M MedT

illa ive WT
ask race e-J50
Van Na D
rac
T+M edT
DW M MedT

Fig. 8: Additional protected-region distortion distribution.

[6] A. Bui, S. Agarwal, N. Yu, and J. Collomosse, “TrustMark: Robust
watermarking and watermark removal for arbitrary resolution images,”
in Proc. ICCV, 2025.
[7] P. Fernandez, G. Couairon, H. Jégou, M. Douze, and T. Furon, “The
Stable Signature: Rooting watermarks in latent diffusion models,” in
Proc. ICCV, 2023.
[8] Y. Wen, J. Kirchenbauer, J. Geiping, and T. Goldstein, “Tree-Ring
watermarks: Fingerprints for diffusion images that are invisible and
robust,” in Proc. NeurIPS, 2023.
[9] T. Sander, P. Fernandez, A. O. Durmus, T. Furon, and M. Douze,
“Watermark anything with localized messages,” in Proc. ICLR, 2025.
[10] G. Coatrieux, H. Maitre, B. Sankur, Y. Rolland, and R. Collorec,
“Relevance of watermarking in medical imaging,” in Proc. IEEE EMBS
ITAB, 2000.
[11] X. Wei, et al., “MIAD-MARK: Adversarial Watermarking of Medical
Image for Protecting Copyright and Privacy,” in Proc. IEEE BIBM, 2024.
[12] C. Kim, D. Ju, J. Kim, W. Han, R. Alcover-Couso, and S. J. Hwang,
“Pathology-aware adaptive watermarking for text-driven medical image
synthesis,” in Proc. MICCAI, 2025.
[13] M. Frid-Adar, I. Diamant, E. Klang, M. Amitai, J. Goldberger, and
H. Greenspan, “GAN-based synthetic medical image augmentation for
increased CNN performance in liver lesion classification,” Neurocomputing, vol. 321, pp. 321–331, 2018.
[14] A. Chambon, et al., “RoentGen: Vision-language foundation model for
chest X-ray generation,” arXiv:2211.12737, 2022.
[15] N. Codella, et al., “Skin lesion analysis toward melanoma detection: A
challenge at the International Symposium on Biomedical Imaging,” in
Proc. ISBI, 2018.
[16] P. Tschandl, C. Rosendahl, and H. Kittler, “The HAM10000 dataset,
a large collection of multi-source dermatoscopic images of common
pigmented skin lesions,” Scientific Data, vol. 5, 2018.

--- PAPER TEXT END ---
