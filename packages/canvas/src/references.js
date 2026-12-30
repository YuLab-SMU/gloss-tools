  // Names in records are display references only. Recognizing a word never
  // creates a data binding, an evidence link or a scientific classification.
  var GlossReferences = (function () {
    function own(obj, key) {
      return obj && Object.prototype.hasOwnProperty.call(obj,key) ? obj[key] : null;
    }

    function guide(spec, id, source) {
      var g = id && source && own(spec && spec.record_guides,id);
      // A reused ID or edited statement invalidates the editorial interpretation.
      if (!g || typeof source !== "string" || g.source !== source || typeof g.title !== "string" || !g.title.trim() ||
          !Array.isArray(g.objects) || !g.objects.length) return null;
      return g.objects.every(function (row) {
        return Array.isArray(row) && row.length === 2 && typeof row[0] === "string" && row[0].trim() &&
          Array.isArray(row[1]) && row[1].length && row[1].every(function (s) {
            return typeof s === "string" && s.trim() && source.includes(s);
          });
      }) ? g : null;
    }

    // Only structurally bound, exact names are interactive. Unknown mixed-case
    // symbols retain their spelling without guessing e.g. gene versus protein.
    function atom(text, kind) {
      var tag = kind === "code" ? "code" : "span";
      return "<" + tag + ' class="ref-' + kind + '">' + escHtml(text) + "</" + tag + ">";
    }

    function prose(text, c, render) {
      var value = String(text ?? ""), last = 0, html = "";
      var columns = c?.tables?.[c.primaryTableId]?.cols;
      // Keep symbols with a numeric suffix (MEK1/2) intact. Render original
      // substrings once, never run replacements against previously built HTML.
      var re = /(?:https?|local):\/\/[^\s<>"'，。；）]+|[\u4e00-\u9fff]{2,8}(?=\s*[（(]\s*\d+(?:\.\d+)?\s?[μµunpm]M\b)|\d+(?:\.\d+)?\s?(?:[μµunpm]M|h|min|mg|mL)\b|(?:\.{0,2}\/)?[A-Za-z0-9_][\w.-]*(?:\/[\w.-]+)*(?:::[\w]+(?:\(\))?|:[\w.-]+)?/g;
      var m;
      while ((m = re.exec(value))) {
        var t = m[0].replace(/[.]+$/,""), replacement;
        if (/^[\d.-]+$/.test(t)) continue;
        var ids = own(c && c.entityToMarks,t);
        var names = t.split("/");
        var list = names.length > 1 && names.every(function (name) {
          return /^[A-Z][A-Za-z0-9_-]*$/.test(name) && /[A-Z0-9]/.test(name.slice(1));
        });
        if (Array.isArray(ids) && ids.some(function (id) { return c.elMeta?.[id]?.primary_token === t; })) {
          replacement = render ? render(t,"entity") : atom(t,"name");
        } else if (columns?.includes(t)) {
          replacement = render ? render(t,"code") : atom(t,"code");
        } else if (list) {
          replacement = render ? render(t,"list") : names.map(function (n) { return atom(n,"name"); }).join("/");
        } else if (/^[\u4e00-\u9fff]|\d\s?[μµunpm]M$/.test(t) || /^[A-Za-z][\w-]*(?:\/\d+)+$/.test(t)) {
          replacement = atom(t,"name");
        } else if (/[_:/]|\.[A-Za-z]|^(?:EV|HYP|DEC|CHK|FOC|REQ)-/.test(t)) {
          replacement = render ? render(t,"code") : atom(t,"code");
        } else if (/^[A-Z]{2}|[a-z][A-Z]|[a-zA-Z]\d|\d[a-zA-Z]/.test(t)) {
          replacement = atom(t,"name");
        } else continue;
        html += escHtml(value.slice(last,m.index)) + replacement;
        last = m.index + t.length;
      }
      return html + escHtml(value.slice(last));
    }

    function recordRef(c, id) {
      var cap = c.workspace?.workspace?.source_capture_id || c.workspace?.source_capture_id || c.capture_id;
      return [c.figure_id, cap, id].join("::");
    }

    function resolveRecord(kind, id, figures) {
      var hits = [];
      Object.values(figures).forEach(function (c) {
        var ws = c.workspace, cap = ws?.workspace?.source_capture_id || ws?.source_capture_id;
        if (!ws || (cap && cap !== c.capture_id)) return;
        var list = kind === "evidence" ? ws.evidence : ws.hypotheses;
        (list || []).forEach(function (entry) {
          var local = entry[kind + "_id"];
          if (local && (local === id || recordRef(c, local) === id)) hits.push({ c:c, entry:entry, id:local });
        });
      });
      return hits.length === 1 ? hits[0] : null;
    }

    function checkFeature(check) {
      if (typeof check.compared_feature === "string" && check.compared_feature) return check.compared_feature;
      // Older engine receipts have a fixed template but no compared_feature field.
      var m = /^Compare '([^'\r\n]+)' in focus \[.*\] \(n=\d+\) vs reference peers \(n=\d+\), expecting \w+$/.exec(check.query_summary || "");
      return m && m[1];
    }

    // Naming a file in prose is enough for navigation. Only a bound receipt
    // can turn that name into a verified target for comparison.
    function fileReference(raw, figures, order) {
      var split = /^(.*\.gloss(?:\.zip)?)(?::(.+))?$/i.exec(raw);
      var file = split ? split[1] : raw, table = split && split[2] || "";
      var fid = file.split(/[\\/]/).pop().replace(/\.gloss(?:\.zip)?$/i,"");
      var target = split && own(figures,fid);
      return {file:file, table:table, number:target ? order.indexOf(fid)+1 : 0};
    }

    function scope(check, figures, order) {
      var ref = fileReference(String(check.target_scope || ""), figures, order);
      var target = ref.number && own(figures,order[ref.number - 1]);
      var mismatch = Boolean(target && check.bound_capture_id && target.capture_id !== check.bound_capture_id);
      var bound = target && check.bound_capture_id && !mismatch;
      return {...ref, number:bound ? ref.number : 0, mismatch:mismatch, target:bound ? target : null};
    }

    // A comparison can be across columns of a matrix or rows of a table.
    // A metric column is not the identity of the item under investigation.
    function featureKind(name, scope) {
      var table = own(scope.target?.tables,scope.table);
      if (!name || !table) return null;
      if (table.cols?.includes(name)) return "column";
      if (table.cols?.includes("row_label") && table.rows?.some(function (r) { return r.row_label === name; })) return "row";
      return null;
    }

    async function copyName(button) {
      var code = button.previousElementSibling;
      try {
        await navigator.clipboard.writeText(code.textContent);
        showToast("已复制");
      } catch (e) {
        var range = document.createRange(), selection = window.getSelection();
        range.selectNodeContents(code);
        selection.removeAllRanges();
        selection.addRange(range);
        showToast("已选中，可手动复制");
      }
    }

    return { recordRef:recordRef, resolveRecord:resolveRecord, copyName:copyName, guide:guide, atom:atom, prose:prose, checkFeature:checkFeature, fileReference:fileReference, scope:scope, featureKind:featureKind };
  })();
