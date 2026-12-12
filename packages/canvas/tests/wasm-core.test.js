import { describe, expect, test } from "bun:test";
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import vm from "node:vm";
import { deflateSync } from "node:zlib";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const WASM_PATH = resolve(CANVAS_DIR, "dist/wasm/gloss_core.wasm");
const BRIDGE_SRC = readFileSync(resolve(CANVAS_DIR, "src/wasm-bridge.js"), "utf-8");
const LAYOUT_SRC = readFileSync(resolve(CANVAS_DIR, "src/layout-engine.js"), "utf-8");

function loadBridgeSandbox() {
  const sandbox = {
    window: {},
    WebAssembly,
    TextEncoder,
    TextDecoder,
    Uint8Array,
    BigInt,
    atob,
    Promise,
    Error,
    JSON,
    Object,
    Number,
    Boolean,
    String,
    Array,
    Math,
    isFinite,
    parseFloat,
    parseInt,
    console,
  };
  vm.runInNewContext(`${BRIDGE_SRC}\n${LAYOUT_SRC}`, sandbox);
  return sandbox;
}

describe("GlossWasmCore (gloss_core.wasm zero-glue browser micro-kernel)", () => {
  test("instantiates real gloss_core.wasm and runs all deterministic operators with exact parity", async () => {
    expect(existsSync(WASM_PATH)).toBe(true);
    const wasmBytes = new Uint8Array(readFileSync(WASM_PATH));
    const sb = loadBridgeSandbox();
    const core = sb.window.GlossWasmCore;

    expect(core.isReady()).toBe(false);
    const ok = await core.loadFromBytes(wasmBytes);
    expect(ok).toBe(true);
    expect(core.isReady()).toBe(true);
    expect(core.version()).toMatch(/^\d+\.\d+\.\d+/);

    // 1. SHA-256 parity
    expect(core.sha256Hex(new TextEncoder().encode("abc"))).toBe(
      "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    );

    // 2. CSC sparse binary column zlib decode (gloss-sparse-csc-v1)
    const rawCsc = new ArrayBuffer(4 + 3 * 4 + 3 * 4);
    const dv = new DataView(rawCsc);
    dv.setUint32(0, 3, true);
    dv.setUint32(4, 2, true);
    dv.setUint32(8, 17, true);
    dv.setUint32(12, 999, true);
    dv.setFloat32(16, 1.5, true);
    dv.setFloat32(20, 4.25, true);
    dv.setFloat32(24, 9.0, true);
    const compCsc = new Uint8Array(deflateSync(new Uint8Array(rawCsc)));
    const dec = core.decodeSparseCsc(compCsc);
    expect(dec.nnz).toBe(3);
    expect(dec.indices).toEqual([2, 17, 999]);
    expect(dec.values).toEqual([1.5, 4.25, 9.0]);

    // 3. RFC-4180 CSV columnar projection with embedded quotes and newlines
    const csv = 'id,gene,note\n1,TP53,"a, ""b"""\n2,EGFR,"line1\nline2"\n';
    const csvRes = core.parseCsvColumns(csv, ["gene", "note"]);
    expect(csvRes.n_rows).toBe(2);
    expect(csvRes.columns.gene).toEqual(["TP53", "EGFR"]);
    expect(csvRes.columns.note).toEqual(['a, "b"', "line1\nline2"]);

    // 4. Flat packed 2D R-Tree polygon query across 10,000 Visium-HD-like cells
    const polys = [];
    for (let gy = 0; gy < 100; gy++) {
      for (let gx = 0; gx < 100; gx++) {
        const x0 = gx * 5;
        const y0 = gy * 5;
        polys.push({
          bbox_pt: [x0, y0, x0 + 4, y0 + 4],
          ring_pt: [[x0, y0], [x0 + 4, y0], [x0 + 4, y0 + 4], [x0, y0 + 4]],
        });
      }
    }
    const ptHit = core.spatialQueryPolygons(polys, { point: [102, 52] });
    expect(ptHit.indices).toEqual([10 * 100 + 20]);
    const boxHit = core.spatialQueryPolygons(polys, { box: [100, 50, 114, 64] });
    expect(boxHit.count).toBe(9);

    // 5. SVG world indexing + Mathematical Fidelity Gate (PASS vs adversarial drift FAIL)
    const origSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200">
      <g id="L001"><rect x="20" y="20" width="160" height="160" style="fill: #EBEBEB; stroke: #333333;"/></g>
      <g id="L002"><circle data-gloss-el="E1" cx="60" cy="80" r="3" style="fill: #FF0000;"/></g>
    </svg>`;
    const tamperedSvg = origSvg.replace('cx="60"', 'cx="72"');
    const assetMap = {
      schema_version: "1.4.0",
      capture_id: "wasm_test_cap",
      scene: { role_contracts: { data_mark: { locked: ["geometry"], editable: [] } } },
      ir: {
        panels: [{ panel_id: "P1", bbox_pt: [20, 20, 180, 180] }],
        layers: [{ layer_id: 1, geom: "GeomPoint" }],
        scales: [
          {
            scale_id: "S1",
            aesthetic: "fill",
            scale_type: "discrete",
            field: "grp",
            map: [
              { domain: "A", value: "#FF0000" },
              { domain: "B", value: "#00AA00" },
            ],
          },
        ],
      },
      lineage: [
        { leaf_id: "L001", panel_id: "P1", semantic_role: "panel_frame" },
        { leaf_id: "L002", panel_id: "P1", layer_id: 1, semantic_role: "data_mark" },
      ],
    };
    const leaves = [
      { leaf_id: "L001", semantic_role: "panel_frame" },
      { leaf_id: "L002", semantic_role: "data_mark" },
    ];
    const elements = [{ element_id: "E1", leaf_id: "L002", tag: "circle" }];

    const passReceipt = core.verifyView({
      asset_map: assetMap,
      leaves,
      elements,
      orig_svg: origSvg,
      derived_svg: origSvg,
    });
    expect(passReceipt.ok).toBe(true);
    expect(passReceipt.gate_status).toBe("PASS");
    expect(passReceipt.engine_backend).toBe("wasm");
    expect(passReceipt.max_affine_residual_pt).toBe(0);

    const failReceipt = core.verifyView({
      asset_map: assetMap,
      leaves,
      elements,
      orig_svg: origSvg,
      derived_svg: tamperedSvg,
    });
    expect(failReceipt.ok).toBe(false);
    expect(failReceipt.gate_status).toBe("FAIL");
    expect(failReceipt.violations.some((v) => v.kind === "geometry_drift")).toBe(true);

    // 6. Perceptual PoV gate in WASM detects red/green CVD collision & gray panel_bg
    const pov = core.auditPerceptual({
      asset_map: assetMap,
      leaves,
      elements,
      svg: origSvg,
    });
    expect(pov.ok).toBe(true);
    expect(pov.perceptual_status).toBe("WARN");
    expect(pov.findings.some((f) => f.code === "PERCEPTUAL_CVD_COLLISION")).toBe(true);
    expect(pov.findings.some((f) => f.code === "PERCEPTUAL_CHROME_AND_LEGEND_FRICTION")).toBe(true);

    // 7. Layout algebra unified parser through GlossLayout -> GlossWasmCore
    const parsed = sb.GlossLayout.parseAlgebra("figure:sp4@0.65 | [inspector, *table:sp4.raw, graph]@0.35");
    expect(parsed.ok).toBe(true);
    expect(parsed.hasComposableViews).toBe(true);
    expect(parsed.figures).toEqual(["sp4"]);
    expect(parsed.tree.op).toBe("row");
    expect(parsed.tree.children[1].active).toBe(1);

    // 8. Label collision avoidance solver in WASM
    const solved = core.solveLabelCollisions({
      mode: "radial",
      width_pt: 300,
      height_pt: 200,
      obstacles: [[80, 80, 86, 86]],
      labels: [
        { eid: "T1", cur_bb: [80, 80, 110, 92], pb: [10, 10, 290, 190], cbox: [10, 10, 290, 190] },
        { eid: "T2", cur_bb: [82, 81, 112, 93], pb: [10, 10, 290, 190], cbox: [10, 10, 290, 190] },
      ],
    });
    expect(solved.moved_labels).toBeGreaterThanOrEqual(1);
  });

  test("built modular Web App exposes wasmUrl while keeping canvas-lite.html WASM-free and slim", () => {
    const manifestPath = resolve(CANVAS_DIR, "dist/webapp/manifest.json");
    const litePath = resolve(CANVAS_DIR, "dist/templates/canvas-lite.html");
    expect(existsSync(manifestPath)).toBe(true);
    expect(existsSync(litePath)).toBe(true);

    const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
    expect(manifest.files["assets/wasm/gloss_core.wasm"]).toBeDefined();
    const webappHtml = readFileSync(resolve(CANVAS_DIR, "dist/webapp/index.html"), "utf-8");
    expect(webappHtml).toContain("assets/wasm/gloss_core.wasm");

    const liteHtml = readFileSync(litePath, "utf-8");
    expect(Buffer.byteLength(liteHtml, "utf-8")).toBeLessThan(460_000);
    expect(liteHtml).not.toContain("__GLOSS_WASM_INLINE_B64__");
  });
});
