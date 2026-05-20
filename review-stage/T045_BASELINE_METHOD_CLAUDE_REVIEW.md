# Claude Review: Baseline Setup and Method Design

Source brief: `review-stage/T045_BASELINE_METHOD_REVIEW_BRIEF.md`
Raw JSON: `review-stage/T045_BASELINE_METHOD_CLAUDE_RAW.json`

Bluntly: this is **salvageable, but only if you stop selling it as “a new lesion-aware watermarking method” and instead sell it as a conservative post-hoc adaptation/selection strategy over a frozen TrustMark backbone**.

My reviewer take on each point:

1. **Is `plain_mask_scaling` a valid baseline?**
   - **Yes, absolutely.** In fact, it is the **most important baseline** once your problem statement is “post-hoc lesion-aware residual reallocation with frozen TrustMark.”
   - `vanilla` is still necessary, but it is only the **backbone reference**. It does **not** answer the key question: “if I have a lesion/protection mask, do I need anything beyond a simple deterministic mask-weighting heuristic?”
   - A skeptical reviewer will say: if simple scaling already gives full clean/JPEG70 robustness and better medical-region distortion control than vanilla, then **that** is the real baseline to beat.
   - So:
     - `vanilla` = backbone/no-control baseline.
     - `plain_mask_scaling` = **strong lesion-aware baseline**.
   - If you omit `plain_mask_scaling`, reviewers will think you dodged the obvious comparison.

2. **Does the fallback method become too close to `plain_mask_scaling`?**
   - **Yes, dangerously close.**
   - Your own numbers say fallback fires on **1/32** and **1/100** images. That means the reported method is basically:
     - use LCDP almost everywhere,
     - but inherit plain’s robustness guarantee on the one failure case.
   - That is not automatically invalid, but it means the method is **not an independent competitor** to `plain_mask_scaling`; it is a **selector on top of two policies**, one of which is the strong baseline.
   - Reviewers will ask: “So is the contribution the LCDP candidate generation, or just a test-time selector that mostly picks LCDP and occasionally uses the simple baseline?”
   - If you present it as a wholly new method, it will look inflated.

3. **Does it look like cherry-picking?**
   - **Yes, unless you define the selector protocol very rigidly and symmetrically.**
   - Right now, in reviewer language, it sounds like:
     - “Generate candidates,
     - pick the fancy one when it looks good,
     - revert to the baseline when it breaks decode.”
   - That is classic “wrapper wins by fallback” risk.
   - It becomes defensible only if you frame it as a **pre-declared constrained selector**:
     - objective: minimize proxy distortion,
     - subject to hard exact-recovery constraints under clean and JPEG70,
     - with a deterministic default action when no candidate satisfies the constraint.
   - Then it is no longer cherry-picking; it is **constrained optimization with feasibility fallback**.
   - But the paper must make clear that the fallback is **part of the method definition**, not a rescue added after seeing failures.

4. **Best scientific framing**
   Best framing, in order:
   - **Strongest / cleanest:**  
     “A benchmark + failure analysis of lesion-aware post-hoc adaptation for medical watermarking, with a conservative constrained selector.”
   - **Acceptable:**  
     “A post-hoc controller/selector that improves lesion-aware distortion at matched robustness.”
   - **Weak / risky:**  
     “A new watermarking method.”
   
   Why:
   - You are **not changing the decoder, payload, or training**.
   - You are **not learning a new watermark embedding model**.
   - You are doing **residual reallocation and candidate selection under a fixed decode constraint**.
   - That is scientifically fine, but it is a **control-layer contribution**, not a backbone-method contribution.

   The safest contribution statement is:
   - frozen TrustMark can be adapted post hoc for medical-image region protection;
   - naive mask scaling is already strong;
   - unconstrained lesion-aware search improves ROI metrics but can hurt robustness;
   - a constrained decode-first selector restores baseline robustness while preserving most ROI gains.

5. **What exact baseline table should be in the paper?**
   I would make the main table include **all four**:
   - `vanilla`
   - `plain_mask_scaling`
   - `lcdp_proxy_drop_0.005`
   - `lcdp_proxy_drop_0.005_plain_fallback`

   And I would label them like this:
   - `vanilla` — **Backbone baseline**
   - `plain_mask_scaling` — **Mask-aware heuristic baseline** or **strong mask baseline**
   - `lcdp_proxy_drop_0.005` — **Unconstrained lesion-aware search**
   - `lcdp_proxy_drop_0.005_plain_fallback` — **Constrained selector (ours)**

   I would **not** call `plain_mask_scaling` an ablation. It is too strong and too central.
   I would **not** call it an oracle or upper bound. It is not an oracle; it is an implementable heuristic.
   I would call it exactly what it is: **a simple deterministic mask-aware baseline**.

   Suggested table logic:
   - First columns: clean exact, JPEG70 exact, mean bit errors.
   - Then distortion columns: lesion ROI MSE, protected ROI MSE, boundary MSE, BG MSE, PSNR.
   - Then proxy/Jaccard columns.
   - Then maybe one compact “selection stats” column for the fallback method: `% fallback used`.
   
   The paper should make the reader see this progression:
   - `vanilla -> plain`: masks help.
   - `plain -> LCDP`: search helps more, but weakens robustness.
   - `LCDP -> fallback`: constrained selector recovers robustness with nearly all the search gain.

