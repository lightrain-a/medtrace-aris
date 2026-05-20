# BIBM Mission Status

- Mission: Lesion-preserving invisible watermarking and traceability for AI-generated medical images
- Venue target: IEEE BIBM (`IEEE_CONF` formatting path when needed)
- Executor: Codex CLI
- Reviewer: Claude CLI via `claude-review`
- Status: `t050-kvasir-external-complete`
- Current phase: `paper-claim-review-blocked`
- Last updated: `2026-05-19 15:50 +08:00`

## Deliverables

| Deliverable | Status | Path | Notes |
|---|---|---|---|
| Related work summary | DRAFTED | `RELATED_WORK_SUMMARY.md` | Revised and retained as the current literature grounding |
| Problem definition | DRAFTED | `PROBLEM_DEFINITION.md` | Revised and retained as the current problem anchor |
| Method design | DRAFTED | `METHOD_DESIGN.md` | Pivoted to decode-gated lesion/JND adaptation; redistribution demoted to negative/conditional ablation |
| Experiment plan | DRAFTED | `EXPERIMENT_PLAN.md` | Added fair `LCDP-search` block and go/no-go gate before broader expansion |
| Runnable prototype code | DRAFTED | `src/lesionshield_trace/`, `scripts/smoke_trustmark.py`, `scripts/eval_isic_batch.py`, `scripts/analyze_crossover_gate.py`, `scripts/eval_lesion_proxy.py`, `scripts/eval_lcdp_search.py`, `scripts/eval_second_backbone.py`, `scripts/build_scaleup_package.py`, `scripts/eval_trustmark_benchmark_generalization.py`, `scripts/prepare_trustmark_benchmark_data.py`, `scripts/eval_learned_segmenter_proxy.py`, `scripts/build_gradcam_attention_grid.py`, `scripts/prepare_cancernet_sca_synth.py`, `scripts/summarize_synthetic_scope.py` | Proxy, fair/proxy-aware LCDP, learned-segmenter audit, Grad-CAM-style diagnostic visualization, scale-up packaging, telemetry, second-backbone sanity, generic TrustMark benchmark, and synthetic-scope evaluators now exist |
| Initial results table | DRAFTED | `INITIAL_RESULTS_TABLE.md` | Smoke result, `smoke1`, `smoke32` crossover, lesion proxy, fair LCDP smoke2/smoke8/smoke32, LCDP proxy join, proxy-aware LCDP sweep, validation100, learned segmenter proxy, bounded T021 ablations, T022 figure package, and DWT-DCT-SVD sanity baseline now included |
| Robustness experiment design | DRAFTED | `ROBUSTNESS_EXPERIMENT_DESIGN.md` | Claude-required remover attack and CI plan added |
| Paper outline | DRAFTED | `PAPER_PLAN.md` | Pivoted to lesion-aware post-hoc control; redistribution demoted |
| Final stage report | DRAFTED | `FINAL_STAGE_REPORT.md` | Full crossover interpretation and next action recorded |
| LCDP review | DONE | `review-stage/LCDP_CLAUDE_REVIEW.md` | Claude verdict: `pass-with-fixes`; stop coding until claims/evidence are explicit |
| LCDP validation100 review | DONE | `review-stage/LCDP_VALIDATION100_REVIEW.md` | Claude verdict: conditional BIBM GO only with explicit background/proxy costs and no diagnostic-safety claim |
| Claim/evidence matrix | DONE | `CLAIM_EVIDENCE_MATRIX.md` | Defines go/no-go criteria for LCDP vs analysis-paper pivot |
| LCDP update review | DONE | `review-stage/LCDP_UPDATE_REVIEW.md` | Claude verdict: `pass-with-fixes`; fair decode-gated baseline added after review |
| LCDP smoke32 review | DONE | `review-stage/LCDP_SMOKE32_REVIEW.md` | Claude verdict: `blocked`; implement proxy-aware LCDP before synthetic scope |
| 2025 literature refresh | DONE | `LATEST_2025_WATERMARKING_LIT.md` | Adds MedSign, WAM, MaskWM, SEAL, TrustMark ICCV 2025, VINE/W-Bench, and diffusion-editing/removal attack references |
| Second-backbone sanity baseline | DONE | `SECOND_BACKBONE_BASELINE.md` | DWT-DCT-SVD `invisible-watermark` smoke8 sanity baseline completed after `T024` |
| Proxy-aware scale-up package | DONE | `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/`, `/data/wyt/datasets/medtrace-aris/eval/paper_figures_validation100/` | Validation100 package is complete with bootstrap CIs, broader attacks, runtime/memory telemetry, residual panels, boundary analysis, T037 learned-segmenter audit, T021 bounded ablations, and T022 paper figure/table package; `T027`/`T028` evidence is included; do not relaunch validation100 |
| TrustMark benchmark generalization | DOING | `TRUSTMARK_BENCHMARK_GENERALIZATION_PLAN.md`, `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/` | `T030` DIV2K32 completed and synced locally; negative for a broad generic claim because vanilla keeps stronger decode while LCDP/importance variants lose JPEG70 decode |
| Synthetic generated-image scope | DONE | `/data/wyt/datasets/medtrace-aris/cancernet_sca_synth/`, `/data/wyt/datasets/medtrace-aris/eval/synthetic_scope_cancernet_synth25/` | Cancer-Net SCa-Synth `synth25` completed; supports generated-dermoscopy applicability only because masks are deterministic pseudo masks, not GT lesion labels |
| First paper draft | DONE | `paper/main.tex`, `paper/main.pdf`, `paper/compile.log`, `paper/COMPILE_AUDIT.md` | IEEE/BIBM single-file LaTeX draft now compiles with isolated TinyTeX. Current PDF is 8 pages, has Type 1 embedded fonts, no placeholder/TODO/undefined-ref text, and passed focused numerical-claim spot checks against ISIC500 artifacts. |
| Evaluation alignment | DONE | `EVALUATION_ALIGNMENT.md`, `scripts/eval_lcdp_search.py`, `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_q_bch5_bitmetrics/` | Baseline protocol is corrected to upstream TrustMark `Q + BCH_5` with exact-match and bit-level decode metrics; the completed smoke8 check shows current LCDP fails the fair decode gate versus plain mask scaling, so old implicit-model result tables must be treated as legacy/P evidence unless regenerated |
| Grad-CAM-style diagnostic attention | DONE | `scripts/build_gradcam_attention_grid.py`, `/data/wyt/datasets/medtrace-aris/eval/t029_gradcam_attention_validation100/` | `T029` completed on `60` with CUDA for eight validation100 cases. It compares original, `plain_mask_scaling`, and `lcdp_proxy_drop_0.005` using the T037 TinyUNet checkpoint; manifest records legacy `P+BCH_5` regeneration and diagnostic-only scope. |
| MedTrace BIBM pilot runner | DONE | `scripts/eval_medtrace_bibm.py`, `scripts/summarize_medtrace_bibm.py`, `scripts/run_medtrace_bibm_60_chain.sh`, `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_q_bch5_60/`, `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_synth25_pilot_q_bch5_60/` | Gate-correct candidate-pool semantics are implemented and smoke-tested. ISIC validation100 pilot completed on `60` with three GPU shards and synced locally: `num_images=100`, Full MedTrace clean/JPEG70/JPEG50 EDR `1.0/1.0/0.6`, ROI MSE `1.3561`, boundary MSE `1.3744`, PDR `0.2940`, infeasible rate `0.0`, safe-candidate rate `0.58`. Synth25 case study completed after fixing vanilla baseline infeasible semantics: `num_images=25`, Full MedTrace infeasible rate `0.08`, safe-candidate rate `0.48`; masks are proxy/pseudo only. |
| MedTrace BIBM pilot v2 baselines | DONE | `scripts/eval_medtrace_bibm.py`, `scripts/summarize_medtrace_bibm.py`, `scripts/run_medtrace_bibm_60_chain.sh`, `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic_validation100_pilot_v2_baselines_q_bch5_60/`, `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_synth25_pilot_v2_baselines_q_bch5_60/`, `MEDTRACE_BIBM_PILOT_V2_RESULTS.md` | Added pip-package `blind-watermark` DWT-DCT-SVD baseline, DWT-DCT-SVD + mask adaptation, and `full_medtrace_jpeg50_gate` as a trade-off ablation. Local and remote one-image smoke passed. ISIC validation100 v2 completed on `60` and synced locally: Full MedTrace clean/JPEG70/JPEG50 EDR `1.0/1.0/0.60`, ROI MSE `1.3561`; JPEG50-gated MedTrace reached JPEG50 EDR `1.0` with ROI MSE `1.4598`. DWT-DCT-SVD is a weak traditional baseline: clean/JPEG70/JPEG50 `1.0/1.0/0.86`, ROI MSE `11.9457`, PSNR `37.2624`. Synth25 v2 completed with proxy/pseudo masks only. |
| MedTrace BIBM v3 ISIC500 scale-up | DONE | `scripts/run_medtrace_bibm_isic500_v3_60.sh`, `scripts/build_medtrace_residual_visualizations.py`, `scripts/eval_prediction_consistency.py`, `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/`, `MEDTRACE_BIBM_V3_ISIC500_RESULTS.md` | Core method logic unchanged. ISIC canonical data was expanded from the downloaded training archives to 2694 paired images/masks, and `isic500_v3.txt` was created with 500 paired IDs. Local and remote v3 one-image smoke passed. The 60 three-GPU ISIC500 run completed and synced locally: Full MedTrace clean/JPEG70/JPEG50 EDR `0.994/0.994/0.600`, ROI MSE `1.6556`, boundary MSE `1.5334`; JPEG50-gated Full MedTrace reached `0.992/0.992/0.992` with ROI MSE `1.7743`. Residual visualization samples and optional prediction-consistency audit were generated. |
| Kvasir-SEG external modality | DONE | `scripts/prepare_kvasir_seg.py`, `scripts/run_medtrace_kvasir_60.sh`, `scripts/summarize_kvasir_external_modality.py`, `results_supplement/medtrace_kvasir_external_modality_20260519_0748/`, `results_supplement/medtrace_kvasir_external_modality_20260519_0748.zip` | Kvasir300 and Kvasir1000 completed on `60` using TrustMark-family methods only by default. Kvasir1000 processed `1000` images: Full MedTrace clean/JPEG70/JPEG50 EDR `0.998/0.998/0.739`, ROI MSE `1.20118`, boundary MSE `1.09976`; MedTrace-J50 reached JPEG50 EDR `0.997`. Candidate selection did not fully collapse to Naive (`773/1000` Naive, `225/1000` non-Naive, `2/1000` infeasible). Final package and zip integrity audit passed. |

## Current Risks / Blockers

