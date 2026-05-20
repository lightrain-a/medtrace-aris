Use the ARIS workflow to continue the BIBM mission after the smoke32 crossover experiment has completed.

Before acting, read:

1. `RESEARCH_BRIEF.md`
2. `.aris/BIBM_STATUS.md`
3. `.aris/TODO_QUEUE.md`
4. `INITIAL_RESULTS_TABLE.md`
5. `METHOD_DESIGN.md`
6. `PAPER_PLAN.md`
7. `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/summary.json`
8. `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/candidate_crossover.json`
9. `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_full/frontier_summary_jpeg70.md`

Concrete tasks for this continuation round:

- Treat the completed smoke32 crossover as the hard evidence gate for redistribution.
- Update `INITIAL_RESULTS_TABLE.md` with the final N=32 numbers and the full frontier conclusion.
- Update `METHOD_DESIGN.md` to lock the claim boundary. If the full frontier overlaps, make lesion-aware post-hoc control the primary method claim and demote redistribution to secondary/conditional analysis.
- Update `PAPER_PLAN.md` and `FINAL_STAGE_REPORT.md` accordingly.
- Update `.aris/BIBM_STATUS.md` and `.aris/TODO_QUEUE.md`; mark `T017C`/`T017E` as done if appropriate, and move to `T015` lesion-analysis proxy or `T016` synthetic scope check.
- If uncertainty remains material after reading the full frontier artifact, invoke Claude via `claude-review` on novelty, BIBM fit, experiment sufficiency, and MIAD-MARK / MedSign differentiation before locking claims.

Do concrete edits, not only a plan. Do not start another heavy GPU experiment until the completed crossover results are interpreted and the next cheap bounded task is chosen.
