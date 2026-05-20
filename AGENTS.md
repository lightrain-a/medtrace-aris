<!-- ARIS-CODEX:BEGIN -->
## ARIS Codex Skill Scope
ARIS Codex packages installed in this project: skills-codex,skills-codex-claude-review
Managed entries: 69
Manifest: `.aris/installed-skills-codex.txt`
ARIS repo root: `/home/wyt/code/medtrace-aris/.vendor/aris`
Project skill path: `.agents/skills/<skill-name>`
For ARIS Codex workflows, prefer the project-local skills under `.agents/skills/`.
When a skill needs ARIS helper scripts, resolve the repo root from the manifest or set it explicitly:
`ARIS_REPO=$(awk -F'	' '$1=="repo_root"{print $2; exit}' "/home/wyt/code/medtrace-aris/.aris/installed-skills-codex.txt")`
Do not edit or delete symlinked skills in place; update upstream or rerun:
`bash /home/wyt/code/medtrace-aris/.vendor/aris/tools/install_aris_codex.sh "/home/wyt/code/medtrace-aris" --reconcile`
For copied Codex installs, use:
`bash /home/wyt/code/medtrace-aris/.vendor/aris/tools/smart_update_codex.sh --project "/home/wyt/code/medtrace-aris"`
<!-- ARIS-CODEX:END -->

## GPU Environment
- gpu: local
- This machine has direct GPU access (no SSH needed)
- GPU: 1x NVIDIA A100-SXM4-80GB
- GPU memory: 80 GB
- Driver / CUDA: NVIDIA driver `580.82.07`, CUDA `13.0` reported by `nvidia-smi`
- Canonical dataset root: `/data/wyt/datasets/medtrace-aris`
- Canonical model/cache root: `/data/wyt/models/medtrace-aris`
- Experiment environment policy: do NOT pre-create an environment yet. First identify the baseline repo/code path and inspect its dependency requirements. Then create and use a dedicated isolated environment for this project. Do NOT use or modify the user's existing environments such as `wmrt2`.
- Baseline-first rule: if a baseline repository is adopted, derive the isolated environment from that baseline's dependency spec before running experiments.
- Optional bootstrap helper: `/home/wyt/code/medtrace-aris/.aris/setup_env.sh` may be used later as a fallback template, but it is not mandatory before the baseline is chosen.
- Code directory: `/home/wyt/code/medtrace-aris/`
- code_sync: local
- wandb: false
- Network assumption: Codex-side network access is expected for literature/baseline retrieval when available, but the task framework includes a local-only fallback if runtime network access fails.
- Notes:
  - `nvidia-smi` currently shows a single visible GPU (`GPU 0`)
  - Multi-GPU scheduling is not applicable on this host as currently exposed
  - GPU-first rule: any TrustMark encode/decode evaluation, learned segmenter proxy, classifier/Grad-CAM check, or image-model inference must use CUDA when CUDA is available. Use script default `--device auto` or explicit `--device cuda`; pass `--device cpu` only for a documented CPU-only fallback or tiny syntax/smoke check that is not used as an official result.
  - Environment creation is intentionally deferred until baseline dependencies are known
  - Dataset downloads, extracted archives, metadata, splits, smoke assets, and synthetic subsets should be stored under `/data/wyt/datasets/medtrace-aris`
  - Model downloads and baseline checkpoint/cache material should be stored under `/data/wyt/models/medtrace-aris`
  - Existing user environments are off-limits unless the user explicitly approves reuse

## Remote GPU Candidate: 232
- SSH: `ssh 232`
- Hostname: `222.20.126.232`
- Login user: `wyt`
- Connectivity: non-interactive SSH command execution verified on `2026-05-09`
- GPU: 1x NVIDIA A100-SXM4-80GB
- Observed status on `2026-05-09`: GPU visible but busy, about 37.7 GB allocated by an existing Python process and utilization at 100%
- Remote project status on `2026-05-09`: `/home/wyt/code/medtrace-aris` was not present yet
- Remote data status on `2026-05-09`: `/data/wyt` exists, but `/data/wyt/datasets/medtrace-aris` was not populated yet
- Remote Python status on `2026-05-09`: system `python3` is available (`Python 3.12.3`); no `conda`, `mamba`, `micromamba`, `/opt/conda`, `~/miniconda3`, or `~/anaconda3` was detected
- Remote deployment policy:
  - Treat `232` as an optional remote GPU backend, not the default local backend.
  - Before using it for this project, sync only required code and selected data subsets; do not blindly copy the full project tree if large caches or environments are present.
  - Build a dedicated project environment on 232, preferably under `/data/wyt/envs/medtrace-aris` or an equivalent isolated path, and do not reuse unrelated user environments.
  - Check `nvidia-smi` before each launch; if the single GPU is busy, queue CPU-safe prep locally or wait instead of preempting other work.
  - Store remote datasets under `/data/wyt/datasets/medtrace-aris` and remote models/caches under `/data/wyt/models/medtrace-aris`.
