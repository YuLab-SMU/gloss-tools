  /* ===== PLUGGABLE PRESENTATION SURFACES (`workbench` | `manuscript-plate` | `scrolly-story`) ===== */

  var _plateSvgMounts = {};  // { figId: svgEl }
  var _storySvgMounts = {};  // { figId: svgEl }

  /* Lightweight client-side patchwork layout parser (mirrors Python `parse_layout_algebra`) */
  function parseClientLayoutAst(expr, fallbackFigIds) {
    var s = String(expr || "").trim();
    if (!s) {
      var list = (fallbackFigIds || []).slice(0, 6);
      if (list.length <= 1) return { op: "leaf", figure: list[0] || "" };
      if (list.length <= 3) return { op: "row", children: list.map(function (f) { return { op: "leaf", figure: f }; }) };
      var mid = Math.ceil(list.length / 2);
      return {
        op: "col",
        children: [
          { op: "row", children: list.slice(0, mid).map(function (f) { return { op: "leaf", figure: f }; }) },
          { op: "row", children: list.slice(mid).map(function (f) { return { op: "leaf", figure: f }; }) },
        ],
      };
    }
    var toks = s.match(/\(|\)|\||\/|[A-Za-z0-9._-]+/g) || [];
    var idx = 0;
    function peek() { return idx < toks.length ? toks[idx] : null; }
    function parseCol() {
      var arr = [parseRow()];
      while (peek() === "/") { idx++; arr.push(parseRow()); }
      return arr.length === 1 ? arr[0] : { op: "col", children: arr };
    }
    function parseRow() {
      var arr = [parseAtom()];
      while (peek() === "|") { idx++; arr.push(parseAtom()); }
      return arr.length === 1 ? arr[0] : { op: "row", children: arr };
    }
    function parseAtom() {
      var t = peek();
      if (t === "(") { idx++; var inner = parseCol(); if (peek() === ")") idx++; return inner; }
      idx++;
      return { op: "leaf", figure: t || "" };
    }
    try { return parseCol(); } catch (e) { return { op: "leaf", figure: (fallbackFigIds && fallbackFigIds[0]) || "" }; }
  }

  function _mountInteractiveSurfacePanel(crys, letterBadge, svgRegistry, onAfterInteract) {
    var panel = document.createElement("div");
    panel.className = "plate-panel" + (crys.figure_id === state.activeFigId ? " active-panel" : "");
    panel.setAttribute("data-plate-fig", crys.figure_id);

    var viewIds = Object.keys(crys.views || {});
    var activeVid = crys.editDoc.activeViewId || "__original__";
    var viewHtml = viewIds.length
      ? '<div class="board-view-bar">' +
          '<button class="bv-chip' + (activeVid === "__original__" ? " active" : "") + '" data-pvid="__original__" type="button">原图</button>' +
          viewIds.slice(0, 2).map(function (vid) {
            return '<button class="bv-chip' + (activeVid === vid ? " active" : "") + '" data-pvid="' + escHtml(vid) + '" type="button">' + escHtml(humanizeViewName(vid)) + "</button>";
          }).join("") +
        "</div>"
      : "";

    panel.innerHTML =
      '<div class="plate-panel-hdr">' +
        '<div style="display:flex;align-items:center;gap:7px;min-width:0;">' +
          (letterBadge ? '<span class="plate-letter">' + escHtml(letterBadge) + "</span>" : "") +
          '<span class="plate-panel-name" title="' + escHtml(getLiveDisplayName(crys)) + '">' + escHtml(getLiveDisplayName(crys)) + "</span>" +
        "</div>" +
        '<div style="display:flex;align-items:center;gap:5px;flex-shrink:0;">' +
          viewHtml +
          '<button class="btn sm" data-p-open-wb="1" title="在工作台中打开此图精修或查明细" type="button">精修</button>' +
        "</div>" +
      "</div>" +
      '<div class="plate-svg-host"></div>';

    var host = panel.querySelector(".plate-svg-host");
    host.innerHTML = getActiveSvgMarkup(crys) || '<div class="muted-empty">无底图</div>';
    var svg = host.querySelector("svg");
    if (svg) {
      prepareSafeSvgViewport(crys, svg);
      svg.removeAttribute("width");
      svg.removeAttribute("height");
      svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
      svgRegistry[crys.figure_id] = svg;
      applyEditDocToSvg(crys, svg);
      renderSvgOverlays(crys, svg);
      wireBoardInteractions(crys, panel, svg);
    }

    panel.querySelectorAll("[data-pvid]").forEach(function (vb) {
      vb.addEventListener("click", function (ev) {
        ev.stopPropagation();
        crys.editDoc.activeViewId = vb.getAttribute("data-pvid");
        state.activeFigId = crys.figure_id;
        scheduleSaveCanvasEdits(crys);
        renderAll();
      });
    });
    var wbBtn = panel.querySelector("[data-p-open-wb]");
    if (wbBtn) {
      wbBtn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        state.activeFigId = crys.figure_id;
        state.stageFigIds = [crys.figure_id];
        setActiveSurface("workbench");
      });
    }
    panel.addEventListener("click", function () {
      state.activeFigId = crys.figure_id;
      if (onAfterInteract) onAfterInteract(crys.figure_id);
    });
    return panel;
  }

  /* Helper: refresh SVG dimming/highlighting across all panels mounted in Manuscript Plate or Scrolly Story */
  function renderPlateSurfaceHighlights() {
    Object.keys(_plateSvgMounts).forEach(function (fid) {
      var c = state.crystals[fid], svg = _plateSvgMounts[fid];
      if (c && svg && svg.isConnected) renderSvgOverlays(c, svg);
    });
    Object.keys(_storySvgMounts).forEach(function (fid) {
      var c = state.crystals[fid], svg = _storySvgMounts[fid];
      if (c && svg && svg.isConnected) renderSvgOverlays(c, svg);
    });
  }

  /* Build a clean fallback living legend when no explicit surface.legend is authored */
  function _synthesizeFallbackLegend() {
    var parts = [];
    state.figureOrder.slice(0, 6).forEach(function (fid, idx) {
      var c = state.crystals[fid];
      if (!c) return;
      parts.push("(" + String.fromCharCode(65 + idx) + ") " + getLiveDisplayName(c));
    });
    var base = "交互组图包含 " + parts.join("；") + "。点击任意数据点、树枝节点或下方图注中的实体胶囊，可在全组图同步聚光高亮并查看底层原始数值。";
    return base;
  }

  /* =========================================================================
   * SURFACE 2: `manuscript-plate` (Interactive Publication Figure Plate)
   * ========================================================================= */
  GlossPluginHost.registerSurface("manuscript-plate", {
    id: "manuscript-plate",
    label: "组图版",
    render: function (hostEl) {
      _plateSvgMounts = {};
      hostEl.innerHTML = "";
      var spec = getActiveLivingSpec();
      var surf = (spec && spec.surface) || {};
      var ast = (surf.layout_ast && surf.layout_ast.op) ? surf.layout_ast : parseClientLayoutAst(surf.layout, state.figureOrder);

      var wrap = document.createElement("div");
      wrap.className = "plate-wrap";

      var paper = document.createElement("article");
      paper.className = "plate-paper";

      var titleTxt = (spec && spec.title) || (getActiveCrystal() ? getLiveDisplayName(getActiveCrystal()) : "交互式科研组图");
      var nFigs = state.figureOrder.length;
      paper.innerHTML =
        '<div class="plate-hdr">' +
          '<div>' +
            '<div class="plate-title">' + escHtml(titleTxt) + "</div>" +
            '<div class="plate-sub">期刊交互组图模式 · 所有数据坐标物理锁定（零失真），悬停或点击图元/图注胶囊可跨面板同步溯源</div>' +
          "</div>" +
          '<div style="display:flex;gap:6px;align-items:center;">' +
            '<span class="chip ok" style="font-size:10.5px;">' + nFigs + " 张源图晶核</span>" +
            (state.selectedEntities.length ? '<button class="btn sm" id="btn-plate-clear" type="button">清除聚光 (' + state.selectedEntities.length + ")</button>" : "") +
          "</div>" +
        "</div>";

      var letterIdx = 0;
      function buildGridNode(node) {
        if (!node) return null;
        if (node.op === "leaf") {
          var c = state.crystals[node.figure];
          if (!c) return null;
          var letter = String.fromCharCode(65 + (letterIdx++ % 26));
          return _mountInteractiveSurfacePanel(c, letter, _plateSvgMounts, function () {
            paper.querySelectorAll(".plate-panel").forEach(function (el) {
              el.classList.toggle("active-panel", el.getAttribute("data-plate-fig") === state.activeFigId);
            });
            refreshPlateFocusBar();
          });
        }
        var box = document.createElement("div");
        box.className = node.op === "row" ? "plate-grid-row" : "plate-grid-col";
        (node.children || []).forEach(function (ch) {
          var childEl = buildGridNode(ch);
          if (childEl) box.appendChild(childEl);
        });
        return box;
      }

      var gridRoot = buildGridNode(ast);
      if (gridRoot) paper.appendChild(gridRoot);

      // If the living spec defines CutoffGate selections, surface <= 2 compact controls directly in Plate mode
      var specSels = (spec && spec.selections) || {};
      var cutIds = Object.keys(specSels).filter(function (sid) { return specSels[sid] && specSels[sid].trigger === "cutoff_gate"; }).slice(0, 2);
      if (cutIds.length) {
        var cutRow = document.createElement("div");
        cutRow.style.display = "grid";
        cutRow.style.gridTemplateColumns = "repeat(auto-fit, minmax(260px, 1fr))";
        cutRow.style.gap = "10px";
        cutIds.forEach(function (sid) {
          var s = specSels[sid];
          var curV = state.grammarCutoffValues[sid] !== undefined ? state.grammarCutoffValues[sid] : s.init;
          cutRow.appendChild(gkBuildCutoffControlCard(sid, s, curV, evaluateCutoffSelection(sid, s, curV)));
        });
        paper.appendChild(cutRow);
      }

      // Living Figure Legend with clickable @entity / @evidence / @hypothesis chips
      var rawLegend = (surf.legend && surf.legend.trim()) ? surf.legend : _synthesizeFallbackLegend();
      var legendBox = document.createElement("div");
      legendBox.className = "plate-legend-box";
      legendBox.innerHTML =
        '<div class="plate-legend-lbl">' +
          '<span>活体交互图注（Living Figure Legend）</span>' +
          '<span style="font-weight:400;text-transform:none;">悬停胶囊全组图聚光 · 点击锁定核验</span>' +
        "</div>" +
        '<div class="plate-legend-text" id="plate-legend-rich">' + gkRenderLivingLegendHtml(rawLegend) + "</div>" +
        '<div class="plate-focus-bar" id="plate-focus-bar" style="display:none;"></div>';
      paper.appendChild(legendBox);

      // Compact Epistemic Balance summary below legend when verified hypotheses exist
      var epiCard = gkBuildEpistemicBalanceCard(getActiveCrystal());
      if (epiCard) {
        paper.appendChild(epiCard);
      }

      wrap.appendChild(paper);
      hostEl.appendChild(wrap);
      GlossMotion.staggerEnter(paper, ".plate-panel", { maxItems: 6, stepSec: 0.04 });

      var clrBtn = paper.querySelector("#btn-plate-clear");
      if (clrBtn) clrBtn.addEventListener("click", function () { clearSelection(); renderActiveSurface(); });

      function refreshPlateFocusBar(citationInfo) {
        var fb = document.getElementById("plate-focus-bar");
        if (!fb) return;
        if (citationInfo && (citationInfo.kind === "evidence" || citationInfo.kind === "hypothesis") && citationInfo.detail) {
          var d = citationInfo.detail;
          var stTxt = d.reverification_status ? ({ supports: "数据支持", refutes: "已排除/证伪", unmeasured: "暂未测量" }[d.reverification_status] || d.reverification_status) : "外部依据";
          fb.style.display = "flex";
          fb.innerHTML =
            '<div><strong>' + escHtml(citationInfo.id) + '</strong> <span class="chip ' + (d.reverification_status === "refutes" ? "bad" : "ok") + '" style="font-size:10px;">' + escHtml(stTxt) + "</span> — " +
              escHtml(d.statement || d.summary || d.claim || "") +
              (d.source_uri ? ' <span class="mono" style="color:var(--text-muted);font-size:10.5px;">[' + escHtml(d.source_uri) + "]</span>" : "") +
            "</div>" +
            '<button class="btn sm" id="btn-fb-close" type="button">收起</button>';
          var bc = fb.querySelector("#btn-fb-close");
          if (bc) bc.addEventListener("click", function () { fb.style.display = "none"; });
          return;
        }
        if (state.selectedEntities.length) {
          var actC = getActiveCrystal();
          var sums = actC ? extractEntitySummaryFields(actC, state.selectedEntities.slice(0, 2)) : [];
          var detailStr = sums.length
            ? sums[0].pairs.slice(0, 4).map(function (p) { return p[0] + "=" + p[1]; }).join(" · ")
            : "已在全组图高亮定位";
          fb.style.display = "flex";
          fb.innerHTML =
            '<div><span class="chip active" style="margin-right:6px;">' + escHtml(state.selectedEntities.slice(0, 3).join(", ")) + "</span>" +
              '<span style="color:var(--text-sec);">' + escHtml(detailStr) + "</span></div>" +
            '<div style="display:flex;gap:6px;">' +
              '<button class="btn sm" id="btn-fb-inspect" type="button">在工作台看全表</button>' +
              '<button class="btn sm" id="btn-fb-clear" type="button">清除</button>' +
            "</div>";
          var bi = fb.querySelector("#btn-fb-inspect");
          if (bi) bi.addEventListener("click", function () { setActiveSurface("workbench"); state.dockOpen = true; state.dockTab = "inspect"; renderAll(); });
          var bcl = fb.querySelector("#btn-fb-clear");
          if (bcl) bcl.addEventListener("click", function () { clearSelection(); fb.style.display = "none"; renderPlateSurfaceHighlights(); });
        } else {
          fb.style.display = "none";
        }
      }

      gkWireLivingLegendInteractions(legendBox, function (info) {
        refreshPlateFocusBar(info);
        renderPlateSurfaceHighlights();
      });
      refreshPlateFocusBar();
    },
    refreshHighlights: renderPlateSurfaceHighlights,
  });

  /* =========================================================================
   * SURFACE 3: `scrolly-story` (Step-by-Step Narrative / Lab Meeting Deck)
   * ========================================================================= */
  function _getNarrativeSteps() {
    var spec = getActiveLivingSpec();
    var steps = (spec && spec.surface && Array.isArray(spec.surface.steps) && spec.surface.steps.length) ? spec.surface.steps : [];
    if (steps.length) return steps;
    // Auto-synthesize narrative steps from project figures & verified hypotheses!
    var auto = [];
    state.figureOrder.slice(0, 5).forEach(function (fid, idx) {
      var c = state.crystals[fid];
      if (!c) return;
      var hyps = (c.workspace && c.workspace.hypotheses) || [];
      var h0 = hyps[0];
      auto.push({
        step_id: "auto_step_" + (idx + 1),
        title: "图 " + (idx + 1) + " · " + getLiveDisplayName(c),
        summary: h0 ? (h0.statement || "查看关键样本与底层原始数值。") : "点击图元探索数据分布与跨图共享实体足迹。",
        figures: [fid],
        view_id: null,
        highlight_entities: (h0 && (h0.entities || (h0.anchors && h0.anchors.entity_ids))) || [],
      });
    });
    return auto;
  }

  GlossPluginHost.registerSurface("scrolly-story", {
    id: "scrolly-story",
    label: "叙事版",
    render: function (hostEl) {
      _storySvgMounts = {};
      hostEl.innerHTML = "";
      var steps = _getNarrativeSteps();
      if (!steps.length) {
        hostEl.innerHTML = '<div class="muted-empty" style="margin:auto;">当前暂无可展示的叙事步骤。</div>';
        return;
      }
      if (state.activeStoryStepIdx < 0 || state.activeStoryStepIdx >= steps.length) {
        state.activeStoryStepIdx = 0;
      }
      var curStep = steps[state.activeStoryStepIdx];

      var wrap = document.createElement("div");
      wrap.className = "story-wrap";

      var rail = document.createElement("aside");
      rail.className = "story-rail";
      rail.innerHTML =
        '<div class="story-rail-hdr">' +
          '<div><strong style="font-size:13px;">科学发现叙事步进</strong><div style="font-size:11px;color:var(--text-muted);">' + (state.activeStoryStepIdx + 1) + " / " + steps.length + " 步</div></div>" +
          '<div style="display:flex;gap:4px;">' +
            '<button class="btn sm" id="btn-st-prev" type="button"' + (state.activeStoryStepIdx === 0 ? " disabled" : "") + ">上一步</button>" +
            '<button class="btn sm accent" id="btn-st-next" type="button"' + (state.activeStoryStepIdx >= steps.length - 1 ? " disabled" : "") + ">下一步</button>" +
          "</div>" +
        "</div>" +
        '<div class="story-steps-scroll" id="story-steps-scroll"></div>';

      var scrollBox = rail.querySelector("#story-steps-scroll");
      steps.forEach(function (st, idx) {
        var card = document.createElement("div");
        card.className = "story-step" + (idx === state.activeStoryStepIdx ? " active" : "");
        card.innerHTML =
          '<div class="story-step-num">STEP ' + (idx + 1) + "</div>" +
          '<div class="story-step-title">' + escHtml(st.title || ("步骤 " + (idx + 1))) + "</div>" +
          '<div class="story-step-body">' + gkRenderLivingLegendHtml(st.summary || "") + "</div>" +
          ((st.highlight_entities && st.highlight_entities.length)
            ? '<div class="chip-row">' + st.highlight_entities.slice(0, 5).map(function (e) {
                return '<span class="chip active" style="font-size:10px;padding:1px 6px;">' + escHtml(e) + "</span>";
              }).join("") + "</div>"
            : "");
        card.addEventListener("click", function () {
          activateStoryStep(idx);
        });
        gkWireLivingLegendInteractions(card);
        scrollBox.appendChild(card);
      });

      var stagePane = document.createElement("section");
      stagePane.className = "story-stage-pane";

      // Step 0 Conceptual Overview Flow (PoV: The overview figure + Storytelling)
      var activeSpec = getActiveLivingSpec();
      var ovFlow = (activeSpec && activeSpec.surface && Array.isArray(activeSpec.surface.overview_flow) && activeSpec.surface.overview_flow.length)
        ? activeSpec.surface.overview_flow
        : state.figureOrder.slice(0, 6).map(function (fid, idx) {
            var c = state.crystals[fid];
            return { figure_id: fid, stage_label: "阶段 " + (idx + 1), title: c ? getLiveDisplayName(c) : fid };
          });
      if (ovFlow.length >= 2) {
        var ovBar = document.createElement("div");
        ovBar.className = "story-overview-flow";
        ovBar.innerHTML =
          '<span class="story-ov-tag">研究逻辑总览</span>' +
          '<div class="story-ov-nodes">' +
          ovFlow.map(function (node, nIdx) {
            var isCur = (curStep.figures || []).indexOf(node.figure_id) >= 0;
            var dispName = (node.figure_id && state.crystals[node.figure_id]) ? getLiveDisplayName(state.crystals[node.figure_id]) : (node.title || node.figure_id || "");
            return (nIdx > 0 ? '<span class="story-ov-arrow">→</span>' : "") +
              '<button class="story-ov-node' + (isCur ? " active" : "") + '" data-ov-fig="' + escHtml(node.figure_id || "") + '" type="button">' +
                '<span class="story-ov-stage">' + escHtml(node.stage_label || ("阶段 " + (nIdx + 1))) + "</span>" +
                '<span class="story-ov-title">' + escHtml(dispName) + "</span>" +
              "</button>";
          }).join("") +
          "</div>";
        ovBar.querySelectorAll("[data-ov-fig]").forEach(function (btn) {
          btn.addEventListener("click", function () {
            var tfid = btn.getAttribute("data-ov-fig");
            var hitIdx = steps.findIndex(function (s) { return (s.figures || []).indexOf(tfid) >= 0; });
            if (hitIdx >= 0) {
              activateStoryStep(hitIdx);
            } else if (tfid && state.crystals[tfid]) {
              state.activeFigId = tfid;
              renderAll();
            }
          });
        });
        stagePane.appendChild(ovBar);
      }

      var stageGrid = document.createElement("div");
      stageGrid.className = "story-stage-grid";

      var stepFigs = (curStep.figures || []).filter(function (fid) { return Boolean(state.crystals[fid]); });
      if (!stepFigs.length && state.activeFigId) stepFigs = [state.activeFigId];
      stepFigs.forEach(function (fid, i) {
        var c = state.crystals[fid];
        if (curStep.view_id && (curStep.view_id === "__original__" || (c.views && c.views[curStep.view_id]))) {
          c.editDoc.activeViewId = curStep.view_id;
        }
        stageGrid.appendChild(_mountInteractiveSurfacePanel(c, String.fromCharCode(65 + i), _storySvgMounts));
      });
      stagePane.appendChild(stageGrid);

      // Attach Epistemic Balance Card under stage if hypotheses exist
      var epiCard = gkBuildEpistemicBalanceCard(state.crystals[stepFigs[0]] || getActiveCrystal());
      if (epiCard) stagePane.appendChild(epiCard);

      wrap.appendChild(rail);
      wrap.appendChild(stagePane);
      hostEl.appendChild(wrap);

      var bPrev = rail.querySelector("#btn-st-prev");
      var bNext = rail.querySelector("#btn-st-next");
      if (bPrev) bPrev.addEventListener("click", function () { if (state.activeStoryStepIdx > 0) activateStoryStep(state.activeStoryStepIdx - 1); });
      if (bNext) bNext.addEventListener("click", function () { if (state.activeStoryStepIdx < steps.length - 1) activateStoryStep(state.activeStoryStepIdx + 1); });
    },
    refreshHighlights: renderPlateSurfaceHighlights,
  });

  var SURFACE_ORDER = ["workbench", "manuscript-plate", "scrolly-story", "figure-graph"];

  function activateStoryStep(idx) {
    var steps = _getNarrativeSteps();
    if (idx < 0 || idx >= steps.length) return;
    var prevIdx = state.activeStoryStepIdx;
    var dir = idx >= prevIdx ? 1 : -1;
    state.activeStoryStepIdx = idx;
    var st = steps[idx];
    if (st.figures && st.figures[0] && state.crystals[st.figures[0]]) {
      state.activeFigId = st.figures[0];
    }
    state.selectedEntities = (st.highlight_entities || []).slice();
    state.hoveredEntities = [];
    GlossMotion.runDirectionalTransition(dir, function () { renderAll(); }, function () {
      return document.querySelector(".story-stage-grid");
    });
  }

  function setActiveSurface(surfId) {
    if (surfId !== "workbench" && !GlossPluginHost.surfaces[surfId]) return;
    var prevIdx = SURFACE_ORDER.indexOf(state.activeSurface);
    var nextIdx = SURFACE_ORDER.indexOf(surfId);
    var dir = nextIdx >= prevIdx ? 1 : -1;
    state.activeSurface = surfId;
    state._surfaceUserSet = true;
    GlossMotion.runDirectionalTransition(dir, function () { renderAll(); }, function () {
      return surfId === "workbench" ? document.getElementById("container-shell") : document.getElementById("surface-host");
    });
  }

  function renderActiveSurface() {
    var wbShell = document.getElementById("container-shell");
    var surfHost = document.getElementById("surface-host");
    if (!wbShell || !surfHost) return;
    if (state.activeSurface === "workbench" || !GlossPluginHost.surfaces[state.activeSurface]) {
      document.body.setAttribute("data-surface", "workbench");
      wbShell.style.display = "flex";
      surfHost.classList.remove("active");
      surfHost.innerHTML = "";
      return;
    }
    document.body.setAttribute("data-surface", state.activeSurface);
    wbShell.style.display = "none";
    surfHost.classList.add("active");
    GlossPluginHost.surfaces[state.activeSurface].render(surfHost);
  }

  /* =========================================================================
   * SURFACE 4: `figure-graph` (Cross-Figure Semantic Graph & Integrity Topology)
   * Visualizes `semantic_graph` figure_relations, parent_capture_id lineage,
   * variable_bridges, sign_flip_alerts, and stale_hypotheses with 1-click dual-figure compare!
   * ========================================================================= */
  function _jumpToSideBySideCompare(figA, figB, highlightEntities) {
    var list = [];
    if (figA && state.crystals[figA]) list.push(figA);
    if (figB && state.crystals[figB] && list.indexOf(figB) < 0) list.push(figB);
    if (!list.length) return;
    state.activeFigId = list[0];
    state.stageFigIds = list;
    state.selectedEntities = (highlightEntities || []).filter(Boolean);
    state.hoveredEntities = [];
    state.dockOpen = true;
    state.dockTab = "inspect";
    setActiveSurface("workbench");
  }

  function _collectUnifiedGraphEdges(sg) {
    var edges = [];
    var seenPairKind = {};
    // 1. Structural figure_relations (derived_from, expands_to, shares_domain)
    (sg.figure_relations || []).forEach(function (r, idx) {
      if (!state.crystals[r.source] || !state.crystals[r.target]) return;
      var rel = String(r.rel || "shares_domain");
      var meta = r.meta || {};
      var lbl = rel === "derived_from"
        ? "v2 演化派生"
        : (rel === "expands_to"
          ? ("展开 " + (meta.n_expanded || "?") + " 实体")
          : ("共享 " + (meta.n_shared || "?") + " 实体"));
      edges.push({
        id: "rel_" + idx,
        source: r.source,
        target: r.target,
        rel: rel,
        category: rel === "derived_from" ? "lineage" : "domain",
        directed: rel === "derived_from" || rel === "expands_to",
        weight: Number(r.weight || 0.5),
        label: lbl,
        explanation: meta.explanation || lbl,
        sampleEntities: meta.sample_entities || [],
        raw: r,
      });
      seenPairKind[r.source + "::" + r.target + "::" + rel] = true;
    });

    // 2. Variable bridges & sign-flip contradictions (highest-value scientific integrity edges!)
    (sg.variable_bridges || []).forEach(function (vb, idx) {
      if (vb.same_figure || !state.crystals[vb.fig_a] || !state.crystals[vb.fig_b]) return;
      var nFlips = Number(vb.n_sign_flips || 0);
      var rhoStr = isFinite(Number(vb.spearman_rho)) ? ("ρ=" + Number(vb.spearman_rho).toFixed(2)) : "变量桥";
      var lbl = nFlips > 0 ? (rhoStr + " · " + nFlips + " 反转") : rhoStr;
      var ents = (vb.sign_flips || []).slice(0, 8).map(function (sf) {
        return String(sf.entity_key || "").split("@")[0].trim();
      }).filter(Boolean);
      edges.push({
        id: "vb_" + idx,
        source: vb.fig_a,
        target: vb.fig_b,
        rel: nFlips > 0 ? "sign_flip" : "variable_bridge",
        category: "bridge",
        directed: false,
        weight: nFlips > 0 ? 1.0 : 0.7,
        label: lbl,
        explanation: "跨图变量桥接（共享 " + (vb.n_shared || 0) + " 对观测，Spearman " + rhoStr + (nFlips > 0 ? ("，检出 " + nFlips + " 处符号反转") : "") + "）",
        sampleEntities: Array.from(new Set(ents)),
        bridge: vb,
      });
    });
    return edges;
  }

  function _computeDeterministicGraphLayout(figIds, sg, edges) {
    // Order by narrative_order while keeping derived_from v2 right next to / below parent
    var narr = (sg.narrative_order || []).filter(function (f) { return figIds.indexOf(f) >= 0; });
    figIds.forEach(function (f) { if (narr.indexOf(f) < 0) narr.push(f); });

    var n = narr.length;
    var cols = n <= 3 ? n : (n <= 6 ? 3 : 4);
    var rows = Math.ceil(n / Math.max(1, cols));
    var nodeW = 196, nodeH = 148;
    var gapX = 88, gapY = 104;
    var padX = 48, padY = 42;

    var pos = {};
    narr.forEach(function (fid, idx) {
      var r = Math.floor(idx / cols);
      var c = idx % cols;
      // Slight gentle stagger on middle columns so horizontal edges have clear sightlines
      var staggerY = (cols >= 3 && c % 2 === 1) ? 18 : 0;
      var x = padX + c * (nodeW + gapX);
      var y = padY + r * (nodeH + gapY) + staggerY;
      var savedOff = state.graphNodeOffsets && state.graphNodeOffsets[fid];
      if (savedOff && isFinite(savedOff.x) && isFinite(savedOff.y)) {
        x = savedOff.x;
        y = savedOff.y;
      }
      pos[fid] = { x: x, y: y, cx: x + nodeW / 2, cy: y + nodeH / 2, row: r, col: c, orderIdx: idx };
    });

    var boardW = Math.max(720, padX * 2 + cols * nodeW + Math.max(0, cols - 1) * gapX);
    var boardH = Math.max(440, padY * 2 + rows * nodeH + Math.max(0, rows - 1) * gapY + 26);
    return { pos: pos, order: narr, boardW: boardW, boardH: boardH, nodeW: nodeW, nodeH: nodeH };
  }

  GlossPluginHost.registerSurface("figure-graph", {
    id: "figure-graph",
    label: "关系图",
    render: function (hostEl) {
      hostEl.innerHTML = "";
      var sg = state.envelope && state.envelope.semantic_graph;
      if (!sg || state.figureOrder.length < 2) {
        hostEl.innerHTML = '<div class="muted-empty" style="margin:auto;">当前仅载入单张图表，跨图关系图谱会在多图课题空间自动激活。</div>';
        return;
      }

      var allEdges = _collectUnifiedGraphEdges(sg);
      var flips = sg.sign_flip_alerts || [];
      var claims = sg.claim_ledger || [];
      var staleClaims = claims.filter(function (c) { return c.is_stale; });
      var staleFigSet = {};
      staleClaims.forEach(function (c) {
        if (c.figure_id) staleFigSet[c.figure_id] = true;
        if (c.changed_by_figure) staleFigSet[c.changed_by_figure] = true;
      });
      var flipFigSet = {};
      flips.forEach(function (f) {
        if (f.fig_a) flipFigSet[f.fig_a] = true;
        if (f.fig_b) flipFigSet[f.fig_b] = true;
      });
      var derivedFigSet = {};
      allEdges.forEach(function (e) { if (e.rel === "derived_from") derivedFigSet[e.source] = true; });

      // Filter edges by active lens chip (keep clean cognitive density: cap shares_domain if too dense)
      var visEdges = allEdges.filter(function (e) {
        if (state.graphFilter === "lineage") return e.category === "lineage";
        if (state.graphFilter === "domain") return e.category === "domain";
        if (state.graphFilter === "bridge") return e.category === "bridge";
        return true;
      });
      if (state.graphFilter === "all" && visEdges.length > 14) {
        // Prioritize lineage + expands_to + sign_flips + top-weight domain bridges so graph never turns into a hairball
        var prio = visEdges.filter(function (e) { return e.rel !== "shares_domain"; });
        var doms = visEdges.filter(function (e) { return e.rel === "shares_domain"; }).sort(function (a, b) { return b.weight - a.weight; });
        visEdges = prio.concat(doms.slice(0, Math.max(4, 14 - prio.length)));
      }

      // Optional Entity Trajectory Search highlight
      var qEnt = String(state.graphSearchEntity || "").trim();
      var searchHitFigs = null;
      if (qEnt) {
        searchHitFigs = {};
        state.figureOrder.forEach(function (fid) {
          var c = state.crystals[fid];
          var h = findEntityHitsInCrystal(c, [qEnt]);
          if (h.count > 0) searchHitFigs[fid] = h.count;
          else {
            // Case-insensitive substring fallback across entityToMarks
            var low = qEnt.toLowerCase();
            var matchedCnt = 0;
            Object.keys(c.entityToMarks || {}).forEach(function (tok) {
              if (tok.toLowerCase().indexOf(low) >= 0) matchedCnt += (c.entityToMarks[tok] || []).length;
            });
            if (matchedCnt > 0) searchHitFigs[fid] = matchedCnt;
          }
        });
      }

      var lay = _computeDeterministicGraphLayout(state.figureOrder, sg, visEdges);

      var wrap = document.createElement("div");
      wrap.className = "fgraph-wrap";

      // LEFT: Interactive Graph Canvas + Filter Toolbar + Legend
      var mainCol = document.createElement("section");
      mainCol.className = "fgraph-main";

      var nLin = allEdges.filter(function (e) { return e.category === "lineage"; }).length;
      var nDom = allEdges.filter(function (e) { return e.category === "domain"; }).length;
      var nBrg = allEdges.filter(function (e) { return e.category === "bridge"; }).length;

      var toolbar = document.createElement("div");
      toolbar.className = "fgraph-toolbar";
      toolbar.innerHTML =
        '<div class="chip-row">' +
          '<button class="chip' + (state.graphFilter === "all" ? " active" : "") + '" data-gf="all" type="button">全部关系 (' + allEdges.length + ")</button>" +
          '<button class="chip' + (state.graphFilter === "lineage" ? " active" : "") + '" data-gf="lineage" type="button">版本演化 (' + nLin + ")</button>" +
          '<button class="chip' + (state.graphFilter === "domain" ? " active" : "") + '" data-gf="domain" type="button">共享与展开 (' + nDom + ")</button>" +
          '<button class="chip' + (state.graphFilter === "bridge" ? " active" : "") + '" data-gf="bridge" type="button">变量桥接 & 反转 (' + nBrg + ")</button>" +
        "</div>" +
        '<div style="display:flex;align-items:center;gap:6px;">' +
          '<input class="input" id="inp-fgraph-ent" placeholder="输入样本/基因点亮跨图轨迹…" value="' + escHtml(state.graphSearchEntity) + '" style="width:210px;height:28px;font-size:11.5px;" />' +
          (state.graphSelected ? '<button class="btn sm" id="btn-fgraph-clr" type="button">重置聚焦</button>' : "") +
        "</div>";
      mainCol.appendChild(toolbar);

      var scrollHost = document.createElement("div");
      scrollHost.className = "fgraph-canvas-scroll";

      var board = document.createElement("div");
      board.className = "fgraph-board";
      board.style.width = lay.boardW + "px";
      board.style.height = lay.boardH + "px";

      // SVG curved Bézier edge layer
      var ns = "http://www.w3.org/2000/svg";
      var edgeSvg = document.createElementNS(ns, "svg");
      edgeSvg.setAttribute("class", "fgraph-edges-svg");
      edgeSvg.setAttribute("viewBox", "0 0 " + lay.boardW + " " + lay.boardH);
      edgeSvg.innerHTML =
        '<defs>' +
          '<marker id="fg-arr-lineage" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#7c3aed"/></marker>' +
          '<marker id="fg-arr-expand" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#0d9488"/></marker>' +
        "</defs>";

      // Bundle parallel edges between the same pair of figures so graph stays clean (zero stacked pill clutter!)
      var REL_PRIO = { sign_flip: 5, derived_from: 4, expands_to: 3, variable_bridge: 2, shares_domain: 1 };
      var pairBuckets = {};
      var bundledEdges = [];
      visEdges.forEach(function (e) {
        var pk = e.source < e.target ? (e.source + "::" + e.target) : (e.target + "::" + e.source);
        if (!pairBuckets[pk]) {
          pairBuckets[pk] = [];
          bundledEdges.push(pairBuckets[pk]);
        }
        pairBuckets[pk].push(e);
      });
      var displayEdges = bundledEdges.map(function (grp) {
        grp.sort(function (a, b) { return (REL_PRIO[b.rel] || 0) - (REL_PRIO[a.rel] || 0) || (b.weight - a.weight); });
        var lead = Object.assign({}, grp[0]);
        lead.subEdges = grp;
        if (grp.length > 1) {
          var hasDer = grp.some(function (x) { return x.rel === "derived_from"; });
          var flipSub = grp.find(function (x) { return x.rel === "sign_flip"; });
          if (hasDer && flipSub) lead.label = "v2 派生 · " + (flipSub.bridge ? flipSub.bridge.n_sign_flips + " 反转" : "符号反转");
          else lead.label = lead.label + " (+" + (grp.length - 1) + ")";
          // Merge sample entities across bundled sub-edges
          var allEnts = [];
          grp.forEach(function (x) {
            (x.sampleEntities || []).forEach(function (ent) { if (allEnts.indexOf(ent) < 0) allEnts.push(ent); });
          });
          lead.sampleEntities = allEnts;
        }
        return lead;
      });

      var sel = state.graphSelected;
      var edgeVisualRefs = [];

      function renderGraphEdgesAndPills() {
        edgeSvg.querySelectorAll("path[data-fg-path]").forEach(function (el) { el.remove(); });
        board.querySelectorAll(".fgraph-edge-pill").forEach(function (el) { el.remove(); });
        var placedPills = [];
        edgeVisualRefs = [];

        displayEdges.forEach(function (e) {
          var pA = lay.pos[e.source], pB = lay.pos[e.target];
          if (!pA || !pB) return;

          var dx = pB.cx - pA.cx, dy = pB.cy - pA.cy;
          var dist = Math.max(1, Math.hypot(dx, dy));
          var nx = -dy / dist, ny = dx / dist;
          var isLongSameRow = Math.abs(dy) < 35 && Math.abs(dx) > 300;
          var curveMag = isLongSameRow ? (pA.row === 0 ? -74 : 74) : 22;
          var mx = (pA.cx + pB.cx) / 2 + nx * curveMag;
          var my = (pA.cy + pB.cy) / 2 + ny * curveMag;

          var isSelEdge = sel && sel.kind === "edge" && (sel.id === e.id || (e.subEdges || []).some(function (se) { return se.id === sel.id; }));
          var isNodeTouch = sel && sel.kind === "node" && (e.source === sel.figId || e.target === sel.figId);
          var isSearchHit = searchHitFigs ? (searchHitFigs[e.source] && searchHitFigs[e.target]) : true;
          var dimmed = (sel && !isSelEdge && !isNodeTouch) || (searchHitFigs && !isSearchHit);

          var strokeCol = e.rel === "derived_from"
            ? "#7c3aed"
            : (e.rel === "expands_to"
              ? "#0d9488"
              : (e.rel === "sign_flip" ? "#dc2626" : (e.rel === "variable_bridge" ? "#d97706" : "#2563eb")));
          var sw = isSelEdge ? 3.2 : (e.rel === "derived_from" || e.rel === "sign_flip" ? 2.4 : (1.5 + Math.min(1.2, e.weight)));

          var path = document.createElementNS(ns, "path");
          path.setAttribute("data-fg-path", e.id);
          path.setAttribute("d", "M " + pA.cx.toFixed(1) + " " + pA.cy.toFixed(1) + " Q " + mx.toFixed(1) + " " + my.toFixed(1) + " " + pB.cx.toFixed(1) + " " + pB.cy.toFixed(1));
          path.setAttribute("fill", "none");
          path.setAttribute("stroke", strokeCol);
          path.setAttribute("stroke-width", sw.toFixed(1));
          path.setAttribute("opacity", dimmed ? "0.14" : (isSelEdge ? "0.98" : "0.75"));
          if (e.category === "bridge") path.setAttribute("stroke-dasharray", "5,3.5");
          if (e.rel === "derived_from") path.setAttribute("marker-end", "url(#fg-arr-lineage)");
          else if (e.rel === "expands_to") path.setAttribute("marker-end", "url(#fg-arr-expand)");
          edgeSvg.appendChild(path);

          var lx = 0.25 * pA.cx + 0.5 * mx + 0.25 * pB.cx;
          var ly = 0.25 * pA.cy + 0.5 * my + 0.25 * pB.cy;
          for (var tries = 0; tries < 6; tries++) {
            var hit = placedPills.some(function (pp) { return Math.abs(pp.x - lx) < 88 && Math.abs(pp.y - ly) < 22; });
            if (!hit) break;
            ly += (tries % 2 === 0 ? 22 : -22) * (Math.floor(tries / 2) + 1);
          }
          placedPills.push({ x: lx, y: ly });

          var pill = document.createElement("button");
          pill.type = "button";
          pill.className = "fgraph-edge-pill " + e.rel + (isSelEdge ? " active" : "");
          pill.style.left = lx.toFixed(1) + "px";
          pill.style.top = ly.toFixed(1) + "px";
          pill.style.opacity = dimmed ? "0.18" : "1";
          pill.setAttribute("data-fg-edge", e.id);
          pill.title = e.explanation;
          pill.textContent = e.label;
          pill.addEventListener("click", function (ev) {
            ev.stopPropagation();
            state.graphSelected = { kind: "edge", id: e.id, edge: e };
            renderActiveSurface();
          });
          board.appendChild(pill);
          edgeVisualRefs.push({ edge: e, path: path, pill: pill });
        });
      }

      board.appendChild(edgeSvg);
      renderGraphEdgesAndPills();

      // Figure Node Cards with live SVG thumbnail previews
      lay.order.forEach(function (fid, idx) {
        var c = state.crystals[fid];
        var p = lay.pos[fid];
        if (!c || !p) return;

        var isSelNode = sel && sel.kind === "node" && sel.figId === fid;
        var isEdgeEnd = sel && sel.kind === "edge" && (sel.edge.source === fid || sel.edge.target === fid);
        var isNeighbor = sel && sel.kind === "node" && visEdges.some(function (e) {
          return (e.source === sel.figId && e.target === fid) || (e.target === sel.figId && e.source === fid);
        });
        var searchHits = searchHitFigs ? (searchHitFigs[fid] || 0) : 0;
        var dimmed = (sel && !isSelNode && !isEdgeEnd && !isNeighbor) || (searchHitFigs && !searchHits);

        var card = document.createElement("div");
        card.className = "fgraph-node" + (isSelNode || isEdgeEnd ? " active" : "") + (dimmed ? " dimmed" : "");
        card.style.left = p.x + "px";
        card.style.top = p.y + "px";
        card.setAttribute("data-fg-node", fid);

        var badges = [];
        if (derivedFigSet[fid]) badges.push('<span class="chip" style="font-size:9px;padding:0 5px;color:#6d28d9;border-color:rgba(124,58,237,0.35);">v2派生</span>');
        if (staleFigSet[fid]) badges.push('<span class="chip warn" style="font-size:9px;padding:0 5px;">待复核</span>');
        if (flipFigSet[fid]) badges.push('<span class="chip bad" style="font-size:9px;padding:0 5px;">符号反转</span>');
        if (searchHits > 0) badges.push('<span class="chip active" style="font-size:9px;padding:0 5px;">命中 ' + searchHits + "</span>");

        card.innerHTML =
          '<div class="fgraph-node-hdr">' +
            '<span class="mono" style="font-weight:700;color:var(--accent);">图 ' + (idx + 1) + "</span>" +
            '<span class="mono" style="color:var(--text-muted);">' + escHtml(c.engine || "gloss") + "</span>" +
          "</div>" +
          '<div class="fgraph-node-thumb"></div>' +
          '<div class="fgraph-node-ftr">' +
            '<div class="fgraph-node-title" title="' + escHtml(getLiveDisplayName(c) + " (" + fid + ")") + '">' + escHtml(getLiveDisplayName(c)) + "</div>" +
            (badges.length ? '<div class="fgraph-node-badges">' + badges.join("") + "</div>" : "") +
          "</div>";

        var thumb = card.querySelector(".fgraph-node-thumb");
        thumb.innerHTML = getActiveSvgMarkup(c) || "";
        var tSvg = thumb.querySelector("svg");
        if (tSvg) {
          if (!tSvg.getAttribute("viewBox")) tSvg.setAttribute("viewBox", "0 0 " + c.widthPt + " " + c.heightPt);
          tSvg.removeAttribute("width");
          tSvg.removeAttribute("height");
          tSvg.setAttribute("preserveAspectRatio", "xMidYMid meet");
        }

        // #11 Drag Lift + Ghost Dashed Anchor Placeholder + Live 60fps Bézier Edge Re-routing
        var _didDrag = false;
        card.addEventListener("pointerdown", function (ev) {
          if (ev.button !== 0) return;
          ev.preventDefault();
          var startX = ev.clientX, startY = ev.clientY;
          var origX = p.x, origY = p.y;
          var ghost = null;
          _didDrag = false;

          function onMove(mv) {
            var dx = mv.clientX - startX, dy = mv.clientY - startY;
            if (!_didDrag && Math.hypot(dx, dy) < 6) return;
            if (!_didDrag) {
              _didDrag = true;
              card.classList.add("is-dragging");
              ghost = document.createElement("div");
              ghost.className = "drag-ghost-slot";
              ghost.style.left = origX + "px";
              ghost.style.top = origY + "px";
              ghost.style.width = lay.nodeW + "px";
              ghost.style.height = card.offsetHeight + "px";
              board.insertBefore(ghost, board.firstChild);
            }
            var nx = Math.max(12, Math.min(lay.boardW - lay.nodeW - 12, Math.round(origX + dx)));
            var ny = Math.max(12, Math.min(lay.boardH - card.offsetHeight - 12, Math.round(origY + dy)));
            p.x = nx; p.y = ny;
            p.cx = nx + lay.nodeW / 2;
            p.cy = ny + lay.nodeH / 2;
            card.style.left = nx + "px";
            card.style.top = ny + "px";
            renderGraphEdgesAndPills();
          }
          function onUp() {
            window.removeEventListener("pointermove", onMove);
            window.removeEventListener("pointerup", onUp);
            if (_didDrag) {
              card.classList.remove("is-dragging");
              if (ghost) ghost.remove();
              state.graphNodeOffsets[fid] = { x: p.x, y: p.y };
              GlossMotion.animateEl(card, { transform: ["scale(1.03)", "scale(1)"] }, { spring: true, visualDuration: 0.24, bounce: 0.28 });
            }
          }
          window.addEventListener("pointermove", onMove);
          window.addEventListener("pointerup", onUp);
        });

        card.addEventListener("click", function (ev) {
          ev.stopPropagation();
          if (_didDrag) { _didDrag = false; return; }
          state.graphSelected = { kind: "node", figId: fid };
          renderActiveSurface();
        });
        card.addEventListener("dblclick", function (ev) {
          ev.stopPropagation();
          state.activeFigId = fid;
          state.stageFigIds = [fid];
          setActiveSurface("workbench");
        });
        board.appendChild(card);
      });

      GlossMotion.staggerEnter(board, ".fgraph-node", { maxItems: 8, stepSec: 0.035 });

      board.addEventListener("click", function () {
        if (state.graphSelected) { state.graphSelected = null; renderActiveSurface(); }
      });

      scrollHost.appendChild(board);
      mainCol.appendChild(scrollHost);

      var legBar = document.createElement("div");
      legBar.className = "fgraph-legend-bar";
      legBar.innerHTML =
        '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:#7c3aed;"></span>版本演化 (derived_from)</span>' +
        '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:#0d9488;"></span>宏微展开 (expands_to)</span>' +
        '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:#2563eb;"></span>共享实体 (shares_domain)</span>' +
        '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:#dc2626;border-top:2px dashed #dc2626;height:0;"></span>变量桥接 / 符号反转</span>' +
        '<span style="margin-left:auto;">点击连线或节点查详情 · 双击节点进工作台</span>';
      mainCol.appendChild(legBar);

      // RIGHT: Cross-Figure Integrity & Bridge Inspector Rail
      var rail = document.createElement("aside");
      rail.className = "fgraph-rail";
      var railScroll = document.createElement("div");
      railScroll.className = "fgraph-rail-scroll";

      if (sel && sel.kind === "edge" && sel.edge) {
        var ed = sel.edge;
        var cA = state.crystals[ed.source], cB = state.crystals[ed.target];
        var eCard = document.createElement("div");
        eCard.className = "gk-card";
        eCard.innerHTML =
          '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot contrast"></span>图间关系详情 · ' + escHtml(ed.label) + '</span><button class="btn sm" id="btn-fg-back" type="button">返回总览</button></div>' +
          '<div class="gk-card-body">' +
            '<div style="font-size:12px;font-weight:600;color:var(--text);">' + escHtml(getShortObjectLabel(cA)) + " ↔ " + escHtml(getShortObjectLabel(cB)) + "</div>" +
            '<div style="color:var(--text-sec);line-height:1.5;">' + escHtml(ed.explanation) + "</div>" +
            '<div style="display:flex;gap:6px;">' +
              '<button class="btn sm accent" id="btn-fg-pair" type="button">双图并排核验</button>' +
            "</div>" +
            (ed.sampleEntities && ed.sampleEntities.length
              ? '<div><div style="font-size:11px;font-weight:600;color:var(--text-muted);margin-bottom:4px;">代表性共享/关联实体（点击直接双图聚光）</div><div class="chip-row">' +
                  ed.sampleEntities.slice(0, 12).map(function (ent) {
                    return '<button class="chip" data-fg-jump-ent="' + escHtml(ent) + '" type="button">' + escHtml(ent) + "</button>";
                  }).join("") +
                "</div></div>"
              : "") +
            (ed.bridge && ed.bridge.sign_flips && ed.bridge.sign_flips.length
              ? '<div><div style="font-size:11px;font-weight:600;color:var(--rose);margin-bottom:4px;">检出的数值符号反转明细 (' + ed.bridge.n_sign_flips + ' 处)</div>' +
                  ed.bridge.sign_flips.slice(0, 8).map(function (sf) {
                    var ent0 = String(sf.entity_key || "").split("@")[0].trim();
                    return '<div class="fgraph-flip-row" data-fg-jump-ent="' + escHtml(ent0) + '">' +
                      '<div style="display:flex;justify-content:space-between;"><strong>' + escHtml(sf.entity_key || "") + '</strong><span class="mono" style="color:var(--rose);font-size:10.5px;">严重度 ' + escHtml(gkFmtNum(sf.severity)) + "</span></div>" +
                      '<div class="mono" style="font-size:10.5px;color:var(--text-sec);">' + escHtml(gkFmtNum(sf.value_a)) + " → " + escHtml(gkFmtNum(sf.value_b)) + "</div>" +
                    "</div>";
                  }).join("") +
                "</div>"
              : "") +
          "</div>";
        railScroll.appendChild(eCard);
        var bBack = eCard.querySelector("#btn-fg-back");
        if (bBack) bBack.addEventListener("click", function () { state.graphSelected = null; renderActiveSurface(); });
        var bPair = eCard.querySelector("#btn-fg-pair");
        if (bPair) bPair.addEventListener("click", function () { _jumpToSideBySideCompare(ed.source, ed.target, ed.sampleEntities.slice(0, 3)); });
        eCard.querySelectorAll("[data-fg-jump-ent]").forEach(function (b) {
          b.addEventListener("click", function () { _jumpToSideBySideCompare(ed.source, ed.target, [b.getAttribute("data-fg-jump-ent")]); });
        });
      } else if (sel && sel.kind === "node" && state.crystals[sel.figId]) {
        var nf = state.crystals[sel.figId];
        var relEdges = allEdges.filter(function (e) { return e.source === sel.figId || e.target === sel.figId; });
        var figClaims = claims.filter(function (cl) { return cl.figure_id === sel.figId || cl.changed_by_figure === sel.figId; });

        var nCard = document.createElement("div");
        nCard.className = "gk-card";
        nCard.innerHTML =
          '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot truth"></span>图表晶核详情</span><button class="btn sm" id="btn-fg-back" type="button">返回总览</button></div>' +
          '<div class="gk-card-body">' +
            '<div style="font-weight:700;font-size:13px;">' + escHtml(getLiveDisplayName(nf)) + "</div>" +
            '<div class="mono" style="font-size:10.5px;color:var(--text-muted);">' + escHtml(nf.figure_id + " · " + (nf.engine || "gloss")) + "</div>" +
            '<div style="display:flex;gap:6px;">' +
              '<button class="btn sm accent" id="btn-fg-open-node" type="button">在工作台打开</button>' +
            "</div>" +
            (figClaims.length
              ? '<div><div style="font-size:11px;font-weight:600;color:var(--text-sec);margin-bottom:4px;">绑定假说与双哈希状态</div>' +
                  figClaims.map(function (cl) {
                    return '<div style="font-size:11px;padding:5px 7px;border-radius:6px;background:var(--bg-subtle);margin-bottom:4px;">' +
                      '<strong>' + escHtml(cl.hypothesis_id) + '</strong> ' +
                      (cl.is_stale ? '<span class="chip warn" style="font-size:9.5px;">因 ' + escHtml(cl.changed_by_figure || "新版") + ' 派生待复核</span>' : '<span class="chip ok" style="font-size:9.5px;">哈希一致</span>') +
                    "</div>";
                  }).join("") +
                "</div>"
              : "") +
            '<div><div style="font-size:11px;font-weight:600;color:var(--text-sec);margin-bottom:4px;">关联图间连线 (' + relEdges.length + ")</div>" +
              relEdges.slice(0, 10).map(function (re) {
                var peer = re.source === sel.figId ? re.target : re.source;
                var pc = state.crystals[peer];
                return '<div class="fgraph-flip-row" data-fg-pick-edge="' + escHtml(re.id) + '" style="margin-bottom:5px;">' +
                  '<div style="display:flex;justify-content:space-between;gap:6px;"><strong>' + escHtml(getShortObjectLabel(pc)) + '</strong><span class="chip" style="font-size:9.5px;">' + escHtml(re.label) + "</span></div>" +
                  '<div style="font-size:10.5px;color:var(--text-muted);">' + escHtml(re.explanation) + "</div>" +
                "</div>";
              }).join("") +
            "</div>" +
          "</div>";
        railScroll.appendChild(nCard);
        var bBack2 = nCard.querySelector("#btn-fg-back");
        if (bBack2) bBack2.addEventListener("click", function () { state.graphSelected = null; renderActiveSurface(); });
        var bOpenN = nCard.querySelector("#btn-fg-open-node");
        if (bOpenN) bOpenN.addEventListener("click", function () { _jumpToSideBySideCompare(sel.figId, null, []); });
        nCard.querySelectorAll("[data-fg-pick-edge]").forEach(function (el) {
          el.addEventListener("click", function () {
            var found = allEdges.find(function (x) { return x.id === el.getAttribute("data-fg-pick-edge"); });
            if (found) { state.graphSelected = { kind: "edge", id: found.id, edge: found }; renderActiveSurface(); }
          });
        });
      } else {
        // Default Overview Rail: Stats + Stale Hypotheses + Sign-Flip Alerts + Narrative Order
        var st = sg.stats || {};
        var ovCard = document.createElement("div");
        ovCard.className = "gk-card";
        ovCard.innerHTML =
          '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot truth"></span>跨图语义关系总览</span><span class="gk-scope-pill">Graph v' + escHtml(sg.schema_version || "2.0") + "</span></div>" +
          '<div class="gk-card-body">' +
            '<div class="fgraph-stat-grid">' +
              '<div class="fgraph-stat-box"><div class="fgraph-stat-num">' + (st.n_figures || state.figureOrder.length) + '</div><div class="fgraph-stat-lbl">图晶核</div></div>' +
              '<div class="fgraph-stat-box"><div class="fgraph-stat-num">' + (sg.figure_relations || []).length + '</div><div class="fgraph-stat-lbl">图间关系</div></div>' +
              '<div class="fgraph-stat-box"><div class="fgraph-stat-num">' + (sg.variable_bridges || []).length + '</div><div class="fgraph-stat-lbl">变量桥接</div></div>' +
              '<div class="fgraph-stat-box"><div class="fgraph-stat-num' + (flips.length ? " warn" : "") + '">' + flips.length + '</div><div class="fgraph-stat-lbl">符号反转</div></div>' +
            "</div>" +
          "</div>";
        railScroll.appendChild(ovCard);

        if (staleClaims.length) {
          var stCard = document.createElement("div");
          stCard.className = "gk-card";
          stCard.setAttribute("data-fg-stale-card", "1");
          stCard.innerHTML =
            '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot discourse"></span>跨版本假说过时预警 (' + staleClaims.length + ')</span><span class="gk-scope-pill">双哈希审计</span></div>' +
            '<div class="gk-card-body">' +
              staleClaims.map(function (cl) {
                return '<div class="fgraph-flip-row" data-fg-stale-pair="' + escHtml(cl.figure_id + "||" + (cl.changed_by_figure || "")) + '">' +
                  '<div style="display:flex;justify-content:space-between;align-items:center;"><strong>' + escHtml(cl.hypothesis_id) + '</strong><span class="chip warn" style="font-size:9.5px;">待在新版复核</span></div>' +
                  '<div style="font-size:10.8px;color:var(--text-sec);">原绑定 ' + escHtml(cl.figure_id) + "，已被派生新版 " + escHtml(cl.changed_by_figure || "v2") + " 更新 · 点击双图并排核验</div>" +
                "</div>";
              }).join("") +
            "</div>";
          railScroll.appendChild(stCard);
          stCard.querySelectorAll("[data-fg-stale-pair]").forEach(function (el) {
            el.addEventListener("click", function () {
              var parts = el.getAttribute("data-fg-stale-pair").split("||");
              _jumpToSideBySideCompare(parts[0], parts[1], []);
            });
          });
        }

        if (flips.length) {
          var flCard = document.createElement("div");
          flCard.className = "gk-card";
          flCard.setAttribute("data-fg-flips-card", "1");
          flCard.innerHTML =
            '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot contrast"></span>跨图符号反转告警 (' + flips.length + ')</span><span class="gk-scope-pill">点击并排核验</span></div>' +
            '<div class="gk-card-body">' +
              flips.slice(0, 6).map(function (sf, i) {
                return '<div class="fgraph-flip-row" data-fg-flip-idx="' + i + '">' +
                  '<div style="display:flex;justify-content:space-between;align-items:center;"><strong>' + escHtml(sf.entity_key || sf.entity || "") + '</strong><span class="mono" style="color:var(--rose);font-size:10.5px;">' + escHtml(gkFmtNum(sf.value_a)) + " → " + escHtml(gkFmtNum(sf.value_b)) + "</span></div>" +
                  '<div style="font-size:10.5px;color:var(--text-muted);">' + escHtml(sf.fig_a) + " vs " + escHtml(sf.fig_b) + "</div>" +
                "</div>";
              }).join("") +
            "</div>";
          railScroll.appendChild(flCard);
          flCard.querySelectorAll("[data-fg-flip-idx]").forEach(function (el) {
            el.addEventListener("click", function () {
              var sf = flips[Number(el.getAttribute("data-fg-flip-idx"))];
              if (!sf) return;
              var ents = [sf.entity].filter(Boolean);
              if (sf.entity_key && sf.entity_key.indexOf("@") >= 0) {
                ents.push(sf.entity_key.split("@")[1].trim());
              }
              _jumpToSideBySideCompare(sf.fig_a, sf.fig_b, ents);
            });
          });
        }

        var ordCard = document.createElement("div");
        ordCard.className = "gk-card";
        ordCard.innerHTML =
          '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot epistemic"></span>推荐叙事阅读序列</span></div>' +
          '<div class="gk-card-body"><div class="chip-row">' +
            lay.order.map(function (fid, idx) {
              var c = state.crystals[fid];
              return '<button class="chip" data-fg-focus-node="' + escHtml(fid) + '" type="button">' + (idx + 1) + ". " + escHtml(getShortObjectLabel(c, idx)) + "</button>";
            }).join("") +
          "</div></div>";
        railScroll.appendChild(ordCard);
        ordCard.querySelectorAll("[data-fg-focus-node]").forEach(function (b) {
          b.addEventListener("click", function () {
            state.graphSelected = { kind: "node", figId: b.getAttribute("data-fg-focus-node") };
            renderActiveSurface();
          });
        });
      }

      rail.appendChild(railScroll);
      wrap.appendChild(mainCol);
      wrap.appendChild(rail);
      hostEl.appendChild(wrap);

      // Wire toolbar filter chips & entity trajectory search (preserving input focus!)
      toolbar.querySelectorAll("[data-gf]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          state.graphFilter = btn.getAttribute("data-gf");
          renderActiveSurface();
        });
      });
      var clrSel = toolbar.querySelector("#btn-fgraph-clr");
      if (clrSel) clrSel.addEventListener("click", function () { state.graphSelected = null; renderActiveSurface(); });
      var inp = toolbar.querySelector("#inp-fgraph-ent");
      if (inp) {
        inp.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter") {
            state.graphSearchEntity = inp.value;
            renderActiveSurface();
          }
        });
        inp.addEventListener("change", function () {
          state.graphSearchEntity = inp.value;
          renderActiveSurface();
        });
      }
    },
    refreshHighlights: function () {},
  });
