  // A set belongs to one bound mark and one field. Its projections live in
  // this view only. They never replace the selected row or emit a batch of
  // synthetic selections, annotations or measurements for the members.
  GlossMembers = (function () {
    var data = GlossReadingData, esc = escHtml, pageSize = 12;
    var hovered = new WeakMap(), projections = new WeakMap();

    function source(mark) {
      var m = mark && state.crystals[mark.figId]?.elMeta[mark.elementId];
      return m?.memberSets && m.row === mark.row ? m : null;
    }
    function unit(set) {
      return /^(gene_?ids?|genes|gene_list|core_enrichment|pathway_genes)$/i.test(set.field) ? "基因" : "成员";
    }
    function count(set) {
      return set.values.length + " 个" + unit(set);
    }
    function contains(m,name) {
      return m.memberSets?.some(function (s) { return s.values.includes(name); });
    }
    function matches(c,name) {
      // An indexed group, numeric row number or matrix column of the same
      // name does not establish a link to the feature.
      return data.marks(c,name).filter(function (m) {
        if (m.memberSets) return contains(m,name);
        if (m.row_label) return m.row_label === name;
        if (m.row?.row_name === name && /^\d+$/.test(name)) return false;
        return m.primary_token === name || m.specific_tokens?.includes(name);
      });
    }
    function hits(c,names) {
      var selected = names === state.selectedEntities;
      var mark = selected ? state.selectedMark : null;
      var m = selected ? source(mark) : hovered.get(names);
      if (selected && !m && state.brushedMarks.length && state.brushedMarks.some(source)) {
        var brushed = Object.create(null);
        state.brushedMarks.forEach(function (b) { if (b.figId === c.figure_id) brushed[b.elementId] = true; });
        return { marks:brushed, labels:{}, count:Object.keys(brushed).length };
      }
      if (!m) return findEntityHitsInCrystal(c,names);
      if (c.elMeta[m.element_id] === m) {
        return { marks:{[m.element_id]:true}, labels:{}, count:1 };
      }
      var view = mark && projections.get(mark);
      if (!view) return findEntityHitsInCrystal(c,selected && names[0] !== m.primary_token ? names : []);
      var ids = Object.create(null), labels = Object.create(null);
      (view.name ? [view.name] : view.set.values).forEach(function (name) {
        var found = matches(c,name);
        if (!found.length) return;
        found.forEach(function (hit) { ids[hit.element_id] = true; });
        (c.entityToLabels[name] || []).forEach(function (id) { labels[id] = true; });
      });
      return { marks:ids, labels:labels, count:Object.keys(ids).length };
    }
    function sync(ctx) {
      var view = ctx.step === "members" && ctx.members;
      if (!ctx.mark || (!view && !projections.has(ctx.mark))) return;
      if (view && projections.get(ctx.mark) === view && ctx.lastMember === view.name) return;
      ctx.lastMember = view && view.name;
      if (view) projections.set(ctx.mark, view);
      else projections.delete(ctx.mark);
      updateAllStageHighlights();
    }
    function focusName() {
      if (state.brushedMarks.length) return "";
      return activeName() || state.selectedMark?.rowLabel || (state.selectedEntities.length === 1 ? state.selectedEntities[0] : "");
    }
    function activeSet() { return projections.get(state.selectedMark)?.set; }
    function activeName() {
      return projections.get(state.selectedMark)?.name;
    }
    function quickAction(actions) {
      var m = source(state.selectedMark);
      if (!m || !GlossBench.active() || m.memberSets.length !== 1) return;
      actions.unshift({ title:"按成员查看其他图", html:"查看 " + count(m.memberSets[0]), onClick:function () {
        openSelectionInspector();
        GlossReader.openMembers(0);
      } });
    }
    function entries(m) {
      return m.memberSets.map(function (s,i) {
        var field = m.memberSets.length > 1 ? '<code>' + esc(s.field) + '</code>' : '';
        return '<button type="button" data-set="' + i + '" class="member-open">' + ico("layers") +
          '<span>' + field + '查看 ' + count(s) + '</span>' + ico("arrow","sm") + '</button>';
      }).join("");
    }
    function group(row) {
      return String(row.Cluster || row.group || row.treatment || row.perturbation || "").replace(/\s+/g," ").trim();
    }
    function options(view) {
      var q = view.query.toLowerCase().trim();
      var names = q ? view.set.values.filter(function (s) { return s.toLowerCase().includes(q); }) : view.set.values;
      var start = view.start;
      return '<div class="member-grid">' + names.slice(start,start+pageSize).map(function (name) {
        return '<button type="button" data-member="' + esc(name) + '" aria-pressed="' + (name === view.name) + '">' +
          esc(name) + '</button>';
      }).join("") + '</div>' + (!names.length ? '<p role="status">集合中没有匹配的成员。</p>' :
        names.length <= pageSize ? "" : '<div class="read-nav">' +
          '<button type="button" class="sp-btn" data-members-page="-1"' + (!start ? " disabled" : "") + '>上一页</button>' +
          '<small>' + (start+1) + '–' + Math.min(start+pageSize,names.length) + ' / ' + names.length + '</small>' +
          '<button type="button" class="sp-btn" data-members-page="1"' + (start+pageSize >= names.length ? " disabled" : "") + '>下一页</button></div>');
    }
    function report(c,view) {
      var names = view.name ? [view.name] : view.set.values;
      var omitted = new Map(), plotted = 0, outside = 0, marks = [];
      (c.dropXray?.dropped_records || []).forEach(function (r) {
        if (r.reason === "oob" && r.entity) omitted.set(r.entity,r);
      });
      names.forEach(function (name) {
        var found = matches(c,name);
        if (found.length) { plotted++; if (view.name) marks = found; }
        if (omitted.has(name)) outside++;
      });
      return { plotted:plotted, outside:outside, marks:marks, skipped:omitted.get(view.name) };
    }
    function detail(c,marks) {
      if (marks.every(function (m) { return m.memberSets; })) return marks.length + " 个集合包含它";
      var info = data.describe(c);
      if (marks.every(function (m) { return m.row_label && m.col_label; })) return marks.length + " 个格子";
      if (info.network) return marks.length + " 个节点";
      if (info.volcano && marks.length === 1) {
        var pair = data.fact(info,data.asMark(c,marks[0])).pairs[0];
        if (pair) return pair.join("  ");
      }
      return marks.length + " 处匹配";
    }
    function results(ctx) {
      var view = ctx.members, name = view.name;
      var rows = state.figureOrder.map(function (fid,i) {
        var c = state.crystals[fid];
        if (!c || c === ctx.crystal) return "";
        var label = '<span>图 ' + (i+1) + ' · ' + esc(GlossBench.caption(c)) + '</span>';
        var hint = "", extra = "", action = "", icon = "";
        if (c._sceneLoaded === false) {
          hint = "载入后查找";
          action = "load";
        } else {
          var r = report(c,view);
          if (name && r.plotted) { hint = detail(c,r.marks); action = "go"; icon = ico("arrow","sm"); }
          else if (!name && r.plotted) {
            hint = r.plotted + " / " + view.set.values.length + " 个";
            if (ctx.docked) {
              var pinned = state.stageFigIds.includes(fid);
              action = "pin";
              icon = ico(pinned ? "close" : "splitH","sm");
            }
          } else if (!r.outside) hint = "未匹配";
          if (r.outside) {
            extra = '<em>' + (name ? "越界未画出" : r.outside + " 个越界") + '</em>';
            if (name) {
              var info = data.describe(c);
              var fields = [[r.skipped.x_col,r.skipped.x_val],[r.skipped.y_col,r.skipped.y_val]];
              if (info.volcano && info.x === fields[0][0] && info.y === fields[1][0]) {
                fields[0][0] = "log₂FC";
                fields[1][0] = "−log₁₀ (校正 P 值)";
              }
              fields.forEach(function (p) {
                if (p[0] && p[1] != null) extra += '<small>' + esc(p[0]) + ' <b>' + esc(p[1]) + '</b></small>';
              });
            }
          }
        }
        var body = label + '<span class="member-metric">' + esc(hint) + extra + '</span>' + icon;
        if (!action) return '<div class="member-result">' + body + '</div>';
        var title = action === "pin" ? (pinned ? "移出并排" : "并排查看") : action === "load" ? hint : "前往查看";
        return '<button type="button" class="member-result" data-cross="' + action + '" data-figure="' + esc(fid) +
          '" title="' + title + ' · ' + esc(getLiveDisplayName(c,true)) + '">' + body +
          (action === "pin" ? '<small>' + (pinned ? '移出' : '并排') + '</small>' : '') + '</button>';
      }).join("");
      if (!rows) return '<p>当前只载入了这一张图。</p>';
      return '<div class="member-caption" aria-live="polite"><strong>' + esc(name || "全部成员") + '</strong>' +
        '<span>其他图中的同名匹配</span></div>' + rows;
    }
    function render(ctx) {
      var view = ctx.members, set = view.set, m = source(ctx.mark);
      var condition = group(m.row);
      var mismatch = data.describe(ctx.crystal).enrichment && unit(set) === "基因" && cleanToken(m.row.Count) &&
        Number(m.row.Count) !== set.values.length;
      return '<section class="member-view' + (view.name ? ' member-picked' : '') + '"><h2>' + esc(m.primary_token || "成员集合") + '</h2>' +
        (condition ? '<div class="member-condition">' + esc(condition) + '</div>' : "") +
        '<div class="member-caption"><strong>' + count(set) + '</strong>' +
        (view.name ? '<button type="button" data-member="">查看全部</button>' : '<span>点选一个查看</span>') + '</div>' +
        (mismatch ? '<p class="member-warning">原表基因数为 ' + esc(m.row.Count) + '，此处按名单去重显示。</p>' : '') +
        (set.values.length > pageSize ? '<input type="search" id="member-search" aria-label="在集合中查找" placeholder="在集合中查找" autocomplete="off">' : "") +
        '<div id="member-options">' + options(view) + '</div><div id="member-results">' + results(ctx) + '</div>' +
        (typeof GlossRelations !== "undefined" && state.figureOrder.length > 1 ?
          '<button type="button" data-read="graph" class="member-open">' + ico("gitBranch") + '在关系图中追踪' + ico("arrow","sm") + '</button>' : '') +
        '<div class="member-source">成员来自 <code>' + esc(set.field) + '</code>' +
        (m.row._row_id ? ' · 原表第 ' + esc(m.row._row_id) + ' 行' : '') + '</div></section>';
    }
    function bind(panel,ctx) {
      var search = panel.querySelector("#member-search");
      if (!search) return;
      var view = ctx.members, grid = panel.querySelector("#member-options");
      search.value = view.query;
      search.oninput = function () {
        view.query = search.value;
        view.start = 0;
        grid.innerHTML = options(view);
      };
      search.onkeydown = function (e) {
        if (e.key === "Enter" && !e.isComposing) {
          // Focus moves to the result. Do not activate it again with
          // the browser's default Enter action on the newly focused button.
          e.preventDefault();
          var first = grid.querySelector("[data-member]");
          if (first && first.dataset.member !== view.name) first.click();
        }
        if (e.key === "Escape" && search.value) { e.preventDefault(); e.stopPropagation(); search.value = ""; search.oninput(); }
      };
    }
    function act(ctx,b,renderPage,visit) {
      var view = ctx.members, p = b.dataset, fid = p.figure;
      if (p.cross === "go") return visit(state.crystals[fid],view.name);
      if (p.cross === "pin") return toggleStagePin(fid,true);
      if (p.cross === "load") {
        b.disabled = true;
        GlossDataAdapter.ensureFigureLoaded(fid).then(function (loaded) {
          if (!loaded || loaded._sceneLoaded === false) throw new Error();
          renderPage();
        }).catch(function () { showToast("图表加载失败，请重试"); }).finally(function () { b.disabled = false; });
        return;
      }
      if (p.membersPage) view.start += pageSize * Number(p.membersPage);
      else if (p.member != null) view.name = p.member === view.name ? "" : p.member;
      else return;
      renderPage();
      var panel = document.getElementById("reading-guide");
      var focused = panel.querySelector('[data-member][aria-pressed="true"]');
      if (p.membersPage) focused = panel.querySelector("#member-options [data-member]");
      if (focused && focused.offsetWidth) focused.focus({preventScroll:true});
      if (p.member != null && view.name) {
        if (!panel.querySelector("#member-options").offsetWidth) panel.scrollTop = 0;
        else panel.querySelector("#member-results").scrollIntoView({block:"nearest"});
      } else if (p.member === "") panel.scrollTop = 0;
    }
    return { focusName:focusName, activeSet:activeSet, detail:detail, source:source, count:count, group:group, contains:contains, matches:matches, report:report, hits:hits, hovered:hovered,
      sync:sync, activeName:activeName, quickAction:quickAction, entries:entries, render:render, bind:bind, act:act };
  })();
