  /* ===== GLOSS PLUGIN MICROKERNEL (7 CONTRIBUTION POINTS & LIVING GRAMMAR RUNTIME) ===== */

  var SLOT_ORDER_RANK = { truth: 0, contrast: 1, epistemic: 2, discourse: 3 };

  var GlossPluginHost = {
    stageOverlays: [],     // { id, order, match(crys, spec), render(crys, svg, layerG, ctx) }
    axisMarginals: [],     // { id, match(crys, spec), render(crys, svg, layerG, ctx) }
    hudDecorators: [],     // { id, decorate(crys, em, payload) -> htmlSnippet }
    contextActions: [],    // { id, match(crys, selCtx), build(crys, selCtx) -> [{ label, html, onClick }] }
    inspectorCards: [],    // { id, slotOrder, when, match(crys, spec), render(crys, spec) -> HTMLElement|null }
    toolbarTools: [],      // { id, label, icon, match(crys), onClick }
    surfaces: {},          // { surfaceId: { id, label, render(hostEl), refreshHighlights() } }

    // Task cards are explicit. They bypass default inspector ranking and its card budget.
    // Gate diagnostics have their own slot and cannot be removed by a task plan.
    answerSlots: function (order, warnings) {
      var allowed = ["boundary","funnel","comparison","coverage","sources","choose_source","rows","value"];
      if (new Set(order).size !== order.length || order.some(function (id) { return !allowed.includes(id); })) {
        throw new Error("此版本无法显示指定的研究组件，请更新 Canvas。");
      }
      var hints = {
        REFUTES:"含反驳记录", UNMEASURED:"含未测量项", INSUFFICIENT_EVIDENCE:"部分证据不足",
        COUNTEREXAMPLES:"存在反例，请展开原始回执", STALE_OR_UNBOUND_RECEIPT:"部分检查未绑定当前数据",
        DROPPED_ROWS:"含未绘出的记录", TITLE_COUNT_SCOPE_UNRESOLVED:"图题计数与数据口径尚未核对",
        CAPTURE_CHANGED:"图已换版，需重新核验", ROW_BINDING_CHANGED:"行引用已变更", STALE_LEDGER:"记录版本不匹配"
      };
      return {selected:order, mandatory:warnings.map(function (id) { return {id:id, label:hints[id] || id}; })};
    },

    registerStageOverlay: function (p) { this.stageOverlays.push(p); },
    registerAxisMarginal: function (p) { this.axisMarginals.push(p); },
    registerHudDecorator: function (p) { this.hudDecorators.push(p); },
    registerContextAction: function (p) { this.contextActions.push(p); },
    registerInspectorCard: function (p) { this.inspectorCards.push(p); },
    registerToolbarTool: function (p) { this.toolbarTools.push(p); },
    registerSurface: function (id, p) { this.surfaces[id] = p; },
  };

  /* Client-side fallback capability inference (ensures offline local drag-and-drop matches Python compiler 100%) */
  function ensureCrystalCapabilities(crys) {
    if (!crys) return {};
    function isIdentifier(table, field) {
      return /^(id|row_name|row_label)$|_id$/i.test(field) || (crys.assetMap?.entities || []).some(function (entity) {
        return (entity.bindings || []).some(function (b) { return b.table_id === table && b.column === field; });
      });
    }
    if (crys.capabilities && typeof crys.capabilities === "object" && crys.capabilities.panels) {
      var caps = crys.capabilities;
      if (caps.numeric_candidates) caps.numeric_candidates = caps.numeric_candidates.filter(function (v) {
        return !isIdentifier(v.table_id, v.field);
      });
      return caps;
    }
    var am = crys.assetMap || {};
    var ir = am.ir || {};
    var sc = am.scene || {};
    var trees = ir.trees || [];
    var hasTrees = Boolean(trees.length && trees.some(function (t) { return t && t.nodes && t.nodes.length; }));
    var panels = (ir.panels || []).map(function (p) {
      return {
        panel_id: p.panel_id || "P1",
        panel_role: p.panel_role || null,
        coord: p.coord || null,
        flipped: Boolean(p.flipped),
        bbox_pt: p.bbox_pt || null,
        x_domain: p.x_domain || null,
        y_domain: p.y_domain || null,
        x_data_domain: p.x_data_domain || null,
        y_data_domain: p.y_data_domain || null,
        x_trans: p.x_trans || null,
        y_trans: p.y_trans || null,
      };
    });
    var hasBuiltCol = Object.keys(crys.elMeta || {}).some(function (eid) {
      var em = crys.elMeta[eid];
      return em && em.built_col_id !== null && em.built_col_id !== undefined;
    });
    var hasHmPanel = panels.some(function (p) { return p.panel_role === "heatmap_body"; });
    var matrixTables = Object.keys(crys.tables || {}).filter(function (tid) { return tid.toLowerCase().indexOf("matrix_") === 0; });
    var hasMatrix2d = Boolean(hasBuiltCol || hasHmPanel || (crys.engine === "heatmap" && matrixTables.length));
    var discreteGroupScaleId = null;
    var discreteGroupLevels = [];
    if (!hasMatrix2d) {
      (ir.scales || []).some(function (scIt) {
        var aesIt = String((scIt && scIt.aesthetic) || "").toLowerCase();
        var stIt = String((scIt && scIt.scale_type) || "").toLowerCase();
        if (stIt === "discrete" && (aesIt.indexOf("colour") === 0 || aesIt.indexOf("color") === 0 || aesIt.indexOf("fill") === 0)) {
          var mpIt = scIt.map || [];
          if (mpIt.length >= 2 && mpIt.length <= 8) {
            discreteGroupScaleId = String(scIt.scale_id || "");
            discreteGroupLevels = mpIt.filter(function (m) { return m && m.domain; }).map(function (m) {
              return { domain: String(m.domain), label: String(m.label || m.domain), color: String(m.value || "#334155") };
            });
            return true;
          }
        }
        return false;
      });
    }
    var hasDiscreteGroups = discreteGroupLevels.length >= 2;
    var hasFunnel = Boolean(ir.data_funnel && (ir.data_funnel.n_upstream || ir.data_funnel.steps));
    var hasOmitted = Boolean(crys.dropXray && crys.dropXray.n_unique_layer_drops > 0);
    var ws = crys.workspace || {};
    var hasEpistemic = Boolean((ws.hypotheses && ws.hypotheses.length) || (ws.evidence && ws.evidence.length));

    // Extract numeric business column candidates (on ggtree raw tables with isTip, evaluate ratio over tip rows so internal NA rows don't mask valid tip metrics!)
    var numCands = [];
    Object.keys(crys.tables || {}).forEach(function (tid) {
      if (isInternalBuiltTable(tid)) return;
      var tbl = crys.tables[tid];
      if (!tbl || !tbl.rows || tbl.rows.length < 5) return;
      var hasIsTip = (tbl.cols || []).indexOf("isTip") >= 0;
      var evalRows = hasIsTip
        ? tbl.rows.filter(function (r) { return String(r.isTip || "").toUpperCase() === "TRUE"; })
        : tbl.rows;
      if (evalRows.length < 5) evalRows = tbl.rows;
      (tbl.cols || []).forEach(function (col) {
        if (isInternalGeomCol(col) || isIdentifier(tid, col)) return;
        var s = gkSortedNums(evalRows, col);
        if (s.length >= Math.max(5, Math.floor(evalRows.length * 0.7))) {
          var uniq = new Set(s).size;
          if (uniq >= 3) {
            numCands.push({ table_id: tid, field: col, min: s[0], max: s[s.length - 1], median: gkQuantile(s, 0.5), n_valid: s.length, n_distinct: uniq });
          }
        }
      });
    });

    // Map aesthetic fields to panel axes
    var axisBindings = {};
    var p0 = panels[0] || null;
    (ir.layers || []).forEach(function (lyr) {
      var aes = lyr.aes || {};
      ["x", "y"].forEach(function (ax) {
        var fld = String(aes[ax] || "").trim();
        if (fld && !isInternalGeomCol(fld) && !axisBindings[fld]) {
          axisBindings[fld] = {
            field: fld,
            table_id: lyr.raw_table || crys.primaryTableId || "raw",
            panel_id: p0 ? p0.panel_id : "P1",
            axis: ax,
            domain: p0 ? (p0[ax + "_data_domain"] || p0[ax + "_domain"]) : null,
            trans: p0 ? p0[ax + "_trans"] : null,
            bbox_pt: p0 ? p0.bbox_pt : null,
          };
        }
      });
    });

    crys.capabilities = {
      has_trees: hasTrees,
      n_trees: trees.length,
      has_matrix_2d: hasMatrix2d,
      has_built_col_id: hasBuiltCol,
      matrix_tables: matrixTables,
      has_discrete_groups: hasDiscreteGroups,
      discrete_group_count: discreteGroupLevels.length,
      discrete_group_scale_id: discreteGroupScaleId,
      discrete_group_levels: discreteGroupLevels,
      has_data_funnel: hasFunnel,
      has_omitted: hasOmitted,
      has_funnel_or_omitted: hasFunnel || hasOmitted,
      has_rasters_meta: Boolean(sc.rasters_meta && sc.rasters_meta.length),
      has_epistemic_work: hasEpistemic,
      primary_table: crys.primaryTableId,
      numeric_candidates: numCands.slice(0, 10),
      axis_bindings: axisBindings,
      panels: panels,
    };
    return crys.capabilities;
  }

  /* Read-Only Coordinate Projection: Data Value -> SVG pt inside panel bbox_pt (Data-Rail safe!) */
  function projectAxisValueToSvgPt(panel, axis, dataVal) {
    if (!panel || !Array.isArray(panel.bbox_pt) || panel.bbox_pt.length !== 4 || !isFinite(dataVal)) return null;
    var effAxis = panel.flipped ? (axis === "x" ? "y" : "x") : axis;
    var dom = panel[axis + "_domain"] || panel[axis + "_data_domain"];
    if (!Array.isArray(dom) || dom.length !== 2 || typeof dom[0] !== "number" || typeof dom[1] !== "number") return null;

    var trans = String(panel[axis + "_trans"] || "").toLowerCase();
    var v = dataVal;
    if (trans.indexOf("log-10") >= 0 || trans === "log10") {
      if (v <= 0) return null;
      v = Math.log10(v);
    } else if (trans.indexOf("log-2") >= 0 || trans === "log2") {
      if (v <= 0) return null;
      v = Math.log2(v);
    } else if (trans.indexOf("sqrt") >= 0) {
      if (v < 0) return null;
      v = Math.sqrt(v);
    }
    var d0 = dom[0], d1 = dom[1];
    if (Math.abs(d1 - d0) < 1e-9) return null;
    var frac = (v - d0) / (d1 - d0);
    if (frac < -0.02 || frac > 1.02) return null;
    frac = Math.max(0, Math.min(1, frac));

    var bb = panel.bbox_pt;
    if (effAxis === "x") {
      return bb[0] + frac * (bb[2] - bb[0]);
    }
    // SVG y increases downward while data y increases upward
    return bb[3] - frac * (bb[3] - bb[1]);
  }

  /* Compute true plotted area box for a panel using ONLY <clipPath> rects referenced by data_mark leaves (handles ggbreak, excludes legends!) */
  function getEffectivePanelBox(crys, panel, svg) {
    var bb = (panel && Array.isArray(panel.bbox_pt) && panel.bbox_pt.length === 4) ? panel.bbox_pt.slice() : null;
    if (!svg || !crys) return bb;
    var dataClipIds = {};
    svg.querySelectorAll("[data-gloss-el]").forEach(function (el) {
      var em = crys.elMeta && crys.elMeta[el.getAttribute("data-gloss-el")];
      if (!em || em.semantic_role !== "data_mark") return;
      var g = el.closest("[clip-path]");
      var cp = (el.getAttribute("clip-path") || (g && g.getAttribute("clip-path")) || "");
      var m = cp.match(/#([^)]+)\)/);
      if (m && m[1]) dataClipIds[m[1]] = true;
    });
    var hasDataClips = Object.keys(dataClipIds).length > 0;
    var clipRects = [];
    svg.querySelectorAll("clipPath").forEach(function (cpEl) {
      var cid = cpEl.getAttribute("id") || "";
      if (hasDataClips && !dataClipIds[cid]) return;
      var r = cpEl.querySelector("rect");
      if (!r) return;
      var x = parseFloat(r.getAttribute("x") || "NaN");
      var y = parseFloat(r.getAttribute("y") || "NaN");
      var w = parseFloat(r.getAttribute("width") || "NaN");
      var h = parseFloat(r.getAttribute("height") || "NaN");
      if (!isFinite(x) || !isFinite(y) || !isFinite(w) || !isFinite(h)) return;
      if (w < 20 || h < 20) return;
      if (x <= 1 && w >= crys.widthPt - 2 && y <= 1 && h >= crys.heightPt - 2) return;
      clipRects.push([x, y, x + w, y + h]);
    });
    if (!clipRects.length) return bb;
    var ux0 = Infinity, uy0 = Infinity, ux1 = -Infinity, uy1 = -Infinity;
    clipRects.forEach(function (cr) {
      if (cr[0] < ux0) ux0 = cr[0];
      if (cr[1] < uy0) uy0 = cr[1];
      if (cr[2] > ux1) ux1 = cr[2];
      if (cr[3] > uy1) uy1 = cr[3];
    });
    if (isFinite(ux0) && ux1 > ux0 + 20 && uy1 > uy0 + 20) {
      return [ux0, uy0, ux1, uy1];
    }
    return bb;
  }

  /* High-precision data-mark / clip-box affine projection: immune to ggbreak/legend outer bbox padding! */
  function projectFieldValueToSvgPt(crys, panel, axis, field, dataVal, svg) {
    if (!crys || !isFinite(dataVal)) return null;
    var effAxis = (panel && panel.flipped) ? (axis === "x" ? "y" : "x") : axis;
    var effBox = getEffectivePanelBox(crys, panel, svg);
    var coordIdx = effAxis === "x" ? 0 : 1;
    var xs = [], ys = [];
    Object.keys(crys.elMeta || {}).forEach(function (eid) {
      var em = crys.elMeta[eid];
      if (!em || em.semantic_role !== "data_mark" || !em.center || !em.row) return;
      var dv = gkParseNum(em.row[field]);
      if (dv === null) return;
      xs.push(dv);
      ys.push(em.center[coordIdx]);
    });
    if (xs.length >= 6) {
      var n = xs.length;
      var mx = xs.reduce(function (a, b) { return a + b; }, 0) / n;
      var my = ys.reduce(function (a, b) { return a + b; }, 0) / n;
      var sxx = 0, sxy = 0, syy = 0;
      for (var i = 0; i < n; i++) {
        var dx = xs[i] - mx, dy = ys[i] - my;
        sxx += dx * dx; sxy += dx * dy; syy += dy * dy;
      }
      if (sxx > 1e-9 && syy > 1e-9 && ((sxy * sxy) / (sxx * syy)) > 0.985) {
        var slope = sxy / sxx;
        var intercept = my - slope * mx;
        return { pos: slope * dataVal + intercept, effAxis: effAxis, box: effBox };
      }
    }
    var panelWithEffBox = panel ? Object.assign({}, panel, { bbox_pt: effBox || panel.bbox_pt }) : null;
    var p = projectAxisValueToSvgPt(panelWithEffBox, axis, dataVal);
    return p === null ? null : { pos: p, effAxis: effAxis, box: effBox || (panel && panel.bbox_pt) };
  }

  /* Resolve Active Living Grammar Spec (embedded envelope spec OR persisted artifact OR client auto-spec) */
  function getActiveLivingSpec() {
    if (state.livingSpec && state.livingSpec.grammar === "gloss-living/v1") {
      return state.livingSpec;
    }
    var env = state.envelope;
    if (env && env.living_grammar && env.living_grammar.spec && env.living_grammar.spec.grammar === "gloss-living/v1") {
      state.livingSpec = env.living_grammar.spec;
      return state.livingSpec;
    }
    // Check persisted project/figure living_spec artifacts
    var allArts = getAllVisibleArtifacts();
    for (var i = allArts.length - 1; i >= 0; i--) {
      var a = allArts[i];
      if (a.kind === "living_spec" && a.content) {
        try {
          var parsed = JSON.parse(a.content);
          if (parsed && parsed.grammar === "gloss-living/v1") {
            state.livingSpec = parsed;
            return state.livingSpec;
          }
        } catch (e) {}
      }
    }
    // Client-side lightweight default spec for drag-and-drop bundles
    var figIds = state.figureOrder || [];
    return {
      grammar: "gloss-living/v1",
      auto_composed: true,
      surface: { type: "workbench", layout: figIds.length > 1 ? figIds.slice(0, 4).join(" | ") : (figIds[0] || ""), legend: "", steps: [] },
      selections: {},
      views: [],
    };
  }

  /* CutoffGate Selection Evaluator (strictly context-preserving `dim_unmatched`, never deletes marks) */
  function evaluateCutoffSelection(selId, selSpec, curVal) {
    if (!selSpec || !selSpec.bind) return null;
    var b = selSpec.bind;
    var crys = b.figure ? state.crystals[b.figure] : getActiveCrystal();
    var tbl = crys && crys.tables[b.table || crys.primaryTableId];
    var op = b.op || "gte", fld = b.field;
    curVal = gkParseNum(curVal);
    if (!tbl?.rows || curVal === null || !tbl.cols?.includes(fld) ||
        !Object.hasOwn(GLOSS_CUTOFF_OPERATORS, op)) {
      return { error: "无法执行筛选，请检查表、字段、阈值和运算符 " + op };
    }
    function testNum(n) {
      if (n === null) return false;
      switch (op) {
        case "eq": return n === curVal;
        case "gte": return n >= curVal;
        case "gt": return n > curVal;
        case "lte": return n <= curVal;
        case "lt": return n < curVal;
        case "abs_gte": return Math.abs(n) >= curVal;
        case "abs_lte": return Math.abs(n) <= curVal;
        default: throw new Error("Missing cutoff evaluator: " + op);
      }
    }

    // kernel.js joins marks to the original table row objects. Neither shared
    // names, coincident row numbers across tables nor screen pixels are row IDs.
    var rows = new Set(), ids = [], marks = {}, scope = {}, tableRows = new Set(tbl.rows);
    tbl.rows.forEach(function (row, index) {
      if (!testNum(gkParseNum(row[fld]))) return;
      rows.add(row);
      ids.push(String(row._row_id ?? (index + 1)));
    });
    Object.entries(crys.elMeta || {}).forEach(function ([eid, mark]) {
      if (mark?.semantic_role !== "data_mark" || !tableRows.has(mark.row)) return;
      scope[eid] = true;
      if (rows.has(mark.row)) marks[eid] = true;
    });
    return {
      figureId: crys.figure_id, selId: selId, value: curVal, matchedRowIds: ids,
      matchedRows: ids.length, totalRows: tbl.rows.length, matchedMarkEids: marks, boundMarkEids: scope,
    };
  }

  function getActiveCutoffFilterForCrystal(crys) {
    if (!crys) return null;
    var spec = getActiveLivingSpec();
    var sels = (spec && spec.selections) || {};
    var selIds = Object.keys(sels);
    var combined = null;
    selIds.forEach(function (sid) {
      var s = sels[sid];
      if (!s || s.trigger !== "cutoff_gate" || !s.bind) return;
      if (s.bind.figure && s.bind.figure !== crys.figure_id) return;
      if (state.grammarCutoffValues[sid] === undefined) return;
      var ev = evaluateCutoffSelection(sid, s, state.grammarCutoffValues[sid]);
      if (!ev || ev.error) return;
      if (!combined) {
        combined = { active: true, marks: ev.matchedMarkEids, scope: ev.boundMarkEids };
      } else {
        Object.keys(ev.boundMarkEids).forEach(function (k) {
          if (!ev.matchedMarkEids[k]) delete combined.marks[k];
          else if (!combined.scope[k]) combined.marks[k] = true;
          combined.scope[k] = true;
        });
      }
    });
    return combined;
  }

  /* Execute In-Coord Stage Overlay Plugins cleanly into #gloss-grammar-overlay (Data-Rail safe!)
   * Interactive overlays (`layer !== "hover"`) stay stable across L1 mouse hover so SVG targets never detach before click! */
  function renderGrammarStageOverlays(crys, svg) {
    if (!crys || !svg) return;
    ensureCrystalCapabilities(crys);
    var ns = "http://www.w3.org/2000/svg";
    var spec = getActiveLivingSpec();
    var ctx = { spec: spec, ns: ns };

    // 1. Stable interactive overlays (only rebuilt when structural/selection/cutoff signature changes)
    var cutSig = Object.keys(state.grammarCutoffValues || {}).map(function (k) { return k + "=" + state.grammarCutoffValues[k]; }).join(";");
    var cladeSig = state.activeClade ? (state.activeClade.figId + ":" + state.activeClade.nodeKey) : "";
    var stableSig = crys.figure_id + "|" + (crys.editDoc.activeViewId || "") + "|" + cladeSig + "|" + cutSig;
    var existingStable = svg.querySelector("#gloss-grammar-overlay");
    if (!existingStable || existingStable.getAttribute("data-gk-sig") !== stableSig) {
      if (existingStable) existingStable.remove();
      var layerG = document.createElementNS(ns, "g");
      layerG.setAttribute("id", "gloss-grammar-overlay");
      layerG.setAttribute("data-gk-sig", stableSig);
      GlossPluginHost.stageOverlays.forEach(function (plg) {
        if (plg.layer === "hover") return;
        try {
          if (!plg.match || plg.match(crys, spec)) plg.render(crys, svg, layerG, ctx);
        } catch (e) {}
      });
      if (layerG.childNodes.length > 0) {
        var uiOv = svg.querySelector("#gloss-ui-overlay");
        if (uiOv && uiOv.parentNode === svg) svg.insertBefore(layerG, uiOv);
        else svg.appendChild(layerG);
      }
    }

    // 2. Transient L1 hover overlays (e.g. MatrixCrosshair)
    var prevHover = svg.querySelector("#gloss-grammar-hover-layer");
    if (prevHover) prevHover.remove();
    var hoverG = document.createElementNS(ns, "g");
    hoverG.setAttribute("id", "gloss-grammar-hover-layer");
    hoverG.setAttribute("pointer-events", "none");
    GlossPluginHost.stageOverlays.forEach(function (plg) {
      if (plg.layer !== "hover") return;
      try {
        if (!plg.match || plg.match(crys, spec)) plg.render(crys, svg, hoverG, ctx);
      } catch (e) {}
    });
    if (hoverG.childNodes.length > 0) {
      var uiOv2 = svg.querySelector("#gloss-ui-overlay");
      if (uiOv2 && uiOv2.parentNode === svg) svg.insertBefore(hoverG, uiOv2);
      else svg.appendChild(hoverG);
    }
  }

  /* Execute Hover HUD Decorators (<16ms zero-reflow enrichment) */
  function collectHudDecorations(crys, em, payload) {
    if (!crys || !em) return "";
    ensureCrystalCapabilities(crys);
    var parts = [];
    GlossPluginHost.hudDecorators.forEach(function (d) {
      try {
        var snippet = d.decorate(crys, em, payload);
        if (snippet) parts.push(snippet);
      } catch (e) {}
    });
    return parts.join("");
  }

  /* Execute Context-Rail Inspector Cards in Canonical Scientific Order (truth -> contrast -> epistemic -> discourse) */
  function renderGrammarContextRailCards(crys, container, appendCard) {
    if (!crys || !container) return;
    ensureCrystalCapabilities(crys);
    var spec = getActiveLivingSpec();
    var hasSel = Boolean(
      (state.selectedEntities && state.selectedEntities.length) ||
      (state.brushedMarks && state.brushedMarks.length) ||
      state.selectedMark ||
      state.activeClade
    );

    // Collect cards with canonical order + budget cap (<= 3 always-on cards when no selection)
    var ordered = GlossPluginHost.inspectorCards.slice().sort(function (a, b) {
      return (SLOT_ORDER_RANK[a.slotOrder] || 9) - (SLOT_ORDER_RANK[b.slotOrder] || 9);
    });

    var defaultShown = 0;
    ordered.forEach(function (plg) {
      try {
        if (plg.when === "has_selection" && !hasSel) return;
        if (plg.match && !plg.match(crys, spec)) return;
        if (!appendCard && !hasSel && plg.when !== "has_selection" && defaultShown >= 3) return;
        var node = plg.render(crys, spec);
        if (node) {
          if (appendCard) appendCard(plg, node);
          else container.appendChild(node);
          if (!hasSel && plg.when !== "has_selection") defaultShown++;
        }
      } catch (e) {}
    });
  }
