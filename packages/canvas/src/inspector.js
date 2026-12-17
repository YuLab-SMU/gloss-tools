  // The workbench shares the reader's object/record navigation. Figure-wide
  // checks and interactive analyses have their own destination in the dock.
  var GlossBench = (function () {
    var esc = escHtml, data = GlossReadingData;
    function active() {
      return !!state.activeFigId && state.activeSurface === "workbench" && state.uiMode === "review" &&
        !state.reading && !state.isEmbedded && !state.focusFullscreen && resolveEffectiveChromeMode() === "full";
    }
    function canInspect() {
      return active() && state.inspectSubTab === "selection" && !state.selectedTextEl && !state.selectedCalloutId &&
        !state.activeClade && (!state.brushedBoxPt || state.brushedMarks.length > 0);
    }
    function caption(c, fallback) {
      var kind = c._sceneLoaded && data.describe(c).kind;
      if (kind && !state.figureOrder.some(function (fid) {
        var other = state.crystals[fid];
        return other !== c && other?._sceneLoaded && data.describe(other).kind === kind;
      })) return kind;
      return fallback || getLiveDisplayName(c);
    }
    function columns(c,cols) {
      if (!c._sceneLoaded) return cols;
      var info = data.describe(c);
      var first = info.enrichment ? ["Description","Cluster","GeneRatio","p.adjust","Count"] :
        info.network ? ["label","name",".isCategory","size"] : [cols[0],info.x,info.y];
      return Array.from(new Set(first.filter(function (k) { return k && cols.includes(k); }).concat(cols)));
    }
    function hover(c,m,payload) {
      if (state.calloutTool || state.showTechFields) return payload;
      if (m.semantic_role === "data_label") {
        var name = _resolveDataLabelEntity(c,m);
        var hits = data.marks(c,name);
        if (hits.length !== 1) return {title:name || m.text,dotColor:m.fill};
        m = hits[0];
      }
      if (m.semantic_role !== "data_mark" || m.unresolvedPoint) return {title:payload.title,dotColor:payload.dotColor};
      if (m.memberSets) {
        var group = GlossMembers.group(m.row);
        var count = m.memberSets.length === 1 ? GlossMembers.count(m.memberSets[0]) : m.memberSets.length + " 组成员";
        return { title:m.primary_token || "成员集合", dotColor:m.fill || payload.dotColor,
          kvs:group ? [["分组",group]] : [], badge:"点击查看 " + count };
      }
      var f = data.fact(data.describe(c),data.asMark(c,m));
      return { title: m.col_label ? f.text : m.primary_token || payload.title,
        dotColor: m.fill || payload.dotColor, kvs: f.pairs.filter(function (p) {
          return String(p[1]).length < 24;
        }).slice(0,2) };
    }
    function footer(inspect,count) {
      var name = GlossMembers.activeName() || (count === 1 && state.selectedEntities[0]);
      var label = name || (count ? "已选 " + count + " 项" : "查找对象");
      inspect.innerHTML = ico(count ? "sliders" : "search","sm") + "<span>" + esc(label) + "</span>";
      var actions = document.getElementById("wb-shortcuts");
      if (!actions) {
        actions = document.createElement("div");
        actions.id = "wb-shortcuts";
        actions.innerHTML = '<button class="sp-btn" type="button" data-to="analysis">' + ico("sliders","sm") +
          '分析</button><button class="sp-btn" type="button" data-to="diff">' + ico("splitH","sm") + '并排看图</button>';
        inspect.after(actions);
        actions.onclick = function (e) {
          var b = e.target.closest("[data-to]");
          if (!b) return;
          state.benchRevision = false;
          if (window.innerWidth < 860) state.railOpen = false;
          GlossReader.workbench(b.dataset.to);
        };
      }
      actions.lastElementChild.hidden = state.figureOrder.length < 2;
      var clear = document.getElementById("wb-clear-threshold");
      if (!clear) {
        clear = document.createElement("button");
        clear.id = "wb-clear-threshold";
        clear.type = "button";
        clear.className = "sp-btn active";
        clear.innerHTML = "重置阈值" + ico("undo","sm");
        actions.after(clear);
      }
      var specs = getActiveLivingSpec()?.selections || {};
      var ids = Object.keys(state.grammarCutoffValues).filter(function (id) {
        var s = specs[id];
        return s?.trigger === "cutoff_gate" && s.bind && (!s.bind.figure || s.bind.figure === state.activeFigId) &&
          state.grammarCutoffValues[id] !== Number(s.init);
      });
      clear.hidden = !ids.length;
      clear.onclick = function () {
        ids.forEach(function (id) {
          if (isFinite(specs[id].init)) state.grammarCutoffValues[id] = Number(specs[id].init);
          else delete state.grammarCutoffValues[id];
        });
        updateAllStageHighlights();
        renderDock();
      };
    }
    // Use the actual bound table rows. Name search alone can accidentally
    // select another node or include all rows in a matching group.
    function selectedRows(c,rows) {
      if (!c || c !== getActiveCrystal()) return [];
      var picked = new Set();
      if (state.selectedMark?.row) picked.add(state.selectedMark.row);
      else if (state.brushedMarks.length) state.brushedMarks.forEach(function (m) { if (m.row) picked.add(m.row); });
      else if (!state.selectedMark) state.selectedEntities.forEach(function (ent) {
        data.marks(c,ent).forEach(function (m) { if (m.row) picked.add(m.row); });
      });
      return picked.size ? rows.filter(function (row) { return picked.has(row); }) : [];
    }
    function tableFilter(c,sourceRows,apply) {
      var button, only = false, visible = sourceRows;
      function sync(request,reset) {
        var matches = button ? selectedRows(c,sourceRows) : [];
        only = request && matches.length > 0;
        if (button) {
          button.hidden = !matches.length;
          button.setAttribute("aria-pressed", String(only));
          button.textContent = only ? "查看全部" : "只看选中";
        }
        var next = only ? matches : sourceRows;
        if (!reset && (next === visible || (only && visible !== sourceRows && next.length === visible.length &&
          next.every(function (row,i) { return visible[i] === row; })))) return;
        visible = next;
        apply(next,only,reset);
      }
      return {
        bind:function (b) {
          button = b;
          if (b) b.onclick = function () { sync(!only,true); };
          sync(only,false);
        },
        focus:function () { sync(true,true); },
        refresh:function () { sync(only,false); }
      };
    }
    function heading(name) {
      return '<div class="wb-heading"><h2 aria-live="polite">' + esc(name) + '</h2>' +
        '<button type="button" id="btn-clr-sel" data-bench="clear">清除选择</button></div>';
    }
    function values(pairs) {
      var compact = pairs.length === 2 && pairs.every(function (pair) { return String(pair[1]).length <= 10; });
      return '<dl class="wb-values' + (compact ? ' wb-pair' : '') + '">' + pairs.map(function (pair) {
        return '<div><dt>' + esc(pair[0]) + '</dt><dd>' + esc(pair[1]) + '</dd></div>';
      }).join('') + '</dl>';
    }
    function fields(rows) {
      return '<details class="wb-fields" data-record="fields"><summary>原始字段 <small>' + rows.length +
        '</small>' + ico("chevDown","sm") + '</summary><dl>' + rows.map(function (row) {
          return '<div><dt>' + esc(row[0]) + '</dt><dd><code>' + esc(row[1]) + '</code>' +
            '<button type="button" data-copy-name aria-label="复制 ' + esc(row[0]) + ' 的值">' +
            ico("copy","sm") + '</button></dd></div>';
        }).join('') + '</dl></details>';
    }
    function link(action,icon,label,hint) {
      return '<button type="button" class="wb-link" data-bench="' + action + '">' + ico(icon) + '<span>' +
        esc(label) + '</span><small>' + esc(hint || "") + '</small>' + ico("arrow","sm") + '</button>';
    }
    function overview(c,info) {
      var searchable = Object.keys(c.entityToMarks).length || c.dropXray?.dropped_records?.length;
      return '<h2>查看图中对象</h2><p>点选一个对象看数值，或用框选比较多个对象。</p>' +
        (searchable ? '<div class="read-lookup">' + ico("search") +
          '<input type="search" autocomplete="off" id="read-search" aria-label="在当前图中查找" placeholder="查找' +
          (info.unit === "基因" ? "基因" : "图中对象") + '"></div><div id="read-results"></div>' : '') +
        '<div class="read-start">' + link("brush","boxSelect","框选数据","B") +
        (c.primaryTableId ? link("table","table","查看数据表","D") : '') +
        link("analysis","sliders","分析与核验") + '</div>';
    }
    function matchLabel(other, entity) {
      if (!entity || !other._sceneLoaded) return "";
      var hits = data.marks(other,entity);
      if (!hits.length) return "";
      var info = data.describe(other);
      if (hits.every(function (m) { return GlossMembers.contains(m,entity); })) {
        return hits.length + (info.enrichment ? " 个气泡" : " 个集合") + "含该成员";
      }
      if (info.network) return hits.length + " 个节点";
      if (hits.every(function (m) { return m.col_label && m.row_label; })) return hits.length + " 个格子";
      return hits.length + " 处匹配";
    }
    function figures(c,entity,all) {
      return state.figureOrder.map(function (fid,i) {
        var other = state.crystals[fid];
        if (!other || other === c) return "";
        var hint = matchLabel(other,entity);
        if (!hint && !all) return "";
        var pinned = state.stageFigIds.includes(fid);
        return '<button class="wb-match" type="button" data-bench="pin" data-figure="' + esc(fid) +
          '" aria-pressed="' + pinned + '" title="' + esc(getLiveDisplayName(other,true)) + '">' +
          '<span>图 ' + (i+1) + ' · ' + esc(caption(other)) + (hint ? '<em>' + esc(hint) + '</em>' : '') + '</span><small>' + ico(pinned ? "close" : "splitH","sm") +
          (pinned ? '移出' : '并排') + '</small></button>';
      }).join("");
    }
    function discuss() {
      return '<div class="read-actions">' +
        '<button class="read-action" type="button" id="btn-mark-cmt" data-read="comment">' + ico("comment","sm") + '写批注</button>' +
        '<button class="read-action" type="button" id="btn-ask-agent" data-read="ask">' + ico("sparkle","sm") + '问 AI</button></div>';
    }
    function batch(c,ctx) {
      var names = state.selectedEntities, rows = state.brushedMarks.filter(function (m) { return m.row; });
      var missing = state.brushedMarks.length - rows.length;
      return heading(ctx.name) + (missing ? '<p role="status">' + missing + ' 项没有对应的数据行。</p>' : '') +
        discuss() + '<div class="wb-links">' +
        (rows.length ? link("rows","table","查看框选数据",rows.length + " 行") :
          c.primaryTableId ? link("table","table","在数据表中查看") : '') +
        link("analysis","sliders","分析选区") + '</div>' +
        (names.length ? '<details class="wb-fields" data-record="members"><summary>逐项查看' +
          ico("chevDown","sm") + '</summary>' + names.slice(0,30).map(function (name) {
            return '<button type="button" class="read-example" data-bench="pick" data-name="' + esc(name) + '">' +
              esc(name) + ico("arrow","sm") + '</button>';
          }).join("") + (names.length > 30 ? '<small>仅列出前 30 项</small>' : '') + '</details>' : '');
    }
    function actions(c,ctx) {
      var count = ctx.records.length;
      var records = data.stale(c) ? '<p role="status">记录属于另一版数据，请先核对图表版本。</p>' + link("trust","shield","核对图表") :
        count ? '<button class="wb-link" type="button" data-read="records">' + ico("layers") +
          '<span>相关记录</span><small>' + (ctx.updated ? "有更新 · " : "") + count + ' 条</small>' + ico("arrow","sm") + '</button>' : '';
      var links = ctx.setMark ? "" : figures(c,ctx.entity,false);
      return discuss() +
        '<div class="wb-links">' + records + (c.primaryTableId ? link("table","table","在数据表中查看") : "") + '</div>' +
        (links ? '<section class="wb-matches"><h3>在其他图中查看</h3>' + links + '</section>' : "");
    }
    function act(c,b) {
      switch (b.dataset.bench) {
        case "clear": clearSelection(); break;
        case "pick": GlossReader.pick(c,b.dataset.name); break;
        case "rows":
          var rows = state.brushedMarks.map(function (m) { return m.row; }).filter(Boolean);
          if (rows.length) GlossDataGrid.openFullscreenTableModal(c,c.primaryTableId,
            {rows:rows,cols:Object.keys(rows[0]),title:"框选数据 · " + rows.length + " 行"});
          break;
        case "table":
          var row = state.selectedMark?.row;
          state.activeTableId = (row && Object.keys(c.tables).find(function (id) {
            return c.tables[id].rows?.includes(row);
          })) || c.primaryTableId;
          toggleStageTable(true);
          if (state.selectedEntities.length || row) stageTable?.ctrl.selection?.focus();
          break;
        case "pin": toggleStagePin(b.dataset.figure); break;
        case "single": state.stageFigIds = [c.figure_id]; renderAll(); break;
        case "revision": state.benchRevision = true; renderDock(); break;
        case "analysis": navigate("analysis"); break;
        case "trust": openTrustModal(); break;
        case "brush":
          if (window.innerWidth < 860) document.getElementById("btn-dock-close").click();
          setStageTool("brush");
          break;
      }
    }
    function navigate(tab,sub) {
      state.dockTab = tab;
      state.inspectSubTab = sub || "selection";
      renderDock();
      var target = document.querySelector("#dock-scroll .wb-return") || document.querySelector("#dock-tabs .active");
      if (target) target.focus({preventScroll:true});
    }

    var tools = {
      "pack-dendro-clade:card": ["查看分支成员", "gitBranch"],
      "pack-funnel-xray:card": ["哪些数据没有画出来？", "eye"],
      "pack-dist-contrast:cutoff-controls": ["按阈值高亮", "sliders"],
      "pack-dist-contrast:group-card": ["比较选区与全图", "boxSelect"],
      "pack-epistemic-balance:card": ["查看假说和证据", "bookOpen"],
      "pack-entity-metro:card": ["追踪跨图关联", "splitH"],
      "pack-graph-alerts:card": ["检查跨图差异", "gitBranch"],
      "pack-loop-convergence:card": ["查看上次反馈", "comment"],
      "pack-matrix-2d:parallel-profile": ["比较行列数值", "table"],
      "pack-unentangle-facets:card": ["分面查看", "layers"]
    };
    function analysis(c,host) {
      var group = document.createElement("section");
      group.className = "wb-analysis";
      var n = state.brushedMarks.length || state.selectedEntities.length;
      var title = GlossMembers.focusName() || (n > 1 ? "已选 " + n + " 项" : state.selectedEntities[0] || "图 " + (state.figureOrder.indexOf(c.figure_id)+1));
      group.innerHTML = '<h2>' + esc(title) + '</h2>';
      renderGrammarContextRailCards(c,group,function (plg,node) {
        var tool = tools[plg.id] || [plg.title || "其他分析","sliders"];
        var box = document.createElement("details");
        box.innerHTML = '<summary>' + ico(tool[1]) + '<span>' + esc(tool[0]) + '</span>' + ico("chevDown","sm") + '</summary>';
        if (plg.id === "pack-epistemic-balance:card") box.className = "wb-research";
        group.appendChild(box);
        box.appendChild(node);
        box.open = state.benchTool === plg.id;
        box.ontoggle = function () {
          if (!box.isConnected) return;
          if (box.open) {
            state.benchTool = plg.id;
            if (box.classList.contains("wb-research")) host.scrollTop = 0;
            for (var el of group.children) if (el !== box && el.tagName === "DETAILS") el.open = false;
          } else if (state.benchTool === plg.id) state.benchTool = null;
        };
      });
      var sources = document.createElement("div");
      sources.innerHTML = '<h3>数据来源</h3>' +
        (Object.keys(c.tables).length ? link("table","table","浏览各张表") : "") +
        (c.sources.length ? link("source","code","绘图代码") : "") + link("trust","shield","图表核验");
      sources.onclick = function (event) {
        var b = event.target.closest("[data-bench]");
        if (b) navigate("inspect",b.dataset.bench);
      };
      group.appendChild(sources);
      host.appendChild(group);
    }
    function compare(c,host) {
      if (state.benchRevision) {
        backLink(host,"diff");
        renderDiffTab(host);
        return;
      }
      var section = document.createElement("section");
      var ent = state.selectedEntities.length === 1 ? state.selectedEntities[0] : "";
      section.className = "wb-analysis wb-compare";
      section.innerHTML = '<h2>并排看图</h2><p>当前是图 ' + (state.figureOrder.indexOf(c.figure_id)+1) +
        ' · ' + esc(caption(c)) + '</p>' + (ent ? '<p>在其他图中查找 <strong>' + esc(ent) + '</strong></p>' : '') +
        figures(c,ent,true) + (state.stageFigIds.length > 1 ? link("single","fit","只看当前图") : '') +
        '<h3>版本核对</h3>' + link("revision","gitBranch","查看修订明细");
      section.onclick = function (event) {
        var b = event.target.closest("[data-bench]");
        if (b) act(c,b);
      };
      host.appendChild(section);
    }
    function firstComment(c,host) {
      var view = document.createElement("section");
      view.className = "wb-analysis";
      var count = state.brushedMarks.length || state.selectedEntities.length;
      var name = count > 1 ? count + " 个对象" : state.selectedEntities[0];
      view.innerHTML = '<h2>还没有批注</h2><p>' + (name ? '当前选中 <strong>' + esc(name) + '</strong>。' :
        '可以给整张图写批注，也可以先点选图中的对象。') + '</p>' +
        link("comment","comment",name || state.selectedMark || state.brushedBoxPt ? "给选中项写批注" : "给这张图写批注") +
        (state.liveServer ? link("import","fileText","导入批注") : "");
      view.onclick = function (e) {
        var b = e.target.closest("[data-bench]");
        if (!b) return;
        if (b.dataset.bench === "import") document.getElementById("inp-review-import").click();
        else GlossReader.comment(c);
      };
      host.appendChild(view);
    }
    function backLink(host,tab) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "wb-return";
      b.innerHTML = ico("arrow","sm") + (tab === "diff" ? "返回并排看图" : "返回分析");
      b.onclick = function () { state.benchRevision = false; navigate(tab || "analysis"); };
      host.appendChild(b);
    }
    return { active:active, canInspect:canInspect, caption:caption, columns:columns, tableFilter:tableFilter, hover:hover, footer:footer,
      heading:heading, values:values, fields:fields,
      overview:overview, actions:actions, act:act, analysis:analysis, backLink:backLink,
      batch:batch, compare:compare, firstComment:firstComment };
  })();
