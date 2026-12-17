# Run Rscript tree-notes.R in a fresh directory with zip on PATH.
# Both the tree and sampling sites are fictitious. Branch lengths are illustrative.
stopifnot(!file.exists("tree-notes.gloss"), !file.exists("tree-notes.gloss.zip"))
suppressPackageStartupMessages({
  library(ape)
  library(ggplot2)
  library(ggtree)
  library(gloss)
})

tree <- read.tree(text = paste0(
  "((((S01:2,S02:2):2,(S03:2,S04:2):2):2,",
  "((S05:1,S06:1):2,(S07:2,S08:2):1):3):2,",
  "((S09:2,S10:2):3,(S11:3,S12:3):2):3);"
))
samples <- data.frame(
  label = sprintf("S%02d", 1:12),
  site = c("Lake", "Hill", "Lake", "Lake", "Hill", "Hill",
           "Lake", "Hill", "Lake", "Lake", "Hill", "Hill")
)
p <- ggtree(tree, ladderize = FALSE, color = "#445772", linewidth = 0.72) %<+% samples +
  geom_tippoint(aes(color = site), size = 3.2) +
  geom_tiplab(offset = 0.39, size = 4.1, color = "#142B4A", fontface = "bold") +
  scale_color_manual(values = c(Lake = "#008579", Hill = "#D86824"), name = "Site") +
  xlim(-0.25, 12.3) +
  labs(title = "Field samples", subtitle = "Illustrative tree  /  12 samples from two sites") +
  theme(plot.title = element_text(size = 16, face = "bold", color = "#162943", margin = margin(b = 3)),
        plot.subtitle = element_text(size = 11, color = "#52677E", margin = margin(b = 14)),
        plot.margin = margin(18, 20, 8, 20), legend.position = "bottom",
        legend.text = element_text(size = 10.5), legend.title = element_text(size = 11, face = "bold"))
gl_asset_bundle(gloss(p, width = 7.8, height = 6.0), path = "tree-notes.gloss")

# Preserve the complete capture with the file manifest at the archive root.
local({
  old <- setwd("tree-notes.gloss")
  on.exit(setwd(old))
  status <- utils::zip("../tree-notes.gloss.zip", list.files(recursive = TRUE), flags = "-qX")
  stopifnot(status == 0L)
})
