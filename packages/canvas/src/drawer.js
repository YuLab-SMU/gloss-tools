  /* ===== PRIMITIVE 5: UNIVERSAL KERNEL DOCK, BOTTOM DRAWER, OVERLAY & TRUST/EXPORT MODALS ===== */

  var _activeDockTableCtrl = null;
  function _destroyDockTableCtrl() {
    if (_activeDockTableCtrl && typeof _activeDockTableCtrl.destroy === "function") {
      try { _activeDockTableCtrl.destroy(); } catch (e) {}
    }
    _activeDockTableCtrl = null;
  }

  var stageTable = null;
  function toggleStageTable(force) {
    var c = getActiveCrystal();
    if (!c || !c.primaryTableId) return;
    state.focusFullscreen = false;
    state.tableOpen = force || !state.tableOpen || !state.drawerOpen;
    state.drawerOpen = state.tableOpen;
    state._drawerUserToggled = true;
    if (window.innerWidth < 860) { state.dockOpen = false; state.railOpen = false; renderDock(); }
    renderDrawerSlot();
    renderTopbar();
    renderObjectStrip();
  }

  function refreshStageTable() {
    if (!stageTable) return;
    if (stageTable.crystal !== getActiveCrystal()) renderDrawerSlot();
    else stageTable.ctrl.refreshSelection();
  }

  function renderDrawerSlot() {
    var slotEl = document.getElementById("drawer-slot");
    var resizer = document.getElementById("drawer-resizer");
    var hdr = document.getElementById("drawer-hdr");
    var body = document.getElementById("drawer-body");
    var btnTog = document.getElementById("btn-toggle-drawer");
    if (!slotEl || !hdr || !body) return;

    var drawerArts = state.reading ? [] : getAllVisibleArtifacts().filter(function (a) {
      return a.slot === "drawer" && !state.disabledArtifactIds[a.artifact_id];
    });
    var c = getActiveCrystal();
    var showTable = Boolean(state.tableOpen && state.drawerOpen && c && c.primaryTableId);
    var tableBtn = document.getElementById("btn-stage-table");
    tableBtn.classList.toggle("active", showTable);
    tableBtn.setAttribute("aria-expanded", String(showTable));
    if (btnTog) {
      btnTog.style.display = drawerArts.length ? "inline-flex" : "none";
      btnTog.classList.toggle("active", state.drawerOpen && !showTable);
    }
    if (stageTable && (!showTable || stageTable.crystal !== c || stageTable.theme !== state.theme || stageTable.tid !== state.activeTableId)) {
      stageTable.ctrl.destroy();
      stageTable = null;
      body.replaceChildren();
    }
    if ((!drawerArts.length && !showTable) || !state.drawerOpen) {
      slotEl.style.display = "none";
      if (resizer) resizer.style.display = "none";
      return;
    }

    var activeArt = drawerArts.find(function (a) { return a.artifact_id === state.activeDrawerArtifactId; }) || drawerArts[0];
    if (activeArt) state.activeDrawerArtifactId = activeArt.artifact_id;

    slotEl.style.display = "flex";
    slotEl.style.height = state.drawerHeight + "px";
    if (resizer) resizer.style.display = "block";

    hdr.innerHTML =
      '<div class="drawer-tabs">' +
        (showTable ? '<select aria-label="切换数据表" class="input" id="drawer-table-id">' +
          Object.keys(c.tables).map(function (tid) {
            return '<option value="' + escHtml(tid) + '">' + escHtml(humanizeTableName(tid)) + " · " + (c.tables[tid]._lazy || c.tables[tid].remoteStream ? "预览 " : "") + c.tables[tid].rows.length + ' 行</option>';
          }).join("") + '</select>' : "") +
        (showTable && typeof GlossBench !== "undefined" && GlossBench.active() ?
          '<button class="btn sm" type="button" id="btn-table-selected" aria-pressed="false" hidden>只看选中</button>' : "") +
        drawerArts.map(function (a) {
          return '<button class="dock-tab' + (!showTable && a.artifact_id === activeArt.artifact_id ? " active" : "") + '" data-drawer-art="' + escHtml(a.artifact_id) + '" type="button">' + escHtml(a.title || a.artifact_id) + "</button>";
        }).join("") +
      '</div><button class="icon-btn" id="btn-drawer-close" type="button" title="收起底部槽">' + ico("close", "sm") + "</button>";

    hdr.querySelectorAll("[data-drawer-art]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.tableOpen = false;
        state.activeDrawerArtifactId = btn.getAttribute("data-drawer-art");
        renderDrawerSlot();
      });
    });
    var cBtn = document.getElementById("btn-drawer-close");
    if (cBtn) cBtn.addEventListener("click", function () {
      state.drawerOpen = state.tableOpen = false;
      state._drawerUserToggled = true;
      renderDrawerSlot();
    });

    if (showTable) {
      if (!c.tables[state.activeTableId]) state.activeTableId = c.primaryTableId;
      var picker = hdr.querySelector("#drawer-table-id");
      picker.value = state.activeTableId;
      picker.onchange = function () { state.activeTableId = picker.value; renderDrawerSlot(); };
      if (!stageTable) {
        stageTable = {
          crystal: c, theme: state.theme, tid: state.activeTableId,
          ctrl: GlossDataGrid.mountTableView(body, c, state.activeTableId, { stage:true }),
        };
        if (state.selectedEntities.length) refreshStageTable();
      }
      if (stageTable.ctrl.selection) stageTable.ctrl.selection.bind(document.getElementById("btn-table-selected"));
    } else {
      body.replaceChildren(mountArtifactNode(activeArt, "widget-frame"));
    }
  }

  function renderOverlaySlot() {
    var el = document.getElementById("overlay-slot");
    if (!el) return;
    var ovArts = state.reading ? [] : getAllVisibleArtifacts().filter(function (a) {
      return a.slot === "overlay" && !state.disabledArtifactIds[a.artifact_id];
    });
    if (!ovArts.length || !state.overlayOpen) {
      el.style.display = "none";
      return;
    }
    var art = ovArts[0];
    el.style.display = "flex";
    el.innerHTML =
      '<div class="overlay-hdr"><span>' + escHtml(art.title || art.artifact_id) + '</span><button class="icon-btn" id="btn-overlay-hide" type="button" style="width:22px;height:22px;border:0;">' + ico("close", "sm") + "</button></div>";
    el.appendChild(mountArtifactNode(art, "overlay-frame"));
    var hBtn = document.getElementById("btn-overlay-hide");
    if (hBtn) hBtn.addEventListener("click", function () { state.overlayOpen = false; renderOverlaySlot(); });
  }

  function openArtifactSourceModal(art) {
    openModal(
      (art.title || art.artifact_id) + " · 源码",
      '<div class="kv-grid">' +
        '<span class="kv-k">Artifact ID</span><span class="kv-v">' + escHtml(art.artifact_id) + "</span>" +
        '<span class="kv-k">Kind / Slot</span><span class="kv-v">' + escHtml(art.kind + " / " + art.slot) + "</span>" +
        '<span class="kv-k">MIME / Rev</span><span class="kv-v">' + escHtml((art.mime_type || "text/plain") + " · rev " + (art.revision || 1)) + "</span>" +
        (art.stale ? '<span class="kv-k">状态</span><span class="kv-v" style="color:var(--amber);">源图哈希已更新（建议让 Agent 刷新）</span>' : "") +
      '</div><pre class="code-box" style="max-height:46vh;">' + escHtml(art.content || "") + "</pre>"
    );
  }

  function renderArtifactsTab(container) {
    var all = getAllVisibleArtifacts();
    var dockArts = all.filter(function (a) { return a.slot === "dock" && !state.disabledArtifactIds[a.artifact_id]; });
    var activeDock = dockArts.find(function (a) { return a.artifact_id === state.activeDockArtifactId; }) || dockArts[0] || null;
    if (activeDock) state.activeDockArtifactId = activeDock.artifact_id;

    // 1. Live Sandboxed Widget Host in Dock — preserve mounted <iframe> in-place if (artifact_id, content) unchanged!
    var existingWrap = container.querySelector(".widget-frame-wrap");
    var wantId = activeDock ? activeDock.artifact_id : "";
    var wantSig = activeDock ? (String(activeDock.revision || 1) + ":" + String((activeDock.content || "").length) + ":" + String(activeDock.content || "").slice(0, 64)) : "";

    if (activeDock) {
      if (existingWrap && existingWrap.getAttribute("data-mounted-art-id") === wantId && existingWrap.getAttribute("data-mounted-art-sig") === wantSig) {
        // Keep the live iframe untouched in DOM so checkboxes/inputs/status banners never reset on SSE/saveArtifact!
        var liveIfr = existingWrap.querySelector("iframe");
        if (liveIfr && liveIfr.contentWindow) {
          try { liveIfr.contentWindow.postMessage({ type: "gloss-sdk-state", state: buildRuntimeStateSnapshot() }, "*"); } catch (e) {}
        }
      } else {
        if (existingWrap) existingWrap.remove();
        var wrap = document.createElement("div");
        wrap.className = "widget-frame-wrap";
        wrap.setAttribute("data-mounted-art-id", wantId);
        wrap.setAttribute("data-mounted-art-sig", wantSig);
        wrap.innerHTML =
          '<div class="k-hdr"><span class="k-title">' + escHtml(activeDock.title || activeDock.artifact_id) + "</span>" +
          '<div style="display:flex;gap:4px;">' +
            '<button class="btn sm" id="btn-art-src" type="button">' + ico("code", "sm") + "源码</button>" +
          "</div></div>";
        wrap.appendChild(mountArtifactNode(activeDock, "widget-frame", "dock"));
        container.insertBefore(wrap, container.firstChild);
        var sBtn = wrap.querySelector("#btn-art-src");
        if (sBtn) sBtn.addEventListener("click", function () { openArtifactSourceModal(activeDock); });
      }
    } else if (existingWrap) {
      existingWrap.remove();
    }

    // 2. Persisted Object Space Artifacts Registry (always cleanly refreshed below the live widget)
    var prevSec = container.querySelector("#art-registry-section");
    if (prevSec) prevSec.remove();
    var sec = document.createElement("div");
    sec.className = "k-section";
    sec.id = "art-registry-section";
    sec.innerHTML =
      '<div class="k-hdr"><span class="k-title">交互工具与附件 (' + all.length + ')</span></div>' +
      '<div class="k-body" id="art-registry-list"></div>';
    container.appendChild(sec);
    var listHost = sec.querySelector("#art-registry-list");

    if (!all.length) {
      listHost.innerHTML =
        '<div class="muted-empty" style="text-align:left;padding:6px 2px;">' +
          (state.liveServer
            ? "当前尚未挂载交互辅助面板。<br/><br/>可在图上点击「批注」写下分析需求，让 AI 助手生成专属对照卡片。"
            : "当前图表未附带额外交互辅助面板。您可以直接点击左侧图表查看数值，或在「批注」栏留下审阅意见。") +
        "</div>";
    } else {
      all.forEach(function (art) {
        var isOff = Boolean(state.disabledArtifactIds[art.artifact_id]);
        var isAct = activeDock && activeDock.artifact_id === art.artifact_id;
        var card = document.createElement("div");
        card.className = "art-card" + (isAct ? " active" : "");
          var slotCn = { dock: "右侧栏", drawer: "底栏", overlay: "浮窗", stage: "画布" }[art.slot] || art.slot;
          var kindCn = { widget: "交互微件", html: "交互面板", markdown: "说明文档", json: "数据附件", svg: "矢量附件" }[art.kind] || art.kind;
          var metaSpans = state.showTechFields
            ? ("<span>" + escHtml(art.kind) + "</span><span>slot:" + escHtml(art.slot) + "</span><span>rev " + (art.revision || 1) + "</span>" + (art.scope === "project" ? "<span>project</span>" : ""))
            : ("<span>" + escHtml(kindCn) + "</span><span>" + escHtml(slotCn) + "</span>" + (art.scope === "project" ? "<span>课题共享</span>" : ""));
          card.innerHTML =
            '<div class="art-card-top">' +
              '<span class="art-card-title">' + escHtml(art.title || art.artifact_id) + "</span>" +
              '<div class="hover-reveal" style="display:flex;gap:4px;align-items:center;">' +
                '<button class="btn sm" data-act="src" type="button">源码</button>' +
                '<button class="btn sm" data-act="toggle" type="button">' + (isOff ? "启用" : "隐藏") + "</button>" +
              "</div>" +
            "</div>" +
            '<div class="art-card-meta">' + metaSpans +
              (art.stale ? '<span style="color:var(--amber);">源图已更新</span>' : "") +
            "</div>" +
            (art.summary ? '<details class="art-card-sum"><summary>说明</summary>' + escHtml(art.summary) + "</details>" : "");

        card.addEventListener("click", function (event) {
          if (event.target.closest("details")) return;
          if (state.disabledArtifactIds[art.artifact_id]) delete state.disabledArtifactIds[art.artifact_id];
          if (art.slot === "drawer") {
            state.tableOpen = false;
            state.activeDrawerArtifactId = art.artifact_id;
            state.drawerOpen = true;
            renderDrawerSlot();
            renderStage();
          } else if (art.slot === "overlay") {
            state.overlayOpen = true;
            renderOverlaySlot();
          } else if (art.slot === "dock") {
            state.activeDockArtifactId = art.artifact_id;
            renderDock();
          } else {
            openArtifactSourceModal(art);
          }
        });
        card.querySelector('[data-act="src"]').addEventListener("click", function (ev) {
          ev.stopPropagation();
          openArtifactSourceModal(art);
        });
        card.querySelector('[data-act="toggle"]').addEventListener("click", function (ev) {
          ev.stopPropagation();
          if (state.disabledArtifactIds[art.artifact_id]) delete state.disabledArtifactIds[art.artifact_id];
          else state.disabledArtifactIds[art.artifact_id] = true;
          syncDefaultArtifactSlots();
          renderStage();
          renderDrawerSlot();
          renderOverlaySlot();
          renderDock();
        });
        listHost.appendChild(card);
      });
    }
  }

  function renderCommentsTab(container) {
    var crys = getActiveCrystal();
    if (!crys) {
      container.innerHTML = '<div class="muted-empty">请先载入 .gloss 对象</div>';
      return;
    }

    var multiFig = state.figureOrder.length > 1;
    var figComments = getCommentsForCrystal(crys).map(function (c) { return Object.assign({}, c, { _figId: crys.figure_id }); });
    var spaceComments = [];
    state.figureOrder.forEach(function (fid) {
      var fc = state.crystals[fid];
      getCommentsForCrystal(fc).forEach(function (c) {
        spaceComments.push(Object.assign({}, c, { _figId: fid }));
      });
    });
    if (!multiFig) state.commentScope = "figure";
    if (!spaceComments.length && typeof GlossBench !== "undefined" && GlossBench.active()) {
      GlossBench.firstComment(crys,container);
      return;
    }
    var scopedComments = state.commentScope === "all" ? spaceComments : figComments;
    var openCnt = scopedComments.filter(function (c) { return (c.status || "open") === "open"; }).length;
    var resCnt = scopedComments.filter(function (c) { return c.status === "resolved"; }).length;
    var list = scopedComments.filter(function (c) {
      if (state.commentFilter === "open") return (c.status || "open") === "open";
      if (state.commentFilter === "resolved") return c.status === "resolved";
      return true;
    });

    // Optional cross-figure scope bar when workspace holds multiple figures
    if (multiFig) {
      var scopeBar = document.createElement("div");
      scopeBar.style.display = "flex";
      scopeBar.style.alignItems = "center";
      scopeBar.style.justifyContent = "space-between";
      scopeBar.style.gap = "6px";
      scopeBar.innerHTML =
        '<div class="chip-row">' +
          '<button class="chip' + (state.commentScope === "figure" ? " active" : "") + '" data-cs="figure" type="button">当前图 (' + figComments.length + ")</button>" +
          '<button class="chip' + (state.commentScope === "all" ? " active" : "") + '" data-cs="all" type="button">全空间 (' + spaceComments.length + ")</button>" +
        "</div>" +
        '<span class="mono" style="font-size:10px;color:var(--text-muted);">' + state.figureOrder.length + " 张图</span>";
      container.appendChild(scopeBar);
      scopeBar.querySelectorAll("[data-cs]").forEach(function (b) {
        b.addEventListener("click", function () { state.commentScope = b.getAttribute("data-cs"); renderDock(); });
      });
    }

    // Top control bar: filter chips + Copy Reference button (zero fake chat input!)
    var topBar = document.createElement("div");
    topBar.style.display = "flex";
    topBar.style.alignItems = "center";
    topBar.style.justifyContent = "space-between";
    topBar.style.gap = "6px";
    topBar.style.flexWrap = "wrap";
    topBar.innerHTML =
      '<div class="chip-row">' +
        '<button class="chip' + (state.commentFilter === "all" ? " active" : "") + '" data-cf="all" type="button">全部 (' + scopedComments.length + ")</button>" +
        '<button class="chip' + (state.commentFilter === "open" ? " active" : "") + '" data-cf="open" type="button">待处理 (' + openCnt + ")</button>" +
        '<button class="chip' + (state.commentFilter === "resolved" ? " active" : "") + '" data-cf="resolved" type="button">已解决 (' + resCnt + ")</button>" +
      "</div>" +
      '<div style="display:flex;gap:4px;flex-wrap:wrap;">' +
        (resCnt > 0 ? '<button class="btn sm" id="btn-dock-hide-res" type="button">' + (state.hideResolvedPins ? "显示已解决图钉" : "隐藏已解决图钉") + "</button>" : "") +
        (state.liveServer
          ? '<button class="btn sm" id="btn-dock-imp-rev" type="button" title="导入导师或合作者发回的 .gloss-comments.json 批注回执">导入批注</button>' +
            '<button class="btn sm" id="btn-dock-copy-ref" type="button" title="复制待处理批注摘要">' + ico("copy", "sm") + "复制引用</button>"
          : '<button class="btn sm accent" id="btn-dock-exp-rev" type="button" title="下载批注回执">' + ico("download", "sm") + "导出批注回执 (.json)</button>" +
            '<button class="btn sm" id="btn-dock-copy-md" type="button" title="复制 Markdown 格式审阅意见清单">复制意见</button>') +
      "</div>";
    container.appendChild(topBar);

    topBar.querySelectorAll("[data-cf]").forEach(function (b) {
      b.addEventListener("click", function () { state.commentFilter = b.getAttribute("data-cf"); renderDock(); });
    });
    var hideBtn = topBar.querySelector("#btn-dock-hide-res");
    if (hideBtn) hideBtn.addEventListener("click", function () {
      state.hideResolvedPins = !state.hideResolvedPins;
      updateStageToolButtons();
      updateAllStageHighlights();
      renderDock();
    });
    var copyBtn = topBar.querySelector("#btn-dock-copy-ref");
    if (copyBtn) copyBtn.addEventListener("click", copyCommentsReferencePrompt);
    var expRevBtn = topBar.querySelector("#btn-dock-exp-rev");
    if (expRevBtn) expRevBtn.addEventListener("click", downloadReviewReceiptJson);
    var copyMdBtn = topBar.querySelector("#btn-dock-copy-md");
    if (copyMdBtn) copyMdBtn.addEventListener("click", copyReviewMarkdown);
    var impRevBtn = topBar.querySelector("#btn-dock-imp-rev");
    if (impRevBtn) impRevBtn.addEventListener("click", function () {
      var inp = document.getElementById("inp-review-import");
      if (inp) inp.click();
    });

    if (!list.length) {
      var emptyDiv = document.createElement("div");
      emptyDiv.className = "k-section";
      emptyDiv.innerHTML =
        '<div class="k-hdr"><span class="k-title">审阅与讨论批注</span></div>' +
        '<div class="k-body"><div class="muted-empty" style="text-align:left;padding:4px 2px;">' +
          (scopedComments.length
            ? "当前筛选条件下没有批注。"
            : '还没有批注。选择「批注」后在图上点击，或框选多个数据点后添加意见。<br/><br/>' +
              (state.liveServer ? '可导入协作者发回的批注回执。' : '完成后可导出批注回执发给作者。')) +
        "</div></div>";
      container.appendChild(emptyDiv);
      return;
    }

    list.forEach(function (cm) {
      var targetFigId = cm._figId || crys.figure_id;
      var targetCrys = state.crystals[targetFigId] || crys;
      var isRes = cm.status === "resolved";
      var isAct = state.activeCommentId === cm.comment_id && state.activeFigId === targetFigId;
      var anc = cm.anchor || {};
      var ents = (anc.entities || []).slice(0, 6);
      var card = document.createElement("div");
      card.className = "comment-card" + (isAct ? " active" : "") + (isRes ? " resolved" : "");

      var ancHtml = "";
      if (ents.length) {
        ancHtml = '<div class="chip-row">' + ents.map(function (e) { return '<span class="chip">' + escHtml(e) + "</span>"; }).join("") + "</div>";
      } else if (Array.isArray(anc.box_pt)) {
        ancHtml = '<div class="chip-row"><span class="chip">框选区域 (' + anc.box_pt.map(function (n) { return Math.round(n); }).join(", ") + ")</span></div>";
      } else if (Array.isArray(anc.point_pt)) {
        ancHtml = '<div class="chip-row"><span class="chip">坐标 (' + Math.round(anc.point_pt[0]) + ", " + Math.round(anc.point_pt[1]) + ")</span></div>";
      }

      var msgsHtml = (cm.messages || []).map(function (m) {
        var rawAuthor = String(m.author || "").trim();
        var lowAuthor = rawAuthor.toLowerCase();
        var isAg = lowAuthor === "agent" || lowAuthor.indexOf("agent") >= 0;
        var dispAuthor = lowAuthor === "user" ? "我" : (lowAuthor === "agent" ? "AI 搭档" : (lowAuthor === "reviewer" ? "审阅者" : (rawAuthor || "审阅者")));
        var linkHtml = "";
        if ((m.linked_artifacts && m.linked_artifacts.length) || (m.linked_views && m.linked_views.length)) {
          linkHtml = '<div class="chip-row" style="margin-top:3px;">' +
            (m.linked_artifacts || []).map(function (aid) { return '<button class="chip active" data-dock-art="' + escHtml(aid) + '" type="button">微件: ' + escHtml(aid) + "</button>"; }).join("") +
            (m.linked_views || []).map(function (vid) { return '<button class="chip ok" data-dock-view="' + escHtml(vid) + '" type="button">视图: ' + escHtml(vid) + "</button>"; }).join("") +
          "</div>";
        }
        return (
          '<div class="comment-msg' + (isAg ? " agent" : "") + '">' +
            '<div class="comment-msg-meta"><strong>' + escHtml(dispAuthor) + "</strong><span>" + escHtml((m.at || "").slice(11, 16)) + "</span></div>" +
            '<div class="comment-msg-body">' + escHtml(m.body || "") + "</div>" +
            linkHtml +
          "</div>"
        );
      }).join("");

      var migReasonCn = {
        TARGET_ENTITY_DELETED: "原目标已删除",
        AMBIGUOUS_ENTITY_MATCH: "存在同名/多面板歧义",
        MISSING_SOURCE_VERSION: "旧回执缺少源版本",
        PIXEL_COORD_ONLY_ANCHOR: "仅含像素坐标锚点",
        UNCONFIRMED_LINEAGE: "版本谱系未确认",
      };
      var isPendingMig = cm.migration_status === "PENDING_CONFIRMATION";
      var pendingBannerHtml = isPendingMig
        ? '<div class="pending-mig-banner" style="margin-bottom:6px;padding:6px 8px;border-radius:6px;background:var(--warn-soft, rgba(217,119,6,0.12));border:1px solid var(--warn, #d97706);font-size:11px;display:flex;justify-content:space-between;align-items:center;gap:6px;">' +
            '<span><strong>待确认锚点：</strong>' + escHtml(migReasonCn[cm.migration_reason] || cm.migration_reason || "需人工确认") + '</span>' +
            '<button class="btn sm" data-c-act="confirm-mig" type="button">确认挂接</button>' +
          "</div>"
        : "";

      var figChipLbl = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeFigureRef(targetFigId) : targetFigId;
      card.innerHTML =
        '<div class="comment-card-hdr">' +
          '<div style="display:flex;align-items:center;gap:6px;min-width:0;flex-wrap:wrap;">' +
            '<span class="pin-num' + (isRes ? " resolved" : "") + '">' + (isRes ? "✓" : ("#" + cm.number)) + "</span>" +
            (state.showTechFields ? ('<span class="mono" style="font-size:11px;font-weight:600;">' + escHtml(cm.comment_id) + "</span>") : "") +
            (state.commentScope === "all" ? '<span class="chip" style="font-size:10px;padding:1px 6px;" title="' + escHtml(targetFigId) + '">' + escHtml(figChipLbl) + "</span>" : "") +
            '<span class="chip ' + (isRes ? "ok" : "warn") + '" style="font-size:10px;padding:1px 6px;">' + (isRes ? "已解决" : "待处理") + "</span>" +
            (isPendingMig ? '<span class="chip warn" style="font-size:10px;padding:1px 6px;">待确认</span>' : "") +
          "</div>" +
          '<div class="hover-reveal" style="display:flex;gap:4px;">' +
            '<button class="btn sm" data-c-act="toggle" type="button">' + (isRes ? "重开" : "解决") + "</button>" +
            '<button class="btn sm" data-c-act="del" type="button" title="长按 0.6 秒确认删除批注（防误触）">' + ico("trash", "sm") + "</button>" +
          "</div>" +
        "</div>" +
        '<div class="comment-card-body">' +
          pendingBannerHtml +
          ancHtml +
          msgsHtml +
          '<div style="display:flex;gap:5px;">' +
            '<input class="input" data-c-reply-inp="' + escHtml(cm.comment_id) + '" placeholder="补充追问或记录…" />' +
            '<button class="btn sm" data-c-act="reply" type="button">回复</button>' +
          "</div>" +
        "</div>";

      var cnfMigBtn = card.querySelector('[data-c-act="confirm-mig"]');
      if (cnfMigBtn) {
        cnfMigBtn.addEventListener("click", function (ev) {
          ev.stopPropagation();
          var targetList = getCommentsForCrystal(targetCrys);
          for (var ci = 0; ci < targetList.length; ci++) {
            if (targetList[ci].comment_id === cm.comment_id) {
              targetList[ci].migration_status = "ATTACHED";
              targetList[ci].migration_reason = null;
              break;
            }
          }
          state.hasUnsavedOfflineComments = true;
          renderDock();
          showToast("已确认该批注在当前版本的挂接状态");
        });
      }

      card.querySelector(".comment-card-hdr").addEventListener("click", function () {
        focusSpatialComment(targetFigId, cm.comment_id, null);
      });
      card.querySelector('[data-c-act="toggle"]').addEventListener("click", function (ev) {
        ev.stopPropagation();
        if (state.commentFilter !== "all") {
          GlossMotion.animateExitAndRun(card, function () {
            setSpatialCommentStatus(targetFigId, cm.comment_id, isRes ? "open" : "resolved");
          });
        } else {
          setSpatialCommentStatus(targetFigId, cm.comment_id, isRes ? "open" : "resolved");
        }
      });
      var delBtn = card.querySelector('[data-c-act="del"]');
      if (delBtn) {
        GlossMotion.wireHoldToConfirm(
          delBtn,
          function () {
            GlossMotion.animateExitAndRun(card, function () {
              deleteSpatialComment(targetFigId, cm.comment_id);
            });
          },
          { duration: 600, cancelMessage: "长按删除按钮 0.6 秒可确认删除批注（已取消防误触）" }
        );
      }
      var rInp = card.querySelector("[data-c-reply-inp]");
      function doReply() {
        var v = (rInp.value || "").trim();
        if (!v) return;
        rInp.value = "";
        replySpatialComment(targetFigId, cm.comment_id, v, { author: "user" });
      }
      card.querySelector('[data-c-act="reply"]').addEventListener("click", doReply);
      rInp.addEventListener("keydown", function (ev) { if (ev.key === "Enter") doReply(); });

      card.querySelectorAll("[data-dock-art]").forEach(function (b) {
        b.addEventListener("click", function () {
          var aid = b.getAttribute("data-dock-art");
          if (state.activeFigId !== targetFigId) setActiveFigure(targetFigId, false);
          delete state.disabledArtifactIds[aid];
          state.activeDockArtifactId = aid;
          state.dockTab = "artifacts";
          renderAll();
        });
      });
      card.querySelectorAll("[data-dock-view]").forEach(function (b) {
        b.addEventListener("click", function () {
          var vid = b.getAttribute("data-dock-view");
          if (targetCrys.views && targetCrys.views[vid]) {
            if (state.activeFigId !== targetFigId) setActiveFigure(targetFigId, false);
            targetCrys.editDoc.activeViewId = vid;
            scheduleSaveCanvasEdits(targetCrys);
            renderAll();
          }
        });
      });

      container.appendChild(card);
    });
  }

  function renderInspectTab(container) {
    var crys = getActiveCrystal();
    if (!crys) {
      container.innerHTML = '<div class="muted-empty">请先载入 .gloss 对象</div>';
      return;
    }

    var bench = typeof GlossBench !== "undefined" && GlossBench.active();
    if (bench && GlossBench.canInspect()) return GlossReader.inspect(container);
    var bizTableCount = Object.keys(crys.tables).filter(function (t) { return !isInternalBuiltTable(t); }).length || Object.keys(crys.tables).length;
    var subBar = document.createElement("div");
    subBar.className = "chip-row";
    subBar.setAttribute("data-inspect-subbar", "1");
    [
      { id: "selection", label: "选区" },
      { id: "table", label: "表格 " + bizTableCount },
      { id: "source", label: "代码" },
      { id: "trust", label: "核验" },
    ].forEach(function (t) {
      var b = document.createElement("button");
      b.className = "chip" + (state.inspectSubTab === t.id ? " active" : "");
      b.type = "button";
      b.dataset.inspect = t.id;
      if (t.id === "source" && !crys.sources.length || t.id === "table" && !bizTableCount) return;
      b.textContent = t.label;
      b.addEventListener("click", function () { state.inspectSubTab = t.id; renderDock(); });
      subBar.appendChild(b);
    });
    if (!bench) container.appendChild(subBar);
    else if (state.inspectSubTab !== "selection") GlossBench.backLink(container);

    if (state.inspectSubTab === "selection") {
      // Selected editable text inspector (Single or Shift+Click Multi-Select: Batch Style + Figma Align/Distribute + Paired Halo Sync!)
      if (state.selectedTextEl && state.selectedTextEl.figId === crys.figure_id) {
        var selTextIds = getSelectedTextIds(crys);
        var isMultiText = selTextIds.length > 1;
        var eid = state.selectedTextEl.elementId;
        var em = crys.elMeta[eid];
        if (!crys.editDoc.textStyles) crys.editDoc.textStyles = {};
        var sty = crys.editDoc.textStyles[eid] || {};
        var curTxt = crys.editDoc.textOverrides[eid] !== undefined ? crys.editDoc.textOverrides[eid] : (em ? em.text : "");
        var curFs = Number(sty.fontSize || (em && em.font_size) || 10.5);
        var curBold = sty.fontWeight === "700" || sty.fontWeight === "bold";
        var curItalic = sty.fontStyle === "italic";
        var curFont = sty.fontFamily || "";
        var curFill = sty.fill || "";
        var curOff = (crys.editDoc.textOffsets && crys.editDoc.textOffsets[eid]) || null;
        var movedDist = curOff ? Math.hypot(curOff.dx, curOff.dy) : 0;
        var curLeader = Boolean(sty.leader);
        var haloCnt = (em && em.halo_ids) ? em.halo_ids.length : 0;
        var swatches = [
          { hex: "#131822", label: "深墨" },
          { hex: "#1d4e89", label: "顶刊蓝" },
          { hex: "#a61e2a", label: "重点红" },
          { hex: "#0d684c", label: "强调绿" },
          { hex: "#555e6f", label: "次级灰" },
        ];
        var tSec = document.createElement("div");
        tSec.className = "k-section";
        var txtTitle = isMultiText
          ? ("批量文字样式微调 · 已选 " + selTextIds.length + " 项")
          : ("文字样式微调" + (state.showTechFields ? (" · " + escHtml(eid)) : ""));
        tSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">' + txtTitle + '</span><span class="chip ok">可编辑</span></div>' +
          '<div class="k-body">' +
            (isMultiText
              ? '<div class="chip-row">' + selTextIds.slice(0, 8).map(function (sid) {
                  var sem = crys.elMeta[sid];
                  var st = (crys.editDoc.textOverrides[sid] !== undefined ? crys.editDoc.textOverrides[sid] : (sem ? sem.text : sid));
                  return '<span class="chip active">' + escHtml(String(st || sid).slice(0, 18)) + "</span>";
                }).join("") + (selTextIds.length > 8 ? '<span class="chip">+' + (selTextIds.length - 8) + "</span>" : "") + "</div>"
              : (haloCnt > 0 ? '<div class="chip active" style="width:fit-content;font-size:10px;">已自动联动 ' + haloCnt + " 层白边描边克隆（拖拽/改字零鬼影）</div>" : "") +
                '<input class="input" id="inp-sel-text" value="' + escHtml(curTxt) + '" />') +
            '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;">' +
              '<div style="display:flex;align-items:center;gap:4px;">' +
                '<button class="btn sm" id="btn-fs-down" type="button" title="缩小字号">A−</button>' +
                '<span class="mono" style="font-size:11px;min-width:42px;text-align:center;" id="lbl-cur-fs">' + curFs.toFixed(1) + "pt</span>" +
                '<button class="btn sm" id="btn-fs-up" type="button" title="放大字号">A+</button>' +
                '<button class="btn sm' + (curBold ? " ink" : "") + '" id="btn-fw-bold" type="button" title="加粗"><strong>B</strong></button>' +
                '<button class="btn sm' + (curItalic ? " ink" : "") + '" id="btn-fs-italic" type="button" title="斜体（如基因名）"><em>I</em></button>' +
              "</div>" +
              '<div class="swatch-row">' +
                swatches.map(function (sw) {
                  return '<button class="swatch-btn' + (curFill.toLowerCase() === sw.hex ? " active" : "") + '" data-sw="' + sw.hex + '" style="background:' + sw.hex + ';" title="' + sw.label + '" type="button"></button>';
                }).join("") +
              "</div>" +
            "</div>" +
            '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;">' +
              '<div class="chip-row">' +
                '<button class="chip' + (curFont === "sans" ? " active" : "") + '" data-ff="sans" type="button">Sans</button>' +
                '<button class="chip' + (curFont === "serif" ? " active" : "") + '" data-ff="serif" type="button">Serif</button>' +
                '<button class="chip' + (curFont === "mono" ? " active" : "") + '" data-ff="mono" type="button">Mono</button>' +
              "</div>" +
              (!isMultiText && movedDist > 7 && !(_svgMountCache[crys.figure_id]?.__leaders?.[eid]) ? '<button class="btn sm' + (curLeader ? " accent" : "") + '" id="btn-toggle-leader" type="button">' + (curLeader ? "✓ 牵引线已开" : "显示牵引线") + "</button>" : "") +
            "</div>" +
            (isMultiText
              ? '<div style="display:flex;gap:4px;flex-wrap:wrap;padding-top:4px;border-top:1px solid var(--border-subtle);">' +
                  '<button class="btn sm" data-align="left" type="button" title="左边缘对齐">左对齐</button>' +
                  '<button class="btn sm" data-align="center" type="button" title="水平中线对齐">水平居中</button>' +
                  '<button class="btn sm" data-align="top" type="button" title="顶部对齐">顶对齐</button>' +
                  '<button class="btn sm" data-align="middle" type="button" title="垂直中线对齐">垂直居中</button>' +
                  (selTextIds.length >= 3 ? '<button class="btn sm" data-align="distY" type="button" title="垂直等距分布">纵向等距</button>' : "") +
                  (selTextIds.length >= 3 ? '<button class="btn sm" data-align="distX" type="button" title="水平等距分布">横向等距</button>' : "") +
                "</div>"
              : "") +
            '<div style="display:flex;gap:5px;flex-wrap:wrap;">' +
              (!isMultiText ? '<button class="btn sm ink" id="btn-apply-txt" type="button">更新文本</button>' : "") +
              '<button class="btn sm danger" id="btn-hide-txt" type="button">' + (isMultiText ? ("批量隐藏 (" + selTextIds.length + ")") : "隐藏冗余标签") + "</button>" +
              '<button class="btn sm" id="btn-reset-txt" type="button">' + (isMultiText ? "批量复位" : "复位此标签") + "</button>" +
            "</div>" +
            '<div style="font-size:10.5px;color:var(--text-muted);">Shift+点击多选对齐 · 方向键微调 1pt (Shift 5pt) · Delete 隐藏 · 拖拽吸附（Alt 取消）</div>' +
          "</div>";
        container.appendChild(tSec);

        function mutateStyle(fn) {
          hideCanvasActionPill();
          pushEditHistory(crys);
          selTextIds.forEach(function (id) {
            if (!crys.editDoc.textStyles[id]) crys.editDoc.textStyles[id] = {};
            fn(crys.editDoc.textStyles[id], id);
          });
          var svg = _svgMountCache[crys.figure_id];
          if (svg) { applyEditDocToSvg(crys, svg); renderSvgOverlays(crys, svg); }
          updateUndoRedoButtons();
          scheduleSaveCanvasEdits(crys);
          renderDock();
        }
        var bApply = tSec.querySelector("#btn-apply-txt");
        if (bApply) bApply.addEventListener("click", function () {
          hideCanvasActionPill();
          pushEditHistory(crys);
          crys.editDoc.textOverrides[eid] = tSec.querySelector("#inp-sel-text").value;
          var svg = _svgMountCache[crys.figure_id];
          if (svg) { applyEditDocToSvg(crys, svg); renderSvgOverlays(crys, svg); }
          updateUndoRedoButtons();
          scheduleSaveCanvasEdits(crys);
          renderTopbar();
          renderObjectStrip();
        });
        tSec.querySelectorAll("[data-align]").forEach(function (b) {
          b.addEventListener("click", function () {
            var svg = _svgMountCache[crys.figure_id];
            if (svg && alignSelectedTexts(crys, svg, b.getAttribute("data-align"))) {
              showToast("已完成批量对齐分布（⌘Z 可撤销）");
            }
          });
        });
        tSec.querySelector("#btn-fs-down").addEventListener("click", function () {
          mutateStyle(function (s) { s.fontSize = Math.max(5.5, Number((curFs - 1.0).toFixed(1))); });
        });
        tSec.querySelector("#btn-fs-up").addEventListener("click", function () {
          mutateStyle(function (s) { s.fontSize = Math.min(24, Number((curFs + 1.0).toFixed(1))); });
        });
        tSec.querySelector("#btn-fw-bold").addEventListener("click", function () {
          mutateStyle(function (s) { s.fontWeight = curBold ? "400" : "700"; });
        });
        tSec.querySelector("#btn-fs-italic").addEventListener("click", function () {
          mutateStyle(function (s) { s.fontStyle = curItalic ? "normal" : "italic"; });
        });
        tSec.querySelectorAll("[data-ff]").forEach(function (b) {
          b.addEventListener("click", function () {
            var ff = b.getAttribute("data-ff");
            mutateStyle(function (s) {
              if (s.fontFamily === ff) delete s.fontFamily;
              else s.fontFamily = ff;
            });
          });
        });
        var lBtn = tSec.querySelector("#btn-toggle-leader");
        if (lBtn) lBtn.addEventListener("click", function () {
          mutateStyle(function (s) { s.leader = !curLeader; });
        });
        tSec.querySelectorAll("[data-sw]").forEach(function (b) {
          b.addEventListener("click", function () {
            var hx = b.getAttribute("data-sw");
            mutateStyle(function (s) { s.fill = hx; });
          });
        });
        if (protectedLeader(crys, selTextIds)) tSec.querySelector("#btn-hide-txt").remove();
        else tSec.querySelector("#btn-hide-txt").addEventListener("click", function () {
          mutateStyle(function (s) { s.hidden = true; });
          state.selectedTextEl = null;
          state.selectedTextIds = [];
          renderDock();
          showToast("已隐藏 " + selTextIds.length + " 个标签及关联白边描边（可在下方一键恢复或 ⌘Z 撤销）");
        });
        tSec.querySelector("#btn-reset-txt").addEventListener("click", function () {
          pushEditHistory(crys);
          selTextIds.forEach(function (id) {
            delete crys.editDoc.textOffsets[id];
            delete crys.editDoc.textOverrides[id];
            delete crys.editDoc.textStyles[id];
          });
          scheduleSaveCanvasEdits(crys);
          renderTopbar();
          renderStage();
          renderDock();
        });
      }

      // 1st-class quick version switcher in Inspect top when views exist
      var quickViewIds = Object.keys(crys.views || {});
      if (!bench && quickViewIds.length > 0) {
        var qvSec = document.createElement("div");
        qvSec.className = "k-section";
        var curV = crys.editDoc.activeViewId || "__original__";
        qvSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">排版与配色版本</span>' +
          (curV !== "__original__" ? '<button class="btn sm' + (state.curtainCompare ? " ink" : "") + '" id="btn-dock-curtain" type="button">⇆ 卷帘对比原图</button>' : "") +
          "</div>" +
          '<div class="k-body"><div class="chip-row">' +
            '<button class="chip' + (curV === "__original__" ? " active" : "") + '" data-qvid="__original__" title="' + escHtml(describeViewTooltip("__original__")) + '" type="button">原图</button>' +
            quickViewIds.map(function (vid) {
              return '<button class="chip' + (curV === vid ? " active" : "") + '" data-qvid="' + escHtml(vid) + '" title="' + escHtml(describeViewTooltip(vid)) + '" type="button">' + escHtml(humanizeViewName(vid)) + "</button>";
            }).join("") +
          "</div></div>";
        container.appendChild(qvSec);
        qvSec.querySelectorAll("[data-qvid]").forEach(function (b) {
          b.addEventListener("click", function () {
            crys.editDoc.activeViewId = b.getAttribute("data-qvid");
            if (crys.editDoc.activeViewId === "__original__") state.curtainCompare = false;
            scheduleSaveCanvasEdits(crys);
            renderAll();
          });
        });
        var dcBtn = qvSec.querySelector("#btn-dock-curtain");
        if (dcBtn) dcBtn.addEventListener("click", function () {
          state.curtainCompare = !state.curtainCompare;
          renderStage();
          renderDock();
        });
      }

      // Figure-level Vector Text Polish Bar — ONLY shown in Edit Mode (never clutters Advisor/Reviewer Review Mode!)
      var editableLabelCount = Object.keys(crys.elMeta).filter(function (k) {
        var e = crys.elMeta[k];
        return e && e.tag === "text" && e.semantic_role === "data_label" && !e.is_halo_clone;
      }).length;
      var totalHaloClones = Object.keys(crys.elMeta).filter(function (k) { return crys.elMeta[k] && crys.elMeta[k].is_halo_clone; }).length;
      var hiddenIds = Object.keys((crys.editDoc && crys.editDoc.textStyles) || {}).filter(function (k) {
        return crys.editDoc.textStyles[k] && crys.editDoc.textStyles[k].hidden;
      });
      var hasAnyVectorEdits =
        Object.keys(crys.editDoc.leaderStyles || {}).length > 0 ||
        Object.keys((crys.editDoc && crys.editDoc.textOffsets) || {}).length > 0 ||
        Object.keys((crys.editDoc && crys.editDoc.textOverrides) || {}).length > 0 ||
        Object.keys((crys.editDoc && crys.editDoc.textStyles) || {}).length > 0;
      var hasTranslationLayer = Boolean(crys.editDoc && crys.editDoc.translations && Object.keys(crys.editDoc.translations).length > 0);
      if (state.uiMode === "edit" && (editableLabelCount >= 2 || hiddenIds.length > 0 || hasTranslationLayer || hasAnyVectorEdits)) {
        var polSec = document.createElement("div");
        polSec.className = "k-section";
        polSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">文字排版微调</span>' +
          '<span style="font-size:10.5px;color:var(--text-muted);">' + (totalHaloClones ? (editableLabelCount + " 处标签 · 白边同步") : (editableLabelCount + " 处可调文字")) + "</span></div>" +
          '<div class="k-body">' +
            '<div style="display:flex;gap:6px;flex-wrap:wrap;">' +
              (editableLabelCount >= 2 ? '<button class="btn sm accent" id="btn-auto-deoverlap" type="button">' + ico("sparkle", "sm") + "自动拉开重叠文字</button>" : "") +
              (hiddenIds.length > 0 ? '<button class="btn sm" id="btn-restore-hidden" type="button">恢复隐藏标签 (' + hiddenIds.length + ")</button>" : "") +
              (hasTranslationLayer ? '<button class="btn sm' + (crys.editDoc.translationActive ? " ink" : "") + '" id="btn-toggle-trans" type="button">' + (crys.editDoc.translationActive ? "切回英文原版" : "开启中文阅读译层") + "</button>" : "") +
              (hasAnyVectorEdits ? '<button class="btn sm" id="btn-reset-all-layout" type="button">重置文字排版</button>' : "") +
            "</div>" +
            '<div style="font-size:11px;color:var(--text-muted);">可拖拽文字微调位置、双击改标题；底层数据点几何坐标全程锁定不被拖偏。</div>' +
          "</div>";
        container.appendChild(polSec);
        var bDeov = polSec.querySelector("#btn-auto-deoverlap");
        if (bDeov) bDeov.addEventListener("click", function () {
          var svg = _svgMountCache[crys.figure_id];
          if (svg) autoDeoverlapEditableLabels(crys, svg);
        });
        var bRest = polSec.querySelector("#btn-restore-hidden");
        if (bRest) bRest.addEventListener("click", function () {
          pushEditHistory(crys);
          hiddenIds.forEach(function (id) { if (crys.editDoc.textStyles[id]) delete crys.editDoc.textStyles[id].hidden; });
          scheduleSaveCanvasEdits(crys);
          renderStage();
          renderDock();
          showToast("已恢复全部隐藏标签");
        });
        var bTr = polSec.querySelector("#btn-toggle-trans");
        if (bTr) bTr.addEventListener("click", function () {
          crys.editDoc.translationActive = !crys.editDoc.translationActive;
          scheduleSaveCanvasEdits(crys);
          renderAll();
          broadcastRuntimeState();
          showToast(crys.editDoc.translationActive ? "已开启中文阅读译层（数据与数值刻度未改动）" : "已切回英文投稿原版");
        });
        var bResetAll = polSec.querySelector("#btn-reset-all-layout");
        if (bResetAll) bResetAll.addEventListener("click", function () {
          pushEditHistory(crys);
          crys.editDoc.leaderStyles = {};
          crys.editDoc.textOffsets = {};
          crys.editDoc.textOverrides = {};
          crys.editDoc.textStyles = {};
          scheduleSaveCanvasEdits(crys);
          renderAll();
          showToast("已重置该图全部矢量文字排版（⌘Z 可撤销）");
        });
      }

      // Edit-Mode-Only Points-of-View Perceptual Advisory Card (strictly hidden in Reviewer Review Mode)
      var percAud = crys.perceptualAudit;
      if (state.uiMode === "edit" && percAud && Array.isArray(percAud.findings) && percAud.findings.length > 0) {
        var POV_CODE_LABELS = {
          PERCEPTUAL_CVD_COLLISION: "色盲区分度提醒",
          PERCEPTUAL_GRAYSCALE_COLLAPSE: "黑白印刷明度提醒",
          PERCEPTUAL_DIVERGING_ASYMMETRY: "正负色标对称性提醒",
          PERCEPTUAL_NON_MONOTONIC_RAMP: "连续色阶单调性提醒",
          PERCEPTUAL_COLOR_OVERLOAD: "分类颜色过多提醒",
          PERCEPTUAL_TRUNCATED_BAR_BASELINE: "柱状图非零基线提醒",
          PERCEPTUAL_DYNAMITE_DISTRIBUTION_LOSS: "柱状图分布遮蔽提醒",
          PERCEPTUAL_SMALL_N_BOXPLOT: "小样本箱线图提醒",
          PERCEPTUAL_OPAQUE_OVERPLOTTING: "实心散点重叠提醒",
          PERCEPTUAL_HEATMAP_RANGE_CRUSH: "热图色阶动态范围提醒",
          PERCEPTUAL_HEATMAP_UNCLUSTERED: "热图聚类排序提示",
          PERCEPTUAL_CHROME_AND_LEGEND_FRICTION: "去噪与直接标注建议",
        };
        var pSec = document.createElement("div");
        pSec.className = "k-section";
        var nWarnP = (percAud.counts && percAud.counts.warn) || 0;
        var pBadge = nWarnP > 0
          ? '<span style="font-size:10.5px;color:var(--amber);font-weight:600;">' + nWarnP + " 项视觉提醒</span>"
          : '<span style="font-size:10.5px;color:var(--accent);">' + percAud.findings.length + " 项优化建议</span>";
        var pItems = percAud.findings.slice(0, 4).map(function (fd) {
          var lbl = POV_CODE_LABELS[fd.code] || fd.code;
          var dotCol = fd.severity === "WARN" ? "var(--amber)" : "var(--accent)";
          return '<div style="padding:5px 7px;border-left:3px solid ' + dotCol + ';background:var(--bg-subtle);border-radius:4px;">' +
            '<div style="font-size:11px;font-weight:600;color:var(--text);">' + escHtml(lbl) + "</div>" +
            '<div style="font-size:10.8px;color:var(--text-sec);margin-top:2px;">' + escHtml(fd.remediation || "") + "</div>" +
          "</div>";
        }).join("");
        var hasAltView = quickViewIds.length > 0;
        pSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">视觉呈现体检（Points of View）</span>' + pBadge + "</div>" +
          '<div class="k-body">' +
            pItems +
            (hasAltView
              ? '<button class="btn sm accent" id="btn-pov-preview-curtain" type="button">⇆ 切换优化版本并卷帘对比原图</button>'
              : "") +
          "</div>";
        container.appendChild(pSec);
        var bCurt = pSec.querySelector("#btn-pov-preview-curtain");
        if (bCurt) {
          bCurt.addEventListener("click", function () {
            var pref = quickViewIds.find(function (v) { return /pov|colorblind|nature/i.test(v); }) || quickViewIds[0];
            crys.editDoc.activeViewId = pref;
            state.curtainCompare = true;
            scheduleSaveCanvasEdits(crys);
            renderAll();
          });
        }
      }

      // Selected callout inspector (Text + Size + Color + Delete)
      if (state.selectedCalloutId) {
        var co = crys.editDoc.callouts.find(function (x) { return x.id === state.selectedCalloutId; });
        if (co) {
          var coFs = Number(co.fontSize || 8.6);
          var coCol = co.color || "#131822";
          var coSwatches = ["#131822", "#1d4e89", "#a61e2a", "#0d684c", "#555e6f"];
          var cSec = document.createElement("div");
          cSec.className = "k-section";
          cSec.innerHTML =
            '<div class="k-hdr"><span class="k-title">锚定引线标注</span><button class="btn sm danger" id="btn-del-co" type="button">删除</button></div>' +
            '<div class="k-body">' +
              '<input class="input" id="inp-co-txt" value="' + escHtml(co.text) + '" />' +
              '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;">' +
                '<div style="display:flex;align-items:center;gap:4px;">' +
                  '<button class="btn sm" id="btn-co-fs-down" type="button">A−</button>' +
                  '<span class="mono" style="font-size:11px;min-width:38px;text-align:center;">' + coFs.toFixed(1) + "pt</span>" +
                  '<button class="btn sm" id="btn-co-fs-up" type="button">A+</button>' +
                "</div>" +
                '<div class="swatch-row">' +
                  coSwatches.map(function (hx) {
                    return '<button class="swatch-btn' + (coCol.toLowerCase() === hx ? " active" : "") + '" data-co-sw="' + hx + '" style="background:' + hx + ';" type="button"></button>';
                  }).join("") +
                "</div>" +
              "</div>" +
              '<div style="font-size:10.5px;color:var(--text-muted);">拖拽引线文字自由移位 · 双击原位改字 · Delete 删除</div>' +
            "</div>";
          container.appendChild(cSec);
          function saveCo() {
            scheduleSaveCanvasEdits(crys);
            var svg = _svgMountCache[crys.figure_id];
            if (svg) renderAnchoredCallouts(crys, svg);
            updateUndoRedoButtons();
            renderDock();
          }
          cSec.querySelector("#inp-co-txt").addEventListener("change", function (ev) {
            pushEditHistory(crys); co.text = ev.target.value; saveCo();
          });
          cSec.querySelector("#btn-co-fs-down").addEventListener("click", function () {
            pushEditHistory(crys); co.fontSize = Math.max(6.0, Number((coFs - 0.8).toFixed(1))); saveCo();
          });
          cSec.querySelector("#btn-co-fs-up").addEventListener("click", function () {
            pushEditHistory(crys); co.fontSize = Math.min(18.0, Number((coFs + 0.8).toFixed(1))); saveCo();
          });
          cSec.querySelectorAll("[data-co-sw]").forEach(function (b) {
            b.addEventListener("click", function () {
              pushEditHistory(crys); co.color = b.getAttribute("data-co-sw"); saveCo();
            });
          });
          cSec.querySelector("#btn-del-co").addEventListener("click", function () {
            pushEditHistory(crys);
            crys.editDoc.callouts = crys.editDoc.callouts.filter(function (x) { return x.id !== co.id; });
            state.selectedCalloutId = null;
            scheduleSaveCanvasEdits(crys);
            renderStage();
            renderDock();
          });
        }
      }

      // Selected data mark or brushed entities
      var mSec = document.createElement("div");
      mSec.className = "k-section";
      if (state.selectedMark && state.selectedMark.row) {
        var r = state.selectedMark.row;
        var visKeys = Object.keys(r).filter(function (k) { return state.showInternalCols || !isHiddenGeomField(k, r[k]); });
        if (!visKeys.length) visKeys = Object.keys(r).filter(function (k) { return k !== "_raw_row_id" && !isWktGeometryValue(r[k]); });
        var rowsHtml = visKeys.map(function (k) {
          var rawV = r[k] !== undefined && r[k] !== null ? String(r[k]) : "";
          var dispV = (isWktGeometryValue(rawV) && rawV.length > 48)
            ? (rawV.slice(0, 45) + "…")
            : (typeof GlossHumanizer !== "undefined" ? GlossHumanizer.formatCellValue(rawV, k) : rawV);
          var dispK = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeColumn(k, crys) : k;
          return '<span class="kv-k" title="' + escHtml(k) + '">' + escHtml(dispK) + '</span><span class="kv-v" title="' + escHtml(rawV.slice(0, 200)) + '">' + escHtml(dispV) + "</span>";
        }).join("");
        mSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">数据点原始数值</span>' +
          '<div style="display:flex;gap:4px;"><button class="btn sm accent" id="btn-ask-agent" type="button" title="同步当前选中点给 AI Agent 并复制简短口令，回对话框直接提问">问 AI</button><button class="btn sm" id="btn-mark-cmt" type="button">' + ico("comment", "sm") + '批注</button><button class="btn sm" id="btn-clr-sel" type="button">清除</button></div></div>' +
          '<div class="k-body"><div class="kv-grid">' + rowsHtml + "</div></div>";
      } else if (state.selectedEntities.length || state.brushedMarks.length) {
        var bmTableHtml = "";
        var bmRows = state.brushedMarks.filter(function (bm) { return bm.row; });
        if (bmRows.length > 1) {
          var sampleCols = Object.keys(bmRows[0].row).filter(function (k) { return !isHiddenGeomField(k, bmRows[0].row[k]); }).slice(0, 5);
          if (!sampleCols.length) sampleCols = Object.keys(bmRows[0].row).filter(function (k) { return !isWktGeometryValue(bmRows[0].row[k]); }).slice(0, 5);
          bmTableHtml =
            '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;margin-top:4px;">' +
              '<span style="font-size:11px;font-weight:600;color:var(--text-sec);">框选数据明细 (' + bmRows.length + ' 项)</span>' +
              (typeof GlossDataGrid !== "undefined" ? '<button class="btn sm accent" id="btn-brush-full-tbl" type="button">全屏宽表查看全部</button>' : "") +
            "</div>" +
            '<div class="mini-table-wrap"><table class="mini-table"><thead><tr>' +
              sampleCols.map(function (c) {
                var hc = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeColumn(c, crys) : c;
                return '<th title="' + escHtml(c) + '">' + escHtml(hc) + "</th>";
              }).join("") +
            "</tr></thead><tbody>" +
              bmRows.slice(0, 20).map(function (bm) {
                return "<tr>" + sampleCols.map(function (c) {
                  var rawVal = String(bm.row[c] !== undefined && bm.row[c] !== null ? bm.row[c] : "");
                  var fmtVal = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.formatCellValue(rawVal, c) : rawVal;
                  return '<td title="' + escHtml(rawVal.slice(0, 160)) + '">' + escHtml(fmtVal.replace(/\s+/g, " ").slice(0, 42)) + "</td>";
                }).join("") + "</tr>";
              }).join("") +
            "</tbody></table></div>";
        } else if (!state.activeClade && state.selectedEntities.length <= 2) {
          // Immediately surface primary business fields for 1-2 selected entities (for >=3 or clade selection, keep compact so Clade/GroupContrast cards sit above the fold!)
          var entSummaries = extractEntitySummaryFields(crys, state.selectedEntities);
          if (entSummaries.length) {
            bmTableHtml = entSummaries.map(function (es) {
              var kvHtml = es.pairs.map(function (p) {
                var pk = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.humanizeColumn(p[0], crys) : p[0];
                var pv = typeof GlossHumanizer !== "undefined" ? GlossHumanizer.formatCellValue(p[1], p[0]) : p[1];
                return '<span class="kv-k" title="' + escHtml(p[0]) + '">' + escHtml(pk) + '</span><span class="kv-v" title="' + escHtml(String(p[1])) + '">' + escHtml(pv) + "</span>";
              }).join("");
              return '<div style="margin-top:6px;padding-top:6px;border-top:1px solid var(--border-subtle);">' +
                '<div style="font-size:11px;font-weight:600;color:var(--text-sec);margin-bottom:4px;">' + escHtml(es.entity) + ' · ' + escHtml(humanizeTableName(es.table)) + '</div>' +
                '<div class="kv-grid">' + kvHtml + "</div></div>";
            }).join("");
          }
        }
        mSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">' + (bmRows.length > 1 ? ("框选数据 (" + bmRows.length + " 项)") : ("已选对象 (" + state.selectedEntities.length + ")")) + '</span>' +
          '<div style="display:flex;gap:4px;"><button class="btn sm accent" id="btn-ask-agent" type="button" title="同步当前选中对象给 AI Agent 并复制简短口令，回对话框直接提问">问 AI</button><button class="btn sm" id="btn-mark-cmt" type="button">' + ico("comment", "sm") + '批注</button><button class="btn sm" id="btn-clr-sel" type="button">清除</button></div></div>' +
          '<div class="k-body"><div class="chip-row">' +
            state.selectedEntities.slice(0, 30).map(function (e) {
              return state.selectedEntities.length > 1
                ? '<button class="chip active" data-sel-ent="' + escHtml(e) + '" type="button" title="点击单独聚焦此对象">' + escHtml(e) + "</button>"
                : '<span class="chip active">' + escHtml(e) + "</span>";
            }).join("") +
            (state.selectedEntities.length > 30 ? '<span class="chip">+' + (state.selectedEntities.length - 30) + " 项</span>" : "") +
          "</div>" + bmTableHtml + "</div>";
      } else {
        mSec.innerHTML = '<div class="k-body"><strong>' + escHtml(getLiveDisplayName(crys)) +
          '</strong><div>在图上点选或框选数据，查看对应数值与跨图匹配。</div></div>';
      }
      if (state.selectedMark || state.selectedEntities.length || state.brushedMarks.length) {
        container.insertBefore(mSec, bench ? container.firstChild : subBar.nextSibling);
      } else if (!state.selectedTextEl && !state.selectedCalloutId) container.appendChild(mSec);
      mSec.querySelectorAll("[data-sel-ent]").forEach(function (b) {
        b.addEventListener("click", function () {
          setSelection([b.getAttribute("data-sel-ent")], { openInspect: true });
        });
      });
      var clrBtn = mSec.querySelector("#btn-clr-sel");
      if (clrBtn) clrBtn.addEventListener("click", clearSelection);
      var askAiBtn = mSec.querySelector("#btn-ask-agent");
      if (askAiBtn && typeof dispatchInboxQuestion === "function") {
        askAiBtn.addEventListener("click", function () {
          dispatchInboxQuestion("", state.selectedEntities);
        });
      }
      var brushFullBtn = mSec.querySelector("#btn-brush-full-tbl");
      if (brushFullBtn && typeof GlossDataGrid !== "undefined") {
        brushFullBtn.addEventListener("click", function () {
          var bRows = state.brushedMarks.filter(function (x) { return x.row; }).map(function (x) { return x.row; });
          if (bRows.length) {
            GlossDataGrid.openFullscreenTableModal(crys, crys.primaryTableId, {
              rows: bRows,
              title: "框选数据明细 (" + bRows.length + " 项)",
            });
          }
        });
      }
      var mCmtBtn = mSec.querySelector("#btn-mark-cmt");
      if (mCmtBtn) mCmtBtn.addEventListener("click", function () {
        var sm = state.selectedMark;
        var em = sm ? crys.elMeta[sm.elementId] : null;
        var ac = (state.activeClade && state.activeClade.figId === crys.figure_id) ? state.activeClade : null;
        var anchorPt = em && em.center
          ? [Number((em.center[0] + 6).toFixed(2)), Number((em.center[1] - 6).toFixed(2))]
          : (state.brushedBoxPt
            ? [state.brushedBoxPt[2], state.brushedBoxPt[1]]
            : (ac && isFinite(ac.cx) && isFinite(ac.cy) ? [Number(ac.cx.toFixed(2)), Number(ac.cy.toFixed(2))] : null));
        openCommentComposer(
          crys.figure_id,
          {
            kind: state.brushedBoxPt ? "region" : (ac ? "clade" : (sm ? "element" : "figure")),
            point_pt: anchorPt,
            box_pt: state.brushedBoxPt || null,
            element_ids: sm ? [sm.elementId] : state.brushedMarks.map(function (x) { return x.elementId; }).slice(0, 40),
            entities: state.selectedEntities.slice(0, 20),
            view_id: crys.editDoc.activeViewId || "original",
          },
          { x: Math.max(120, window.innerWidth - state.dockWidth - 340), y: 120 }
        );
      });

      // Canonical Grammar Context-Rail Cards (ordered: contrast -> epistemic -> discourse, bounded by budget)
      if (!bench || state.activeClade) renderGrammarContextRailCards(crys, container);
      return;
    }

    if (state.inspectSubTab === "table") {
      var allTids = Object.keys(crys.tables);
      if (!allTids.length) { container.appendChild(document.createTextNode("无嵌入数据表")); return; }
      var bizTids = allTids.filter(function (t) { return !isInternalBuiltTable(t); });
      var internalTids = allTids.filter(function (t) { return isInternalBuiltTable(t); });
      var visibleTids = (state.showInternalTables || !bizTids.length) ? allTids : bizTids;
      if (!state.activeTableId || visibleTids.indexOf(state.activeTableId) < 0) {
        state.activeTableId = (crys.primaryTableId && visibleTids.indexOf(crys.primaryTableId) >= 0) ? crys.primaryTableId : visibleTids[0];
      }

      var tSec2 = document.createElement("div");
      tSec2.className = "k-section";
      tSec2.innerHTML =
        '<div class="k-hdr" style="flex-wrap:wrap;gap:4px;"><div class="chip-row">' +
          visibleTids.map(function (id) { return '<button class="chip' + (id === state.activeTableId ? " active" : "") + '" data-tid="' + escHtml(id) + '" title="' + escHtml(id) + '" type="button">' + escHtml(humanizeTableName(id)) + "</button>"; }).join("") +
          (internalTids.length && bizTids.length
            ? '<button class="chip" id="btn-tog-int-tbl" type="button" style="opacity:0.75;">' + (state.showInternalTables ? "隐藏绘图中间表" : ("+ 绘图中间表 (" + internalTids.length + ")")) + "</button>"
            : "") +
        '</div><span class="mono" id="tbl-match-count" style="font-size:10px;color:var(--text-muted);"></span></div>' +
        '<div class="k-body" style="padding:8px;">' +
          '<div id="tbl-results-host"></div>' +
          '<div style="font-size:10.5px;color:var(--text-muted);">点击数据行可在图中定位，打开全屏宽表可查看所有列。</div>' +
        "</div>";
      container.appendChild(tSec2);

      function updateTableResultsDom() {
        var hostEl = tSec2.querySelector("#tbl-results-host");
        if (!hostEl) return;
        _destroyDockTableCtrl();
        if (typeof GlossDataGrid !== "undefined") {
          _activeDockTableCtrl = GlossDataGrid.mountTableView(hostEl, crys, state.activeTableId, {
            compact: true,
            query: state.tableSearch,
            showInternalCols: state.showInternalCols,
            onQueryChange: function (q) { state.tableSearch = q; },
          });
          return;
        }
        var res = queryCrystalTable(crys, state.activeTableId, { search: state.tableSearch, limit: 60 });
        var cntEl = tSec2.querySelector("#tbl-match-count");
        if (cntEl) cntEl.textContent = res.matched_rows + " / " + res.total_rows + " 行";
        var sampleRow = res.rows[0] || {};
        var cols = res.columns.filter(function (c) { return state.showInternalCols || !isHiddenGeomField(c, sampleRow[c]); });
        if (!cols.length) cols = res.columns;
        cols = cols.slice(0, 12);
        hostEl.innerHTML =
          '<div class="mini-table-wrap"><table class="mini-table"><thead><tr>' +
            cols.map(function (c) { return "<th>" + escHtml(c) + "</th>"; }).join("") +
          "</tr></thead><tbody>" +
            res.rows.map(function (r, rIdx) {
              return '<tr data-tbl-row="' + rIdx + '">' + cols.map(function (c) { return "<td>" + escHtml(String(r[c] !== undefined ? r[c] : "").slice(0, 36)) + "</td>"; }).join("") + "</tr>";
            }).join("") +
          "</tbody></table></div>";
      }

      updateTableResultsDom();
      tSec2.querySelectorAll("[data-tid]").forEach(function (b) {
        b.addEventListener("click", function () { state.activeTableId = b.getAttribute("data-tid"); renderDock(); });
      });
      var bIntTbl = tSec2.querySelector("#btn-tog-int-tbl");
      if (bIntTbl) bIntTbl.addEventListener("click", function () { state.showInternalTables = !state.showInternalTables; renderDock(); });
      return;
    }

    if (state.inspectSubTab === "source") {
      if (!crys.sources.length) {
        var emS = document.createElement("div");
        emS.className = "muted-empty";
        emS.textContent = "该图表对象未附带源码快照。";
        container.appendChild(emS);
        return;
      }
      var curSrc = crys.sources[state.activeSourceIdx] || crys.sources[0];
      var sSec = document.createElement("div");
      sSec.className = "k-section";
      sSec.innerHTML =
        '<div class="k-hdr"><div class="chip-row">' +
          crys.sources.map(function (s, idx) { return '<button class="chip' + (idx === state.activeSourceIdx ? " active" : "") + '" data-sidx="' + idx + '" type="button">' + escHtml(s.name) + "</button>"; }).join("") +
        "</div></div>" +
        '<div class="k-body"><pre class="code-box">' + escHtml(curSrc.text) + "</pre></div>";
      container.appendChild(sSec);
      sSec.querySelectorAll("[data-sidx]").forEach(function (b) {
        b.addEventListener("click", function () { state.activeSourceIdx = Number(b.getAttribute("data-sidx")); renderDock(); });
      });
      return;
    }

    if (state.inspectSubTab === "trust") {
      renderSpaceTab(container);
    }
  }

  function renderSpaceTab(container, hasResearch) {
    var crys = getActiveCrystal();
    if (!crys) return;
    var viewIds = Object.keys(crys.views || {});
    var report = activeTrustReport(crys);
    var trSec = document.createElement("div");
    trSec.className = "k-section";
    trSec.innerHTML = '<div class="k-hdr"><span class="k-title">图表核验</span>' +
      '<button type="button" class="btn sm">查看明细</button></div><div class="k-body">' +
      '<strong>' + escHtml(report.title) + '</strong>' +
      (report.tone === "fail" ? "" : trustCounts(report.facts)) +
      (crys.editedOffline && !report.pending ? '<span>离线编辑尚未复核。</span>' : "") + '</div>';
    trSec.querySelector("button").onclick = openTrustModal;
    container.appendChild(trSec);

    // 2. Compiled .gloss.view Variants Switcher
    var vSec = document.createElement("div");
    vSec.className = "k-section";
    vSec.innerHTML =
      '<div class="k-hdr"><span class="k-title">排版与配色版本</span><span class="mono" style="font-size:10px;">' + (viewIds.length + 1) + " 个版本</span></div>" +
      '<div class="k-body"><div class="chip-row">' +
        '<button class="chip' + (crys.editDoc.activeViewId === "__original__" ? " active" : "") + '" data-vid="__original__" title="' + escHtml(describeViewTooltip("__original__")) + '" type="button">原图</button>' +
        viewIds.map(function (vid) {
          return '<button class="chip' + (crys.editDoc.activeViewId === vid ? " active" : "") + '" data-vid="' + escHtml(vid) + '" title="' + escHtml(describeViewTooltip(vid)) + '" type="button">' + escHtml(humanizeViewName(vid)) + "</button>";
        }).join("") +
      "</div></div>";
    container.appendChild(vSec);
    vSec.querySelectorAll("[data-vid]").forEach(function (b) {
      b.addEventListener("click", function () {
        crys.editDoc.activeViewId = b.getAttribute("data-vid");
        if (crys.editDoc.activeViewId === "__original__") state.curtainCompare = false;
        scheduleSaveCanvasEdits(crys);
        renderAll();
      });
    });

    if (hasResearch) return;
    if (typeof GlossResearch !== "undefined") {
      var browser = GlossResearch.browser(crys);
      if (browser) container.appendChild(browser);
      return;
    }
    // Lightweight viewer without the research module.
    var ws = crys.workspace || {};
    var hyps = ws.hypotheses || [];
    var evs = ws.evidence || [];
    if (hyps.length || evs.length) {
      var verdictCn = { supports: "数据支持", refutes: "数据反驳", unmeasured: "暂未测量" };
      var epSec = document.createElement("div");
      epSec.className = "k-section";
      epSec.innerHTML =
        '<div class="k-hdr"><span class="k-title">验证与讨论记录</span><span style="font-size:10.5px;color:var(--text-muted);">' + evs.length + " 条依据 · " + hyps.length + " 项核验</span></div>" +
        '<div class="k-body">' +
          hyps.map(function (h) {
            var st = h.reverification_status || "pending_check";
            var cls = st === "supports" ? "ok" : (st === "refutes" ? "bad" : "warn");
            return '<div style="font-size:12px;display:flex;flex-direction:column;gap:3px;padding-bottom:6px;border-bottom:1px solid var(--border-subtle);">' +
              '<div><span class="chip ' + cls + '" style="font-size:10px;padding:1px 6px;">' + escHtml(verdictCn[st] || st) + '</span> <strong>' + GlossReferences.atom(h.hypothesis_id,"code") + "</strong></div>" +
              '<div style="color:var(--text-sec);">' + GlossReferences.prose(h.statement) + "</div>" +
            "</div>";
          }).join("") +
        "</div>";
      container.appendChild(epSec);
    }
  }

  /* ===== T09 OFFLINE FIGURE DIFF VIEW ===== */
  function computeOfflineFigureDiff(oldCrys, newCrys) {
    if (!oldCrys || !newCrys) return null;
    var oldEnts = Object.keys(oldCrys.entityToMarks || {});
    var newEnts = Object.keys(newCrys.entityToMarks || {});
    var oldSet = {}, newSet = {};
    oldEnts.forEach(function (e) { oldSet[e] = true; });
    newEnts.forEach(function (e) { newSet[e] = true; });
    var added = newEnts.filter(function (e) { return !oldSet[e]; }).sort();
    var removed = oldEnts.filter(function (e) { return !newSet[e]; }).sort();
    var retained = newEnts.filter(function (e) { return Boolean(oldSet[e]); }).sort();
    var lineageConfirmed = Boolean(newCrys.parent_capture_id && newCrys.parent_capture_id === oldCrys.capture_id);

    // Compare numeric/categorical values across shared non-internal tables when available
    var valueChanges = [];
    var oTables = oldCrys.tables || {};
    var nTables = newCrys.tables || {};
    var candTids = Object.keys(oTables).filter(function (tid) {
      return !isInternalBuiltTable(tid) && nTables[tid] && oTables[tid].rows && nTables[tid].rows;
    });
    if (!candTids.length && oldCrys.primaryTableId && oTables[oldCrys.primaryTableId] && nTables[oldCrys.primaryTableId]) {
      candTids = [oldCrys.primaryTableId];
    }
    var entsDef = (oldCrys.assetMap && oldCrys.assetMap.entities) || [];
    candTids.forEach(function (tid) {
      var oTbl = oTables[tid];
      var nTbl = nTables[tid];
      var oCols = (oTbl && (oTbl.cols || oTbl.columns)) || [];
      var nCols = (nTbl && (nTbl.cols || nTbl.columns)) || [];
      if (!oCols.length || !nCols.length) return;
      var keyCol = null;
      for (var i = 0; i < entsDef.length; i++) {
        var bindings = entsDef[i].bindings || [];
        for (var j = 0; j < bindings.length; j++) {
          var bj = bindings[j];
          if (bj && bj.column && oCols.indexOf(bj.column) >= 0 && nCols.indexOf(bj.column) >= 0) {
            if (!bj.table_id || bj.table_id === tid) {
              keyCol = bj.column;
              break;
            }
          }
        }
        if (keyCol) break;
      }
      if (!keyCol) return;
      var oByK = {}, nByK = {};
      oTbl.rows.forEach(function (r) { var k = String(r[keyCol] || "").trim(); if (k) oByK[k] = r; });
      nTbl.rows.forEach(function (r) { var k = String(r[keyCol] || "").trim(); if (k) nByK[k] = r; });
      var sharedCols = oCols.filter(function (c) { return c !== "_row_id" && c !== keyCol && nCols.indexOf(c) >= 0; });
      Object.keys(oByK).forEach(function (k) {
        if (!nByK[k]) return;
        sharedCols.forEach(function (col) {
          var ov = String(oByK[k][col] == null ? "" : oByK[k][col]).trim();
          var nv = String(nByK[k][col] == null ? "" : nByK[k][col]).trim();
          if (ov !== nv) valueChanges.push({ entity: k, column: col, old_value: ov, new_value: nv });
        });
      });
    });

    var oDrops = GlossTrust.rows(oldCrys).records.map(function (d) { return d.entity; });
    var nDrops = GlossTrust.rows(newCrys).records.map(function (d) { return d.entity; });
    var persistingDrops = nDrops.filter(function (e) { return oDrops.indexOf(e) >= 0; });

    return {
      old_figure_id: oldCrys.figure_id,
      new_figure_id: newCrys.figure_id,
      lineage_confirmed: lineageConfirmed,
      old_entity_count: oldEnts.length,
      new_entity_count: newEnts.length,
      retained_count: retained.length,
      added_entities: added,
      removed_entities: removed,
      value_changes: valueChanges,
      persisting_drops: persistingDrops,
    };
  }

  /* ===== T09 + FIVE-PILLAR UNIFIED FIGURE DIFF HUB ===== */
  function findMatchingRevision(oldCrys, newCrys) {
    if (!newCrys) return null;
    var revs = (newCrys.workspace && newCrys.workspace.revisions) || [];
    if (!revs.length) return null;
    var exact = revs.find(function (r) {
      return oldCrys && r.old_capture_id === oldCrys.capture_id && r.new_capture_id === newCrys.capture_id;
    });
    if (exact) return exact;
    var byFig = revs.find(function (r) {
      return oldCrys && r.old_figure_id === oldCrys.figure_id && r.new_figure_id === newCrys.figure_id;
    });
    if (byFig) return byFig;
    return revs.find(function (r) { return r.new_capture_id === newCrys.capture_id; }) || revs[0];
  }

  function resolveDefaultDiffPair() {
    var figs = state.figureOrder || [];
    if (figs.length < 2) return null;
    var newFid = state.diffNewFigId && state.crystals[state.diffNewFigId] ? state.diffNewFigId : (state.activeFigId || figs[figs.length - 1]);
    var oldFid = state.diffOldFigId && state.crystals[state.diffOldFigId] && state.diffOldFigId !== newFid ? state.diffOldFigId : null;
    if (!oldFid) {
      var newC = state.crystals[newFid];
      if (newC && newC.parent_capture_id) {
        oldFid = figs.find(function (f) { return f !== newFid && state.crystals[f].capture_id === newC.parent_capture_id; }) || null;
      }
      // If active figure itself is a parent, prefer pairing it as oldFid -> its child as newFid
      if (!oldFid && newC) {
        var childFid = figs.find(function (f) { return f !== newFid && state.crystals[f].parent_capture_id === newC.capture_id; });
        if (childFid) {
          oldFid = newFid;
          newFid = childFid;
        }
      }
      if (!oldFid) oldFid = figs.find(function (f) { return f !== newFid; }) || figs[0];
    }
    return { oldFid: oldFid, newFid: newFid };
  }

  function computeDiffHubSummary(oldCrys, newCrys) {
    var diff = computeOfflineFigureDiff(oldCrys, newCrys);
    if (!diff) return null;
    var rev = findMatchingRevision(oldCrys, newCrys);
    var revCounts = (rev && rev.summary_counts) || {};
    var revItems = (rev && rev.revision_items) || [];
    var revCov = (rev && rev.coverage_gaps) || {};

    // Pillar 2: Safe View Replay summary
    var oldViews = (oldCrys && oldCrys.views) || {};
    var newViews = (newCrys && newCrys.views) || {};
    var replayedViews = [];
    Object.keys(newViews).forEach(function (vid) {
      var v = newViews[vid] || {};
      var sp = v.spec || {};
      var rec = v.receipt || {};
      var isFromOld = Boolean(
        (sp.replayed_from_capture_id && oldCrys && sp.replayed_from_capture_id === oldCrys.capture_id) ||
        /replay/i.test(vid) ||
        (oldViews[vid] != null) ||
        (sp.profile && Object.keys(oldViews).some(function (ov) { return oldViews[ov] && oldViews[ov].spec && oldViews[ov].spec.profile === sp.profile; }))
      );
      replayedViews.push({
        view_id: vid,
        label: humanizeViewName(vid),
        replayed_from_old: isFromOld,
        ok: rec.ok !== false,
        max_drift_pt: rec.max_affine_residual_pt != null ? Number(rec.max_affine_residual_pt) : 0,
        stripped_gates: (sp.stripped_stale_authorized_gates || []),
      });
    });

    // Pillar 3: Spatial Comment Migration summary
    var newCmts = getCommentsForCrystal(newCrys) || [];
    var oldCmts = getCommentsForCrystal(oldCrys) || [];
    var pendingCmts = newCmts.filter(function (c) { return c.migration_status === "PENDING_CONFIRMATION"; });
    var migratedAttachedCmts = newCmts.filter(function (c) {
      return c.migration_status !== "PENDING_CONFIRMATION" && (c.migrated_from_capture_id || (c.source_capture_id && c.source_capture_id !== newCrys.capture_id));
    });
    var attachedCmts = newCmts.filter(function (c) { return c.migration_status !== "PENDING_CONFIRMATION"; });

    // Pillar 4: Epistemic Ledger Re-verification summary
    var oldHyps = (oldCrys && oldCrys.workspace && oldCrys.workspace.hypotheses) || [];
    var newHyps = (newCrys && newCrys.workspace && newCrys.workspace.hypotheses) || [];
    var newDecisions = (newCrys && newCrys.workspace && newCrys.workspace.decisions) || [];
    var newHypById = {};
    newHyps.forEach(function (h) { if (h.hypothesis_id) newHypById[h.hypothesis_id] = h; });
    var hasDataShift = Boolean(diff.added_entities.length || diff.removed_entities.length || diff.value_changes.length || (rev && rev.has_substantive_data_change));
    var staleHyps = oldHyps.filter(function (h) { return hasDataShift && h.hypothesis_id && !newHypById[h.hypothesis_id]; });

    var actionableCount =
      (revCounts.MUST_UPDATE || 0) +
      (revCounts.PREEXISTING_ISSUE || 0) +
      pendingCmts.length +
      staleHyps.length;

    return {
      diff: diff,
      revision: rev,
      revCounts: revCounts,
      revItems: revItems,
      revCov: revCov,
      replayedViews: replayedViews,
      oldCommentCount: oldCmts.length,
      attachedComments: attachedCmts,
      migratedAttachedComments: migratedAttachedCmts,
      pendingComments: pendingCmts,
      oldHypotheses: oldHyps,
      newHypotheses: newHyps,
      staleHypotheses: staleHyps,
      decisionsCount: newDecisions.length,
      actionableCount: actionableCount,
    };
  }

  function renderDiffTab(container) {
    var figs = state.figureOrder || [];
    if (figs.length < 2) {
      container.innerHTML =
        '<div class="k-section"><div class="k-hdr"><span class="k-title">版本差异中枢 (Figure Diff)</span></div>' +
        '<div class="k-body"><div class="muted-empty" style="text-align:left;padding:4px 2px;">' +
          "当前仅载入了 1 张图。载入新旧两版 <code>.gloss</code> 图后，即可在一个面板内串联语义图谱对齐、审计原稿修订清单、排版安全重放、空间批注迁移与假说回炉状态。" +
        "</div></div></div>";
      return;
    }
    var pair = resolveDefaultDiffPair();
    var oldFid = pair.oldFid;
    var newFid = pair.newFid;
    state.diffOldFigId = oldFid;
    state.diffNewFigId = newFid;

    var oldCrys = state.crystals[oldFid];
    var newCrys = state.crystals[newFid];
    var hub = computeDiffHubSummary(oldCrys, newCrys);
    var diff = hub.diff;
    var rev = hub.revision;

    // ===== 0. COMMAND CENTER HEADER + PILLAR 1: SEMANTIC GRAPH & LINEAGE =====
    var sec = document.createElement("div");
    sec.className = "k-section diff-hub-core";
    var revMust = (hub.revCounts.MUST_UPDATE || 0) + (hub.revCounts.PREEXISTING_ISSUE || 0);
    sec.innerHTML =
      '<div class="k-hdr"><span class="k-title">Figure Diff 修订中枢</span>' +
        '<span class="chip ' + (diff.lineage_confirmed ? "ok" : "warn") + '">' + (diff.lineage_confirmed ? "已确认父子谱系" : "并排对照（未确认谱系）") + "</span>" +
      "</div>" +
      '<div class="k-body" style="display:flex;flex-direction:column;gap:8px;">' +
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">' +
          '<label style="font-size:11px;color:var(--text-muted);">旧图<select id="sel-diff-old" class="input" style="margin-top:2px;">' +
            figs.map(function (f) {
              var cOpt = state.crystals[f];
              var lbl = (cOpt && cOpt.title) ? cOpt.title : f;
              if (lbl.length > 26) lbl = lbl.slice(0, 25) + "…";
              return '<option value="' + escHtml(f) + '"' + (f === oldFid ? " selected" : "") + ">" + escHtml(lbl) + "</option>";
            }).join("") +
          "</select></label>" +
          '<label style="font-size:11px;color:var(--text-muted);">新图<select id="sel-diff-new" class="input" style="margin-top:2px;">' +
            figs.map(function (f) {
              var cOpt = state.crystals[f];
              var lbl = (cOpt && cOpt.title) ? cOpt.title : f;
              if (lbl.length > 26) lbl = lbl.slice(0, 25) + "…";
              return '<option value="' + escHtml(f) + '"' + (f === newFid ? " selected" : "") + ">" + escHtml(lbl) + "</option>";
            }).join("") +
          "</select></label>" +
        "</div>" +
        '<div class="chip-row" style="gap:4px;">' +
          '<span class="chip ' + (revMust > 0 ? "bad" : (rev ? "ok" : "")) + '" style="font-size:10.5px;">审计修订 ' + (rev ? (revMust > 0 ? revMust + " 项需处理" : "已核清") : "仅图级") + "</span>" +
          '<span class="chip ' + (hub.replayedViews.length ? "ok" : "") + '" style="font-size:10.5px;">排版重放 ' + hub.replayedViews.length + " 套</span>" +
          '<span class="chip ' + (hub.pendingComments.length ? "warn" : (hub.attachedComments.length ? "ok" : "")) + '" style="font-size:10.5px;">批注迁移 ' + hub.attachedComments.length + (hub.pendingComments.length ? " · " + hub.pendingComments.length + " 待确认" : "") + "</span>" +
          '<span class="chip ' + (hub.staleHypotheses.length ? "warn" : (hub.newHypotheses.length ? "ok" : "")) + '" style="font-size:10.5px;">假说账本 ' + (hub.staleHypotheses.length ? hub.staleHypotheses.length + " 项待复核" : (hub.newHypotheses.length + " 项已核")) + "</span>" +
        "</div>" +
        '<div class="kv-grid">' +
          '<span class="kv-k">语义图谱对齐</span><span class="kv-v">' + diff.old_entity_count + " → " + diff.new_entity_count + "（保留 " + diff.retained_count + "）</span>" +
          '<span class="kv-k">新增 / 删减</span><span class="kv-v">+' + diff.added_entities.length + " / −" + diff.removed_entities.length + "</span>" +
          '<span class="kv-k">数值变动</span><span class="kv-v">' + diff.value_changes.length + " 项</span>" +
          '<span class="kv-k">持续越界</span><span class="kv-v">' + (diff.persisting_drops.length ? GlossReferences.prose(diff.persisting_drops.join(", ")) : "未发现") + "</span>" +
        "</div>" +
        (diff.added_entities.length
          ? '<div><div style="font-size:11px;font-weight:600;margin-bottom:4px;">新增实体（点击定位新图）</div><div class="chip-row">' +
              diff.added_entities.slice(0, 12).map(function (e) { return '<button class="chip ok" data-diff-ent="' + escHtml(e) + '" type="button">+' + escHtml(e) + "</button>"; }).join("") +
            "</div></div>"
          : "") +
        (diff.removed_entities.length
          ? '<div><div style="font-size:11px;font-weight:600;margin-bottom:4px;">删减实体</div><div class="chip-row">' +
              diff.removed_entities.slice(0, 12).map(function (e) { return '<span class="chip bad">−' + escHtml(e) + "</span>"; }).join("") +
            "</div></div>"
          : "") +
        (diff.value_changes.length
          ? '<div><div style="font-size:11px;font-weight:600;margin-bottom:4px;">同实体数值变动明细（前 3 项 / 共 ' + diff.value_changes.length + " 项）</div>" +
              diff.value_changes.slice(0, 3).map(function (vc) {
                return '<div style="font-size:11.5px;padding:2px 0;border-bottom:1px solid var(--border-subtle);cursor:pointer;" data-diff-ent="' + escHtml(vc.entity) + '">' +
                  "<strong>" + escHtml(vc.entity) + "</strong> · <code>" + escHtml(vc.column) + "</code>: " + escHtml(vc.old_value) + " → <strong>" + escHtml(vc.new_value) + "</strong>" +
                "</div>";
              }).join("") +
            "</div>"
          : "") +
      "</div>";
    container.appendChild(sec);

    sec.querySelector("#sel-diff-old").addEventListener("change", function (ev) { state.diffOldFigId = ev.target.value; renderDock(); });
    sec.querySelector("#sel-diff-new").addEventListener("change", function (ev) { state.diffNewFigId = ev.target.value; renderDock(); });
    sec.querySelectorAll("[data-diff-ent]").forEach(function (el) {
      el.addEventListener("click", function () {
        var ent = el.getAttribute("data-diff-ent");
        if (state.activeFigId !== newFid) setActiveFigure(newFid, false);
        setSelection([ent], { openInspect: false });
      });
    });

    // ===== PILLAR 2: AUDIT & MANUSCRIPT REVISION CHECKLIST =====
    var revSec = document.createElement("div");
    revSec.className = "k-section diff-hub-audit";
    var actBadge = {
      MUST_UPDATE: { label: "本次需改", cls: "bad" },
      PREEXISTING_ISSUE: { label: "原有问题", cls: "warn" },
      NEEDS_REVIEW: { label: "待复核", cls: "warn" },
      STILL_HOLDS: { label: "仍成立", cls: "ok" },
    };
    if (rev && hub.revItems.length) {
      var unboundN = (hub.revCov.unbound_manuscript_sentences || []).length;
      revSec.innerHTML =
        '<div class="k-hdr"><span class="k-title">① 审计与原稿修订清单</span>' +
          '<span style="font-size:10.5px;color:var(--text-muted);">已检 ' + (hub.revCov.checked_claims || 0) + "/" + (hub.revCov.total_claims || hub.revItems.length) + "</span>" +
        "</div>" +
        '<div class="k-body" style="display:flex;flex-direction:column;gap:7px;">' +
          '<div class="chip-row" style="gap:4px;">' +
            '<span class="chip ' + ((hub.revCounts.MUST_UPDATE || 0) ? "bad" : "") + '" style="font-size:10.5px;">本次需改 ' + (hub.revCounts.MUST_UPDATE || 0) + "</span>" +
            '<span class="chip ' + ((hub.revCounts.PREEXISTING_ISSUE || 0) ? "warn" : "") + '" style="font-size:10.5px;">原有问题 ' + (hub.revCounts.PREEXISTING_ISSUE || 0) + "</span>" +
            '<span class="chip ' + ((hub.revCounts.NEEDS_REVIEW || 0) ? "warn" : "") + '" style="font-size:10.5px;">待复核 ' + (hub.revCounts.NEEDS_REVIEW || 0) + "</span>" +
            '<span class="chip ok" style="font-size:10.5px;">仍成立 ' + (hub.revCounts.STILL_HOLDS || 0) + "</span>" +
          "</div>" +
          hub.revItems.slice(0, 6).map(function (it) {
            var meta = actBadge[it.action] || { label: it.action || "核查", cls: "" };
            var locs = (it.anchor && it.anchor.locations) || [];
            var locTxt = locs.length
              ? locs.slice(0, 2).map(function (l) { return l.file + " §" + l.section + " L" + l.line_start; }).join("；")
              : ((it.anchor && it.anchor.section) || "图级声明");
            var ev = it.evidence_diff || {};
            var trans = (ev.old_observed != null || ev.new_observed != null)
              ? (String(ev.old_observed) + " → " + String(ev.new_observed))
              : "无法仅凭单图判定因果";
            var clickEnt = ((ev.new_excluded_sample_ids || [])[0]) || "";
            return '<div style="font-size:11.5px;padding:6px 8px;border:1px solid var(--border-subtle);border-radius:8px;background:var(--surface-sub);display:flex;flex-direction:column;gap:3px;' + (clickEnt ? "cursor:pointer;" : "") + '"' + (clickEnt ? ' data-rev-ent="' + escHtml(clickEnt) + '"' : "") + ">" +
              '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">' +
                '<span class="chip ' + meta.cls + '" style="font-size:10px;padding:1px 6px;">' + escHtml(meta.label) + "</span>" +
                '<code style="font-size:10.5px;color:var(--text-sec);">' + escHtml(trans) + "</code>" +
              "</div>" +
              '<div style="font-weight:600;color:var(--text);">「' + escHtml(it.statement || it.claim_id || "") + '」</div>' +
              '<div style="font-size:10.5px;color:var(--text-muted);">' + escHtml(locTxt) + "</div>" +
              (it.advice ? '<div style="font-size:11px;color:var(--text-sec);">' + escHtml(it.advice) + "</div>" : "") +
            "</div>";
          }).join("") +
          (unboundN > 0
            ? '<div style="font-size:11px;color:var(--warn-ink);background:var(--warn-bg);border:1px solid var(--warn-bd);border-radius:6px;padding:5px 8px;">覆盖缺口：原稿尚有 ' + unboundN + " 条定量/因果句未绑定声明，不能宣称全文已核对。</div>"
            : "") +
        "</div>";
    } else {
      revSec.innerHTML =
        '<div class="k-hdr"><span class="k-title">① 审计与原稿修订清单</span><span class="chip" style="font-size:10px;">未绑定原稿</span></div>' +
        '<div class="k-body"><div style="font-size:11.5px;color:var(--text-sec);">运行 <code>glt diff old.gloss new.gloss --manuscript paper.md --save</code> 后，此处将自动载入逐句原稿修订清单与未核查覆盖缺口。</div></div>';
    }
    container.appendChild(revSec);
    revSec.querySelectorAll("[data-rev-ent]").forEach(function (el) {
      el.addEventListener("click", function () {
        var ent = el.getAttribute("data-rev-ent");
        if (state.activeFigId !== newFid) setActiveFigure(newFid, false);
        setSelection([ent], { openInspect: false });
      });
    });

    // ===== PILLAR 3: SAFE VIEW REPLAY =====
    var repSec = document.createElement("div");
    repSec.className = "k-section diff-hub-replay";
    repSec.innerHTML =
      '<div class="k-hdr"><span class="k-title">② 排版安全重放</span><span style="font-size:10.5px;color:var(--text-muted);">' + hub.replayedViews.length + " 套派生视图</span></div>" +
      '<div class="k-body" style="display:flex;flex-direction:column;gap:6px;">' +
        (hub.replayedViews.length
          ? hub.replayedViews.map(function (rv) {
              var activeNow = newCrys && newCrys.editDoc && newCrys.editDoc.activeViewId === rv.view_id;
              return '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;padding:6px 8px;border:1px solid var(--border-subtle);border-radius:8px;background:var(--surface-sub);">' +
                '<div style="min-width:0;">' +
                  '<div style="font-size:12px;font-weight:600;">' + escHtml(rv.label) + (rv.replayed_from_old ? ' <span class="chip ok" style="font-size:10px;padding:0 5px;">跨版继承</span>' : "") + "</div>" +
                  '<div style="font-size:10.5px;color:var(--text-muted);">仿射偏移 ' + rv.max_drift_pt.toFixed(3) + " pt · " + (rv.stripped_gates.length ? ("已剥离 " + rv.stripped_gates.length + " 项旧授权门") : "无过期越权") + "</div>" +
                "</div>" +
                '<div style="display:flex;gap:4px;flex-shrink:0;">' +
                  '<button class="btn sm' + (activeNow ? " ink" : "") + '" data-diff-apply-view="' + escHtml(rv.view_id) + '" type="button">' + (activeNow ? "已应用" : "切入") + "</button>" +
                  '<button class="btn sm" data-diff-curtain-view="' + escHtml(rv.view_id) + '" type="button">⇆ 卷帘</button>' +
                "</div>" +
              "</div>";
            }).join("")
          : '<div style="font-size:11.5px;color:var(--text-sec);">新图尚未生成重放视图；可运行 <code>glt view replay</code> 零漂移继承旧版期刊规范。</div>') +
      "</div>";
    container.appendChild(repSec);
    repSec.querySelectorAll("[data-diff-apply-view]").forEach(function (b) {
      b.addEventListener("click", function () {
        var vid = b.getAttribute("data-diff-apply-view");
        if (state.activeFigId !== newFid) setActiveFigure(newFid, false);
        newCrys.editDoc.activeViewId = vid;
        state.curtainCompare = false;
        scheduleSaveCanvasEdits(newCrys);
        renderAll();
      });
    });
    repSec.querySelectorAll("[data-diff-curtain-view]").forEach(function (b) {
      b.addEventListener("click", function () {
        var vid = b.getAttribute("data-diff-curtain-view");
        if (state.activeFigId !== newFid) setActiveFigure(newFid, false);
        newCrys.editDoc.activeViewId = vid;
        state.curtainCompare = true;
        scheduleSaveCanvasEdits(newCrys);
        renderAll();
      });
    });

    // ===== PILLAR 4: SPATIAL COMMENT MIGRATION QUEUE =====
    var cmtSec = document.createElement("div");
    cmtSec.className = "k-section diff-hub-comments";
    var migReasonLabel = {
      TARGET_ENTITY_DELETED: "目标实体已在新图删除",
      AMBIGUOUS_ENTITY_MATCH: "语义键匹配到多处面板候选",
      PIXEL_COORD_ONLY_ANCHOR: "仅剩像素坐标无语义锚点",
      UNCONFIRMED_LINEAGE: "父子谱系未确认",
      MISSING_SOURCE_VERSION: "旧回执缺少源版本指纹",
    };
    function _cmtBody(cm) {
      if (cm && cm.messages && cm.messages.length) return String(cm.messages[0].body || "");
      return String((cm && cm.body) || "");
    }
    cmtSec.innerHTML =
      '<div class="k-hdr"><span class="k-title">③ 空间批注迁移</span>' +
        '<span style="font-size:10.5px;color:var(--text-muted);">挂接 ' + hub.attachedComments.length + " · 待确认 " + hub.pendingComments.length + "</span>" +
      "</div>" +
      '<div class="k-body" style="display:flex;flex-direction:column;gap:6px;">' +
        (hub.pendingComments.length || hub.attachedComments.length
          ? hub.pendingComments.slice(0, 3).map(function (cm) {
              var cid = cm.comment_id || "";
              return '<div style="font-size:11.5px;padding:6px 8px;border:1px solid var(--warn-bd);border-radius:8px;background:var(--warn-bg);display:flex;flex-direction:column;gap:4px;">' +
                '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">' +
                  '<span class="chip warn" style="font-size:10px;padding:1px 6px;">待人工确认</span>' +
                  '<span style="font-size:10.5px;color:var(--warn-ink);">' + escHtml(migReasonLabel[cm.migration_reason] || cm.migration_reason || "需确认锚点") + "</span>" +
                "</div>" +
                '<div style="color:var(--text);">' + escHtml(_cmtBody(cm)) + "</div>" +
                '<div style="display:flex;gap:6px;">' +
                  '<button class="btn sm ink" data-diff-confirm-cmt="' + escHtml(cid) + '" type="button">确认挂接新图</button>' +
                  '<button class="btn sm" data-diff-open-cmts="1" type="button">去批注栏核对</button>' +
                "</div>" +
              "</div>";
            }).join("") +
            hub.attachedComments.slice(0, 3).map(function (cm) {
              var ents = (cm.anchor && cm.anchor.entities) || [];
              var ent0 = ents[0] || "";
              var isMig = Boolean(cm.migrated_from_capture_id || (cm.source_capture_id && cm.source_capture_id !== newCrys.capture_id));
              return '<div style="font-size:11.5px;padding:5px 8px;border:1px solid var(--border-subtle);border-radius:8px;background:var(--surface-sub);display:flex;flex-direction:column;gap:3px;">' +
                '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">' +
                  '<span class="chip ok" style="font-size:10px;padding:1px 6px;">' + (isMig ? "已按语义键自动迁移" : "已挂接") + "</span>" +
                  (ent0 ? '<button class="chip" style="font-size:10px;padding:1px 6px;" data-diff-ent="' + escHtml(ent0) + '" type="button">' + escHtml(ent0) + "</button>" : "") +
                "</div>" +
                '<div style="color:var(--text-sec);">' + escHtml(_cmtBody(cm)) + "</div>" +
              "</div>";
            }).join("")
          : '<div style="font-size:11.5px;color:var(--text-sec);">当前版本暂无批注迁移项；导入旧版 <code>.gloss-comments.json</code> 后将在此按语义键自动匹配并拦下歧义项。</div>') +
      "</div>";
    container.appendChild(cmtSec);
    cmtSec.querySelectorAll("[data-diff-confirm-cmt]").forEach(function (b) {
      b.addEventListener("click", function () {
        var cid = b.getAttribute("data-diff-confirm-cmt");
        var list = getCommentsForCrystal(newCrys) || [];
        for (var ci = 0; ci < list.length; ci++) {
          if (list[ci].comment_id === cid) {
            list[ci].migration_status = "ATTACHED";
            list[ci].migration_reason = null;
            break;
          }
        }
        state.hasUnsavedOfflineComments = true;
        renderDock();
        showToast("已确认该批注在当前版本的挂接状态");
      });
    });
    cmtSec.querySelectorAll("[data-diff-open-cmts]").forEach(function (b) {
      b.addEventListener("click", function () {
        if (state.activeFigId !== newFid) setActiveFigure(newFid, false);
        state.dockTab = "comments";
        renderDock();
      });
    });
    cmtSec.querySelectorAll("[data-diff-ent]").forEach(function (el) {
      el.addEventListener("click", function () {
        var ent = el.getAttribute("data-diff-ent");
        if (state.activeFigId !== newFid) setActiveFigure(newFid, false);
        setSelection([ent], { openInspect: false });
      });
    });

    // ===== PILLAR 5: EPISTEMIC LEDGER RE-VERIFICATION =====
    var hypSec = document.createElement("div");
    hypSec.className = "k-section diff-hub-epistemic";
    var verdictCn = { supports: "数据支持", refutes: "数据反驳", unmeasured: "暂未测量", insufficient_evidence: "证据不足" };
    hypSec.innerHTML =
      '<div class="k-hdr"><span class="k-title">④ 证据与假说账本回炉</span>' +
        '<span style="font-size:10.5px;color:var(--text-muted);">' + (hub.staleHypotheses.length ? (hub.staleHypotheses.length + " 项待复核 · ") : "") + hub.newHypotheses.length + " 项新版已核</span>" +
      "</div>" +
      '<div class="k-body" style="display:flex;flex-direction:column;gap:6px;">' +
        (hub.staleHypotheses.length || hub.newHypotheses.length
          ? hub.staleHypotheses.slice(0, 4).map(function (h) {
              var oldV = verdictCn[h.reverification_status] || h.reverification_status || "待核";
              var ent0 = ((h.anchors && h.anchors.entity_ids) || [])[0] || "";
              return '<div style="font-size:11.5px;padding:6px 8px;border:1px solid var(--warn-bd);border-radius:8px;background:var(--warn-bg);display:flex;flex-direction:column;gap:3px;' + (ent0 ? "cursor:pointer;" : "") + '"' + (ent0 ? ' data-diff-ent="' + escHtml(ent0) + '"' : "") + ">" +
                '<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">' +
                  '<span class="chip warn" style="font-size:10px;padding:1px 6px;">待新版复核</span>' +
                  '<span style="font-size:10.5px;color:var(--warn-ink);">旧版裁决：' + escHtml(oldV) + "</span>" +
                "</div>" +
                '<div><strong>' + GlossReferences.atom(h.hypothesis_id,"code") + "</strong></div>" +
                '<div style="color:var(--text-sec);">' + GlossReferences.prose(h.statement) + "</div>" +
              "</div>";
            }).join("") +
            hub.newHypotheses.slice(0, 4).map(function (h) {
              var st = h.reverification_status || "pending_check";
              var cls = st === "supports" ? "ok" : (st === "refutes" ? "bad" : "warn");
              var ent0 = ((h.anchors && h.anchors.entity_ids) || [])[0] || "";
              return '<div style="font-size:11.5px;padding:6px 8px;border:1px solid var(--border-subtle);border-radius:8px;background:var(--surface-sub);display:flex;flex-direction:column;gap:3px;' + (ent0 ? "cursor:pointer;" : "") + '"' + (ent0 ? ' data-diff-ent="' + escHtml(ent0) + '"' : "") + ">" +
                '<div><span class="chip ' + cls + '" style="font-size:10px;padding:1px 6px;">' + escHtml(verdictCn[st] || st) + "</span> <strong>" + GlossReferences.atom(h.hypothesis_id,"code") + "</strong></div>" +
                '<div style="color:var(--text-sec);">' + GlossReferences.prose(h.statement) + "</div>" +
              "</div>";
            }).join("")
          : '<div style="font-size:11.5px;color:var(--text-sec);">当前版本对尚未挂载假说记录。</div>') +
      "</div>";
    container.appendChild(hypSec);
    hypSec.querySelectorAll("[data-diff-ent]").forEach(function (el) {
      el.addEventListener("click", function () {
        var ent = el.getAttribute("data-diff-ent");
        if (state.activeFigId !== newFid) setActiveFigure(newFid, false);
        setSelection([ent], { openInspect: false });
      });
    });
  }

  function renderDock() {
    if (state.reading && !state.dockOpen) {
      _destroyDockTableCtrl();
      GlossReader.render();
      return;
    }
    var pane = document.getElementById("dock-pane");
    var resizer = document.getElementById("dock-resizer");
    var tabsEl = document.getElementById("dock-tabs");
    var scrollEl = document.getElementById("dock-scroll");
    if (!pane || !tabsEl || !scrollEl) return;

    if (state.dockOpen && window.innerWidth < 860 && state.drawerOpen) {
      state.drawerOpen = false;
      renderDrawerSlot();
    }
    document.getElementById("btn-toggle-dock").classList.toggle("active", state.dockOpen);
    pane.classList.toggle("collapsed", !state.dockOpen);
    pane.style.width = window.innerWidth <= 820 ? "" : (state.dockWidth + "px");
    if (resizer) resizer.classList.toggle("collapsed", !state.dockOpen);
    if (!state.dockOpen) { _destroyDockTableCtrl(); return; }

    var crysAct = getActiveCrystal();
    var artCount = getAllVisibleArtifacts().length;
    var activeOpenCmt = getCommentsForCrystal(crysAct).filter(function (c) { return (c.status || "open") === "open"; }).length;
    var totalOpenCmt = getOpenCommentsSummary().length;
    var openCmtCount = activeOpenCmt || totalOpenCmt;
    var tabDefs = [];
    var bench = typeof GlossBench !== "undefined" && GlossBench.active();
    if (state.uiMode === "edit" && typeof GlossEditorStudio !== "undefined") {
      tabDefs.push({ id: "studio", label: "样式", badge: null, amber: false });
    }
    tabDefs.push({ id: "inspect", label: bench ? "检视" : "数据", badge: !bench && state.selectedEntities.length });
    if (bench) tabDefs.push({ id:"analysis", label:"分析" });
    tabDefs.push({ id: "comments", label: "批注", badge: openCmtCount || null, amber: openCmtCount > 0 });
    if (state.dockTab === "studio" && (state.uiMode !== "edit" || typeof GlossEditorStudio === "undefined")) {
      state.dockTab = "inspect";
    }
    if (state.figureOrder.length > 1) {
      var diffPair = resolveDefaultDiffPair();
      var diffHub = diffPair ? computeDiffHubSummary(state.crystals[diffPair.oldFid], state.crystals[diffPair.newFid]) : null;
      var diffBadge = diffHub && diffHub.actionableCount > 0 ? diffHub.actionableCount : null;
      tabDefs.push({ id: "diff", label: "对比", badge: diffBadge, amber: Boolean(diffBadge) });
    }
    if (artCount > 0 || state.liveServer) {
      tabDefs.push({ id: "artifacts", label: bench ? "扩展" : "工具", badge: !bench && artCount });
    }
    if (!tabDefs.some(function (tab) { return tab.id === state.dockTab; })) state.dockTab = "inspect";
    var visibleTab = bench && state.dockTab === "inspect" && state.inspectSubTab !== "selection" ? "analysis" : state.dockTab;
    tabsEl.innerHTML = tabDefs.map(function (t) {
      return (
        '<button class="dock-tab' + (visibleTab === t.id ? " active" : "") + '" data-dock-tab="' + t.id + '" role="tab" aria-selected="' + (visibleTab === t.id) + '" type="button">' +
          "<span>" + t.label + "</span>" +
          (t.badge ? '<span class="tab-badge' + (t.amber ? " amber" : "") + '">' + t.badge + "</span>" : "") +
        "</button>"
      );
    }).join("");

    tabsEl.querySelectorAll("[data-dock-tab]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.dockTab = b.getAttribute("data-dock-tab");
        if (bench) {
          state.inspectSubTab = "selection";
          state.benchRevision = false;
        }
        renderDock();
      });
    });
    var activeDockTabBtn = tabsEl.querySelector(".dock-tab.active");
    if (activeDockTabBtn) {
      requestAnimationFrame(function () {
        if (activeDockTabBtn.isConnected && tabsEl.offsetWidth) {
          activeDockTabBtn.scrollIntoView({ block: "nearest", inline: "nearest" });
          GlossMotion.syncSlidingIndicator(tabsEl, activeDockTabBtn, "dock-tab-indicator");
        }
      });
    }

    var key = [state.activeFigId, state.dockTab, state.dockTab === "inspect" ? state.inspectSubTab : "", bench].join("/");
    var samePanel = scrollEl.dataset.panel === key;
    if (samePanel && _activeDockTableCtrl && state.dockTab === "inspect" && state.inspectSubTab === "table" &&
        scrollEl._crystal === crysAct && scrollEl._theme === state.theme && scrollEl._table === state.activeTableId &&
        scrollEl._internal === state.showInternalTables) {
      _activeDockTableCtrl.refreshSelection();
      return;
    }
    var target = state.dockTab === "inspect" ? state.selectedMark || state.brushedBoxPt : state.selectedTextEl;
    var scrollTop = samePanel && scrollEl._target === target ? scrollEl.scrollTop : 0;
    scrollEl._target = target;
    scrollEl.dataset.panel = key;
    scrollEl._crystal = crysAct;
    scrollEl._theme = state.theme;
    scrollEl._internal = state.showInternalTables;
    var preserveArtifactsDom = (state.dockTab === "artifacts" && scrollEl.getAttribute("data-rendered-tab") === "artifacts");
    var keepGuide = bench && state.dockTab === "inspect" && GlossBench.canInspect() && scrollEl.querySelector("#reading-guide");
    if (!preserveArtifactsDom && !keepGuide) {
      _destroyDockTableCtrl();
      scrollEl.innerHTML = "";
    }
    scrollEl.setAttribute("data-rendered-tab", state.dockTab);
    if (state.dockTab === "studio" && typeof GlossEditorStudio !== "undefined") GlossEditorStudio.renderStudioDock(scrollEl, crysAct);
    else if (state.dockTab === "analysis") GlossBench.analysis(crysAct, scrollEl);
    else if (state.dockTab === "comments") renderCommentsTab(scrollEl);
    else if (state.dockTab === "diff") {
      if (bench) GlossBench.compare(crysAct,scrollEl);
      else renderDiffTab(scrollEl);
    }
    else if (state.dockTab === "artifacts") renderArtifactsTab(scrollEl);
    else renderInspectTab(scrollEl);
    scrollEl._table = state.activeTableId;
    scrollEl.scrollTop = scrollTop;
    if (!preserveArtifactsDom && !samePanel) {
      GlossMotion.staggerEnter(scrollEl, ".gk-card, .comment-card, .art-card", { maxItems: 7, stepSec: 0.03 });
    }
  }

  var lastModalFocus;
  function openModal(title, bodyHtml) {
    var bd = document.getElementById("modal-backdrop");
    var tt = document.getElementById("modal-title");
    var mb = document.getElementById("modal-body");
    if (!bd || !tt || !mb) return;
    if (bd.style.display === "none") lastModalFocus = document.activeElement;
    hideCanvasActionPill();
    tt.textContent = title;
    mb.innerHTML = bodyHtml;
    bd.style.display = "flex";
    mb.scrollTop = 0;
    document.getElementById("btn-modal-close").focus();
  }

  function closeModal() {
    var bd = document.getElementById("modal-backdrop");
    if (bd) bd.style.display = "none";
    if (lastModalFocus && lastModalFocus.isConnected) lastModalFocus.focus();
  }

  function trustNotes(report) {
    var facts = report.facts, notes = [], rectangles = 0;
    if (facts.excluded) {
      notes.push("作图前排除了 " + facts.excluded + " 条记录。" +
        (facts.hint ? "筛选条件见原始报告。" : "报告未注明筛选条件。"));
    }
    if (report.binding) {
      var b = report.binding;
      notes.push("图层行号与原始坐标不符。" +
        (b.n_resolved ? "已按唯一坐标重新关联 " + b.n_resolved + " 个点。" : "") +
        (b.n_unresolved ? "另有 " + b.n_unresolved + " 个点无法确定对应行，已停止关联。" : ""));
    }
    var explanations = {
      ERR_MANIFEST_TAMPERED:"部分源文件与记录不符，请核对原始文件。",
      BUNDLE_OMITTED_ASSETS:"文件中缺少部分原始数据，解读时请核对范围。",
      VIEWPORT_CLIP_WARNING:"当前视野只展示了部分数据。",
      STRUCTURAL_CLADE_COLLAPSE:"部分分支已折叠。",
      PRE_COMPOSED_GROB_WRAPPER:"这张组合图未保留完整的子图数据。",
      CLAIM_MISMATCH:"图注中的数值与原表不一致，请逐项核对。",
      CLAIM_ROUNDING_DRIFT:"图注中的数字有舍入差异。",
      CLAIM_UNVERIFIABLE_FROM_BUNDLE:"现有数据不足以核对部分图注。"
    };
    report.findings.forEach(function (f) {
      if (/^(PRE_PLOT_FUNNEL_EXCLUSION|PRE_PLOT_EXCLUSIONS|POINT_ROW_BINDING_MISMATCH)$/.test(f.code)) return;
      var d = f.detail || {};
      if (f.code === "SILENT_NA_DROP" || f.code === "SILENT_OOB_DROP") {
        if (d.geom === "GeomRect" && f.code === "SILENT_NA_DROP") { rectangles++; return; }
        var layer = d.layer_id != null ? "第 " + d.layer_id + " 层" : "图层";
        if (d.n_dropped_oob) notes.push(layer + "有 " + d.n_dropped_oob + " 条记录超出坐标范围。");
        if (d.n_dropped_na) notes.push(layer + "有 " + d.n_dropped_na + " 条记录因缺失值未绘出。");
        if (d.n_dropped_na || d.n_dropped_oob) return;
      }
      var label = explanations[f.code] || GlossHumanizer.humanizeFindingCode(f.code);
      notes.push((f.severity === "FAIL" ? "未通过 · " : "") + label);
    });
    if (rectangles) notes.push("另有 " + rectangles + " 条缺失值提示来自矩形图层，不计入数据点。");
    return notes.map(function (s) { return '<li>' + escHtml(s) + '</li>'; }).join("");
  }

  function trustCounts(facts) {
    if (facts.up == null || facts.input == null || (!facts.excluded && !facts.oob)) return "";
    var steps = [["原始记录",facts.up],[facts.excluded ? "筛选后" : "进入绘图",facts.input]];
    if (facts.drawn != null) steps.push(["图中点数",facts.drawn]);
    return '<dl class="trust-counts">' + steps.map(function (pair) {
      return '<div><dt>' + pair[0] + '</dt><dd>' + pair[1] + '</dd></div>';
    }).join(ico("arrow","sm")) + '</dl>';
  }

  function openTrustModal() {
    var c = getActiveCrystal();
    if (!c) return;
    var report = activeTrustReport(c), a = c.auditSummary || {}, facts = report.facts;
    var checks = report.checks, esc = escHtml;
    var labels = {bundle_integrity:"源文件", data_completeness:"数据完整性", claims:"图注与数值",
      view_fidelity:"排版后的图形位置", share_scope:"分享范围"};
    var statuses = {PASS:"通过", FAIL:"未通过", WARN:"需留意", NOT_RUN:"未检查"};
    var rows = Object.keys(checks).map(function (key) {
      var item = checks[key] || {}, status = item.status || "NOT_RUN";
      var extra = "";
      if (key === "bundle_integrity" && a.checked_files != null) extra = a.checked_files + " 个文件";
      if (key === "view_fidelity" && item.details?.passed_views?.length) extra = item.details.passed_views.length + " 个版本";
      if (key === "claims" && item.details?.total) extra = item.details.total + " 项";
      return '<div><dt>' + esc(labels[key] || GlossHumanizer.humanizeFindingCode(key)) +
        (extra ? ' <small>' + esc(extra) + '</small>' : "") + '</dt><dd data-status="' + esc(status) + '">' +
        (item.required && status === "NOT_RUN" ? "必查项未检查" : esc(statuses[status] || "状态未知")) + '</dd></div>';
    }).join("");
    var notes = trustNotes(report);
    if (a.files_only && !rows && a.manifest_valid != null) {
      rows = '<div><dt>源文件 <small>' + esc(a.checked_files) + ' 个文件</small></dt><dd>' +
        (a.manifest_valid ? '通过' : '未通过') + '</dd></div>';
    }
    var hasReport = rows || notes || a.gate_status || c.pointNotice;
    var details = (notes ? '<ul>' + notes + '</ul>' : "") +
      (rows ? '<dl class="trust-checks">' + rows + '</dl>' : "") +
      '<p>核验范围仅限列出的项目。研究结论仍需独立判断。</p>';
    var markers = GlossTrust.markers(c,facts);
    var names = facts.records.slice(0,4).map(function (r,i) {
      if (!r.entity) return "";
      if (!Number.isFinite(r.x_val) || !Number.isFinite(r.y_val)) return GlossReferences.atom(r.entity,"name");
      return '<button type="button" data-trust-point="' + i + '" aria-expanded="false" aria-controls="trust-position" title="查看原始坐标">' +
        esc(r.entity) + '</button>';
    }).join(" ");
    var action = markers.length && report.tone !== "fail" && state.activeSurface !== "figure-graph"
      ? '<button class="btn" id="btn-modal-xray" type="button">' + ico(state.showOobXray ? "eyeOff" : "eye","sm") +
        (state.showOobXray ? "隐藏标记" : markers.length < facts.oob ? "标出可定位的 " + markers.length + " 个点" : "在图边标出") + '</button>' : "";
    var status = [];
    if (report.tone === "fail") {
      var failed = report.blocked.map(function (k) { return labels[k] || "其他检查"; });
      status.push(a.manifest_valid === false ? "请核对文件来源，再从原始数据重新导出。" :
        (failed.length ? failed.join("、") + "有问题。" : "") + "请先核对下方明细。");
    } else if (report.binding?.n_unresolved) status.push("这些点已暂停关联，以免显示错误数据。");
    else if (a.files_only) status.push("只检查了文件指纹，未检查数据和图形。");
    else if (c.example) status.push("仅用于体验操作。");
    else if (facts.excluded && facts.oob) status.push("绘图前已筛去 " + facts.excluded + " 条记录。");
    else if (facts.excluded && !facts.hint) status.push("报告未注明筛选条件。");
    else if (report.tone === "warn" && !facts.oob && !c.editedOffline && !report.binding) status.push("请查看下方核验明细。");
    if (state.derivedPackage) status.push("仅显示导出时的结果。当前文件不含完整源数据。");
    if (c.editedOffline && !report.pending) status.push("当前有离线修改，编辑后的图尚未复核。");
    var mode = state.shareMode === "review" ? "外部审阅" : state.shareMode === "public" ? "公开展示" : "内部归档";
    var delta = getActiveReceiptDelta(c);
    var source = '<p>' + esc(getLiveDisplayName(c,true)) + '</p><p>' + mode + ' · ' + state.figureOrder.length + ' 张图' +
      (delta != null ? ' · 几何偏移 ' + esc(delta) + ' pt' : '') + '</p>' +
      (c.capture_id ? '<div class="trust-id"><span>源文件指纹</span><code>' + esc(c.capture_id) +
        '</code><button type="button" class="icon-btn" aria-label="复制源文件指纹" title="复制源文件指纹" data-trust-copy>' + ico("copy","sm") + '</button></div>' : "") +
      (hasReport ? '<details><summary>查看核验原文</summary><pre tabindex="0"></pre></details>' : '');
    var fig = state.figureOrder.indexOf(c.figure_id) + 1;
    openModal("图表核验" + (fig ? " · 图 " + fig : ""),
      '<div class="trust-read" data-tone="' + report.tone + '">' +
        '<h4>' + esc(report.title) + '</h4>' +
        ((names || action) && report.tone !== "fail" ? '<div class="trust-points"><div>' + names +
          (facts.records.length > 4 ? ' 等 ' + facts.records.length + ' 项' : '') + '</div>' + action + '</div>' +
          '<div id="trust-position" role="status"></div>' : '') +
        (report.tone === "fail" ? "" : trustCounts(facts)) +
        status.map(function (s) { return '<p>' + esc(s) + '</p>'; }).join("") +
        (hasReport ? '<details name="trust-part" data-trust="checks"><summary>核验明细' +
          (checks.claims?.status === "NOT_RUN" ? '<small>图注未检查</small>' : '') + '</summary>' + details + '</details>' : '') +
        '<details name="trust-part" data-trust="source"><summary>' + (hasReport ? '文件与原始报告' : '文件信息') + '</summary>' + source + '</details>' +
      '</div>');
    var root = document.querySelector("#modal-body .trust-read");
    root.querySelectorAll("[data-trust-point]").forEach(function (button) {
      button.onclick = function () {
        var previous = root.querySelector('[data-trust-point][aria-expanded="true"]');
        if (previous) previous.setAttribute("aria-expanded","false");
        var record = facts.records[button.dataset.trustPoint];
        var show = previous !== button;
        button.setAttribute("aria-expanded",String(show));
        root.querySelector("#trust-position").textContent = show ?
          "原表坐标　横轴 " + record.x_val + "　纵轴 " + record.y_val : "";
      };
    });
    root.querySelector("[data-trust-copy]")?.addEventListener("click", function () { GlossReferences.copyName(this); });
    var raw = root.querySelector("pre");
    if (raw) raw.parentElement.addEventListener("toggle",function () {
      if (this.open && !raw.textContent) raw.textContent = JSON.stringify({audit:a,
        checks:a.checks === checks ? undefined : checks, local_notice:c.pointNotice || undefined},null,2);
      if (this.open) this.scrollIntoView({block:"start"});
    });
    root.querySelector("#btn-modal-xray")?.addEventListener("click", function () {
      closeModal();
      if (c !== getActiveCrystal()) return;
      state.showOobXray = !state.showOobXray;
      updateStageToolButtons();
      updateAllStageHighlights();
    });
  }

  function exportOption(id, icon, label, hint, title, disabled) {
    return '<button class="export-option" type="button" id="' + id + '"' +
      (title ? ' title="' + escHtml(title) + '"' : "") + (disabled ? " disabled" : "") + '>' +
      ico(icon, "md") + '<span>' + escHtml(label) + '<small>' + escHtml(hint) + '</small></span></button>';
  }

  function openExportModal() {
    var crys = getActiveCrystal();
    if (!crys) return;
    var isDerived = Boolean(state.derivedPackage);
    var isPub = state.shareMode === "public";
    var revPrev = typeof buildSharePreview === "function" ? buildSharePreview(isPub ? "public" : "review", { singleFigure: true, includeComments: true }) : null;
    var prevHtml = "";
    if (revPrev && !revPrev.error) {
      var colSummary = Object.keys(revPrev.included_columns || {}).map(function (t) {
        return t + "(" + (revPrev.included_columns[t] || []).length + "列)";
      }).join(" · ") || "无原始表";
      prevHtml =
        '<details id="share-preview-box"><summary>查看' + (isPub ? "公开" : "审阅") + '范围 · 约 ' + revPrev.estimated_kb + ' KB 数据</summary>' +
          '<div>包含 ' + (revPrev.included_files || []).length + ' 个文件 · ' + escHtml(colSummary) + ' · 批注 ' + (revPrev.n_comments || 0) + ' 条 · 证据 ' + (revPrev.n_evidence || 0) + ' 条</div>' +
          '<div>已移除 ' + escHtml((revPrev.omitted_categories || []).join(", ") || "无") + '</div>' +
        "</details>";
    }
    openModal(
      "导出与分享",
      '<div class="export-group"><h4>当前图表 · ' + escHtml(getLiveDisplayName(crys)) + '</h4>' +
        exportOption("exp-svg", "pen", "SVG 矢量图", "保留文字与标注") +
        exportOption("exp-png", "download", "PNG 图片", "300 DPI · 文档与演示") +
        exportOption("exp-copy-png", "copy", "复制图片", "300 DPI · 写入剪贴板") +
        '<div id="exp-studio-slot"></div>' +
      '</div><div class="export-group"><h4>交互文件与批注</h4>' +
        (isPub ? "" : exportOption("exp-single-html", "fileText", "单图审阅 · HTML", "仅保留获准列和批注", "导出单图外部审阅包 (Review · 白名单隔离)")) +
        exportOption("exp-review-json", "comment", "批注回执 · JSON", "仅含批注与定位信息") +
        exportOption("exp-living", "layers", "内部归档 · HTML", isDerived ? "派生文件无法还原完整归档" : "全部图表、原始数据与工作记录", "导出内部完整归档包 (Archive)", isDerived) +
      '</div>' + prevHtml +
      '<div id="exp-public-card"><label><input type="checkbox" id="chk-confirm-public-review" />' +
        '我已核查图中文字和图像不含敏感信息</label>' +
        '<button class="btn sm" id="btn-export-public" type="button" disabled>导出公开版 · 仅画面与汇总</button>' +
      '</div>' +
      (!state.liveServer ? '<div id="offline-cap-note">离线文件可查看图表和批注，无法重跑分析脚本。</div>' : "")
    );
    var mb = document.getElementById("modal-body");
    var pubChk = mb.querySelector("#chk-confirm-public-review");
    var pubBtn = mb.querySelector("#btn-export-public");
    if (pubChk && pubBtn) {
      pubChk.addEventListener("change", function () { pubBtn.disabled = !pubChk.checked; });
      pubBtn.addEventListener("click", function () {
        if (!pubChk.checked) return;
        downloadShareHtml("public", { singleFigure: true, allowPublic: true });
        closeModal();
      });
    }
    mb.querySelector("#exp-review-json").addEventListener("click", function () { closeModal(); downloadReviewReceiptJson(); });
    if (!isPub) mb.querySelector("#exp-single-html").addEventListener("click", function (ev) { GlossMotion.withButtonLoading(ev.currentTarget, function () { downloadSingleFigureHtml(); closeModal(); }); });
    mb.querySelector("#exp-svg").addEventListener("click", function (ev) { GlossMotion.withButtonLoading(ev.currentTarget, function () { downloadActiveSvg(); closeModal(); }); });
    var stSlot = mb.querySelector("#exp-studio-slot");
    if (stSlot && typeof GlossEditorStudio !== "undefined" && GlossEditorStudio.mountExportCards) {
      GlossEditorStudio.mountExportCards(stSlot, crys, closeModal);
    }
    mb.querySelector("#exp-png").addEventListener("click", function (ev) { GlossMotion.withButtonLoading(ev.currentTarget, function () { downloadActivePng(); closeModal(); }); });
    mb.querySelector("#exp-copy-png").addEventListener("click", function (ev) { GlossMotion.withButtonLoading(ev.currentTarget, function () { return copyActivePngToClipboard(); }).then(closeModal); });
    if (!isDerived) {
      mb.querySelector("#exp-living").addEventListener("click", function (ev) { GlossMotion.withButtonLoading(ev.currentTarget, function () { downloadLivingHtml(); closeModal(); }); });
    }
  }

  function openShortcutsModal() {
    var rows = [
      ["⌘K / Ctrl+K", "搜索图表、数据与操作"],
      ["Space + 拖动", "平移画布"],
      ["⌘/Ctrl + 滚轮", "以指针为中心缩放"],
      ["+ / − / 0", "放大 / 缩小 / 适应窗口"],
      ["V / H / F", "选择 / 平移 / 专注看图"],
      ["[ / ] / D", "图表导航 / 右侧面板 / 数据表"],
      ["M / B / C", "批注 / 框选 / 引线"],
      ["Shift + 点击文字", "多选文字"],
      ["方向键 / Shift + 方向键", "移动 1 pt / 5 pt"],
      ["Alt + 拖动文字", "临时关闭吸附"],
      ["双击文字或引线", "编辑内容"],
      ["Delete / Backspace", "隐藏所选文字或删除标注"],
      ["⌘Z / ⌘⇧Z", "撤销 / 重做"],
      ["? / Esc", "查看快捷键 / 退出工具或取消选择"],
    ];
    if (typeof GlossEditorStudio !== "undefined") {
      rows.push(["T / S / R / Z / L", "编辑模式下添加文字、括号、矩形、局部放大或移动图例"]);
      rows.push(["⌘D / Ctrl+D", "复制所选标注"]);
    }
    openModal(
      "画布快捷键速查",
      '<div class="shortcut-grid">' +
        rows.map(function (r) {
          return '<div><kbd class="kbd">' + escHtml(r[0]) + '</kbd></div><div class="sc-desc">' + escHtml(r[1]) + "</div>";
        }).join("") +
      "</div>"
    );
  }
