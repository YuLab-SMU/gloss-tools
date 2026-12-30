  /* ===== SIX CAPABILITY-DRIVEN AUTO-ACTIVATED PLUGIN PACKS (Module 07) ===== */

  /* Helper: pick informative numeric columns + cached sorted cohort arrays per crystal */
  function _getCrystalNumericCache(crys) {
    if (crys._gkNumCache) return crys._gkNumCache;
    var cache = {};
    var caps = ensureCrystalCapabilities(crys);
    var cands = (caps && caps.numeric_candidates) || [];
    cands.slice(0, 6).forEach(function (c) {
      var tbl = crys.tables[c.table_id];
      if (!tbl || !tbl.rows) return;
      var sorted = gkSortedNums(tbl.rows, c.field);
      if (sorted.length >= 5) {
        cache[c.table_id + "::" + c.field] = { table_id: c.table_id, field: c.field, sorted: sorted };
      }
    });
    crys._gkNumCache = cache;
    return cache;
  }

  /* Shared Tree / Dendrogram Clade Interaction Helpers (used by hotspots, branch clicks & Clade Card nav) */
  function _buildCladePayload(crys, nodeEntry) {
    if (!crys || !nodeEntry) return null;
    return {
      figId: crys.figure_id,
      treeId: nodeEntry.treeId || "tree",
      treeKind: nodeEntry.treeKind || "phylogeny",
      tableId: nodeEntry.tableId || crys.primaryTableId || null,
      nodeId: String(nodeEntry.nodeId || ""),
      nodeKey: String(nodeEntry.nodeKey || ""),
      parentKey: nodeEntry.parentKey || null,
      internalChildKeys: (nodeEntry.internalChildKeys || []).slice(),
      members: (nodeEntry.members || []).slice(),
      nMembers: Number(nodeEntry.nMembers || (nodeEntry.members && nodeEntry.members.length) || 0),
      height: nodeEntry.height,
      depth: nodeEntry.depth,
      branchLength: nodeEntry.branchLength,
      cx: nodeEntry.cx,
      cy: nodeEntry.cy,
    };
  }

  // Descendants describe the selection, but the pin belongs on their shared fork.
  function cladeCommentAnchor(crys) {
    var clade = state.activeClade;
    if (!clade || clade.figId !== crys.figure_id || state.brushedBoxPt ||
        !Number.isFinite(clade.cx) || !Number.isFinite(clade.cy)) return null;
    return {
      kind: "point",
      point_pt: [Number(clade.cx.toFixed(2)), Number(clade.cy.toFixed(2))],
      label: clade.nodeKey,
      entities: clade.members.slice(0, 20),
    };
  }

  // Node numbers can be reused in another tree. Only restore a matching fork.
  function commentCladeNode(crys, cm) {
    var a = cm.anchor;
    if (a?.kind !== "point" || !a.label || !Array.isArray(a.entities) || !a.entities.length ||
        (cm.source_capture_id && cm.source_capture_id !== crys.capture_id)) return null;
    var node = crys.treeIndex?.byNodeKey?.[a.label];
    return node?.members && a.entities.every(function (name, i) {
      return name === node.members[i];
    }) ? node : null;
  }

  function _showTreeNodeHoverHud(crys, nodeEntry) {
    if (!nodeEntry) return;
    var isAct = Boolean(state.activeClade && state.activeClade.figId === crys.figure_id && state.activeClade.nodeKey === nodeEntry.nodeKey);
    var kvs = [["涵盖成员", nodeEntry.nMembers + " 项"]];
    if (nodeEntry.height !== null && nodeEntry.height !== undefined && isFinite(nodeEntry.height)) {
      kvs.push([nodeEntry.treeKind === "phylogeny" ? "分支高度" : "聚类高度", gkFmtNum(nodeEntry.height)]);
    }
    if (nodeEntry.branchLength !== null && nodeEntry.branchLength !== undefined && isFinite(nodeEntry.branchLength) && nodeEntry.branchLength > 0) {
      kvs.push(["枝长", gkFmtNum(nodeEntry.branchLength)]);
    }
    showHoverHud({
      dotColor: isAct ? "#1d4e89" : "#0284c7",
      title: state.reading ? (isAct ? "已选中" : "点选") + "这一支 · " + nodeEntry.nMembers + " 个成员" :
        (isAct ? "已选分支 · 节点 " : "分支节点 ") + (nodeEntry.nodeId || ""),
      kvs: kvs,
      badge: isAct ? "当前选中亚簇" : "预览亚簇 · 点击选中",
    });
  }

  function setHoveredTreeClade(crys, nodeEntry) {
    if (!crys || !nodeEntry) return;
    var payload = _buildCladePayload(crys, nodeEntry);
    var prev = state.hoveredClade;
    var same = prev && prev.figId === payload.figId && prev.nodeKey === payload.nodeKey;
    state.hoveredClade = payload;
    state.hoveredEntities = (nodeEntry.members || []).slice(0, 500);
    _showTreeNodeHoverHud(crys, nodeEntry);
    if (!same) {
      updateAllStageHighlights({ hoverOnly: true });
    }
  }

  function clearHoveredTreeClade() {
    hideHoverHud();
    if (!state.hoveredClade && !state.hoveredEntities.length) return;
    state.hoveredClade = null;
    state.hoveredEntities = [];
    updateAllStageHighlights({ hoverOnly: true });
  }

  function selectTreeClade(crys, nodeEntry) {
    if (!crys || !nodeEntry) return;
    var payload = _buildCladePayload(crys, nodeEntry);
    state.activeFigId = crys.figure_id;
    state.hoveredClade = null;
    state.brushedBoxPt = null;
    hideCanvasActionPill();
    setSelection((nodeEntry.members || []).slice(0, 500), {
      openInspect: true,
      clade: payload,
    });
    hideHoverHud();
    if (nodeEntry.treeKind === "phylogeny" && typeof GlossBench !== "undefined" && GlossBench.active() &&
        (!state.dockOpen || state.inspectSubTab !== "selection")) openSelectionInspector();
    if (!state.reading) showToast("已选中分支节点 " + (nodeEntry.nodeId || "") + "（共 " + payload.nMembers + " 个成员）");
  }

  /* -------------------------------------------------------------------------
   * PACK 1: `pack-dendro-clade` (Auto-activated when `ir.trees` exists)
   * Renders non-destructive, viewport-clipped, coordinate-healed interactive
   * branch hotspots on SVG merge_pt nodes + sky-blue hover ring + Clade Card!
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerStageOverlay({
    id: "pack-dendro-clade:overlay",
    match: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      return Boolean(caps.has_trees);
    },
    render: function (crys, svg, layerG, ctx) {
      var ti = crys.treeIndex;
      var trees = (ti && ti.trees) || [];
      if (!trees.length) return;
      var ns = ctx.ns;
      var activeNodeKey = state.activeClade && state.activeClade.figId === crys.figure_id ? state.activeClade.nodeKey : null;

      trees.forEach(function (tr) {
        var visible = (tr.nodes || []).filter(function (nd) {
          return nd && nd.inViewport && isFinite(nd.cx) && isFinite(nd.cy) && nd.nMembers >= 2;
        });
        if (!visible.length) return;

        // Show ALL visible internal nodes for typical trees (<=80); spatially declutter huge 240+ dendrograms
        var chosen;
        if (visible.length <= 80) {
          chosen = visible.slice();
        } else {
          var sorted = visible.slice().sort(function (a, b) {
            if (a.nodeKey === activeNodeKey) return -1;
            if (b.nodeKey === activeNodeKey) return 1;
            return (b.nMembers || 0) - (a.nMembers || 0);
          });
          chosen = [];
          var minSpacing = 5.5;
          for (var si = 0; si < sorted.length && chosen.length < 64; si++) {
            var cand = sorted[si];
            if (cand.nodeKey === activeNodeKey) { chosen.push(cand); continue; }
            var tooClose = false;
            for (var ci = 0; ci < chosen.length; ci++) {
              if (Math.hypot(cand.cx - chosen[ci].cx, cand.cy - chosen[ci].cy) < minSpacing) {
                tooClose = true;
                break;
              }
            }
            if (!tooClose) chosen.push(cand);
          }
        }

        // Render larger parent clades first so smaller nested child clades sit on top for easy clicking;
        // always render active clade last so its ring is crisp and unobstructed!
        chosen.sort(function (a, b) {
          if (a.nodeKey === activeNodeKey) return 1;
          if (b.nodeKey === activeNodeKey) return -1;
          return (b.nMembers || 0) - (a.nMembers || 0);
        });

        // Precompute non-overlapping hit radius per node so dense forks never steal sibling clicks
        var touchTree = tr.tips?.length && typeof matchMedia === "function" && matchMedia("(pointer: coarse)").matches;
        var hitRadii = chosen.map(function (nd, idx) {
          var minD = 999;
          for (var j = 0; j < chosen.length; j++) {
            if (j === idx) continue;
            var d = Math.hypot(nd.cx - chosen[j].cx, nd.cy - chosen[j].cy);
            if (d < minD) minD = d;
          }
          if (touchTree) {
            tr.tips.forEach(function (tip) {
              minD = Math.min(minD,Math.hypot(nd.cx-tip.x,nd.cy-tip.y));
            });
          }
          return Math.max(4.4, Math.min(touchTree ? 19 : 7.5, minD * 0.46));
        });

        chosen.forEach(function (nd, idx) {
          var isAct = nd.nodeKey === activeNodeKey;
          var cx = nd.cx, cy = nd.cy;

          var grp = document.createElementNS(ns, "g");
          grp.setAttribute("class", "gk-tree-node" + (isAct ? " is-active" : ""));
          grp.setAttribute("data-gk-tree-node", nd.nodeKey);

          var hit = document.createElementNS(ns, "circle");
          hit.setAttribute("class", "gk-tree-node-hit");
          hit.setAttribute("cx", cx.toFixed(2));
          hit.setAttribute("cy", cy.toFixed(2));
          hit.setAttribute("r", hitRadii[idx].toFixed(2));
          grp.appendChild(hit);

          if (isAct) {
            var ring = document.createElementNS(ns, "circle");
            ring.setAttribute("class", "gk-tree-node-ring");
            ring.setAttribute("cx", cx.toFixed(2));
            ring.setAttribute("cy", cy.toFixed(2));
            ring.setAttribute("r", "7.0");
            ring.setAttribute("fill", "rgba(29, 78, 137, 0.14)");
            ring.setAttribute("stroke", "#1d4e89");
            ring.setAttribute("stroke-width", "1.4");
            grp.appendChild(ring);
          }

          var dot = document.createElementNS(ns, "circle");
          dot.setAttribute("class", "gk-tree-node-dot");
          dot.setAttribute("cx", cx.toFixed(2));
          dot.setAttribute("cy", cy.toFixed(2));
          dot.setAttribute("r", isAct ? "4.3" : (tr.kind === "phylogeny" ? "2.8" : "2.6"));
          dot.setAttribute("fill", isAct ? "#1d4e89" : "#0284c7");
          dot.setAttribute("fill-opacity", isAct ? "0.96" : "0.42");
          dot.setAttribute("stroke", "#ffffff");
          dot.setAttribute("stroke-width", isAct ? "1.4" : "0.95");
          grp.appendChild(dot);

          grp.addEventListener("mouseenter", function () {
            dot.setAttribute("r", isAct ? "4.7" : "4.2");
            setHoveredTreeClade(crys, nd);
          });
          grp.addEventListener("mouseleave", function () {
            dot.setAttribute("r", isAct ? "4.3" : (tr.kind === "phylogeny" ? "2.8" : "2.6"));
            clearHoveredTreeClade();
          });
          grp.addEventListener("mousedown", function (ev) { ev.stopPropagation(); });
          grp.addEventListener("click", function (ev) {
            ev.stopPropagation();
            selectTreeClade(crys, nd);
          });

          layerG.appendChild(grp);
        });
      });
    },
  });

  /* Transient L1 hover halo for hovered tree clade (never tears down interactive #gloss-grammar-overlay!) */
  GlossPluginHost.registerStageOverlay({
    id: "pack-dendro-clade:hover-ring",
    layer: "hover",
    match: function (crys) {
      return Boolean(state.hoveredClade && state.hoveredClade.figId === crys.figure_id && isFinite(state.hoveredClade.cx) && isFinite(state.hoveredClade.cy));
    },
    render: function (crys, svg, layerG, ctx) {
      var hc = state.hoveredClade;
      if (!hc || hc.figId !== crys.figure_id || !isFinite(hc.cx) || !isFinite(hc.cy)) return;
      var ns = ctx.ns;
      var ring = document.createElementNS(ns, "circle");
      ring.setAttribute("cx", Number(hc.cx).toFixed(2));
      ring.setAttribute("cy", Number(hc.cy).toFixed(2));
      ring.setAttribute("r", "7.4");
      ring.setAttribute("fill", "rgba(2, 132, 199, 0.14)");
      ring.setAttribute("stroke", "#0284c7");
      ring.setAttribute("stroke-width", "1.4");
      ring.setAttribute("stroke-dasharray", "2.6,1.8");
      ring.setAttribute("pointer-events", "none");
      layerG.appendChild(ring);
    },
  });

  GlossPluginHost.registerInspectorCard({
    id: "pack-dendro-clade:card",
    slotOrder: "contrast",
    when: "has_selection",
    match: function (crys) {
      return Boolean(state.activeClade && state.activeClade.figId === crys.figure_id);
    },
    render: function (crys) {
      return gkBuildCladeCard(crys, state.activeClade);
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 2: `pack-matrix-2d` (Auto-activated on 2D Heatmaps / OncoPrint)
   * Renders precision SVG crosshair lines inside panel bbox_pt on hover/select!
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerStageOverlay({
    id: "pack-matrix-2d:crosshair",
    layer: "hover",
    match: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      return Boolean(caps.has_matrix_2d);
    },
    render: function (crys, svg, layerG, ctx) {
      var focusPt = null;
      if (state.matrixHoverPt && state.matrixHoverPt.figId === crys.figure_id) {
        focusPt = state.matrixHoverPt;
      } else if (state.selectedMark && state.selectedMark.figId === crys.figure_id) {
        var em = crys.elMeta[state.selectedMark.elementId];
        if (em && em.center) focusPt = { x: em.center[0], y: em.center[1] };
      }
      if (!focusPt) return;

      var panels = (crys.capabilities && crys.capabilities.panels) || [];
      var hitPanel = panels.find(function (p) {
        var b = p && p.bbox_pt;
        return Array.isArray(b) && b.length === 4 && focusPt.x >= b[0] && focusPt.x <= b[2] && focusPt.y >= b[1] && focusPt.y <= b[3];
      });
      if (!hitPanel) return;

      var bb = hitPanel.bbox_pt;
      var ns = ctx.ns;
      var g = document.createElementNS(ns, "g");
      g.setAttribute("pointer-events", "none");
      g.setAttribute("data-gk-crosshair", "1");

      var hLine = document.createElementNS(ns, "line");
      hLine.setAttribute("x1", bb[0].toFixed(1)); hLine.setAttribute("x2", bb[2].toFixed(1));
      hLine.setAttribute("y1", focusPt.y.toFixed(1)); hLine.setAttribute("y2", focusPt.y.toFixed(1));
      hLine.setAttribute("stroke", "#1d4e89"); hLine.setAttribute("stroke-width", "0.85");
      hLine.setAttribute("stroke-dasharray", "3,2.5"); hLine.setAttribute("opacity", "0.65");

      var vLine = document.createElementNS(ns, "line");
      vLine.setAttribute("x1", focusPt.x.toFixed(1)); vLine.setAttribute("x2", focusPt.x.toFixed(1));
      vLine.setAttribute("y1", bb[1].toFixed(1)); vLine.setAttribute("y2", bb[3].toFixed(1));
      vLine.setAttribute("stroke", "#1d4e89"); vLine.setAttribute("stroke-width", "0.85");
      vLine.setAttribute("stroke-dasharray", "3,2.5"); vLine.setAttribute("opacity", "0.65");

      g.appendChild(hLine);
      g.appendChild(vLine);
      layerG.appendChild(g);
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 3: `pack-funnel-xray` (Auto-activated when data_funnel or omitted exists)
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerInspectorCard({
    id: "pack-funnel-xray:card",
    slotOrder: "contrast",
    when: "always",
    match: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      return Boolean(caps.has_funnel_or_omitted);
    },
    render: function (crys) {
      return gkBuildFunnelCard(crys);
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 4: `pack-dist-contrast` + `ThresholdRule`
   * - L1 Hover HUD zero-reflow quantile sparkline
   * - L2 Selection/Brush GroupContrastCard (n>=3) / QuantilePin (n<3)
   * - In-Coord ThresholdRule dashed cutoff line + CutoffControl slider
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerHudDecorator({
    id: "pack-dist-contrast:hud-spark",
    decorate: function (crys, em) {
      if (!em || em.semantic_role !== "data_mark" || !em.row) return "";
      var numCache = _getCrystalNumericCache(crys);
      var keys = Object.keys(numCache);
      for (var i = 0; i < keys.length; i++) {
        var entry = numCache[keys[i]];
        var val = gkParseNum(em.row[entry.field]);
        if (val !== null) {
          var pct = gkPercentileRank(entry.sorted, val);
          var svgStr = gkRenderQuantileSparkSvg(entry.sorted, val, { width: 58, height: 14, bins: 9 });
          if (svgStr) {
            var dispFld = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeColumn(entry.field, crys) : entry.field;
            return '<span class="hh-sep"></span><span class="hh-spark" title="' + escHtml(dispFld + " (" + entry.field + ") 在全队列中位于第 " + pct + " 百分位") + '">' +
              '<span class="hh-k">' + escHtml(dispFld) + "</span>" + svgStr +
              '<span class="hh-spark-pct">P' + pct + "</span></span>";
          }
        }
      }
      return "";
    },
  });

  GlossPluginHost.registerStageOverlay({
    id: "pack-dist-contrast:threshold-rule",
    match: function (crys, spec) {
      var sels = (spec && spec.selections) || {};
      return Object.keys(sels).some(function (sid) {
        var s = sels[sid];
        return s && s.trigger === "cutoff_gate" && s.bind && (!s.bind.figure || s.bind.figure === crys.figure_id);
      });
    },
    render: function (crys, svg, layerG, ctx) {
      var sels = (ctx.spec && ctx.spec.selections) || {};
      var panels = (crys.capabilities && crys.capabilities.panels) || [];
      var ns = ctx.ns;

      Object.keys(sels).forEach(function (sid) {
        var s = sels[sid];
        if (!s || s.trigger !== "cutoff_gate" || !s.bind) return;
        if (s.bind.figure && s.bind.figure !== crys.figure_id) return;
        var curVal = state.grammarCutoffValues[sid] !== undefined ? state.grammarCutoffValues[sid] : s.init;
        if (curVal === undefined || !isFinite(curVal) || !Object.hasOwn(GLOSS_CUTOFF_OPERATORS, s.bind.op || "gte")) return;

        var axBind = s.bind.axis_binding || ((crys.capabilities && crys.capabilities.axis_bindings) || {})[s.bind.field];
        if (!axBind) return;
        var panel = panels.find(function (p) { return p.panel_id === axBind.panel_id; }) || panels[0];
        if (!panel || !Array.isArray(panel.bbox_pt)) return;

        var bb = panel.bbox_pt;
        var valsToDraw = (s.bind.op === "abs_gte" || s.bind.op === "abs_lte") ? [curVal, -curVal] : [curVal];
        valsToDraw.forEach(function (dv) {
          var proj = projectFieldValueToSvgPt(crys, panel, axBind.axis, s.bind.field, dv, svg);
          if (!proj || !isFinite(proj.pos)) return;
          var box = proj.box || bb;
          var ln = document.createElementNS(ns, "line");
          if (proj.effAxis === "x") {
            ln.setAttribute("x1", proj.pos.toFixed(1)); ln.setAttribute("x2", proj.pos.toFixed(1));
            ln.setAttribute("y1", box[1].toFixed(1)); ln.setAttribute("y2", box[3].toFixed(1));
          } else {
            ln.setAttribute("x1", box[0].toFixed(1)); ln.setAttribute("x2", box[2].toFixed(1));
            ln.setAttribute("y1", proj.pos.toFixed(1)); ln.setAttribute("y2", proj.pos.toFixed(1));
          }
          ln.setAttribute("stroke", "#d97706");
          ln.setAttribute("stroke-width", "1.35");
          ln.setAttribute("stroke-dasharray", "4,3");
          ln.setAttribute("pointer-events", "none");
          ln.setAttribute("data-gk-threshold", sid);
          layerG.appendChild(ln);
        });
      });
    },
  });

  GlossPluginHost.registerInspectorCard({
    id: "pack-dist-contrast:cutoff-controls",
    slotOrder: "contrast",
    when: "always",
    match: function (crys, spec) {
      var sels = (spec && spec.selections) || {};
      return Object.keys(sels).some(function (sid) {
        var s = sels[sid];
        return s && s.trigger === "cutoff_gate" && s.bind && (!s.bind.figure || s.bind.figure === crys.figure_id);
      });
    },
    render: function (crys, spec) {
      var sels = (spec && spec.selections) || {};
      var wrap = document.createElement("div");
      wrap.style.display = "flex";
      wrap.style.flexDirection = "column";
      wrap.style.gap = "8px";
      var count = 0;
      Object.keys(sels).forEach(function (sid) {
        if (count >= 2) return; // Cognitive budget: <= 2 persistent controls
        var s = sels[sid];
        if (!s || s.trigger !== "cutoff_gate" || !s.bind) return;
        if (s.bind.figure && s.bind.figure !== crys.figure_id) return;
        var curV = state.grammarCutoffValues[sid] !== undefined ? state.grammarCutoffValues[sid] : s.init;
        var info = evaluateCutoffSelection(sid, s, curV);
        wrap.appendChild(gkBuildCutoffControlCard(sid, s, curV, info));
        count++;
      });
      return count > 0 ? wrap : null;
    },
  });

  GlossPluginHost.registerInspectorCard({
    id: "pack-dist-contrast:group-card",
    slotOrder: "contrast",
    when: "has_selection",
    match: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      return Boolean(caps.numeric_candidates && caps.numeric_candidates.length > 0);
    },
    render: function (crys, spec) {
      var caps = ensureCrystalCapabilities(crys);
      var specView = ((spec && spec.views) || []).find(function (v) {
        return v.mark === "GroupContrastCard" && (!v.figure || v.figure === crys.figure_id);
      });
      var tid = (specView && specView.table) || (caps.numeric_candidates[0] && caps.numeric_candidates[0].table_id) || crys.primaryTableId;
      var tbl = tid ? crys.tables[tid] : null;
      if (!tbl || !tbl.rows || tbl.rows.length < 4) return null;

      var fields = (specView && specView.fields && specView.fields.length)
        ? specView.fields
        : caps.numeric_candidates.filter(function (c) { return c.table_id === tid; }).map(function (c) { return c.field; }).slice(0, 3);
      if (!fields.length) return null;

      // Resolve selected rows (from brushedMarks, selectedMark, or selectedEntities)
      var selRows = [];
      var seenRow = new Set();
      function addRow(r) {
        if (r && !seenRow.has(r)) { seenRow.add(r); selRows.push(r); }
      }
      if (state.brushedMarks && state.brushedMarks.length) {
        state.brushedMarks.forEach(function (bm) { if (bm.figId === crys.figure_id && bm.row) addRow(bm.row); });
      }
      if (!selRows.length && state.selectedMark && state.selectedMark.figId === crys.figure_id && state.selectedMark.row) {
        addRow(state.selectedMark.row);
      }
      if (!selRows.length && state.selectedEntities && state.selectedEntities.length) {
        var entSet = {};
        state.selectedEntities.forEach(function (e) { entSet[cleanToken(e)] = true; });
        tbl.rows.forEach(function (r) {
          var hit = Object.keys(r).some(function (k) { return !isInternalGeomCol(k) && entSet[cleanToken(r[k])]; });
          if (hit) addRow(r);
        });
      }
      if (!selRows.length) return null;
      return gkBuildGroupContrastCard(crys, selRows, tbl.rows, fields, { minGroupN: (specView && specView.min_group_n) || 3 });
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 5: `pack-epistemic-balance` (Auto-activated when hypotheses/evidence exist)
   * Retain negative and unmeasured branches alongside the original checks.
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerInspectorCard({
    id: "pack-epistemic-balance:card",
    slotOrder: "epistemic",
    when: "always",
    match: function () {
      return state.figureOrder.some(function (fid) {
        var c = state.crystals[fid];
        var ws = c && c.workspace;
        return Boolean(ws && ((ws.hypotheses && ws.hypotheses.length) || (ws.evidence && ws.evidence.length)));
      });
    },
    render: function (crys) {
      return gkBuildEpistemicBalanceCard(crys);
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 6: `pack-entity-metro` (Auto-activated on multi-figure spaces)
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerInspectorCard({
    id: "pack-entity-metro:card",
    slotOrder: "discourse",
    when: "has_selection",
    match: function () {
      return Boolean(state.figureOrder && state.figureOrder.length >= 2 && state.selectedEntities && state.selectedEntities.length > 0);
    },
    render: function () {
      return gkBuildEntityMetroCard(state.selectedEntities);
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 7: `pack-graph-alerts` (Auto-activated when semantic_graph reports
   * cross-figure sign flips or stale v1->v2 hypotheses touching active figure!)
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerInspectorCard({
    id: "pack-graph-alerts:card",
    slotOrder: "discourse",
    when: "always",
    match: function (crys) {
      var sg = state.envelope && state.envelope.semantic_graph;
      if (!sg || state.figureOrder.length < 2) return false;
      var hasFlip = (sg.sign_flip_alerts || []).some(function (f) { return f.fig_a === crys.figure_id || f.fig_b === crys.figure_id; });
      var hasStale = (sg.claim_ledger || []).some(function (c) { return c.is_stale && (c.figure_id === crys.figure_id || c.changed_by_figure === crys.figure_id); });
      return hasFlip || hasStale;
    },
    render: function (crys) {
      var sg = state.envelope.semantic_graph;
      var flips = (sg.sign_flip_alerts || []).filter(function (f) { return f.fig_a === crys.figure_id || f.fig_b === crys.figure_id; });
      var stales = (sg.claim_ledger || []).filter(function (c) { return c.is_stale && (c.figure_id === crys.figure_id || c.changed_by_figure === crys.figure_id); });

      var card = document.createElement("div");
      card.className = "gk-card";
      card.setAttribute("data-gk-mark", "GraphIntegrityAlert");
      card.innerHTML =
        '<div class="gk-card-hdr">' +
          '<span class="gk-card-title"><span class="gk-tier-dot discourse"></span>跨图关系与一致性预警</span>' +
          '<button class="btn sm accent" data-gk-open-graph="1" type="button">打开关系图</button>' +
        "</div>" +
        '<div class="gk-card-body">' +
          (stales.length ? '<div style="font-size:11.2px;color:var(--amber);">• ' + stales.length + " 项绑定假说因新版本派生待复核（" + escHtml(stales.map(function (s) { return s.hypothesis_id; }).join("、")) + "）</div>" : "") +
          (flips.length ? '<div style="font-size:11.2px;color:var(--rose);">• 检出 ' + flips.length + " 处跨图数值符号反转（如 " + escHtml(flips[0].entity_key || flips[0].entity || "") + "：" + escHtml(gkFmtNum(flips[0].value_a)) + " → " + escHtml(gkFmtNum(flips[0].value_b)) + "）</div>" : "") +
        "</div>";
      var btn = card.querySelector("[data-gk-open-graph]");
      if (btn) btn.addEventListener("click", function () {
        state.graphForceAlertsOpen = true;
        setActiveSurface("figure-graph");
      });
      return card;
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 8: `pack-loop-convergence` (Auto-activated when closed-loop
   * `latest_feedback` or cross-generation `convergence` receipt is present!)
   * Displays domain diagnostic triggers, human override tags, and v(k-1)->v(k)
   * convergence metric deltas with one-click entity spotlighting!
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerInspectorCard({
    id: "pack-loop-convergence:card",
    slotOrder: "epistemic",
    when: "always",
    match: function (crys) {
      var ws = crys && crys.workspace;
      return Boolean(ws && (ws.latest_feedback || ws.convergence));
    },
    render: function (crys) {
      var ws = crys.workspace || {};
      var fb = ws.latest_feedback || null;
      var cv = ws.convergence || null;

      var card = document.createElement("div");
      card.className = "gk-card";
      card.setAttribute("data-gk-mark", "LoopConvergenceCard");

      var statusBadge = "";
      if (cv && cv.convergence_status) {
        var ccol = cv.convergence_status === "CONVERGED" ? "var(--green)" : (cv.convergence_status === "DISCLOSURE_VIOLATION" || cv.convergence_status === "STALLED" ? "var(--rose)" : "var(--accent)");
        var stLbl = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeStatus(cv.convergence_status) : cv.convergence_status;
        statusBadge = '<span class="gk-badge" style="color:' + ccol + ';border-color:' + ccol + ';" title="' + escHtml(cv.convergence_status) + '">' + escHtml(stLbl) + "</span>";
      } else if (fb && fb.overall_loop_action) {
        var fcol = fb.overall_loop_action === "CONVERGED_READY" ? "var(--green)" : "var(--amber)";
        var actLbl = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeStatus(fb.overall_loop_action) : fb.overall_loop_action;
        statusBadge = '<span class="gk-badge" style="color:' + fcol + ';border-color:' + fcol + ';" title="' + escHtml(fb.overall_loop_action) + '">' + escHtml(actLbl) + "</span>";
      }

      var _hCode = function (code) {
        return (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeFindingCode(code) : code;
      };
      var bodyParts = [];
      if (cv) {
        var resCodes = (cv.resolved_codes || []).map(_hCode);
        var remCodes = (cv.remaining_codes || []).map(_hCode);
        var newCodes = (cv.new_codes || []).map(_hCode);
        bodyParts.push(
          '<div style="font-size:11.2px;margin-bottom:6px;padding:6px 8px;border-radius:6px;background:var(--bg-subtle);border:1px solid var(--border);">' +
            '<div style="font-weight:600;margin-bottom:3px;">跨代收敛对账（上一版 → 当前版）</div>' +
            (resCodes.length ? '<div style="color:var(--green);">✓ 已解决：' + escHtml(resCodes.join(" · ")) + "</div>" : "") +
            (remCodes.length ? '<div style="color:var(--amber);">• 待继续：' + escHtml(remCodes.join(" · ")) + "</div>" : "") +
            (newCodes.length ? '<div style="color:var(--accent);">★ 新发现张力：' + escHtml(newCodes.join(" · ")) + "</div>" : "") +
            (!resCodes.length && !remCodes.length && !newCodes.length ? '<div style="color:var(--green);">✓ 全部质量核验通过</div>' : "") +
          "</div>"
        );
        var deltas = cv.metric_deltas || {};
        var dKeys = Object.keys(deltas).filter(function (k) { return deltas[k] && deltas[k].delta !== undefined; }).slice(0, 5);
        if (dKeys.length) {
          var dRows = dKeys.map(function (k) {
            var d = deltas[k];
            var shortK = k.indexOf(".") >= 0 ? k.split(".").slice(1).join(".") : k;
            var dispK = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeColumn(shortK, crys) : shortK;
            return '<div style="display:flex;justify-content:space-between;font-size:11px;gap:8px;padding:2px 0;border-bottom:1px dashed var(--border);">' +
              '<span style="color:var(--text-sec);" title="' + escHtml(k) + '">' + escHtml(dispK) + "</span>" +
              '<span style="font-family:var(--font-mono);">' + escHtml(String(d.parent)) + " → <b>" + escHtml(String(d.child)) + "</b></span>" +
            "</div>";
          }).join("");
          bodyParts.push('<div style="margin-bottom:6px;">' + dRows + "</div>");
        }
      }

      if (fb && fb.findings && fb.findings.length) {
        var fItems = fb.findings.slice(0, 5).map(function (fd, idx) {
          var sevColor = fd.severity === "FAIL" ? "var(--rose)" : (fd.severity === "WARN" ? "var(--amber)" : "var(--accent)");
          var ovTag = fd.human_priority_override ? ' <span style="font-size:10px;padding:1px 4px;border-radius:3px;background:#fef3c7;color:#92400e;">人类优先纠偏</span>' : "";
          var hasEnts = fd.affected_entities && fd.affected_entities.length > 0;
          var dispCode = _hCode(fd.code || "FINDING");
          return '<div style="padding:5px 7px;margin-bottom:5px;border-left:3px solid ' + sevColor + ';background:var(--bg-subtle);border-radius:4px;">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">' +
              '<span style="font-size:11px;font-weight:600;color:' + sevColor + ';" title="' + escHtml(fd.code || "") + '">' + escHtml(dispCode) + ovTag + "</span>" +
              (hasEnts ? '<button class="btn sm" data-gk-fb-spot="' + idx + '" type="button">聚光 (' + fd.affected_entities.length + ")</button>" : "") +
            "</div>" +
            '<div style="font-size:11px;color:var(--text-sec);margin-top:2px;">' + escHtml(fd.summary || "") + "</div>" +
          "</div>";
        }).join("");
        bodyParts.push(fItems);
      }

      card.innerHTML =
        '<div class="gk-card-hdr">' +
          '<span class="gk-card-title"><span class="gk-tier-dot epistemic"></span>闭环诊断与收敛</span>' +
          statusBadge +
        "</div>" +
        '<div class="gk-card-body">' + (bodyParts.join("") || '<div style="font-size:11px;color:var(--muted);">暂无待处理闭环反馈</div>') + "</div>";

      if (fb && fb.findings) {
        card.querySelectorAll("[data-gk-fb-spot]").forEach(function (btn) {
          btn.addEventListener("click", function () {
            var idx = parseInt(btn.getAttribute("data-gk-fb-spot"), 10);
            var fd = fb.findings[idx];
            if (fd && fd.affected_entities && fd.affected_entities.length) {
              setSelection(fd.affected_entities.slice(0, 200), {});
            }
          });
        });
      }
      return card;
    },
  });

  /* -------------------------------------------------------------------------
   * PACK 2b: `pack-matrix-2d:parallel-profile` (PoV Heat maps, Mar 2012)
   * Renders a position-encoded parallel-coordinate / profile trace overlaying
   * selected heatmap rows/entities against full cohort median & IQR ribbon!
   * ------------------------------------------------------------------------- */
  GlossPluginHost.registerInspectorCard({
    id: "pack-matrix-2d:parallel-profile",
    slotOrder: "contrast",
    when: "has_selection",
    match: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      return Boolean(caps.has_matrix_2d && state.selectedEntities && state.selectedEntities.length > 0);
    },
    render: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      var mtid = (caps.matrix_tables && caps.matrix_tables[0]) || crys.primaryTableId;
      var tbl = mtid ? crys.tables[mtid] : null;
      if (!tbl || !tbl.rows || tbl.rows.length < 3) return null;

      var numCols = (tbl.cols || []).filter(function (c) {
        if (isInternalGeomCol(c)) return false;
        var validCnt = 0;
        for (var i = 0; i < Math.min(tbl.rows.length, 30); i++) {
          if (gkParseNum(tbl.rows[i][c]) !== null) validCnt++;
        }
        return validCnt >= Math.max(3, Math.floor(Math.min(tbl.rows.length, 30) * 0.6));
      });
      if (numCols.length < 3) return null;

      var selSet = {};
      state.selectedEntities.forEach(function (e) { selSet[String(e)] = true; });
      var selCols = numCols.filter(function (c) { return selSet[c]; });
      var useCols = numCols.slice(0, 12);

      // Determine whether user selected rows (genes/features) or columns (samples)
      var labelCol = (tbl.cols || []).find(function (c) { return !isInternalGeomCol(c) && numCols.indexOf(c) < 0; });
      var matchedRows = [];
      if (labelCol) {
        tbl.rows.forEach(function (r) {
          var rv = String(r[labelCol] || "").trim();
          if (selSet[rv]) matchedRows.push({ label: rv, row: r });
        });
      }
      var colMode = matchedRows.length === 0 && selCols.length > 0;
      if (colMode) {
        // Transpose view: x-axis = first <=10 matrix rows, lines = selected sample columns
        var sampleRows = tbl.rows.slice(0, 10);
        if (sampleRows.length < 3) return null;
        var axisLabels = sampleRows.map(function (r, idx) { return labelCol && r[labelCol] ? String(r[labelCol]) : ("行" + (idx + 1)); });
        var allVals = [];
        var stats = sampleRows.map(function (r) {
          var vs = numCols.map(function (c) { return gkParseNum(r[c]); }).filter(function (v) { return v !== null; }).sort(function (a, b) { return a - b; });
          vs.forEach(function (v) { allVals.push(v); });
          return { q25: gkQuantile(vs, 0.25), med: gkQuantile(vs, 0.5), q75: gkQuantile(vs, 0.75) };
        });
        if (!allVals.length) return null;
        var vMin = Math.min.apply(null, allVals), vMax = Math.max.apply(null, allVals);
        if (Math.abs(vMax - vMin) < 1e-9) vMax = vMin + 1;
        var traces = selCols.slice(0, 5).map(function (sc) {
          return {
            label: sc,
            vals: sampleRows.map(function (r) { return gkParseNum(r[sc]); }),
          };
        });
        return _buildParallelProfileCardEl("选中样本特征剖面（位置编码）", axisLabels, stats, traces, vMin, vMax);
      }

      if (!matchedRows.length) return null;
      var allValsR = [];
      var statsR = useCols.map(function (c) {
        var vs = tbl.rows.map(function (r) { return gkParseNum(r[c]); }).filter(function (v) { return v !== null; }).sort(function (a, b) { return a - b; });
        vs.forEach(function (v) { allValsR.push(v); });
        return { q25: gkQuantile(vs, 0.25), med: gkQuantile(vs, 0.5), q75: gkQuantile(vs, 0.75) };
      });
      if (!allValsR.length) return null;
      var rMin = Math.min.apply(null, allValsR), rMax = Math.max.apply(null, allValsR);
      if (Math.abs(rMax - rMin) < 1e-9) rMax = rMin + 1;
      var tracesR = matchedRows.slice(0, 5).map(function (mr) {
        return {
          label: mr.label,
          vals: useCols.map(function (c) { return gkParseNum(mr.row[c]); }),
        };
      });
      return _buildParallelProfileCardEl("选中条目热图数值剖面（位置编码）", useCols, statsR, tracesR, rMin, rMax);
    },
  });

  function _buildParallelProfileCardEl(title, axisLabels, cohortStats, traces, vMin, vMax) {
    var W = 280, H = 104, padL = 26, padR = 10, padT = 10, padB = 22;
    var plotW = W - padL - padR, plotH = H - padT - padB;
    var nAx = axisLabels.length;
    var xOf = function (i) { return padL + (nAx > 1 ? (i / (nAx - 1)) * plotW : plotW * 0.5); };
    var yOf = function (v) { return padT + (1 - (v - vMin) / (vMax - vMin)) * plotH; };
    var palette = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00"];

    var upperPts = cohortStats.map(function (s, i) { return xOf(i).toFixed(1) + "," + yOf(s.q75).toFixed(1); });
    var lowerPts = cohortStats.slice().reverse().map(function (s, ri) {
      var i = nAx - 1 - ri;
      return xOf(i).toFixed(1) + "," + yOf(s.q25).toFixed(1);
    });
    var medPts = cohortStats.map(function (s, i) { return xOf(i).toFixed(1) + "," + yOf(s.med).toFixed(1); }).join(" ");

    var traceSvg = traces.map(function (tr, tIdx) {
      var col = palette[tIdx % palette.length];
      var pts = [];
      tr.vals.forEach(function (v, i) { if (v !== null) pts.push(xOf(i).toFixed(1) + "," + yOf(v).toFixed(1)); });
      return pts.length >= 2
        ? '<polyline fill="none" stroke="' + col + '" stroke-width="1.7" stroke-linejoin="round" points="' + pts.join(" ") + '"/>'
        : "";
    }).join("");

    var tickSvg = axisLabels.map(function (lbl, i) {
      var showLbl = nAx <= 6 || i === 0 || i === nAx - 1 || i % Math.ceil(nAx / 5) === 0;
      var x = xOf(i).toFixed(1);
      var shortL = lbl.length > 7 ? lbl.slice(0, 6) + "…" : lbl;
      return '<line x1="' + x + '" y1="' + padT + '" x2="' + x + '" y2="' + (padT + plotH) + '" stroke="var(--border)" stroke-width="0.6"/>' +
        (showLbl ? '<text x="' + x + '" y="' + (H - 5) + '" text-anchor="middle" font-size="8.2" fill="var(--text-muted)">' + escHtml(shortL) + "</text>" : "");
    }).join("");

    var legendHtml = traces.map(function (tr, tIdx) {
      var col = palette[tIdx % palette.length];
      return '<span style="display:inline-flex;align-items:center;gap:4px;font-size:10.5px;color:var(--text-sec);">' +
        '<span style="width:9px;height:2.5px;background:' + col + ';display:inline-block;border-radius:2px;"></span>' +
        escHtml(tr.label) + "</span>";
    }).join("");

    var card = document.createElement("div");
    card.className = "gk-card";
    card.innerHTML =
      '<div class="gk-card-hdr">' +
        '<span class="gk-card-title"><span class="gk-tier-dot contrast"></span>' + escHtml(title) + "</span>" +
        '<span class="gk-scope-pill">灰带 = 全队列 IQR</span>' +
      "</div>" +
      '<div class="gk-card-body">' +
        '<svg viewBox="0 0 ' + W + " " + H + '" style="width:100%;height:auto;display:block;">' +
          tickSvg +
          '<polygon fill="#cbd5e1" fill-opacity="0.38" points="' + upperPts.concat(lowerPts).join(" ") + '"/>' +
          '<polyline fill="none" stroke="#64748b" stroke-width="1" stroke-dasharray="3,2" points="' + medPts + '"/>' +
          traceSvg +
          '<text x="2" y="' + (padT + 6) + '" font-size="8" fill="var(--text-muted)">' + gkFmtNum(vMax) + "</text>" +
          '<text x="2" y="' + (padT + plotH) + '" font-size="8" fill="var(--text-muted)">' + gkFmtNum(vMin) + "</text>" +
        "</svg>" +
        '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">' + legendHtml + "</div>" +
      "</div>";
    return card;
  }

  /* -------------------------------------------------------------------------
   * PACK 9: `pack-unentangle-facets` (PoV Unentangling complex plots, Jul 2015)
   * On-demand small-multiples grid showing each discrete group in vivid color
   * against desaturated neutral-gray background context (identical locked axes).
   * ------------------------------------------------------------------------- */
  var _unentangleExpanded = {};
  GlossPluginHost.registerInspectorCard({
    id: "pack-unentangle-facets:card",
    slotOrder: "contrast",
    when: "always",
    match: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      return Boolean(caps.has_discrete_groups && caps.discrete_group_levels && caps.discrete_group_levels.length >= 2 && caps.discrete_group_levels.length <= 6);
    },
    render: function (crys) {
      var caps = ensureCrystalCapabilities(crys);
      var levels = caps.discrete_group_levels || [];
      var scaleId = caps.discrete_group_scale_id || "";
      var isOpen = Boolean(_unentangleExpanded[crys.figure_id]);

      var card = document.createElement("div");
      card.className = "gk-card";
      card.innerHTML =
        '<div class="gk-card-hdr">' +
          '<span class="gk-card-title"><span class="gk-tier-dot contrast"></span>分组拆解小多图（Unentangle）</span>' +
          '<button class="btn sm" id="btn-toggle-unentangle" type="button">' + (isOpen ? "收起" : ("展开 " + levels.length + " 组")) + "</button>" +
        "</div>" +
        '<div class="gk-card-body" id="unentangle-body" style="' + (isOpen ? "" : "display:none;") + '"></div>';

      var tBtn = card.querySelector("#btn-toggle-unentangle");
      if (tBtn) {
        tBtn.addEventListener("click", function () {
          _unentangleExpanded[crys.figure_id] = !_unentangleExpanded[crys.figure_id];
          renderDock();
        });
      }

      if (isOpen) {
        var body = card.querySelector("#unentangle-body");
        var baseSvgMarkup = getActiveSvgMarkup(crys);
        var hasDenseFacet = typeof GlossDenseScatter !== "undefined" && Boolean(GlossDenseScatter.getCachedLayersForCrystal(crys));
        var grid = document.createElement("div");
        grid.className = "pov-unentangle-grid";

        levels.forEach(function (lv) {
          var tokMatch = scaleId + "::" + lv.domain;
          var cell = document.createElement("div");
          cell.className = "pov-unentangle-cell";
          cell.innerHTML =
            '<div class="pov-unentangle-hdr">' +
              '<span class="pov-swatch" style="background:' + escHtml(lv.color) + ';"></span>' +
              '<span>' + escHtml(lv.label) + "</span>" +
            "</div>" +
            '<div class="pov-unentangle-svg"></div>';

          var svgBox = cell.querySelector(".pov-unentangle-svg");
          var facetCanvas = hasDenseFacet ? GlossDenseScatter.renderUnentangleFacetCanvas(crys, lv, scaleId, 176, 122) : null;
          if (facetCanvas && svgBox) {
            svgBox.appendChild(facetCanvas);
          } else if (svgBox) {
            svgBox.innerHTML = baseSvgMarkup || "";
            var miniSvg = svgBox.querySelector("svg");
            if (miniSvg) {
              miniSvg.removeAttribute("width");
              miniSvg.removeAttribute("height");
              miniSvg.setAttribute("preserveAspectRatio", "xMidYMid meet");
              miniSvg.querySelectorAll("[data-gloss-el]").forEach(function (el) {
                var eid = el.getAttribute("data-gloss-el");
                var em = crys.elMeta && crys.elMeta[eid];
                if (!em || em.semantic_role !== "data_mark") return;
                var tokC = em.color_token || "";
                var tokF = em.fill_token || "";
                var belongs = (tokC === tokMatch) || (tokF === tokMatch) || (em.tokens && em.tokens.indexOf(lv.domain) >= 0);
                if (!belongs) {
                  el.style.opacity = "0.18";
                  el.style.filter = "grayscale(1)";
                } else {
                  el.style.opacity = "1";
                }
              });
            }
          }

          cell.addEventListener("click", function () {
            // Prefer selecting the group entity directly (highlights ALL cells in the cluster in O(1), no 200-cell truncation!)
            if (lv.domain && crys.entityToMarks && crys.entityToMarks[lv.domain] && crys.entityToMarks[lv.domain].length) {
              setSelection([lv.domain], {});
              return;
            }
            var ents = [];
            var seenEnt = {};
            Object.keys(crys.elMeta || {}).forEach(function (eid) {
              var em = crys.elMeta[eid];
              if (!em || em.semantic_role !== "data_mark") return;
              if (em.color_token === tokMatch || em.fill_token === tokMatch) {
                var pEnt = em.primary_token || em.row_label || (em.tokens && em.tokens[0]);
                if (pEnt && !seenEnt[pEnt]) { seenEnt[pEnt] = true; ents.push(pEnt); }
              }
            });
            if (ents.length) {
              setSelection(ents.slice(0, 200), {});
            }
          });
          grid.appendChild(cell);
        });

        body.appendChild(grid);
        var hint = document.createElement("div");
        hint.style.cssText = "font-size:10.5px;color:var(--text-muted);";
        hint.textContent = "各子图严格锁定相同坐标轴并保留其余组灰影分母，点击任意分组即可在主图聚光。";
        body.appendChild(hint);
      }
      return card;
    },
  });