- Semantic Scholar API returned HTTP 429 during literature search; web + arXiv + direct repo inspection were used instead.
- The completed `smoke32` crossover did not prove that texture-guided redistribution beats simple mask scaling; this stronger claim is now demoted.
- User-raised risk: residual redistribution may preserve ROI better while still damaging the decoder-relevant signal structure. Decode preservation must therefore be treated as a hard acceptance condition, not just a secondary metric.
- Synthetic-scope validation is complete for title-level generated-image framing, but only as a scope check. Cancer-Net SCa-Synth `synth25` has no GT lesion masks in the public staged repo, so its pseudo-mask ROI metrics are not clinical evidence.
- The deterministic lesion-proxy task is now implemented and completed on resized `smoke32`, but it weakens the current redistribution variant rather than supporting it.
- The local project-tree ISIC raw archives are truncated/corrupted and should be ignored.
- The synthetic generated-image scope check is implemented in `scripts/prepare_cancernet_sca_synth.py` and `scripts/summarize_synthetic_scope.py`, with outputs under `/data/wyt/datasets/medtrace-aris/eval/synthetic_scope_cancernet_synth25/`.
- Dataset and model storage should be migrated to `/data/wyt/datasets/medtrace-aris` and `/data/wyt/models/medtrace-aris` respectively; avoid further default writes under the project-local `data/` tree.
- Immediate runtime directive: from this point onward, do not place newly downloaded datasets, extracted archives, metadata, split files, prototype smoke assets, or model/checkpoint/cache files under the project-local `data/` tree. Use `/data/wyt/datasets/medtrace-aris` and `/data/wyt/models/medtrace-aris` as the active roots.
- The validation prep script has been patched to support `curl`/`wget` fallback and absolute `/data/wyt` roots. Prefer that path over the earlier hanging `requests`-only downloader.
- `T050` Kvasir-SEG external-modality validation is complete. Final synced package: `results_supplement/medtrace_kvasir_external_modality_20260519_0748/`; final zip: `results_supplement/medtrace_kvasir_external_modality_20260519_0748.zip`.
- `/data/wyt/datasets/medtrace-aris/isic2018` now contains a ready real-data validation subset: 100 images, 100 masks, `validation100.txt`, and `smoke32.txt`.
- The full ISIC 2018 Task 1 training archives are now also available under `/data/wyt/datasets/medtrace-aris/isic2018/raw`, and archive integrity / official size checks passed. This means expansion from validation-only pilots to `pilot512` or broader training-split evaluation no longer depends on another download step.
- The first bounded real-mask gate completed on `smoke1` with the required controls and decode checks, but `ours` was effectively tied with `plain mask scaling` on ROI distortion and JPEG-70 decode.
- The full control-complete evaluator is heavier than expected because repeated `TrustMark` decodes dominate runtime; batch pilots now need either trimmed gate configs or longer unattended runs.
- `scripts/eval_isic_batch.py` now writes `per_variant_metrics.partial.csv` and `summary.partial.json` after each processed image so longer pilots are no longer all-or-nothing.
- The full `smoke32` crossover frontier now exists and indicates no clear Pareto dominance for redistribution on the shared frontier.
- Final selected-point result on `N=32`: plain mask scaling and `ours` both reached JPEG-70 decode `0.1875`; plain mask scaling had slightly lower ROI MSE (`0.150482` vs `0.153020`), while `ours` had lower ROI energy fraction (`0.166426` vs `0.207749`) and higher background MSE (`0.623323` vs `0.481065`).
- The remaining redistribution-specific story is therefore secondary/conditional only; the main claim is lesion-aware post-hoc residual control.
- `T015` lesion-proxy gate completed under `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32_max1024/`; current redistribution had worse proxy drift than vanilla and plain mask scaling (`delta_gt_jaccard_mean = -0.0120` vs `-0.0002` / `-0.0009`).
- A first fair `LCDP-search` smoke gate completed under `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/`; under the same clean/JPEG-70 decode gate, `LCDP-search` had ROI MSE `0.0644` versus fair plain mask scaling `0.0826` on `N=2`.
- Fair `LCDP-search` resized `smoke8` completed under `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/`; under the same clean/JPEG-70 decode gate, `LCDP-search` and fair plain scaling both reached `0.875 / 0.875` decode, while ROI MSE was `0.1442` vs `0.1672`.
- Fair `LCDP-search` resized `smoke32` completed under `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/`; under the same clean/JPEG-70 decode gate, `LCDP-search` reached clean/JPEG-70 decode `0.9688 / 0.7812` with ROI MSE `0.2237`, versus fair plain mask scaling `0.9062 / 0.6562` with ROI MSE `0.2494`.
- LCDP-selected deterministic proxy join completed under `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/`; this is negative for clinical-proxy preservation because `LCDP-search` delta GT Jaccard was `-0.0106` versus fair plain mask scaling `-0.0007`.
- Proxy-aware LCDP resized `smoke32` completed under `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/`; at max Jaccard drop `0.005`, proxy-aware LCDP reached clean/JPEG-70 decode `0.9688 / 0.7500`, ROI MSE `0.2255`, and delta GT Jaccard `-0.0006`, versus fair plain scaling `0.9062 / 0.6562`, ROI MSE `0.2494`, and delta `-0.0007`.
- Proxy-aware gate did not collapse: accepted candidate rates were `0.1215`, `0.1628`, `0.2040`, and `0.2144` for max Jaccard drops `0.001`, `0.002`, `0.005`, and `0.01`.
- Runtime check on `2026-05-09 20:34 +08:00`: final `summary.json`, `candidate_crossover.json`, and `analysis_full/frontier_summary_jpeg70.md` exist under `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/`.
- No additional heavy GPU watermark experiment should start until the proxy-aware scale-up package is scoped and, if possible, moved to a remote GPU backend.
- Claude review of the LCDP pivot returned `pass-with-fixes`: the direction is viable only if framed as decode-gated domain-constrained post-hoc adaptation, not as an optimal projection or formal constrained-optimization method.
- Claude review of the LCDP/proxy update returned `pass-with-fixes`: scale only with fair baselines, report acceptance/search cost, and pivot to analysis if LCDP collapses to plain scaling.
- Immediate process risk: `LCDP-search` can look like rebranded parameter search unless the fair decode-gated plain-mask baseline is beaten on larger splits.
- 2025 literature refresh raises the novelty bar: WAM/MaskWM/SEAL make generic localized or mask-guided watermarking insufficient as a standalone contribution. The paper must emphasize post-hoc medical adaptation, decode-gated feasible selection, lesion/proxy evidence, and strong ablations.
- BIBM writing/figure plan now requires richer data before drafting: ablation heatmap, robustness curves, Pareto/frontier plot, box/violin distribution plot, residual heatmap grid, lesion-boundary zooms, and runtime/candidate analysis with large Times New Roman styling.
- Runtime directive: do not launch follow-up large experiments on the local CPU path. The `validation100` scale-up completed on 232 and is synced; future large jobs should use the freshest idle GPU check across 232/231/67/69 and record host/command/PID/log/output metadata before launch.
- Backbone sanity directive resolved: keep TrustMark as the strong primary baseline because it is now an ICCV 2025 method, and use the completed low-cost DWT-DCT-SVD run only to check whether the proxy-aware controller behavior is obviously TrustMark-specific.
- `T025` second-backbone sanity baseline completed under `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/`; DWT-DCT-SVD proxy-aware mask scaling reached clean exact decode `1.0000`, JPEG-70 exact decode `0.8750` with bit accuracy `0.9961`, ROI MSE `0.0764`, BG MSE `4.9167`, and delta GT Jaccard `-0.0007`.
- The second-backbone result suggests proxy-aware residual control is not obviously `TrustMark`-specific, but it is not a primary baseline replacement because JPEG-70 exact recovery is weaker than the strongest TrustMark track.
- Remote execution update: a duplicate `T024` proxy-aware `smoke32` run was launched on `232`, but the local resumable run completed first. The remote tmux session `aris_medtrace_proxy_aware` and local watcher `aris_remote_232_proxy_aware_watcher` were stopped at `2026-05-10 00:15 +08:00` to avoid duplicate writes; `.aris/remote_gpu_jobs.md` records it as `STOPPED`.
- `T026` scale-up package tooling now exists in `scripts/build_scaleup_package.py`. It consumes run CSVs and writes bootstrap CIs, paired primary-vs-baseline intervals, candidate ablation summaries, robustness curve data, runtime/memory profiles, and paper-style plots under `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/`.
- The first package was generated from completed `smoke32` proxy-aware output at `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/`. It includes `PROXY_AWARE_SCALEUP_PACKAGE.md`, `bootstrap_variant_cis.csv`, `paired_primary_vs_baseline_cis.csv`, `candidate_ablation_summary.csv`, `component_ablation_manifest.csv`, `robustness_curve_data.csv`, `runtime_memory_profile.md`, `scaleup_manifest.json`, and plots for Pareto, JPEG robustness, ablation heatmap, ROI/proxy boxplots, residual heatmap grid, residual ROI/background histograms, and lesion-boundary zooms.
- The `smoke32` package shows why scale-up is necessary: proxy-aware LCDP at max Jaccard drop `0.005` has favorable paired mean deltas versus plain mask scaling for JPEG-70 decode (`+0.09375`) and ROI MSE (`-0.02385`), but the 95% bootstrap intervals still touch zero.
- `scripts/eval_lcdp_search.py` now logs runtime/memory telemetry for new runs and separates hard selection attacks from report-only attacks via `--report-attacks`, so broad robustness curves can be measured without making all attacks acceptance gates.
- `src/lesionshield_trace/attacks.py` now includes JPEG `90/80/70/60/50`, blur `1/1.5`, resize `0.75/0.50`, crop `0.95/0.90`, brightness, and noise levels for broader T026/T023 reporting.
- `T020R` is active on `232`: the dedicated environment `/data/wyt/envs/medtrace-aris` is validated with PyTorch `2.1.2+cu121`; project code, partial output, and the 100-image ISIC validation subset are synced under the required `/data/wyt` roots.
- The migrated `232` `validation100` proxy-aware scale-up completed `100/100` at `2026-05-10T02:54:56+08:00`, synced locally, and rebuilt `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/`.
- Validation100 supports a bounded decode/ROI claim: `lcdp_proxy_drop_0.005` versus plain mask scaling has paired JPEG70 decode `+0.20` CI `[+0.13,+0.29]`, clean decode `+0.00` CI `[-0.04,+0.04]`, and ROI MSE `-0.045` CI `[-0.075,-0.014]`.
- Validation100 also locks the limitation: BG MSE rises `+0.237`, PSNR drops `-0.703`, clean-proxy Jaccard drops `-0.00338`, and Jaccard-drop worsens `+0.00060`; do not claim diagnostic preservation or clinical safety.
- `T037` learned fixed-segmenter proxy check completed on `232` and synced locally under `/data/wyt/datasets/medtrace-aris/eval/learned_segmenter_proxy_validation100/`. A small frozen `TinyUNet` trained on ISIC2018 Task 1 masks reached internal holdout Dice/IoU `0.6043/0.4778`. On validation100 selected outputs, `lcdp_proxy_drop_0.005` versus plain scaling had learned clean-IoU delta `-0.0041` CI `[-0.0056,-0.0028]` and IoU-drop delta `+0.0005` CI `[+0.0003,+0.0007]`; GT-IoU delta was tiny and crossed zero. This is a limitation/audit result, not clinical-proxy preservation evidence.
- `T029` Grad-CAM-style diagnostic attention visualization completed on `60` and synced locally under `/data/wyt/datasets/medtrace-aris/eval/t029_gradcam_attention_validation100/`. The grid includes 8 validation100 cases and rows for `plain_mask_scaling` and `lcdp_proxy_drop_0.005`, with selected image, grayscale CAM, overlay CAM, original grayscale CAM, and original overlay CAM. Summary: LCDP CAM ROI fraction mean `0.6263` vs plain `0.6274`; CAM MAE vs original `0.00118` vs `0.00107`; CAM correlation vs original `0.9991` vs `0.9994`. This is diagnostic visualization only and not clinical safety evidence.
- `T038` ROI/RONI wording is now explicit in `RELATED_WORK_SUMMARY.md` and `PAPER_PLAN.md`: validation100 improvements must be reported as lower lesion ROI distortion and higher JPEG70 decode at the cost of higher background distortion and lower global PSNR.
- `T021` bounded ablation package completed under `/data/wyt/datasets/medtrace-aris/eval/t021_bounded_ablation_summary/`; hard-binary selected-parameter ablation completed under `/data/wyt/datasets/medtrace-aris/eval/hard_binary_ablation_validation100/`. Hard binary slightly lowers ROI MSE but reduces JPEG70 decode (`-0.04` plain, `-0.06` LCDP) and slightly worsens BG MSE/PSNR, supporting soft ROI boundary handling as a robustness-preserving choice.
- `T022` paper figure/table package completed under `/data/wyt/datasets/medtrace-aris/eval/paper_figures_validation100/`. It includes main boundary bubble, JPEG robustness curve, ROI/proxy/learned-proxy boxplots, residual heatmap grid, lesion-boundary zooms, appendix candidate-surface bubble, ablation heatmap, runtime/candidate chart, residual histograms, and exact companion CSV/Markdown tables.
- `T016A/T016` synthetic generated-image scope completed on 232 and synced locally. Cancer-Net SCa-Synth `synth25` is staged under `/data/wyt/datasets/medtrace-aris/cancernet_sca_synth/` with source tree SHA `f6b7c320815d1efa93a5c79a989a8461bd89dcc8`; the bounded output is `/data/wyt/datasets/medtrace-aris/eval/synthetic_scope_cancernet_synth25/`. On `synth25`, `lcdp_proxy_drop_0.005` versus plain scaling has clean decode `+0.04`, JPEG70 decode `+0.08`, pseudo-ROI MSE `-0.0156`, background MSE `+0.6106`, PSNR `-1.6266`, and proxy-drop `+0.0004`. This is generated-image title/scope evidence only because SCa-Synth masks are deterministic pseudo masks, not public GT lesion labels.
- `T039` first IEEE/BIBM LaTeX draft exists under `paper/`. The draft uses the locked conditional claim, validation100 figures, exact result numbers, learned-proxy limitation, and T016 pseudo-mask limitation. Local checks confirm all cited keys are present in `paper/references.bib` and all referenced figure PDFs exist. PDF compilation is blocked on this host because `pdflatex`, `latexmk`, `xelatex`, and `bibtex` are absent from `PATH`.
- Post-hoc validation100 clean+JPEG70 boundary analysis exists at `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_validation100/`; it uses existing CSVs only and should not be repeated unless candidate metrics change.
- Evaluation-alignment correction on `2026-05-10 10:11 +08:00`: upstream TrustMark docs identify `Q` + `BCH_5` as the default all-round baseline, while the project wrapper previously defaulted to `P`. Treat previous main TrustMark tables as high-visual-quality `P` evidence unless their `summary.json` explicitly records `trustmark_model_type = Q`. New paper-facing runs must use explicit `--trustmark-model-type Q --trustmark-ecc-mode BCH_5`, shared payload/decoder/attacks for all variants, and report both exact payload recovery and bit accuracy/bit errors.
- `T041` baseline-aligned smoke8 completed on `232` and synced locally under `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_q_bch5_bitmetrics/`. Under official-aligned `Q+BCH_5`, vanilla and plain mask scaling both reached clean/JPEG70 exact recovery `1.0/1.0`. Current LCDP variants reached only `0.75/0.75`, with clean bit errors `9.25` and JPEG70 bit errors `15.25`, exceeding the BCH_5 five-bit correction budget. This means the prior implicit-model validation100 result cannot be used as the final main comparison; LCDP must be retuned under Q/BCH5 before any paper-facing validation100 rerun.
- `T030` has been added for TrustMark benchmark-style generalization on `232`. It should not reuse medical lesion masks as generic evidence; it must define deterministic generic importance maps and report important-region distortion separately from clinical proxy preservation.
- `scripts/eval_trustmark_benchmark_generalization.py` now implements the generic evaluator with deterministic edge/JND, skin, and center importance maps; it writes per-variant metrics, candidate metrics, audit images, runtime/memory telemetry, Pareto/robustness/boxplot figures, and `TRUSTMARK_BENCHMARK_GENERALIZATION_RESULTS.md`.
- `scripts/prepare_trustmark_benchmark_data.py` now stages generic benchmark manifests under `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/`. Official DIV2K validation HR was downloaded and extracted under `/data/wyt/datasets/medtrace-aris/trustmark_benchmark_generalization/div2k/`; the initial DIV2K manifest has 32 images.
- T030 code-smoke output exists at `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/code_smoke_trustmark_examples/`. It used one bundled TrustMark example image and only validates execution, not benchmark generalization.
- T030 scripts and DIV2K validation images/manifest are synced to `232`; the main DIV2K `N=32` command completed on `232` at `2026-05-10T02:15:16+08:00` and was synced locally. The result is negative for a broad generic claim because vanilla keeps clean/JPEG70 decode `1.0/0.9062`, while LCDP/importance-aware variants reduce important-region MSE but lose JPEG70 decode. Secondary T030 outputs should be treated as stopped stale partials unless fresh tmux/pgrep evidence proves otherwise.
- `T040` completed at `2026-05-19 12:51 +08:00`: installed isolated TinyTeX at `/data/wyt/envs/medtrace-aris-tinytex`; compiled `paper/main.tex` into `paper/main.pdf`; wrote `paper/COMPILE_AUDIT.md`; verified 8 pages, no placeholder/TODO/undefined-ref text, no undefined references/citations in `paper/compile.log`, and embedded Type 1 fonts only. Focused numerical-claim checks match ISIC500 CSV/JSON artifacts. Remaining warnings are minor layout warnings only.

