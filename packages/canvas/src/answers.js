// A private archive may contain read-only previews compiled by the engine.
// No HTML, expressions or callbacks are accepted from an answer plan.
var GlossAnswers = (function () {
  var last = null, dialog, reopen, main, menu;
  function el(parent, tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = "ga-" + cls;
    if (text != null) node.textContent = text;
    parent.appendChild(node);
    return node;
  }
  function button(parent, text, fn, cls) {
    var btn = el(parent, "button", cls || "button", text);
    btn.type = "button";
    btn.onclick = fn;
    return btn;
  }
  function label(fid) {
    var i = state.figureOrder.indexOf(fid);
    return i === -1 ? fid : "图 " + (i + 1);
  }
  function original(parent, fid, names) {
    if (!state.crystals[fid]) return;
    button(parent, "打开" + label(fid) + " ↗", function () {
      if (dialog?.open) dialog.close();
      if (state.activeSurface !== "workbench" && typeof setActiveSurface === "function") setActiveSurface("workbench");
      setActiveFigure(fid, false);
      if (names?.length) setSelection(names, { openInspect:true });
    });
  }
  function details(parent, title) {
    var d = el(parent, "details");
    el(d, "summary", null, title);
    return d;
  }
  function table(parent, headers, records) {
    var t = el(el(parent, "div", "scroll"), "table");
    var tr = el(el(t, "thead"), "tr");
    headers.forEach(function (h) { el(tr, "th", null, h); });
    var body = el(t, "tbody");
    records.forEach(function (r) {
      var line = el(body, "tr");
      r.forEach(function (v, i) { el(line, i ? "td" : "th", null, v ?? "—"); });
    });
  }
  function renderRows(parent, rows) {
    var groups = new Map();
    rows.forEach(function (row) {
      var key = JSON.stringify([row.figure, row.table]);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(row);
    });
    groups.forEach(function (items) {
      var r = items[0], top = el(parent, "div", "line");
      el(top, "h3", null, label(r.figure) + " · " + r.table);
      original(top, r.figure, items.flatMap(function (x) { return x.entities; }));
      var names = items.map(function (x) { return x.entities.join(" / ") + "  #" + x.row; });
      var fields = Array.from(new Set(items.flatMap(function (x) { return Object.keys(x.cells); })));
      table(parent, ["原表字段"].concat(names), fields.map(function (k) {
        return [k].concat(items.map(function (x) { return x.cells[k]; }));
      }));
      if (items.some(function (x) { return x.columns_omitted; })) el(parent, "p", "meta", "仅展示部分字段，请打开原图查阅完整表格。");
    });
  }
  function boundary(parent, row) {
    var c = state.crystals[row.figure], ir = c?.assetMap?.ir;
    row.drops.forEach(function (drop) {
      drop.bounds.forEach(function (bound) {
        var hi = bound.value > bound.limits[1], limit = bound.limits[hi ? 1 : 0];
        var axis = bound.axis === "y" ? "纵轴" : "横轴";
        el(parent, "h3", "finding", row.entities.join(" / ") + " 的" + axis + "值 " + bound.value +
          (hi ? " 超出上限 " : " 低于下限 ") + limit + "。");
        el(parent, "p", "meta", label(row.figure) + " · " + row.table + " 第 " + row.row + " 行  /  " + bound.field +
          "  /  第 " + drop.layer + " 层记录了这行的移除。");
        if (!ir || !c.origSvg) return;
        var wrap = el(parent, "div", "plot");
        var img = el(wrap, "img");
        img.alt = label(row.figure) + " 原始图形";
        img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(c.origSvg);
        var p = ir.panels?.length === 1 && ir.panels[0];
        var aes = ir.layers?.find(function (l) { return l.layer_id === drop.layer; })?.aes;
        var box = p?.bbox_pt, x = gkParseNum(row.cells[aes?.x]), y = gkParseNum(row.cells[aes?.y]);
        if (bound.axis === "x") x = limit; else y = limit;
        var xd = p?.x_domain, yd = p?.y_domain;
        if (p && !p.flipped && p.coord === "CoordCartesian" && box && xd && yd && x !== null && y !== null &&
            p.x_trans === "identity" && p.y_trans === "identity" && x >= xd[0] && x <= xd[1] && y >= yd[0] && y <= yd[1] &&
            xd[1] > xd[0] && yd[1] > yd[0]) {
          var pin = el(wrap, "span", "pin");
          pin.style.left = (box[0] + (x-xd[0])/(xd[1]-xd[0])*(box[2]-box[0]))/c.widthPt*100 + "%";
          pin.style.top = (box[3] - (y-yd[0])/(yd[1]-yd[0])*(box[3]-box[1]))/c.heightPt*100 + "%";
          pin.title = "显示范围边界，原始数值 " + bound.value;
          el(parent, "p", "meta", "橙色圆环标出显示边界。原图中没有补画数据点。");
        } else {
          el(parent, "p", "meta", "当前坐标无法精确定位，仅展示原图和表值。");
        }
      });
    });
    original(parent, row.figure);
  }
  function funnel(parent, row) {
    row.drops.forEach(function (d) {
      el(parent, "h3", null, "数据从哪里减少了");
      var flow = el(parent, "div", "flow");
      [[d.n_upstream,"上游记录"],[d.n_raw,"图层输入"],[d.n_built,"图层输出"]].forEach(function (pair) {
        if (pair[0] == null) return;
        var item = el(flow, "div");
        el(item, "strong", null, pair[0]);
        el(item, "span", null, pair[1]);
      });
      if (d.unreconciled_title_n != null) {
        el(parent, "p", "warning", "原图标题写有 n = " + d.unreconciled_title_n + "，与上述行数均不相同。请核对标题的统计单位和范围。");
      }
      el(parent, "p", "meta", [d.n_upstream_excluded != null && "入图前排除 " + d.n_upstream_excluded + " 行",
        d.n_dropped_oob != null && "第 " + d.layer + " 层越界 " + d.n_dropped_oob + " 行",
        d.n_dropped_na != null && "缺失 " + d.n_dropped_na + " 行"].filter(Boolean).join(" · "));
    });
  }
  function comparison(parent, h, title) {
    var top = el(parent, "div", "line");
    el(top, "h3", null, title || "假说提及与实际比较的对象");
    original(top, h.figure);
    if (h.entities.length) {
      table(parent, ["对象", "原文提及", "当前版本的检查"], h.entities.map(function (v) {
        return [v.name, v.mentioned ? "有" : "未找到", v.checked_by.join(" / ") || "无匹配回执"];
      }));
    }
    h.checks.forEach(function (c) {
      var detail = el(parent, "div", "receipt");
      detail.dataset.verdict = c.verdict;
      var verdict = {supports:"支持", refutes:"反驳", unmeasured:"未测量", insufficient_evidence:"证据不足"}[c.verdict] || c.verdict;
      var status = c.status === "current" ? verdict : c.status === "stale" ? "版本已变更，待复核" : "目标未绑定 · 原记录为" + verdict;
      el(detail, "strong", null, [label(c.figure), c.feature || c.method, status].filter(Boolean).join(" · "));
      el(detail, "div", "meta", c.id + " · " + c.table);
      if (c.status === "current" && c.focus_median != null && c.rest_median != null) {
        el(detail, "p", null, "目标组中位数 " + c.focus_median + "（n = " + c.n_focus +
          "）　对照组中位数 " + c.rest_median + "（n = " + c.n_rest + "）");
      }
      var check = details(detail, "查看原始回执、比较条件与反例");
      check.dataset.key = JSON.stringify([h.ref, c.id]);
      el(check, "p", null, "原记录 · " + c.observed);
      if (c.support_criterion) el(check, "p", null, "支持条件　" + c.support_criterion);
      if (c.refutation_criterion) el(check, "p", null, "反驳条件　" + c.refutation_criterion);
      el(check, "p", null, c.query || "没有记录比较条件");
      el(check, "p", null, "记录的反例数 " + c.n_counterexamples);
      c.counterexamples.forEach(function (ex) { el(check, "code", null, ex); });
    });
    if (!h.checks.length) el(parent, "p", "meta", "尚无检查回执。");
    el(parent, "p", "meta", "结果只适用于记录中的比较条件。假说中的其他对象和因果解释仍需独立检验。");
    if (title) return;
    var statement = details(parent, "查看假说原文");
    statement.dataset.key = h.ref;
    el(statement, "p", null, h.statement);
  }
  function sources(parent, records, choose) {
    el(parent, "h3", null, choose ? "同一编号对应多条来源，请按图选择" : "关联资料 · " + records.length + " 条");
    el(parent, "p", "meta", choose ? "选择后可复制带图名和版本的引用。" : "按汇入时间倒序排列。资料提及某个对象，并不表示已对它进行数据检查。");
    records.forEach(function (s) {
      var domain = {local_field:"本地记录", public_world:"外部来源", in_silico_model:"模型结果"}[s.domain] || s.domain;
      var d = details(parent, label(s.figure) + " · " + s.id + " · " + domain + "　" + s.title);
      d.dataset.source = s.ref;
      el(d, "p", null, s.summary);
      if (s.retrieved_at) el(d, "p", "meta", s.retrieved_at);
      if (/^https?:\/\//i.test(s.uri)) {
        var link = el(d, "a", "meta", s.uri);
        link.href = s.uri;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      } else el(d, "p", "meta", s.uri);
      var citation = el(d, "code", null, "@evidence(" + s.ref + ")");
      button(d, "复制引用", async function (ev) {
        var btn = ev.currentTarget;
        try {
          await navigator.clipboard.writeText(citation.textContent);
          btn.textContent = "已复制";
        } catch (_) {
          var range = document.createRange();
          range.selectNodeContents(citation);
          window.getSelection().removeAllRanges();
          window.getSelection().addRange(range);
          btn.textContent = "已选中，可手动复制";
        }
      });
      original(d, s.figure);
    });
  }
  function show(index) {
    var a = last[index];
    Array.from(menu.children).forEach(function (b, i) { b.setAttribute("aria-pressed", String(i === index)); });
    requestAnimationFrame(function () { menu.children[index]?.scrollIntoView({block:"nearest", inline:"nearest"}); });
    main.replaceChildren();
    main.scrollTop = 0;
    el(main, "h2", null, a.question);
    if (a.format !== "gloss-answer/v1" || Object.entries(a.captures).some(function ([fid, cap]) {
      return state.crystals[fid]?.capture_id !== cap;
    })) {
      el(main, "p", "meta", "来源不在当前归档或版本已变化，请重新生成回答。");
      return;
    }
    if (a.blocks.some(function (b) { return b.type === "coverage" || (b.type === "comparison" && b.hypothesis.entities.length); })) {
      el(main, "p", "finding", a.summary);
    }
    a.blocks.forEach(function (block) { main.appendChild(renderBlock(block)); });
    versions(main, a);
  }
  function renderBlock(block) {
    var section = document.createElement("section");
    section.dataset.answerBlock = block.type;
    switch (block.type) {
      case "value": el(section, "p", "finding", block.text); break;
      case "boundary": boundary(section, block.row); break;
      case "funnel": funnel(section, block.row); break;
      case "comparison": comparison(section, block.hypothesis); break;
      case "coverage":
        block.reports.forEach(function (h) {
          var row = details(section, (h.statement.match(/^假说\s*\d+/)?.[0] || h.ref.split("::").pop()) + "　" +
            (h.checks.map(function (c) {
              var verdict = {supports:"支持", refutes:"反驳", unmeasured:"未测量", insufficient_evidence:"证据不足"}[c.verdict];
              return [c.feature, c.status === "current" || c.verdict === "unmeasured" ? verdict : "待复核"].filter(Boolean).join(" · ");
            }).join("，") || "没有回执"));
          row.dataset.key = "coverage:" + h.ref;
          el(row, "p", null, "假说原文 · " + h.statement);
          comparison(row, h, "核验对象与条件");
        });
        break;
      case "rows": renderRows(section, block.rows); break;
      case "sources": case "choose_source": sources(section, block.sources, block.type === "choose_source"); break;
      default: el(section, "p", "meta", "此版本不支持该组件，请更新 Canvas。");
    }
    return section;
  }
  function versions(main, a) {
    var foot = details(main, "查看来源版本");
    Object.entries(a.captures).forEach(function ([fid, cap]) { el(foot, "code", null, label(fid) + " · " + fid + " / " + cap); });
    el(foot, "code", null, "回答快照 " + a.snapshot);
  }
  function mount() {
    var answers = !state.derivedPackage && state.envelope?.answers;
    if (answers === last) return;
    last = answers;
    dialog?.remove();
    reopen?.remove();
    if (!Array.isArray(answers) || !answers.length) return;
    dialog = el(document.body, "dialog");
    dialog.id = "answer-dialog";
    dialog.setAttribute("aria-label", "研究问题");
    var head = el(dialog, "div", "head");
    el(head, "strong", null, "Gloss   /   研究问题");
    el(head, "span", "meta", state.figureOrder.length + " 张图 · 本地归档");
    button(head, "返回画布  ×", function () { dialog.close(); });
    var layout = el(dialog, "div", "layout");
    menu = el(layout, "nav");
    main = el(layout, "article");
    main.setAttribute("aria-live","polite");
    answers.forEach(function (a, i) {
      var b = button(menu, "", function () { show(i); }, "question");
      el(b, "span", null, String(i+1).padStart(2,"0"));
      el(b, "b", null, a.question);
    });
    reopen = button(document.body, "研究问题  ↗", function () { dialog.showModal(); }, "reopen");
    var start = Number(new URLSearchParams(location.hash.slice(1)).get("answer")) - 1;
    show(answers[start] ? start : 0);
    dialog.showModal();
  }
  return {mount:mount, renderBlock:renderBlock, versions:versions};
})();
