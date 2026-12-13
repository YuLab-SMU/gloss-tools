#!/usr/bin/env python3
"""Build real H5N1 phylogenetic `.gloss` Object Space for Story 1 (Lin Che · Nature Communications).

Compiles 5 real R `ggtree` / `ggtreeExtra` / `ggnewscale` / `aplot` `.gloss` crystals via upstream `gloss`,
runs `gloss-tools` view compilation, spatial comments, 4-tier epistemic reverification, bespoke widgets,
cross-version MRCA view replay (24 -> 28 isolates), and exports an offline `.gloss.html` Living Unit.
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
    focus_decode,
    focus_locate,
    load_bundle,
    put_artifact,
    read_semantic_graph,
    record_decision,
    replay_view,
    reply_comment,
    upsert_hypothesis,
)

OUT_DIR = ROOT / "showcase" / "output_h5n1_story"


R_BUILD_SCRIPT = r'''
suppressPackageStartupMessages({
  library(ape)
  library(ggplot2)
  library(ggtree)
  library(ggtreeExtra)
  library(ggnewscale)
  library(aplot)
  library(gloss)
})

args <- commandArgs(trailingOnly = TRUE)
out_dir <- args[[1]]
src_dir <- file.path(out_dir, "_r_sources")
dir.create(src_dir, recursive = TRUE, showWarnings = FALSE)

# 1. Construct realistic 24-isolate H5N1 Clade 2.3.4.4b phylogeny (Newick with branch lengths)
nwk_v1 <- paste0(
  "(((",
  "((('A/human/TX/18/2024':0.0042,'A/cattle/TX/12/2024':0.0028):0.0019,",
  "('A/cattle/KS/14/2024':0.0031,'A/cat/TX/15/2024':0.0035):0.0016):0.0024,",
  "('A/cattle/MI/09/2024':0.0029,'A/cattle/OH/11/2024':0.0032):0.0021):0.0045,",
  "('A/mink/ES/04/2023':0.0058,'A/fox/NL/07/2023':0.0061):0.0038",
  "):0.0072,",
  "(('A/duck/TX/03/2024':0.0045,'A/goose/KS/05/2024':0.0049):0.0032,",
  "('A/gull/MI/02/2024':0.0051,'A/teal/MN/08/2024':0.0048):0.0034):0.0041",
  "):0.0065,",
  "((('A/mallard/NL/11/2023':0.0062,'A/swan/DE/06/2023':0.0059):0.0041,",
  "('A/gull/FR/19/2023':0.0064,'A/tern/UK/14/2023':0.0060):0.0039):0.0052,",
  "((('A/pintail/AK/01/2023':0.0055,'A/wigeon/BC/09/2023':0.0057):0.0036,",
  "('A/scoter/WA/12/2023':0.0053,'A/gadwall/OR/16/2023':0.0058):0.0038):0.0044,",
  "(('A/pelican/CA/21/2023':0.0061,'A/cormorant/MX/04/2024':0.0066):0.0042,",
  "('A/eagle/MT/07/2023':0.0059,'A/hawk/CO/13/2024':0.0054):0.0040):0.0046):0.0049):0.0055);"
)
tr_v1 <- ape::read.tree(text = nwk_v1)
tr_v1$tip.label <- gsub("^'|'$", "", tr_v1$tip.label)

meta_v1 <- data.frame(
  label = c(
    "A/human/TX/18/2024", "A/cattle/TX/12/2024", "A/cattle/KS/14/2024", "A/cat/TX/15/2024",
    "A/cattle/MI/09/2024", "A/cattle/OH/11/2024", "A/mink/ES/04/2023", "A/fox/NL/07/2023",
    "A/duck/TX/03/2024", "A/goose/KS/05/2024", "A/gull/MI/02/2024", "A/teal/MN/08/2024",
    "A/mallard/NL/11/2023", "A/swan/DE/06/2023", "A/gull/FR/19/2023", "A/tern/UK/14/2023",
    "A/pintail/AK/01/2023", "A/wigeon/BC/09/2023", "A/scoter/WA/12/2023", "A/gadwall/OR/16/2023",
    "A/pelican/CA/21/2023", "A/cormorant/MX/04/2024", "A/eagle/MT/07/2023", "A/hawk/CO/13/2024"
  ),
  host = c(
    "Human", "Cattle", "Cattle", "Carnivore",
    "Cattle", "Cattle", "Carnivore", "Carnivore",
    rep("Avian", 16)
  ),
  pb2_627 = c(
    "K (Mammal)", "K (Mammal)", "K (Mammal)", "K (Mammal)",
    "K (Mammal)", "E (Avian)",  "K (Mammal)", "K (Mammal)",
    rep("E (Avian)", 16)
  ),
  na_275 = c(
    "Y (H275Y)", "H (WT)", "H (WT)", "H (WT)",
    "H (WT)", "H (WT)", "H (WT)", "H (WT)",
    rep("H (WT)", 16)
  ),
  oseltamivir_ic50_nM = c(
    14.80, 12.90, 11.40, 8.60,
    7.90,  6.20,  9.30,  8.10,
    0.78,  0.84,  0.69,  0.74,
    0.65,  0.71,  0.88,  0.62,
    0.70,  0.73,  0.68,  0.79,
    0.82,  0.66,  0.75,  0.71
  ),
  seq_depth_x = c(
    1420, 1280, 1350, 1190, 1240, 1180, 1090, 1120,
    980, 1040, 1150, 990, 1060, 1020, 940, 1110,
    1080, 970, 1030, 1050, 995, 1010, 1130, 1070
  ),
  assay_lab_batch = c(
    "TX_VetLab_B3", "TX_VetLab_B3", "USDA_Ames_B1", "TX_VetLab_B3",
    "USDA_Ames_B1", "USDA_Ames_B1", "EU_RefLab_B2", "EU_RefLab_B2",
    "TX_VetLab_B3", "TX_VetLab_B3", "USDA_Ames_B1", "TX_VetLab_B3",
    "EU_RefLab_B2", "EU_RefLab_B2", "EU_RefLab_B2", "EU_RefLab_B2",
    "USDA_Ames_B1", "USDA_Ames_B1", "USDA_Ames_B1", "USDA_Ames_B1",
    "TX_VetLab_B3", "USDA_Ames_B1", "USDA_Ames_B1", "USDA_Ames_B1"
  ),
  collection_date = c(
    "2024-03-28", "2024-03-19", "2024-03-22", "2024-03-25",
    "2024-04-02", "2024-04-06", "2023-10-14", "2023-11-03",
    "2024-02-18", "2024-02-24", "2024-03-04", "2024-03-01",
    "2023-09-12", "2023-09-21", "2023-10-05", "2023-10-11",
    "2023-08-15", "2023-08-29", "2023-09-07", "2023-09-18",
    "2023-11-19", "2024-01-12", "2023-12-03", "2024-01-27"
  ),
  stringsAsFactors = FALSE
)
meta_v1$italic_lbl <- sprintf("italic('%s')", meta_v1$label)

host_cols <- c("Avian" = "#2563EB", "Carnivore" = "#9333EA", "Cattle" = "#EA580C", "Human" = "#DC2626")

# --- Figure 1: Rectangular Phylogeny with Italic Taxa & Scale Bar ---
f1_src <- file.path(src_dir, "fig1_h5n1_rect_tree.R")
writeLines(c(
  "# Fig 1: H5N1 Clade 2.3.4.4b Cross-Species Spillover Phylogeny (n = 24 isolates)",
  "p1 <- ggtree(tr_v1, size = 0.65, color = '#334155') %<+% meta_v1 +",
  "  geom_tippoint(aes(color = host), size = 2.8) +",
  "  geom_tiplab(aes(label = italic_lbl), parse = TRUE, size = 3.0, offset = 0.0007) +",
  "  geom_treescale(x = 0.001, y = 2.2, width = 0.005, fontsize = 3.0) +",
  "  scale_color_manual(values = host_cols, name = 'Host Species') +",
  "  xlim(0, 0.036) + labs(title = 'H5N1 Clade 2.3.4.4b Cross-Species Spillover Phylogeny (n = 24)')"
), f1_src)

p1 <- ggtree(tr_v1, size = 0.65, color = "#334155") %<+% meta_v1 +
  geom_tippoint(aes(color = host), size = 2.8) +
  geom_tiplab(aes(label = italic_lbl), parse = TRUE, size = 3.0, offset = 0.0007) +
  geom_treescale(x = 0.001, y = 2.2, width = 0.005, fontsize = 3.0) +
  scale_color_manual(values = host_cols, name = "Host Species") +
  xlim(0, 0.036) +
  labs(
    title = "H5N1 Clade 2.3.4.4b Cross-Species Spillover Phylogeny (n = 24)",
    subtitle = "PB2-E627K mammal-adapted clade & oseltamivir susceptibility baseline"
  ) +
  theme(
    plot.title = element_text(size = 11.5, face = "bold", hjust = 0),
    plot.subtitle = element_text(size = 9, color = "#475569", hjust = 0),
    legend.position = "right"
  )

cap1 <- gloss(p1, sources = f1_src, width = 8.4, height = 5.8)
gl_asset_bundle(cap1, path = file.path(out_dir, "h1_h5n1_rect_tree.gloss"))

# --- Figure 2: Tree + Oseltamivir IC50 Barplot + PB2/NA Genotype Tile via aplot ---
f2_src <- file.path(src_dir, "fig2_tree_ic50_aplot.R")
writeLines(c(
  "# Fig 2: Aligned Phylogeny + Oseltamivir IC50 (nM) + Adaptive Mutation Matrix (aplot)",
  "p2_composite <- p_ic50 %>% aplot::insert_left(p_tr_base, width = 1.35) %>% aplot::insert_right(p_mut, width = 0.55)"
), f2_src)

p_tr_base <- ggtree(tr_v1, size = 0.65, color = "#334155") %<+% meta_v1 +
  geom_tippoint(aes(color = host), size = 2.6) +
  geom_tiplab(size = 2.65, offset = 0.0006, align = TRUE, linesize = 0.25) +
  scale_color_manual(values = host_cols, name = "Host") +
  xlim(0, 0.041) +
  labs(title = "Aligned H5N1 Phylogeny & Oseltamivir IC50") +
  theme(plot.title = element_text(size = 10.5, face = "bold"))

p_ic50 <- ggplot(meta_v1, aes(x = oseltamivir_ic50_nM, y = label, fill = host)) +
  geom_col(width = 0.72) +
  geom_vline(xintercept = 10, linetype = "dashed", color = "#DC2626", linewidth = 0.45) +
  scale_fill_manual(values = host_cols, guide = "none") +
  labs(x = "Oseltamivir IC50 (nM)", y = NULL, title = "IC50 (nM)") +
  theme_minimal(base_size = 9) +
  theme(
    axis.text.y = element_blank(),
    axis.ticks.y = element_blank(),
    panel.grid.major.y = element_blank(),
    plot.title = element_text(size = 9.5, face = "bold", hjust = 0.5)
  )

mut_long <- rbind(
  data.frame(label = meta_v1$label, site = "PB2_627", state = ifelse(grepl("^K", meta_v1$pb2_627), "Mut", "WT")),
  data.frame(label = meta_v1$label, site = "NA_275",  state = ifelse(grepl("^Y", meta_v1$na_275),  "Mut", "WT"))
)
p_mut <- ggplot(mut_long, aes(x = site, y = label, fill = state)) +
  geom_tile(color = "white", linewidth = 0.5) +
  scale_fill_manual(values = c("WT" = "#E2E8F0", "Mut" = "#EF4444"), name = "Residue") +
  labs(x = NULL, y = NULL, title = "Markers") +
  theme_minimal(base_size = 9) +
  theme(
    axis.text.y = element_blank(),
    axis.ticks.y = element_blank(),
    panel.grid = element_blank(),
    plot.title = element_text(size = 9.5, face = "bold", hjust = 0.5)
  )

p2_comp <- p_ic50 %>% aplot::insert_left(p_tr_base, width = 1.82) %>% aplot::insert_right(p_mut, width = 0.50)
cap2 <- gloss(p2_comp, sources = f2_src, width = 9.8, height = 5.8)
gl_asset_bundle(cap2, path = file.path(out_dir, "h2_tree_ic50_aplot.gloss"))

# --- Figure 3: Polar Multi-Ring Tree (ggtreeExtra + ggnewscale + constant #3B82F6 depth bars) ---
f3_src <- file.path(src_dir, "fig3_polar_multiring.R")
writeLines(c(
  "# Fig 3: Polar Multi-Ring Phylogeny with ggnewscale (Host + PB2-627 + Continuous IC50 + Constant Depth)",
  "p3 <- ggtree(tr_v1, layout = 'fan', open.angle = 24) %<+% meta_v1 + geom_fruit(...) + new_scale_fill() + geom_fruit(...)"
), f3_src)

build_polar_ring <- function(tr_obj, df_meta, title_txt) {
  df_pb2  <- data.frame(strain_id = df_meta$label, ring_pb2   = df_meta$pb2_627, stringsAsFactors = FALSE)
  df_ic50 <- data.frame(strain_id = df_meta$label, ring_ic50  = df_meta$oseltamivir_ic50_nM, stringsAsFactors = FALSE)
  df_dep  <- data.frame(strain_id = df_meta$label, ring_depth = df_meta$seq_depth_x, stringsAsFactors = FALSE)

  p <- ggtree(tr_obj, layout = "fan", open.angle = 22, size = 0.6, color = "#334155") %<+% df_meta +
    geom_tippoint(aes(color = host), size = 2.5) +
    geom_tiplab(size = 2.2, offset = 0.0010, align = TRUE, linesize = 0.18, linetype = "dotted") +
    scale_color_manual(values = host_cols, name = "Host") +
    geom_fruit(
      data = df_pb2, geom = geom_tile,
      mapping = aes(y = strain_id, x = 1, fill = ring_pb2),
      offset = 1.12, pwidth = 0.11, width = 0.0028, color = "white", linewidth = 0.35
    ) +
    scale_fill_manual(values = c("E (Avian)" = "#CBD5E1", "K (Mammal)" = "#EF4444"), name = "PB2-627") +
    ggnewscale::new_scale_fill() +
    geom_fruit(
      data = df_ic50, geom = geom_tile,
      mapping = aes(y = strain_id, x = 1, fill = ring_ic50),
      offset = 0.08, pwidth = 0.10, width = 0.0028, color = "white", linewidth = 0.35
    ) +
    scale_fill_viridis_c(option = "D", name = "IC50 (nM)") +
    geom_fruit(
      data = df_dep, geom = geom_col,
      mapping = aes(y = strain_id, x = ring_depth),
      fill = "#3B82F6", offset = 0.08, pwidth = 0.18, orientation = "y"
    ) +
    labs(
      title = title_txt,
      subtitle = "Inner ring: PB2-627 E/K · Middle ring: Oseltamivir IC50 (nM) · Outer bars: Sequencing depth (x)"
    ) +
    theme(
      plot.title = element_text(size = 11.5, face = "bold", hjust = 0.5),
      plot.subtitle = element_text(size = 8.4, color = "#475569", hjust = 0.5),
      plot.margin = margin(8, 12, 8, 8),
      legend.position = "right",
      legend.box = "vertical",
      legend.key.size = unit(0.40, "cm")
    )
  p
}

p3 <- build_polar_ring(tr_v1, meta_v1, "H5N1 Multi-Ring Host, PB2-627 & IC50 Atlas (v1 · n = 24)")
cap3 <- gloss(p3, sources = f3_src, width = 9.4, height = 6.8)
gl_asset_bundle(cap3, path = file.path(out_dir, "h3_polar_multiring.gloss"))

# --- Figure 4: viewClade() Zoomed Mammal Clade (triggers genuine viewport clip disclosure!) ---
f4_src <- file.path(src_dir, "fig4_viewclade_mammal.R")
writeLines(c(
  "# Fig 4: Local Clade Zoom via ggtree::viewClade() — 12 visible isolates, 12 clipped outside viewport",
  "mrca_node <- ape::getMRCA(tr_v1, c('A/human/TX/18/2024', 'A/duck/TX/03/2024'))",
  "p4 <- viewClade(p1_plain, node = mrca_node)"
), f4_src)

mrca_zoom <- ape::getMRCA(tr_v1, c("A/human/TX/18/2024", "A/duck/TX/03/2024"))
p1_plain <- ggtree(tr_v1, size = 0.7, color = "#334155") %<+% meta_v1 +
  geom_tippoint(aes(color = host), size = 3.0) +
  geom_tiplab(size = 3.1, offset = 0.0005) +
  scale_color_manual(values = host_cols, name = "Host Species") +
  xlim(0, 0.036) +
  labs(
    title = "Zoomed North American & Mammal Spillover Clade (viewClade)",
    subtitle = "12 of 24 total Clade 2.3.4.4b isolates inside active viewport"
  ) +
  theme(plot.title = element_text(size = 11, face = "bold"), plot.subtitle = element_text(size = 9, color = "#475569"))
p4 <- ggtree::viewClade(p1_plain, node = mrca_zoom)
cap4 <- gloss(p4, sources = f4_src, width = 8.0, height = 5.2)
gl_asset_bundle(cap4, path = file.path(out_dir, "h4_viewclade_mammal.gloss"))

# --- Figure 5: 2025 Surveillance Update v2 (28 isolates -> integer node IDs shift!) ---
nwk_v2 <- paste0(
  "(((",
  "((('A/human/TX/18/2024':0.0042,'A/cattle/TX/12/2024':0.0028):0.0015,",
  "(('A/cattle/CA/02/2025':0.0024,'A/human/CA/01/2025':0.0029):0.0014,",
  "('A/cattle/CA/05/2025':0.0025,'A/cat/CA/03/2025':0.0027):0.0013):0.0012):0.0017,",
  "(('A/cattle/KS/14/2024':0.0031,'A/cat/TX/15/2024':0.0035):0.0016,",
  "('A/cattle/MI/09/2024':0.0029,'A/cattle/OH/11/2024':0.0032):0.0021):0.0019):0.0045,",
  "('A/mink/ES/04/2023':0.0058,'A/fox/NL/07/2023':0.0061):0.0038",
  "):0.0072,",
  "(('A/duck/TX/03/2024':0.0045,'A/goose/KS/05/2024':0.0049):0.0032,",
  "('A/gull/MI/02/2024':0.0051,'A/teal/MN/08/2024':0.0048):0.0034):0.0041",
  "):0.0065,",
  "((('A/mallard/NL/11/2023':0.0062,'A/swan/DE/06/2023':0.0059):0.0041,",
  "('A/gull/FR/19/2023':0.0064,'A/tern/UK/14/2023':0.0060):0.0039):0.0052,",
  "((('A/pintail/AK/01/2023':0.0055,'A/wigeon/BC/09/2023':0.0057):0.0036,",
  "('A/scoter/WA/12/2023':0.0053,'A/gadwall/OR/16/2023':0.0058):0.0038):0.0044,",
  "(('A/pelican/CA/21/2023':0.0061,'A/cormorant/MX/04/2024':0.0066):0.0042,",
  "('A/eagle/MT/07/2023':0.0059,'A/hawk/CO/13/2024':0.0054):0.0040):0.0046):0.0049):0.0055);"
)
tr_v2 <- ape::read.tree(text = nwk_v2)
tr_v2$tip.label <- gsub("^'|'$", "", tr_v2$tip.label)

new_2025 <- data.frame(
  label = c("A/cattle/CA/02/2025", "A/human/CA/01/2025", "A/cattle/CA/05/2025", "A/cat/CA/03/2025"),
  host = c("Cattle", "Human", "Cattle", "Carnivore"),
  pb2_627 = c("K (Mammal)", "K (Mammal)", "K (Mammal)", "K (Mammal)"),
  na_275 = c("H (WT)", "Y (H275Y)", "H (WT)", "H (WT)"),
  oseltamivir_ic50_nM = c(10.80, 13.60, 9.90, 9.10),
  seq_depth_x = c(1310, 1460, 1290, 1210),
  assay_lab_batch = c("CA_CDPH_B1", "CA_CDPH_B1", "CA_CDPH_B1", "CA_CDPH_B1"),
  collection_date = c("2025-01-09", "2025-01-14", "2025-01-18", "2025-01-21"),
  italic_lbl = sprintf("italic('%s')", c("A/cattle/CA/02/2025", "A/human/CA/01/2025", "A/cattle/CA/05/2025", "A/cat/CA/03/2025")),
  stringsAsFactors = FALSE
)
meta_v2 <- rbind(meta_v1, new_2025)

p5 <- build_polar_ring(tr_v2, meta_v2, "H5N1 Multi-Ring Host, PB2-627 & IC50 Atlas (v2 · n = 28, +2025 CA)")
cap5 <- gloss(p5, sources = f3_src, width = 9.4, height = 6.8, parent = cap3)
gl_asset_bundle(cap5, path = file.path(out_dir, "h5_polar_multiring_v2.gloss"))

cat("Built 5 H5N1 crystals cleanly!\n")
'''


MAMMAL_WIDGET_HTML = """
<style>
  .card { background: var(--subtle); border: 1px solid var(--border); border-radius: 8px; padding: 10px; margin-bottom: 8px; }
  .hdr { display: flex; justify-content: space-between; align-items: center; font-weight: 600; font-size: 12px; margin-bottom: 6px; }
  .badge { font-size: 10px; padding: 2px 6px; border-radius: 99px; font-weight: 600; }
  .b-pass { background: rgba(13,104,76,0.12); color: var(--green); }
  .b-ref { background: rgba(166,30,42,0.12); color: var(--red); }
  table { width: 100%; border-collapse: collapse; font-size: 11px; }
  th, td { text-align: left; padding: 4px 5px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 600; }
  .pill-btn { cursor: pointer; border: 1px solid var(--border); background: var(--bg); border-radius: 5px; padding: 3px 7px; font-size: 11px; margin: 2px 3px 2px 0; }
  .pill-btn:hover { border-color: var(--accent); color: var(--accent); }