## Next Concrete Action

- `T045` decision remains `redesign-and-smoke`, based on `.aris/agent_assist/t045_method_redesign_options.md`, `.aris/agent_assist/t045_claim_narrowing_options.md`, and `.aris/agent_assist/t045_execution_parallel_plan.md`.
- `T045 hard5_decode_rescue` completed on `60` and synced locally under `/data/wyt/datasets/medtrace-aris/eval/t045_hard5_decode_rescue/`. It recovered the five T043 blocker images under explicit `Q+BCH_5`: LCDP clean/JPEG70 exact `1.0/1.0`, zero mean bit errors, hard-passing LCDP candidates for all five images, and lower mean lesion/protected/boundary MSE than `plain_mask_scaling`.
- `T045 decode-first fallback smoke32` completed on `60` and synced locally under `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_smoke32_q_bch5_60/`. At `lcdp_proxy_drop_0.005_plain_fallback`, it matched `plain_mask_scaling` on clean/JPEG70 exact `1.0/1.0` with zero mean bit errors, lower mean lesion ROI MSE by `0.128`, lower protected ROI MSE by `0.161`, lower boundary-ring MSE by `0.563`, and a plain fallback rate of `3.125%` (one image).
- `T045 decode-first fallback validation100` completed on `60` and synced locally under `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_validation100_q_bch5_60/`. At `lcdp_proxy_drop_0.005_plain_fallback`, it matched `plain_mask_scaling` on clean/JPEG70 exact `1.0/1.0` with zero mean bit errors, lower lesion ROI MSE by `0.221`, lower protected ROI MSE by `0.253`, lower boundary-ring MSE by `0.613`, lower BG MSE by `0.086`, higher PSNR by `0.271`, lower Jaccard drop by `0.000211`, and used plain fallback on only `1/100` images (`ISIC_0021449`).
- `lcdp_proxy_drop_0.001_plain_fallback` also matched exact recovery and improved ROI metrics, but used fallback on `3/100` images. Non-fallback LCDP variants had stronger ROI means but did not fully match JPEG70 exact (`0.97` at `0.001`, `0.99` at `0.005`), so paper-facing claims should focus on the decode-first fallback selector.
- External claim-boundary review is blocked: Claude-review job `98c44c0f65b94421ad8630ee21dd185f` failed with upstream `502`, and retry job `34fb4a1518b44a09862188104b202425` also failed with upstream `502` after one timed-out status poll. The failed-review artifact is `review-stage/T045_QBCH5_FALLBACK_CLAIM_REVIEW.md`.
- Next: retry T046 external review when the reviewer bridge is healthy, then update paper-facing claims only after a real reviewer verdict. Do not launch more validation100 jobs.
- `T043 weak7_decode_recovery_narrow` completed and is synced locally. It did not recover the hard gate: plain mask scaling reached clean/JPEG70 `1.0/1.0`, while LCDP reached only `0.5/0.375` at `proxy_drop_0.005`; five hard images had zero LCDP clean+JPEG70 candidates.
- `T023` bounded removal/editing stress tests completed on `60` using three conda-backed GPU shards over `smoke32`. Outputs were merged to `/data/wyt/datasets/medtrace-aris/eval/t023_removal_editing_smoke32_60/`; the run is useful for stress curves and attack sensitivity, not for a robustness claim.
- `T029` Grad-CAM-style diagnostic visualization completed and is synced locally. Use `/data/wyt/datasets/medtrace-aris/eval/t029_gradcam_attention_validation100/diagnostic_proxy_notes.md` and `manifest.json` for scope/protocol notes; do not use it as diagnostic safety or fair Q+BCH5 evidence.
- Do not launch validation100 for the current Q+BCH5 guard-ring LCDP grid. Next action should be method redesign or paper-claim adjustment around a smoke8-positive but smoke32-decode-blocked retune.
- Queue update: `T045` now tracks that Q+BCH5 blocker explicitly, so future rounds should not treat `T029` as open and should not relaunch the completed Grad-CAM bundle.
- Next paper-facing blocker is still `T046`: retry external claim-boundary review when `claude-review` is healthy before further claim rewrites. Do not relaunch completed validation100 or ISIC500 jobs.
- Keep wording as proxy-aware decode-gated lesion/JND adaptation or domain-constrained post-hoc watermark adaptation; avoid claiming optimal projection, clinical safety, diagnostic preservation, Pareto dominance, or generic non-medical generalization.
- Use `T016` only to support generated-dermoscopy applicability in the title/scope paragraph; keep validation100 as the main evidence source.

