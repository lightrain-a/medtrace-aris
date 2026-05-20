# Statistical Significance Summary

- Bootstrap replicates: `10000` paired resamples.
- Continuous metrics use paired Wilcoxon signed-rank tests.
- Binary EDR indicators use paired mean differences, bootstrap CIs, and exact McNemar/binomial p-values when discordant pairs exist; Wilcoxon is not used for EDR rows.

Vanilla to MedTrace ROI MSE delta: `-1.842` with CI `[-1.946, -1.74]`, Wilcoxon p=`1.626e-82`.

Vanilla to MedTrace boundary MSE delta: `-0.9872` with CI `[-1.073, -0.9055]`, Wilcoxon p=`1.069e-78`.

Naive to MedTrace ROI MSE delta: `-0.0983` with CI `[-0.1208, -0.07723]`, Wilcoxon p=`3.722e-23`. This should be interpreted as an incremental gain over a strong simple mask heuristic, not as proof of universal superiority.

MedTrace to MedTrace-J50 JPEG50 EDR delta: `0.392` with CI `[0.35, 0.434]`, McNemar p=`1.991e-59`. ROI MSE also changes by `0.1221`, showing the expected robustness/protected-distortion trade-off.

Unsupported conclusions: these statistics do not establish clinical safety, diagnosis preservation, or all-attack robustness.
