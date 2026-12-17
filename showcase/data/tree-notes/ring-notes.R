# Run with Rscript in a fresh folder. All sample names, topology and values are fictitious.
stopifnot(!file.exists("ring-notes.gloss"), !file.exists("ring-notes.gloss.zip"))
suppressPackageStartupMessages({
  library(ape)
  library(ggplot2)
  library(ggtree)
  library(ggtreeExtra)
  library(gloss)
})
tree <- read.tree(text = paste0(
  "((((S01:2,S02:2):2,(S03:3,S04:3):1):3,",
  "((S05:2,S06:2):3,(S07:2,S08:2):3):2):2,",
  "(((S09:2,S10:2):2,(S11:1,S12:1):3):2,",
  "((S13:2,S14:2):3,(S15:3,S16:3):2):1):3);"
))
samples <- sprintf("S%02d", 1:16)
sites <- data.frame(sample_id = samples, site = rep(c("Lake","Hill","Lake","Lake","Hill","Hill","Lake","Hill"), 2))
season <- data.frame(sample_id = samples, season = rep(c("Dry","Wet","Dry","Dry","Wet","Dry","Wet","Wet"), 2))
visits <- data.frame(sample_id = samples, visits = c(4, 10, 6, 8, 3, 6, 9, 5, 7, 4, 6, 8, 4, 7, 10, 6))
p <- ggtree(tree, layout = "circular", ladderize = FALSE, color = "#405774", linewidth = 0.72) +
  geom_tippoint(color = "#344B68", size = 2.3) +
  geom_tiplab(offset = 0.52, size = 3.9, color = "#132844", fontface = "bold") +
  geom_fruit(data = sites, geom = geom_tile, mapping = aes(y = sample_id, x = 1, fill = site),
             offset = 0.38, pwidth = 0.1, width = 1, colour = "white", linewidth = 0.42) +
  scale_fill_manual(values = c(Lake = "#15867E", Hill = "#F2A451"), name = "Site") +
  ggnewscale::new_scale_fill() +
  geom_fruit(data = season, geom = geom_tile, mapping = aes(y = sample_id, x = 1, fill = season),
             offset = 0.095, pwidth = 0.1, width = 1, colour = "white", linewidth = 0.42) +
  scale_fill_manual(values = c(Dry = "#B6A6DF", Wet = "#6552A6"), name = "Season") +
  geom_fruit(data = visits, geom = geom_col, mapping = aes(y = sample_id, x = visits),
             offset = 0.08, pwidth = 0.28, width = 0.76, fill = "#5790CC", orientation = "y") +
  labs(title = "Field samples", subtitle = "16 samples    /    Site, season and number of visits (inner to outer)") +
  theme(plot.title = element_text(size = 16, face = "bold", color = "#162943", margin = margin(b = 3)),
        plot.subtitle = element_text(size = 11, color = "#52677E", margin = margin(b = 2)),
        plot.margin = margin(14, 30, 10, 30), legend.position = "bottom",
        legend.text = element_text(size = 10.5), legend.title = element_text(size = 11, face = "bold"))
gl_asset_bundle(gloss(p, width = 8.8, height = 7.5), path = "ring-notes.gloss")
local({
  old <- setwd("ring-notes.gloss")
  on.exit(setwd(old))
  status <- utils::zip("../ring-notes.gloss.zip", list.files(recursive = TRUE), flags = "-qX")
  stopifnot(status == 0L)
})
