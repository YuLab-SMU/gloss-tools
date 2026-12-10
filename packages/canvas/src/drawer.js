  /* ===== PRIMITIVE 5: UNIVERSAL KERNEL DOCK, BOTTOM DRAWER, OVERLAY & TRUST/EXPORT MODALS ===== */

  function renderDrawerSlot() {
    var slotEl = document.getElementById("drawer-slot");
    var resizer = document.getElementById("drawer-resizer");
    var hdr = document.getElementById("drawer-hdr");
    var body = document.getElementById("drawer-body");
    var btnTog = document.getElementById("btn-toggle-drawer");
    if (!slotEl || !hdr || !body) return;

    var drawerArts = getAllVisibleArtifacts().filter(function (a) {
      return a.slot === "drawer" && !state.disabledArtifactIds[a.artifact_id];
    });
    if (btnTog) {
      btnTog.style.display = drawerArts.length ? "inline-flex" : "none";
      btnTog.classList.toggle("active", state.drawerOpen && drawerArts.length > 0);
    }

    if (!drawerArts.length || !state.drawerOpen) {
      slotEl.style.display = "none";
      if (resizer) resizer.style.display = "none";
      return;
    }

    var activeArt = drawerArts.find(function (a) { return a.artifact_id === state.activeDrawerArtifactId; }) || drawerArts[0];
    state.activeDrawerArtifactId = activeArt.artifact_id;

    slotEl.style.display = "flex";
    slotEl.style.height = state.drawerHeight + "px";
    if (resizer) resizer.style.display = "block";

    hdr.innerHTML =
      '<div class="drawer-tabs">' +
        drawerArts.map(function (a) {
          return '<button class="dock-tab' + (a.artifact_id === activeArt.artifact_id ? " active" : "") + '" data-drawer-art="' + escHtml(a.artifact_id) + '" type="button">' + escHtml(a.title || a.artifact_id) + "</button>";
        }).join("") +
      '</div><button class="icon-btn" id="btn-drawer-close" type="button" title="收起底部槽">' + ico("close", "sm") + "</button>";

    hdr.querySelectorAll("[data-drawer-art]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.activeDrawerArtifactId = btn.getAttribute("data-drawer-art");
        renderDrawerSlot();
      });
    });
    var cBtn = document.getElementById("btn-drawer-close");
    if (cBtn) cBtn.addEventListener("click", function () {
      state.drawerOpen = false;
      state._drawerUserToggled = true;
      renderDrawerSlot();
      renderStage();
    });

    body.innerHTML = "";
    body.appendChild(mountArtifactNode(activeArt, "widget-frame"));
  }

  function renderOverlaySlot() {
    var el = document.getElementById("overlay-slot");
    if (!el) return;
    var ovArts = getAllVisibleArtifacts().filter(function (a) {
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
      '<div class="k-hdr"><span class="k-title">对象空间持久化产物 (' + all.length + ')</span><span class="mono" style="font-size:10px;color:var(--text-muted);">artifacts/</span></div>' +
      '<div class="k-body" id="art-registry-list"></div>';
    container.appendChild(sec);
    var listHost = sec.querySelector("#art-registry-list");

    if (!all.length) {
      listHost.innerHTML =
        '<div class="muted-empty" style="text-align:left;padding:6px 2px;">' +
          '当前对象空间尚未挂载专属交互微件。<br/><br/>' +
          '在左侧图上点选气泡、拖框或按 <code>M</code> 插入图面批注，写下你的需求后，直接回主聊天框让 Agent 读批注并为你生成专属交互微件。' +
        "</div>";
    } else {
      all.forEach(function (art) {
        var isOff = Boolean(state.disabledArtifactIds[art.artifact_id]);
        var isAct = activeDock && activeDock.artifact_id === art.artifact_id;
        var card = document.createElement("div");
        card.className = "art-card" + (isAct ? " active" : "");
        card.innerHTML =
          '<div class="art-card-top">' +
            '<span class="art-card-title">' + escHtml(art.title || art.artifact_id) + "</span>" +
            '<div style="display:flex;gap:4px;align-items:center;">' +
              '<button class="btn sm" data-act="src" type="button">源码</button>' +
              '<button class="btn sm" data-act="toggle" type="button">' + (isOff ? "启用" : "隐藏") + "</button>" +
            "</div>" +
          "</div>" +
          '<div class="art-card-meta"><span>' + escHtml(art.kind) + "</span><span>slot:" + escHtml(art.slot) + "</span><span>rev " + (art.revision || 1) + "</span>" +
            (art.scope === "project" ? "<span>project</span>" : "") +
            (art.stale ? '<span style="color:var(--amber);">stale</span>' : "") +
          "</div>" +
          (art.summary ? '<div class="art-card-sum">' + escHtml(art.summary) + "</div>" : "");

        card.addEventListener("click", function () {
          if (state.disabledArtifactIds[art.artifact_id]) delete state.disabledArtifactIds[art.artifact_id];
          if (art.slot === "drawer") {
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
      '<div style="display:flex;gap:4px;">' +
        (resCnt > 0 ? '<button class="btn sm" id="btn-dock-hide-res" type="button">' + (state.hideResolvedPins ? "显示已解决图钉" : "隐藏已解决图钉") + "</button>" : "") +
        '<button class="btn sm" id="btn-dock-copy-ref" type="button" title="复制未解决批注的简短引用，粘贴给 Agent">' + ico("copy", "sm") + "复制引用</button>" +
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

    if (!list.length) {
      var emptyDiv = document.createElement("div");
      emptyDiv.className = "k-section";
      emptyDiv.innerHTML =
        '<div class="k-hdr"><span class="k-title">图面空间批注</span><span class="mono" style="font-size:10px;color:var(--text-muted);">comments.json</span></div>' +
        '<div class="k-body"><div class="muted-empty" style="text-align:left;padding:4px 2px;">' +
          (scopedComments.length
            ? "当前筛选条件下没有批注。"
            : '还没有图面批注。<br/><br/>• <strong>点击图中任意气泡/文本</strong> → 点击浮出的「+ 批注」<br/>• <strong>按住 Shift 拖框</strong>（或按 <code>B</code>）圈选区域 → 点击「+ 批注」<br/>• 点击底部 <strong>批注图钉 (M)</strong> 直接在图上插钉留言<br/><br/>留完批注后，直接回你的 Agent 聊天框说“帮我看看图上的批注”即可。') +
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
        var isAg = String(m.author || "").toLowerCase() !== "user";
        var linkHtml = "";
        if ((m.linked_artifacts && m.linked_artifacts.length) || (m.linked_views && m.linked_views.length)) {
          linkHtml = '<div class="chip-row" style="margin-top:3px;">' +
            (m.linked_artifacts || []).map(function (aid) { return '<button class="chip active" data-dock-art="' + escHtml(aid) + '" type="button">微件: ' + escHtml(aid) + "</button>"; }).join("") +
            (m.linked_views || []).map(function (vid) { return '<button class="chip ok" data-dock-view="' + escHtml(vid) + '" type="button">视图: ' + escHtml(vid) + "</button>"; }).join("") +
          "</div>";
        }
        return (
          '<div class="comment-msg' + (isAg ? " agent" : "") + '">' +
            '<div class="comment-msg-meta"><strong>' + escHtml(isAg ? "Agent" : "我") + "</strong><span>" + escHtml((m.at || "").slice(11, 16)) + "</span></div>" +
            '<div class="comment-msg-body">' + escHtml(m.body || "") + "</div>" +
            linkHtml +
          "</div>"
        );
      }).join("");

      card.innerHTML =
        '<div class="comment-card-hdr">' +
          '<div style="display:flex;align-items:center;gap:6px;min-width:0;flex-wrap:wrap;">' +
            '<span class="pin-num' + (isRes ? " resolved" : "") + '">' + (isRes ? "✓" : ("#" + cm.number)) + "</span>" +
            '<span class="mono" style="font-size:11px;font-weight:600;">' + escHtml(cm.comment_id) + "</span>" +
            (state.commentScope === "all" ? '<span class="chip mono" style="font-size:10px;padding:1px 6px;">' + escHtml(targetFigId) + "</span>" : "") +
            '<span class="chip ' + (isRes ? "ok" : "warn") + '" style="font-size:10px;padding:1px 6px;">' + (isRes ? "已解决" : "待处理") + "</span>" +
          "</div>" +
          '<div style="display:flex;gap:4px;">' +
            '<button class="btn sm" data-c-act="toggle" type="button">' + (isRes ? "重开" : "解决") + "</button>" +
            '<button class="btn sm" data-c-act="del" type="button" title="删除批注">' + ico("trash", "sm") + "</button>" +
          "</div>" +
        "</div>" +
        '<div class="comment-card-body">' +
          ancHtml +
          msgsHtml +
          '<div style="display:flex;gap:5px;">' +
            '<input class="input" data-c-reply-inp="' + escHtml(cm.comment_id) + '" placeholder="补充追问或记录…" />' +
            '<button class="btn sm" data-c-act="reply" type="button">回复</button>' +
          "</div>" +
        "</div>";

      card.querySelector(".comment-card-hdr").addEventListener("click", function () {
        focusSpatialComment(targetFigId, cm.comment_id, null);
      });
      card.querySelector('[data-c-act="toggle"]').addEventListener("click", function (ev) {
        ev.stopPropagation();
        setSpatialCommentStatus(targetFigId, cm.comment_id, isRes ? "open" : "resolved");
      });
      card.querySelector('[data-c-act="del"]').addEventListener("click", function (ev) {
        ev.stopPropagation();
        deleteSpatialComment(targetFigId, cm.comment_id);
      });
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

    var subBar = document.createElement("div");
    subBar.className = "chip-row";
    [
      { id: "selection", label: "当前选中" },
      { id: "table", label: "数据表 (" + Object.keys(crys.tables).length + ")" },
      { id: "source", label: "源码 (" + crys.sources.length + ")" },
      { id: "trust", label: "信任与视图" },
    ].forEach(function (t) {
      var b = document.createElement("button");
      b.className = "chip" + (state.inspectSubTab === t.id ? " active" : "");
      b.type = "button";
      b.textContent = t.label;
      b.addEventListener("click", function () { state.inspectSubTab = t.id; renderDock(); });
      subBar.appendChild(b);
    });
    container.appendChild(subBar);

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
        tSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">' + (isMultiText ? ("批量矢量文本精修 · 已选 " + selTextIds.length + " 项") : ("矢量文本精修 · " + escHtml(eid))) + '</span><span class="chip ok">editable</span></div>' +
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
              (!isMultiText && movedDist > 7 ? '<button class="btn sm' + (curLeader ? " accent" : "") + '" id="btn-toggle-leader" type="button">' + (curLeader ? "✓ 牵引线已开" : "显示牵引线") + "</button>" : "") +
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
        tSec.querySelector("#btn-hide-txt").addEventListener("click", function () {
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

      // Figure-level Vector Text Polish Bar (for cnetplot / treeplot / labels + Translation Toggle + Reset All)
      var editableLabelCount = Object.keys(crys.elMeta).filter(function (k) {
        var e = crys.elMeta[k];
        return e && e.tag === "text" && e.semantic_role === "data_label" && !e.is_halo_clone;
      }).length;
      var totalHaloClones = Object.keys(crys.elMeta).filter(function (k) { return crys.elMeta[k] && crys.elMeta[k].is_halo_clone; }).length;
      var hiddenIds = Object.keys((crys.editDoc && crys.editDoc.textStyles) || {}).filter(function (k) {
        return crys.editDoc.textStyles[k] && crys.editDoc.textStyles[k].hidden;
      });
      var hasAnyVectorEdits =
        Object.keys((crys.editDoc && crys.editDoc.textOffsets) || {}).length > 0 ||
        Object.keys((crys.editDoc && crys.editDoc.textOverrides) || {}).length > 0 ||
        Object.keys((crys.editDoc && crys.editDoc.textStyles) || {}).length > 0;
      var hasTranslationLayer = Boolean(crys.editDoc && crys.editDoc.translations && Object.keys(crys.editDoc.translations).length > 0);
      if (editableLabelCount >= 2 || hiddenIds.length > 0 || hasTranslationLayer || hasAnyVectorEdits) {
        var polSec = document.createElement("div");
        polSec.className = "k-section";
        polSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">原位矢量排版工具</span>' +
          '<span class="mono" style="font-size:10px;color:var(--text-muted);">' + (totalHaloClones ? (editableLabelCount + " 标签 · " + totalHaloClones + " 白边已配对") : (editableLabelCount + " 可编辑标签")) + "</span></div>" +
          '<div class="k-body">' +
            '<div style="display:flex;gap:6px;flex-wrap:wrap;">' +
              (editableLabelCount >= 2 ? '<button class="btn sm accent" id="btn-auto-deoverlap" type="button">' + ico("sparkle", "sm") + "一键智能避让防重叠</button>" : "") +
              (hiddenIds.length > 0 ? '<button class="btn sm" id="btn-restore-hidden" type="button">恢复隐藏标签 (' + hiddenIds.length + ")</button>" : "") +
              (hasTranslationLayer ? '<button class="btn sm' + (crys.editDoc.translationActive ? " ink" : "") + '" id="btn-toggle-trans" type="button">' + (crys.editDoc.translationActive ? "切回英文投稿原版" : "开启中文阅读译层") + "</button>" : "") +
              (hasAnyVectorEdits ? '<button class="btn sm" id="btn-reset-all-layout" type="button">重置全部排版</button>' : "") +
            "</div>" +
            '<div style="font-size:11px;color:var(--text-muted);">直接拖拽文字移位（自动对齐吸附）、方向键微调、双击改字；所有排版实时保存至 <code>.gloss.work/canvas_edits.json</code>，且数据点坐标由 Data-Rail 锁死 (Δ = 0.000 pt)。</div>' +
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
          crys.editDoc.textOffsets = {};
          crys.editDoc.textOverrides = {};
          crys.editDoc.textStyles = {};
          scheduleSaveCanvasEdits(crys);
          renderAll();
          showToast("已重置该图全部矢量文字排版（⌘Z 可撤销）");
        });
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
        var rowsHtml = Object.keys(r).filter(function (k) { return k !== "_raw_row_id"; }).map(function (k) {
          return '<span class="kv-k">' + escHtml(k) + '</span><span class="kv-v">' + escHtml(r[k]) + "</span>";
        }).join("");
        mSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">底层绑定真值 · ' + escHtml(state.selectedMark.elementId) + '</span>' +
          '<div style="display:flex;gap:4px;"><button class="btn sm accent" id="btn-mark-cmt" type="button">' + ico("comment", "sm") + '批注</button><button class="btn sm" id="btn-clr-sel" type="button">清除</button></div></div>' +
          '<div class="k-body"><div class="kv-grid">' + rowsHtml + "</div></div>";
      } else if (state.selectedEntities.length || state.brushedMarks.length) {
        var bmTableHtml = "";
        var bmRows = state.brushedMarks.filter(function (bm) { return bm.row; });
        if (bmRows.length > 1) {
          var sampleCols = Object.keys(bmRows[0].row).filter(function (k) { return k !== "_row_id" && k !== "_raw_row_id"; }).slice(0, 5);
          bmTableHtml =
            '<div style="font-size:11px;font-weight:600;color:var(--text-sec);margin-top:4px;">框选图元真值明细 (' + bmRows.length + ' 项)</div>' +
            '<div class="mini-table-wrap"><table class="mini-table"><thead><tr>' +
              sampleCols.map(function (c) { return "<th>" + escHtml(c) + "</th>"; }).join("") +
            "</tr></thead><tbody>" +
              bmRows.slice(0, 20).map(function (bm) {
                return "<tr>" + sampleCols.map(function (c) {
                  return '<td title="' + escHtml(String(bm.row[c] || "")) + '">' + escHtml(String(bm.row[c] || "").replace(/\s+/g, " ").slice(0, 42)) + "</td>";
                }).join("") + "</tr>";
              }).join("") +
            "</tbody></table></div>";
        }
        mSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">' + (bmRows.length > 1 ? ("框选命中 (" + bmRows.length + " 项)") : ("选中实体 (" + state.selectedEntities.length + ")")) + '</span>' +
          '<div style="display:flex;gap:4px;"><button class="btn sm accent" id="btn-mark-cmt" type="button">' + ico("comment", "sm") + '批注</button><button class="btn sm" id="btn-clr-sel" type="button">清除</button></div></div>' +
          '<div class="k-body"><div class="chip-row">' +
            state.selectedEntities.slice(0, 30).map(function (e) { return '<span class="chip active">' + escHtml(e) + "</span>"; }).join("") +
          "</div>" + bmTableHtml + "</div>";
      } else {
        mSec.innerHTML =
          '<div class="k-hdr"><span class="k-title">图元与真值检视</span></div>' +
          '<div class="k-body"><div class="muted-empty" style="text-align:left;padding:4px 2px;">点击任意数据图元查看绑定行数据并添加批注；按住 <code>Shift</code> 拖框可圈选区域；按 <code>M</code> 直接在图中插钉留言；双击可编辑标题原位改字。</div></div>';
      }
      container.appendChild(mSec);
      var clrBtn = mSec.querySelector("#btn-clr-sel");
      if (clrBtn) clrBtn.addEventListener("click", clearSelection);
      var mCmtBtn = mSec.querySelector("#btn-mark-cmt");
      if (mCmtBtn) mCmtBtn.addEventListener("click", function () {
        var sm = state.selectedMark;
        var em = sm ? crys.elMeta[sm.elementId] : null;
        openCommentComposer(
          crys.figure_id,
          {
            kind: state.brushedBoxPt ? "region" : (sm ? "element" : "figure"),
            point_pt: em && em.center ? [Number((em.center[0] + 6).toFixed(2)), Number((em.center[1] - 6).toFixed(2))] : (state.brushedBoxPt ? [state.brushedBoxPt[2], state.brushedBoxPt[1]] : null),
            box_pt: state.brushedBoxPt || null,
            element_ids: sm ? [sm.elementId] : state.brushedMarks.map(function (x) { return x.elementId; }).slice(0, 40),
            entities: state.selectedEntities.slice(0, 20),
            view_id: crys.editDoc.activeViewId || "original",
          },
          { x: Math.max(120, window.innerWidth - state.dockWidth - 340), y: 120 }
        );
      });

      // Cross-figure presence strip when multiple crystals exist
      if (state.selectedEntities.length && state.figureOrder.length > 1) {
        var cfSec = document.createElement("div");
        cfSec.className = "k-section";
        var cfRows = state.figureOrder.map(function (fid) {
          var c = state.crystals[fid];
          var h = findEntityHitsInCrystal(c, state.selectedEntities);
          if (!h.count) return "";
          var pinned = state.stageFigIds.indexOf(fid) >= 0;
          return (
            '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12px;">' +
              '<span class="mono">' + escHtml(fid) + '</span>' +
              '<div style="display:flex;align-items:center;gap:6px;">' +
                '<span class="tab-badge">' + h.count + ' 处</span>' +
                '<button class="btn sm" data-cf-pin="' + escHtml(fid) + '" type="button">' + (pinned ? "已在舞台" : "并排对比") + "</button>" +
              "</div>" +
            "</div>"
          );
        }).filter(Boolean).join("");
        if (cfRows) {
          cfSec.innerHTML = '<div class="k-hdr"><span class="k-title">跨图共享实体足迹</span></div><div class="k-body">' + cfRows + "</div>";
          container.appendChild(cfSec);
          cfSec.querySelectorAll("[data-cf-pin]").forEach(function (b) {
            b.addEventListener("click", function () {
              var fid = b.getAttribute("data-cf-pin");
              if (state.stageFigIds.indexOf(fid) < 0) toggleStagePin(fid);
            });
          });
        }
      }
      return;
    }

    if (state.inspectSubTab === "table") {
      var tids = Object.keys(crys.tables);
      if (!tids.length) { container.appendChild(document.createTextNode("无嵌入数据表")); return; }
      if (!state.activeTableId || !crys.tables[state.activeTableId]) state.activeTableId = crys.primaryTableId || tids[0];
      var res = queryCrystalTable(crys, state.activeTableId, { search: state.tableSearch, limit: 60 });

      var tSec2 = document.createElement("div");
      tSec2.className = "k-section";
      tSec2.innerHTML =
        '<div class="k-hdr"><div class="chip-row">' +
          tids.map(function (id) { return '<button class="chip' + (id === state.activeTableId ? " active" : "") + '" data-tid="' + escHtml(id) + '" type="button">' + escHtml(id) + "</button>"; }).join("") +
        '</div><span class="mono" style="font-size:10px;color:var(--text-muted);">' + res.matched_rows + "/" + res.total_rows + "</span></div>" +
        '<div class="k-body">' +
          '<input class="input" id="inp-tbl-q" placeholder="过滤表格行…" value="' + escHtml(state.tableSearch) + '" />' +
          '<div class="mini-table-wrap"><table class="mini-table"><thead><tr>' +
            res.columns.slice(0, 12).map(function (c) { return "<th>" + escHtml(c) + "</th>"; }).join("") +
          "</tr></thead><tbody>" +
            res.rows.map(function (r, rIdx) {
              return '<tr data-tbl-row="' + rIdx + '">' + res.columns.slice(0, 12).map(function (c) { return "<td>" + escHtml(String(r[c] || "").slice(0, 36)) + "</td>"; }).join("") + "</tr>";
            }).join("") +
          "</tbody></table></div>" +
          '<div style="font-size:10.5px;color:var(--text-muted);">点击任意数据行可在左侧图面上反向定位高亮对应实体</div>' +
        "</div>";
      container.appendChild(tSec2);
      tSec2.querySelectorAll("[data-tbl-row]").forEach(function (tr) {
        tr.addEventListener("click", function () {
          var rowObj = res.rows[Number(tr.getAttribute("data-tbl-row"))];
          if (!rowObj) return;
          var hits = [];
          Object.keys(rowObj).forEach(function (k) {
            if (k === "_row_id" || k === "_raw_row_id") return;
            var tok = cleanToken(rowObj[k]);
            if (tok && (crys.entityToMarks[tok] || crys.entityToLabels[tok]) && hits.indexOf(tok) < 0) hits.push(tok);
          });
          if (hits.length) {
            setSelection([hits[0]], {});
            showToast("已在图中定位高亮：" + hits[0]);
          }
        });
      });
      tSec2.querySelectorAll("[data-tid]").forEach(function (b) {
        b.addEventListener("click", function () { state.activeTableId = b.getAttribute("data-tid"); renderDock(); });
      });
      tSec2.querySelector("#inp-tbl-q").addEventListener("input", function (ev) {
        state.tableSearch = ev.target.value;
        renderDock();
      });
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

  function renderSpaceTab(container) {
    var crys = getActiveCrystal();
    if (!crys) return;
    var aud = crys.auditSummary || {};
    var viewIds = Object.keys(crys.views || {});

    // 1. Trust & Fidelity Kernel
    var trSec = document.createElement("div");
    trSec.className = "k-section";
    var gate = aud.gate_status || "PASS";
    var gateCls = gate === "FAIL" ? "bad" : (gate === "WARN" ? "warn" : "ok");
    trSec.innerHTML =
      '<div class="k-hdr"><span class="k-title">只读源图与可信护栏</span><span class="chip ' + gateCls + '">' + escHtml(gate) + "</span></div>" +
      '<div class="k-body"><div class="kv-grid">' +
        '<span class="kv-k">Capture ID</span><span class="kv-v">' + escHtml((crys.capture_id || "").slice(0, 26)) + "…</span>" +
        '<span class="kv-k">Engine</span><span class="kv-v">' + escHtml(crys.engine + " · schema " + crys.schema_version) + "</span>" +
        '<span class="kv-k">SHA-256</span><span class="kv-v">' + (aud.manifest_valid !== false ? "Verified (" + (aud.checked_files || "—") + " files)" : "TAMPERED") + "</span>" +
        '<span class="kv-k">Data-Rail</span><span class="kv-v">Δ = ' + getActiveReceiptDelta(crys) + " pt</span>" +
      "</div>" +
      (crys.dropXray && (crys.dropXray.n_upstream_excluded > 0 || crys.dropXray.n_unique_layer_drops > 0)
        ? '<div class="chip warn" style="width:fit-content;">入图前排除 ' + (crys.dropXray.n_upstream_excluded || 0) + " · 图层丢行 " + (crys.dropXray.n_unique_layer_drops || 0) + "</div>"
        : "") +
      "</div>";
    container.appendChild(trSec);

    // 2. Compiled .gloss.view Variants Switcher
    var vSec = document.createElement("div");
    vSec.className = "k-section";
    vSec.innerHTML =
      '<div class="k-hdr"><span class="k-title">受契约签核视图 (.gloss.view)</span><span class="mono" style="font-size:10px;">' + (viewIds.length + 1) + "</span></div>" +
      '<div class="k-body"><div class="chip-row">' +
        '<button class="chip' + (crys.editDoc.activeViewId === "__original__" ? " active" : "") + '" data-vid="__original__" type="button">原始源图</button>' +
        viewIds.map(function (vid) {
          return '<button class="chip' + (crys.editDoc.activeViewId === vid ? " active" : "") + '" data-vid="' + escHtml(vid) + '" type="button">' + escHtml(vid) + "</button>";
        }).join("") +
      "</div></div>";
    container.appendChild(vSec);
    vSec.querySelectorAll("[data-vid]").forEach(function (b) {
      b.addEventListener("click", function () {
        crys.editDoc.activeViewId = b.getAttribute("data-vid");
        scheduleSaveCanvasEdits(crys);
        renderAll();
      });
    });

    // 3. Compact Epistemic Ledger Summary (read-only mirror of .gloss.work/)
    var ws = crys.workspace || {};
    var hyps = ws.hypotheses || [];
    var evs = ws.evidence || [];
    if (hyps.length || evs.length) {
      var epSec = document.createElement("div");
      epSec.className = "k-section";
      epSec.innerHTML =
        '<div class="k-hdr"><span class="k-title">认识论账本 (.gloss.work)</span><span class="mono" style="font-size:10px;">' + evs.length + " 证据 · " + hyps.length + " 假说</span></div>" +
        '<div class="k-body">' +
          hyps.map(function (h) {
            var st = h.reverification_status || "pending_check";
            var cls = st === "supports" ? "ok" : (st === "refutes" ? "bad" : "warn");
            return '<div style="font-size:12px;display:flex;flex-direction:column;gap:3px;padding-bottom:6px;border-bottom:1px solid var(--border-subtle);">' +
              '<div><span class="chip ' + cls + '" style="font-size:10px;padding:1px 6px;">' + escHtml(st) + '</span> <strong class="mono">' + escHtml(h.hypothesis_id || "") + "</strong></div>" +
              '<div style="color:var(--text-sec);">' + escHtml(h.statement || "") + "</div>" +
            "</div>";
          }).join("") +
        "</div>";
      container.appendChild(epSec);
    }
  }

  function renderDock() {
    var pane = document.getElementById("dock-pane");
    var resizer = document.getElementById("dock-resizer");
    var tabsEl = document.getElementById("dock-tabs");
    var scrollEl = document.getElementById("dock-scroll");
    if (!pane || !tabsEl || !scrollEl) return;

    pane.classList.toggle("collapsed", !state.dockOpen);
    pane.style.width = window.innerWidth <= 820 ? "" : (state.dockWidth + "px");
    if (resizer) resizer.classList.toggle("collapsed", !state.dockOpen);
    if (!state.dockOpen) return;

    var crysAct = getActiveCrystal();
    var artCount = getAllVisibleArtifacts().length;
    var activeOpenCmt = getCommentsForCrystal(crysAct).filter(function (c) { return (c.status || "open") === "open"; }).length;
    var totalOpenCmt = getOpenCommentsSummary().length;
    var openCmtCount = activeOpenCmt || totalOpenCmt;
    tabsEl.innerHTML = [
      { id: "inspect", label: "检视", badge: state.selectedEntities.length || null, amber: false },
      { id: "comments", label: "批注", badge: openCmtCount || null, amber: openCmtCount > 0 },
      { id: "artifacts", label: "微件", badge: artCount || null, amber: false },
    ].map(function (t) {
      return (
        '<button class="dock-tab' + (state.dockTab === t.id ? " active" : "") + '" data-dock-tab="' + t.id + '" role="tab" type="button">' +
          "<span>" + t.label + "</span>" +
          (t.badge ? '<span class="tab-badge' + (t.amber ? " amber" : "") + '">' + t.badge + "</span>" : "") +
        "</button>"
      );
    }).join("");

    tabsEl.querySelectorAll("[data-dock-tab]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.dockTab = b.getAttribute("data-dock-tab");
        renderDock();
      });
    });

    var preserveArtifactsDom = (state.dockTab === "artifacts" && scrollEl.getAttribute("data-rendered-tab") === "artifacts");
    if (!preserveArtifactsDom) {
      scrollEl.innerHTML = "";
    }
    scrollEl.setAttribute("data-rendered-tab", state.dockTab);
    if (state.dockTab === "comments") renderCommentsTab(scrollEl);
    else if (state.dockTab === "artifacts") renderArtifactsTab(scrollEl);
    else renderInspectTab(scrollEl);
  }

  function openModal(title, bodyHtml) {
    var bd = document.getElementById("modal-backdrop");
    var tt = document.getElementById("modal-title");
    var mb = document.getElementById("modal-body");
    if (!bd || !tt || !mb) return;
    tt.textContent = title;
    mb.innerHTML = bodyHtml;
    bd.style.display = "flex";
  }

  function closeModal() {
    var bd = document.getElementById("modal-backdrop");
    if (bd) bd.style.display = "none";
  }

  function describeAuditFinding(f) {
    if (f.code === "PRE_PLOT_FUNNEL_EXCLUSION" || f.code === "PRE_PLOT_EXCLUSIONS") {
      var ents = (f.excluded_entities_sample || []).slice(0, 8).join("、");
      return "作图前筛选提示：原始分析共有 " + (f.n_upstream || "?") + " 条结果，当前仅绘制其中 " + (f.n_plot_input || "?") +
        " 条（其余 " + (f.n_excluded || 0) + " 条因展示数量上限或显著性阈值未画出" +
        (f.filter_hint ? "；筛选条件：" + f.filter_hint : "") +
        (ents ? "；涉及分组：" + ents : "") + "）。这是常见的可视化截断，不会篡改已画数据，建议在图注/方法段交代展示标准。";
    }
    if (f.message) return f.message;
    if (f.summary) return f.summary;
    if (f.detail && typeof f.detail === "object") {
      var d = f.detail;
      var dEnts = [];
      if (d.dropped_entities && typeof d.dropped_entities === "object") {
        Object.keys(d.dropped_entities).forEach(function (k) {
          dEnts.push(k + "=" + (d.dropped_entities[k] || []).join(","));
        });
      }
      return (d.geom || "图层") + "：输入 " + (d.n_raw || "?") + " 行 → 实际绘出 " + (d.n_rendered || "?") + " 行（越界隐藏 " + (d.n_dropped_oob || 0) +
        " / 缺失值隐藏 " + (d.n_dropped_na || 0) + (dEnts.length ? "；受影响项：" + dEnts.join(" · ") : "") + "）。";
    }
    return f.remediation || "";
  }

  function openTrustModal() {
    var crys = getActiveCrystal();
    if (!crys) return;
    var aud = crys.auditSummary || {};
    var hasDrops = Boolean(crys.dropXray && crys.dropXray.n_unique_layer_drops > 0);
    var gate = aud.gate_status || "PASS";
    var gateCn = gate === "FAIL" ? "存在阻断告警 (FAIL)" : (gate === "WARN" ? "有数据筛选/丢行提示 (WARN)" : "全部通过 (PASS)");
    var findings = (aud.findings || []).map(function (f) {
      var sev = f.severity || "INFO";
      var cls = sev === "FAIL" ? "bad" : (sev === "WARN" ? "warn" : "ok");
      var rem = f.remediation || "";
      if (f.code === "PRE_PLOT_FUNNEL_EXCLUSION" || f.code === "PRE_PLOT_EXCLUSIONS") {
        rem = "可在图注或论文 Methods 中写明展示条目筛选规则（如每组 Top-N / p.adjust 阈值），或在聊天框让 Agent 检索被隐藏条目。";
      }
      return (
        '<div class="art-card" style="cursor:default;">' +
          '<div class="art-card-top"><span class="mono" style="font-weight:600;font-size:11px;">' + escHtml(f.code || "") + '</span><span class="chip ' + cls + '">' + escHtml(sev) + "</span></div>" +
          '<div class="art-card-sum">' + escHtml(describeAuditFinding(f)) + "</div>" +
          (rem ? '<div style="font-size:11px;color:var(--text-muted);">建议：' + escHtml(rem) + "</div>" : "") +
        "</div>"
      );
    }).join("") || '<div class="muted-empty">所有数据完整性与坐标保真检查均已通过。</div>';
    openModal(
      "数据可信度与展示说明",
      '<div class="kv-grid">' +
        '<span class="kv-k">图表对象</span><span class="kv-v">' + escHtml(crys.figure_id) + "</span>" +
        '<span class="kv-k">检查结论</span><span class="kv-v">' + escHtml(gateCn) + "</span>" +
        '<span class="kv-k">坐标保真</span><span class="kv-v">未发生数据偏移 (Δ = ' + getActiveReceiptDelta(crys) + " pt)</span>" +
        '<span class="kv-k">只读指纹</span><span class="kv-v">' + escHtml((crys.capture_id || "").slice(0, 32)) + "…</span>" +
      "</div>" +
      (hasDrops
        ? '<div style="display:flex;justify-content:flex-end;"><button class="btn sm accent" id="btn-modal-xray" type="button">' + ico("eye", "sm") + (state.showOobXray ? "关闭越界丢点透视" : "在图中透视越界丢点 (OOB X-Ray)") + "</button></div>"
        : "") +
      findings
    );
    var xBtn = document.getElementById("btn-modal-xray");
    if (xBtn) xBtn.addEventListener("click", function () {
      state.showOobXray = !state.showOobXray;
      updateStageToolButtons();
      updateAllStageHighlights();
      closeModal();
    });
  }

  function openExportModal() {
    var crys = getActiveCrystal();
    if (!crys) return;
    openModal(
      "导出与打包交付",
      '<div class="art-card" id="exp-svg"><div class="art-card-top"><span class="art-card-title">导出纯净出版级矢量 SVG</span><span class="mono">.svg</span></div><div class="art-card-sum">自动剔除交互选框/压暗状态，无损保留文字排版、白边描边、牵引线与锚定引线。</div></div>' +
      '<div class="art-card" id="exp-png"><div class="art-card-top"><span class="art-card-title">下载 300 DPI 高清位图</span><span class="mono">.png</span></div><div class="art-card-sum">适合论文预览与幻灯片插入。</div></div>' +
      '<div class="art-card" id="exp-copy-png"><div class="art-card-top"><span class="art-card-title">复制 300 DPI 高清图到剪贴板</span><span class="mono">Clipboard</span></div><div class="art-card-sum">一键直接粘贴至 Keynote / PowerPoint / Word / 飞书 / Notion。</div></div>' +
      '<div class="art-card" id="exp-living"><div class="art-card-top"><span class="art-card-title">导出离线交互图 (.gloss.html)</span><span class="mono">.gloss.html</span></div><div class="art-card-sum">单文件自包含打包：只读源图 + 主容器 + 矢量排版 + 视图 + 批注与认知账本 + 全部微件。</div></div>'
    );
    var mb = document.getElementById("modal-body");
    mb.querySelector("#exp-svg").addEventListener("click", function () { closeModal(); downloadActiveSvg(); });
    mb.querySelector("#exp-png").addEventListener("click", function () { closeModal(); downloadActivePng(); });
    mb.querySelector("#exp-copy-png").addEventListener("click", function () { closeModal(); copyActivePngToClipboard(); });
    mb.querySelector("#exp-living").addEventListener("click", function () { closeModal(); downloadLivingHtml(); });
  }

  function openShortcutsModal() {
    var rows = [
      ["⌘K / Ctrl+K", "打开全局搜索与指令面板（实体 / 视图 / 微件 / 指令）"],
      ["Space + 拖拽", "任意缩放比例下抓手平移画布"],
      ["⌘/Ctrl + 滚轮", "以鼠标指针为中心无级缩放画布"],
      ["+ / − / 0 / 双击空白", "放大 / 缩小 / 适应 100% 视口"],
      ["Shift + 点击文字", "多选矢量标签（支持成组拖拽、批量字号/斜体/改色与对齐分布）"],
      ["方向键 / Shift+方向键", "精确微调选中文本 1pt / 5pt（同步配对白边）"],
      ["拖拽文字（按住 Alt）", "自动吸附对齐参考线（按住 Alt 临时取消吸附）"],
      ["双击文本 / 引线", "原位改字（主标题实时同步顶栏）"],
      ["Delete / Backspace", "隐藏选中冗余标签或删除选中锚定引线"],
      ["M / B / C", "图面批注图钉 / 框选区域 / 物理锚定引线工具"],
      ["⌘Z / ⌘⇧Z", "撤销 / 重做直接操纵（自动保存至 canvas_edits.json）"],
      ["] / ? / Esc", "展开收起右侧栏 / 快捷键清单 / 退出当前工具与选中"],
    ];
    openModal(
      "画布快捷键速查",
      '<div class="shortcut-grid">' +
        rows.map(function (r) {
          return '<div><kbd class="kbd">' + escHtml(r[0]) + '</kbd></div><div class="sc-desc">' + escHtml(r[1]) + "</div>";
        }).join("") +
      "</div>"
    );
  }
