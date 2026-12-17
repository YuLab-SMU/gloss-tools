import { describe, expect, test } from "bun:test";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";

const CANVAS_DIR = resolve(import.meta.dir, "..");
const REPO_ROOT = resolve(CANVAS_DIR, "..", "..");
const KERNEL_SRC = ["kernel.js", "tree-radial.js", "tree-index.js"].map(name =>
  readFileSync(resolve(CANVAS_DIR, "src", name), "utf-8")).join("\n");
const STAGE_SRC = readFileSync(resolve(CANVAS_DIR, "src/stage.js"), "utf-8");
const CAP_SRC = readFileSync(resolve(CANVAS_DIR, "src/capability-packs.js"), "utf-8");
const WS_SRC = readFileSync(resolve(CANVAS_DIR, "src/workspace-shell.js"), "utf-8");
const UIKIT_SRC = readFileSync(resolve(CANVAS_DIR, "src/ui-kit.js"), "utf-8");
const TEMPLATE_HTML = readFileSync(resolve(CANVAS_DIR, "src/template.html"), "utf-8");
const BUILT_HTML = readFileSync(resolve(CANVAS_DIR, "index.html"), "utf-8");

const loadKernel = () => {
  const fn = new Function(`${KERNEL_SRC}\nreturn { state, hydrateCrystal, buildTreeIndex, findEntityHitsInCrystal, GlossRadial };`);
  return fn();
};

const loadShowcaseBundle = (relDir) => {
  const dir = resolve(REPO_ROOT, relDir);
  if (!existsSync(join(dir, "asset-map.json"))) return null;
  const bf = {};
  for (const rel of [
    "asset-map.json",
    "manifest.json",
    "scene/elements.json",
    "scene/texts.json",
    "scene/leaves.json",
    "scene/scene.svg",
  ]) {
    const fp = join(dir, rel);
    if (existsSync(fp)) bf[rel] = { text: readFileSync(fp, "utf-8") };
  }
  const tdir = join(dir, "tables");
  if (existsSync(tdir)) {
    for (const f of readdirSync(tdir)) {
      if (f.endsWith(".csv")) bf[`tables/${f}`] = { text: readFileSync(join(tdir, f), "utf-8") };
    }
  }
  const { hydrateCrystal } = loadKernel();
  return hydrateCrystal({ figure_id: relDir.split("/").pop().replace(".gloss", ""), bundle_files: bf });
};

