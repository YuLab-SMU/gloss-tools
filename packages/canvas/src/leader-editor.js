  // Editor affordances never become part of exported SVG or compiler metadata.
  var GlossLeaderEditor = (function () {
    var ns = "http://www.w3.org/2000/svg";

    function wire(svg, records) {
      if (!svg.isConnected || !svg.closest(".crystal-board")) return;
      svg.querySelectorAll("[data-leader-hit]").forEach(function (n) { n.remove(); });
      if (state.uiMode !== "edit") return;
      Object.values(records).forEach(function (rec) {
        var hit = document.createElementNS(ns, "polyline");
        hit.setAttribute("data-leader-hit", rec.id);
        hit.setAttribute("points", rec.points.join(" "));
        hit.setAttribute("vector-effect", "non-scaling-stroke");
        hit.setAttribute("aria-label", "引线 · " + rec.text.textContent);
        rec.line.after(hit);
      });
    }

    function highlight(ui, rec, active) {
      var ring = document.createElementNS(ns, "circle");
      ring.setAttribute("cx", rec.target[0]);
      ring.setAttribute("cy", rec.target[1]);
      ring.setAttribute("r", "5.6");
      ring.setAttribute("fill", "none");
      ring.setAttribute("stroke", "#3658dd");
      ring.setAttribute("stroke-width", "1.45");
      ring.setAttribute("vector-effect", "non-scaling-stroke");
      ui.appendChild(ring);
      if (!active) return;
      var handle = ring.cloneNode();
      handle.setAttribute("cx", rec.pt[0]);
      handle.setAttribute("cy", rec.pt[1]);
      handle.setAttribute("r", "1.8");
      handle.setAttribute("stroke", "white");
      handle.setAttribute("fill", "#3658dd");
      ui.appendChild(handle);
    }

    function focusLeader(crys, svg, id, active) {
      hideCanvasActionPill();
      state.selectedAnnotation = state.selectedCalloutId = state.selectedLegendGuideId = null;
      state.selectedTextEl = { figId: crys.figure_id, elementId: id, part: active ? "leader" : "text" };
      state.selectedTextIds = [id];
      state.dockOpen = true;
      state.dockTab = "studio";
      renderSvgOverlays(crys, svg);
      renderDock();
    }

    function picker(crys, svg, selected) {
      var menu = document.createElement("select");
      menu.id = "leader-picker";
      menu.className = "input";
      menu.setAttribute("aria-label", "按标签选择引线");
      var items = Object.values(svg.__leaders);
      if (!selected) menu.add(new Option("按标签选择引线 · " + items.length, ""));
      items.forEach(function (r) { menu.add(new Option(r.text.textContent || r.id, r.id)); });
      menu.value = selected || "";
      menu.onchange = function () {
        if (!menu.value) return;
        setStageTool("select");
        focusLeader(crys, svg, menu.value, true);
      };
      return menu;
    }

    // During a drag only translate the selected glyphs and their associated
    // halo copies. Reapplying the whole scene at pointer frequency stalls
    // dense figures. A full pass on release commits the exact transforms.
    function dragPreview(crys, svg, ids) {
      if (!ids.some(function (id) { return svg.__leaders[id]; })) return null;
      var moved = [];
      ids.forEach(function (id) {
        [id].concat(crys.elMeta[id].halo_ids || []).forEach(function (labelId) {
          var text = svg.__leaderNodes[labelId];
          if (text) moved.push({ text: text, base: text.getAttribute("transform") || "" });
        });
      });
      return function (dx, dy) {
        moved.forEach(function (item) { item.text.setAttribute("transform", "translate(" + dx + "," + dy + ") " + item.base); });
        renderLabelLeaders(crys, svg);
      };
    }

    function inspector(container, crys, svg, commit) {
      var sel = state.selectedTextEl, id = sel.elementId;
      var rec = svg && svg.__leaders && svg.__leaders[id];
      if (!rec || getSelectedTextIds(crys).length !== 1) return false;
      var active = sel.part === "leader";
      var header = document.createElement("div");
      header.className = "leader-header";
      header.innerHTML = '<div class="st-seg" role="group" aria-label="编辑对象">' +
        ["文字", "引线"].map(function (label, i) {
          var picked = active === Boolean(i);
          return '<button type="button" data-label-part="' + (i ? "leader" : "text") + '" aria-pressed="' + picked +
            '" class="st-seg-btn' + (picked ? " active" : "") + '">' + label + '</button>';
        }).join("") + '</div>';
      header.prepend(picker(crys, svg, id));
      header.querySelectorAll("button").forEach(function (btn) {
        btn.onclick = function () { focusLeader(crys, svg, id, btn.dataset.labelPart === "leader"); };
      });
      container.appendChild(header);
      if (!active) return false;

      var line = rec.line, doc = crys.editDoc;
      var style = doc.leaderStyles[id] || {};
      var stroke = GlossEditorStudio.normalizeHex(line.style.stroke || line.getAttribute("stroke")) || "#64748B";
      var width = parseFloat(line.style.strokeWidth || line.getAttribute("stroke-width")) || 0.85;
      var dash = line.style.strokeDasharray || line.getAttribute("stroke-dasharray");
      var current = style.dash || (!dash || dash === "none" ? "solid" : parseFloat(dash) <= 1 ? "dot" : "dash");
      var gap = style.gap == null ? 2 : Number(style.gap);
      var all = Object.keys(svg.__leaders);
      var card = document.createElement("section");
      card.className = "st-card is-focus leader-card";
      card.setAttribute("aria-label", "引线样式");
      card.innerHTML =
        '<div class="leader-guide">' + (rec.crowded ? "标签盖住了引线端点，点击「拉开标签」移开文字。" : "拖动引线或文字调整位置，数据点保持固定。") + '</div>' +
        (rec.allowed("stroke_color") ? '<div class="st-row"><label for="leader-color" class="st-lbl">线条颜色</label>' +
          '<div class="leader-colors"><button class="btn sm" type="button" id="leader-match">取文字色</button>' +
          '<input class="st-color-well" id="leader-color" type="color" value="' + stroke + '"></div></div>' : "") +
        (rec.allowed("stroke_dasharray") ? '<div class="st-row"><span class="st-lbl">线型</span><div class="st-seg" role="group" aria-label="线型">' +
          [["solid","实线","none"], ["dash","虚线","5,3"], ["dot","点线","1,3"]].map(function (v) {
            return '<button class="st-seg-btn' + (v[0] === current ? ' active' : '') + '" data-leader-dash="' + v[0] +
              '" type="button" aria-label="' + v[1] + '" title="' + v[1] + '" aria-pressed="' + (v[0] === current) +
              '"><svg width="31" height="12" aria-hidden="true"><path d="M1 6H30" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-dasharray="' + v[2] + '"/></svg></button>';
          }).join("") + '</div></div>' : "") +
        (rec.allowed("stroke_width") ? slider("width", "线宽", width, 0.25, 3, 0.01) : "") +
        (rec.allowed("label_endpoint") ? slider("gap", "文字间距", gap, 0, 8, 0.25) : "") +
        '<div class="leader-actions"><button class="btn sm" id="leader-pull" type="button" title="沿远离数据点的方向移动文字">拉开标签</button>' +
          '<button class="btn sm" type="button" id="leader-reset">重置线条</button>' +
          (all.length > 1 ? '<button class="btn sm accent" id="leader-sync" type="button" title="将当前线条的颜色、宽度和线型应用到本图所有引线">同步全图 · ' + all.length + '</button>' : "") + '</div>';
      container.appendChild(card);

      function slider(key, label, value, min, max, step) {
        return '<label class="leader-slider"><span class="st-lbl">' + label + '</span>' +
          '<input id="leader-' + key + '" type="range" min="' + min + '" max="' + max + '" step="' + step +
          '" value="' + value + '" aria-label="' + label + '"><output>' + value.toFixed(2) + ' pt</output></label>';
      }
      function write(changes) {
        commit(crys, function (d) { d.leaderStyles[id] = Object.assign({}, style, changes); });
      }
      function button(selector, fn) {
        var btn = card.querySelector(selector);
        if (btn) btn.onclick = fn;
      }
      // Preview during the gesture. Commit just once so one undo restores
      // the previous value, regardless of how many input events fired.
      card.querySelectorAll("input").forEach(function (input) {
        var key = input.type === "color" ? "stroke" : input.id.slice(7);
        function value() { return key === "stroke" ? input.value : Number(input.value); }
        input.oninput = function () {
          if (input.type === "range") input.nextElementSibling.textContent = value().toFixed(2) + " pt";
          var previous = doc.leaderStyles[id];
          doc.leaderStyles[id] = Object.assign({}, previous, { [key]: value() });
          try {
            renderLabelLeaders(crys, svg);
            renderSvgOverlays(crys, svg);
          } finally {
            if (previous) doc.leaderStyles[id] = previous;
            else delete doc.leaderStyles[id];
          }
        };
        input.onchange = function () { write({ [key]: value() }); };
      });
      card.querySelectorAll("[data-leader-dash]").forEach(function (btn) {
        btn.onclick = function () { write({ dash: btn.dataset.leaderDash }); };
      });
      button("#leader-match", function () {
        var labelColor = GlossEditorStudio.normalizeHex(rec.text.style.fill || rec.text.getAttribute("fill"));
        if (labelColor) write({ stroke: labelColor });
        else showToast("无法读取当前文字颜色，请直接选色");
      });
      button("#leader-reset", function () {
        commit(crys, function (d) { delete d.leaderStyles[id]; });
      });
      button("#leader-pull", function () {
        var box = leaderBox(svg, rec.text, crys.elMeta[id], doc.textOffsets[id]);
        if (!box) return;
        var x = (box[0] + box[2]) / 2 - rec.target[0], y = (box[1] + box[3]) / 2 - rec.target[1];
        var dist = Math.hypot(x, y);
        nudgeSelectedText(dist ? Math.round(14 * x / dist) : 14, dist ? Math.round(14 * y / dist) : 0);
        renderDock();
      });
      button("#leader-sync", function () {
        var shared = {};
        if (rec.allowed("stroke_color")) shared.stroke = stroke;
        if (rec.allowed("stroke_width")) shared.width = Math.max(0.25, Math.min(3, width));
        if (rec.allowed("stroke_dasharray")) shared.dash = current;
        commit(crys, function (d) {
          all.forEach(function (key) { d.leaderStyles[key] = Object.assign({}, d.leaderStyles[key], shared); });
        });
        showToast("已同步 " + all.length + " 条引线，位置保持不变");
      });
      return true;
    }
    // The geometry kernel intentionally skips movable leaders. Check the
    // invariant endpoint against the original SVG, never the edited DOM.
    function checkAnchors(crys, rendered) {
      var links = (crys.assetMap.scene || {}).label_links || [];
      if (!Array.isArray(links) || !links.some(function (link) { return link && link.leader_element_id; })) return [];
      function index(markup) {
        var nodes = new DOMParser().parseFromString(markup, "image/svg+xml");
        var result = Object.create(null);
        nodes.querySelectorAll("line[data-gloss-el],polyline[data-gloss-el]").forEach(function (line) {
          var points = leaderPoints(line);
          if (points.length < 4) return;
          var ends = [new DOMPoint(points[0], points[1]), new DOMPoint(points[points.length - 2], points[points.length - 1])];
          for (var n = line; n && n.transform; n = n.parentNode) {
            var tf = n.transform.baseVal.consolidate();
            if (tf) ends = ends.map(function (p) { return p.matrixTransform(tf.matrix); });
          }
          result[line.getAttribute("data-gloss-el")] = [ends[0].x, ends[0].y, ends[1].x, ends[1].y];
        });
        return result;
      }
      var orig = index(crys.origSvg), output = index(rendered), errors = [];
      links.forEach(function (link) {
        if (!link) return;
        var key = link.leader_element_id, target = link.target_anchor_pt || link.anchor_pt;
        if (!key || !target || !orig[key]) return;
        var before = orig[key], after = output[key];
        if (!after) { errors.push({ kind: "missing_leader", element_id: key }); return; }
        var i = leaderLabelIndex(before, target) ? 0 : 2;
        var delta = Math.hypot(after[i] - before[i], after[i + 1] - before[i + 1]);
        if (!Number.isFinite(delta) || delta > 0.05) {
          errors.push({ kind: "leader_anchor_drift", element_id: key, max_delta_pt: delta });
        }
      });
      return errors;
    }

    return { picker: picker, dragPreview: dragPreview, checkAnchors: checkAnchors, wire: wire, highlight: highlight, inspector: inspector, focus: focusLeader };
  })();
