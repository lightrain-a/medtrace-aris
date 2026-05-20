# Kvasir Baseline Update Summary

- Added methods: `dwt_dct_svd`, `dwt_dct_svd_mask_adaptation`.
- Dataset/split: Kvasir-SEG Kvasir1000.
- Recommendation: include both in the cross-dataset main table because they materially contextualize traditional watermarking trade-offs on Kvasir.

| Method | Clean | JPEG70 | JPEG50 | ROI MSE | Boundary MSE | PDR | PSNR |
|---|---:|---:|---:|---:|---:|---:|---:|
| DWT-DCT-SVD | 1.000 | 0.992 | 0.934 | 12.3353 | 12.0487 | 0.1740 | 36.797 |
| DWT-DCT-SVD + Mask | 1.000 | 0.984 | 0.893 | 1.4388 | 2.5801 | 0.0695 | 37.593 |
