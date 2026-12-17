import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const ICONS_SRC = readFileSync(resolve(CANVAS_DIR, "src/icons.js"), "utf-8");
const KERNEL_SRC = readFileSync(resolve(CANVAS_DIR, "src/kernel.js"), "utf-8");
const HUMANIZER_SRC = readFileSync(resolve(CANVAS_DIR, "src/humanizer.js"), "utf-8");
const DATAGRID_SRC = readFileSync(resolve(CANVAS_DIR, "src/data-grid.js"), "utf-8");
const ONBOARDING_SRC = readFileSync(resolve(CANVAS_DIR, "src/onboarding.js"), "utf-8");
const BUILT_HTML = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf-8");

function makeMiniDom() {
  class MiniEl {
    constructor(tag) {
      this.tagName = String(tag).toLowerCase();
      this.id = "";
      this.attrs = {};
      this.style = {};
      this.children = [];
      this.parentNode = null;
      this.listeners = {};
      this._classes = new Set();
      this._innerHTML = "";
      this.textContent = "";
      this.clientWidth = 346;
      this.isConnected = true;
      this.value = "";
      this.checked = false;
    }
    get className() { return Array.from(this._classes).join(" "); }
    set className(v) { this._classes = new Set(String(v || "").split(/\s+/).filter(Boolean)); }
    get classList() {
      const s = this._classes;
      return {
        add: (...xs) => xs.forEach((x) => x && s.add(x)),
        remove: (...xs) => xs.forEach((x) => s.delete(x)),
        toggle: (x, f) => { if (f === undefined) { if (s.has(x)) s.delete(x); else s.add(x); } else if (f) s.add(x); else s.delete(x); },
        contains: (x) => s.has(x),
      };
    }
    setAttribute(k, v) {
      this.attrs[k] = String(v);
      if (k === "id") this.id = String(v);
      if (k === "class") this.className = String(v);
    }
    getAttribute(k) {
      if (k === "id" && this.id) return this.id;
      return this.attrs[k] !== undefined ? this.attrs[k] : null;
    }
    removeAttribute(k) { delete this.attrs[k]; }
    appendChild(ch) {
      if (ch.parentNode) {
        const i = ch.parentNode.children.indexOf(ch);
        if (i >= 0) ch.parentNode.children.splice(i, 1);
      }
      ch.parentNode = this;
      this.children.push(ch);
      return ch;
    }
    insertBefore(ch, ref) {
      ch.parentNode = this;
      const idx = this.children.indexOf(ref);
      if (idx >= 0) this.children.splice(idx, 0, ch);
      else this.children.push(ch);
      return ch;
    }
    get firstChild() { return this.children[0] || null; }
    remove() {
      if (this.parentNode) {
        const i = this.parentNode.children.indexOf(this);
        if (i >= 0) this.parentNode.children.splice(i, 1);
        this.parentNode = null;
      }
      this.isConnected = false;
    }
    addEventListener(ev, fn) {
      if (!this.listeners[ev]) this.listeners[ev] = [];
      this.listeners[ev].push(fn);
    }
    dispatch(ev, payload = {}) {
      const e = Object.assign({
        target: this,
        stopPropagation() {},
        preventDefault() {},
        button: 0,
      }, payload);
      (this.listeners[ev] || []).forEach((fn) => fn(e));
    }
    get innerHTML() { return this._innerHTML; }
    set innerHTML(v) {
      this._innerHTML = String(v || "");
      this.children = [];
      // Lightweight parse of key buttons/inputs so event wiring works in unit tests
      const tagRe = /<(button|input|div|span)\b([^>]*)>([^<]*)/gi;
      let m;
      while ((m = tagRe.exec(this._innerHTML)) !== null) {
        const el = new MiniEl(m[1]);
        const attrStr = m[2] || "";
        const attrRe = /([a-zA-Z0-9_-]+)=["']([^"']*)["']/g;
        let am;
        while ((am = attrRe.exec(attrStr)) !== null) {
          el.setAttribute(am[1], am[2]);
        }
        el.textContent = m[3] || "";
        el.parentNode = this;
        this.children.push(el);
      }
    }
    _matches(sel) {
      const parts = sel.trim().replace(/^:scope\s*>\s*/, "").split(",").map((x) => x.trim());
      return parts.some((p) => {
        if (p.startsWith("#")) return this.id === p.slice(1);
        if (p.startsWith(".")) return this._classes.has(p.slice(1));
        if (p.startsWith("[")) {
          const m = p.match(/^\[([^=\]]+)(?:=["']?([^"'\]]+)["']?)?\]$/);
          if (!m) return false;
          const v = this.getAttribute(m[1]);
          return m[2] !== undefined ? v === m[2] : v !== null;
        }
        return this.tagName === p.toLowerCase();
      });
    }
    querySelectorAll(sel) {
      const out = [];
      const walk = (node) => {
        for (const ch of node.children) {
          if (ch._matches(sel)) out.push(ch);
          walk(ch);
        }
      };
      walk(this);
      return out;
    }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
    closest(sel) {
      let cur = this;
      while (cur) {
        if (cur._matches(sel)) return cur;
        cur = cur.parentNode;
      }
      return null;
    }
    getBoundingClientRect() { return { left: 100, top: 80, right: 446, bottom: 380, width: this.clientWidth, height: 300 }; }
  }

  const body = new MiniEl("body");
  const doc = {
    body,
    createElement: (t) => new MiniEl(t),
    createElementNS: (_ns, t) => new MiniEl(t),
    getElementById: (id) => body.querySelector("#" + id),
    querySelector: (sel) => body.querySelector(sel),
    querySelectorAll: (sel) => body.querySelectorAll(sel),
    addEventListener: () => {},
    removeEventListener: () => {},
  };
  return { MiniEl, doc };
}

