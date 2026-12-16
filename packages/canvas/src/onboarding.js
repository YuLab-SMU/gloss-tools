  /* ===== DISCOVERABILITY, ONBOARDING & INTERACTIVE LEGEND (`GlossOnboarding`) =====
   * Solves "users don't know where to click" via:
   *  1. Chart-type-adaptive Contextual Hint Bar (1-line dismissible tip)
   *  2. Optional SVG coach beacon anchored to an interactive mark
   *  3. Driver.js 3-Step Interactive Spotlight Tour (triggered via `? 引导`)
   *  4. Clickable & hover-previewable ggplot/heatmap Legend Group Spotlighting
   */

  var GlossOnboarding = (function () {
    var COACH_STORAGE_KEY = "gloss_coach_seen_v1";

    function hasSeenCoach() {
      try {
        if (typeof localStorage !== "undefined") {
          return localStorage.getItem(COACH_STORAGE_KEY) === "1";
        }
      } catch (e) {}
      return Boolean(typeof state !== "undefined" && state && state._coachSeenMemory);
    }

    function markCoached() {
      if (typeof state !== "undefined" && state) state._coachSeenMemory = true;
      try {
        if (typeof localStorage !== "undefined") localStorage.setItem(COACH_STORAGE_KEY, "1");
      } catch (e) {}
      if (typeof document !== "undefined") {
        document.querySelectorAll("#gloss-coach-beacon, [data-gloss-coach-beacon]").forEach(function (el) {
          el.remove();
        });
      }
    }

    function describeChartInteractability(crys, svg, surfaceType) {
      if (surfaceType === "figure-graph") {
        return {
          kind: "graph",
          text: "单击任意卡片查看演进详情，点击「打开大图」进入交互分析；拖动卡片可自由排布",
        };
      }
      if (surfaceType === "manuscript-plate") {
        return {
          kind: "plate",
          text: "点击任意子图的数据点、进化支或下方图注胶囊，全组图自动同步聚光溯源",
        };
      }
      if (surfaceType === "scrolly-story") {
        return {
          kind: "story",
          text: "点击左侧步骤切换研究视角，右侧所有图表均支持直接悬停与点击查看原始数值",
        };
      }
      if (!crys) {
        return {
          kind: "default",
          text: "拖入本地 .gloss 图表目录即可开始交互探索与审阅",
        };
      }
      var caps = (typeof ensureCrystalCapabilities === "function") ? ensureCrystalCapabilities(crys) : (crys.capabilities || {});
      var hasTrees = Boolean((crys.treeIndex && crys.treeIndex.trees && crys.treeIndex.trees.length) || caps.has_trees);
      if (hasTrees && caps.has_matrix_2d) {
        return {
          kind: "heatmap_tree",
          text: "点击热图格子查单值，点击聚类树圆点可整簇聚光并对比表达分布；Shift+拖拽可框选",
        };
      }
      if (hasTrees) {
        return {
          kind: "tree",
          text: "点击末端样本或内部节点圆圈可整支聚光并对比亚簇指标；点击「框选」可批量查看明细",
        };
      }
      if (caps.has_matrix_2d) {
        return {
          kind: "matrix",
          text: "悬停或点击任意热图格子查看数值与样本分布，按住 Shift+拖拽可框选子矩阵",
        };
      }
      // Check spatial / polygon marks (e.g., Visium HD geom_sf)
      var isSpatialPoly = false;
      var tbl = crys.primaryTableId && crys.tables && crys.tables[crys.primaryTableId];
      if (tbl && tbl.cols) {
        isSpatialPoly = tbl.cols.some(function (c) {
          return /^(spatial_domain|tissue_x_um|tissue_y_um|geometry|geom_wkt)$/i.test(c);
        });
      }
      var hasLegend = Boolean(svg && svg.querySelector && svg.querySelector("[data-gloss-legend-group]"));
      var legendClause = hasLegend ? "，点击图例一键筛整组" : "";
      if (isSpatialPoly) {
        return {
          kind: "spatial",
          text: "悬停或单击任意空间微区/细胞多边形查原始数值" + legendClause + "，按住 Shift+拖拽可框选局部区域",
        };
      }
      var isDense = Boolean((svg && svg.__glossDense) || (caps && caps.n_data_marks >= 400));
      if (isDense) {
        return {
          kind: "dense_scatter",
          text: "悬停或单击细胞点查看原始指标" + legendClause + "，按住 Shift+拖拽可框选细胞群",
        };
      }
      return {
        kind: "default",
        text: "悬停或单击图中数据点" + (hasLegend ? "与图例" : "") + "查看原始数值，按住 Shift+拖拽可框选对比明细",
      };
    }

    function renderCanvasHintBar(hostEl, crys, opts) {
      if (!hostEl) return null;
      var o = opts || {};
      // Clean any previous hint bar in this host
      hostEl.querySelectorAll(":scope > .gloss-hint-bar").forEach(function (n) { n.remove(); });
      if (typeof state !== "undefined" && state && state.hintBarDismissed) return null;

      var info = describeChartInteractability(crys, o.svg || null, o.surface || (typeof state !== "undefined" ? state.activeSurface : "workbench"));
      var bar = document.createElement("div");
      bar.className = "gloss-hint-bar" + (o.compact ? " is-compact" : "");
      bar.setAttribute("role", "note");
      bar.setAttribute("data-hint-kind", info.kind);
      bar.innerHTML =
        '<span class="gloss-hint-dot" aria-hidden="true"></span>' +
        '<span class="gloss-hint-txt">' + escHtml(info.text) + "</span>" +
        '<div class="gloss-hint-acts">' +
          '<button class="gloss-hint-tour" data-gloss-tour="1" type="button" title="启动 3 步交互引导">3 步引导</button>' +
          '<button class="gloss-hint-close" data-gloss-hint-dismiss="1" type="button" title="不再显示操作提示" aria-label="关闭提示">×</button>' +
        "</div>";

      var tourBtn = bar.querySelector("[data-gloss-tour]");
      if (tourBtn) {
        tourBtn.addEventListener("click", function (ev) {
          ev.stopPropagation();
          startTour();
        });
      }
      var closeBtn = bar.querySelector("[data-gloss-hint-dismiss]");
      if (closeBtn) {
        closeBtn.addEventListener("click", function (ev) {
          ev.stopPropagation();
          if (typeof state !== "undefined" && state) state.hintBarDismissed = true;
          if (typeof savePreferences === "function") savePreferences();
          if (typeof document !== "undefined") {
            document.querySelectorAll(".gloss-hint-bar").forEach(function (n) { n.remove(); });
          }
        });
      }

      if (o.prepend && hostEl.firstChild) {
        hostEl.insertBefore(bar, hostEl.firstChild);
      } else {
        hostEl.appendChild(bar);
      }
      return bar;
    }

    function _pickBeaconAnchor(crys, svg) {
      if (!crys || !svg) return null;
      var vbStr = String(svg.getAttribute("viewBox") || "").trim();
      var vb = vbStr ? vbStr.split(/\s+/).map(Number) : [0, 0, crys.widthPt || 500, crys.heightPt || 400];
      var vx = isFinite(vb[0]) ? vb[0] : 0;
      var vy = isFinite(vb[1]) ? vb[1] : 0;
      var vw = (isFinite(vb[2]) && vb[2] > 10) ? vb[2] : (crys.widthPt || 500);
      var vh = (isFinite(vb[3]) && vb[3] > 10) ? vb[3] : (crys.heightPt || 400);
      var targetX = vx + vw * 0.45;
      var targetY = vy + vh * 0.48;

      // Priority 1: Dense scatter layer real point nearest visual center
      if (svg.__glossDense && svg.__glossDense.layers && svg.__glossDense.layers.length) {
        var lay = svg.__glossDense.layers[0];
        var pts = lay && lay.pts;
        if (pts && pts.length) {
          var bestP = null, bestD = Infinity;
          var stride = Math.max(1, Math.floor(pts.length / 400));
          for (var i = 0; i < pts.length; i += stride) {
            var p = pts[i];
            if (!p || !isFinite(p.cx) || !isFinite(p.cy)) continue;
            var d = Math.hypot(p.cx - targetX, p.cy - targetY);
            if (d < bestD) { bestD = d; bestP = p; }
          }
          if (bestP) return { x: bestP.cx, y: bestP.cy, label: "点这里查细胞数据", vw: vw, vh: vh, vx: vx, vy: vy };
        }
      }

      // Priority 2: Tree internal node in viewport
      if (crys.treeIndex && crys.treeIndex.trees && crys.treeIndex.trees.length) {
        var nodes = crys.treeIndex.trees[0].nodes || [];
        var inView = nodes.filter(function (n) { return n && n.inViewport && isFinite(n.cx) && isFinite(n.cy) && n.nMembers >= 2; });
        if (inView.length) {
          inView.sort(function (a, b) {
            return Math.hypot(a.cx - targetX, a.cy - targetY) - Math.hypot(b.cx - targetX, b.cy - targetY);
          });
          return { x: inView[0].cx, y: inView[0].cy, label: "点节点整支聚光", vw: vw, vh: vh, vx: vx, vy: vy };
        }
      }

      // Priority 3: Standard vector data_mark near center
      var bestEm = null, bestEmD = Infinity;
      var eids = Object.keys(crys.elMeta || {});
      var step = Math.max(1, Math.floor(eids.length / 500));
      for (var k = 0; k < eids.length; k += step) {
        var em = crys.elMeta[eids[k]];
        if (!em || em.semantic_role !== "data_mark" || !em.center) continue;
        var cx = em.center[0], cy = em.center[1];
        if (!isFinite(cx) || !isFinite(cy)) continue;
        if (cx < vx + vw * 0.08 || cx > vx + vw * 0.92 || cy < vy + vh * 0.08 || cy > vy + vh * 0.92) continue;
        var ed = Math.hypot(cx - targetX, cy - targetY);
        if (ed < bestEmD) { bestEmD = ed; bestEm = em; }
      }
      if (bestEm) {
        return { x: bestEm.center[0], y: bestEm.center[1], label: "点这里查原始数值", vw: vw, vh: vh, vx: vx, vy: vy };
      }
      return null;
    }

    function renderCoachBeacon(crys, svg) {
      if (!crys || !svg) return null;
      var prev = svg.querySelector("#gloss-coach-beacon");
      if (prev) prev.remove();
      if (hasSeenCoach()) return null;
      if (typeof state !== "undefined" && state) {
        if ((state.selectedEntities && state.selectedEntities.length) || state.selectedMark || state.activeClade) return null;
      }

      var anchor = _pickBeaconAnchor(crys, svg);
      if (!anchor) return null;

      var ns = "http://www.w3.org/2000/svg";
      var scale = Math.max(0.7, Math.min(1.6, anchor.vw / 480));
      var rDot = 4.2 * scale;
      var rRing = 11.5 * scale;
      var fontSize = 9.5 * scale;
      var pillW = (anchor.label.length * 9.8 + 16) * scale;
      var pillH = 19 * scale;
      var goLeft = anchor.x > anchor.vx + anchor.vw * 0.65;
      var px = goLeft ? (anchor.x - pillW - 10 * scale) : (anchor.x + 10 * scale);
      var py = Math.max(anchor.vy + 6, Math.min(anchor.vy + anchor.vh - pillH - 6, anchor.y - pillH / 2));

      var g = document.createElementNS(ns, "g");
      g.setAttribute("id", "gloss-coach-beacon");
      g.setAttribute("data-gloss-coach-beacon", "1");
      g.setAttribute("class", "gloss-coach-beacon");
      g.setAttribute("pointer-events", "none");

      var ring = document.createElementNS(ns, "circle");
      ring.setAttribute("class", "gloss-beacon-ring");
      ring.setAttribute("cx", anchor.x.toFixed(2));
      ring.setAttribute("cy", anchor.y.toFixed(2));
      ring.setAttribute("r", rRing.toFixed(2));
      ring.setAttribute("fill", "rgba(29, 78, 137, 0.16)");
      ring.setAttribute("stroke", "#1d4e89");
      ring.setAttribute("stroke-width", (1.4 * scale).toFixed(2));
      g.appendChild(ring);

      var dot = document.createElementNS(ns, "circle");
      dot.setAttribute("class", "gloss-beacon-dot");
      dot.setAttribute("cx", anchor.x.toFixed(2));
      dot.setAttribute("cy", anchor.y.toFixed(2));
      dot.setAttribute("r", rDot.toFixed(2));
      dot.setAttribute("fill", "#1d4e89");
      dot.setAttribute("stroke", "#ffffff");
      dot.setAttribute("stroke-width", (1.3 * scale).toFixed(2));
      g.appendChild(dot);

      var rect = document.createElementNS(ns, "rect");
      rect.setAttribute("x", px.toFixed(2));
      rect.setAttribute("y", py.toFixed(2));
      rect.setAttribute("width", pillW.toFixed(2));
      rect.setAttribute("height", pillH.toFixed(2));
      rect.setAttribute("rx", (pillH / 2).toFixed(2));
      rect.setAttribute("fill", "#131822");
      rect.setAttribute("fill-opacity", "0.90");
      g.appendChild(rect);

      var txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", (px + pillW / 2).toFixed(2));
      txt.setAttribute("y", (py + pillH * 0.68).toFixed(2));
      txt.setAttribute("text-anchor", "middle");
      txt.setAttribute("fill", "#ffffff");
      txt.setAttribute("font-size", fontSize.toFixed(2));
      txt.setAttribute("font-weight", "600");
      txt.setAttribute("font-family", "-apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif");
      txt.textContent = anchor.label;
      g.appendChild(txt);

      svg.appendChild(g);
      return g;
    }

    /* Build lazy map of discrete categorical values -> matching entity tokens in crys */
    function _getLegendGroupIndex(crys) {
      if (!crys) return {};
      if (crys._legendGroupIndex) return crys._legendGroupIndex;
      var idx = {};

      // 1. Direct group tokens already indexed in crys.entityToMarks (with >= 2 marks)
      if (crys.entityToMarks) {
        Object.keys(crys.entityToMarks).forEach(function (tok) {
          var arr = crys.entityToMarks[tok];
          if (!tok || !arr || arr.length < 2) return;
          if (/^[\d.+\-eE%,\s]+$/.test(tok)) return;
          idx[tok] = { tokens: [tok], count: arr.length, source: "entity" };
        });
      }

      // 2. Discrete categorical columns in primaryTableId (<= 24 unique values)
      var tid = crys.primaryTableId;
      var tbl = tid && crys.tables && crys.tables[tid];
      if (tbl && tbl.rows && tbl.rows.length >= 2 && tbl.cols) {
        var rows = tbl.rows;
        var entityCol = null;
        if (crys.assetMap && crys.assetMap.entities) {
          for (var ei = 0; ei < crys.assetMap.entities.length; ei++) {
            var ent = crys.assetMap.entities[ei];
            var b0 = (ent.bindings || []).find(function (b) { return b && b.unique && tbl.cols.indexOf(b.column) >= 0; });
            if (b0) { entityCol = b0.column; break; }
          }
        }
        if (!entityCol) {
          entityCol = tbl.cols.find(function (c) {
            return /^(cell_id|sample_id|spot_id|label|row_label|strain|gene|barcode|id)$/i.test(c);
          }) || null;
        }

        tbl.cols.forEach(function (col) {
          if (col === entityCol) return;
          if (typeof isHiddenGeomField === "function" && isHiddenGeomField(col, rows[0] ? rows[0][col] : "")) return;
          var groups = {};
          var nUniq = 0;
          var tooMany = false;
          for (var ri = 0; ri < rows.length; ri++) {
            var r = rows[ri];
            var v = String(r[col] !== undefined && r[col] !== null ? r[col] : "").trim();
            if (!v || v === "NA" || v === "NaN" || /^[\d.+\-eE%,\s]+$/.test(v)) continue;
            if (!groups[v]) {
              nUniq++;
              if (nUniq > 28) { tooMany = true; break; }
              groups[v] = [];
            }
            if (entityCol && r[entityCol]) groups[v].push(String(r[entityCol]).trim());
            else groups[v].push(v);
          }
          if (tooMany || nUniq < 2) return;
          Object.keys(groups).forEach(function (val) {
            if (!idx[val] && groups[val].length >= 2) {
              var toks = entityCol ? groups[val] : [val];
              idx[val] = { tokens: toks, count: groups[val].length, col: col, source: "table" };
            }
          });
        });
      }

      crys._legendGroupIndex = idx;
      return idx;
    }

    var NON_LEGEND_ROLES = {
      data_mark: true,
      data_label: true,
      plot_title: true,
      plot_subtitle: true,
      plot_caption: true,
      axis_title: true,
      axis_text: true,
      panel_strip: true,
    };

    function wireInteractiveLegend(crys, svg) {
      if (!crys || !svg) return 0;
      var groupIdx = _getLegendGroupIndex(crys);
      var groupKeys = Object.keys(groupIdx);
      if (!groupKeys.length) return 0;

      var wiredCount = 0;
      var textNodes = svg.querySelectorAll("text");
      for (var i = 0; i < textNodes.length; i++) {
        var node = textNodes[i];
        if (node.closest && (node.closest("#gloss-user-callouts") || node.closest("#gloss-comments-overlay") || node.closest("#gloss-coach-beacon"))) continue;
        if (node.getAttribute("data-gloss-legend-wired") === "1") continue;

        var eid = node.getAttribute("data-gloss-el");
        var em = eid && crys.elMeta ? crys.elMeta[eid] : null;
        if (em && em.is_halo_clone) continue;
        if (em && NON_LEGEND_ROLES[em.semantic_role]) continue;

        var rawTxt = String(node.textContent || "").trim();
        if (!rawTxt || rawTxt.length > 64) continue;
        var grp = groupIdx[rawTxt];
        if (!grp) continue;

        node.setAttribute("data-gloss-legend-wired", "1");
        node.setAttribute("data-gloss-legend-group", rawTxt);
        node.classList.add("gloss-legend-hit");
        node.style.cursor = "pointer";
        wiredCount++;

        (function (txtNode, labelTxt, info) {
          txtNode.addEventListener("mouseenter", function () {
            if (typeof state !== "undefined" && state && state.uiMode === "edit") return;
            txtNode.classList.add("is-hovered");
            var colLabel = info.col && typeof GlossHumanizer !== "undefined"
              ? GlossHumanizer.humanizeColumn(info.col, crys)
              : "图例分组";
            if (typeof showHoverHud === "function") {
              showHoverHud({
                dotColor: "#1d4e89",
                title: labelTxt,
                kvs: [[colLabel, info.count + " 个样本"]],
                badge: "点击聚光整组",
              });
            }
            if (typeof state !== "undefined" && state && typeof updateAllStageHighlights === "function") {
              state.hoveredClade = null;
              state.hoveredEntities = info.tokens.slice(0, 200);
              updateAllStageHighlights({ hoverOnly: true });
            }
          });
          txtNode.addEventListener("mouseleave", function () {
            txtNode.classList.remove("is-hovered");
            if (typeof hideHoverHud === "function") hideHoverHud();
            if (typeof state !== "undefined" && state && typeof updateAllStageHighlights === "function") {
              state.hoveredEntities = [];
              updateAllStageHighlights({ hoverOnly: true });
            }
          });
          txtNode.addEventListener("mousedown", function (ev) {
            if (typeof state !== "undefined" && state && state.uiMode === "edit") return;
            if (ev.button !== 0 || ev.shiftKey) return;
            ev.stopPropagation();
          });
          txtNode.addEventListener("click", function (ev) {
            if (typeof state !== "undefined" && state && state.uiMode === "edit") return;
            ev.stopPropagation();
            markCoached();
            if (typeof setSelection === "function") {
              state.activeFigId = crys.figure_id;
              var curSel = (state.selectedEntities || []);
              var sameSingle = info.tokens.length === 1 && curSel.length === 1 && curSel[0] === info.tokens[0];
              if (sameSingle && typeof clearSelection === "function") {
                clearSelection();
              } else {
                setSelection(info.tokens.slice(0, 200), { openInspect: true });
                if (typeof showToast === "function") {
                  showToast("已聚光图例分组「" + labelTxt + "」(" + info.count + " 项)");
                }
              }
            }
          });
        })(node, rawTxt, grp);
      }
      return wiredCount;
    }

    function _isVisibleEl(el) {
      if (!el || !el.getBoundingClientRect) return false;
      var r = el.getBoundingClientRect();
      return r.width > 4 && r.height > 4;
    }

    function buildTourSteps() {
      var surf = (typeof state !== "undefined" && state) ? state.activeSurface : "workbench";
      var steps = [];

      if (surf === "workspace") {
        var figPane = document.querySelector('.ws-group .ws-fig-stage, .ws-group .ws-body');
        if (_isVisibleEl(figPane)) {
          steps.push({
            element: figPane,
            popover: {
              title: "① 点图查数，拖动框选",
              description: "点击数据点或图例即可高亮。使用框选工具或按住 Shift 拖动，可查看多条记录。",
              side: "right",
              align: "center",
            },
          });
        }
        var tblOrTabs = document.querySelector(".ws-tabbar") || document.querySelector(".ws-grammar-bar");
        if (_isVisibleEl(tblOrTabs)) {
          steps.push({
            element: tblOrTabs,
            popover: {
              title: "② 自由分屏与自适应宽表",
              description: "拖动标签可上下或左右分屏，拖动分隔线可调整比例。窄屏可在顶部切换窗格。",
              side: "bottom",
              align: "start",
            },
          });
        }
      } else if (surf === "figure-graph") {
        var fgNode = document.querySelector(".rg-node") || document.querySelector(".rg-viewport");
        if (_isVisibleEl(fgNode)) {
          steps.push({
            element: fgNode,
            popover: {
              title: "① 跨图演化与因果关系图",
              description: "单击卡片查看版本演进与符号反转告警，点击卡片底部「打开大图」进入交互分析；支持拖拽排布卡片。",
              side: "right",
              align: "center",
            },
          });
        }
      } else if (surf === "manuscript-plate") {
        var platePanel = document.querySelector(".plate-panel");
        if (_isVisibleEl(platePanel)) {
          steps.push({
            element: platePanel,
            popover: {
              title: "① 多面板跨图聚光联动",
              description: "点击任意子图的数据点或下方活体图注里的基因/样本胶囊，所有关联子图会同步高亮定位。",
              side: "bottom",
              align: "center",
            },
          });
        }
      } else {
        // Workbench default
        var stageTarget = document.querySelector(".crystal-board") || document.getElementById("stage-viewport");
        if (_isVisibleEl(stageTarget)) {
          steps.push({
            element: stageTarget,
            popover: {
              title: "① 直接点击图元查原始数值",
              description: "点选图中标记，再点「查数」查看对应记录。图中可用的操作取决于原文件保留的数据。",
              side: "right",
              align: "center",
            },
          });
        }
        var dockTarget = document.getElementById("btn-stage-table");
        if (!_isVisibleEl(dockTarget)) dockTarget = document.getElementById("btn-stage-inspect");
        if (_isVisibleEl(dockTarget)) {
          steps.push({
            element: dockTarget,
            popover: {
              title: "② 选区和数据表",
              description: "底栏显示当前选区。图表附带数据表时，点击「数据表」可搜索样本并在图中定位。",
              side: "left",
              align: "start",
            },
          });
        }
      }

      var pillTarget = document.getElementById("stage-pill");
      if (_isVisibleEl(pillTarget)) {
        steps.push({
          element: pillTarget,
          popover: {
            title: "③ 框选对比、图钉批注与导出",
            description: "用「框选」圈出多个样本，或用「批注」在图中留下意见。右上角可导出图片和批注回执。",
            side: "top",
            align: "center",
          },
        });
      } else {
        var topRight = document.getElementById("btn-export-open");
        if (_isVisibleEl(topRight)) {
          steps.push({
            element: topRight,
            popover: {
              title: "③ 随时切换视图与无损导出",
              description: "从顶栏切换视图，或导出矢量 SVG、高清 PNG 和批注回执。",
              side: "bottom",
              align: "end",
            },
          });
        }
      }

      return steps.slice(0, 3);
    }

    function startTour() {
      markCoached();
      var driverFn = (typeof window !== "undefined" && window.__glossVendor && window.__glossVendor.driver) || null;
      if (!driverFn && typeof GlossChunkLoader !== "undefined" && GlossChunkLoader.hasChunk("driver") && !GlossChunkLoader.isLoaded("driver")) {
        GlossChunkLoader.ensure("driver").then(function (ok) {
          if (ok) startTour();
        });
        return true;
      }
      var steps = buildTourSteps();
      if (!driverFn || !steps.length) {
        if (typeof showToast === "function") {
          showToast("提示：单击图中的数据点、图例或树节点查真值，Shift+拖拽可框选对比");
        }
        return false;
      }
      try {
        var drv = driverFn({
          showProgress: true,
          animate: true,
          overlayOpacity: 0.42,
          stagePadding: 8,
          stageRadius: 10,
          popoverClass: "gloss-driver-pop",
          nextBtnText: "下一步",
          prevBtnText: "上一步",
          doneBtnText: "开始探索",
          progressText: "{{current}} / {{total}}",
          steps: steps,
        });
        drv.drive();
        return true;
      } catch (e) {
        if (typeof showToast === "function") {
          showToast("提示：单击图中的数据点、图例或树节点查真值，Shift+拖拽可框选对比");
        }
        return false;
      }
    }

    return {
      hasSeenCoach: hasSeenCoach,
      markCoached: markCoached,
      describeChartInteractability: describeChartInteractability,
      renderCanvasHintBar: renderCanvasHintBar,
      renderCoachBeacon: renderCoachBeacon,
      wireInteractiveLegend: wireInteractiveLegend,
      buildTourSteps: buildTourSteps,
      startTour: startTour,
    };
  })();
