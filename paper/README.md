# MedTrace BIBM Overleaf Package

Upload this ZIP directly to Overleaf. The project is single-file LaTeX: edit `main.tex`.

Included:
- `main.tex`: IEEE/BIBM single-file draft.
- `paper_assets/figures/`: paper-ready PDF/PNG figures.
- `paper_assets/tables/`: generated LaTeX tables for reference.
- `paper_assets/figure_data/`: clean CSV/JSON data used to generate figures/tables.

Notes:
- Main text currently uses embedded tables in `main.tex`; the generated table `.tex` files are included for later replacement/refinement.
- Figure paths in `main.tex` point to `paper_assets/figures/*.pdf`.
- Claims are intentionally limited to protected-region distortion and robustness trade-off. Avoid diagnosis-preserving/clinical-safety wording unless additional evidence is added.
