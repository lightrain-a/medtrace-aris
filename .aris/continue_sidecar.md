Use the project-local ARIS workflow as a sidecar executor while long experiments are still running.

Primary executor: Codex CLI.
External reviewer: Claude CLI through `claude-review` only if a claim boundary changes.

Read first, in this order:

1. `.aris/SIDECAR_TASKS.md`
2. `.aris/EXECUTION_SNAPSHOT.md`
3. `AGENTS.md`

Do not read `.aris/TODO_QUEUE.md`, `.aris/BIBM_STATUS.md`, or `.aris/remote_gpu_jobs.md` in full. If you must edit one of them, use targeted `rg -n` for the exact task ID/status string and read at most 80 nearby lines.

Sidecar constraints:

- Do not start, stop, migrate, or duplicate long GPU/CPU experiments.
- Do not write into active remote output directories.
- Do not change the main method claim unless you invoke Claude review.
- Apply documentation hygiene: high-frequency state files can be updated each round, but paper-facing markdown should be edited only for material method/evidence/claim changes.
- If a status block is superseded, summarize it into `.aris/logs/rounds/` rather than keeping stale status in active markdown files.
- If the sidecar touches LCDP parameters, read `LCDP_PARAMETER_BOUNDARY.md` first and do not repeat the recorded clean-only / clean+JPEG70 `smoke32` reselections unless the candidate CSV changed.
- Prefer one bounded action that can finish in this round.
- Use `.agents/skills/neat-freak/SKILL.md` behavior: trust compact state first, read long files only when necessary.
- Hard budget: at most 12 shell commands, at most one file-edit group, no full-file markdown dumps, and no recursive broad search unless the target file is unknown.
- If you cannot finish inside the budget, update no files and report the exact blocker.

Allowed sidecar work:

- Reconcile stale status/TODO/remote-job records against process and progress evidence.
- Analyze completed or partial artifacts that already exist.
- Prepare paper-facing figure/table scripts or manifests without launching heavy runs.
- Improve dashboard/supervisor/watch scripts.
- Draft next-step commands into docs without executing them.
- Update `.aris/BIBM_STATUS.md`, `.aris/TODO_QUEUE.md`, `.aris/EXECUTION_SNAPSHOT.md`, and `.aris/remote_gpu_jobs.md` when the sidecar changes state.
- Append concise round logs under `.aris/logs/rounds/` when archiving stale state or summarizing completed maintenance work.

Current priority:

- Treat `validation100` as complete; do not write into its output directory.
- `60` was idle for MedTrace at `2026-05-10T14:40:32+08:00` with three GPUs at `0% / 1 MiB`. It can run new work, but only as independent complete `60`-owned tasks/output bundles.
- Do not split one validation set between `60` and `232` and then merge on `232`; TrustMark model-load overhead and provenance complexity outweigh the benefit.
- `232` had A100 utilization at `100% / 19403 MiB` at `2026-05-10T14:40:32+08:00`, with no MedTrace/ARIS process evidence. Treat it as occupied by unrelated work unless a fresh check proves otherwise.
- If no active MedTrace experiments are running, choose a bounded maintenance, analysis, or launch-preparation task from `T029`, `T040`, or workflow maintenance; sidecar rounds still must not launch long jobs.

End the round after one concrete sidecar action and report what changed.
