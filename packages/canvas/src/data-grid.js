  /* ===== ADAPTIVE SCIENTIFIC DATA GRID (`GlossDataGrid`) =====
   * Combines modular AG Grid Community (frozen primary column, 50k-row virtualization,
   * sorting, column filtering, CSV export, inline numeric bars & P-value badges) with
   * container-width adaptive Card Stream mode (< 520px) + one-click Fullscreen Modal.
   */

  var GlossDataGrid = (function () {
    var NARROW_BREAKPOINT_PX = 520;
    var _activeGridApis = []; // cleaned up on destroy/re-render

    function _getAgGrid() {
      return (typeof window !== "undefined" && window.__glossVendor && window.__glossVendor.agGrid) || null;
    }

    function _hCol(col, crys) {
      return (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeColumn(col, crys) : col;
    }

    function _fmtVal(val, col) {
      return (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.formatCellValue(val, col) : String(val === undefined || val === null ? "" : val);
    }

    function _isPCol(col) {
      return (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.isPValueColumn(col) : false;
    }

    function _isSigP(val) {
      return (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.isSignificantPValue(val) : false;
    }

    function _buildSelectedSet(crys) {
      var selSet = Object.create(null);
      if (typeof state === "undefined" || !state) return selSet;
      (state.selectedEntities || []).forEach(function (e) { selSet[String(e)] = true; });
      if (!state.selectedEntities.length && state.selectedMark && state.selectedMark.row) {
        Object.keys(state.selectedMark.row).forEach(function (k) {
          var v = cleanToken(state.selectedMark.row[k]);
          if (v && crys && ((crys.entityToMarks && crys.entityToMarks[v]) || (crys.entityToLabels && crys.entityToLabels[v]))) {
            selSet[v] = true;
          }
        });
      }
      return selSet;
    }

    function _extractRowEntity(rowObj, crys, orderedCols) {
      if (!rowObj) return null;
      var keys = orderedCols && orderedCols.length ? orderedCols : Object.keys(rowObj);
      for (var i = 0; i < keys.length; i++) {
        var k = keys[i];
        if (k === "_row_id" || k === "_raw_row_id") continue;
        var tok = cleanToken(rowObj[k]);
        if (tok && crys && ((crys.entityToMarks && crys.entityToMarks[tok]) || (crys.entityToLabels && crys.entityToLabels[tok]))) {
          return tok;
        }
      }
      return null;
    }

    function _rowMatchesSelection(rowObj, cols, selSet) {
      if (!rowObj || !selSet) return false;
      if (typeof GlossMembers !== "undefined" && GlossMembers.source(state.selectedMark)) return state.selectedMark.row === rowObj;
      for (var i = 0; i < cols.length; i++) {
        var tok = cleanToken(rowObj[cols[i]]);
        if (tok && selSet[tok]) return true;
      }
      return false;
    }

    function _buildAgTheme() {
      var ag = _getAgGrid();
      if (!ag || !ag.themeQuartz) return undefined;
      var isDark = typeof state !== "undefined" && state && state.theme === "dark";
      try {
        return ag.themeQuartz.withParams({
          backgroundColor: isDark ? "#12161f" : "#ffffff",
          foregroundColor: isDark ? "#eef1f6" : "#10141c",
          headerBackgroundColor: isDark ? "#181d28" : "#f4f5f7",
          headerTextColor: isDark ? "#b9c2d1" : "#3b4354",
          oddRowBackgroundColor: isDark ? "#141923" : "#fafbfc",
          rowHoverColor: isDark ? "rgba(103, 178, 248, 0.10)" : "rgba(29, 78, 137, 0.06)",
          selectedRowBackgroundColor: isDark ? "rgba(103, 178, 248, 0.18)" : "rgba(29, 78, 137, 0.11)",
          borderColor: isDark ? "#252d3d" : "#e2e6ee",
          accentColor: isDark ? "#67b2f8" : "#1d4e89",
          fontFamily: "-apple-system, BlinkMacSystemFont, 'Inter', 'PingFang SC', sans-serif",
          fontSize: 12,
          headerFontSize: 11.5,
          headerFontWeight: 600,
          rowHeight: 31,
          headerHeight: 33,
          cellHorizontalPadding: 10,
          wrapperBorderRadius: 6,
        });
      } catch (e) {
        return ag.themeQuartz;
      }
    }

    function _exportRowsAsCsv(rows, cols, crys, filename) {
      var escCsv = function (v) {
        var s = v === null || v === undefined ? "" : String(v);
        return /[",\n\r]/.test(s) ? ('"' + s.replace(/"/g, '""') + '"') : s;
      };
      var header = cols.map(function (c) { return escCsv(_hCol(c, crys)); }).join(",");
      var lines = [header];
      for (var i = 0; i < rows.length; i++) {
        var r = rows[i];
        lines.push(cols.map(function (c) { return escCsv(r[c]); }).join(","));
      }
      var blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
      if (typeof triggerDownload === "function") {
        triggerDownload(blob, filename || "gloss_table.csv");
      }
    }

    function _openColumnPickerPopover(anchorBtn, allCols, hiddenColSet, crys, onChange) {
      var existing = document.getElementById("gloss-col-picker-pop");
      if (existing) { existing.remove(); return; }

      var pop = document.createElement("div");
      pop.id = "gloss-col-picker-pop";
      pop.className = "gdg-col-popover";

      function paint() {
        var techOn = typeof state !== "undefined" && Boolean(state.showTechFields);
        pop.innerHTML =
          '<div class="gdg-col-pop-hdr">' +
            '<span>显示列管理 (' + (allCols.length - Object.keys(hiddenColSet).length) + "/" + allCols.length + ")</span>" +
            '<button class="btn sm" data-gdg-col-all="1" type="button">全选</button>' +
          "</div>" +
          '<label class="gdg-col-tech-row">' +
            '<input type="checkbox" data-gdg-tech-tog="1"' + (techOn ? " checked" : "") + " />" +
            '<span>显示原始代码字段名（开发者视角）</span>' +
          "</label>" +
          '<div class="gdg-col-list">' +
            allCols.map(function (c, idx) {
              var checked = !hiddenColSet[c];
              var human = _hCol(c, crys);
              var showRawSub = !techOn && human !== c;
              return '<label class="gdg-col-item">' +
                '<input type="checkbox" data-gdg-col="' + escHtml(c) + '"' + (checked ? " checked" : "") + (idx === 0 ? " disabled" : "") + " />" +
                '<span class="gdg-col-item-txt">' + escHtml(human) + (idx === 0 ? ' <em class="gdg-pin-tag">冻结首列</em>' : "") +
                  (showRawSub ? '<span class="gdg-col-raw">' + escHtml(c) + "</span>" : "") +
                "</span>" +
              "</label>";
            }).join("") +
          "</div>";

        var bAll = pop.querySelector("[data-gdg-col-all]");
        if (bAll) bAll.addEventListener("click", function () {
          Object.keys(hiddenColSet).forEach(function (k) { delete hiddenColSet[k]; });
          paint();
          onChange();
        });
        var tTog = pop.querySelector("[data-gdg-tech-tog]");
        if (tTog) tTog.addEventListener("change", function () {
          if (typeof state !== "undefined") state.showTechFields = Boolean(tTog.checked);
          paint();
          onChange(true);
        });
        pop.querySelectorAll("[data-gdg-col]").forEach(function (inp) {
          inp.addEventListener("change", function () {
            var col = inp.getAttribute("data-gdg-col");
            if (inp.checked) delete hiddenColSet[col];
            else hiddenColSet[col] = true;
            onChange();
          });
        });
      }

      paint();
      document.body.appendChild(pop);
      var rect = anchorBtn.getBoundingClientRect();
      var pw = 256, ph = Math.min(340, pop.offsetHeight || 280);
      var left = Math.max(8, Math.min(window.innerWidth - pw - 8, rect.right - pw));
      var top = rect.bottom + 6;
      if (top + ph > window.innerHeight - 10) top = Math.max(8, rect.top - ph - 6);
      pop.style.left = left + "px";
      pop.style.top = top + "px";

      setTimeout(function () {
        function onDocDown(ev) {
          if (!pop.isConnected) { document.removeEventListener("mousedown", onDocDown, true); return; }
          if (!pop.contains(ev.target) && ev.target !== anchorBtn && !anchorBtn.contains(ev.target)) {
            pop.remove();
            document.removeEventListener("mousedown", onDocDown, true);
          }
        }
        document.addEventListener("mousedown", onDocDown, true);
      }, 0);
    }

    function mountTableView(hostEl, crys, tableId, opts) {
      var o = opts || {};
      var tid = tableId || (crys && crys.primaryTableId);
      var tbl = (crys && tid && crys.tables && crys.tables[tid]) || null;
      var customRows = Array.isArray(o.rows) ? o.rows : null;
      var allRows = customRows || (tbl && tbl.rows) || [];
      var rawCols = Array.isArray(o.cols) ? o.cols : ((tbl && tbl.cols) || (allRows[0] ? Object.keys(allRows[0]) : []));

      hostEl.innerHTML = "";
      var preview = !customRows && tbl && (tbl._lazy || tbl.remoteStream);
      if (preview) {
        var loadButton = document.createElement("button");
        loadButton.type = "button";
        loadButton.className = "btn sm";
        loadButton.dataset.loadTable = tid;
        loadButton.textContent = "预览 " + allRows.length + " 行 · 载入全表";
        loadButton.onclick = async function () {
          loadButton.disabled = true;
          try {
            var fid = crys.figure_id, env = state.envelope;
            var entry = (env.project_crystals || {})[fid];
            if (!entry || entry.$ref_primary) entry = env;
            var path = "tables/" + tid + ".csv";
            var text = tbl._lazy ? await _decompressGzipBase64Text(entry.bundle_files[path]._lazyBase64) : await fetchTableText(fid, tid);
            if (state.crystals[fid] !== crys || !loadButton.isConnected) return;
            if (!text) throw new Error("缺少数据");
            var files = Object.assign({}, entry.bundle_files);
            files[path] = { text: text };
            var full = hydrateCrystal(Object.assign({}, entry, { figure_id: fid, bundle_files: files }));
            entry.bundle_files = files;
            // Retain edit history, drafts and linked widgets while upgrading row bindings.
            ["tables", "elMeta", "treeIndex", "entityToMarks", "entityToLabels"].forEach(function (k) { crys[k] = full[k]; });
            if (o.fullscreen) document.getElementById("btn-gdg-modal-close").click();
            if (stageTable && stageTable.crystal === crys) stageTable.tid = null;
            _destroyDockTableCtrl();
            renderAll();
            if (o.fullscreen) openFullscreenTableModal(crys, tid, { query: o.query });
          } catch (err) {
            loadButton.disabled = false;
            showToast("无法载入全表 · " + err.message);
          }
        };
        hostEl.appendChild(loadButton);
      }
      if (preview && !allRows.length) return { refreshSelection: function () {}, destroy: function () {} };
      if (!allRows.length || !rawCols.length) {
        hostEl.innerHTML = '<div class="muted-empty" style="margin:auto;">当前暂无可展示的数据记录</div>';
        return { refreshSelection: function () {}, destroy: function () {} };
      }

      var showInternalCols = Boolean(o.showInternalCols || (typeof state !== "undefined" && state.showInternalCols));
      var sampleRow = allRows[0] || {};
      var visibleBaseCols = rawCols.filter(function (c) {
        return showInternalCols || !isHiddenGeomField(c, sampleRow[c]);
      });
      if (!visibleBaseCols.length) visibleBaseCols = rawCols.slice();

      var ranked = (typeof GlossHumanizer !== "undefined")
        ? GlossHumanizer.rankTableColumns(visibleBaseCols, allRows, crys)
        : { primaryCol: visibleBaseCols[0], orderedCols: visibleBaseCols.slice(), numericRanges: {} };
      var orderedCols = ranked.orderedCols;
      if (typeof GlossBench !== "undefined" && GlossBench.active() && crys && tid === crys.primaryTableId) {
        orderedCols = GlossBench.columns(crys, orderedCols);
      }
      var numericRanges = ranked.numericRanges || {};

      var onlySelected = false;
      var viewState = {
        mode: o.initialMode || "auto", // "auto" | "cards" | "grid"
        query: String(o.query || ""),
        cardLimit: 40,
        expandedRows: new Set(),
        hiddenCols: {},
        gridApi: null,
        ro: null,
        destroyed: false,
      };

      var root = document.createElement("div");
      root.className = "gdg-root" + (o.compact ? " is-compact" : "") + (o.fullscreen ? " is-fullscreen" : "");

      // Toolbar
      var tb = document.createElement("div");
      tb.className = "gdg-toolbar";
      var canExpandFull = !o.fullscreen;
      tb.innerHTML =
        '<div class="gdg-tb-left">' +
          '<input class="input gdg-search" data-gdg-q="1" placeholder="搜索样本、基因或指标值…" value="' + escHtml(viewState.query) + '" />' +
          '<span class="gdg-count" data-gdg-cnt="1"></span>' +
        "</div>" +
        '<div class="gdg-tb-right">' +
          '<div class="gdg-mode-seg" role="group" aria-label="表格视图切换">' +
            '<button class="gdg-seg-btn" data-gdg-mode="cards" type="button" title="窄屏卡片摘要视图（免横滚）">卡片</button>' +
            '<button class="gdg-seg-btn" data-gdg-mode="grid" type="button" title="专业冻结列宽表视图（AG Grid）">宽表</button>' +
          "</div>" +
          '<button class="btn sm" data-gdg-cols="1" type="button" title="选择显示列或切换原始字段名">列设置</button>' +
          '<button class="btn sm" data-gdg-csv="1" type="button" title="导出当前数据为 CSV">导出</button>' +
          (canExpandFull ? '<button class="btn sm accent" data-gdg-full="1" type="button" title="在宽屏弹窗中查看完整冻结列宽表">全屏宽表</button>' : "") +
        "</div>";

      if (preview) {
        tb.querySelector(".gdg-tb-right").prepend(loadButton);
        tb.querySelector("[data-gdg-csv]").textContent = "导出预览";
      }
      var body = document.createElement("div");
      body.className = "gdg-body";

      root.appendChild(tb);
      root.appendChild(body);
      hostEl.appendChild(root);

      function getEffectiveMode() {
        if (viewState.mode === "cards" || viewState.mode === "grid") return viewState.mode;
        if (o.fullscreen) return "grid";
        var w = hostEl.clientWidth || root.clientWidth || 380;
        return w < NARROW_BREAKPOINT_PX ? "cards" : "grid";
      }

      function getActiveCols() {
        var list = orderedCols.filter(function (c) { return !viewState.hiddenCols[c]; });
        return list.length ? list : [orderedCols[0]];
      }

      function getFilteredRows() {
        var q = viewState.query.trim().toLowerCase();
        if (!q) return allRows;
        var cols = getActiveCols();
        return allRows.filter(function (r) {
          for (var i = 0; i < cols.length; i++) {
            var v = r[cols[i]];
            if (v !== undefined && v !== null && String(v).toLowerCase().indexOf(q) >= 0) return true;
          }
          return false;
        });
      }

      function destroyGridApi() {
        if (viewState.gridApi) {
          try { viewState.gridApi.destroy(); } catch (e) {}
          var ix = _activeGridApis.indexOf(viewState.gridApi);
          if (ix >= 0) _activeGridApis.splice(ix, 1);
          viewState.gridApi = null;
        }
      }

      function updateModeButtons(effMode) {
        tb.querySelectorAll("[data-gdg-mode]").forEach(function (b) {
          b.classList.toggle("active", b.getAttribute("data-gdg-mode") === effMode);
        });
      }

      function selectRow(row, cols) {
        var ent = _extractRowEntity(row, crys, cols);
        if (!ent) { showToast("此行没有对应的图中标记"); return; }
        if (activateFigureContext(crys.figure_id)) renderTopbar();
        if (typeof GlossBench !== "undefined" && GlossBench.active()) {
          var hits = GlossReadingData.marks(crys, ent).filter(function (hit) { return hit.row === row; });
          if (hits.length === 1) return GlossReader.pick(crys, ent, hits[0]);
        }
        setSelection([ent], {});
      }

      function renderCardsMode() {
        destroyGridApi();
        body.innerHTML = "";
        var cols = getActiveCols();
        var rows = getFilteredRows();
        var cntEl = tb.querySelector("[data-gdg-cnt]");
        if (cntEl) cntEl.textContent = rows.length + (rows.length !== allRows.length ? (" / " + allRows.length + " 条") : " 条");

        if (!rows.length) {
          body.innerHTML = '<div class="muted-empty">无匹配的数据记录，可尝试清空筛选词。</div>';
          return;
        }

        var selSet = _buildSelectedSet(crys);
        var primaryCol = cols[0];
        var secondaryCol = cols.length > 1 ? cols[1] : null;
        var metricCols = cols.slice(secondaryCol ? 2 : 1, secondaryCol ? 5 : 4);
        var shown;
        if (Object.keys(selSet).length) {
          var matches = [], rest = [];
          for (var i = 0; i < rows.length && matches.length < viewState.cardLimit; i++) {
            if (_rowMatchesSelection(rows[i], cols, selSet)) matches.push(rows[i]);
            else if (rest.length < viewState.cardLimit) rest.push(rows[i]);
          }
          shown = matches.concat(rest).slice(0, viewState.cardLimit);
        } else shown = rows.slice(0, viewState.cardLimit);

        var wrap = document.createElement("div");
        wrap.className = "gdg-cards-scroll";

        shown.forEach(function (r, idx) {
          var isSel = _rowMatchesSelection(r, cols, selSet);
          var isExp = viewState.expandedRows.has(r);
          var titleVal = _fmtVal(r[primaryCol], primaryCol);
          var badgeVal = secondaryCol ? _fmtVal(r[secondaryCol], secondaryCol) : "";

          var metricsHtml = metricCols.map(function (mc) {
            var rawV = r[mc];
            var fv = _fmtVal(rawV, mc);
            var sigCls = (_isPCol(mc) && _isSigP(rawV)) ? " is-sig" : "";
            return '<div class="gdg-card-metric' + sigCls + '" title="' + escHtml(mc + ": " + String(rawV || "")) + '">' +
              '<span class="gdg-cm-k">' + escHtml(_hCol(mc, crys)) + "</span>" +
              '<span class="gdg-cm-v">' + escHtml(fv) + "</span>" +
            "</div>";
          }).join("");

          var detailHtml = "";
          if (isExp) {
            detailHtml = '<div class="gdg-card-detail"><div class="kv-grid">' +
              cols.map(function (c) {
                var rawV = r[c] !== undefined && r[c] !== null ? String(r[c]) : "";
                return '<span class="kv-k" title="' + escHtml(c) + '">' + escHtml(_hCol(c, crys)) + "</span>" +
                  '<span class="kv-v" title="' + escHtml(rawV.slice(0, 200)) + '">' + escHtml(_fmtVal(rawV, c)) + "</span>";
              }).join("") +
            "</div></div>";
          }

          var card = document.createElement("div");
          card.className = "gdg-row-card" + (isSel ? " is-selected" : "");
          card.innerHTML =
            '<div class="gdg-card-top">' +
              '<div class="gdg-card-title-wrap">' +
                '<span class="gdg-card-title" title="' + escHtml(primaryCol + ": " + String(r[primaryCol] || "")) + '">' + escHtml(titleVal) + "</span>" +
                (badgeVal && badgeVal !== "—" ? '<span class="gdg-card-badge" title="' + escHtml(_hCol(secondaryCol, crys)) + '">' + escHtml(_hCol(secondaryCol, crys)) + " " + escHtml(badgeVal) + "</span>" : "") +
              "</div>" +
              (cols.length > 4
                ? '<button class="gdg-card-exp" type="button">' + (isExp ? "收起" : ("全部 " + cols.length + " 项")) + "</button>"
                : "") +
            "</div>" +
            (metricsHtml ? '<div class="gdg-card-metrics">' + metricsHtml + "</div>" : "") +
            detailHtml;

          card.addEventListener("click", function (ev) {
            if (ev.target && ev.target.closest && ev.target.closest(".gdg-card-exp")) return;
            selectRow(r, cols);
          });
          var expBtn = card.querySelector(".gdg-card-exp");
          if (expBtn) {
            expBtn.addEventListener("click", function (ev) {
              ev.stopPropagation();
              if (isExp) viewState.expandedRows.delete(r); else viewState.expandedRows.add(r);
              renderCardsMode();
            });
          }
          wrap.appendChild(card);
        });

        if (rows.length > shown.length) {
          var moreWrap = document.createElement("div");
          moreWrap.className = "gdg-more-bar";
          moreWrap.innerHTML =
            '<span>已展示 ' + shown.length + " / " + rows.length + " 条</span>" +
            '<div style="display:flex;gap:6px;">' +
              '<button class="btn sm" data-gdg-more="1" type="button">再加载 60 条</button>' +
              (canExpandFull ? '<button class="btn sm accent" data-gdg-more-full="1" type="button">全屏宽表浏览全部</button>' : "") +
            "</div>";
          moreWrap.querySelector("[data-gdg-more]").addEventListener("click", function () {
            viewState.cardLimit += 60;
            renderCardsMode();
          });
          var mf = moreWrap.querySelector("[data-gdg-more-full]");
          if (mf) mf.addEventListener("click", function () { openFullscreenTableModal(crys, tid, { query: viewState.query, rows: customRows, cols: rawCols }); });
          wrap.appendChild(moreWrap);
        }

        body.appendChild(wrap);
        var selCard = wrap.querySelector(".gdg-row-card.is-selected");
        if (selCard && selCard.scrollIntoView) {
          try { selCard.scrollIntoView({ block: "nearest" }); } catch (e) {}
        }
      }

      function renderFallbackStickyTable(cols, rows, start) {
        var selSet = _buildSelectedSet(crys);
        if (start === undefined && Object.keys(selSet).length) {
          var match = rows.findIndex(function (r) { return _rowMatchesSelection(r, cols, selSet); });
          start = Math.floor(Math.max(0, match) / 200) * 200;
        }
        start = start || 0;
        var shown = rows.slice(start, start + 200);
        var wrap = document.createElement("div");
        wrap.className = "gdg-fallback-wrap";
        wrap.innerHTML =
          '<table class="gdg-sticky-table"><thead><tr>' +
            cols.map(function (c, i) {
              return '<th' + (i === 0 ? ' class="is-pinned"' : "") + ' title="' + escHtml(c) + '">' + escHtml(_hCol(c, crys)) + "</th>";
            }).join("") +
          "</tr></thead><tbody>" +
            shown.map(function (r, rIdx) {
              var isSel = _rowMatchesSelection(r, cols, selSet);
              return '<tr data-gdg-r="' + rIdx + '"' + (isSel ? ' class="is-selected"' : "") + ">" +
                cols.map(function (c, i) {
                  var rawV = r[c] !== undefined && r[c] !== null ? String(r[c]) : "";
                  return '<td' + (i === 0 ? ' class="is-pinned"' : "") + ' title="' + escHtml(rawV.slice(0, 200)) + '">' + escHtml(_fmtVal(rawV, c)) + "</td>";
                }).join("") +
              "</tr>";
            }).join("") +
          "</tbody></table>";
        wrap.querySelectorAll("[data-gdg-r]").forEach(function (tr) {
          tr.addEventListener("click", function () {
            var r = shown[Number(tr.getAttribute("data-gdg-r"))];
            selectRow(r, cols);
          });
        });
        body.replaceChildren(wrap);
        if (rows.length > 200) {
          var nav = document.createElement("div");
          nav.className = "gdg-more-bar";
          nav.innerHTML = '<button class="btn sm" type="button">上一页</button>' +
            (start + 1) + "–" + (start + shown.length) + " / " + rows.length +
            '<button class="btn sm" type="button">下一页</button>';
          nav.firstChild.disabled = start === 0;
          nav.lastChild.disabled = start + 200 >= rows.length;
          nav.firstChild.onclick = function () { renderFallbackStickyTable(cols, rows, start - 200); };
          nav.lastChild.onclick = function () { renderFallbackStickyTable(cols, rows, start + 200); };
          body.appendChild(nav);
        }
        var sel = wrap.querySelector(".is-selected");
        if (sel) sel.scrollIntoView({ block: "nearest" });
      }

      function renderAgGridMode() {
        destroyGridApi();
        body.innerHTML = "";
        var cols = getActiveCols();
        var ag = _getAgGrid();
        var cntEl = tb.querySelector("[data-gdg-cnt]");

        if (!ag || typeof ag.createGrid !== "function") {
          var filt = getFilteredRows();
          if (cntEl) cntEl.textContent = filt.length + " 条";
          renderFallbackStickyTable(cols, filt);
          if (typeof GlossChunkLoader !== "undefined" && GlossChunkLoader.hasChunk("ag-grid") && !GlossChunkLoader.isLoaded("ag-grid")) {
            GlossChunkLoader.ensure("ag-grid").then(function (ok) {
              if (ok && !viewState.destroyed && lastEffMode === "grid") {
                renderAgGridMode();
              }
            });
          }
          return;
        }

        var gridDiv = document.createElement("div");
        gridDiv.className = "gdg-ag-host";
        body.appendChild(gridDiv);

        var selSet = _buildSelectedSet(crys);
        var colDefs = cols.map(function (c, idx) {
          var isPrimary = idx === 0;
          var rng = numericRanges[c];
          var isNum = Boolean(rng);
          var isP = _isPCol(c);
          var colDef = {
            field: c,
            headerName: _hCol(c, crys),
            headerTooltip: c,
            sortable: true,
            resizable: true,
            filter: isNum ? "agNumberColumnFilter" : "agTextColumnFilter",
            minWidth: isPrimary ? 132 : (isNum ? 104 : 118),
            width: isPrimary ? 156 : (isNum ? 116 : 140),
            pinned: isPrimary ? "left" : undefined,
            lockPinned: isPrimary,
            cellClass: isPrimary ? "gdg-pinned-cell" : (isNum ? "gdg-num-cell" : ""),
            valueGetter: isNum
              ? function (params) {
                  var v = params.data ? params.data[c] : null;
                  if (v === "" || v === null || v === undefined || v === "NA") return null;
                  var n = Number(v);
                  return isFinite(n) ? n : v;
                }
              : function (params) { return params.data && params.data[c]; },
            valueFormatter: function (params) {
              return _fmtVal(params.value, c);
            },
            tooltipValueGetter: function (params) {
              var v = params.data ? params.data[c] : "";
              return _hCol(c, crys) + " (" + c + "): " + String(v === undefined || v === null ? "" : v);
            },
          };

          if (isP) {
            colDef.cellRenderer = function (params) {
              var span = document.createElement("span");
              var txt = _fmtVal(params.value, c);
              span.textContent = txt;
              if (_isSigP(params.value)) {
                span.className = Number(params.value) < 0.01 ? "gdg-p-pill strong" : "gdg-p-pill";
              }
              return span;
            };
          } else if (isNum && rng && rng.span > 1e-9 && !/^(tissue_x|tissue_y|umap|tsne|pc_|year)/i.test(c)) {
            colDef.cellRenderer = function (params) {
              var wrap = document.createElement("div");
              wrap.className = "gdg-bar-cell";
              var v = params.value;
              if (v !== null && v !== undefined && isFinite(Number(v))) {
                var pct = Math.max(2, Math.min(100, ((Number(v) - rng.min) / rng.span) * 100));
                var bar = document.createElement("span");
                bar.className = "gdg-bar-fill";
                bar.style.width = pct.toFixed(1) + "%";
                wrap.appendChild(bar);
              }
              var lbl = document.createElement("span");
              lbl.className = "gdg-bar-txt";
              lbl.textContent = _fmtVal(v, c);
              wrap.appendChild(lbl);
              return wrap;
            };
          }
          return colDef;
        });

        function updateDisplayedCount(api) {
          if (!cntEl || !api) return;
          var nDisp = api.getDisplayedRowCount ? api.getDisplayedRowCount() : allRows.length;
          cntEl.textContent = nDisp + (nDisp !== allRows.length ? (" / " + allRows.length + " 条") : " 条");
        }

        var gridOptions = {
          theme: _buildAgTheme(),
          rowData: allRows,
          columnDefs: colDefs,
          quickFilterText: viewState.query,
          animateRows: false,
          suppressCellFocus: true,
          enableBrowserTooltips: false,
          tooltipShowDelay: 350,
          defaultColDef: {
            sortable: true,
            resizable: true,
            filter: true,
          },
          getRowClass: function (params) {
            return _rowMatchesSelection(params.data, cols, selSet) ? "gdg-ag-row-selected" : "";
          },
          onRowClicked: function (ev) {
            if (!ev || !ev.data) return;
            selectRow(ev.data, cols);
          },
          onModelUpdated: function (ev) {
            updateDisplayedCount(ev.api);
          },
          onGridReady: function (ev) {
            updateDisplayedCount(ev.api);
          },
        };

        var api = ag.createGrid(gridDiv, gridOptions);
        viewState.gridApi = api;
        _activeGridApis.push(api);
        updateDisplayedCount(api);
      }

      var lastEffMode = "";
      function renderBody(forceRebuild) {
        if (viewState.destroyed) return;
        var effMode = getEffectiveMode();
        updateModeButtons(effMode);
        if (!forceRebuild && effMode === "grid" && lastEffMode === "grid" && viewState.gridApi) {
          viewState.gridApi.setGridOption("quickFilterText", viewState.query);
          return;
        }
        lastEffMode = effMode;
        if (effMode === "cards") renderCardsMode();
        else renderAgGridMode();
      }

      // Wire toolbar controls
      var qInp = tb.querySelector("[data-gdg-q]");
      var qTimer = null;
      if (qInp) {
        qInp.addEventListener("input", function () {
          viewState.query = qInp.value;
          if (o.onQueryChange) o.onQueryChange(viewState.query);
          clearTimeout(qTimer);
          qTimer = setTimeout(function () {
            if (lastEffMode === "grid" && viewState.gridApi) {
              viewState.gridApi.setGridOption("quickFilterText", viewState.query);
            } else {
              viewState.cardLimit = 40;
              renderBody(true);
            }
          }, 90);
        });
      }

      tb.querySelectorAll("[data-gdg-mode]").forEach(function (b) {
        b.addEventListener("click", function () {
          viewState.mode = b.getAttribute("data-gdg-mode");
          renderBody(true);
        });
      });

      var colBtn = tb.querySelector("[data-gdg-cols]");
      if (colBtn) {
        colBtn.addEventListener("click", function (ev) {
          ev.stopPropagation();
          _openColumnPickerPopover(colBtn, orderedCols, viewState.hiddenCols, crys, function (techChanged) {
            renderBody(true);
            if (techChanged && typeof renderDock === "function" && !o.fullscreen) {
              if (state.activeSurface === "workbench") renderDock();
            }
          });
        });
      }

      var csvBtn = tb.querySelector("[data-gdg-csv]");
      if (csvBtn) {
        csvBtn.addEventListener("click", function () {
          var fname = (crys ? crys.figure_id : "gloss") + "_" + (tid || "table") + ".csv";
          if (viewState.gridApi && typeof viewState.gridApi.exportDataAsCsv === "function") {
            viewState.gridApi.exportDataAsCsv({ fileName: fname });
          } else {
            _exportRowsAsCsv(getFilteredRows(), getActiveCols(), crys, fname);
          }
          if (typeof showToast === "function") showToast("已导出数据表 CSV：" + fname);
        });
      }

      var fullBtn = tb.querySelector("[data-gdg-full]");
      if (fullBtn) {
        fullBtn.addEventListener("click", function () {
          openFullscreenTableModal(crys, tid, { query: viewState.query, rows: onlySelected ? allRows : customRows,
            cols: rawCols, title: onlySelected ? "选中数据 · " + allRows.length + " 行" : o.title });
        });
      }

      // Responsive auto-switch when pane resizes across 520px threshold!
      if (typeof ResizeObserver !== "undefined" && !o.fullscreen) {
        var ro = new ResizeObserver(function () {
          if (viewState.destroyed || viewState.mode !== "auto") return;
          var nextEff = getEffectiveMode();
          if (nextEff !== lastEffMode) renderBody(true);
        });
        ro.observe(hostEl);
        viewState.ro = ro;
      }

      renderBody(true);

      var selection = o.stage && typeof GlossBench !== "undefined" && GlossBench.tableFilter(crys,allRows,function (rows,only,reset) {
        allRows = rows;
        onlySelected = only;
        if (reset) {
          clearTimeout(qTimer);
          qInp.value = viewState.query = "";
          renderBody(true);
        } else if (viewState.gridApi) viewState.gridApi.setGridOption("rowData",rows);
        else renderBody(true);
      });
      return {
        selection: selection,
        refreshSelection: function () {
          if (viewState.destroyed) return;
          if (selection) selection.refresh();
          if (lastEffMode === "grid" && viewState.gridApi) {
            var cols = getActiveCols();
            var selSet = _buildSelectedSet(crys);
            viewState.gridApi.setGridOption("getRowClass", function (params) {
              return _rowMatchesSelection(params.data, cols, selSet) ? "gdg-ag-row-selected" : "";
            });
            viewState.gridApi.redrawRows();
            // Scroll first selected row into view smoothly
            var firstNode = null;
            viewState.gridApi.forEachNodeAfterFilterAndSort(function (nd) {
              if (!firstNode && _rowMatchesSelection(nd.data, cols, selSet)) firstNode = nd;
            });
            if (firstNode && viewState.gridApi.ensureNodeVisible) {
              viewState.gridApi.ensureNodeVisible(firstNode, "middle");
            }
          } else if (lastEffMode === "cards") {
            renderCardsMode();
          } else {
            renderBody(true);
          }
        },
        destroy: function () {
          viewState.destroyed = true;
          clearTimeout(qTimer);
          destroyGridApi();
          if (viewState.ro) { try { viewState.ro.disconnect(); } catch (e) {} viewState.ro = null; }
        },
      };
    }

    function openFullscreenTableModal(crys, tableId, opts) {
      var o = opts || {};
      var prev = document.getElementById("gloss-table-modal-bd");
      if (prev) prev.remove();

      var bd = document.createElement("div");
      bd.id = "gloss-table-modal-bd";
      bd.className = "gdg-modal-backdrop";

      var figTitle = crys ? (typeof getLiveDisplayName === "function" ? getLiveDisplayName(crys) : crys.figure_id) : "数据明细";
      var tblLabel = o.title || (tableId ? humanizeTableName(tableId) : "原始数据表");

      bd.innerHTML =
        '<div class="gdg-modal-dialog" role="dialog" aria-label="全屏数据宽表">' +
          '<div class="gdg-modal-hdr">' +
            '<div style="display:flex;align-items:center;gap:8px;min-width:0;">' +
              '<strong>' + escHtml(tblLabel) + "</strong>" +
              '<span class="gdg-modal-sub">' + escHtml(figTitle) + " · 首列已冻结，点击任意行同步定位图元</span>" +
            "</div>" +
            '<button class="btn sm" id="btn-gdg-modal-close" type="button">关闭 (Esc)</button>' +
          "</div>" +
          '<div class="gdg-modal-body" id="gdg-modal-host"></div>' +
        "</div>";

      document.body.appendChild(bd);
      var host = bd.querySelector("#gdg-modal-host");
      var ctrl = mountTableView(host, crys, tableId, Object.assign({}, o, { fullscreen: true, initialMode: "grid" }));

      function close() {
        if (ctrl && ctrl.destroy) ctrl.destroy();
        bd.remove();
        document.removeEventListener("keydown", onKey);
      }
      function onKey(ev) { if (ev.key === "Escape") close(); }
      bd.querySelector("#btn-gdg-modal-close").addEventListener("click", close);
      bd.addEventListener("click", function (ev) { if (ev.target === bd) close(); });
      document.addEventListener("keydown", onKey);
    }

    return {
      NARROW_BREAKPOINT_PX: NARROW_BREAKPOINT_PX,
      mountTableView: mountTableView,
      openFullscreenTableModal: openFullscreenTableModal,
    };
  })();
