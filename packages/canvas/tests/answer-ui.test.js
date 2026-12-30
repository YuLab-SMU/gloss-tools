import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const ops = JSON.parse(read("../../engine/src/gloss_tools/_assets/cutoff-operators.json"));
const kernel = read("../src/kernel.js");
const evaluator = new Function("state", "GLOSS_CUTOFF_OPERATORS",
  kernel.slice(kernel.indexOf("function gkParseNum"), kernel.indexOf("function readBundleJson")) +
  read("../src/plugin-host.js") + "\nreturn { evaluateCutoffSelection, ensureCrystalCapabilities };");

test("only data rows in the bound table can select marks", () => {
  const rows = ["2.95", "3.15", "-2.95", "NA"].map((log2fc, i) => ({log2fc, _row_id:[359,372,4,5][i]}));
  const mark = row => ({semantic_role:"data_mark", row, primary_token:"shared"});
  const c = {figure_id:"A", tables:{raw:{rows, cols:["log2fc"]}},
    elMeta:{one:mark(rows[0]), two:mark(rows[1]), otherTable:mark({...rows[0]})}};
  const {evaluateCutoffSelection: run} = evaluator({crystals:{A:c}}, ops);
  const testOp = op => run("s", {bind:{figure:"A",table:"raw",field:"log2fc",op}}, 2.95);
  const expected = {eq:["359"],gte:["359","372"],lte:["359","4"],gt:["372"],lt:["4"],
    abs_gte:["359","372","4"],abs_lte:["359","4"]};
  expect(Object.keys(ops).sort()).toEqual(Object.keys(expected).sort());
  for (const op of Object.keys(ops)) expect(testOp(op).matchedRowIds).toEqual(expected[op]);
  expect(testOp("eq").matchedMarkEids).toEqual({one:true});
  for (const op of ["between","in","bad"]) expect(testOp(op).error).toBeTruthy();
  const {ensureCrystalCapabilities} = evaluator({},ops);
  c.capabilities = {panels:[], numeric_candidates:["row_name","id","subject","log2fc"].map(field => ({table_id:"raw",field}))};
  c.assetMap = {entities:[{bindings:[{table_id:"raw", column:"subject"}]}]};
  expect(ensureCrystalCapabilities(c).numeric_candidates.map(x=>x.field)).toEqual(["log2fc"]);
});

test("same-number records never merge across figures or versions", () => {
  const refs = new Function(read("../src/references.js") + "\nreturn GlossReferences;")();
  const figure = id => ({figure_id:id,capture_id:"v1",workspace:{evidence:[{evidence_id:"EV-001",title:id}]}});
  const cs = {A:figure("A"),B:figure("B")};
  expect(refs.resolveRecord("evidence","EV-001",cs)).toBeNull();
  expect(refs.resolveRecord("evidence","A::v1::EV-001",cs).entry.title).toBe("A");
  cs.A.capture_id = "v2";
  expect(refs.resolveRecord("evidence","A::v1::EV-001",cs)).toBeNull();
});

test("a file reference navigates without turning an unbound receipt into evidence", () => {
  const refs = new Function(read("../src/references.js") + "\nreturn GlossReferences;")();
  const cs = {sample_xy:{capture_id:"v2"}}, order = ["sample_xy"];
  const token = "sample_xy.gloss:raw";
  expect(refs.fileReference(token,cs,order)).toEqual({file:"sample_xy.gloss",table:"raw",number:1});
  const scope = cap => refs.scope({target_scope:token,bound_capture_id:cap},cs,order);
  expect(scope().target).toBeNull();
  expect(scope("v1").mismatch).toBe(true);
  expect(scope("v1").target).toBeNull();
  expect(scope("v2").target).toBe(cs.sample_xy);
});