## Round Log

### Round 7.29
- State: T045 decode-first fallback smoke32 completed; validation100 started under explicit `Q+BCH_5`.
- Action: read the three required T045 helper memos and preserved their decision provenance. Verified that the live `60` smoke32 fallback run had completed, synced it to `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_smoke32_q_bch5_60/`, and ran paired checks against `plain_mask_scaling`.
- Result: `lcdp_proxy_drop_0.005_plain_fallback` matched `plain_mask_scaling` on clean/JPEG70 exact `1.0/1.0` with zero mean bit errors, while improving lesion ROI, protected ROI, boundary-ring MSE, BG MSE, PSNR, and proxy-drop means; it used plain fallback on only `1/32` images. This clears the smoke32 promotion gate for one validation100 run of the new decode-first fallback selector.
- Runtime action: the first validation100 launch on `60` failed before progress because only 35 ISIC images/masks were staged there. Synced the full 100-image/100-mask validation subset to `60`, preserved the failed log as `run_60_t045_decode_first_fallback_validation100.failed_missing_data.log`, and relaunched in the same new T045 output directory with `--resume`.
- Active run: tmux `aris_t045_decode_first_fallback_validation100_60`, pane PID `527798`, python PID `527803`, output `60:/home/hdd/yutong/data/medtrace-aris/eval/t045_decode_first_fallback_validation100_q_bch5_60/`. Progress at `2026-05-13 12:13 +08:00`: `1/100`.
- Claim impact: no paper-facing claim is locked yet. If validation100 preserves the smoke32 pattern, invoke review before updating the paper-facing claim; if not, fall back to the Claude-reviewed claim-narrowing path.
- Next: monitor and sync the active validation100 job; do not relaunch T029, do not overwrite legacy validation100, and do not split this run across hosts.

### Round 7.30
- State: T045 explicit `Q+BCH_5` validation100 completed.
- Action: monitored the `60` validation100 job to completion, verified no MedTrace tmux/Python process remained afterward, synced the completed output to `/data/wyt/datasets/medtrace-aris/eval/t045_decode_first_fallback_validation100_q_bch5_60/`, and computed paired comparisons against `plain_mask_scaling`.
- Result: `lcdp_proxy_drop_0.005_plain_fallback` reached clean/JPEG70 exact `1.0/1.0`, zero mean clean/JPEG70 bit errors, lesion ROI MSE `2.1465` vs plain `2.3670`, protected ROI MSE `2.0939` vs `2.3473`, boundary-ring MSE `1.5057` vs `2.1184`, BG MSE `1.2418` vs `1.3282`, PSNR `46.5450` vs `46.2736`, and fallback rate `1/100`. Paired deltas versus plain were lesion ROI `-0.2206`, protected ROI `-0.2535`, boundary-ring `-0.6127`, BG MSE `-0.0864`, PSNR `+0.2714`, and Jaccard drop `-0.000211`.
- Claim impact: T045 now supports a stronger paper-facing Q+BCH5 result than the old legacy/P validation100 track, but the exact claim wording still needs external review because the selector includes plain fallback for decode failures and remains a black-box post-hoc controller.
- Next: invoke Claude review focused on claim boundaries and minimum paper edits; do not run more validation100 jobs.

### Round 7.31
- State: external claim-boundary review attempted but blocked by reviewer infrastructure.
- Action: invoked Claude review twice with a self-contained T045 evidence prompt. Job `98c44c0f65b94421ad8630ee21dd185f` failed with upstream `502`. Retry job `34fb4a1518b44a09862188104b202425` had one timed-out status poll and then failed with upstream `502`.
- Result: no external reviewer verdict exists. Wrote `review-stage/T045_QBCH5_FALLBACK_CLAIM_REVIEW.md` documenting the failed attempts and interim claim boundary.
- Claim impact: paper-facing rewrites remain blocked. T045 is experimentally complete, but the safe next paper action is T046: retry external review, then revise claims only if review approves.
- Next: do not launch more validation100 jobs; retry the claim-boundary review when `claude-review` is healthy.

### Round 7.28
- State: T045 helper-assisted branch decision and first rescue diagnostic.
- Action: used the three T045 helper memos plus helper-agent evidence audit, claim-narrowing wording, and experiment-planning outputs. Chose `redesign-and-smoke` rather than immediate claim narrowing because the hard5 rescue grid was cheap, no-code, and directly tested over-suppression on the five T043 zero-candidate images.
- Action: created `/data/wyt/datasets/medtrace-aris/isic2018/splits/t045_hard5.txt`, synced evaluator code/split to `60`, launched the hard5 job in a new `60`-owned directory, corrected the `60` model cache root via `MEDTRACE_MODEL_ROOT=/home/hdd/yutong/models/medtrace-aris`, and synced the completed bundle locally.
- Result: hard5 LCDP rescue reached clean/JPEG70 exact `1.0/1.0` with zero mean bit errors; all five blocker images had hard-passing LCDP candidates; mean lesion ROI, protected ROI, and boundary-ring MSE improved versus `plain_mask_scaling`; selected parameters did not collapse to `beta=1.0`.
- Follow-up action: launched one complete `60`-owned smoke32 rescue-grid run under explicit `Q+BCH_5` in tmux `aris_t045_decode_rescue_smoke32_60`, output `60:/home/hdd/yutong/data/medtrace-aris/eval/t045_decode_rescue_smoke32_q_bch5/`.
- Claim impact: no paper-facing claim change yet. The hard5 result justifies smoke32, but validation100 remains blocked until complete smoke32 matches or beats `plain_mask_scaling` clean/JPEG70 exact recovery while retaining ROI/boundary advantage and reporting BG/proxy costs.
- Next: monitor and sync the active T045 smoke32 run; do not relaunch T029 and do not launch validation100.

### Round 7.27
- State: helper-assisted T045 handoff installed.
- Action: spawned three helper agents for method redesign, claim narrowing, and faster execution planning. Their memos are under `.aris/agent_assist/`, and `.aris/continue_next.md` now requires the next ARIS executor to read them before acting.
- Result: `T045` is now `DOING`; `T029` remains complete and must not be relaunched. The next executor should make a single-writer decision among `redesign-and-smoke`, `claim-narrow`, or `block-and-compile`.
- Claim impact: none yet; this is orchestration to speed up the Q+BCH5 blocker decision.
- Next: launch the main ARIS executor from the updated `continue_next.md` and monitor that it starts from helper memos rather than repeating T029.

### Round 7.26
- State: reconciled stale T029 handoff against live artifacts.
- Evidence: local/remote process checks found no active T029 builder. `60` had all three GPUs idle with no MedTrace process. `232` was occupied by unrelated non-MedTrace GPU work and had no MedTrace/T029 process or tmux evidence.
- Action: verified the local T029 bundle under `/data/wyt/datasets/medtrace-aris/eval/t029_gradcam_attention_validation100/`, confirmed `progress.json` reports `complete` `8/8`, corrected the compact execution snapshot, and added `T045` for the Q+BCH5 method/claim decision.
- Claim impact: none. T029 remains diagnostic-only and legacy `P+BCH_5`; it is not clinical-preservation, diagnostic-safety, or fair Q+BCH5 evidence.
- Next: do not relaunch T029 or validation100; resolve `T045` or unblock `T040` with a TeX toolchain.

### Round 7.25
- State: remote scheduling policy reconciliation after the user observed `60` GPU utilization at zero.
- Evidence: fresh `ssh 60` check at `2026-05-10 14:40 +08:00` showed three GPUs at `0% / 1 MiB`, no MedTrace evaluator process, and no tmux session. Fresh `ssh 232` check showed the A100 at `100% / 19403 MiB`, but no MedTrace/ARIS process evidence, so the occupancy is unrelated to this project.
- Action: updated the ARIS handoff/snapshot/runtime rules so future multi-host work uses independent host-owned tasks and output directories. Do not split one validation set across `60` and `232` just to merge on `232`.
- Claim impact: none; this is scheduling/provenance hygiene only and does not change the method claim.
- Next: when launching new experiments, assign a complete standalone task per host, keep each host's result bundle separate, and sync completed bundles back to local `/data/wyt` for unified analysis.

### Round 7.22
- State: weak-image decode recovery completed.
- Action: stopped the overly broad weak7 run before progress, launched narrower `weak7_decode_recovery_narrow`, synced completed outputs, and updated `/data/wyt/datasets/medtrace-aris/eval/lcdp_sample_param_search_t043/LCDP_SAMPLE_PARAMETER_SEARCH.md`.
- Result: validation100 remains blocked. On the 8-image hard/high-risk split, plain mask scaling reached clean/JPEG70 `1.0/1.0`; LCDP reached only `0.5/0.375` at `proxy_drop_0.005`, and five images had zero LCDP clean+JPEG70 candidates among 192 candidates/image.
- Claim impact: current Q+BCH5 guard-ring LCDP is smoke8-positive but smoke32/weak-image decode-blocked; do not make a paper-scale method claim from this grid.
- Next: method redesign or paper-claim adjustment, not validation100 scale-up.

### Round 7.21
- State: T043 parameter search and T042 smoke32 reconciliation.
- Action: analyzed smoke8 guard-ring per-image/candidate metrics, ran and synced a five-image T043 `focus5_bg_control` sweep, synced completed T042 smoke32 from `232`, and wrote `/data/wyt/datasets/medtrace-aris/eval/lcdp_sample_param_search_t043/LCDP_SAMPLE_PARAMETER_SEARCH.md`.
- Result: smoke32 guard-ring LCDP improves lesion/boundary/protected ROI MSE but fails the fair decode gate (`0.875/0.844` best exact clean/JPEG70) versus plain mask scaling (`0.9688/0.9688`). The focus5 BG-control grid also failed exact decode (`0.8/0.6`).
- Follow-up action: launched `weak7_decode_recovery_narrow` on `232` in tmux `aris_t043_weak7_decode_recovery_narrow_q_bch5`, output `/data/wyt/datasets/medtrace-aris/eval/lcdp_sample_param_search_t043/weak7_decode_recovery_narrow/`, to test stronger/nearby parameters on the smoke32 decode-failure images.
- Claim impact: no validation100 scale-up and no paper claim update until weak7 resolves whether Q/BCH5 guard-ring LCDP can recover clean+JPEG70 exact on smoke32.
- Next: do not scale this grid; decide whether to redesign the controller/search or revise the BIBM claim package to reflect a blocked Q+BCH5 retune.

