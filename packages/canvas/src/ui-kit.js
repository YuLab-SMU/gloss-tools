  /* ===== GLOSS SCIENTIFIC UI KIT (Zero-Dependency Primitives for Living Grammar) ===== */

  var GK_CAT_PALETTE = ["#1d4e89", "#0d684c", "#d97706", "#a61e2a", "#573698", "#0284c7", "#4f46e5", "#64748b"];

  /* O(log N) upper-bound binary search percentile rank (safe for 50k+ cell hover HUD) */
  function gkPercentileRank(sorted, val) {
    if (!sorted || !sorted.length || val === null || val === undefined || !isFinite(val)) return null;
    var lo = 0, hi = sorted.length;
    while (lo < hi) {
      var mid = (lo + hi) >>> 1;
      if (sorted[mid] <= val) lo = mid + 1;
      else hi = mid;
    }
    return Math.round((lo / sorted.length) * 100);
  }

  function gkFmtNum(v) {
    if (v === null || v === undefined || !isFinite(v)) return "—";
    var a = Math.abs(v);
    if (a === 0) return "0";
    if (a >= 1000 || a < 0.001) return v.toExponential(2);
    if (a >= 100) return v.toFixed(1);
    if (a >= 10) return v.toFixed(2);
    return v.toFixed(3).replace(/0+$/, "").replace(/\.$/, "");
  }

  /* Inline SVG Quantile Sparkline Histogram (static bins cached per sorted cohort -> <0.02ms per hover!) */
  function gkRenderQuantileSparkSvg(sorted, curVal, opts) {
    if (!sorted || sorted.length < 4) return "";
    var o = opts || {};
    var w = o.width || 66, h = o.height || 16, bins = o.bins || 10;
    var lo = sorted[0], hi = sorted[sorted.length - 1];
    if (hi <= lo) return "";
    var cacheKey = w + "x" + h + ":" + bins;
    var baseMarkup = sorted.__gkSparkCache && sorted.__gkSparkCache[cacheKey];
    if (!baseMarkup) {
      var counts = new Array(bins).fill(0);
      var invSpan = bins / (hi - lo);
      for (var s = 0; s < sorted.length; s++) {
        var idx = Math.floor((sorted[s] - lo) * invSpan);
        if (idx < 0) idx = 0;
        else if (idx >= bins) idx = bins - 1;
        counts[idx]++;
      }
      var maxC = Math.max.apply(null, counts) || 1;
      var bw = (w - 2) / bins;
      var rects = counts.map(function (c, i) {
        var bh = Math.max(1.2, (c / maxC) * (h - 3));
        var x = 1 + i * bw;
        var y = h - 1 - bh;
        return '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + Math.max(1, bw - 1).toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="1" fill="currentColor" opacity="0.26"/>';
      }).join("");
      var med = gkQuantile(sorted, 0.5);
      var medX = 1 + ((med - lo) / (hi - lo)) * (w - 2);
      var medLine = '<line x1="' + medX.toFixed(1) + '" y1="1" x2="' + medX.toFixed(1) + '" y2="' + (h - 1) + '" stroke="currentColor" stroke-width="1" stroke-dasharray="1.5,1.5" opacity="0.5"/>';
      baseMarkup = rects + medLine;
      if (!sorted.__gkSparkCache) sorted.__gkSparkCache = {};
      sorted.__gkSparkCache[cacheKey] = baseMarkup;
    }

    var pin = "";
    if (curVal !== null && curVal !== undefined && isFinite(curVal)) {
      var clamped = Math.max(lo, Math.min(hi, curVal));
      var cx = 1 + ((clamped - lo) / (hi - lo)) * (w - 2);
      pin = '<line x1="' + cx.toFixed(1) + '" y1="0.5" x2="' + cx.toFixed(1) + '" y2="' + (h - 0.5) + '" stroke="var(--accent)" stroke-width="1.8"/>' +
            '<circle cx="' + cx.toFixed(1) + '" cy="3" r="2.2" fill="var(--accent)"/>';
    }
    return '<svg width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + " " + h + '" aria-hidden="true">' + baseMarkup + pin + "</svg>";
  }

  /* GroupContrastCard with strict Sample-Size Gate: n >= 3 -> Group Contrast; n < 3 -> Individual Quantile Pin */
  function gkBuildGroupContrastCard(crys, selectedRows, allRows, fields, opts) {
    var o = opts || {};
    var minN = o.minGroupN || 3;
    var fList = (fields || []).slice(0, 3);
    if (!fList.length || !allRows || allRows.length < 4 || !selectedRows || !selectedRows.length) return null;

    var selSet = new Set(selectedRows);
    var bgRows = allRows.filter(function (r) { return !selSet.has(r); });
    var isGroup = selectedRows.length >= minN && bgRows.length >= 1;

    var rowsHtml = fList.map(function (fld) {
      var allS = gkSortedNums(allRows, fld);
      if (allS.length < 4) return "";
      var lo = allS[0], hi = allS[allS.length - 1];
      var span = Math.max(1e-9, hi - lo);
      var selS = gkSortedNums(selectedRows, fld);
      if (!selS.length) return "";

      var dispFld = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeColumn(fld, crys) : fld;
      if (!isGroup) {
        // Sample-size gate downgrade: n < 3 -> exact individual quantile pin (no fake group mean!)
        var v0 = selS[0];
        var pct = gkPercentileRank(allS, v0);
        return (
          '<div class="gk-metric-row">' +
            '<div class="gk-metric-top">' +
              '<span class="gk-metric-name" title="' + escHtml(fld) + '">' + escHtml(dispFld) + "</span>" +
              '<span class="gk-metric-delta">' + escHtml(gkFmtNum(v0)) + " · P" + pct + "</span>" +
            "</div>" +
            '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">' +
              gkRenderQuantileSparkSvg(allS, v0, { width: 150, height: 18, bins: 14 }) +
              '<span style="font-size:10px;color:var(--text-muted);font-family:var(--font-mono);">中位 ' + escHtml(gkFmtNum(gkQuantile(allS, 0.5))) + "</span>" +
            "</div>" +
          "</div>"
        );
      }

      var bgS = gkSortedNums(bgRows, fld);
      var selMed = gkQuantile(selS, 0.5);
      var bgMed = bgS.length ? gkQuantile(bgS, 0.5) : gkQuantile(allS, 0.5);
      var delta = selMed - bgMed;
      var selPct = Math.max(4, Math.min(100, ((selMed - lo) / span) * 100));
      var bgPct = Math.max(4, Math.min(100, ((bgMed - lo) / span) * 100));
      var deltaStr = (delta >= 0 ? "+" : "") + gkFmtNum(delta);
      return (
        '<div class="gk-metric-row">' +
          '<div class="gk-metric-top">' +
            '<span class="gk-metric-name" title="' + escHtml(fld) + '">' + escHtml(dispFld) + "</span>" +
            '<span class="gk-metric-delta">Δ中位 ' + escHtml(deltaStr) + "</span>" +
          "</div>" +
          '<div class="gk-dual-bar">' +
            '<div class="gk-bar-line"><span class="gk-bar-lbl">选中(' + selS.length + ')</span><div class="gk-bar-track"><div class="gk-bar-fill sel" style="width:' + selPct.toFixed(1) + '%;"></div></div><span class="gk-bar-val">' + escHtml(gkFmtNum(selMed)) + "</span></div>" +
            '<div class="gk-bar-line"><span class="gk-bar-lbl">其余(' + bgS.length + ')</span><div class="gk-bar-track"><div class="gk-bar-fill bg" style="width:' + bgPct.toFixed(1) + '%;"></div></div><span class="gk-bar-val">' + escHtml(gkFmtNum(bgMed)) + "</span></div>" +
          "</div>" +
        "</div>"
      );
    }).filter(Boolean).join("");

    if (!rowsHtml) return null;

    var card = document.createElement("div");
    card.className = "gk-card";
    card.setAttribute("data-gk-mark", isGroup ? "GroupContrastCard" : "QuantilePin");
    card.innerHTML =
      '<div class="gk-card-hdr">' +
        '<span class="gk-card-title"><span class="gk-tier-dot contrast"></span>' +
          (isGroup ? ("选区 vs 背景分布对比 (n=" + selectedRows.length + ")") : ("个体队列分位定位 (n=" + selectedRows.length + ")")) +
        "</span>" +
        '<span class="gk-scope-pill" title="基于当前图内嵌表即时计算，未重跑上游统计检验">即时探索口径</span>' +
      "</div>" +
      '<div class="gk-card-body">' + rowsHtml +
        (!isGroup ? '<div style="font-size:10.3px;color:var(--text-muted);">样本量不足 3 项，已自动切换为个体队列分位定位（避免小样本伪组间对比）。</div>' : "") +
      "</div>";
    return card;
  }

  /* Stepped Data Funnel & Silent-Drop Card */
  function gkBuildFunnelCard(crys) {
    if (!crys) return null;
    var facts = GlossTrust.rows(crys), hasMarkers = GlossTrust.markers(crys,facts).length > 0;
    var nDrops = Number(crys.dropXray?.n_unique_layer_drops || 0);
    if (!facts.up && !nDrops && !facts.oob) return null;

    var base = Math.max(facts.up, facts.input, 1);
    var steps = [];
    function step(label, val, cls) {
      if (val != null) steps.push({label:label, val:val, pct:Math.min(100,val / base * 100), cls:cls});
    }
    step("原始记录",facts.up,"");
    step("进入绘图",facts.input,"ok");
    step("图中点数",facts.drawn,"ok");
    if (!steps.length) step("各图层未绘出的记录",nDrops,"warn");

    var card = document.createElement("div");
    card.className = "gk-card";
    card.setAttribute("data-gk-mark", "FunnelStepBar");
    card.innerHTML =
      '<div class="gk-card-hdr">' +
        '<span class="gk-card-title"><span class="gk-tier-dot contrast"></span>绘图记录</span>' +
        '<button type="button" class="btn sm" data-gk-trust>核验明细</button>' +
      "</div>" +
      '<div class="gk-card-body">' +
        '<div class="gk-funnel-steps">' +
          steps.map(function (st) {
            return '<div class="gk-fstep"><div class="gk-fstep-hdr"><span>' + escHtml(st.label) + '</span><strong class="mono">' + st.val + "</strong></div>" +
              '<div class="gk-fstep-track"><div class="gk-fstep-fill ' + st.cls + '" style="width:' + st.pct.toFixed(1) + '%;"></div></div></div>';
          }).join("") +
        "</div>" +
        (facts.oob ? '<div class="chip-row"><span>' + facts.oob + ' 个数据点越界</span>' +
          (hasMarkers ? '<button class="btn sm" data-gk-xray type="button">' +
            (state.showOobXray ? "隐藏标记" : "在图边标出") + '</button>' : '') + '</div>' : '') +
      "</div>";

    card.querySelector("[data-gk-trust]").onclick = openTrustModal;
    var xBtn = card.querySelector("[data-gk-xray]");
    if (xBtn) {
      xBtn.addEventListener("click", function () {
        state.showOobXray = !state.showOobXray;
        updateStageToolButtons();
        updateAllStageHighlights();
        renderDock();
      });
    }
    return card;
  }

  /* Phylogeny / Dendrogram Clade Composition & Hierarchy Navigation Card */
  function gkBuildCladeCard(crys, cladeCtx) {
    if (!crys || !cladeCtx || !cladeCtx.members || !cladeCtx.members.length) return null;
    var members = cladeCtx.members;
    var memberSet = {};
    members.forEach(function (m) { memberSet[cleanToken(m)] = true; });

    // Resolve matching rows: prefer tree's own table_id (aplot/patchwork), then primaryTableId, then fallback anno_* / business tables (heatmap column dendrograms!)
    var candidateTids = [];
    if (cladeCtx.tableId && crys.tables[cladeCtx.tableId]) candidateTids.push(cladeCtx.tableId);
    if (crys.primaryTableId && crys.tables[crys.primaryTableId] && candidateTids.indexOf(crys.primaryTableId) < 0) {
      candidateTids.push(crys.primaryTableId);
    }
    Object.keys(crys.tables || {}).forEach(function (tid) {
      if (!isInternalBuiltTable(tid) && candidateTids.indexOf(tid) < 0) candidateTids.push(tid);
    });

    var tbl = null;
    var matchedRows = [];
    for (var ti = 0; ti < candidateTids.length; ti++) {
      var candTbl = crys.tables[candidateTids[ti]];
      if (!candTbl || !candTbl.rows || !candTbl.rows.length) continue;
      var hits = [];
      candTbl.rows.forEach(function (r) {
        var hit = false;
        Object.keys(r).forEach(function (k) {
          if (hit || isInternalGeomCol(k)) return;
          if (memberSet[cleanToken(r[k])]) hit = true;
        });
        if (hit) hits.push(r);
      });
      if (hits.length > matchedRows.length) {
        tbl = candTbl;
        matchedRows = hits;
        if (hits.length >= Math.min(members.length, 2)) break;
      }
    }

    // Identify declared unique/ID columns so 2-tip clades don't show label/ID as a fake "phenotype" bar
    var idCols = { label: true, id: true, row_label: true, sample_id: true, tip_label: true };
    ((crys.assetMap && crys.assetMap.entities) || []).forEach(function (ent) {
      if (ent && (ent.entity_role === "primary_key" || ent.entity_role === "sample" || ent.entity_role === "subject" || ent.entity_role === "gene")) {
        (ent.bindings || []).forEach(function (b) { if (b && b.column && b.unique) idCols[b.column] = true; });
      }
    });

    // Pick up to 2 informative categorical columns to summarize clade phenotype
    var compHtml = "";
    if (tbl && matchedRows.length >= 2) {
      var catCols = (tbl.cols || []).filter(function (c) {
        if (isInternalGeomCol(c) || idCols[c]) return false;
        var uniq = {};
        var numCnt = 0, nonEmpty = 0;
        matchedRows.forEach(function (r) {
          var v = String(r[c] || "").trim();
          if (!v || v === "NA") return;
          nonEmpty++;
          if (gkParseNum(v) !== null) numCnt++;
          uniq[v] = (uniq[v] || 0) + 1;
        });
        var nUniq = Object.keys(uniq).length;
        var maxAllowedUniq = matchedRows.length === 2 ? 2 : Math.min(8, matchedRows.length - 1);
        return nonEmpty >= 2 && numCnt < nonEmpty * 0.8 && nUniq >= 1 && nUniq <= maxAllowedUniq;
      }).slice(0, 2);

      compHtml = catCols.map(function (col) {
        var counts = {};
        matchedRows.forEach(function (r) {
          var v = String(r[col] || "").trim();
          if (v && v !== "NA") counts[v] = (counts[v] || 0) + 1;
        });
        var entries = Object.keys(counts).map(function (k) { return [k, counts[k]]; }).sort(function (a, b) { return b[1] - a[1]; });
        var tot = entries.reduce(function (s, e) { return s + e[1]; }, 0) || 1;
        var dispCol = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeColumn(col, crys) : col;
        return (
          '<div style="display:flex;flex-direction:column;gap:4px;">' +
            '<div style="font-size:11px;font-weight:600;color:var(--text-sec);" title="' + escHtml(col) + '">' + escHtml(dispCol) + " 亚簇构成</div>" +
            '<div class="gk-stack-bar">' +
              entries.map(function (e, i) {
                return '<div class="gk-stack-seg" style="width:' + ((e[1] / tot) * 100).toFixed(1) + '%;background:' + GK_CAT_PALETTE[i % GK_CAT_PALETTE.length] + ';" title="' + escHtml(e[0] + ": " + e[1]) + '"></div>';
              }).join("") +
            "</div>" +
            '<div class="gk-stack-legend">' +
              entries.map(function (e, i) {
                return '<span class="gk-leg-item"><span class="gk-leg-dot" style="background:' + GK_CAT_PALETTE[i % GK_CAT_PALETTE.length] + ';"></span>' + escHtml(e[0]) + " (" + e[1] + ")</span>";
              }).join("") +
            "</div>" +
          "</div>"
        );
      }).join("");
    }

    // Hierarchy navigation (jump UP to parent clade or DOWN into child sub-clades)
    var treeIdx = crys.treeIndex || null;
    var nodeRec = treeIdx && treeIdx.byNodeKey && treeIdx.byNodeKey[cladeCtx.nodeKey];
    var navBtns = [];
    if (nodeRec && nodeRec.parentKey && treeIdx.byNodeKey[nodeRec.parentKey]) {
      var pRec = treeIdx.byNodeKey[nodeRec.parentKey];
      navBtns.push(
        '<button class="gk-clade-nav-btn" data-gk-clade-jump="' + escHtml(pRec.nodeKey) + '" type="button" title="向上扩展至父分支">↑ 上级 · 节点 ' +
          escHtml(pRec.nodeId) + " (" + pRec.nMembers + ")</button>"
      );
    }
    if (nodeRec && nodeRec.internalChildKeys && nodeRec.internalChildKeys.length) {
      nodeRec.internalChildKeys.slice(0, 4).forEach(function (ck) {
        var cRec = treeIdx.byNodeKey[ck];
        if (!cRec) return;
        navBtns.push(
          '<button class="gk-clade-nav-btn" data-gk-clade-jump="' + escHtml(cRec.nodeKey) + '" type="button" title="下钻至子分支">↓ 子支 · 节点 ' +
            escHtml(cRec.nodeId) + " (" + cRec.nMembers + ")</button>"
        );
      });
    }
    var navHtml = navBtns.length ? ('<div class="gk-clade-nav">' + navBtns.join("") + "</div>") : "";

    // Concise structural metadata (height / branch length)
    var metaBits = [];
    if (cladeCtx.height !== null && cladeCtx.height !== undefined && isFinite(Number(cladeCtx.height))) {
      metaBits.push((cladeCtx.treeKind === "phylogeny" ? "高度 " : "聚类距 ") + gkFmtNum(Number(cladeCtx.height)));
    }
    if (cladeCtx.branchLength !== null && cladeCtx.branchLength !== undefined && isFinite(Number(cladeCtx.branchLength)) && Number(cladeCtx.branchLength) > 0) {
      metaBits.push("枝长 " + gkFmtNum(Number(cladeCtx.branchLength)));
    }
    var metaHtml = metaBits.length ? ('<div class="gk-clade-meta-row">' + metaBits.map(function (b) { return "<span>" + escHtml(b) + "</span>"; }).join("<span>·</span>") + "</div>") : "";

    var card = document.createElement("div");
    card.className = "gk-card";
    card.setAttribute("data-gk-mark", "CladeHotspots");
    var treeTools = typeof GlossTreeAnnotations !== "undefined" && state.uiMode === "review";
    card.innerHTML =
      '<div class="gk-card-hdr">' +
        '<span class="gk-card-title"><span class="gk-tier-dot contrast"></span>进化/聚类亚簇 · 节点 ' + escHtml(cladeCtx.nodeId || "") + " (" + members.length + " 成员)</span>" +
        '<button class="btn sm" data-gk-clr-clade="1" type="button">取消选择</button>' +
      "</div>" +
      '<div class="gk-card-body">' +
        (treeTools ? GlossTreeAnnotations.tools(crys,GlossTreeAnnotations.selected(crys,{clade:cladeCtx})) : "") +
        metaHtml +
        navHtml +
        compHtml +
        '<div class="chip-row">' +
          members.slice(0, 14).map(function (m) { return '<button class="chip" data-gk-ent="' + escHtml(m) + '" type="button" title="点击单独聚焦此成员">' + escHtml(m) + "</button>"; }).join("") +
          (members.length > 14 ? '<span class="chip">+' + (members.length - 14) + " 项</span>" : "") +
        "</div>" +
      "</div>";

    if (treeTools) GlossTreeAnnotations.bind(card,crys);
    var clr = card.querySelector("[data-gk-clr-clade]");
    if (clr) clr.addEventListener("click", function () { clearSelection(); });
    card.querySelectorAll("[data-gk-clade-jump]").forEach(function (b) {
      var targetKey = b.getAttribute("data-gk-clade-jump");
      var targetRec = treeIdx && treeIdx.byNodeKey && treeIdx.byNodeKey[targetKey];
      if (!targetRec) return;
      b.addEventListener("mouseenter", function () {
        if (typeof setHoveredTreeClade === "function") setHoveredTreeClade(crys, targetRec);
      });
      b.addEventListener("mouseleave", function () {
        if (typeof clearHoveredTreeClade === "function") clearHoveredTreeClade();
      });
      b.addEventListener("click", function () {
        if (typeof selectTreeClade === "function") selectTreeClade(crys, targetRec);
      });
    });
    card.querySelectorAll("[data-gk-ent]").forEach(function (b) {
      b.addEventListener("click", function () { setSelection([b.getAttribute("data-gk-ent")], { openInspect: true }); });
    });
    return card;
  }

  // The same figure-scoped browser is used in Analysis, story and split views.
  function gkBuildEpistemicBalanceCard(crys) {
    return GlossResearch.browser(crys);
  }

  /* Cross-Figure Entity Metro Strip */
  function gkBuildEntityMetroCard(entities) {
    if (!state.figureOrder || state.figureOrder.length < 2) return null;
    var ents = (entities || []).filter(Boolean);
    if (!ents.length) return null;

    var stops = state.figureOrder.map(function (fid, idx) {
      var c = state.crystals[fid];
      var h = findEntityHitsInCrystal(c, ents);
      var isPinned = state.stageFigIds.indexOf(fid) >= 0;
      return { fid: fid, label: getShortObjectLabel(c, idx), fullTitle: getLiveDisplayName(c), count: h.count, pinned: isPinned };
    });
    var hitCount = stops.filter(function (s) { return s.count > 0; }).length;
    if (!hitCount) return null;

    var card = document.createElement("div");
    card.className = "gk-card";
    card.setAttribute("data-gk-mark", "EntityMetroStrip");
    card.innerHTML =
      '<div class="gk-card-hdr">' +
        '<span class="gk-card-title"><span class="gk-tier-dot discourse"></span>跨图实体足迹流转 (' + hitCount + "/" + stops.length + " 图)</span>" +
        '<span class="gk-scope-pill">点击并排</span>' +
      "</div>" +
      '<div class="gk-card-body">' +
        '<div class="gk-metro-rail">' +
          stops.map(function (s) {
            return (
              '<button class="gk-metro-stop' + (s.count > 0 ? " hit" : "") + (s.pinned ? " pinned" : "") + '" data-gk-pin="' + escHtml(s.fid) + '" title="' + escHtml(s.fullTitle + (s.count ? (" · 命中 " + s.count + " 处") : " · 未出现")) + '" type="button">' +
                '<span class="gk-metro-dot">' + (s.count > 0 ? Math.min(99, s.count) : "·") + "</span>" +
                '<span class="gk-metro-lbl">' + escHtml(s.label) + "</span>" +
              "</button>"
            );
          }).join("") +
        "</div>" +
      "</div>";

    card.querySelectorAll("[data-gk-pin]").forEach(function (b) {
      b.addEventListener("click", function () {
        var fid = b.getAttribute("data-gk-pin");
        if (state.activeSurface === "workbench") {
          if (state.stageFigIds.indexOf(fid) < 0) toggleStagePin(fid);
          else setActiveFigure(fid, true);
        } else {
          setActiveFigure(fid, false);
        }
      });
    });
    return card;
  }

  /* Interactive CutoffGate Control Card (display_subset honest scope) */
  function gkBuildCutoffControlCard(selId, selSpec, curVal, matchInfo) {
    var field = selSpec.bind && selSpec.bind.field;
    var displayField = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeColumn(field,getActiveCrystal()) : field;
    var dom = selSpec.domain || [0, 1];
    var d0 = Number(dom[0]), d1 = Number(dom[1]);
    var step = selSpec.step || Number(((d1 - d0) / 40).toPrecision(2)) || 0.05;
    var op = selSpec.bind?.op || "gte";
    var opTxt = GLOSS_CUTOFF_OPERATORS[op];
    if (op === "eq") step = "any";
    function countText(info) {
      return "原表 " + info.matchedRows + " / " + info.totalRows + " 行 · " +
        Object.keys(info.matchedMarkEids).length + " 个绑定图元";
    }
    function cutoffText(value) {
      return displayField + " " + opTxt + " " + (op === "eq" ? String(value) : gkFmtNum(value));
    }

    var card = document.createElement("div");
    card.className = "gk-card";
    card.setAttribute("data-gk-mark", "ThresholdRule");
    if (!matchInfo || matchInfo.error || !Object.hasOwn(GLOSS_CUTOFF_OPERATORS, op)) {
      card.setAttribute("role", "alert");
      card.textContent = matchInfo?.error || "筛选不可用";
      return card;
    }
    card.innerHTML =
      '<div class="gk-card-hdr">' +
        '<span class="gk-card-title"><span class="gk-tier-dot contrast"></span>' + escHtml(selSpec.label || ((selSpec.bind && selSpec.bind.field) + " 阈值标尺")) + "</span>" +
        '<span class="gk-scope-pill" title="仅对当前图已入图图元执行退暗筛选，不删点、未重跑上游检验">仅高亮入图子集</span>' +
      "</div>" +
      '<div class="gk-card-body">' +
        '<div class="gk-cutoff-ctrl">' +
          '<div style="display:flex;justify-content:space-between;align-items:baseline;">' +
            '<span class="mono" title="' + escHtml(field) + '" style="font-size:11.5px;font-weight:700;color:var(--accent);">' + escHtml(cutoffText(curVal)) + "</span>" +
            '<span class="chip active" data-gk-cut-cnt="1" style="font-size:10.5px;">' + countText(matchInfo) + "</span>" +
          "</div>" +
          '<input type="' + (op === "eq" ? "number" : "range") + '" aria-label="' + escHtml(displayField + " 高亮阈值") + '" min="' + d0 + '" max="' + d1 + '" step="' + step + '" value="' + curVal + '" data-gk-cut-range="' + escHtml(selId) + '" />' +
          '<div class="gk-cutoff-meta"><span>' + escHtml(gkFmtNum(d0)) + "</span><span>其余点会变淡，数据保留</span><span>" + escHtml(gkFmtNum(d1)) + "</span></div>" +
        "</div>" +
      "</div>";

    var rng = card.querySelector("[data-gk-cut-range]");
    if (rng) {
      rng.addEventListener("input", function () {
        if (rng.value === "" || !rng.validity.valid) return;
        var nextV = Number(rng.value);
        state.grammarCutoffValues[selId] = nextV;
        var res = evaluateCutoffSelection(selId, selSpec, nextV);
        var lbl = card.querySelector(".mono");
        var cnt = card.querySelector("[data-gk-cut-cnt]");
        if (lbl) lbl.textContent = cutoffText(nextV);
        if (cnt && res) cnt.textContent = countText(res);
        updateAllStageHighlights();
        if (state.activeSurface === "manuscript-plate") renderPlateSurfaceHighlights();
      });
    }
    return card;
  }
