  // Record details are a read-only projection. The verbatim text, identifiers
  // and receipt are accessible even when the author supplied a shorter title.
  var GlossRecord = (function () {
    var ref = GlossReferences, data = GlossReadingData, esc = escHtml;
    var verdict = {supports:"数据支持", refutes:"数据反驳", pending_check:"待核验", unmeasured:"未测量", insufficient_evidence:"证据不足"};
    var ruling = {accepted:"采纳", ruled_out:"已排除", parked:"暂缓", spawn_verification:"安排进一步验证"};

    function id(item) {
      return item.comment_id || item.request_id || item.hypothesis_id || item.decision_id ||
        item.evidence_id || item.dossier_id || item.facet_id;
    }

    function key(r) {
      return r.kind + "/" + (id(r.entry) || JSON.stringify(r.entry));
    }

    function details(name, label, html, hint) {
      if (!html) return "";
      return '<details class="read-raw" name="record-section" data-record="' + name + '"><summary>' + esc(label) +
        (hint ? '<small>' + esc(hint) + '</small>' : "") + '</summary>' + html + '</details>';
    }

    function field(label, value, copy) {
      if (!value) return "";
      return '<div class="read-field"><span>' + esc(label) + '</span>' +
        (copy ? '<code>' + esc(value).replace(/([_./])/g,"<wbr>$1") + '</code><button type="button" data-copy-name aria-label="复制' +
          esc(label) + '" title="复制' + esc(label) + '">' + ico("copy","sm") + '</button>' :
          '<span>' + esc(value) + '</span>') + '</div>';
    }

    function symbol(ctx, name) {
      var c = ctx.crystal;
      if (ctx.entity === name) return '<strong class="read-current">' + esc(name) + '</strong>';
      var visible = data.marks(c,name).some(function (m) { return m.primary_token === name; });
      if (!visible && !data.omitted(c,name.toLowerCase()).some(function (o) { return o.entity === name; })) {
        return ref.atom(name,"name");
      }
      return '<button type="button" class="read-entity" data-entity="' + esc(name) +
        '" aria-expanded="false" title="查看本图中的 ' + esc(name) + '">' + esc(name) + '</button>';
    }

    function prose(ctx, text) {
      return ref.prose(text,ctx.crystal,function (token,kind) {
        if (kind === "entity") return symbol(ctx,token);
        var label;
        if (kind === "list") {
          var names = token.split("/");
          if (names.length < 3) return names.map(function (n) { return symbol(ctx,n); }).join("/");
          label = (names.includes(ctx.entity) ? ctx.entity : names[0]) + " 等 " + names.length + " 项";
        } else {
          var scope = ref.scope({target_scope:token},state.crystals,state.figureOrder);
          if (scope.number) label = "图 " + scope.number + (scope.table ? " 的数据表" : "");
          else if (/\.(?:gloss|csv|tsv|parquet|xlsx?|json|ya?ml|txt|md|rds|pdf|html|svg|png|py|r)(?::.*)?$/i.test(token)) {
            label = token.length > 20 ? "文件名" : token;
          } else if (ctx.crystal.tables?.[ctx.crystal.primaryTableId]?.cols?.includes(token)) {
            label = GlossHumanizer.humanizeColumn(token,ctx.crystal);
          } else if (/^(?:EV|HYP|DEC|CHK|FOC|REQ)-/.test(token)) label = "记录编号";
          else if (token.length > 20) label = token.includes("://") ? "来源地址" : "原始名称";
          else return ref.atom(token,"code");
        }
        return '<button type="button" class="read-entity read-ref" aria-expanded="false" data-reference="' +
          esc(token) + '" data-ref-kind="' + kind + '">' + esc(label) + '</button>';
      });
    }

    function paragraph(ctx, text) {
      if (!text) return "";
      var parts = String(text).split(/(?<=[。！？；])(?=\S)/);
      return parts.map(function (s) {
        var chunks = s.length > 72 ? s.split(/(?<=[，：])(?=\S)/) : [s];
        return '<p>' + chunks.map(function (clause) { return prose(ctx,clause); }).join("<br>") + '</p>';
      }).join("");
    }

    function objects(ctx, rows) {
      return '<dl class="read-objects">' + rows.map(function (row) {
        return '<div><dt>' + esc(row[0]) + '</dt><dd>' +
          row[1].map(function (name) { return symbol(ctx,name); }).join(" ") + '</dd></div>';
      }).join("") + '</dl>';
    }

    function receipt(check) {
      var scope = ref.scope(check,state.crystals,state.figureOrder);
      var hint = "";
      if (scope.target) {
        var tables = scope.target.tables || {};
        var matrix = /^matrix_/.test(scope.table) && Object.prototype.hasOwnProperty.call(tables,scope.table);
        hint = "图 " + scope.number + (matrix ? " · 热图" : "");
      }
      var name = ref.checkFeature(check), kind = ref.featureKind(name,scope);
      var label = kind === "column" ? GlossHumanizer.humanizeColumn(name,scope.target) : name;
      var raw = field("文件",scope.file,true) + field("数据表",scope.table,true) + field("核验编号",check.check_id,true);
      if (kind === "column") raw += field("变量",name,true);
      var text = (scope.mismatch ? '<p class="read-scope">核验使用的是另一版数据。</p>' : "") +
        field(kind === "column" ? "比较指标" : "比较对象",label,false);
      if (Number.isFinite(check.focus_median) && Number.isFinite(check.rest_median)) {
        var metric = /^matrix_log2fc$/i.test(scope.table) ? "log₂FC 中位数" : "中位数";
        function median(label,n,x) {
          return '<div><dt>' + label + (Number.isInteger(n) ? ' · n = ' + n : "") +
            '</dt><dd>' + esc(x) + '</dd></div>';
        }
        text += '<dl class="read-medians"><div><dt>分组</dt><dd>' + metric + '</dd></div>' +
          median("关注组",check.n_focus,check.focus_median) + median("参照组",check.n_rest,check.rest_median) + '</dl>';
      }
      if (check.disclosure) text += '<p>' + ref.prose(check.disclosure) + '</p>';
      else if (check.observed_result && !Number.isFinite(check.focus_median)) text += '<p>' + ref.prose(check.observed_result) + '</p>';
      var original = field("查询",check.query_summary,true) + field("结果",check.observed_result,true);
      if (original) raw += '<details data-record="query"><summary>核验原文</summary>' + original + '</details>';
      return {feature:label, kind:kind, hint:hint, stale:scope.mismatch, raw:raw, text:text, status:verdict[check.verdict] || "待核验"};
    }

    function verification(ctx, item) {
      var checks = (item.reverification_checks || []).map(receipt);
      var only = checks.length === 1 && checks[0], status = verdict[item.reverification_status] || "待核验";
      var stale = ctx.stale || checks.some(function (v) { return v.stale; });
      var note = "核验针对这条假说，单个数据点无法证明它。";
      if (stale) {
        status = "需重新核验";
        note = "核验记录与当前图表的版本不一致。";
      } else if (only && only.feature) {
        note = "本次比较了 " + (only.kind === "row" ? symbol(ctx,only.feature) : ref.atom(only.feature,"name"));
        if (only.kind === "row" && ctx.entity && only.feature !== ctx.entity && data.describe(ctx.crystal).unit === "基因" &&
            data.marks(ctx.crystal,ctx.entity).length) {
          note += "，未直接核验 " + symbol(ctx,ctx.entity);
        }
        note += "。";
      } else if (!checks.length) note = "没有附带核验过程。";
      if (ctx.indirect && !stale) note = symbol(ctx,ctx.entity) + " 出现在引用的证据中。" + note;
      var process = checks.map(function (v) {
        return '<section class="read-check">' + (!only || v.status !== status ?
          '<b>' + esc([v.hint,v.status].filter(Boolean).join(" · ")) + '</b>' : "") +
          (v.text || '<p>未附带比较明细。</p>') + '</section>';
      }).join("");
      var identifiers = checks.map(function (v) { return v.raw; }).join("");
      return {
        html:'<div class="read-result"><strong>' + esc(status) + '</strong><p>' + note + '</p></div>' +
          details("checks","核验过程",process,only && only.hint || checks.length + " 项"),
        raw:identifiers
      };
    }

    function render(ctx,r) {
      var item = r.entry, rid = id(item);
      var type, title, body = "", extra = "", raw = "", checks;
      if (r.kind === "comment") {
        type = item.status === "resolved" ? "已解决的批注" : "批注";
        var msgs = item.messages || [];
        body = msgs.length ? msgs[0].body : item.comment_id;
        extra = '<button type="button" class="read-action read-link" data-thread="' + esc(item.comment_id) + '">' +
          (msgs.length > 1 ? "查看 " + (msgs.length - 1) + " 条回复" : "查看与回复") + '</button>';
      } else if (r.kind === "request") {
        type = item.status === "resolved" ? "AI 已处理" : "已提问 · 等待处理";
        title = item.prompt;
        body = item.resolution_note;
      } else if (r.kind === "hypothesis") {
        type = ctx.browser ? "研究假说" : "关联假说";
        body = item.statement;
        checks = verification(ctx,item);
      } else if (r.kind === "decision") {
        type = "研究决定";
        title = ruling[item.disposition] || item.disposition;
        body = item.rationale;
      } else {
        type = r.kind === "evidence" ? (({local_field:"本地依据", public_world:"外部依据", in_silico_model:"模型预测"})[item.domain] || "依据") :
          (String(item.added_by || "").startsWith("agent") ? "AI 整理 · 待核对" : "补充资料");
        title = item.title;
        body = item.claim_summary || item.summary || item.claim;
      }

      var guide = !state.derivedPackage && ref.guide(state.livingSpec,rid,body);
      var content = "";
      if (guide) {
        if (r.kind === "decision" && title && title !== guide.title) type += " · " + title;
        content = '<h3>' + esc(guide.title) + '</h3>' +
          (typeof guide.summary === "string" ? paragraph(ctx,guide.summary) : "") + objects(ctx,guide.objects.slice(0,2));
        if (guide.objects.length > 2) {
          var rest = guide.objects.slice(2);
          var label = rest.slice(0,2).map(function (row) { return row[0]; }).join("、") + (rest.length > 2 ? "等" : "");
          content += details("names",label,objects(ctx,rest));
        }
        raw = (title && title !== guide.title ? '<p>' + ref.prose(title,ctx.crystal) + '</p>' : "") +
          '<p class="read-verbatim">' + ref.prose(body,ctx.crystal) + '</p>';
      } else {
        if (title) content = String(title).length <= 48 ? '<h3>' + prose(ctx,title) + '</h3>' : paragraph(ctx,title);
        if (ctx.browser && r.kind === "evidence" && title && String(body || "").length > 110) {
          content += details("body","查看记录全文",paragraph(ctx,body));
        } else content += paragraph(ctx,body);
        // Compact labels are for reading. Preserve a selectable, exact text
        // version whenever names were collapsed in the body or title.
        if (content.includes("data-reference=")) raw = [title,body].filter(Boolean).map(function (s) {
          return '<p class="read-verbatim">' + ref.prose(s,ctx.crystal) + '</p>';
        }).join("");
      }

      if (ctx.browser && ctx.entity && r.kind === "evidence" &&
          (item.anchors?.entity_ids || item.entity_ids || []).includes(ctx.entity)) {
        content = '<p class="rs-reason">这条记录列出了 ' + symbol(ctx,ctx.entity) + '。</p>' + content;
      }
      var source = String(item.source_uri || "");
      var author = item.added_by || item.reviewer || item.messages && item.messages[0] && item.messages[0].author;
      var meta = field("记录人",author,false) + field("日期",r.time && new Date(r.time).toISOString().slice(0,10),false) +
        field("编号",rid,true) + (r.link ? field(r.kind === "hypothesis" ? "关联依据" : "关联对象",r.link,true) : "");
      if (source) meta += /^https?:\/\//i.test(source) ?
        '<div class="read-field"><span>来源</span><a target="_blank" rel="noopener noreferrer" href="' +
          esc(source) + '" title="' + esc(source) + '">' + esc(source.split("/")[2]) + ' ↗</a></div>' : field("来源",source,true);
      return '<article class="read-entry"><div class="read-type">' + esc(type) + '</div>' + content + extra +
        (checks ? checks.html : "") + details("source",raw ? "原文与来源" : "来源与记录信息",
          raw + meta + (checks ? checks.raw : "")) + '</article>';
    }

    // Inspect a second name without replacing the selected mark or the record.
    function closePreview(panel, focus) {
      var preview = panel && panel.querySelector(".read-preview");
      if (!preview) return false;
      var trigger = panel.querySelector(".read-entity[aria-expanded=true]");
      if (trigger) {
        trigger.setAttribute("aria-expanded","false");
        if (focus) trigger.focus({preventScroll:true});
      }
      preview.remove();
      return true;
    }

    function preview(panel,c,button) {
      var expanded = button.getAttribute("aria-expanded") === "true";
      closePreview(panel,false);
      if (expanded) return;
      var name = button.dataset.entity, token = button.dataset.reference;
      var div = document.createElement("div");
      div.className = "read-preview";
      if (token) {
        var scope = ref.scope({target_scope:token},state.crystals,state.figureOrder);
        div.innerHTML = button.dataset.refKind === "list" ?
          '<div role="status" class="read-list">' + token.split("/").map(function (t) { return ref.atom(t,"name"); }).join(" ") + '</div>' :
          '<div role="status">' + (scope.table ? field("文件",scope.file,true) + field("数据表",scope.table,true) :
            field("原名",token,true)) + '</div>';
      } else {
        div.innerHTML = '<div role="status"><strong>' + esc(name) + ' · 本图</strong><br>' + esc(previewText(c,name)) + '</div>';
      }
      div.insertAdjacentHTML("beforeend",'<button type="button" data-close-preview aria-label="关闭预览">' + ico("close","sm") + '</button>');
      button.setAttribute("aria-expanded","true");
      button.closest("dl,p,h3").after(div);
      div.scrollIntoView({block:"nearest"});
    }

    function previewText(c,name) {
      var hits = data.marks(c,name).filter(function (m) { return m.primary_token === name; });
      var message = hits.length ? "本图中有 " + hits.length + " 个匹配项" : "超出坐标范围，本图未显示。";
      if (hits.length === 1) {
        var fact = data.fact(data.describe(c),data.asMark(c,hits[0]));
        message = fact.pairs.map(function (p) { return p.join("  "); }).join(" · ") || "本图中的数据点";
      }
      return message;
    }

    return {verdict:verdict, ruling:ruling, render:render,key:key,closePreview:closePreview,preview:preview};
  })();