### Round 7.24
- State: 60 backend T023 run completed.
- Action: verified `ssh 60`, confirmed conda availability and three idle consumer GPUs, launched the three shard jobs for `T023` over `smoke32`, and then rsynced the finished outputs into `/data/wyt/datasets/medtrace-aris/eval/t023_removal_editing_smoke32_60/`.
- Result: each shard now contains `summary.json`, `selected_metrics.csv`, `stress_metrics.csv`, `progress.json`, `run.log`, and `REMOVAL_EDITING_STRESS_TEST.md`.
- Claim impact: this is robustness/stress evidence only; it does not change the main decode-gated LCDP claim boundary.
- Next: summarize T023 into the figure/table package if it is useful, otherwise move to the next queued task.


### Round 7.19
- State: user identified a likely boundary failure mode: small average residuals can still damage lesion proxy masks if they hit lesion edges, color thresholds, or key texture bands.
- Action: implemented guard-ring LCDP support in `src/lesionshield_trace/method.py` using `safe_bg_threshold` and `boundary_gain`, exposed the parameters in the Q+BCH5 evaluators, added selected-output reconstruction support for proxy/learned-proxy/hard-binary audits, synced code to `232`, and launched `T042` smoke8 guard-ring retune.
- Result: smoke8 completed `8/8` and is locally synced. Under explicit `Q+BCH_5`, guard-ring LCDP recovered clean/JPEG70 exact `1.0/1.0`; `lcdp_proxy_drop_0.005` improved lesion ROI MSE `1.5904` vs plain `1.7819`, boundary-ring MSE `1.0879` vs `1.9641`, protected ROI MSE `1.5609` vs `1.8081`, and Jaccard drop `0.000607` vs `0.001652`, with BG MSE cost `1.6218` vs `1.2840`.
- Follow-up action: launched narrowed smoke32 T042 on `232`, tmux `aris_t042_guard_ring_smoke32_q_bch5`, Python PID `2465315`, output `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_q_bch5_guard_ring_t042/`.
- Claim impact: positive smoke8 evidence justifies smoke32 scale-up, but no paper claim change until smoke32 completes.
- Next: monitor smoke32 completion, sync results locally, compare guard-ring LCDP against plain mask scaling under exact clean/JPEG70 gates, and update `EVALUATION_ALIGNMENT.md`.

### Round 7.20
- State: user asked to tell the Agent to start sample-level parameter search after the positive guard-ring smoke8 result.
- Action: added `T043` as DOING, rewrote `.aris/continue_next.md` so the ARIS Executor focuses on sample-level parameter search, and instructed it to avoid the active smoke32 output directory while using independent T043 directories.
- Active run to avoid: `232` tmux `aris_t042_guard_ring_smoke32_q_bch5`, Python PID `2465315`, output `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_q_bch5_guard_ring_t042/`.
- Next: launch ARIS Executor to analyze smoke8 candidate parameters, monitor smoke32, and run targeted parameter sweeps only in `/data/wyt/datasets/medtrace-aris/eval/lcdp_sample_param_search_t043/`.

### Round 7.18
- State: sidecar experiment-status reconciliation.
- Evidence: at `2026-05-10T08:37:21+08:00`, `232` had no tmux sessions and no MedTrace evaluator Python processes. Remote `progress.json` files report validation100 `complete` at `2026-05-10T02:54:56+08:00` and T030 DIV2K32 `complete` at `2026-05-10T02:15:16+08:00`.
- Action: updated `.aris/EXECUTION_SNAPSHOT.md` so the next executor no longer treats validation100 as active.
- Claim impact: none; no Claude review needed.
- Next: compile or externally verify `paper/main.tex` when a TeX toolchain is available, or plan T030 CLIC/MetFace staging without launching from sidecar.

### Round 7.13
- State: validation100 completed and claim boundary reviewed
- Action: verified 232 had no active MedTrace tmux/Python sessions, synced the completed DIV2K32 T030 output locally, added `scripts/analyze_lcdp_decode_boundary.py`, ran no-new-image validation100 clean+JPEG70 post-hoc boundary analysis, and invoked Claude on novelty/BIBM fit/experimental sufficiency/MedSign separation.
- Artifacts:
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/PROXY_AWARE_SCALEUP_PACKAGE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_validation100/LCDP_VALIDATION100_DECODE_BOUNDARY.md`
  - `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/TRUSTMARK_BENCHMARK_GENERALIZATION_RESULTS.md`
  - `review-stage/LCDP_VALIDATION100_REVIEW.md`
- Reviewer: Claude conditional GO for BIBM only with explicit background/proxy costs and no diagnostic-safety claim.
- Outcome: `T020R` closed as DONE; `T026` remains DOING for claim-limiting follow-up; `T037` and `T038` added.
- Next: learned fixed-segmenter feasibility check, ROI/RONI wording/citations, then synthetic-scope gate if the generated-image title remains.

### Round 0
- State: task initialized
- Action: mission brief and tracking files created
- Artifacts:
  - `RESEARCH_BRIEF.md`
  - `.aris/BIBM_STATUS.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer: none
- Outcome: ready for autonomous ARIS execution
- Next: launch Codex executor with Claude reviewer

### Round 0.5
- State: task dispatched
- Action: launched background Codex executor with project-local ARIS instructions and Claude-review bridge
- Artifacts:
  - `.aris/BIBM_TASK_PROMPT.md`
  - `.aris/runs/`
- Reviewer: Claude available through `claude-review`
- Outcome: autonomous task is now running out-of-band
- Next: wait for first substantive artifact update from the executor

### Round 0.6
- State: task paused
- Action: stopped autonomous execution because project configuration is not finished yet
- Artifacts:
  - `.aris/BIBM_STATUS.md`
- Reviewer: not invoked during paused state
- Outcome: no active background executor remains
- Next: resume only after pending configuration is completed

### Round 0.7
- State: task resumed
- Action: framework reviewed, contracts tightened, and ARIS execution resumed with Codex as executor and Claude as reviewer
- Artifacts:
  - `RESEARCH_BRIEF.md`
  - `.aris/BIBM_TASK_PROMPT.md`
  - `.aris/TODO_QUEUE.md`
  - `.aris/runs/`
- Reviewer: Claude available through `claude-review`
- Outcome: ready for autonomous execution from baseline/data selection onward
- Next: let the executor start baseline shortlist and data-path selection

### Round 1
- State: substantive research execution
- Action: selected `TrustMark` as the primary baseline, selected ISIC 2018 Task 1 as the pilot data path, and drafted the initial related-work, problem, method, and experiment artifacts
- Artifacts:
  - `BASELINE_SELECTION.md`
  - `DATA_PLAN.md`
  - `RELATED_WORK_SUMMARY.md`
  - `PROBLEM_DEFINITION.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
- Reviewer: not yet invoked for this gate; required next
- Outcome: implementation path is now explicit and baseline dependencies were inspected before environment creation
- Next: run Claude review on the drafted package, revise, then bootstrap the isolated environment and implement the pilot

### Round 2
- State: major gate reviewed and revised
- Action: ran Claude review on the initial package, captured the verdict, and revised the artifacts to add a narrower novelty claim, stronger control baselines, a lesion-analysis proxy block, a synthetic generated-image scope check, exact robustness severities, and a self-contained review record
- Artifacts:
  - `review-stage/INITIAL_GATE_REVIEW.md`
  - `DATA_PLAN.md`
  - `RELATED_WORK_SUMMARY.md`
  - `PROBLEM_DEFINITION.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `ROBUSTNESS_EXPERIMENT_DESIGN.md`
- Reviewer:
  - verdict: `pass-with-fixes`
  - jobs: `0da1882c35024acd8b7998ac6a620fd3`, `7c13c6bd64764946b8e8c0ee5dc3bf76`
  - thread: `11202328-4fbb-4289-84be-87584d0c73df`
- Outcome: the design gate is revised enough to proceed into implementation
- Next: bootstrap the isolated environment and validate the prototype

### Round 3
- State: prototype and environment reconciled
- Action: standardized on the `lesionshield_trace` codepath, repaired the isolated `.venv-medtrace` bootstrap, installed the selected `TrustMark`-based dependency stack, generated a local smoke-test mask asset, and ran a successful end-to-end TrustMark smoke test
- Artifacts:
  - `scripts/bootstrap_env.sh`
  - `scripts/smoke_trustmark.py`
  - `prototype/assets/README.md`
  - `prototype/assets/ripley_mask.png`
  - `prototype/smoke/`
  - `INITIAL_RESULTS_TABLE.md`
- Reviewer:
  - latest verdict remains `pass-with-fixes`
  - the current implementation is consistent with the revised method package
- Outcome: runnable prototype code now exists and is empirically validated on a first smoke test in the isolated environment
- Next: repair/redownload the broken ISIC raw archives, then ingest real ISIC images and masks for a `smoke32` subset

### Round 4
- State: real-mask gate instrumented and first bounded ISIC result measured
- Action: upgraded the evaluator to compare `vanilla`, `uniform weakening`, `plain mask scaling`, and `ours`, added fixed attacked-decode checks plus per-image checkpointing, and ran a trimmed real-mask gate on `smoke1`
- Artifacts:
  - `src/lesionshield_trace/method.py`
  - `scripts/eval_isic_batch.py`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke1_fastgate/`
  - `review-stage/REAL_MASK_GATE_REVIEW.md`
- Reviewer:
  - verdict: `blocked`
  - job: `b23fca77976848a4af068b3e8b3c368f`
  - thread: `5db08a91-6b14-40f3-a9cc-451206794a0d`
- Outcome: decode preservation survived on the first real lesion image, but the current `ours` result is effectively tied with `plain mask scaling`, so the stronger novelty claim is now under pressure
- Next: run the reviewer-requested attack-escalation / hyperparameter-sweep gate on `smoke32` and decide whether to pivot the paper story if the crossover never appears

### Round 5
- State: partial crossover frontier measured and second reviewer cycle completed
- Action: extended the evaluator to log the full candidate crossover surface, added JPEG `{70,50,40,30,20}` attacks plus a frontier-analysis script, started the `smoke32` crossover run, generated a partial frontier artifact, and sent the updated evidence back through the existing Claude review thread
- Artifacts:
  - `scripts/eval_isic_batch.py`
  - `src/lesionshield_trace/attacks.py`
  - `scripts/analyze_crossover_gate.py`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/summary.partial.json`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/candidate_crossover.partial.json`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_partial/frontier_summary_jpeg70.md`
  - `review-stage/REAL_MASK_GATE_REVIEW.md`
  - `INITIAL_RESULTS_TABLE.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `FINAL_STAGE_REPORT.md`
- Reviewer:
  - follow-up verdict: `blocked`
  - follow-up job: `125bef9218b14566b4acae8ed85ed53a`
  - thread: `5db08a91-6b14-40f3-a9cc-451206794a0d`
- Outcome: the live evidence now supports the simpler lesion-aware control story more strongly than a redistribution-Pareto-dominance story
- Next: finish the full `smoke32` frontier and then either pivot the paper framing or keep redistribution only as a narrow feasible-envelope sub-claim

### Round 6
- State: full crossover interpreted and claim boundary locked
- Action: treated the completed `smoke32` crossover as the hard evidence gate, updated result/method/paper/report artifacts, and routed the queue away from redistribution-only sweeps
- Artifacts:
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/candidate_crossover.json`
  - `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_full/frontier_summary_jpeg70.md`
  - `INITIAL_RESULTS_TABLE.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `PAPER_PLAN.md`
  - `FINAL_STAGE_REPORT.md`
  - `.aris/BIBM_STATUS.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - latest external verdict remains the Round 5 follow-up `blocked`
  - no new Claude call was made because the full frontier directly resolved the material uncertainty and matched the reviewer-prescribed pivot condition
