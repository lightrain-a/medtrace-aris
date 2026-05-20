# Feasible-Only vs All-Sample Sensitivity Summary

This analysis makes the infeasible-sample handling explicit. Feasible-only means use only samples whose selected candidate passed the required gate. All-sample metrics are sensitivity-analysis fields that impute infeasible samples with the matching vanilla TrustMark residual metrics.

- `full_medtrace`: infeasible `3/500` (`0.600%`); ROI feasible-only `1.656`, ROI all-samples vanilla-imputed `1.674`.
- `full_medtrace_jpeg50_gate`: infeasible `4/500` (`0.800%`); ROI feasible-only `1.774`, ROI all-samples vanilla-imputed `1.794`.

The trend is meant to address selection-bias concerns; it is not a new optimization target and does not change the original ISIC500 v3 results.
