# Paper Build Notes

- Draft created: `2026-05-10T04:00:00+08:00`
- Entry point: `paper/main.tex`
- Template: bundled `paper/IEEEtran.cls`
- Figures copied from: `/data/wyt/datasets/medtrace-aris/eval/paper_figures_validation100/`

## Local Verification

- Citation keys referenced in `paper/**/*.tex` all exist in `paper/references.bib`.
- Figure files referenced by `\includegraphics` all exist under `paper/figures/`.
- Basic brace-balance check passed for all `.tex` files.

## Compile Status

PDF compilation was not run because this host does not currently expose `pdflatex`, `latexmk`, `xelatex`, or `bibtex` in `PATH`.

Recommended compile command once a TeX toolchain is available:

```bash
cd /home/wyt/code/medtrace-aris/paper
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

## Claim Guardrail

The draft intentionally frames the result as a conditional BIBM method/application paper:

- allowed: decode-gated post-hoc adaptation improves the lesion ROI / JPEG70 operating point over plain lesion-mask scaling at matched clean decode;
- required caveat: background distortion increases and deterministic/learned proxy stability is slightly worse;
- forbidden: diagnostic preservation, clinical safety, Pareto dominance, generic non-medical superiority, or optimal projection.