- Outcome: lesion-aware post-hoc control is now the primary claim; redistribution is a secondary/conditional analysis result only
- Next: start `T015` lesion-analysis proxy before `T016` synthetic scope check

### Round 7
- State: proxy gate completed and LCDP pivot conditionally revived
- Action: resumed the interrupted lesion-proxy run, found full-resolution CPU evaluation was blocked by very large ISIC frames, added explicit `--max-side` resized evaluation support, completed resized `smoke32` lesion-proxy gate, implemented fair decode-gated LCDP/control selection, ran fair resized `smoke2` LCDP gate, and sent the new evidence to Claude
- Artifacts:
  - `scripts/eval_lesion_proxy.py`
  - `scripts/eval_lcdp_search.py`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32_max1024/LESION_ANALYSIS_PROXY.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_smoke32_max1024/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/LCDP_SEARCH_SMOKE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke2_max1024_fair/summary.json`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `RELATED_WORK_SUMMARY.md`
  - `PAPER_PLAN.md`
  - `INITIAL_RESULTS_TABLE.md`
  - `CLAIM_EVIDENCE_MATRIX.md`
  - `FINAL_STAGE_REPORT.md`
  - `review-stage/LCDP_UPDATE_REVIEW.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - verdict: `pass-with-fixes`
  - job: `c3d5a92a5cca4f7c8f0f76a6642c4069`
  - thread: `eb75a78b-05bc-4a70-9cb4-a570a88b1ac2`
- Outcome: current redistribution is negative on the deterministic proxy; fair `LCDP-search` has a promising but tiny `N=2` signal against fair plain mask scaling under clean/JPEG-70 decode gates
- Next: run fair `LCDP-search` on resized `smoke8`, then `smoke32` only if the gate remains positive; keep `T016` queued behind the LCDP go/no-go decision

### Round 7.1
- State: fair LCDP smoke8 gate completed
- Action: created deterministic `smoke8` split from the first eight `smoke32` IDs and ran fair decode-gated `LCDP-search` with `--max-side 1024`
- Artifacts:
  - `/data/wyt/datasets/medtrace-aris/isic2018/splits/smoke8.txt`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/LCDP_SEARCH_SMOKE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke8_max1024_fair/candidate_metrics.csv`
  - `INITIAL_RESULTS_TABLE.md`
  - `CLAIM_EVIDENCE_MATRIX.md`
  - `FINAL_STAGE_REPORT.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - latest remains Round 7 `pass-with-fixes`; no new Claude call because this is a direct implementation of the requested fair-baseline gate
- Outcome: `LCDP-search` remains directionally positive on `N=8` at matched clean/JPEG-70 decode, but decode is `7/8` and proxy drift is not yet measured for LCDP outputs
- Next: run fair `LCDP-search` on resized `smoke32`, then evaluate proxy drift on selected LCDP outputs before proceeding to `T016`

### Round 7.2
- State: fair LCDP smoke32 gate completed with mixed proxy result
- Action: added resume/progress support to `scripts/eval_lcdp_search.py`, patched `scripts/eval_lesion_proxy.py` to evaluate selected `lcdp_search` outputs, completed fair resized `smoke32` LCDP, joined selected outputs with deterministic lesion-proxy drift, and started a fresh Claude review of the claim boundary
- Artifacts:
  - `scripts/eval_lcdp_search.py`
  - `scripts/eval_lesion_proxy.py`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/LCDP_SEARCH_SMOKE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_max1024_fair/candidate_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/LESION_ANALYSIS_PROXY.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lesion_proxy_lcdp_smoke32_max1024_fair/summary.json`
  - `INITIAL_RESULTS_TABLE.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `RELATED_WORK_SUMMARY.md`
  - `PAPER_PLAN.md`
  - `CLAIM_EVIDENCE_MATRIX.md`
  - `FINAL_STAGE_REPORT.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - verdict: `blocked`
  - job: `677eeb75ba10417793e7152d08d05971`
  - thread: `8c1cd334-9c75-457d-ae44-aa680c090fc4`
- Outcome: `LCDP-search` separates from fair plain mask scaling on resized `smoke32` decode/ROI metrics, but deterministic proxy drift is much worse than plain scaling; current method claim is not yet clinically safe.
- Next: resolve `T024`: proxy-aware LCDP selection or explicit analysis-paper pivot before `T016`.

### Round 7.3
- State: proxy-aware LCDP gate completed and method path revived conditionally
- Action: implemented proxy-aware LCDP selection with deterministic proxy-drift gates, ran resized `smoke32` threshold sweep for max Jaccard drops `{0.001, 0.002, 0.005, 0.01}`, recovered from an interrupted run using `--resume`, fixed summary type handling, stopped a stale duplicate remote `232` job, and updated claim artifacts
- Artifacts:
  - `scripts/eval_lcdp_search.py`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/LCDP_SEARCH_SMOKE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/candidate_metrics.csv`
  - `INITIAL_RESULTS_TABLE.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `PAPER_PLAN.md`
  - `CLAIM_EVIDENCE_MATRIX.md`
  - `FINAL_STAGE_REPORT.md`
  - `.aris/TODO_QUEUE.md`
  - `.aris/remote_gpu_jobs.md`
- Reviewer:
  - latest verdict remains Round 7.2 `blocked` for decode-only LCDP
  - executor response: proxy-aware gate implemented and did not collapse
- Outcome: at max Jaccard drop `0.005`, proxy-aware LCDP beat fair plain scaling on clean decode, JPEG-70 decode, ROI MSE, and background MSE while matching deterministic proxy drift; this is a bounded pilot result that supports scale-up, not paper drafting.
- Next: `T026` proxy-aware scale-up / ablation package before `T016` synthetic scope.

### Round 7.4
- State: second-backbone sanity baseline completed
- Action: installed `invisible-watermark` / `PyWavelets` into the isolated `.venv-medtrace`, implemented `scripts/eval_second_backbone.py`, ran DWT-DCT-SVD `smoke2` dev and bounded `smoke8` sanity checks, updated result and claim artifacts, and marked `T025` done.
- Artifacts:
  - `scripts/eval_second_backbone.py`
  - `scripts/bootstrap_env.sh`
  - `.aris/environment.yml`
  - `SECOND_BACKBONE_BASELINE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/SECOND_BACKBONE_BASELINE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/summary.json`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/per_variant_metrics.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/second_backbone_smoke8/candidate_metrics.csv`
  - `INITIAL_RESULTS_TABLE.md`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `PAPER_PLAN.md`
  - `RELATED_WORK_SUMMARY.md`
  - `CLAIM_EVIDENCE_MATRIX.md`
  - `FINAL_STAGE_REPORT.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - no new Claude call; this was a bounded sanity baseline after the already-reviewed proxy-aware pivot, not a new primary claim
- Outcome: DWT-DCT-SVD proxy-aware mask scaling preserved clean exact decode `1.0000`, reached JPEG-70 exact decode `0.8750` with bit accuracy `0.9961`, and reduced ROI MSE to `0.0764`; this supports a secondary sanity claim that the controller is not obviously TrustMark-specific.
- Next: keep `T026` active and prepare remote-backed scale-up / ablation before `T016` synthetic scope.

### Round 7.5
- State: proxy-aware LCDP scale-up package prepared and validation100 launched on 231
- Action: extended the LCDP evaluator with runtime/memory telemetry and report-only attacks, broadened the attack registry, added a reusable scale-up package builder, validated it on the completed `smoke32` proxy-aware run, prepared the preferred remote backend `231`, and launched the next proxy-aware scale-up on `validation100`.
- Artifacts:
  - `src/lesionshield_trace/attacks.py`
  - `scripts/eval_lcdp_search.py`
  - `scripts/build_scaleup_package.py`
  - `.aris/watch_remote_231_proxy_aware_scaleup.sh`
  - `.aris/start_remote_231_proxy_aware_scaleup_watcher.sh`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/PROXY_AWARE_SCALEUP_PACKAGE.md`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/bootstrap_variant_cis.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/paired_primary_vs_baseline_cis.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/candidate_ablation_summary.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/component_ablation_manifest.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/robustness_curve_data.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/plots/`
  - `231:/home/wyt/code/medtrace-aris`
  - `231:/data/wyt/envs/medtrace-aris`
  - `231:/data/wyt/datasets/medtrace-aris/isic2018/{images,masks,splits}`
  - `231:/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/launch_metadata.json`
  - `.aris/remote_gpu_jobs.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - no new Claude call yet; this round implemented the reviewer-required scale-up evidence package. Invoke Claude after `validation100` results are synced if the intervals or broader attacks materially change the method/claim boundary.
- Outcome: `T026` now has concrete package outputs and an active larger run. `T020R` is no longer merely planned: 231 has the dedicated environment, code, and validation subset, and the remote job is running with parent PID `236237`, Python PID `236247`, log `run_231_validation100.log`, and watcher PID `1820708`.
- Next: wait for or monitor the `231` run, verify synced `validation100_package`, then update `INITIAL_RESULTS_TABLE.md`, `CLAIM_EVIDENCE_MATRIX.md`, `METHOD_DESIGN.md`, and `PAPER_PLAN.md` based on the confidence intervals and robustness curves before starting `T016`.

