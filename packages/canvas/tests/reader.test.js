import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const source = readFileSync(new URL("../src/reader-data.js", import.meta.url), "utf8");
const reader = new Function("isHiddenGeomField", source + "\nreturn GlossReadingData;")(() => false);

function crystal(aes, cols, axis = "") {
  return {
    figure_id: "fig", capture_id: "new",
    assetMap: { ir: { layers: [{ geom: "GeomPoint", aes, raw_table: "raw" }] } },
    tables: { raw: { cols } }, entityToMarks: {}, elMeta: { axis: { semantic_role: "axis_title", text: axis } },
  };
}

const volcano = () => crystal({ x: "log2fc", y: "neg_log10_padj" }, ["gene"], "log2 Fold Change (Treated vs. Control)");
const point = (x, y) => ({ row: { log2fc: x, neg_log10_padj: y } });

describe("Reading one scientific figure", () => {
  test("brush point layers only when the figure provides matching lineage", () => {
    const c = volcano();
    c.assetMap.ir.layers[0].layer_id = 5;
    c.assetMap.ir.layers.unshift({geom:"GeomRect",layer_id:1}, {geom:"GeomVline",layer_id:2});
    c.assetMap.lineage = [1,2,5].map(id => ({ layer_id:String(id), leaf_id:"L" + id }));
    c.elMeta.mark = {semantic_role:"data_mark",leaf_id:"L5"};
    expect([...reader.describe(c).pointLeaves]).toEqual(["L5"]);
    expect(reader.describe(volcano()).pointLeaves).toBeNull();
    expect(reader.describe({...c,elMeta:{}}).pointLeaves).toBeNull();
  });

  test("group direction and scale come from the bound fields and explicit comparison", () => {
    const info = reader.describe(volcano());
    expect(reader.fact(info, point("2", "1.25")).text).toBe("处理组的表达量约为对照组的 4 倍。");
    expect(reader.fact(info, point("-2", 4)).text).toContain("25%");
    expect(reader.fact(info, point(0, 0)).pairs[0][1]).toBe("0");
    for (const x of [null, false, "", " ", "NA", "Infinity"]) {
      expect(reader.fact(info, point(x, 0)).text).toBe("");
    }
    const c = volcano();
    c.elMeta.axis.text = "log2FC";
    expect(reader.fact(reader.describe(c), point(4, 3)).text).not.toContain("倍");
    const other = volcano();
    other.elMeta.axis2 = { semantic_role: "axis_title", text: "log2FC (Control vs. Treated)" };
    expect(reader.describe(other).groups).toBeFalsy();
    const mixed = volcano();
    mixed.assetMap.ir.layers.push({ geom: "GeomPoint", aes: { x: "x", y: "y" } });
    expect(reader.describe(mixed).volcano).toBe(false);
  });

  test("reads the correct kind of value for each figure", () => {
    const c = crystal({ x: "Cluster", y: "Description", size: "GeneRatio", fill: "p.adjust" }, ["geneID"]);
    const row = { Cluster: "A", Description: "process", Count: 4, GeneRatio: "0.4", "p.adjust": "0.01" };
    expect(reader.fact(reader.describe(c), { row }).pairs).toContainEqual(["基因比例", "40%"]);
    const graph = crystal({ x: "x", y: "y" }, [".ggtangle_id", ".isCategory"]);
    graph.assetMap.ir.layers.push({ geom: "NewGeomSegment", aes: { xend: "x2", yend: "y2" } });
    const graphInfo = reader.describe(graph);
    expect(reader.fact(graphInfo, { row: { x: 1.2, y: -1, ".isCategory": "FALSE" } }).pairs).toEqual([["节点类型", "成员"]]);
    const cell = { rowLabel: "A", colLabel: "B", cellVal: 0 };
    expect(reader.fact({}, cell).pairs).toEqual([["格子数值", 0]]);
  });

  test("does not turn an omitted row into a visible point", () => {
    const c = volcano();
    c.dropXray = { dropped_records: [{ reason: "oob", entity: "HLA-A", y_val: 13.4 }, { reason: "oob", entity: "HLA-AB" }] };
    expect(reader.omitted(c, "hla-a").map(r => r.y_val)).toEqual([13.4]);
    expect(reader.omitted(c, "hla")).toEqual([]);
    expect(reader.marks(c, "HLA-A")).toEqual([]);
    expect(reader.marks(c, "constructor")).toEqual([]);
  });

  test("limits records to explicit anchors and their linked hypotheses and decisions", () => {
    const ws = {
      evidence: [
        { evidence_id: "e1", anchors: { entity_ids: ["A", "B", "C", "D"] } },
        { evidence_id: "e2", claim_summary: "D", anchors: { entity_ids: ["Z"] } },
        { evidence_id: "e3", anchors: { focus_id: "f1" } },
      ],
      focus: [{ focus_id: "f1", entities: { gene: { values: ["D"] } } }],
      hypotheses: [
        { hypothesis_id: "h1", supporting_evidence_ids: ["e1", "e2"], reverification_status: "refutes" },
        { hypothesis_id: "h2", supporting_evidence_ids: ["e2"] },
      ],
      decisions: [{ target_id: "h1", disposition: "ruled_out" }, { target_id: "h2" }],
      agent_inbox: [
        { entities: ["D"], figure_id: "fig", created_at: "2025-01-13T00:00:00Z" },
        { entities: ["D"], figure_id: "other" }, { entities: ["D"], capture_id: "old" },
      ],
      comments: [{ anchor: { element_ids: ["p1"] } }, { anchor: { element_ids: ["p2"] } }],
    };
    const c = { ...volcano(), workspace: ws };
    const records = reader.related(c, "D", "p1");
    expect(records.map(r => r.kind)).toEqual(["request", "comment", "evidence", "evidence", "hypothesis", "decision"]);
    expect(records[4].link).toBe("e1");
    expect(records[4].entry.reverification_status).toBe("refutes");
    expect(records[5].entry.disposition).toBe("ruled_out");
    expect(reader.recordGroups(records).map(g => g.items.map(r => r.kind))).toEqual([
      ["request", "comment"], ["evidence", "evidence"], ["hypothesis", "decision"],
    ]);
    expect(reader.related(c, "Q", "p9")).toEqual([]);
    ws.comments = [{ anchor: { kind: "element", element_ids: ["p2"], entities: ["D"] } }];
    expect(reader.related(c, "D", "p1").some(r => r.kind === "comment")).toBe(false);
    ws.workspace = { source_capture_id: "old" };
    expect(reader.stale(c)).toBe(true);
    expect(reader.related(c, "D", "p1")).toEqual([]);
  });
});