</style>
<div class="card">
  <div class="hdr">
    <span>哺乳动物支系 vs 检测实验室批次核验</span>
    <span class="badge b-ref">批次假说已证伪 (REFUTES)</span>
  </div>
  <table>
    <thead><tr><th>检测批次</th><th>哺乳动物支系 IC50</th><th>同批野鸟对照 IC50</th></tr></thead>
    <tbody>
      <tr><td><b>TX_VetLab_B3</b></td><td>12.9 ~ 14.8 nM (n=3)</td><td>0.74 ~ 0.84 nM (n=4)</td></tr>
      <tr><td><b>USDA_Ames_B1</b></td><td>6.2 ~ 11.4 nM (n=3)</td><td>0.66 ~ 0.79 nM (n=8)</td></tr>
      <tr><td><b>EU_RefLab_B2</b></td><td>8.1 ~ 9.3 nM (n=2)</td><td>0.62 ~ 0.88 nM (n=4)</td></tr>
    </tbody>
  </table>
</div>
<div class="card">
  <div class="hdr">
    <span>一键联动舞台聚光灯 (PB2-E627K 单系群)</span>
    <span class="badge b-pass">12.4× 野鸟基线</span>
  </div>
  <div>
    <button class="pill-btn" onclick="gloss.selectEntities(['A/human/TX/18/2024'])">定位人源耐药株 (14.8 nM)</button>
    <button class="pill-btn" onclick="gloss.selectEntities(['A/human/TX/18/2024','A/cattle/TX/12/2024','A/cattle/KS/14/2024'])">高 IC50 三株 (>10 nM)</button>
    <button class="pill-btn" onclick="gloss.selectEntities(['A/human/TX/18/2024','A/cattle/TX/12/2024','A/cattle/KS/14/2024','A/cat/TX/15/2024','A/cattle/MI/09/2024','A/cattle/OH/11/2024','A/mink/ES/04/2023','A/fox/NL/07/2023'])">全哺乳动物支系 (8 株)</button>
    <button class="pill-btn" onclick="gloss.clearSelection()">清除高亮</button>
  </div>
