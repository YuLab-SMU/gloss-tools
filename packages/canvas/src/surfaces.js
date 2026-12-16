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
          '<button class="bv-chip' + (activeVid === "__original__" ? " active" : "") + '" data-pvid="__original__" title="' + escHtml(describeViewTooltip("__original__")) + '" type="button">原图</button>' +
          viewIds.slice(0, 2).map(function (vid) {
            return '<button class="bv-chip' + (activeVid === vid ? " active" : "") + '" data-pvid="' + escHtml(vid) + '" title="' + escHtml(describeViewTooltip(vid)) + '" type="button">' + escHtml(humanizeViewName(vid)) + "</button>";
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
    if (crys.widthPt > 0 && crys.heightPt > 0) {
      var natRatio = Math.max(0.75, Math.min(2.4, crys.widthPt / Math.max(1, crys.heightPt)));
      host.style.aspectRatio = natRatio.toFixed(4);
    }
    host.innerHTML = getActiveSvgMarkup(crys) || '<div class="muted-empty">无底图</div>';
    var svg = host.querySelector("svg");
    if (svg) {
      prepareSafeSvgViewport(crys, svg);
      svg.removeAttribute("width");
      svg.removeAttribute("height");
      svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
      svgRegistry[crys.figure_id] = svg;
      applyEditDocToSvg(crys, svg);
      if (typeof GlossDenseScatter !== "undefined") GlossDenseScatter.accelerateSvg(crys, svg);
      renderSvgOverlays(crys, svg);
      wireBoardInteractions(crys, panel, svg);
      if (typeof GlossOnboarding !== "undefined") GlossOnboarding.wireInteractiveLegend(crys, svg);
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
  function renderPlateSurfaceHighlights(opts) {
    Object.keys(_plateSvgMounts).forEach(function (fid) {
      var c = state.crystals[fid], svg = _plateSvgMounts[fid];
      if (c && svg && svg.isConnected) renderSvgOverlays(c, svg, opts);
    });
    Object.keys(_storySvgMounts).forEach(function (fid) {
      var c = state.crystals[fid], svg = _storySvgMounts[fid];
      if (c && svg && svg.isConnected) renderSvgOverlays(c, svg, opts);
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

      var rawTitleTxt = (spec && spec.title) || (getActiveCrystal() ? getLiveDisplayName(getActiveCrystal()) : "交互式科研组图");
      var titleTxt = rawTitleTxt;
      if (!state.showTechFields && typeof GlossHumanizer !== "undefined" && titleTxt) {
        state.figureOrder.forEach(function (fid) {
          if (fid && titleTxt.indexOf(fid) >= 0) {
            var cObj = state.crystals[fid];
            var nice = (cObj && getLiveDisplayName(cObj)) || GlossHumanizer.humanizeFigureRef(fid);
            if (nice && nice !== fid) titleTxt = titleTxt.split(fid).join(nice);
          }
        });
      }
      var nFigs = state.figureOrder.length;
      var hasStudio = typeof GlossEditorStudio !== "undefined";
      var plateCfg = hasStudio ? GlossEditorStudio.getDefaultPlateConfig() : null;
      var isPlateEdit = Boolean(hasStudio && state.plateEditMode);

      paper.innerHTML =
        '<div class="plate-hdr">' +
          '<div>' +
            '<div class="plate-title">' + escHtml(titleTxt) + "</div>" +
            '<div class="plate-sub">' + (isPlateEdit ? "期刊多图拼版工坊 · 调整物理宽/行列权重/跨图字号统一，一键导出单张出版级矢量 SVG / PDF / 600 DPI" : "期刊交互组图模式 · 所有数据坐标物理锁定（零失真），悬停或点击图元/图注胶囊可跨面板同步溯源") + "</div>" +
          "</div>" +
          '<div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">' +
            '<span class="chip ok" style="font-size:10.5px;">' + nFigs + " 张源图晶核</span>" +
            (hasStudio ? '<button class="btn sm' + (isPlateEdit ? " ink" : "") + '" id="btn-plate-edit-toggle" type="button">' + (isPlateEdit ? "退出拼版编辑" : "拼版编辑") + "</button>" : "") +
            (hasStudio ? '<button class="btn sm accent" id="btn-plate-exp-svg" type="button" title="导出单张多面板出版矢量 SVG">导出合版 SVG</button>' : "") +
            (hasStudio ? '<button class="btn sm" id="btn-plate-exp-png" type="button" title="导出 600 DPI 期刊投稿位图">600 DPI</button>' : "") +
            (hasStudio ? '<button class="btn sm" id="btn-plate-exp-pdf" type="button" title="导出矢量 PDF">矢量 PDF</button>' : "") +
            (state.selectedEntities.length ? '<button class="btn sm" id="btn-plate-clear" type="button">清除聚光 (' + state.selectedEntities.length + ")</button>" : "") +
          "</div>" +
        "</div>";

      // Interactive Publication Plate Composer Toolbar (P2)
      if (isPlateEdit && plateCfg) {
        var usedFigs = {};
        (plateCfg.rows || []).forEach(function (r) { (r || []).forEach(function (c) { usedFigs[c.figId] = true; }); });
        var availFigs = state.figureOrder.filter(function (f) { return !usedFigs[f]; });

        var compBar = document.createElement("div");
        compBar.className = "plate-composer-bar";
        compBar.innerHTML =
          '<div class="plate-composer-group">' +
            '<span class="st-lbl">期刊版心</span>' +
            '<select class="st-select" id="sel-pl-preset">' +
              GlossEditorStudio.PLATE_PRESETS.map(function (p) {
                return '<option value="' + p.id + '"' + (plateCfg.preset === p.id ? " selected" : "") + ">" + escHtml(p.label) + "</option>";
              }).join("") +
            "</select>" +
            '<input class="st-num" id="inp-pl-wmm" type="number" min="60" max="420" step="1" value="' + Number(plateCfg.width_mm || 183) + '" title="整版物理宽度 (mm)" />' +
            '<span class="st-lbl">mm</span>' +
          "</div>" +
          '<div class="plate-composer-group">' +
            '<span class="st-lbl">标号</span>' +
            '<select class="st-select" id="sel-pl-lbl">' +
              '<option value="bold-upper"' + (plateCfg.labelStyle === "bold-upper" ? " selected" : "") + ">A, B, C</option>" +
              '<option value="paren-lower"' + (plateCfg.labelStyle === "paren-lower" ? " selected" : "") + ">(a), (b), (c)</option>" +
              '<option value="lower"' + (plateCfg.labelStyle === "lower" ? " selected" : "") + ">a, b, c</option>" +
              '<option value="none"' + (plateCfg.labelStyle === "none" ? " selected" : "") + ">隐藏</option>" +
            "</select>" +
            '<span class="st-lbl">统一字号</span>' +
            '<select class="st-select" id="sel-pl-unify">' +
              '<option value="0"' + (!plateCfg.unifyFontPt ? " selected" : "") + ">保持各图</option>" +
              '<option value="6.5"' + (Number(plateCfg.unifyFontPt) === 6.5 ? " selected" : "") + ">统一 6.5 pt</option>" +
              '<option value="7"' + (Number(plateCfg.unifyFontPt) === 7 ? " selected" : "") + ">统一 7 pt (Nature)</option>" +
              '<option value="8"' + (Number(plateCfg.unifyFontPt) === 8 ? " selected" : "") + ">统一 8 pt</option>" +
            "</select>" +
            '<span class="st-lbl">间距</span>' +
            '<input class="st-num" id="inp-pl-gap" type="number" min="0" max="16" step="1" value="' + Number(plateCfg.gap_mm !== undefined ? plateCfg.gap_mm : 4) + '" style="width:44px;" />' +
            '<span class="st-lbl">mm</span>' +
          "</div>" +
          '<div class="plate-composer-group">' +
            (availFigs.length
              ? '<select class="st-select" id="sel-pl-add"><option value="">+ 添加子图…</option>' +
                  availFigs.map(function (fid) { return '<option value="' + escHtml(fid) + '">' + escHtml(getLiveDisplayName(state.crystals[fid])) + "</option>"; }).join("") +
                "</select>"
              : "") +
            '<button class="btn sm" id="btn-pl-add-row" type="button">+ 新行</button>' +
            '<button class="btn sm" id="btn-pl-reset" type="button">默认排布</button>' +
          "</div>";
        paper.appendChild(compBar);

        function commitPlateCfg(nextCfg) {
          nextCfg.rows = (nextCfg.rows || []).filter(function (r) { return Array.isArray(r) && r.length > 0; });
          if (!nextCfg.rows.length && state.figureOrder.length) {
            nextCfg.rows = [[{ figId: state.figureOrder[0], weight: 1 }]];
          }
          GlossEditorStudio.savePlateConfig(nextCfg);
          renderActiveSurface();
        }
        compBar.querySelector("#sel-pl-preset").addEventListener("change", function (ev) {
          var pid = ev.target.value;
          var p = GlossEditorStudio.PLATE_PRESETS.find(function (x) { return x.id === pid; });
          if (p) { plateCfg.preset = p.id; plateCfg.width_mm = p.width_mm; commitPlateCfg(plateCfg); }
        });
        compBar.querySelector("#inp-pl-wmm").addEventListener("change", function (ev) {
          plateCfg.width_mm = Math.max(60, Math.min(420, parseFloat(ev.target.value) || 183));
          commitPlateCfg(plateCfg);
        });
        compBar.querySelector("#sel-pl-lbl").addEventListener("change", function (ev) {
          plateCfg.labelStyle = ev.target.value; commitPlateCfg(plateCfg);
        });
        compBar.querySelector("#sel-pl-unify").addEventListener("change", function (ev) {
          plateCfg.unifyFontPt = parseFloat(ev.target.value) || 0; commitPlateCfg(plateCfg);
        });
        compBar.querySelector("#inp-pl-gap").addEventListener("change", function (ev) {
          plateCfg.gap_mm = Math.max(0, Math.min(16, parseFloat(ev.target.value) || 0)); commitPlateCfg(plateCfg);
        });
        var selAdd = compBar.querySelector("#sel-pl-add");
        if (selAdd) selAdd.addEventListener("change", function (ev) {
          var fid = ev.target.value;
          if (!fid) return;
          if (!plateCfg.rows.length) plateCfg.rows.push([]);
          plateCfg.rows[plateCfg.rows.length - 1].push({ figId: fid, weight: 1 });
          commitPlateCfg(plateCfg);
        });
        compBar.querySelector("#btn-pl-add-row").addEventListener("click", function () {
          var lastR = plateCfg.rows[plateCfg.rows.length - 1];
          if (lastR && lastR.length > 1) {
            var moved = lastR.pop();
            plateCfg.rows.push([moved]);
            commitPlateCfg(plateCfg);
          } else {
            showToast("请先保证末尾行有 2 张以上子图，或通过面板「↓」将子图移至新行");
          }
        });
        compBar.querySelector("#btn-pl-reset").addEventListener("click", function () {
          var act = getActiveCrystal();
          if (act && act.editDoc) act.editDoc.plateConfig = null;
          scheduleSaveCanvasEdits(act);
          renderActiveSurface();
        });
      }

      var letterIdx = 0;
      function _fmtBadge(idx) {
        var L = String.fromCharCode(65 + (idx % 26));
        var st = plateCfg ? plateCfg.labelStyle : "bold-upper";
        if (st === "none") return "";
        if (st === "paren-lower") return "(" + L.toLowerCase() + ")";
        if (st === "lower") return L.toLowerCase();
        return L;
      }

      var useCustomPlateRows = Boolean(hasStudio && plateCfg && (isPlateEdit || (getActiveCrystal() && getActiveCrystal().editDoc && getActiveCrystal().editDoc.plateConfig)));
      if (useCustomPlateRows && plateCfg) {
        var colWrap = document.createElement("div");
        colWrap.className = "plate-grid-col";
        (plateCfg.rows || []).forEach(function (rowArr, rIdx) {
          var rowDiv = document.createElement("div");
          rowDiv.className = "plate-grid-row";
          rowDiv.style.display = "flex";
          rowDiv.style.gap = Math.max(4, Math.round(Number(plateCfg.gap_mm || 4) * 3)) + "px";
          (rowArr || []).forEach(function (cell, cIdx) {
            var c = state.crystals[cell.figId];
            if (!c) return;
            var badge = _fmtBadge(letterIdx++);
            var pEl = _mountInteractiveSurfacePanel(c, badge, _plateSvgMounts, function () {
              paper.querySelectorAll(".plate-panel").forEach(function (el) {
                el.classList.toggle("active-panel", el.getAttribute("data-plate-fig") === state.activeFigId);
              });
              refreshPlateFocusBar();
            });
            pEl.style.flex = String(Math.max(0.3, Number(cell.weight || 1))) + " 1 0%";
            pEl.style.minWidth = "0";
            if (isPlateEdit) {
              var hdrRight = pEl.querySelector(".plate-panel-hdr > div:last-child");
              if (hdrRight) {
                // Hide redundant version chips in Plate Edit mode so A/B/C badge & title never collide with layout controls
                var vBar = hdrRight.querySelector(".board-view-bar");
                if (vBar) vBar.style.display = "none";
                var ctrl = document.createElement("div");
                ctrl.className = "plate-panel-edit-ctrls";
                ctrl.innerHTML =
                  '<button class="btn xs" data-pe="left" title="左移" type="button">←</button>' +
                  '<button class="btn xs" data-pe="right" title="右移" type="button">→</button>' +
                  '<button class="btn xs" data-pe="up" title="移到上一行" type="button">↑</button>' +
                  '<button class="btn xs" data-pe="down" title="移到下一行" type="button">↓</button>' +
                  '<button class="btn xs" data-pe="w-" title="减小占比" type="button">−</button>' +
                  '<span class="mono" style="font-size:10px;min-width:24px;text-align:center;">' + Number(cell.weight || 1).toFixed(1) + '×</span>' +
                  '<button class="btn xs" data-pe="w+" title="增大占比" type="button">+</button>' +
                  '<button class="btn xs danger" data-pe="rm" title="从组图移出" type="button">×</button>';
                ctrl.querySelectorAll("[data-pe]").forEach(function (eb) {
                  eb.addEventListener("click", function (ev) {
                    ev.stopPropagation();
                    var act = eb.getAttribute("data-pe");
                    if (act === "left" && cIdx > 0) { var t = rowArr[cIdx - 1]; rowArr[cIdx - 1] = cell; rowArr[cIdx] = t; }
                    else if (act === "right" && cIdx < rowArr.length - 1) { var t2 = rowArr[cIdx + 1]; rowArr[cIdx + 1] = cell; rowArr[cIdx] = t2; }
                    else if (act === "up") {
                      rowArr.splice(cIdx, 1);
                      if (rIdx > 0) plateCfg.rows[rIdx - 1].push(cell);
                      else plateCfg.rows.unshift([cell]);
                    } else if (act === "down") {
                      rowArr.splice(cIdx, 1);
                      if (rIdx + 1 < plateCfg.rows.length) plateCfg.rows[rIdx + 1].push(cell);
                      else plateCfg.rows.push([cell]);
                    } else if (act === "w-") { cell.weight = Math.max(0.4, Number(((cell.weight || 1) - 0.2).toFixed(1))); }
                    else if (act === "w+") { cell.weight = Math.min(3.5, Number(((cell.weight || 1) + 0.2).toFixed(1))); }
                    else if (act === "rm") { rowArr.splice(cIdx, 1); }
                    plateCfg.rows = plateCfg.rows.filter(function (r) { return r.length > 0; });
                    GlossEditorStudio.savePlateConfig(plateCfg);
                    renderActiveSurface();
                  });
                });
                hdrRight.insertBefore(ctrl, hdrRight.firstChild);
              }
            }
            rowDiv.appendChild(pEl);
          });
          if (rowDiv.children.length) colWrap.appendChild(rowDiv);
        });
        paper.appendChild(colWrap);
      } else {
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
      }

      // Wire header Plate Composer & Publication Export buttons
      var bEditPl = paper.querySelector("#btn-plate-edit-toggle");
      if (bEditPl) bEditPl.addEventListener("click", function () {
        state.plateEditMode = !state.plateEditMode;
        renderActiveSurface();
      });
      var bExpSvg = paper.querySelector("#btn-plate-exp-svg");
      if (bExpSvg) bExpSvg.addEventListener("click", function () {
        var svgOut = GlossEditorStudio.composePlateSvg(plateCfg);
        if (svgOut) {
          triggerDownload(new Blob([svgOut], { type: "image/svg+xml;charset=utf-8" }), "figure_plate_" + Number((plateCfg && plateCfg.width_mm) || 183) + "mm.svg");
          showToast("已导出出版级多图合版矢量 SVG (" + Number((plateCfg && plateCfg.width_mm) || 183) + " mm)");
        }
      });
      var bExpPng = paper.querySelector("#btn-plate-exp-png");
      if (bExpPng) bExpPng.addEventListener("click", function () {
        var svgOut = GlossEditorStudio.composePlateSvg(plateCfg);
        if (svgOut) GlossEditorStudio.exportSvgStringAsPng(svgOut, "figure_plate_600dpi.png", 600, false);
      });
      var bExpPdf = paper.querySelector("#btn-plate-exp-pdf");
      if (bExpPdf) bExpPdf.addEventListener("click", function () {
        var svgOut = GlossEditorStudio.composePlateSvg(plateCfg);
        if (svgOut) GlossEditorStudio.exportSvgStringAsPdf(svgOut, "figure_plate.pdf");
      });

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
      if (typeof GlossOnboarding !== "undefined") {
        GlossOnboarding.renderCanvasHintBar(wrap, getActiveCrystal(), { prepend: true, surface: "manuscript-plate" });
      }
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
            ? sums[0].pairs.slice(0, 4).map(function (p) {
                var pk = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeColumn(p[0], actC) : p[0];
                var pv = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.formatCellValue(p[1], p[0]) : p[1];
                return pk + "=" + pv;
              }).join(" · ")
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
          '<div class="story-step-num">第 ' + (idx + 1) + " 步</div>" +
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

  var SURFACE_ORDER = ["workspace", "workbench", "manuscript-plate", "scrolly-story", "figure-graph"];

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
    state.activeClade = null;
    state.hoveredClade = null;
    GlossMotion.runDirectionalTransition(dir, function () { renderAll(); }, function () {
      return document.querySelector(".story-stage-grid");
    });
  }

  function setActiveSurface(surfId) {
    if (surfId !== "workbench" && !GlossPluginHost.surfaces[surfId]) return;
    if (surfId !== state.activeSurface) {
      hideCanvasActionPill();
      closeCommentPopover();
      hideHoverHud();
      setStageTool("select");
      if (surfId === "workbench" && state.activeFigId && state.stageFigIds.indexOf(state.activeFigId) < 0) {
        state.stageFigIds = [state.activeFigId];
        state.zoom = 1;
        state.panX = state.panY = 0;
      }
    }
    var prevIdx = SURFACE_ORDER.indexOf(state.activeSurface);
    var nextIdx = SURFACE_ORDER.indexOf(surfId);
    var dir = nextIdx >= prevIdx ? 1 : -1;
    state.activeSurface = surfId;
    state._surfaceUserSet = true;
    GlossMotion.runDirectionalTransition(dir, function () { renderAll(); }, function () {
      return surfId === "workbench" ? document.getElementById("container-shell") : document.getElementById("surface-host");
    });
    if (surfId !== "workbench" && typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.ensureAllFiguresLoaded) {
      GlossDataAdapter.ensureAllFiguresLoaded().then(function (loadedAny) {
        if (loadedAny && state.activeSurface === surfId) renderAll();
      });
    }
  }

  function renderActiveSurface() {
    var wbShell = document.getElementById("container-shell");
    var surfHost = document.getElementById("surface-host");
    if (!wbShell || !surfHost) return;
    if (state.activeSurface !== "workspace" && typeof cleanupWorkspace === "function") cleanupWorkspace();
    var requested = state.activeSurface;
    if ((requested === "workspace" || requested === "figure-graph") && typeof GlossLayout === "undefined") {
      var pending = state;
      GlossChunkLoader.ensure("layout-engine").then(function (ok) {
        if (pending !== state || requested !== state.activeSurface) return;
        if (!ok || typeof GlossLayout === "undefined") {
          state.activeSurface = "workbench";
          showToast("无法加载布局组件，请检查网络后重试");
        }
        renderAll();
      });
      return;
    }
    if (state.activeSurface === "workbench" || !GlossPluginHost.surfaces[state.activeSurface]) {
      document.body.setAttribute("data-surface", "workbench");
      _plateSvgMounts = {};
      _storySvgMounts = {};
      wbShell.style.display = "flex";
      surfHost.classList.remove("active");
      surfHost.innerHTML = "";
      return;
    }
    document.body.setAttribute("data-surface", state.activeSurface);
    // Release hidden workbench SVG DOM & mount cache so inactive UMAPs never linger in memory or get traversed on hover!
    _svgMountCache = {};
    var wbDeck = document.getElementById("board-deck");
    if (wbDeck) wbDeck.innerHTML = "";
    if (state.activeSurface !== "manuscript-plate") _plateSvgMounts = {};
    if (state.activeSurface !== "scrolly-story") _storySvgMounts = {};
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
    state.activeClade = null;
    state.hoveredClade = null;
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

  /* =========================================================================
   * REUSABLE RHO-GRADE SEMANTIC GRAPH PRIMITIVE (`renderSemanticGraphPrimitive`)
   * Powers BOTH standalone `figure-graph` surface AND composable `graph` panes!
   * Features:
   * - Longest-path topological DAG ranking & parent barycenter Y-alignment
   * - Explicit card-edge ports with fan spreading & visible -3px arrowheads
   * - Skip-over cubic Bézier arcs above intermediate cards + opaque surface pills
   * - Infinite dotted canvas, pan/zoom/Fit, semantic zoom, auto-fading MiniMap
   * - Calm restrained palette + on-demand contextual inspector (100% width at rest)
   * ========================================================================= */
  function _bundleDisplayGraphEdges(visEdges) {
    var REL_PRIO = { sign_flip: 5, derived_from: 4, expands_to: 3, variable_bridge: 2, shares_domain: 1 };
    var pairBuckets = {};
    var bundled = [];
    visEdges.forEach(function (e) {
      var pk = e.source < e.target ? (e.source + "::" + e.target) : (e.target + "::" + e.source);
      if (!pairBuckets[pk]) {
        pairBuckets[pk] = [];
        bundled.push(pairBuckets[pk]);
      }
      pairBuckets[pk].push(e);
    });
    return bundled.map(function (grp) {
      grp.sort(function (a, b) { return (REL_PRIO[b.rel] || 0) - (REL_PRIO[a.rel] || 0) || (b.weight - a.weight); });
      var lead = Object.assign({}, grp[0]);
      lead.subEdges = grp;
      if (grp.length > 1) {
        var hasDer = grp.some(function (x) { return x.rel === "derived_from"; });
        var flipSub = grp.find(function (x) { return x.rel === "sign_flip"; });
        if (hasDer && flipSub) lead.label = "v2 演化 · " + (flipSub.bridge ? flipSub.bridge.n_sign_flips + " 反转" : "符号反转");
        else lead.label = lead.label + " (+" + (grp.length - 1) + ")";
        var allEnts = [];
        grp.forEach(function (x) {
          (x.sampleEntities || []).forEach(function (ent) { if (allEnts.indexOf(ent) < 0) allEnts.push(ent); });
        });
        lead.sampleEntities = allEnts;
      }
      return lead;
    });
  }

  function renderSemanticGraphPrimitive(hostEl, opts) {
    opts = opts || {};
    var embedded = Boolean(opts.embedded);
    var onOpenFigure = opts.onOpenFigure || function (fid) { _jumpToSideBySideCompare(fid, null, []); };
    var onComparePair = opts.onComparePair || function (a, b, ents) { _jumpToSideBySideCompare(a, b, ents); };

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

    var visEdges = allEdges.filter(function (e) {
      if (state.graphFilter === "lineage") return e.category === "lineage";
      if (state.graphFilter === "domain") return e.category === "domain";
      if (state.graphFilter === "bridge") return e.category === "bridge";
      return true;
    });
    if (state.graphFilter === "all" && visEdges.length > 14) {
      var prio = visEdges.filter(function (e) { return e.rel !== "shares_domain"; });
      var doms = visEdges.filter(function (e) { return e.rel === "shares_domain"; }).sort(function (a, b) { return b.weight - a.weight; });
      visEdges = prio.concat(doms.slice(0, Math.max(4, 14 - prio.length)));
    }

    var displayEdges = _bundleDisplayGraphEdges(visEdges);

    // Entity trajectory search OR active workspace entity selection highlight
    var qEnt = String(state.graphSearchEntity || "").trim();
    var activeEntList = qEnt ? [qEnt] : (embedded && state.selectedEntities && state.selectedEntities.length ? state.selectedEntities.slice(0, 3) : []);
    var searchHitFigs = null;
    if (activeEntList.length) {
      searchHitFigs = {};
      state.figureOrder.forEach(function (fid) {
        var c = state.crystals[fid];
        var h = findEntityHitsInCrystal(c, activeEntList);
        if (h.count > 0) {
          searchHitFigs[fid] = h.count;
        } else if (qEnt) {
          var low = qEnt.toLowerCase();
          var matchedCnt = 0;
          Object.keys(c.entityToMarks || {}).forEach(function (tok) {
            if (tok.toLowerCase().indexOf(low) >= 0) matchedCnt += (c.entityToMarks[tok] || []).length;
          });
          if (matchedCnt > 0) searchHitFigs[fid] = matchedCnt;
        }
      });
    }

    var compactCards = Boolean(state.graphCompactCards);
    var lay = GlossGraphLayout.layout(state.figureOrder, sg, displayEdges, {
      cardW: 228,
      cardH: compactCards ? 134 : 206,
      colGap: 100,
      rowGap: 48,
      padX: 68,
      padY: 56,
      arcHeadroom: 46,
      savedOffsets: state.graphNodeOffsets || {},
    });

    var wrap = document.createElement("div");
    wrap.className = "fgraph-wrap rg-wrap";

    // 1. Calm single-row Graph Toolbar
    var nLin = allEdges.filter(function (e) { return e.category === "lineage"; }).length;
    var nDom = allEdges.filter(function (e) { return e.category === "domain"; }).length;
    var nBrg = allEdges.filter(function (e) { return e.category === "bridge"; }).length;

    var toolbar = document.createElement("div");
    toolbar.className = "rg-toolbar";
    toolbar.innerHTML =
      '<div class="chip-row">' +
        '<button class="chip' + (state.graphFilter === "all" ? " active" : "") + '" data-gf="all" type="button">全部 (' + allEdges.length + ")</button>" +
        (nLin ? '<button class="chip' + (state.graphFilter === "lineage" ? " active" : "") + '" data-gf="lineage" type="button">版本演化 (' + nLin + ")</button>" : "") +
        (nDom ? '<button class="chip' + (state.graphFilter === "domain" ? " active" : "") + '" data-gf="domain" type="button">共享与展开 (' + nDom + ")</button>" : "") +
        (nBrg ? '<button class="chip' + (state.graphFilter === "bridge" ? " active" : "") + '" data-gf="bridge" type="button">变量与反转 (' + nBrg + ")</button>" : "") +
      "</div>" +
      '<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">' +
        '<span class="mono" style="font-size:11px;color:var(--text-muted);">' + state.figureOrder.length + " 图 · " + displayEdges.length + " 连线</span>" +
        (staleClaims.length ? '<button class="chip warn" id="btn-rg-alerts-stale" type="button" title="查看过时假说预警">待复核 ' + staleClaims.length + "</button>" : "") +
        (flips.length ? '<button class="chip bad" id="btn-rg-alerts-flip" type="button" title="查看跨图符号反转告警">符号反转 ' + flips.length + "</button>" : "") +
        '<input class="input" id="inp-fgraph-ent" placeholder="搜索实体点亮跨图轨迹…" value="' + escHtml(state.graphSearchEntity) + '" style="width:186px;height:26px;font-size:11.5px;" />' +
        (state.graphSelected ? '<button class="btn sm" id="btn-fgraph-clr" type="button">取消聚焦</button>' : "") +
      "</div>";
    wrap.appendChild(toolbar);

    // 2. Infinite Dotted Canvas Shell (100% width at rest!)
    var canvasShell = document.createElement("div");
    canvasShell.className = "rg-canvas-shell";

    var viewport = document.createElement("div");
    viewport.className = "rg-viewport";
    if (compactCards) viewport.setAttribute("data-compact", "1");

    var world = document.createElement("div");
    world.className = "rg-world";

    var board = document.createElement("div");
    board.className = "fgraph-board rg-board";
    board.style.width = lay.boardW + "px";
    board.style.height = lay.boardH + "px";

    var ns = "http://www.w3.org/2000/svg";
    var isDark = state.theme === "dark";
    var colLineage = isDark ? "#8b9cf0" : "#5b6bc0";
    var colExpand = isDark ? "#34d399" : "#0d7c66";
    var colDomain = isDark ? "#556275" : "#9aa6b5";
    var colBridge = isDark ? "#f5bf4f" : "#b4690e";
    var colFlip = isDark ? "#f87171" : "#b91c1c";
    var colAccent = isDark ? "#67b2f8" : "#1d4e89";

    var edgeSvg = document.createElementNS(ns, "svg");
    edgeSvg.setAttribute("class", "fgraph-edges-svg rg-edges-svg");
    edgeSvg.setAttribute("width", String(lay.boardW));
    edgeSvg.setAttribute("height", String(lay.boardH));
    edgeSvg.setAttribute("viewBox", "0 0 " + lay.boardW + " " + lay.boardH);
    edgeSvg.innerHTML =
      "<defs>" +
        '<marker id="rg-arr-lineage" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto"><path d="M 1 1.5 L 9.5 5 L 1 8.5 z" fill="' + colLineage + '"/></marker>' +
        '<marker id="rg-arr-expand" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto"><path d="M 1 1.5 L 9.5 5 L 1 8.5 z" fill="' + colExpand + '"/></marker>' +
        '<marker id="rg-arr-accent" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto"><path d="M 1 1.5 L 9.5 5 L 1 8.5 z" fill="' + colAccent + '"/></marker>' +
      "</defs>";

    var sel = state.graphSelected;
    var hoveredEdgeId = null;
    // In embedded workspace panes, keep canvas unobstructed at rest (alerts stay accessible via toolbar pills!)
    var hasAlerts = (flips.length > 0 || staleClaims.length > 0) && !state.graphAlertsDismissed && (!embedded || state.graphForceAlertsOpen);
    var showDrawer = Boolean(sel) || hasAlerts;

    // Camera state (pan + zoom + semantic zoom)
    var cam = { x: 24, y: 20, k: 1.0 };
    var userMovedCam = false;
    var minimapEl = null;
    var minimapHideTimer = null;

    function updateCameraDom() {
      world.style.transform = "translate(" + cam.x.toFixed(1) + "px," + cam.y.toFixed(1) + "px) scale(" + cam.k.toFixed(4) + ")";
      viewport.style.backgroundPosition = cam.x.toFixed(1) + "px " + cam.y.toFixed(1) + "px";
      var dotStep = Math.max(12, Math.min(36, 22 * cam.k));
      viewport.style.backgroundSize = dotStep.toFixed(1) + "px " + dotStep.toFixed(1) + "px";
      if (cam.k < 0.52) viewport.setAttribute("data-zoom", "far");
      else viewport.removeAttribute("data-zoom");
      var zLbl = hudBar.querySelector("[data-rg-zoom-lbl]");
      if (zLbl) zLbl.textContent = Math.round(cam.k * 100) + "%";
      renderMinimap();
    }

    function fitGraphToViewport() {
      var vw = viewport.clientWidth || (embedded ? 560 : Math.max(720, window.innerWidth - 40));
      var vh = viewport.clientHeight || (embedded ? 400 : Math.max(460, window.innerHeight - 130));
      // Reserve right margin when floating inspector/alert drawer is open so NO card sits hidden behind it!
      var drawerReserve = (showDrawer && vw > 640) ? 352 : 0;
      var availW = Math.max(260, vw - drawerReserve);
      var b = lay.bounds;
      var bw = Math.max(240, b.maxX - b.minX);
      var bh = Math.max(180, b.maxY - b.minY);
      var pad = 28;
      var k = Math.min(1.0, Math.min((availW - pad * 2) / bw, (vh - pad * 2) / bh));
      k = Math.max(0.36, Math.min(1.0, k));
      cam.k = k;
      cam.x = Math.round((availW - bw * k) / 2 - b.minX * k);
      cam.y = Math.round((vh - bh * k) / 2 - b.minY * k);
      updateCameraDom();
    }

    function wakeMinimap() {
      if (!minimapEl) return;
      minimapEl.classList.add("is-active");
      clearTimeout(minimapHideTimer);
      minimapHideTimer = setTimeout(function () {
        if (minimapEl) minimapEl.classList.remove("is-active");
      }, 1500);
    }

    function renderMinimap() {
      if (!minimapEl) return;
      var vw = viewport.clientWidth || 720;
      var vh = viewport.clientHeight || 480;
      var w = lay.boardW, h = lay.boardH;
      var vx0 = -cam.x / cam.k, vy0 = -cam.y / cam.k;
      var vww = vw / cam.k, vhh = vh / cam.k;
      var rects = lay.order.map(function (fid) {
        var p = lay.pos[fid];
        if (!p) return "";
        var fill = flipFigSet[fid] ? colFlip : (staleFigSet[fid] ? colBridge : (sel && sel.kind === "node" && sel.figId === fid ? colAccent : colDomain));
        return '<rect x="' + p.x + '" y="' + p.y + '" width="' + p.w + '" height="' + p.h + '" rx="12" fill="' + fill + '" opacity="0.65" />';
      }).join("");
      minimapEl.innerHTML =
        '<svg viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="xMidYMid meet">' +
          rects +
          '<rect x="' + vx0.toFixed(1) + '" y="' + vy0.toFixed(1) + '" width="' + vww.toFixed(1) + '" height="' + vhh.toFixed(1) + '" fill="' + colAccent + '" fill-opacity="0.08" stroke="' + colAccent + '" stroke-width="' + Math.max(4, w / 90).toFixed(1) + '" rx="8" />' +
        "</svg>";
    }

    function rerenderSelf() {
      renderSemanticGraphPrimitive(hostEl, opts);
    }

    function renderGraphEdgesAndPills() {
      edgeSvg.querySelectorAll("path[data-fg-path], path[data-fg-hit]").forEach(function (el) { el.remove(); });
      board.querySelectorAll(".fgraph-edge-pill").forEach(function (el) { el.remove(); });
      var routed = GlossGraphLayout.routeEdges(displayEdges, lay.pos, {});

      routed.forEach(function (rt) {
        var e = rt.edge;
        var isSelEdge = sel && sel.kind === "edge" && (sel.id === e.id || (e.subEdges || []).some(function (se) { return se.id === sel.id; }));
        var isHov = hoveredEdgeId === e.id;
        var isNodeTouch = sel && sel.kind === "node" && (e.source === sel.figId || e.target === sel.figId);
        var isSearchHit = searchHitFigs ? (searchHitFigs[e.source] && searchHitFigs[e.target]) : true;
        var dimmed = (sel && !isSelEdge && !isNodeTouch) || (searchHitFigs && !isSearchHit);

        var baseCol = e.rel === "derived_from"
          ? colLineage
          : (e.rel === "expands_to"
            ? colExpand
            : (e.rel === "sign_flip" ? colFlip : (e.rel === "variable_bridge" ? colBridge : colDomain)));
        var strokeCol = (isSelEdge || isHov) ? (e.rel === "sign_flip" ? colFlip : colAccent) : baseCol;
        var sw = (isSelEdge || isHov)
          ? 2.8
          : (e.rel === "sign_flip" ? 2.2 : (e.rel === "derived_from" ? 2.0 : (e.rel === "expands_to" ? 1.85 : 1.45)));

        var hitPath = document.createElementNS(ns, "path");
        hitPath.setAttribute("data-fg-hit", e.id);
        hitPath.setAttribute("class", "rg-edge-hit");
        hitPath.setAttribute("d", rt.d);
        hitPath.addEventListener("click", function (ev) {
          ev.stopPropagation();
          state.graphSelected = { kind: "edge", id: e.id, edge: e };
          rerenderSelf();
        });
        edgeSvg.appendChild(hitPath);

        var path = document.createElementNS(ns, "path");
        path.setAttribute("data-fg-path", e.id);
        path.setAttribute("class", "rg-edge-path");
        path.setAttribute("d", rt.d);
        path.setAttribute("stroke", strokeCol);
        path.setAttribute("stroke-width", sw.toFixed(1));
        path.setAttribute("opacity", dimmed ? "0.14" : (isSelEdge || isHov ? "0.98" : (e.rel === "shares_domain" ? "0.62" : "0.86")));
        if (e.category === "bridge") path.setAttribute("stroke-dasharray", e.rel === "sign_flip" ? "6,3.5" : "5,3.5");
        if (rt.directed) {
          if (isSelEdge || isHov) path.setAttribute("marker-end", "url(#rg-arr-accent)");
          else if (e.rel === "derived_from") path.setAttribute("marker-end", "url(#rg-arr-lineage)");
          else if (e.rel === "expands_to") path.setAttribute("marker-end", "url(#rg-arr-expand)");
        }
        edgeSvg.appendChild(path);

        var pill = document.createElement("button");
        pill.type = "button";
        pill.className = "fgraph-edge-pill rg-edge-pill " + e.rel + (isSelEdge ? " active" : "");
        pill.style.left = rt.labelX.toFixed(1) + "px";
        pill.style.top = rt.labelY.toFixed(1) + "px";
        pill.style.opacity = dimmed ? "0.18" : "1";
        pill.setAttribute("data-fg-edge", e.id);
        pill.title = e.explanation;
        pill.textContent = e.label;
        pill.addEventListener("mouseenter", function () {
          hoveredEdgeId = e.id;
          path.setAttribute("stroke", e.rel === "sign_flip" ? colFlip : colAccent);
          path.setAttribute("stroke-width", "2.8");
          path.setAttribute("opacity", "1");
        });
        pill.addEventListener("mouseleave", function () {
          hoveredEdgeId = null;
          path.setAttribute("stroke", strokeCol);
          path.setAttribute("stroke-width", sw.toFixed(1));
          path.setAttribute("opacity", dimmed ? "0.14" : (isSelEdge ? "0.98" : (e.rel === "shares_domain" ? "0.62" : "0.86")));
        });
        pill.addEventListener("click", function (ev) {
          ev.stopPropagation();
          state.graphSelected = { kind: "edge", id: e.id, edge: e };
          rerenderSelf();
        });
        board.appendChild(pill);
      });
    }

    board.appendChild(edgeSvg);
    renderGraphEdgesAndPills();

    // 3. Calm Figure Node Cards with explicit connector ports & zoom-aware drag-lift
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
      card.className = "fgraph-node rg-node" +
        (isSelNode || isEdgeEnd ? " active" : "") +
        (dimmed ? " dimmed" : "") +
        (flipFigSet[fid] ? " is-alert-flip" : (staleFigSet[fid] ? " is-alert-stale" : ""));
      card.style.left = p.x + "px";
      card.style.top = p.y + "px";
      card.style.width = lay.nodeW + "px";
      card.setAttribute("data-fg-node", fid);

      var statusCls = flipFigSet[fid] ? "bad" : (staleFigSet[fid] ? "warn" : (derivedFigSet[fid] ? "derived" : "ok"));
      var nEnts = Object.keys(c.entityToMarks || {}).length;
      var primTbl = c.primaryTableId && c.tables && c.tables[c.primaryTableId];
      var nRows = primTbl && primTbl.rows ? primTbl.rows.length : 0;

      var badges = [];
      if (derivedFigSet[fid]) badges.push('<span class="chip" style="font-size:9.5px;padding:0 5px;color:#43519e;border-color:#b7c0eb;">v2演化</span>');
      if (staleFigSet[fid]) badges.push('<span class="chip warn" style="font-size:9.5px;padding:0 5px;">待复核</span>');
      if (flipFigSet[fid]) badges.push('<span class="chip bad" style="font-size:9.5px;padding:0 5px;">符号反转</span>');
      if (searchHits > 0) badges.push('<span class="chip active" style="font-size:9.5px;padding:0 5px;">命中 ' + searchHits + "</span>");

      var hasIn = displayEdges.some(function (e) {
        var fl = GlossGraphLayout.edgeVisualFlow(e);
        return fl.to === fid || (!fl.directed && (fl.from === fid || fl.to === fid));
      });
      var hasOut = displayEdges.some(function (e) {
        var fl = GlossGraphLayout.edgeVisualFlow(e);
        return fl.from === fid || (!fl.directed && (fl.from === fid || fl.to === fid));
      });

      var engLbl = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeEngine(c.engine) : (c.engine || "图表");
      card.innerHTML =
        (hasIn ? '<span class="rg-port in" aria-hidden="true"></span>' : "") +
        (hasOut ? '<span class="rg-port out" aria-hidden="true"></span>' : "") +
        '<div class="rg-node-inner">' +
          '<div class="rg-node-hdr">' +
            '<span class="rg-node-idx"><span class="rg-status-dot ' + statusCls + '"></span>图 ' + (idx + 1) + "</span>" +
            '<span style="color:var(--text-muted);font-size:10px;">' + escHtml(engLbl) + "</span>" +
          "</div>" +
          '<div class="rg-node-thumb"></div>' +
          '<div class="rg-node-ftr">' +
            '<div class="rg-node-title" title="' + escHtml(getLiveDisplayName(c) + (state.showTechFields ? (" (" + fid + ")") : "")) + '">' + escHtml(getLiveDisplayName(c)) + "</div>" +
            '<div class="rg-node-meta"><span class="mono">' + (nRows ? (nRows + " 条数据") : "矢量图表") + " · " + nEnts + " 实体</span></div>" +
            (badges.length ? '<div class="fgraph-node-badges">' + badges.join("") + "</div>" : "") +
            '<div class="rg-node-actions">' +
              '<button class="rg-node-act-btn" data-rg-card-detail="1" type="button" title="查看演化与关联详情">查看详情</button>' +
              '<button class="rg-node-act-btn primary" data-rg-card-open="1" type="button" title="在交互视图中打开此图">打开大图</button>' +
            "</div>" +
          "</div>" +
        "</div>";

      var thumb = card.querySelector(".rg-node-thumb");
      if (thumb && !compactCards) {
        thumb.innerHTML = getActiveSvgMarkup(c) || "";
        var tSvg = thumb.querySelector("svg");
        if (tSvg) {
          if (!tSvg.getAttribute("viewBox")) tSvg.setAttribute("viewBox", "0 0 " + c.widthPt + " " + c.heightPt);
          tSvg.removeAttribute("width");
          tSvg.removeAttribute("height");
          tSvg.setAttribute("preserveAspectRatio", "xMidYMid meet");
          if (typeof GlossDenseScatter !== "undefined") {
            GlossDenseScatter.accelerateSvg(c, tSvg, { interactive: false, maxPx: 640 });
          }
        }
      }

      // Zoom-aware Drag Lift + Ghost Anchor Slot + Live 60fps Edge Re-routing
      var _didDrag = false;
      card.addEventListener("pointerdown", function (ev) {
        if (ev.button !== 0) return;
        if (ev.target && ev.target.closest && ev.target.closest(".rg-node-actions")) return;
        ev.stopPropagation();
        ev.preventDefault();
        var startX = ev.clientX, startY = ev.clientY;
        var origX = p.x, origY = p.y;
        var ghost = null;
        var dragRaf = 0;
        var pendingX = origX, pendingY = origY;
        _didDrag = false;

        function flushCardDrag() {
          dragRaf = 0;
          p.x = pendingX; p.y = pendingY;
          p.cx = pendingX + p.w / 2;
          p.cy = pendingY + p.h / 2;
          card.style.left = pendingX + "px";
          card.style.top = pendingY + "px";
          renderGraphEdgesAndPills();
          renderMinimap();
          wakeMinimap();
        }

        function onMove(mv) {
          var dx = (mv.clientX - startX) / Math.max(0.25, cam.k);
          var dy = (mv.clientY - startY) / Math.max(0.25, cam.k);
          if (!_didDrag && Math.hypot(mv.clientX - startX, mv.clientY - startY) < 6) return;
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
          pendingX = Math.max(16, Math.round(origX + dx));
          pendingY = Math.max(16, Math.round(origY + dy));
          if (!dragRaf && typeof requestAnimationFrame === "function") {
            dragRaf = requestAnimationFrame(flushCardDrag);
          } else if (typeof requestAnimationFrame !== "function") {
            flushCardDrag();
          }
        }
        function onUp() {
          window.removeEventListener("pointermove", onMove);
          window.removeEventListener("pointerup", onUp);
          if (dragRaf && typeof cancelAnimationFrame === "function") { cancelAnimationFrame(dragRaf); dragRaf = 0; }
          if (_didDrag) {
            flushCardDrag();
            card.classList.remove("is-dragging");
            if (ghost) ghost.remove();
            state.graphNodeOffsets[fid] = { x: p.x, y: p.y };
            GlossMotion.animateEl(card, { transform: ["scale(1.02)", "scale(1)"] }, { spring: true, visualDuration: 0.22, bounce: 0.24 });
          }
        }
        window.addEventListener("pointermove", onMove);
        window.addEventListener("pointerup", onUp);
      });

      card.addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (_didDrag) { _didDrag = false; return; }
        state.graphSelected = { kind: "node", figId: fid };
        rerenderSelf();
      });
      card.addEventListener("dblclick", function (ev) {
        ev.stopPropagation();
        onOpenFigure(fid);
      });
      var btnDet = card.querySelector("[data-rg-card-detail]");
      if (btnDet) btnDet.addEventListener("click", function (ev) {
        ev.stopPropagation();
        state.graphSelected = { kind: "node", figId: fid };
        rerenderSelf();
      });
      var btnOpn = card.querySelector("[data-rg-card-open]");
      if (btnOpn) btnOpn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        onOpenFigure(fid);
      });
      board.appendChild(card);
    });

    world.appendChild(board);
    viewport.appendChild(world);

    // Canvas pan, pointer-anchored wheel zoom, and background deselect
    var _panMoved = false;
    viewport.addEventListener("pointerdown", function (ev) {
      if (ev.button !== 0) return;
      if (ev.target.closest(".fgraph-node, .fgraph-edge-pill, .rg-hud-bar, .rg-minimap, .rg-legend-pop, .rg-inspector-drawer")) return;
      var sx = ev.clientX, sy = ev.clientY, ox = cam.x, oy = cam.y, camRaf = 0;
      _panMoved = false;
      viewport.classList.add("is-panning");
      function onMove(mv) {
        var dx = mv.clientX - sx, dy = mv.clientY - sy;
        if (!_panMoved && Math.hypot(dx, dy) > 4) { _panMoved = true; userMovedCam = true; }
        cam.x = ox + dx;
        cam.y = oy + dy;
        if (!camRaf && typeof requestAnimationFrame === "function") {
          camRaf = requestAnimationFrame(function () { camRaf = 0; updateCameraDom(); wakeMinimap(); });
        } else if (typeof requestAnimationFrame !== "function") {
          updateCameraDom();
          wakeMinimap();
        }
      }
      function onUp() {
        viewport.classList.remove("is-panning");
        if (camRaf && typeof cancelAnimationFrame === "function") { cancelAnimationFrame(camRaf); camRaf = 0; updateCameraDom(); }
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        if (!_panMoved && state.graphSelected) {
          state.graphSelected = null;
          rerenderSelf();
        }
      }
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });

    viewport.addEventListener("wheel", function (ev) {
      ev.preventDefault();
      var rect = viewport.getBoundingClientRect();
      var px = ev.clientX - rect.left;
      var py = ev.clientY - rect.top;
      if (ev.ctrlKey || ev.metaKey || Math.abs(ev.deltaY) > 0) {
        // Zoom on pinch/ctrl-wheel OR smooth pan on regular two-finger trackpad scroll
        if (ev.ctrlKey || ev.metaKey) {
          userMovedCam = true;
          var factor = ev.deltaY < 0 ? 1.12 : 0.89;
          var nextK = Math.max(0.35, Math.min(2.2, cam.k * factor));
          var ratio = nextK / cam.k;
          cam.x = px - (px - cam.x) * ratio;
          cam.y = py - (py - cam.y) * ratio;
          cam.k = nextK;
        } else {
          userMovedCam = true;
          cam.x -= ev.deltaX;
          cam.y -= ev.deltaY;
        }
        updateCameraDom();
        wakeMinimap();
      }
    }, { passive: false });

    viewport.addEventListener("dblclick", function (ev) {
      if (ev.target.closest(".fgraph-node, .fgraph-edge-pill, .rg-hud-bar, .rg-minimap, .rg-inspector-drawer")) return;
      userMovedCam = false;
      fitGraphToViewport();
    });

    // 4. Floating bottom-left Zoom / Fit / Tidy / Compact / Legend HUD Bar
    var hudBar = document.createElement("div");
    hudBar.className = "rg-hud-bar";
    hudBar.innerHTML =
      '<button class="rg-hud-btn" data-rg-act="zoom-out" type="button" title="缩小">−</button>' +
      '<span class="rg-hud-val" data-rg-zoom-lbl="1">100%</span>' +
      '<button class="rg-hud-btn" data-rg-act="zoom-in" type="button" title="放大">+</button>' +
      '<button class="rg-hud-btn" data-rg-act="fit" type="button" title="自适应画布">适应</button>' +
      '<span class="rg-hud-sep"></span>' +
      '<button class="rg-hud-btn" data-rg-act="tidy" type="button" title="重置手动拖拽位置，恢复拓扑自动排布">整理</button>' +
      '<button class="rg-hud-btn' + (compactCards ? " active" : "") + '" data-rg-act="compact" type="button" title="精简卡片（隐藏缩略图）">' + (compactCards ? "预览" : "精简") + "</button>" +
      '<button class="rg-hud-btn' + (state.graphLegendOpen ? " active" : "") + '" data-rg-act="legend" type="button" title="显示或隐藏关系图例">图例</button>';
    viewport.appendChild(hudBar);

    var legendPop = document.createElement("div");
    legendPop.className = "rg-legend-pop";
    legendPop.style.display = state.graphLegendOpen ? "flex" : "none";
    var showTech = Boolean(state.showTechFields);
    legendPop.innerHTML =
      '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:' + colLineage + ';"></span>版本演化' + (showTech ? " (derived_from，左→右)" : "（左→右）") + "</span>" +
      '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:' + colExpand + ';"></span>宏微展开' + (showTech ? " (expands_to)" : "") + "</span>" +
      '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:' + colDomain + ';"></span>共享实体' + (showTech ? " (shares_domain)" : "") + "</span>" +
      '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:' + colBridge + ';border-top:2px dashed ' + colBridge + ';height:0;"></span>变量关联 (Spearman ρ)</span>' +
      '<span class="fgraph-leg-sw"><span class="fgraph-leg-line" style="background:' + colFlip + ';border-top:2px dashed ' + colFlip + ';height:0;"></span>符号反转告警</span>' +
      '<div style="font-size:10.5px;color:var(--text-muted);margin-top:2px;">拖背景平移 · ⌘/Ctrl+滚轮缩放 · 点卡片「打开大图」进入分析</div>';
    viewport.appendChild(legendPop);

    hudBar.querySelectorAll("[data-rg-act]").forEach(function (b) {
      b.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var act = b.getAttribute("data-rg-act");
        if (act === "zoom-in" || act === "zoom-out") {
          userMovedCam = true;
          var vw = viewport.clientWidth || 720, vh = viewport.clientHeight || 480;
          var nextK = Math.max(0.35, Math.min(2.2, cam.k * (act === "zoom-in" ? 1.18 : 0.84)));
          var r = nextK / cam.k;
          cam.x = vw / 2 - (vw / 2 - cam.x) * r;
          cam.y = vh / 2 - (vh / 2 - cam.y) * r;
          cam.k = nextK;
          updateCameraDom();
          wakeMinimap();
        } else if (act === "fit") {
          userMovedCam = false;
          fitGraphToViewport();
        } else if (act === "tidy") {
          state.graphNodeOffsets = {};
          rerenderSelf();
          showToast("已恢复拓扑自动排布");
        } else if (act === "compact") {
          state.graphCompactCards = !state.graphCompactCards;
          rerenderSelf();
        } else if (act === "legend") {
          state.graphLegendOpen = !state.graphLegendOpen;
          legendPop.style.display = state.graphLegendOpen ? "flex" : "none";
          b.classList.toggle("active", state.graphLegendOpen);
        }
      });
    });

    // 5. Auto-fading MiniMap (click to jump viewport center)
    minimapEl = document.createElement("div");
    minimapEl.className = "rg-minimap";
    minimapEl.title = "点击缩略图快速跳转视野";
    minimapEl.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var rect = minimapEl.getBoundingClientRect();
      var fx = (ev.clientX - rect.left) / Math.max(1, rect.width);
      var fy = (ev.clientY - rect.top) / Math.max(1, rect.height);
      var worldX = fx * lay.boardW;
      var worldY = fy * lay.boardH;
      cam.x = (viewport.clientWidth || 720) / 2 - worldX * cam.k;
      cam.y = (viewport.clientHeight || 480) / 2 - worldY * cam.k;
      updateCameraDom();
    });
    viewport.appendChild(minimapEl);

    // 6. On-Demand Floating Contextual Inspector (ONLY shown when node/edge selected OR integrity alerts active!)
    if (showDrawer) {
      var drawer = document.createElement("aside");
      drawer.className = "rg-inspector-drawer" + (!sel ? " is-compact" : "");
      var dScroll = document.createElement("div");
      dScroll.className = "rg-inspector-scroll";

      if (sel && sel.kind === "edge" && sel.edge) {
        var ed = sel.edge;
        var cA = state.crystals[ed.source], cB = state.crystals[ed.target];
        var eCard = document.createElement("div");
        eCard.className = "gk-card";
        eCard.innerHTML =
          '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot contrast"></span>关系详情 · ' + escHtml(ed.label) + '</span><button class="btn sm" id="btn-fg-back" type="button">关闭</button></div>' +
          '<div class="gk-card-body">' +
            '<div style="font-size:12px;font-weight:600;color:var(--text);">' + escHtml(getShortObjectLabel(cA)) + " ↔ " + escHtml(getShortObjectLabel(cB)) + "</div>" +
            '<div style="color:var(--text-sec);line-height:1.5;">' + escHtml(ed.explanation) + "</div>" +
            '<div style="display:flex;gap:6px;flex-wrap:wrap;">' +
              '<button class="btn sm accent" id="btn-fg-pair" type="button">双图并排核验</button>' +
              (!embedded ? '<button class="btn sm" id="btn-fg-pair-ws" type="button">在自由画布分屏对比</button>' : "") +
            "</div>" +
            (ed.sampleEntities && ed.sampleEntities.length
              ? '<div><div style="font-size:11px;font-weight:600;color:var(--text-muted);margin-bottom:4px;">代表性共享实体（点击双图聚光）</div><div class="chip-row">' +
                  ed.sampleEntities.slice(0, 12).map(function (ent) {
                    return '<button class="chip" data-fg-jump-ent="' + escHtml(ent) + '" type="button">' + escHtml(ent) + "</button>";
                  }).join("") +
                "</div></div>"
              : "") +
            (ed.bridge && ed.bridge.sign_flips && ed.bridge.sign_flips.length
              ? '<div><div style="font-size:11px;font-weight:600;color:var(--rose);margin-bottom:4px;">数值符号反转明细 (' + ed.bridge.n_sign_flips + " 处)</div>" +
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
        dScroll.appendChild(eCard);
        eCard.querySelector("#btn-fg-back").addEventListener("click", function () { state.graphSelected = null; rerenderSelf(); });
        eCard.querySelector("#btn-fg-pair").addEventListener("click", function () { onComparePair(ed.source, ed.target, ed.sampleEntities.slice(0, 3)); });
        var bPairWs = eCard.querySelector("#btn-fg-pair-ws");
        if (bPairWs && typeof workspaceOpenCompare === "function") {
          bPairWs.addEventListener("click", function () { workspaceOpenCompare(ed.source, ed.target, ed.sampleEntities.slice(0, 3)); });
        }
        eCard.querySelectorAll("[data-fg-jump-ent]").forEach(function (b) {
          b.addEventListener("click", function () { onComparePair(ed.source, ed.target, [b.getAttribute("data-fg-jump-ent")]); });
        });
      } else if (sel && sel.kind === "node" && state.crystals[sel.figId]) {
        var nf = state.crystals[sel.figId];
        var relEdges = allEdges.filter(function (e) { return e.source === sel.figId || e.target === sel.figId; });
        var figClaims = claims.filter(function (cl) { return cl.figure_id === sel.figId || cl.changed_by_figure === sel.figId; });

        var nCard = document.createElement("div");
        nCard.className = "gk-card";
        var nfEng = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeEngine(nf.engine) : (nf.engine || "图表");
        nCard.innerHTML =
          '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot truth"></span>图表详情</span><button class="btn sm" id="btn-fg-back" type="button">关闭</button></div>' +
          '<div class="gk-card-body">' +
            '<div style="font-weight:700;font-size:13px;">' + escHtml(getLiveDisplayName(nf)) + "</div>" +
            '<div style="font-size:11px;color:var(--text-muted);">' + escHtml(state.showTechFields ? (nf.figure_id + " · " + (nf.engine || "gloss")) : nfEng) + "</div>" +
            '<div style="display:flex;gap:6px;flex-wrap:wrap;">' +
              '<button class="btn sm accent" id="btn-fg-open-node" type="button">' + (embedded ? "在右侧分屏打开" : "在工作台打开") + "</button>" +
              (!embedded ? '<button class="btn sm" id="btn-fg-open-ws" type="button">在自由画布打开</button>' : "") +
            "</div>" +
            (figClaims.length
              ? '<div><div style="font-size:11px;font-weight:600;color:var(--text-sec);margin-bottom:4px;">绑定假说与双哈希状态</div>' +
                  figClaims.map(function (cl) {
                    var chgLbl = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeFigureRef(cl.changed_by_figure || "新版") : (cl.changed_by_figure || "新版");
                    return '<div style="font-size:11px;padding:5px 7px;border-radius:6px;background:var(--bg-subtle);margin-bottom:4px;">' +
                      "<strong>" + escHtml(cl.hypothesis_id) + "</strong> " +
                      (cl.is_stale ? '<span class="chip warn" style="font-size:9.5px;">因 ' + escHtml(chgLbl) + " 待复核</span>" : '<span class="chip ok" style="font-size:9.5px;">哈希一致</span>') +
                    "</div>";
                  }).join("") +
                "</div>"
              : "") +
            '<div><div style="font-size:11px;font-weight:600;color:var(--text-sec);margin-bottom:4px;">关联连线 (' + relEdges.length + ")</div>" +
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
        dScroll.appendChild(nCard);
        nCard.querySelector("#btn-fg-back").addEventListener("click", function () { state.graphSelected = null; rerenderSelf(); });
        nCard.querySelector("#btn-fg-open-node").addEventListener("click", function () { onOpenFigure(sel.figId); });
        var bOpenWs = nCard.querySelector("#btn-fg-open-ws");
        if (bOpenWs && typeof workspaceSplitOpenFigure === "function") {
          bOpenWs.addEventListener("click", function () {
            state.activeFigId = sel.figId;
            setActiveSurface("workspace");
            workspaceSplitOpenFigure(null, sel.figId, "right");
          });
        }
        nCard.querySelectorAll("[data-fg-pick-edge]").forEach(function (el) {
          el.addEventListener("click", function () {
            var found = allEdges.find(function (x) { return x.id === el.getAttribute("data-fg-pick-edge"); });
            if (found) { state.graphSelected = { kind: "edge", id: found.id, edge: found }; rerenderSelf(); }
          });
        });
      } else {
        // Floating Integrity Alerts ONLY when sign flips or stale claims exist
        if (staleClaims.length) {
          var stCard = document.createElement("div");
          stCard.className = "gk-card";
          stCard.setAttribute("data-fg-stale-card", "1");
          stCard.innerHTML =
            '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot discourse"></span>跨版本假说过时预警 (' + staleClaims.length + ')</span><button class="btn sm" data-rg-dismiss-alerts="1" type="button" title="收起告警卡片">收起</button></div>' +
            '<div class="gk-card-body">' +
              staleClaims.map(function (cl) {
                var fromLbl = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeFigureRef(cl.figure_id) : cl.figure_id;
                var toLbl = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeFigureRef(cl.changed_by_figure || "新版") : (cl.changed_by_figure || "v2");
                return '<div class="fgraph-flip-row" data-fg-stale-pair="' + escHtml(cl.figure_id + "||" + (cl.changed_by_figure || "")) + '">' +
                  '<div style="display:flex;justify-content:space-between;align-items:center;"><strong>' + escHtml(cl.hypothesis_id) + '</strong><span class="chip warn" style="font-size:9.5px;">待复核</span></div>' +
                  '<div style="font-size:10.8px;color:var(--text-sec);">原绑定 ' + escHtml(fromLbl) + " → 新版 " + escHtml(toLbl) + " · 点击并排核验</div>" +
                "</div>";
              }).join("") +
            "</div>";
          dScroll.appendChild(stCard);
          stCard.querySelectorAll("[data-fg-stale-pair]").forEach(function (el) {
            el.addEventListener("click", function () {
              var parts = el.getAttribute("data-fg-stale-pair").split("||");
              onComparePair(parts[0], parts[1], []);
            });
          });
        }
        if (flips.length) {
          var flCard = document.createElement("div");
          flCard.className = "gk-card";
          flCard.setAttribute("data-fg-flips-card", "1");
          flCard.innerHTML =
            '<div class="gk-card-hdr"><span class="gk-card-title"><span class="gk-tier-dot contrast"></span>跨图符号反转告警 (' + flips.length + ')</span>' +
              (!staleClaims.length ? '<button class="btn sm" data-rg-dismiss-alerts="1" type="button" title="收起告警卡片">收起</button>' : '<span class="gk-scope-pill">点击核验</span>') +
            "</div>" +
            '<div class="gk-card-body">' +
              flips.slice(0, 6).map(function (sf, i) {
                var figALbl = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeFigureRef(sf.fig_a) : sf.fig_a;
                var figBLbl = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeFigureRef(sf.fig_b) : sf.fig_b;
                return '<div class="fgraph-flip-row" data-fg-flip-idx="' + i + '">' +
                  '<div style="display:flex;justify-content:space-between;align-items:center;"><strong>' + escHtml(sf.entity_key || sf.entity || "") + '</strong><span class="mono" style="color:var(--rose);font-size:10.5px;">' + escHtml(gkFmtNum(sf.value_a)) + " → " + escHtml(gkFmtNum(sf.value_b)) + "</span></div>" +
                  '<div style="font-size:10.5px;color:var(--text-muted);">' + escHtml(figALbl) + " 对比 " + escHtml(figBLbl) + "</div>" +
                "</div>";
              }).join("") +
            "</div>";
          dScroll.appendChild(flCard);
          flCard.querySelectorAll("[data-fg-flip-idx]").forEach(function (el) {
            el.addEventListener("click", function () {
              var sf = flips[Number(el.getAttribute("data-fg-flip-idx"))];
              if (!sf) return;
              var ents = [sf.entity].filter(Boolean);
              if (sf.entity_key && sf.entity_key.indexOf("@") >= 0) ents.push(sf.entity_key.split("@")[1].trim());
              onComparePair(sf.fig_a, sf.fig_b, ents);
            });
          });
        }
        dScroll.querySelectorAll("[data-rg-dismiss-alerts]").forEach(function (b) {
          b.addEventListener("click", function () { state.graphAlertsDismissed = true; state.graphForceAlertsOpen = false; rerenderSelf(); });
        });
      }

      drawer.appendChild(dScroll);
      viewport.appendChild(drawer);
    }

    canvasShell.appendChild(viewport);
    if (!embedded && typeof GlossOnboarding !== "undefined") {
      GlossOnboarding.renderCanvasHintBar(canvasShell, getActiveCrystal(), { prepend: true, compact: true, surface: "figure-graph" });
    }
    wrap.appendChild(canvasShell);
    hostEl.appendChild(wrap);

    // Initial auto-fit after DOM layout + rAF-throttled ResizeObserver for smooth adaptive refit
    requestAnimationFrame(function () { fitGraphToViewport(); });
    if (typeof ResizeObserver !== "undefined") {
      var fgRaf = 0, lastFgW = 0, lastFgH = 0;
      var fgRo = new ResizeObserver(function () {
        if (fgRaf) return;
        fgRaf = requestAnimationFrame(function () {
          fgRaf = 0;
          var cw = viewport.clientWidth || 0;
          var ch = viewport.clientHeight || 0;
          if (!cw || !ch || (cw === lastFgW && ch === lastFgH)) return;
          lastFgW = cw;
          lastFgH = ch;
          if (!userMovedCam) fitGraphToViewport();
          else renderMinimap();
        });
      });
      fgRo.observe(viewport);
      if (typeof _wsResizeObservers !== "undefined") _wsResizeObservers.push(fgRo);
    }

    // Wire toolbar controls
    toolbar.querySelectorAll("[data-gf]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.graphFilter = btn.getAttribute("data-gf");
        rerenderSelf();
      });
    });
    var clrSel = toolbar.querySelector("#btn-fgraph-clr");
    if (clrSel) clrSel.addEventListener("click", function () { state.graphSelected = null; rerenderSelf(); });
    var bStale = toolbar.querySelector("#btn-rg-alerts-stale");
    if (bStale) bStale.addEventListener("click", function () { state.graphSelected = null; state.graphAlertsDismissed = false; state.graphForceAlertsOpen = true; rerenderSelf(); });
    var bFlip = toolbar.querySelector("#btn-rg-alerts-flip");
    if (bFlip) bFlip.addEventListener("click", function () { state.graphSelected = null; state.graphAlertsDismissed = false; state.graphForceAlertsOpen = true; rerenderSelf(); });
    var inp = toolbar.querySelector("#inp-fgraph-ent");
    if (inp) {
      inp.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") { state.graphSearchEntity = inp.value; rerenderSelf(); }
      });
      inp.addEventListener("change", function () { state.graphSearchEntity = inp.value; rerenderSelf(); });
    }
  }

  GlossPluginHost.registerSurface("figure-graph", {
    id: "figure-graph",
    label: "关系图",
    render: function (hostEl) {
      renderSemanticGraphPrimitive(hostEl, { embedded: false });
    },
    refreshHighlights: function () {},
  });

  /* Living Figure Legend Rich Text Renderer (@entity, @evidence, @hypothesis, @figure) */
  function gkRenderLivingLegendHtml(rawText) {
    var escaped = escHtml(rawText || "");
    return escaped.replace(/@(entity|evidence|hypothesis|figure)\(([^()\n]{1,120})\)/g, function (_, kind, rawId) {
      var refId = rawId.trim();
      var extraCls = "";
      var display = refId;
      if (kind === "hypothesis") {
        // Check if this hypothesis is refuted so chip honestly reflects falsified state!
        state.figureOrder.forEach(function (fid) {
          var c = state.crystals[fid];
          ((c && c.workspace && c.workspace.hypotheses) || []).forEach(function (h) {
            if (h.hypothesis_id === refId && h.reverification_status === "refutes") extraCls = " refutes";
          });
        });
        display = (extraCls ? "✕ " : "◆ ") + refId;
      } else if (kind === "evidence") {
        display = "依据:" + refId;
      } else if (kind === "figure") {
        var fc = state.crystals[refId];
        display = fc ? getShortObjectLabel(fc) : refId;
      }
      return '<button type="button" class="gk-ref-chip ' + kind + extraCls + '" data-ref-kind="' + kind + '" data-ref-id="' + escHtml(refId) + '">' + escHtml(display) + "</button>";
    });
  }

  function gkWireLivingLegendInteractions(rootEl, onFocusCallback) {
    if (!rootEl) return;
    rootEl.querySelectorAll(".gk-ref-chip").forEach(function (btn) {
      var kind = btn.getAttribute("data-ref-kind");
      var refId = btn.getAttribute("data-ref-id");
      btn.addEventListener("mouseenter", function () {
        if (kind === "entity") {
          state.hoveredEntities = [refId];
          updateAllStageHighlights();
          if (state.activeSurface === "manuscript-plate") renderPlateSurfaceHighlights();
        }
      });
      btn.addEventListener("mouseleave", function () {
        if (kind === "entity") {
          state.hoveredEntities = [];
          updateAllStageHighlights();
          if (state.activeSurface === "manuscript-plate") renderPlateSurfaceHighlights();
        }
      });
      btn.addEventListener("click", function () {
        if (kind === "entity") {
          setSelection([refId], { openInspect: true });
          if (onFocusCallback) onFocusCallback({ kind: "entity", id: refId });
        } else if (kind === "figure" && state.crystals[refId]) {
          setActiveFigure(refId, false);
          if (onFocusCallback) onFocusCallback({ kind: "figure", id: refId });
        } else if (kind === "evidence" || kind === "hypothesis") {
          // Highlight any entities anchored on this evidence/hypothesis!
          var ents = [];
          var detailObj = null;
          state.figureOrder.forEach(function (fid) {
            var c = state.crystals[fid];
            if (!c || !c.workspace) return;
            var list = kind === "evidence" ? (c.workspace.evidence || []) : (c.workspace.hypotheses || []);
            list.forEach(function (it) {
              var idField = kind === "evidence" ? it.evidence_id : it.hypothesis_id;
              if (idField === refId) {
                detailObj = it;
                (it.entity_ids || it.entities || (it.anchors && it.anchors.entity_ids) || []).forEach(function (e) {
                  if (ents.indexOf(e) < 0) ents.push(e);
                });
              }
            });
          });
          if (ents.length) setSelection(ents, { openInspect: true });
          if (onFocusCallback) onFocusCallback({ kind: kind, id: refId, detail: detailObj, entities: ents });
        }
      });
    });
  }
