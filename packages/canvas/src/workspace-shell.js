  /* ===== COMPOSABLE SPLIT + TABS WORKSPACE SHELL & ATOMIC VIEW PRIMITIVES =====
   * Replaces monolithic cookie-cutter page templates with Rho-style orthogonal
   * basic tools, reusable view primitives, and a live Split + Tabs layout tree.
   */

  var _wsSvgMounts = {};       // { viewId: { figId, svg, boardEl } }
  var _wsPaneRefreshers = [];  // [{ viewId, type, refreshSelection }]
  var _wsResizeObservers = []; // disconnected on workspace re-render to avoid observer leaks
  var _wsTableControllers = []; // destroyed on workspace re-render to avoid AG Grid / observer leaks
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
    { type: "diff",      label: "版本差异",   sub: "新旧图实体变动与修订", icon: "gitBranch" },
    { type: "graph",     label: "跨图关系图", sub: "追踪集合、成员和来源图", icon: "gitBranch" },
    { type: "table",     label: "原始数据表", sub: "全文检索与反向定位",   icon: "table" },
    { type: "inspector", label: "数据检视",   sub: "选中真相、阈值与对比", icon: "sliders" },
    { type: "epistemic", label: "核验与假说", sub: "核验结果、证据来源和研究决定", icon: "shield" },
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
        var figShort = (typeof GlossHumanizer !== "undefined")
          ? GlossHumanizer.humanizeFigureRef(tc.figure_id, { short: true })
          : tc.figure_id;
        return tblPart + " · " + figShort;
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
      state.workspaceUndo = state.workspaceUndo.concat([state.workspaceLayout]).slice(-25);
      state.workspaceRedo = [];
    }
    state.workspaceLayout = nextLayout;
    if (opts.closedInfo) {
      _wsLastClosed = opts.closedInfo;
    } else if (!opts.keepClosedToast) {
      _wsLastClosed = null;
    }
    if (state.activeSurface === "workspace") {
      renderActiveSurface();
      renderTopbar();
    }
  }

  function stepWorkspaceHistory(from, to) {
    if (!from.length) return;
    to.push(state.workspaceLayout);
    _commitWorkspaceLayout(from.pop(), { skipHistory: true });
  }

  function workspaceUndoLayout() { stepWorkspaceHistory(state.workspaceUndo, state.workspaceRedo); }
  function workspaceRedoLayout() { stepWorkspaceHistory(state.workspaceRedo, state.workspaceUndo); }

  // Only persist layout grammar on explicit request. Data, searches, selected
  // entities and comment text stay out of browser preferences.
  function savedLayoutKey() { return "gloss.layout.v1." + JSON.stringify(state.figureOrder); }

  function workspaceNavigateFigure(figId) {
    if (!state.crystals[figId] || typeof GlossLayout === "undefined") return;
    var lay = ensureWorkspaceLayout();
    var groups = GlossLayout.listGroups(lay.root, []);
    var group = groups.find(function (g) { return g.id === _wsFocusedGroupId; }) || groups[0];
    var result;
    groups.some(function (g) {
      var id = g.views.find(function (vid) {
        var view = lay.views[vid];
        return view.type === "figure" && view.props.figureId === figId;
      });
      if (!id) return false;
      group = g;
      result = GlossLayout.selectTab(lay, g.id, id);
      return true;
    });
    if (!group) return;
    var next = result || GlossLayout.addViewToGroup(lay, group.id, { type: "figure", figureId: figId }).layout;
    if (next.maximizedGroupId) next = Object.assign({}, next, { maximizedGroupId: group.id });
    _wsFocusedGroupId = group.id;
    _commitWorkspaceLayout(next, { skipHistory: Boolean(result) });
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
          workspaceNavigateFigure(figId);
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
    _wsFocusedGroupId = res.groupId;
    _commitWorkspaceLayout(res.layout);
  }

  function workspaceOpenCompare(figA, figB, highlightEntities) {
    var list = [];
    if (figA && state.crystals[figA]) list.push(figA);
    if (figB && state.crystals[figB] && list.indexOf(figB) < 0) list.push(figB);
    if (!list.length) return;
    activateFigureContext(list[0]);
    _wsFocusedGroupId = null;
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

    // A restored pane can point at a lazily loaded, non-primary figure.
    if (crys._sceneLoaded === false && typeof GlossDataAdapter !== "undefined") {
      var waiting = document.createElement("div");
      waiting.className = "muted-empty";
      waiting.textContent = "正在载入原图…";
      bodyEl.appendChild(waiting);
      GlossDataAdapter.ensureFigureLoaded(crys.figure_id).then(function (loaded) {
        if (!waiting.isConnected) return;
        if (!loaded || loaded._sceneLoaded === false || loaded !== _resolveViewCrystal(view)) {
          waiting.textContent = "原图载入失败，请重新打开该图。";
          return;
        }
        waiting.remove();
        _renderFigurePrimitive(view, groupId, toolbarEl, bodyEl);
      });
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

    var versions = viewIds.length
      ? '<select class="input ws-versions" aria-label="切换排版版本">' +
        ["__original__"].concat(viewIds).map(function (vid) {
          return '<option value="' + escHtml(vid) + '"' + (vid === activeVid ? " selected" : "") + ">" + escHtml(humanizeViewName(vid)) + "</option>";
        }).join("") + "</select>"
      : "";

    var hasDrops = GlossTrust.markers(crys).length > 0;
    toolbarEl.innerHTML =
      '<div class="ws-tb-lead">' + figSelectHtml + versions + "</div>" +
      '<div class="ws-tb-trail">' +
        '<button class="btn sm' + (state.commentTool ? " active" : "") + '" data-ws-tool="comment" type="button" title="点击图面插图钉批注">' + ico("comment", "sm") + "批注</button>" +
        '<button class="btn sm' + (state.brushTool ? " active" : "") + '" data-ws-tool="brush" type="button" title="拖拽框选数据点">' + ico("boxSelect", "sm") + "框选</button>" +
        '<button class="btn sm' + (state.calloutTool ? " active" : "") + '" data-ws-tool="callout" type="button" title="点击数据点添加引线">' + ico("pin", "sm") + "引线</button>" +
        (hasDrops ? '<button class="btn sm' + (state.showOobXray && state.activeFigId === crys.figure_id ? " active" : "") + '" data-ws-tool="xray" data-xray-fig="' + escHtml(crys.figure_id) + '" type="button" title="在图边标出越界点">' + ico("eye", "sm") + "越界点</button>" : "") +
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
    var _lastPaneW = 0, _lastPaneH = 0, _paneFitRaf = 0;
    function fitSvgToPane(force) {
      if (!svg) return;
      var sw = Math.max(120, stage.clientWidth - 28);
      var sh = Math.max(120, stage.clientHeight - 28);
      if (!force && sw === _lastPaneW && sh === _lastPaneH) return;
      _lastPaneW = sw;
      _lastPaneH = sh;
      var aspect = (crys.widthPt || 600) / Math.max(1, crys.heightPt || 420);
      var w = sw, h = sw / aspect;
      if (h > sh) { h = sh; w = sh * aspect; }
      board.style.width = Math.max(140, Math.round(w)) + "px";
      board.style.height = Math.max(110, Math.round(h)) + "px";
      svg.style.width = "100%";
      svg.style.height = "100%";
      svg.__glossInvCtmTs = 0;
    }
    function schedulePaneFit() {
      if (_paneFitRaf) return;
      if (typeof requestAnimationFrame === "function") {
        _paneFitRaf = requestAnimationFrame(function () { _paneFitRaf = 0; fitSvgToPane(false); });
      } else {
        fitSvgToPane(false);
      }
    }
    function applyLocalTransform() {
      board.style.transform = "translate(" + localPanX.toFixed(1) + "px," + localPanY.toFixed(1) + "px) scale(" + localZoom.toFixed(3) + ")";
      if (svg) svg.__glossInvCtmTs = 0;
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
      if (typeof GlossDenseScatter !== "undefined") GlossDenseScatter.accelerateSvg(crys, svg);
      renderSvgOverlays(crys, svg);
      wireBoardInteractions(crys, board, svg);
      if (typeof GlossOnboarding !== "undefined") {
        GlossOnboarding.wireInteractiveLegend(crys, svg);
        GlossOnboarding.renderCanvasHintBar(bodyEl, crys, { svg: svg, compact: true, prepend: true, surface: "workspace" });
      }
      requestAnimationFrame(function () { fitSvgToPane(true); applyLocalTransform(); });
      if (typeof ResizeObserver !== "undefined") {
        var ro = new ResizeObserver(schedulePaneFit);
        ro.observe(stage);
        _wsResizeObservers.push(ro);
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
      if (activateFigureContext(crys.figure_id)) renderTopbar();
      if ((state.spacePressed || localZoom > 1.02) && !state.brushTool && !state.commentTool) {
        var sx = ev.clientX, sy = ev.clientY, ox = localPanX, oy = localPanY, panRaf = 0;
        function onM(mv) {
          localPanX = ox + (mv.clientX - sx);
          localPanY = oy + (mv.clientY - sy);
          if (!panRaf && typeof requestAnimationFrame === "function") {
            panRaf = requestAnimationFrame(function () { panRaf = 0; applyLocalTransform(); });
          } else if (typeof requestAnimationFrame !== "function") {
            applyLocalTransform();
          }
        }
        function onU() {
          if (panRaf && typeof cancelAnimationFrame === "function") { cancelAnimationFrame(panRaf); panRaf = 0; }
          applyLocalTransform();
          window.removeEventListener("mousemove", onM);
          window.removeEventListener("mouseup", onU);
        }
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
        activateFigureContext(nextFid);
        _commitWorkspaceLayout(GlossLayout.setViewProps(state.workspaceLayout, view.id, { figureId: nextFid }));
      });
    }
    var version = toolbarEl.querySelector(".ws-versions");
    if (version) version.onchange = function () {
      crys.editDoc.activeViewId = version.value;
      activateFigureContext(crys.figure_id);
      scheduleSaveCanvasEdits(crys);
      renderActiveSurface();
    };
    toolbarEl.querySelectorAll("[data-ws-tool]").forEach(function (tb) {
      tb.addEventListener("click", function () {
        var tk = tb.getAttribute("data-ws-tool");
        if (tk === "comment") { state.commentTool = !state.commentTool; state.brushTool = false; state.calloutTool = false; }
        else if (tk === "brush") { state.brushTool = !state.brushTool; state.commentTool = false; state.calloutTool = false; }
        else if (tk === "callout") { state.calloutTool = !state.calloutTool; state.commentTool = false; state.brushTool = false; }
        else if (tk === "xray") {
          if (activateFigureContext(crys.figure_id)) renderTopbar();
          state.showOobXray = !state.showOobXray;
        }
        updateStageToolButtons();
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
      refreshSelection: function (opts) {
        if (svg && svg.isConnected) renderSvgOverlays(crys, svg, opts);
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
        '<button class="btn sm" data-ws-tbl-cols="1" type="button" title="显示或隐藏坐标等绘图内部列">' + (showIntCols ? "隐藏坐标列" : "含坐标列") + "</button>" +
      "</div>";

    var wrap = document.createElement("div");
    wrap.className = "ws-table-wrap";
    wrap.style.padding = "6px";
    wrap.style.display = "flex";
    wrap.style.flexDirection = "column";
    bodyEl.appendChild(wrap);

    var tableCtrl = null;
    function mountGrid() {
      if (tableCtrl && typeof tableCtrl.destroy === "function") {
        try { tableCtrl.destroy(); } catch (e) {}
        tableCtrl = null;
      }
      if (typeof GlossDataGrid !== "undefined") {
        tableCtrl = GlossDataGrid.mountTableView(wrap, crys, curTid, {
          query: localQuery,
          showInternalCols: showIntCols,
          onQueryChange: function (q) {
            localQuery = q;
            if (state.workspaceLayout && state.workspaceLayout.views[view.id]) {
              state.workspaceLayout.views[view.id].props.query = localQuery;
            }
          },
        });
        _wsTableControllers.push(tableCtrl);
      } else {
        wrap.innerHTML = '<div class="muted-empty" style="margin:auto;">数据表组件未加载</div>';
      }
    }

    mountGrid();
    var colBtn = toolbarEl.querySelector("[data-ws-tbl-cols]");
    if (colBtn) {
      colBtn.addEventListener("click", function () {
        showIntCols = !showIntCols;
        colBtn.textContent = showIntCols ? "隐藏坐标列" : "含坐标列";
        if (state.workspaceLayout && state.workspaceLayout.views[view.id]) {
          state.workspaceLayout.views[view.id].props.showInternalCols = showIntCols;
        }
        mountGrid();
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
      refreshSelection: function () {
        if (tableCtrl && typeof tableCtrl.refreshSelection === "function") tableCtrl.refreshSelection();
      },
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

  function refreshWorkspaceLedgerPanes(domains) {
    _wsPaneRefreshers.forEach(function (pane) {
      if (pane.refreshLedger && domains.includes(pane.domain)) pane.refreshLedger();
    });
  }

  function watchLedgerPane(scroll, domain, paint) {
    _wsPaneRefreshers.push({domain:domain, refreshLedger:function () {
      if (!scroll.isConnected || scroll.contains(document.activeElement) ||
          Array.from(scroll.querySelectorAll("textarea")).some(function (n) { return n.value; })) return;
      var top = scroll.scrollTop;
      scroll.replaceChildren();
      paint();
      scroll.scrollTop = top;
    }});
    paint();
  }

  function _renderEpistemicPrimitive(view, groupId, toolbarEl, bodyEl) {
    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    bodyEl.appendChild(scroll);
    watchLedgerPane(scroll, "workspace", function () {
      var epiCard = gkBuildEpistemicBalanceCard(_resolveViewCrystal(view));
      if (epiCard) scroll.appendChild(epiCard);
      renderSpaceTab(scroll, !!epiCard);
    });
  }

  function _renderCommentsPrimitive(view, groupId, toolbarEl, bodyEl) {
    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    bodyEl.appendChild(scroll);
    watchLedgerPane(scroll, "comments", function () { renderCommentsTab(scroll); });
  }

  function _renderDiffPrimitive(view, groupId, toolbarEl, bodyEl) {
    var scroll = document.createElement("div");
    scroll.className = "ws-view-scroll";
    bodyEl.appendChild(scroll);
    renderDiffTab(scroll);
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
        '<div class="plate-legend-lbl"><span>活体图注（点击胶囊跨窗格同步聚光）</span></div>' +
        '<div class="plate-legend-text">' + gkRenderLivingLegendHtml(rawLeg) + "</div>" +
      "</div>" +
      '<div class="gk-card" data-ws-leg-focus="1" style="display:none;"></div>';
    bodyEl.appendChild(scroll);

    function refreshFocus(citationInfo) {
      var fBox = scroll.querySelector("[data-ws-leg-focus]");
      if (!fBox) return;
      if (citationInfo && (citationInfo.kind === "evidence" || citationInfo.kind === "hypothesis") && citationInfo.detail) {
        var d = citationInfo.detail;
        var stTxt = d.reverification_status ? ({ supports: "数据支持", refutes: "已排除/证伪", unmeasured: "暂未测量" }[d.reverification_status] || d.reverification_status) : "外部依据";
        fBox.style.display = "flex";
        fBox.innerHTML =
          '<div class="gk-card-hdr"><span class="gk-card-title">' + escHtml(citationInfo.id) + '</span><span class="chip ' + (d.reverification_status === "refutes" ? "bad" : "ok") + '" style="font-size:10px;">' + escHtml(stTxt) + "</span></div>" +
          '<div class="gk-card-body"><div style="font-size:12px;color:var(--text-sec);line-height:1.5;">' + GlossReferences.prose(d.statement || d.claim_summary || d.summary || d.claim) + "</div></div>";
        return;
      }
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
      fBox.style.display = "flex";
      fBox.innerHTML =
        '<div class="gk-card-hdr"><span class="gk-card-title">当前聚光实体 · ' + escHtml(ent) + '</span><button class="btn sm" data-ws-leg-clr="1" type="button">清除</button></div>' +
        '<div class="gk-card-body"><div style="font-size:12px;color:var(--text-sec);">命中分布：' + escHtml(hitFigs.join(" · ") || "仅选中") + "</div></div>";
      var clr = fBox.querySelector("[data-ws-leg-clr]");
      if (clr) clr.addEventListener("click", function () { clearSelection(); });
    }

    if (typeof gkWireLivingLegendInteractions === "function") {
      gkWireLivingLegendInteractions(scroll, function (info) {
        if (info && info.kind === "figure" && info.id && state.crystals[info.id]) {
          workspaceSplitOpenFigure(groupId, info.id, "left");
        }
        refreshFocus(info);
      });
    }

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
      var figLabels = (st.figures || []).map(function (fid) {
        return (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeFigureRef(fid, { short: true }) : fid;
      });
      card.innerHTML =
        '<div class="story-step-num">第 ' + (idx + 1) + " 步" + (figLabels.length ? (" · " + escHtml(figLabels.join("、"))) : "") + "</div>" +
        '<div class="story-step-title">' + escHtml(st.title || ("步骤 " + (idx + 1))) + "</div>" +
        '<div class="story-step-body">' + gkRenderLivingLegendHtml(st.summary || "") + "</div>";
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
        state.activeClade = null;
        state.hoveredClade = null;
        renderActiveSurface();
      });
      if (typeof gkWireLivingLegendInteractions === "function") gkWireLivingLegendInteractions(card);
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
    try {
      if (view.type === "figure") _renderFigurePrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "diff") _renderDiffPrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "graph") _renderGraphPrimitiveInPane(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "table") _renderTablePrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "inspector") _renderInspectorPrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "epistemic") _renderEpistemicPrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "comments") _renderCommentsPrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "source") _renderSourcePrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "legend") _renderLegendPrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "story") _renderStoryPrimitive(view, groupId, toolbarEl, bodyEl);
      else if (view.type === "artifact") _renderArtifactPrimitive(view, groupId, toolbarEl, bodyEl);
    } catch (err) {
      console.error("[GlossWorkspace] Failed rendering view pane:", view.type, err);
      bodyEl.innerHTML =
        '<div class="muted-empty" style="margin:auto;max-width:320px;line-height:1.5;">' +
          '该面板渲染时遇到异常（其他面板不受影响），可尝试切换快捷排布或关闭此页签。' +
        "</div>";
    }
  }

  /* Incremental selection sync across all mounted composable workspace panes
   * When `opts.hoverOnly` is true, ONLY refreshes figure SVG overlays (never wipes/rebuilds Inspector/Table DOM on L1 hover!). */
  function refreshWorkspaceViewsOnSelection(opts) {
    if (state.activeSurface !== "workspace") return;
    var hoverOnly = Boolean(opts && opts.hoverOnly);
    _wsPaneRefreshers.forEach(function (r) {
      if (hoverOnly && r && r.type !== "figure") return;
      try { if (r && r.refreshSelection) r.refreshSelection(opts); } catch (e) {}
    });
  }

  /* Build the categorized "+ Add Element" menu for any pane (or split action) */
  function _populateAddElementMenu(menuEl, closeFn, onChooseSpec) {
    var html = '<div class="ws-menu-sec">基础视图元素</div>';
    var baseTypes = ["diff", "graph", "table", "inspector", "epistemic", "comments", "source", "legend", "story"];
    baseTypes.forEach(function (t) {
      if ((t === "graph" || t === "diff") && state.figureOrder.length < 2) return;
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
        var engLbl = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeEngine(c && c.engine) : ((c && c.engine) || "gloss");
        var subLine = state.showTechFields ? ('<span class="ws-menu-item-sub mono">' + escHtml(fid) + "</span>") : ('<span class="ws-menu-item-sub">' + escHtml(engLbl) + "</span>");
        html += '<button class="ws-menu-item" data-add-fig="' + escHtml(fid) + '" type="button">' +
          ico("prism", "sm") +
          '<span class="ws-menu-item-main"><span class="ws-menu-item-title">' + escHtml(getShortObjectLabel(c, idx)) + "</span>" + subLine + "</span>" +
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
  function cleanupWorkspace() {
    _closeWsFloatingMenu();
    _wsResizeObservers.forEach(function (ro) { try { ro.disconnect(); } catch (e) {} });
    _wsResizeObservers = [];
    _wsTableControllers.forEach(function (ctrl) { if (ctrl && ctrl.destroy) { try { ctrl.destroy(); } catch (e) {} } });
    _wsTableControllers = [];
    _wsSvgMounts = {};
    _wsPaneRefreshers = [];
  }

  function renderComposableWorkspace(hostEl) {
    cleanupWorkspace();
    hostEl.innerHTML = "";

    var layout = ensureWorkspaceLayout();
    if (!layout || !layout.root) {
      hostEl.innerHTML = '<div class="muted-empty" style="margin:auto;">请先载入 .gloss 图表对象</div>';
      return;
    }

    var compact = window.innerWidth < 860;
    var allGroups = GlossLayout.listGroups(layout.root, []);
    var totalViews = 0;
    allGroups.forEach(function (g) { totalViews += g.views.length; });
    var focused = GlossLayout.findRegionById(layout.root, !compact && layout.maximizedGroupId || _wsFocusedGroupId);
    if (!focused || focused.kind !== "tabs") focused = allGroups[0];
    if (focused) {
      _wsFocusedGroupId = focused.id;
      var current = layout.views[focused.active];
      if (current && current.type === "figure") activateFigureContext(current.props.figureId);
    }

    var wsRoot = document.createElement("div");
    wsRoot.className = "ws-root";

    // 1. Clean Natural-Language Workspace Bar (Raw layout DSL tucked into `高级语法 ▾` popover!)
    var gBar = document.createElement("div");
    gBar.className = "ws-grammar-bar";
    gBar.innerHTML =
      '<div class="ws-preset-wrap">' +
        '<button class="btn sm" id="btn-ws-recipes" type="button" title="从常见起点快速排布，仍可任意拖拽拆改">' + ico("layers", "sm") + "快捷排布 ▾</button>" +
        '<button class="btn sm" id="btn-ws-add-global" type="button" title="向当前聚焦窗格添加任意面板（图表、宽表、关系图、批注等）">' + ico("plus", "sm") + "添加面板</button>" +
        '<button class="icon-btn" id="btn-ws-undo" type="button" title="撤销布局 (⌘ / Ctrl Z)" aria-label="撤销布局"' + (state.workspaceUndo.length ? "" : " disabled") + '>' + ico("undo", "sm") + '</button>' +
        '<button class="icon-btn" id="btn-ws-redo" type="button" title="重做布局 (⇧ ⌘ / Ctrl Z)" aria-label="重做布局"' + (state.workspaceRedo.length ? "" : " disabled") + '>' + ico("redo", "sm") + '</button>' +
      "</div>" +
      '<span class="ws-grammar-tip">拖动标签可分屏，拖动分隔线可调整比例</span>' +
      '<div class="ws-bar-right">' +
        '<button class="btn sm' + (state.showTechFields ? " active" : "") + '" id="btn-ws-tech-fields" type="button" title="切换显示易读中文列名或原始代码变量名">' + ico("table", "sm") + "<span>原始字段</span>" + "</button>" +
        '<button class="btn sm" id="btn-ws-adv-grammar" type="button" title="高级用户 / AI 布局表达式设置">' + ico("code", "sm") + "<span>高级语法 ▾</span></button>" +
      "</div>";
    wsRoot.appendChild(gBar);
    // Narrow screens present the same tree one group at a time. Resizing never
    // changes pane weights, active tabs or the undo/redo history.
    if (compact && allGroups.length > 1) {
      var groupNav = document.createElement("nav");
      groupNav.className = "ws-group-nav";
      groupNav.setAttribute("aria-label", "切换窗格");
      allGroups.forEach(function (group, index) {
        var pick = document.createElement("button");
        pick.type = "button";
        pick.className = "btn sm" + (focused === group ? " active" : "");
        pick.dataset.wsGroupPick = group.id;
        pick.setAttribute("aria-pressed", String(focused === group));
        pick.textContent = (index + 1) + " · " + _getViewTabTitle(layout.views[group.active]);
        pick.onclick = function () {
          _wsFocusedGroupId = group.id;
          renderActiveSurface();
          renderTopbar();
        };
        groupNav.appendChild(pick);
      });
      wsRoot.appendChild(groupNav);
    }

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
            divEl.title = "拖动或用方向键调整分屏比例";
            divEl.tabIndex = 0;
            divEl.setAttribute("aria-label", "调整分屏比例");
            divEl.setAttribute("aria-valuenow", String(Math.round(w * 100)));
            divEl.addEventListener("keydown", function (ev) {
              var keys = region.axis === "horizontal" ? ["ArrowLeft", "ArrowRight"] : ["ArrowUp", "ArrowDown"];
              var n = keys.indexOf(ev.key);
              if (n < 0) return;
              ev.preventDefault();
              var idxInStage = Array.from(wsRoot.querySelectorAll(".ws-divider")).indexOf(divEl);
              _commitWorkspaceLayout(GlossLayout.resizeSplit(layout, region.id, idx, n ? 0.04 : -0.04));
              var updated = hostEl.querySelectorAll(".ws-divider")[idxInStage];
              if (updated) updated.focus();
            });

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
                window.removeEventListener("pointercancel", onUp);
                if (latestLayout !== curLayout && state.workspaceLayout === curLayout) _commitWorkspaceLayout(latestLayout);
              }
              window.addEventListener("pointermove", onMove);
              window.addEventListener("pointerup", onUp);
              window.addEventListener("pointercancel", onUp);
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
      grpEl.addEventListener("pointerdown", function () {
        _wsFocusedGroupId = region.id;
        wsRoot.querySelectorAll(".ws-group.is-focused").forEach(function (x) { x.classList.remove("is-focused"); });
        grpEl.classList.add("is-focused");
        var view = layout.views[region.active];
        if (view && view.type === "figure" && activateFigureContext(view.props.figureId)) renderTopbar();
      }, true);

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
            activateFigureContext(v.props.figureId);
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
            if (res.groupId) _wsFocusedGroupId = res.groupId;
            _commitWorkspaceLayout(res.layout);
          });
        });
      });

      var fillEl = document.createElement("div");
      fillEl.className = "ws-tabs-fill";
      fillEl.title = "双击最大化/还原此窗格";
      fillEl.addEventListener("dblclick", function () {
        if (!compact && (allGroups.length > 1 || isMax)) {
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
            if (res.groupId) _wsFocusedGroupId = res.groupId;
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
            if (res.groupId) _wsFocusedGroupId = res.groupId;
            _commitWorkspaceLayout(res.layout);
          });
        });
      });

      paneActs.appendChild(btnSplitR);
      paneActs.appendChild(btnSplitD);

      if (!compact && (allGroups.length > 1 || isMax)) {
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
    var renderTarget = compact && focused ? focused : layout.root;
    if (!compact && layout.maximizedGroupId) {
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
        workspaceUndoLayout();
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
    if (groupNav) {
      var active = groupNav.querySelector(".active");
      if (active) groupNav.scrollLeft = active.offsetLeft - 12;
    }
    wsRoot.querySelectorAll(".ws-tabs").forEach(function (tabs) {
      var tab = tabs.querySelector(".active");
      if (tab && tabs.scrollWidth > tabs.clientWidth) tabs.scrollLeft = tab.offsetLeft - tabs.offsetLeft - 8;
    });

    // Wire top workspace bar actions
    var btnTech = gBar.querySelector("#btn-ws-tech-fields");
    if (btnTech) {
      btnTech.addEventListener("click", function () {
        state.showTechFields = !state.showTechFields;
        renderAll();
        showToast(state.showTechFields ? "已切换为开发者视角（显示原始代码字段名）" : "已切换为易读科学视角（中文指标名）");
      });
    }

    var btnAdv = gBar.querySelector("#btn-ws-adv-grammar");
    if (btnAdv) {
      btnAdv.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var existing = document.getElementById("ws-adv-grammar-pop");
        if (existing) { existing.remove(); return; }
        var curExpr = GlossLayout.serializeAlgebra(state.workspaceLayout);
        var pop = document.createElement("div");
        pop.id = "ws-adv-grammar-pop";
        pop.className = "ws-adv-popover";
        pop.innerHTML =
          '<div class="ws-adv-title"><span>高级布局语法（面向开发者 / AI 编排）</span><span style="font-weight:400;color:var(--text-muted);">| 左右分屏 · / 上下分屏 · [a,b] 页签</span></div>' +
          '<div class="ws-adv-row">' +
            '<input class="ws-expr-input" id="inp-ws-algebra" value="' + escHtml(curExpr) + '" spellcheck="false" autocomplete="off" />' +
            '<button class="btn sm accent" id="btn-ws-apply-alg" type="button">应用</button>' +
            '<button class="btn sm" id="btn-ws-copy-alg" type="button">' + ico("copy", "sm") + "复制</button>" +
          "</div>";
        document.body.appendChild(pop);
        var rect = btnAdv.getBoundingClientRect();
        var pw = Math.min(520, window.innerWidth - 16);
        pop.style.left = Math.max(8, Math.min(window.innerWidth - pw - 8, rect.right - pw)) + "px";
        pop.style.top = (rect.bottom + 6) + "px";

        var algInp = pop.querySelector("#inp-ws-algebra");
        function applyAlgebraFromInput() {
          if (!algInp) return;
          var expr = algInp.value.trim();
          var parsed = GlossLayout.parseAlgebra(expr);
          if (!parsed.ok) { showToast("布局语法有误：" + parsed.error); return; }
          var compiled = GlossLayout.compileAlgebra(parsed.ast, {
            primaryFigureId: state.activeFigId || state.figureOrder[0],
            figureOrder: state.figureOrder,
          });
          if (compiled) {
            pop.remove();
            _commitWorkspaceLayout(compiled);
            showToast("已按布局语法重排工作台");
          }
        }
        pop.querySelector("#btn-ws-apply-alg").addEventListener("click", applyAlgebraFromInput);
        algInp.addEventListener("keydown", function (ke) {
          if (ke.key === "Enter") { ke.preventDefault(); applyAlgebraFromInput(); }
          else if (ke.key === "Escape") pop.remove();
        });
        pop.querySelector("#btn-ws-copy-alg").addEventListener("click", function () {
          var expr = GlossLayout.serializeAlgebra(state.workspaceLayout);
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(expr).then(function () { showToast("已复制布局语法"); });
          } else {
            showToast(expr);
          }
        });
        setTimeout(function () {
          function onDocDown(de) {
            if (!pop.isConnected) { document.removeEventListener("mousedown", onDocDown, true); return; }
            if (!pop.contains(de.target) && de.target !== btnAdv && !btnAdv.contains(de.target)) {
              pop.remove();
              document.removeEventListener("mousedown", onDocDown, true);
            }
          }
          document.addEventListener("mousedown", onDocDown, true);
        }, 0);
      });
    }

    var btnAddGlob = gBar.querySelector("#btn-ws-add-global");
    if (btnAddGlob) {
      btnAddGlob.addEventListener("click", function () {
        var tg = _wsFocusedGroupId || (allGroups[0] && allGroups[0].id);
        _openWsFloatingMenu(btnAddGlob, function (menuEl, closeFn) {
          _populateAddElementMenu(menuEl, closeFn, function (spec) {
            var res = GlossLayout.addViewToGroup(state.workspaceLayout, tg, spec, null, { primaryFigureId: state.activeFigId || state.figureOrder[0] });
            if (res.groupId) _wsFocusedGroupId = res.groupId;
            _commitWorkspaceLayout(res.layout);
          });
        });
      });
    }

    gBar.querySelector("#btn-ws-redo").addEventListener("click", workspaceRedoLayout);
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
          { id: "workbench",     title: "主图 + 右侧多标签检视",     sub: "左看图、右查数/宽表/批注，适合日常探索" },
          { id: "table-split",   title: "主图 + 底部全宽数据表",     sub: "上方看图、下方展开冻结列大宽表，窄屏也清晰" },
        ];
        if (hasMulti) {
          recipes.push({ id: "graph-studio", title: "关系图 + 主图联动工作台", sub: "左看跨图演化脉络，右侧同步细看任意单图" });
          recipes.push({ id: "compare",      title: "双图并排对比 + 底部检视", sub: "并排对照前后版本或两张图，底部联动指标" });
          recipes.push({ id: "plate-studio", title: "多图组版 + 活体图注侧栏", sub: "论文组图排布 + 右侧可点击活体图注" });
        }
        recipes.push({ id: "story-studio", title: "叙事导览 + 联动主图", sub: "左侧分步讲解、右侧互动图表，适合组会汇报" });

        _openWsFloatingMenu(btnRecipes, function (menuEl, closeFn) {
          var saved = "";
          try { saved = localStorage.getItem(savedLayoutKey()); } catch (e) {}
          menuEl.innerHTML =
            '<button class="ws-menu-item" type="button" id="btn-ws-save">' + ico("layers", "sm") + '在此浏览器保存布局</button>' +
            (saved ? '<button class="ws-menu-item" type="button" id="btn-ws-restore">' + ico("undo", "sm") + '恢复已保存布局</button>' : "") +
            '<div class="ws-menu-sec">常用布局</div>' +
            recipes.map(function (r) {
              return '<button class="ws-menu-item" data-ws-recipe="' + r.id + '" type="button">' +
                ico("layers", "sm") +
                '<span class="ws-menu-item-main"><span class="ws-menu-item-title">' + escHtml(r.title) + '</span><span class="ws-menu-item-sub">' + escHtml(r.sub) + "</span></span>" +
              "</button>";
            }).join("");
          menuEl.querySelector("#btn-ws-save").onclick = function () {
            closeFn();
            var expr = GlossLayout.serializeAlgebra(state.workspaceLayout);
            if (!GlossLayout.parseAlgebra(expr).ok) { showToast("当前布局无法保存，请检查图表标识"); return; }
            try {
              localStorage.setItem(savedLayoutKey(), expr);
              showToast("布局已保存在此浏览器，可从快捷排布恢复");
            } catch (e) { showToast("保存布局失败，浏览器存储不可用"); }
          };
          if (saved) menuEl.querySelector("#btn-ws-restore").onclick = function () {
            closeFn();
            var restored = GlossLayout.compileAlgebra(saved, { figureOrder: state.figureOrder, primaryFigureId: state.activeFigId });
            if (restored) _commitWorkspaceLayout(restored);
            else showToast("无法读取已保存的布局");
          };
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