describe("Filtered point layers", () => {
  const kernel = readFileSync(new URL("../src/kernel.js", import.meta.url), "utf8");
  const hydrate = new Function(kernel + "\nreturn hydrateCrystal;")();
  test("declared symbols outrank numeric row names without losing anchors or merging repeats", () => {
    const entities = [["row_name","primary_key"],["symbol","gene_symbol"]].map(([column,entity_role]) =>
      ({ name:column, entity_role, bindings:[{table_id:"raw",column}] }));
    const json = obj => ({text:JSON.stringify(obj)});
    const c = hydrate({figure_id:"fig", bundle_files:{
      "asset-map.json":json({ entities, lineage:[{leaf_id:"L",table_id:"raw"}] }),
      "tables/raw.csv":{text:"_row_id,row_name,symbol\n1,1,MIR4434\n2,2,repeat\n3,3,repeat"},
      "scene/leaves.json":json([{leaf_id:"L",semantic_role:"data_mark"}]),
      "scene/elements.json":json([1,2,3].map(i=>({element_id:"p"+i,leaf_id:"L",tag:"circle",built_row_id:i})))
    }});
    expect(c.elMeta.p1.primary_token).toBe("MIR4434");
    expect(c.entityToMarks["1"]).toEqual(c.entityToMarks.MIR4434);
    expect(c.elMeta.p2.primary_token).toBe("2");
    expect(c.elMeta.p3.primary_token).toBe("3");
  });
  function graph({ panel = {}, position = "PositionIdentity", duplicate = false } = {}) {
    const layer = { layer_id: 3, raw_table: "raw", built_table: "members", geom: "GeomPoint",
      aes: { x: "u", y: "v" }, stat: "StatIdentity", position, row_accounting: { n_raw: 3, n_filtered_subset: 1 } };
    const map = { ir: { panels: [panel], layers: [layer] },
      lineage: [{ leaf_id: "L", layer_id: 3, table_id: "members" }],
      entities: [{ name: "label", entity_role: "primary_key", bindings: [{ table_id: "raw", column: "label", axis: "row" }] }] };
    const json = obj => ({ text: JSON.stringify(obj) });
    return hydrate({figure_id:"graph", bundle_files:{
      "asset-map.json": json(map),
      "tables/raw.csv": { text: "_row_id,u,v,label\n1,0,0,Term\n2,2,3,HLA-C\n3," + (duplicate ? "2,3" : "4,5") + ",ICAM1" },
      "tables/members.csv": { text: "_row_id,x,y,_raw_row_id\n1,2.0,3,1\n2," + (duplicate ? "2,3" : "4,5") + ",2" },
      "scene/leaves.json": json([{ leaf_id:"L", semantic_role:"data_mark" }]),
      "scene/elements.json": json([1,2].map(i => ({ element_id: "p"+i, leaf_id:"L", tag:"circle", built_row_id:i }))),
    }});
  }

  test("point, entity lookup and raw fields agree without rewriting the built table", () => {
    const c = graph();
    expect(c.elMeta.p2.primary_token).toBe("ICAM1");
    expect(c.elMeta.p2.row._row_id).toBe("3");
    expect(c.entityToMarks["HLA-C"]).toEqual(["p1"]);
    expect(c.entityToMarks.ICAM1).toEqual(["p2"]);
    expect(c.entityToMarks.Term).toBeUndefined();
    expect(c.tables.members.rows[1]._raw_row_id).toBe("2");
    expect(c.pointNotice.n_resolved).toBe(2);
    expect(c.pointNotice.n_unresolved).toBe(0);
  });

  test("suppress ambiguous repairs, retain corroborated IDs, skip transformed coordinates", () => {
    const c = graph({duplicate:true});
    expect(c.elMeta.p1.row).toBeNull();
    expect(c.pointNotice.n_unresolved).toBe(1);
    expect(c.elMeta.p2.row._row_id).toBe("2");
    expect(c.entityToMarks["HLA-C"]).toEqual(["p2"]);
    expect(graph({panel:{x_trans:"log10"}}).pointRows.size).toBe(0);
    expect(graph({position:"PositionJitter"}).pointRows.size).toBe(0);
  });
});
