# Research Findings

## 2026-05-09: Smoke32 Crossover Claim Gate

### Tested Claim

Texture-guided redistribution would expand the ROI-distortion / decode frontier beyond plain lesion-mask scaling.

### Verdict

The claim is **not supported** by the completed `smoke32` crossover gate.

### Evidence

The completed gate processed `32 / 32` ISIC lesion images under:

- summary: `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/summary.json`
- candidate surface: `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/candidate_crossover.json`
- frontier artifact: `/data/wyt/datasets/medtrace-aris/eval/isic_smoke32_crossover_gate/analysis_full/frontier_summary_jpeg70.md`

At the selected operating point, plain mask scaling and `ours` both reached JPEG-70 decode `0.1875`. Plain mask scaling had slightly lower ROI MSE (`0.150482` vs `0.153020`), while `ours` had lower ROI energy fraction (`0.166426` vs `0.207749`) and higher background MSE (`0.623323` vs `0.481065`).

The full candidate surface did not show clear Pareto dominance. Same-point JPEG-70 differences were only `-1/32`, `0/32`, or `+1/32`.

### Claim Revision

The primary method claim is now lesion-aware post-hoc residual control on a frozen watermarking backbone. Texture-guided redistribution is demoted to secondary/conditional analysis and should not be described as a frontier-improving mechanism for the current implementation.

### Next Action

Move to `T015`: implement a bounded lesion-analysis proxy on the existing ISIC validation subset before launching another heavy watermark sweep.