6. **Safe claim vs annoying claim**
   **Safe claims:**
   - “Simple mask-aware residual scaling is a strong baseline for post-hoc medical watermark adaptation.”
   - “Unconstrained lesion-aware candidate search improves ROI/boundary distortion but may reduce robustness under JPEG70.”
   - “A decode-constrained selector recovers baseline exact-recovery performance while retaining most of the lesion-aware distortion gains.”
   - “For frozen TrustMark Q+BCH_5, lesion-aware post-hoc adaptation is feasible without modifying the decoder or payload.”
   - “The main contribution is a constrained post-hoc selection strategy and an evaluation protocol that exposes the robustness–localization tradeoff.”

   **Claims that will annoy reviewers:**
   - “We propose a novel medical watermarking method that improves robustness and imperceptibility.”
     - You are not really improving robustness over the strong mask baseline; you are **matching** it.
   - “Our method outperforms TrustMark.”
     - Too vague; plain scaling already does that in the medical-mask sense.
   - “LCDP achieves better lesion preservation without tradeoffs.”
     - False; the non-fallback numbers already show a JPEG70 tradeoff.
   - “The fallback method demonstrates robust general superiority.”
     - Sounds like wrapper-gaming unless heavily qualified.
   - “We guarantee robustness.”
     - You only show it empirically under your chosen attack set.

7. **Minimal extra experiments needed**
   If you want this story to survive review, I think you need at least these:

   - **A direct selector accounting experiment**
     - Report:
       - how often fallback triggers,
       - on which images,
       - and the metric delta between LCDP and fallback on triggered cases.
     - This tells reviewers whether gains are broad or mostly inherited from plain.
     - Since it is 1/100 now, this actually helps you: it shows the selector is rarely invoked, not constantly patching failures.

   - **A deterministic selector definition**
     - Spell out the exact algorithm:
       1. generate candidate set,
       2. evaluate exact recovery under clean and JPEG70,
       3. among feasible candidates, pick minimum proxy-drop / best objective,
       4. if none feasible, use `plain_mask_scaling`.
     - This must be fixed before evaluation, not tuned per image.
     - Without this, cherry-picking criticism is deserved.

   - **Sensitivity of `plain_mask_scaling`**
     - Show that plain is not a strawman:
       - either one chosen setting justified a priori,
       - or a small sensitivity sweep showing your chosen scaling is reasonable and near-stable.
     - If plain has tunable coefficients and you did not tune it seriously, reviewers will say you under-optimized the baseline.

   - **Compare fallback against the best feasible LCDP-only policy**
     - For example: if JPEG70 exact is hard-gated, what is the performance of “LCDP restricted to feasible candidates only,” without special narrative around fallback?
     - If that is mathematically the same as your selector, great—say so clearly.
     - This helps turn “wrapper” into “constrained feasible selection.”

   - **Per-image win/loss counts vs plain**
     - Mean metrics alone are not enough when differences are modest.
     - Show how many images improve/worsen in lesion MSE, boundary MSE, and decode success.
     - If fallback beats or ties plain on most images, that is much more convincing.

   Optional but valuable:
   - **Attack generalization beyond JPEG70**
     - Even one or two nearby perturbations would help show you did not overfit to a single gate attack.
     - If you only gate on clean and JPEG70, reviewers may think the selector is attack-specific.

My bottom-line judgment:

- **`plain_mask_scaling` is not just legitimate; it is the baseline that defines whether your idea matters.**
- **Your current “ours + fallback” is conceptually weak if presented as a standalone new method.**
- **It becomes defensible if reframed as a constrained selector/controller over a strong heuristic baseline and a stronger-but-less-robust search policy.**

If I were rewriting the paper’s central story, it would be:

- Frozen TrustMark is not lesion-aware.
- A simple mask-scaling heuristic already provides a strong medical baseline at full robustness.
- More aggressive lesion-aware search yields better local distortion metrics but can violate decode robustness.
- Therefore, the right formulation is **constrained post-hoc adaptation**: optimize lesion-aware residual redistribution subject to exact-recovery constraints, with deterministic fallback to the strong heuristic when no feasible candidate exists.

That story is honest, clean, and publishable.

If you want, I can next give you a **reviewer-proof paper structure**: exact method wording, main table layout, and a claims paragraph that does not overreach.
