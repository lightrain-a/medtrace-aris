# Real-Mask Gate Review

**Date**: 2026-05-09  
**Reviewer**: Claude via `claude-review`  
**Job ID**: `b23fca77976848a4af068b3e8b3c368f`  
**Thread ID**: `5db08a91-6b14-40f3-a9cc-451206794a0d`  
**Verdict**: `blocked`

## Review Scope

The reviewer was asked to assess the updated package on exactly these four axes:

1. novelty
2. BIBM fit
3. experimental sufficiency
4. difference from MIAD-MARK / MedSign

The trigger for this review was the first bounded real-mask ISIC result under:

- split: `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke1.txt`
- result root: `/data/wyt/datasets/medtrace-aris/eval/isic_smoke1_fastgate/`

## Reviewer Assessment

### 1. Novelty

- Rating: weak to marginal in current form
- Main issue:
  - `ours` is effectively tied with `plain mask scaling` on the first real lesion image
  - so the redistribution component is not yet empirically justified as the contribution-bearing mechanism

### 2. BIBM Fit

- Rating: good
- Rationale:
  - lesion preservation for traceable dermatology-style images is clinically meaningful
  - ISIC is appropriate for the venue
- Caveat:
  - reviewers will ask why lesion exclusion or simple lesion masking is not enough

### 3. Experimental Sufficiency

- Rating: blocked
- Main issue:
  - `N = 1`, one attack, one hyperparameter point
  - no statistical support
  - no evidence yet that redistribution preserves decode where plain mask scaling fails

### 4. Difference From MIAD-MARK / MedSign

- Rating: framing is adequate, empirical differentiation still weak
- Current defensible distinction:
  - post-hoc instead of training-time / generator-side
  - mask-guided instead of generator-attention-guided
  - deployable on frozen third-party outputs

## Must-Fix Items

1. Find the robustness gap:
   - escalate attacks until `plain mask scaling` loses decode but `ours` survives
2. Scale beyond `smoke1`:
   - move immediately to `smoke32`, then at least `50+` images before any stronger claim
3. Sweep `beta` and redistribution strength jointly:
   - one operating point is not enough
4. Add an explicit decode-failure experiment:
   - the paper needs a plot or table showing where plain mask scaling fails and redistribution stays usable

## Optional Improvements

1. Add downstream Dice / segmentation preservation
2. Stratify by lesion size
3. Visualize texture-aware energy relocation
4. Analyze traceable bit capacity under attacks

## Concrete Next Step Recommended By Reviewer

Run attack escalation on `smoke32` with:

- JPEG quality from `70` down to `20`
- `beta in {0.3, 0.5, 0.7}`
- redistribution strength in `{0.6, 0.8, 1.0}`

The reviewer’s logic is:

- if a crossover exists where `plain mask scaling` loses decode but `ours` survives, the redistribution story remains viable
- if no such crossover exists, the paper should pivot to a weaker but more honest story centered on lesion-aware suppression / clinical safety rather than redistribution novelty

## Follow-Up Review On Partial `smoke32` Crossover Surface

**Date**: 2026-05-09  
**Follow-up Job ID**: `125bef9218b14566b4acae8ed85ed53a`  
**Thread ID**: `5db08a91-6b14-40f3-a9cc-451206794a0d`  
**Verdict**: `blocked`

### Trigger

The evaluator was extended to log the full candidate surface for:

- `beta in {0.3, 0.5, 0.7}`
- watermark strength in `{0.6, 0.8, 1.0}`
- JPEG attacks `{70, 50, 40, 30, 20}`

and the reviewer was asked to reassess the redistribution story on the partial `smoke32` run plus the new frontier analysis artifact:

- `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/summary.partial.json`
- `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/candidate_crossover.partial.json`
- `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_partial/frontier_summary_jpeg70.md`

### Reviewer Assessment

#### 1. Novelty

- Rating: critically weak in the current partial `smoke32` evidence
- Main issue:
  - the candidate surface does **not** show Pareto dominance for redistribution on the shared frontier
  - the selected-point advantage is likely a selection artifact rather than a fundamentally better trade-off curve

#### 2. BIBM Fit

- Rating: still good
- Updated framing:
  - a clinically safer post-hoc mask-guided control system can still fit BIBM even if redistribution is only a marginal variant rather than the main contribution

#### 3. Experimental Sufficiency

- Rating: still blocked
- Main issue:
  - the `smoke32` run is still incomplete
  - the paper cannot claim redistribution novelty without the full frontier plot and a larger image count

#### 4. Difference From MIAD-MARK / MedSign

- Rating: still adequate at the architectural level
- Updated caveat:
  - if redistribution does not improve the feasible frontier, the empirical contribution shrinks to a simpler frozen post-hoc lesion-aware control story

### Must-Fix Items From Follow-Up Review

1. Plot the frontier directly from the existing candidate surface:
   - ROI MSE versus JPEG-70 decode rate for `plain mask scaling` and `ours`
2. Confirm whether redistribution expands the feasible operating envelope:
   - not whether it wins at the selected operating point
3. Complete `smoke32` before making any stronger claim
4. Be ready to pivot the paper framing by the midpoint if the frontier remains overlapping

### Safe Claim Boundary After Follow-Up Review

The maximum safe redistribution-specific claim is now:

- redistribution may expand the **feasible operating envelope** at higher robustness settings

The following claim is **not** currently safe:

- redistribution improves robustness at matched ROI distortion on the shared frontier
