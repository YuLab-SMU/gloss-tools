  // Object relationships are projections of real rows. The older graph's
  // label-keyed set_to_members conflates conditions, so it cannot supply them.
  var GlossRelations = (function () {
    var esc = escHtml, memo = new WeakMap(), projects = new WeakMap();
    function index() {
      var sets = [], names = new Map(), parents = new Map(), perFigure = new Map();
      state.figureOrder.forEach(function (fid) {
        var c = state.crystals[fid];
        if (!c || c._sceneLoaded === false) return;
        // The lookup is per scene. A local-engine load replaces the scene.
        var cached = memo.get(c);
        if (!cached || cached.scene !== c.elMeta) {
          var tokens = new Set(), rows = [];
          Object.values(c.elMeta).forEach(function (m) {
            if (m.semantic_role !== "data_mark" || m.unresolvedPoint) return;
            if (m.memberSets) {
              m.memberSets.forEach(function (set) {
                rows.push({c:c, m:m, set:set, title:m.primary_token || set.field, group:GlossMembers.group(m.row)});
                set.values.forEach(function (v) { tokens.add(v); });
              });
            } else if (m.row_label) tokens.add(m.row_label);
            else if (m.primary_token && !(m.primary_token === m.row?.row_name && /^\d+$/.test(m.primary_token))) {
              tokens.add(m.primary_token);
            }
          });
          (c.dropXray?.dropped_records || []).forEach(function (r) {
            if (r.reason === "oob" && r.entity) tokens.add(r.entity);
          });
          cached = {scene:c.elMeta, tokens:tokens, rows:rows};
          memo.set(c,cached);
        }
        cached.rows.forEach(function (s) {
          sets.push(s);
          s.set.values.forEach(function (v) {
            if (!parents.has(v)) parents.set(v,[]);
            parents.get(v).push(s);
          });
        });
        perFigure.set(fid,cached.tokens.size);
        cached.tokens.forEach(function (v) {
          if (!names.has(v)) names.set(v,[]);
          names.get(v).push(fid);
        });
      });
      // A compiled figure can have named rows or samples but no vector
      // element per value (for instance a raster heatmap). Keep these
      // searchable without turning the project index into spatial hits.
      var unplaced = new Map();
      Object.entries(state.envelope?.semantic_graph?.entity_meta || {}).forEach(function ([name,meta]) {
        if (!name || !["feature","subject","entity"].includes(meta?.role) || !Array.isArray(meta.direct)) return;
        meta.direct.forEach(function (fid) {
          if (!perFigure.has(fid)) return;
          if (!names.has(name)) names.set(name,[]);
          if (names.get(name).includes(fid)) return;
          names.get(name).push(fid);
          perFigure.set(fid,perFigure.get(fid)+1);
          if (!unplaced.has(fid)) unplaced.set(fid,new Set());
          unplaced.get(fid).add(name);
        });
      });
      return {sets:sets, names:names, parents:parents, perFigure:perFigure, unplaced:unplaced};
    }
    function current(idx, initial) {
      var mark = GlossMembers.source(state.selectedMark);
      var name = GlossMembers.focusName();
      var set = GlossMembers.activeSet();
      var rows = mark ? idx.sets.filter(function (s) { return s.m === mark && (!set || s.set === set); }) : [];
      if (initial && !mark && !name && !state.liveServer) {
        var start = document.documentElement.dataset, qs = new URLSearchParams(location.search);
        var fid = qs.get("fig") || start.startFigure;
        var eid = qs.get("members") || (fid === start.startFigure && start.startMembers);
        if (eid && fid) rows = idx.sets.filter(function (s) { return s.c.figure_id === fid && s.m.element_id === eid; });
      }
      if (rows.length === 1) return {source:rows[0], name:rows[0].set.values.includes(name) ? name : ""};
      if (rows.length > 1) return {browse:"sets", subset:rows};
      if (name && idx.names.has(name)) return {name:name};
      if (name) {
        var found = idx.sets.filter(function (s) { return s.title === name; });
        if (found.length) return {browse:"sets", subset:found};
      }
      return null;
    }
    function figure(c) {
      return "图 " + (state.figureOrder.indexOf(c.figure_id)+1) + " · " + GlossBench.caption(c);
    }
    function locationLabel(s) {
      var row = s.m.row;
      if (row._row_id) return "行号 " + row._row_id;
      var rows = s.c.tables?.[s.c.primaryTableId]?.rows;
      var index = rows ? rows.indexOf(row) : -1;
      return index < 0 ? "图元 " + s.m.element_id : "第 " + (index+1) + " 行";
    }
    function subtitle(s) {
      return [s.group, s.m.memberSets.length > 1 ? s.set.field : "", locationLabel(s)].filter(Boolean).join(" · ");
    }
    function project(c,source,name) {
      if (c._sceneLoaded === false) return {pending:true, caption:"待载入"};
      var r = GlossMembers.report(c,{name:name, set:source?.set});
      if (r.plotted) r.caption = name ? GlossMembers.detail(c,r.marks) : r.plotted + " / " + source.set.values.length + " 个成员";
      else r.caption = r.outside ? "" : "未匹配";
      if (r.outside) r.warning = name ? "越界未画出" : r.outside + " 个越界";
      return r;
    }
    function listSet(s,i) {
      return '<button type="button" data-rel-set="' + i + '"><span><b>' + esc(s.title) +
        '</b><small>' + esc([figure(s.c),subtitle(s)].filter(Boolean).join(" · ")) +
        '</small></span><span>' + esc(GlossMembers.count(s.set)) + '</span>' + ico("arrow","sm") + '</button>';
    }
    function listName(name,figs,selected) {
      return '<button type="button" data-rel-name="' + esc(name) + '" aria-pressed="' + (name === selected) + '"><b>' + esc(name) + '</b><span>' +
        figs.length + ' 张图</span>' + ico("arrow","sm") + '</button>';
    }
    function back(text) {
      return '<button class="rl-back" data-rel="back" type="button">' + ico("arrow","sm") + esc(text) + '</button>';
    }
    function openFigure(c,name,m,opts) {
      if (opts.embedded) {
        if (name) setSelection([name],{mark:m ? GlossReadingData.asMark(c,m) : null});
        state.returnGraph = state.selectedEntities;
        return opts.onOpenFigure(c.figure_id);
      }
      activateFigureContext(c.figure_id);
      state.stageFigIds = [c.figure_id];
      state.zoom = 1;
      state.panX = state.panY = 0;
      state.workbenchRequested = true;
      state.dockOpen = true;
      state.dockTab = "inspect";
      state.inspectSubTab = "selection";
      syncDefaultArtifactSlots();
      var hits = m || !name ? [] : GlossMembers.matches(c,name);
      if (hits.length === 1 && !hits[0].memberSets) m = hits[0];
      setSelection(name ? [name] : [],{mark:m ? GlossReadingData.asMark(c,m) : null});
      state.returnGraph = state.selectedEntities;
      setActiveSurface("workbench");
    }

    // The figure graph and the object tracker share one selection. A row
    // pins its exact source mark, even if the name belongs to many sets.
    function reportsFor(idx, source, name) {
      var reports = new Map();
      state.figureOrder.forEach(function (fid) {
        var c = state.crystals[fid];
        if (!c) return;
        var r;
        if (c === source?.c) {
          r = {source:true, marks:[source.m], caption:name ? "所选集合含 " + name : "当前集合 · " + GlossMembers.count(source.set)};
        } else if (c._sceneLoaded === false) r = {pending:true, caption:"载入图表"};
        else if (name || source) {
          r = project(c,source,name);
          var unplaced = idx.unplaced.get(fid);
          if (unplaced && !r.plotted && !r.outside && name && unplaced.has(name)) {
            r.unplaced = true;
            r.caption = "有记录，未定位";
          } else if (unplaced && !name) {
            var nUnplaced = source.set.values.filter(function (n) { return unplaced.has(n); }).length;
            if (nUnplaced) {
              if (!r.plotted) r.caption = "";
              r.warning = [r.warning,nUnplaced + " 个未定位"].filter(Boolean).join(" · ");
            }
          }
        }
        else {
          var n = idx.perFigure.get(fid);
          r = {caption:n ? "浏览 " + n + " 个对象" : "查看图表信息"};
        }
        r.found = !!(r.plotted || r.outside || r.source);
        reports.set(fid,r);
      });
      return reports;
    }
    function shared(entries,figs) {
      return Array.from(entries).filter(function (pair) {
        return !figs || figs.every(function (fid) { return pair[1].includes(fid); });
      });
    }
    function render(host,opts,topology) {
      var idx = index(), sg = state.envelope?.semantic_graph || {};
      var key = opts.embedded ? "pane:" + opts.groupId : "main";
      if (!projects.has(state.crystals)) projects.set(state.crystals,new Map());
      var sessions = projects.get(state.crystals), view = sessions.get(key);
      if (!view || view.source && !idx.sets.includes(view.source) ||
          (view.selected !== state.selectedEntities || view.member !== GlossMembers.activeName()) &&
          state.returnGraph !== state.selectedEntities) {
        view = current(idx,!view) || {};
        sessions.set(key,view);
      }
      view.selected = state.selectedEntities;
      view.member = GlossMembers.activeName();
      view.camera ||= {};
      var edges = _collectUnifiedGraphEdges(sg);
      var flips = sg.sign_flip_alerts || [], stale = (sg.claim_ledger || []).filter(function (r) { return r.is_stale; });
      var alerts = stale.length + flips.length;
      if (state.graphForceAlertsOpen && alerts && !opts.embedded) {
        state.graphForceAlertsOpen = false;
        resetDetail();
        view.panel = {kind:"alerts"};
      }
      var filters = {all:"全部连线",lineage:"版本演化",domain:"共享与展开",bridge:"变量与反转"};
      var root = document.createElement("div");
      root.className = "rl-root";
      root.innerHTML = '<div class="rl-tools"></div><div class="rl-body"><div class="rl-map-host"></div>' +
        '<aside class="rl-drawer" aria-label="关系详情" hidden></aside></div>';
      host.replaceChildren(root);
      var tools = root.querySelector(".rl-tools"), map = root.querySelector(".rl-map-host");
      var drawer = root.querySelector(".rl-drawer"), body;
      var picked, selectedName, records, reports, updateMap, opener;
      function mount() {
        updateMap = topology(map, {edges:edges, filter:view.filterEdges || "all", camera:view.camera,
          embedded:opts.embedded, select:inspect, open:open, rebuild:function () { mount(); syncMap(); }});
      }
      function syncMap() {
        updateMap(view.panel?.figId || view.panel?.edge ? view.panel : null, reports);
      }
      function resetDetail() {
        view.browse = view.subset = view.figs = view.reverse = null;
        view.query = "";
        view.offset = 0;
      }
      function open(c) {
        var r = reports.get(c.figure_id);
        if (r?.source) return openFigure(c,picked.m.primary_token,picked.m,opts);
        openFigure(c,r?.plotted ? selectedName : "",null,opts);
      }
      function compare(a,b,entities,workspace) {
        if (workspace) return workspaceOpenCompare(a,b,entities);
        (opts.onComparePair || _jumpToSideBySideCompare)(a,b,entities);
        state.returnGraph = state.selectedEntities;
      }
      function remember() {
        if (!drawer.contains(document.activeElement)) opener = document.activeElement;
      }
      function focusDrawer() {
        var target = body.querySelector('input[type="search"],.rl-back');
        target?.focus({preventScroll:true});
      }
      function focusTrace() {
        (tools.querySelector(".rl-member[aria-pressed=true],.rl-single") ||
          tools.querySelector('[data-rel="search"]')).focus({preventScroll:true});
      }
      function inspect(next) {
        if (!next) return close();
        remember();
        resetDetail();
        view.panel = next;
        if (next.kind === "edge") {
          view.browse = "names";
          view.figs = [next.edge.source,next.edge.target];
        } else if (next.kind === "node" && !picked && !selectedName) {
          view.browse = idx.sets.some(function (s) { return s.c.figure_id === next.figId; }) ? "sets" : "names";
          view.figs = [next.figId];
        }
        display();
        focusDrawer();
      }
      function close() {
        if (!view.panel && !view.browse) return;
        resetDetail();
        view.panel = null;
        display();
        if (opener?.isConnected) opener.focus({preventScroll:true});
        else focusTrace();
      }
      function choose(source,name) {
        resetDetail();
        view.panel = null;
        view.source = source;
        view.name = name || "";
        view.start = source && name ? Math.floor(source.set.values.indexOf(name)/10)*10 : 0;
        view.filter = "";
        paint();
        focusTrace();
      }
      function browse(kind,figs,reverse) {
        remember();
        resetDetail();
        view.panel = figs ? view.panel : null;
        view.browse = kind;
        view.figs = figs;
        view.reverse = reverse;
        display();
        body.querySelector("input")?.focus({preventScroll:true});
      }
      function paint() {
        picked = view.source;
        selectedName = view.name || "";
        records = selectedName ? GlossResearch.collect(picked?.c || getActiveCrystal(),selectedName) : [];
        reports = reportsFor(idx,picked,selectedName);
        toolbar();
        display();
      }
      function display() {
        syncMap();
        drawer.hidden = !(view.panel || view.browse);
        drawer.replaceChildren();
        if (drawer.hidden) return;
        body = document.createElement("section");
        body.className = "rl-page";
        body.innerHTML = back("收起详情");
        drawer.appendChild(body);
        if (view.browse) showBrowser();
        else if (view.panel.kind === "alerts") showAlerts();
        else showPanel();
        drawer.scrollTop = 0;
      }

      function toolbar() {
        var s = picked, name = selectedName, parents = idx.parents.get(name) || [];
        var focus = "", links = "";
        if (name) {
          if (parents.length) links += '<button type="button" data-rel="reverse" title="包含 ' + esc(name) + ' 的集合">' +
            ico("layers","sm") + parents.length + ' 个集合</button>';
          if (records.length) {
            var m = GlossResearch.groups(records,true);
            links += '<button type="button" data-rel="research" title="' + m.hypothesis.length + ' 个假说 · ' +
              m.evidence.length + ' 条证据">' + ico("bookOpen","sm") + '假说与证据</button>';
          }
        }
        if (s) {
          focus = '<button type="button" class="rl-set" data-rel="sets" title="更换集合 · ' + esc(s.title) + '">' +
            '<span>图 ' + (state.figureOrder.indexOf(s.c.figure_id)+1) + '</span><b>' + esc(s.title) + '</b>' +
            ico("chevDown","sm") + '</button><span class="rl-meta" title="' + esc(s.set.field + " · " + subtitle(s)) +
            '">' + esc(subtitle(s)) + '</span><button type="button" data-rel="origin" title="在原图定位这个集合">' + ico("pin","sm") + '定位原图</button>';
        } else if (name) {
          focus = '<button type="button" class="rl-single" data-rel="search" title="更换对象">' + esc(name) + '</button>' + links;
        } else {
          focus = (idx.sets.length ? '<button type="button" data-rel="sets">' +
            ico("layers","sm") + '浏览 ' + idx.sets.length + ' 个集合</button>' : '') +
            '<span class="rl-hint">点图查看对象' + (edges.length ? '，点连线查看两图的同名对象' : '') + '</span>';
        }
        var select = !edges.length ? "" : '<select aria-label="筛选图表连线">' + Object.keys(filters).map(function (k) {
          if (k !== "all" && !edges.some(function (e) { return e.category === k; })) return "";
          return '<option value="' + k + '"' + (k === view.filterEdges ? " selected" : "") + '>' + filters[k] + '</option>';
        }).join("") + '</select>';
        tools.innerHTML = '<div class="rl-bar"><button type="button" data-rel="search" class="rl-search">' +
          ico("search","sm") + '查找<span>集合或对象</span></button><div class="rl-origin">' + focus +
          (s || name ? '<button type="button" class="rl-clear" data-rel="clear" title="清除当前追踪" aria-label="清除当前追踪">' +
            ico("close","sm") + '</button>' : '') + '</div><div class="rl-options">' + select +
          (alerts ? '<button type="button" data-rel="alerts" class="rl-alerts">待复核 ' + alerts + '</button>' : '') +
          '<button type="button" data-rel="swap" class="rl-swap">' + (view.showMap ? "列表" : "连线图") + '</button></div></div>' +
          (s ? '<div class="rl-trace">' + (s.set.values.length > 10 ?
            '<input type="search" placeholder="筛选成员" aria-label="在成员中查找">' : '') +
            '<div class="rl-members"></div><div class="rl-pages"></div><div class="rl-links">' + links + '</div></div>' : '');
        root.classList.toggle("rl-map",!!view.showMap);
        if (!s) return;
        function renderMembers() {
          var list = s.set.values.filter(function (n) { return !view.filter || n.toLowerCase().includes(view.filter.toLowerCase()); });
          var start = view.start || 0, visible = list.slice(start,start+10);
          if (name && !visible.includes(name)) visible.unshift(name);
          tools.querySelector(".rl-members").innerHTML = '<button type="button" data-rel-member="" aria-pressed="' +
            !name + '">全部 ' + esc(GlossMembers.count(s.set)) + '</button>' + visible.map(function (n) {
            return '<button type="button" class="rl-member" data-rel-member="' + esc(n) +
              '" aria-pressed="' + (name === n) + '">' + esc(n) + '</button>';
          }).join("") + (list.length ? "" : '<small>没有匹配项</small>');
          tools.querySelector(".rl-pages").innerHTML = pages(start,10,list.length);
        }
        renderMembers();
        var input = tools.querySelector("input");
        if (input) {
          input.value = view.filter || "";
          input.oninput = function () { view.filter = input.value; view.start = 0; renderMembers(); };
          input.onkeydown = function (e) {
            if (e.key === "Enter" && !e.isComposing) {
              e.preventDefault();
              var q = input.value.trim().toLowerCase();
              var n = s.set.values.find(function (v) { return v.toLowerCase() === q; }) ||
                s.set.values.find(function (v) { return v.toLowerCase().includes(q); });
              if (n) track(n);
            }
          };
        }
      }
      function nodeHeader(c) {
        var fid = c.figure_id, r = reports.get(fid);
        var claims = (sg.claim_ledger || []).filter(function (a) { return a.figure_id === fid || a.changed_by_figure === fid; });
        var related = edges.filter(function (e) { return e.source === fid || e.target === fid; });
        return '<h2>' + esc(figure(c)) + '</h2><details class="rl-more"><summary>图表信息与关联</summary>' +
          '<p>' + esc(getLiveDisplayName(c,true)) + '</p>' +
          (state.showTechFields ? '<code>' + esc(fid) + '</code>' : '') +
          (!opts.embedded ? '<button type="button" data-rel="workspace">在自由画布打开</button>' : '') +
          (claims.length ? '<h3>关联假说</h3>' : '') + claims.map(function (a) {
            return '<p><code>' + esc(a.hypothesis_id) + '</code> · ' + (a.is_stale ? '待复核' : '来源未变') + '</p>';
          }).join("") + (related.length ? '<h3>图表之间的连线</h3>' : '') +
          related.map(function (e) {
            var other = state.crystals[e.source === fid ? e.target : e.source];
            return '<button type="button" data-fg-pick-edge="' + esc(e.id) + '">' + esc(figure(other)) +
              '<span>' + esc(e.label) + '</span></button>';
          }).join("") + '</details>' +
          (r.pending ? '<button type="button" class="rl-go" data-rel="load">载入图表</button>' :
            '<button type="button" class="rl-go" data-rel="open">' + (r.plotted || r.source ? "在图中定位" : "打开原图") + ico("arrow","sm") + '</button>');
      }
      function pairHeader(e) {
        var v = selectedName, ids = idx.names.get(v);
        var hit = ids?.includes(e.source) && ids.includes(e.target) &&
          reports.get(e.source)?.plotted && reports.get(e.target)?.plotted;
        var rows = e.subEdges || [e];
        return '<h2>' + esc(figure(state.crystals[e.source])) + '<span> 与 </span>' + esc(figure(state.crystals[e.target])) +
          '</h2><details class="rl-more"><summary>' + esc(e.label) + ' · 关系详情</summary>' + rows.map(function (sub) {
            var b = sub.bridge;
            return '<h3>' + esc(sub.label) + '</h3><p>' + esc(sub.explanation) + '</p>' +
              (b?.sign_flips || []).map(function (sf) {
                return '<button type="button" data-fg-jump-ent="' + esc(sf.entity || String(sf.entity_key || "").split("@")[0]) +
                  '">' + esc(sf.entity_key || sf.entity) + '<span>' + esc(gkFmtNum(sf.value_a)) + ' → ' + esc(gkFmtNum(sf.value_b)) + '</span></button>';
              }).join("");
          }).join("") + (!opts.embedded ? '<button type="button" data-rel="split">在自由画布分屏对比</button>' : '') +
          '</details><button type="button" class="rl-go" data-rel="pair" id="btn-fg-pair">' +
          (hit ? '并排查看 ' + esc(v) : '双图并排核验') + ico("arrow","sm") + '</button>';
      }
      function showBrowser() {
        var rev = view.reverse, figs = view.figs, pair = figs?.length === 2;
        var sets = rev ? idx.parents.get(rev) || [] : view.subset || idx.sets;
        if (figs) sets = pair ? [] : sets.filter(function (s) { return s.c.figure_id === figs[0]; });
        var entries = shared(idx.names,figs);
        var tab = view.browse;
        var title = rev ? "包含 " + rev + " 的集合" : view.subset ? "选择来源集合" : "查找集合或对象";
        body.insertAdjacentHTML("beforeend",(pair ? pairHeader(view.panel.edge) :
          figs ? nodeHeader(state.crystals[figs[0]]) : '<h2>' + esc(title) + '</h2>') +
          (pair ? '<h3>两图同名对象</h3><p>含越界和未定位的记录。请核对样本和标识符。</p>' : '') +
          '<input type="search" aria-label="查找集合或对象" placeholder="' +
          (rev ? "筛选条目或分组" : pair ? "查找共同对象" : "输入名称、分组或成员") + '" autocomplete="off">' +
          '<div class="rl-tabs"></div><div class="rl-items" aria-live="polite"></div><div class="rl-pages"></div>');

        var input = body.querySelector("input");
        input.value = view.query || "";
        function filter() {
          var q = input.value.toLowerCase().trim();
          var sHits = sets.filter(function (s) {
            return !q || [s.title,s.group,s.set.field].some(function (v) { return v.toLowerCase().includes(q); }) ||
              !rev && s.set.values.some(function (v) { return v.toLowerCase().includes(q); });
          });
          var hits = rev || view.subset ? [] : entries.filter(function (pair) { return pair[0].toLowerCase().includes(q); });
          if (q) hits.sort(function (a,b) { return Number(b[0].toLowerCase() === q) - Number(a[0].toLowerCase() === q); });
          var showSets = tab === "sets" || rev;
          function button(kind,label,count) {
            return '<button type="button" data-rl-tab="' + kind + '" aria-pressed="' + (tab === kind) + '">' + label + ' ' + count + '</button>';
          }
          body.querySelector(".rl-tabs").innerHTML = (sets.length || rev || view.subset ? button("sets","集合",sHits.length) : "") +
            (rev || view.subset ? "" : button("names","对象",hits.length));
          var start = view.offset || 0, list = showSets ? sHits : hits;
          body.querySelector(".rl-items").innerHTML = list.slice(start,start+8).map(function (v) {
            return showSets ? listSet(v,idx.sets.indexOf(v)) : listName(v[0],v[1],selectedName);
          }).join("") || '<p>没有匹配项。</p>';
          body.querySelector(".rl-pages").innerHTML = pages(start,8,list.length);
        }
        body.querySelector(".rl-tabs").onclick = function (ev) {
          var target = ev.target.closest("[data-rl-tab]");
          if (target) { tab = view.browse = target.dataset.rlTab; view.offset = 0; filter(); }
        };
        input.oninput = function () {
          view.offset = 0;
          view.query = input.value;
          var q = input.value.trim().toLowerCase();
          if (q && !rev && !view.subset) {
            var exact = entries.some(function (v) { return v[0].toLowerCase() === q; });
            tab = view.browse = !exact && sets.some(function (s) {
              return (s.title + " " + s.group).toLowerCase().includes(q);
            }) ? "sets" : "names";
          }
          filter();
        };
        input.onkeydown = function (e) {
          if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); body.querySelector(".rl-items button")?.click(); }
        };
        filter();
      }
      function pages(start,size,n) {
        return n <= size ? "" : '<button type="button" data-rl-page="-' + size + '"' + (!start ? " disabled" : "") +
          '>上一页</button><span>' + (start+1) + '–' + Math.min(n,start+size) + ' / ' + n + '</span>' +
          '<button type="button" data-rl-page="' + size + '"' + (start+size>=n ? " disabled" : "") + '>下一页</button>';
      }

      function showAlerts() {
        function figName(fid) { return state.crystals[fid] ? figure(state.crystals[fid]) : fid || "未知来源"; }
        body.insertAdjacentHTML("beforeend",'<h2>待复核</h2><p>选择一条记录，在工作台并排核对。</p>' +
          (stale.length ? '<section data-fg-stale-card="1"><h3>假说来源已变化 · ' + stale.length + '</h3>' +
            stale.map(function (cl,i) {
              return '<button type="button" data-fg-stale-pair="' + i + '"><b>' + esc(cl.hypothesis_id) + '</b><small>' +
                esc(figName(cl.figure_id) + " → " + figName(cl.changed_by_figure)) + '</small></button>';
            }).join("") + '</section>' : '') +
          (flips.length ? '<section data-fg-flips-card="1"><h3>跨图符号反转 · ' + flips.length + '</h3>' +
            flips.map(function (sf,i) {
              return '<button type="button" data-fg-flip-idx="' + i + '"><b>' + esc(sf.entity_key || sf.entity) + '</b><span>' +
                esc(gkFmtNum(sf.value_a) + " → " + gkFmtNum(sf.value_b)) + '</span><small>' +
                esc(figName(sf.fig_a) + " 与 " + figName(sf.fig_b)) + '</small></button>';
            }).join("") + '</section>' : ''));
      }
      function showPanel() {
        var name = selectedName, s = picked, page = body;
        if (view.panel.kind === "research") {
          var card = GlossResearch.browser(s?.c || getActiveCrystal(),{name:name, records:records,
            open:function (c,n) { openFigure(c,n,null,opts); },
            trace:function (n) { choose(s?.set.values.includes(n) ? s : null,n); }});
          if (card) page.appendChild(card);
          else page.insertAdjacentHTML("beforeend","<p>没有关联记录。</p>");
          return;
        }
        var c = state.crystals[view.panel.figId], r = reports.get(view.panel.figId);
        if (!c || !r) return;
        page.insertAdjacentHTML("beforeend",nodeHeader(c));
        if (r.pending) return;
        var head = '<h3 class="rl-detail-title">' + esc(name || s?.title) + '</h3>';
        page.insertAdjacentHTML("beforeend",'<button type="button" data-rel="names">浏览这张图的对象' + ico("arrow","sm") + '</button>');
        if (r.source) {
          page.insertAdjacentHTML("beforeend",'<h3>' + esc(s.title) + '</h3><p>' + esc(subtitle(s)) +
            '</p><code>' + esc(s.set.field) + '</code><p>' + esc(GlossMembers.count(s.set)) + '</p>');
          return;
        }
        if (s && !name) {
          var plotted = [], outside = [], unplaced = [], missing = [];
          var oob = new Set((c.dropXray?.dropped_records || []).filter(function (a) { return a.reason === "oob"; }).map(function (a) { return a.entity; }));
          s.set.values.forEach(function (v) {
            if (GlossMembers.matches(c,v).length) plotted.push(v);
            else if (idx.unplaced.get(c.figure_id)?.has(v)) unplaced.push(v);
            else if (!oob.has(v)) missing.push(v);
            if (oob.has(v)) outside.push(v);
          });
          function members(title,values) {
            if (!values.length) return "";
            return '<h3>' + esc(title) + ' · ' + values.length + '</h3><div class="rl-chips">' +
              values.map(function (n) { return '<button type="button" data-rl-inspect="' + esc(n) + '">' + esc(n) + '</button>'; }).join("") + '</div>';
          }
          page.insertAdjacentHTML("beforeend",head + '<p>' + esc(subtitle(s)) + '</p>' +
            members("在图中",plotted) + members("越界未画出",outside) + members("有记录，未定位",unplaced) + members("未匹配",missing));
          return;
        }
        var info = GlossReadingData.describe(c);
        var details = "";
        if (r.unplaced) details = '<p>这张图的对象清单里有这个名称，但无法确定它在图中的位置。</p>';
        if (r.skipped) {
          var o = r.skipped;
          details += '<h3>越界未画出</h3>' + values([[o.x_col,o.x_val],[o.y_col,o.y_val]]);
        }
        if (r.plotted) {
          if (r.marks.every(function (m) { return m.memberSets; })) {
            var rows = idx.parents.get(name) || [];
            details += '<div class="rl-items">' + rows.filter(function (x) { return x.c === c; }).map(function (x) {
              return listSet(x,idx.sets.indexOf(x));
            }).join("") + '</div>';
          } else if (r.marks.every(function (m) { return m.col_label && m.row_label; })) {
            var metric = /^matrix_log2fc$/i.test(c.primaryTableId) ? "各列的 log₂FC" : "各列的数值";
            details += '<h3>' + metric + '</h3>' + values(r.marks.map(function (m) { return [m.col_label,m.cell_val]; }));
          } else {
            details += r.marks.map(function (m) {
              var f = GlossReadingData.fact(info,GlossReadingData.asMark(c,m));
              return (f.text ? '<p>' + esc(f.text) + '</p>' : '') + values(f.pairs);
            }).join("");
          }
          var neighbors = sg?.entity_neighbors?.[name];
          ["connects_to","co_clustered_with"].forEach(function (rel) {
            if (!Array.isArray(neighbors)) return;
            var peers = new Set(neighbors.filter(function (v) {
              return v.figure_id === c.figure_id && v.rel === rel && idx.names.has(v.entity);
            }).map(function (v) { return v.entity; }));
            if (!peers.size) return;
            details += '<h3>' + (rel === "connects_to" ? '相连的节点' : '同一聚类中的对象') + '</h3><div class="rl-chips">' +
              Array.from(peers).map(function (n) { return '<button type="button" data-rel-name="' + esc(n) + '">' + esc(n) + '</button>'; }).join("") + '</div>';
          });
        }
        page.insertAdjacentHTML("beforeend",head + (details || '<p>这张图中没有匹配项。</p>'));
      }
      function values(pairs) {
        return '<dl>' + pairs.filter(function (p) { return p[0]; }).map(function (p) {
          return '<div><dt>' + esc(p[0]) + '</dt><dd>' + esc(p[1] ?? "缺失") + '</dd></div>';
        }).join("") + '</dl>';
      }

      // A new member updates the open chart or pair in place. Flipping
      // through candidates must not clear the original condition/row.
      function track(name) {
        if (picked && name && !picked.set.values.includes(name)) view.source = null;
        if (view.source && name && view.name !== name) {
          var pos = view.source.set.values.indexOf(name);
          if (!view.filter || !name.toLowerCase().includes(view.filter.toLowerCase())) {
            view.start = Math.floor(pos/10)*10;
            view.filter = "";
          }
        }
        view.name = name;
        if (view.panel?.kind !== "edge") {
          resetDetail();
          if (view.panel?.kind !== "node" && !(name && view.panel?.kind === "research")) view.panel = null;
        }
        paint();
        if (view.panel?.kind === "edge") {
          body.querySelector('[data-rel-name][aria-pressed="true"]')?.scrollIntoView({block:"nearest"});
        }
        focusTrace();
      }
      root.onkeydown = function (e) {
        if (e.key === "Escape" && !drawer.hidden && !e.isComposing &&
            !(e.target.tagName === "INPUT" && e.target.value)) {
          e.preventDefault();
          e.stopPropagation();
          close();
        }
      };
      tools.onchange = function (event) {
        if (event.target.tagName !== "SELECT") return;
        view.filterEdges = event.target.value;
        if (view.panel?.kind === "edge") {
          view.panel = null;
          resetDetail();
        }
        mount();
        display();
      };
      function onClick(ev) {
        var b = ev.target.closest("button");
        if (!b || !root.contains(b)) return;
        var p = b.dataset, panel = view.panel;
        if (p.relSet != null) {
          var row = idx.sets[Number(p.relSet)];
          return choose(row,row.set.values.includes(selectedName) ? selectedName : "");
        }
        if (p.relName) return track(p.relName);
        if (p.rlPage) {
          var key = drawer.contains(b) ? "offset" : "start";
          view[key] = (view[key] || 0) + Number(p.rlPage);
          if (key === "start") toolbar();
          else display();
          return;
        }
        if (p.rlInspect) return track(p.rlInspect);
        if (p.relMember != null) return track(p.relMember === selectedName ? "" : p.relMember);
        if (p.fgPickEdge) {
          var edge = edges.find(function (e) { return e.id === p.fgPickEdge; });
          if (edge) inspect({kind:"edge",id:edge.id,edge:edge});
          return;
        }
        if (p.fgFlipIdx != null) {
          var sf = flips[Number(p.fgFlipIdx)];
          var entities = [sf.entity || String(sf.entity_key || "").split("@")[0]];
          if (sf.entity_key?.includes("@")) entities.push(sf.entity_key.split("@")[1].trim());
          return compare(sf.fig_a,sf.fig_b,entities.filter(Boolean));
        }
        if (p.fgStalePair != null) {
          var cl = stale[Number(p.fgStalePair)];
          return compare(cl.figure_id,cl.changed_by_figure,[]);
        }
        if (p.fgJumpEnt) return compare(panel.edge.source,panel.edge.target,[p.fgJumpEnt]);
        switch (p.rel) {
          case "search": return browse("names");
          case "sets": return browse("sets");
          case "names": return browse("names",[panel.figId]);
          case "reverse": return browse("sets",null,selectedName);
          case "back": return close();
          case "clear": return choose(null,"");
          case "alerts": case "research": return inspect({kind:p.rel});
          case "origin": return open(picked.c);
          case "open": return open(state.crystals[panel.figId]);
          case "swap":
            view.showMap = !view.showMap;
            root.classList.toggle("rl-map",view.showMap);
            b.textContent = view.showMap ? "列表" : "连线图";
            return;
          case "workspace":
            state.activeFigId = panel.figId;
            setActiveSurface("workspace");
            workspaceSplitOpenFigure(null,panel.figId,"right");
            return;
          case "pair": case "split":
            var e = panel.edge, ids = idx.names.get(selectedName);
            return compare(e.source,e.target,ids?.includes(e.source) && ids.includes(e.target) ? [selectedName] : [],p.rel === "split");
          case "load":
            b.disabled = true;
            return GlossDataAdapter.ensureFigureLoaded(panel.figId).then(function (loaded) {
              if (!loaded || loaded._sceneLoaded === false) throw new Error();
              if (root.isConnected) render(host,opts,topology);
            }).catch(function () { showToast("载入失败，请重试"); b.disabled = false; });
        }
      }
      tools.onclick = drawer.onclick = onClick;
      mount();
      paint();
      if (!opts.embedded && !drawer.hidden && state.returnGraph === state.selectedEntities) focusDrawer();
    }
    return {render:render, index:index, current:current, project:project, reportsFor:reportsFor, shared:shared};
  })();
