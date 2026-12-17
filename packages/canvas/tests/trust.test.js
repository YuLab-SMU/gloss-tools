import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";

const src = readFileSync(new URL("../src/trust.js", import.meta.url), "utf8");
const trust = new Function(src + "\nreturn GlossTrust;")();

function figure() {
  const panel = { panel_id: "P1", bbox_pt: [10, 20, 110, 120], x_domain: [-2, 2], y_domain: [0, 5] };
  const row_accounting = { n_raw: 9, n_built: 7, n_dropped_na: 0, n_dropped_oob: 2 };
  return {
    assetMap: {ir: { panels: [panel], layers: [{ geom: "GeomPoint", row_accounting }] }},
    dropXray: {
      n_upstream: 12, n_plot_input: 9, n_upstream_excluded: 3, n_unique_layer_drops: 4,
      dropped_records: [
        { reason: "na", geoms: ["GeomRect"], x_val: 0, y_val: 10 },
        { reason: "na", geoms: ["GeomRect"] },
        { reason: "oob", entity: "first", geoms: ["GeomPoint", "GeomText"], x_val: -1, y_val: 7 },
        { reason: "oob", entity: "second", geoms: ["GeomPoint"], x_val: 3, y_val: 2 },
      ],
    },
    auditSummary: {gate_status: "WARN"},
  };
}

describe("Figure audit for a reader", () => {
  test("only the point layer supplies the number drawn, excluding unrelated rectangles", () => {
    const c = figure(), before = JSON.stringify(c);
    const report = trust.summarize(c);
    expect(report.facts).toMatchObject({ up: 12, input: 9, excluded: 3, oob: 2, drawn: 7 });
    expect(report.label).toBe("2 个点越界");
    expect(trust.markers(c)).toEqual([
      { x: 35, y: 20, angle: 0, name: "first", left: true },
      { x: 110, y: 80, angle: 90, name: "second", left: false },
    ]);
    expect(JSON.stringify(c)).toBe(before);
  });

  test("no made-up totals for different source tables, incompatible counts or overlapping layers", () => {
    const c = figure();
    c.assetMap.ir.layers[0].raw_table = "layer_2";
    c.primaryTableId = "raw";
    expect(trust.rows(c).drawn).toBeNull();
    c.primaryTableId = "layer_2";
    c.dropXray.n_plot_input = 10;
    expect(trust.rows(c).drawn).toBeNull();
    c.dropXray.n_plot_input = 9;
    c.assetMap.ir.layers.push(c.assetMap.ir.layers[0]);
    expect(trust.rows(c).drawn).toBeNull();
    expect(trust.rows(c).oob).toBe(2);
  });

  test("a zero count survives and mixed missing rows cannot become identified boundary points", () => {
    const c = figure();
    Object.assign(c.assetMap.ir.layers[0].row_accounting, { n_built: 0, n_dropped_na: 7 });
    expect(trust.rows(c)).toMatchObject({ drawn: 0, oob: 2, records: [] });
    expect(trust.markers(c)).toEqual([]);
  });

  test("missing values, transformed axes and ambiguous panels cannot produce false positions", () => {
    const c = figure();
    c.dropXray.dropped_records[2].x_val = null;
    expect(trust.markers(c)).toHaveLength(1);
    c.assetMap.ir.panels[0].y_trans = "log10";
    expect(trust.markers(c)).toEqual([]);
    c.assetMap.ir.panels[0].y_trans = "identity";
    c.assetMap.ir.panels.push(c.assetMap.ir.panels[0]);
    expect(trust.markers(c)).toEqual([]);
  });

  test("blocking checks and unresolved point identities take priority over display notices", () => {
    const c = figure();
    c.pointNotice = { n_resolved: 10, n_unresolved: 2 };
    expect(trust.summarize(c).label).toBe("2 个点待核对");
    c.auditSummary.checks = { claims: { status: "NOT_RUN", required: true } };
    expect(trust.summarize(c)).toMatchObject({tone:"fail", blocked:["claims"]});
    c.auditSummary.checks = { claims: { status: "FAIL" } };
    expect(trust.summarize(c).tone).toBe("fail");
    c.auditSummary = {gate_status:"PASS",findings:[{severity:"FAIL", code:"OTHER"}]};
    expect(trust.summarize(c).tone).toBe("fail");
    c.auditSummary = {manifest_valid:false};
    expect(trust.summarize(c).title).toBe("源文件与清单不一致");
  });

  test("file-only, offline changes and absent checks are not given a current figure pass", () => {
    expect(trust.summarize({}).label).toBe("尚未核验");
    expect(trust.summarize({ auditSummary: { gate_status:"PASS", files_only:true } }).label).toBe("文件已核验");
    expect(trust.summarize({ auditSummary: { gate_status:"PASS" }, editedOffline:true }).label).toBe("编辑待复核");
    expect(trust.summarize({ auditSummary: { gate_status:"WARN", checks:{ data_completeness:{status:"WARN"} } } }).tone).toBe("warn");
  });
});
