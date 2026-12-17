import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const src = ["icons","kernel","references","reader-data","reader-record","members","research","relations"]
  .map(name => readFileSync(new URL("../src/" + name + ".js", import.meta.url),"utf8")).join("\n");

function fixture() {
  const { state, graph, data, records } = new Function(src + `
    return {state, graph:GlossRelations, data:GlossReadingData, records:GlossResearch};
  `)();
  const crystal = id => ({
    figure_id:id, capture_id:id, tables:{}, workspace:{}, _sceneLoaded:true,
    entityToMarks:{}, elMeta:{}, assetMap:{}, capabilities:{},
  });
  const sets = crystal("sets"), plot = crystal("plot");
  state.crystals = {sets,plot};
  state.figureOrder = ["sets","plot"];
  state.envelope = { semantic_graph:{set_to_members:{T:["A","B","wrong"]}} };
  const mark = (id, group, name) => ({
    semantic_role:"data_mark", element_id:id, row:{Cluster:group,Description:"T",geneID:name},
    primary_token:"T", memberSets:[{field:"geneID",values:[name]}],
  });
  sets.elMeta = {a:mark("a","one","A"),b:mark("b","two","B"),c:mark("c","three","A")};
  sets.entityToMarks = {A:["a","c"],B:["b"],T:["a","b","c"]};
  plot.tables.matrix = {cols:["row_label","col"],rows:[{row_label:"A",col:0}]};
  plot.elMeta = {p:{semantic_role:"data_mark",element_id:"p",row_label:"A",col_label:"Y",cell_val:0}};
  plot.entityToMarks = {A:["p"],Y:["p"]};
  plot.dropXray = {dropped_records:[{entity:"B",reason:"oob",x_val:0}]};
  return {state,sets,plot,graph,data,records};
}

describe("Object relationships", () => {
  test("node summaries keep the pinned row, not every occurrence of the member", () => {
    const {sets,graph} = fixture();
    const idx = graph.index();
    const full = graph.reportsFor(idx,null,"");
    expect(full.get("sets").caption).toBe("浏览 2 个对象");
    const focused = graph.reportsFor(idx,idx.sets[2],"A");
    expect(focused.get("sets").marks).toEqual([sets.elMeta.c]);
    expect(focused.get("plot").marks[0].cell_val).toBe(0);
    const outside = graph.reportsFor(idx,idx.sets[1],"B").get("plot");
    expect(outside.warning).toBe("越界未画出");
    expect(outside.marks).toEqual([]);
  });
  test("a line scopes lookup to exact names at both endpoints, even without an edge sample", () => {
    const {sets,graph} = fixture();
    sets.elMeta.b.memberSets[0].values.push("a","private");
    const idx = graph.index();
    expect(graph.shared(idx.names,["sets"])).toHaveLength(4);
    expect(graph.shared(idx.names,["sets","plot"]).map(([n]) => n)).toEqual(["A","B"]);
  });
  test("figure-level names remain searchable without inventing a point, group or collection", () => {
    const {state,graph} = fixture();
    state.envelope.semantic_graph.entity_meta = {
      sample:{role:"subject",direct:["plot","plot","missing"]},
      A:{role:"feature",direct:["plot"]},
      condition:{role:"group",direct:["plot"]},
      wrong:{role:"feature",embedded:["sets"]},
    };
    const idx = graph.index();
    expect(idx.names.get("sample")).toEqual(["plot"]);
    expect(idx.names.has("condition")).toBe(false);
    expect(idx.names.has("wrong")).toBe(false);
    expect(idx.unplaced.get("plot").has("A")).toBe(false);
    const item = graph.reportsFor(idx,null,"sample").get("plot");
    expect(item).toMatchObject({unplaced:true, marks:[], found:false, plotted:0});
  });
  test("the exact mark wins over the label union and rows retain their condition", () => {
    const {state,sets,plot,graph,data} = fixture();
    state.selectedMark = data.asMark(sets,sets.elMeta.b);
    state.selectedEntities = ["T"];
    const idx = graph.index();
    expect(idx.parents.get("A").map(s => s.group)).toEqual(["one","three"]);
    expect(idx.names.has("wrong")).toBe(false);
    expect(idx.names.has("Y")).toBe(false);
    const source = graph.current(idx,false).source;
    expect(source.group).toBe("two");
    expect(graph.project(plot,source,"")).toMatchObject({plotted:0,outside:1});
    expect(graph.project(plot,null,"A").marks[0].cell_val).toBe(0);
    expect(graph.project(plot,null,"B").skipped.x_val).toBe(0);
    expect(graph.project(plot,null,"a").plotted).toBe(0);
  });
  test("replaced scenes discard the old collection and unloaded figures are not negative matches", () => {
    const {sets,plot,graph} = fixture();
    expect(graph.index().parents.size).toBe(2);
    sets.elMeta = {};
    plot._sceneLoaded = false;
    expect(graph.index().parents.size).toBe(0);
    expect(graph.project(plot,null,"A").pending).toBe(true);
  });
});

