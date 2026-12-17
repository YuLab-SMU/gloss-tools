import { describe, expect, test } from "bun:test";
import fs from "node:fs";
import path from "node:path";

const engineSrc = fs.readFileSync(
  path.join(import.meta.dir, "..", "src", "layout-engine.js"),
  "utf8"
);

const { GlossLayout, GlossGraphLayout } = new Function(
  `${engineSrc}\nreturn { GlossLayout, GlossGraphLayout };`
)();

describe("GlossLayout — Composable Split + Tabs Algebra & Tree Operators", () => {
  test("parses backward-compatible figure algebra and extended typed view + tab + weight algebra", () => {
    const legacy = GlossLayout.parseAlgebra("(figA | figB) / figC");
    expect(legacy.ok).toBe(true);
    expect(legacy.figures).toEqual(["figA", "figB", "figC"]);
    expect(legacy.ast.op).toBe("col");
    expect(legacy.ast.children[0].op).toBe("row");

    const composed = GlossLayout.parseAlgebra(
      "figure:sp4@0.65 | [inspector, *table:sp4.raw, graph]@0.35"
    );
    expect(composed.ok).toBe(true);
    expect(composed.hasComposableViews).toBe(true);
    expect(composed.figures).toEqual(["sp4"]);
    expect(composed.ast.op).toBe("row");
    expect(composed.ast.weights).toEqual([0.65, 0.35]);
    expect(composed.ast.children[1].op).toBe("tabs");
    expect(composed.ast.children[1].active).toBe(1);

    const bad = GlossLayout.parseAlgebra("unknownview:sp4 | graph");
    expect(bad.ok).toBe(false);
  });

  test("preserves a version comparison tab through saving and restoring a layout", () => {
    const ws = GlossLayout.compileAlgebra("figure:sp4 | [inspector, *diff]");
    const restored = GlossLayout.compileAlgebra(GlossLayout.serializeAlgebra(ws));
    const groups = GlossLayout.listGroups(restored.root, []);
    expect(restored.views[groups[1].active].type).toBe("diff");
  });

  test("compiles and round-trip serializes composable workspace trees", () => {
    const expr = "figure:sp4@0.65 | [inspector, *table:sp4.raw, graph]@0.35";
    const ws = GlossLayout.compileAlgebra(expr, { primaryFigureId: "sp4" });
    expect(ws).not.toBeNull();
    expect(ws.root.kind).toBe("split");
    expect(ws.root.axis).toBe("horizontal");
    const groups = GlossLayout.listGroups(ws.root, []);
    expect(groups.length).toBe(2);
    expect(groups[1].views.length).toBe(3);
    expect(ws.views[groups[1].active].type).toBe("table");

    const serialized = GlossLayout.serializeAlgebra(ws);
    expect(serialized).toBe("figure:sp4@0.65 | [inspector, *table:sp4.raw, graph]@0.35");
  });

  test("supports add, split, drag-move (pane split + page edge), resize clamp, close + undo, and tidy flattening", () => {
    let ws = GlossLayout.compileAlgebra("figure:sp4 | [inspector, table:sp4]", {
      primaryFigureId: "sp4",
    });
    const [gLeft, gRight] = GlossLayout.listGroups(ws.root, []);
    const tableVid = gRight.views[1];

    // Move `table` tab to outer bottom edge of workspace
    ws = GlossLayout.moveView(ws, tableVid, { edge: "bottom" });
    expect(ws.root.kind).toBe("split");
    expect(ws.root.axis).toBe("vertical");
    expect(GlossLayout.listGroups(ws.root, []).length).toBe(3);

    // Resize split enforces minimum weight floor (>= 0.14)
    const resized = GlossLayout.resizeSplit(ws, ws.root.id, 0, -0.95);
    expect(resized.root.weights[0]).toBeGreaterThanOrEqual(0.14);
    expect(Math.abs(resized.root.weights[0] + resized.root.weights[1] - 1)).toBeLessThan(0.002);

    // Split left pane rightwards with graph -> tidy flattens same-axis horizontal split into 3 children!
    const spRes = GlossLayout.splitGroupWithView(ws, gLeft.id, "right", { type: "graph" }, 0.4);
    const topSplit = spRes.layout.root.children[0];
    expect(topSplit.kind).toBe("split");
    expect(topSplit.axis).toBe("horizontal");
    expect(topSplit.children.length).toBe(3);

    // Close view returns Undo snapshot, and refuses closing the very last view
    const closed = GlossLayout.closeView(spRes.layout, spRes.viewId);
    expect(closed.closed).not.toBeNull();
    expect(closed.closed.view.type).toBe("graph");
    expect(GlossLayout.listGroups(closed.layout.root, []).length).toBe(3);

    const lone = GlossLayout.compileAlgebra("figure:sp4", { primaryFigureId: "sp4" });
    const loneVid = GlossLayout.listGroups(lone.root, [])[0].views[0];
    const refuse = GlossLayout.closeView(lone, loneVid);
    expect(refuse.closed).toBeNull();
  });
});

