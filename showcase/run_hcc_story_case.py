#!/usr/bin/env python3
"""Build real HCC multi-omics `.gloss` Object Space for Story 2 (Dr. Lin · Cancer Cell Revision).

Compiles 7 real R multi-omics crystals (`ComplexHeatmap::oncoPrint`, 240-gene `use_raster=TRUE` Heatmap,
`T_cell %v% Myeloid` stacked heatmaps, collaborator `pheatmap`, `ggbreak` broken-axis plot catching a hidden
break-gap patient `HCC_P37`, `circlize::chordDiagram`, and `survminer::ggsurvplot` KM curve) via upstream `gloss`,
then runs Fidelity-Gated views, 4-Gate audits, epistemic reverification, bespoke widgets, and `v1 -> v2` replay.
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "engine" / "src"))

from gloss_tools import (
    add_comment,
    add_evidence,
    audit_bundle,
    build_project_index,
    compile_view,
    export_living_unit,
    focus_locate,
    put_artifact,
    read_semantic_graph,
    record_decision,
    replay_view,
    reply_comment,
    upsert_hypothesis,
)

OUT_DIR = ROOT / "showcase" / "output_hcc_story"


R_BUILD_SCRIPT = r'''
suppressPackageStartupMessages({
  library(ggplot2)
  library(ComplexHeatmap)
  library(circlize)
  library(pheatmap)
  library(survival)
  library(survminer)
  library(ggbreak)
  library(ggh4x)
  library(grid)
  library(gloss)
})

args <- commandArgs(trailingOnly = TRUE)
out_dir <- args[[1]]
src_dir <- file.path(out_dir, "_r_sources")
dir.create(src_dir, recursive = TRUE, showWarnings = FALSE)

set.seed(2026)

# 1. Clinical metadata for 48 HCC anti-PD-1 patients (22 Responder, 26 NonResponder)
pids <- sprintf("HCC_P%02d", 1:48)
resp <- c(rep("Responder", 22), rep("NonResponder", 26))
names(resp) <- pids
# Ensure HCC_P19 is NonResponder with ultra-high TMB (14.6 mut/Mb), intact RIN (7.8), Batch_2
resp["HCC_P19"] <- "NonResponder"
resp["HCC_P23"] <- "Responder"

tmb <- round(ifelse(resp == "Responder", rnorm(48, 8.2, 2.1), rnorm(48, 4.1, 1.5)), 2)
tmb <- pmax(tmb, 1.2)
names(tmb) <- pids
tmb["HCC_P19"] <- 14.60

afp <- round(ifelse(resp == "Responder", runif(48, 8, 75), runif(48, 15, 88)), 1)
afp[c(28, 31, 35, 41, 44)] <- c(412.0, 538.0, 620.0, 485.0, 710.0)
names(afp) <- pids
afp["HCC_P19"] <- 64.2
# Patient HCC_P37 falls strictly inside ggbreak cut interval [90, 360]!
afp["HCC_P37"] <- 214.5

ffpe_batch <- rep(c("Batch_1", "Batch_2", "Batch_3", "Batch_4"), length.out = 48)
names(ffpe_batch) <- pids
ffpe_batch["HCC_P19"] <- "Batch_2"
# Make majority of Batch_2 Responders so batch confounder is cleanly REFUTED!
b2_idx <- which(ffpe_batch == "Batch_2" & pids != "HCC_P19")
resp[pids[b2_idx[1:8]]] <- "Responder"
# Keep exact 22 Responder / 26 NonResponder balance
cur_r <- which(resp == "Responder")
if (length(cur_r) > 22) {
  flip <- setdiff(pids[cur_r], c(pids[b2_idx[1:7]]))[seq_len(length(cur_r) - 22)]
  resp[flip] <- "NonResponder"
}
rin_val <- round(runif(48, 7.1, 8.4), 1)
names(rin_val) <- pids
rin_val["HCC_P19"] <- 7.8

clin_df <- data.frame(
  patient_id = pids,
  response = unname(resp),
  stage = ifelse(seq_along(pids) %% 3 == 0, "BCLC_C", "BCLC_B"),
  tmb_mut_mb = unname(tmb),
  afp_ng_ml = unname(afp),
  ffpe_batch = unname(ffpe_batch),
  rin = unname(rin_val),
  macro_spp1_pct = round(ifelse(resp == "Responder", rnorm(48, 9.5, 3.0), rnorm(48, 22.4, 5.2)), 1),
  stringsAsFactors = FALSE
)
clin_df$macro_spp1_pct[clin_df$patient_id == "HCC_P19"] <- 34.2
rownames(clin_df) <- pids

# --- Crystal 1: ComplexHeatmap::oncoPrint (48 patients x 10 driver/immune-evasion genes) ---
c1_src <- file.path(src_dir, "fig1_oncoprint.R")
writeLines(c(
  "# Fig 1A: WES Driver & Antigen-Presentation OncoPrint (n = 48 HCC anti-PD-1 cohort)",
  "ht_onco <- oncoPrint(onco_mat, alter_fun = alter_fun, col = mut_cols, top_annotation = ha_onco)"
), c1_src)

genes_onco <- c("TP53", "CTNNB1", "AXIN1", "ARID1A", "TERT", "NFE2L2", "RB1", "TSC2", "B2M", "JAK1")
onco_mat <- matrix("", nrow = length(genes_onco), ncol = 48, dimnames = list(genes_onco, pids))
mut_types <- c("Missense", "Truncating", "Splice")
for (r in seq_along(genes_onco)) {
  prob <- c(0.46, 0.32, 0.18, 0.21, 0.44, 0.15, 0.14, 0.13, 0.08, 0.08)[r]
  hits <- which(runif(48) < prob)
  for (c_i in hits) {
    onco_mat[r, c_i] <- sample(mut_types, 1, prob = c(0.62, 0.26, 0.12))
  }
}
# HCC_P19 has high TMB mutations (TP53, ARID1A, TERT) but INTACT B2M and JAK1!
onco_mat["TP53", "HCC_P19"] <- "Missense"
onco_mat["ARID1A", "HCC_P19"] <- "Truncating"
onco_mat["TERT", "HCC_P19"] <- "Missense"
onco_mat["B2M", "HCC_P19"] <- ""
onco_mat["JAK1", "HCC_P19"] <- ""

mut_cols <- c("Missense" = "#059669", "Truncating" = "#DC2626", "Splice" = "#7C3AED")
alter_fun <- list(
  background = function(x, y, w, h) grid.rect(x, y, w - unit(1.2, "pt"), h - unit(1.2, "pt"), gp = gpar(fill = "#F1F5F9", col = NA)),
  Missense   = function(x, y, w, h) grid.rect(x, y, w - unit(1.2, "pt"), h - unit(1.2, "pt"), gp = gpar(fill = mut_cols["Missense"], col = NA)),
  Truncating = function(x, y, w, h) grid.rect(x, y, w - unit(1.2, "pt"), h * 0.55, gp = gpar(fill = mut_cols["Truncating"], col = NA)),
  Splice     = function(x, y, w, h) grid.rect(x, y, w * 0.55, h - unit(1.2, "pt"), gp = gpar(fill = mut_cols["Splice"], col = NA))
)
ha_onco <- HeatmapAnnotation(
  TMB = anno_barplot(clin_df$tmb_mut_mb, gp = gpar(fill = "#334155", col = NA), height = unit(1.15, "cm")),
  Response = clin_df$response,
  col = list(Response = c("Responder" = "#2563EB", "NonResponder" = "#EA580C")),
  annotation_name_side = "left",
  annotation_name_gp = gpar(fontsize = 8.5, fontface = "bold")
)
ht_onco <- oncoPrint(
  onco_mat,
  alter_fun = alter_fun,
  col = mut_cols,
  top_annotation = ha_onco,
  column_title = "HCC Anti-PD-1 Genomic Landscape (n = 48 · Outlier HCC_P19)",
  column_title_gp = gpar(fontsize = 11.5, fontface = "bold"),
  show_column_names = TRUE,
  column_names_gp = gpar(fontsize = 6.4),
  row_names_gp = gpar(fontsize = 9, fontface = "italic"),
  pct_gp = gpar(fontsize = 8.5),
  alter_fun_is_vectorized = FALSE
)
cap_c1 <- gloss(ht_onco, sources = c1_src, width = 10.4, height = 5.6)
gl_asset_bundle(cap_c1, path = file.path(out_dir, "c1_oncoprint_landscape.gloss"))

# --- Crystal 2: 240-Gene Rasterized ComplexHeatmap (use_raster = TRUE) ---
c2_src <- file.path(src_dir, "fig1b_bulk240_raster.R")
writeLines(c(
  "# Fig 1B: 240-Gene Bulk Transcriptomic Rasterized Heatmap (use_raster = TRUE)",
  "ht_240 <- Heatmap(mat_240, name = 'Z_score', use_raster = TRUE, raster_quality = 2, top_annotation = ha_top)"
), c2_src)

build_raster_hm <- function(c_df, title_str) {
  n_pat <- nrow(c_df)
  g_names <- sprintf("IMM_G%03d", 1:240)
  g_names[c(14, 15, 16, 180, 181, 182)] <- c("SPP1", "TREM2", "MMP9", "IFNG", "PRF1", "CXCL9")
  mat <- matrix(rnorm(240 * n_pat, 0, 0.85), nrow = 240, ncol = n_pat, dimnames = list(g_names, c_df$patient_id))
  is_nr <- c_df$response == "NonResponder"
  mat[1:90, is_nr] <- mat[1:90, is_nr] + 1.15
  mat[1:90, !is_nr] <- mat[1:90, !is_nr] - 0.75
  mat[151:240, !is_nr] <- mat[151:240, !is_nr] + 1.10
  mat[151:240, is_nr] <- mat[151:240, is_nr] - 0.80
  mat["SPP1", "HCC_P19"] <- 3.42
  mat["TREM2", "HCC_P19"] <- 2.84
  mat["CXCL9", "HCC_P19"] <- -1.86
  mat["IFNG", "HCC_P19"] <- -1.54
  if ("HCC_V06" %in% colnames(mat)) {
    mat["SPP1", "HCC_V06"] <- 2.98
    mat["CXCL9", "HCC_V06"] <- -1.52
  }

  ha <- HeatmapAnnotation(
    Response = c_df$response,
    Batch = c_df$ffpe_batch,
    col = list(
      Response = c("Responder" = "#2563EB", "NonResponder" = "#EA580C"),
      Batch = c("Batch_1" = "#94A3B8", "Batch_2" = "#0D9488", "Batch_3" = "#6366F1", "Batch_4" = "#F59E0B", "Batch_Val_2026" = "#EC4899")
    )
  )
  ra <- rowAnnotation(
    KeyGenes = anno_mark(
      at = c(14, 15, 16, 180, 181, 182),
      labels = c("SPP1", "TREM2", "MMP9", "IFNG", "PRF1", "CXCL9"),
      labels_gp = gpar(fontsize = 8.5, fontface = "bold.italic")
    )
  )
  Heatmap(
    mat,
    name = "Z_score",
    col = colorRamp2(c(-2.5, 0, 2.5), c("#2166AC", "#F8FAFC", "#B2182B")),
    top_annotation = ha,
    right_annotation = ra,
    use_raster = TRUE,
    raster_quality = 2,
    show_row_names = FALSE,
    show_column_names = TRUE,
    column_names_gp = gpar(fontsize = 6.2),
    column_split = c_df$response,
    column_title = title_str
  )
}

ht_240 <- build_raster_hm(clin_df, "240-Gene Tumor Microenvironment Atlas (use_raster = TRUE · n = 48)")
cap_c2 <- gloss(ht_240, sources = c2_src, width = 9.4, height = 5.6)
gl_asset_bundle(cap_c2, path = file.path(out_dir, "c2_bulk240_raster_heatmap.gloss"))

# --- Crystal 3: ggbreak Broken-Axis Plot (catches HCC_P37 hidden inside [90, 360] break gap!) ---
c3_src <- file.path(src_dir, "fig2d_afp_ggbreak.R")
writeLines(c(
  "# Fig 2D: Serum AFP vs TMB with ggbreak::scale_y_break(c(90, 360))",
  "# WARNING: Patient HCC_P37 (AFP = 214.5 ng/mL) falls inside the [90, 360] cut interval!"
), c3_src)

p_brk <- ggplot(clin_df, aes(x = tmb_mut_mb, y = afp_ng_ml, color = response)) +
  geom_point(size = 2.6, alpha = 0.9) +
  scale_color_manual(values = c("Responder" = "#2563EB", "NonResponder" = "#DC2626"), name = "Clinical Response") +
  scale_y_continuous(limits = c(0, 650)) +
  ggbreak::scale_y_break(c(90, 360), scales = 0.45) +
  labs(
    title = "Baseline TMB vs Serum AFP (Broken Axis + Hard ylim(0, 650))",
    x = "Tumor Mutational Burden (mut/Mb)",
    y = "Serum AFP (ng/mL)"
  ) +
  theme_bw(base_size = 10)
cap_c3 <- gloss(p_brk, sources = c3_src, width = 7.8, height = 5.2, entities = c(subject = "patient_id"))
gl_asset_bundle(cap_c3, path = file.path(out_dir, "c3_afp_ggbreak.gloss"))

# --- Crystal 4: Vertically Stacked Dual Heatmap (T_cell %v% Myeloid) + Collaborator pheatmap ---
c4_src <- file.path(src_dir, "fig1c_tcell_myeloid_vert.R")
writeLines(c(
  "# Fig 1C: Vertically Stacked T_cell %v% Myeloid Signature Heatmaps",
  "ht_stack <- ht_tcell %v% ht_myeloid"
), c4_src)

tc_genes <- c("CXCL9", "CXCL10", "IFNG", "CD8A", "GZMB", "PRF1", "PDCD1", "LAG3")
my_genes <- c("SPP1", "TREM2", "MARCO", "CD163", "MMP9", "VEGFA", "TGFB1", "IL10")
mat_tc <- matrix(rnorm(8 * 48, 0, 0.7), nrow = 8, ncol = 48, dimnames = list(tc_genes, pids))
mat_my <- matrix(rnorm(8 * 48, 0, 0.7), nrow = 8, ncol = 48, dimnames = list(my_genes, pids))
mat_tc[, clin_df$response == "Responder"] <- mat_tc[, clin_df$response == "Responder"] + 1.05
mat_tc[, clin_df$response == "NonResponder"] <- mat_tc[, clin_df$response == "NonResponder"] - 0.85
mat_my[, clin_df$response == "NonResponder"] <- mat_my[, clin_df$response == "NonResponder"] + 1.15
mat_my[, clin_df$response == "Responder"] <- mat_my[, clin_df$response == "Responder"] - 0.75
mat_tc["CXCL9", "HCC_P19"] <- -1.86
mat_tc["PDCD1", "HCC_P19"] <- 1.42
mat_my["SPP1", "HCC_P19"] <- 3.42
mat_my["TREM2", "HCC_P19"] <- 2.84

ha_clin <- HeatmapAnnotation(
  TMB = anno_barplot(clin_df$tmb_mut_mb, gp = gpar(fill = "#0F172A", col = NA), height = unit(0.9, "cm")),
  Response = clin_df$response,
  FFPE_Batch = clin_df$ffpe_batch,
  col = list(
    Response = c("Responder" = "#2563EB", "NonResponder" = "#EA580C"),
    FFPE_Batch = c("Batch_1" = "#94A3B8", "Batch_2" = "#0D9488", "Batch_3" = "#6366F1", "Batch_4" = "#F59E0B")
  )
)
col_fn <- colorRamp2(c(-2.5, 0, 2.5), c("#1D4ED8", "#FFFFFF", "#B91C1C"))
ht_tc <- Heatmap(mat_tc, name = "T_cell_Z", col = col_fn, top_annotation = ha_clin, row_title = "CD8 Effector Module", show_column_names = FALSE, row_names_gp = gpar(fontsize = 8.5, fontface = "italic"), column_title = "Stacked T-Cell vs Macro-SPP1 Polarity Modules (T-cell %v% Myeloid)")
ht_my <- Heatmap(mat_my, name = "Myeloid_Z", col = col_fn, row_title = "Macro_SPP1 Module", show_column_names = TRUE, column_names_gp = gpar(fontsize = 6.5), row_names_gp = gpar(fontsize = 8.5, fontface = "italic"))
cap_c4 <- gloss(ht_tc %v% ht_my, sources = c4_src, width = 9.4, height = 5.8)
gl_asset_bundle(cap_c4, path = file.path(out_dir, "c4_tcell_myeloid_vert.gloss"))

# Collaborator Chen's native pheatmap (zero script rewrite!)
c4b_src <- file.path(src_dir, "figS2_chen_pheatmap.R")
writeLines(c(
  "# Fig S2: Wet-lab collaborator's native pheatmap (captured directly without rewriting to ComplexHeatmap)",
  "ph <- pheatmap(imm_infil_mat, annotation_col = anno_ph, silent = TRUE)"
), c4b_src)
imm_mat <- rbind(mat_tc[1:5, 1:24], mat_my[1:5, 1:24])
# Make sure HCC_P19 is inside the 24-patient wet-lab flow cytometry subset
colnames(imm_mat)[19] <- "HCC_P19"
anno_ph <- data.frame(Response = clin_df[colnames(imm_mat), "response"], Batch = clin_df[colnames(imm_mat), "ffpe_batch"], row.names = colnames(imm_mat))
ph_obj <- pheatmap::pheatmap(imm_mat, annotation_col = anno_ph, main = "Wet-Lab Flow & IHC Immune Infiltration (Native pheatmap)", fontsize = 8.5, silent = TRUE)
cap_c4b <- gloss(ph_obj, sources = c4b_src, width = 8.4, height = 5.4)
gl_asset_bundle(cap_c4b, path = file.path(out_dir, "c4b_chen_pheatmap.gloss"))

# --- Crystal 5: circlize::chordDiagram via native expression block gloss({ ... }) ---
c5_src <- file.path(src_dir, "fig4c_cellchat_chord.R")
writeLines(c(
  "# Fig 4C: Single-Cell Ligand-Receptor Communication Chord Diagram (600-cell scRNA atlas)",
  "cap_c5 <- gloss({ circlize::chordDiagram(comm_mat, grid.col = cell_cols, transparency = 0.28) })"
), c5_src)
comm_mat <- matrix(
  c(0, 42, 31, 18, 8,
    12, 0, 14, 9,  6,
    9,  15, 0, 22, 11,
    7,  8,  19, 0, 27,
    5,  6,  12, 24, 0),
  nrow = 5, byrow = TRUE,
  dimnames = list(
    c("Macro_SPP1", "CD8_Tex", "CAF_FAP", "Endo_PLVAP", "CD8_CXCL13"),
    c("Macro_SPP1", "CD8_Tex", "CAF_FAP", "Endo_PLVAP", "CD8_CXCL13")
  )
)
cell_cols <- c("Macro_SPP1" = "#DC2626", "CD8_Tex" = "#7C3AED", "CAF_FAP" = "#D97706", "Endo_PLVAP" = "#059669", "CD8_CXCL13" = "#2563EB")
cap_c5 <- gloss({
  circlize::circos.clear()
  par(mar = c(0.8, 0.8, 2.4, 0.8))
  circlize::chordDiagram(comm_mat, grid.col = cell_cols, transparency = 0.24, directional = 1)
  title("CellChat Signaling: Macro-SPP1 -> CD8-Tex Exclusion Axis", cex.main = 1.08)
  circlize::circos.clear()
}, sources = c5_src, width = 7.6, height = 6.2)
gl_asset_bundle(cap_c5, path = file.path(out_dir, "c5_cellchat_chord.gloss"))

# --- Crystal 6: survminer::ggsurvplot KM Curve (cohort_n = 48 vs timepoint rows, protects '+' censored marks) ---
c6_src <- file.path(src_dir, "fig6a_km_os.R")
writeLines(c(
  "# Fig 6A: Overall Survival Kaplan-Meier by Response / SPP1:CXCL9 Polarity (n = 48 patients)",
  "fit <- survfit(Surv(os_months, os_event) ~ response, data = surv_df)",
  "p_km <- ggsurvplot(fit, data = surv_df, risk.table = TRUE, pval = TRUE)"
), c6_src)
surv_df <- data.frame(
  patient_id = pids,
  response = clin_df$response,
  os_months = round(ifelse(clin_df$response == "Responder", runif(48, 11, 34), runif(48, 2.1, 19)), 1),
  os_event = ifelse(clin_df$response == "Responder", rbinom(48, 1, 0.28), rbinom(48, 1, 0.76)),
  stringsAsFactors = FALSE
)
surv_df$os_months[surv_df$patient_id == "HCC_P19"] <- 3.8
surv_df$os_event[surv_df$patient_id == "HCC_P19"] <- 1
fit_km <- survival::survfit(survival::Surv(os_months, os_event) ~ response, data = surv_df)
km_obj <- survminer::ggsurvplot(
  fit_km,
  data = surv_df,
  pval = TRUE,
  risk.table = FALSE,
  palette = c("#EA580C", "#2563EB"),
  title = "HCC Anti-PD-1 Overall Survival (n = 48)",
  xlab = "Months from First Anti-PD-1 Infusion",
  ylab = "Overall Survival Probability"
)
km_plot <- km_obj$plot +
  labs(subtitle = "Censored '+' marks locked · Anti-PD-1 responder vs non-responder") +
  theme(
    plot.title = element_text(size = 11.5, face = "bold"),
    plot.subtitle = element_text(size = 8.8, color = "#475569")
  )
cap_c6 <- gloss(km_plot, sources = c6_src, width = 8.0, height = 5.3)
gl_asset_bundle(cap_c6, path = file.path(out_dir, "c6_km_survival.gloss"))

# --- Crystal 7: Day 12 Validation Expansion v2 (+8 new patients -> n = 56) ---
v_pids <- sprintf("HCC_V%02d", 1:8)
v_df <- data.frame(
  patient_id = v_pids,
  response = c("Responder", "NonResponder", "NonResponder", "Responder", "NonResponder", "NonResponder", "Responder", "NonResponder"),
  stage = rep(c("BCLC_B", "BCLC_C"), 4),
  tmb_mut_mb = c(9.4, 3.8, 4.5, 10.1, 3.2, 13.9, 8.7, 4.9),
  afp_ng_ml = c(32.0, 74.0, 51.0, 29.0, 82.0, 68.5, 44.0, 390.0),
  ffpe_batch = rep("Batch_Val_2026", 8),
  rin = c(7.9, 7.6, 8.0, 8.1, 7.5, 7.9, 8.2, 7.7),
  macro_spp1_pct = c(8.8, 23.5, 21.0, 10.2, 24.8, 32.6, 9.1, 20.4),
  stringsAsFactors = FALSE
)
clin_v2 <- rbind(clin_df, v_df)
rownames(clin_v2) <- clin_v2$patient_id
ht_240_v2 <- build_raster_hm(clin_v2, "240-Gene Tumor Microenvironment Atlas (v2 Expanded · n = 56)")
cap_c7 <- gloss(ht_240_v2, sources = c2_src, width = 9.8, height = 5.6, parent = cap_c2)
gl_asset_bundle(cap_c7, path = file.path(out_dir, "c2_bulk240_raster_heatmap_v2.gloss"))

cat("Built 7 HCC multi-omics crystals cleanly!\n")
'''


HCC_LENS_HTML = """
<style>
  .box { background: var(--subtle); border: 1px solid var(--border); border-radius: 8px; padding: 10px; margin-bottom: 8px; }
  .ttl { display: flex; justify-content: space-between; align-items: center; font-weight: 700; font-size: 12px; margin-bottom: 6px; }
  .tag { font-size: 10px; padding: 2px 6px; border-radius: 99px; font-weight: 600; }
  .t-ok { background: rgba(13,104,76,0.12); color: var(--green); }
  .t-no { background: rgba(166,30,42,0.12); color: var(--red); }
  .t-un { background: rgba(146,76,8,0.14); color: var(--amber); }
  table { width: 100%; border-collapse: collapse; font-size: 11px; }
  th, td { text-align: left; padding: 4px 5px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); }
  .btn-sm { cursor: pointer; border: 1px solid var(--border); background: var(--bg); border-radius: 5px; padding: 3px 7px; font-size: 11px; margin: 2px 3px 2px 0; }
  .btn-sm:hover { border-color: var(--accent); color: var(--accent); }
