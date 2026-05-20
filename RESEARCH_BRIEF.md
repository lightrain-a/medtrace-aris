# BIBM Paper Mission Brief

## Mission

Advance a BIBM-oriented paper project on:

**Lesion-preserving invisible watermarking and traceability for AI-generated medical images**

The working objective is to design a method that, as much as possible **without training or modifying the image generator itself**, embeds a **robust post-hoc watermark** into generated medical images while:

- preserving lesion regions and clinically relevant structures
- keeping medical visual quality high
- minimizing impact on downstream diagnosis
- resisting watermark removal and laundering attacks

Target venue framing: **IEEE BIBM-style conference paper**. Use `IEEE_CONF` when a venue flag is needed, but optimize the story, experiments, and framing specifically for **BIBM** rather than a generic ML venue.

For actual paper generation, use the local IEEE conference template staging area at:

- `/home/wyt/code/medtrace-aris/paper_template/ieee_bibm/`

This directory should be treated as the paper-template source of truth for the project unless the user later replaces it with a newer official BIBM-specific package.

## Hard Constraints

- Prefer **post-hoc** watermarking after image generation.
- Prefer **low GPU-cost** routes first.
- Store datasets under `/data/wyt/datasets/medtrace-aris` and model/checkpoint downloads under `/data/wyt/models/medtrace-aris`.
- Do **not** reuse or mutate the user's pre-existing conda environments. However, do **not** pre-create the project environment before the baseline/code path is clear. First inspect the chosen baseline's dependency requirements, then create an isolated environment tailored to that baseline.
- Avoid or strongly deprioritize:
  - retraining or modifying the base generator
  - large-scale finetuning
  - model pruning
  - distillation
  - LLM-family model pipelines as the core watermarking mechanism
- Favor methods that are reproducible with modest compute and can be validated with small-to-medium pilot experiments before any scale-up.

## Mandatory Deliverables

The task is not complete until all of the following exist with substantive content:

1. `RELATED_WORK_SUMMARY.md`
2. `PROBLEM_DEFINITION.md`
3. `METHOD_DESIGN.md`
4. `EXPERIMENT_PLAN.md`
5. runnable prototype code in the repository
6. `INITIAL_RESULTS_TABLE.md`
7. `ROBUSTNESS_EXPERIMENT_DESIGN.md`
8. `PAPER_PLAN.md`
9. `FINAL_STAGE_REPORT.md`

ARIS-native intermediate artifacts are also expected where applicable, including items such as:

- `BASELINE_SELECTION.md`
- `DATA_PLAN.md`
- `idea-stage/IDEA_REPORT.md`
- `refine-logs/FINAL_PROPOSAL.md`
- `review-stage/AUTO_REVIEW.md`
- `NARRATIVE_REPORT.md`

## Authority and Completion Contracts

When framework files disagree, use this precedence:

1. `RESEARCH_BRIEF.md` — research constraints, target, and deliverable contract
2. `.aris/BIBM_TASK_PROMPT.md` — execution mechanics and run-time policy
3. `AGENTS.md` — machine, GPU, environment, and local runtime facts
4. `.aris/BIBM_STATUS.md` / `.aris/TODO_QUEUE.md` — current execution state

`Substantive content` means:

- Each required Markdown deliverable must contain at least 3 non-trivial sections with concrete content, not placeholders.
- Each design/planning deliverable must include explicit assumptions, decisions, and next-step implications.
- Prototype code must run at least one documented command on at least one small test input without immediate import/runtime failure.
- Initial results must include at least one real measured output table or metric summary, even if pilot-scale.

## Technical Focus

The project should explicitly consider:

- lesion-aware or ROI-aware embedding constraints
- invisible watermark energy control in medically sensitive regions
- robust recovery / traceability under common image transformations
- removal / laundering attack resistance
- clinical-task preservation, such as segmentation or diagnosis consistency

Candidate solution families may include low-cost post-hoc signal-processing or optimization-based watermarking approaches, but do not lock in a method before evidence review.

## Cross-Domain Reference Policy

Do not restrict the search space to explicitly medical-image watermarking papers only.

The executor should also actively mine the broader literature on:

- post-hoc image watermarking
- robust invisible watermarking
- provenance / traceability watermarking
- image-space residual control
- perceptual or region-aware distortion allocation

when those ideas can be adapted cleanly to the medical setting.

The intended contribution may therefore be:

- importing a strong post-hoc watermarking mechanism from the general image domain
- adding medically meaningful lesion/ROI-aware constraints
- validating the medical-specific trade-offs explicitly

This means the paper may be strongest as a **medical adaptation of a broader post-hoc watermarking direction**, provided the biomedical motivation and evaluation are convincing.

## Baseline-First Selection Policy

Before environment setup or prototype execution, select the baseline/code path using the following priority order.

### Preferred baseline properties

Prioritize baselines that satisfy as many of these as possible:

1. **Public code available**
2. **Medical-image relevant**
3. **Post-hoc watermarking or traceability workflow**
4. **Easy to modify toward lesion-preserving constraints**
5. **Dependency stack is explicit and reproducible**
6. **Modest compute footprint for first reproduction**
7. **Clear evaluation protocol and outputs**