describe("Tree & Dendrogram Interaction Architecture", () => {
  test("buildTreeIndex binds phylogeny internal & descendant branches (H+V), parent/children nav, and filters off-panel viewClade nodes", () => {
    const { hydrateCrystal } = loadKernel();
    // Minimal 4-tip rooted phylogeny: root 5 -> (6 -> (1, 2), 7 -> (3, 4))
    const rawCsv = [
      "_row_id,parent,node,label,isTip,x,y,host,year",
      "1,6,1,TipA,TRUE,0.3,1,Human,1977",
      "2,6,2,TipB,TRUE,0.3,2,Human,1979",
      "3,7,3,TipC,TRUE,0.4,3,Avian,1985",
      "4,7,4,TipD,TRUE,0.4,4,Avian,1992",
      "5,5,5,,FALSE,0.0,2.5,,",
      "6,5,6,,FALSE,0.15,1.5,,",
      "7,5,7,,FALSE,0.20,3.5,,",
    ].join("\n");
    const builtH = [
      "_row_id,node,parent,_raw_row_id",
      "1,1,6,1", "2,2,6,2", "3,3,7,3", "4,4,7,4", "5,5,5,5", "6,6,5,6", "7,7,5,7",
    ].join("\n");
    const builtV = builtH;

    const elements = [];
    // Horizontal branches (L003) & Vertical branches (L004)
    for (let i = 1; i <= 7; i++) {
      elements.push({ element_id: `EH${i}`, leaf_id: "L003", tag: "line", bbox_x0: 50, bbox_y0: 50 + i * 20, bbox_x1: 120, bbox_y1: 50 + i * 20, built_row_id: i });
      elements.push({ element_id: `EV${i}`, leaf_id: "L004", tag: "line", bbox_x0: 50, bbox_y0: 50 + i * 20, bbox_x1: 50, bbox_y1: 70 + i * 20, built_row_id: i });
    }
    for (let i = 1; i <= 4; i++) {
      elements.push({ element_id: `EP${i}`, leaf_id: "L005", tag: "circle", bbox_x0: 118, bbox_y0: 48 + i * 20, bbox_x1: 122, bbox_y1: 52 + i * 20, built_row_id: i });
    }

    const assetMap = {
      page: { width_pt: 400, height_pt: 300, engine: "ggplot" },
      entities: [{ entity_role: "primary_key", name: "label", bindings: [{ table_id: "raw", column: "label", unique: true }] }],
      ir: {
        panels: [{ panel_id: "P1", bbox_pt: [20, 20, 360, 260] }],
        layers: [
          { layer_id: 1, stat: "StatTreeHorizontal", raw_table: "raw", built_table: "built_layer1" },
          { layer_id: 2, stat: "StatTreeVertical", raw_table: "raw", built_table: "built_layer2" },
          { layer_id: 3, stat: "StatTreeLabel", raw_table: "raw", built_table: "built_layer3" },
        ],
        trees: [
          {
            tree_id: "P1_tree",
            kind: "phylogeny",
            panel_id: "P1",
            table_id: "raw",
            root_node_id: "5",
            n_leaves: 4,
            nodes: [
              // Root node 5 intentionally placed outside panel bbox (simulating viewClade zoom)
              { node_id: "5", parent_id: null, is_leaf: false, n_members: 4, height: 0.4, children: ["6", "7"], member_labels: ["TipA", "TipB", "TipC", "TipD"], merge_pt: [-30, 120] },
              { node_id: "6", parent_id: "5", is_leaf: false, n_members: 2, height: 0.15, branch_length: 0.15, children: ["1", "2"], member_labels: ["TipA", "TipB"], merge_pt: [90, 90] },
              { node_id: "7", parent_id: "5", is_leaf: false, n_members: 2, height: 0.2, branch_length: 0.2, children: ["3", "4"], member_labels: ["TipC", "TipD"], merge_pt: [110, 180] },
            ],
          },
        ],
      },
      lineage: [
        { leaf_id: "L003", panel_id: "P1", layer_id: 1, table_id: "built_layer1", semantic_role: "data_mark" },
        { leaf_id: "L004", panel_id: "P1", layer_id: 2, table_id: "built_layer2", semantic_role: "data_mark" },
        { leaf_id: "L005", panel_id: "P1", layer_id: 3, table_id: "built_layer3", semantic_role: "data_mark" },
      ],
    };

    const leaves = [
      { leaf_id: "L003", semantic_role: "data_mark", edit_policy: "geometry_locked" },
      { leaf_id: "L004", semantic_role: "data_mark", edit_policy: "geometry_locked" },
      { leaf_id: "L005", semantic_role: "data_mark", edit_policy: "geometry_locked" },
    ];

    const crys = hydrateCrystal({
      figure_id: "phylo_demo",
      bundle_files: {
        "asset-map.json": { text: JSON.stringify(assetMap) },
        "scene/elements.json": { text: JSON.stringify(elements) },
        "scene/leaves.json": { text: JSON.stringify(leaves) },
        "scene/texts.json": { text: "[]" },
        "tables/raw.csv": { text: rawCsv },
        "tables/built_layer1.csv": { text: builtH },
        "tables/built_layer2.csv": { text: builtV },
        "tables/built_layer3.csv": { text: "_row_id,node,_raw_row_id\n1,1,1\n2,2,2\n3,3,3\n4,4,4\n" },
      },
    });

    const ti = crys.treeIndex;
    expect(ti.trees.length).toBe(1);
    const nd5 = ti.byNodeKey["P1_tree::5"];
    const nd6 = ti.byNodeKey["P1_tree::6"];
    const nd7 = ti.byNodeKey["P1_tree::7"];

    // Off-panel root node 5 must be flagged inViewport=false (viewClade safety)
    expect(nd5.inViewport).toBe(false);
    expect(nd6.inViewport).toBe(true);
    expect(nd7.inViewport).toBe(true);

    // Hierarchy links
    expect(nd6.parentKey).toBe("P1_tree::5");
    expect(nd5.internalChildKeys).toEqual(["P1_tree::6", "P1_tree::7"]);

    // Subtree branches of node 6 must include stem EH6 + descendants EH1, EV1, EH2, EV2 (and NOT parent connector EV6!)
    expect(nd6.subtreeBranchEids).toContain("EH6");
    expect(nd6.subtreeBranchEids).toContain("EH1");
    expect(nd6.subtreeBranchEids).toContain("EV1");
    expect(nd6.subtreeBranchEids).toContain("EH2");
    expect(nd6.subtreeBranchEids).toContain("EV2");
    expect(nd6.subtreeBranchEids).not.toContain("EV6");
    expect(nd6.subtreeBranchEids).not.toContain("EH7");

    // Internal branches map back to owning clade node (so clicking internal branch selects clade, never empty row!)
    expect(ti.elToNodeKey["EH6"]).toBe("P1_tree::6");
    expect(ti.elToNodeKey["EV6"]).toBe("P1_tree::6");
    expect(ti.elToNodeKey["EH7"]).toBe("P1_tree::7");
    expect(ti.elToNodeKey["EH1"]).toBeUndefined(); // tip branch remains tip mark

    // The same tip's vertical connector spans two rows. Only its horizontal
    // segment is a valid anchor, and an off-screen fork is never offered.
    expect(ti.trees[0].tips.map(t => t.branch)).toEqual(["EH1", "EH2", "EH3", "EH4"]);
    const annotations = new Function("escHtml","ico",readFileSync(
      resolve(CANVAS_DIR, "src/tree-annotations.js"), "utf-8"
    ) + "\nreturn GlossTreeAnnotations;")(String, () => "");
    const tip = annotations.selected(crys, {entity:"TipA"});
    expect(tip.tip.y).toBe(70);
    expect(annotations.selected(crys, {mark:{elementId:"EP1"}})).toBe(tip);
    expect(annotations.selected(crys, {mark:{elementId:"EV1"}})).toBeUndefined();
    expect(annotations.selected(crys, {clade:nd5})).toBeUndefined();
    const fork = annotations.selected(crys, {clade:nd6});
    expect(annotations.tools(crys,fork)).toContain("data-tree-highlight");
    ti.trees[0].tips[2].y = 80; // an unrelated tip now crosses the band
    expect(annotations.tools(crys,fork)).not.toContain("data-tree-highlight");
    ti.trees[0].tips[2].y = 110;
  });

  test("buildTreeIndex heals mirrored ComplexHeatmap row dendrogram merge_pts and binds dendrogram line segments", () => {
    const { hydrateCrystal } = loadKernel();
    // 3-row heatmap: R1 (y=100), R2 (y=150), R3 (y=200); dendrogram on left x in [20, 50]
    // N1 joins R2 & R3 (h=5 -> actual x=35, y=175); N2 root joins R1 & N1 (h=10 -> actual x=20, y=137.5)
    // Intentionally supply inverted ComplexHeatmap merge_pts (root at x=50 leaf edge, Y flipped!)
    const matrixCsv = "_row_id,row_label,S1,S2\n1,R1,1.2,-0.5\n2,R2,-1.1,0.8\n3,R3,-0.9,0.7\n";
    const elements = [
      // Heatmap cells (x=60..140, y=100,150,200)
      { element_id: "C11", leaf_id: "L002", tag: "rect", bbox_x0: 60, bbox_y0: 80, bbox_x1: 100, bbox_y1: 120, built_row_id: 1, built_col_id: 1 },
      { element_id: "C21", leaf_id: "L002", tag: "rect", bbox_x0: 60, bbox_y0: 130, bbox_x1: 100, bbox_y1: 170, built_row_id: 2, built_col_id: 1 },
      { element_id: "C31", leaf_id: "L002", tag: "rect", bbox_x0: 60, bbox_y0: 180, bbox_x1: 100, bbox_y1: 220, built_row_id: 3, built_col_id: 1 },
      // Row dendrogram L005 lines: N2 fork at (20, 137.5) connecting y=100 & y=175; N1 fork at (35, 175) connecting y=150 & y=200
      { element_id: "D1", leaf_id: "L005", tag: "line", bbox_x0: 20, bbox_y0: 100, bbox_x1: 50, bbox_y1: 100 },
      { element_id: "D2", leaf_id: "L005", tag: "line", bbox_x0: 20, bbox_y0: 100, bbox_x1: 20, bbox_y1: 137.5 },
      { element_id: "D3", leaf_id: "L005", tag: "line", bbox_x0: 20, bbox_y0: 175, bbox_x1: 35, bbox_y1: 175 },
      { element_id: "D4", leaf_id: "L005", tag: "line", bbox_x0: 20, bbox_y0: 137.5, bbox_x1: 20, bbox_y1: 175 },
      { element_id: "D5", leaf_id: "L005", tag: "line", bbox_x0: 35, bbox_y0: 150, bbox_x1: 50, bbox_y1: 150 },
      { element_id: "D6", leaf_id: "L005", tag: "line", bbox_x0: 35, bbox_y0: 150, bbox_x1: 35, bbox_y1: 175 },
      { element_id: "D7", leaf_id: "L005", tag: "line", bbox_x0: 35, bbox_y0: 200, bbox_x1: 50, bbox_y1: 200 },
      { element_id: "D8", leaf_id: "L005", tag: "line", bbox_x0: 35, bbox_y0: 175, bbox_x1: 35, bbox_y1: 200 },
    ];
    const assetMap = {
      page: { width_pt: 300, height_pt: 260, engine: "heatmap" },
      ir: {
        trees: [
          {
            tree_id: "hm_row_slice1",
            axis: "row",
            leaf_id: "L005",
            n_leaves: 3,
            root_node_id: "N2",
            nodes: [
              { node_id: "N2", height: 10, n_members: 3, member_indices: [1, 2, 3], member_labels: ["R1", "R2", "R3"], children: ["leaf:1", "N1"], merge_pt: [50, 162.5] },
              { node_id: "N1", height: 5, n_members: 2, member_indices: [2, 3], member_labels: ["R2", "R3"], children: ["leaf:2", "leaf:3"], merge_pt: [35, 125] },
            ],
          },
        ],
      },
      lineage: [
        { leaf_id: "L002", table_id: "matrix_demo", semantic_role: "data_mark" },
        { leaf_id: "L005", table_id: null, semantic_role: "dendrogram" },
      ],
    };
    const leaves = [
      { leaf_id: "L002", semantic_role: "data_mark" },
      { leaf_id: "L005", semantic_role: "dendrogram" },
    ];

    const crys = hydrateCrystal({
      figure_id: "hm_demo",
      bundle_files: {
        "asset-map.json": { text: JSON.stringify(assetMap) },
        "scene/elements.json": { text: JSON.stringify(elements) },
        "scene/leaves.json": { text: JSON.stringify(leaves) },
        "scene/texts.json": { text: "[]" },
        "tables/matrix_demo.csv": { text: matrixCsv },
      },
    });

    const tr = crys.treeIndex.trees[0];
    expect(tr.healed).toBe(true);
    const n2 = crys.treeIndex.byNodeKey["hm_row_slice1::N2"];
    const n1 = crys.treeIndex.byNodeKey["hm_row_slice1::N1"];
    expect(n2.cx).toBeCloseTo(20, 1);
    expect(n2.cy).toBeCloseTo(137.5, 1);
    expect(n1.cx).toBeCloseTo(35, 1);
    expect(n1.cy).toBeCloseTo(175, 1);
    expect(n1.subtreeBranchEids.length).toBe(4);
    expect(n2.subtreeBranchEids.length).toBe(8);
    expect(crys.treeIndex.elToNodeKey["D6"]).toBe("hm_row_slice1::N1");
    expect(crys.treeIndex.elToNodeKey["D2"]).toBe("hm_row_slice1::N2");
  });

  test("a sector crosses the angular seam, caps the fan gap and rejects scattered membership", () => {
    const { GlossRadial: rad } = loadKernel();
    const make = angles => ({
      radial: { cx: 10, cy: 5, count: 0, step: Math.PI/4 },
      tips: angles.map(d => ({angle: d*Math.PI/180, radius: 50, labelRadius: 60, rings: []})),
    });
    const tree = make([0,45,90,135,180,225,270,315]);
    const node = {cx: 25, cy: 5};
    const s = rad.sector(tree,[tree.tips[7],tree.tips[0],tree.tips[1]],node);
    expect(s.end).toBeGreaterThan(2*Math.PI);
    expect(s.end-s.start).toBeCloseTo(3*Math.PI/4);
    expect(rad.sector(tree,[tree.tips[0],tree.tips[2]],node)).toBeNull();
    expect(rad.sector(tree,[tree.tips[0],tree.tips[1]],{cx:-5,cy:5})).toBeNull();
    const root = rad.sector(tree,tree.tips,{cx:10,cy:5});
    expect(root.end-root.start).toBeCloseTo(2*Math.PI);
    const paths = rad.paths({...tree.radial,...root,outer:54});
    expect(paths.arc.match(/A/g)).toHaveLength(2);
    expect(paths.band).toEndWith("L10,5Z");
    const fan = make([45,90,135,180,225]);
    const part = rad.sector(fan,fan.tips,{cx:10,cy:5});
    expect(part.end-part.start).toBeCloseTo(5*Math.PI/4);
  });

  test("one geom_fruit layer can carry several rings, in any table order", () => {
    const { GlossRadial: rad } = loadKernel();
    const tree = { panelBox:[0,0,200,200], nLeaves:4, tips:["A","B","C","D"].map(name => ({name,branch:name})) };
    const meta = { A:{bbox:[110,100,130,100]}, B:{bbox:[100,110,100,130]},
      C:{bbox:[70,100,90,100]}, D:{bbox:[100,70,100,90]} };
    const cell = (id,sample,batch) => ({ element_id:id, tag:"polygon", semantic_role:"data_mark",
      leaf_id:"l", bbox:[160,96,170,104], center:[165,100], row:{sample,batch,value:"42"} });
    meta.first = cell("first","A","Outer");
    meta.second = cell("second","A","Inner");
    // Same geometry, wrong row. It must never be attached by proximity alone.
    meta.stale = cell("stale","B","Inner");
    const svg = '<polygon data-gloss-el="first" points="170,96 180,96 180,104 170,104"/>' +
      '<polygon points="160,96 169,96 169,104 160,104" data-gloss-el="second"/>' +
      '<polygon points="160,96 169,96 169,104 160,104" data-gloss-el="stale"/>';
    const attach = () => rad.attach(tree,meta,[{leaf_id:"l",layer_id:1}],svg,
      [{layer_id:1,geom:"GeomTile",aes:{x:"new_batch",fill:"value"}}]);
    expect(attach()).toBe(true);
    expect(tree.radial.count).toBe(2);
    expect(tree.tips[0].rings.map(r=>[r.level,r.id,r.field,r.value])).toEqual(
      [[1,"second","Inner","42"],[2,"first","Outer","42"]]);
    expect(tree.tips[1].rings).toHaveLength(0);
    tree.tips[1].name = "A";
    expect(attach()).toBe(false);
  });

  test("real showcase phylogeny & heatmap bundles hydrate with 100% subtree coverage and healed coordinates (when present)", () => {
    const p3 = loadShowcaseBundle("showcase/output_phylogeny_loop/p3_ice_piecewise_clock.gloss");
    if (p3) {
      const ti = p3.treeIndex;
      expect(ti.trees[0].nodes.length).toBe(42);
      expect(ti.trees[0].nodes.every((n) => n.inViewport)).toBe(true);
      expect(Object.keys(ti.elToNodeKey).length).toBe(84);
      // Root node 46 keeps all 45 members untruncated
      const root46 = ti.byNodeKey["P1_tree::46"];
      expect(root46.members.length).toBe(45);
      // Node 49 (14-tip human clade) binds all internal + descendant branches cleanly
      const nd49 = ti.byNodeKey["P1_tree::49"];
      expect(nd49.nMembers).toBe(14);
      expect(nd49.subtreeBranchEids.length).toBeGreaterThan(28);
      expect(nd49.parentKey).toBe("P1_tree::53");
      expect(nd49.internalChildKeys).toEqual(["P1_tree::48", "P1_tree::50"]);
    }

    const vc = loadShowcaseBundle("showcase/output_h5n1_story/h4_viewclade_mammal.gloss");
    if (vc) {
      const inView = vc.treeIndex.trees[0].nodes.filter((n) => n.inViewport);
      expect(inView.length).toBe(11);
      expect(vc.treeIndex.byNodeKey["P1_tree::25"].inViewport).toBe(false);
    }

    const hm = loadShowcaseBundle("showcase/output/fig3_ops_heatmap.gloss");
    if (hm) {
      const rowTr = hm.treeIndex.byTreeId["ops_z_row_slice1"];
      expect(rowTr.healed).toBe(true);
      const n7 = hm.treeIndex.byNodeKey["ops_z_row_slice1::N7"];
      expect(n7.cx).toBeCloseTo(23.18, 1);
      expect(n7.cy).toBeCloseTo(167.36, 1);
    }
  });

  test("canvas source & built index.html enforce hover HUD across all surfaces, non-destructive hoverOnly, mousemove guard, and activeClade hygiene", () => {
    // 1. Hover HUD lives outside hidden #container-shell so it renders on Workspace/Plate/Story too
    const shellClose = TEMPLATE_HTML.indexOf("</main>");
    const hudIdx = TEMPLATE_HTML.indexOf('id="hover-hud"');
    expect(shellClose).toBeGreaterThan(0);
    expect(hudIdx).toBeGreaterThan(shellClose);

    // 2. svg.mousemove guards [data-gk-tree-node] and routes internal branches via elToNodeKey
    expect(STAGE_SRC).toContain('closest("[data-gk-tree-node]")');
    expect(STAGE_SRC).toContain("ti.elToNodeKey");
    expect(STAGE_SRC).toContain("_collectCladeBranchSet");
    expect(STAGE_SRC).toContain("isDistinctHoverOverSelection");

    // 3. setSelection resets stale activeClade & hoveredClade unless explicitly passed
    expect(STAGE_SRC).toContain("state.activeClade = o.clade !== undefined ? o.clade : null;");
    expect(STAGE_SRC).toContain("state.hoveredClade = null;");

    // 4. Workspace hover refresh is non-destructive (figure overlays only)
    expect(WS_SRC).toContain('if (hoverOnly && r && r.type !== "figure") return;');

    // 5. Capability packs remove 40/60 truncation & 28-node arbitrary cap, adding clamped hit areas and hover-ring
    expect(CAP_SRC).toContain("pack-dendro-clade:hover-ring");
    expect(CAP_SRC).toContain("gk-tree-node-hit");
    expect(CAP_SRC).not.toContain("splits.slice(0, 28)");
    expect(CAP_SRC).not.toContain("members.slice(0, 40)");

    // 6. Clade card supports hierarchy jump navigation (parent / children)
    expect(UIKIT_SRC).toContain("data-gk-clade-jump");

    // 7. Built standalone index.html contains compiled fixes
    expect(BUILT_HTML).toContain("buildTreeIndex");
    expect(BUILT_HTML).toContain("gk-tree-node-hit");
    expect(BUILT_HTML).toContain("data-gk-clade-jump");
  });

  test("end-to-end runtime DOM simulation: clade select, distinct hover preview over active selection, mousemove guard, internal branch click, blank deselect, and hoverOnly workspace hygiene", () => {
    // Minimal faithful DOM shim for SVG & event dispatch
    class MiniEl {
      constructor(tag) {
        this.tagName = String(tag).toLowerCase();
        this.attrs = {};
        this.style = {};
        this.children = [];
        this.parentNode = null;
        this.listeners = {};
        this._classes = new Set();
        this.textContent = "";
        this._innerHTML = "";
        this.isConnected = true;
      }
      get childNodes() { return this.children; }
      get className() { return Array.from(this._classes).join(" "); }
      set className(v) { this._classes = new Set(String(v || "").split(/\s+/).filter(Boolean)); }
      get classList() {
        const s = this._classes;
        return {
          add: (c) => s.add(c),
          remove: (c) => s.delete(c),
          contains: (c) => s.has(c),
          toggle: (c, f) => (f === undefined ? (s.has(c) ? s.delete(c) : s.add(c)) : (f ? s.add(c) : s.delete(c))),
        };
      }
      set innerHTML(v) { this._innerHTML = String(v || ""); }
      get innerHTML() { return this._innerHTML; }
      setAttribute(k, v) {
        this.attrs[k] = String(v);
        if (k === "class") this.className = v;
        if (k === "id") this.id = String(v);
      }
      getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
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
        const idx = this.children.indexOf(ref);
        if (idx >= 0) this.children.splice(idx, 0, ch);
        else this.children.push(ch);
        return ch;
      }
      removeChild(ch) {
        const idx = this.children.indexOf(ch);
        if (idx >= 0) { this.children.splice(idx, 1); ch.parentNode = null; }
        return ch;
      }
      remove() { if (this.parentNode) this.parentNode.removeChild(this); }
      addEventListener(type, fn) {
        if (!this.listeners[type]) this.listeners[type] = [];
        this.listeners[type].push(fn);
      }
      removeEventListener(type, fn) {
        if (!this.listeners[type]) return;
        this.listeners[type] = this.listeners[type].filter((f) => f !== fn);
      }
      _matchesOne(sel) {
        const s = sel.trim();
        if (s.startsWith("#")) return this.attrs.id === s.slice(1);
        if (s.startsWith("[") && s.endsWith("]")) {
          const inner = s.slice(1, -1);
          const eq = inner.indexOf("=");
          if (eq < 0) return this.hasAttribute(inner);
          const k = inner.slice(0, eq);
          const v = inner.slice(eq + 1).replace(/^"|"$/g, "");
          return this.getAttribute(k) === v;
        }
        const m = s.match(/^([a-z0-9_-]+)\[([^\]]+)\]$/i);
        if (m) return this.tagName === m[1].toLowerCase() && this._matchesOne(`[${m[2]}]`);
        return this.tagName === s.toLowerCase();
      }
      matches(selector) {
        return selector.split(",").some((part) => this._matchesOne(part));
      }
      closest(selector) {
        let cur = this;
        while (cur) {
          if (cur.matches(selector)) return cur;
          cur = cur.parentNode;
        }
        return null;
      }
      querySelectorAll(selector) {
        const out = [];
        const walk = (n) => {
          for (const ch of n.children) {
            if (ch.matches(selector)) out.push(ch);
            walk(ch);
          }
        };
        walk(this);
        return out;
      }
      querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
      dispatch(type, extra = {}) {
        let stopped = false;
        const ev = {
          type,
          button: 0,
          clientX: 0,
          clientY: 0,
          target: this,
          stopPropagation() { stopped = true; },
          preventDefault() {},
          ...extra,
        };
        // Non-bubbling mouseenter/mouseleave fire only on target; others bubble up parent chain
        const bubble = type !== "mouseenter" && type !== "mouseleave";
        let cur = this;
        while (cur) {
          for (const fn of (cur.listeners[type] || []).slice()) fn(ev);
          if (!bubble || stopped) break;
          cur = cur.parentNode;
        }
      }
    }

    const hoverHud = new MiniEl("div");
    hoverHud.setAttribute("id", "hover-hud");
    const winListeners = {};
    const fakeWindow = {
      innerWidth: 1400,
      innerHeight: 900,
      addEventListener(t, fn) { (winListeners[t] ||= []).push(fn); },
      removeEventListener(t, fn) { if (winListeners[t]) winListeners[t] = winListeners[t].filter((f) => f !== fn); },
      dispatchWin(t, ev) { for (const fn of (winListeners[t] || []).slice()) fn(ev); },
    };
    const fakeDoc = {
      getElementById(id) { return id === "hover-hud" ? hoverHud : null; },
      createElement(tag) { return new MiniEl(tag); },
      createElementNS(_ns, tag) { return new MiniEl(tag); },
    };

    const PLUGIN_SRC = readFileSync(resolve(CANVAS_DIR, "src/plugin-host.js"), "utf-8");
    let inspectorRefreshCalls = 0;
    let figureRefreshCalls = 0;
    let lastToast = "";

    const harnessCode = `
      function escHtml(s) { return String(s === undefined || s === null ? "" : s); }
      function ico() { return ""; }
      function showToast(m) { __onToast(m); }
      function renderDock() {}
      function broadcastRuntimeState() {}
      function renderPlateSurfaceHighlights() {}
      function renderObjectStrip() {}
      function getAllVisibleArtifacts() { return []; }
      function syncEnvelopeFromState() {}
      var _plateSvgMounts = {}, _storySvgMounts = {};
      var GlossMotion = { renderOdometer: function(){}, positionAnchoredPopover: function(){} };
      ${KERNEL_SRC}
      ${UIKIT_SRC}
      ${PLUGIN_SRC}
      ${CAP_SRC}
      ${STAGE_SRC}
      function refreshWorkspaceViewsOnSelection(opts) {
        if (opts && opts.hoverOnly) {
          __onFigureRefresh();
          if (__mountedSvg) renderSvgOverlays(__mountedCrys, __mountedSvg);
          return;
        }
        __onFigureRefresh();
        __onInspectorRefresh();
        if (__mountedSvg) renderSvgOverlays(__mountedCrys, __mountedSvg);
      }
      return {
        state, hydrateCrystal, renderSvgOverlays, wireBoardInteractions,
        setSelection, clearSelection, gkBuildCladeCard, cladeCommentAnchor, commentCladeNode,
        setMounted: function(c, s) { __mountedCrys = c; __mountedSvg = s; },
      };
    `;

    let mountedCrysRef = null;
    let mountedSvgRef = null;
    const rt = new Function(
      "document", "window", "__onToast", "__onFigureRefresh", "__onInspectorRefresh", "__mountedCrys", "__mountedSvg",
      harnessCode
    )(
      fakeDoc,
      fakeWindow,
      (m) => { lastToast = m; },
      () => { figureRefreshCalls++; },
      () => { inspectorRefreshCalls++; },
      mountedCrysRef,
      mountedSvgRef
    );

    // Build a 4-tip rooted phylogeny with two sibling clades: node 6 (TipA, TipB) and node 7 (TipC, TipD)
    const rawCsv = [
      "_row_id,parent,node,label,isTip,x,y,host,year",
      "1,6,1,TipA,TRUE,0.3,1,Human,1977",
      "2,6,2,TipB,TRUE,0.3,2,Human,1979",
      "3,7,3,TipC,TRUE,0.4,3,Avian,1985",
      "4,7,4,TipD,TRUE,0.4,4,Avian,1992",
      "5,5,5,,FALSE,0.0,2.5,,",
      "6,5,6,,FALSE,0.15,1.5,,",
      "7,5,7,,FALSE,0.20,3.5,,",
    ].join("\n");
    const builtB = "_row_id,node,parent,_raw_row_id\n1,1,6,1\n2,2,6,2\n3,3,7,3\n4,4,7,4\n5,5,5,5\n6,6,5,6\n7,7,5,7\n";
    const elements = [];
    for (let i = 1; i <= 7; i++) {
      elements.push({ element_id: `EH${i}`, leaf_id: "L003", tag: "line", bbox_x0: 50, bbox_y0: 40 + i * 20, bbox_x1: 120, bbox_y1: 40 + i * 20, built_row_id: i, stroke: "#334155", stroke_width: 0.6 });
      elements.push({ element_id: `EV${i}`, leaf_id: "L004", tag: "line", bbox_x0: 50, bbox_y0: 40 + i * 20, bbox_x1: 50, bbox_y1: 60 + i * 20, built_row_id: i, stroke: "#334155", stroke_width: 0.6 });
    }
    for (let i = 1; i <= 4; i++) {
      elements.push({ element_id: `EP${i}`, leaf_id: "L005", tag: "circle", bbox_x0: 118, bbox_y0: 38 + i * 20, bbox_x1: 122, bbox_y1: 42 + i * 20, built_row_id: i, fill: "#1d4e89" });
      elements.push({ element_id: `ET${i}`, leaf_id: "L006", tag: "text", text: `Tip${"ABCD"[i - 1]}`, bbox_x0: 126, bbox_y0: 36 + i * 20, bbox_x1: 160, bbox_y1: 44 + i * 20, built_row_id: i });
    }
    const assetMap = {
      page: { width_pt: 400, height_pt: 300, engine: "ggplot" },
      entities: [{ entity_role: "primary_key", name: "label", bindings: [{ table_id: "raw", column: "label", unique: true }] }],
      ir: {
        panels: [{ panel_id: "P1", bbox_pt: [20, 20, 360, 260] }],
        layers: [
          { layer_id: 1, stat: "StatTreeHorizontal", raw_table: "raw", built_table: "built_layer1" },
          { layer_id: 2, stat: "StatTreeVertical", raw_table: "raw", built_table: "built_layer2" },
          { layer_id: 3, stat: "StatTreeLabel", raw_table: "raw", built_table: "built_layer3" },
          { layer_id: 4, stat: "StatTreeLabel", raw_table: "raw", built_table: "built_layer4" },
        ],
        trees: [
          {
            tree_id: "P1_tree", kind: "phylogeny", panel_id: "P1", table_id: "raw", root_node_id: "5", n_leaves: 4,
            nodes: [
              { node_id: "5", parent_id: null, is_leaf: false, n_members: 4, height: 0.4, children: ["6", "7"], member_labels: ["TipA", "TipB", "TipC", "TipD"], merge_pt: [40, 130] },
              { node_id: "6", parent_id: "5", is_leaf: false, n_members: 2, height: 0.15, branch_length: 0.15, children: ["1", "2"], member_labels: ["TipA", "TipB"], merge_pt: [90, 90] },
              { node_id: "7", parent_id: "5", is_leaf: false, n_members: 2, height: 0.2, branch_length: 0.2, children: ["3", "4"], member_labels: ["TipC", "TipD"], merge_pt: [110, 170] },
            ],
          },
        ],
      },
      lineage: [
        { leaf_id: "L003", panel_id: "P1", layer_id: 1, table_id: "built_layer1", semantic_role: "data_mark" },
        { leaf_id: "L004", panel_id: "P1", layer_id: 2, table_id: "built_layer2", semantic_role: "data_mark" },
        { leaf_id: "L005", panel_id: "P1", layer_id: 3, table_id: "built_layer3", semantic_role: "data_mark" },
        { leaf_id: "L006", panel_id: "P1", layer_id: 4, table_id: "built_layer4", semantic_role: "data_label" },
      ],
    };
    const leaves = [
      { leaf_id: "L003", semantic_role: "data_mark", edit_policy: "geometry_locked" },
      { leaf_id: "L004", semantic_role: "data_mark", edit_policy: "geometry_locked" },
      { leaf_id: "L005", semantic_role: "data_mark", edit_policy: "geometry_locked" },
      { leaf_id: "L006", semantic_role: "data_label", edit_policy: "movable" },
    ];

    const crys = rt.hydrateCrystal({
      figure_id: "sim_phylo",
      bundle_files: {
        "asset-map.json": { text: JSON.stringify(assetMap) },
        "scene/elements.json": { text: JSON.stringify(elements) },
        "scene/leaves.json": { text: JSON.stringify(leaves) },
        "scene/texts.json": { text: "[]" },
        "tables/raw.csv": { text: rawCsv },
        "tables/built_layer1.csv": { text: builtB },
        "tables/built_layer2.csv": { text: builtB },
        "tables/built_layer3.csv": { text: "_row_id,node,_raw_row_id\n1,1,1\n2,2,2\n3,3,3\n4,4,4\n" },
        "tables/built_layer4.csv": { text: "_row_id,node,_raw_row_id\n1,1,1\n2,2,2\n3,3,3\n4,4,4\n" },
      },
    });

    rt.state.crystals[crys.figure_id] = crys;
    rt.state.figureOrder = [crys.figure_id];
    rt.state.activeFigId = crys.figure_id;
    rt.state.activeSurface = "workspace";
    rt.state.uiMode = "review";

    // Build SVG DOM matching elements
    const svg = new MiniEl("svg");
    const board = new MiniEl("div");
    board.appendChild(svg);
    const elNodeById = {};
    for (const el of elements) {
      const dom = new MiniEl(el.tag);
      dom.setAttribute("data-gloss-el", el.element_id);
      if (el.stroke) dom.setAttribute("stroke", el.stroke);
      if (el.stroke_width) dom.setAttribute("stroke-width", String(el.stroke_width));
      svg.appendChild(dom);
      elNodeById[el.element_id] = dom;
    }

    rt.setMounted(crys, svg);
    rt.renderSvgOverlays(crys, svg);
    rt.wireBoardInteractions(crys, board, svg);

    // 1. All 3 internal nodes rendered as <g data-gk-tree-node> with spacious hit targets
    const n7Hotspot = svg.querySelector('[data-gk-tree-node="P1_tree::7"]');
    const n6Hotspot = svg.querySelector('[data-gk-tree-node="P1_tree::6"]');
    expect(n7Hotspot).toBeTruthy();
    expect(n6Hotspot).toBeTruthy();

    // 2. Click node 7 -> selects TipC + TipD AND lights up internal stem EH7 + descendant branches EH3/EV3/EH4/EV4!
    n7Hotspot.dispatch("click");
    expect(rt.state.activeClade.nodeId).toBe("7");
    expect(rt.state.selectedEntities).toEqual(["TipC", "TipD"]);
    const anchor = rt.cladeCommentAnchor(crys);
    expect(anchor).toEqual({kind:"point", point_pt:[110,170], label:"P1_tree::7", entities:["TipC","TipD"]});
    expect(rt.commentCladeNode(crys, {anchor}).nodeId).toBe("7");
    expect(rt.commentCladeNode(crys, {anchor, source_capture_id:"another-tree"})).toBeNull();
    expect(rt.commentCladeNode(crys, {anchor:{...anchor, entities:["TipA","TipB"]}})).toBeNull();
    expect(rt.cladeCommentAnchor({figure_id:"another-figure"})).toBeNull();
    expect(elNodeById["EH7"].style.opacity).toBe("1");
    expect(elNodeById["EH7"].style.stroke).toBe("#1d4e89");
    expect(elNodeById["EV3"].style.opacity).toBe("1");
    expect(elNodeById["EH6"].style.opacity).toBe("0.18"); // non-selected sibling dimmed
    expect(lastToast).toContain("节点 7");

    // 3. Hover node 6 WHILE node 7 is selected (exact user screenshot scenario!)
    const n6Live = svg.querySelector('[data-gk-tree-node="P1_tree::6"]');
    const n6Hit = n6Live.children[0];
    inspectorRefreshCalls = 0;
    figureRefreshCalls = 0;

    n6Live.dispatch("mouseenter");
    // Simulate browser firing mousemove on the hit circle right after mouseenter!
    n6Hit.dispatch("mousemove");

    expect(rt.state.hoveredClade.nodeId).toBe("6");
    expect(hoverHud.classList.contains("visible")).toBe(true); // NOT killed by svg.mousemove!
    expect(hoverHud.innerHTML).toContain("分支节点 6");
    expect(inspectorRefreshCalls).toBe(0); // Workspace Inspector/Table NOT wiped on hover!
    expect(figureRefreshCalls).toBeGreaterThan(0);

    // Distinct visual contrast: hovered node 6 in sky-blue (#0284c7, opacity 1), active node 7 stays visible (#1d4e89, opacity 0.72)!
    expect(elNodeById["EH6"].style.opacity).toBe("1");
    expect(elNodeById["EH6"].style.stroke).toBe("#0284c7");
    expect(elNodeById["EH1"].style.opacity).toBe("1");
    expect(elNodeById["EH7"].style.opacity).toBe("0.72");
    expect(elNodeById["EH7"].style.stroke).toBe("#1d4e89");

    // Leave node 6 -> returns cleanly to node 7 active selection
    n6Live.dispatch("mouseleave");
    expect(rt.state.hoveredClade).toBeNull();
    expect(elNodeById["EH7"].style.opacity).toBe("1");
    expect(elNodeById["EH6"].style.opacity).toBe("0.18");

    // 4. Click an internal branch line directly (EH6) -> selects clade 6 (NEVER empty internal row!)
    elNodeById["EH6"].dispatch("mousedown");
    expect(rt.state.activeClade.nodeId).toBe("6");
    expect(rt.state.selectedEntities).toEqual(["TipA", "TipB"]);

    // 5. Click a tip label in review mode (ET3 = TipC) -> selects TipC and clears stale activeClade!
    elNodeById["ET3"].dispatch("mousedown");
    expect(rt.state.activeClade).toBeNull();
    expect(rt.state.selectedEntities).toEqual(["TipC"]);

    // 6. Click blank SVG background -> cleanly clears selection
    svg.dispatch("mousedown", { clientX: 10, clientY: 10 });
    fakeWindow.dispatchWin("mouseup", { clientX: 10, clientY: 10 });
    expect(rt.state.selectedEntities).toEqual([]);
    expect(rt.state.activeClade).toBeNull();
  });
});

