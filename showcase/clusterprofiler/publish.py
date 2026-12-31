"""Build the three interactive studies offline from immutable, aggregate-only inputs."""
from collections import Counter
from math import isclose, log10
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from gloss_tools import (answer_context, audit_bundle, export_living_unit, export_unit,
                         load_bundle, project_unit, save_unit)


def value(key, entity, column, expected):
    return dict(id=f"{entity}-{column}", table="raw", where={key: entity}, op="max",
                column=column, expected=expected)


STUDIES = {
    "dose": {
        "columns": "ID Description GeneRatio BgRatio Count FoldEnrichment p.adjust score",
        "layer": "built_layer1", "points": 267,
        "entities": ["GO:0007059", "GO:0000070"],
        "question": "Why do 34 hits yield a lower fold enrichment than 26 hits?",
        "claims": [value("ID", "GO:0007059", "Count", 34), value("ID", "GO:0000070", "Count", 26),
                   value("ID", "GO:0007059", "FoldEnrichment", 14.924359),
                   value("ID", "GO:0000070", "FoldEnrichment", 25.797559)],
    },
    "flower": {
        "columns": "gene pathway T1 T2 T5 FDR21 FC21 FDR52 FC52 label contrast change",
        "layer": "built_layer3", "points": 32,
        "entities": ["NewGene_2916", "maker-LG06-augustus-gene-30.24"],
        "question": "How do the two reported log2 fold changes differ for these two genes in Table 2?",
        "claims": [value("gene", "NewGene_2916", "FC21", 3.98038),
                   value("gene", "NewGene_2916", "FC52", -4.23303)],
    },
    "poplar": {
        "columns": "ID Description ontology set status position mark",
        "layer": "built_layer1", "points": 224,
        "entities": ["GO:0097305", "GO:0042631"],
        "question": "Which of the seven sets are marked for each of these terms in Table 1?",
        "claims": [dict(id=term, table="raw", op="nrow", where={"ID": term, "status": "marked"},
                        expected=count) for term, count in [("GO:0097305", 7), ("GO:0042631", 3)]],
    },
}


def check_facts(name, rows):
    """Guard the narratives against changed denominators, duplicate terms and missing comparisons."""
    if name == "dose":
        by_id = {r["ID"]: r for r in rows}
        if len(by_id) != 267 or any(
            (by_id[k]["GeneRatio"], by_id[k]["BgRatio"]) != ratios
            for k, ratios in [("GO:0007059", ("34/99", "434/18860")), ("GO:0000070", ("26/99", "192/18860"))]
        ):
            raise ValueError("GO ratios or term count changed")
        for row in rows:
            n, query = map(int, row["GeneRatio"].split("/"))
            bg, total = map(int, row["BgRatio"].split("/"))
            if (n != int(row["Count"]) or (query, total) != (99, 18860)
                    or not isclose(n / query / (bg / total), float(row["FoldEnrichment"]))
                    or not isclose(-log10(float(row["p.adjust"])), float(row["score"]))):
                raise ValueError(f"Inconsistent ratios or score for {row['ID']}")
    if name == "flower":
        contrast = {"T2 / T1": "FC21", "T5 / T2": "FC52"}
        pairs = {(r["gene"], r["contrast"]) for r in rows}
        if (len(pairs) != 32 or len({r["gene"] for r in rows}) != 16
                or any(float(r["FC21"]) <= 0 or r["change"] != r[contrast[r["contrast"]]]
                       for r in rows)
                or sum(float(r["FC52"]) < 0 for r in rows if r["contrast"] == "T5 / T2") != 13):
            raise ValueError("Expected 16 paired genes with 13 reversals")
    if name == "poplar":
        hits = Counter(r["ID"] for r in rows if r["status"] == "marked")
        if (len({(r["ID"], r["set"]) for r in rows}) != 224
                or len({r["set"] for r in rows}) != 7 or len(hits) != 32
                or [key for key, n in hits.items() if n == 7] != ["GO:0097305"]
                or any(r["status"] not in ("marked", "blank") or
                       (r["set"] == "CHH-DMRs" and r["status"] != "marked") for r in rows)):
            raise ValueError("Expected a 32 by 7 significance matrix with one shared term")


