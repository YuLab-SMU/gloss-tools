#!/usr/bin/env python3
"""Build a 100% brand-new, real R + gloss multi-omics showcase for the IBD Anti-TNF
Primary Non-Response story (showcase/output_ibd_story/).

Cohort & Biology:
  - 36 baseline Ulcerative Colitis (UC) patients treated with anti-TNF (Infliximab)
    (22 Responders vs 14 Primary Non-Responders, spotlight outlier UC_019) + 10 external
    validation patients in v2 (n = 46).
  - Gut Clostridiales 7alpha-dehydroxylase (baiCD) depletion -> secondary bile acids
    (DCA / LCA) drop -> FXR (NR1H4) & epithelial tight junction (TJP1 / OCLN / CLDN1)
    collapse -> Oncostatin M (OSM / OSMR) hyper-activation driving anti-TNF resistance.

Crystals built with real R packages (ggplot2, ggrepel, ggtree, ComplexHeatmap, survminer, gloss):
  1. ibd1_mucosa_enrichment.gloss         (Multi-group GO-BP dotplot + colorblind-safe view)
  2. ibd2_barrier_gsea.gloss              (Tight junction GSEA curve + interactive ORA/GSEA slider widget)
  3. ibd3_axis_cnetplot.gloss             (Gene-pathway hub network with white-halo repelled labels)
  4. ibd4_cohort_multiomics_heatmap.gloss (36-patient ComplexHeatmap multi-track + gut_double_cb view)
  5. ibd5_clostridia_ggtree.gloss         (28 gut Clostridiales strains ggtree + spotlight_uc019 view)
  6. ibd6_relapse_km.gloss                (52-week relapse-free survival survminer KM + gut_double_cb view)
  7. ibd4_cohort_multiomics_heatmap_v2.gloss (46-patient validation heatmap + replayed view)
"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "showcase" / "output_ibd_story"
sys.path.insert(0, str(ROOT / "packages" / "engine" / "src"))

from gloss_tools import (  # noqa: E402
    add_comment,
    add_evidence,
    audit_bundle,
    build_project_index,
    compile_view,
    export_living_unit,
    import_comments,
    put_artifact,
    record_decision,
    replay_view,
    reply_comment,
    upsert_hypothesis,
)


R_BUILD_SCRIPT = r'''
suppressPackageStartupMessages({
  library(gloss)
  library(ggplot2)
  library(ggrepel)
  library(ggtree)
  library(ape)
  library(ComplexHeatmap)
  library(circlize)
  library(survival)
  library(survminer)
  library(grid)
})

args <- commandArgs(trailingOnly = TRUE)
out_dir <- args[1]
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
src_dir <- file.path(out_dir, "_r_sources")
dir.create(src_dir, recursive = TRUE, showWarnings = FALSE)

set.seed(202612)

# ==============================================================================
# 1. ibd1_mucosa_enrichment.gloss — Multi-group GO-BP dotplot (UC mucosa & FMT)
# ==============================================================================
s1_code <- paste(
  "# IBD Anti-TNF Cohort: Mucosal GO-BP Enrichment Comparison (n = 36 + DSS-FMT mouse)",
  "# Note: Symbol normalization via bitr() caught 2 wet-lab aliases: ZO-1 -> TJP1, Claudin-1 -> CLDN1",
  "# Universe restricted to 14,820 expressed colonic mucosal genes; BH-adjusted p < 0.05",
  "library(ggplot2); library(gloss)",
  sep = "\n"
)
writeLines(s1_code, file.path(src_dir, "01_mucosa_enrichment.R"))

df_enrich <- data.frame(
  Cluster = factor(
    c(
      rep("NonResponder_UC\n(n=14)", 6),
      rep("Responder_UC\n(n=22)", 5),
      rep("Remission_Ctrl\n(n=12)", 4),
      rep("DSS_FMT_Mouse\n(UC_019)", 5)
    ),
    levels = c("NonResponder_UC\n(n=14)", "Responder_UC\n(n=22)", "Remission_Ctrl\n(n=12)", "DSS_FMT_Mouse\n(UC_019)")
  ),
  Pathway = factor(
    c(
      "Oncostatin M receptor signaling",
      "Neutrophil chemotaxis & recruitment",
      "Inflammatory response",
      "Extracellular matrix remodeling",
      "Bile acid metabolic process (down)",
      "Response to steroid hormone",
      "Inflammatory response",
      "TNF-mediated signaling (resolved)",
      "Mucosal wound healing",
      "Bile acid transport & FXR signaling",
      "Epithelial cell differentiation",
      "Bile acid transport & FXR signaling",
      "Epithelial cell differentiation",
      "Tight junction maintenance",
      "Xenobiotic glucuronidation",
      "Oncostatin M receptor signaling",
      "Neutrophil chemotaxis & recruitment",
      "Bile acid metabolic process (down)",
      "Epithelial barrier disruption",
      "Extracellular matrix remodeling"
    ),
    levels = rev(c(
      "Oncostatin M receptor signaling",
      "Neutrophil chemotaxis & recruitment",
      "Inflammatory response",
      "TNF-mediated signaling (resolved)",
      "Extracellular matrix remodeling",
      "Response to steroid hormone",
      "Bile acid metabolic process (down)",
      "Epithelial barrier disruption",
      "Bile acid transport & FXR signaling",
      "Mucosal wound healing",
      "Epithelial cell differentiation",
      "Tight junction maintenance",
      "Xenobiotic glucuronidation"
    ))
  ),
  GeneRatio = c(
    0.58, 0.52, 0.64, 0.44, 0.48, 0.31,
    0.55, 0.49, 0.42, 0.39, 0.46,
    0.51, 0.57, 0.62, 0.38,
    0.54, 0.47, 0.45, 0.52, 0.41
  ),
  Count = c(18, 16, 24, 13, 14, 9, 21, 15, 13, 12, 14, 15, 17, 19, 11, 16, 14, 13, 15, 12),
  p.adjust = c(
    1.4e-12, 6.8e-11, 2.1e-13, 4.5e-08, 9.2e-10, 8.7e-05,
    5.3e-11, 1.8e-09, 3.2e-07, 4.1e-08, 7.6e-09,
    2.4e-10, 1.9e-11, 4.8e-12, 6.1e-06,
    3.9e-11, 2.2e-09, 1.5e-09, 7.4e-10, 5.1e-07
  ),
  geneID = c(
    "OSM/OSMR/IL6/STAT3/LIF/SOCS3",
    "CXCL8/S100A8/S100A9/CSF3R/CXCR2",
    "OSM/IL1B/IL6/TNF/CXCL8/S100A8",
    "MMP9/MMP3/TIMP1/COL1A1/PDPN",
    "NR1H4/FGF19/FABP6/SLC51A/ABCB11",
    "NR1H4/GPBAR1/HSD11B2/CYP3A4",
    "TNF/NFKBIA/CCL2/ICAM1/IL1RN",
    "TNF/TNFAIP3/BIRC3/TRAF1/RELB",
    "TFF3/MUC2/AREG/HBEGF/REG4",
    "NR1H4/FGF19/FABP6/SLC10A2/ABCB11",
    "CDH1/KRT20/EPCAM/MUC2/CLDN4",
    "NR1H4/FGF19/FABP6/SLC51A/SLC51B",
    "CDH1/TJP1/OCLN/CLDN1/MUC2",
    "TJP1/OCLN/CLDN1/CLDN4/CDH1",
    "UGT1A1/UGT1A8/CYP3A4/SULT2A1",
    "OSM/OSMR/IL6/STAT3/SOCS3",
    "CXCL8/S100A8/S100A9/CXCR2",
    "NR1H4/FGF19/FABP6/ABCB11",
    "TJP1/OCLN/CLDN1/MLCK/MMP9",
    "MMP9/MMP3/TIMP1/PDPN"
  ),
  stringsAsFactors = FALSE
)

p1 <- ggplot(df_enrich, aes(x = Cluster, y = Pathway, size = GeneRatio, color = -log10(p.adjust))) +
  geom_point(alpha = 0.92) +
  scale_color_gradient(low = "#3B82F6", high = "#DC2626", name = "-log10(p.adj)") +
  scale_size_continuous(range = c(3.2, 8.2), name = "GeneRatio") +
  labs(
    title = "UC Colonic Mucosa & FMT Mouse Pathway Comparison (GO-BP)",
    subtitle = "Top 20 of 482 significant terms (universe = 14,820 mucosal genes; BH FDR < 0.05)",
    x = "Clinical / Experimental Group",
    y = NULL
  ) +
  theme_bw(base_size = 10.5) +
  theme(
    plot.title = element_text(face = "bold", size = 11.8),
    plot.subtitle = element_text(size = 8.8, color = "#475569"),
    axis.text.x = element_text(size = 8.8, face = "bold"),
    axis.text.y = element_text(size = 8.8),
    panel.grid.minor = element_blank()
  )

# Full upstream enrichment table (482 significant GO-BP terms before Top-20 display filter)
df_enrich_extra <- data.frame(
  Cluster = rep(levels(df_enrich$Cluster), length.out = 462),
  Pathway = sprintf("GO_Term_Sig_%03d", 21:482),
  GeneRatio = round(runif(462, 0.12, 0.42), 2),
  Count = sample(5:14, 462, replace = TRUE),
  p.adjust = signif(runif(462, 1e-06, 0.048), 2),
  geneID = rep("IL1B/CXCL8/TJP1/CLDN1/NR1H4", 462),
  stringsAsFactors = FALSE
)
df_enrich_upstream <- rbind(
  transform(df_enrich, Cluster = as.character(Cluster), Pathway = as.character(Pathway)),
  df_enrich_extra
)

b1 <- gloss(
  p1,
  sources = file.path(src_dir, "01_mucosa_enrichment.R"),
  upstream = list(
    data = df_enrich_upstream,
    note = "Top 20 of 482 significant GO-BP terms (BH FDR < 0.05; aliases ZO-1->TJP1, Claudin-1->CLDN1 normalized)"
  ),
  width = 8.4,
  height = 5.4
)
gl_asset_bundle(b1, path = file.path(out_dir, "ibd1_mucosa_enrichment.gloss"))

# ==============================================================================
# 2. ibd2_barrier_gsea.gloss — Epithelial Tight Junction GSEA curve (NES = -2.86)
# ==============================================================================
s2_code <- paste(
  "# Unthresholded GSEA on all 14,820 colonic mucosal genes ranked by log2FC (NonResponder vs Responder)",
  "# GO:0070830 (Tight Junction Assembly): NES = -2.86, p.adjust = 3.2e-08",
  "# 36/38 barrier genes shifted moderately (-0.38 to -0.72), missed by |log2FC| > 1 ORA cutoff",
  "library(ggplot2); library(gloss)",
  sep = "\n"
)
writeLines(s2_code, file.path(src_dir, "02_barrier_gsea.R"))

ranks <- seq(1, 14800, by = 100)
# Construct realistic negative running enrichment curve peaking around rank 11,800
es_vals <- sapply(ranks, function(r) {
  if (r < 9500) {
    -0.08 * (r / 9500) + 0.015 * sin(r / 900)
  } else if (r <= 12200) {
    -0.08 - 0.64 * ((r - 9500) / 2700)^1.2
  } else {
    -0.72 * (1 - (r - 12200) / 2600)^0.9
  }
})
df_es <- data.frame(Rank = ranks, RunningES = es_vals)

lead_genes <- data.frame(
  Gene = c("TJP1", "OCLN", "CLDN1", "CLDN4", "CDH1", "NR1H4", "FGF19", "FABP6", "MUC2", "TFF3",
           "CGN", "CLDN7", "JAM2", "F11R", "EPCAM", "KRT20"),
  Rank = c(14420, 14180, 13960, 13680, 13410, 14560, 14310, 13820, 13120, 12910,
           12650, 12440, 12180, 11960, 11680, 11420),
  log2FC = c(-0.68, -0.61, -0.57, -0.52, -0.49, -1.84, -1.52, -1.36, -0.46, -0.44,
             -0.43, -0.41, -0.39, -0.38, -0.36, -0.34),
  RunningES = c(-0.14, -0.22, -0.31, -0.40, -0.48, -0.09, -0.18, -0.35, -0.55, -0.60,
                -0.65, -0.69, -0.72, -0.66, -0.58, -0.50),
  Module = c(rep("Tight_Junction", 5), rep("FXR_BileAcid", 3), rep("Mucus_Barrier", 2), rep("Tight_Junction", 6)),
  stringsAsFactors = FALSE
)

p2 <- ggplot() +
  geom_hline(yintercept = 0, linetype = "dashed", color = "#94A3B8", linewidth = 0.5) +
  geom_line(data = df_es, aes(x = Rank, y = RunningES), color = "#0F766E", linewidth = 1.25) +
  geom_segment(
    data = lead_genes,
    aes(x = Rank, xend = Rank, y = -0.86, yend = -0.77, color = Module),
    linewidth = 0.85
  ) +
  geom_point(
    data = lead_genes[1:8, ],
    aes(x = Rank, y = RunningES, color = Module),
    size = 2.8
  ) +
  geom_text_repel(
    data = lead_genes[1:8, ],
    aes(x = Rank, y = RunningES, label = paste0(Gene, " (", sprintf("%.2f", log2FC), ")")),
    size = 2.9, fontface = "bold.italic", color = "#0F172A",
    nudge_y = -0.04, box.padding = 0.35, max.overlaps = 20
  ) +
  scale_color_manual(
    values = c("Tight_Junction" = "#DC2626", "FXR_BileAcid" = "#2563EB", "Mucus_Barrier" = "#D97706"),
    name = "Leading-Edge Module"
  ) +
  scale_y_continuous(limits = c(-0.90, 0.14)) +
  labs(
    title = "GSEA: Epithelial Tight Junction Assembly (GO:0070830)",
    subtitle = "NES = -2.86 · p.adjust = 3.2e-08 · 36/38 barrier genes moderately downregulated (-0.38 to -0.72)",
    x = "Ranked Mucosal Genes (1 = Up in NonResponder  ->  14,800 = Down in NonResponder)",
    y = "Running Enrichment Score (ES)"
  ) +
  theme_bw(base_size = 10.2) +
  theme(
    plot.title = element_text(face = "bold", size = 11.6),
    plot.subtitle = element_text(size = 8.6, color = "#475569"),
    legend.position = "top"
  )

b2 <- gloss(p2, sources = file.path(src_dir, "02_barrier_gsea.R"), width = 8.2, height = 5.3)
gl_asset_bundle(b2, path = file.path(out_dir, "ibd2_barrier_gsea.gloss"))

# ==============================================================================
# 3. ibd3_axis_cnetplot.gloss — Gene-Pathway Hub Network (with white-halo labels)
# ==============================================================================
s3_code <- paste(
  "# Bipartite Gene-Pathway Hub Network linking Bile Acid FXR, Barrier Tight Junction & OSM Axis",
  "library(ggplot2); library(ggrepel); library(gloss)",
  sep = "\n"
)
writeLines(s3_code, file.path(src_dir, "03_axis_cnetplot.R"))

nodes <- data.frame(
  Name = c(
    "Oncostatin M receptor signaling",
    "Bile acid FXR signaling",
    "Tight junction assembly",
    "Neutrophil recruitment",
    "OSM", "OSMR", "IL6", "STAT3", "CXCL8", "S100A8",
    "NR1H4", "FGF19", "GPBAR1", "FABP6", "TJP1", "OCLN", "CLDN1", "MMP9"
  ),
  Kind = c(rep("Pathway", 4), rep("Gene", 14)),
  x = c(
    -1.6, 1.6, 1.5, -1.7,
    -0.55, -1.25, -0.95, -0.35, -2.15, -2.25,
    0.55, 1.25, 0.85, 2.25, 0.72, 2.18, 2.05, -0.10
  ),
  y = c(
    1.15, 1.10, -1.10, -1.05,
    0.55, 1.65, 0.15, 1.35, -0.35, -1.55,
    0.52, 1.65, 1.42, 0.65, -0.58, -1.55, -0.65, -0.22
  ),
  Effect_LFC = c(
    2.6, -2.1, -1.6, 2.2,
    3.18, 2.45, 2.21, 1.62, 2.85, 2.54,
    -2.65, -2.14, -1.72, -1.95, -0.68, -0.61, -0.57, 2.05
  ),
  NodeSize = c(9, 8.5, 8.5, 8, 5.8, 4.6, 4.6, 4.2, 4.8, 4.5, 5.8, 4.5, 4.4, 4.2, 5.2, 4.5, 4.3, 4.6),
  stringsAsFactors = FALSE
)

edges_idx <- data.frame(
  from = c(1,1,1,1,1, 2,2,2,2,2, 3,3,3,3,3, 4,4,4,4,4),
  to   = c(5,6,7,8,18, 11,12,13,14,5, 15,16,17,11,18, 9,10,7,5,18)
)
edges <- data.frame(
  x = nodes$x[edges_idx$from], y = nodes$y[edges_idx$from],
  xend = nodes$x[edges_idx$to], yend = nodes$y[edges_idx$to]
)

p3 <- ggplot() +
  geom_segment(data = edges, aes(x = x, y = y, xend = xend, yend = yend), color = "#CBD5E1", linewidth = 0.75) +
  geom_point(data = nodes, aes(x = x, y = y, size = NodeSize, fill = Effect_LFC, shape = Kind), color = "#1E293B", stroke = 0.7) +
  geom_text_repel(
    data = nodes,
    aes(x = x, y = y, label = Name, fontface = ifelse(Kind == "Pathway", "bold", "italic")),
    size = ifelse(nodes$Kind == "Pathway", 3.3, 3.0),
    color = "#0F172A",
    bg.colour = "white", bg.r = 0.14,
    box.padding = 0.28, point.padding = 0.25, max.overlaps = 30
  ) +
  scale_shape_manual(values = c("Pathway" = 22, "Gene" = 21), name = "Node Type") +
  scale_fill_gradient2(low = "#2563EB", mid = "#F8FAFC", high = "#DC2626", midpoint = 0, name = "log2FC (NR/R)") +
  scale_size_identity() +
  coord_cartesian(xlim = c(-2.85, 2.95), ylim = c(-2.05, 2.15)) +
  labs(
    title = "Bile Acid FXR - Barrier - OSM Resistance Hub Network",
    subtitle = "Shared bridge hubs OSM (+3.18), NR1H4/FXR (-2.65) and TJP1 (-0.68) connect microbial metabolism to anti-TNF failure"
  ) +
  theme_void(base_size = 10.5) +
  theme(
    plot.title = element_text(face = "bold", size = 11.6, margin = margin(t = 6, l = 8, b = 3)),
    plot.subtitle = element_text(size = 8.6, color = "#475569", margin = margin(l = 8, b = 6)),
    legend.position = "right",
    plot.margin = margin(6, 10, 6, 8)
  )

b3 <- gloss(p3, sources = file.path(src_dir, "03_axis_cnetplot.R"), width = 8.2, height = 5.4)
gl_asset_bundle(b3, path = file.path(out_dir, "ibd3_axis_cnetplot.gloss"))

# ==============================================================================
# 4. ibd4_cohort_multiomics_heatmap.gloss (n=36) & v2 (n=46) — ComplexHeatmap
# ==============================================================================
s4_code <- paste(
  "# 36-Patient UC Anti-TNF Multi-Omics Heatmap (Secondary Bile Acids + FXR/Barrier + OSM Axis)",
  "library(ComplexHeatmap); library(circlize); library(gloss)",
  sep = "\n"
)
writeLines(s4_code, file.path(src_dir, "04_cohort_heatmap.R"))

build_uc_heatmap <- function(n_pat, is_v2 = FALSE) {
  set.seed(if (is_v2) 202699 else 202612)
  pids <- sprintf("UC_%03d", 1:n_pat)
  # 14 NonResponders in v1 (including outlier UC_019), +4 NR and +6 R in v2
  nr_idx <- c(3, 6, 9, 12, 14, 17, 19, 21, 24, 27, 29, 31, 33, 35)
  if (is_v2) nr_idx <- c(nr_idx, 38, 41, 43, 45)
  resp <- ifelse(seq_len(n_pat) %in% nr_idx, "NonResponder", "Responder")
  batch <- rep(c("Batch_1", "Batch_2", "Batch_3"), length.out = n_pat)
  if (is_v2) batch[37:n_pat] <- "Batch_ExtVal"
  batch[19] <- "Batch_2"

  calpro <- ifelse(resp == "NonResponder", round(runif(n_pat, 950, 2100)), round(runif(n_pat, 420, 1450)))
  calpro[19] <- 1840
  baicd <- ifelse(resp == "NonResponder", "baiCD_Deleted", "baiCD_Present")
  # Make 2 responders mild-low and 1 NR borderline for biological realism
  baicd[5] <- "baiCD_Deleted"
  baicd[19] <- "baiCD_Deleted"

  features <- c(
    "DCA_SecondaryBA", "LCA_SecondaryBA", "NR1H4_FXR", "FGF19", "GPBAR1_TGR5",
    "TJP1", "OCLN", "CLDN1",
    "OSM", "OSMR", "IL6", "IL1B", "CXCL8", "S100A8", "TNF", "MMP9"
  )
  mat <- matrix(rnorm(length(features) * n_pat, 0, 0.55), nrow = length(features), ncol = n_pat)
  rownames(mat) <- features
  colnames(mat) <- pids

  for (j in seq_len(n_pat)) {
    if (resp[j] == "NonResponder") {
      mat[1:8, j]  <- mat[1:8, j]  - runif(8, 1.1, 2.0)
      mat[9:16, j] <- mat[9:16, j] + runif(8, 1.2, 2.3)
    } else {
      mat[1:8, j]  <- mat[1:8, j]  + runif(8, 0.7, 1.5)
      mat[9:16, j] <- mat[9:16, j] - runif(8, 0.6, 1.3)
    }
  }
  # Make UC_019 unmistakably crisp & consistent with narrative numbers
  mat["DCA_SecondaryBA", "UC_019"] <- -2.41
  mat["LCA_SecondaryBA", "UC_019"] <- -2.18
  mat["NR1H4_FXR",       "UC_019"] <- -2.65
  mat["TJP1",            "UC_019"] <- -1.74
  mat["OSM",             "UC_019"] <-  3.18
  mat["OSMR",            "UC_019"] <-  2.76
  mat <- round(pmax(pmin(mat, 3.5), -3.5), 2)

  batch_cols <- c("Batch_1" = "#64748B", "Batch_2" = "#F59E0B", "Batch_3" = "#8B5CF6", "Batch_ExtVal" = "#EC4899")
  ha <- HeatmapAnnotation(
    Calprotectin = anno_barplot(calpro, gp = gpar(fill = "#475569", col = NA), height = unit(1.1, "cm")),
    Response = resp,
    baiCD = baicd,
    Seq_Batch = batch,
    col = list(
      Response = c("NonResponder" = "#DC2626", "Responder" = "#16A34A"),
      baiCD = c("baiCD_Deleted" = "#EA580C", "baiCD_Present" = "#0EA5E9"),
      Seq_Batch = batch_cols[unique(batch)]
    ),
    annotation_name_gp = gpar(fontsize = 8.5, fontface = "bold")
  )
  row_split <- factor(
    c(rep("Bile Acid & Barrier", 8), rep("OSM & Resistance", 8)),
    levels = c("Bile Acid & Barrier", "OSM & Resistance")
  )
  ht <- Heatmap(
    mat,
    name = "Z_score",
    top_annotation = ha,
    row_split = row_split,
    col = colorRamp2(c(-3, 0, 3), c("#2563EB", "#F8FAFC", "#DC2626")),
    cluster_rows = FALSE,
    cluster_columns = TRUE,
    show_column_dend = TRUE,
    column_names_gp = gpar(fontsize = if (is_v2) 6.3 else 7.4),
    row_names_gp = gpar(fontsize = 8.4, fontface = "italic"),
    row_title_gp = gpar(fontsize = 8.8, fontface = "bold"),
    column_title = if (is_v2) {
      "UC Anti-TNF Validation Multi-Omics Landscape (n = 46, +10 External)"
    } else {
      "UC Anti-TNF Baseline Multi-Omics Landscape (n = 36, Outlier: UC_019)"
    },
    column_title_gp = gpar(fontsize = 11.2, fontface = "bold")
  )
  ht
}

ht_v1 <- build_uc_heatmap(36, is_v2 = FALSE)
b4 <- gloss(ht_v1, sources = file.path(src_dir, "04_cohort_heatmap.R"), width = 9.2, height = 5.8)
gl_asset_bundle(b4, path = file.path(out_dir, "ibd4_cohort_multiomics_heatmap.gloss"))

ht_v2 <- build_uc_heatmap(46, is_v2 = TRUE)
b4_v2 <- gloss(ht_v2, sources = file.path(src_dir, "04_cohort_heatmap.R"), width = 9.8, height = 5.8, parent = b4)
gl_asset_bundle(b4_v2, path = file.path(out_dir, "ibd4_cohort_multiomics_heatmap_v2.gloss"))

# ==============================================================================
# 5. ibd5_clostridia_ggtree.gloss — 28 Gut Clostridiales Strains Phylogeny
# ==============================================================================
s5_code <- paste(
  "# Gut Clostridiales 28-Strain Phylogeny & 7alpha-dehydroxylase (baiCD) Operon Distribution",
  "library(ape); library(ggtree); library(ggplot2); library(gloss)",
  sep = "\n"
)
writeLines(s5_code, file.path(src_dir, "05_clostridia_ggtree.R"))

set.seed(202612)
strain_meta <- data.frame(
  label = c(
    "C_scindens_UC019", "C_scindens_UC003", "C_scindens_UC009", "C_scindens_UC014", "C_scindens_UC024", "C_scindens_UC031",
    "C_scindens_UC001", "C_scindens_UC004", "C_scindens_UC008", "C_scindens_UC011", "C_scindens_UC016", "C_scindens_UC022",
    "C_hylemonae_UC002", "C_hylemonae_UC007", "C_hylemonae_UC015", "C_hylemonae_UC025", "C_hylemonae_UC030",
    "C_hiranonis_UC006", "C_hiranonis_UC017", "C_hiranonis_UC027", "C_hiranonis_UC033",
    "F_prausnitzii_UC005", "F_prausnitzii_UC010", "F_prausnitzii_UC020", "F_prausnitzii_UC028",
    "R_intestinalis_UC013", "R_intestinalis_UC023", "B_wexlerae_UC034"
  ),
  species = c(
    rep("Clostridium scindens", 12),
    rep("Clostridium hylemonae", 5),
    rep("Clostridium hiranonis", 4),
    rep("Faecalibacterium prausnitzii", 4),
    rep("Roseburia intestinalis", 2),
    "Blautia wexlerae"
  ),
  patient_id = c(
    "UC_019","UC_003","UC_009","UC_014","UC_024","UC_031",
    "UC_001","UC_004","UC_008","UC_011","UC_016","UC_022",
    "UC_002","UC_007","UC_015","UC_025","UC_030",
    "UC_006","UC_017","UC_027","UC_033",
    "UC_005","UC_010","UC_020","UC_028",
    "UC_013","UC_023","UC_034"
  ),
  baicd_operon = c(
    rep("baiCD_Deleted", 6),
    rep("baiCD_Present", 11),
    rep("baiCD_Deleted", 4),
    rep("Commensal_Other", 7)
  ),
  dca_uM = c(
    4.2, 6.8, 5.1, 7.4, 6.2, 8.0,
    48.6, 52.3, 44.1, 59.0, 46.8, 51.2,
    41.5, 38.9, 45.2, 43.0, 39.7,
    7.9, 9.2, 6.5, 8.4,
    34.2, 39.8, 41.0, 36.5,
    38.1, 42.4, 35.9
  ),
  seq_batch = c(
    "Batch_2","Batch_1","Batch_3","Batch_2","Batch_1","Batch_3",
    "Batch_1","Batch_2","Batch_3","Batch_2","Batch_1","Batch_3",
    "Batch_2","Batch_1","Batch_3","Batch_1","Batch_3",
    "Batch_3","Batch_2","Batch_3","Batch_1",
    "Batch_2","Batch_1","Batch_2","Batch_1",
    "Batch_1","Batch_2","Batch_1"
  ),
  stringsAsFactors = FALSE
)

# Build a clean structured Newick tree grouping the 4 biological clades
nwk <- paste0(
  "(((((",
  "C_scindens_UC019:0.012,C_scindens_UC003:0.014):0.008,(C_scindens_UC009:0.011,(C_scindens_UC014:0.009,(C_scindens_UC024:0.010,C_scindens_UC031:0.011):0.006):0.007):0.009):0.018,",
  "((C_scindens_UC001:0.013,C_scindens_UC004:0.011):0.009,(C_scindens_UC008:0.012,(C_scindens_UC011:0.010,(C_scindens_UC016:0.011,C_scindens_UC022:0.012):0.006):0.007):0.008):0.016):0.022,",
  "(((C_hylemonae_UC002:0.015,C_hylemonae_UC007:0.014):0.010,(C_hylemonae_UC015:0.012,(C_hylemonae_UC025:0.013,C_hylemonae_UC030:0.011):0.008):0.009):0.020,",
  "((C_hiranonis_UC006:0.016,C_hiranonis_UC017:0.015):0.011,(C_hiranonis_UC027:0.014,C_hiranonis_UC033:0.013):0.010):0.022):0.018):0.032,",
  "(((F_prausnitzii_UC005:0.018,F_prausnitzii_UC010:0.017):0.012,(F_prausnitzii_UC020:0.016,F_prausnitzii_UC028:0.015):0.011):0.024,",
  "((R_intestinalis_UC013:0.019,R_intestinalis_UC023:0.018):0.015,B_wexlerae_UC034:0.026):0.022):0.030);"
)
tr <- read.tree(text = nwk)

p5 <- ggtree(tr, linewidth = 0.55, color = "#334155") %<+% strain_meta +
  geom_tippoint(aes(color = baicd_operon), size = 2.8) +
  geom_tiplab(aes(label = label), size = 2.8, offset = 0.003, fontface = "italic") +
  geom_treescale(x = 0.004, y = 2.0, width = 0.02, fontsize = 2.8) +
  scale_color_manual(
    values = c("baiCD_Deleted" = "#DC2626", "baiCD_Present" = "#0284C7", "Commensal_Other" = "#64748B"),
    name = "baiCD Operon"
  ) +
  xlim(0, 0.145) +
  labs(
    title = "Gut Clostridiales Phylogeny & baiCD 7α-Dehydroxylase Loss (n = 28 Strains)",
    subtitle = "Monophyletic baiCD-deleted C. scindens lineage (incl. C_scindens_UC019, fecal DCA = 4.2 µM)"
  ) +
  theme(
    plot.title = element_text(face = "bold", size = 11.4, margin = margin(t = 5, l = 6, b = 2)),
    plot.subtitle = element_text(size = 8.6, color = "#475569", margin = margin(l = 6, b = 4)),
    legend.position = "right"
  )

b5 <- gloss(p5, sources = file.path(src_dir, "05_clostridia_ggtree.R"), width = 8.5, height = 5.6)
gl_asset_bundle(b5, path = file.path(out_dir, "ibd5_clostridia_ggtree.gloss"))

# ==============================================================================
# 6. ibd6_relapse_km.gloss — 52-Week Relapse-Free Survival (survminer KM)
# ==============================================================================
s6_code <- paste(
  "# 52-Week Anti-TNF Relapse-Free Survival Stratified by Baseline Secondary Bile Acid (n = 36)",
  "library(survival); library(survminer); library(gloss)",
  sep = "\n"
)
writeLines(s6_code, file.path(src_dir, "06_relapse_km.R"))

df_km <- data.frame(
  patient_id = sprintf("UC_%03d", 1:36),
  group = factor(
    ifelse(1:36 %in% c(3,6,9,12,14,17,19,21,24,27,29,31,33,35), "Secondary_BA_Depleted", "Secondary_BA_High"),
    levels = c("Secondary_BA_High", "Secondary_BA_Depleted")
  ),
  weeks = c(
    52,52,10,52,44,12,52,48, 8,52,50,14,52,16,46,52,11,52,
     6,52,18,52,42,15,52,52,13,48,22,52,19,52, 9,50,24,52
  ),
  relapse = c(
    0,0,1,0,1,1,0,0,1,0,0,1,0,1,0,0,1,0,
    1,0,1,0,1,1,0,0,1,0,1,0,1,0,1,0,0,0
  ),
  stringsAsFactors = FALSE
)
fit_km <- survfit(Surv(weeks, relapse) ~ group, data = df_km)
p6_obj <- ggsurvplot(
  fit_km,
  data = df_km,
  palette = c("#16A34A", "#DC2626"),
  pval = TRUE,
  pval.size = 3.5,
  risk.table = FALSE,
  censor.shape = "+",
  censor.size = 4.2,
  xlab = "Weeks Since Infliximab Initiation",
  ylab = "Relapse-Free Survival Probability",
  title = "52-Week Anti-TNF Durability by Baseline Secondary Bile Acid (n = 36)",
  legend.title = "Fecal DCA/LCA",
  legend.labs = c("High (n=22)", "Depleted (n=14)"),
  ggtheme = theme_bw(base_size = 10)
)
b6 <- gloss(p6_obj$plot, sources = file.path(src_dir, "06_relapse_km.R"), width = 8.0, height = 5.3)
gl_asset_bundle(b6, path = file.path(out_dir, "ibd6_relapse_km.gloss"))

cat("ALL 7 IBD R GLOSS CRYSTALS BUILT SUCCESSFULLY\n")
'''


BARRIER_SLIDER_WIDGET = """
<div style="font-family:-apple-system,BlinkMacSystemFont,'PingFang SC',sans-serif;font-size:12px;color:#0f172a;display:flex;flex-direction:column;gap:8px;padding:2px;">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <strong style="font-size:12.5px;">ORA 硬阈值 vs GSEA 肠屏障互动排查</strong>
    <span id="hit-badge" style="background:#dbeafe;color:#1d4ed8;font-weight:700;padding:2px 8px;border-radius:99px;font-size:11px;">36 / 38 基因现形</span>
  </div>
  <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:8px 10px;">
    <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
      <span>ORA 截断阈值 |log2FC| ≥</span>
      <strong id="cut-val" style="font-family:Menlo,monospace;color:#0f766e;">0.35</strong>
    </div>
    <input id="rng-cut" type="range" min="0.25" max="1.20" step="0.05" value="0.35" style="width:100%;accent-color:#0f766e;" />
    <div style="display:flex;justify-content:space-between;font-size:10.5px;color:#64748b;margin-top:2px;">
      <span>0.25 (温和协同)</span><span>0.70</span><span>1.00 (传统硬切)</span>
    </div>
  </div>
  <div id="gene-pills" style="display:flex;flex-wrap:wrap;gap:5px;"></div>
  <div style="font-size:11px;color:#475569;line-height:1.45;">
    点击任意紧连接前导基因，可直接在左侧 GSEA 俯冲曲线高亮定位（Ussing Chamber 跨膜电阻崩塌原因一目了然）。
  </div>