- Known working 232 route as of `2026-05-10 00:05 +08:00`:
  - Project path: `232:/home/wyt/code/medtrace-aris`
  - Environment: `232:/data/wyt/envs/medtrace-aris`
  - Python: `/data/wyt/envs/medtrace-aris/bin/python`
  - CUDA check: PyTorch `2.1.2+cu121`, A100 visible
  - Data path: `232:/data/wyt/datasets/medtrace-aris/isic2018`
  - Launch pattern: `tmux new-session -d -s <session> "bash -lc 'cd /home/wyt/code/medtrace-aris && CUDA_VISIBLE_DEVICES=0 /data/wyt/envs/medtrace-aris/bin/python <script> ... 2>&1 | tee <log>'"`
  - Result watcher template: `.aris/watch_remote_232_proxy_aware.sh`
  - Before launching future remote jobs, rsync the changed project files and needed `/data/wyt` subset, then write job metadata to `.aris/remote_gpu_jobs.md`.

## Remote GPU Candidate: 60
- SSH: `ssh 60`
- Hostname: `workstation3090`
- Login user: `yutong`
- Connectivity: non-interactive SSH command execution verified on `2026-05-10`
- GPU: 3x consumer NVIDIA GPUs, currently `2x RTX 3090 24GB + 1x RTX 3090 Ti 24GB`
- Detached background launch: `tmux` works
- Conda: available at `/home/hdd/yutong/miniconda3/bin/conda`
- Known working 60 route as of `2026-05-10 13:32 +08:00`:
  - Project path: `60:/home/hdd/yutong/code/medtrace-aris`
  - Environment: `60:/home/hdd/yutong/envs/medtrace-aris`
  - Python: `/home/hdd/yutong/envs/medtrace-aris/bin/python`
  - CUDA check: PyTorch `2.1.2+cu121`, CUDA available
  - Data path: `60:/home/hdd/yutong/data/medtrace-aris`
  - Model/cache path: `60:/home/hdd/yutong/models/medtrace-aris`
  - Launch pattern: `tmux new-session -d -s <session> "bash -lc 'cd /home/hdd/yutong/code/medtrace-aris && CUDA_VISIBLE_DEVICES=<gpu> /home/hdd/yutong/envs/medtrace-aris/bin/python <script> ... 2>&1 | tee <log>'"`
- Remote deployment policy:
  - Treat `60` as the preferred parallel backend when its three GPUs are idle, especially for shardable smoke32/stress/ablation jobs.
  - Do not assume `/data/wyt` exists on 60. Use `/home/hdd/yutong/data/medtrace-aris` for remote data and sync final results back to the canonical local `/data/wyt/datasets/medtrace-aris`.
  - Build and reuse the dedicated conda environment under `/home/hdd/yutong/envs/medtrace-aris`; do not reuse unrelated user environments.
  - Before launching, rsync changed project files and only the required data subset. After completion, rsync result shards back to local `/data/wyt`.
  - Prefer independent complete jobs on 60. Do not split the same validation set between 60 and 232 and then merge only on 232; this wastes TrustMark model-load time and complicates provenance. If a task is internally shardable on 60, keep all shards within a single 60-owned output bundle and sync the finished bundle back to local `/data/wyt`.

## Remote GPU Pool Snapshot
- Snapshot time: `2026-05-09 22:33 +08:00`
- Candidate hosts: `60`, `231`, `232`, `67`, `69`
- All hosts have non-interactive SSH command execution.
- Detached background launch:
  - `60`: `tmux` works
  - `67`: `tmux` works
  - `69`: `tmux` works
  - `232`: `tmux` works
  - `231`: no `tmux` detected; `nohup` detached launch works
- Current GPU status at snapshot:
  - `231`: 1x A100 80GB, about 19.8 GB used, 58% utilization; `/data/wyt` has about 5.7 TB free; `/home/wyt/code/medtrace-aris` is not present yet
  - `232`: 1x A100 80GB, about 20.3 GB used, 100% utilization, one Python process
  - `67`: 1x A100 80GB, about 61.8 GB used, 100% utilization, three Python processes from `/home/lishixin/miniconda3/envs/ls_main`
  - `69`: 1x A100 80GB, about 68.8 GB used, 100% utilization, two Python processes from `/home/lishixin/miniconda3/envs/cropa`
- Preferred remote order for new MedTrace jobs when checked at launch time:
  1. `60` for shardable MedTrace jobs when its three 24GB GPUs are idle; use conda env `/home/hdd/yutong/envs/medtrace-aris`, remote data `/home/hdd/yutong/data/medtrace-aris`, and sync results back to local `/data/wyt`.
  2. `231` for single large A100 jobs when available. Use `nohup` or a project-local job wrapper because tmux is absent. First sync the minimal project tree, required split/images/masks, and dedicated environment under `/data/wyt`.
  3. `232` if utilization drops or memory is sufficient.
  4. `67` / `69` only when their A100s are no longer occupied.
- User directive on `2026-05-09 22:33 +08:00`: do not run the next large experiments on the local CPU path. Prefer 231 GPU for pilot512, ablations, robustness curves, synthetic checks, and figure-data generation unless a fresh `nvidia-smi` check shows it is unavailable.
- Do not assume project/data/env exists remotely:
  - `60` currently has `/home/hdd/yutong/code/medtrace-aris`, `/home/hdd/yutong/envs/medtrace-aris`, and the staged ISIC `smoke32` subset under `/home/hdd/yutong/data/medtrace-aris/isic2018`.
  - `69` currently has `/home/wyt/code/medtrace-aris` plus `/data/wyt/datasets/medtrace-aris` and `/data/wyt/models/medtrace-aris`.
  - `231`, `232`, and `67` need project/data/env verification or sync before real jobs.
- Remote launch rule: always run a fresh `nvidia-smi` check immediately before launch and write the selected host, command, PID, log path, and output directory into `.aris/remote_gpu_jobs.md`.
