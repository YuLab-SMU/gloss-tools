"""Extract two CC BY 4.0 result tables from the local JATS corpus."""
import csv
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def text(node):
    return " ".join("".join(node.itertext()).split()).replace("−", "-")


def table(root, pmc, doi, name, size, header):
    doc = ET.parse(root / "data/fulltext" / f"PMC{pmc}.xml")
    if text(doc.find('.//article-id[@pub-id-type="doi"]')) != doi or (
        "creativecommons.org/licenses/by/4.0/" not in text(doc.find(".//license"))
    ):
        raise ValueError(f"Source or license mismatch for {pmc}")
    tab = doc.find(f'.//table-wrap[@id="{name}"]')
    if [text(th) for th in tab.findall(".//thead/tr/*")] != header.split("|"):
        raise ValueError(f"Check column order in {pmc}")
    rows = [[text(td) for td in tr] for tr in tab.findall(".//tbody/tr")]
    if len(rows) != size or any(len(row) != 10 for row in rows):
        raise ValueError(f"Table dimensions changed in {pmc}")
    return rows


def extract(root, out):
    fruit = table(root, "12574184", "10.1186/s12870-025-07431-8", "Tab2", 16,
                  "Description|Gene ID|FPKM|T2 vs. T1|T5 vs. T2|KEGG Annotation|"
                  "T1|T2|T5|FDR|log2FC|FDR|log2FC")
    with (out / "flower.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["gene", "pathway", "T1", "T2", "T5", "FDR21", "FC21", "FDR52", "FC52"])
        pathway = ""
        for label, gene, *values, _annotation in fruit:
            pathway = label or pathway
            writer.writerow([gene, pathway, *values])

    poplar = table(root, "11427840", "10.1093/jxb/erae262", "T1", 32,
                   "GO ID|GO description|Ontology|DR-TEs|HDR-TEs(5% hypermethylation)|"
                   "DroughtCHH-DMRs|SINEs|MITE/DTH|both|HDRSINEs|HDRMITE/DTH|Both")
    groups = ["DR SINEs", "DR MITE/DTH", "DR both", "HDR SINEs", "HDR MITE/DTH", "HDR both", "CHH-DMRs"]
    with (out / "poplar.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["ID", "Description", "ontology", "set", "status"])
        for term, label, ontology, *cells in poplar:
            for group, mark in zip(groups, cells, strict=True):
                writer.writerow([term, label, ontology, group, {"×": "marked", "": "blank"}[mark]])


if __name__ == "__main__":
    extract(Path(sys.argv[1]), Path(sys.argv[2]))