</div>
"""


def main() -> None:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    r_script = OUT_DIR / "_build_h5n1.R"
    r_script.write_text(R_BUILD_SCRIPT, encoding="utf-8")
    subprocess.run(["Rscript", str(r_script), str(OUT_DIR)], check=True)

    b1 = OUT_DIR / "h1_h5n1_rect_tree.gloss"
    b2 = OUT_DIR / "h2_tree_ic50_aplot.gloss"
    b3 = OUT_DIR / "h3_polar_multiring.gloss"
    b4 = OUT_DIR / "h4_viewclade_mammal.gloss"
    b5 = OUT_DIR / "h5_polar_multiring_v2.gloss"

    # 1. Verify focus_locate on A/human/TX/18/2024 in Fig 1 & compile spotlight view
    loc1 = focus_locate(b1, entities=["A/human/TX/18/2024"])
    assert loc1["gate_status"] == "PASS", loc1
    v1_spot = compile_view(
        b1,
        view_id="meeting_spotlight_tx18",
        operations=[{"op": "spotlight_entities", "entities": ["A/human/TX/18/2024"]}],
    )
    assert v1_spot["gate_status"] == "PASS", v1_spot

    # 2. Add spatial comment #1 on Fig 2 (aplot top 3 IC50 bars)
    loc2 = focus_locate(b2, entities=["A/human/TX/18/2024", "A/cattle/TX/12/2024", "A/cattle/KS/14/2024"])
    c_aplot = add_comment(
        b2,
        body="右侧柱状图这三根 IC50 超过 10 nM 的柱子对应哪几株？它们在左边进化树里属于同一支系吗，突变位点有什么共性？",
        author="林澈",
        anchor={
            "kind": "region",
            "box_pt": [355.0, 38.0, 495.0, 128.0],
            "entities": ["A/human/TX/18/2024", "A/cattle/TX/12/2024", "A/cattle/KS/14/2024"],
            "label": "IC50 > 10 nM 耐药三株",
        },
    )
    reply_comment(
        b2,
        comment_id=c_aplot["comment"]["comment_id"],
        body="已跨三面板对齐核查：对应 A/human/TX/18/2024 (14.8 nM)、A/cattle/TX/12/2024 (12.9 nM) 与 A/cattle/KS/14/2024 (11.4 nM)，全部聚于美国奶牛-人溢出单系支系且 3/3 携带 PB2-E627K；人源株叠加 NA-H275Y 导致耐药峰值最高。",
        author="AI Agent",
        resolve=True,
    )

    # 3. Compile Nature single-column colorblind-safe view on Fig 3 (ggnewscale + polar radial collision solver)
    v3_cb = compile_view(
        b3,
        view_id="natcomm_single_cb",
        profile="colorblind-safe",
        operations=[
            {"op": "avoid_label_collisions"},
            {
                "op": "spotlight_entities",
                "mrca_entities": ["A/human/TX/18/2024", "A/mink/ES/04/2023"],
            },
        ],
    )
    assert v3_cb["gate_status"] in ("PASS", "WARN"), v3_cb

    # 4. Audit Fig 4 (viewClade viewport clipping disclosure!) & Fig 1 (24 tips vs 47 rows!)
    aud4 = audit_bundle(b4)
    aud1 = audit_bundle(
        b1,
        claims=[
            {"id": "c_tips", "statement": "24 H5N1 isolates", "table": "raw", "op": "nrow", "expected": 24},
        ],
    )
    assert aud1["claim_results"][0]["status"] == "VERIFIED", aud1

    # 5. Add Dr. Morales spatial comment #1 on Fig 3 + Epistemic Reverifications + Bespoke Dock Widget
    mrca_dec = focus_decode(
        b3,
        mrca_entities=["A/human/TX/18/2024", "A/mink/ES/04/2023"],
        save_focus_id="FOC-MAMMAL-MRCA",
    )
    assert mrca_dec["gate_status"] == "PASS", mrca_dec

    c_morales = add_comment(
        b3,
        body="Dr. Morales: 高 IC50 奶牛与人源株都集中在 2024 春季暴发期，会不会只是德州兽医实验室单批次药敏检测系统性偏高 (TX_VetLab_B3)，而不是哺乳动物支系真实的遗传信号？",
        author="Dr. Morales (合作者)",
        anchor={
            "kind": "entities",
            "point_pt": [420.0, 148.0],
            "entities": ["A/human/TX/18/2024", "A/cattle/TX/12/2024", "A/cattle/KS/14/2024"],
            "label": "哺乳动物适应支系 (MRCA)",
        },
    )

    ev1 = add_evidence(
        b3,
        domain="local_field",
        category="assay_qc_log",
        title="2024 三中心神经氨酸酶抑制实验质控台账",
        claim_summary="TX_VetLab_B3、USDA_Ames_B1 与 EU_RefLab_B2 均使用 WHO 标准 MUNANA 底物并同步测定野鸟质控株。",
        source_uri="lab_notes/ic50_assay_log_2024.md",
        anchors={"focus_id": "FOC-MAMMAL-MRCA"},
    )
    ev2 = add_evidence(
        b3,
        domain="public_world",
        category="literature",
        title="Caserta et al., Nature 2024 — Spillover of H5N1 Clade 2.3.4.4b in US dairy cattle",
        claim_summary="证实美国奶牛与牧场工人分离株构成共享 PB2 适应位点的单系溢出分支。",
        source_uri="https://doi.org/10.1038/s41586-024-07849-4",
        anchors={"focus_id": "FOC-MAMMAL-MRCA"},
    )

    mammal_tips = [
        "A/human/TX/18/2024", "A/cattle/TX/12/2024", "A/cattle/KS/14/2024", "A/cat/TX/15/2024",
        "A/cattle/MI/09/2024", "A/cattle/OH/11/2024", "A/mink/ES/04/2023", "A/fox/NL/07/2023",
    ]
    h_batch = upsert_hypothesis(
        b3,
        hypothesis_id="HYP-LAB-BATCH",
        focus_id="FOC-MAMMAL-MRCA",
        statement="高 IC50 是德州实验室 TX_VetLab_B3 单批次检测偏移。",
        supporting_evidence_ids=[ev1["evidence"]["evidence_id"]],
        check_spec={
            "method": "batch_confounder_check",
            "table_id": "raw",
            "entity_column": "label",
            "focus_entities": mammal_tips,
            "confounder_column": "assay_lab_batch",
            "suspected_value": "TX_VetLab_B3",
            "outcome_column": "oseltamivir_ic50_nM",
        },
    )
    assert h_batch["hypothesis"]["reverification_status"] == "refutes", h_batch

    h_clade = upsert_hypothesis(
        b3,
        hypothesis_id="HYP-PB2-MAMMAL-CLADE",
        focus_id="FOC-MAMMAL-MRCA",
        statement="奥司他韦敏感性下降与 PB2-E627K 哺乳动物适应支系显著共分离。",
        supporting_evidence_ids=[ev1["evidence"]["evidence_id"], ev2["evidence"]["evidence_id"]],
        check_spec={
            "method": "compare_groups",
            "table_id": "raw",
            "entity_column": "label",
            "focus_entities": mammal_tips,
            "metric_column": "oseltamivir_ic50_nM",
            "direction": "higher",
            "min_fold_change": 3.0,
        },
    )
    assert h_clade["hypothesis"]["reverification_status"] == "supports", h_clade

    h_ferret = upsert_hypothesis(
        b3,
        hypothesis_id="HYP-AIRBORNE-FERRET",
        focus_id="FOC-MAMMAL-MRCA",
        statement="该支系已获得雪貂呼吸道飞沫高效传播表型。",
        supporting_evidence_ids=[ev2["evidence"]["evidence_id"]],
        check_spec={
            "method": "compare_groups",
            "table_id": "raw",
            "entity_column": "label",
            "focus_entities": mammal_tips,
            "metric_column": "ferret_droplet_transmission",
        },
    )
    assert h_ferret["hypothesis"]["reverification_status"] == "unmeasured", h_ferret

    record_decision(
        b3,
        target_id="HYP-LAB-BATCH",
        disposition="ruled_out",
        rationale="三家独立参考实验室复现高 IC50，且同批 4 株野鸟株均 <0.85 nM，排除批次假说。",
        reviewer="林澈",
    )
    record_decision(
        b3,
        target_id="HYP-PB2-MAMMAL-CLADE",
        disposition="accepted",
        rationale="哺乳动物 MRCA 支系 IC50 中位数高出野鸟基线 12 倍以上，写入论文主结论。",
        reviewer="林澈",
    )

    put_artifact(
        b3,
        artifact_id="mammal-clade-ic50-comparator",
        kind="widget",
        slot="dock",
        title="哺乳动物支系 vs 实验室批次核验卡",
        summary="跨三家参考实验室对照哺乳动物支系与同批野鸟 IC50，一键驱动左图聚光灯。",
        content=MAMMAL_WIDGET_HTML,
        mime_type="text/html",
        tags=["phylogeny", "batch-check", "interactive"],
    )

    reply_comment(
        b3,
        comment_id=c_morales["comment"]["comment_id"],
        body="已回炉核查底层表并证伪批次偏移 (HYP-LAB-BATCH: REFUTES)：8 株哺乳动物支系横跨 TX_VetLab_B3 (3株)、USDA_Ames_B1 (3株) 与 EU_RefLab_B2 (2株)，且 TX_VetLab_B3 同批测定的 4 株野鸟对照 IC50 仅为 0.74~0.84 nM。已在右栏挂载批次对照交互卡片。",
        author="AI Agent",
        resolve=True,
        linked_artifacts=["mammal-clade-ic50-comparator"],
        linked_views=["natcomm_single_cb"],
    )

    # 6. Cross-version replay onto 2025 28-isolate v2 crystal (integer node IDs shifted!)
    rep_v2 = replay_view(v3_cb["spec_path"], b5, view_id="natcomm_single_cb_v2")
    assert rep_v2["gate_status"] in ("PASS", "WARN"), rep_v2

    # 7. Build project index + semantic graph + project topology drawer + export offline .gloss.html
    build_project_index(OUT_DIR, write_index=True)
    sg = read_semantic_graph(OUT_DIR)
    put_artifact(
        OUT_DIR,
        artifact_id="h5n1-project-topology-drawer",
        kind="widget",
        slot="drawer",
        title="H5N1 跨 5 图单系群与耐药语义图谱 (24 → 28 株)",
        summary="串联矩形树、aplot 三联图、多环极坐标树、viewClade 局部图与 2025 v2 重放树。",
        content=(
            "<div style='display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:4px 2px;'>"
            "<span style='font-weight:700;font-size:12px;color:var(--accent);'>全域图谱穿透 (5 图 · 28 毒株 · MRCA 支系锁)</span>"
            "<button onclick=\"gloss.focusFigure('h1_h5n1_rect_tree');gloss.selectEntities(['A/human/TX/18/2024'])\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>① 矩形树 (n=24)</button>"
            "<span>→</span>"
            "<button onclick=\"gloss.focusFigure('h2_tree_ic50_aplot');gloss.selectEntities(['A/human/TX/18/2024','A/cattle/TX/12/2024','A/cattle/KS/14/2024'])\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>② aplot 耐药三联图</button>"
            "<span>→</span>"
            "<button onclick=\"gloss.focusFigure('h3_polar_multiring')\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>③ ggnewscale 多环极坐标 (v1)</button>"
            "<span>→</span>"
            "<button onclick=\"gloss.focusFigure('h4_viewclade_mammal')\" style='padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);cursor:pointer;'>④ viewClade 局部放大 (12/24 预警)</button>"
            "<span>→</span>"
            "<button onclick=\"gloss.focusFigure('h5_polar_multiring_v2')\" style='padding:4px 8px;border:1px solid var(--accent);border-radius:6px;background:var(--bg);color:var(--accent);font-weight:600;cursor:pointer;'>⑤ 2025 加州新株重放 (v2 · n=28)</button>"
            "</div>"
        ),
        mime_type="text/html",
    )
    liv = export_living_unit(
        b3,
        project_dir=OUT_DIR,
        out_html_path=OUT_DIR / "h3_polar_multiring.gloss.html",
    )

    summary = {
        "crystals": [p.name for p in sorted(OUT_DIR.glob("*.gloss"))],
        "v3_cb_gate": v3_cb["gate_status"],
        "v4_audit_findings": [f["code"] for f in aud4.get("findings", [])],
        "v2_replay_gate": rep_v2["gate_status"],
        "semantic_graph_summary": sg.get("summary"),
        "living_html_bytes": (OUT_DIR / "h3_polar_multiring.gloss.html").stat().st_size,
    }
    (OUT_DIR / "story1_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
