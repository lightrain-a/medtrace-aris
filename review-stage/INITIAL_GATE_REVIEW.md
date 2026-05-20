# Initial Gate Review

## Gate

Initial Claude review of the baseline/data/problem/method/experiment package for the BIBM watermarking mission.

## Reviewer

- reviewer path: local `claude-review` bridge
- thread id: `11202328-4fbb-4289-84be-87584d0c73df`
- job ids:
  - malformed first response: `0da1882c35024acd8b7998ac6a620fd3`
  - constrained follow-up: `7c13c6bd64764946b8e8c0ee5dc3bf76`
- date: `2026-05-09`

## Verdict

`pass-with-fixes`

## Required Axes

### Novelty

- the idea is workable if framed as a **system-level post-hoc medical adapter**
- the main risk is being read as a hyperparameter trick
- the method therefore needs stronger control baselines than uniform weakening alone

### BIBM fit

- strong
- the clinical and provenance motivation is well aligned with BIBM

### Experimental sufficiency

- insufficient before revision
- main gaps called out:
  - `n=100` is too small
  - no explicit generated-image check
  - ROI error alone is too weak for biomedical claims
  - attack severities were underspecified
  - statistical reporting and perceptual metrics were missing

### Difference from MIAD-MARK / MedSign

- the distinctions are valid, but they need sharper wording
- versus `MIAD-MARK`: opposite objective, because that line disrupts diagnosis while this project aims to preserve lesion content
- versus `MedSign`: this project is post-hoc and generator-agnostic, while `MedSign` is generator-integrated
- the paper should state directly that no public low-cost reproduction path was identified for a fair direct comparison in this mission

## Must-Fix Items

1. include a bounded **AI-generated lesion-image scope check**
2. scale the real-image quantitative pilot to `>=500` images or the full ISIC training split
3. add a **fixed lesion-analysis proxy** in the main package
4. lock exact attack parameters
5. strengthen novelty isolation with at least one **non-medical-aware control**
6. state clearly why direct empirical comparison with `MIAD-MARK` and `MedSign` is infeasible here

## Optional Improvements

- add a second modality later if time allows
- add capacity analysis
- add residual heatmap figures
- test adaptive beta selection
- examine noisy or imperfect masks

## Revisions Applied In This Round

- upgraded the data plan from `pilot100` to `pilot512` minimum with full-set preference
- added an explicit synthetic-image scope check using Cancer-Net SCa-Synth
- promoted lesion-analysis preservation to a required experiment block
- fixed the robustness attack grid with exact parameter values
- added LPIPS and bootstrap confidence intervals
- expanded novelty isolation to include plain mask scaling and gradient-weighted controls
- created `ROBUSTNESS_EXPERIMENT_DESIGN.md`

## Remaining Gate Obligation

The review verdict is not fully discharged until the revised package is reflected in runnable code and initial measured results.
