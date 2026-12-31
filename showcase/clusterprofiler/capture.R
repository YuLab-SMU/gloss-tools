# Build new crystals from aggregate results only. Run separately from the agent's R runtime.
out <- normalizePath(commandArgs(trailingOnly = TRUE)[[1]], mustWork = TRUE)
suppressPackageStartupMessages({
  if (dir.exists(Sys.getenv("GLOSS_R_PATH"))) {
    pkgload::load_all(Sys.getenv("GLOSS_R_PATH"), quiet = TRUE)
  } else {
    library(gloss)
  }
  library(ggplot2)
})
setwd("/")  # Public session metadata must not contain a workstation path.
pdf(NULL)
print(sapply(c("gloss", "ggplot2"), function(x) as.character(packageVersion(x))))
plot_theme <- theme_minimal(base_size = 13) +
  theme(panel.grid.minor = element_blank(), panel.grid.major = element_line(colour = "#E2E9EF"),
        axis.text = element_text(colour = "#445971"), axis.title = element_text(colour = "#1E3452"),
        legend.position = "bottom", plot.margin = margin(12, 16, 6, 10))
capture <- function(plot, id, entity, height) {
  stopifnot(!file.exists(file.path(out, paste0(id, ".gloss"))))
  obj <- gloss(plot, width = 9.6, height = height,
               entities = c(subject = entity), preview = FALSE)
  gl_asset_bundle(obj, path = file.path(out, paste0(id, ".gloss")), overwrite = FALSE)
  message(id, " captured")
}

go <- read.csv(file.path(out, "dose.csv"))
go$score <- -log10(go$p.adjust)
p <- ggplot(go, aes(FoldEnrichment, score, size = Count, fill = Count)) +
  geom_point(shape = 21, stroke = 0.4, colour = "white", alpha = 0.91) +
  scale_fill_gradientn(colours = c("#385CAB", "#00A7A6", "#EFB050", "#D84139"),
                       name = "Hits", breaks = c(2, 10, 20, 30), guide = "legend") +
  scale_size_area(max_size = 11, breaks = c(2, 10, 20, 30)) +
  scale_x_continuous(transform = "log2", breaks = c(4, 8, 16, 32, 64)) +
  scale_y_continuous(breaks = seq(0, 30, 5), expand = expansion(add = c(1.31, 2))) +
  labs(x = "Fold enrichment (log2 scale)", y = "-log10(BH adjusted P)", size = "Hits") +
  plot_theme
capture(p, "dose", "ID", 5.8)

flower <- read.csv(file.path(out, "flower.csv"))
flower$label <- sub(".*(LG[0-9]+).*gene-(.*)", "\\1 / \\2", flower$gene)
flower$label <- factor(flower$label, levels = rev(flower$label))
pair <- rbind(transform(flower, contrast = "T2 / T1", change = FC21),
              transform(flower, contrast = "T5 / T2", change = FC52))
p <- ggplot(pair, aes(change, label, group = gene)) +
  geom_vline(xintercept = 0, colour = "#6B7F94", linewidth = 0.5) +
  geom_line(colour = "#B7C4D3", linewidth = 0.8, orientation = "y") +
  geom_point(aes(colour = contrast), size = 3.7) +
  scale_colour_manual(values = c("#007F82", "#DA4F32")) +
  scale_x_continuous(limits = c(-5, 5), breaks = seq(-5, 5, 1)) +
  labs(x = "log2 fold change", y = NULL, colour = NULL) +
  plot_theme + theme(panel.grid.major.y = element_blank())
capture(p, "flower", "gene", 6.3)

pop <- read.csv(file.path(out, "poplar.csv"), fileEncoding = "UTF-8")
pop$set <- factor(pop$set, levels = rev(unique(pop$set)))
pop$position <- match(pop$ID, unique(pop$ID))
pop$mark <- ifelse(pop$status == "marked", pop$ontology, "Unmarked")
p <- ggplot(pop, aes(position, set, colour = mark)) +
  geom_point(size = 4.6) +
  scale_colour_manual(breaks = c("BP", "MF", "CC", "Unmarked"),
                      values = c(BP = "#008779", MF = "#5355B5", CC = "#CC632C", Unmarked = "#DEE5EE")) +
  scale_x_continuous(breaks = c(1, seq(4, 32, 4)), expand = expansion(add = 0.7)) +
  labs(x = "GO term in Table 1 (row number)", y = NULL, colour = NULL) +
  plot_theme + theme(panel.grid.major = element_blank())
capture(p, "poplar", "ID", 4.2)