def chart(bundle, spec, rows):
    # Bind the readout through the actual SVG -> element -> built row -> raw row mapping.
    svg = ET.fromstring(bundle.read_bytes("scene/scene.svg"))
    circles = {e.get("data-gloss-el"): e for e in svg.findall(".//{*}circle")}
    built = {r["_row_id"]: r["_raw_row_id"] for r in bundle.load_table(spec["layer"])[1]}
    marks = {}
    for e in bundle.elements:
        if e["part_role"] != "point":
            continue
        node = circles[e["element_id"]]
        row = built[str(e["built_row_id"])]
        if row in marks or e["clipped_out"]:
            raise ValueError(f"Duplicate or clipped point at row {row}")
        marks[row] = [float(node.get(k)) for k in ("cx", "cy", "r")]
    if len(marks) != spec["points"] or set(marks) != {r["_row_id"] for r in rows}:
        raise ValueError("Incomplete point-to-row mapping")
    return {"viewBox": svg.get("viewBox"), "rows": rows,
            "marks": [marks[r["_row_id"]] for r in rows], "focus": spec["entities"]}


def publish_one(name, spec, project, out):
    with ZipFile(Path(__file__).with_name(name + ".zip")) as archive:
        archive.extractall(project)
    bundle = load_bundle(project / (name + ".gloss"))
    claims = [dict(id="size", table="raw", op="nrow", expected=spec["points"]), *spec["claims"]]
    audit = audit_bundle(bundle, claims=claims)
    if audit["gate_status"] != "PASS" or any(c["status"] != "VERIFIED" for c in audit["claim_results"]):
        raise ValueError(f"{name} failed audit: {audit['findings']}")
    cols, rows = bundle.load_table("raw")
    if cols != ["_row_id", *spec["columns"].split()]:
        raise ValueError(f"Unapproved schema for {name}")
    check_facts(name, rows)
    data = chart(bundle, spec, rows)
    focus = {"figure": name, "entities": spec["entities"], "table": "raw"}
    ctx = answer_context(project, spec["question"], focus)
    focused = [r["_row_id"] for r in rows if r[cols[1]] in focus["entities"]]
    if not ctx["ok"] or sorted(r["row"] for r in ctx["rows"].values()) != sorted(focused):
        raise ValueError(f"{name} did not resolve the complete example")
    plan = dict(ctx["plan"], blocks=[{"type": "rows", "refs": list(ctx["rows"])}])
    review = {"columns": {f"{name}/raw": cols[1:]}}
    saved = save_unit(project, name, plan=plan, review=review)
    if not saved["ok"]:
        raise ValueError(saved)
    view = project_unit(project, name, "review")
    if not view["ok"]:
        raise ValueError(view)
    receipt = export_unit(project, name, out / f"{name}-review.html", expect_digest=view["digest"])
    if not receipt.get("verified") or receipt.get("share_mode") != "review":
        raise ValueError(receipt)
    # Keep the rendering tables for Canvas point inspection. No source files or workspace state.
    tables = ["raw", spec["layer"]]
    if name == "flower":
        tables.extend(["built_layer1", "built_layer2", "raw_layer1"])
    if set(bundle.list_tables()) != set(tables):
        raise ValueError(f"Unexpected tables for {name}")
    canvas = export_living_unit(bundle, out / f"{name}.gloss.html", include_project_crystals=False,
                                share_mode="review", allowed_tables=tables,
                                allowed_columns={t: bundle.table_columns(t) for t in tables})
    if canvas["gate_status"] != "PASS" or not canvas.get("unpack_verified"):
        raise ValueError(canvas)
    (out / f"{name}.svg").write_bytes(bundle.read_bytes("scene/scene.svg"))
    (out / f"{name}.csv").write_bytes(bundle.read_bytes("tables/raw.csv"))
    (out / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return {"gate": audit["gate_status"], "points": len(rows), "claims": len(claims), "review_rows": len(focused)}


def publish(out):
    out.mkdir(parents=True, exist_ok=True)
    reports = {}
    for name, spec in STUDIES.items():
        with TemporaryDirectory() as tmp:
            reports[name] = publish_one(name, spec, Path(tmp), out)
    return reports
