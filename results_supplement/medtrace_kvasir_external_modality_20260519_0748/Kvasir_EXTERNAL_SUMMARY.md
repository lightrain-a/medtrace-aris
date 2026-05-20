# Kvasir-SEG External Modality Summary

- Run directory: `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_kvasir1000_external_modality_q_bch5_60`
- Dataset rows processed: `1000`
- Methods: Vanilla TrustMark, Naive Mask Adaptation, Full MedTrace, MedTrace-J50.
- DWT baselines: not run by default; this is an external-modality trend validation, not a full repeated baseline suite.
- Kvasir1000 status: `completed`

## Answers

1. MedTrace ROI MSE vs Vanilla: `1.20118` vs `4.7985`; reduced = `True`.
2. MedTrace Boundary MSE vs Vanilla: `1.09976` vs `2.80329`; reduced = `True`.
3. MedTrace clean/JPEG70 EDR: `0.9980/0.9980`.
4. MedTrace-J50 JPEG50 EDR: `0.9970` compared with MedTrace `0.7390`.
5. Candidate selection collapsed to Naive: `False`. Naive selected `773/1000`; non-naive selected `225`.
6. Kvasir vs ISIC500 trend consistency: ROI reduction `True`, boundary reduction `True`, gate recovery clean/JPEG70 `0.9980/0.9980`. Interpret only from observed values.

## Paper-facing claim

If observed, Kvasir-SEG supports that the protected-region distortion reduction and gate-controlled trade-off trend also appears on GI endoscopy.

## Claims not supported

- Do not claim universal cross-modality robustness.
- Do not claim clinical safety.
- Do not claim diagnosis preservation.
- Do not claim all-attack robustness.
