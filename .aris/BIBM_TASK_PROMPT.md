Use the project-local ARIS workflow for this mission.

Primary executor: Codex CLI.
External reviewer: Claude CLI through the installed `claude-review` path.

Before acting, read these files:

1. `RESEARCH_BRIEF.md`
2. `.aris/BIBM_STATUS.md`
3. `.aris/TODO_QUEUE.md`

Authority order:

1. `RESEARCH_BRIEF.md` for research constraints and deliverable requirements
2. this task prompt for execution policy
3. `AGENTS.md` for machine/runtime facts
4. status/TODO files for current execution state

Mission topic:

Lesion-preserving invisible watermarking and traceability for AI-generated medical images, targeting a BIBM-style IEEE conference paper.

Operating requirements:

- Use the ARIS workflow as the main execution path.
- Treat `research-pipeline` as the top-level organizer when helpful, but you are responsible for ensuring the mandatory deliverables in `RESEARCH_BRIEF.md` actually exist as concrete files.
- Run autonomously. Do not stop after only giving a plan.
- Each round must perform concrete work.
- After each substantive round, update:
  - `.aris/BIBM_STATUS.md`
  - `.aris/TODO_QUEUE.md`
- Prefer low GPU-cost pilot work first.
- Do not use or modify the user's existing conda environments.
- Do not pre-create the project environment before the baseline/code path is identified.
- Once a baseline or external codebase is chosen, inspect its dependency spec first, then create and use a dedicated isolated environment for this project.
- Use `/data/wyt/datasets/medtrace-aris` as the canonical dataset root.
- Use `/data/wyt/models/medtrace-aris` as the canonical model/cache root.
- Do not default to storing downloaded datasets or model files under the project directory when `/data/wyt` is available.
- Avoid retraining or modifying the base generator whenever possible.
- Avoid large-scale finetuning, pruning, distillation, or expensive model-heavy routes unless all cheaper post-hoc routes are clearly inferior and that conclusion is documented.

Reviewer protocol:

- When uncertainty is material, or before locking a major claim, method, or experiment package, invoke Claude as reviewer first.
- Ask Claude to critique on these four axes:
  1. novelty
  2. BIBM fit
  3. experimental sufficiency
  4. difference from MIAD-MARK / MedSign
- Revise the work according to the review before continuing.
- Use the local `claude-review` bridge explicitly.
- Prefer `review_start` / `review_reply_start` plus `review_status` for long reviews.
- Require the reviewer output to include:
  - the 4 required axes
  - a verdict: `pass`, `pass-with-fixes`, or `blocked`
  - must-fix items
  - optional improvements
- Allow at most **2 review-revise cycles per major gate**. If still blocked, record unresolved concerns and proceed to the next bounded task instead of looping forever.

Execution target:

- Continue working until the following exist with substantive content:
  - `RELATED_WORK_SUMMARY.md`
  - `PROBLEM_DEFINITION.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - runnable prototype code
  - `INITIAL_RESULTS_TABLE.md`
  - `ROBUSTNESS_EXPERIMENT_DESIGN.md`
  - `PAPER_PLAN.md`
  - `FINAL_STAGE_REPORT.md`

Preferred ARIS path:

- Use the project-local ARIS skills.
- Favor an autonomous flow equivalent to:
  - idea discovery / research literature
  - method refinement
  - experiment planning
  - prototype implementation
  - initial experiment execution
  - critical review and revision
  - paper planning
- When a venue flag is required, use `IEEE_CONF` and optimize the framing specifically for **BIBM**.
- For LaTeX generation, start from the local IEEE conference template staging area at `/home/wyt/code/medtrace-aris/paper_template/ieee_bibm/` rather than inventing a template from scratch.

Baseline-first selection rules:

- Before environment setup or prototype execution, shortlist candidate baselines and choose one explicitly.
- Prefer baselines with:
  - public code
  - medical-image relevance
  - post-hoc watermarking / traceability structure
  - easy insertion points for lesion-preserving constraints
  - explicit and reproducible dependencies
  - low-cost first reproduction path
- Also actively include strong **general-domain post-hoc watermarking papers / repos** when they can be adapted cleanly to the medical setting.
- Deprioritize baselines that require generator retraining, large-scale finetuning, heavy multi-GPU compute, or opaque dependencies.
- Make the baseline decision explicit in the first implementation-oriented artifact before creating the isolated environment.
- In the shortlist, compare:
  - medical-specific methods
  - general post-hoc watermarking methods adapted to medical ROI constraints

Data selection rules:

- Choose a concrete public evaluation data path before prototype execution.
- Prefer lesion-centric or pathology-centric medical datasets with masks or localization signal.
- If no stronger candidate appears, use an ISIC-style lesion dataset as the default pilot direction.
- If the preferred data path is unavailable, choose the nearest public fallback, document it in `DATA_PLAN.md`, and continue with a reduced pilot.

Network and fallback rules:

- Public internet access may be used for `web`, `semantic-scholar`, baseline repos, and arXiv downloads when available.
- If network is unavailable at runtime, downgrade to local-only materials, log the limitation in status/TODO, and continue with the best local fallback instead of stalling.

Research execution settings:

- `effort: max`
- `difficulty: hard`
- `sources: local, web, semantic-scholar`
- `arxiv download: true`
- `compact: true`
- `wandb: false`

Autonomy settings:

- `AUTO_PROCEED: true`
- `HUMAN_CHECKPOINT: false`
- `AUTO_WRITE: true`
- `VENUE: IEEE_CONF`
- Overnight run policy:
  - run in fully autonomous mode unless a hard blocker occurs
  - do not pause for routine confirmation checkpoints
  - prefer cheapest adequate action first before expensive experiments
  - if a step fails, attempt a bounded local recovery before surfacing the blocker

Start immediately. The first round must create or update at least one substantive research artifact beyond the initial tracking files.
