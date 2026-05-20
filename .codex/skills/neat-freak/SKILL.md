---
name: neat-freak
description: >
  Keep ARIS research-project execution fast and synchronized. Use for ARIS
  autopilot rounds, experiment handoff cleanup, status/TODO reconciliation,
  remote job manifests, and reducing redundant full-document reads.
---

# Neat-Freak for ARIS

Use this skill when an ARIS Codex executor is continuing research work, reconciling experiment status, or handing off to the next autonomous round.

## Goal

Make each ARIS round start from compact live state instead of rereading every long research artifact, while preserving reproducibility and avoiding duplicate experiments.

## Fast-Start Read Order

Read these first and stop if they answer the next action:

1. `.aris/EXECUTION_SNAPSHOT.md`
2. `.aris/TODO_QUEUE.md`
3. `.aris/remote_gpu_jobs.md`
4. `.aris/autopilot_supervisor_state.json`
5. The relevant `progress.json` files named in the snapshot

For sidecar rounds launched from `.aris/continue_sidecar.sh`, read `.aris/SIDECAR_TASKS.md` before the full TODO queue. Sidecars are budgeted maintenance passes, not full research rounds.

Read long files only on demand:

- `RESEARCH_BRIEF.md`: only when research scope or deliverables are unclear.
- `METHOD_DESIGN.md`, `EXPERIMENT_PLAN.md`, `CLAIM_EVIDENCE_MATRIX.md`: only before changing method/claim logic.
- `LATEST_2025_WATERMARKING_LIT.md`, `LITERATURE_BASIS.md`: only before literature/novelty changes.
- `PAPER_PLAN.md`, `FINAL_STAGE_REPORT.md`: only before writing or revising paper-facing text.

Do not dump entire long markdown files by default. Prefer `rg -n` for a concrete task ID, heading, or artifact path, then read a small line window around that hit.

## State Contract

Use one source of truth per concern:

- Live task state: `.aris/TODO_QUEUE.md`
- Narrative status and round log: `.aris/BIBM_STATUS.md`
- Fast handoff snapshot: `.aris/EXECUTION_SNAPSHOT.md`
- Remote experiment provenance: `.aris/remote_gpu_jobs.md`
- Machine/runtime facts: `AGENTS.md`

After any substantive round, update at least:

1. `.aris/EXECUTION_SNAPSHOT.md`
2. `.aris/TODO_QUEUE.md`
3. `.aris/BIBM_STATUS.md`

Also update `.aris/remote_gpu_jobs.md` whenever a remote job is launched, stopped, migrated, or found stale.

## Documentation Hygiene

Use a two-tier documentation policy so ARIS stays readable without losing auditability:

- High-frequency state files: update `.aris/EXECUTION_SNAPSHOT.md`, `.aris/TODO_QUEUE.md`, and `.aris/BIBM_STATUS.md` after every substantive round, after every 2-3 completed concrete tasks, after every long experiment completes, or after 60-90 minutes of autonomous work, whichever comes first.
- Remote runtime file: update `.aris/remote_gpu_jobs.md` whenever remote process/session/output status changes.
- Paper-facing documents: update files such as `RESEARCH_BRIEF.md`, `METHOD_DESIGN.md`, `EXPERIMENT_PLAN.md`, `CLAIM_EVIDENCE_MATRIX.md`, `PAPER_PLAN.md`, and `FINAL_STAGE_REPORT.md` only when method design, evidence, claims, experiment layout, or manuscript structure materially changes.
- Historical round notes: append concise historical records under `.aris/logs/rounds/` instead of keeping every old state snapshot in the active markdown files.
- Active markdown files should describe the current truth. Do not preserve superseded status blocks in active files when they can be summarized in the round log.
- Do not convert evidence-bearing or paper-facing markdown into logs. Preserve the latest structured version of those documents because they are paper assets, not transient status.

Before editing any long markdown file, identify whether it is a state file, runtime manifest, paper-facing asset, or historical log. If it is not a high-frequency state/runtime file, prefer appending a short round log and updating only the exact section whose claim or artifact changed.

Round log convention:

- Directory: `.aris/logs/rounds/`
- Filename: `YYYY-MM-DD_HHMM_<short-topic>.md`
- Content: timestamp, completed tasks, artifacts/results, claim impact, files changed, next action.

## Running Job Rules

Before launching any long job:

1. Check process evidence: `tmux ls`, `pgrep -af`, or remote `ps`.
2. Check log/progress evidence: recent log append, `progress.json`, or explicit status file.
3. Treat a job as running only when process evidence and progress/log evidence agree.
4. If process exists but progress/log is stale for more than 10 minutes, mark the task as `BLOCKED` or `VERIFY`; do not start a duplicate in the same output directory.
5. Never let two jobs write the same output directory.

For 232 MedTrace jobs, use independent output directories under:

`/data/wyt/datasets/medtrace-aris/eval/`

## Parallelism Policy

Prefer useful parallelism over duplicate work.

- Run independent ablations, attacks, or dataset shards in separate tmux sessions.
- Cap new launches when CPU load approaches the host core count or when the main validation job stops advancing.
- If contention appears, stop the newest non-critical T030/ablation sessions first.
- Keep the primary validation/scale-up job alive unless the user explicitly asks to stop it.

## Round Workflow

1. Read `.aris/EXECUTION_SNAPSHOT.md` and `.aris/TODO_QUEUE.md`.
2. Verify active jobs from process and progress files.
3. Pick one concrete next action from the highest-priority DOING/TODO item.
4. Execute the action.
5. Write enough metadata for the dashboard/supervisor to see it.
6. Update snapshot, TODO, status, and remote job log.
7. If results change a paper claim, invoke Claude review before locking the claim.

## Sidecar Workflow

Use this only while a long experiment is still running.

1. Read `.aris/SIDECAR_TASKS.md` and `.aris/EXECUTION_SNAPSHOT.md`.
2. Verify only the process/progress entries relevant to the selected sidecar action.
3. Complete one bounded action: reconcile state, inspect a completed artifact, prepare a lightweight script/manifest, or improve watcher/dashboard code.
4. Do not launch, stop, migrate, or duplicate experiments.
5. Keep the round under the command/read budget in `.aris/continue_sidecar.md`.
6. End with exact changed files and the next action.

## Snapshot Requirements

`.aris/EXECUTION_SNAPSHOT.md` must stay short and include:

- timestamp with timezone
- current phase
- active experiments with host/session/PID/progress/log/output
- next action
- stop/continue rules
- files changed in the last round
- known blockers

Use absolute times. Do not write vague relative dates such as "today" or "刚刚".
