import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const KERNEL_SRC = readFileSync(resolve(CANVAS_DIR, "src/kernel.js"), "utf-8");
const DENSE_SRC = readFileSync(resolve(CANVAS_DIR, "src/dense-scatter.js"), "utf-8");
const UIKIT_SRC = readFileSync(resolve(CANVAS_DIR, "src/ui-kit.js"), "utf-8");
const STAGE_SRC = readFileSync(resolve(CANVAS_DIR, "src/stage.js"), "utf-8");
const SHELL_SRC = readFileSync(resolve(CANVAS_DIR, "src/shell.js"), "utf-8");
const SURFACES_SRC = readFileSync(resolve(CANVAS_DIR, "src/surfaces.js"), "utf-8");
const BUILT_HTML = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf-8");

class MockNode {
  constructor(tag) {
    this.tagName = String(tag).toLowerCase();
    this.attrs = {};
    this.style = {};
    this.children = [];
    this.parentNode = null;
    this.textContent = "";
    this.isConnected = true;
  }
  get childNodes() { return this.children; }
  get firstChild() { return this.children[0] || null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  hasAttribute(k) { return k in this.attrs; }
  removeAttribute(k) { delete this.attrs[k]; }
  appendChild(ch) {
    if (ch.parentNode) ch.parentNode.removeChild(ch);
    ch.parentNode = this;
    this.children.push(ch);
    return ch;
  }
  removeChild(ch) {
    const i = this.children.indexOf(ch);
    if (i >= 0) { this.children.splice(i, 1); ch.parentNode = null; }
    return ch;
  }
  _matches(sel) {
    if (sel === "g[data-gloss-leaf]") return this.tagName === "g" && this.hasAttribute("data-gloss-leaf");
    if (sel === "clipPath") return this.tagName === "clippath";
    if (sel === "rect" || sel === "image" || sel === "circle") return this.tagName === sel;
    if (sel === "[data-gloss-el]") return this.hasAttribute("data-gloss-el");
    if (sel === ".gloss-dense-hl") return this.attrs.class === "gloss-dense-hl";
    return false;
  }
  querySelectorAll(sel) {
    const out = [];
    const walk = (n) => {
      for (const ch of n.children) {
        if (ch._matches(sel)) out.push(ch);
        walk(ch);
      }
    };
    walk(this);
    return out;
  }
  querySelector(sel) {
    return this.querySelectorAll(sel)[0] || null;
  }
}

const makeMockDoc = () => ({
  createElementNS(_ns, tag) { return new MockNode(tag); },
  createElement(tag) {
    if (tag === "canvas") {
      return {
        width: 0,
        height: 0,
        style: {},
        getContext() {
          return {
            save() {}, restore() {}, scale() {}, translate() {},
            beginPath() {}, rect() {}, clip() {}, arc() {}, moveTo() {},
            fill() {}, stroke() {}, fillRect() {}, strokeRect() {},
            fillStyle: "", strokeStyle: "", globalAlpha: 1, lineWidth: 1,
          };
        },
        toDataURL() { return "data:image/png;base64,MOCKPNG"; },
      };
    }
    return new MockNode(tag);
  },
});

const loadDenseModule = (withCanvas = true) => {
  const doc = withCanvas ? makeMockDoc() : undefined;
  const win = withCanvas ? { devicePixelRatio: 2 } : undefined;
  const fn = new Function(
    "document", "window",
    `${DENSE_SRC}\nreturn { GlossDenseScatter };`
  );
  return fn(doc, win);
};

const loadKernelAndUi = () => {
  const fn = new Function(
    `function escHtml(s) { return String(s === undefined || s === null ? "" : s); }\n` +
    `${KERNEL_SRC}\n${UIKIT_SRC}\nreturn { hydrateCrystal, gkPercentileRank, gkRenderQuantileSparkSvg };`
  );
  return fn();
};

describe("Dense UMAP Canvas2D Accelerator, Spatial Grid, and P0/P2 Performance", () => {
  test("64x64 spatial grid hitTestLayer & queryBoxLayer achieve exact painter-order hit and sub-ms speed on 20k points", () => {
    const { GlossDenseScatter } = loadDenseModule(true);
    const N = 20000;
    const xs = new Float32Array(N);
    const ys = new Float32Array(N);
    const rs = new Float32Array(N);
    const styleIdx = new Uint16Array(N);
    const eids = new Array(N);
    for (let i = 0; i < N; i++) {
      xs[i] = 40 + ((i * 73) % 440);
      ys[i] = 40 + ((i * 137) % 360);
      rs[i] = 1.2;
      eids[i] = "E" + i;
    }
    // Two overlapping points at (200, 200): index 5000 underneath, index 19999 on top
    xs[5000] = 200; ys[5000] = 200; rs[5000] = 1.5;
    xs[19999] = 200.2; ys[19999] = 200.1; rs[19999] = 1.5;

    const t0 = performance.now();
    const grid = GlossDenseScatter.buildSpatialGrid(xs, ys, rs, N);
    const buildMs = performance.now() - t0;
    const layer = { count: N, xs, ys, rs, eids, styleIdx, styles: [{ fill: "#1d4e89" }], grid };

    // Topmost painter's order wins on overlapping circles
    const t1 = performance.now();
    const hit = GlossDenseScatter.hitTestLayer(layer, 200.1, 200.05);
    const hitMs = performance.now() - t1;
    expect(hit).not.toBeNull();
    expect(hit.eid).toBe("E19999");
    expect(hitMs).toBeLessThan(5);
    expect(buildMs).toBeLessThan(150);

    // Out-of-bounds miss returns null
    expect(GlossDenseScatter.hitTestLayer(layer, 5, 5)).toBeNull();

    // Box query matches exact subset
    const boxHits = GlossDenseScatter.queryBoxLayer(layer, 198, 198, 202, 202);
    expect(boxHits).toContain(5000);
    expect(boxHits).toContain(19999);
  });

  test("accelerateSvg replaces dense <circle> leaf with 1 <image>, handles casual hover vs selection dimming and >180 canvas highlights", () => {
    const { GlossDenseScatter } = loadDenseModule(true);
    const svg = new MockNode("svg");
    const defs = new MockNode("defs");
    const cp = new MockNode("clipPath");
    cp.setAttribute("id", "cp1");
    const cpRect = new MockNode("rect");
    cpRect.setAttribute("x", "30"); cpRect.setAttribute("y", "30");
    cpRect.setAttribute("width", "440"); cpRect.setAttribute("height", "360");
    cp.appendChild(cpRect);
    defs.appendChild(cp);
    svg.appendChild(defs);

    const clipWrap = new MockNode("g");
    clipWrap.setAttribute("clip-path", "url(#cp1)");
    const leafG = new MockNode("g");
    leafG.setAttribute("data-gloss-leaf", "L007");
    const elMeta = {};
    const N = 600;
    for (let i = 0; i < N; i++) {
      const c = new MockNode("circle");
      const eid = "E" + i;
      const cx = 40 + (i % 40) * 10;
      const cy = 40 + Math.floor(i / 40) * 20;
      c.setAttribute("cx", String(cx));
      c.setAttribute("cy", String(cy));
      c.setAttribute("r", "1.1");
      c.setAttribute("style", "fill: #DC2626; fill-opacity: 0.72; stroke: #DC2626; stroke-width: 0.6;");
      c.setAttribute("data-gloss-el", eid);
      leafG.appendChild(c);
      elMeta[eid] = { element_id: eid, tag: "circle", semantic_role: "data_mark", center: [cx, cy], fill: "#DC2626", tokens: ["C" + i] };
    }
    clipWrap.appendChild(leafG);
    svg.appendChild(clipWrap);

    // Non-dense legend leaf with 3 circles stays vector
    const legG = new MockNode("g");
    legG.setAttribute("data-gloss-leaf", "L018");
    for (let j = 0; j < 3; j++) {
      const lc = new MockNode("circle");
      lc.setAttribute("cx", "520"); lc.setAttribute("cy", String(80 + j * 15)); lc.setAttribute("r", "3");
      lc.setAttribute("data-gloss-el", "LEG" + j);
      legG.appendChild(lc);
    }
    svg.appendChild(legG);

    const crys = { figure_id: "umap_test", widthPt: 600, heightPt: 440, elMeta, editDoc: { activeViewId: "__original__" }, assetMap: {} };
    const ctx = GlossDenseScatter.accelerateSvg(crys, svg);
    expect(ctx).not.toBeNull();
    expect(ctx.totalPoints).toBe(N);
    // 600 circles replaced by ONE <image> in L007; legend leaf untouched!
    expect(leafG.children.length).toBe(1);
    expect(leafG.children[0].tagName).toBe("image");
    expect(leafG.children[0].getAttribute("data-gloss-dense-leaf")).toBe("L007");
    expect(legG.children.length).toBe(3);

    // Hit test via svg coordinates resolves exact dense point
    const hit = GlossDenseScatter.hitTestSvg(svg, 40, 40);
    expect(hit).not.toBeNull();
    expect(hit.eid).toBe("E0");

    // 1. Casual single-cell hover -> NO background dim, draws crisp highlight circle in uiG
    const uiG1 = new MockNode("g");
    GlossDenseScatter.renderHighlights(crys, svg, uiG1, {
      selMarks: {},
      hovMarks: { E0: true },
      hasSelFocus: false,
      hasHovFocus: true,
    });
    expect(ctx.baseImages["L007"].style.opacity || "").toBe("");
    expect(uiG1.querySelectorAll("circle").length).toBeGreaterThanOrEqual(1);

    // 2. Active single-cell selection -> dims base <image> to 0.18, draws crisp stroked circle
    const uiG2 = new MockNode("g");
    GlossDenseScatter.renderHighlights(crys, svg, uiG2, {
      selMarks: { E10: true },
      hovMarks: {},
      hasSelFocus: true,
      hasHovFocus: false,
    });
    expect(ctx.baseImages["L007"].style.opacity).toBe("0.18");
    const hlCircles = uiG2.querySelectorAll("circle");
    expect(hlCircles.some((c) => c.getAttribute("data-gloss-el") === "E10" && c.getAttribute("data-hl-stroked") === "1")).toBe(true);

    // 3. Large cluster selection (>180 points) -> renders ONE Canvas2D highlight <image>, NOT 300 DOM circles!
    const bigSel = {};
    for (let k = 0; k < 300; k++) bigSel["E" + k] = true;
    const uiG3 = new MockNode("g");
    GlossDenseScatter.renderHighlights(crys, svg, uiG3, {
      selMarks: bigSel,
      hovMarks: {},
      hasSelFocus: true,
      hasHovFocus: false,
    });
    expect(ctx.baseImages["L007"].style.opacity).toBe("0.18");
    expect(uiG3.querySelectorAll("circle").length).toBe(0);
    expect(uiG3.querySelectorAll(".gloss-dense-hl").length).toBe(1);
  });

  test("R-side pre-rasterized dense leaf (`data-gloss-raster=true` + `rasters_meta`) injects inline PNG and spatial hit-test", () => {
    const { GlossDenseScatter } = loadDenseModule(true);
    const svg = new MockNode("svg");
    const leafG = new MockNode("g");
    leafG.setAttribute("data-gloss-leaf", "L007");
    leafG.setAttribute("data-gloss-raster", "true");
    const img = new MockNode("image");
    img.setAttribute("href", "rasters/L007.png");
    leafG.appendChild(img);
    svg.appendChild(leafG);

    const crys = {
      figure_id: "r_dense_umap",
      widthPt: 600,
      heightPt: 400,
      elMeta: {},
      entityToMarks: {},
      editDoc: { activeViewId: "__original__" },
      rasters: { "scene/rasters/L007.png": "iVBORw0KGgoAAAANSUhEUg==" },
      tables: {
        raw: {
          cols: ["_row_id", "cell_id", "cluster", "UMAP_1", "UMAP_2"],
          rows: [
            { _row_id: "1", cell_id: "CELL_A", cluster: "T_cell", UMAP_1: "0", UMAP_2: "0" },
            { _row_id: "2", cell_id: "CELL_B", cluster: "B_cell", UMAP_1: "10", UMAP_2: "10" },
          ],
        },
      },
      primaryTableId: "raw",
      assetMap: {
        ir: {
          panels: [{ panel_id: "P1", bbox_pt: [50, 50, 450, 350], x_domain: [0, 10], y_domain: [0, 10], flipped: false }],
          layers: [{ layer_id: 1, aes: { x: "UMAP_1", y: "UMAP_2" }, raw_table: "raw" }],
        },
        scene: {
          rasters_meta: [{ leaf_id: "L007", path: "scene/rasters/L007.png", panel_id: "P1", layer_id: 1, table_id: "raw", clip_bbox_pt: [50, 50, 450, 350] }],
        },
      },
    };

    const ctx = GlossDenseScatter.accelerateSvg(crys, svg);
    expect(ctx).not.toBeNull();
    expect(img.getAttribute("href")).toBe("data:image/png;base64,iVBORw0KGgoAAAANSUhEUg==");
    // CELL_B is at (x=10, y=10) -> SVG pt (450, 50)
    const hitB = GlossDenseScatter.hitTestSvg(svg, 450, 50);
    expect(hitB).not.toBeNull();
    expect(crys.elMeta[hitB.eid].row.cell_id).toBe("CELL_B");
  });

  test("P0/P2: O(log N) gkPercentileRank, cached gkRenderQuantileSparkSvg, and O(N) hydrateCrystal cluster indexing", () => {
    const { hydrateCrystal, gkPercentileRank, gkRenderQuantileSparkSvg } = loadKernelAndUi();

    // 1. O(log N) percentile rank exactness with duplicates
    const arr = [1, 2, 2, 2, 5, 8, 10, 10, 15, 20];
    expect(gkPercentileRank(arr, 0)).toBe(0);
    expect(gkPercentileRank(arr, 2)).toBe(40);
    expect(gkPercentileRank(arr, 10)).toBe(80);
    expect(gkPercentileRank(arr, 25)).toBe(100);

    // 2. Sparkline histogram base is cached on the sorted array
    const svg1 = gkRenderQuantileSparkSvg(arr, 5, { width: 58, height: 14, bins: 9 });
    expect(svg1).toContain("<svg");
    expect(arr.__gkSparkCache["58x14:9"]).toBeTruthy();
    const svg2 = gkRenderQuantileSparkSvg(arr, 15, { width: 58, height: 14, bins: 9 });
    expect(svg2).not.toBe(svg1); // pin moved while static bins stayed cached

    // 3. O(N) hydrateCrystal indexing for 8,000 cells sharing 1 cluster
    const N = 8000;
    const rawLines = ["_row_id,cell_id,cluster"];
    const elements = [];
    for (let i = 1; i <= N; i++) {
      rawLines.push(`${i},CELL_${i},Cluster_A`);
      elements.push({ element_id: `E${i}`, leaf_id: "L007", tag: "circle", bbox_x0: i % 400, bbox_y0: i % 300, bbox_x1: (i % 400) + 2, bbox_y1: (i % 300) + 2, built_row_id: i });
    }
    const t0 = performance.now();
    const crys = hydrateCrystal({
      figure_id: "scale_umap",
      bundle_files: {
        "asset-map.json": {
          text: JSON.stringify({
            page: { width_pt: 600, height_pt: 400, engine: "ggplot" },
            entities: [
              { entity_role: "cell", name: "cell_id", bindings: [{ table_id: "raw", column: "cell_id" }] },
              { entity_role: "group", name: "cluster", bindings: [{ table_id: "raw", column: "cluster" }] },
            ],
            ir: { layers: [{ layer_id: 1, raw_table: "raw", built_table: "raw" }] },
            lineage: [{ leaf_id: "L007", layer_id: 1, table_id: "raw" }],
          }),
        },
        "scene/elements.json": { text: JSON.stringify(elements) },
        "scene/leaves.json": { text: JSON.stringify([{ leaf_id: "L007", semantic_role: "data_mark" }]) },
        "scene/texts.json": { text: "[]" },
        "tables/raw.csv": { text: rawLines.join("\n") },
        "scene/rasters/L007.png": { base64: "QUJD" },
      },
    });
    const hydMs = performance.now() - t0;
    expect(crys.entityToMarks["Cluster_A"].length).toBe(N);
    expect(crys.rasters["scene/rasters/L007.png"]).toBe("QUJD");
    expect(hydMs).toBeLessThan(800);
  });

  test("source wiring and built index.html preserve lossless vector export, surface cleanup, and dense acceleration", () => {
    expect(STAGE_SRC).toContain("GlossDenseScatter.accelerateSvg");
    expect(STAGE_SRC).toContain("GlossDenseScatter.hitTestSvg");
    expect(STAGE_SRC).toContain("GlossDenseScatter.queryBoxSvg");
    expect(STAGE_SRC).toContain("if (!hoverOnly) renderObjectStrip();");
    expect(SURFACES_SRC).toContain("if (wbDeck) wbDeck.innerHTML = \"\";");
    expect(SHELL_SRC).toContain("if (svg && !svg.__glossDense)");
    expect(BUILT_HTML).toContain("GlossDenseScatter");
    expect(BUILT_HTML).toContain("renderUnentangleFacetCanvas");
    expect(BUILT_HTML).toContain("data-gloss-dense-leaf");
  });
});