function loadUxModules(opts = {}) {
  const { MiniEl, doc } = makeMiniDom();
  const selections = [];
  const toasts = [];
  const win = {
    innerWidth: 1280,
    innerHeight: 800,
    __glossVendor: opts.vendor || {},
  };
  const fn = new Function(
    "window", "document", "localStorage", "setSelection", "clearSelection", "showToast", "updateAllStageHighlights", "showHoverHud", "hideHoverHud",
    `${ICONS_SRC}\n${KERNEL_SRC}\n${HUMANIZER_SRC}\n${DATAGRID_SRC}\n${ONBOARDING_SRC}\nreturn { state, GlossHumanizer, GlossDataGrid, GlossOnboarding };`
  );
  const memStore = {};
  const ls = {
    getItem: (k) => (k in memStore ? memStore[k] : null),
    setItem: (k, v) => { memStore[k] = String(v); },
  };
  const mod = fn(
    win,
    doc,
    ls,
    (ents, o) => { selections.push({ ents, o }); mod.state.selectedEntities = ents.slice(); },
    () => { mod.state.selectedEntities = []; },
    (msg) => { toasts.push(msg); },
    () => {},
    () => {},
    () => {}
  );
  return { ...mod, MiniEl, doc, win, selections, toasts, memStore };
}

