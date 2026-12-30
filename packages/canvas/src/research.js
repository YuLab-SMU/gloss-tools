  // Records are local to their figure. A shared question can have more than
  // one receipt. An evidence number alone is never a cross-figure join key.
  var GlossResearch = (function () {
    var esc = escHtml, data = GlossReadingData, ref = GlossReferences, serial = 0;
    function list(v) { return Array.isArray(v) ? v.filter(Boolean) : []; }
    function fig(c) { return "图 " + (state.figureOrder.indexOf(c.figure_id)+1); }
    function label(r) {
      var e = r.entry, body = e.statement || e.claim_summary || e.summary || e.claim || e.rationale;
      var guide = !state.derivedPackage && (ref.guide(state.livingSpec,r.ref,body) || ref.guide(state.livingSpec,r.id,body));
      if (guide && r.kind === "hypothesis") r.subject = guide.objects[0][1][0];
      return guide?.title || e.title || GlossRecord.ruling[e.disposition] || body || r.id || "未命名记录";
    }
    function checkInfo(check) {
      var scope = ref.scope(check,state.crystals,state.figureOrder);
      var name = ref.checkFeature(check);
      return { scope:scope, name:name, row:ref.featureKind(name,scope) === "row" };
    }

    function collect(crystal, name, mark) {
      var all = [], ledger = list(state.envelope?.semantic_graph?.claim_ledger);
      var order = state.figureOrder.slice();
      if (crystal && order.includes(crystal.figure_id)) {
        order.splice(order.indexOf(crystal.figure_id),1);
        order.unshift(crystal.figure_id);
      }
      order.forEach(function (fid) {
        var c = state.crystals[fid], ws = c?.workspace;
        if (!ws) return;
        var eid = mark?.figId === fid ? mark.elementId : null;
        var related = new Set((name || eid ? data.related(c,name,eid,true) : []).map(function (r) { return r.entry; }));
        var stale = data.stale(c);
        function record(kind, entry) {
          var a = entry.anchor || entry.anchors || {};
          var old = stale || [entry,a].some(function (x) {
            return (x.figure_id && x.figure_id !== fid) || (x.capture_id && c.capture_id && x.capture_id !== c.capture_id);
          });
          var id = entry[kind + "_id"];
          var r = { c:c, entry:entry, id:id, ref:ref.recordRef(c,id), kind:kind, index:all.length, stale:old, links:[], decisions:[], missing:[],
            time:Date.parse(entry.updated_at || entry.decided_at || entry.retrieved_at || entry.created_at) || 0 };
          if (kind === "hypothesis") {
            r.checks = list(entry.reverification_checks).map(checkInfo);
            r.stale = old || r.checks.some(function (v) { return v.scope.mismatch; }) ||
              ledger.some(function (x) { return x.is_stale && x.figure_id === fid && id && x.hypothesis_id === id; });
            r.status = r.stale ? "stale" : entry.reverification_status || "pending_check";
            r.checked = name && !r.stale && r.checks.some(function (v) { return v.row && v.name === name; }) ? name : "";
          }
          r.matches = !r.stale && (related.has(entry) || !!r.checked);
          r.title = label(r);
          all.push(r);
          return r;
        }
        var evs = list(ws.evidence).map(function (e) { return record("evidence",e); });
        var hyps = list(ws.hypotheses).map(function (h) { return record("hypothesis",h); });
        hyps.forEach(function (h) {
          new Set(list(h.entry.supporting_evidence_ids)).forEach(function (id) {
            var matches = evs.filter(function (e) { return e.ref === ref.recordRef(c,id) || e.ref === id; });
            if (matches.length !== 1) { h.missing.push(id); return; }
            h.links.push(matches[0]);
            matches[0].links.push(h);
            if (!h.stale && matches[0].matches) h.matches = true;
          });
        });
        list(ws.decisions).forEach(function (d) {
          if (!d.target_id) return;
          var targets = hyps.concat(evs).filter(function (r) { return r.id === d.target_id; });
          if (targets.length === 1) targets[0].decisions.push(record("decision",d));
        });
      });
      return all;
    }
    function groups(all, scoped) {
      var topics = new Map(), evidence = [], hypotheses = [];
      all.forEach(function (r) {
        if (scoped && !r.matches) return;
        if (r.kind === "evidence") { evidence.push([r]); return; }
        if (r.kind !== "hypothesis") return;
        // Only group identical prompts with the same status in the list.
        // The source switcher exposes every individual record.
        var k = r.id && r.entry.statement ? JSON.stringify([r.id,r.entry.statement,r.status]) : r.index;
        if (!topics.has(k)) { topics.set(k,[]); hypotheses.push(topics.get(k)); }
        topics.get(k).push(r);
      });
      return { hypothesis:hypotheses, evidence:evidence };
    }
    function summary(r) {
      if (r.stale) return "需重新核验";
      if (r.kind === "hypothesis") return GlossRecord.verdict[r.status] || "待核验";
      if (r.kind === "decision") return "研究决定";
      return ({local_field:"本地记录",public_world:"外部资料",in_silico_model:"模型预测"})[r.entry.domain] || "证据";
    }
    function row(items,scoped) {
      var r = items[0], note = items.map(function (v) { return fig(v.c); }).join("、");
      var receipt = scoped && items.find(function (v) { return v.checked; });
      if (receipt) {
        r = receipt;
        note = (["supports","refutes"].includes(r.status) ? "直接核验" : "核验对象") + " · " + Array.from(new Set(r.checks.filter(function (v) {
          return v.row && v.name === r.checked;
        }).map(function (v) { return fig(v.scope.target); }))).join("、");
      }
      else if (scoped && r.links.some(function (e) { return e.matches; }) && r.kind === "hypothesis") note = "经证据关联 · " + note;
      if (r.subject && !r.title.includes(r.subject) && r.subject.length <= 18) note += " · " + r.subject;
      var cls = r.kind === "hypothesis" ? " gk-epi-node " + (r.status in GlossRecord.verdict ? r.status : "pending") : "";
      return '<button type="button" class="rs-row' + esc(cls) + '" data-rs-item="' + r.index + '">' +
        '<span class="rs-meta"><b>' + esc(summary(r)) + '</b>' + esc(note) + '</span>' +
        '<span class="rs-title">' + esc(r.title) + '</span>' + ico("arrow","sm") + '</button>';
    }
    function browser(crys, options) {
      var opts = options || {};
      var member = GlossMembers.activeName();
      var name = opts.name ?? GlossMembers.focusName();
      var mark = opts.name != null || member || !name ? null : state.selectedMark;
      var all = opts.records || collect(crys,name,mark);
      if (!all.length) return null;
      var card = document.createElement("div");
      card.className = "gk-card research";
      card.dataset.gkMark = "EpistemicBalanceTree";
      var section = "research-" + (++serial);
      var scoped = !!name, tab, page = 0, query = "", stack = [], size = 6;
      var project = groups(all,false), focus = groups(all,true);
      function rowList(rows) { return rows.map(function (r) { return row([r],false); }).join(""); }
      function reset() {
        page = 0;
        query = "";
        var source = scoped ? focus : project;
        tab = source.hypothesis.length || !source.evidence.length ? "hypothesis" : "evidence";
      }
      function renderList() {
        var items = (scoped ? focus : project)[tab];
        var body = card.querySelector(".rs-list");
        var q = query.trim().toLowerCase();
        if (q) items = items.filter(function (group) {
          return group.some(function (r) {
            var e = r.entry;
            return [r.title,r.id,summary(r),e.title,e.statement,e.claim_summary,e.summary,e.claim,
              ...list(e.anchors?.entity_ids || e.entity_ids)].join(" ").toLowerCase().includes(q);
          });
        });
        var offset = page*size;
        body.innerHTML = items.slice(offset,offset+size).map(function (rs) { return row(rs,scoped); }).join("") +
          (!items.length ? '<p>' + (q ? '没有匹配的记录。' : (scoped ? '没有与此对象明确关联的' : '没有') +
            (tab === "hypothesis" ? '假说。' : '证据。')) + '</p>' : "") +
          (items.length <= size ? "" : '<div class="rs-nav"><button type="button" data-rs-page="-1"' +
            (!page ? " disabled" : "") + '>上一页</button><span>' + (offset+1) + '–' + Math.min(offset+size,items.length) +
            ' / ' + items.length + '</span><button type="button" data-rs-page="1"' +
            (offset+size >= items.length ? " disabled" : "") + '>下一页</button></div>');
      }
      function home() {
        var source = scoped ? focus : project;
        function choice(kind,title) {
          return '<button type="button" data-rs-tab="' + kind + '" aria-pressed="' + (tab === kind) + '">' +
            title + ' <span>' + source[kind].length + '</span></button>';
        }
        card.innerHTML = '<div class="rs-head"><strong>' + (scoped ? esc(name) + ' 的关联记录' : '项目记录') + '</strong>' +
          (name ? '<button type="button" data-rs-scope>' + (scoped ? '查看全项目' : '只看选中项') + '</button>' : '') + '</div>' +
          '<div class="rs-tabs">' + choice("hypothesis","假说") + choice("evidence","证据") + '</div>' +
          (source[tab].length > size ? '<input type="search" aria-label="筛选记录" placeholder="按名称、原文或编号查找">' : '') +
          '<div class="rs-list" aria-live="polite"></div>';
        var input = card.querySelector("input");
        if (input) {
          input.value = query;
          input.oninput = function () { query = input.value; page = 0; renderList(); };
        }
        renderList();
      }
      function detail(r) {
        var others = project.hypothesis.find(function (group) { return group.includes(r); }) || [r];
        var source = others.length < 2 ? '<span>' + fig(r.c) + '</span>' :
          '<label>记录来源 <select aria-label="记录来源">' + others.map(function (o) {
            return '<option value="' + o.index + '"' + (o === r ? ' selected' : '') + '>' + fig(o.c) + '</option>';
          }).join("") + '</select></label>';
        var ctx = {crystal:r.c, entity:scoped && r.matches ? name : "", stale:r.stale, browser:true,
          indirect:scoped && r.matches && !r.checked && r.links.some(function (e) { return e.matches; })};
        var links = "";
        if (r.links.length || r.missing.length) {
          links += '<details class="rs-links" name="' + section + '"><summary>' +
            (r.kind === "hypothesis" ? '这条假说引用的证据' : '引用它的假说') + ' · ' + r.links.length + '</summary>' +
            rowList(r.links) + (r.missing.length ? '<p>此图未能唯一对应的编号</p><code>' + esc(r.missing.join("、")) + '</code>' : "") + '</details>';
        }
        var anchors = list(r.entry.anchors?.entity_ids || r.entry.entity_ids || r.entry.entities);
        if (anchors.length && !r.stale) {
          links += '<details class="rs-links" name="' + section + '"><summary>关联对象 · ' + anchors.length +
            '</summary><div class="rs-anchors">' + anchors.map(function (v) {
              var visible = state.figureOrder.some(function (id) {
                var c = state.crystals[id];
                return c?._sceneLoaded && GlossMembers.matches(c,v).length;
              });
              return visible ? '<button type="button" data-rs-object="' + esc(v) + '">' + esc(v) + '</button>' :
                '<span>' + esc(v) + '</span>';
            }).join("") + '</div></details>';
        }
        if (r.decisions.length) links += '<div class="rs-decisions">' + rowList(r.decisions) + '</div>';
        var targets = (r.checks || []).filter(function (v) {
          return !r.stale && v.row && GlossMembers.matches(v.scope.target,v.name).length;
        });
        var jump = targets.map(function (v,i) {
          return '<button type="button" class="rs-open" data-rs-place="' + i + '">在' + fig(v.scope.target) +
            ' 查看 ' + esc(v.name) + ico("arrow","sm") + '</button>';
        }).join("");
        var content = GlossRecord.render(ctx,r);
        card.innerHTML = '<div class="rs-head"><button type="button" data-rs-back>' + ico("arrow","sm") +
          (stack.length > 1 ? '返回上一条' : '返回列表') + '</button>' + source + '</div>' +
          (r.stale && r.kind !== "hypothesis" ? '<p>这条记录的来源与当前图不一致。</p>' : "") +
          '<div class="research-detail">' + content.replaceAll('name="record-section"','name="' + section + '"') + '</div>' + jump + links;
        var select = card.querySelector("select");
        if (select) select.onchange = function () {
          stack[stack.length-1] = all[Number(select.value)];
          detail(stack[stack.length-1]);
          card.querySelector("select")?.focus({preventScroll:true});
        };
        card.querySelectorAll("[data-rs-place]").forEach(function (b) {
          b.onclick = function () {
            var v = targets[Number(b.dataset.rsPlace)];
            if (opts.open) return opts.open(v.scope.target,v.name);
            state.stageFigIds = [v.scope.target.figure_id];
            activateFigureContext(v.scope.target.figure_id);
            state.zoom = 1;
            state.panX = state.panY = 0;
            syncDefaultArtifactSlots();
            state.workbenchRequested = true;
            setSelection([v.name],{});
            openSelectionInspector();
            renderAll();
          };
        });
      }
      reset();
      home();
      card.onclick = function (ev) {
        var b = ev.target.closest("button");
        if (!b || !card.contains(b)) return;
        var d = b.dataset;
        if (b.classList.contains("read-entity")) return GlossRecord.preview(card,stack[stack.length-1].c,b);
        if (d.closePreview != null) return GlossRecord.closePreview(card,true);
        if (d.copyName != null) return GlossReferences.copyName(b);
        var selector;
        if (d.rsObject) {
          if (opts.trace) return opts.trace(d.rsObject);
          setSelection([d.rsObject],{openInspect:true});
          if (typeof GlossRelations !== "undefined" && state.figureOrder.length > 1) {
            state.graphForceAlertsOpen = false;
            setActiveSurface("figure-graph");
          }
          return;
        }
        if (d.rsScope != null) { scoped = !scoped; reset(); selector = "[data-rs-scope]"; }
        else if (d.rsTab) { tab = d.rsTab; query = ""; page = 0; selector = "[data-rs-tab=" + tab + "]"; }
        else if (d.rsPage) page += Number(d.rsPage);
        else if (d.rsItem != null) {
          var r = all[Number(d.rsItem)];
          var prev = stack.indexOf(r);
          if (prev >= 0) stack.length = prev;
          stack.push(r);
        } else if (d.rsBack != null) {
          var old = stack.pop();
          selector = '[data-rs-item="' + old.index + '"]';
        } else return;
        if (stack.length) detail(stack[stack.length-1]);
        else home();
        var focusEl = (selector && card.querySelector(selector)) || card.querySelector("[data-rs-back],.rs-row,[aria-pressed=true]");
        focusEl?.focus({preventScroll:true});
        card.scrollIntoView({block:"start"});
      };
      return card;
    }
    return {collect:collect, groups:groups, browser:browser};
  })();
