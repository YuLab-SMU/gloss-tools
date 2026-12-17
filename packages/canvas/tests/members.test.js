import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const src = ["icons","kernel","reader-data","members"].map(name =>
  readFileSync(new URL("../src/" + name + ".js", import.meta.url), "utf8")).join("\n");

function fixture() {
  const { hydrate, members, data, state } = new Function(src + `
    function updateAllStageHighlights() {}
    return { hydrate:hydrateCrystal, members:GlossMembers, data:GlossReadingData, state };
  `)();
  function crystal(id, raw, fields, table = "raw") {
    const json = obj => ({text:JSON.stringify(obj)});
    const entities = fields.map(([column,delimiter,tid,role]) => ({
      name:column, entity_role:role || "feature", bindings:[{column,table_id:tid || table,axis:"row",delimiter}]
    }));
    const rows = raw.split("\n").slice(1);
    return hydrate({figure_id:id, bundle_files:{
      "asset-map.json":json({entities, lineage:[{leaf_id:"L",table_id:table}]}),
      ["tables/" + table + ".csv"]:{text:raw},
      "scene/leaves.json":json([{leaf_id:"L",semantic_role:"data_mark"}]),
      "scene/elements.json":json(rows.map((_,i) => ({element_id:"e"+(i+1),leaf_id:"L",tag:"circle",built_row_id:i+1}))),
    }});
  }
  const c = crystal("sets", "_row_id,Description,Cluster,geneID,Count\n1,Term,X,A/B/A/NA//,4\n2,Term,Y,A/B,2\n3,Term,Z,C,1",
    [["geneID","/"],["Cluster",null,null,"treatment"],["Description"]]);
  const other = crystal("points","_row_id,gene,group,row_name\n1,B,A,1\n2,B,A,2\n3,b,A,3",
    [["gene"],["group",null,null,"group"],["row_name"]]);
  other.dropXray = {dropped_records:[{entity:"A",reason:"oob",x_val:0},{entity:"B",reason:"na"},{entity:"c",reason:"oob"}]};
  state.crystals = {sets:c,points:other};
  state.activeFigId = "sets";
  state.selectedEntities = ["Term"];
  const mark = data.asMark(c,c.elMeta.e1);
  state.selectedMark = mark;
  return {c,other,crystal,members,state,mark};
}

describe("Bound collection members", () => {
  test("each row retains its raw values, order, count, and reverse links even when labels or lists repeat", () => {
    const { c } = fixture();
    expect(c.elMeta.e1.primary_token).toBe("Term");
    expect(c.elMeta.e1.memberSets).toEqual([{field:"geneID",values:["A","B"]}]);
    expect(c.elMeta.e3.memberSets[0].values).toEqual(["C"]);
    expect(c.elMeta.e1.row.geneID).toBe("A/B/A/NA//");
    expect(c.elMeta.e1.row.Count).toBe("4");
    expect(c.entityToMarks.Term).toEqual(["e1","e2","e3"]);
    expect(c.entityToMarks.A).toEqual(["e1","e2"]);
    expect(c.entityToMarks["A/B"]).toBeUndefined();
    expect(c.entityToMarks.C).toEqual(["e3"]);
  });
  test("literal binding delimiters apply to one table only and independent fields never merge", () => {
    const { crystal } = fixture();
    const c = crystal("custom","_row_id,proteins,items2,tags,members,ratio,note\n1,A+B+B,A|D,E|F,G/H,3/19,aa/bb/cc",
      [["proteins","+"],["items2","|"],["tags","|","another"]],"assays");
    expect(c.elMeta.e1.memberSets).toEqual([
      {field:"proteins",values:["A","B"]},{field:"items2",values:["A","D"]},{field:"members",values:["G","H"]},
    ]);
    expect(c.entityToMarks.A).toEqual(["e1"]);
    for (const v of ["aa","3","19","E","F"]) expect(c.entityToMarks[v]).toBeUndefined();
  });
  test("mark, hover and brush are scoped to row, while reverse lookup remains one-to-many", () => {
    const { c, state, members, mark } = fixture();
    const hover = ["Term"];
    members.hovered.set(hover,c.elMeta.e2);
    expect(members.hits(c,hover).marks).toEqual({e2:true});
    expect(members.hits(c,state.selectedEntities).marks).toEqual({e1:true});
    expect(members.hits(c,["A"]).count).toBe(2);
    state.selectedMark = null;
    state.brushedMarks = [mark];
    expect(members.hits(c,state.selectedEntities).marks).toEqual({e1:true});
  });
  test("count distinct matched names apart from marks, skip group names, numeric indexes and unrelated drops", () => {
    const {c,other,members} = fixture();
    const view = {set:c.elMeta.e1.memberSets[0],name:""};
    expect(members.report(other,view)).toMatchObject({plotted:1,outside:1});
    expect(members.report(other,{...view,name:"A"})).toMatchObject({plotted:0,outside:1,skipped:{x_val:0}});
    expect(members.report(other,{...view,name:"B"}).marks).toHaveLength(2);
    expect(members.matches(other,"1")).toHaveLength(0);
    expect(members.report(other,{...view,name:"C"})).toMatchObject({plotted:0,outside:0});
  });
  test("preview changes only other boards, without relabeling or overwriting the source selection", () => {
    const {c,other,state,mark,members} = fixture();
    const ctx = {step:"members",mark,members:{set:c.elMeta.e1.memberSets[0],name:"B"}};
    members.sync(ctx);
    expect(members.hits(c,state.selectedEntities).marks).toEqual({e1:true});
    expect(members.hits(other,state.selectedEntities).marks).toEqual({e1:true,e2:true});
    expect(state.selectedEntities).toEqual(["Term"]);
    expect(state.selectedMark.row).toBe(c.tables.raw.rows[0]);
    ctx.members.name = "A";
    expect(members.hits(other,state.selectedEntities).count).toBe(0);
    ctx.members.name = "";
    expect(members.hits(other,state.selectedEntities).count).toBe(2);
    members.sync({...ctx,step:"summary"});
    expect(members.hits(other,state.selectedEntities).count).toBe(0);
  });
});