### Positive selection criteria

- Has a public repository with runnable instructions
- Targets medical images, medical watermarking, medical authenticity, traceability, or closely adjacent tasks
- Or is a strong general-domain post-hoc watermarking baseline that can be adapted cleanly to medical-image constraints
- Supports or can be adapted to **post-generation** / **post-hoc** watermarking rather than requiring generator retraining
- Has a code structure where lesion-aware masking, ROI penalties, or perceptual constraints can be inserted with limited surgery
- Ships one or more of:
  - `requirements.txt`
  - `environment.yml`
  - `pyproject.toml`
  - Dockerfile
  - clear install commands
- Reproduction looks feasible on a single local GPU or CPU-assisted pilot for the first pass
- Produces concrete outputs that can be reused for downstream robustness and image-quality evaluation

### Negative selection criteria

Deprioritize or reject baselines that:

- require modifying or retraining a large generator before any useful result can be obtained
- depend on large-scale finetuning, pruning, distillation, or multi-GPU pretraining
- have missing or obviously stale dependency instructions with no realistic repair path
- are natural-image only with no plausible path to medical-image evaluation
- are so entangled that post-hoc lesion-preserving constraints cannot be added cleanly
- require proprietary assets or inaccessible checkpoints for the first meaningful run

### Selection procedure

The executor should:

1. build a shortlist of candidate baselines
2. score each against the criteria above
3. explicitly include both:
   - medical-specific candidates
   - strong general-domain post-hoc watermarking candidates
4. explain why the top candidate is the best launch point
5. only then inspect dependencies and create the isolated environment

The first implementation-oriented artifact should make the baseline decision explicit and justified.

## Data Selection and Fallback Policy

Before prototype execution, choose a concrete evaluation data path.

### Preferred data properties

- public access
- medically meaningful lesion or pathology content
- ROI / lesion masks or clinically meaningful localization signal
- compatible with low-cost pilot evaluation
- compatible with downstream quality, lesion-preservation, and diagnosis-preservation checks

### Default pilot preference

If no stronger medical-image baseline/data path is found, prefer a public lesion-centric dataset with masks for the first pilot. A strong default is an **ISIC-style lesion dataset** because it supports lesion-region preservation analysis and lightweight pilot evaluation.

### Fallback rule

If the preferred dataset or baseline cannot be accessed or reproduced quickly:

1. choose the nearest public medical dataset with usable annotations
2. document the compromise in `DATA_PLAN.md`
3. proceed with a reduced pilot rather than blocking the whole workflow

The executor must not silently invent a dataset choice.

## Required Reviewer Protocol

When uncertainty is material, or before locking any key problem statement, method claim, or experiment package, invoke **Claude as reviewer** and ask for a critical review on exactly these four axes:

1. **Novelty**
2. **BIBM fit**
3. **Experimental sufficiency**
4. **Difference from MIAD-MARK / MedSign**

The executor must revise the work based on the review before continuing.

### Reviewer Invocation Contract

For this project, the reviewer is the local `claude-review` bridge used from Codex.

Expected behavior:

- Use `review_start` / `review_reply_start` plus `review_status` for long reviews
- Use `review` only for short checks
- Save the returned `jobId` / `threadId` in notes or status when relevant

Each major review should explicitly return:

- assessment on the 4 required axes
- a short verdict (`pass`, `pass-with-fixes`, or `blocked`)
- must-fix items
- optional improvements

### Reviewer Iteration Cap

For any single major gate, allow at most **2 review-revise cycles**.

If the work is still blocked after 2 cycles:

- document unresolved concerns
- add follow-up TODO items
- proceed to the next best bounded task instead of looping indefinitely

## Execution Protocol

- Every round must perform **concrete task execution**, not only planning.
- Before running project Python code, inspect the selected baseline/code path and then bootstrap a dedicated project environment tailored to those dependencies. Keep all environment changes isolated to that environment.
- Do not scatter datasets or model downloads under the project tree by default. Use `/data/wyt/datasets/medtrace-aris` and `/data/wyt/models/medtrace-aris` as the canonical storage roots unless a later explicit override is approved.
- Public internet access may be used for literature, baseline repos, and arXiv downloads when available. If network access is unavailable at runtime, downgrade to local-only materials, record the limitation in status/TODO, and continue with the best local fallback.
- After every substantive round, update:
  - `.aris/BIBM_STATUS.md`
  - `.aris/TODO_QUEUE.md`
- Each round update must record:
  - what was done
  - what artifacts changed
  - what the latest reviewer verdict was, if any
  - what the next concrete action is
- Prefer pilot experiments and low-cost sanity checks before broader sweeps.
- If a blocker appears, document the blocker, evidence, and the cheapest next step instead of stalling silently.

## Suggested Framing Priorities

- Emphasize **medical fidelity**, **lesion preservation**, and **traceability**
- Make clear why generic natural-image watermarking is insufficient for medical settings
- Make the distinction versus prior medical-image watermarking work explicit and evidence-backed
- Keep the paper story compact and BIBM-appropriate: problem relevance, practical method, clinically meaningful evaluation, and robustness evidence