describe("Figure-scoped research", () => {
  function project() {
    const f = fixture();
    const question = {hypothesis_id:"H", statement:"Does A differ?", reverification_status:"refutes",
      supporting_evidence_ids:["EV-1","EV-2"], reverification_checks:[{
        target_scope:"plot.gloss:matrix",bound_capture_id:"plot",compared_feature:"A",verdict:"refutes",
      }]};
    f.sets.workspace = {hypotheses:[question], evidence:[
      {evidence_id:"EV-1",title:"Source 1",anchors:{entity_ids:["B"]}},
    ],decisions:[{decision_id:"d",target_id:"H",disposition:"parked"}]};
    f.plot.workspace = {hypotheses:[structuredClone(question)], evidence:[
      {evidence_id:"EV-1",title:"Source 2",anchors:{entity_ids:["A"]}},
      {evidence_id:"EV-2",title:"Source 3"}
    ]};
    return f;
  }
  test("grouped questions keep separate local citations, missing IDs and decisions", () => {
    const {sets,records} = project();
    const all = records.collect(sets,"B");
    const {hypothesis,evidence} = records.groups(all,false);
    expect(hypothesis).toHaveLength(1);
    expect(evidence).toHaveLength(3);
    const [a,b] = hypothesis[0];
    expect(a.links.map(r => r.title)).toEqual(["Source 1"]);
    expect(a.missing).toEqual(["EV-2"]);
    expect(a.decisions[0].entry.disposition).toBe("parked");
    expect(b.links.map(r => r.title)).toEqual(["Source 2","Source 3"]);
    expect(b.decisions).toHaveLength(0);
    expect(records.groups(all,true).hypothesis).toEqual([[a]]);
    expect(a.checked).toBe("");
  });
  test("row checks count directly, columns, free text, and outdated captures do not", () => {
    const {sets,plot,records,state} = project();
    const scoped = name => records.groups(records.collect(sets,name),true);
    expect(scoped("A").hypothesis[0].every(r => r.checked === "A")).toBe(true);
    expect(scoped("Does").hypothesis).toHaveLength(0);
    sets.workspace.hypotheses[0].reverification_checks[0].compared_feature = "col";
    expect(scoped("col").hypothesis).toHaveLength(0);
    plot.capture_id = "new";
    expect(scoped("A").hypothesis).toHaveLength(0);
    state.envelope.semantic_graph.claim_ledger = [{figure_id:"sets",hypothesis_id:"H",is_stale:true}];
    expect(scoped("B").hypothesis).toHaveLength(0);
    expect(records.groups(records.collect(sets,""),false).hypothesis[0][0].status).toBe("stale");
  });
  test("ambiguous citations and stale sources never establish an indirect link", () => {
    const {sets,records} = project();
    sets.workspace.evidence.push({evidence_id:"EV-1",title:"Conflicting document"});
    const linked = records.groups(records.collect(sets,"B"),true);
    expect(linked.evidence).toHaveLength(1);
    expect(linked.hypothesis).toHaveLength(0);
    sets.workspace.evidence.pop();
    sets.workspace.evidence[0].capture_id = "different-capture";
    expect(records.groups(records.collect(sets,"B"),true).hypothesis).toHaveLength(0);
  });
  test("different verdicts and long common prefixes stay distinct", () => {
    const {sets,plot,records} = project();
    const q = plot.workspace.hypotheses[0];
    q.reverification_status = "unmeasured";
    expect(records.groups(records.collect(sets,""),false).hypothesis).toHaveLength(2);
    q.reverification_status = "refutes";
    q.statement = "x".repeat(50) + "new";
    sets.workspace.hypotheses[0].statement = "x".repeat(50) + "old";
    expect(records.groups(records.collect(sets,""),false).hypothesis).toHaveLength(2);
  });
});
