# MedTrace Kvasir External Modality Manifest

- Created: `2026-05-19T07:48:59`
- Run directory: `/home/hdd/yutong/data/medtrace-aris/eval/medtrace_bibm_kvasir1000_external_modality_q_bch5_60`
- Dataset manifest: `/home/hdd/yutong/data/medtrace-aris/kvasir_seg/dataset_manifest.csv`
- Source archive: user-provided `data/Kvasir-SEG/kvasir-seg.zip`, prepared into a flat image/mask paired manifest.
- Methods: TrustMark-family methods only by default.
- DWT baselines: skipped.
- Kvasir1000 status: `completed`
- Status note: ``

## Outputs

- `table_kvasir_external_modality.csv`
- `table_kvasir_candidate_selection.csv`
- `Kvasir_EXTERNAL_SUMMARY.md`
- `dataset_manifest.csv`
- `latex_snippets/kvasir_external_modality_snippet.tex`
- `source_copies/summary.json`
- `source_copies/per_variant_metrics.csv`
- `source_copies/candidate_metrics.csv`

## Supported Claims

Only conditional paper-facing claims based on observed values are supported. If observed, Kvasir-SEG supports that the protected-region distortion reduction and gate-controlled trade-off trend also appears on GI endoscopy.

## Unsupported Claims

- Universal cross-modality robustness.
- Clinical safety.
- Diagnosis preservation.
- All-attack robustness.