</style>
<div class="box">
  <div class="ttl">
    <span>异常病例 HCC_P19 跨 7 图证据穿透卡</span>
    <span class="tag t-ok">TMB 14.6 · 原发耐药</span>
  </div>
  <table>
    <thead><tr><th>组学模态</th><th>HCC_P19 观测值</th><th>响应组基线</th></tr></thead>
    <tbody>
      <tr><td><b>WES OncoPrint</b></td><td>TP53/ARID1A 突变 · B2M/JAK1 完好</td><td>排除抗原呈递缺失</td></tr>
      <tr><td><b>Bulk 240 光栅热图</b></td><td><b>SPP1 +3.42 / CXCL9 -1.86</b></td><td>SPP1 -0.75 / CXCL9 +1.10</td></tr>
      <tr><td><b>单细胞 & 弦图</b></td><td><b>Macro_SPP1 占 34.2%</b> → 排斥 CD8</td><td>中位数 9.5%</td></tr>
      <tr><td><b>FFPE 质控 (Batch_2)</b></td><td>RIN = 7.8 (同批 7/11 患者响应)</td><td><span class="tag t-no">证伪降解假说</span></td></tr>
    </tbody>
  </table>
</div>
<div class="box">
  <div class="ttl">
    <span>跨图实体聚光灯联动 (window.gloss)</span>
    <span class="tag t-un">空间邻近: UNMEASURED</span>
  </div>
  <div>
    <button class="btn-sm" onclick="gloss.selectEntities(['HCC_P19'])">锁定患者 HCC_P19</button>
    <button class="btn-sm" onclick="gloss.selectEntities(['SPP1','CXCL9'])">SPP1 / CXCL9 极性对</button>
    <button class="btn-sm" onclick="gloss.selectEntities(['Macro_SPP1','CD8_Tex'])">Macro_SPP1 通讯轴</button>
    <button class="btn-sm" onclick="gloss.clearSelection()">清除高亮</button>
  </div>