### Round 7.6
- State: T026 package hardening while validation100 continued
- Action: monitored the then-active `231` partial run, expanded the scale-up package builder with paper-facing invisibility artifacts, regenerated the completed `smoke32` package, added ETA/progress metadata, and updated method/experiment/paper tracking around the current claim boundary.
- Artifacts:
  - `scripts/build_scaleup_package.py`
  - `.aris/watch_remote_231_proxy_aware_scaleup.sh`
  - `.aris/remote_231_proxy_aware_scaleup_eta.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/eta.json`
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/candidate_metrics.partial.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/scaleup_manifest.json`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/runtime_memory_profile.md`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/plots/residual_roi_bg_histograms.png`
  - `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/smoke32_package/plots/lesion_boundary_zoom_panel.png`
  - `METHOD_DESIGN.md`
  - `EXPERIMENT_PLAN.md`
  - `RELATED_WORK_SUMMARY.md`
  - `ROBUSTNESS_EXPERIMENT_DESIGN.md`
  - `PAPER_PLAN.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - no new Claude call; this round did not change the method claim, only package auditability and active-run metadata. Claude should be invoked after `validation100` completes if the confidence intervals or broader attacks change the go/no-go decision.
- Outcome: `T026` now covers the requested bootstrap/ablation package plus stronger invisibility panels for smoke32. `T027` remains dependent on the active `validation100` telemetry because smoke32 predates overhead logging. A subsequent runtime correction moved the active continuation to `232`; see Round 7.7.
- Next: continue from the `232` migration state in Round 7.7.

### Round 7.7
- State: validation100 migrated from 231 to 232
- Action: synchronized the `231` partial `validation100` outputs back to local storage and then to `232`, stopped the MedTrace process on `231`, launched the same proxy-aware LCDP `validation100` command on `232` with `--resume`, and switched the local watcher/dashboard status source to host `232`.
- Artifacts:
  - `.aris/watch_remote_231_proxy_aware_scaleup.sh`
  - `dashboard/server.js`
  - `.aris/remote_gpu_jobs.md`
  - `.aris/TODO_QUEUE.md`
  - `.aris/continue_next.md`
  - `232:/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/launch_metadata.json`
  - `232:/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/run_232_validation100.log`
- Reviewer:
  - no new Claude call; this was a runtime backend correction only.
- Outcome: `232` is now the active host for the scale-up run, tmux session `aris_validation100_proxy_aware_232`, Python PID `1598261`, resumed from `8/100`. The local watcher PID is recorded in `.aris/remote_231_proxy_aware_scaleup_watcher.pid`. The remaining GPU processes on `231` belong to another `trap-main` project and are not MedTrace.
- Next: continue monitoring `232`; when complete, inspect and sync `/data/wyt/datasets/medtrace-aris/eval/proxy_aware_scaleup/validation100_package/`, then update the claim/evidence matrix and decide whether to invoke Claude before T016.

### Round 7.8
- State: TrustMark benchmark generalization queued for ARIS
- Action: added `T030` and the concrete `TRUSTMARK_BENCHMARK_GENERALIZATION_PLAN.md` so the ARIS executor can test whether the positive proxy-aware LCDP result generalizes beyond ISIC lesion masks to TrustMark-style CLIC/DIV2K/MetFace data.
- Artifacts:
  - `TRUSTMARK_BENCHMARK_GENERALIZATION_PLAN.md`
  - `EXPERIMENT_PLAN.md`
  - `.aris/TODO_QUEUE.md`
  - `.aris/continue_next.md`
  - `.aris/BIBM_STATUS.md`
- Reviewer:
  - no Claude call yet; this is a new experiment directive. Invoke Claude after first generic benchmark evidence exists, especially if considering a CVPR/ICCV pivot.
- Outcome: `T030` is `DOING` as an ARIS executor task, target host `232`. The task is constrained not to interrupt the active `validation100` run on 232 and not to write into its output directory.
- Next: ARIS should implement/prepare the generic benchmark evaluator and reproducible subsets, then queue or wait before launching the 232 GPU job with logs under `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/`.

### Round 7.9

- State: T030 generic benchmark preparation completed while validation100 continued on 232.
- Action: implemented the generic TrustMark benchmark evaluator, added the official-data preparation helper, ran a CPU-only code smoke on bundled TrustMark examples, downloaded/extracted official DIV2K validation HR locally, synced the evaluator/helper/DIV2K subset to 232, verified remote syntax compilation, and recorded the DIV2K `N=32` command as queued.
- Artifacts:
  - `scripts/eval_trustmark_benchmark_generalization.py`
  - `scripts/prepare_trustmark_benchmark_data.py`
  - `/data/wyt/datasets/medtrace-aris/trustmark_benchmark_generalization/div2k/extracted/DIV2K_valid_HR/`
  - `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/prep_official_div2k/generic_benchmark_manifest.csv`
  - `/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/code_smoke_trustmark_examples/`
  - `232:/home/wyt/code/medtrace-aris/scripts/eval_trustmark_benchmark_generalization.py`
  - `232:/home/wyt/code/medtrace-aris/scripts/prepare_trustmark_benchmark_data.py`
  - `232:/data/wyt/datasets/medtrace-aris/trustmark_benchmark_generalization/div2k/extracted/DIV2K_valid_HR/`
  - `.aris/remote_gpu_jobs.md`
  - `TRUSTMARK_BENCHMARK_GENERALIZATION_PLAN.md`
  - `METHOD_DESIGN.md`
  - `PAPER_PLAN.md`
  - `INITIAL_RESULTS_TABLE.md`
  - `FINAL_STAGE_REPORT.md`
  - `.aris/TODO_QUEUE.md`
- Reviewer:
  - no Claude call; this round added infrastructure and a non-claim code smoke. Invoke Claude after actual DIV2K/CLIC/MetFace evidence exists if a broader CVPR/ICCV direction is considered.
- Outcome: T030 was first prepared/queued by the ARIS executor, then manually released under a resource-guarded parallel policy because 232 GPU headroom was high. DIV2K `N=32` is now running in tmux `aris_t030_div2k32_232`, while CLIC and MetFace remain explicit staging blockers.
- Next: continue monitoring both 232 jobs; after validation100 completes and the watcher packages T026, inspect both the medical scale-up package and the T030 DIV2K32 generic benchmark result before deciding whether to invoke Claude for broader CVPR/ICCV framing.

### Round 7.10

- State: guarded parallel execution is active on `232`.
- Action: launched the separate T030 DIV2K32 TrustMark benchmark-style generalization run in tmux session `aris_t030_div2k32_232`, then expanded 232 to an aggressive but bounded parallel wave of independent T030 ablation/robustness jobs after fresh resource checks showed low GPU memory pressure.
- Artifacts:
  - `232:/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/`
  - `232:/data/wyt/datasets/medtrace-aris/eval/trustmark_benchmark_generalization/t030_div2k32_parallel_232/run_232_t030_div2k32.log`
  - `.aris/remote_gpu_jobs.md`
- Safety: the main validation100 run remains active in tmux `aris_validation100_proxy_aware_232`; T030 uses a separate output directory and does not touch `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_validation100_proxy_aware/`.
- Health check at `2026-05-10 01:42 +08:00`: validation100 reached `40/100`, T030 reached `1/32`, and 232 GPU memory was about `1853 MiB / 81920 MiB`.
- Expanded sessions at `2026-05-10 01:47-01:51 +08:00`:
  - `aris_t030_div2k32_jpeg80_232`
  - `aris_t030_div2k32_jpeg60_232`
  - `aris_t030_div2k32_center_jpeg70_232`
  - `aris_t030_div2k32_edge_wide_232`
  - `aris_t030_div2k32_jpeg50_232`
  - `aris_t030_div2k32_top15_jpeg70_232`
  - `aris_t030_div2k32_top35_jpeg70_232`
  - `aris_t030_div2k32_blur1_232`
  - `aris_t030_div2k32_resize75_232`
  - `aris_t030_div2k32_crop95_232`
- Resource interpretation: even with the expanded wave, 232 GPU stayed far below memory capacity because the TrustMark evaluation path is dominated by per-image encode/decode, JPEG/attack transforms, and CPU-side metrics. Filling the A100 to training-like utilization is unlikely without rewriting the evaluator into true batched GPU inference.
- Next: monitor all `progress.json` files; if CPU/IO contention slows validation100 materially, stop the newest T030 sessions first, not the main validation100 run.

### Round 7.11

- State: ARIS executor startup was spending too much context/time rereading long project artifacts.
- Action: inspected the `neat-freak` skill from `67:/home/wyt/code/trap-main/.codex/skills/neat-freak/`, extracted the portable research-state synchronization pattern, and adapted it into this project as `.codex/skills/neat-freak/SKILL.md` with a project-local link at `.agents/skills/neat-freak`.
- Action: added `.aris/update_execution_snapshot.sh`, which writes a compact `.aris/EXECUTION_SNAPSHOT.md` containing current ARIS state, active 232 progress, load, sessions, and next scheduling rules.
- Action: patched `.aris/continue_next.sh` to refresh `.aris/EXECUTION_SNAPSHOT.md` before each Codex CLI autopilot run.
- Action: patched `.aris/continue_next.md` so future ARIS Codex rounds use `neat-freak` fast-start behavior: read `.aris/EXECUTION_SNAPSHOT.md`, `.aris/TODO_QUEUE.md`, and `.aris/remote_gpu_jobs.md` first, and load long research documents only when changing method, claims, literature, or paper text.
- Outcome: this should reduce Codex CLI planning/boot overhead and stale-state confusion. It does not solve the TrustMark evaluator's CPU-bound runtime; that bottleneck requires batching/rewrite work if it becomes important.
- Current snapshot warning: 232 load was above core count while the aggressive T030 wave was active, so future rounds should not add more 232 jobs until load drops or some sessions finish.

### Round 7.12

- State: 232 GPU underutilization was caused by CPU-bound TrustMark evaluation, not by missing CUDA.
- Evidence: running commands used `--device cuda` and logs reinitialized TrustMark with `[cuda]`, but Python processes consumed hundreds of percent CPU each while A100 utilization stayed low. The CPU-heavy parts are PIL JPEG/resize/crop/blur/noise attacks, NumPy/PIL conversions, scikit-image SSIM, and deterministic proxy/importance-map computation per candidate.
- Action: stopped the aggressive secondary T030 sessions and kept only the two priority tmux jobs on 232: `aris_validation100_proxy_aware_232` and `aris_t030_div2k32_232`.
- Action: optimized future evaluator work by skipping per-candidate SSIM during search and recomputing SSIM only for selected per-variant rows; also skipped proxy/importance drift for candidates that already fail the clean/JPEG hard decode gate, while preserving full metrics for final selected rows.
- Action: synced the changed code to 232 and restarted both priority jobs with `--resume`; existing partial CSV progress was preserved.
- Artifacts:
  - `src/lesionshield_trace/metrics.py`
  - `src/lesionshield_trace/method.py`
  - `scripts/eval_lcdp_search.py`
  - `scripts/eval_trustmark_benchmark_generalization.py`
  - `.aris/remote_gpu_jobs.md`
