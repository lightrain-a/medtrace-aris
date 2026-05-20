# Candidate Pool Analysis Summary

MedTrace does not collapse to naive mask scaling: naive selected `250` times, while non-naive feasible candidates were selected `247` times.

The most commonly selected families are reported in `candidates/table_candidate_family_analysis.csv`. Gate-pass counts show that several candidate families are feasible under the clean+JPEG70 gate, and selected counts show which feasible candidates minimize the protected-region score.

`lcdp_texture` generated `3000` candidates and passed the default gate `2620` times, but selected_count is `0`. This means it was feasible but score-dominated by lower protected-distortion candidates in this ISIC500 run; it does not indicate decode failure.

This accounting supports the claim that MedTrace is a decode-constrained candidate selector rather than only simple mask scaling.
