import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const read = file => readFileSync(new URL("../src/" + file + ".js", import.meta.url), "utf8");

test("only a matching task, snapshot and next revision may patch the DOM", () => {
  const { accepts } = Function(read("live-answers") + "\nreturn GlossLiveAnswers;")();
  const base = {task_id:"A", revision:1, snapshot:"x", base_revision:0, base_snapshot:null, kind:"mount"};
  expect(accepts(null, base)).toBe(true);
  const patch = {...base, revision:2, base_revision:1, base_snapshot:"x", kind:"patch"};
  expect(accepts(base, patch)).toBe(true);
  expect(accepts(base, {...patch, kind:"close"})).toBe(true);
  expect(accepts(base, {...patch, kind:"invalidate"})).toBe(true);
  for (const change of [{task_id:"B"}, {revision:1}, {revision:3}, {base_revision:0},
                        {snapshot:"y"}, {base_snapshot:"z"}, {kind:"mount"}, {kind:"rebase"}]) {
    expect(accepts(base, {...patch, ...change})).toBe(false);
  }
  const next = {...patch, kind:"rebase", snapshot:"y"};
  expect(accepts(base, next)).toBe(true);
  expect(accepts(null, next)).toBe(false);
  expect(accepts(next, patch)).toBe(false);
});

test("task order does not depend on default plugins and required alerts cannot be suppressed", () => {
  const host = Function(read("plugin-host") + "\nreturn GlossPluginHost;")();
  host.registerInspectorCard({id:"default"});
  const slots = host.answerSlots(["comparison","sources"], ["REFUTES","UNMEASURED","UNKNOWN"]);
  expect(slots.selected).toEqual(["comparison","sources"]);
  expect(slots.mandatory.map(a => a.id)).toEqual(["REFUTES","UNMEASURED","UNKNOWN"]);
  expect(host.answerSlots([], ["CAPTURE_CHANGED"]).mandatory.length).toBe(1);
  for (const order of [["default"], ["rows","rows"], ["html"]]) {
    expect(() => host.answerSlots(order, [])).toThrow();
  }
});

test("first ledger arrival with a new comments file cannot rebuild the workbench", async () => {
  const shell = read("shell");
  const apply = shell.slice(shell.indexOf("  function applyLiveDeltaEvent"), shell.indexOf("  function connectLiveSse"));
  const state = {liveServer:true, wsId:"ws", crystals:{fig:{}}, activeSurface:"workspace"};
  let redrawn = 0, refreshed = 0, seen;
  const adapter = {refreshFigureWorkspace: async (id, opts) => { seen = opts; return true; }};
  const receive = Function("state", "GlossDataAdapter", "GlossLiveAnswers", "renderAll",
      "broadcastRuntimeState", "refreshWorkspaceLedgerPanes", apply + "\nreturn applyLiveDeltaEvent;")(
        state, adapter, {hasTasks:() => true}, () => redrawn++, () => {}, () => refreshed++);
  const event = {ws_id:"ws", domains:["comments","workspace"], changed_figures:["fig"]};
  receive({...event, ws_id:"another"});
  expect(seen).toBeUndefined();
  receive(event);
  await new Promise(resolve => setTimeout(resolve, 0));
  expect(seen.keepLocalEdits).toBe(true);
  expect(redrawn).toBe(0);
  expect(refreshed).toBe(1);
});
