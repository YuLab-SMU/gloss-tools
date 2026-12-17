  // A guided reading path on the existing stage. One figure, one selection,
  // one detail at a time. All views share the same edits and anchor IDs.
  var GlossReader = (function () {
    var data = GlossReadingData, esc = escHtml;
    var panel, toggle, nav, page, drafts = new Map(), owner, highlighted, comparison, origin, started;
    function highlight(name) {
      if (!name && !highlighted) return;
      if (name && !data.marks(getActiveCrystal(),name).length) return;
      if (name || state.hoveredEntities === highlighted) {
        state.hoveredEntities = name ? [name] : [];
        updateAllStageHighlights({hoverOnly:true});
      }
      highlighted = name ? state.hoveredEntities : null;
    }
    function btn(action, text, cls, icon) {
      return '<button type="button" class="read-action ' + (cls || "") + '" data-read="' + action + '">' +
        (icon ? ico(icon, "sm") : "") + '<span>' + esc(text) + '</span></button>';
    }

    function mount() {
      toggle = document.createElement("button");
      toggle.id = "btn-reader-mode";
      toggle.className = "btn";
      toggle.type = "button";
      document.getElementById("btn-ui-mode").before(toggle);
      toggle.onclick = function () {
        if (state.reading) { workbench(state.selectedMark || state.selectedEntities.length ? "inspect" : null); return; }
        comparison = state.stageFigIds.length > 1 ? { figure:state.activeFigId, figures:state.stageFigIds.slice() } : null;
        state.workbenchRequested = false;
        state.dockOpen = state.drawerOpen = state.tableOpen = state.focusFullscreen = false;
        state.stageFigIds = [state.activeFigId];
        setStageTool("select");
        hideCanvasActionPill();
        closeCommentPopover();
        renderAll();
      };
      panel = document.createElement("aside");
      panel.id = "reading-guide";
      panel.setAttribute("aria-label", "读图");
      document.getElementById("main-column").after(panel);
      // A short-lived chart highlight doesn't change the active selection or
      // send a new selection event to the connected workbench.
      function enterName(e) {
        var b = e.target.closest(".read-entity[data-entity]");
        if (b) highlight(b.dataset.entity);
      }
      function leaveName(e) {
        if (e.target.closest(".read-entity[data-entity]")) highlight(null);
      }
      panel.addEventListener("pointerover",enterName);
      panel.addEventListener("pointerout",leaveName);
      panel.addEventListener("focusin",enterName);
      panel.addEventListener("focusout",leaveName);
      panel.addEventListener("toggle",function (e) {
        if (!e.target.open && e.target.querySelector(".read-preview")) GlossRecord.closePreview(panel,false);
      },true);
      // On phones the last summary can be right at the fold. Reveal its
      // contents on deliberate activation only, never on a background refresh.
      panel.addEventListener("click",function (e) {
        var box = e.target.closest(".read-entry summary")?.parentElement;
        if (!box || box.open) return;
        requestAnimationFrame(function () {
          if (!box.isConnected || !box.open) return;
          var room = panel.getBoundingClientRect().bottom - box.getBoundingClientRect().top;
          if (room < Math.min(260,box.offsetHeight)) box.scrollIntoView({block:"nearest"});
        });
      });
      nav = document.createElement("div");
      nav.className = "read-nav";
      document.querySelector(".stage-footer").prepend(nav);
      nav.onclick = function (e) {
        var b = e.target.closest("[data-step]");
        if (!b) return;
        var next = state.figureOrder[state.figureOrder.indexOf(state.activeFigId) + Number(b.dataset.step)];
        if (next) navigateToFigure(next);
      };
    }

    function startAtSelection() {
      started = true;
      // Optional offline entry point, scoped to the requested figure.
      // A link cannot change a connected workspace's selection.
      var start = document.documentElement.dataset;
      var qs = new URLSearchParams(location.search);
      var fid = qs.get("fig") || start.startFigure;
      if (!state.liveServer && state.activeSurface === "workbench" &&
          (qs.get("panel") || start.startPanel) === "research" && state.figureOrder.some(function (id) {
            var ws = state.crystals[id]?.workspace;
            return ws?.hypotheses?.length || ws?.evidence?.length;
          })) {
        state.workbenchRequested = state.dockOpen = true;
        state.dockTab = "analysis";
        state.benchTool = "pack-epistemic-balance:card";
        return;
      }
      var eid = qs.get("members") || (fid === start.startFigure && start.startMembers);
      if (fid && eid && !state.liveServer) queueMicrotask(function () {
        var c = getActiveCrystal(), m = c?.elMeta[eid];
        if (c?.figure_id !== fid || !m?.memberSets || state.liveServer || state.selectedMark ||
            !(state.reading || GlossBench.active())) return;
        if (!state.reading) openSelectionInspector();
        pick(c,m.primary_token,m);
        if (m.memberSets.length === 1) openMembers(0);
      });
    }

    function sync(c) {
      if (!toggle) mount();
      if (c && !started) startAtSelection();
      if (owner !== state) {
        drafts.clear();
        comparison = null;
        origin = null;
        page = null;
        panel.replaceChildren();
        owner = state;
      }
      // Frames default to compact chrome. A tutorial can explicitly request
      // the same controls as the standalone figure with ?chrome=full.
      var eligible = !!c && state.activeSurface === "workbench" && state.uiMode === "review" &&
        !state.focusFullscreen && resolveEffectiveChromeMode() === "full";
      if (state.workbenchRequested == null) state.workbenchRequested = state._urlRequestedSurface === "workbench";
      state.reading = eligible && !state.workbenchRequested && state.stageFigIds.length === 1 && !state.dockOpen;
      document.body.toggleAttribute("data-reading", state.reading);
      document.body.toggleAttribute("data-workbench", GlossBench.active());
      if (state.reading && panel.parentNode !== document.getElementById("main-column").parentNode) {
        document.getElementById("main-column").after(panel);
        panel.setAttribute("aria-label","读图");
      }
      nav.hidden = !state.reading;
      panel.hidden = !state.reading && !inDock();
      toggle.hidden = !eligible;
      toggle.innerHTML = state.reading ? ico("sliders","sm") + "工作台" : ico("bookOpen","sm") + "读图";
      toggle.title = state.reading ? "切换到完整工作台，查看表格、批注、核验和分析工具" : "只看当前图和选中的对象";
      if (!state.reading) { if (!inDock()) highlight(null); return; }
      var i = state.figureOrder.indexOf(c.figure_id), n = state.figureOrder.length;
      var view = c.editDoc.activeViewId;
      nav.innerHTML = (n > 1 ? '<button class="sp-btn" type="button" aria-label="上一张图" data-step="-1"' + (i ? '' : ' disabled') + '>' +
        ico("arrow") + '</button><span>图 ' + (i+1) + ' / ' + n + '</span><button class="sp-btn" type="button" aria-label="下一张图" data-step="1"' +
        (i+1 < n ? '' : ' disabled') + '>' + ico("arrow") + '</button>' : "") +
        (view && view !== "__original__" ? '<span>' + esc(humanizeViewName(view)) + '</span>' : "");
    }

    function workbench(tab) {
      // A quick trip into the reader should not dismantle a comparison.
      if (state.reading && comparison?.figure === state.activeFigId) {
        state.stageFigIds = comparison.figures.filter(function (id) { return !!state.crystals[id]; });
      }
      comparison = null;
      state.workbenchRequested = true;
      state.dockOpen = !!tab;
      if (tab) state.dockTab = tab;
      if (tab === "inspect") state.inspectSubTab = "selection";
      hideCanvasActionPill();
      closeCommentPopover();
      renderAll();
    }

    function pick(c, entity, mark) {
      hideHoverHud();
      if (!mark && typeof GlossTreeAnnotations !== "undefined") mark = GlossTreeAnnotations.tipMark(c,entity);
      var hits = mark ? [] : data.marks(c, entity);
      var chosen = mark || (hits.length === 1 && !GlossMembers.contains(hits[0],entity) ? hits[0] : null);
      setSelection(entity ? [entity] : [], { mark: chosen ? data.asMark(c, chosen) : null });
    }

    function openMembers(index) {
      var m = GlossMembers.source(state.selectedMark);
      var set = m?.memberSets[index];
      if (!set || !page || page.mark !== state.selectedMark) return;
      page.step = "members";
      page.members = {set:set, name:"", start:0, query:""};
      render();
    }
    // Opening a result is a real selection in the destination figure.
    // Keep one local return path to the exact row, field and comparison.
    function visit(c,name) {
      var found = GlossMembers.matches(c,name);
      if (!found.length) return;
      origin = { target:c, name:name, page:page, boards:state.stageFigIds.slice(),
        zoom:state.zoom, x:state.panX, y:state.panY, xray:state.showOobXray, scroll:panel.scrollTop };
      state.stageFigIds = [c.figure_id];
      activateFigureContext(c.figure_id);
      state.zoom = 1;
      state.panX = state.panY = 0;
      syncDefaultArtifactSlots();
      pick(c,name,found.length === 1 && !found[0].memberSets ? found[0] : null);
      renderAll();
    }
    function returnToSet() {
      var prev = origin, from = prev.page, c = from.crystal;
      origin = null;
      activateFigureContext(c.figure_id);
      state.stageFigIds = state.reading ? [c.figure_id] : prev.boards.filter(function (fid) { return !!state.crystals[fid]; });
      state.zoom = prev.zoom;
      state.panX = prev.x;
      state.panY = prev.y;
      state.showOobXray = prev.xray;
      syncDefaultArtifactSlots();
      page = from;
      page.html = null;
      setSelection(from.entity ? [from.entity] : [], {mark:from.mark});
      renderAll();
      panel.scrollTop = prev.scroll;
    }

    // Remember just a pointer into this capture, not rows, questions, or
    // replies. Public and limited exports must not inherit private history.
    function bookmark(c, m, seen) {
      if (!c.capture_id || state.derivedPackage) return null;
      try {
        var key = "gloss.read.v1." + JSON.stringify([c.capture_id, c.figure_id]);
        var prev = JSON.parse(localStorage.getItem(key) || "null");
        if (!m) {
          var last = prev && c.elMeta[prev.id];
          return last && last.semantic_role === "data_mark" && last.primary_token ? { mark: last, seen: prev.seen || 0 } : null;
        }
        if (seen || !prev || prev.id !== m.elementId) {
          prev = { id: m.elementId, seen: Date.now() };
          localStorage.setItem(key, JSON.stringify(prev));
        }
        return prev.seen;
      } catch (e) { /* Reading also works without storage. */ }
    }

    function overview(c, info) {
      var last = bookmark(c), recent = last && last.mark;
      var annotations = typeof GlossTreeAnnotations !== "undefined" && GlossTreeAnnotations.overview(c);
      var examples = annotations ? [] : recent ? [recent] : info.examples;
      var hits = Object.keys(c.entityToMarks);
      var updated = recent && last.seen && data.related(c, recent.primary_token, recent.element_id)
        .some(function (r) { return r.time > last.seen; });
      return '<div class="read-type">' + ico("bookOpen") + ' 读图提示</div><h2>' + esc(info.title) + '</h2>' +
        '<p>' + GlossReferences.prose(info.description,c) + '</p>' +
        (hits.length || c.dropXray && c.dropXray.dropped_records?.length ? '<div class="read-lookup">' + ico("search") +
          '<input type="search" autocomplete="off" id="read-search" aria-label="在当前图中查找" placeholder="查找' +
          (info.unit === "基因" ? '基因' : '图中对象') + '"></div><div id="read-results"></div>' : "") +
        (examples.length ? '<div class="read-start"><div class="read-small">' +
          (recent ? '上次查看' : info.volcano && info.unit === '基因' ? '点选图中的基因，或从这里开始' : '点选图中对象，或从这里开始') + '</div>' +
          examples.map(function (m, i) {
            var hint = "";
            if (info.volcano && info.groups && info.unit === "基因" && m.row && Number(m.row[info.x])) {
              hint = info.groups[0] + (Number(m.row[info.x]) > 0 ? "更高" : "更低");
            } else if (m.memberSets) hint = GlossMembers.group(m.row);
            else if (m.col_label) hint = m.col_label;
            return '<button type="button" class="read-example" data-example="' + i + '"><span>' +
              esc(m.primary_token) + '</span>' + (updated || hint ? '<small>' + esc(updated ? '有新记录' : hint) + '</small>' : "") + ico("arrow","sm") + '</button>';
          }).join("") + '</div>' : "") +
        (annotations || "") + (getCommentsForCrystal(c).length ? btn("comments", "查看本图批注", "read-link", "comment") : "");
    }

    function lookup(c,info) {
      var input = panel.querySelector("#read-search");
      if (!input) return;
      var output = panel.querySelector("#read-results"), items = Object.keys(c.entityToMarks), hits = [];
      var start = panel.querySelector(".read-start");
      input.oninput = function () {
        var q = input.value.trim().toLowerCase();
        if (start) start.hidden = !!q;
        if (!q) { output.replaceChildren(); hits = []; return; }
        var exact = [], prefix = [], partial = [];
        items.forEach(function (e) {
          var at = e.toLowerCase().indexOf(q);
          if (at < 0 || (info.enrichment && q.length < e.length && e.includes("/"))) return;
          var group = at ? partial : q.length === e.length ? exact : prefix;
          if (group.length < 6) group.push(e);
        });
        var skipped = data.omitted(c,q);
        hits = (exact.length || skipped.length ? exact : prefix.concat(partial)).slice(0,6);
        output.innerHTML = skipped.map(function (r) {
          var fields = [[r.x_col,r.x_val],[r.y_col,r.y_val]].filter(function (p) { return p[0] && p[1] != null; });
          return '<p role="status"><strong>' + esc(r.entity) + '</strong> 在原始数据中，但这条记录超出坐标范围，图中未显示。</p>' + pairs(fields);
        }).join("") + (hits.length ? hits.map(function (name,i) {
          return '<button type="button" class="read-example" data-match="' + i + '"><span>' + esc(name) + '</span>' + ico("arrow","sm") + '</button>';
        }).join("") : skipped.length ? "" : '<p role="status">当前图中没有匹配的对象。</p>');
      };
      input.onkeydown = function (e) {
        if (e.key === "Enter" && !e.isComposing && hits.length) pick(c,hits[0]);
        if (e.key === "Escape") { e.preventDefault(); input.value = ""; input.oninput(); input.blur(); }
      };
      output.onclick = function (e) {
        var hit = e.target.closest("[data-match]");
        if (hit) pick(c, hits[Number(hit.dataset.match)]);
      };
    }

    function pairs(fields) {
      return '<dl>' + fields.map(function (pair) {
        return '<div><dt>' + esc(pair[0]) + '</dt><dd>' + esc(pair[1]) + '</dd></div>';
      }).join("") + '</dl>';
    }
    function rowFields(mark) {
      var row = mark && mark.row || {};
      if (mark && mark.colLabel) return [["行", mark.rowLabel], ["列", mark.colLabel], ["数值", mark.cellVal]];
      return Object.keys(row).filter(function (k) {
        return !isHiddenGeomField(k, row[k]);
      }).map(function (k) { return [k, row[k]]; });
    }

    function selection(c, info, ctx, docked) {
      var m = ctx.mark, f = m && data.fact(info, m);
      var treeTarget = typeof GlossTreeAnnotations !== "undefined" && GlossTreeAnnotations.selected(c,ctx);
      var controls = treeTarget ? GlossTreeAnnotations.tools(c,treeTarget) : "";
      if (m && c.elMeta[m.elementId]?.unresolvedPoint) {
        return '<div class="read-type">图中数据</div><h2>这个点对应哪一行？</h2>' +
          '<p>图层行号与原表坐标不符，无法确定唯一的数据行。</p>' + btn("trust","查看核验说明","read-link","layers");
      }
      var html = docked ? GlossBench.heading(ctx.name) :
        '<div class="read-type">图中数据</div><h2 aria-live="polite">' + esc(ctx.name) + '</h2>';
      if (!ctx.clade) html += controls;
      if (m) {
        var tracks = treeTarget?.tip?.rings?.length;
        if (!tracks && f.text && f.text !== ctx.name) html += '<p class="read-fact">' + GlossReferences.prose(f.text,c) + '</p>';
        if (!tracks && f.pairs.length) html += docked ? GlossBench.values(f.pairs) : pairs(f.pairs);
        var fields = rowFields(m);
        if (ctx.setMark) html += GlossMembers.entries(ctx.setMark);
        if (fields.length) html += docked ? GlossBench.fields(fields) :
          tracks || f.pairs.length || ctx.setMark ? '<details class="read-raw"><summary>查看原始字段</summary>' + pairs(fields) + '</details>' : pairs(fields.slice(0,5));
        else if (!f.pairs.length) html += '<p>这个对象没有附带数据行。</p>';
      } else if (ctx.clade) {
        var members = ctx.clade.members;
        html += '<p class="read-fact">' + members.slice(0,6).map(function (name) {
          return '<code>' + esc(name) + '</code>';
        }).join(" · ") + (members.length > 6 ? ' 等' : '') + '</p>' + controls +
          btn("inspect","查看选区","read-link","table");
      } else if (ctx.many) {
        html += '<p>已选中一组对象，可继续到工作台查看各行。</p>' + btn("inspect","查看选区","read-link","table");
      } else {
        var hits = data.marks(c, ctx.entity);
        if (hits.length) {
          var member = hits.every(function (hit) { return GlossMembers.contains(hit,ctx.entity); });
          html += member ? '<p>本图有 ' + hits.length + ' 个' + (info.enrichment ? "气泡" : "集合") + '包含这个成员。</p>' :
            '<p>本图中有 ' + hits.length + ' 处匹配。点选其中一处可查看具体数值。</p>';
          var start = ctx.hitStart < hits.length ? ctx.hitStart : 0;
          html += hits.slice(start,start+4).map(function (hit,offset) {
            var row = hit.row || {};
            if (hit.memberSets) return '<button type="button" class="read-example" data-mark="' + esc(hit.element_id) +
              '"><span>' + esc(hit.primary_token || "集合") + '<small class="member-group">' +
              esc(GlossMembers.group(row)) + '</small></span>' + ico("arrow","sm") + '</button>';
            var hint = hit.col_label ? (hit.col_label === ctx.entity ? hit.row_label : hit.col_label) :
              [row[info.x],row[info.y]].filter(function (v) { return v != null && v !== "" && v !== ctx.entity; }).join(" · ");
            if (!hint) hint = (hit.primary_token && hit.primary_token !== ctx.entity) ? hit.primary_token :
              (hits.length === 1 ? "查看数值" : "匹配项 " + (start+offset+1));
            return '<button type="button" class="read-example" data-mark="' + esc(hit.element_id) + '"><span>' +
              esc(hint) + '</span>' + ico("arrow","sm") + '</button>';
          }).join("");
          if (hits.length > 4) html += '<div class="read-nav">' +
            '<button type="button" class="sp-btn" data-hit="-4" ' + (start ? "" : "disabled") + '>上一页</button>' +
            '<small>' + (start+1) + '–' + Math.min(start+4,hits.length) + ' / ' + hits.length + '</small>' +
            '<button type="button" class="sp-btn" data-hit="4" ' + (start+4 < hits.length ? "" : "disabled") + '>下一页</button></div>';
        } else html += '<p>本图没有此对象对应的数据点。</p>';
      }
      if (docked) return html + GlossBench.actions(c,ctx);
      if (data.stale(c)) {
        return html + '<p role="status">研究记录属于另一版数据。请在工作台核对图表版本。</p>' +
          btn("trust","核对图表","read-link","layers");
      }
      var n = ctx.records.length;
      if (n) html += btn("records", (ctx.updated ? "有新记录" : "相关记录") + " · " + n, "read-next","layers");
      else if (!ctx.many && !treeTarget) html += '<div class="read-small read-absent">本图暂无直接关联的记录</div>';
      html += '<div class="read-actions">' + btn("ask","问 AI",n || ctx.clade || treeTarget ? "" : "read-strong","sparkle") +
        btn("comment","写批注",ctx.clade && !treeTarget ? "read-strong" : "","comment") + '</div>';
      return html;
    }

    function records(ctx) {
      var header = '<div class="read-type">相关记录</div><h2>' + esc(ctx.name) + '</h2>';
      return header + ctx.groups.map(function (group,i) {
        var updated = ctx.updated && group.items[0] === ctx.records[0];
        return '<button type="button" class="read-example read-group" data-group="' + i + '">' + ico(group.icon) +
          '<span>' + esc(group.name) + '</span><small>' + (updated ? "有更新 · " : "") +
          group.items.length + ' 条</small>' + ico("arrow","sm") + '</button>';
      }).join("");
    }

    function currentRecord(ctx) {
      var items = ctx.group.items, i = ctx.index;
      function arrow(step, name) {
        return '<button type="button" class="sp-btn" aria-label="' + name + '" title="' + name + '" data-offset="' + step +
          '"' + (items[i+step] ? "" : " disabled") + '>' + ico("arrow","sm") + '</button>';
      }
      return '<div class="read-position"><h2>' + esc(ctx.name) + '</h2>' +
        (items.length > 1 ? '<div class="read-nav">' + arrow(-1,"上一条") + '<span>' + (i + 1) + ' / ' + items.length +
          '</span>' + arrow(1,"下一条") + '</div>' : "") + '</div>' + GlossRecord.render(ctx,items[i]);
    }

    function openRecord(ctx, r, fromMenu) {
      ctx.step = "record";
      ctx.fromMenu = fromMenu;
      ctx.recordKey = GlossRecord.key(r);
      render();
    }

    function question(ctx, info) {
      var f = ctx.mark && data.fact(info, ctx.mark);
      var handoff = f && f.pairs.length ? "我在图中选中了 " + ctx.name + "。" +
        (f.text && f.text !== ctx.name ? "\n" + f.text : "") + "\n" +
        f.pairs.map(function (p) { return p[0] + " = " + p[1]; }).join("，") +
        "。\n这些数据能说明什么？哪些解释还需要验证？" :
        buildAgentHandoffText("请解释这里的数据，区分图中数值、外部依据和未验证的推测。", buildFocusProbe(), state.selectedEntities);
      return '<div class="read-type">问 AI</div><h2>' + esc(ctx.name) + '</h2><p>' +
        (state.liveServer ? '问题和选区将写入本地工作区，供已连接的 Agent 读取。' : '当前为离线模式。复制后，粘贴到你的 AI 对话中。') +
        '</p><textarea class="textarea" id="read-question" aria-label="编辑问题">' + esc(drafts.has(ctx.key) ? drafts.get(ctx.key) : handoff) +
        '</textarea>' + btn("send",state.liveServer ? "提交到本地工作区" : "复制问题","read-strong",state.liveServer ? "send" : "copy") +
        '<p id="read-status" role="status"></p>';
    }

    async function send(c, ctx, b) {
      var field = panel.querySelector("#read-question"), status = panel.querySelector("#read-status");
      var text = field.value.trim();
      if (!text) { status.textContent = "请先写下问题。"; field.focus(); return; }
      b.disabled = true;
      try {
        if (state.liveServer) {
          var result = await GlossDataAdapter.apiPostJson("/api/inbox", {
            figure_id:c.figure_id, prompt:text, entities:state.selectedEntities.slice(), box_pt:state.brushedBoxPt
          });
          if (!result.ok || !result.request) throw new Error("write failed");
          var ws = c.workspace;
          if (!Array.isArray(ws.agent_inbox)) ws.agent_inbox = [];
          if (!ws.agent_inbox.some(function (q) { return q.request_id === result.request.request_id; })) ws.agent_inbox.push(result.request);
          drafts.delete(ctx.key);
          if (page === ctx && (state.reading || inDock()) && ctx.step === "ask" && field.isConnected) {
            openRecord(ctx,{kind:"request",entry:result.request},false);
          }
          showToast("已加入本地工作区，等待 Agent 处理");
        } else {
          await navigator.clipboard.writeText(text);
          status.textContent = "已复制，可以粘贴到 AI 对话中。";
        }
      } catch (e) {
        status.textContent = state.liveServer ? "写入失败，问题已保留。请重试。" : "浏览器未允许复制。已选中问题，请手动复制。";
        field.focus();
        field.select();
      } finally {
        b.disabled = false;
        if (status.isConnected && status.textContent) status.scrollIntoView({block:"nearest"});
      }
    }

    // Move the one guide between the reading layout and the inspector. Keep
    // question drafts, record IDs, previews and their listeners in one place.
    function inDock() {
      return panel && panel.parentElement?.id === "dock-scroll" && state.dockOpen &&
        state.dockTab === "inspect" && GlossBench.canInspect();
    }
    function inspect(container) {
      if (panel.parentNode !== container) container.appendChild(panel);
      panel.hidden = false;
      panel.setAttribute("aria-label","检视");
      render();
    }
    function render() {
      var c = getActiveCrystal();
      var docked = inDock();
      if (!c || (!state.reading && !docked)) return;
      var info = c._sceneLoaded && data.describe(c);
      var entity = state.selectedEntities[0] || "";
      var clade = state.activeClade?.figId === c.figure_id ? state.activeClade : null;
      var many = state.selectedEntities.length > 1 || state.brushedMarks.length > (docked ? 0 : 1) || clade;
      var mark = state.selectedMark;
      var key = JSON.stringify([state.wsId, c.figure_id, c.capture_id, state.selectedEntities, mark && mark.elementId, state.brushedBoxPt, clade?.nodeKey]);
      var reset = !page || page.key !== key || page.crystal !== c || page.docked !== docked;
      if (reset) {
        var sameSelection = page && page.key === key && page.crystal === c;
        page = { key:key, crystal:c, docked:docked, step:sameSelection ? page.step : "summary",
          members:sameSelection && page.members,
          recordKey:sameSelection && page.recordKey, fromMenu:sameSelection && page.fromMenu };
      }
      var ctx = page;
      ctx.entity = entity;
      ctx.mark = mark;
      ctx.clade = clade;
      ctx.many = many;
      ctx.setMark = !many && GlossMembers.source(mark);
      if (ctx.step === "members" && !ctx.setMark?.memberSets.includes(ctx.members?.set)) ctx.step = "summary";
      if (origin && (origin.target !== c || origin.name !== entity || many ||
          state.crystals[origin.page.crystal.figure_id] !== origin.page.crystal)) origin = null;
      ctx.name = clade ? "这支有 " + clade.nMembers + " 个成员" :
        many ? "选中 " + (state.brushedMarks.length || state.selectedEntities.length) + " 项" :
        (ctx.setMark && (ctx.setMark.primary_token || "成员集合") || entity || mark && (mark.rowLabel || mark.elementId) || "");
      ctx.records = !many && ctx.name ? data.related(c,entity,mark && mark.elementId) : [];
      ctx.groups = data.recordGroups(ctx.records);
      if (ctx.step !== "members" && (data.stale(c) || (["records","record"].includes(ctx.step) && !ctx.records.length))) ctx.step = "summary";
      // Keep the same item in view when a new message arrives ahead of it.
      if (ctx.step === "record") {
        ctx.group = ctx.groups.find(function (g) { return g.items.some(function (r) { return GlossRecord.key(r) === ctx.recordKey; }); });
        if (ctx.group) ctx.index = ctx.group.items.findIndex(function (r) { return GlossRecord.key(r) === ctx.recordKey; });
        else ctx.step = "records";
      }
      if (mark && mark.figId === c.figure_id) {
        // Opening a different category must not dismiss a new reply.
        var seen = bookmark(c, mark, ctx.step === "record" && ctx.group.items[ctx.index] === ctx.records[0]);
        ctx.updated = seen && ctx.records.length && ctx.records[0].time > seen;
      }
      var backLabel = ctx.step === "summary" ? "返回全图" : ctx.step === "record" && ctx.fromMenu ? "返回相关记录" : "返回选中项";
      if (ctx.step === "members") backLabel = info.enrichment ? "返回气泡详情" : "返回集合详情";
      if (ctx.step === "summary" && origin) backLabel = "返回图 " + (state.figureOrder.indexOf(origin.page.crystal.figure_id)+1) + " 的成员列表";
      var back = ctx.name && (!docked || ctx.step !== "summary" || origin) ? btn("back",backLabel,"read-back","arrow") : "";
      if (ctx.step === "summary" && state.returnGraph === state.selectedEntities && (!docked || state.stageFigIds.length === 1)) {
        back = btn("graph","返回关系图","read-back","arrow");
      }
      var content;
      if (!c._sceneLoaded) content = "<p>正在载入图表…</p>";
      else if (!ctx.name) content = docked ? GlossBench.overview(c,info) : overview(c,info);
      else if (ctx.step === "members") content = GlossMembers.render(ctx);
      else if (ctx.step === "records") content = records(ctx);
      else if (ctx.step === "record") content = currentRecord(ctx);
      else if (ctx.step === "ask") {
        if (!reset && panel.querySelector("#read-question")) return;
        content = question(ctx,info);
      }
      else if (docked && many) content = GlossBench.batch(c,ctx);
      else content = selection(c,info,ctx,docked);
      var html = back + '<div class="read-body">' + content + '</div>';
      // An engine update may be unrelated to this selection. Do not take
      // focus from an in-progress question, search, or opened source.
      if (!reset && ctx.html === html) {
        if (ctx.step === "members") GlossMembers.sync(ctx);
        return;
      }
      var wasInside = panel.contains(document.activeElement);
      var query = !reset && panel.querySelector("#read-search")?.value;
      var opened = new Set();
      var sameStep = !reset && ctx.step === ctx.lastStep && ctx.recordKey === ctx.lastRecordKey;
      var scroll = panel.scrollTop;
      if (sameStep) panel.querySelectorAll("details[open]").forEach(function (d) { opened.add(d.dataset.record); });
      ctx.lastStep = ctx.step;
      ctx.lastRecordKey = ctx.recordKey;
      ctx.html = html;
      GlossMembers.sync(ctx);
      highlight(null);
      panel.innerHTML = html;
      if (typeof GlossTreeAnnotations !== "undefined") GlossTreeAnnotations.bind(panel,c);
      if (opened.size) panel.querySelectorAll("details").forEach(function (d) { d.open = opened.has(d.dataset.record); });
      panel.scrollTop = sameStep ? scroll : 0;
      lookup(c,info);
      if (ctx.step === "members") GlossMembers.bind(panel,ctx);
      var field = panel.querySelector("#read-question");
      if (field) {
        field.oninput = function () { drafts.set(key,field.value); };
        field.onkeydown = function (e) {
          if (e.key === "Escape" && !e.isComposing) { e.stopPropagation(); backOne(); }
        };
      }
      var search = panel.querySelector("#read-search");
      if (query && search) { search.value = query; search.oninput(); }
      var heading = panel.querySelector(".read-entry h3") || panel.querySelector("h2");
      if (heading) heading.tabIndex = -1;
      if (wasInside) {
        var target = field || (query && search) || heading;
        if (target) target.focus({preventScroll:true});
      }
      panel.onclick = function (e) {
        var b = e.target.closest("button");
        if (!b || !panel.contains(b)) return;
        if (b.dataset.treeJump) return GlossTreeAnnotations.jump(c,b.dataset.treeJump);
        if (b.hasAttribute("data-set")) return openMembers(Number(b.dataset.set));
        if (ctx.step === "members" && !b.dataset.read) return GlossMembers.act(ctx,b,render,visit);
        if (docked && b.dataset.bench) return GlossBench.act(c,b);
        if (b.dataset.hit) {
          ctx.hitStart = (ctx.hitStart || 0) + Number(b.dataset.hit);
          render();
          return;
        }
        if (b.classList.contains("read-entity")) return GlossRecord.preview(panel,c,b);
        if (b.hasAttribute("data-close-preview")) return GlossRecord.closePreview(panel,true);
        if (b.hasAttribute("data-copy-name")) return GlossReferences.copyName(b);
        if (b.hasAttribute("data-example")) {
          var last = bookmark(c);
          var m = last ? last.mark : info.examples[Number(b.dataset.example)];
          if (m) pick(c,m.primary_token,m);
          return;
        }
        if (b.hasAttribute("data-thread")) {
          openCommentThreadPopover(c.figure_id, b.dataset.thread);
          return;
        }
        if (b.hasAttribute("data-group")) {
          openRecord(ctx,ctx.groups[Number(b.dataset.group)].items[0],true);
          return;
        }
        if (b.hasAttribute("data-offset")) {
          openRecord(ctx,ctx.group.items[ctx.index + Number(b.dataset.offset)],ctx.fromMenu);
          return;
        }
        if (b.hasAttribute("data-mark")) {
          var hit = c.elMeta[b.dataset.mark];
          if (hit) pick(c,hit.memberSets ? hit.primary_token : ctx.entity,hit);
          return;
        }
        switch (b.dataset.read) {
          case "graph": state.graphForceAlertsOpen = false; setActiveSurface("figure-graph"); break;
          case "back": backOne(true); break;
          case "inspect": workbench("inspect"); break;
          case "trust": openTrustModal(); break;
          case "comments": workbench("comments"); break;
          case "ask": ctx.step = "ask"; render(); break;
          case "records":
            if (ctx.groups.length === 1) openRecord(ctx,ctx.groups[0].items[0],false);
            else { ctx.step = "records"; render(); }
            break;
          case "send": send(c,ctx,b); break;
          case "comment":
            comment(c);
            break;
        }
      };
    }

    function comment(c) {
      var mark = state.selectedMark, el = mark && c.elMeta[mark.elementId];
      openCommentComposer(c.figure_id,cladeCommentAnchor(c) || {kind: el ? "element" : state.brushedBoxPt ? "region" : "figure",
        entities:state.selectedEntities.slice(0,20), point_pt:el && el.center, box_pt:state.brushedBoxPt,
        element_ids:el ? [mark.elementId] : state.brushedMarks.slice(0,40).map(function (m) { return m.elementId; })});
    }
    function backOne(viaButton) {
      if (!viaButton && GlossRecord.closePreview(panel,true)) return;
      if (!viaButton && page?.step === "members" && page.members.name && !panel.querySelector("#member-options")?.offsetWidth) {
        page.members.name = "";
        render();
        panel.scrollTop = 0;
        return;
      }
      if (origin && page?.step === "summary") return returnToSet();
      if (!page || page.step === "summary") clearSelection();
      else {
        page.step = page.step === "record" && page.fromMenu ? "records" : "summary";
        page.recordKey = null;
        render();
      }
    }
    return { sync:sync, render:render, workbench:workbench, back:backOne, pick:pick, inspect:inspect, comment:comment,
      openMembers:openMembers, inDetail:function () { return inDock() && page && (page.step !== "summary" || !!origin); } };
  })();