describe("GlossGraphLayout — Topological DAG Ranking, Ports & Skip-Arc Routing", () => {
  test("places derived_from parent on the left, child on the right, with visible -3px arrowhead clearance", () => {
    const figs = ["sp1", "sp2", "sp3"];
    // `derived_from` in semantic_graph has source = child, target = parent
    const edges = [
      { id: "e1", source: "sp2", target: "sp1", rel: "derived_from", directed: true, label: "v2 演化" },
      { id: "e2", source: "sp3", target: "sp2", rel: "derived_from", directed: true, label: "v3 演化" },
      { id: "e3", source: "sp3", target: "sp1", rel: "derived_from", directed: true, label: "跨代关联" },
    ];
    const lay = GlossGraphLayout.layout(figs, { narrative_order: figs }, edges, {});
    expect(lay.hasDirected).toBe(true);
    expect(lay.pos.sp1.col).toBe(0);
    expect(lay.pos.sp2.col).toBe(1);
    expect(lay.pos.sp3.col).toBe(2);
    expect(lay.pos.sp1.x).toBeLessThan(lay.pos.sp2.x);
    expect(lay.pos.sp2.x).toBeLessThan(lay.pos.sp3.x);

    const routed = GlossGraphLayout.routeEdges(edges, lay.pos, {});
    const r1 = routed.find((r) => r.edge.id === "e1");
    expect(r1.fromId).toBe("sp1");
    expect(r1.toId).toBe("sp2");
    // Target port ends 3px outside sp2 left edge so SVG arrowhead is never covered by card
    expect(r1.p3.x).toBe(lay.pos.sp2.x - 3);

    // Long jump sp1 -> sp3 crosses sp2, so router must lift it into a clean skip-over arc above sp2!
    const r3 = routed.find((r) => r.edge.id === "e3");
    expect(r3.isSkipArc).toBe(true);
    expect(r3.c1.y).toBeLessThan(lay.pos.sp2.y);
    expect(r3.c2.y).toBeLessThan(lay.pos.sp2.y);
    expect(r3.labelY).toBe(r3.c1.y);
    expect(r3.d).toContain(" H ");
    expect(r3.p0.y).toBe(lay.pos.sp1.y);
    expect(r3.p3.y).toBe(lay.pos.sp3.y - 3);
  });

  test("aligns expands_to children to parent barycenter Y and avoids pill-on-card overlaps", () => {
    const figs = ["macro_a", "macro_b", "micro_b1", "micro_a1"];
    const edges = [
      { id: "ex1", source: "macro_a", target: "micro_a1", rel: "expands_to", directed: true, label: "展开 8 实体" },
      { id: "ex2", source: "macro_b", target: "micro_b1", rel: "expands_to", directed: true, label: "展开 5 实体" },
    ];
    const lay = GlossGraphLayout.layout(figs, { narrative_order: figs }, edges, {});
    expect(lay.pos.macro_a.col).toBe(0);
    expect(lay.pos.macro_b.col).toBe(0);
    expect(lay.pos.micro_a1.col).toBe(1);
    expect(lay.pos.micro_b1.col).toBe(1);
    // micro_a1 stays aligned with macro_a (above micro_b1 which aligns with macro_b)
    expect(lay.pos.micro_a1.y).toBeLessThan(lay.pos.micro_b1.y);

    const routed = GlossGraphLayout.routeEdges(edges, lay.pos, {});
    for (const r of routed) {
      for (const fid of figs) {
        const np = lay.pos[fid];
        const insideCard =
          r.labelX > np.x + 2 &&
          r.labelX < np.x + np.w - 2 &&
          r.labelY > np.y + 2 &&
          r.labelY < np.y + np.h - 2;
        expect(insideCard).toBe(false);
      }
    }
  });
});