describe("Human-First Semantic Layer, Adaptive Data Grid & Onboarding", () => {
  test("GlossHumanizer translates omics columns, patterns, statuses, engines, and respects showTechFields toggle", () => {
    const { state, GlossHumanizer } = loadUxModules();
    const crys = {
      figure_id: "v4_visium_spatial_perm_final",
      displayName: "Visium HD 空间微区与置换检验",
      assetMap: { column_labels: { custom_idx: "自定义指数" } },
    };
    state.crystals[crys.figure_id] = crys;
    state.figureOrder = [crys.figure_id];

    expect(GlossHumanizer.humanizeColumn("cell_id", crys)).toBe("细胞编号");
    expect(GlossHumanizer.humanizeColumn("spatial_domain", crys)).toBe("空间微区");
    expect(GlossHumanizer.humanizeColumn("nCount_Spatial", crys)).toBe("空间 UMI 总数");
    expect(GlossHumanizer.humanizeColumn("spatial_perm_p", crys)).toBe("空间置换 P 值");
    expect(GlossHumanizer.humanizeColumn("marker_epcam", crys)).toBe("EpCAM 标记表达");
    expect(GlossHumanizer.humanizeColumn("custom_idx", crys)).toBe("自定义指数");

    // Engine, status & figure references
    expect(GlossHumanizer.humanizeEngine("ggplot")).toBe("统计矢量图");
    expect(GlossHumanizer.humanizeEngine("heatmap")).toBe("矩阵热图");
    expect(GlossHumanizer.humanizeStatus("CONVERGED_READY")).toBe("已验证收敛");
    expect(GlossHumanizer.humanizeFigureRef("v4_visium_spatial_perm_final")).not.toContain("v4_visium_spatial_perm_final");

    // P-value formatting & significance detection
    expect(GlossHumanizer.isPValueColumn("spatial_perm_p")).toBe(true);
    expect(GlossHumanizer.isPValueColumn("p_val_adj")).toBe(true);
    expect(GlossHumanizer.isPValueColumn("neg_log10_padj")).toBe(false);
    expect(GlossHumanizer.formatCellValue(0, "neg_log10_padj")).toBe("0");
    expect(GlossHumanizer.isSignificantPValue(0.00498)).toBe(true);
    expect(GlossHumanizer.isSignificantPValue(0.24)).toBe(false);
    expect(GlossHumanizer.formatCellValue(0.000042, "p_val")).toBe("4.20e-5");
    expect(GlossHumanizer.formatCellValue(14435, "nCount_Spatial")).toBe("14,435");
    expect(GlossHumanizer.formatCellValue(1977, "year")).toBe("1977");

    // Column ranking prioritizes primary entity -> category -> P-value/markers -> coordinates last
    const rows = [
      { tissue_x_um: 212, tissue_y_um: 276, cell_id: "cell_1", spatial_domain: "CAF Stroma", marker_epcam: 0.21, spatial_perm_p: 0.004 },
      { tissue_x_um: 224, tissue_y_um: 290, cell_id: "cell_2", spatial_domain: "Tumor Core", marker_epcam: 2.91, spatial_perm_p: 0.001 },
    ];
    const ranked = GlossHumanizer.rankTableColumns(Object.keys(rows[0]), rows, crys);
    expect(ranked.primaryCol).toBe("cell_id");
    expect(ranked.orderedCols[0]).toBe("cell_id");
    expect(ranked.orderedCols[1]).toBe("spatial_domain");
    expect(ranked.orderedCols.indexOf("spatial_perm_p")).toBeLessThan(ranked.orderedCols.indexOf("tissue_x_um"));
    const mixed = Array.from({length: 150}, (_, i) => ({ row_name: String(i), gene: "G" + i }));
    mixed.push({ row_name: "TAP1", gene: "TAP1" });
    const genes = GlossHumanizer.rankTableColumns(["row_name","gene"], mixed, crys);
    expect(genes.primaryCol).toBe("gene");
    expect(genes.numericRanges.row_name).toBeUndefined();

    // Developer mode toggle returns raw code identifiers cleanly
    state.showTechFields = true;
    expect(GlossHumanizer.humanizeColumn("marker_epcam", crys)).toBe("marker_epcam");
    expect(GlossHumanizer.humanizeStatus("CONVERGED_READY")).toBe("CONVERGED_READY");
  });

  test("GlossDataGrid auto-selects zero-overflow Card Stream on narrow panes (<520px) and pinned AG Grid on wide panes (>=520px)", () => {
    const agCalls = [];
    const mockAgGrid = {
      themeQuartz: { withParams: (p) => ({ _theme: p }) },
      createGrid: (el, opts) => {
        agCalls.push({ el, opts });
        return {
          setGridOption: () => {},
          redrawRows: () => {},
          getDisplayedRowCount: () => (opts.rowData || []).length,
          forEachNodeAfterFilterAndSort: () => {},
          destroy: () => {},
        };
      },
    };
    const { GlossDataGrid, doc } = loadUxModules({ vendor: { agGrid: mockAgGrid } });
    const crys = {
      figure_id: "visium_hd",
      primaryTableId: "raw",
      entityToMarks: { cell_1: ["E1"], cell_2: ["E2"] },
      entityToLabels: {},
      tables: {
        raw: {
          cols: ["tissue_x_um", "cell_id", "spatial_domain", "marker_epcam", "marker_stroma", "spatial_perm_p"],
          rows: [
            { _row_id: 1, tissue_x_um: 212, cell_id: "cell_1", spatial_domain: "CAF Stroma", marker_epcam: 0.21, marker_stroma: 2.88, spatial_perm_p: 0.0049 },
            { _row_id: 2, tissue_x_um: 230, cell_id: "cell_2", spatial_domain: "Tumor Core", marker_epcam: 3.12, marker_stroma: 0.14, spatial_perm_p: 0.0008 },
          ],
        },
      },
    };

    // 1. Narrow pane (346px, matching 03a 1024px right dock!) -> Card mode, 0 AG Grid calls
    const narrowHost = doc.createElement("div");
    narrowHost.clientWidth = 346;
    doc.body.appendChild(narrowHost);
    const ctrlNarrow = GlossDataGrid.mountTableView(narrowHost, crys, "raw", { compact: true });
    expect(agCalls.length).toBe(0);
    const cards = narrowHost.querySelectorAll(".gdg-row-card");
    expect(cards.length).toBe(2);
    expect(narrowHost.querySelector(".gdg-body").innerHTML).not.toContain("<table");
    // Cards display humanized labels rather than raw marker_epcam / spatial_perm_p
    expect(cards[0].innerHTML).toContain("空间置换 P 值");
    ctrlNarrow.destroy();

    // 2. Wide pane (900px) -> AG Grid mounted with left-pinned primary column & humanized headers
    const wideHost = doc.createElement("div");
    wideHost.clientWidth = 900;
    doc.body.appendChild(wideHost);
    const ctrlWide = GlossDataGrid.mountTableView(wideHost, crys, "raw", {});
    expect(agCalls.length).toBe(1);
    const colDefs = agCalls[0].opts.columnDefs;
    expect(colDefs[0].field).toBe("cell_id");
    expect(colDefs[0].pinned).toBe("left");
    expect(colDefs[0].headerName).toBe("细胞编号");
    expect(colDefs[0].headerTooltip).toBe("cell_id");
    ctrlWide.destroy();

    // 3. Fullscreen modal opens cleanly in AG Grid mode
    GlossDataGrid.openFullscreenTableModal(crys, "raw", { title: "全屏检验" });
    expect(agCalls.length).toBe(2);
    expect(doc.getElementById("gloss-table-modal-bd")).not.toBeNull();
  });

  test("GlossOnboarding generates chart-adaptive hints, renders/dismisses coach beacon, and wires interactive legend groups", () => {
    const { GlossOnboarding, doc, selections } = loadUxModules();
    const crys = {
      figure_id: "norman_umap",
      widthPt: 500,
      heightPt: 400,
      primaryTableId: "cells",
      capabilities: { n_data_marks: 2800 },
      entityToMarks: {
        Erythroid: ["E1", "E2", "E3"],
        Megakaryocyte: ["E4", "E5"],
      },
      elMeta: {
        E1: { semantic_role: "data_mark", center: [220, 190] },
        T_LEG: { tag: "text", semantic_role: "legend_text" },
        T_TITLE: { tag: "text", semantic_role: "plot_title" },
      },
      tables: {
        cells: {
          cols: ["cell_id", "program"],
          rows: [
            { cell_id: "c1", program: "Erythroid" },
            { cell_id: "c2", program: "Erythroid" },
            { cell_id: "c3", program: "Megakaryocyte" },
          ],
        },
      },
    };

    // Chart-adaptive hint strings
    expect(GlossOnboarding.describeChartInteractability(crys, null, "workbench").kind).toBe("dense_scatter");
    expect(GlossOnboarding.describeChartInteractability(crys, null, "figure-graph").kind).toBe("graph");
    expect(GlossOnboarding.describeChartInteractability({ treeIndex: { trees: [{}] } }, null, "workbench").kind).toBe("tree");

    // Coach beacon renders on first visit and vanishes on markCoached()
    const svg = doc.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 500 400");
    doc.body.appendChild(svg);
    const beacon = GlossOnboarding.renderCoachBeacon(crys, svg);
    expect(beacon).not.toBeNull();
    expect(svg.querySelector("#gloss-coach-beacon")).not.toBeNull();
    GlossOnboarding.markCoached();
    expect(svg.querySelector("#gloss-coach-beacon")).toBeNull();
    expect(GlossOnboarding.renderCoachBeacon(crys, svg)).toBeNull();

    // Interactive legend wires legend_text matching group, ignores plot_title, and selects group on click
    const legNode = doc.createElementNS("http://www.w3.org/2000/svg", "text");
    legNode.setAttribute("data-gloss-el", "T_LEG");
    legNode.textContent = "Erythroid";
    svg.appendChild(legNode);
    const titleNode = doc.createElementNS("http://www.w3.org/2000/svg", "text");
    titleNode.setAttribute("data-gloss-el", "T_TITLE");
    titleNode.textContent = "Erythroid";
    svg.appendChild(titleNode);

    const wired = GlossOnboarding.wireInteractiveLegend(crys, svg);
    expect(wired).toBe(1);
    expect(legNode.getAttribute("data-gloss-legend-group")).toBe("Erythroid");
    expect(titleNode.getAttribute("data-gloss-legend-group")).toBeNull();

    legNode.dispatch("click");
    expect(selections.length).toBe(1);
    expect(selections[0].ents).toEqual(["Erythroid"]);
  });

  test("built standalone index.html embeds offline AG Grid, Driver.js, Humanizer, DataGrid, Onboarding, and strips beacon on SVG export", () => {
    expect(BUILT_HTML).toContain("GlossHumanizer");
    expect(BUILT_HTML).toContain("GlossDataGrid");
    expect(BUILT_HTML).toContain("GlossOnboarding");
    expect(BUILT_HTML).toContain("btn-start-tour");
    expect(BUILT_HTML).toContain("driver-popover");
    expect(BUILT_HTML).toContain("agGrid");
    expect(BUILT_HTML).toContain("#gloss-coach-beacon");
    expect(BUILT_HTML).toContain("btn-ws-adv-grammar");
    expect(BUILT_HTML).toContain("rg-node-actions");
    // Regression guards: never call nonexistent gkBuildLivingLegendHtml and never flex-shrink sidebar cards
    expect(BUILT_HTML).not.toContain("gkBuildLivingLegendHtml");
    expect(BUILT_HTML).toContain(".ws-view-scroll>*{flex-shrink:0}");
    // Agent-first laser-pointer selection sync, 1-click Ask AI handoff, and helpful empty state
    expect(BUILT_HTML).toContain("btn-ask-agent");
    expect(BUILT_HTML).toContain("scheduleLiveSelectionSync");
    expect(BUILT_HTML).toContain("buildAgentHandoffText");
    expect(BUILT_HTML).toContain("btn-empty-copy-setup");
    expect(BUILT_HTML).not.toContain("向 Agent 派发视觉意图");
    // Adaptive View Container architecture: container queries, zero-destruction reflow, chrome modes & overflow pickers
    expect(BUILT_HTML).toContain("viewport-stage-root");
    expect(BUILT_HTML).toContain("container-type:inline-size");
    expect(BUILT_HTML).toContain("@container gloss-surface");
    expect(BUILT_HTML).toContain("reflowStageBoards");
    expect(BUILT_HTML).toContain("updateViewportTier");
    expect(BUILT_HTML).toContain("btn-surface-picker");
    expect(BUILT_HTML).toContain("btn-topbar-more");
    expect(BUILT_HTML).toContain("btn-chrome-reveal");
    expect(BUILT_HTML).toContain("setChrome");
  });
});