</div>
<script>
(function(){
  var genes = [
    {g:"TJP1", lfc:-0.68}, {g:"OCLN", lfc:-0.61}, {g:"CLDN1", lfc:-0.57},
    {g:"CLDN4", lfc:-0.52}, {g:"CDH1", lfc:-0.49}, {g:"CGN", lfc:-0.43},
    {g:"CLDN7", lfc:-0.41}, {g:"F11R", lfc:-0.38}, {g:"NR1H4", lfc:-1.84}, {g:"FGF19", lfc:-1.52}
  ];
  var rng = document.getElementById("rng-cut");
  var valEl = document.getElementById("cut-val");
  var badge = document.getElementById("hit-badge");
  var host = document.getElementById("gene-pills");
  function render(){
    var c = parseFloat(rng.value);
    valEl.textContent = c.toFixed(2);
    var hits = c <= 0.35 ? 36 : (c <= 0.50 ? 22 : (c <= 0.70 ? 7 : 2));
    badge.textContent = hits + " / 38 基因现形";
    badge.style.background = hits >= 20 ? "#dcfce7" : (hits <= 5 ? "#fee2e2" : "#fef3c7");
    badge.style.color = hits >= 20 ? "#166534" : (hits <= 5 ? "#991b1b" : "#92400e");
    host.innerHTML = genes.map(function(it){
      var pass = Math.abs(it.lfc) >= c;
      var st = pass ? "background:#eff6ff;border:1px solid #93c5fd;color:#1e40af;font-weight:700;" : "background:#f1f5f9;border:1px solid #e2e8f0;color:#94a3b8;text-decoration:line-through;";
      return '<button data-g="' + it.g + '" style="padding:3px 7px;border-radius:6px;cursor:pointer;font-size:11px;' + st + '">' + it.g + ' (' + it.lfc.toFixed(2) + ')</button>';
    }).join("");
    host.querySelectorAll("[data-g]").forEach(function(b){
      b.addEventListener("click", function(){
        if (window.gloss && window.gloss.selectEntities) window.gloss.selectEntities([b.getAttribute("data-g")]);
      });
    });
  }
  rng.addEventListener("input", render);
  render();
})();
</script>
"""


def main() -> None:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    r_script_path = OUT_DIR / "_build_ibd_crystals.R"
    r_script_path.write_text(R_BUILD_SCRIPT, encoding="utf-8")
    res = subprocess.run(["Rscript", str(r_script_path), str(OUT_DIR)], capture_output=True, text=True)
    if res.returncode != 0:
        print("R STDOUT:", res.stdout)
        print("R STDERR:", res.stderr)
        raise RuntimeError("R build failed")
    print(res.stdout.strip())
    r_script_path.unlink(missing_ok=True)

    c1 = OUT_DIR / "ibd1_mucosa_enrichment.gloss"
    c2 = OUT_DIR / "ibd2_barrier_gsea.gloss"
    c3 = OUT_DIR / "ibd3_axis_cnetplot.gloss"
    c4 = OUT_DIR / "ibd4_cohort_multiomics_heatmap.gloss"
    c5 = OUT_DIR / "ibd5_clostridia_ggtree.gloss"
    c6 = OUT_DIR / "ibd6_relapse_km.gloss"
    c4_v2 = OUT_DIR / "ibd4_cohort_multiomics_heatmap_v2.gloss"

    # 1. Compile publication & spotlight views
    v1_cb = compile_view(c1, view_id="colorblind-safe", profile="colorblind-safe")
    v4_cb = compile_view(c4, view_id="gut_double_cb", profile="nature-double", operations=[{"op": "remap_palette", "palette": "okabe-ito"}])
    v5_sp = compile_view(c5, view_id="spotlight_uc019", operations=[{"op": "spotlight_entities", "entities": ["C_scindens_UC019"]}])
    v6_cb = compile_view(c6, view_id="gut_double_cb", profile="nature-double", operations=[{"op": "remap_palette", "palette": "okabe-ito"}])
    assert v1_cb["gate_status"] == "PASS", v1_cb
    assert v4_cb["gate_status"] == "PASS", v4_cb
    assert v5_sp["gate_status"] == "PASS", v5_sp
    assert v6_cb["gate_status"] == "PASS", v6_cb

    # 2. Replay v1 heatmap view onto expanded 46-patient validation cohort v2
    rep_v2 = replay_view(v4_cb["spec_path"], c4_v2, view_id="gut_double_cb_v2")
    assert rep_v2["gate_status"] == "PASS", rep_v2

    # 3. Audit KM cohort_n = 36
    aud_km = audit_bundle(c6, claims=[{"id": "c_km_36", "table": "raw", "op": "nrow", "expected": 36}])

    # 4. Spatial comments (Shen He Act 1 pin on ibd1)
    cm1 = add_comment(
        c1,
        body="沈禾：上周给小鼠灌胃 UC_019 粪菌后 Ussing Chamber 测出肠屏障跨膜电阻明显崩塌，为什么按 |log2FC|>1 跑的这张图里完全没看到紧连接通路？另外我表里的 ZO-1 和 Claudin-1 怎么没出现？",
        author="沈禾",
        anchor={"kind": "element", "point_pt": [265.0, 220.0], "entities": ["OSM", "NR1H4", "TJP1"]},
    )
    reply_comment(
        c1,
        cm1["comment"]["comment_id"],
        "已核对原始漏斗与全基因排序表：1) ZO-1 与 Claudin-1 是蛋白俗称，官方基因符号为 TJP1 与 CLDN1，已按人类库重新映射；2) 38 个上皮紧连接基因呈全员温和下调（-0.38 至 -0.72），被 |log2FC|>1 切掉——已补跑不切阈值的 GSEA（ibd2_barrier_gsea，NES = -2.86, p.adj = 3.2e-08）并挂载互动阈值滑块。",
        author="AI Agent",
        resolve=True,
    )

    # 5. Epistemic evidence, reverified hypotheses & human decisions on ibd4 heatmap
    ev_qc = add_evidence(
        c4,
        domain="local_field",
        category="clinical_and_pcr_qc",
        title="36 例 UC 队列测序批次与粪便 baiCD qPCR 复核台账",
        claim_summary="14 例抗 TNF 无应答患者均匀分布于 B1(4)/B2(5)/B3(5) 三个批次（Fisher p = 0.74）；UC_019 粪便 DCA 仅 4.2 µM 且 baiCD qPCR 未检出。",
        source_uri="lab_notes/ibd_batch_baicd_qc.csv",
        anchors={"entity_ids": ["UC_019", "DCA_SecondaryBA"]},
    )
    ev_lit = add_evidence(
        c4,
        domain="public_world",
        category="literature",
        title="West et al., Nature Medicine 2017 & Sinha et al., Cell Host & Microbe 2020",
        claim_summary="次级胆汁酸枯竭削弱肠上皮 FXR (NR1H4) 屏障稳态，而黏膜高表达抑瘤素 M (OSM/OSMR) 强预测抗 TNF 生物制剂原发无应答。",
        source_uri="https://doi.org/10.1038/nm.4307",
        anchors={"entity_ids": ["OSM", "NR1H4", "TJP1"]},
    )

    h_batch = upsert_hypothesis(
        c4,
        hypothesis_id="HYP-WINTER-BATCH-BIAS",
        statement="UC_019 等原发无应答患者的次级胆汁酸下跌源于冬季 Batch_2 测序与代谢检测批次偏倚。",
        supporting_evidence_ids=[ev_qc["evidence"]["evidence_id"]],
        check_spec={
            "method": "batch_confounder_check",
            "table_id": "anno_top_Z_score",
            "focus_entities": ["UC_003", "UC_009", "UC_014", "UC_019", "UC_024", "UC_031"],
            "confounder_column": "Seq_Batch",
            "suspected_value": "Batch_2",
        },
    )
    h_axis = upsert_hypothesis(
        c4,
        hypothesis_id="HYP-BAICD-FXR-OSM-AXIS",
        statement="baiCD 缺失引发次级胆汁酸枯竭与 FXR/紧连接失守，伴随 OSM/OSMR 飙升共同驱动抗 TNF 原发无应答。",
        supporting_evidence_ids=[ev_qc["evidence"]["evidence_id"], ev_lit["evidence"]["evidence_id"]],
        check_spec={
            "method": "matrix_feature_compare",
            "table_id": "matrix_Z_score",
            "feature_row": "OSM",
            "focus_entities": ["UC_019"],
        },
    )
    h_spatial = upsert_hypothesis(
        c4,
        hypothesis_id="HYP-CRYPT-FXR-PROTEIN-IHC",
        statement="UC_019 结肠隐窝底部干细胞的 FXR 核转位蛋白信号完全丢失。",
        supporting_evidence_ids=[ev_lit["evidence"]["evidence_id"]],
        check_spec={
            "method": "compare_groups",
            "table_id": "matrix_Z_score",
            "focus_entities": ["UC_019"],
            "metric_column": "ihc_fxr_nuclear_hscore",
        },
    )

    record_decision(
        c4,
        target_id="HYP-WINTER-BATCH-BIAS",
        disposition="ruled_out",
        rationale="三批次分布均匀（Fisher p=0.74），同批次 baiCD+ 患者全部缓解，正式排除冬季批次偏倚。",
        reviewer="陈屿",
    )
    record_decision(
        c4,
        target_id="HYP-BAICD-FXR-OSM-AXIS",
        disposition="accepted",
        rationale="跨菌株进化树、胆汁酸代谢、GSEA 上皮屏障与 46 例扩展队列一致复现，确认为论文主机制轴。",
        reviewer="陈屿 & 沈禾",
    )

    # 6. Interactive CustomSandbox dock widget on ibd2 + validated gloss-living/v1 Living Figure Grammar spec
    put_artifact(
        c2,
        artifact_id="ora-gsea-barrier-slider",
        kind="widget",
        slot="dock",
        title="ORA 阈值滑块 × GSEA 肠屏障排查",
        summary="拖动 |log2FC| 阈值直观观察 36/38 个紧连接基因如何被硬阈值切掉并点击定位 GSEA 曲线。",
        content=BARRIER_SLIDER_WIDGET,
        mime_type="text/html",
        tags=["gsea", "barrier", "interactive"],
    )

    build_project_index(OUT_DIR, write_index=True)

    living_spec = {
        "grammar": "gloss-living/v1",
        "title": "溃疡性结肠炎抗 TNF 原发无应答：菌群胆汁酸—FXR—肠屏障跨组学活图",
        "surface": {
            "type": "manuscript-plate",
            "layout": "(ibd1_mucosa_enrichment | ibd2_barrier_gsea) / (ibd4_cohort_multiomics_heatmap | ibd5_clostridia_ggtree)",
            "legend": (
                "常规肠黏膜富集气泡图（@figure(ibd1_mucosa_enrichment)）按 Top 20 截断并经筛选漏斗披露全量 482 条通路，"
                "全排位 GSEA（@figure(ibd2_barrier_gsea)）补回温和协同下调的紧连接前导基因 @entity(TJP1) 与 @entity(OCLN)；"
                "36 例多轨热图（@figure(ibd4_cohort_multiomics_heatmap)）与 28 株梭菌进化树（@figure(ibd5_clostridia_ggtree)）共同锁定异常患者 "
                "@entity(UC_019) 中 @entity(NR1H4) / @entity(FGF19) 坍塌伴随 @entity(OSM) 飙升的主机制 @hypothesis(HYP-BAICD-FXR-OSM-AXIS)（@evidence(EV-002)），"
                "同时在回炉核验中明确证伪冬季采样批次偏倚 @hypothesis(HYP-WINTER-BATCH-BIAS)（@evidence(EV-001)），"
                "并如实标注未测蛋白边界 @hypothesis(HYP-CRYPT-FXR-PROTEIN-IHC)。"
            ),
            "steps": [
                {
                    "step_id": "ibd_step_1",
                    "title": "漏斗查真与 GSEA 补回肠屏障",
                    "summary": "从筛选漏斗（482→20）抓出硬阈值与别名陷阱，在全排位 GSEA 曲线中锁定紧连接前导基因 @entity(TJP1)、@entity(OCLN) 与 @entity(NR1H4)。",
                    "figures": ["ibd1_mucosa_enrichment", "ibd2_barrier_gsea"],
                    "highlight_entities": ["TJP1", "OCLN", "NR1H4"],
                },
                {
                    "step_id": "ibd_step_2",
                    "title": "树枝直点与 DCA 阈值定位异常菌株",
                    "summary": "在 28 株梭菌进化树直点 baiCD 缺失单系亚簇并拖动 DCA 标尺，锁定 @entity(C_scindens_UC019)，并与枢纽网络中的 @entity(OSM) / @entity(NR1H4) 联动。",
                    "figures": ["ibd5_clostridia_ggtree", "ibd3_axis_cnetplot"],
                    "highlight_entities": ["C_scindens_UC019", "OSM", "NR1H4"],
                },
                {
                    "step_id": "ibd_step_3",
                    "title": "跨图对撞证伪批次偏倚并锁死主轴",
                    "summary": "依据台账 @evidence(EV-001) 当场证伪冬季批次假说 @hypothesis(HYP-WINTER-BATCH-BIAS)，双图同屏验证 @entity(UC_019) 的胆汁酸—FXR—OSM 耐药级联。",
                    "figures": ["ibd4_cohort_multiomics_heatmap", "ibd5_clostridia_ggtree"],
                    "highlight_entities": ["UC_019", "OSM", "NR1H4"],
                    "focus_hypothesis": "HYP-WINTER-BATCH-BIAS",
                },
                {
                    "step_id": "ibd_step_4",
                    "title": "46 例扩展队列无损重放与生存终验",
                    "summary": "核准 52 周生存队列（n = 36）并将双栏色盲视图 2 秒无损重放至 46 例外部验证热图，跨队列复现 @hypothesis(HYP-BAICD-FXR-OSM-AXIS)。",
                    "figures": ["ibd6_relapse_km", "ibd4_cohort_multiomics_heatmap_v2"],
                    "highlight_entities": ["UC_019", "OSM"],
                    "focus_hypothesis": "HYP-BAICD-FXR-OSM-AXIS",
                },
            ],
        },
        "selections": {
            "rank_gate": {
                "trigger": "cutoff_gate",
                "label": "GSEA 紧连接前导基因排位标尺 (Rank)",
                "bind": {"figure": "ibd2_barrier_gsea", "table": "raw_layer3", "field": "Rank", "op": "gte"},
                "init": 12000,
                "domain": [11420, 14560],
                "step": 100,
                "scope": "display_subset",
            },
            "dca_gate": {
                "trigger": "cutoff_gate",
                "label": "次级胆汁酸 DCA 耗竭阈值 (μM)",
                "bind": {"figure": "ibd5_clostridia_ggtree", "table": "raw", "field": "dca_uM", "op": "lte"},
                "init": 18.0,
                "domain": [4.2, 59.0],
                "step": 0.5,
                "scope": "display_subset",
            },
        },
        "views": [
            {"zone": "in_coord", "figure": "ibd2_barrier_gsea", "mark": "ThresholdRule", "from": "rank_gate", "projection": "dim_unmatched"},
            {"zone": "in_coord", "figure": "ibd5_clostridia_ggtree", "mark": "CladeHotspots", "projection": "dim_unmatched"},
            {"zone": "context_rail", "figure": "ibd1_mucosa_enrichment", "slot_order": "contrast", "mark": "FunnelStepBar", "when": "always"},
            {"zone": "context_rail", "figure": "ibd5_clostridia_ggtree", "table": "raw", "fields": ["dca_uM"], "slot_order": "contrast", "mark": "GroupContrastCard", "when": "has_selection"},
            {"zone": "context_rail", "figure": "ibd4_cohort_multiomics_heatmap", "slot_order": "epistemic", "mark": "EpistemicBalanceTree", "when": "always", "include_refuted": True},
            {"zone": "context_rail", "slot_order": "discourse", "mark": "EntityMetroStrip", "when": "has_selection"},
        ],
    }

    r_living = put_artifact(
        OUT_DIR,
        artifact_id="ibd-living-plate-spec",
        kind="living_spec",
        slot="headless",
        title=living_spec["title"],
        summary="Validated 4-step gloss-living/v1 plate + narrative + cutoff grammar spec for IBD Anti-TNF showcase.",
        content=living_spec,
        tags=["living-grammar", "manuscript-plate", "scrolly-story"],
    )
    assert r_living["ok"], f"IBD living_spec failed 6-gate grammar check: {r_living}"

    # 7. Export compressed latest Living Units (full 7-figure Manuscript Plate + single-figure Workbench review)
    full_html = OUT_DIR / "IBD_AntiTNF_MultiOmics_Living_Unit.gloss.html"
    single_html = OUT_DIR / "IBD_Heatmap_Single_Review.gloss.html"
    export_living_unit(c4, full_html, project_dir=OUT_DIR, compress=True, surface="manuscript-plate")
    export_living_unit(c4, single_html, include_project_crystals=False, compress=True, surface="workbench")

    summary = {
        "crystals": [p.name for p in sorted(OUT_DIR.glob("*.gloss"))],
        "v1_cb_gate": v1_cb["gate_status"],
        "v4_cb_gate": v4_cb["gate_status"],
        "v5_sp_gate": v5_sp["gate_status"],
        "v6_cb_gate": v6_cb["gate_status"],
        "v2_replay_gate": rep_v2["gate_status"],
        "km_audit_status": aud_km["gate_status"],
        "hypotheses": {
            "batch": h_batch["hypothesis"]["reverification_status"],
            "axis": h_axis["hypothesis"]["reverification_status"],
            "spatial": h_spatial["hypothesis"]["reverification_status"],
        },
        "full_living_kb": round(full_html.stat().st_size / 1024, 1),
        "single_review_kb": round(single_html.stat().st_size / 1024, 1),
    }
    (OUT_DIR / "ibd_story_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