- Health check after mitigation at `2026-05-10 02:10 +08:00`: 232 had only two MedTrace Python jobs, GPU memory about `1853 MiB / 81920 MiB`, GPU util about `10%`, and load average had dropped materially from the earlier `140+` spike. Low GPU util remains expected unless the evaluator is rewritten into true batched GPU inference.
- Scheduling rule: do not fill 232 based on GPU utilization alone. For this workload, keep at most the priority scale-up plus one bounded T030/generalization job on a single host unless CPU load stays safely below core count and validation100 progress is not stale.

### Round 7.13

- State: sidecar status reconciliation while `validation100` continued on `232`.
- Evidence: `tmux ls` on `232` showed only `aris_validation100_proxy_aware_232`; `pgrep -af eval_(lcdp_search|trustmark_benchmark_generalization)` showed only the validation100 Python process; `validation100` progressed to `66/100` at `2026-05-10T02:20:04+08:00`; main T030 DIV2K32 `progress.json` reports `complete` `32/32` at `2026-05-10T02:15:16+08:00`.
- Action: reconciled ARIS status, TODO, remote-job, and snapshot-generation records so the next executor treats only `validation100` as active and treats stopped secondary T030 runs as stale partials.
- Artifacts:
  - `.aris/update_execution_snapshot.sh`
  - `.aris/EXECUTION_SNAPSHOT.md`
  - `.aris/TODO_QUEUE.md`
  - `.aris/BIBM_STATUS.md`
  - `.aris/remote_gpu_jobs.md`
- Reviewer:
  - no Claude call; this changed runtime state records only, not method or claim boundaries.
- Outcome: T030 remains `DOING` for result analysis and future CLIC/MetFace staging, but the 232 DIV2K32 tmux session is no longer listed as an active experiment.
- Next: keep `validation100` as the only active 232 priority, then analyze the completed DIV2K32 artifact without launching more 232 parallelism.

### Round 7.14

- State: ARIS executor efficiency diagnosis and workflow optimization.
- Finding: recent ARIS executor rounds were slower mainly because the outer workflow serialized work and over-read context. The supervisor previously blocked all new Codex work whenever `validation100` reported `running`, so it did not use experiment wait time for non-conflicting analysis or workflow maintenance. The first sidecar round also showed excessive context consumption: it read long TODO/status/remote-job files and used over a million input tokens for a bounded reconciliation.
- Finding: the current Codex CLI execution path does not expose safe downstream-agent spawning inside `codex exec` runs in the same way this interactive Codex session can use subagents. Therefore ARIS should gain speed primarily from tighter task slicing, sidecar scheduling, compact state files, and hard read/time budgets, not from assuming it can freely delegate to subagents.
- Action: added a logged Codex runner `.aris/run_codex_exec_logged.sh` and `.aris/log_event.py` so future main/sidecar rounds append `session_start`, `skill_invoke`, and `session_end` records to `.aris/meta/events.jsonl`.
- Action: added `.aris/continue_sidecar.sh` / `.aris/continue_sidecar.md` and updated `.aris/autopilot_supervisor.sh` so long-running experiments no longer block all executor progress. The supervisor can launch bounded sidecar rounds during experiment waits, with cooldown and active-run checks.
- Action: added `.aris/update_sidecar_tasks.sh` and `.aris/SIDECAR_TASKS.md` so sidecar rounds read a compact task sheet instead of dumping full `.aris/TODO_QUEUE.md`, `.aris/BIBM_STATUS.md`, or `.aris/remote_gpu_jobs.md`.
- Action: added a sidecar timeout path through `ARIS_CODEX_TIMEOUT_SECONDS` / `ARIS_SIDECAR_TIMEOUT_SECONDS` and tightened `.codex/skills/neat-freak/SKILL.md` with a dedicated sidecar workflow.
- Artifacts:
  - `.aris/log_event.py`
  - `.aris/run_codex_exec_logged.sh`
  - `.aris/continue_sidecar.md`
  - `.aris/continue_sidecar.sh`
  - `.aris/update_sidecar_tasks.sh`
  - `.aris/SIDECAR_TASKS.md`
  - `.aris/autopilot_supervisor.sh`
  - `.aris/start_autopilot_supervisor.sh`
  - `.codex/skills/neat-freak/SKILL.md`
- Outcome: ARIS can now keep the main experiment wait state while doing safe sidecar work, and future meta-optimization has real Codex-compatible trace events. Remaining limitation: sidecar execution is still a single Codex executor process, not a true parallel multi-agent tree; for speed it must keep tasks narrow and avoid broad document reads.

### Round 7.15

- State: documentation sprawl and stale markdown risk needed a stricter ARIS maintenance policy.
- Decision: use `neat-freak` as a periodic state-convergence mechanism, not as a full-document rewrite trigger.
- Action: added a documentation-hygiene section to `.codex/skills/neat-freak/SKILL.md` / `.agents/skills/neat-freak/SKILL.md`.
- Action: updated `.aris/continue_sidecar.md`, `.aris/update_execution_snapshot.sh`, and `.aris/update_sidecar_tasks.sh` so generated executor prompts preserve the policy after refresh.
- Policy:
  - update compact state files after every substantive round, every 2-3 completed concrete tasks, every long experiment completion, or 60-90 minutes of autonomous work;
  - edit paper-facing markdown only when method, evidence, claim, experiment layout, or manuscript structure materially changes;
  - archive superseded status blocks as concise logs under `.aris/logs/rounds/`;
  - keep latest paper-facing markdown as structured evidence assets, not transient logs.
- Reviewer:
  - no Claude call; this changed workflow hygiene only, not method or claim boundaries.
- Current runtime note: snapshot refresh at `2026-05-10T02:31:34+08:00` showed `validation100` still running on `232` at `77/100`.

### Round 7.16

- State: user suspected LCDP weakness may be parameter-choice related and requested a small deterministic boundary exploration rather than another large run.
- Action: added `scripts/explore_lcdp_boundary.py`, a two-stage boundary-sweep script. It evaluates many candidates with cheap clean-decode gating first, then applies report attacks only to the selected strategy outputs.
- Action: performed no-new-image post-hoc reselection on the existing `smoke32` proxy-aware candidate pool:
  - source: `/data/wyt/datasets/medtrace-aris/eval/lcdp_search_smoke32_proxy_aware/candidate_metrics.csv`
  - output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_boundary_existing_smoke32/`
  - key result: `lcdp_clean_min_roi_existing` with vanilla fallback reached clean decode `1.0000`, JPEG70 decode `0.1875`, ROI MSE `0.1825`, BG MSE `0.4703`, PSNR `52.2124`, using LCDP on `31/32` images and vanilla fallback on `1/32`.
- Action: ran a bounded fast-clean parameter sweep on `232`:
  - session: former tmux `aris_lcdp_boundary_smoke2`
  - output: `/data/wyt/datasets/medtrace-aris/eval/lcdp_boundary_sweep_smoke2_fastclean/`
  - split/limit: first `2` images from `smoke8`
  - parameters: `beta={0.25,0.3,0.4,0.7}`, `wm_strength={0.8,1.0}`, `bg_gain={1.0,1.1}`, `residual_cap={0.75,1.5,3.0}`, `texture_gain=0.0`
  - selected result: `lcdp_clean_min_roi` reached clean decode `1.0000`, JPEG70 decode `0.0000`, ROI MSE `0.4863`, BG MSE `0.3798`, PSNR `52.3245`; comparable `plain_clean_min_roi` reached clean decode `1.0000`, JPEG70 decode `0.0000`, ROI MSE `0.4901`, BG MSE `0.4194`, PSNR `51.8843`.
- Interpretation: there is a clean-decode-safe LCDP boundary point that improves ROI MSE/PSNR over plain clean-gated scaling, but it currently sacrifices JPEG70 robustness. Treat this as a boundary/knob finding, not a final robustness claim.
- Runtime note: validation100 was still active on `232` at `95/100` at `2026-05-10T02:48:32+08:00`; no additional boundary sweep should be launched until that run packages results.
- Reviewer:
  - no Claude call yet; this is exploratory parameter evidence. Invoke Claude only after validation100 and boundary evidence are jointly summarized into a claim update.

### Round 7.17

- State: user requested a `clean decode` + `JPEG70 decode` double-high LCDP filter and asked that all parameter attempts be written into markdown and passed to the ARIS executor.
- Action: performed post-hoc reselection from the existing `smoke32` proxy-aware candidate pool; no new image generation was launched.
- Output:
  - `/data/wyt/datasets/medtrace-aris/eval/lcdp_decode_jpeg70_boundary_smoke32/`
  - `LCDP_DECODE_JPEG70_BOUNDARY.md`
  - `LCDP_PARAMETER_BOUNDARY.md`
- Key double-high result:
  - `lcdp_clean_jpeg70_balanced`: clean decode `0.9688`, JPEG70 decode `0.7812`, joint clean+JPEG70 `0.7812`, ROI MSE `0.2228`, PSNR `51.7145`, Jaccard drop `0.0014`.
  - `plain_clean_jpeg70_balanced`: clean decode `0.9062`, JPEG70 decode `0.6562`, joint clean+JPEG70 `0.6562`, ROI MSE `0.2449`, PSNR `51.5046`, Jaccard drop `0.0014`.
  - `vanilla`: clean decode `1.0000`, JPEG70 decode `0.8750`, ROI MSE `0.8959`, PSNR `49.8459`.
  - `lcdp_clean_jpeg70_vanilla_fallback`: clean decode `1.0000`, JPEG70 decode `0.9688`, joint clean+JPEG70 `0.9688`, ROI MSE `0.3769`, PSNR `51.0096`, but Jaccard drop worsens to `0.0112`; treat it as a safety policy, not a pure LCDP method.
- Interpretation:
  - The pure/balanced LCDP double-decode point is better than the analogous plain scaling point on decode, ROI MSE, and PSNR.
  - It still does not beat vanilla on JPEG70 decode, but it sharply reduces ROI disturbance versus vanilla.
  - The high-decode fallback policy may be useful for deployment but weakens the method-purity claim.
- ARIS handoff:
  - added `LCDP_PARAMETER_BOUNDARY.md` and updated `.aris/continue_next.md`, `.aris/continue_sidecar.md`, `.aris/update_execution_snapshot.sh`, and `.aris/update_sidecar_tasks.sh` so future executor rounds read this memo before launching any LCDP parameter sweep.
- Reviewer:
  - no Claude call yet; wait for validation100 completion, then ask Claude to judge the claim boundary using the parameter-boundary memo plus validation100 evidence.
- Current runtime note:
  - validation100 was active on `232` at `97/100` at `2026-05-10T02:50:34+08:00`.
