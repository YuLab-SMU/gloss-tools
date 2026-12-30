  /* ===== SHELL BOOTSTRAP, LOCAL DROP-IN, SSE HOT-SYNC, ⌘K PALETTE & EXPORTS ===== */

  var _toastTimer = null;
  function showToast(msg) {
    var el = document.getElementById("toast-msg");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(_toastTimer);
    _toastTimer = setTimeout(function () { el.classList.remove("show"); }, 2400);
  }

  function syncEnvelopeFromState() {
    if (!state.envelope) return;
    function packArtBundle(list) {
      var items = [], contents = {};
      (list || []).forEach(function (a) {
        var copy = Object.assign({}, a);
        contents[a.artifact_id] = copy.content || "";
        delete copy.content;
        items.push(copy);
      });
      return { format: "gloss-object-artifacts", version: "1.0.0", count: items.length, items: items, contents: contents };
    }
    state.figureOrder.forEach(function (fid) {
      var c = state.crystals[fid];
      if (!c) return;
      if (!c.workspace) c.workspace = {};
      c.workspace.canvas_edits = cloneJson(c.editDoc);
      if (c.editedOffline) c.workspace.edited_offline = true;
      var packed = packArtBundle(c.artifacts);
      if (state.envelope.project_crystals && state.envelope.project_crystals[fid]) {
        if (!state.envelope.project_crystals[fid].$ref_primary) {
          state.envelope.project_crystals[fid].artifacts = packed;
          state.envelope.project_crystals[fid].workspace = c.workspace;
        }
      }
      if (fid === state.envelope.primary_figure_id) {
        state.envelope.artifacts = packed;
        state.envelope.workspace = c.workspace;
      }
    });
    state.envelope.project_artifacts = packArtBundle(state.projectArtifacts);
  }

  var SURFACE_LABELS = {
    workspace: "自由分屏",
    workbench: "工作台",
    "manuscript-plate": "组图",
    "scrolly-story": "叙事",
    "figure-graph": "关系图",
  };

  function resolveEffectiveChromeMode() {
    if (state.chromeMode && state.chromeMode !== "auto") return state.chromeMode;
    return state.isEmbedded ? "compact" : "full";
  }

  function applyChromeMode(mode) {
    if (mode && ["auto", "full", "compact", "minimal", "none"].indexOf(mode) >= 0) {
      state.chromeMode = mode;
    }
    var eff = resolveEffectiveChromeMode();
    document.body.setAttribute("data-chrome", eff);
    reflowActiveView();
  }

  function updateViewportTier() {
    var w = document.documentElement.clientWidth || window.innerWidth || 1280;
    var tier = w < 560 ? "micro" : (w < 860 ? "compact" : (w < 1140 ? "medium" : "wide"));
    var changed = tier !== state.viewportTier;
    state.viewportTier = tier;
    document.body.setAttribute("data-vp-tier", tier);
    if (changed) {
      // Automatically fold dock on narrow viewports if user hasn't forced it open in this width
      if ((tier === "compact" || tier === "micro") && state.dockOpen && !state._dockUserOpenedNarrow) {
        state.dockOpen = false;
        renderDock();
      }
      if (w < 860) state.railOpen = false;
      else if (state.railOpen === false && !state.railUserHidden) state.railOpen = null;
      renderTopbar();
      renderObjectStrip();
      if (state.activeSurface === "workspace" && typeof renderActiveSurface === "function") renderActiveSurface();
    }
    return changed;
  }

  var _reflowRaf = 0;
  function reflowActiveView() {
    if (_reflowRaf && typeof cancelAnimationFrame === "function") {
      cancelAnimationFrame(_reflowRaf);
    }
    var run = function () {
      _reflowRaf = 0;
      if (state.activeSurface === "workbench") {
        reflowStageBoards();
      }
    };
    if (typeof requestAnimationFrame === "function") _reflowRaf = requestAnimationFrame(run);
    else run();
  }

  function renderTopbar() {
    var crys = getActiveCrystal();
    if (typeof GlossReader !== "undefined") GlossReader.sync(crys);
    document.body.dataset.empty = String(!crys);
    document.title = crys ? getLiveDisplayName(crys) + " · Gloss" : "Gloss · 图表工作台";

    var pWrap = document.getElementById("project-picker-wrap");
    var pLbl = document.getElementById("lbl-project-name");
    var pMenu = document.getElementById("menu-project-picker");
    if (pWrap && state.availableProjects && state.availableProjects.length > 1) {
      pWrap.style.display = "inline-flex";
      var curP = state.availableProjects.find(function (p) { return p.active || p.id === state.activeProjectId; }) || state.availableProjects[0];
      if (pLbl) pLbl.textContent = curP ? curP.label : "Space";
      if (pMenu) {
        pMenu.innerHTML = state.availableProjects.map(function (p) {
          var subHtml = state.showTechFields ? ('<div class="pop-item-sub">' + escHtml(p.id) + "</div>") : "";
          return '<button class="pop-item' + (p.active ? " active" : "") + '" data-sw-proj="' + escHtml(p.id) + '" type="button"><div class="pop-item-main"><div class="pop-item-title">' + escHtml(p.label) + "</div>" + subHtml + '</div><span class="pop-item-meta">' + p.n_figures + " 图</span></button>";
        }).join("");
        pMenu.querySelectorAll("[data-sw-proj]").forEach(function (b) {
          b.addEventListener("click", function () { closeAllMenus(); switchLiveProject(b.getAttribute("data-sw-proj")); });
        });
      }
    } else if (pWrap) {
      pWrap.style.display = "none";
    }

    var fLbl = document.getElementById("lbl-figure-name");
    var fCnt = document.getElementById("lbl-figure-count");
    var fMenu = document.getElementById("menu-figure-picker");
    if (fLbl) {
      fLbl.textContent = crys ? getLiveDisplayName(crys) : "打开图表";
      fLbl.title = crys ? getLiveDisplayName(crys,true) : fLbl.textContent;
      if (window.innerWidth <= 600 && typeof GlossBench !== "undefined" && GlossBench.active()) {
        fLbl.textContent = GlossBench.caption(crys);
      }
    }
    if (fCnt) {
      if (state.figureOrder.length > 1) {
        fCnt.style.display = "inline-block";
        fCnt.textContent = (state.figureOrder.indexOf(state.activeFigId) + 1) + " / " + state.figureOrder.length;
      } else {
        fCnt.style.display = "none";
      }
    }

    if (fMenu) {
      var items = state.figureOrder.map(function (fid, idx) {
        var fc = state.crystals[fid];
        var engLbl = (typeof GlossHumanizer !== "undefined") ? GlossHumanizer.humanizeEngine(fc.engine) : fc.engine;
        if (typeof GlossBench !== "undefined" && GlossBench.active()) engLbl = GlossBench.caption(fc,engLbl);
        var subLine = state.showTechFields
          ? ('<div class="pop-item-sub mono">' + escHtml(fid) + "</div>")
          : ('<div class="pop-item-sub">图 ' + (idx + 1) + " · " + escHtml(engLbl) + "</div>");
        return '<button class="pop-item' + (fid === state.activeFigId ? " active" : "") + '" data-pick-fig="' + escHtml(fid) + '" type="button"><div class="pop-item-main"><div class="pop-item-title">' + escHtml(getLiveDisplayName(fc)) + "</div>" + subLine + "</div></button>";
      }).join("");
      items += '<div class="pop-divider"></div>';
      if (typeof GlossBrowserFS !== "undefined" && GlossBrowserFS.isDirectoryPickerSupported && GlossBrowserFS.isDirectoryPickerSupported() && !state.liveServer) {
        items += '<button class="pop-item" data-pick-fs-dir="1" type="button"><div class="pop-item-main"><div class="pop-item-title" style="display:flex;align-items:center;gap:6px;">' + ico("folderPlus", "sm") + "<span>打开课题文件夹…</span></div></div></button>";
      }
      items += '<button class="pop-item" data-pick-file="1" type="button"><span class="pop-item-title">' + ico("fileText") + '打开图表文件或批注…</span></button>';
      items += '<button class="pop-item" data-pick-import="1" type="button"><div class="pop-item-main"><div class="pop-item-title" style="display:flex;align-items:center;gap:6px;">' + ico("folderPlus", "sm") + "<span>只读导入 .gloss 文件夹…</span></div></div></button>";
      fMenu.innerHTML = items;
      fMenu.querySelectorAll("[data-pick-fig]").forEach(function (b) {
        b.addEventListener("click", function () { closeAllMenus(); navigateToFigure(b.getAttribute("data-pick-fig")); });
      });
      var fsDirBtn = fMenu.querySelector("[data-pick-fs-dir]");
      if (fsDirBtn) fsDirBtn.addEventListener("click", function () { closeAllMenus(); mountLocalDirectoryViaPicker(); });
      fMenu.querySelector("[data-pick-file]").onclick = function () {
        closeAllMenus();
        document.getElementById("inp-review-import").click();
      };
      var imp = fMenu.querySelector("[data-pick-import]");
      if (imp) imp.addEventListener("click", function () { closeAllMenus(); var inp = document.getElementById("inp-dir-import"); if (inp) inp.click(); });
    }

    var trustBtn = document.getElementById("btn-trust-modal");
    var trustLbl = document.getElementById("trust-label");
    if (trustBtn && trustLbl && crys) {
      var report = activeTrustReport(crys);
      trustBtn.className = "trust-pill " + report.tone;
      trustLbl.textContent = report.label;
      trustBtn.title = "查看图表核验 · " + report.title;
      trustBtn.setAttribute("aria-label", "图表核验 · " + report.label);
    }

    var modeBtn = document.getElementById("btn-ui-mode");
    document.body.setAttribute("data-ui-mode", state.uiMode || "review");
    if (modeBtn) {
      var isEdit = state.uiMode === "edit";
      modeBtn.innerHTML = ico(isEdit ? "check" : "pen", "sm") + "<span>" + (isEdit ? "完成编辑" : "编辑") + "</span>";
      modeBtn.title = isEdit ? "结束编辑，返回看图" : "编辑排版和标注";
      modeBtn.setAttribute("aria-pressed", String(isEdit));
      modeBtn.classList.toggle("active", isEdit);
    }
    if (typeof GlossEditorStudio !== "undefined" && GlossEditorStudio.syncStudioToolbar) {
      GlossEditorStudio.syncStudioToolbar();
    }

    var fsBtn = document.getElementById("btn-focus-fullscreen");
    if (fsBtn) {
      fsBtn.title = state.focusFullscreen ? "退出专注 (F)" : "专注看图 (F)";
      fsBtn.innerHTML = ico(state.focusFullscreen ? "minimize" : "maximize");
      fsBtn.setAttribute("aria-pressed", String(state.focusFullscreen));
    }

    var dockBtn = document.getElementById("btn-toggle-dock");
    if (dockBtn) {
      dockBtn.classList.toggle("active", state.dockOpen);
      dockBtn.setAttribute("aria-expanded", String(state.dockOpen));
    }

    // Composable Workspace & Surface Switcher (always available once any figure is loaded; multi-fig surfaces shown when relevant)
    var surfSw = document.getElementById("surface-switch");
    var surfPickWrap = document.getElementById("surface-picker-wrap");
    var surfPickLbl = document.getElementById("lbl-surface-name");
    var surfPickMenu = document.getElementById("menu-surface-picker");
    var visibleSurfs = [];
    if (surfSw) {
      var lspec = getActiveLivingSpec();
      var hasAnyFig = state.figureOrder.length >= 1;
      var hasGraph = state.figureOrder.length > 1;
      var hasRichSurf = state.figureOrder.length > 1 || Boolean(lspec && lspec.surface && (lspec.surface.legend || (lspec.surface.steps && lspec.surface.steps.length)));
      surfSw.style.display = hasAnyFig ? "inline-flex" : "none";
      surfSw.querySelectorAll("[data-surface]").forEach(function (sb) {
        var sid = sb.getAttribute("data-surface");
        var registered = sid === "workbench" || Boolean(GlossPluginHost.surfaces[sid]);
        var showThis = registered && (sid === "figure-graph" ? hasGraph : ((sid === "manuscript-plate" || sid === "scrolly-story") ? hasRichSurf : true));
        sb.style.display = showThis ? "inline-flex" : "none";
        if (hasAnyFig && showThis) visibleSurfs.push(sid);
        sb.classList.toggle("active", state.activeSurface === sid);
        sb.setAttribute("aria-pressed", String(state.activeSurface === sid));
        if (!sb._surfWired) {
          sb._surfWired = true;
          sb.addEventListener("click", function () { if (typeof setActiveSurface === "function") setActiveSurface(sid); });
        }
      });
      if (visibleSurfs.length < 2) surfSw.style.display = "none";
      if (hasAnyFig) {
        var activeSb = surfSw.querySelector('.surf-btn.active');
        if (activeSb) {
          requestAnimationFrame(function () {
            GlossMotion.syncSlidingIndicator(surfSw, activeSb, "sliding-thumb");
          });
        }
      }
    }
    if (surfPickWrap) {
      surfPickWrap.setAttribute("data-available", visibleSurfs.length > 1 ? "1" : "0");
      if (surfPickLbl) surfPickLbl.textContent = SURFACE_LABELS[state.activeSurface] || "工作台";
      if (surfPickMenu) {
        surfPickMenu.innerHTML = visibleSurfs.map(function (sid) {
          return '<button class="pop-item' + (sid === state.activeSurface ? " active" : "") + '" data-pick-surf="' + escHtml(sid) + '" type="button"><div class="pop-item-main"><div class="pop-item-title">' + escHtml(SURFACE_LABELS[sid] || sid) + '</div></div></button>';
        }).join("");
        surfPickMenu.querySelectorAll("[data-pick-surf]").forEach(function (b) {
          b.addEventListener("click", function () { closeAllMenus(); if (typeof setActiveSurface === "function") setActiveSurface(b.getAttribute("data-pick-surf")); });
        });
      }
    }
    var moreMenu = document.getElementById("menu-topbar-more");
    if (moreMenu) {
      var isWbNow = state.activeSurface === "workbench";
      var effChrome = resolveEffectiveChromeMode();
      var moreItems = [
        '<button class="pop-item" data-more-act="cmd" type="button"><div class="pop-item-main"><div class="pop-item-title">搜索样本、基因或版本</div></div><span class="pop-item-meta">⌘K</span></button>',
      ];
      if (isWbNow) {
        moreItems.push('<button class="pop-item" data-more-act="ui-mode" type="button"><div class="pop-item-main"><div class="pop-item-title">' + (state.uiMode === "edit" ? "切回简洁审阅模式" : "切换到排版编辑模式") + '</div></div></button>');
        moreItems.push('<button class="pop-item" data-more-act="focus" type="button"><div class="pop-item-main"><div class="pop-item-title">' + (state.focusFullscreen ? "恢复侧边栏" : "专注看图（收起边栏）") + '</div></div></button>');
      }
      moreItems.push('<button class="pop-item" data-more-act="export" type="button"><div class="pop-item-main"><div class="pop-item-title">导出 / 分享图表</div></div></button>');
      moreItems.push('<button class="pop-item" data-more-act="theme" type="button"><div class="pop-item-main"><div class="pop-item-title">' + (state.theme === "dark" ? "切换浅色主题" : "切换深色主题") + '</div></div></button>');
      moreItems.push('<div class="pop-divider"></div>');
      moreItems.push('<button class="pop-item" data-more-act="chrome-toggle" type="button"><div class="pop-item-main"><div class="pop-item-title">' + (effChrome === "minimal" ? "展开完整顶栏" : "切换极简视图容器模式") + '</div></div></button>');
      moreItems.push('<button class="pop-item" data-more-act="chrome-none" type="button"><div class="pop-item-main"><div class="pop-item-title">隐藏顶栏（纯净视口）</div></div></button>');
      moreItems.push('<button class="pop-item" data-more-act="keys" type="button"><span>快捷键</span><kbd class="kbd">?</kbd></button>');
      if (!state.reading && typeof GlossOnboarding !== "undefined") moreItems.push('<button class="pop-item" id="btn-start-tour" data-more-act="tour" type="button"><div class="pop-item-main"><div class="pop-item-title">3 步快速引导</div></div></button>');
      if (typeof GlossDataAdapter === "undefined" || GlossDataAdapter.isInline()) {
        moreItems.push('<div class="pop-divider"></div><button class="pop-item" data-more-act="open-webapp" type="button"><div class="pop-item-main"><div class="pop-item-title">在 Web 工作台打开（本地算力 · 零上传）</div><div class="pop-item-sub">解锁多图联动、大表宽屏与本地目录直读写</div></div></button>');
      }
      moreMenu.innerHTML = moreItems.join("");
      moreMenu.querySelectorAll("[data-more-act]").forEach(function (b) {
        b.addEventListener("click", function () {
          var act = b.getAttribute("data-more-act");
          closeAllMenus();
          if (act === "cmd") openCmdPalette();
          else if (act === "ui-mode") { var u = document.getElementById("btn-ui-mode"); if (u) u.click(); }
          else if (act === "focus") { var f = document.getElementById("btn-focus-fullscreen"); if (f) f.click(); }
          else if (act === "export") openExportModal();
          else if (act === "theme") { var th = document.getElementById("btn-theme"); if (th) th.click(); }
          else if (act === "chrome-toggle") { applyChromeMode(resolveEffectiveChromeMode() === "minimal" ? "full" : "minimal"); renderTopbar(); }
          else if (act === "chrome-none") { applyChromeMode("none"); renderTopbar(); }
          else if (act === "keys") openShortcutsModal();
          else if (act === "tour" && typeof GlossOnboarding !== "undefined") GlossOnboarding.startTour();
          else if (act === "open-webapp") {
            window.open("https://yulab-smu.github.io/gloss-tools/app/", "_blank", "noopener");
            showToast("已打开零上传 Web 工作台，直接将当前 .gloss.html 或课题文件夹拖入即可");
          }
        });
      });
    }
    var isWb = state.activeSurface === "workbench";
    if (modeBtn) modeBtn.style.display = isWb ? "inline-flex" : "none";

    if (dockBtn) dockBtn.style.display = isWb ? "inline-flex" : "none";
    renderOfflineReviewBar();
  }

  // File navigation follows the visible figure pane. A hidden workbench must not eat navigation.
  function navigateToFigure(fid) {
    if (state.activeSurface === "workspace" && typeof workspaceNavigateFigure === "function") {
      workspaceNavigateFigure(fid);
      return;
    }
    if (state.activeSurface !== "workbench") {
      state.activeSurface = "workbench";
      state._surfaceUserSet = true;
    }
    setActiveFigure(fid, false);
  }

  function renderOfflineReviewBar() {
    var bar = document.getElementById("offline-review-bar");
    var txt = document.getElementById("orb-text");
    if (!bar || !txt) return;
    var openList = getOpenCommentsSummary();
    var show = !state.liveServer && (state.hasUnsavedOfflineComments || openList.length > 0);
    bar.style.display = show ? "flex" : "none";
    if (!show) return;
    var totalC = 0;
    state.figureOrder.forEach(function (fid) { totalC += getCommentsForCrystal(state.crystals[fid]).length; });
    var nShow = openList.length || totalC;
    txt.textContent = state.hasUnsavedOfflineComments
      ? ("批注暂存本机 · " + nShow + " 条，请导出回执")
      : ("待处理批注 · " + nShow + " 条");
    var bCopy = document.getElementById("btn-orb-copy");
    var bExp = document.getElementById("btn-orb-export");
    var bDock = document.getElementById("btn-orb-open-dock");
    if (bCopy && !bCopy._wired) { bCopy._wired = true; bCopy.addEventListener("click", function () { GlossMotion.withButtonLoading(bCopy, copyReviewMarkdown); }); }
    if (bExp && !bExp._wired) { bExp._wired = true; bExp.addEventListener("click", function () { GlossMotion.withButtonLoading(bExp, downloadReviewReceiptJson); }); }
    if (bDock && !bDock._wired) {
      bDock._wired = true;
      bDock.addEventListener("click", function () {
        if (state.reading) return GlossReader.workbench("comments");
        state.dockOpen = true;
        state.dockTab = "comments";
        if (typeof setActiveSurface === "function") setActiveSurface("workbench");
        else renderAll();
      });
    }
  }

  function renderAll() {
    renderTopbar();
    if (typeof GlossAnswers !== "undefined") GlossAnswers.mount();
    if (typeof GlossLiveAnswers !== "undefined") GlossLiveAnswers.mount();
    if (typeof GlossUnitCanvas !== "undefined") GlossUnitCanvas.mount();
    if (typeof renderActiveSurface === "function") {
      renderActiveSurface();
    } else {
      var wbShell = document.getElementById("container-shell");
      if (wbShell) wbShell.style.display = "flex";
      document.body.setAttribute("data-surface", "workbench");
    }
    if (state.activeSurface === "workbench" || typeof renderActiveSurface !== "function") {
      renderStage();
      renderDrawerSlot();
      renderOverlaySlot();
      renderDock();
    }
  }

  function closeAllMenus() {
    document.querySelectorAll(".popover-menu.open").forEach(function (m) { m.classList.remove("open"); });
    document.querySelectorAll(".topbar button.open").forEach(function (b) {
      b.classList.remove("open");
      b.setAttribute("aria-expanded", "false");
    });
  }

  /* ===== UNIVERSAL ⌘K COMMAND, ENTITY, VIEW & ARTIFACT PALETTE ===== */
  var _cmdItems = [], _cmdIdx = 0, _cmdFocus;

  function renderCmdPalette() {
    var inp = document.getElementById("cmd-input");
    var host = document.getElementById("cmd-results");
    if (!inp || !host) return;
    var q = (inp.value || "").trim().toLowerCase();
    var groups = [];

    // 1. Entities across space
    var seenE = Object.create(null), entHits = [];
    state.figureOrder.forEach(function (fid) {
      var c = state.crystals[fid];
      Object.keys(c.entityToMarks).forEach(function (ent) {
        if (q && ent.toLowerCase().indexOf(q) < 0) return;
        if (entHits.length >= 80 && !seenE[ent]) return;
        if (!seenE[ent]) { seenE[ent] = { ent: ent, figs: [] }; entHits.push(seenE[ent]); }
        if (seenE[ent].figs.indexOf(fid) < 0) seenE[ent].figs.push(fid);
      });
    });
    if (entHits.length) {
      groups.push({
        label: "实体寻址",
        items: entHits.slice(0, 8).map(function (x) {
          return {
            title: x.ent,
            meta: x.figs.length + " 图",
            run: function () {
              if (x.figs.indexOf(state.activeFigId) < 0) setActiveFigure(x.figs[0], false);
              if (state.reading) return GlossReader.pick(getActiveCrystal(),x.ent);
              setSelection([x.ent], { openInspect: true });
              openSelectionInspector();
            },
          };
        }),
      });
    }

    // 2. Persisted Artifacts
    var artHits = getAllVisibleArtifacts().filter(function (a) {
      return !q || (a.title + " " + a.artifact_id + " " + a.kind).toLowerCase().indexOf(q) >= 0;
    });
    if (artHits.length) {
      groups.push({
        label: "交互工具与附件",
        items: artHits.slice(0, 8).map(function (a) {
          return {
            title: a.title || a.artifact_id,
            meta: a.kind + " · " + a.slot,
            run: function () {
              delete state.disabledArtifactIds[a.artifact_id];
              if (a.slot === "drawer") { state.activeDrawerArtifactId = a.artifact_id; state.drawerOpen = true; }
              else if (a.slot === "dock") { state.activeDockArtifactId = a.artifact_id; state.dockOpen = true; state.dockTab = "artifacts"; }
              renderAll();
            },
          };
        }),
      });
    }

    // 3. Contract-signed Views (.gloss.view) on active figure
    var actCrys = getActiveCrystal();
    if (actCrys && actCrys.views) {
      var viewEntries = [{ id: "__original__", title: "原图 (original)" }].concat(
        Object.keys(actCrys.views).map(function (vid) { return { id: vid, title: humanizeViewName(vid) + " (" + vid + ")" }; })
      ).filter(function (v) { return !q || (v.id + " " + v.title + " view 版本").toLowerCase().indexOf(q) >= 0; });
      if (viewEntries.length > 1 || (q && viewEntries.length)) {
        groups.push({
          label: "排版与配色版本",
          items: viewEntries.slice(0, 6).map(function (v) {
            return {
              title: v.title,
              meta: actCrys.editDoc.activeViewId === v.id ? "当前激活" : "切换视图",
              run: function () { actCrys.editDoc.activeViewId = v.id; scheduleSaveCanvasEdits(actCrys); renderAll(); },
            };
          }),
        });
      }
    }

    // 4. Figures in space
    var figHits = state.figureOrder.filter(function (fid) {
      var c = state.crystals[fid];
      return !q || (fid + " " + getLiveDisplayName(c)).toLowerCase().indexOf(q) >= 0;
    });
    if (figHits.length) {
      groups.push({
        label: "课题图表",
        items: figHits.slice(0, 8).map(function (fid) {
          var c = state.crystals[fid];
          return { title: getLiveDisplayName(c), meta: fid, run: function () { navigateToFigure(fid); } };
        }),
      });
    }

    // 5. Quick Canvas Commands
    var cmds = [
      { title: "打开图表文件或批注", kw: "import file 导入 html zip", meta: "文件", run: function () { document.getElementById("inp-review-import").click(); } },
      { title: "打开数据表", kw: "table 数据 原始表", meta: "D", run: function () { toggleStageTable(true); } },
      { title: state.uiMode === "edit" ? "结束编辑" : "编辑排版与标注", kw: "edit style 颜色 字体 样式", meta: "编辑", run: function () { document.getElementById("btn-ui-mode").click(); } },
      { title: "切换到自由分屏画布（自定义布局语法）", kw: "workspace split tabs layout 自由画布 分屏 布局语法", meta: "Workspace", run: function () { if (typeof setActiveSurface === "function") setActiveSurface("workspace"); } },
      { title: "一键智能避让防重叠", kw: "deoverlap layout 避让 防重叠 排版", meta: "矢量排版", run: function () { var c = getActiveCrystal(); var svg = c ? _svgMountCache[c.figure_id] : null; if (c && svg) autoDeoverlapEditableLabels(c, svg); } },
      { title: "复制 300 DPI 高清图到剪贴板", kw: "copy png clipboard 复制 高清图", meta: "PNG", run: copyActivePngToClipboard },
      { title: "导出纯净出版级矢量 SVG", kw: "export svg download 导出 矢量", meta: ".svg", run: downloadActiveSvg },
      { title: "导出离线交互图 (.gloss.html)", kw: "export html living 离线 交互图", meta: ".gloss.html", run: downloadLivingHtml },
      { title: state.theme === "dark" ? "切换至浅色画布主题" : "切换至深色画布主题", kw: "theme dark light 主题 深色 浅色", meta: "Theme", run: function () { var b = document.getElementById("btn-theme"); if (b) b.click(); } },
      { title: "适应视口 (100%)", kw: "zoom fit reset 缩放 复位", meta: "0", run: function () { state.panX = 0; state.panY = 0; setZoom(1.0); } },
      { title: "查看画布快捷键速查", kw: "shortcuts help keys 快捷键 帮助 ?", meta: "?", run: openShortcutsModal },
    ].filter(function (c) {
      if (c.meta === "Workspace" && !GlossPluginHost.surfaces.workspace) return false;
      if (c.meta === "D" && !(actCrys && actCrys.primaryTableId)) return false;
      if (state.activeSurface !== "workbench" && ["D","编辑","矢量排版","0"].indexOf(c.meta) >= 0) return false;
      return !q || (c.title + " " + c.kw).toLowerCase().indexOf(q) >= 0;
    });
    if (cmds.length) {
      if (q) groups.push({ label: "画布操作", items: cmds });
      else groups.unshift({ label: "常用操作", items: cmds });
    }

    _cmdItems = [];
    var html = "";
    groups.forEach(function (g) {
      html += '<div class="cmd-group-lbl">' + escHtml(g.label) + "</div>";
      g.items.forEach(function (it) {
        var idx = _cmdItems.length;
        _cmdItems.push(it);
        html += '<button class="cmd-item' + (idx === _cmdIdx ? " selected" : "") + '" data-cmd-idx="' + idx + '" type="button"><span>' + escHtml(it.title) + '</span><span class="mono" style="font-size:11px;color:var(--text-muted);">' + escHtml(it.meta || "") + "</span></button>";
      });
    });
    host.innerHTML = html || '<div class="muted-empty">无匹配项</div>';
    host.querySelectorAll("[data-cmd-idx]").forEach(function (b) {
      b.addEventListener("click", function () {
        var chosen = _cmdItems[Number(b.getAttribute("data-cmd-idx"))];
        closeCmdPalette();
        if (chosen && chosen.run) chosen.run();
      });
    });
  }

  function openCmdPalette() {
    var bd = document.getElementById("cmd-backdrop");
    var inp = document.getElementById("cmd-input");
    if (!bd || !inp) return;
    _cmdFocus = document.activeElement;
    _cmdIdx = 0;
    inp.value = "";
    bd.style.display = "flex";
    renderCmdPalette();
    inp.focus();
  }

  function closeCmdPalette() {
    var bd = document.getElementById("cmd-backdrop");
    if (bd) bd.style.display = "none";
    if (_cmdFocus && _cmdFocus.isConnected) _cmdFocus.focus();
  }

  /* ===== EXPORTS (SVG / 300 DPI PNG / LIVING .gloss.html) ===== */
  function triggerDownload(blob, filename) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  }

  function getCleanActiveSvgString() {
    var crys = getActiveCrystal();
    if (!crys) return "";
    var svg = _svgMountCache[crys.figure_id];
    var clone = null;
    if (svg && !svg.__glossDense) {
      clone = svg.cloneNode(true);
    } else {
      // For dense Canvas2D-accelerated figures (or unmounted surfaces), rebuild cleanly from canonical full-vector SVG + user editDoc!
      var rawMarkup = getActiveSvgMarkup(crys);
      if (!rawMarkup) return "";
      var tmpHost = document.createElement("div");
      tmpHost.innerHTML = rawMarkup;
      clone = tmpHost.querySelector("svg");
      if (!clone) return rawMarkup;
      prepareSafeSvgViewport(crys, clone);
      applyEditDocToSvg(crys, clone);
    }
    ["#gloss-ui-overlay", "#gloss-comments-overlay", "#gloss-snap-guides", "#gloss-grammar-overlay", "#gloss-grammar-hover-layer", "#gloss-coach-beacon", "#gloss-studio-handles", "#gloss-studio-draw-preview"].forEach(function (sel) {
      var n = clone.querySelector(sel);
      if (n) n.remove();
    });
    // Strip temporary selection underline / dashed line on user callouts when exporting while one is selected
    clone.querySelectorAll("#gloss-user-callouts line").forEach(function (ln) {
      ln.removeAttribute("stroke-dasharray");
      ln.setAttribute("stroke-width", "0.95");
    });
    clone.querySelectorAll("#gloss-user-callouts circle").forEach(function (ci) { ci.setAttribute("r", "2.2"); });
    clone.querySelectorAll("#gloss-user-callouts text").forEach(function (tx) {
      tx.removeAttribute("text-decoration");
      tx.setAttribute("font-weight", "600");
    });
    // Strip temporary hover/selection dimming & rings while preserving every user vector edit (font, color, hide, offset, leader, callout)
    clone.querySelectorAll("[data-gloss-el]").forEach(function (node) {
      var eid = node.getAttribute("data-gloss-el");
      var em = crys.elMeta[eid];
      if (node.getAttribute("data-hl-stroked")) {
        node.style.stroke = node.getAttribute("data-orig-stroke") || "";
        node.style.strokeWidth = node.getAttribute("data-orig-sw") || "";
        node.style.filter = "";
        node.removeAttribute("data-hl-stroked");
      }
      if (node.style.opacity) node.style.opacity = "";
      if (em && em.tag === "text" && !isWhiteHaloText(node)) {
        var uSty = (crys.editDoc && crys.editDoc.textStyles && crys.editDoc.textStyles[eid]) || null;
        var rSty = (crys.editDoc && crys.editDoc.globalTypography && crys.editDoc.globalTypography.roleStyles && crys.editDoc.globalTypography.roleStyles[em.semantic_role]) || null;
        node.style.fontWeight = (uSty && uSty.fontWeight) || (rSty && rSty.fontWeight) || (node.getAttribute("data-orig-fw") || "");
        node.style.fill = (uSty && uSty.fill) || (rSty && rSty.fill) || (node.getAttribute("data-orig-fill") || "");
      }
    });
    if (typeof GlossEditorStudio !== "undefined" && GlossEditorStudio.applyToSvg) {
      clone.querySelectorAll("[data-leader-hit]").forEach(function (n) { n.remove(); });
      GlossEditorStudio.applyToSvg(crys, clone, { preserveLeaders: true });
      // CSSOM serializes the compiler's hex paints as rgb(). Keep SVG
      // exports and the verifier in the same color notation. Restrict this
      // to opaque integer paint values so gradients and alpha stay intact.
      clone.querySelectorAll('[style*="rgb("]').forEach(function (node) {
        var style = node.getAttribute("style");
        var normalized = style.replace(/((?:^|;)\s*(?:fill|stroke)\s*:\s*)(rgb\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\))/gi,
          function (_, prefix, paint) { return prefix + GlossEditorStudio.normalizeHex(paint); });
        if (normalized !== style) node.setAttribute("style", normalized);
      });
      ["#gloss-studio-handles", "#gloss-studio-draw-preview"].forEach(function (sel) {
        var hn = clone.querySelector(sel);
        if (hn) hn.remove();
      });
    }
    var vbParts = String(clone.getAttribute("viewBox") || "").trim().split(/\s+/).map(Number);
    var outW = (vbParts.length === 4 && isFinite(vbParts[2]) && vbParts[2] > 0) ? vbParts[2] : crys.widthPt;
    var outH = (vbParts.length === 4 && isFinite(vbParts[3]) && vbParts[3] > 0) ? vbParts[3] : crys.heightPt;
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("xmlns:xlink", "http://www.w3.org/1999/xlink");
    var phys = crys.editDoc && crys.editDoc.physicalSize;
    if (phys && phys.width_mm > 10) {
      var pWmm = Number(phys.width_mm);
      var pHmm = Number(phys.height_mm || (pWmm * outH / Math.max(1, outW)));
      clone.setAttribute("width", pWmm.toFixed(2) + "mm");
      clone.setAttribute("height", pHmm.toFixed(2) + "mm");
    } else {
      clone.setAttribute("width", outW.toFixed(2) + "pt");
      clone.setAttribute("height", outH.toFixed(2) + "pt");
    }
    return new XMLSerializer().serializeToString(clone);
  }

  function downloadActiveSvg() {
    var crys = getActiveCrystal();
    if (!crys) return;
    triggerDownload(new Blob([getCleanActiveSvgString()], { type: "image/svg+xml;charset=utf-8" }), crys.figure_id + ".svg");
    showToast("已导出无失真出版级矢量 SVG");
  }

  function renderActivePngBlob(cb) {
    var crys = getActiveCrystal();
    if (!crys) return;
    var svgStr = getCleanActiveSvgString();
    var svg = _svgMountCache[crys.figure_id];
    var vbParts = svg ? String(svg.getAttribute("viewBox") || "").trim().split(/\s+/).map(Number) : [];
    var outW = (vbParts.length === 4 && isFinite(vbParts[2]) && vbParts[2] > 0) ? vbParts[2] : crys.widthPt;
    var outH = (vbParts.length === 4 && isFinite(vbParts[3]) && vbParts[3] > 0) ? vbParts[3] : crys.heightPt;
    var scale = 300 / 72;
    var w = Math.round(outW * scale), h = Math.round(outH * scale);
    var img = new Image();
    var url = URL.createObjectURL(new Blob([svgStr], { type: "image/svg+xml;charset=utf-8" }));
    img.onload = function () {
      var cv = document.createElement("canvas");
      cv.width = w; cv.height = h;
      var ctx = cv.getContext("2d");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(img, 0, 0, w, h);
      URL.revokeObjectURL(url);
      cv.toBlob(function (blob) { if (cb) cb(blob, crys); }, "image/png");
    };
    img.onerror = function () { URL.revokeObjectURL(url); showToast("位图渲染失败，请改用矢量 SVG 导出"); };
    img.src = url;
  }

  function downloadActivePng() {
    renderActivePngBlob(function (blob, crys) {
      if (blob) triggerDownload(blob, crys.figure_id + "_300dpi.png");
      showToast("已导出 300 DPI PNG");
    });
  }

  function copyActivePngToClipboard() {
    if (!(navigator.clipboard && navigator.clipboard.write && typeof ClipboardItem !== "undefined")) {
      showToast("当前浏览器不支持直接写入图像剪贴板，已改为您下载 300 DPI PNG");
      downloadActivePng();
      return;
    }
    renderActivePngBlob(function (blob) {
      if (!blob) return;
      navigator.clipboard.write([new ClipboardItem({ "image/png": blob })])
        .then(function () { showToast("已复制 300 DPI 高清图到剪贴板，可直接粘贴至 PPT / Word / 飞书"); })
        .catch(function () { showToast("剪贴板授权受限，请改用「下载 300 DPI 高清位图」"); });
    });
  }

  var _pristineDocClone = null;

  function _capturePristineTemplate() {
    if (_pristineDocClone) return;
    try {
      var cl = document.documentElement.cloneNode(true);
      delete cl.dataset.startFigure;
      delete cl.dataset.startMembers;
      delete cl.dataset.startSurface;
      delete cl.dataset.startPanel;
      var pNode = cl.querySelector("#gloss-crystal-payload");
      if (pNode) {
        pNode.setAttribute("type", "application/gloss+json");
        pNode.textContent = "";
      }
      cl.querySelectorAll('script[type="application/x-gloss-gzip"]').forEach(function (sn) { sn.remove(); });
      _pristineDocClone = cl;
    } catch (e) {}
  }

  function _sanitizeCsvTextColumns(csvText, allowedCols) {
    if (!csvText || !allowedCols || !allowedCols.length) return "";
    var lines = csvText.split(/\r?\n/);
    if (!lines.length) return "";
    function splitCsvRow(line) {
      var out = [], cur = "", inQ = false;
      for (var i = 0; i < line.length; i++) {
        var ch = line[i];
        if (ch === '"') {
          if (inQ && line[i + 1] === '"') { cur += '"'; i++; } else { inQ = !inQ; }
        } else if (ch === "," && !inQ) {
          out.push(cur); cur = "";
        } else {
          cur += ch;
        }
      }
      out.push(cur);
      return out;
    }
    function escCsv(v) {
      var s = v == null ? "" : String(v);
      return /[",\n\r]/.test(s) ? ('"' + s.replace(/"/g, '""') + '"') : s;
    }
    var hdr = splitCsvRow(lines[0]);
    var allowSet = {};
    allowedCols.forEach(function (c) { allowSet[c] = true; });
    var keepIdx = [], keepHdr = [];
    hdr.forEach(function (col, idx) {
      if (allowSet[col]) { keepIdx.push(idx); keepHdr.push(col); }
    });
    var outLines = [keepHdr.map(escCsv).join(",")];
    for (var r = 1; r < lines.length; r++) {
      if (!lines[r]) continue;
      var cells = splitCsvRow(lines[r]);
      outLines.push(keepIdx.map(function (ci) { return escCsv(ci < cells.length ? cells[ci] : ""); }).join(","));
    }
    return outLines.join("\n") + "\n";
  }

  function _defaultAllowedColsForCrystal(crys, tid) {
    var allow = { _row_id: 1, _raw_row_id: 1, _group_key: 1, PANEL: 1, group: 1, x: 1, y: 1, xmin: 1, xmax: 1, ymin: 1, ymax: 1, colour: 1, fill: 1, shape: 1, size: 1, alpha: 1, label: 1 };
    var am = (crys && crys.assetMap) || {};
    ((am.ir && am.ir.layers) || []).forEach(function (lyr) {
      if (lyr.raw_table === tid || lyr.built_table === tid) {
        var aes = lyr.aes || {};
        Object.keys(aes).forEach(function (k) { if (typeof aes[k] === "string" && aes[k].trim()) allow[aes[k].trim()] = 1; });
      }
    });
    (am.entities || []).forEach(function (ent) {
      (ent.bindings || []).forEach(function (b) { if (b.table_id === tid && b.column) allow[String(b.column)] = 1; });
    });
    return Object.keys(allow);
  }

  function buildShareEnvelope(mode, opts) {
    opts = opts || {};
    var crys = getActiveCrystal();
    if (!crys || !state.envelope) return null;
    syncEnvelopeFromState();
    var targetMode = mode || state.shareMode || "archive";
    // Monotonic sharing guard: never upgrade a derived review/public package to archive!
    if (state.shareMode === "public" && targetMode !== "public") {
      return { error: "当前打开的是公开展示包 (Public)，无法提升导出为审阅包或完整归档。" };
    }
    if (state.derivedPackage && targetMode === "archive") {
      return { error: "当前打开的是派生审阅包 (Review)，不包含完整源文件，无法导出为完整归档 (Archive)。" };
    }
    var fid = crys.figure_id;
    var singleFigure = opts.singleFigure !== undefined ? Boolean(opts.singleFigure) : (targetMode !== "archive");
    var rawPcs = (state.envelope.project_crystals && state.envelope.project_crystals[fid]) || {};
    var singleEntry = rawPcs.$ref_primary ? state.envelope : rawPcs;
    var srcFiles = singleEntry.bundle_files || state.envelope.bundle_files || {};

    if (targetMode === "archive") {
      if (!singleFigure) {
        var archEnv = cloneJson(state.envelope);
        archEnv.share_mode = "archive";
        archEnv.derived_package = false;
        archEnv.exported_at = new Date().toISOString().replace(/\.\d+Z$/, "Z");
        return archEnv;
      }
      var singleArch = {
        format: "gloss-living-crystal",
        share_mode: "archive",
        derived_package: false,
        exported_at: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
        primary_figure_id: fid,
        capture_id: crys.capture_id,
        schema_version: crys.schema_version,
        bundle_files: cloneJson(srcFiles),
        views: cloneJson(singleEntry.views || {}),
        artifacts: cloneJson(singleEntry.artifacts || { items: [], contents: {} }),
        project_artifacts: { format: "gloss-object-artifacts", version: "1.0.0", count: 0, items: [], contents: {} },
        workspace: cloneJson(crys.workspace || {}),
        drop_xray: cloneJson(crys.dropXray || null),
        capabilities: cloneJson(singleEntry.capabilities || state.envelope.capabilities || null),
        perceptual_audit: cloneJson(singleEntry.perceptual_audit || state.envelope.perceptual_audit || null),
        audit_summary: cloneJson(crys.auditSummary || {}),
        project_slice: { trajectories: {}, lineage_edges: [], figures: [] },
        project_crystals: {},
        semantic_graph: null,
      };
      singleArch.project_crystals[fid] = { $ref_primary: true, figure_id: fid, title: crys.displayName };
      return singleArch;
    }

    if (targetMode === "public") {
      var pubFiles = {};
      if (srcFiles["asset-map.json"] && srcFiles["asset-map.json"].text) {
        try {
          var amPub = JSON.parse(srcFiles["asset-map.json"].text);
          delete amPub.sources;
          amPub.entities = [];
          amPub.tables = [];
          if (amPub.ir) { delete amPub.ir.data_funnel; delete amPub.ir.entity_bridges; }
          pubFiles["asset-map.json"] = { text: JSON.stringify(amPub) };
        } catch (e) {}
      }
      if (srcFiles["scene/scene.svg"]) pubFiles["scene/scene.svg"] = cloneJson(srcFiles["scene/scene.svg"]);
      if (srcFiles["scene/texts.json"]) pubFiles["scene/texts.json"] = cloneJson(srcFiles["scene/texts.json"]);
      pubFiles["omitted.json"] = { text: JSON.stringify({ omitted: [{ kind: "derived_redaction", id: "public_share_policy" }] }) };
      var pubEnv = {
        format: "gloss-derived-public",
        share_mode: "public",
        derived_package: true,
        derived_manifest: {
          source_capture_id: crys.capture_id,
          share_mode: "public",
          can_reaudit_as_full_bundle: false,
          omitted_categories: ["sources", "tables", "manifest_sha256", "elements", "workspace", "artifacts", "sibling_figures"],
          unverifiable_checks: ["manifest_integrity", "raw_data_claims", "row_level_inspection"],
        },
        exported_at: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
        primary_figure_id: fid,
        capture_id: crys.capture_id,
        schema_version: crys.schema_version,
        bundle_files: pubFiles,
        views: {},
        artifacts: { format: "gloss-object-artifacts", version: "1.0.0", count: 0, items: [], contents: {} },
        project_artifacts: { format: "gloss-object-artifacts", version: "1.0.0", count: 0, items: [], contents: {} },
        workspace: { active_focus_id: null, focus: [], evidence: [], hypotheses: [], decisions: [], accretions: { facets: [], entity_dossiers: {}, timeline: [] }, ai_ui: { layout: {}, controls: [], views: [] }, workbench_live: { seq: 0, agent_feed: [] }, agent_inbox: [], comments: [], canvas_edits: null },
        drop_xray: null,
        audit_summary: { ok: (crys.auditSummary || {}).ok, gate_status: (crys.auditSummary || {}).gate_status || null, files_only: (crys.auditSummary || {}).files_only, checks: (crys.auditSummary || {}).checks || {}, claim_results: [], findings: [] },
        project_slice: { trajectories: {}, lineage_edges: [], figures: [] },
        project_crystals: {},
        semantic_graph: null,
      };
      if (crys.example) pubEnv.example = true;
      pubEnv.project_crystals[fid] = { $ref_primary: true, figure_id: fid, title: crys.displayName };
      return pubEnv;
    }

    // Default external derived mode: "review" (allowlist-from-empty!)
    var revFiles = {};
    if (srcFiles["asset-map.json"] && srcFiles["asset-map.json"].text) {
      try {
        var amRev = JSON.parse(srcFiles["asset-map.json"].text);
        delete amRev.sources;
        revFiles["asset-map.json"] = { text: JSON.stringify(amRev) };
      } catch (e) {}
    }
    ["scene/scene.svg", "scene/leaves.json", "scene/elements.json", "scene/texts.json"].forEach(function (rel) {
      if (srcFiles[rel]) revFiles[rel] = cloneJson(srcFiles[rel]);
    });
    Object.keys(srcFiles).forEach(function (rel) {
      if (rel.indexOf("scene/polygons/") === 0) revFiles[rel] = cloneJson(srcFiles[rel]);
      if (rel.indexOf("tables/") === 0 && /\.csv$/i.test(rel)) {
        var tid = rel.slice("tables/".length, -4);
        var allowCols = _defaultAllowedColsForCrystal(crys, tid);
        var rawTxt = (srcFiles[rel] && srcFiles[rel].text) || (srcFiles[rel] && srcFiles[rel].preview_text) || "";
        if (rawTxt) revFiles[rel] = { text: _sanitizeCsvTextColumns(rawTxt, allowCols) };
      }
      if (rel.indexOf("tables/groups_") === 0) revFiles[rel] = cloneJson(srcFiles[rel]);
    });
    revFiles["omitted.json"] = { text: JSON.stringify({ omitted: [{ kind: "derived_redaction", id: "review_share_policy" }] }) };

    var incComments = opts.includeComments !== false ? cloneJson(getCommentsForCrystal(crys)) : [];
    var incEvidence = opts.includeEvidence ? cloneJson((crys.workspace && crys.workspace.evidence) || []) : [];
    var revEnv = {
      format: "gloss-derived-review",
      share_mode: "review",
      derived_package: true,
      derived_manifest: {
        source_capture_id: crys.capture_id,
        share_mode: "review",
        can_reaudit_as_full_bundle: false,
        omitted_categories: ["sources", "manifest_sha256", "raw_unmapped_columns", "agent_inbox", "private_workspace", "executable_artifacts", "sibling_figures"],
        unverifiable_checks: ["manifest_integrity", "source_script_reproducibility", "unmapped_column_claims"],
      },
      exported_at: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
      primary_figure_id: fid,
      capture_id: crys.capture_id,
      schema_version: crys.schema_version,
      bundle_files: revFiles,
      views: cloneJson(singleEntry.views || {}),
      artifacts: { format: "gloss-object-artifacts", version: "1.0.0", count: 0, items: [], contents: {} },
      project_artifacts: { format: "gloss-object-artifacts", version: "1.0.0", count: 0, items: [], contents: {} },
      workspace: {
        active_focus_id: null,
        focus: [],
        evidence: incEvidence,
        hypotheses: [],
        decisions: [],
        accretions: { facets: [], entity_dossiers: {}, timeline: [] },
        ai_ui: { layout: { bottom_dock_open: false }, controls: [], views: [] },
        workbench_live: { seq: 0, last_command: null, agent_feed: [] },
        agent_inbox: [],
        comments: incComments,
        canvas_edits: null,
      },
      drop_xray: cloneJson(crys.dropXray || null),
      audit_summary: cloneJson(crys.auditSummary || {}),
      project_slice: { trajectories: {}, lineage_edges: [], figures: [] },
      project_crystals: {},
      semantic_graph: null,
    };
    if (crys.example) revEnv.example = true;
    revEnv.project_crystals[fid] = { $ref_primary: true, figure_id: fid, title: crys.displayName };
    return revEnv;
  }

  function buildSharePreview(mode, opts) {
    var envObj = buildShareEnvelope(mode, opts);
    if (!envObj) return null;
    if (envObj.error) return envObj;
    var figs = Object.keys(envObj.project_crystals || {});
    var bf = envObj.bundle_files || {};
    var files = Object.keys(bf).sort();
    var colsByTable = {};
    files.forEach(function (rel) {
      if (rel.indexOf("tables/") === 0 && /\.csv$/i.test(rel) && bf[rel] && bf[rel].text) {
        var hdr = (bf[rel].text.split(/\r?\n/)[0] || "").split(",").map(function (s) { return s.replace(/^"|"$/g, ""); });
        colsByTable[rel.slice(7, -4)] = hdr;
      }
    });
    var ws = envObj.workspace || {};
    var estBytes = JSON.stringify(envObj).length;
    return {
      share_mode: envObj.share_mode || "archive",
      derived_package: Boolean(envObj.derived_package),
      included_figures: figs,
      included_files: files,
      included_columns: colsByTable,
      n_comments: (ws.comments || []).length,
      n_evidence: (ws.evidence || []).length,
      n_artifacts: ((envObj.artifacts && envObj.artifacts.items) || []).length,
      omitted_categories: (envObj.derived_manifest && envObj.derived_manifest.omitted_categories) || [],
      estimated_kb: Math.max(1, Math.round(estBytes / 1024)),
    };
  }

  function _encodeEnvelopeHtml(envObj, filename, toastMsg, baseNode, pendingState) {
    var chunks = [];
    if (!envObj.derived_package) {
      // Keep large, deferred tables with their own document, including files
      // opened by drag-and-drop. Never copy chunks from a previous open file.
      function collect(fid, files) {
        Object.keys(files || {}).forEach(function (rel) {
          var file = files[rel];
          if (!file || !file.lazy_chunk || file.text) return;
          if (!file._lazyBase64) throw new Error("缺少完整数据 " + rel);
          chunks.push({ fid: fid, rel: rel, data: file._lazyBase64 });
          delete file._lazyBase64;
        });
      }
      collect(envObj.primary_figure_id, envObj.bundle_files);
      Object.keys(envObj.project_crystals || {}).forEach(function (id) { collect(id, envObj.project_crystals[id].bundle_files); });
    }
    var jsonStr = JSON.stringify(envObj);
    function finishWithTag(tagAttr, payloadStr) {
      // ALWAYS build exported HTML from the pristine pre-hydration template so live expanded DOM NEVER leaks!
      var cloneRoot = baseNode.cloneNode(true);
      var pNode = cloneRoot.querySelector("#gloss-crystal-payload");
      if (pNode) {
        pNode.setAttribute("type", tagAttr);
        pNode.textContent = payloadStr;
      }
      chunks.forEach(function (chunk) {
        var tag = document.createElement("script");
        tag.type = "application/x-gloss-gzip";
        tag.setAttribute("data-file", chunk.rel);
        tag.setAttribute("data-crystal", chunk.fid);
        tag.textContent = chunk.data;
        pNode.before(tag);
      });
      // Strip ALL lazy chunk tags that do not belong to figures present in envObj (and never keep them in derived review/public!)
      var allowedFigs = {};
      Object.keys(envObj.project_crystals || {}).forEach(function (fid) { allowedFigs[fid] = true; });
      if (envObj.primary_figure_id) allowedFigs[envObj.primary_figure_id] = true;
      cloneRoot.querySelectorAll('script[type="application/x-gloss-gzip"]').forEach(function (sn) {
        if (envObj.derived_package) { sn.remove(); return; }
        var cId = sn.getAttribute("data-crystal") || "";
        var rel = sn.getAttribute("data-file") || "";
        if (cId && !allowedFigs[cId]) { sn.remove(); return; }
        var bfTarget = (cId === envObj.primary_figure_id)
          ? envObj.bundle_files
          : (envObj.project_crystals && envObj.project_crystals[cId] && envObj.project_crystals[cId].bundle_files);
        if (!bfTarget || !bfTarget[rel] || bfTarget[rel].text) sn.remove();
      });
      var docHtml = "<!DOCTYPE html>\n" + cloneRoot.outerHTML;
      triggerDownload(new Blob([docHtml], { type: "text/html;charset=utf-8" }), filename);
      if (state === pendingState && envObj.share_mode === "archive") {
        state.hasUnsavedOfflineComments = false;
        renderOfflineReviewBar();
      }
      showToast(toastMsg);
    }
    if (typeof CompressionStream !== "undefined") {
      try {
        var enc = new TextEncoder().encode(jsonStr);
        var cs = new CompressionStream("gzip");
        var writer = cs.writable.getWriter();
        writer.write(enc);
        writer.close();
        new Response(cs.readable).arrayBuffer().then(function (buf) {
          var bytes = new Uint8Array(buf);
          var bin = "";
          for (var i = 0; i < bytes.length; i += 8192) {
            bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 8192));
          }
          finishWithTag("application/gloss+gzip-base64", btoa(bin));
        }).catch(function () {
          finishWithTag("application/gloss+json", jsonStr.replace(/<\/script/gi, "<\\/script"));
        });
        return;
      } catch (e) {}
    }
    finishWithTag("application/gloss+json", jsonStr.replace(/<\/script/gi, "<\\/script"));
  }

  function downloadShareHtml(mode, opts) {
    var crys = getActiveCrystal();
    if (!crys) return;
    if (mode === "public" && !(opts && opts.allowPublic)) { openExportModal(); return; }
    if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.isLocalEngine()) {
      var o = opts || {};
      GlossDataAdapter.downloadVerifiedExport({
        figure_id: crys.figure_id,
        share_mode: mode || "review",
        single_figure: o.singleFigure !== false,
        allow_public: Boolean(o.allowPublic),
        include_comments: Boolean(o.includeComments),
        include_evidence: Boolean(o.includeEvidence),
        full_grid: Boolean(o.fullGrid),
      }).then(function (res) {
        if (!res || !res.ok || !res.blob) {
          showToast((res && (res.summary || res.error)) || "导出失败，请检查审计状态与权限设置");
          return;
        }
        state.hasUnsavedOfflineComments = false;
        triggerDownload(res.blob, res.filename);
        var kb = Math.round((res.bytes || 0) / 1024);
        showToast("已通过本地引擎校验并导出瘦身活图：" + res.filename + "（" + kb + " KB · " + (res.template_profile || "lite") + "）");
      }).catch(function (err) {
        showToast("导出失败：" + String(err));
      });
      return;
    }
    var envObj = buildShareEnvelope(mode, opts);
    if (!envObj) return;
    if (envObj.error) { showToast(envObj.error); return; }
    var m = envObj.share_mode || "archive";
    var suffix = m === "review" ? "_review.gloss.html" : (m === "public" ? "_public.gloss.html" : ".gloss.html");
    var msg = m === "review"
      ? ("已按白名单导出单图审阅派生包 (" + crys.figure_id + suffix + ")")
      : (m === "public"
        ? ("已导出公开展示包 (" + crys.figure_id + suffix + ")")
        : ("已导出内部完整归档包 (" + crys.figure_id + suffix + ")"));
    var pendingState = state;
    var template = typeof standaloneTemplate === "function" && GlossChunkLoader.isWebAppMode()
      ? standaloneTemplate(_pristineDocClone) : Promise.resolve(_pristineDocClone);
    var binaries = m === "archive" && typeof GlossBrowserFS !== "undefined" ? GlossBrowserFS.inlineArchiveBinaries(envObj) : null;
    Promise.all([template, binaries]).then(function (parts) {
      var root = parts[0];
      if (!root) throw new Error("无法加载离线模板");
      _encodeEnvelopeHtml(envObj, crys.figure_id + suffix, msg, root, pendingState);
    }).catch(function (err) { showToast("导出失败 · " + err.message); });
  }

  function downloadLivingHtml() {
    if (state.derivedPackage) {
      downloadShareHtml(state.shareMode, { singleFigure: true, includeComments: true });
      return;
    }
    downloadShareHtml("archive", { singleFigure: false });
  }

  function downloadSingleFigureHtml() {
    downloadShareHtml(state.shareMode === "public" ? "public" : "review", { singleFigure: true, includeComments: true });
  }

  function buildReviewReceiptPayload() {
    var figures = {};
    var figureCaptureIds = {};
    var totalCount = 0;
    state.figureOrder.forEach(function (fid) {
      var c = state.crystals[fid];
      var cmts = getCommentsForCrystal(c);
      if (cmts.length) {
        figureCaptureIds[fid] = (c && c.capture_id) || null;
        figures[fid] = cmts.map(function (cm) {
          var firstMsg = (cm.messages && cm.messages[0]) || {};
          var thr = cm.thread_id || ("THR-" + fid + "-" + (cm.comment_id || cm.number || "1") + "-" + String(firstMsg.author || "u").slice(0, 8));
          return Object.assign({}, cm, {
            source_capture_id: cm.source_capture_id || (c && c.capture_id) || null,
            thread_id: thr,
          });
        });
        totalCount += cmts.length;
      }
    });
    var act = getActiveCrystal();
    return {
      format: "gloss-review-receipt",
      version: "1.1.0",
      exported_at: new Date().toISOString().replace(/\.\d+Z$/, "Z"),
      primary_figure_id: act ? act.figure_id : null,
      source_capture_id: act ? act.capture_id : null,
      figure_capture_ids: figureCaptureIds,
      total_comments: totalCount,
      figures: figures,
    };
  }

  function downloadReviewReceiptJson() {
    var crys = getActiveCrystal();
    if (!crys) return;
    var payload = buildReviewReceiptPayload();
    if (!payload.total_comments) {
      showToast("当前还没有审阅批注可导出");
      return;
    }
    state.hasUnsavedOfflineComments = false;
    var fname = (crys.figure_id || "project") + ".gloss-comments.json";
    triggerDownload(new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" }), fname);
    renderOfflineReviewBar();
    showToast("已导出轻量批注回执 (" + fname + "，共 " + payload.total_comments + " 条，可直接发回作者/AI)");
  }

  function copyReviewMarkdown() {
    var payload = buildReviewReceiptPayload();
    if (!payload.total_comments) {
      showToast("当前还没有审阅批注可复制");
      return;
    }
    var lines = ["# 图表审阅意见清单 (" + payload.total_comments + " 条)\n"];
    Object.keys(payload.figures).forEach(function (fid) {
      var c = state.crystals[fid];
      lines.push("## " + (c ? getLiveDisplayName(c) : fid) + " (`" + fid + "`)");
      payload.figures[fid].forEach(function (cm) {
        var st = cm.status === "resolved" ? "已解决" : "待处理";
        var ents = (cm.anchor && cm.anchor.entities && cm.anchor.entities.length) ? (" [" + cm.anchor.entities.join(", ") + "]") : "";
        var firstMsg = (cm.messages && cm.messages[0] && cm.messages[0].body) || "";
        lines.push("- **#" + cm.number + " (" + st + ")" + ents + "**：" + firstMsg);
      });
      lines.push("");
    });
    var md = lines.join("\n");
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(md).catch(function () {});
    }
    state.hasUnsavedOfflineComments = false;
    showToast("已复制 Markdown 格式审阅意见，可直接粘贴至微信或邮件");
  }

  function mergeReviewReceiptObject(payload) {
    if (!payload || typeof payload !== "object") return 0;
    if (state.liveServer) {
      var impBody = { action: "import", scope: "project", receipt: payload };
      var impReq = (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson)
        ? GlossDataAdapter.apiPostJson("/api/comments", impBody)
        : fetch("/api/comments", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(impBody),
          }).then(function (r) { return r.json(); });
      impReq.then(function (res) {
        showToast("已合并审阅批注回执：新增 " + (res.added_threads || 0) + " 条，更新 " + (res.updated_threads || 0) + " 条");
      }).catch(function () {});
    }
    var byFig = payload.figures || {};
    if (!payload.figures && Array.isArray(payload.items)) {
      var act = getActiveCrystal();
      if (act) byFig[payload.figure_id || act.figure_id] = payload.items;
    }
    var merged = 0;
    Object.keys(byFig).forEach(function (fid) {
      var c = state.crystals[fid] || (state.figureOrder.length === 1 ? getActiveCrystal() : null);
      if (!c) return;
      var cur = getCommentsForCrystal(c);
      var byId = {};
      cur.forEach(function (x) { byId[x.comment_id] = x; });
      (byFig[fid] || []).forEach(function (inc) {
        if (inc.comment_id && byId[inc.comment_id]) {
          byId[inc.comment_id].messages = inc.messages || byId[inc.comment_id].messages;
          byId[inc.comment_id].status = inc.status || byId[inc.comment_id].status;
          merged++;
        } else {
          cur.push(inc);
          merged++;
        }
      });
    });
    syncEnvelopeFromState();
    state.dockTab = "comments";
    renderAll();
    return merged;
  }

  function _decompressGzipBase64Text(b64Text) {
    var trimmed = String(b64Text || "").trim();
    if (!trimmed) return Promise.resolve("");
    if (typeof DecompressionStream === "undefined") {
      return Promise.reject(new Error("Browser lacks DecompressionStream('gzip')"));
    }
    var bin = atob(trimmed.replace(/\s+/g, ""));
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    var ds = new DecompressionStream("gzip");
    var writer = ds.writable.getWriter();
    writer.write(bytes);
    writer.close();
    return new Response(ds.readable).text();
  }

  function _decodePayloadScriptTag(typeAttr, rawText) {
    var trimmed = String(rawText || "").trim();
    if (!trimmed) return Promise.resolve(null);
    var isGz = (typeAttr && typeAttr.toLowerCase().indexOf("gzip") >= 0) || trimmed.charAt(0) !== "{";
    if (!isGz) {
      return Promise.resolve(JSON.parse(trimmed));
    }
    return _decompressGzipBase64Text(trimmed).then(function (jsonTxt) { return JSON.parse(jsonTxt); });
  }

  function _hydrateLazyChunksInEnvelope(envObj, chunkEntries) {
    if (!envObj || !chunkEntries || !chunkEntries.length) return Promise.resolve(envObj);
    var MAX_TABLE_AUTO_BYTES = 6000000;
    var tasks = chunkEntries.map(function (ch) {
      var rel = String(ch.file || "");
      var fid = String(ch.crystal || "");
      if (!rel || !ch.b64) return Promise.resolve();
      var targets = [];
      if (envObj.bundle_files && envObj.bundle_files[rel] && envObj.bundle_files[rel].lazy_chunk &&
          (!fid || fid === envObj.primary_figure_id)) {
        targets.push(envObj.bundle_files);
      }
      if (envObj.project_crystals && envObj.project_crystals[fid] &&
          envObj.project_crystals[fid].bundle_files &&
          envObj.project_crystals[fid].bundle_files[rel] &&
          envObj.project_crystals[fid].bundle_files[rel].lazy_chunk) {
        targets.push(envObj.project_crystals[fid].bundle_files);
      }
      if (!targets.length) return Promise.resolve();
      var estBytes = Number((targets[0][rel] && targets[0][rel].bytes) || 0);
      var isSceneMeta = rel === "scene/elements.json" || rel.indexOf("scene/polygons/") === 0;
      if (!isSceneMeta && estBytes > MAX_TABLE_AUTO_BYTES) {
        if (!/^[A-Za-z0-9+/=\s]+$/.test(ch.b64)) return Promise.reject(new Error("数据块编码异常 " + rel));
        targets.forEach(function (bf) { bf[rel]._lazyBase64 = ch.b64; });
        return Promise.resolve();
      }
      return _decompressGzipBase64Text(ch.b64)
        .then(function (txt) {
          targets.forEach(function (bf) { bf[rel] = { text: txt }; });
        })
        .catch(function () { throw new Error("无法读取数据块 " + rel + "，请重新导出完整文件"); });
    });
    return Promise.all(tasks).then(function () { return envObj; });
  }

  function _collectDomLazyChunks() {
    var out = [];
    document.querySelectorAll('script[type="application/x-gloss-gzip"]').forEach(function (sn) {
      var crystal = sn.getAttribute("data-crystal") || "";
      var file = sn.getAttribute("data-file") || "";
      var b64 = (sn.textContent || "").trim();
      if (file && b64) out.push({ crystal: crystal, file: file, b64: b64 });
    });
    return out;
  }

  function _collectHtmlLazyChunks(htmlText) {
    var out = [];
    var re = /<script([^>]*type=["']application\/x-gloss-gzip["'][^>]*)>([\s\S]*?)<\/script>/gi;
    var m;
    while ((m = re.exec(htmlText)) !== null) {
      var attrs = m[1] || "";
      var mc = attrs.match(/data-crystal=["']([^"']+)["']/i);
      var mf = attrs.match(/data-file=["']([^"']+)["']/i);
      var b64 = (m[2] || "").trim();
      if (mf && b64) out.push({ crystal: mc ? mc[1] : "", file: mf[1], b64: b64 });
    }
    return out;
  }

  // Opening another document starts a new selection, edit history and workspace.
  // Only a live refresh of the same document should carry edits across hydration.
  var initialCanvasState = cloneJson(state);
  function openLocalEnvelope(env, keepFiles) {
    if (!env || !(env.bundle_files || Object.keys(env.project_crystals || {}).length)) throw new Error("未找到图表数据");
    var previous = state;
    state = Object.assign(cloneJson(initialCanvasState), {
      theme: previous.theme, chromeMode: previous.chromeMode, isEmbedded: previous.isEmbedded, viewportTier: previous.viewportTier,
      dockWidth: previous.dockWidth, drawerHeight: previous.drawerHeight, hintBarDismissed: previous.hintBarDismissed,
    });
    try {
      hydrateEnvelope(Object.assign({}, env, { live_server: false }));
      if (env.comparison) state.stageFigIds = state.figureOrder.slice(0, 2);
      if (!getActiveCrystal() || !getActiveCrystal().origSvg) throw new Error("缺少 scene/scene.svg，请选择完整的图表");
    } catch (e) {
      state = previous;
      throw e;
    }
    if (!keepFiles) {
      if (typeof GlossBrowserFS !== "undefined") GlossBrowserFS.unmount();
      GlossDataAdapter.setBrowserFsHandle(window.__GLOSS_LOCAL_ENGINE__ ? { kind: "offline" } : null);
    }
    document.getElementById("rail-filter").value = "";
    document.getElementById("dock-scroll").removeAttribute("data-rendered-tab");
    closeInlineEditor(false);
    setStageTool("select");
    renderAll();
    broadcastRuntimeState();
  }

  function importFailed(err) {
    showToast("打开失败 · " + (err && err.message || err));
  }

  function openDirectoryEnvelope(env) {
    if (!env) return;
    openLocalEnvelope(env, true);
    showToast("已打开 " + state.figureOrder.length + " 张图表" + (GlossBrowserFS.canWrite() ? " · ⌘S 保存至 .gloss.work/" : " · 本地只读"));
  }

  function mountLocalDirectoryViaPicker() {
    GlossBrowserFS.openDirectoryPicker().then(openDirectoryEnvelope).catch(importFailed);
  }

  async function readFigureHtml(file) {
    var txt = await file.text();
    var m = txt.match(/<script([^>]*)id=["']gloss-crystal-payload["']([^>]*)>([\s\S]*?)<\/script>/i);
    if (!m) throw new Error(file.name + " 未包含交互图表数据");
    var decoded = await _decodePayloadScriptTag(m[1] + " " + m[2], m[3]);
    return _hydrateLazyChunksInEnvelope(decoded, _collectHtmlLazyChunks(txt));
  }

  async function readLocalFiles(files) {
    var f = files[0];
    if (!f.webkitRelativePath && files.length > 1 && typeof openComparison === "function") {
      await openComparison(files);
      return;
    }
    if (files.length === 1 && /\.zip$/i.test(f.name)) {
      if (typeof GlossBrowserFS === "undefined") throw new Error("请解压后打开 .gloss 文件夹");
      openLocalEnvelope(await GlossBrowserFS.importZipFile(f), true);
    } else if (files.length === 1 && /\.json$/i.test(f.name)) {
      if (!state.activeFigId) throw new Error("请先打开批注对应的图表");
      var obj = JSON.parse(await f.text());
      if (!(obj && (obj.format === "gloss-review-receipt" || obj.format === "gloss-spatial-comments" || obj.figures || obj.items))) {
        throw new Error("请选择 .gloss-comments.json 批注回执");
      }
      var cnt = mergeReviewReceiptObject(obj);
      showToast(cnt ? "已导入 " + cnt + " 条批注" : "没有与当前图表匹配的新批注");
      return;
    } else if (files.length === 1 && /\.html?$/i.test(f.name)) {
      openLocalEnvelope(await readFigureHtml(f));
    } else if (f.webkitRelativePath && typeof readDirectoryFiles === "function") {
      openDirectoryEnvelope(await readDirectoryFiles(files));
      return;
    } else {
      var bf = {};
      await Promise.all(files.map(async function (file) {
        var rel = (file.webkitRelativePath || file.name).replace(/^[^/]+\//, "");
        bf[rel] = { text: await file.text() };
      }));
      if (!bf["asset-map.json"]) throw new Error("请选择 .gloss 文件夹或 .gloss.html 文件");
      openLocalEnvelope({ format: "gloss-living-crystal", primary_figure_id: (f.webkitRelativePath || "figure").split("/")[0].replace(/\.gloss$/i, ""), bundle_files: bf });
    }
    showToast("已打开 " + f.name);
  }

  function importLocalFiles(fileList) {
    var files = Array.from(fileList || []);
    if (files.length) readLocalFiles(files).catch(importFailed);
  }

  function switchLiveProject(pid) {
    if (!state.liveServer) return;
    var req = (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.apiPostJson)
      ? GlossDataAdapter.apiPostJson("/api/switch-project", { project_id: pid })
      : fetch("/api/switch-project", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ project_id: pid }),
        }).then(function (r) { return r.json(); });
    req.then(function (env) {
      state.activeFigId = null;
      state.stageFigIds = [];
      state.crystals = {};
      hydrateEnvelope(env);
      renderAll();
      connectLiveSse();
      showToast("已切换对象空间：" + pid);
    }).catch(function () {});
  }

  function applyLiveDeltaEvent(delta) {
    if (!state.liveServer || !delta || typeof GlossDataAdapter === "undefined") return;
    if (delta.ws_id && delta.ws_id !== state.wsId) return;
    if (typeof GlossUnitCanvas !== "undefined" && GlossUnitCanvas.active()) {
      GlossUnitCanvas.refresh();
      if (delta.project_changed && delta.domains?.every(function (d) { return d === "artifacts"; })) return;
    }
    if (delta.project_changed) {
      var prevFig = state.activeFigId;
      GlossDataAdapter.bootstrap({ figId: prevFig || "" })
        .then(function (envObj) {
          if (!state.liveServer || (delta.ws_id && delta.ws_id !== state.wsId)) return;
          hydrateEnvelope(envObj);
          renderAll();
          broadcastRuntimeState();
          if (delta.figures_added && delta.figures_added.length) {
            showToast("检测到新图表加入工作区：" + delta.figures_added.join(", "));
          } else if (!state.reading && Date.now() > (state._suppressSseToastUntil || 0)) {
            showToast("对象空间已增量同步");
          }
        })
        .catch(function () {});
      return;
    }
    var figs = delta.changed_figures || [];
    var doms = delta.domains || [];
    // Skip self-triggered canvas_edits SSE echo so active Studio drags/clicks are never interrupted
    if (doms.length === 1 && doms[0] === "canvas_edits" && Date.now() < (state._suppressSseToastUntil || 0)) {
      return;
    }
    var needsScene = doms.indexOf("views") >= 0 || doms.indexOf("bundle") >= 0;
    var ledgerOnly = doms.length && doms.every(function (d) { return d === "workspace" || d === "comments"; });
    var tasks = figs.map(function (fid) {
      if (!state.crystals[fid]) return Promise.resolve(false);
      if (needsScene) return GlossDataAdapter.reloadFigureScene(fid);
      return GlossDataAdapter.refreshFigureWorkspace(fid, {keepLocalEdits:!doms.includes("canvas_edits")});
    });
    Promise.all(tasks).then(function (results) {
      if (!state.liveServer || (delta.ws_id && delta.ws_id !== state.wsId)) return;
      if (results.some(Boolean)) {
        // A ledger update is not a navigation. Leave the inspector, drafts and split panes mounted.
        if (ledgerOnly && typeof GlossLiveAnswers !== "undefined" && (GlossLiveAnswers.hasTasks() ||
            (typeof GlossUnitCanvas !== "undefined" && GlossUnitCanvas.active()) ||
            document.activeElement?.matches("input,textarea,[contenteditable=true]"))) {
          if (state.activeSurface === "workspace") refreshWorkspaceLedgerPanes(doms);
          if (state.activeSurface === "workbench" && ["comments","space"].includes(state.dockTab) &&
              !document.querySelector("#dock-pane textarea, #dock-pane [contenteditable=true]")) renderDock();
          broadcastRuntimeState();
          return;
        }
        renderAll();
        broadcastRuntimeState();
        if (!state.reading && Date.now() > (state._suppressSseToastUntil || 0)) {
          showToast("对象空间已增量热更新");
        }
      }
    });
  }

  function connectLiveSse() {
    if (!state.liveServer || typeof EventSource === "undefined") return;
    if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.connectEvents) {
      GlossDataAdapter.connectEvents(applyLiveDeltaEvent, function (envObj) {
        var prevFig = state.activeFigId, prevStage = state.stageFigIds.slice();
        hydrateEnvelope(envObj);
        if (prevFig && state.crystals[prevFig]) state.activeFigId = prevFig;
        var validStage = prevStage.filter(function (f) { return Boolean(state.crystals[f]); });
        if (validStage.length) state.stageFigIds = validStage;
        renderAll();
        broadcastRuntimeState();
        if (!state.reading && Date.now() > (state._suppressSseToastUntil || 0)) {
          showToast("对象空间已热同步更新");
        }
      }, typeof GlossLiveAnswers !== "undefined" ? GlossLiveAnswers.receive : null);
      return;
    }
    try {
      var es = new EventSource("/api/events");
      es.addEventListener("crystal_update", function (ev) {
        try {
          var prevFig = state.activeFigId, prevStage = state.stageFigIds.slice();
          hydrateEnvelope(JSON.parse(ev.data));
          if (prevFig && state.crystals[prevFig]) state.activeFigId = prevFig;
          var validStage = prevStage.filter(function (f) { return Boolean(state.crystals[f]); });
          if (validStage.length) state.stageFigIds = validStage;
          renderAll();
          broadcastRuntimeState();
          if (!state.reading && Date.now() > (state._suppressSseToastUntil || 0)) {
            showToast("对象空间已热同步更新");
          }
        } catch (e) {}
      });
    } catch (e) {}
  }

  function wireShellEvents() {
    // Hydrate static icons
    document.querySelectorAll("[data-ico]").forEach(function (el) { el.innerHTML = ico(el.getAttribute("data-ico"), "sm"); });
    var bm = document.getElementById("brand-mark"); if (bm) bm.innerHTML = ico("logo", "lg");

    var ex = document.getElementById("btn-export-open"); if (ex) ex.innerHTML = ico("download", "sm") + "<span>导出</span>";
    var td = document.getElementById("btn-toggle-dock"); if (td) td.innerHTML = ico("sidebarRight");
    var tdr = document.getElementById("btn-toggle-drawer"); if (tdr) tdr.innerHTML = ico("panelBottom");
    var th = document.getElementById("btn-theme"); if (th) th.innerHTML = ico("moon");
    var mc = document.getElementById("btn-modal-close"); if (mc) mc.innerHTML = ico("close");
    var bcm = document.getElementById("btn-tool-comment"); if (bcm) bcm.innerHTML = ico("comment", "sm") + "<span>批注</span>";
    var bb = document.getElementById("btn-tool-brush"); if (bb) bb.innerHTML = ico("boxSelect", "sm") + "<span>框选</span>";
    var bc = document.getElementById("btn-tool-callout"); if (bc) bc.innerHTML = ico("pin", "sm") + "<span>标注</span>";
    var bx = document.getElementById("btn-tool-xray"); if (bx) bx.innerHTML = ico("eye", "sm") + "<span>越界点</span>";
    var bp = document.getElementById("btn-toggle-pins"); if (bp) bp.innerHTML = ico("check", "sm");
    var bu = document.getElementById("btn-undo"); if (bu) bu.innerHTML = ico("undo", "sm");
    var br = document.getElementById("btn-redo"); if (br) br.innerHTML = ico("redo", "sm");

    // Pickers
    [
      ["btn-project-picker", "menu-project-picker"],
      ["btn-figure-picker", "menu-figure-picker"],
      ["btn-surface-picker", "menu-surface-picker"],
      ["btn-topbar-more", "menu-topbar-more"],
    ].forEach(function (pair) {
      var btn = document.getElementById(pair[0]), menu = document.getElementById(pair[1]);
      if (!btn || !menu) return;
      btn.setAttribute("aria-controls", pair[1]);
      btn.setAttribute("aria-expanded", "false");
      btn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var wasOpen = menu.classList.contains("open");
        closeAllMenus();
        if (!wasOpen) {
          menu.classList.add("open");
          btn.classList.add("open");
          btn.setAttribute("aria-expanded", "true");
          menu.style.transform = "";
          var rect = menu.getBoundingClientRect();
          if (rect.right > window.innerWidth - 6) menu.style.transform = "translateX(" + (window.innerWidth - rect.right - 6) + "px)";
        }
      });
    });
    var btnChromeRev = document.getElementById("btn-chrome-reveal");
    if (btnChromeRev) {
      btnChromeRev.addEventListener("click", function () {
        applyChromeMode(state.isEmbedded ? "compact" : "full");
        renderTopbar();
      });
    }
    document.addEventListener("click", closeAllMenus);

    // Stage tools
    ["select", "pan", "brush", "comment", "callout"].forEach(function (tool) {
      var b = document.getElementById("btn-tool-" + tool);
      b.onclick = function () { setStageTool(state[tool + "Tool"] ? "select" : tool); };
    });
    if (bx) bx.addEventListener("click", function () { state.showOobXray = !state.showOobXray; updateStageToolButtons(); updateAllStageHighlights(); });
    document.getElementById("btn-clear-xray").onclick = function () {
      state.showOobXray = false;
      updateStageToolButtons();
      updateAllStageHighlights();
      document.getElementById("btn-trust-modal").focus();
    };
    if (bp) bp.addEventListener("click", function () { state.hideResolvedPins = !state.hideResolvedPins; updateStageToolButtons(); updateAllStageHighlights(); renderDock(); });
    if (bu) bu.addEventListener("click", undoEdit);
    if (br) br.addEventListener("click", redoEdit);

    document.getElementById("btn-zoom-out").addEventListener("click", function () { setZoom(state.zoom - 0.15); });
    document.getElementById("btn-zoom-in").addEventListener("click", function () { setZoom(state.zoom + 0.15); });
    document.getElementById("btn-zoom-fit").addEventListener("click", function () { state.panX = 0; state.panY = 0; setZoom(1.0); });

    document.getElementById("btn-rail").onclick = toggleRail;
    document.getElementById("btn-rail-close").onclick = toggleRail;
    document.getElementById("rail-filter").oninput = renderObjectStrip;
    document.getElementById("btn-stage-inspect").onclick = openSelectionInspector;
    document.getElementById("btn-return-graph").onclick = function () { setActiveSurface("figure-graph"); };
    document.getElementById("btn-stage-table").onclick = function () { toggleStageTable(); };
    document.getElementById("btn-dock-close").onclick = function () { td.click(); };

    document.getElementById("btn-cmd-palette").addEventListener("click", openCmdPalette);
    document.getElementById("btn-trust-modal").addEventListener("click", openTrustModal);
    ex.addEventListener("click", openExportModal);
    var uiModeBtn = document.getElementById("btn-ui-mode");
    if (uiModeBtn) uiModeBtn.addEventListener("click", function () {
      state.focusFullscreen = false;
      setStageTool("select");
      state._uiModeUserSet = true;
      state.uiMode = state.uiMode === "edit" ? "review" : "edit";
      if (state.reading) state.returnToReading = true;
      if (state.uiMode === "edit" && !state.dockOpen) state.dockOpen = true;
      if (state.uiMode === "edit") {
        state.dockTab = (typeof GlossEditorStudio !== "undefined") ? "studio" : "inspect";
        state.inspectSubTab = "selection";
        if (typeof GlossEditorStudio !== "undefined") GlossEditorStudio.setEditTool("select");
      } else {
        if (state.returnToReading) state.dockOpen = state.returnToReading = false;
        if (state.dockTab === "studio") state.dockTab = "inspect";
        if (typeof GlossEditorStudio !== "undefined") GlossEditorStudio.setEditTool("select");
      }
      renderAll();

    });

    // Studio edit toolbar & rich inline editor mount (zero overhead in canvas-lite)
    if (typeof GlossEditorStudio !== "undefined" && GlossEditorStudio.mountShellChrome) {
      GlossEditorStudio.mountShellChrome();
    }
    var fsFocusBtn = document.getElementById("btn-focus-fullscreen");
    if (fsFocusBtn) fsFocusBtn.addEventListener("click", function () {
      state.focusFullscreen = !state.focusFullscreen;
      if (state.focusFullscreen) {
        state._prevDockBeforeFs = state.dockOpen;
        state._prevDrawerBeforeFs = state.drawerOpen;
        state.dockOpen = state.drawerOpen = false;
      } else {
        state.dockOpen = state._prevDockBeforeFs;
        state.drawerOpen = state._prevDrawerBeforeFs;
      }
      renderObjectStrip();
      renderDrawerSlot();
      renderDock();
      renderTopbar();
    });
    var inpRev = document.getElementById("inp-review-import");
    if (inpRev) inpRev.addEventListener("change", function () { importLocalFiles(inpRev.files); inpRev.value = ""; });
    window.addEventListener("beforeunload", function (ev) {
      if (!state.liveServer && state.hasUnsavedOfflineComments) {
        ev.preventDefault();
        ev.returnValue = "您有尚未导出回传的离线审阅批注，确定离开吗？";
      }
    });
    td.addEventListener("click", function () {
      state.focusFullscreen = false;
      if (window.innerWidth < 860) state.railOpen = false;
      renderObjectStrip();
      state.dockOpen = !state.dockOpen;
      state._dockUserOpenedNarrow = state.dockOpen;
      renderDock();
      renderTopbar();
      reflowActiveView();
    });
    tdr.addEventListener("click", function () {
      state.focusFullscreen = false;
      state.drawerOpen = state.tableOpen || !state.drawerOpen;
      state.tableOpen = false;
      state._drawerUserToggled = true;
      renderDrawerSlot();
      reflowActiveView();
    });
    th.addEventListener("click", function () {
      state.theme = state.theme === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", state.theme);
      th.innerHTML = ico(state.theme === "dark" ? "sun" : "moon");
      if (state.activeSurface === "workspace" && typeof renderActiveSurface === "function") renderActiveSurface();
      else if (state.dockOpen && state.dockTab === "inspect" && state.inspectSubTab === "table") renderDock();
      if (typeof savePreferences === "function") savePreferences();
      if (state.tableOpen) renderDrawerSlot();
      renderTopbar();
      broadcastRuntimeState();
    });

    mc.addEventListener("click", closeModal);
    document.getElementById("modal-backdrop").addEventListener("click", function (ev) { if (ev.target.id === "modal-backdrop") closeModal(); });

    // Command palette
    document.getElementById("cmd-backdrop").addEventListener("click", function (ev) { if (ev.target.id === "cmd-backdrop") closeCmdPalette(); });
    var cmdInp = document.getElementById("cmd-input");
    cmdInp.addEventListener("input", function () { _cmdIdx = 0; renderCmdPalette(); });
    cmdInp.addEventListener("keydown", function (ev) {
      if (ev.isComposing) return;
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        if (!_cmdItems.length) return;
        var old = document.querySelector(".cmd-item.selected");
        if (old) old.classList.remove("selected");
        _cmdIdx = (_cmdIdx + (ev.key === "ArrowUp" ? -1 : 1) + _cmdItems.length) % _cmdItems.length;
        var selected = document.querySelector('[data-cmd-idx="' + _cmdIdx + '"]');
        selected.classList.add("selected");
        selected.scrollIntoView({ block: "nearest" });
      } else if (ev.key === "Enter" && _cmdItems[_cmdIdx]) {
        ev.preventDefault();
        var c = _cmdItems[_cmdIdx];
        closeCmdPalette();
        c.run();
      }
    });

    // Inline editor
    document.getElementById("inline-editor-ok").addEventListener("click", function () { closeInlineEditor(true); });
    document.getElementById("inline-editor-cancel").addEventListener("click", function () { closeInlineEditor(false); });
    document.getElementById("inline-editor-input").addEventListener("keydown", function (ev) {
      if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); closeInlineEditor(true); }
      else if (ev.key === "Escape") closeInlineEditor(false);
    });

    // Stage viewport pan, wheel zoom, background deselect & drag-drop
    var vp = document.getElementById("stage-viewport");
    vp.addEventListener("wheel", function (ev) {
      if (!ev.ctrlKey && !ev.metaKey) return;
      ev.preventDefault();
      var step = ev.deltaY < 0 ? 0.14 : -0.14;
      zoomAtClientPoint(state.zoom + step, ev.clientX, ev.clientY);
    }, { passive: false });
    vp.addEventListener("mousedown", function (ev) {
      if (ev.button !== 0) return;
      if (ev.target.closest("button,input,select,a,.board-bar") || !state.activeFigId) return;
      if (state.spacePressed || state.panTool || (state.zoom > 1.01 && !state.brushTool && !state.commentTool && !state.calloutTool)) {
        if (state.spacePressed) ev.preventDefault();
        var sx = ev.clientX, sy = ev.clientY, ox = state.panX, oy = state.panY, panRaf = 0;
        vp.classList.add("panning");
        hideCanvasActionPill();
        closeCommentPopover();
        function onM(mv) {
          state.panX = ox + (mv.clientX - sx);
          state.panY = oy + (mv.clientY - sy);
          if (!panRaf && typeof requestAnimationFrame === "function") {
            panRaf = requestAnimationFrame(function () { panRaf = 0; applyViewportTransform({ panning: true }); });
          } else if (typeof requestAnimationFrame !== "function") {
            applyViewportTransform({ panning: true });
          }
        }
        function onU() {
          vp.classList.remove("panning");
          if (panRaf && typeof cancelAnimationFrame === "function") { cancelAnimationFrame(panRaf); panRaf = 0; }
          applyViewportTransform({ panning: true });
          window.removeEventListener("mousemove", onM);
          window.removeEventListener("mouseup", onU);
        }
        window.addEventListener("mousemove", onM); window.addEventListener("mouseup", onU);
      } else if (ev.target === vp || ev.target.id === "board-deck") {
        clearSelection();
      }
    });
    vp.addEventListener("dblclick", function (ev) {
      if (ev.target === vp || ev.target.id === "board-deck") {
        state.panX = 0; state.panY = 0; setZoom(1.0);
        showToast("画布视图已复位至 100%");
      }
    });
    var shade = document.getElementById("drop-shade");
    document.addEventListener("dragover", function (ev) {
      if (!ev.dataTransfer || !Array.from(ev.dataTransfer.types).includes("Files")) return;
      ev.preventDefault();
      shade.hidden = false;
    });
    document.addEventListener("dragleave", function (ev) { if (!ev.relatedTarget) shade.hidden = true; });
    document.addEventListener("drop", function (ev) {
      shade.hidden = true;
      var dt = ev.dataTransfer;
      if (!dt || !dt.files.length) return;
      ev.preventDefault();
      if (typeof dropDirectory === "function" && dropDirectory(dt)) return;
      importLocalFiles(dt.files);
    });

    // Resizers (Right Dock & Bottom Drawer) — 60fps zero-destruction live reflow while dragging!
    var dRes = document.getElementById("dock-resizer");
    dRes.addEventListener("mousedown", function (ev) {
      ev.preventDefault(); dRes.classList.add("dragging");
      var sx = ev.clientX, sw = state.dockWidth;
      function onM(mv) {
        state.dockWidth = Math.max(280, Math.min(600, sw - (mv.clientX - sx)));
        document.getElementById("dock-pane").style.width = state.dockWidth + "px";
        reflowActiveView();
      }
      function onU() { if (typeof savePreferences === "function") savePreferences(); dRes.classList.remove("dragging"); window.removeEventListener("mousemove", onM); window.removeEventListener("mouseup", onU); reflowActiveView(); }
      window.addEventListener("mousemove", onM); window.addEventListener("mouseup", onU);
    });
    var bRes = document.getElementById("drawer-resizer");
    bRes.addEventListener("mousedown", function (ev) {
      ev.preventDefault(); bRes.classList.add("dragging");
      var sy = ev.clientY, sh = state.drawerHeight;
      function onM(mv) {
        state.drawerHeight = Math.max(130, Math.min(window.innerHeight * 0.55, sh - (mv.clientY - sy)));
        document.getElementById("drawer-slot").style.height = state.drawerHeight + "px";
        reflowActiveView();
      }
      function onU() { if (typeof savePreferences === "function") savePreferences(); bRes.classList.remove("dragging"); window.removeEventListener("mousemove", onM); window.removeEventListener("mouseup", onU); reflowActiveView(); }
      window.addEventListener("mousemove", onM); window.addEventListener("mouseup", onU);
    });

    // File import triggers
    var inpImp = document.getElementById("inp-dir-import");
    inpImp.addEventListener("change", function () { importLocalFiles(inpImp.files); inpImp.value = ""; });
    document.getElementById("btn-empty-file").onclick = function () { inpRev.click(); };
    if (typeof initWorkbench === "function") initWorkbench();
    else inpRev.accept = ".html,.htm,.json";
    document.getElementById("btn-empty-import").addEventListener("click", function () {
      if (typeof GlossBrowserFS !== "undefined" && GlossBrowserFS.isDirectoryPickerSupported && GlossBrowserFS.isDirectoryPickerSupported() && !state.liveServer) {
        mountLocalDirectoryViaPicker();
      } else {
        inpImp.click();
      }
    });
    var btnEmptySetup = document.getElementById("btn-empty-copy-setup");
    if (btnEmptySetup) {
      btnEmptySetup.addEventListener("click", function () {
        var setupPrompt = "请阅读 https://cdn.jsdelivr.net/gh/YuLab-SMU/gloss-tools@main/docs/agent-setup.md 文档，按照步骤为我安装并配置 gloss-tools（含 R gloss、MCP、Skills、默认出图规则与选区钩子），完成后运行 glt doctor 验证。";
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(setupPrompt).then(function () {
            showToast("已复制一键安装提示词，直接发给你的 Claude Code / Cursor / Antigravity 即可");
          }).catch(function () {
            showToast("请将 docs/agent-setup.md 发给你的 AI Agent 完成一键配置");
          });
        } else {
          showToast("请将 docs/agent-setup.md 发给你的 AI Agent 完成一键配置");
        }
      });
    }
    var btnEmptyEx = document.getElementById("btn-empty-examples");
    if (btnEmptyEx && typeof location !== "undefined" && /^https?:$/.test(location.protocol) && /\/(canvas|app)\/?/.test(location.pathname || "")) {
      btnEmptyEx.style.display = "inline-flex";
    }

    // Global keyboard shortcuts (Spacebar pan, Arrow precision nudging, Delete hide/remove, Undo/Redo, Save, Tools)
    document.addEventListener("keydown", function (ev) {
      if (ev.isComposing || ev.defaultPrevented || document.getElementById("answer-dialog")?.open) return;
      var modal = document.getElementById("gloss-table-modal-bd") ||
        Array.from(document.querySelectorAll(".modal-backdrop")).find(function (el) { return el.style.display !== "none"; });
      if (modal) {
        if (ev.key === "Escape" && modal.id !== "gloss-table-modal-bd") {
          if (modal.id === "cmd-backdrop") closeCmdPalette();
          else closeModal();
        }
        if (ev.key === "Tab") {
          var focusable = Array.from(modal.querySelectorAll("button:enabled, input:enabled, textarea, select, summary, a[href], [tabindex='0']")).filter(function (el) { return el.offsetWidth; });
          var index = focusable.indexOf(document.activeElement);
          if (focusable.length && (index < 0 || index === (ev.shiftKey ? 0 : focusable.length - 1))) {
            ev.preventDefault();
            focusable[ev.shiftKey ? focusable.length - 1 : 0].focus();
          }
        }
        return;
      }
      if (ev.key === "Escape" && document.querySelector(".popover-menu.open")) { closeAllMenus(); return; }
      if (!state.activeFigId) return;
      if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "s") {
        if (typeof GlossBrowserFS !== "undefined" && GlossBrowserFS.canWrite && GlossBrowserFS.canWrite()) {
          ev.preventDefault();
          var sc = getActiveCrystal();
          if (sc) {
            Promise.all([
              GlossBrowserFS.writeWorkJson(sc.figure_id, "canvas_edits.json", sc.editDoc),
              GlossBrowserFS.writeWorkJson(sc.figure_id, "comments.json", { comments: getCommentsForCrystal(sc) }),
            ]).then(function () {
              state.hasUnsavedOfflineComments = false;
              renderOfflineReviewBar();
              showToast("已原位保存排版与批注至本地 " + sc.figure_id + ".gloss.work/（零云端上传）");
            }).catch(function (err) {
              showToast("原位保存失败：" + String(err && err.message ? err.message : err));
            });
          }
          return;
        }
      }
      if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k") { ev.preventDefault(); openCmdPalette(); return; }
      var tag = ev.target && ev.target.tagName ? ev.target.tagName.toLowerCase() : "";
      if (tag === "input" || tag === "textarea" || tag === "select" || ev.target.isContentEditable) return;
      if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "z" && tag !== "input" && tag !== "textarea") {
        ev.preventDefault();
        if (state.activeSurface === "workspace" && typeof workspaceUndoLayout === "function") {
          if (ev.shiftKey) workspaceRedoLayout(); else workspaceUndoLayout();
        } else if (ev.shiftKey) redoEdit(); else undoEdit();
        return;
      }
      if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "d" && tag !== "input" && tag !== "textarea") {
        if (state.selectedAnnotation && typeof GlossEditorStudio !== "undefined") {
          ev.preventDefault();
          var dc = getActiveCrystal();
          if (dc) GlossEditorStudio.duplicateSelected(dc, _svgMountCache[dc.figure_id]);
          return;
        }
      }
      if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
      if (ev.key === "?") { openShortcutsModal(); return; }
      if (ev.key === "Escape") {
        if (state.reading || (typeof GlossReader !== "undefined" && GlossReader.inDetail())) { GlossReader.back(); return; }
        if (state.focusFullscreen) { fsFocusBtn.click(); return; }
        if (window.innerWidth < 860 && railVisible()) { toggleRail(); return; }
        if (window.innerWidth < 860 && state.dockOpen) { td.click(); return; }
        if (typeof _closeWsFloatingMenu === "function") _closeWsFloatingMenu();
        setStageTool("select");
        clearSelection();
        return;
      }
      if (state.activeSurface !== "workbench" && state.activeSurface !== "workspace") return;
      if (ev.code === "Space" && (tag === "button" || tag === "a")) return;
      if (ev.code === "Space" && !ev.repeat) {
        ev.preventDefault();
        state.spacePressed = true;
        applyViewportTransform();
        return;
      }
      if (state.activeSurface !== "workbench") return;
      if ((state.selectedTextEl || state.selectedAnnotation || state.selectedLegendGuideId) && (ev.key === "ArrowUp" || ev.key === "ArrowDown" || ev.key === "ArrowLeft" || ev.key === "ArrowRight")) {
        ev.preventDefault();
        var step = ev.shiftKey ? 5 : 1;
        var dx = ev.key === "ArrowLeft" ? -step : (ev.key === "ArrowRight" ? step : 0);
        var dy = ev.key === "ArrowUp" ? -step : (ev.key === "ArrowDown" ? step : 0);
        if (state.selectedTextEl) {
          nudgeSelectedText(dx, dy);
        } else if (typeof GlossEditorStudio !== "undefined") {
          var nc = getActiveCrystal();
          if (nc) GlossEditorStudio.nudgeSelectedStudioItem(nc, _svgMountCache[nc.figure_id], dx, dy);
        }
        return;
      }
      if ((ev.key === "Delete" || ev.key === "Backspace") && (state.selectedTextEl || state.selectedCalloutId || state.selectedAnnotation)) {
        ev.preventDefault();
        var actC = getActiveCrystal();
        if (state.selectedAnnotation && actC && typeof GlossEditorStudio !== "undefined") {
          GlossEditorStudio.deleteSelectedAnnotation(actC, _svgMountCache[actC.figure_id]);
          return;
        }
        if (state.selectedTextEl && actC && state.selectedTextEl.figId === actC.figure_id) {
          var delIds = getSelectedTextIds(actC).filter(function (id) {
            var emD = actC.elMeta[id];
            return emD && emD.edit_policy !== "geometry_locked" && emD.semantic_role !== "axis_tick";
          });
          if (state.selectedTextEl.part === "leader" || protectedLeader(actC, delIds)) {
            showToast("这条引线与数据点绑定，请用引线面板调整样式");
            return;
          }
          if (!delIds.length) {
            showToast("Data-Rail 锁定：坐标轴刻度不可隐藏删除");
            return;
          }
          pushEditHistory(actC);
          if (!actC.editDoc.textStyles) actC.editDoc.textStyles = {};
          delIds.forEach(function (eid) {
            if (!actC.editDoc.textStyles[eid]) actC.editDoc.textStyles[eid] = {};
            actC.editDoc.textStyles[eid].hidden = true;
          });
          state.selectedTextEl = null;
          state.selectedTextIds = [];
          hideCanvasActionPill();
          var svg = _svgMountCache[actC.figure_id];
          if (svg) { applyEditDocToSvg(actC, svg); renderSvgOverlays(actC, svg); }
          updateUndoRedoButtons();
          scheduleSaveCanvasEdits(actC);
          renderDock();
          showToast("已隐藏 " + delIds.length + " 个选中标签及关联白边描边（⌘Z 可撤销）");
        } else if (state.selectedCalloutId && actC) {
          pushEditHistory(actC);
          actC.editDoc.callouts = (actC.editDoc.callouts || []).filter(function (x) { return x.id !== state.selectedCalloutId; });
          state.selectedCalloutId = null;
          scheduleSaveCanvasEdits(actC);
          renderStage();
          renderDock();
          showToast("已删除锚定引线标注");
        }
        return;
      }
      if (state.uiMode === "edit" && typeof GlossEditorStudio !== "undefined") {
        var ek = ev.key.toLowerCase();
        if (ek === "v") { setStageTool("select"); return; }
        if (ek === "t") { GlossEditorStudio.setEditTool("text"); return; }
        if (ek === "s") { GlossEditorStudio.setEditTool("bracket"); return; }
        if (ek === "r") { GlossEditorStudio.setEditTool("shape", { shapeKind: "rect" }); return; }
        if (ek === "z") { GlossEditorStudio.setEditTool("inset"); return; }
        if (ek === "l") { GlossEditorStudio.setEditTool("legend"); return; }
      }
      var key = ev.key.toLowerCase();
      if (state.reading && "hmbcd[]".includes(key)) GlossReader.workbench();
      var toolKeys = { v: "select", h: "pan", m: "comment", b: "brush", c: "callout" };
      if (toolKeys[key]) { document.getElementById("btn-tool-" + toolKeys[key]).click(); }
      else if (key === "d") toggleStageTable();
      else if (key === "f") fsFocusBtn.click();
      else if (ev.key === "[" && state.figureOrder.length > 1) toggleRail();
      else if (ev.key === "]") td.click();
      else if (ev.key === "=" || ev.key === "+") { setZoom(state.zoom + 0.15); }
      else if (ev.key === "-") { setZoom(state.zoom - 0.15); }
      else if (ev.key === "0" || ev.key === "1") { state.panX = 0; state.panY = 0; setZoom(1.0); }
    });
    document.addEventListener("keyup", function (ev) {
      if (ev.code === "Space" && state.spacePressed) {
        state.spacePressed = false;
        applyViewportTransform();
      }
    });
    window.addEventListener("blur", function () {
      if (state.spacePressed) {
        state.spacePressed = false;
        applyViewportTransform();
      }
    });

    // Adaptive Viewport Container ResizeObservers (zero-destruction 60fps reflow, never nukes SVGs!)
    if (typeof ResizeObserver !== "undefined") {
      var bodyRo = new ResizeObserver(function () {
        updateViewportTier();
        reflowActiveView();
      });
      bodyRo.observe(document.body);
      var stageVp = document.getElementById("stage-viewport");
      if (stageVp) {
        var stageRo = new ResizeObserver(function () {
          reflowActiveView();
        });
        stageRo.observe(stageVp);
      }
    } else {
      window.addEventListener("resize", function () {
        updateViewportTier();
        reflowActiveView();
      });
    }
    wireRuntimeMessageBridge();
  }

  function applyContainerUrlParams() {
    try {
      state.isEmbedded = Boolean(window.self !== window.top);
    } catch (e) {
      state.isEmbedded = true;
    }
    try {
      var qs = new URLSearchParams(window.location.search || "");
      var ch = (qs.get("chrome") || "").trim().toLowerCase();
      if (qs.get("embed") === "1" && !ch) ch = "compact";
      if (ch && ["auto", "full", "compact", "minimal", "none"].indexOf(ch) >= 0) {
        state.chromeMode = ch;
      }
      var reqSurf = (qs.get("surface") || qs.get("view") || document.documentElement.dataset.startSurface || "").trim().toLowerCase();
      if (reqSurf) state._urlRequestedSurface = reqSurf;
      var reqFig = (qs.get("fig") || document.documentElement.dataset.startFigure || "").trim();
      if (reqFig) state._urlRequestedFig = reqFig;
    } catch (e) {}
    document.body.setAttribute("data-chrome", resolveEffectiveChromeMode());
    updateViewportTier();
  }

  function bootstrap() {
    _capturePristineTemplate();
    applyContainerUrlParams();
    wireShellEvents();
    var pEl = document.getElementById("gloss-crystal-payload");
    if (pEl && pEl.textContent && pEl.textContent.trim()) {
      _decodePayloadScriptTag(pEl.getAttribute("type") || "", pEl.textContent)
        .then(function (envObj) { return _hydrateLazyChunksInEnvelope(envObj, _collectDomLazyChunks()); })
        .then(function (envObj) {
          if (envObj) {
            hydrateEnvelope(envObj);
            if (state._urlRequestedFig && state.crystals[state._urlRequestedFig]) {
              state.activeFigId = state._urlRequestedFig;
              state.stageFigIds = [state._urlRequestedFig];
            }
            if (state._urlRequestedSurface && (state._urlRequestedSurface === "workbench" || GlossPluginHost.surfaces[state._urlRequestedSurface])) {
              state.activeSurface = state._urlRequestedSurface;
              state._surfaceUserSet = true;
            }
            renderAll();
            connectLiveSse();
          }
        })
        .catch(function (e) {
          console.error("Failed to parse gloss crystal payload:", e);
          renderAll();
          importFailed(e);
        });
      return;
    }
    if (typeof GlossDataAdapter !== "undefined" && GlossDataAdapter.isLocalEngine()) {
      GlossDataAdapter.bootstrap({ figId: state._urlRequestedFig || "" })
        .then(function (envObj) {
          if (envObj) {
            hydrateEnvelope(envObj);
            if (state._urlRequestedFig && state.crystals[state._urlRequestedFig]) {
              state.activeFigId = state._urlRequestedFig;
              state.stageFigIds = [state._urlRequestedFig];
            }
            if (state._urlRequestedSurface && (state._urlRequestedSurface === "workbench" || GlossPluginHost.surfaces[state._urlRequestedSurface])) {
              state.activeSurface = state._urlRequestedSurface;
              state._surfaceUserSet = true;
            }
            renderAll();
            connectLiveSse();
          }
        })
        .catch(function (e) {
          console.error("Failed to bootstrap Gloss local Web App:", e);
          renderAll();
        });
      return;
    }
    if (
      typeof navigator !== "undefined" &&
      navigator.serviceWorker &&
      typeof location !== "undefined" &&
      location.protocol === "https:" &&
      typeof GlossChunkLoader !== "undefined" &&
      GlossChunkLoader.isWebAppMode()
    ) {
      navigator.serviceWorker.register("./sw.js").catch(function () {});
    }
    renderAll();
  }

  // Expose top-level container runtime handle for host scripts & tests
  window.glossContainer = {
    version: "2.2",
    getState: buildRuntimeStateSnapshot,
    selectEntities: function (ids) { setSelection(ids || [], {}); },
    clearSelection: clearSelection,
    queryTable: function (tid, opts) { return queryCrystalTable(getActiveCrystal(), tid, opts); },
    getCleanSvg: getCleanActiveSvgString,
    buildSharePreview: buildSharePreview,
    buildShareEnvelope: buildShareEnvelope,
    computeOfflineDiff: computeOfflineFigureDiff,
    setSurface: function (sid) { if (typeof setActiveSurface === "function") setActiveSurface(sid); },
    setChrome: function (mode) { applyChromeMode(mode); renderTopbar(); },
    reflow: function () { updateViewportTier(); reflowActiveView(); },
    getLayoutAlgebra: function () {
      if (typeof GlossLayout === "undefined" || typeof ensureWorkspaceLayout !== "function") return state.activeFigId || "";
      return GlossLayout.serializeAlgebra(ensureWorkspaceLayout());
    },
    applyLayoutAlgebra: function (expr) {
      if (typeof GlossLayout === "undefined" || typeof _commitWorkspaceLayout !== "function") return { ok: false, algebra: "" };
      var parsed = GlossLayout.parseAlgebra(expr);
      if (!parsed.ok) return parsed;
      var comp = GlossLayout.compileAlgebra(parsed.ast, { primaryFigureId: state.activeFigId || state.figureOrder[0], figureOrder: state.figureOrder });
      if (comp) { _commitWorkspaceLayout(comp); if (state.activeSurface !== "workspace" && typeof setActiveSurface === "function") setActiveSurface("workspace"); }
      return { ok: Boolean(comp), algebra: comp ? GlossLayout.serializeAlgebra(comp) : "" };
    },
    setTechFields: function (flag) {
      state.showTechFields = Boolean(flag);
      renderAll();
      return state.showTechFields;
    },
    startTour: function () {
      return typeof GlossOnboarding !== "undefined" ? GlossOnboarding.startTour() : false;
    },
    dataAdapter: typeof GlossDataAdapter !== "undefined" ? GlossDataAdapter : null,
    browserFS: typeof GlossBrowserFS !== "undefined" ? GlossBrowserFS : null,
    chunkLoader: typeof GlossChunkLoader !== "undefined" ? GlossChunkLoader : null,
    editorStudio: typeof GlossEditorStudio !== "undefined" ? GlossEditorStudio : null,
    openFullscreenTable: function (tid, opts) {
      var crys = getActiveCrystal();
      if (crys && typeof GlossDataGrid !== "undefined") {
        GlossDataGrid.openFullscreenTableModal(crys, tid || crys.primaryTableId, opts || {});
        return true;
      }
      return false;
    },
  };

  bootstrap();
