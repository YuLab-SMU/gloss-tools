  /* ===== COMPOSABLE SPLIT + TABS WORKSPACE SHELL & ATOMIC VIEW PRIMITIVES =====
   * Replaces monolithic cookie-cutter page templates with Rho-style orthogonal
   * basic tools, reusable view primitives, and a live Split + Tabs layout tree.
   */

  var _wsSvgMounts = {};       // { viewId: { figId, svg, boardEl } }
  var _wsPaneRefreshers = [];  // [{ viewId, type, refreshSelection }]
  var _wsDragState = null;     // { kind: "view", viewId, sourceGroupId }
  var _wsFloatingMenuEl = null;
  var _wsClosedToastTimer = null;
  var _wsLastClosed = null;    // { view, prevLayout }
  var _wsFocusedGroupId = null;

  function _closeWsFloatingMenu() {
    if (_wsFloatingMenuEl && _wsFloatingMenuEl.parentNode) {
      _wsFloatingMenuEl.parentNode.removeChild(_wsFloatingMenuEl);
    }
    _wsFloatingMenuEl = null;
  }

  function _openWsFloatingMenu(anchorEl, renderItemsFn) {
    _closeWsFloatingMenu();
    var menu = document.createElement("div");
    menu.className = "ws-floating-menu";
    menu.setAttribute("role", "menu");
    renderItemsFn(menu, _closeWsFloatingMenu);
    document.body.appendChild(menu);
    _wsFloatingMenuEl = menu;

    var rect = anchorEl.getBoundingClientRect();
    var mw = menu.offsetWidth || 250;
    var mh = menu.offsetHeight || 280;
    var left = Math.max(8, Math.min(window.innerWidth - mw - 8, rect.left));
    var top = rect.bottom + 5;
    if (top + mh > window.innerHeight - 10) {
      top = Math.max(8, rect.top - mh - 5);
    }
    menu.style.left = left + "px";
    menu.style.top = top + "px";

    setTimeout(function () {
      function onDocClick(ev) {
        if (!_wsFloatingMenuEl) {
          document.removeEventListener("mousedown", onDocClick, true);
          return;
        }
        if (!_wsFloatingMenuEl.contains(ev.target) && ev.target !== anchorEl && !anchorEl.contains(ev.target)) {
          _closeWsFloatingMenu();
          document.removeEventListener("mousedown", onDocClick, true);
        }
      }
      document.addEventListener("mousedown", onDocClick, true);
    }, 0);
  }

  /* -------------------------------------------------------------------------
   * ATOMIC VIEW PRIMITIVE REGISTRY (`GlossViewRegistry`)
   * Every element is self-contained, subscribes to the shared selection bus,
   * and can live inside ANY tab or split pane.
   * ------------------------------------------------------------------------- */
  var GLOSS_VIEW_CATALOG = [
    { type: "figure",    label: "图表画布",   sub: "交互矢量图与坐标核验", icon: "prism" },
    { type: "graph",     label: "跨图关系图", sub: "拓扑演化、共享与反转", icon: "gitBranch" },
    { type: "table",     label: "原始数据表", sub: "全文检索与反向定位",   icon: "table" },
    { type: "inspector", label: "数据检视",   sub: "选中真相、阈值与对比", icon: "sliders" },
    { type: "epistemic", label: "核验与假说", sub: "保真审计与正反假说树", icon: "shield" },
    { type: "comments",  label: "审阅批注",   sub: "图钉讨论与回执导出",   icon: "comment" },
    { type: "source",    label: "绘图源码",   sub: "R / Python 生成脚本",  icon: "code" },
    { type: "legend",    label: "活体图注",   sub: "@entity / 假说联动",   icon: "fileText" },
    { type: "story",     label: "叙事导览",   sub: "分步演示控制条",       icon: "bookOpen" },
    { type: "artifact",  label: "交互微件",   sub: "沙箱自定义工具",       icon: "sparkle" },
  ];

  function _getViewCatalogMeta(type) {
    for (var i = 0; i < GLOSS_VIEW_CATALOG.length; i++) {
      if (GLOSS_VIEW_CATALOG[i].type === type) return GLOSS_VIEW_CATALOG[i];
    }
    return GLOSS_VIEW_CATALOG[0];
  }

  function _resolveViewCrystal(view) {
    var fid = view && view.props && view.props.figureId;
    if (fid && state.crystals[fid]) return state.crystals[fid];
    return getActiveCrystal() || (state.figureOrder.length ? state.crystals[state.figureOrder[0]] : null);
  }

  function _getViewTabTitle(view) {
    if (view && view.title) return view.title;
    var meta = _getViewCatalogMeta(view.type);
    var p = (view && view.props) || {};
    if (view.type === "figure") {
      var c = _resolveViewCrystal(view);
      if (c) {
        var idx = state.figureOrder.indexOf(c.figure_id);
        return getShortObjectLabel(c, idx >= 0 ? idx : 0);
      }
      return meta.label;
    }
    if (view.type === "table") {
      var tc = _resolveViewCrystal(view);
      var tblPart = p.tableId ? humanizeTableName(p.tableId) : "数据表";
      if (tc && state.figureOrder.length > 1) {
        return tblPart + " · " + tc.figure_id;
      }
      return tblPart;
    }
    if (view.type === "artifact") {
      var allA = getAllVisibleArtifacts();
      var foundA = allA.find(function (a) { return a.artifact_id === p.artifactId; }) || allA[0];
      return foundA ? (foundA.title || foundA.artifact_id) : meta.label;
    }
    return meta.label;
  }

  /* Ensure `state.workspaceLayout` exists and matches loaded crystals */
  function ensureWorkspaceLayout() {
    if (state.workspaceLayout && state.workspaceLayout.root) {
      return state.workspaceLayout;
    }
    var spec = getActiveLivingSpec();
    var surf = (spec && spec.surface) || {};
    var specWsExpr = null;
    if (surf.type === "workspace" && surf.layout) {
      specWsExpr = surf.layout;
    } else if (surf.workspace_layout && !spec.auto_composed) {
      specWsExpr = surf.workspace_layout;
    }
    var hasEpistemic = state.figureOrder.some(function (fid) {
      var c = state.crystals[fid];
      var ws = (c && c.workspace) || {};
      return (ws.hypotheses && ws.hypotheses.length) || (ws.evidence && ws.evidence.length);
    });
    var built = GlossLayout.buildPreset("adaptive", {
      figureOrder: state.figureOrder,
      activeFigId: state.activeFigId || state.figureOrder[0] || "",
      hasEpistemic: hasEpistemic,
      specWorkspaceLayout: specWsExpr,
    });
    state.workspaceLayout = built;
    return built;
  }

  function _commitWorkspaceLayout(nextLayout, opts) {
    opts = opts || {};
    if (!nextLayout || !nextLayout.root) return;
    if (!opts.skipHistory && state.workspaceLayout) {
      state.workspaceUndo = (state.workspaceUndo || []).concat([JSON.parse(JSON.stringify(state.workspaceLayout))]).slice(-25);
    }
    state.workspaceLayout = nextLayout;
    if (opts.closedInfo) {
      _wsLastClosed = opts.closedInfo;
    } else if (!opts.keepClosedToast) {
      _wsLastClosed = null;
    }
    if (state.activeSurface === "workspace") {
      renderActiveSurface();
    }
  }

  function workspaceUndoLayout() {
    if (!state.workspaceUndo || !state.workspaceUndo.length) return;
    var prev = state.workspaceUndo.pop();
    _wsLastClosed = null;
    state.workspaceLayout = prev;
    if (state.activeSurface === "workspace") renderActiveSurface();
    showToast("已恢复上一步工作台排布");
  }

  function workspaceSplitOpenFigure(fromGroupId, figId, side) {
    if (!figId || !state.crystals[figId]) return;
    var lay = ensureWorkspaceLayout();
    // If figure is already open in a pane, focus that tab instead of duplicating unnecessarily
    var groups = GlossLayout.listGroups(lay.root, []);
    for (var i = 0; i < groups.length; i++) {
      var g = groups[i];
      for (var j = 0; j < g.views.length; j++) {
        var v = lay.views[g.views[j]];
        if (v && v.type === "figure" && v.props && v.props.figureId === figId) {
          state.activeFigId = figId;
          _commitWorkspaceLayout(GlossLayout.selectTab(lay, g.id, v.id));
          return;
        }
      }
    }
    var targetG = fromGroupId || (groups[0] && groups[0].id);
    var res = GlossLayout.splitGroupWithView(
      lay,
      targetG,
      side || "right",
      { type: "figure", figureId: figId },
      0.52,
      { primaryFigureId: figId }
    );
    state.activeFigId = figId;
    _commitWorkspaceLayout(res.layout);
  }

  function workspaceOpenCompare(figA, figB, highlightEntities) {
    var list = [];
    if (figA && state.crystals[figA]) list.push(figA);
    if (figB && state.crystals[figB] && list.indexOf(figB) < 0) list.push(figB);
    if (!list.length) return;
    state.activeFigId = list[0];
    state.selectedEntities = (highlightEntities || []).filter(Boolean);
    state.hoveredEntities = [];
    var expr = list.length >= 2
      ? "(figure:" + list[0] + " | figure:" + list[1] + ")@0.68 / [inspector, table:" + list[0] + ", graph]@0.32"
      : "figure:" + list[0] + "@0.66 | [inspector, table:" + list[0] + ", graph]@0.34";
    var compiled = GlossLayout.compileAlgebra(expr, { primaryFigureId: list[0], figureOrder: state.figureOrder });
    if (compiled) {
      _commitWorkspaceLayout(compiled);
      if (state.activeSurface !== "workspace") setActiveSurface("workspace");
    }
  }

  /* -------------------------------------------------------------------------
   * RENDERERS FOR EACH ATOMIC VIEW PRIMITIVE
   * ------------------------------------------------------------------------- */
  function _renderFigurePrimitive(view, groupId, toolbarEl, bodyEl) {
    var crys = _resolveViewCrystal(view);
    if (!crys) {
      bodyEl.innerHTML = '<div class="muted-empty" style="margin:auto;">未载入图表对象</div>';
      return;
    }

    var localZoom = (view.props && isFinite(Number(view.props.zoom))) ? Number(view.props.zoom) : 1.0;
    var localPanX = 0, localPanY = 0;

    // Single-row contextual toolbar (Rho `.shell-header-slot` discipline)
    var viewIds = Object.keys(crys.views || {});
    var activeVid = crys.editDoc.activeViewId || "__original__";
    var figSelectHtml = state.figureOrder.length > 1
      ? '<select class="input" data-ws-fig-pick="1" style="height:24px;padding:0 6px;font-size:11px;max-width:170px;" title="切换此窗格显示的图表">' +
          state.figureOrder.map(function (fid, i) {
            var fc = state.crystals[fid];
            return '<option value="' + escHtml(fid) + '"' + (fid === crys.figure_id ? " selected" : "") + ">" + escHtml(getShortObjectLabel(fc, i)) + "</option>";
          }).join("") +
        "</select>"
      : '<span class="mono" style="font-size:11px;color:var(--text-sec);font-weight:600;">' + escHtml(getShortObjectLabel(crys, 0)) + "</span>";

    var viewChipsHtml = viewIds.length
      ? '<div class="board-view-bar">' +
          '<button class="bv-chip' + (activeVid === "__original__" ? " active" : "") + '" data-ws-vid="__original__" title="' + escHtml(describeViewTooltip("__original__")) + '" type="button">原图</button>' +
          viewIds.slice(0, 3).map(function (vid) {
            return '<button class="bv-chip' + (activeVid === vid ? " active" : "") + '" data-ws-vid="' + escHtml(vid) + '" title="' + escHtml(describeViewTooltip(vid)) + '" type="button">' + escHtml(humanizeViewName(vid)) + "</button>";
          }).join("") +
        "</div>"
      : "";

    var hasDrops = Boolean(crys.dropXray && crys.dropXray.n_unique_layer_drops > 0);
    toolbarEl.innerHTML =
      '<div class="ws-tb-lead">' + figSelectHtml + viewChipsHtml + "</div>" +
      '<div class="ws-tb-trail">' +
        '<button class="btn sm' + (state.commentTool ? " active" : "") + '" data-ws-tool="comment" type="button" title="点击图面插图钉批注">' + ico("comment", "sm") + "批注</button>" +
        '<button class="btn sm' + (state.brushTool ? " active" : "") + '" data-ws-tool="brush" type="button" title="拖拽框选数据点">' + ico("boxSelect", "sm") + "框选</button>" +
        '<button class="btn sm' + (state.calloutTool ? " active" : "") + '" data-ws-tool="callout" type="button" title="点击数据点添加引线">' + ico("pin", "sm") + "引线</button>" +
        (hasDrops ? '<button class="btn sm' + (state.showOobXray ? " active" : "") + '" data-ws-tool="xray" type="button" title="透视越界隐藏点">' + ico("eye", "sm") + "透视</button>" : "") +
        '<button class="btn sm" data-ws-zoom="-" type="button" title="缩小">−</button>' +
        '<span class="mono" data-ws-zoom-lbl="1" style="font-size:10.5px;min-width:36px;text-align:center;">' + Math.round(localZoom * 100) + "%</span>" +
        '<button class="btn sm" data-ws-zoom="+" type="button" title="放大">+</button>' +
        '<button class="btn sm" data-ws-zoom="fit" type="button" title="适应窗格">适应</button>' +
      "</div>";

    var stage = document.createElement("div");
    stage.className = "ws-fig-stage";
    var board = document.createElement("div");
    board.className = "ws-fig-board";
    board.setAttribute("data-ws-fig", crys.figure_id);
    board.innerHTML = getActiveSvgMarkup(crys) || '<div class="muted-empty">无底图</div>';
    stage.appendChild(board);
    bodyEl.appendChild(stage);

    var svg = board.querySelector("svg");
    function fitSvgToPane() {
      if (!svg) return;
      var sw = Math.max(120, stage.clientWidth - 28);
      var sh = Math.max(120, stage.clientHeight - 28);
      var aspect = (crys.widthPt || 600) / Math.max(1, crys.heightPt || 420);
      var w = sw, h = sw / aspect;
      if (h > sh) { h = sh; w = sh * aspect; }
      board.style.width = Math.max(140, Math.round(w)) + "px";
      board.style.height = Math.max(110, Math.round(h)) + "px";
      svg.style.width = "100%";
      svg.style.height = "100%";
    }
    function applyLocalTransform() {
      board.style.transform = "translate(" + localPanX.toFixed(1) + "px," + localPanY.toFixed(1) + "px) scale(" + localZoom.toFixed(3) + ")";
      var lbl = toolbarEl.querySelector("[data-ws-zoom-lbl]");
      if (lbl) lbl.textContent = Math.round(localZoom * 100) + "%";
    }

    if (svg) {
      prepareSafeSvgViewport(crys, svg);
      svg.removeAttribute("width");
      svg.removeAttribute("height");
      svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
      _wsSvgMounts[view.id] = { figId: crys.figure_id, svg: svg, boardEl: board };
      applyEditDocToSvg(crys, svg);
      renderSvgOverlays(crys, svg);
      wireBoardInteractions(crys, board, svg);
      requestAnimationFrame(function () { fitSvgToPane(); applyLocalTransform(); });
      if (typeof ResizeObserver !== "undefined") {
        var ro = new ResizeObserver(function () { fitSvgToPane(); });
        ro.observe(stage);
      }
    }

    // Local wheel zoom & background pan / clear selection
    stage.addEventListener("wheel", function (ev) {
      if (!ev.ctrlKey && !ev.metaKey) return;
      ev.preventDefault();
      localZoom = Math.max(0.4, Math.min(4.0, localZoom + (ev.deltaY < 0 ? 0.14 : -0.14)));
      applyLocalTransform();
    }, { passive: false });
    stage.addEventListener("mousedown", function (ev) {
      if (ev.button !== 0) return;
      state.activeFigId = crys.figure_id;
      if ((state.spacePressed || localZoom > 1.02) && !state.brushTool && !state.commentTool) {
        var sx = ev.clientX, sy = ev.clientY, ox = localPanX, oy = localPanY;
        function onM(mv) { localPanX = ox + (mv.clientX - sx); localPanY = oy + (mv.clientY - sy); applyLocalTransform(); }
        function onU() { window.removeEventListener("mousemove", onM); window.removeEventListener("mouseup", onU); }
        window.addEventListener("mousemove", onM);
        window.addEventListener("mouseup", onU);
      } else if (ev.target === stage) {
        clearSelection();
      }
    });

    // Wire toolbar controls
    var figSel = toolbarEl.querySelector("[data-ws-fig-pick]");
    if (figSel) {
      figSel.addEventListener("change", function () {
        var nextFid = figSel.value;
        state.activeFigId = nextFid;
        _commitWorkspaceLayout(GlossLayout.setViewProps(state.workspaceLayout, view.id, { figureId: nextFid }));
      });
    }
    toolbarEl.querySelectorAll("[data-ws-vid]").forEach(function (vb) {
      vb.addEventListener("click", function () {
        crys.editDoc.activeViewId = vb.getAttribute("data-ws-vid");
        state.activeFigId = crys.figure_id;
        scheduleSaveCanvasEdits(crys);
        renderActiveSurface();
      });
    });
    toolbarEl.querySelectorAll("[data-ws-tool]").forEach(function (tb) {
      tb.addEventListener("click", function () {
        var tk = tb.getAttribute("data-ws-tool");
        if (tk === "comment") { state.commentTool = !state.commentTool; state.brushTool = false; state.calloutTool = false; }
        else if (tk === "brush") { state.brushTool = !state.brushTool; state.commentTool = false; state.calloutTool = false; }
        else if (tk === "callout") { state.calloutTool = !state.calloutTool; state.commentTool = false; state.brushTool = false; }
        else if (tk === "xray") { state.showOobXray = !state.showOobXray; }
        updateStageToolButtons();
        toolbarEl.querySelectorAll("[data-ws-tool]").forEach(function (b2) {
          var k2 = b2.getAttribute("data-ws-tool");
          b2.classList.toggle("active",
            (k2 === "comment" && state.commentTool) ||
            (k2 === "brush" && state.brushTool) ||
            (k2 === "callout" && state.calloutTool) ||
            (k2 === "xray" && state.showOobXray)
          );
        });
        refreshWorkspaceViewsOnSelection();
      });
    });
    toolbarEl.querySelectorAll("[data-ws-zoom]").forEach(function (zb) {
      zb.addEventListener("click", function () {
        var act = zb.getAttribute("data-ws-zoom");
        if (act === "+") localZoom = Math.min(4.0, localZoom + 0.2);
        else if (act === "-") localZoom = Math.max(0.4, localZoom - 0.2);
        else { localZoom = 1.0; localPanX = 0; localPanY = 0; fitSvgToPane(); }
        applyLocalTransform();
      });
    });

    _wsPaneRefreshers.push({
      viewId: view.id,
      type: "figure",
      refreshSelection: function () {
        if (svg && svg.isConnected) renderSvgOverlays(crys, svg);
      },
    });
  }

  function _renderTablePrimitive(view, groupId, toolbarEl, bodyEl) {
    var crys = _resolveViewCrystal(view);
    if (!crys) {
      bodyEl.innerHTML = '<div class="muted-empty" style="margin:auto;">无关联数据表</div>';
      return;
    }
    var allTids = Object.keys(crys.tables || {});
    if (!allTids.length) {
      bodyEl.innerHTML = '<div class="muted-empty" style="margin:auto;">该图表未嵌入数据表</div>';
      return;
    }
    var bizTids = allTids.filter(function (t) { return !isInternalBuiltTable(t); });
    var showIntTbls = Boolean(view.props && view.props.showInternalTables);
    var showIntCols = Boolean(view.props && view.props.showInternalCols);
    var visibleTids = (showIntTbls || !bizTids.length) ? allTids : bizTids;
    var curTid = (view.props && view.props.tableId && visibleTids.indexOf(view.props.tableId) >= 0)
      ? view.props.tableId
      : ((crys.primaryTableId && visibleTids.indexOf(crys.primaryTableId) >= 0) ? crys.primaryTableId : visibleTids[0]);
    var localQuery = (view.props && view.props.query) || "";

    toolbarEl.innerHTML =
      '<div class="ws-tb-lead">' +
        (state.figureOrder.length > 1
          ? '<select class="input" data-ws-tbl-fig="1" style="height:24px;padding:0 5px;font-size:11px;max-width:130px;">' +
              state.figureOrder.map(function (fid, i) {
                return '<option value="' + escHtml(fid) + '"' + (fid === crys.figure_id ? " selected" : "") + ">" + escHtml(getShortObjectLabel(state.crystals[fid], i)) + "</option>";
              }).join("") +
            "</select>"
          : "") +
        '<div class="chip-row">' +
          visibleTids.slice(0, 4).map(function (tid) {
            return '<button class="chip' + (tid === curTid ? " active" : "") + '" data-ws-tid="' + escHtml(tid) + '" type="button">' + escHtml(humanizeTableName(tid)) + "</button>";
          }).join("") +
        "</div>" +
      "</div>" +
      '<div class="ws-tb-trail">' +
        '<input class="input" data-ws-tbl-q="1" placeholder="筛选样本、基因或数值…" value="' + escHtml(localQuery) + '" style="width:165px;height:24px;font-size:11.5px;" />' +
        '<button class="btn sm" data-ws-tbl-cols="1" type="button">' + (showIntCols ? "精简列" : "全部列") + "</button>" +
        '<span class="mono" data-ws-tbl-cnt="1" style="font-size:10.5px;color:var(--text-muted);"></span>' +
      "</div>";

    var wrap = document.createElement("div");
    wrap.className = "ws-table-wrap";
    bodyEl.appendChild(wrap);

    function renderRows() {
      var res = queryCrystalTable(crys, curTid, { search: localQuery, limit: 150 });
      var cntEl = toolbarEl.querySelector("[data-ws-tbl-cnt]");
      if (cntEl) cntEl.textContent = res.matched_rows + " / " + res.total_rows;
      var sampleRow = res.rows[0] || {};
      var cols = res.columns.filter(function (c) { return showIntCols || !isHiddenGeomField(c, sampleRow[c]); });
      if (!cols.length) cols = res.columns;
      cols = cols.slice(0, 18);

      var selSet = {};
      (state.selectedEntities || []).forEach(function (e) { selSet[String(e)] = true; });
      if (state.selectedMark && state.selectedMark.row) {
        Object.keys(state.selectedMark.row).forEach(function (k) {
          var v = cleanToken(state.selectedMark.row[k]);
          if (v && (crys.entityToMarks[v] || crys.entityToLabels[v])) selSet[v] = true;
        });
      }

      wrap.innerHTML =
        '<table class="ws-data-table"><thead><tr>' +
          cols.map(function (c) { return "<th>" + escHtml(c) + "</th>"; }).join("") +
        "</tr></thead><tbody>" +
          res.rows.map(function (r, idx) {
            var isHit = false;
            for (var ci = 0; ci < cols.length; ci++) {
              var tok = cleanToken(r[cols[ci]]);
              if (tok && selSet[tok]) { isHit = true; break; }
            }
            return '<tr data-ws-row="' + idx + '"' + (isHit ? ' class="is-selected"' : "") + ">" +
              cols.map(function (c) {
                var raw = r[c] !== undefined ? String(r[c]) : "";
                var txt = raw.length > 48 ? (raw.slice(0, 48) + "…") : raw;
                return '<td title="' + escHtml(raw.slice(0, 180)) + '">' + escHtml(txt) + "</td>";
              }).join("") +
            "</tr>";
          }).join("") +
        "</tbody></table>";

      wrap.querySelectorAll("[data-ws-row]").forEach(function (tr) {
        tr.addEventListener("click", function () {
          var rowObj = res.rows[Number(tr.getAttribute("data-ws-row"))];
          if (!rowObj) return;
          var hits = [];
          Object.keys(rowObj).forEach(function (k) {
            if (k === "_row_id" || k === "_raw_row_id") return;
            var tok = cleanToken(rowObj[k]);
            if (tok && (crys.entityToMarks[tok] || crys.entityToLabels[tok]) && hits.indexOf(tok) < 0) hits.push(tok);
          });
          if (hits.length) {
            state.activeFigId = crys.figure_id;
            setSelection([hits[0]], {});
            showToast("已跨窗格同步定位：" + hits[0]);
          }
        });
      });
      var selRow = wrap.querySelector("tr.is-selected");
      if (selRow && selRow.scrollIntoView) {
        try { selRow.scrollIntoView({ block: "nearest" }); } catch (e) {}
      }
    }

    renderRows();
    var qInp = toolbarEl.querySelector("[data-ws-tbl-q]");
    if (qInp) {
      qInp.addEventListener("input", function () {
        localQuery = qInp.value;
        if (state.workspaceLayout && state.workspaceLayout.views[view.id]) {
          state.workspaceLayout.views[view.id].props.query = localQuery;
        }
        renderRows();
      });
    }
    var colBtn = toolbarEl.querySelector("[data-ws-tbl-cols]");
    if (colBtn) {
      colBtn.addEventListener("click", function () {
        showIntCols = !showIntCols;
        colBtn.textContent = showIntCols ? "精简列" : "全部列";
        if (state.workspaceLayout && state.workspaceLayout.views[view.id]) {
          state.workspaceLayout.views[view.id].props.showInternalCols = showIntCols;
        }
        renderRows();
      });
    }
    toolbarEl.querySelectorAll("[data-ws-tid]").forEach(function (b) {
      b.addEventListener("click", function () {
        curTid = b.getAttribute("data-ws-tid");
        _commitWorkspaceLayout(GlossLayout.setViewProps(state.workspaceLayout, view.id, { tableId: curTid }), { skipHistory: true });
      });
    });
    var figPick = toolbarEl.querySelector("[data-ws-tbl-fig]");
    if (figPick) {
      figPick.addEventListener("change", function () {
        _commitWorkspaceLayout(GlossLayout.setViewProps(state.workspaceLayout, view.id, { figureId: figPick.value, tableId: null }));
      });
    }

    _wsPaneRefreshers.push({
      viewId: view.id,
      type: "table",
      refreshSelection: renderRows,
    });
  }

  function _renderInspectorPrimitive(view, groupId, toolbarEl, bodyEl) {
    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    bodyEl.appendChild(scroll);

    function paint() {
      var prevSub = state.inspectSubTab;
      state.inspectSubTab = "selection";
      scroll.innerHTML = "";
      renderInspectTab(scroll);
      // Remove the legacy dock subtab pill bar inside standalone inspector primitive since Table/Source/Epistemic are peer primitives!
      var subBar = scroll.querySelector('[data-inspect-subbar="1"]');
      if (subBar) subBar.remove();
      state.inspectSubTab = prevSub;
    }

    paint();
    _wsPaneRefreshers.push({ viewId: view.id, type: "inspector", refreshSelection: paint });
  }

  function _renderEpistemicPrimitive(view, groupId, toolbarEl, bodyEl) {
    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    bodyEl.appendChild(scroll);
    var crys = _resolveViewCrystal(view);
    var epiCard = gkBuildEpistemicBalanceCard(crys);
    if (epiCard) scroll.appendChild(epiCard);
    renderSpaceTab(scroll);
  }

  function _renderCommentsPrimitive(view, groupId, toolbarEl, bodyEl) {
    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    bodyEl.appendChild(scroll);
    renderCommentsTab(scroll);
  }

  function _renderSourcePrimitive(view, groupId, toolbarEl, bodyEl) {
    var crys = _resolveViewCrystal(view);
    if (!crys || !crys.sources || !crys.sources.length) {
      bodyEl.innerHTML = '<div class="muted-empty" style="margin:auto;">该图表对象未附带绘图源码快照。</div>';
      return;
    }
    var srcIdx = Number((view.props && view.props.sourceIdx) || 0);
    if (srcIdx < 0 || srcIdx >= crys.sources.length) srcIdx = 0;
    var curSrc = crys.sources[srcIdx];

    toolbarEl.innerHTML =
      '<div class="ws-tb-lead"><div class="chip-row">' +
        crys.sources.map(function (s, i) {
          return '<button class="chip' + (i === srcIdx ? " active" : "") + '" data-ws-sidx="' + i + '" type="button">' + escHtml(s.name) + "</button>";
        }).join("") +
      '</div></div><div class="ws-tb-trail"><button class="btn sm" data-ws-copy-src="1" type="button">' + ico("copy", "sm") + "复制源码</button></div>";

    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    scroll.innerHTML = '<pre class="code-box" style="margin:0;flex:1;max-height:none;">' + escHtml(curSrc.text || "") + "</pre>";
    bodyEl.appendChild(scroll);

    toolbarEl.querySelectorAll("[data-ws-sidx]").forEach(function (b) {
      b.addEventListener("click", function () {
        var ni = Number(b.getAttribute("data-ws-sidx"));
        _commitWorkspaceLayout(GlossLayout.setViewProps(state.workspaceLayout, view.id, { sourceIdx: ni }), { skipHistory: true });
      });
    });
    var cBtn = toolbarEl.querySelector("[data-ws-copy-src]");
    if (cBtn) {
      cBtn.addEventListener("click", function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(curSrc.text || "").then(function () { showToast("已复制绘图源码"); });
        }
      });
    }
  }

  function _renderLegendPrimitive(view, groupId, toolbarEl, bodyEl) {
    var spec = getActiveLivingSpec();
    var surf = (spec && spec.surface) || {};
    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    var rawLeg = (surf.legend && surf.legend.trim()) ? surf.legend : _synthesizeFallbackLegend();
    scroll.innerHTML =
      '<div class="plate-legend-box" style="margin:0;">' +
        '<div class="plate-legend-title">活体图注（点击胶囊跨窗格同步聚光）</div>' +
        '<div class="plate-legend-text">' + gkBuildLivingLegendHtml(rawLeg) + "</div>" +
      "</div>" +
      '<div class="gk-card" data-ws-leg-focus="1" style="display:none;"></div>';
    bodyEl.appendChild(scroll);

    function refreshFocus() {
      var fBox = scroll.querySelector("[data-ws-leg-focus]");
      if (!fBox) return;
      if (!state.selectedEntities || !state.selectedEntities.length) {
        fBox.style.display = "none";
        return;
      }
      var ent = state.selectedEntities[0];
      var hitFigs = [];
      state.figureOrder.forEach(function (fid) {
        var c = state.crystals[fid];
        var h = findEntityHitsInCrystal(c, [ent]);
        if (h.count > 0) hitFigs.push(getShortObjectLabel(c) + " (" + h.count + ")");
      });
      fBox.style.display = "block";
      fBox.innerHTML =
        '<div class="gk-card-hdr"><span class="gk-card-title">当前聚光实体 · ' + escHtml(ent) + '</span><button class="btn sm" data-ws-leg-clr="1" type="button">清除</button></div>' +
        '<div class="gk-card-body"><div style="font-size:12px;color:var(--text-sec);">命中分布：' + escHtml(hitFigs.join(" · ") || "仅选中") + "</div></div>";
      var clr = fBox.querySelector("[data-ws-leg-clr]");
      if (clr) clr.addEventListener("click", function () { clearSelection(); });
    }

    scroll.querySelectorAll(".gk-ref-chip").forEach(function (chip) {
      chip.addEventListener("click", function () {
        var kind = chip.getAttribute("data-ref-kind");
        var rid = chip.getAttribute("data-ref-id");
        if (kind === "entity" && rid) setSelection([rid], {});
        else if (kind === "figure" && rid && state.crystals[rid]) workspaceSplitOpenFigure(groupId, rid, "left");
        else showToast("已定位引用：" + rid);
      });
    });

    refreshFocus();
    _wsPaneRefreshers.push({ viewId: view.id, type: "legend", refreshSelection: refreshFocus });
  }

  function _renderStoryPrimitive(view, groupId, toolbarEl, bodyEl) {
    var steps = _getNarrativeSteps();
    if (!steps.length) {
      bodyEl.innerHTML = '<div class="muted-empty" style="margin:auto;">当前图集暂无分步叙事脚本。</div>';
      return;
    }
    var curIdx = Math.max(0, Math.min(steps.length - 1, state.activeStoryStepIdx || 0));
    toolbarEl.innerHTML =
      '<div class="ws-tb-lead"><span class="mono" style="font-size:11px;font-weight:600;">步骤 ' + (curIdx + 1) + " / " + steps.length + "</span></div>" +
      '<div class="ws-tb-trail">' +
        '<button class="btn sm" data-ws-st="-1" type="button"' + (curIdx === 0 ? " disabled" : "") + ">上一步</button>" +
        '<button class="btn sm accent" data-ws-st="1" type="button"' + (curIdx === steps.length - 1 ? " disabled" : "") + ">下一步</button>" +
      "</div>";

    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    steps.forEach(function (st, idx) {
      var card = document.createElement("div");
      card.className = "story-step" + (idx === curIdx ? " active" : "");
      card.innerHTML =
        '<div class="story-step-num">STEP ' + (idx + 1) + " · " + escHtml((st.figures || []).join(", ")) + "</div>" +
        '<div class="story-step-title">' + escHtml(st.title || ("步骤 " + (idx + 1))) + "</div>" +
        '<div class="story-step-body">' + gkBuildLivingLegendHtml(st.summary || "") + "</div>";
      card.addEventListener("click", function () {
        state.activeStoryStepIdx = idx;
        var targetFid = st.figures && st.figures[0];
        if (targetFid && state.crystals[targetFid]) {
          state.activeFigId = targetFid;
          // Rebind first open figure pane to show this story step's figure seamlessly!
          var lay = ensureWorkspaceLayout();
          var figVid = Object.keys(lay.views || {}).find(function (vid) { return lay.views[vid].type === "figure"; });
          if (figVid) lay = GlossLayout.setViewProps(lay, figVid, { figureId: targetFid });
          state.workspaceLayout = lay;
        }
        state.selectedEntities = (st.highlight_entities || []).slice();
        state.hoveredEntities = [];
        renderActiveSurface();
      });
      scroll.appendChild(card);
    });
    bodyEl.appendChild(scroll);

    toolbarEl.querySelectorAll("[data-ws-st]").forEach(function (b) {
      b.addEventListener("click", function () {
        var delta = Number(b.getAttribute("data-ws-st"));
        var nextIdx = Math.max(0, Math.min(steps.length - 1, curIdx + delta));
        if (nextIdx !== curIdx) {
          var stCards = scroll.querySelectorAll(".story-step");
          if (stCards[nextIdx]) stCards[nextIdx].click();
        }
      });
    });
  }

  function _renderArtifactPrimitive(view, groupId, toolbarEl, bodyEl) {
    var all = getAllVisibleArtifacts();
    if (!all.length) {
      bodyEl.innerHTML = '<div class="muted-empty" style="margin:auto;">当前课题暂无交互微件产物。</div>';
      return;
    }
    var aid = view.props && view.props.artifactId;
    var art = all.find(function (a) { return a.artifact_id === aid; }) || all[0];

    toolbarEl.innerHTML =
      '<div class="ws-tb-lead">' +
        '<select class="input" data-ws-art-pick="1" style="height:24px;padding:0 6px;font-size:11px;max-width:200px;">' +
          all.map(function (a) {
            return '<option value="' + escHtml(a.artifact_id) + '"' + (a.artifact_id === art.artifact_id ? " selected" : "") + ">" + escHtml(a.title || a.artifact_id) + "</option>";
          }).join("") +
        "</select>" +
      '</div><div class="ws-tb-trail"><button class="btn sm" data-ws-art-src="1" type="button">' + ico("code", "sm") + "源码</button></div>";

    var node = mountArtifactNode(art, "widget-frame", "dock");
    node.style.flex = "1";
    node.style.height = "100%";
    node.style.minHeight = "240px";
    bodyEl.appendChild(node);

    var sel = toolbarEl.querySelector("[data-ws-art-pick]");
    if (sel) {
      sel.addEventListener("change", function () {
        _commitWorkspaceLayout(GlossLayout.setViewProps(state.workspaceLayout, view.id, { artifactId: sel.value }));
      });
    }
    var sBtn = toolbarEl.querySelector("[data-ws-art-src]");
    if (sBtn) sBtn.addEventListener("click", function () { openArtifactSourceModal(art); });
  }

  function _renderGraphPrimitiveInPane(view, groupId, toolbarEl, bodyEl) {
    if (typeof renderSemanticGraphPrimitive === "function") {
      renderSemanticGraphPrimitive(bodyEl, {
        embedded: true,
        groupId: groupId,
        onOpenFigure: function (figId) { workspaceSplitOpenFigure(groupId, figId, "right"); },
        onComparePair: function (figA, figB, ents) { workspaceOpenCompare(figA, figB, ents); },
      });
    } else {
      bodyEl.innerHTML = '<div class="muted-empty" style="margin:auto;">关系图模块尚未加载</div>';
    }
  }

  function _renderViewIntoPane(view, groupId, toolbarEl, bodyEl) {
    toolbarEl.innerHTML = "";
    bodyEl.innerHTML = "";
    if (!view) return;
    if (view.type === "figure") _renderFigurePrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "graph") _renderGraphPrimitiveInPane(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "table") _renderTablePrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "inspector") _renderInspectorPrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "epistemic") _renderEpistemicPrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "comments") _renderCommentsPrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "source") _renderSourcePrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "legend") _renderLegendPrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "story") _renderStoryPrimitive(view, groupId, toolbarEl, bodyEl);
    else if (view.type === "artifact") _renderArtifactPrimitive(view, groupId, toolbarEl, bodyEl);
  }

  /* Incremental selection sync across all mounted composable workspace panes */
  function refreshWorkspaceViewsOnSelection() {
    if (state.activeSurface !== "workspace") return;
    _wsPaneRefreshers.forEach(function (r) {
      try { if (r && r.refreshSelection) r.refreshSelection(); } catch (e) {}
    });
  }

  /* Build the categorized "+ Add Element" menu for any pane (or split action) */
  function _populateAddElementMenu(menuEl, closeFn, onChooseSpec) {
    var html = '<div class="ws-menu-sec">基础视图元素</div>';
    var baseTypes = ["graph", "table", "inspector", "epistemic", "comments", "source", "legend", "story"];
    baseTypes.forEach(function (t) {
      if (t === "graph" && state.figureOrder.length < 2) return;
      var m = _getViewCatalogMeta(t);
      html += '<button class="ws-menu-item" data-add-type="' + t + '" type="button">' +
        ico(m.icon, "sm") +
        '<span class="ws-menu-item-main"><span class="ws-menu-item-title">' + escHtml(m.label) + '</span><span class="ws-menu-item-sub">' + escHtml(m.sub) + "</span></span>" +
      "</button>";
    });

    if (state.figureOrder.length) {
      html += '<div class="ws-menu-sep"></div><div class="ws-menu-sec">打开指定图表画布 (' + state.figureOrder.length + ")</div>";
      state.figureOrder.forEach(function (fid, idx) {
        var c = state.crystals[fid];
        html += '<button class="ws-menu-item" data-add-fig="' + escHtml(fid) + '" type="button">' +
          ico("prism", "sm") +
          '<span class="ws-menu-item-main"><span class="ws-menu-item-title">' + escHtml(getShortObjectLabel(c, idx)) + '</span><span class="ws-menu-item-sub mono">' + escHtml(fid) + "</span></span>" +
          '<span class="ws-menu-item-meta">' + escHtml((c && c.engine) || "gloss") + "</span>" +
        "</button>";
      });
    }

    var arts = getAllVisibleArtifacts();
    if (arts.length) {
      html += '<div class="ws-menu-sep"></div><div class="ws-menu-sec">交互微件 (' + arts.length + ")</div>";
      arts.slice(0, 8).forEach(function (a) {
        html += '<button class="ws-menu-item" data-add-art="' + escHtml(a.artifact_id) + '" type="button">' +
          ico("sparkle", "sm") +
          '<span class="ws-menu-item-main"><span class="ws-menu-item-title">' + escHtml(a.title || a.artifact_id) + '</span><span class="ws-menu-item-sub">' + escHtml(a.kind) + "</span></span>" +
        "</button>";
      });
    }

    menuEl.innerHTML = html;
    menuEl.querySelectorAll("[data-add-type]").forEach(function (b) {
      b.addEventListener("click", function () {
        var t = b.getAttribute("data-add-type");
        closeFn();
        var spec = { type: t };
        if (t === "table" || t === "source") spec.figureId = state.activeFigId || state.figureOrder[0];
        onChooseSpec(spec);
      });
    });
    menuEl.querySelectorAll("[data-add-fig]").forEach(function (b) {
      b.addEventListener("click", function () {
        var fid = b.getAttribute("data-add-fig");
        closeFn();
        onChooseSpec({ type: "figure", figureId: fid });
      });
    });
    menuEl.querySelectorAll("[data-add-art]").forEach(function (b) {
      b.addEventListener("click", function () {
        var aid = b.getAttribute("data-add-art");
        closeFn();
        onChooseSpec({ type: "artifact", artifactId: aid });
      });
    });
  }

  /* -------------------------------------------------------------------------
   * MAIN COMPOSABLE WORKSPACE SURFACE RENDERER (`workspace`)
   * ------------------------------------------------------------------------- */
  function renderComposableWorkspace(hostEl) {
    _closeWsFloatingMenu();
    _wsSvgMounts = {};
    _wsPaneRefreshers = [];
    hostEl.innerHTML = "";

    var layout = ensureWorkspaceLayout();
    if (!layout || !layout.root) {
      hostEl.innerHTML = '<div class="muted-empty" style="margin:auto;">请先载入 .gloss 图表对象</div>';
      return;
    }

    var allGroups = GlossLayout.listGroups(layout.root, []);
    var totalViews = 0;
    allGroups.forEach(function (g) { totalViews += g.views.length; });
    if (!_wsFocusedGroupId || !GlossLayout.findRegionById(layout.root, _wsFocusedGroupId)) {
      _wsFocusedGroupId = allGroups[0] ? allGroups[0].id : null;
    }

    var wsRoot = document.createElement("div");
    wsRoot.className = "ws-root";

    // 1. Top Composable Grammar & Starter-Recipe Bar
    var grammarStr = GlossLayout.serializeAlgebra(layout);
    var gBar = document.createElement("div");
    gBar.className = "ws-grammar-bar";
    gBar.innerHTML =
      '<div class="ws-preset-wrap">' +
        '<button class="btn sm" id="btn-ws-recipes" type="button" title="从常见起点快速排布，仍可任意拖拽拆改">' + ico("layers", "sm") + "快捷排布 ▾</button>" +
      "</div>" +
      '<div class="ws-expr-wrap" title="实时布局语法（支持 | 水平分屏、/ 垂直分屏、[a,b] 页签组、@权重；修改后按回车立即重排）">' +
        '<span class="ws-expr-tag">布局语法</span>' +
        '<input class="ws-expr-input" id="inp-ws-algebra" value="' + escHtml(grammarStr) + '" spellcheck="false" autocomplete="off" />' +
        '<button class="ws-expr-apply" id="btn-ws-apply-alg" type="button">应用</button>' +
      "</div>" +
      '<div class="ws-bar-right">' +
        '<button class="btn sm" id="btn-ws-copy-alg" type="button" title="复制当前布局语法表达式（可直接发给 AI Agent 写入 living_spec）">' + ico("copy", "sm") + "复制语法</button>" +
        '<button class="btn sm" id="btn-ws-add-global" type="button" title="向当前聚焦窗格添加任意基础元素">' + ico("plus", "sm") + "添加元素</button>" +
        ((state.workspaceUndo && state.workspaceUndo.length)
          ? '<button class="btn sm" id="btn-ws-undo" type="button" title="撤销上一步布局变更">' + ico("undo", "sm") + "撤销排布</button>"
          : "") +
      "</div>";
    wsRoot.appendChild(gBar);

    // 2. Recursive Split + Tabs Stage
    var stageEl = document.createElement("div");
    stageEl.className = "ws-stage";

    function startTabDrag(viewId, sourceGroupId, tabEl) {
      _wsDragState = { kind: "view", viewId: viewId, sourceGroupId: sourceGroupId };
      wsRoot.classList.add("is-tab-dragging");
      if (tabEl) tabEl.classList.add("is-dragging");
    }
    function endTabDrag() {
      _wsDragState = null;
      wsRoot.classList.remove("is-tab-dragging");
      wsRoot.querySelectorAll(".is-dragging, .drop-before, .drop-end, .is-over").forEach(function (el) {
        el.classList.remove("is-dragging", "drop-before", "drop-end", "is-over");
      });
      wsRoot.querySelectorAll(".ws-drop-layer[data-zone]").forEach(function (el) {
        el.removeAttribute("data-zone");
      });
    }

    function renderRegionNode(region) {
      if (region.kind === "split") {
        var splitEl = document.createElement("div");
        splitEl.className = "ws-split";
        splitEl.setAttribute("data-axis", region.axis);
        splitEl.setAttribute("data-split-id", region.id);
        var ws = region.weights || [];

        region.children.forEach(function (ch, idx) {
          var paneEl = document.createElement("div");
          paneEl.className = "ws-pane";
          var w = isFinite(Number(ws[idx])) ? Number(ws[idx]) : (1 / region.children.length);
          paneEl.style.flex = w + " 1 0%";
          paneEl.appendChild(renderRegionNode(ch));
          splitEl.appendChild(paneEl);

          if (idx < region.children.length - 1) {
            var divEl = document.createElement("div");
            divEl.className = "ws-divider";
            divEl.setAttribute("role", "separator");
            divEl.setAttribute("aria-orientation", region.axis === "horizontal" ? "vertical" : "horizontal");
            divEl.title = "拖拽调整分屏比例";

            divEl.addEventListener("pointerdown", function (ev) {
              if (ev.button !== 0) return;
              ev.preventDefault();
              divEl.classList.add("is-dragging");
              var rect = splitEl.getBoundingClientRect();
              var totalPx = Math.max(100, region.axis === "horizontal" ? rect.width : rect.height);
              var startPos = region.axis === "horizontal" ? ev.clientX : ev.clientY;
              var curLayout = state.workspaceLayout;
              var paneA = paneEl;
              var paneB = divEl.nextElementSibling;
              var latestLayout = curLayout;

              function onMove(mv) {
                var pos = region.axis === "horizontal" ? mv.clientX : mv.clientY;
                var deltaW = (pos - startPos) / totalPx;
                latestLayout = GlossLayout.resizeSplit(curLayout, region.id, idx, deltaW);
                var updatedSplit = GlossLayout.findRegionById(latestLayout.root, region.id);
                if (updatedSplit && updatedSplit.weights && paneA && paneB) {
                  paneA.style.flex = updatedSplit.weights[idx] + " 1 0%";
                  paneB.style.flex = updatedSplit.weights[idx + 1] + " 1 0%";
                }
              }
              function onUp() {
                divEl.classList.remove("is-dragging");
                window.removeEventListener("pointermove", onMove);
                window.removeEventListener("pointerup", onUp);
                if (latestLayout !== curLayout) {
                  state.workspaceLayout = latestLayout;
                  var algInp = wsRoot.querySelector("#inp-ws-algebra");
                  if (algInp) algInp.value = GlossLayout.serializeAlgebra(latestLayout);
                }
              }
              window.addEventListener("pointermove", onMove);
              window.addEventListener("pointerup", onUp);
            });
            splitEl.appendChild(divEl);
          }
        });
        return splitEl;
      }

      // Leaf Tab Group (`kind === "tabs"`)
      var isMax = layout.maximizedGroupId === region.id;
      var grpEl = document.createElement("section");
      grpEl.className = "ws-group" + (region.id === _wsFocusedGroupId ? " is-focused" : "");
      grpEl.setAttribute("data-ws-group", region.id);
      grpEl.addEventListener("mousedown", function () {
        _wsFocusedGroupId = region.id;
        wsRoot.querySelectorAll(".ws-group.is-focused").forEach(function (x) { x.classList.remove("is-focused"); });
        grpEl.classList.add("is-focused");
      });

      // Tab bar
      var tabbar = document.createElement("div");
      tabbar.className = "ws-tabbar";
      var tabstrip = document.createElement("div");
      tabstrip.className = "ws-tabstrip";
      var tabsEl = document.createElement("div");
      tabsEl.className = "ws-tabs";
      tabsEl.setAttribute("role", "tablist");

      region.views.forEach(function (vid) {
        var v = layout.views[vid];
        if (!v) return;
        var meta = _getViewCatalogMeta(v.type);
        var isSel = vid === region.active;
        var canClose = totalViews > 1;

        var tab = document.createElement("div");
        tab.className = "ws-tab" + (isSel ? " active" : "") + (canClose ? " closable" : "");
        tab.setAttribute("data-ws-view", vid);
        tab.setAttribute("draggable", "true");

        var btn = document.createElement("button");
        btn.className = "ws-tab-btn";
        btn.type = "button";
        btn.setAttribute("role", "tab");
        btn.setAttribute("aria-selected", isSel ? "true" : "false");
        btn.title = _getViewTabTitle(v) + "（可拖拽至其他窗格或边缘分屏）";
        btn.innerHTML = ico(meta.icon, "sm") + '<span class="ws-tab-label">' + escHtml(_getViewTabTitle(v)) + "</span>";
        btn.addEventListener("click", function () {
          _wsFocusedGroupId = region.id;
          if (v.type === "figure" && v.props && v.props.figureId && state.crystals[v.props.figureId]) {
            state.activeFigId = v.props.figureId;
          }
          _commitWorkspaceLayout(GlossLayout.selectTab(state.workspaceLayout, region.id, vid), { skipHistory: true });
        });
        btn.addEventListener("auxclick", function (ev) {
          if (ev.button === 1 && canClose) {
            ev.preventDefault();
            var cRes = GlossLayout.closeView(state.workspaceLayout, vid);
            if (cRes.closed) _commitWorkspaceLayout(cRes.layout, { closedInfo: cRes.closed });
          }
        });
        tab.appendChild(btn);

        if (canClose && isSel) {
          var clsBtn = document.createElement("button");
          clsBtn.className = "ws-tab-close";
          clsBtn.type = "button";
          clsBtn.title = "关闭此视图（可撤销）";
          clsBtn.innerHTML = ico("close", "sm");
          clsBtn.addEventListener("click", function (ev) {
            ev.stopPropagation();
            var cRes = GlossLayout.closeView(state.workspaceLayout, vid);
            if (cRes.closed) _commitWorkspaceLayout(cRes.layout, { closedInfo: cRes.closed });
          });
          tab.appendChild(clsBtn);
        }

        // Drag start / end / drop-before-tab
        tab.addEventListener("dragstart", function (ev) {
          if (ev.dataTransfer) {
            ev.dataTransfer.effectAllowed = "move";
            ev.dataTransfer.setData("text/plain", vid);
          }
          startTabDrag(vid, region.id, tab);
        });
        tab.addEventListener("dragend", function () { endTabDrag(); });
        tab.addEventListener("dragover", function (ev) {
          if (!_wsDragState) return;
          ev.preventDefault();
          tab.classList.add("drop-before");
        });
        tab.addEventListener("dragleave", function () { tab.classList.remove("drop-before"); });
        tab.addEventListener("drop", function (ev) {
          if (!_wsDragState) return;
          ev.preventDefault();
          ev.stopPropagation();
          var draggedId = _wsDragState.viewId;
          endTabDrag();
          _commitWorkspaceLayout(GlossLayout.moveView(state.workspaceLayout, draggedId, { group: region.id, zone: "tab", before: vid }));
        });

        tabsEl.appendChild(tab);
      });

      // "+" add view primitive into this tab group
      var addBtn = document.createElement("button");
      addBtn.className = "ws-tab-add";
      addBtn.type = "button";
      addBtn.title = "向此窗格添加基础元素（图表 / 关系图 / 数据表 / 源码等）";
      addBtn.innerHTML = ico("plus", "sm");
      addBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        _openWsFloatingMenu(addBtn, function (menuEl, closeFn) {
          _populateAddElementMenu(menuEl, closeFn, function (spec) {
            var res = GlossLayout.addViewToGroup(state.workspaceLayout, region.id, spec, null, { primaryFigureId: state.activeFigId || state.figureOrder[0] });
            _commitWorkspaceLayout(res.layout);
          });
        });
      });

      var fillEl = document.createElement("div");
      fillEl.className = "ws-tabs-fill";
      fillEl.title = "双击最大化/还原此窗格";
      fillEl.addEventListener("dblclick", function () {
        if (allGroups.length > 1 || isMax) {
          _commitWorkspaceLayout(GlossLayout.toggleMaximize(state.workspaceLayout, region.id), { skipHistory: true });
        }
      });

      // Drop onto empty tabstrip -> append at end of this group
      tabstrip.addEventListener("dragover", function (ev) {
        if (!_wsDragState) return;
        ev.preventDefault();
        tabstrip.classList.add("drop-end");
      });
      tabstrip.addEventListener("dragleave", function () { tabstrip.classList.remove("drop-end"); });
      tabstrip.addEventListener("drop", function (ev) {
        if (!_wsDragState) return;
        ev.preventDefault();
        ev.stopPropagation();
        var draggedId = _wsDragState.viewId;
        endTabDrag();
        _commitWorkspaceLayout(GlossLayout.moveView(state.workspaceLayout, draggedId, { group: region.id, zone: "tab", before: null }));
      });

      tabstrip.appendChild(tabsEl);
      tabstrip.appendChild(addBtn);
      tabstrip.appendChild(fillEl);
      tabbar.appendChild(tabstrip);

      // Right-anchored pane actions: Split Right, Split Down, Maximize
      var paneActs = document.createElement("div");
      paneActs.className = "ws-pane-actions";

      var btnSplitR = document.createElement("button");
      btnSplitR.className = "ws-pane-btn";
      btnSplitR.type = "button";
      btnSplitR.title = "向右分屏并添加元素";
      btnSplitR.innerHTML = ico("splitH", "sm");
      btnSplitR.addEventListener("click", function (ev) {
        ev.stopPropagation();
        _openWsFloatingMenu(btnSplitR, function (menuEl, closeFn) {
          _populateAddElementMenu(menuEl, closeFn, function (spec) {
            var res = GlossLayout.splitGroupWithView(state.workspaceLayout, region.id, "right", spec, 0.45, { primaryFigureId: state.activeFigId || state.figureOrder[0] });
            _commitWorkspaceLayout(res.layout);
          });
        });
      });

      var btnSplitD = document.createElement("button");
      btnSplitD.className = "ws-pane-btn";
      btnSplitD.type = "button";
      btnSplitD.title = "向下分屏并添加元素";
      btnSplitD.innerHTML = ico("splitV", "sm");
      btnSplitD.addEventListener("click", function (ev) {
        ev.stopPropagation();
        _openWsFloatingMenu(btnSplitD, function (menuEl, closeFn) {
          _populateAddElementMenu(menuEl, closeFn, function (spec) {
            var res = GlossLayout.splitGroupWithView(state.workspaceLayout, region.id, "bottom", spec, 0.42, { primaryFigureId: state.activeFigId || state.figureOrder[0] });
            _commitWorkspaceLayout(res.layout);
          });
        });
      });

      paneActs.appendChild(btnSplitR);
      paneActs.appendChild(btnSplitD);

      if (allGroups.length > 1 || isMax) {
        var btnMax = document.createElement("button");
        btnMax.className = "ws-pane-btn" + (isMax ? " active" : "");
        btnMax.type = "button";
        btnMax.title = isMax ? "还原多窗格分屏" : "最大化此窗格";
        btnMax.innerHTML = ico(isMax ? "minimize" : "maximize", "sm");
        btnMax.addEventListener("click", function (ev) {
          ev.stopPropagation();
          _commitWorkspaceLayout(GlossLayout.toggleMaximize(state.workspaceLayout, region.id), { skipHistory: true });
        });
        paneActs.appendChild(btnMax);
      }
      tabbar.appendChild(paneActs);
      grpEl.appendChild(tabbar);

      // Single-row contextual view toolbar (auto-hidden via CSS `:empty` when unused)
      var toolbarEl = document.createElement("div");
      toolbarEl.className = "ws-pane-toolbar";
      grpEl.appendChild(toolbarEl);

      // Body + 5-zone drop overlay
      var bodyWrap = document.createElement("div");
      bodyWrap.className = "ws-body";
      var viewContent = document.createElement("div");
      viewContent.className = "ws-view-content";
      bodyWrap.appendChild(viewContent);

      var dropLayer = document.createElement("div");
      dropLayer.className = "ws-drop-layer";
      dropLayer.innerHTML = '<div class="ws-drop-preview"></div>';
      function computeDropZone(ev) {
        var r = dropLayer.getBoundingClientRect();
        var fx = (ev.clientX - r.left) / Math.max(1, r.width);
        var fy = (ev.clientY - r.top) / Math.max(1, r.height);
        if (fx < 0.25) return "left";
        if (fx > 0.75) return "right";
        if (fy < 0.25) return "top";
        if (fy > 0.75) return "bottom";
        return "center";
      }
      dropLayer.addEventListener("dragover", function (ev) {
        if (!_wsDragState) return;
        ev.preventDefault();
        dropLayer.setAttribute("data-zone", computeDropZone(ev));
      });
      dropLayer.addEventListener("dragleave", function () {
        dropLayer.removeAttribute("data-zone");
      });
      dropLayer.addEventListener("drop", function (ev) {
        if (!_wsDragState) return;
        ev.preventDefault();
        ev.stopPropagation();
        var draggedId = _wsDragState.viewId;
        var zone = computeDropZone(ev);
        endTabDrag();
        _commitWorkspaceLayout(GlossLayout.moveView(state.workspaceLayout, draggedId, { group: region.id, zone: zone }));
      });
      bodyWrap.appendChild(dropLayer);
      grpEl.appendChild(bodyWrap);

      // Mount active view primitive into this group
      var activeView = layout.views[region.active] || layout.views[region.views[0]];
      _renderViewIntoPane(activeView, region.id, toolbarEl, viewContent);
      return grpEl;
    }

    // Render either the maximized group alone or the full split tree
    var renderTarget = layout.root;
    if (layout.maximizedGroupId) {
      var maxGrp = GlossLayout.findRegionById(layout.root, layout.maximizedGroupId);
      if (maxGrp) renderTarget = maxGrp;
    }
    stageEl.appendChild(renderRegionNode(renderTarget));

    // Page-edge drop strips (dock any dragged tab along outer left/right/top/bottom edge)
    var edgesWrap = document.createElement("div");
    edgesWrap.className = "ws-page-edges";
    ["left", "right", "top", "bottom"].forEach(function (side) {
      var eStrip = document.createElement("div");
      eStrip.className = "ws-page-edge";
      eStrip.setAttribute("data-side", side);
      eStrip.addEventListener("dragover", function (ev) {
        if (!_wsDragState) return;
        ev.preventDefault();
        eStrip.classList.add("is-over");
      });
      eStrip.addEventListener("dragleave", function () { eStrip.classList.remove("is-over"); });
      eStrip.addEventListener("drop", function (ev) {
        if (!_wsDragState) return;
        ev.preventDefault();
        ev.stopPropagation();
        var draggedId = _wsDragState.viewId;
        endTabDrag();
        _commitWorkspaceLayout(GlossLayout.moveView(state.workspaceLayout, draggedId, { edge: side }));
      });
      edgesWrap.appendChild(eStrip);
    });
    stageEl.appendChild(edgesWrap);

    // Closed-view Undo Toast (Rho `.shell-closed`)
    if (_wsLastClosed && _wsLastClosed.view) {
      var cToast = document.createElement("div");
      cToast.className = "ws-closed-toast";
      cToast.innerHTML =
        '<span>已关闭「' + escHtml(_getViewTabTitle(_wsLastClosed.view)) + '」</span>' +
        '<button type="button" data-ws-undo-close="1">撤销</button>';
      cToast.querySelector("[data-ws-undo-close]").addEventListener("click", function () {
        var snap = _wsLastClosed && _wsLastClosed.prevLayout;
        _wsLastClosed = null;
        if (snap) _commitWorkspaceLayout(snap, { skipHistory: true });
      });
      stageEl.appendChild(cToast);
      clearTimeout(_wsClosedToastTimer);
      _wsClosedToastTimer = setTimeout(function () {
        if (cToast && cToast.parentNode) cToast.remove();
        _wsLastClosed = null;
      }, 6500);
    }

    wsRoot.appendChild(stageEl);
    hostEl.appendChild(wsRoot);

    // Wire top grammar bar actions
    var algInp = gBar.querySelector("#inp-ws-algebra");
    function applyAlgebraFromInput() {
      if (!algInp) return;
      var expr = algInp.value.trim();
      var parsed = GlossLayout.parseAlgebra(expr);
      if (!parsed.ok) {
        showToast("布局语法有误：" + parsed.error);
        return;
      }
      var compiled = GlossLayout.compileAlgebra(parsed.ast, {
        primaryFigureId: state.activeFigId || state.figureOrder[0],
        figureOrder: state.figureOrder,
      });
      if (compiled) {
        _commitWorkspaceLayout(compiled);
        showToast("已按布局语法重排工作台");
      }
    }
    var btnApply = gBar.querySelector("#btn-ws-apply-alg");
    if (btnApply) btnApply.addEventListener("click", applyAlgebraFromInput);
    if (algInp) {
      algInp.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") { ev.preventDefault(); applyAlgebraFromInput(); }
      });
    }

    var btnCopyAlg = gBar.querySelector("#btn-ws-copy-alg");
    if (btnCopyAlg) {
      btnCopyAlg.addEventListener("click", function () {
        var expr = GlossLayout.serializeAlgebra(state.workspaceLayout);
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(expr).then(function () { showToast("已复制布局语法：" + expr); });
        } else {
          showToast(expr);
        }
      });
    }

    var btnAddGlob = gBar.querySelector("#btn-ws-add-global");
    if (btnAddGlob) {
      btnAddGlob.addEventListener("click", function () {
        var tg = _wsFocusedGroupId || (allGroups[0] && allGroups[0].id);
        _openWsFloatingMenu(btnAddGlob, function (menuEl, closeFn) {
          _populateAddElementMenu(menuEl, closeFn, function (spec) {
            var res = GlossLayout.addViewToGroup(state.workspaceLayout, tg, spec, null, { primaryFigureId: state.activeFigId || state.figureOrder[0] });
            _commitWorkspaceLayout(res.layout);
          });
        });
      });
    }

    var btnUndo = gBar.querySelector("#btn-ws-undo");
    if (btnUndo) btnUndo.addEventListener("click", workspaceUndoLayout);

    var btnRecipes = gBar.querySelector("#btn-ws-recipes");
    if (btnRecipes) {
      btnRecipes.addEventListener("click", function () {
        var hasMulti = state.figureOrder.length >= 2;
        var hasEp = state.figureOrder.some(function (fid) {
          var ws = (state.crystals[fid] && state.crystals[fid].workspace) || {};
          return (ws.hypotheses && ws.hypotheses.length) || (ws.evidence && ws.evidence.length);
        });
        var recipes = [
          { id: "workbench",     title: "主图 + 右侧多标签检视",     sub: "figure | [inspector, table, comments, epistemic]" },
          { id: "table-split",   title: "主图 + 底部原始数据表",     sub: "figure / [table, inspector, source]" },
        ];
        if (hasMulti) {
          recipes.push({ id: "graph-studio", title: "关系图 + 主图联动工作台", sub: "graph | [figure, inspector, table]" });
          recipes.push({ id: "compare",      title: "双图并排对比 + 底部检视", sub: "(fig1 | fig2) / [inspector, table, graph]" });
          recipes.push({ id: "plate-studio", title: "多图组版 + 活体图注侧栏", sub: "((f1 | f2) / (f3 | f4)) | [legend, epistemic]" });
        }
        recipes.push({ id: "story-studio", title: "叙事导览 + 联动主图", sub: "story | figure" });

        _openWsFloatingMenu(btnRecipes, function (menuEl, closeFn) {
          menuEl.innerHTML = '<div class="ws-menu-sec">起始排布方案（加载后可任意拖拽分屏与增删）</div>' +
            recipes.map(function (r) {
              return '<button class="ws-menu-item" data-ws-recipe="' + r.id + '" type="button">' +
                ico("layers", "sm") +
                '<span class="ws-menu-item-main"><span class="ws-menu-item-title">' + escHtml(r.title) + '</span><span class="ws-menu-item-sub mono">' + escHtml(r.sub) + "</span></span>" +
              "</button>";
            }).join("");
          menuEl.querySelectorAll("[data-ws-recipe]").forEach(function (b) {
            b.addEventListener("click", function () {
              var rid = b.getAttribute("data-ws-recipe");
              closeFn();
              var next = GlossLayout.buildPreset(rid, {
                figureOrder: state.figureOrder,
                activeFigId: state.activeFigId || state.figureOrder[0],
                hasEpistemic: hasEp,
              });
              if (next) _commitWorkspaceLayout(next);
            });
          });
        });
      });
    }
  }

  GlossPluginHost.registerSurface("workspace", {
    id: "workspace",
    label: "自由画布",
    render: renderComposableWorkspace,
    refreshHighlights: refreshWorkspaceViewsOnSelection,
  });
