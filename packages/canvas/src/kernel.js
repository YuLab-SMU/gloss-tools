  /* ===== CORE OBJECT SPACE STATE & GENERIC .GLOSS KERNEL ===== */

  function defaultEditDoc() {
    return {
      activeViewId: "__original__",
      textOffsets: {},   // { eid: { dx, dy } }
      textOverrides: {}, // { eid: "new text" }
      textStyles: {},    // { eid: { fontSize, fontWeight, fill, hidden } }
      translations: {},  // { origNormalizedText: "translated text" } (non-destructive reading overlay, never alters numbers)
      translationActive: false,
      callouts: [],      // [{ id, elementId, anchorX, anchorY, labelX, labelY, text }]
    };
  }

  function cloneJson(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  var state = {
    envelope: null,
    liveServer: false,
    activeProjectId: null,
    availableProjects: [],
    crystals: {},        // { figId: hydratedCrystal }
    figureOrder: [],     // ordered figIds
    projectArtifacts: [],// [{ ...meta, content, scope: "project" }]

    // Spatial Stage state (Primitive 1)
    activeFigId: null,
    stageFigIds: [],     // ordered figures pinned onto the spatial stage
    zoom: 1.0,
    panX: 0,
    panY: 0,

    // Semantic Selection & Addressing state (Primitive 2)
    selectedEntities: [],
    hoveredEntities: [],
    selectedMark: null,     // { figId, elementId, role, row, entities, text, editPolicy }
    selectedTextEl: null,   // { figId, elementId }
    selectedTextIds: [],    // [eid1, eid2, ...] for Shift+Click batch styling & alignment on activeFigId
    selectedCalloutId: null,
    brushedMarks: [],       // [{ figId, elementId, entities, row }]
    brushedBoxPt: null,     // [x0, y0, x1, y1] on activeFigId when marquee-brushed
    brushTool: false,
    calloutTool: false,
    commentTool: false,
    hideResolvedPins: false,
    showOobXray: false,

    // Spatial Comments UI state
    activeCommentId: null,
    commentFilter: "all",   // "all" | "open" | "resolved"
    commentScope: "figure", // "figure" | "all"
    spacePressed: false,
    _suppressSseToastUntil: 0,
    _dockTabInitialized: false,

    // Slots & Dock state (Primitives 4 & 5)
    uiMode: "review",       // "review" (clean advisor/reviewer view) | "edit" (author vector layout polish)
    _uiModeUserSet: false,
    focusFullscreen: false,
    curtainCompare: false,
    curtainPct: 50,
    showInternalTables: false,
    showInternalCols: false,
    hasUnsavedOfflineComments: false,
    dockOpen: true,
    dockWidth: 372,
    dockTab: "inspect",     // "inspect" | "comments" | "artifacts"
    inspectSubTab: "selection", // "selection" | "table" | "source" | "trust"
    activeTableId: null,
    tableSearch: "",
    activeSourceIdx: 0,

    activeDockArtifactId: null,
    activeDrawerArtifactId: null,
    drawerOpen: false,
    drawerHeight: 240,
    overlayOpen: true,
    disabledArtifactIds: {},

    // Living Grammar & Pluggable Surface state (Module 07)
    livingSpec: null,
    activeSurface: "workbench",   // "workspace" | "workbench" | "manuscript-plate" | "scrolly-story" | "figure-graph"
    _surfaceUserSet: false,
    workspaceLayout: null,        // Composable Split+Tabs WorkspaceLayout tree (Rho-inspired)
    workspaceUndo: [],
    activeStoryStepIdx: 0,
    activeClade: null,            // { figId, treeId, nodeId, nodeKey, members, nMembers }
    matrixHoverPt: null,          // { figId, x, y }
    grammarCutoffValues: {},      // { selId: numericValue }
    graphFilter: "all",           // "all" | "lineage" | "domain" | "bridge"
    graphSearchEntity: "",
    graphSelected: null,          // { kind: "node"|"edge"|"flip", ... }
    graphNodeOffsets: {},         // { figId: { x, y } } persisted dragged layout in figure-graph
    graphCompactCards: false,
    graphLegendOpen: false,
    graphAlertsDismissed: false,

    theme: "light",
  };

  function getActiveCrystal() {
    return state.activeFigId ? state.crystals[state.activeFigId] || null : null;
  }

  function pushEditHistory(crys) {
    if (!crys) return;
    crys.editUndo.push(cloneJson(crys.editDoc));
    if (crys.editUndo.length > 40) crys.editUndo.shift();
    crys.editRedo = [];
  }

  function undoEdit() {
    var crys = getActiveCrystal();
    if (!crys || !crys.editUndo.length) return;
    crys.editRedo.push(cloneJson(crys.editDoc));
    crys.editDoc = crys.editUndo.pop();
    scheduleSaveCanvasEdits(crys);
    renderAll();
    showToast("已撤销上一步编辑");
  }

  function redoEdit() {
    var crys = getActiveCrystal();
    if (!crys || !crys.editRedo.length) return;
    crys.editUndo.push(cloneJson(crys.editDoc));
    crys.editDoc = crys.editRedo.pop();
    scheduleSaveCanvasEdits(crys);
    renderAll();
    showToast("已重做编辑");
  }

  var _saveEditsTimers = {};
  function scheduleSaveCanvasEdits(crys) {
    if (!crys) return;
    if (!crys.workspace) crys.workspace = {};
    crys.workspace.canvas_edits = cloneJson(crys.editDoc);
    syncEnvelopeFromState();
    if (!state.liveServer) return;
    var fid = crys.figure_id;
    clearTimeout(_saveEditsTimers[fid]);
    _saveEditsTimers[fid] = setTimeout(function () {
      state._suppressSseToastUntil = Date.now() + 1800;
      fetch("/api/canvas-edits", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ figure_id: fid, edit_doc: crys.editDoc }),
      }).catch(function () {});
    }, 320);
  }

  function parseCsv(text) {
    if (!text) return { cols: [], rows: [] };
    var rows = [], cur = [], field = "", inQuotes = false;
    var s = String(text).replace(/\r\n/g, "\n").replace(/\r/g, "\n");
    for (var i = 0; i < s.length; i++) {
      var ch = s[i];
      if (inQuotes) {
        if (ch === '"') {
          if (s[i + 1] === '"') { field += '"'; i++; }
          else inQuotes = false;
        } else {
          field += ch;
        }
      } else {
        if (ch === '"') inQuotes = true;
        else if (ch === ",") { cur.push(field); field = ""; }
        else if (ch === "\n") {
          cur.push(field);
          if (cur.length > 1 || cur[0] !== "") rows.push(cur);
          cur = []; field = "";
        } else {
          field += ch;
        }
      }
    }
    if (field.length || cur.length) {
      cur.push(field);
      if (cur.length > 1 || cur[0] !== "") rows.push(cur);
    }
    if (!rows.length) return { cols: [], rows: [] };
    var cols = rows[0];
    var out = [];
    for (var r = 1; r < rows.length; r++) {
      var obj = {};
      for (var c = 0; c < cols.length; c++) obj[cols[c]] = rows[r][c] !== undefined ? rows[r][c] : "";
      out.push(obj);
    }
    return { cols: cols, rows: out };
  }

  function cleanToken(raw) {
    if (raw === null || raw === undefined) return "";
    var s = String(raw).trim();
    if (!s || s === "NA" || s === "null" || s === "undefined") return "";
    return s;
  }

  function readBundleJson(bf, rel, fallback) {
    var entry = bf && bf[rel];
    if (!entry || !entry.text) return fallback;
    try { return JSON.parse(entry.text); } catch (e) { return fallback; }
  }

  function resolvePlotTitleMeta(figId, rawTitle, texts) {
    var best = null;
    (texts || []).forEach(function (tx) {
      if (tx.semantic_role !== "plot_title") return;
      var txt = String(tx.block_text || tx.text || "").trim();
      if (!txt) return;
      var fs = parseFloat(tx.font_size || "0") || 0;
      if (!best || fs > best.fs) best = { text: txt, fs: fs, elementId: tx.element_id || null };
    });
    var chosen = (best && best.text) || String(rawTitle || "").trim() || figId;
    var first = chosen.split("\n")[0].trim();
    return {
      displayName: first.length > 46 ? first.slice(0, 44) + "…" : first,
      titleElementId: (best && best.elementId) || null,
    };
  }

  var INTERNAL_GEOM_COLS = {
    _row_id: 1, _raw_row_id: 1, PANEL: 1, group: 1, _group_key: 1,
    x: 1, y: 1, xmin: 1, xmax: 1, ymin: 1, ymax: 1, xend: 1, yend: 1,
    angle: 1, branch: 1, "branch.length": 1, parent: 1, node: 1, isTip: 1,
    colour: 1, fill: 1, size: 1, alpha: 1, shape: 1, stroke: 1, linetype: 1, linewidth: 1,
    italic_lbl: 1, xmaxtmp: 1, geometry: 1
  };

  function isInternalBuiltTable(tid) {
    return /^built_layer\d+/i.test(String(tid || ""));
  }

  function isInternalGeomCol(colName) {
    return Boolean(INTERNAL_GEOM_COLS[String(colName || "")]);
  }

  function isWktGeometryValue(val) {
    if (val === null || val === undefined) return false;
    var s = String(val).trim();
    if (s.length < 8) return false;
    return /^(?:MULTI)?(?:POLYGON|LINESTRING|POINT|GEOMETRYCOLLECTION)\s*(?:Z|M|ZM)?\s*\(/i.test(s);
  }

  function isHiddenGeomField(colName, val) {
    return isInternalGeomCol(colName) || (val !== undefined && val !== null && isWktGeometryValue(val));
  }

  function humanizeViewName(vid) {
    if (!vid || vid === "__original__") return "原图";
    var s = String(vid);
    var map = {
      "colorblind-safe": "色盲友好版",
      "nature-single": "单栏投稿版",
      "nature-double": "双栏投稿版",
      "science-col": "Science 单栏版",
      "pov-minimal": "极简投稿版",
      "slide-spotlight": "汇报高亮版",
      "grayscale-print": "灰度双通道版",
      "supplement-annotated": "补充标注版",
      "natcomm_single_cb": "单栏色盲版",
      "natcomm_single_cb_v2": "单栏色盲版 (v2)",
      "cc_double_cb": "双栏色盲版",
      "reviewer2_spotlight": "聚光灯标注版",
      "reviewer2_spotlight_v2": "聚光灯标注版 (v2)",
      "meeting_spotlight_tx18": "靶标聚光灯版",
      "nature_colorblind": "顶刊色盲版"
    };
    if (map[s]) return map[s];
    if (/(^|[_-])cb([_-]|$)|colorblind/i.test(s) && /double/i.test(s)) return "双栏色盲版";
    if (/(^|[_-])cb([_-]|$)|colorblind/i.test(s) && /single/i.test(s)) return "单栏色盲版";
    if (/(^|[_-])cb([_-]|$)|colorblind/i.test(s) && /replay/i.test(s)) return "色盲友好版 (复用)";
    if (/(^|[_-])cb([_-]|$)|colorblind/i.test(s)) return "色盲友好版";
    if (/grayscale/i.test(s)) return "灰度双通道版";
    if (/pov/i.test(s)) return "极简投稿版";
    if (/spotlight/i.test(s)) return "重点高亮版";
    return s.replace(/_/g, " ");
  }

  function describeViewTooltip(vid) {
    if (!vid || vid === "__original__") return "显示 R 原始渲染画面";
    var h = humanizeViewName(vid);
    return "切换至免重跑 R 的派生投稿视图：" + h + "（ID: " + String(vid) + "，锁定底层数据坐标零偏移）";
  }

  function humanizeTableName(tid) {
    if (!tid || tid === "raw") return "原始数据表";
    var s = String(tid);
    if (/^anno_top/i.test(s)) return "顶部临床注释";
    if (/^anno_bottom/i.test(s)) return "底部临床注释";
    if (/^anno_(right|left)/i.test(s)) return "侧边统计注释";
    if (/^matrix_/i.test(s)) {
      var core = s.replace(/^matrix_/i, "").replace(/_\d+$/, "");
      return core ? ("主矩阵 · " + core) : "主矩阵数值";
    }
    return s.replace(/_\d+$/, "").replace(/_/g, " ");
  }

  function getShortObjectLabel(crys, idx) {
    if (!crys) return "未载入图表";
    var full = getLiveDisplayName(crys);
    var prefix = typeof idx === "number" ? ("图" + (idx + 1) + " · ") : "";
    if (full && full !== crys.figure_id) {
      var clean = full.replace(/\s*\([^)]*\)\s*$/, "").trim();
      return prefix + (clean.length > 22 ? clean.slice(0, 21) + "…" : clean);
    }
    return prefix + crys.figure_id;
  }

  function extractEntitySummaryFields(crys, entities) {
    if (!crys || !entities || !entities.length) return [];
    var wanted = {};
    entities.forEach(function (e) { var k = cleanToken(e); if (k) wanted[k.toLowerCase()] = k; });
    var tids = Object.keys(crys.tables || {}).filter(function (t) { return !isInternalBuiltTable(t); });
    if (!tids.length) tids = Object.keys(crys.tables || {});
    var results = [];
    var seenEntity = {};

    tids.forEach(function (tid) {
      var tbl = crys.tables[tid];
      if (!tbl || !tbl.rows || !tbl.rows.length) return;
      // Check if matrix table has entity as a column header (e.g. HCC_P19 in matrix_Z)
      tbl.cols.forEach(function (col) {
        var low = String(col).toLowerCase();
        if (wanted[low] && tbl.cols.indexOf("row_label") >= 0) {
          var pairs = [];
          tbl.rows.forEach(function (r) {
            var rl = cleanToken(r.row_label);
            var val = r[col];
            if (rl && val !== undefined && val !== "" && pairs.length < 8) {
              pairs.push([rl, String(val)]);
            }
          });
          if (pairs.length && !seenEntity[col + "::" + tid]) {
            seenEntity[col + "::" + tid] = 1;
            results.push({ entity: col, table: tid, pairs: pairs });
          }
        }
      });
      // Check row-level matches
      tbl.rows.forEach(function (r) {
        var matchedEnt = null;
        Object.keys(r).forEach(function (k) {
          if (isHiddenGeomField(k, r[k])) return;
          var v = cleanToken(r[k]);
          if (v && wanted[v.toLowerCase()]) matchedEnt = v;
        });
        if (matchedEnt && !seenEntity[matchedEnt + "::" + tid]) {
          seenEntity[matchedEnt + "::" + tid] = 1;
          var pairs = [];
          Object.keys(r).forEach(function (k) {
            if (isHiddenGeomField(k, r[k])) return;
            var val = cleanToken(r[k]);
            if (val && val !== matchedEnt && pairs.length < 8) pairs.push([k, val]);
          });
          if (pairs.length) results.push({ entity: matchedEnt, table: tid, pairs: pairs });
        }
      });
    });
    return results.slice(0, 4);
  }

  function getLiveDisplayName(crys) {
    if (!crys) return "未载入图表";
    if (crys.titleElementId && crys.editDoc && crys.editDoc.textOverrides && crys.editDoc.textOverrides[crys.titleElementId] !== undefined) {
      var ov = String(crys.editDoc.textOverrides[crys.titleElementId] || "").split("\n")[0].trim();
      if (ov) return ov.length > 46 ? ov.slice(0, 44) + "…" : ov;
    }
    return crys.displayName || crys.figure_id;
  }

  function extractArtifactsList(artBundle, scope, figId) {
    var items = (artBundle && artBundle.items) || [];
    var contents = (artBundle && artBundle.contents) || {};
    return items.map(function (m) {
      var aid = String(m.artifact_id || "");
      return Object.assign({}, m, {
        artifact_id: aid,
        scope: scope,
        figure_id: figId || null,
        slot: String(m.slot || "dock").toLowerCase(),
        content: contents[aid] !== undefined ? contents[aid] : (m.content || ""),
      });
    });
  }

  function hydrateCrystal(rawEntry) {
    var bf = rawEntry.bundle_files || {};
    var am = readBundleJson(bf, "asset-map.json", {});
    var manifest = readBundleJson(bf, "manifest.json", {});
    var elements = readBundleJson(bf, "scene/elements.json", []);
    var texts = readBundleJson(bf, "scene/texts.json", []);
    var leaves = readBundleJson(bf, "scene/leaves.json", []);
    var origSvg = (bf["scene/scene.svg"] && bf["scene/scene.svg"].text) || (bf["assets/original.svg"] && bf["assets/original.svg"].text) || "";

    var page = am.page || {};
    var ir = am.ir || {};
    var widthPt = Number(page.width_pt || (page.width_in ? page.width_in * 72 : 600)) || 600;
    var heightPt = Number(page.height_pt || (page.height_in ? page.height_in * 72 : 400)) || 400;

    // Parse all CSV tables generically (with two-tier lazy chunk preview support for 50k+ row crystals)
    var tables = {};
    var lazyTables = {};
    Object.keys(bf).sort().forEach(function (rel) {
      if (rel.indexOf("tables/") === 0 && rel.slice(-4) === ".csv") {
        var tid = rel.slice(7, -4);
        if (bf[rel].text) {
          tables[tid] = parseCsv(bf[rel].text);
        } else if (bf[rel].lazy_chunk) {
          tables[tid] = bf[rel].preview_text ? parseCsv(bf[rel].preview_text) : { cols: [], rows: [] };
          tables[tid]._lazy = true;
          tables[tid]._fullBytes = bf[rel].bytes || 0;
          lazyTables[tid] = rel;
        }
      }
    });

    // Embedded sources
    var sources = [];
    Object.keys(bf).sort().forEach(function (rel) {
      if (rel.indexOf("sources/code/") === 0 && bf[rel].text) {
        sources.push({ name: rel.slice("sources/code/".length), path: rel, text: bf[rel].text });
      }
    });

    var leafById = {};
    leaves.forEach(function (lf) { if (lf.leaf_id) leafById[lf.leaf_id] = lf; });
    var textByEl = {};
    texts.forEach(function (tx) { if (tx.element_id) textByEl[tx.element_id] = tx; });

    var tableRowMap = {};
    Object.keys(tables).forEach(function (tid) {
      var m = {};
      tables[tid].rows.forEach(function (row, idx) {
        var rid = row._row_id !== undefined && row._row_id !== "" ? String(row._row_id) : String(idx + 1);
        m[rid] = row;
      });
      tableRowMap[tid] = m;
    });

    var matrixTid = Object.keys(tables).find(function (k) { return k.indexOf("matrix_") === 0; }) || null;
    var primaryRawTid = tables.raw ? "raw" : (matrixTid || Object.keys(tables)[0] || null);
    var matrixColsByTid = {};
    Object.keys(tables).forEach(function (tid) {
      if (tid.indexOf("matrix_") === 0 && tables[tid]) {
        matrixColsByTid[tid] = tables[tid].cols.filter(function (c) {
          return c !== "_row_id" && c !== "row_label" && c !== "row_id";
        });
      }
    });
    var matrixTable = matrixTid ? tables[matrixTid] : null;
    var matrixCols = matrixTid ? (matrixColsByTid[matrixTid] || []) : [];

    var irLayers = ir.layers || [];
    var layerById = {};
    irLayers.forEach(function (lyr) {
      if (lyr.layer_id !== undefined && lyr.layer_id !== null) {
        layerById[String(lyr.layer_id)] = lyr;
      }
    });
    var leafToLayer = {};
    var leafToLineage = {};
    (am.lineage || []).forEach(function (ln) {
      if (!ln || !ln.leaf_id) return;
      leafToLineage[ln.leaf_id] = ln;
      if (ln.layer_id !== undefined && ln.layer_id !== null && layerById[String(ln.layer_id)]) {
        leafToLayer[ln.leaf_id] = layerById[String(ln.layer_id)];
      }
    });
    // Legacy compatibility if ir.layers carried leaf_ids directly
    irLayers.forEach(function (lyr) {
      (lyr.leaf_ids || []).forEach(function (lid) {
        if (!leafToLayer[lid]) leafToLayer[lid] = lyr;
      });
    });

    // Build fast structural-key index (node / label) on raw tables for safe legacy fallback
    var rawByNodeKey = {};
    var rawByUniqueLabel = {};
    Object.keys(tables).forEach(function (tid) {
      var tbl = tables[tid];
      if (!tbl || !tbl.rows || !tbl.rows.length) return;
      if (tbl.cols.indexOf("node") >= 0) {
        var nm = {};
        var dup = false;
        tbl.rows.forEach(function (r) {
          var nv = r.node !== undefined && r.node !== null ? String(r.node).trim() : "";
          if (!nv) return;
          if (nm[nv]) dup = true;
          nm[nv] = r;
        });
        if (!dup) rawByNodeKey[tid] = nm;
      }
      if (tbl.cols.indexOf("label") >= 0) {
        var lm = {};
        var lcounts = {};
        tbl.rows.forEach(function (r) {
          var lv = r.label !== undefined && r.label !== null ? String(r.label).trim() : "";
          if (!lv) return;
          lcounts[lv] = (lcounts[lv] || 0) + 1;
          lm[lv] = r;
        });
        var uniqLm = {};
        Object.keys(lm).forEach(function (lv) {
          if (lcounts[lv] === 1) uniqLm[lv] = lm[lv];
        });
        rawByUniqueLabel[tid] = uniqLm;
      }
    });

    function isCompoundMemberList(colName, rawStr) {
      var sv = String(rawStr || "").trim();
      if (sv.indexOf("/") < 0 || sv.length <= 8) return false;
      var colLow = String(colName || "").trim().toLowerCase();
      if (/^(geneid|gene_id|genes|core_enrichment|leading_edge|members|pathway_genes|items)$/.test(colLow)) {
        return true;
      }
      // Guard against WHO influenza / coronavirus / pathogen strain names (e.g. A/human/TX/18/2024, hCoV-19/Wuhan/...)
      if (/^([ABCD]|hCoV|SARS|RSV|DENV|ZIKV|EBOV)\//i.test(sv)) return false;
      var parts = sv.split("/").map(function (p) { return p.trim(); }).filter(Boolean);
      if (parts.length < 3) return false;
      // Year or pure numeric serial segments strongly indicate strain/date identifiers rather than gene/feature lists
      for (var pi = 0; pi < parts.length; pi++) {
        if (/^(19|20)\d{2}$/.test(parts[pi]) || /^\d{1,4}$/.test(parts[pi])) return false;
        if (!/^[A-Za-z][A-Za-z0-9._-]{1,30}$/.test(parts[pi])) return false;
      }
      return true;
    }

    // Declared entity columns directly from protocol asset-map.json (zero domain hardcoding!)
    var declaredEntityCols = {};
    (am.entities || []).forEach(function (ent) {
      (ent.bindings || []).forEach(function (b) {
        if (b.column) declaredEntityCols[b.column] = ent.entity_role || ent.name || "entity";
      });
    });

    var roleContracts = (am.scene && am.scene.role_contracts) || {};
    var elMeta = {};
    var entityToMarks = {};
    var entityToLabels = {};

    function addToIndex(map, tok, eid) {
      if (!tok) return;
      if (!map[tok]) map[tok] = [];
      if (map[tok].indexOf(eid) < 0) map[tok].push(eid);
    }

    // Parse U6 `scene/polygons/<leaf_id>.json` sidecars for geometry-verified spatial polygon row binding
    var polygonSidecars = {};
    Object.keys(bf).sort().forEach(function (rel) {
      if (rel.indexOf("scene/polygons/") === 0 && rel.slice(-5) === ".json" && bf[rel].text) {
        var pdoc = readBundleJson(bf, rel, null);
        if (pdoc && Array.isArray(pdoc.polygons) && pdoc.polygons.length) {
          var plid = pdoc.leaf_id || rel.slice("scene/polygons/".length, -5);
          polygonSidecars[plid] = pdoc;
        }
      }
    });

    var polyMatchByEl = {};
    var polyLeafIds = Object.keys(polygonSidecars);
    if (polyLeafIds.length) {
      var elsByPolyLeaf = {};
      elements.forEach(function (el) {
        if (el && el.element_id && el.leaf_id && polygonSidecars[el.leaf_id]) {
          if (!elsByPolyLeaf[el.leaf_id]) elsByPolyLeaf[el.leaf_id] = [];
          elsByPolyLeaf[el.leaf_id].push(el);
        }
      });
      polyLeafIds.forEach(function (plid) {
        var pdoc = polygonSidecars[plid];
        var polys = pdoc.polygons || [];
        var leafEls = elsByPolyLeaf[plid] || [];
        if (!polys.length || !leafEls.length) return;

        var pCenters = polys.map(function (p) {
          var bb = p && p.bbox_pt;
          if (!Array.isArray(bb) || bb.length < 4) return null;
          var px0 = Number(bb[0]), py0 = Number(bb[1]), px1 = Number(bb[2]), py1 = Number(bb[3]);
          if (!isFinite(px0) || !isFinite(py0) || !isFinite(px1) || !isFinite(py1)) return null;
          return { cx: 0.5 * (px0 + px1), cy: 0.5 * (py0 + py1), poly: p };
        });

        // Fast O(N) path when draw order aligns 1:1 within 2.5 pt
        if (leafEls.length === polys.length) {
          var seqOk = true;
          for (var si = 0; si < leafEls.length; si++) {
            var elS = leafEls[si], pcS = pCenters[si];
            var ex0 = Number(elS.bbox_x0), ey0 = Number(elS.bbox_y0), ex1 = Number(elS.bbox_x1), ey1 = Number(elS.bbox_y1);
            if (!pcS || !isFinite(ex0) || !isFinite(ey0) || !isFinite(ex1) || !isFinite(ey1)) {
              seqOk = false; break;
            }
            if (Math.hypot(0.5 * (ex0 + ex1) - pcS.cx, 0.5 * (ey0 + ey1) - pcS.cy) > 2.5) {
              seqOk = false; break;
            }
          }
          if (seqOk) {
            for (var sj = 0; sj < leafEls.length; sj++) {
              polyMatchByEl[leafEls[sj].element_id] = { doc: pdoc, poly: polys[sj] };
            }
            return;
          }
        }

        // Uniform 32x32 grid spatial nearest-bbox-center alignment for reordered/clipped polygon leaves
        var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
        pCenters.forEach(function (pc) {
          if (!pc) return;
          if (pc.cx < minX) minX = pc.cx;
          if (pc.cx > maxX) maxX = pc.cx;
          if (pc.cy < minY) minY = pc.cy;
          if (pc.cy > maxY) maxY = pc.cy;
        });
        if (!isFinite(minX)) return;
        var gdim = 32;
        var sx = Math.max((maxX - minX) / gdim, 1e-6);
        var sy = Math.max((maxY - minY) / gdim, 1e-6);
        var buckets = {};
        pCenters.forEach(function (pc, idx) {
          if (!pc) return;
          var gx = Math.max(0, Math.min(gdim - 1, Math.floor((pc.cx - minX) / sx)));
          var gy = Math.max(0, Math.min(gdim - 1, Math.floor((pc.cy - minY) / sy)));
          var bk = gx + "," + gy;
          if (!buckets[bk]) buckets[bk] = [];
          buckets[bk].push(idx);
        });
        var usedP = {};
        leafEls.forEach(function (el) {
          var ex0 = Number(el.bbox_x0), ey0 = Number(el.bbox_y0), ex1 = Number(el.bbox_x1), ey1 = Number(el.bbox_y1);
          if (!isFinite(ex0) || !isFinite(ey0) || !isFinite(ex1) || !isFinite(ey1)) return;
          var ecx = 0.5 * (ex0 + ex1), ecy = 0.5 * (ey0 + ey1);
          var tol = Math.max(2.5, 0.35 * Math.hypot(ex1 - ex0, ey1 - ey0));
          var gx0 = Math.max(0, Math.min(gdim - 1, Math.floor((ecx - minX) / sx)));
          var gy0 = Math.max(0, Math.min(gdim - 1, Math.floor((ecy - minY) / sy)));
          var bestIdx = -1, bestDist = tol;
          for (var dx = -1; dx <= 1; dx++) {
            for (var dy = -1; dy <= 1; dy++) {
              var arr = buckets[(gx0 + dx) + "," + (gy0 + dy)];
              if (!arr) continue;
              for (var k = 0; k < arr.length; k++) {
                var pi = arr[k];
                if (usedP[pi]) continue;
                var pc = pCenters[pi];
                var d = Math.hypot(ecx - pc.cx, ecy - pc.cy);
                if (d <= bestDist) { bestDist = d; bestIdx = pi; }
              }
            }
          }
          if (bestIdx >= 0) {
            usedP[bestIdx] = true;
            polyMatchByEl[el.element_id] = { doc: pdoc, poly: polys[bestIdx] };
          }
        });
      });
    }

    var dataLeaves = leaves.filter(function (lf) { return lf.semantic_role === "data_mark"; });

    elements.forEach(function (el) {
      var eid = el.element_id;
      if (!eid) return;
      var lf = el.leaf_id ? leafById[el.leaf_id] : null;
      var tx = textByEl[eid] || null;
      var role = (tx && tx.semantic_role) || (lf && lf.semantic_role) || el.part_role || "other";
      var contractTier = roleContracts[role] || null;
      var policy = (tx && tx.edit_policy) || (lf && lf.edit_policy) || (contractTier === "locked" || role === "data_mark" ? "geometry_locked" : "movable");

      var x0 = Number(el.bbox_x0), y0 = Number(el.bbox_y0), x1 = Number(el.bbox_x1), y1 = Number(el.bbox_y1);
      var hasBox = isFinite(x0) && isFinite(y0) && isFinite(x1) && isFinite(y1);
      var cx = hasBox ? (x0 + x1) / 2 : Number(el.anchor_x);
      var cy = hasBox ? (y0 + y1) / 2 : Number(el.anchor_y);

      var rowData = null, rowLabel = null, colLabel = null, cellVal = null;
      var tokens = [];
      var memberTokens = []; // slash-delimited member lists (e.g. geneID: VEGFA/ADM/...) indexed for cross-figure highlighting without shadowing primary_token
      var specificTokens = []; // non-grouping declared entity tokens (prefer over cohort/treatment)
      var GROUP_ROLES = { treatment: true, group: true, cluster: true, program: true, cohort: true, condition: true };

      var polyHit = polyMatchByEl[eid] || null;
      var effBuiltRowId = el.built_row_id;
      var resolvedViaPoly = false;
      if (polyHit && polyHit.poly) {
        var pRec = polyHit.poly;
        var pDoc = polyHit.doc || {};
        var pTid = (pDoc.table_id && tableRowMap[pDoc.table_id]) ? pDoc.table_id : null;
        var pRawRid = (pRec.raw_row_id !== null && pRec.raw_row_id !== undefined && pRec.raw_row_id !== "") ? String(pRec.raw_row_id) : null;
        var pBuiltRid = (pRec.built_row_id !== null && pRec.built_row_id !== undefined && pRec.built_row_id !== "") ? String(pRec.built_row_id) : null;
        if (pTid && pRawRid && tableRowMap[pTid][pRawRid]) {
          rowData = tableRowMap[pTid][pRawRid];
          resolvedViaPoly = true;
        } else if (pTid && pBuiltRid && tableRowMap[pTid][pBuiltRid]) {
          rowData = tableRowMap[pTid][pBuiltRid];
          resolvedViaPoly = true;
        } else if (pRawRid && primaryRawTid && tableRowMap[primaryRawTid] && tableRowMap[primaryRawTid][pRawRid]) {
          rowData = tableRowMap[primaryRawTid][pRawRid];
          resolvedViaPoly = true;
        } else if (pBuiltRid !== null) {
          effBuiltRowId = pBuiltRid;
        }
      }

      if (!resolvedViaPoly && effBuiltRowId !== null && effBuiltRowId !== undefined && effBuiltRowId !== "") {
        var brid = String(effBuiltRowId);
        var linEntry = el.leaf_id ? (leafToLineage[el.leaf_id] || null) : null;
        var matchedLyr = leafToLayer[el.leaf_id] || null;
        if (!matchedLyr && lf && lf.semantic_role === "data_mark") {
          var dIdx = dataLeaves.indexOf(lf);
          matchedLyr = irLayers[dIdx] || irLayers[0] || null;
        }
        var boundTid = (linEntry && linEntry.table_id) || (matchedLyr && matchedLyr.built_table) || null;
        var hasColIdx = el.built_col_id !== null && el.built_col_id !== undefined && el.built_col_id !== "";
        var isMatrixTarget = (boundTid && boundTid.indexOf("matrix_") === 0 && tables[boundTid]) || (!boundTid && hasColIdx && matrixTable);
        if (isMatrixTarget) {
          var mTidUse = (boundTid && tables[boundTid]) ? boundTid : matrixTid;
          var mTbl = tables[mTidUse];
          var mCols = matrixColsByTid[mTidUse] || matrixCols;
          var rIdx = parseInt(brid, 10) - 1;
          var cIdx = hasColIdx ? (parseInt(el.built_col_id, 10) - 1) : -1;
          if (mTbl && rIdx >= 0 && rIdx < mTbl.rows.length) {
            rowData = mTbl.rows[rIdx];
            rowLabel = cleanToken(rowData.row_label || rowData[mTbl.cols[0]]);
            if (rowLabel) tokens.push(rowLabel);
            if (cIdx >= 0 && cIdx < mCols.length) {
              colLabel = cleanToken(mCols[cIdx]);
              if (colLabel) tokens.push(colLabel);
              cellVal = rowData[mCols[cIdx]];
            }
          }
        } else {
          var bTid = boundTid;
          var rTid = (matchedLyr && matchedLyr.raw_table) || primaryRawTid;
          var builtRow = bTid && tableRowMap[bTid] ? tableRowMap[bTid][brid] : null;
          var explicitRawRid = builtRow && (builtRow._raw_row_id || builtRow.raw_row_id);
          if (explicitRawRid && rTid && tableRowMap[rTid] && tableRowMap[rTid][String(explicitRawRid)]) {
            rowData = tableRowMap[rTid][String(explicitRawRid)];
          } else if (builtRow && builtRow.node !== undefined && builtRow.node !== "" && rTid && rawByNodeKey[rTid] && rawByNodeKey[rTid][String(builtRow.node).trim()]) {
            // Structural node-key join for phylogenetic/graph crystals lacking _raw_row_id
            rowData = rawByNodeKey[rTid][String(builtRow.node).trim()];
          } else if (builtRow && builtRow.label !== undefined && builtRow.label !== "" && rTid && rawByUniqueLabel[rTid] && rawByUniqueLabel[rTid][String(builtRow.label).trim()]) {
            rowData = rawByUniqueLabel[rTid][String(builtRow.label).trim()];
          } else if (builtRow && bTid && bTid.indexOf("anno_") === 0) {
            // Heatmap annotation tables are indexed directly by built_row_id -> annotation row
            rowData = builtRow;
          } else if (builtRow && rTid && tables[bTid] && tables[rTid] && tables[bTid].rows.length === tables[rTid].rows.length && tableRowMap[rTid][brid]) {
            // Only alias built_row_id -> raw_row_id when table cardinalities match 1:1
            rowData = tableRowMap[rTid][brid];
          } else {
            rowData = builtRow || null;
          }
        }
      }

      if (rowData) {
        Object.keys(rowData).forEach(function (k) {
          if (k === "_row_id" || k === "_raw_row_id" || k === "geometry") return;
          var val = rowData[k];
          if (!val || val === "NA" || isWktGeometryValue(val)) return;
          var sv = String(val);
          if (declaredEntityCols[k]) {
            var dRole = String(declaredEntityCols[k] || "").toLowerCase();
            if (isCompoundMemberList(k, sv)) {
              sv.split("/").forEach(function (part) {
                var ct = cleanToken(part);
                if (ct && ct.length <= 80) memberTokens.push(ct);
              });
            }
            var tok = cleanToken(sv.replace(/\s*\(\d+\)\s*$/, ""));
            if (tok && tok.length <= 80) {
              tokens.push(tok);
              if (!GROUP_ROLES[dRole]) specificTokens.push(tok);
            }
          } else if (isCompoundMemberList(k, sv)) {
            // Generic slash-delimited member list (e.g. clusterProfiler geneID / core_enrichment)
            sv.trim().split("/").forEach(function (part) {
              var ct = cleanToken(part);
              if (ct && ct.length >= 2 && ct.length <= 48) memberTokens.push(ct);
            });
          } else if (Object.keys(declaredEntityCols).length === 0) {
            // Fallback when bundle declares no explicit entity columns: index first short string columns
            var st = cleanToken(val);
            if (st && isNaN(Number(st)) && st.length <= 48) tokens.push(st);
          }
        });
      } else if (polyHit && polyHit.poly && polyHit.poly.poly_id) {
        var pTok = cleanToken(polyHit.poly.poly_id);
        if (pTok) {
          tokens.push(pTok);
          specificTokens.push(pTok);
        }
      }

      var rawText = (tx && (tx.block_text || tx.text)) || el.text || "";
      var cleanTxt = cleanToken(rawText);
      if (el.tag === "text" && cleanTxt) {
        tokens.push(cleanTxt);
        var line0 = cleanToken(String(rawText).split("\n")[0].replace(/\s*\(\d+\)\s*$/, ""));
        if (line0) tokens.push(line0);
      }

      var uniqTokens = [];
      var seen = {};
      tokens.forEach(function (t) {
        if (t && !seen[t]) { seen[t] = true; uniqTokens.push(t); }
      });

      elMeta[eid] = {
        element_id: eid,
        leaf_id: el.leaf_id || null,
        tag: el.tag || "",
        semantic_role: role,
        edit_policy: policy,
        text: rawText,
        bbox: hasBox ? [x0, y0, x1, y1] : null,
        center: isFinite(cx) && isFinite(cy) ? [cx, cy] : null,
        fill: el.fill || null,
        stroke: el.stroke || null,
        font_size: el.font_size || (tx && tx.font_size) || null,
        is_halo_clone: false,
        halo_ids: [],
        halo_owner: null,
        row: rowData,
        row_label: rowLabel,
        col_label: colLabel,
        cell_val: cellVal,
        tokens: uniqTokens,
        specific_tokens: specificTokens,
        primary_token: rowLabel || specificTokens[0] || uniqTokens[0] || null,
      };

      if (role === "data_mark") {
        uniqTokens.forEach(function (t) { addToIndex(entityToMarks, t, eid); });
        memberTokens.forEach(function (t) { addToIndex(entityToMarks, t, eid); });
      } else if (el.tag === "text") {
        uniqTokens.forEach(function (t) { addToIndex(entityToLabels, t, eid); });
      }
    });

    // Refine primary_token specificity: avoid picking a broad cohort/treatment token when a specific item label exists
    Object.keys(elMeta).forEach(function (eid) {
      var em = elMeta[eid];
      if (em.semantic_role !== "data_mark" || em.row_label) return;
      var pool = (em.specific_tokens && em.specific_tokens.length) ? em.specific_tokens : em.tokens;
      if (!pool || !pool.length) return;
      // Prefer readable non-code tokens with smallest hit count (most specific item label)
      var best = pool[0], bestScore = Infinity;
      pool.forEach(function (tok) {
        if (/^#[0-9a-f]{3,8}$/i.test(tok)) return;
        var freq = (entityToMarks[tok] || []).length || 999;
        var penalty = (/^[A-Z]+:\d+$/.test(tok) ? 0.5 : 0); // slight preference for human Description over GO:000xxxx when tied
        var sc = freq + penalty;
        if (sc < bestScore) { bestScore = sc; best = tok; }
      });
      em.primary_token = best;
    });

    // Pair shadowtext/ggrepel white halo clone <text> rings (fill:#FFFFFF or stroke:#FFFFFF) with their foreground label
    function isWhiteCol(c) {
      if (!c) return false;
      var s = String(c).trim().toLowerCase();
      return s === "#ffffff" || s === "#fff" || s === "white" || s === "rgb(255, 255, 255)" || s === "rgb(255,255,255)";
    }
    var fgTexts = [], haloCandidates = [];
    Object.keys(elMeta).forEach(function (eid) {
      var em = elMeta[eid];
      if (em.tag !== "text" || !em.text) return;
      if (isWhiteCol(em.fill) || isWhiteCol(em.stroke)) haloCandidates.push(em);
      else fgTexts.push(em);
    });
    haloCandidates.forEach(function (hc) {
      var normH = cleanToken(hc.text);
      var bestOwner = null, bestDist = 4.5;
      fgTexts.forEach(function (fg) {
        if (cleanToken(fg.text) !== normH) return;
        if (hc.center && fg.center) {
          var d = Math.hypot(hc.center[0] - fg.center[0], hc.center[1] - fg.center[1]);
          if (d < bestDist) { bestDist = d; bestOwner = fg; }
        }
      });
      if (bestOwner) {
        hc.is_halo_clone = true;
        hc.halo_owner = bestOwner.element_id;
        bestOwner.halo_ids.push(hc.element_id);
      }
    });

    // Hydrate unified artifacts (with read-only fallback if an older envelope only has workspace.ai_ui)
    var ws = rawEntry.workspace || {};
    if (!Array.isArray(ws.comments)) ws.comments = [];
    var figArts = extractArtifactsList(rawEntry.artifacts, "figure", rawEntry.figure_id);
    if (!figArts.length && ws.ai_ui && Array.isArray(ws.ai_ui.views)) {
      ws.ai_ui.views.forEach(function (v, idx) {
        var vid = String(v.view_id || ("legacy-" + (idx + 1)));
        var rawSlot = String(v.slot || "dock").toLowerCase();
        var normSlot = rawSlot === "bottom" ? "drawer" : ((rawSlot === "right" || rawSlot === "side") ? "dock" : rawSlot);
        var hasMarkup = Boolean(v.content || v.html || v.js);
        var body = hasMarkup
          ? (v.content || ((v.css ? "<style>\n" + v.css + "\n</style>\n" : "") + (v.html || "") + (v.js ? "\n<script>\n" + v.js + "\n<\/script>" : "")))
          : JSON.stringify(v, null, 2);
        figArts.push({
          artifact_id: vid,
          kind: "widget",
          title: v.title || vid,
          summary: v.summary || ("Legacy AI-UI (" + (v.type || "widget") + ")"),
          mime_type: hasMarkup ? "text/html" : "application/json",
          slot: normSlot,
          revision: 1,
          stale: false,
          tags: ["mounted-ui", "legacy-lifted"],
          anchors: v.anchors || {},
          scope: "figure",
          figure_id: rawEntry.figure_id,
          content: body,
        });
      });
    }

    var titleMeta = resolvePlotTitleMeta(rawEntry.figure_id, rawEntry.title, texts);
    var initEditDoc = defaultEditDoc();
    if (ws && ws.canvas_edits && typeof ws.canvas_edits === "object") {
      initEditDoc = Object.assign(initEditDoc, cloneJson(ws.canvas_edits));
      if (!initEditDoc.textOffsets) initEditDoc.textOffsets = {};
      if (!initEditDoc.textOverrides) initEditDoc.textOverrides = {};
      if (!initEditDoc.textStyles) initEditDoc.textStyles = {};
      if (!initEditDoc.translations) initEditDoc.translations = {};
      if (!Array.isArray(initEditDoc.callouts)) initEditDoc.callouts = [];
      if (initEditDoc.activeViewId !== "__original__" && !(rawEntry.views && rawEntry.views[initEditDoc.activeViewId])) {
        initEditDoc.activeViewId = "__original__";
      }
    }

    return {
      figure_id: rawEntry.figure_id,
      displayName: titleMeta.displayName,
      titleElementId: titleMeta.titleElementId,
      capture_id: rawEntry.capture_id || am.capture_id || "",
      parent_capture_id: rawEntry.parent_capture_id || am.parent_capture_id || null,
      schema_version: rawEntry.schema_version || am.schema_version || "1.3.0",
      engine: rawEntry.engine || page.engine || "gloss",
      widthPt: widthPt,
      heightPt: heightPt,
      origSvg: origSvg,
      assetMap: am,
      manifest: manifest,
      tables: tables,
      primaryTableId: primaryRawTid,
      sources: sources,
      elMeta: elMeta,
      entityToMarks: entityToMarks,
      entityToLabels: entityToLabels,
      views: rawEntry.views || {},
      artifacts: figArts,
      workspace: ws,
      dropXray: rawEntry.drop_xray || null,
      capabilities: rawEntry.capabilities || null,
      perceptualAudit: rawEntry.perceptual_audit || null,
      auditSummary: rawEntry.audit_summary || { gate_status: "PASS", manifest_valid: true, findings: [], claim_results: [] },
      editDoc: initEditDoc,
      editUndo: [],
      editRedo: [],
    };
  }

  function _offlineCommentsStorageKey(captureId) {
    return "gloss_offline_comments::" + String(captureId || "default");
  }

  function persistOfflineCommentsDraft() {
    if (state.liveServer || !state.envelope) return;
    try {
      var byFig = {};
      state.figureOrder.forEach(function (fid) {
        var c = state.crystals[fid];
        if (c) byFig[fid] = getCommentsForCrystal(c);
      });
      localStorage.setItem(_offlineCommentsStorageKey(state.envelope.capture_id), JSON.stringify(byFig));
    } catch (e) {}
  }

  function restoreOfflineCommentsDraft() {
    if (state.liveServer || !state.envelope) return;
    try {
      var raw = localStorage.getItem(_offlineCommentsStorageKey(state.envelope.capture_id));
      if (!raw) return;
      var byFig = JSON.parse(raw);
      if (!byFig || typeof byFig !== "object") return;
      Object.keys(byFig).forEach(function (fid) {
        var c = state.crystals[fid];
        var savedList = byFig[fid];
        var embLen = c ? getCommentsForCrystal(c).length : 0;
        if (c && Array.isArray(savedList) && savedList.length >= embLen) {
          if (savedList.length > embLen) state.hasUnsavedOfflineComments = true;
          c.workspace.comments = savedList;
        }
      });
    } catch (e) {}
  }

  function hydrateEnvelope(env) {
    var prevCrystals = state.crystals || {};
    state.envelope = env;
    state.liveServer = Boolean(env.live_server);
    if (!state._uiModeUserSet) {
      state.uiMode = state.liveServer ? "edit" : "review";
    }
    state.activeProjectId = env.active_project_id || null;
    state.availableProjects = env.available_projects || [];
    state.crystals = {};
    state.figureOrder = [];

    var pcs = env.project_crystals || {};
    var keys = Object.keys(pcs);
    if (!keys.length && env.bundle_files) {
      var pid = env.primary_figure_id || "figure";
      pcs[pid] = {
        figure_id: pid,
        title: env.title || pid,
        capture_id: env.capture_id,
        schema_version: env.schema_version,
        bundle_files: env.bundle_files,
        views: env.views || {},
        artifacts: env.artifacts || { items: [], contents: {} },
        workspace: env.workspace || {},
        drop_xray: env.drop_xray || null,
        capabilities: env.capabilities || null,
        perceptual_audit: env.perceptual_audit || null,
        audit_summary: env.audit_summary || {},
      };
      keys = [pid];
    }

    keys.forEach(function (fid) {
      var rawPcs = pcs[fid] || {};
      if (rawPcs.$ref_primary) {
        rawPcs = {
          figure_id: fid,
          title: rawPcs.title || env.title || fid,
          capture_id: env.capture_id,
          parent_capture_id: rawPcs.parent_capture_id || null,
          schema_version: env.schema_version,
          engine: rawPcs.engine || null,
          bundle_files: env.bundle_files || {},
          views: env.views || {},
          artifacts: env.artifacts || { items: [], contents: {} },
          workspace: env.workspace || {},
          drop_xray: env.drop_xray || null,
          capabilities: env.capabilities || null,
          audit_summary: env.audit_summary || {},
        };
      }
      var entry = Object.assign({ figure_id: fid }, rawPcs);
      var hydrated = hydrateCrystal(entry);
      // Preserve in-memory user direct edits & activeViewId across live SSE hot-syncs
      if (prevCrystals[fid]) {
        hydrated.editDoc = prevCrystals[fid].editDoc || hydrated.editDoc;
        hydrated.editUndo = prevCrystals[fid].editUndo || [];
        hydrated.editRedo = prevCrystals[fid].editRedo || [];
        if (hydrated.editDoc.activeViewId !== "__original__" && !hydrated.views[hydrated.editDoc.activeViewId]) {
          hydrated.editDoc.activeViewId = "__original__";
        }
      }
      state.crystals[fid] = hydrated;
      state.figureOrder.push(fid);
    });

    state.projectArtifacts = extractArtifactsList(env.project_artifacts, "project", null);

    var primary = env.primary_figure_id && state.crystals[env.primary_figure_id] ? env.primary_figure_id : state.figureOrder[0];
    if (!state.activeFigId || !state.crystals[state.activeFigId]) {
      state.activeFigId = primary || null;
    }
    state.stageFigIds = state.stageFigIds.filter(function (fid) { return Boolean(state.crystals[fid]); });
    if (!state.stageFigIds.length && state.activeFigId) {
      state.stageFigIds = [state.activeFigId];
    }
    restoreOfflineCommentsDraft();
    syncDefaultArtifactSlots();

    // Hydrate validated Living Figure Grammar spec & default Surface policy
    var lg = env.living_grammar;
    if (lg && lg.spec && lg.spec.grammar === "gloss-living/v1") {
      state.livingSpec = lg.spec;
      var sels = lg.spec.selections || {};
      Object.keys(sels).forEach(function (sid) {
        if (sels[sid] && sels[sid].trigger === "cutoff_gate" && state.grammarCutoffValues[sid] === undefined && isFinite(sels[sid].init)) {
          state.grammarCutoffValues[sid] = Number(sels[sid].init);
        }
      });
      if (!state._surfaceUserSet) {
        var wantSurf = (lg.spec.surface && lg.spec.surface.type) || "workbench";
        if (wantSurf === "workspace" || wantSurf === "manuscript-plate" || wantSurf === "scrolly-story" || wantSurf === "figure-graph") {
          state.activeSurface = wantSurf;
        } else {
          state.activeSurface = "workbench";
        }
      }
    } else {
      state.livingSpec = null;
      if (!state._surfaceUserSet) state.activeSurface = "workbench";
    }
    state.workspaceLayout = null;
    state.workspaceUndo = [];

    if (!state._dockTabInitialized) {
      state._dockTabInitialized = true;
      var hasDockArt = getAllVisibleArtifacts().some(function (a) { return a.slot === "dock" && !state.disabledArtifactIds[a.artifact_id]; });
      var actC = getActiveCrystal();
      var openC = getCommentsForCrystal(actC).filter(function (c) { return (c.status || "open") === "open"; }).length;
      state.dockTab = hasDockArt ? "artifacts" : (openC > 0 ? "comments" : "inspect");
    }
  }

  /* ===== SPATIAL COMMENTS DATA HELPERS (`.gloss.work/comments.json` + Offline Envelope) ===== */
  function getCommentsForCrystal(crys) {
    if (!crys || !crys.workspace) return [];
    if (!Array.isArray(crys.workspace.comments)) crys.workspace.comments = [];
    return crys.workspace.comments;
  }

  function getOpenCommentsSummary() {
    var out = [];
    state.figureOrder.forEach(function (fid) {
      var c = state.crystals[fid];
      getCommentsForCrystal(c).forEach(function (cm) {
        if ((cm.status || "open") === "open") out.push(Object.assign({ figure_id: fid }, cm));
      });
    });
    return out;
  }

  function createSpatialComment(figId, body, anchor) {
    var crys = state.crystals[figId] || getActiveCrystal();
    var text = String(body || "").trim();
    if (!crys || !text) return Promise.resolve({ ok: false, error: "批注内容不能为空" });

    var list = getCommentsForCrystal(crys);
    var nextNum = list.reduce(function (m, c) { return Math.max(m, Number(c.number || 0)); }, 0) + 1;
    var now = new Date().toISOString().replace(/\.\d+Z$/, "Z");
    var normAnchor = Object.assign({ kind: "figure", point_pt: null, box_pt: null, element_ids: [], entities: [], view_id: crys.editDoc.activeViewId || "original" }, anchor || {});
    var localItem = {
      comment_id: "C" + nextNum,
      number: nextNum,
      figure_id: crys.figure_id,
      status: "open",
      anchor: normAnchor,
      created_at: now,
      updated_at: now,
      resolved_at: null,
      linked_artifacts: [],
      linked_views: [],
      messages: [{ message_id: "M1", author: "user", body: text, at: now }],
    };

    if (state.liveServer) {
      state._suppressSseToastUntil = Date.now() + 1800;
      return fetch("/api/comments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "add", figure_id: crys.figure_id, body: text, author: "user", anchor: normAnchor }),
      })
        .then(function (r) { return r.json(); })
        .then(function (res) {
          var saved = (res && res.comment) || localItem;
          var idx = list.findIndex(function (x) { return x.comment_id === saved.comment_id; });
          if (idx >= 0) list[idx] = saved; else list.push(saved);
          state.activeCommentId = saved.comment_id;
          syncEnvelopeFromState();
          updateAllStageHighlights();
          renderDock();
          broadcastRuntimeState();
          showToast("已保存批注 #" + saved.number + "（可切回你的 AI 对话窗口让 Agent 查看）");
          return res;
        })
        .catch(function () {
          list.push(localItem);
          state.activeCommentId = localItem.comment_id;
          syncEnvelopeFromState();
          updateAllStageHighlights();
          renderDock();
          showToast("已本地保存批注 #" + localItem.number);
          return { ok: true, offline: true, comment: localItem };
        });
    }

    list.push(localItem);
    state.activeCommentId = localItem.comment_id;
    state.hasUnsavedOfflineComments = true;
    persistOfflineCommentsDraft();
    syncEnvelopeFromState();
    updateAllStageHighlights();
    renderDock();
    if (typeof renderOfflineReviewBar === "function") renderOfflineReviewBar();
    broadcastRuntimeState();
    showToast("已暂存浏览器本地草稿（批注 #" + localItem.number + "）——离线网页无法直接写盘，请点顶部「导出批注回执」或「复制意见」");
    return Promise.resolve({ ok: true, offline: true, comment: localItem });
  }

  function replySpatialComment(figId, commentId, body, opts) {
    var crys = state.crystals[figId] || getActiveCrystal();
    var text = String(body || "").trim();
    if (!crys || !text) return Promise.resolve({ ok: false });
    var list = getCommentsForCrystal(crys);
    var target = list.find(function (c) { return c.comment_id === commentId; });
    if (!target) return Promise.resolve({ ok: false });
    var o = opts || {};
    var now = new Date().toISOString().replace(/\.\d+Z$/, "Z");

    function applyLocal(saved) {
      if (saved) {
        var idx = list.findIndex(function (x) { return x.comment_id === saved.comment_id; });
        if (idx >= 0) list[idx] = saved;
      } else {
        target.messages = (target.messages || []).concat([{ message_id: "M" + ((target.messages || []).length + 1), author: o.author || "user", body: text, at: now }]);
        target.updated_at = now;
        if (o.resolve) { target.status = "resolved"; target.resolved_at = now; }
      }
      syncEnvelopeFromState();
      updateAllStageHighlights();
      renderDock();
      broadcastRuntimeState();
    }

    if (state.liveServer) {
      state._suppressSseToastUntil = Date.now() + 1800;
      return fetch("/api/comments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "reply", figure_id: crys.figure_id, comment_id: commentId, body: text, author: o.author || "user", resolve: Boolean(o.resolve) }),
      })
        .then(function (r) { return r.json(); })
        .then(function (res) { applyLocal(res && res.comment); return res; })
        .catch(function () { applyLocal(null); return { ok: true, offline: true }; });
    }
    state.hasUnsavedOfflineComments = true;
    applyLocal(null);
    persistOfflineCommentsDraft();
    return Promise.resolve({ ok: true, offline: true, comment: target });
  }

  function setSpatialCommentStatus(figId, commentId, nextStatus) {
    var crys = state.crystals[figId] || getActiveCrystal();
    if (!crys) return Promise.resolve({ ok: false });
    var list = getCommentsForCrystal(crys);
    var target = list.find(function (c) { return c.comment_id === commentId; });
    if (!target) return Promise.resolve({ ok: false });
    var act = nextStatus === "resolved" ? "resolve" : "reopen";

    function applyLocal(saved) {
      if (saved) {
        var idx = list.findIndex(function (x) { return x.comment_id === saved.comment_id; });
        if (idx >= 0) list[idx] = saved;
      } else {
        target.status = nextStatus;
        target.resolved_at = nextStatus === "resolved" ? new Date().toISOString().replace(/\.\d+Z$/, "Z") : null;
      }
      syncEnvelopeFromState();
      updateAllStageHighlights();
      renderDock();
      broadcastRuntimeState();
      showToast(nextStatus === "resolved" ? ("批注 #" + target.number + " 已解决") : ("已重新打开批注 #" + target.number));
    }

    if (state.liveServer) {
      state._suppressSseToastUntil = Date.now() + 1800;
      return fetch("/api/comments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: act, figure_id: crys.figure_id, comment_id: commentId }),
      })
        .then(function (r) { return r.json(); })
        .then(function (res) { applyLocal(res && res.comment); return res; })
        .catch(function () { applyLocal(null); return { ok: true }; });
    }
    applyLocal(null);
    return Promise.resolve({ ok: true });
  }

  function deleteSpatialComment(figId, commentId) {
    var crys = state.crystals[figId] || getActiveCrystal();
    if (!crys) return Promise.resolve({ ok: false });
    var list = getCommentsForCrystal(crys);
    function applyLocal() {
      crys.workspace.comments = list.filter(function (c) { return c.comment_id !== commentId; });
      if (state.activeCommentId === commentId) state.activeCommentId = null;
      syncEnvelopeFromState();
      updateAllStageHighlights();
      renderDock();
      broadcastRuntimeState();
      showToast("已删除批注");
    }
    if (state.liveServer) {
      state._suppressSseToastUntil = Date.now() + 1800;
      return fetch("/api/comments", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "delete", figure_id: crys.figure_id, comment_id: commentId }),
      }).then(function (r) { return r.json(); }).then(function (res) { applyLocal(); return res; }).catch(function () { applyLocal(); return { ok: true }; });
    }
    applyLocal();
    return Promise.resolve({ ok: true });
  }

  function copyCommentsReferencePrompt() {
    var crys = getActiveCrystal();
    var openAll = getOpenCommentsSummary();
    var text = "";
    if (openAll.length) {
      var byFig = {};
      openAll.forEach(function (c) {
        if (!byFig[c.figure_id]) byFig[c.figure_id] = [];
        byFig[c.figure_id].push("#" + c.number);
      });
      var parts = Object.keys(byFig).map(function (fid) { return fid + " (" + byFig[fid].join(", ") + ")"; });
      text = "请查看当前 Gloss 对象空间中未解决的图面批注：" + parts.join("；") + "，结合底层数据回复并处理。";
    } else if (crys) {
      text = "请查看 Gloss 图表对象 " + crys.figure_id + " 的图面批注与底层数据。";
    }
    if (text && navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).catch(function () {});
    }
    showToast("已复制批注引用，可直接粘贴到 Agent 聊天框");
    return text;
  }

  function getAllVisibleArtifacts() {
    var crys = getActiveCrystal();
    var list = (crys ? crys.artifacts : []).concat(state.projectArtifacts || []);
    return list;
  }

  function syncDefaultArtifactSlots() {
    var all = getAllVisibleArtifacts();
    var dockList = all.filter(function (a) { return a.slot === "dock" && !state.disabledArtifactIds[a.artifact_id]; });
    var drawerList = all.filter(function (a) { return a.slot === "drawer" && !state.disabledArtifactIds[a.artifact_id]; });

    if (!state.activeDockArtifactId || !dockList.some(function (a) { return a.artifact_id === state.activeDockArtifactId; })) {
      state.activeDockArtifactId = dockList.length ? dockList[0].artifact_id : null;
    }
    if (!state.activeDrawerArtifactId || !drawerList.some(function (a) { return a.artifact_id === state.activeDrawerArtifactId; })) {
      state.activeDrawerArtifactId = drawerList.length ? drawerList[0].artifact_id : null;
    }
    if (drawerList.length && !state._drawerUserToggled) {
      state.drawerOpen = true;
    } else if (!drawerList.length) {
      state.drawerOpen = false;
    }
  }

  /* Generic client-side bounded table query (powers both Inspect tab & window.gloss.queryTable offline!) */
  function queryCrystalTable(crys, tableId, opts) {
    if (!crys) return { ok: false, error: "No active crystal", rows: [] };
    var tid = tableId || crys.primaryTableId;
    var tbl = tid ? crys.tables[tid] : null;
    if (!tbl) {
      return { ok: false, error: "Table not found: " + tid, available_tables: Object.keys(crys.tables), rows: [] };
    }
    var o = opts || {};
    var rows = tbl.rows.slice();
    if (o.where && typeof o.where === "object") {
      rows = rows.filter(function (r) {
        return Object.keys(o.where).every(function (col) {
          var cond = o.where[col];
          var val = r[col];
          var sv = val === undefined || val === null ? "" : String(val);
          if (Array.isArray(cond)) return cond.map(String).indexOf(sv) >= 0;
          if (cond && typeof cond === "object") {
            var nv = Number(val);
            if (cond.gt !== undefined && !(isFinite(nv) && nv > Number(cond.gt))) return false;
            if (cond.gte !== undefined && !(isFinite(nv) && nv >= Number(cond.gte))) return false;
            if (cond.lt !== undefined && !(isFinite(nv) && nv < Number(cond.lt))) return false;
            if (cond.lte !== undefined && !(isFinite(nv) && nv <= Number(cond.lte))) return false;
            if (cond.eq !== undefined && sv !== String(cond.eq)) return false;
            if (cond.ne !== undefined && sv === String(cond.ne)) return false;
            if (cond.contains !== undefined && sv.toLowerCase().indexOf(String(cond.contains).toLowerCase()) < 0) return false;
            return true;
          }
          return sv === String(cond);
        });
      });
    }
    if (o.search) {
      var q = String(o.search).toLowerCase();
      rows = rows.filter(function (r) {
        return Object.keys(r).some(function (k) { return String(r[k] || "").toLowerCase().indexOf(q) >= 0; });
      });
    }
    if (o.sortBy && tbl.cols.indexOf(o.sortBy) >= 0) {
      var col = o.sortBy, desc = Boolean(o.descending);
      rows.sort(function (a, b) {
        var na = Number(a[col]), nb = Number(b[col]);
        var cmp = (isFinite(na) && isFinite(nb) && a[col] !== "" && b[col] !== "")
          ? (na - nb)
          : String(a[col] || "").localeCompare(String(b[col] || ""));
        return desc ? -cmp : cmp;
      });
    }
    var limit = Math.max(1, Math.min(200, Number(o.limit || 50)));
    var offset = Math.max(0, Number(o.offset || 0));
    var sliced = rows.slice(offset, offset + limit);
    return {
      ok: true,
      table_id: tid,
      columns: tbl.cols,
      total_rows: tbl.rows.length,
      matched_rows: rows.length,
      truncated: offset + limit < rows.length,
      rows: sliced,
    };
  }

  function findEntityHitsInCrystal(crys, entities) {
    var markSet = {}, labelSet = {};
    (entities || []).forEach(function (ent) {
      var e = cleanToken(ent);
      if (!e) return;
      (crys.entityToMarks[e] || []).forEach(function (id) { markSet[id] = true; });
      (crys.entityToLabels[e] || []).forEach(function (id) { labelSet[id] = true; });
    });
    return { marks: markSet, labels: labelSet, count: Object.keys(markSet).length };
  }

  function getActiveReceiptDelta(crys) {
    if (!crys) return "0.000";
    var vid = crys.editDoc.activeViewId;
    if (vid && vid !== "__original__" && crys.views && crys.views[vid] && crys.views[vid].receipt) {
      var d = crys.views[vid].receipt.max_affine_residual_pt;
      if (typeof d === "number" && isFinite(d)) return d.toFixed(3);
    }
    return "0.000";
  }

  function buildFocusProbe() {
    var crys = getActiveCrystal();
    if (!crys) return null;
    var ents = state.selectedEntities.slice();
    var crossFigs = [];
    state.figureOrder.forEach(function (fid) {
      var c = state.crystals[fid];
      var h = findEntityHitsInCrystal(c, ents);
      if (h.count > 0) crossFigs.push({ figure_id: fid, hit_marks: h.count });
    });
    return {
      schema: "gloss.focus_probe/2.0",
      figure_id: crys.figure_id,
      capture_id: crys.capture_id,
      active_view: crys.editDoc.activeViewId,
      selected_entities: ents,
      selected_mark: state.selectedMark ? { element_id: state.selectedMark.elementId, role: state.selectedMark.role, row: state.selectedMark.row } : null,
      brushed_count: state.brushedMarks.length,
      cross_figure_hits: crossFigs,
    };
  }
