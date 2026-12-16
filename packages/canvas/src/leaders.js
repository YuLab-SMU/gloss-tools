  // A compiled leader has two owners. Its data-side endpoint comes from the
  // source SVG (ggrepel leaves some clearance around the mark). Only its
  // label-side endpoint follows layout. Never infer a target by proximity.
  function leaderEnd(anchor, box, gap) {
    var cx = (box[0] + box[2]) / 2, cy = (box[1] + box[3]) / 2;
    var x = anchor[0] - cx, y = anchor[1] - cy;
    var length = Math.hypot(x, y);
    if (!length) return null;
    var t = Math.min(x ? (box[2] - box[0]) / (2 * Math.abs(x)) : Infinity,
                     y ? (box[3] - box[1]) / (2 * Math.abs(y)) : Infinity);
    if (t >= 1) return null;
    t += Math.min(gap / length, (1 - t) * 0.8);
    return [cx + t * x, cy + t * y];
  }

  function leaderBox(svg, text, em, offset) {
    // Map the measured glyph box into page units, including rotated text,
    // nested transforms, pan and zoom. Detached exports use the same live label.
    if (text && text.isConnected) {
      var b = text.getBBox(), root = svg.getScreenCTM(), m = text.getScreenCTM();
      if (b.width && b.height && root && m) {
        var mat = root.inverse().multiply(m);
        var cx = b.x + b.width / 2, cy = b.y + b.height / 2;
        var x = cx * mat.a + cy * mat.c + mat.e, y = cx * mat.b + cy * mat.d + mat.f;
        var w = (Math.abs(mat.a * b.width) + Math.abs(mat.c * b.height)) / 2;
        var h = (Math.abs(mat.b * b.width) + Math.abs(mat.d * b.height)) / 2;
        if (Number.isFinite(x + y + w + h)) return [x - w, y - h, x + w, y + h];
      }
    }
    return em.bbox && em.bbox.map(function (v, i) { return v + (offset ? (i % 2 ? offset.dy : offset.dx) : 0); });
  }

  function leaderPoints(line) {
    if (line.localName === "line") {
      return ["x1", "y1", "x2", "y2"].map(function (k) { return Number(line.getAttribute(k)); });
    }
    return (line.getAttribute("points") || "").trim().split(/[ ,\s]+/).map(Number);
  }

  function leaderLabelIndex(points, target) {
    var last = points.length - 2;
    return Math.hypot(points[0] - target[0], points[1] - target[1]) <=
           Math.hypot(points[last] - target[0], points[last + 1] - target[1]) ? last : 0;
  }

  function renderLabelLeaders(crys, svg) {
    var ns = "http://www.w3.org/2000/svg";
    var prev = svg.querySelector("#gloss-label-leaders");
    if (prev) prev.remove();
    var doc = crys.editDoc, styles = doc.textStyles || {};
    var scene = crys.assetMap.scene || {}, links = Array.isArray(scene.label_links) ? scene.label_links : [];
    var records = svg.__leaders = Object.create(null);
    if (!links.length && !Object.keys(styles).length) return;
    var byId = svg.__leaderNodes;
    if (!byId) {
      byId = svg.__leaderNodes = Object.create(null);
      (svg.__glossElNodes || svg.querySelectorAll("[data-gloss-el]")).forEach(function (el) {
        byId[el.getAttribute("data-gloss-el")] = el;
      });
    }
    var group = document.createElementNS(ns, "g");
    group.id = "gloss-label-leaders";
    group.setAttribute("pointer-events", "none");
    var seen = Object.create(null);
    var contract = (scene.role_contracts || {}).leader_line || {};
    var allowed = function (key) {
      return !(contract.locked || []).includes(key) && !(contract.gated || []).includes(key) &&
        (!contract.editable || contract.editable.includes(key));
    };
    function attach(id, link) {
      var em = crys.elMeta[id], text = byId[id], off = doc.textOffsets[id], ts = styles[id] || {};
      if (!em || !text || em.tag !== "text" || em.is_halo_clone || em.edit_policy === "geometry_locked") return;
      var target = link ? link.target_anchor_pt || link.anchor_pt : em.center;
      if (!Array.isArray(target) || target.length !== 2 || !target.every(Number.isFinite)) return;
      var key = link && link.leader_element_id;
      var line = byId[key || ("ELDR_" + id)];
      var opts = (doc.leaderStyles || {})[id] || {};
      var native = Boolean(line);
      if (native && !key && line.getAttribute("data-gloss-leader") !== "true") return;
      if (key && (!line || !crys.elMeta[key] || !["leader_line", "leader"].includes(crys.elMeta[key].semantic_role))) return;
      if (native && !["line", "polyline"].includes(line.localName)) return;
      if (native && allowed("leader_visibility") && (ts.hidden || line.__leaderHidden)) {
        line.style.display = ts.hidden ? "none" : "";
        line.__leaderHidden = Boolean(ts.hidden);
        if (ts.hidden) return;
      }
      if (!native) {
        if (!allowed("label_endpoint") || ts.hidden || !off || Math.hypot(off.dx, off.dy) < 7 || (!link && !ts.leader)) return;
        line = document.createElementNS(ns, "line");
        line.setAttribute("data-gloss-leader", "true");
        line.setAttribute("x1", target[0]);
        line.setAttribute("y1", target[1]);
        line.style.stroke = link ? "#64748B" : ts.fill || "#475569";
        line.style.strokeWidth = "0.85";
        line.style.strokeDasharray = "2.5,2";
      }
      var original = line.__leaderOriginal || (line.__leaderOriginal = leaderPoints(line));
      if (original.length < 4 || original.length % 2 || !original.every(Number.isFinite)) return;
      var idx = native ? leaderLabelIndex(original, target) : 2;
      var tail = idx ? 0 : original.length - 2;
      var fixed = original.slice(tail, tail + 2);
      var joint = idx ? idx - 2 : 2;
      var pt = original.slice(idx, idx + 2);
      var roleStyle = doc.globalTypography.roleStyles[em.semantic_role];
      var layoutChanged = off || opts.gap != null || roleStyle || doc.globalTypography.fontFamily ||
        ts.fontSize || ts.rotation || ts.fontWeight || ts.fontFamily || ts.textAnchor ||
        doc.textOverrides[id] != null || doc.translationActive;
      var crowded = false;
      if ((!native || layoutChanged) && allowed("label_endpoint")) {
        var bb = leaderBox(svg, text, em, off);
        var end = bb && leaderEnd(original.slice(joint, joint + 2), bb, opts.gap == null ? 2 : Math.min(8, Math.max(0, Number(opts.gap))));
        if (end && end.every(Number.isFinite)) pt = end;
        else { crowded = true; pt = fixed; }
      }
      if (!native && (crowded || Math.hypot(pt[0] - fixed[0], pt[1] - fixed[1]) < 3)) return;
      if (!native) {
        group.appendChild(line);
        if (!link) {
          // Preserve the origin dot on the older, optional text tether.
          var dot = document.createElementNS(ns, "circle");
          dot.setAttribute("cx", fixed[0]); dot.setAttribute("cy", fixed[1]); dot.setAttribute("r", "1.9");
          dot.style.fill = line.style.stroke;
          group.appendChild(dot);
        }
      }
      var points = original.slice();
      points[idx] = pt[0]; points[idx + 1] = pt[1];
      if (!native || layoutChanged || line.__leaderMoved) {
        if (line.localName === "line") {
          line.setAttribute(idx ? "x2" : "x1", String(+pt[0].toFixed(3)));
          line.setAttribute(idx ? "y2" : "y1", String(+pt[1].toFixed(3)));
        } else line.setAttribute("points", points.join(" "));
        line.__leaderMoved = Boolean(layoutChanged);
      }
      if (allowed("stroke_color") && /^#[\da-f]{6}$/i.test(opts.stroke)) line.style.stroke = opts.stroke;
      if (allowed("stroke_width") && opts.width >= 0.25 && opts.width <= 3) line.style.strokeWidth = String(opts.width);
      if (allowed("stroke_dasharray") && ["solid","dash","dot"].includes(opts.dash)) {
        line.style.strokeDasharray = { solid: "none", dash: "4,2.5", dot: "1,2" }[opts.dash];
      }
      if (link) {
        line.__labelId = id;
        records[id] = { id: id, text: text, line: line, target: target, fixed: fixed, pt: pt, points: points,
          native: native, crowded: crowded, allowed: allowed };
      }
    }
    links.forEach(function (link) {
      if (!link || !link.label_element_id || seen[link.label_element_id]) return;
      seen[link.label_element_id] = true;
      attach(link.label_element_id, link);
    });
    Object.keys(styles).forEach(function (id) {
      if (!seen[id] && styles[id] && styles[id].leader) attach(id, null);
    });
    if (group.childNodes.length) svg.insertBefore(group, svg.querySelector("#gloss-user-callouts"));
    if (typeof GlossLeaderEditor !== "undefined") GlossLeaderEditor.wire(svg, records);
  }

  function protectedLeader(crys, ids) {
    var svg = _svgMountCache[crys.figure_id];
    return svg && svg.__leaders && ids.some(function (id) {
      var rec = svg.__leaders[id];
      return rec && rec.native && !rec.allowed("leader_visibility");
    });
  }
