import { describe, expect, test } from "bun:test";
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const KERNEL_SRC = readFileSync(resolve(CANVAS_DIR, "src/kernel.js"), "utf-8");
const ICONS_SRC = readFileSync(resolve(CANVAS_DIR, "src/icons.js"), "utf-8");
const STUDIO_SRC = readFileSync(resolve(CANVAS_DIR, "src/editor-studio.js"), "utf-8");

/* Minimal SVG DOM shim for deterministic headless testing of SVG mutation, rich <tspan>, overlays & Plate Composer */
function createMiniDom() {
  class MiniStyle {
    constructor() { this._map = {}; }
    setProperty(k, v) {
      if (v === null || v === undefined || v === "") delete this._map[k];
      else this._map[k] = String(v);
    }
    removeProperty(k) { delete this._map[k]; }
    getPropertyValue(k) { return this._map[k] || ""; }
    get fill() { return this._map.fill || ""; }
    set fill(v) { this.setProperty("fill", v); }
    get stroke() { return this._map.stroke || ""; }
    set stroke(v) { this.setProperty("stroke", v); }
    get fontSize() { return this._map["font-size"] || ""; }
    set fontSize(v) { this.setProperty("font-size", v); }
    get fontWeight() { return this._map["font-weight"] || ""; }
    set fontWeight(v) { this.setProperty("font-weight", v); }
    get fontStyle() { return this._map["font-style"] || ""; }
    set fontStyle(v) { this.setProperty("font-style", v); }
    get fontFamily() { return this._map["font-family"] || ""; }
    set fontFamily(v) { this.setProperty("font-family", v); }
    get textAnchor() { return this._map["text-anchor"] || ""; }
    set textAnchor(v) { this.setProperty("text-anchor", v); }
    get display() { return this._map.display || ""; }
    set display(v) { this.setProperty("display", v); }
    get opacity() { return this._map.opacity || ""; }
    set opacity(v) { this.setProperty("opacity", v); }
    get paintOrder() { return this._map["paint-order"] || ""; }
    set paintOrder(v) { this.setProperty("paint-order", v); }
    get strokeWidth() { return this._map["stroke-width"] || ""; }
    set strokeWidth(v) { this.setProperty("stroke-width", v); }
    toCssText() {
      return Object.entries(this._map).map(([k, v]) => `${k}: ${v}`).join("; ");
    }
  }

  class MiniEl {
    constructor(tag) {
      this.tagName = tag;
      this.attrs = {};
      this.children = [];
      this.parentNode = null;
      this._text = "";
      this.style = new MiniStyle();
      this._listeners = {};
    }
    get firstChild() { return this.children[0] || null; }
    get textContent() {
      if (this.children.length) return this.children.map((c) => c.textContent).join("");
      return this._text;
    }
    set textContent(v) {
      this.children = [];
      this._text = String(v === null || v === undefined ? "" : v);
    }
    setAttribute(k, v) {
      if (k === "style") {
        String(v || "").split(";").forEach((pair) => {
          const i = pair.indexOf(":");
          if (i > 0) this.style.setProperty(pair.slice(0, i).trim(), pair.slice(i + 1).trim());
        });
      }
      this.attrs[k] = String(v);
    }
    setAttributeNS(_ns, k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
    getAttributeNS(_ns, k) { return this.getAttribute(k); }
    hasAttribute(k) { return k in this.attrs; }
    removeAttribute(k) { delete this.attrs[k]; }
    appendChild(ch) {
      if (ch.parentNode) ch.parentNode.removeChild(ch);
      ch.parentNode = this;
      this.children.push(ch);
      return ch;
    }
    insertBefore(ch, ref) {
      if (ch.parentNode) ch.parentNode.removeChild(ch);
      ch.parentNode = this;
      const idx = ref ? this.children.indexOf(ref) : -1;
      if (idx >= 0) this.children.splice(idx, 0, ch);
      else this.children.push(ch);
      return ch;
    }
    removeChild(ch) {
      const i = this.children.indexOf(ch);
      if (i >= 0) this.children.splice(i, 1);
      ch.parentNode = null;
    }
    remove() { if (this.parentNode) this.parentNode.removeChild(this); }
    addEventListener(ev, fn) { (this._listeners[ev] = this._listeners[ev] || []).push(fn); }
    cloneNode(deep) {
      const cp = new MiniEl(this.tagName);
      cp.attrs = Object.assign({}, this.attrs);
      cp._text = this._text;
      cp.style._map = Object.assign({}, this.style._map);
      if (deep) this.children.forEach((c) => cp.appendChild(c.cloneNode(true)));
      return cp;
    }
    matches(sel) {
      const s = sel.trim();
      if (s.startsWith("#")) return this.attrs.id === s.slice(1);
      const attrM = s.match(/^([a-zA-Z0-9_-]*)\[([a-zA-Z0-9_-]+)(?:="([^"]*)")?\]$/);
      if (attrM) {
        if (attrM[1] && this.tagName.toLowerCase() !== attrM[1].toLowerCase()) return false;
        if (attrM[3] !== undefined) return this.attrs[attrM[2]] === attrM[3];
        return attrM[2] in this.attrs;
      }
      return this.tagName.toLowerCase() === s.toLowerCase();
    }
    closest(sel) {
      let cur = this;
      while (cur) {
        if (cur.matches(sel)) return cur;
        cur = cur.parentNode;
      }
      return null;
    }
    querySelectorAll(sel) {
      const parts = sel.split(",").map((x) => x.trim()).filter(Boolean);
      const out = [];
      const walk = (n) => {
        for (const ch of n.children) {
          if (parts.some((p) => ch.matches(p))) out.push(ch);
          walk(ch);
        }
      };
      walk(this);
      return out;
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
    toXml() {
      const attrsObj = Object.assign({}, this.attrs);
      const css = this.style.toCssText();
      if (css) attrsObj.style = css;
      const aStr = Object.entries(attrsObj).map(([k, v]) => ` ${k}="${String(v).replace(/"/g, "&quot;")}"`).join("");
      if (!this.children.length && !this._text) return `<${this.tagName}${aStr}/>`;
      const inner = this.children.length ? this.children.map((c) => c.toXml()).join("") : this._text;
      return `<${this.tagName}${aStr}>${inner}</${this.tagName}>`;
    }
  }

  const doc = {
    createElementNS: (_ns, tag) => new MiniEl(tag),
    createElement: (tag) => new MiniEl(tag),
    getElementById: () => null,
    querySelector: () => null,
    querySelectorAll: () => [],
  };
  return { MiniEl, document: doc, XMLSerializer: class { serializeToString(n) { return n.toXml(); } } };
}

function loadStudioRuntime(dom) {
  const fn = new Function(
    "window", "document", "XMLSerializer", "btoa",
    `
    ${ICONS_SRC}
    ${KERNEL_SRC}
    function applyEditDocToSvg(crys, svg) { GlossEditorStudio.applyToSvg(crys, svg); }
    function renderSvgOverlays() {}
    function updateUndoRedoButtons() {}
    function renderDock() {}
    function renderTopbar() {}
    function renderStage() {}
    function renderAll() {}
    function syncEnvelopeFromState() {}
    function showToast() {}
    function triggerDownload() {}
    function isWhiteHaloText() { return false; }
    function isPureNumericLabel(s) { return /^[+-]?\\d/.test(String(s || "")); }
    function getSelectedTextIds() { return []; }
    function alignSelectedTexts() { return false; }
    function getCleanActiveSvgString() { return ""; }
    function getActiveSvgMarkup(c) { return c.origSvg || ""; }
    function prepareSafeSvgViewport() {}
    var _svgMountCache = {};
    ${STUDIO_SRC}
    return { state, defaultEditDoc, ensureEditDocShape, GlossEditorStudio };
    `
  );
  return fn({}, dom.document, dom.XMLSerializer, (s) => Buffer.from(s, "binary").toString("base64"));
}

function makeFixtureCrystal(dom, defaultEditDoc) {
  const { MiniEl } = dom;
  const svg = new MiniEl("svg");
  svg.setAttribute("viewBox", "0 0 400 300");

  // Panel background & frame
  const gBg = new MiniEl("g"); gBg.setAttribute("data-gloss-leaf", "L_bg");
  const rBg = new MiniEl("rect"); rBg.setAttribute("data-gloss-el", "E_bg"); rBg.setAttribute("x", "40"); rBg.setAttribute("y", "20"); rBg.setAttribute("width", "260"); rBg.setAttribute("height", "220"); rBg.setAttribute("style", "fill: #EBEBEB; stroke: #333333; stroke-width: 0.75;");
  gBg.appendChild(rBg); svg.appendChild(gBg);

  // Minor grid
  const gGrid = new MiniEl("g"); gGrid.setAttribute("data-gloss-leaf", "L_grid_minor");
  const lnG = new MiniEl("line"); lnG.setAttribute("data-gloss-el", "E_gm1"); lnG.setAttribute("x1", "40"); lnG.setAttribute("y1", "100"); lnG.setAttribute("x2", "300"); lnG.setAttribute("y2", "100"); lnG.setAttribute("style", "stroke: #FFFFFF; stroke-width: 0.4;");
  gGrid.appendChild(lnG); svg.appendChild(gGrid);

  // Data marks (2 groups: Control & Treated)
  const gMarks = new MiniEl("g"); gMarks.setAttribute("data-gloss-leaf", "L_pts");
  const c1 = new MiniEl("circle"); c1.setAttribute("data-gloss-el", "E_p1"); c1.setAttribute("cx", "100.00"); c1.setAttribute("cy", "150.00"); c1.setAttribute("r", "3.00"); c1.setAttribute("style", "fill: #F8766D; stroke: #F8766D; stroke-width: 0.7;");
  const c2 = new MiniEl("circle"); c2.setAttribute("data-gloss-el", "E_p2"); c2.setAttribute("cx", "220.00"); c2.setAttribute("cy", "90.00"); c2.setAttribute("r", "3.00"); c2.setAttribute("style", "fill: #00BFC4; stroke: #00BFC4; stroke-width: 0.7;");
  gMarks.appendChild(c1); gMarks.appendChild(c2); svg.appendChild(gMarks);

  // Legend group
  const gLeg = new MiniEl("g"); gLeg.setAttribute("data-gloss-leaf", "L_leg");
  const sw1 = new MiniEl("circle"); sw1.setAttribute("data-gloss-el", "E_sw1"); sw1.setAttribute("cx", "330"); sw1.setAttribute("cy", "110"); sw1.setAttribute("r", "3.00"); sw1.setAttribute("style", "fill: #F8766D; stroke: #F8766D;");
  const sw2 = new MiniEl("circle"); sw2.setAttribute("data-gloss-el", "E_sw2"); sw2.setAttribute("cx", "330"); sw2.setAttribute("cy", "130"); sw2.setAttribute("r", "3.00"); sw2.setAttribute("style", "fill: #00BFC4; stroke: #00BFC4;");
  gLeg.appendChild(sw1); gLeg.appendChild(sw2); svg.appendChild(gLeg);

  // Texts: plot title + locked axis tick
  const gTitle = new MiniEl("g"); gTitle.setAttribute("data-gloss-leaf", "L_title");
  const tTitle = new MiniEl("text"); tTitle.setAttribute("data-gloss-el", "E_title"); tTitle.setAttribute("x", "40"); tTitle.setAttribute("y", "14"); tTitle.setAttribute("style", "font-size: 12px; fill: #000000;"); tTitle.textContent = "Original Title";
  gTitle.appendChild(tTitle); svg.appendChild(gTitle);

  const gTick = new MiniEl("g"); gTick.setAttribute("data-gloss-leaf", "L_tick");
  const tTick = new MiniEl("text"); tTick.setAttribute("data-gloss-el", "E_tick1"); tTick.setAttribute("x", "100"); tTick.setAttribute("y", "255"); tTick.setAttribute("style", "font-size: 8px; fill: #4D4D4D;"); tTick.textContent = "100";
  gTick.appendChild(tTick); svg.appendChild(gTick);

  const crys = {
    figure_id: "fig_test",
    displayName: "Test Figure",
    capture_id: "sha256:test123",
    schema_version: "1.3.0",
    widthPt: 400,
    heightPt: 300,
    origSvg: svg.toXml(),
    editDoc: defaultEditDoc(),
    assetMap: {
      ir: {
        panels: [{ panel_id: "P1", bbox_pt: [40, 20, 300, 240] }],
        scales: [
          {
            scale_id: "S_col",
            semantic_key: "colour:group",
            aesthetic: "colour",
            scale_type: "discrete",
            field: "group",
            map: [
              { domain: "Control", label: "Control", value: "#F8766D" },
              { domain: "Treated", label: "Treated", value: "#00BFC4" },
            ],
          },
        ],
        guides: {
          leaf_ids: ["L_leg"],
          bbox_pt: [320, 100, 385, 145],
          entries: [
            {
              guide_id: "G1",
              kind: "legend",
              scale_id: "S_col",
              scale_ids: ["S_col"],
              aesthetics: ["colour", "size"],
              leaf_ids: ["L_leg"],
              items: [
                { domain: "Control", swatch_elements: ["E_sw1"] },
                { domain: "Treated", swatch_elements: ["E_sw2"] },
              ],
            },
          ],
        },
      },
    },
    leafById: {
      L_bg: { leaf_id: "L_bg", semantic_role: "panel_frame", panel_id: "P1" },
      L_grid_minor: { leaf_id: "L_grid_minor", semantic_role: "panel_grid", layout_slot: "panel.grid.minor" },
      L_pts: { leaf_id: "L_pts", semantic_role: "data_mark", panel_id: "P1" },
      L_leg: { leaf_id: "L_leg", semantic_role: "guide_key" },
      L_title: { leaf_id: "L_title", semantic_role: "plot_title" },
      L_tick: { leaf_id: "L_tick", semantic_role: "axis_tick", edit_policy: "geometry_locked" },
    },
    leafToLineage: {},
    layerById: {},
    elMeta: {
      E_bg: { element_id: "E_bg", leaf_id: "L_bg", tag: "rect", semantic_role: "panel_frame" },
      E_gm1: { element_id: "E_gm1", leaf_id: "L_grid_minor", tag: "line", semantic_role: "panel_grid" },
      E_p1: { element_id: "E_p1", leaf_id: "L_pts", tag: "circle", semantic_role: "data_mark", edit_policy: "geometry_locked", center: [100, 150], color_token: "S_col::Control", primary_token: "S01" },
      E_p2: { element_id: "E_p2", leaf_id: "L_pts", tag: "circle", semantic_role: "data_mark", edit_policy: "geometry_locked", center: [220, 90], color_token: "S_col::Treated", primary_token: "S02" },
      E_sw1: { element_id: "E_sw1", leaf_id: "L_leg", tag: "circle", semantic_role: "guide_key", color_token: "S_col::Control" },
      E_sw2: { element_id: "E_sw2", leaf_id: "L_leg", tag: "circle", semantic_role: "guide_key", color_token: "S_col::Treated" },
      E_title: { element_id: "E_title", leaf_id: "L_title", tag: "text", semantic_role: "plot_title", edit_policy: "movable", text: "Original Title", center: [80, 14] },
      E_tick1: { element_id: "E_tick1", leaf_id: "L_tick", tag: "text", semantic_role: "axis_tick", edit_policy: "geometry_locked", text: "100", anchor_x: 100, anchor_y: 255, center: [100, 255] },
    },
  };
  return { crys, svg, nodes: { rBg, lnG, c1, c2, sw1, sw2, gLeg, tTitle, tTick } };
}

describe("GlossEditorStudio (P0 Publication Studio, P1 Annotations, P3 Spec Compiler, P2 Plate Composer)", () => {
  test("P0: atomic discrete palette remapping, chrome L-axes, mark sizing/hollow rings & strict Data-Rail red line", () => {
    const dom = createMiniDom();
    const { defaultEditDoc, GlossEditorStudio } = loadStudioRuntime(dom);
    const { crys, svg, nodes } = makeFixtureCrystal(dom, defaultEditDoc);

    crys.editDoc.paletteOverrides.preset = "okabe-ito";
    crys.editDoc.chrome.panelBg = "#FFFFFF";
    crys.editDoc.chrome.frameMode = "l_axes";
    crys.editDoc.chrome.minorGrid = "hide";
    crys.editDoc.marks.pointScale = 1.5;
    crys.editDoc.marks.hollowMarks = true;
    crys.editDoc.legend.dx = -40;
    crys.editDoc.legend.dy = 15;
    crys.editDoc.globalTypography.roleStyles = { axis_tick: { fontSize: 7.5, rotation: -45 } };
    // Even if someone injects a malicious textOverride on locked axis_tick, Studio MUST refuse to alter tick text!
    crys.editDoc.textOverrides.E_tick1 = "9999";

    GlossEditorStudio.applyToSvg(crys, svg);

    // 1. Atomic mark + legend palette sync (Okabe-Ito #0072B2 & #D55E00) + hollow rings
    expect(nodes.c1.style.stroke).toBe("#0072B2");
    expect(nodes.sw1.style.stroke).toBe("#0072B2");
    expect(nodes.c2.style.stroke).toBe("#D55E00");
    expect(nodes.sw2.style.stroke).toBe("#D55E00");
    expect(nodes.c1.style.fill).toBe("none");
    expect(nodes.sw1.style.fill).toBe("none");

    // 2. Data coordinates 100% LOCKED (cx/cy untouched!), radius scaled 1.5x (3 -> 4.5)
    expect(nodes.c1.getAttribute("cx")).toBe("100.00");
    expect(nodes.c1.getAttribute("cy")).toBe("150.00");
    expect(nodes.c1.getAttribute("r")).toBe("4.50");
    expect(nodes.sw1.getAttribute("r")).toBe("4.50");

    // 3. Chrome white bg, L-axes overlay, minor grid hidden
    expect(nodes.rBg.style.fill).toBe("#FFFFFF");
    expect(nodes.lnG.style.getPropertyValue("stroke-opacity")).toBe("0");
    expect(svg.querySelector("#gloss-studio-l-axes")).not.toBeNull();

    // 4. Whole-legend move applied cleanly
    expect(nodes.gLeg.getAttribute("transform")).toContain("translate(-40.00,15.00)");

    // 5. Strict Red Line on axis_tick: text content STILL "100", style & anchor-preserving rotation applied!
    expect(nodes.tTick.textContent).toBe("100");
    expect(nodes.tTick.style.fontSize).toBe("7.50px");
    expect(nodes.tTick.getAttribute("transform")).toContain("rotate(-45.0,100.00,255.00)");
    expect(nodes.tTick.style.textAnchor).toBe("end");
  });

  test("P0: zero-dependency pure-JS PNG ramp encoder emits valid PNG data URI", () => {
    const dom = createMiniDom();
    const { GlossEditorStudio } = loadStudioRuntime(dom);
    const uri = GlossEditorStudio.encodeVerticalRampPngDataUri(["#440154", "#21918C", "#FDE725"], 32, false);
    expect(uri.startsWith("data:image/png;base64,")).toBe(true);
    const raw = Buffer.from(uri.slice("data:image/png;base64,".length), "base64");
    expect(Array.from(raw.subarray(0, 8))).toEqual([137, 80, 78, 71, 13, 10, 26, 10]);
    expect(raw.toString("ascii", 12, 16)).toBe("IHDR");
    expect(raw.includes(Buffer.from("IDAT"))).toBe(true);
    expect(raw.includes(Buffer.from("IEND"))).toBe(true);
  });

  test("P1: scientific rich text (<tspan>), significance brackets, shapes, free texts & stripped-ID vector Inset Zoom", () => {
    const dom = createMiniDom();
    const { defaultEditDoc, GlossEditorStudio } = loadStudioRuntime(dom);
    const { crys, svg, nodes } = makeFixtureCrystal(dom, defaultEditDoc);

    crys.editDoc.textOverrides.E_title = "*TP53* expression\n*P* = 1.4 × 10^-4^ (log_2_FC)";
    crys.editDoc.brackets.push({ id: "BR1", x1: 100, x2: 220, y: 65, tipH1: 6, tipH2: 8, label: "*** (*P* < 10^-3^)", color: "#131822", strokeWidth: 1.1, fontSize: 9.0, style: "square" });
    crys.editDoc.shapes.push({ id: "SH1", kind: "rect", x: 80, y: 120, w: 50, h: 50, fill: "#1d4e89", fillOpacity: 0.12, stroke: "#1d4e89", strokeWidth: 1.2 });
    crys.editDoc.freeTexts.push({ id: "FT1", x: 55, y: 40, text: "**n = 36**", fontSize: 9, fill: "#131822" });
    crys.editDoc.insets.push({ id: "IN1", panelId: "P1", srcBox: [85, 135, 120, 165], dstBox: [200, 30, 290, 95], borderColor: "#334155", showConnectors: true });

    GlossEditorStudio.applyToSvg(crys, svg);

    // Rich multiline <tspan> verification on title
    const tspans = nodes.tTitle.querySelectorAll("tspan");
    expect(tspans.length).toBeGreaterThanOrEqual(6);
    expect(tspans.some((sp) => sp.getAttribute("font-style") === "italic" && sp.textContent === "TP53")).toBe(true);
    expect(tspans.some((sp) => sp.getAttribute("font-size") === "0.72em" && sp.textContent === "-4")).toBe(true);
    expect(tspans.some((sp) => sp.getAttribute("font-size") === "0.72em" && sp.textContent === "2")).toBe(true);

    // Overlays mounted cleanly
    expect(svg.querySelector("#gloss-studio-brackets")).not.toBeNull();
    expect(svg.querySelector("#gloss-studio-shapes")).not.toBeNull();
    expect(svg.querySelector("#gloss-studio-freetexts")).not.toBeNull();
    const insetG = svg.querySelector("#gloss-studio-insets");
    expect(insetG).not.toBeNull();
    // Inset MUST strip data-gloss-leaf & data-gloss-el from cloned marks so fidelity_gate never sees duplicate marks!
    expect(insetG.querySelectorAll("[data-gloss-leaf]").length).toBe(0);
    expect(insetG.querySelectorAll("[data-gloss-el]").length).toBe(0);
    // Inset MUST use strictly isotropic single-argument scale(s) so circles never stretch into ovals!
    const tfNode = insetG.querySelectorAll("g").find((n) => (n.getAttribute("transform") || "").includes("scale("));
    expect(tfNode).toBeDefined();
    expect(tfNode.getAttribute("transform")).toMatch(/scale\(\d+\.\d+\)/);
    expect(tfNode.getAttribute("transform")).not.toMatch(/scale\([^)]*,[^)]*\)/);
  });

  test("P3: compileToViewSpec translates editDoc into replayable semantic operations without locked mutations", () => {
    const dom = createMiniDom();
    const { defaultEditDoc, GlossEditorStudio } = loadStudioRuntime(dom);
    const { crys } = makeFixtureCrystal(dom, defaultEditDoc);

    crys.editDoc.physicalSize = { preset: "nature-double", width_mm: 183, height_mm: 137.3 };
    crys.editDoc.paletteOverrides.preset = "okabe-ito";
    crys.editDoc.chrome.frameMode = "l_axes";
    crys.editDoc.marks.pointScale = 1.3;
    crys.editDoc.marks.opacity = 0.8;
    crys.editDoc.legend.dx = -20;
    crys.editDoc.textOverrides.E_title = "Updated *TP53* Title";
    crys.editDoc.textOverrides.E_tick1 = "FORBIDDEN_TICK_EDIT";
    crys.editDoc.brackets.push({ id: "BR1", x1: 90, x2: 210, y: 60, tipH1: 6, tipH2: 6, label: "**" });

    const spec = GlossEditorStudio.compileToViewSpec(crys, { viewId: "nature-polished" });
    expect(spec.format).toBe("gloss-view-spec");
    expect(spec.view_id).toBe("nature-polished");
    const opNames = spec.operations.map((o) => o.op);
    expect(opNames).toContain("set_canvas_physical_size");
    expect(opNames).toContain("style_chrome");
    expect(opNames).toContain("remap_palette");
    expect(opNames).toContain("resize_points");
    expect(opNames).toContain("style_marks");
    expect(opNames).toContain("move_guide");
    expect(opNames).toContain("edit_text_content");
    expect(opNames).toContain("add_significance_bracket");
    // Locked axis_tick text edit MUST NOT be emitted!
    const textEdits = spec.operations.filter((o) => o.op === "edit_text_content");
    expect(textEdits.length).toBe(1);
    expect(textEdits[0].semantic_role).toBe("plot_title");
    expect(textEdits[0].orig_text).toBe("Original Title");
  });

  test("P2: composePlateSvg composes multiple figures with ID namespacing, physical mm sizing, unified font pt & A/B badges", () => {
    const dom = createMiniDom();
    const { state, defaultEditDoc, GlossEditorStudio } = loadStudioRuntime(dom);
    // Provide minimal DOMParser/innerHTML-like wrapper for composePlateSvg on our mini DOM
    const origCreateEl = dom.document.createElement;
    dom.document.createElement = (tag) => {
      const el = origCreateEl(tag);
      let _html = "";
      Object.defineProperty(el, "innerHTML", {
        get() { return _html; },
        set(v) {
          _html = String(v || "");
          el.children = [];
          const m = _html.match(/viewBox="([^"]+)"/);
          const svgN = new dom.MiniEl("svg");
          svgN.setAttribute("viewBox", m ? m[1] : "0 0 300 200");
          const cp = new dom.MiniEl("clipPath"); cp.setAttribute("id", "cp1");
          const d = new dom.MiniEl("defs"); d.appendChild(cp); svgN.appendChild(d);
          const g = new dom.MiniEl("g"); g.setAttribute("clip-path", "url(#cp1)");
          const tx = new dom.MiniEl("text"); tx.setAttribute("data-gloss-el", "E_t"); tx.textContent = "Axis";
          g.appendChild(tx); svgN.appendChild(g);
          el.appendChild(svgN);
        },
      });
      return el;
    };
    state.crystals = {
      figA: { figure_id: "figA", widthPt: 360, heightPt: 240, origSvg: '<svg viewBox="0 0 360 240"></svg>', editDoc: defaultEditDoc(), elMeta: { E_t: { semantic_role: "axis_title" } }, assetMap: { ir: {} }, leafById: {}, leafToLineage: {}, layerById: {} },
      figB: { figure_id: "figB", widthPt: 240, heightPt: 240, origSvg: '<svg viewBox="0 0 240 240"></svg>', editDoc: defaultEditDoc(), elMeta: { E_t: { semantic_role: "axis_title" } }, assetMap: { ir: {} }, leafById: {}, leafToLineage: {}, layerById: {} },
    };
    state.figureOrder = ["figA", "figB"];
    state.activeFigId = "figA";

    const cfgIn = {
      preset: "nature-double",
      width_mm: 183,
      gap_mm: 4,
      margin_mm: 4,
      unifyFontPt: 7,
      labelStyle: "bold-upper",
      labelFontSize: 10,
      rows: [[{ figId: "figA", weight: 1.5 }, { figId: "figB", weight: 1.0 }]],
    };
    GlossEditorStudio.savePlateConfig(cfgIn);
    expect(state.crystals.figA.editDoc.plateConfig?.unifyFontPt).toBe(7);
    expect(GlossEditorStudio.getDefaultPlateConfig().rows[0][0].weight).toBe(1.5);

    const plateSvg = GlossEditorStudio.composePlateSvg(cfgIn);
    expect(plateSvg).toContain('width="183.00mm"');
    expect(plateSvg).toContain('id="glp_figA_cp1"');
    expect(plateSvg).toContain('id="glp_figB_cp1"');
    expect(plateSvg).toContain("url(#glp_figA_cp1)");
    expect(plateSvg).toContain("url(#glp_figB_cp1)");
    expect(plateSvg).toContain(">A</text>");
    expect(plateSvg).toContain(">B</text>");
  });

  test("P2 & Built artifacts: built index.html & Web App include GlossEditorStudio while keeping canvas-lite slim", () => {
    const idxHtml = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf-8");
    expect(idxHtml).toContain("GlossEditorStudio");
    expect(idxHtml).toContain("add_significance_bracket");
    expect(idxHtml).toContain("composePlateSvg");
    expect(idxHtml).toContain("studio-edit-toolbar");

    const litePath = existsSync(resolve(CANVAS_DIR, "dist/templates/canvas-lite.html"))
      ? resolve(CANVAS_DIR, "dist/templates/canvas-lite.html")
      : resolve(CANVAS_DIR, "../engine/src/gloss_tools/_assets/templates/canvas-lite.html");
    expect(Buffer.byteLength(readFileSync(litePath, "utf-8"), "utf-8")).toBeLessThan(460_000);
  });
});
