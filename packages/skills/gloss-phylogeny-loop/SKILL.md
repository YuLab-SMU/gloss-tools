---
name: gloss-phylogeny-loop
description: Multi-round closed-loop scientific refinement protocol for ggtree phylogenetics & phylodynamics powered by gloss-plugin-phylogeny and gloss_feedback_loop.
---

# Phylogeny Closed-Loop Refinement Protocol (`gloss-phylogeny-loop`)

Drive an iterative **Compute -> `.gloss` -> Phylogenetic Diagnostic/Human Override Feedback -> Recompute -> Convergence Verification** loop for `ggtree` / `ape` / `phangorn` / `phytools` analyses.

## Mandatory Multi-Round Refinement Workflow

1. **Round 1 -> Exploratory Tree & Clock Triage (`v1_raw.gloss`)**:
   - Call `gloss_feedback_loop(action="compile_packet", bundle_path="v1_raw.gloss")`.
   - Always check rootedness (`UNROOTED_OR_OUTGROUP_MISPLACED`) and branch support (`LOW_SUPPORT_CLADE`) before making evolutionary direction claims.
   - **CRITICAL DOMAIN RULE**: Distinguish isolated `CLOCK_OUTLIER` tips (sequencing error, lab contamination, mislabeled date) from monophyletic **`CLADE_CLOCK_SHIFT`** (e.g., 1977 re-emerged H1N1 frozen lineage). **Always respect `human_priority_override` directives on canvas comments — NEVER naively delete a shifted clade as dirty data!**
2. **Round 2 -> Clean Verified Artifacts & Root Properly (`v2_cleaned.gloss`)**:
   - Audit flagged isolated outliers (coverage, metadata year, sliding-window recombination), drop only verified contaminants/mislabels (disclosing every removed isolate in `ir.data_funnel`), root with outgroup or `ape::rtt()`, and re-run ML tree inference.
   - Call `gloss_feedback_loop(action="verify_convergence", parent_bundle_path="v1_raw.gloss", child_bundle_path="v2_cleaned.gloss")`.
3. **Round 3 -> Mechanism / Piecewise Clock / HGT Modeling (`v3_model.gloss`)**:
   - If `CLADE_CLOCK_SHIFT` persists, fit a two-regime / clade-shift piecewise molecular clock (`clock_model="piecewise_clade_shift"`) to estimate stasis duration and verify two-regime $R^2$ convergence.
   - If `TRAIT_NON_MONOPHYLETIC` fires, run `ape::ace()` ER vs ARD ancestral state reconstruction and gene-tree vs core-tree congruence testing (convergent evolution vs plasmid HGT).
4. **Round 4 -> Sampling Bias Sensitivity & Convergence (`v4_robust.gloss`)**:
   - If `SAMPLING_BIAS_WARN` or `ASR_HIGH_ENTROPY` fires, run stratified downsampling + tip-trait randomization null tests, record unresolved deep nodes honestly as `unmeasured`, verify `CONVERGED`, and export `.gloss.html`.
