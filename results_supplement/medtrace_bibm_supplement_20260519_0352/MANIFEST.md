# MedTrace BIBM Supplement Manifest

- Created: `2026-05-19T03:52:32`
- Input bundle: `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60`
- New experiments run: `False`
- Bootstrap replicates: `10000`

## Inputs Read

- `summary.json`
- `per_variant_metrics.csv`
- `candidate_metrics.csv`
- `table1_main_baselines.csv`
- `table6_candidate_selection.csv`
- `table7_jpeg50_gate_tradeoff.csv`

## Outputs Generated

- `statistics/table_stats_significance.csv`
- `feasibility/table_feasible_vs_all_sample.csv`
- `runtime/table_runtime_candidate_cost.csv`
- `candidates/table_candidate_family_analysis.csv`
- `prediction_consistency/NOT_AVAILABLE.md`
- `latex_snippets/supplementary_experiment_snippets.tex`
- `source_copies/` with key input CSV/JSON files
- `logs/commands_run.sh` and `logs/environment.txt`

## Derived From Existing ISIC500 v3

All statistical, feasibility, runtime/candidate, and candidate-family analyses are computed from existing ISIC500 v3 result files. No ISIC500 rerun and no timing smoke were performed.

## Missing or Not Available

No validated dermoscopy/ISIC/HAM10000 medical classifier checkpoint with matching inference code was found, so prediction consistency is marked NOT_AVAILABLE.

## Supported Paper Conclusions

- MedTrace reduces protected-region distortion relative to vanilla TrustMark under the stated clean+JPEG70 gate.
- MedTrace-J50 trades higher protected-region distortion for substantially higher JPEG50 EDR.
- Candidate accounting shows MedTrace is not only simple mask scaling.
- Feasible-only reporting is transparent, with a vanilla-imputed all-sample sensitivity check.

## Unsupported Conclusions

- Do not claim clinical safety.
- Do not claim diagnosis preservation.
- Do not claim all-attack robustness.
- Do not describe ImageNet-ResNet18 stress proxy results as medical-classifier evidence.

## Classifier Search Notes

- `.aris/restore_safety/codex_before_restore_20260513_185850/.tmp/plugins/plugins/hugging-face/skills/vision-trainer/references/image_classification_training_notebook.md`
- `.aris/restore_safety/codex_before_restore_20260513_185850/.tmp/plugins/plugins/hugging-face/skills/vision-trainer/scripts/image_classification_training.py`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_v2_smoke_isic_gpu0/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_v2_smoke_isic_gpu0/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_v2_smoke_isic_gpu0/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_v3_smoke_isic_gpu0/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_v3_smoke_isic_gpu0/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_v3_smoke_isic_gpu0/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/chain_progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard1/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard1/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard1/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/prediction_consistency/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard2/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard2/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard2/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard0/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard0/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/shard0/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_smoke_isic_gpu0/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_smoke_isic_gpu0/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_smoke_isic_gpu0/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/chain_progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard1/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard1/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard1/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard2/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard2/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard2/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard0/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard0/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/shard0/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/chain_progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard1/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard1/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard1/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard2/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard2/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard2/progress.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard0/summary.partial.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard0/summary.json`
- `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/shard0/progress.json`
