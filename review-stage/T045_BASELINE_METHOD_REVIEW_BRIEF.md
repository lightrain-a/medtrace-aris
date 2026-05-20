# Focused Review Request: Baseline Setup and Method Design Sanity Check

Project: MedTrace / Lesion-aware post-hoc image watermark adaptation for medical images.

Please act as a skeptical senior ML/security/watermarking reviewer. I am specifically worried that the baseline setup and method design may be conceptually confused. I want you to identify whether the paper is comparing the right things, whether `plain_mask_scaling` is a legitimate baseline, and whether the current method has become a trivial wrapper around that baseline.

## Context

The base watermarking backbone is TrustMark. We freeze TrustMark and do post-hoc adaptation of the watermark residual for medical images with lesion masks/proxies.

Current protocol correction:
- Use TrustMark `Q + BCH_5`.
- Use shared payload, shared decoder, shared attacks across variants.
- Hard gate: exact payload recovery under clean and JPEG70.
- Report exact recovery, bit accuracy/errors, lesion/protected/boundary MSE, BG MSE, PSNR, proxy/Jaccard metrics.

Primary variants:
- `vanilla`: original TrustMark watermarked image, no medical mask control.
- `plain_mask_scaling`: simple mask-based residual scaling; reduce residual in lesion/protected ROI, leave or preserve more residual outside ROI. No search/controller. This was intended as a strong mask baseline/ablation.
- `ours`: an earlier residual redistribution variant; it often preserves decode but has worse background distortion.
- `lcdp_proxy_drop_0.005`: lesion-aware candidate search/selection under proxy drop constraint; improves ROI/boundary metrics but can miss JPEG70 exact recovery.
- `lcdp_proxy_drop_0.005_plain_fallback`: decode-first fallback selector: use LCDP when it passes clean+JPEG70 gates; fall back to `plain_mask_scaling` when LCDP fails. This matched decode robustness and improves ROI metrics, but may look like a cherry-picked wrapper.

## Key Results

### Pure T045 smoke32 rescue under Q+BCH5
`plain_mask_scaling`:
- clean/JPEG70 exact: `1.0 / 1.0`
- lesion ROI MSE: `2.3098`
- protected ROI MSE: `2.2903`
- boundary-ring MSE: `2.1237`
- BG MSE: `1.2738`
- PSNR: `46.402`

`lcdp_proxy_drop_0.005`:
- clean/JPEG70 exact: `1.0 / 0.96875`
- lesion ROI MSE: `2.1728`
- protected ROI MSE: `2.1190`
- boundary-ring MSE: `1.5340`
- BG MSE: `1.2374`
- PSNR: `46.574`

Interpretation: non-fallback LCDP improves lesion/protected/boundary/BG/PSNR metrics but fails one JPEG70 case versus plain.

### Decode-first fallback smoke32
`lcdp_proxy_drop_0.005_plain_fallback`:
- clean/JPEG70 exact: `1.0 / 1.0`, matching `plain_mask_scaling`
- lesion ROI MSE: `2.1814`, better than plain `2.3098`
- protected ROI MSE: `2.1288`, better than plain `2.2903`
- boundary-ring MSE: `1.5611`, better than plain `2.1237`
- BG MSE: `1.2411`, better than plain `1.2738`
- PSNR: `46.560`, better than plain `46.402`
- fallback used on 1/32 images.

### Decode-first fallback validation100
`plain_mask_scaling`:
- clean/JPEG70 exact: `1.0 / 1.0`
- lesion ROI MSE: `2.3670`
- protected ROI MSE: `2.3473`
- boundary-ring MSE: `2.1184`
- BG MSE: `1.3282`
- PSNR: `46.274`

`lcdp_proxy_drop_0.005`:
- clean/JPEG70 exact: `1.0 / 0.99`
- lesion ROI MSE: `2.1437`
- protected ROI MSE: `2.0907`
- boundary-ring MSE: `1.4970`
- BG MSE: `1.2407`
- PSNR: `46.549`

`lcdp_proxy_drop_0.005_plain_fallback`:
- clean/JPEG70 exact: `1.0 / 1.0`, matching plain
- zero mean bit errors, matching plain
- lesion ROI MSE: `2.1465`, better than plain by about `-0.2206`
- protected ROI MSE: `2.0939`, better by about `-0.2535`
- boundary-ring MSE: `1.5057`, better by about `-0.6127`
- BG MSE: `1.2418`, better by about `-0.0864`
- PSNR: `46.545`, better by about `+0.2714`
- Jaccard drop slightly better (`-0.000211` versus plain)
- fallback used on 1/100 images (`ISIC_0021449`).

## My Concerns

1. Is `plain_mask_scaling` a valid baseline? Or should the only real baseline be vanilla TrustMark?
2. If `plain_mask_scaling` is a valid strong baseline, does the fallback method become too close to it?
3. Does the method design look like post-hoc cherry-picking: search candidates, use LCDP when it helps, fall back to plain when decode fails?
4. Is it scientifically cleaner to frame the contribution as:
   - a benchmark/failure analysis of lesion-aware post-hoc watermark adaptation,
   - a conservative selector/controller with fallback,
   - or a new method that improves lesion ROI at matched TrustMark robustness?
5. What exact baseline table should be in the paper? Should `plain_mask_scaling` be called a baseline, an ablation, or an oracle/upper-bound style control?
6. What claim is safe, and what claim would annoy reviewers?
7. What minimal additional experiments or ablations are needed to make the baseline/method story defensible?

Please be blunt. If the current method is conceptually weak, say so. If it can be saved by reframing, give precise framing and table/claim structure.
