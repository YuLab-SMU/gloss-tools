---
name: gloss-perturbation-loop
description: Multi-round closed-loop scientific refinement protocol for genome-scale Perturb-seq (CRISPRa/CRISPRi/CRISPRko) powered by gloss-plugin-perturbation and gloss_feedback_loop.
---

# Perturb-seq Closed-Loop Refinement Protocol (`gloss-perturbation-loop`)

Drive an iterative **Compute -> `.gloss` -> Diagnostic/Human Feedback -> Recompute -> Convergence Verification** loop for single- and combinatorial-gene Perturb-seq datasets (e.g., Norman 2019, Replogle 2022).

## Mandatory 4-Round Refinement Workflow

1. **Round 1 -> Inspect Exploratory Embedding (`v1_raw.gloss`)**:
   - Call `gloss_feedback_loop(action="compile_packet", bundle_path="v1_raw.gloss")`.
   - Never trust raw differential expression if `ESCAPER_CELLS_DETECTED` or `CELL_CYCLE_CONFOUNDING` fires.
2. **Round 2 -> Clean Escapers & Regress Cell Cycle (`v2_cleaned.gloss`)**:
   - Run `Seurat::CalcPerturbSig()` + `RunMixscape()` (or target-gene posterior gating) to isolate non-perturbed (`NP`) escapers; regress `S.Score` & `G2M.Score` and recompute PCA/UMAP.
   - Compile `v2_cleaned.gloss` with `parent_capture_id = v1.capture_id` and explicit `ir.data_funnel` documenting removed escaper cell counts.
   - Verify improvement via `gloss_feedback_loop(action="verify_convergence", parent_bundle_path="v1_raw.gloss", child_bundle_path="v2_cleaned.gloss")`.
   - Re-compile feedback packet on `v2_cleaned.gloss` to surface `NON_ADDITIVE_SYNERGY` candidate pairs (`A+B` deviating from linear additivity $\Delta_A + \Delta_B$).
3. **Round 3 -> Fit Genetic Interaction & Module Decomposition (`v3_epistasis.gloss`)**:
   - Fit additive vs. epistatic GI models on nominated combinations and compile `v3_epistasis.gloss` (`parent_capture_id = v2.capture_id`).
   - Call `gloss_feedback_loop(action="compile_packet", bundle_path="v3_epistasis.gloss")` and watch closely for `LOW_CELL_COUNT_PERTURB` ($n < 30$) and `SINGLE_GUIDE_BIAS` (single-sgRNA off-target artifact!).
   - Record single-sgRNA off-target checks explicitly in `.gloss.work/hypotheses.json` using `method="single_guide_concordance_check"` so refuted false positives remain audited.
4. **Round 4 -> Guide-Validated Final Atlas (`v4_final.gloss`)**:
   - Filter or flag discordant single-sgRNA hits, compute bootstrap CIs for small-$N$ combinations, compile `v4_final.gloss` (`parent_capture_id = v3.capture_id`), confirm `CONVERGED` via `verify_convergence`, and export the self-contained `.gloss.html`.
