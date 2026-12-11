---
name: gloss-spatial-loop
description: Multi-round closed-loop scientific refinement protocol for high-resolution Spatial Transcriptomics (Visium HD 8 um bins vs segmented cell polygons) powered by gloss-plugin-spatial and gloss_feedback_loop.
---

# Visium HD Spatial Closed-Loop Refinement Protocol (`gloss-spatial-loop`)

Drive an iterative **Compute -> `.gloss` -> Spatial Diagnostic/Human ROI Feedback -> Recompute -> Convergence Verification** loop for Visium HD and high-resolution spatial transcriptomics.

## Mandatory 4-Round Refinement Workflow

1. **Round 1 -> Unsupervised Transcriptome Projection (`v1_clusters.gloss`)**:
   - Call `gloss_feedback_loop(action="compile_packet", bundle_path="v1_clusters.gloss")`.
   - Watch for `SPATIAL_FRAGMENTATION` (salt-and-pepper KNN neighborhood purity $< 0.68$) and `EDGE_UMI_ARTIFACT` (low-UMI tissue border bins clustering into a fake edge subtype).
2. **Round 2 -> Edge QC & Spatially Aware Domains (`v2_domains.gloss`)**:
   - Filter technical low-UMI border bins (disclosing counts in `ir.data_funnel`) and run spatially aware clustering (`BANKSY` / spatial neighbor-augmented PCA) to recover continuous tissue domains.
   - Compile `v2_domains.gloss` (`parent_capture_id = v1.capture_id`) and verify neighborhood purity jump via `gloss_feedback_loop(action="verify_convergence", ...)`.
   - Inspect new feedback packet + human ROI marquee pins for `BOUNDARY_MIXED_SIGNAL` (high double-positive mutually exclusive markers concentrated along domain boundaries).
3. **Round 3 -> Cell Segmentation Polygons & Deconvolution (`v3_deconv.gloss`)**:
   - Switch to Space Ranger `segmented_outputs` cell polygons (`GeomSf` + `scene/polygons/` + `ir.entity_bridges` mapping `8 um` bins to physical cells) or run RCTD/NNLS deconvolution.
   - Reverify whether boundary double-positives were genuine hybrid cells or `8 um` cross-cell spillover using `method="boundary_double_positive_check"` (`REFUTES` spillover artifact!).
   - Watch for `SPATIAL_AUTOCORRELATION_BIAS` warning against naive independent-sample $p$-values under high Moran's $I$.
4. **Round 4 -> Spatial Permutation & Cross-Resolution Final (`v4_final.gloss`)**:
   - Run ROI spatial permutation testing and multi-resolution concordance (`8 um` vs `16 um` vs `cell_polygon`), compile `v4_final.gloss`, verify `CONVERGED`, and export `.gloss.html`.
