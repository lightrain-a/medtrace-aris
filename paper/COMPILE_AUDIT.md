# MedTrace Paper Compile Audit

- Timestamp: `2026-05-19T12:51:04+08:00`
- Source: `paper/main.tex`
- PDF: `paper/main.pdf`
- Compile log: `paper/compile.log`
- TeX toolchain: isolated TinyTeX at `/data/wyt/envs/medtrace-aris-tinytex`
- Build command:
  `PATH=/data/wyt/envs/medtrace-aris-tinytex/bin/x86_64-linux:$PATH latexmk -g -pdf -interaction=nonstopmode -halt-on-error main.tex`

## Completion Audit

| Check | Evidence | Status |
|---|---|---|
| Fresh PDF built from current source | `paper/main.tex` mtime `2026-05-19 12:49:19 +08:00`; `paper/main.pdf` mtime `2026-05-19 12:49:29 +08:00` | PASS |
| Page count | `pdfinfo paper/main.pdf` reports `Pages: 8` | PASS |
| PDF size | `paper/main.pdf` is `3,428,963` bytes | PASS |
| Missing placeholders / TODO markers | `pdftotext paper/main.pdf -` grep found no `TODO`, `[VERIFY]`, `FIXME`, `??`, `Citation`, `undefined`, or `Placeholder` | PASS |
| Undefined references/citations | `paper/compile.log` has no `Citation ... undefined`, `Reference ... undefined`, fatal errors, emergency stops, or LaTeX errors | PASS |
| Fonts | `pdffonts paper/main.pdf` shows embedded Type 1 fonts only; no Type 3 or non-embedded font rows | PASS |
| Main result claims | Abstract/table claims for ROI MSE `3.504 -> 1.656`, boundary MSE `2.521 -> 1.533`, JPEG50 EDR `0.600 -> 0.992`, and clean/JPEG70 EDR `0.994/0.994` match `paper/paper_assets/figure_data/table1_main_baselines.csv`, `table2_region_distortion.csv`, and `table7_jpeg50_gate_tradeoff.csv` | PASS |
| Candidate accounting claims | Candidate distribution `250 + 100 + 60 + 58 + 26 + 3 + 3 = 500`, infeasible rate `0.006`, and average passing candidates `39.902` match `/data/wyt/datasets/medtrace-aris/eval/medtrace_bibm_isic500_v3_baselines_q_bch5_60/summary.json` | PASS |
| Claim boundary | Text keeps protected-region distortion / robustness trade-off framing and explicitly excludes clinical safety, diagnosis preservation, and all-attack robustness | PASS |

## Remaining Non-Blocking Warnings

- `caption` reports an unknown document class warning under `IEEEtran`; output still builds.
- Minor overfull boxes remain: `2.10083pt` around Algorithm 1 and `4.8951pt` around the main table. These are layout polish issues, not compile blockers.

## Notes

- The paper now uses PNG versions of generated Matplotlib plots to avoid Type 3 fonts in the final PDF.
- `paper/paper_assets/figures/fig1_method_overview.pdf` is generated from `fig1_method_overview.tex` and is included in the main PDF.
- Appendix-only visualizations remain available under `paper/paper_assets/figures/`, but the main submission PDF omits the appendix to fit the 8-page BIBM-style full-paper target.