</div>
"""


def main() -> None:
    skip_r = "--skip-r" in sys.argv
    if not skip_r:
        if OUT_DIR.exists():
            shutil.rmtree(OUT_DIR)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        r_script = OUT_DIR / "_build_hcc.R"
        r_script.write_text(R_BUILD_SCRIPT, encoding="utf-8")
        subprocess.run(["Rscript", str(r_script), str(OUT_DIR)], check=True)

    c1 = OUT_DIR / "c1_oncoprint_landscape.gloss"
    c2 = OUT_DIR / "c2_bulk240_raster_heatmap.gloss"
    c3 = OUT_DIR / "c3_afp_ggbreak.gloss"
    c4 = OUT_DIR / "c4_tcell_myeloid_vert.gloss"
    c4b = OUT_DIR / "c4b_chen_pheatmap.gloss"
    c5 = OUT_DIR / "c5_cellchat_chord.gloss"
    c6 = OUT_DIR / "c6_km_survival.gloss"
    c7 = OUT_DIR / "c2_bulk240_raster_heatmap_v2.gloss"

    # 1. Reviewer #1: Compile Cancer Cell double-column colorblind-safe views across ecosystems
    v1_cb = compile_view(c1, view_id="cc_double_cb", profile="nature-double", operations=[{"op": "remap_palette", "palette": "okabe-ito"}])
    v4b_cb = compile_view(c4b, view_id="cc_double_cb", profile="colorblind-safe")
    v6_cb = compile_view(c6, view_id="cc_double_cb", profile="nature-double", operations=[{"op": "remap_palette", "palette": "okabe-ito"}])
    assert v1_cb["gate_status"] == "PASS", v1_cb
    assert v6_cb["gate_status"] == "PASS", v6_cb

    # 2. Reviewer #2: Analytical focus_locate & spotlight on 240-gene rasterized heatmap & circlize chord diagram!
    loc_raster = focus_locate(c2, entities=["HCC_P19", "SPP1", "CXCL9"])
    assert loc_raster["gate_status"] == "PASS", loc_raster
    v2_spot = compile_view(
        c2,
        view_id="reviewer2_spotlight",
        operations=[{"op": "spotlight_entities", "entities": ["HCC_P19", "SPP1", "CXCL9"]}],
    )
    assert v2_spot["gate_status"] == "PASS", v2_spot

    loc_chord = focus_locate(c5, entities=["Macro_SPP1", "CD8_Tex"])
    assert loc_chord["gate_status"] == "PASS", loc_chord

    # 3. Reviewer #3: 4-Gate Integrity Audit (ggbreak catches hidden HCC_P37; survminer verifies cohort_n = 48!)
    aud_brk = audit_bundle(c3)
    aud_km = audit_bundle(c6, claims=[{"id": "c_km_48", "table": "raw", "op": "nrow", "expected": 48}])

    # 4. Collaborator Chen's spatial comment #1 on stacked dual heatmap + Epistemic Reverification + Project Lens
    c_chen = add_comment(
        c4,
        body="陈师姐：HCC_P19 是 Batch_2 的 FFPE 蜡块，我记得当时那批提取有样本怀疑降解——会不会是 FFPE 批次降解导致 CXCL9 测不到、显得 SPP1 假性升高？",
        author="陈师姐 (湿实验合作)",
        anchor={
            "kind": "entities",
            "point_pt": [310.0, 210.0],
            "entities": ["HCC_P19", "SPP1", "CXCL9"],
            "label": "HCC_P19 · Macro_SPP1 高亮格",
        },
    )

    ev_qc = add_evidence(
        c4,
        domain="local_field",
        category="pathology_qc",
        title="病理科 FFPE RNA 提取 RIN 质控台账 (48 例全队列)",
        claim_summary="HCC_P19 RIN = 7.8 (高于全队列中位数 7.6)，同属 Batch_2 的 11 例同行患者中 7 例达临床缓解。",
        source_uri="lab_notes/ffpe_rin_qc.csv",
        anchors={"entity_ids": ["HCC_P19"]},
    )
    ev_sci = add_evidence(
        c4,
        domain="public_world",
        category="literature",
        title="Bill et al., Science 2023 — CXCL9:SPP1 macrophage polarity identifies tumor immune control",
        claim_summary="巨噬细胞 SPP1 与 CXCL9 呈互斥极性轴，决定抗 PD-1 微环境是免疫排斥还是效应浸润。",
        source_uri="https://doi.org/10.1126/science.ade2292",
        anchors={"entity_ids": ["SPP1", "CXCL9"]},
    )

    h_rin = upsert_hypothesis(
        c4,
        hypothesis_id="HYP-FFPE-BATCH-RIN",
        statement="HCC_P19 低 CXCL9 与原发耐药源于 Batch_2 FFPE 批次降解。",
        supporting_evidence_ids=[ev_qc["evidence"]["evidence_id"]],
        check_spec={
            "method": "batch_confounder_check",
            "table_id": "anno_top_T_cell_Z",
            "focus_entities": ["HCC_P19", "HCC_P24", "HCC_P28", "HCC_P31", "HCC_P35", "HCC_P40"],
            "confounder_column": "FFPE_Batch",
            "suspected_value": "Batch_2",
        },
    )
    h_axis = upsert_hypothesis(
        c4,
        hypothesis_id="HYP-SPP1-CXCL9-AXIS",
        statement="高 TMB 患者 HCC_P19 的原发耐药由 Macro_SPP1 扩增及 SPP1↑/CXCL9↓ 极性翻转驱动。",
        supporting_evidence_ids=[ev_qc["evidence"]["evidence_id"], ev_sci["evidence"]["evidence_id"]],
        check_spec={
            "method": "matrix_feature_compare",
            "table_id": "matrix_Myeloid_Z",
            "feature_row": "SPP1",
            "focus_entities": ["HCC_P19"],
        },
    )
    h_spatial = upsert_hypothesis(
        c4,
        hypothesis_id="HYP-SPATIAL-BARRIER",
        statement="Macro_SPP1 在肿瘤巢边缘形成 <20 μm 物理阻隔带阻断 CD8 T 细胞穿入。",
        supporting_evidence_ids=[ev_sci["evidence"]["evidence_id"]],
        check_spec={
            "method": "compare_groups",
            "table_id": "matrix_Myeloid_Z",
            "focus_entities": ["HCC_P19"],
            "metric_column": "codex_min_distance_um",
        },
    )

    record_decision(
        c4,
        target_id="HYP-FFPE-BATCH-RIN",
        disposition="ruled_out",
        rationale="Batch_2 无共分离且 HCC_P19 RIN=7.8，正式排除样本降解假说并保留阴性记录供审稿人复核。",
        reviewer="林博士",
    )
    record_decision(
        c4,
        target_id="HYP-SPP1-CXCL9-AXIS",
        disposition="accepted",
        rationale="跨 7 图实证抗原呈递完好但 SPP1/CXCL9 显著翻转，作为回复 Reviewer #2 的核心机制结论。",
        reviewer="林博士",
    )

    put_artifact(
        OUT_DIR,
        artifact_id="hcc-p19-cross-figure-lens",
        kind="widget",
        slot="dock",
        title="HCC_P19 跨组学耐药证据穿透卡",
        summary="汇总 WES、240 基因光栅热图、单细胞弦图与 FFPE 批次证伪状态，支持一键联动高亮。",
        content=HCC_LENS_HTML,
        mime_type="text/html",
        tags=["multi-omics", "HCC_P19", "revision"],
    )

    reply_comment(
        c4,
        comment_id=c_chen["comment"]["comment_id"],
        body="已跨全队列质控账本证伪批次降解 (HYP-FFPE-BATCH-RIN: REFUTES)：HCC_P19 的 RIN = 7.8，且同属 Batch_2 的同行患者多数获得临床缓解；OncoPrint 同时确认 B2M/JAK1 完好，实锤为 Macro_SPP1 (34.2%) 驱动的 SPP1↑/CXCL9↓ 极性排斥。已在右栏挂载跨图穿透卡。",
        author="AI Agent",
        resolve=True,
        linked_artifacts=["hcc-p19-cross-figure-lens"],
    )

    # 5. Reviewer #4: Replay v1 spotlight view onto expanded 56-patient v2 raster heatmap!
    rep_v2 = replay_view(v2_spot["spec_path"], c7, view_id="reviewer2_spotlight_v2")
    assert rep_v2["gate_status"] == "PASS", rep_v2

    # 6. Build cross-figure graph + bottom semantic graph drawer + export offline Living Research Unit
    build_project_index(OUT_DIR, write_index=True)
    sg = read_semantic_graph(OUT_DIR)
    put_artifact(
        OUT_DIR,
        artifact_id="hcc-semantic-evidence-drawer",
        kind="widget",
        slot="drawer",
        title="肝癌抗 PD-1 耐药跨图证据网 (HCC_P19 · SPP1/CXCL9 · Macro_SPP1)",
        summary="一键穿透 OncoPrint、240 基因光栅热图、双热图、合作者 pheatmap、弦图、KM 曲线与 56 例 v2 验证集。",
        content=(
            "<div style='display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:4px 2px;'>"
            "<span style='font-weight:700;font-size:12px;color:var(--accent);'>跨图语义证据网 (7 晶核 · 跨角色实体合一)</span>"
            "<button onclick=\"gloss.focusFigure('c1_oncoprint_landscape');gloss.selectEntities(['HCC_P19'])\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>① OncoPrint (132块联动)</button>"
            "<button onclick=\"gloss.focusFigure('c2_bulk240_raster_heatmap');gloss.selectEntities(['HCC_P19','SPP1','CXCL9'])\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>② 240基因光栅热图</button>"
            "<button onclick=\"gloss.focusFigure('c3_afp_ggbreak')\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>③ ggbreak 断轴排雷 (HCC_P37)</button>"
            "<button onclick=\"gloss.focusFigure('c4_tcell_myeloid_vert')\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>④ T_cell %v% Myeloid</button>"
            "<button onclick=\"gloss.focusFigure('c4b_chen_pheatmap')\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>⑤ 合作者 pheatmap</button>"
            "<button onclick=\"gloss.focusFigure('c5_cellchat_chord')\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>⑥ circlize 弦图</button>"
            "<button onclick=\"gloss.focusFigure('c6_km_survival')\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>⑦ KM 生存 (n=48)</button>"
            "<button onclick=\"gloss.focusFigure('c2_bulk240_raster_heatmap_v2')\" style='padding:4px 8px;border:1px solid var(--accent);border-radius:6px;background:var(--bg);color:var(--accent);font-weight:600;cursor:pointer;'>⑧ v2 扩充重放 (n=56)</button>"
            "</div>"
        ),
        mime_type="text/html",
    )
    export_living_unit(c4, project_dir=OUT_DIR, out_html_path=OUT_DIR / "CancerCell_Revision_HCC_Living_Unit.gloss.html")

    summary = {
        "crystals": [p.name for p in sorted(OUT_DIR.glob("*.gloss"))],
        "oncoprint_cb_gate": v1_cb["gate_status"],
        "raster_spotlight_gate": v2_spot["gate_status"],
        "ggbreak_audit_codes": [f["code"] for f in aud_brk.get("findings", [])],
        "km_audit_status": aud_km.get("gate_status"),
        "hypotheses": {
            "rin": h_rin["hypothesis"]["reverification_status"],
            "axis": h_axis["hypothesis"]["reverification_status"],
            "spatial": h_spatial["hypothesis"]["reverification_status"],
        },
        "v2_replay_gate": rep_v2["gate_status"],
        "living_html_bytes": (OUT_DIR / "CancerCell_Revision_HCC_Living_Unit.gloss.html").stat().st_size,
    }
    (OUT_DIR / "story2_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
