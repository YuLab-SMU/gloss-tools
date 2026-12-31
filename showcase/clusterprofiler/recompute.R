# Compare the agent's GO BP run with its acceptance table before exporting aggregates.
args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2)
agent <- normalizePath(args[[1]], mustWork = TRUE)
libs <- Sys.glob(file.path(agent, "r-runtime/renv/library/*", paste0("R-", getRversion()[1,1], ".", getRversion()[1,2]), "*"))
if (length(libs) == 1) .libPaths(c(libs, .libPaths()))
suppressPackageStartupMessages({
  library(clusterProfiler)
  library(org.Hs.eg.db)
})
print(sapply(c("clusterProfiler", "DOSE", "org.Hs.eg.db", "GO.db"),
             function(x) as.character(packageVersion(x))))
data(geneList, package = "DOSE")
genes <- readLines(file.path(agent, "tmp/inputs/de_entrez.txt"))
stopifnot(identical(genes, head(names(geneList), 100)))
terms <- as.data.frame(enrichGO(genes, OrgDb = org.Hs.eg.db, ont = "BP",
                                pvalueCutoff = 0.05, pAdjustMethod = "BH", qvalueCutoff = 0.2))
ref <- read.csv(file.path(agent, "tests/data/ref_enrichGO_BP.csv"))
stopifnot(nrow(terms) == 267, !anyDuplicated(terms$ID),
          nrow(ref) == nrow(terms), setequal(ref$ID, terms$ID))
ref <- ref[match(terms$ID, ref$ID), ]
for (key in c("Description", "GeneRatio", "BgRatio", "Count")) {
  stopifnot(identical(ref[[key]], terms[[key]]))
}
for (key in c("FoldEnrichment", "p.adjust")) {
  stopifnot(all(abs(terms[[key]] / ref[[key]] - 1) < 1e-10))
}
cat(nrow(terms), "matched GO terms. Maximum absolute BH difference",
    max(abs(terms$p.adjust - ref$p.adjust)), "\n")
write.csv(terms[c("ID", "Description", "GeneRatio", "BgRatio", "Count",
                  "FoldEnrichment", "p.adjust")], file.path(args[[2]], "dose.csv"), row.names = FALSE)
