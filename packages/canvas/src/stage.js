  /* ===== PRIMITIVES 1, 2 & 3: SPATIAL STAGE, ADDRESSING BUS & GUARDED DIRECT MANIPULATION ===== */

  var _svgMountCache = {}; // { figId: svgEl }
  var _inlineEditCtx = null;

  function getActiveSvgMarkup(crys) {
    var vid = crys.editDoc.activeViewId;
    if (vid && vid !== "__original__" && crys.views && crys.views[vid] && crys.views[vid].svg) {
      return crys.views[vid].svg;
    }
    return crys.origSvg;
  }

  function applyViewportTransform() {
    var deck = document.getElementById("board-deck");
    var vp = document.getElementById("stage-viewport");
    var lbl = document.getElementById("lbl-zoom-pct");
    if (deck) {
      deck.style.transform = "translate3d(" + state.panX.toFixed(1) + "px, " + state.panY.toFixed(1) + "px, 0) scale(" + state.zoom + ")";
    }
    if (vp) {
      vp.classList.toggle("can-pan", (state.spacePressed || state.zoom > 1.01) && !state.brushTool && !state.commentTool);
      vp.classList.toggle("brush-active", state.brushTool);
      vp.classList.toggle("comment-active", state.commentTool);
    }
    if (lbl) GlossMotion.renderOdometer(lbl, Math.round(state.zoom * 100) + "%");
    hideCanvasActionPill();
    closeCommentPopover();
  }

  function setZoom(next) {
    state.zoom = Math.max(0.4, Math.min(4.0, Math.round(next * 100) / 100));
    if (state.zoom <= 1.01) { state.panX = 0; state.panY = 0; }
    applyViewportTransform();
  }

  function zoomAtClientPoint(next, clientX, clientY) {
    var oldZoom = state.zoom;
    var nextZoom = Math.max(0.4, Math.min(4.0, Math.round(next * 100) / 100));
    if (Math.abs(nextZoom - oldZoom) < 1e-4) return;
    var deck = document.getElementById("board-deck");
    if (deck && isFinite(clientX) && isFinite(clientY)) {
      var rect = deck.getBoundingClientRect();
      var curCx = rect.left + rect.width / 2;
      var curCy = rect.top + rect.height / 2;
      var ratio = nextZoom / oldZoom;
      state.panX = state.panX + (clientX - curCx) * (1 - ratio);
      state.panY = state.panY + (clientY - curCy) * (1 - ratio);
    }
    state.zoom = nextZoom;
    if (nextZoom <= 1.01 && nextZoom < oldZoom) { state.panX = 0; state.panY = 0; }
    applyViewportTransform();
  }

  function showHoverHud(payload) {
    var hud = document.getElementById("hover-hud");
    if (!hud || !payload) return;
    var parts = ['<span class="hh-dot" style="background:' + escHtml(payload.dotColor || "#1d4e89") + ';"></span>'];
    parts.push('<span class="hh-title">' + escHtml(payload.title || "") + "</span>");
    (payload.kvs || []).slice(0, 3).forEach(function (kv) {
      parts.push('<span class="hh-sep"></span><span class="hh-kv"><span class="hh-k">' + escHtml(kv[0]) + '</span><span class="hh-v">' + escHtml(kv[1]) + "</span></span>");
    });
    if (payload.extraHtml) parts.push(payload.extraHtml);
    if (payload.badge) parts.push('<span class="hh-sep"></span><span class="hh-meta">' + escHtml(payload.badge) + "</span>");
    hud.innerHTML = parts.join("");
    hud.classList.add("visible");
  }

  function hideHoverHud() {
    var hud = document.getElementById("hover-hud");
    if (hud) hud.classList.remove("visible");
  }

  function isWhiteHaloText(node) {
    var st = (node.style.stroke || node.getAttribute("stroke") || "").trim().toLowerCase();
    var fl = (node.style.fill || node.getAttribute("fill") || "").trim().toLowerCase();
    return st === "#ffffff" || st === "#fff" || st === "white" || st === "rgb(255, 255, 255)" ||
      fl === "#ffffff" || fl === "#fff" || fl === "white" || fl === "rgb(255, 255, 255)";
  }

  function isPureNumericLabel(s) {
    var t = String(s || "").trim();
    if (!t) return true;
    return /^[+-]?(\d+(\.\d+)?|\.\d+)([eE][+-]?\d+)?%?$/.test(t) || /^\(\d+\)$/.test(t);
  }

  var FONT_STACKS = {
    sans: "Arial, Helvetica, 'PingFang SC', sans-serif",
    serif: "Georgia, 'Times New Roman', 'Songti SC', serif",
    mono: "ui-monospace, 'SF Mono', Menlo, monospace",
  };

  /* Unclip text-only <g clip-path> wrappers (never touching data-mark panels!) & expand screen viewBox for negative-x R/svglite titles */
  function prepareSafeSvgViewport(crys, svg) {
    if (!svg) return;
    if (!svg.getAttribute("viewBox")) {
      svg.setAttribute("viewBox", "0 0 " + crys.widthPt + " " + crys.heightPt);
    }
    svg.setAttribute("data-orig-viewbox", svg.getAttribute("viewBox"));

    // Release clip-path ONLY on pure-text <g> wrappers so titles (x=-2.88) & dragged labels never get sliced
    svg.querySelectorAll("g[clip-path]").forEach(function (g) {
      var hasText = Boolean(g.querySelector("text"));
      if (!hasText) return;
      var hasGeom = Boolean(g.querySelector("circle, rect, path, line, polyline, polygon, ellipse, image"));
      if (!hasGeom) {
        g.setAttribute("data-orig-clip", g.getAttribute("clip-path") || "");
        g.removeAttribute("clip-path");
      }
    });

    // If any text sits left of x=0 (e.g. svglite x="-2.88") or slightly beyond page width, expand screen viewBox cleanly
    var minX = 0, minY = 0;
    svg.querySelectorAll("text[x]").forEach(function (t) {
      var xv = parseFloat(t.getAttribute("x") || "0");
      if (isFinite(xv) && xv < minX) minX = xv;
    });
    if (minX < -0.2) {
      var padX = Math.ceil(Math.abs(minX) + 5);
      svg.setAttribute("viewBox", (-padX) + " -3 " + (crys.widthPt + padX * 2) + " " + (crys.heightPt + 6));
    }
  }

  /* Render optional hairline leader lines for moved editable labels (sty.leader === true) */
  function renderLabelLeaders(crys, svg) {
    var ns = "http://www.w3.org/2000/svg";
    var prev = svg.querySelector("#gloss-label-leaders");
    if (prev) prev.remove();
    var doc = crys.editDoc;
    if (!doc || !doc.textStyles || !doc.textOffsets) return;

    var g = document.createElementNS(ns, "g");
    g.setAttribute("id", "gloss-label-leaders");
    g.setAttribute("pointer-events", "none");
    var count = 0;

    Object.keys(doc.textStyles).forEach(function (eid) {
      var sty = doc.textStyles[eid];
      if (!sty || !sty.leader || sty.hidden) return;
      var off = doc.textOffsets[eid];
      if (!off || Math.hypot(off.dx, off.dy) < 7) return;
      var em = crys.elMeta[eid];
      if (!em || !em.center) return;
      var ax = em.center[0], ay = em.center[1];
      var lx = ax + off.dx, ly = ay + off.dy;
      var ex = lx, ey = ly;
      var tNode = svg.querySelector('[data-gloss-el="' + eid + '"]');
      if (tNode && tNode.getBBox) {
        try {
          var bb = tNode.getBBox();
          if (bb && bb.width > 0.5 && bb.height > 0.5) {
            var bx0 = bb.x + off.dx - 2.5, by0 = bb.y + off.dy - 1.8;
            var bx1 = bb.x + bb.width + off.dx + 2.5, by1 = bb.y + bb.height + off.dy + 1.8;
            var cx = (bx0 + bx1) / 2, cy = (by0 + by1) / 2;
            // Ray from (ax, ay) toward box center (cx, cy), stopping cleanly at the text bounding box edge
            var vx = cx - ax, vy = cy - ay;
            var bestT = 1.0;
            [
              vx !== 0 ? (bx0 - ax) / vx : -1,
              vx !== 0 ? (bx1 - ax) / vx : -1,
              vy !== 0 ? (by0 - ay) / vy : -1,
              vy !== 0 ? (by1 - ay) / vy : -1,
            ].forEach(function (t) {
              if (t > 0 && t < bestT) {
                var px = ax + vx * t, py = ay + vy * t;
                if (px >= bx0 - 0.5 && px <= bx1 + 0.5 && py >= by0 - 0.5 && py <= by1 + 0.5) bestT = t;
              }
            });
            ex = ax + vx * bestT;
            ey = ay + vy * bestT;
          }
        } catch (e) {}
      }
      if (Math.hypot(ex - ax, ey - ay) < 3) return;

      var line = document.createElementNS(ns, "line");
      line.setAttribute("x1", ax.toFixed(2)); line.setAttribute("y1", ay.toFixed(2));
      line.setAttribute("x2", ex.toFixed(2)); line.setAttribute("y2", ey.toFixed(2));
      line.setAttribute("stroke", sty.fill || "#475569");
      line.setAttribute("stroke-width", "0.85");
      line.setAttribute("stroke-dasharray", "2.5,2");
      line.setAttribute("opacity", "0.82");
      g.appendChild(line);

      var dot = document.createElementNS(ns, "circle");
      dot.setAttribute("cx", ax.toFixed(2)); dot.setAttribute("cy", ay.toFixed(2));
      dot.setAttribute("r", "1.9");
      dot.setAttribute("fill", sty.fill || "#475569");
      g.appendChild(dot);
      count++;
    });

    if (count > 0) {
      var callouts = svg.querySelector("#gloss-user-callouts");
      if (callouts) svg.insertBefore(g, callouts);
      else svg.appendChild(g);
    }
  }

  function clearSnapGuides(svg) {
    if (!svg) return;
    var prev = svg.querySelector("#gloss-snap-guides");
    if (prev) prev.remove();
  }

  function renderSnapGuides(svg, crys, guides) {
    clearSnapGuides(svg);
    if (!svg || !guides || !guides.length) return;
    var ns = "http://www.w3.org/2000/svg";
    var g = document.createElementNS(ns, "g");
    g.setAttribute("id", "gloss-snap-guides");
    g.setAttribute("pointer-events", "none");
    guides.forEach(function (gd) {
      var ln = document.createElementNS(ns, "line");
      if (gd.axis === "x") {
        ln.setAttribute("x1", gd.pos.toFixed(2)); ln.setAttribute("x2", gd.pos.toFixed(2));
        ln.setAttribute("y1", "0"); ln.setAttribute("y2", String(crys.heightPt));
      } else {
        ln.setAttribute("x1", "0"); ln.setAttribute("x2", String(crys.widthPt));
        ln.setAttribute("y1", gd.pos.toFixed(2)); ln.setAttribute("y2", gd.pos.toFixed(2));
      }
      ln.setAttribute("stroke", "#0284c7");
      ln.setAttribute("stroke-width", "0.85");
      ln.setAttribute("stroke-dasharray", "3,2.5");
      ln.setAttribute("opacity", "0.85");
      g.appendChild(ln);
    });
    svg.appendChild(g);
  }

  function collectPeerTextSnapTargets(crys, svg, excludeEid) {
    var peers = [];
    Object.keys(crys.elMeta).forEach(function (eid) {
      if (eid === excludeEid) return;
      var em = crys.elMeta[eid];
      if (!em || em.tag !== "text" || em.is_halo_clone || em.edit_policy === "geometry_locked") return;
      if (crys.editDoc.textStyles && crys.editDoc.textStyles[eid] && crys.editDoc.textStyles[eid].hidden) return;
      var node = svg.querySelector('[data-gloss-el="' + eid + '"]');
      if (!node || !node.getBBox) return;
      try {
        var bb = node.getBBox();
        var off = (crys.editDoc.textOffsets && crys.editDoc.textOffsets[eid]) || { dx: 0, dy: 0 };
        peers.push({
          left: bb.x + off.dx,
          cx: bb.x + bb.width / 2 + off.dx,
          cy: bb.y + bb.height / 2 + off.dy,
          bottom: bb.y + bb.height + off.dy,
        });
      } catch (e) {}
    });
    return peers;
  }

  function getSelectedTextIds(crys) {
    if (!crys) return [];
    var ids = (state.selectedTextIds || []).filter(function (eid) { return Boolean(crys.elMeta && crys.elMeta[eid]); });
    if (!ids.length && state.selectedTextEl && state.selectedTextEl.figId === crys.figure_id && crys.elMeta[state.selectedTextEl.elementId]) {
      ids = [state.selectedTextEl.elementId];
    }
    return ids;
  }

  function alignSelectedTexts(crys, svg, mode) {
    var ids = getSelectedTextIds(crys);
    if (ids.length < 2 || !svg) return false;
    var boxes = [];
    ids.forEach(function (eid) {
      var node = svg.querySelector('[data-gloss-el="' + eid + '"]');
      if (!node || !node.getBBox) return;
      try {
        var bb = node.getBBox();
        var off = (crys.editDoc.textOffsets && crys.editDoc.textOffsets[eid]) || { dx: 0, dy: 0 };
        boxes.push({
          eid: eid,
          left: bb.x + off.dx,
          cx: bb.x + bb.width / 2 + off.dx,
          top: bb.y + off.dy,
          cy: bb.y + bb.height / 2 + off.dy,
          dx: off.dx,
          dy: off.dy,
        });
      } catch (e) {}
    });
    if (boxes.length < 2) return false;
    pushEditHistory(crys);
    if (mode === "left") {
      var minL = Math.min.apply(null, boxes.map(function (b) { return b.left; }));
      boxes.forEach(function (b) { crys.editDoc.textOffsets[b.eid] = { dx: Number((b.dx + (minL - b.left)).toFixed(2)), dy: b.dy }; });
    } else if (mode === "center") {
      var avgCx = boxes.reduce(function (s, b) { return s + b.cx; }, 0) / boxes.length;
      boxes.forEach(function (b) { crys.editDoc.textOffsets[b.eid] = { dx: Number((b.dx + (avgCx - b.cx)).toFixed(2)), dy: b.dy }; });
    } else if (mode === "top") {
      var minT = Math.min.apply(null, boxes.map(function (b) { return b.top; }));
      boxes.forEach(function (b) { crys.editDoc.textOffsets[b.eid] = { dx: b.dx, dy: Number((b.dy + (minT - b.top)).toFixed(2)) }; });
    } else if (mode === "middle") {
      var avgCy = boxes.reduce(function (s, b) { return s + b.cy; }, 0) / boxes.length;
      boxes.forEach(function (b) { crys.editDoc.textOffsets[b.eid] = { dx: b.dx, dy: Number((b.dy + (avgCy - b.cy)).toFixed(2)) }; });
    } else if (mode === "distY" && boxes.length >= 3) {
      boxes.sort(function (a, b) { return a.cy - b.cy; });
      var y0 = boxes[0].cy, y1 = boxes[boxes.length - 1].cy;
      var stepY = (y1 - y0) / (boxes.length - 1);
      boxes.forEach(function (b, idx) {
        var target = y0 + stepY * idx;
        crys.editDoc.textOffsets[b.eid] = { dx: b.dx, dy: Number((b.dy + (target - b.cy)).toFixed(2)) };
      });
    } else if (mode === "distX" && boxes.length >= 3) {
      boxes.sort(function (a, b) { return a.cx - b.cx; });
      var x0 = boxes[0].cx, x1 = boxes[boxes.length - 1].cx;
      var stepX = (x1 - x0) / (boxes.length - 1);
      boxes.forEach(function (b, idx) {
        var target = x0 + stepX * idx;
        crys.editDoc.textOffsets[b.eid] = { dx: Number((b.dx + (target - b.cx)).toFixed(2)), dy: b.dy };
      });
    }
    applyEditDocToSvg(crys, svg);
    renderSvgOverlays(crys, svg);
    updateUndoRedoButtons();
    scheduleSaveCanvasEdits(crys);
    renderDock();
    return true;
  }

  function nudgeSelectedText(dx, dy) {
    var crys = state.selectedTextEl ? state.crystals[state.selectedTextEl.figId] : getActiveCrystal();
    var ids = getSelectedTextIds(crys);
    var svg = crys ? _svgMountCache[crys.figure_id] : null;
    if (!crys || !svg || !ids.length) return false;
    pushEditHistory(crys);
    ids.forEach(function (eid) {
      var cur = crys.editDoc.textOffsets[eid] || { dx: 0, dy: 0 };
      crys.editDoc.textOffsets[eid] = { dx: Number((cur.dx + dx).toFixed(2)), dy: Number((cur.dy + dy).toFixed(2)) };
    });
    applyEditDocToSvg(crys, svg);
    renderSvgOverlays(crys, svg);
    updateUndoRedoButtons();
    scheduleSaveCanvasEdits(crys);
    return true;
  }
  /* Apply contract-safe direct edits (1:1 proportion-preserving text, paired halo clone sync,
   * offsets, overrides, styles, hidden duplicates, non-destructive translation reading layer, leaders & callouts) */
  function applyEditDocToSvg(crys, svg) {
    var doc = crys.editDoc;
    if (!doc.textStyles) doc.textStyles = {};
    if (!doc.translations) doc.translations = {};

    svg.querySelectorAll("text").forEach(function (node) {
      if (node.closest("#gloss-user-callouts") || node.closest("#gloss-comments-overlay")) return;
      // Preserve true 1:1 font proportions (prevent svglite textLength squish)
      if (node.hasAttribute("textLength")) node.removeAttribute("textLength");
      if (node.hasAttribute("lengthAdjust")) node.removeAttribute("lengthAdjust");

      var eid = node.getAttribute("data-gloss-el");
      if (!eid) return;
      var em = crys.elMeta[eid];
      var isHalo = Boolean((em && em.is_halo_clone) || isWhiteHaloText(node));
      var ownerId = (em && em.is_halo_clone && em.halo_owner) ? em.halo_owner : eid;

      if (node.getAttribute("data-orig-tf") === null) {
        node.setAttribute("data-orig-tf", node.getAttribute("transform") || "");
      }
      if (node.getAttribute("data-orig-txt") === null) {
        node.setAttribute("data-orig-txt", node.textContent || "");
      }
      if (node.getAttribute("data-orig-fs") === null) {
        node.setAttribute("data-orig-fs", node.style.fontSize || node.getAttribute("font-size") || "");
      }
      if (node.getAttribute("data-orig-fw") === null) {
        node.setAttribute("data-orig-fw", node.style.fontWeight || node.getAttribute("font-weight") || "");
      }
      if (node.getAttribute("data-orig-fst") === null) {
        node.setAttribute("data-orig-fst", node.style.fontStyle || node.getAttribute("font-style") || "");
      }
      if (node.getAttribute("data-orig-ff") === null) {
        node.setAttribute("data-orig-ff", node.style.fontFamily || node.getAttribute("font-family") || "");
      }
      if (node.getAttribute("data-orig-fill") === null) {
        node.setAttribute("data-orig-fill", node.style.fill || node.getAttribute("fill") || "");
      }

      var baseTf = node.getAttribute("data-orig-tf") || "";
      var off = doc.textOffsets[ownerId];
      if (off && (Math.abs(off.dx) > 0.05 || Math.abs(off.dy) > 0.05)) {
        node.setAttribute("transform", "translate(" + off.dx.toFixed(2) + "," + off.dy.toFixed(2) + ") " + baseTf);
      } else if (baseTf) {
        node.setAttribute("transform", baseTf);
      } else {
        node.removeAttribute("transform");
      }

      var origTxt = node.getAttribute("data-orig-txt") || "";
      var nextTxt = origTxt;
      if (doc.textOverrides[ownerId] !== undefined) {
        nextTxt = doc.textOverrides[ownerId];
      } else if (doc.translationActive && doc.translations && !isPureNumericLabel(origTxt)) {
        var normKey = origTxt.replace(/\s+/g, " ").trim();
        if (doc.translations[origTxt] !== undefined) nextTxt = doc.translations[origTxt];
        else if (doc.translations[normKey] !== undefined) nextTxt = doc.translations[normKey];
      }
      node.textContent = nextTxt;

      var sty = doc.textStyles[ownerId] || null;
      node.style.display = (sty && sty.hidden) ? "none" : "";
      if (sty && sty.fontSize) {
        node.style.fontSize = Number(sty.fontSize).toFixed(2) + "px";
      } else {
        node.style.fontSize = node.getAttribute("data-orig-fs") || "";
      }
      if (sty && sty.fontWeight) {
        node.style.fontWeight = sty.fontWeight;
      } else {
        node.style.fontWeight = node.getAttribute("data-orig-fw") || "";
      }
      if (sty && sty.fontStyle) {
        node.style.fontStyle = sty.fontStyle;
      } else {
        node.style.fontStyle = node.getAttribute("data-orig-fst") || "";
      }
      if (sty && sty.fontFamily && FONT_STACKS[sty.fontFamily]) {
        node.style.fontFamily = FONT_STACKS[sty.fontFamily];
      } else {
        node.style.fontFamily = node.getAttribute("data-orig-ff") || "";
      }
      if (!isHalo) {
        if (sty && sty.fill) node.style.fill = sty.fill;
        else node.style.fill = node.getAttribute("data-orig-fill") || "";
      }
    });

    renderLabelLeaders(crys, svg);
    renderAnchoredCallouts(crys, svg);
  }

  /* Deterministic bounding-box collision solver for editable foreground data_label texts (paired halos follow 1:1!) */
  function autoDeoverlapEditableLabels(crys, svg) {
    if (!crys || !svg) return { ok: false, moved: 0 };
    var doc = crys.editDoc;
    if (!doc.textStyles) doc.textStyles = {};
    var items = [];
    Object.keys(crys.elMeta).forEach(function (eid) {
      var em = crys.elMeta[eid];
      if (!em || em.tag !== "text" || em.semantic_role !== "data_label" || em.is_halo_clone) return;
      if (doc.textStyles[eid] && doc.textStyles[eid].hidden) return;
      var node = svg.querySelector('[data-gloss-el="' + eid + '"]');
      if (!node || !node.getBBox) return;
      try {
        var bb = node.getBBox();
        var off = doc.textOffsets[eid] || { dx: 0, dy: 0 };
        items.push({
          eid: eid,
          x: bb.x + off.dx,
          y: bb.y + off.dy,
          w: Math.max(10, bb.width),
          h: Math.max(8, bb.height),
          origDx: off.dx,
          origDy: off.dy,
          dx: off.dx,
          dy: off.dy,
          isLong: (bb.width > 64),
        });
      } catch (e) {}
    });
    if (items.length < 2) {
      showToast("当前图表无需文字避让");
      return { ok: true, moved: 0, overlaps: 0 };
    }

    pushEditHistory(crys);
    var padX = 8, padY = 10, totalHits = 0;
    for (var iter = 0; iter < 18; iter++) {
      var iterHits = 0;
      for (var i = 0; i < items.length; i++) {
        for (var j = i + 1; j < items.length; j++) {
          var a = items[i], b = items[j];
          var ox = Math.min(a.x + a.w + padX, b.x + b.w + padX) - Math.max(a.x, b.x);
          var oy = Math.min(a.y + a.h + padY, b.y + b.h + padY) - Math.max(a.y, b.y);
          if (ox > 0 && oy > 0) {
            iterHits++;
            if (iter === 0) totalHits++;
            // Push apart primarily vertically (or horizontally if much narrower overlap)
            if (oy <= ox * 0.75) {
              var signY = (a.y + a.h / 2) <= (b.y + b.h / 2) ? -1 : 1;
              var shiftY = (oy / 2) + 1.2;
              a.y += signY * shiftY; a.dy += signY * shiftY;
              b.y -= signY * shiftY; b.dy -= signY * shiftY;
            } else {
              var signX = (a.x + a.w / 2) <= (b.x + b.w / 2) ? -1 : 1;
              var shiftX = Math.min(18, (ox / 2) + 1.2);
              a.x += signX * shiftX; a.dx += signX * shiftX;
              b.x -= signX * shiftX; b.dx -= signX * shiftX;
            }
            // Clamp gently within page margins
            [a, b].forEach(function (it) {
              var minX = 6, maxX = Math.max(20, crys.widthPt - it.w - 6);
              var minY = 18, maxY = Math.max(24, crys.heightPt - it.h - 6);
              if (it.x < minX) { it.dx += (minX - it.x); it.x = minX; }
              if (it.x > maxX) { it.dx -= (it.x - maxX); it.x = maxX; }
              if (it.y < minY) { it.dy += (minY - it.y); it.y = minY; }
              if (it.y > maxY) { it.dy -= (it.y - maxY); it.y = maxY; }
            });
          }
        }
      }
      if (iterHits === 0) break;
    }

    var moved = 0;
    items.forEach(function (it) {
      if (Math.hypot(it.dx - it.origDx, it.dy - it.origDy) > 0.3) {
        doc.textOffsets[it.eid] = { dx: it.dx, dy: it.dy };
        moved++;
      }
    });
    applyEditDocToSvg(crys, svg);
    renderSvgOverlays(crys, svg);
    updateUndoRedoButtons();
    scheduleSaveCanvasEdits(crys);
    renderDock();
    showToast(moved ? ("智能避让完成：已自动拉开 " + moved + " 个遮挡标签（含白边同步，⌘Z 可撤销）") : "当前标签已无明显遮挡");
    return { ok: true, moved: moved, initial_overlaps: totalHits };
  }

  function renderAnchoredCallouts(crys, svg) {
    var ns = "http://www.w3.org/2000/svg";
    var prev = svg.querySelector("#gloss-user-callouts");
    if (prev) prev.remove();
    var list = (crys.editDoc && crys.editDoc.callouts) || [];
    if (!list.length) return;

    var g = document.createElementNS(ns, "g");
    g.setAttribute("id", "gloss-user-callouts");

    list.forEach(function (co) {
      var isSel = state.selectedCalloutId === co.id;
      var coColor = co.color || "#131822";
      var coFs = Number(co.fontSize || 8.6);
      var cg = document.createElementNS(ns, "g");
      cg.setAttribute("data-callout-id", co.id);

      var line = document.createElementNS(ns, "line");
      line.setAttribute("x1", co.anchorX.toFixed(1)); line.setAttribute("y1", co.anchorY.toFixed(1));
      line.setAttribute("x2", co.labelX.toFixed(1)); line.setAttribute("y2", co.labelY.toFixed(1));
      line.setAttribute("stroke", coColor);
      line.setAttribute("stroke-width", isSel ? "1.45" : "0.95");
      if (isSel) line.setAttribute("stroke-dasharray", "3,1.5");
      line.setAttribute("pointer-events", "none");
      cg.appendChild(line);

      var dot = document.createElementNS(ns, "circle");
      dot.setAttribute("cx", co.anchorX.toFixed(1)); dot.setAttribute("cy", co.anchorY.toFixed(1));
      dot.setAttribute("r", isSel ? "2.8" : "2.2");
      dot.setAttribute("fill", coColor);
      dot.setAttribute("pointer-events", "none");
      cg.appendChild(dot);

      var txt = document.createElementNS(ns, "text");
      txt.setAttribute("x", co.labelX.toFixed(1)); txt.setAttribute("y", (co.labelY - 3).toFixed(1));
      txt.setAttribute("text-anchor", co.labelX >= co.anchorX ? "start" : "end");
      txt.setAttribute("fill", coColor);
      txt.setAttribute("font-size", coFs.toFixed(1));
      txt.setAttribute("font-weight", isSel ? "700" : "600");
      txt.setAttribute("font-family", "Arial, Helvetica, sans-serif");
      txt.setAttribute("paint-order", "stroke");
      txt.setAttribute("stroke", "#ffffff");
      txt.setAttribute("stroke-width", "2.8");
      txt.setAttribute("stroke-linejoin", "round");
      if (isSel) txt.setAttribute("text-decoration", "underline");
      txt.style.cursor = "move";
      txt.textContent = co.text;
      cg.appendChild(txt);

      txt.addEventListener("dblclick", function (ev) {
        ev.stopPropagation();
        openInlineCalloutEditor(crys, svg, txt, co);
      });
      txt.addEventListener("mousedown", function (ev) {
        if (state.spacePressed) return;
        ev.stopPropagation();
        state.activeFigId = crys.figure_id;
        state.selectedCalloutId = co.id;
        state.selectedTextEl = null;
        state.selectedTextIds = [];
        renderAnchoredCallouts(crys, svg);
        renderDock();

        var ctm = svg.getScreenCTM();
        if (!ctm) return;
        var inv = ctm.inverse();
        var sp = svg.createSVGPoint();
        sp.x = ev.clientX; sp.y = ev.clientY;
        var s0 = sp.matrixTransform(inv);
        var ox = co.labelX, oy = co.labelY, pushed = false;

        function onMove(mv) {
          var cp = svg.createSVGPoint();
          cp.x = mv.clientX; cp.y = mv.clientY;
          var s1 = cp.matrixTransform(inv);
          if (!pushed && Math.hypot(s1.x - s0.x, s1.y - s0.y) > 1.2) { pushEditHistory(crys); pushed = true; }
          if (!pushed) return;
          co.labelX = Number((ox + (s1.x - s0.x)).toFixed(2));
          co.labelY = Number((oy + (s1.y - s0.y)).toFixed(2));
          renderAnchoredCallouts(crys, svg);
        }
        function onUp() {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          updateUndoRedoButtons();
          if (pushed) scheduleSaveCanvasEdits(crys);
        }
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });

      g.appendChild(cg);
    });
    svg.appendChild(g);
  }

  /* Semantic highlighting, Data-Rail lock overlay, and OOB X-Ray */
  function renderSvgOverlays(crys, svg) {
    var ns = "http://www.w3.org/2000/svg";
    var prev = svg.querySelector("#gloss-ui-overlay");
    if (prev) prev.remove();

    var uiG = document.createElementNS(ns, "g");
    uiG.setAttribute("id", "gloss-ui-overlay");
    uiG.setAttribute("pointer-events", "none");

    var activeEnts = state.hoveredEntities.length ? state.hoveredEntities : state.selectedEntities;
    var hits = activeEnts.length > 0 ? findEntityHitsInCrystal(crys, activeEnts) : { marks: {}, labels: {}, count: 0 };
    var cutoffFilter = getActiveCutoffFilterForCrystal(crys);

    // Also include directly selected or brushed element IDs on this crystal
    if (!state.hoveredEntities.length) {
      if (state.selectedMark && state.selectedMark.figId === crys.figure_id && state.selectedMark.elementId) {
        hits.marks[state.selectedMark.elementId] = true;
      }
      if (state.brushedMarks.length) {
        state.brushedMarks.forEach(function (bm) {
          if (bm.figId === crys.figure_id) hits.marks[bm.elementId] = true;
        });
      }
    }
    var hasHitMarks = Object.keys(hits.marks).length > 0;
    var hasHitLabels = Object.keys(hits.labels).length > 0;
    var hasFocus = activeEnts.length > 0 || hasHitMarks;
    var hasCutoffMarks = Boolean(cutoffFilter && cutoffFilter.active && Object.keys(cutoffFilter.marks).length > 0);

    svg.querySelectorAll("[data-gloss-el]").forEach(function (node) {
      var eid = node.getAttribute("data-gloss-el");
      var em = crys.elMeta[eid];
      if (!em) return;

      // Reset previous highlight state
      if (node.getAttribute("data-hl-stroked")) {
        node.style.stroke = node.getAttribute("data-orig-stroke") || "";
        node.style.strokeWidth = node.getAttribute("data-orig-sw") || "";
        node.style.filter = "";
        node.removeAttribute("data-hl-stroked");
      }
      node.style.opacity = "";
      if (em.tag === "text" && !isWhiteHaloText(node)) {
        var uSty = (crys.editDoc && crys.editDoc.textStyles && crys.editDoc.textStyles[eid]) || null;
        node.style.fontWeight = (uSty && uSty.fontWeight) ? uSty.fontWeight : (node.getAttribute("data-orig-fw") || "");
        node.style.fill = (uSty && uSty.fill) ? uSty.fill : (node.getAttribute("data-orig-fill") || "");
      }

      if (hasFocus && em.semantic_role === "data_mark") {
        if (hits.marks[eid]) {
          node.style.opacity = "1";
          if (em.tag === "circle" || em.tag === "rect" || em.tag === "polygon" || em.tag === "path") {
            if (node.getAttribute("data-orig-stroke") === null) {
              node.setAttribute("data-orig-stroke", node.style.stroke || node.getAttribute("stroke") || "");
              node.setAttribute("data-orig-sw", node.style.strokeWidth || node.getAttribute("stroke-width") || "");
            }
            node.setAttribute("data-hl-stroked", "1");
            node.style.stroke = "#111827";
            node.style.strokeWidth = "1.6px";
            node.style.filter = "drop-shadow(0 1.5px 3px rgba(15, 23, 42, 0.30))";
          }
        } else if (hasHitMarks && !(state.curtainCompare && (crys.editDoc.activeViewId || "__original__") !== "__original__")) {
          node.style.opacity = "0.18";
        }
      } else if (!hasFocus && hasCutoffMarks && em.semantic_role === "data_mark") {
        // Context-preserving `dim_unmatched` projection (never deletes marks!)
        if (cutoffFilter.marks[eid]) {
          node.style.opacity = "1";
        } else if (!(state.curtainCompare && (crys.editDoc.activeViewId || "__original__") !== "__original__")) {
          node.style.opacity = "0.16";
        }
      } else if (hasFocus && em.tag === "text" && !isWhiteHaloText(node)) {
        if (hits.labels[eid]) {
          node.style.fontWeight = "700";
          node.style.fill = "#1d4e89";
          node.style.opacity = "1";
        } else if (hasHitLabels && em.semantic_role === "data_label") {
          node.style.opacity = "0.28";
        }
      }
    });

    // Selection frames for all currently selected editable texts (supports single & Shift+Click multi-select!)
    if (state.selectedTextEl && state.selectedTextEl.figId === crys.figure_id) {
      var selIds = getSelectedTextIds(crys);
      selIds.forEach(function (sid) {
        var tNode = svg.querySelector('[data-gloss-el="' + sid + '"]');
        if (tNode && tNode.getBBox) {
          try {
            var bb = tNode.getBBox();
            if (bb && bb.width > 0.5 && bb.height > 0.5) {
              var r = document.createElementNS(ns, "rect");
              r.setAttribute("x", (bb.x - 3).toFixed(1)); r.setAttribute("y", (bb.y - 2).toFixed(1));
              r.setAttribute("width", (bb.width + 6).toFixed(1)); r.setAttribute("height", (bb.height + 4).toFixed(1));
              r.setAttribute("rx", "2"); r.setAttribute("fill", selIds.length > 1 ? "rgba(29,78,137,0.06)" : "none");
              r.setAttribute("stroke", "#1d4e89"); r.setAttribute("stroke-width", "1.15"); r.setAttribute("stroke-dasharray", "3,2");
              var tf = tNode.getAttribute("transform");
              if (tf) r.setAttribute("transform", tf);
              uiG.appendChild(r);
            }
          } catch (e) {}
        }
      });
    }

    // OOB / silent drop X-Ray ghosts
    if (state.showOobXray && crys.dropXray && crys.dropXray.dropped_records && crys.dropXray.dropped_records.length) {
      var p1 = ((crys.assetMap.ir && crys.assetMap.ir.panels) || [])[0];
      if (p1 && p1.bbox_pt && p1.x_domain && p1.y_domain && typeof p1.x_domain[0] === "number" && typeof p1.y_domain[0] === "number") {
        var pb = p1.bbox_pt, xd = p1.x_domain, yd = p1.y_domain;
        crys.dropXray.dropped_records.forEach(function (dr) {
          if (dr.x_val === null || dr.y_val === null) return;
          var rx = Math.max(xd[0], Math.min(xd[1], dr.x_val));
          var ry = Math.max(yd[0], Math.min(yd[1], dr.y_val));
          var px = pb[0] + ((rx - xd[0]) / Math.max(1e-6, xd[1] - xd[0])) * (pb[2] - pb[0]);
          var py = pb[3] - ((ry - yd[0]) / Math.max(1e-6, yd[1] - yd[0])) * (pb[3] - pb[1]);
          var gc = document.createElementNS(ns, "circle");
          gc.setAttribute("cx", px.toFixed(2)); gc.setAttribute("cy", py.toFixed(2));
          gc.setAttribute("r", "5.0"); gc.setAttribute("fill", "rgba(217,119,6,0.22)");
          gc.setAttribute("stroke", "#d97706"); gc.setAttribute("stroke-width", "1.5"); gc.setAttribute("stroke-dasharray", "2.5,1.5");
          uiG.appendChild(gc);
        });
      }
    }

    svg.appendChild(uiG);
    renderGrammarStageOverlays(crys, svg);
    renderCommentOverlays(crys, svg);
  }

  /* Spatial Comments SVG Overlay: Dashed Region Boxes & Numbered Interactive Pins (#1, #2, ...) */
  function getCommentPinCoords(crys, cm, idx) {
    var anc = cm.anchor || {};
    if (Array.isArray(anc.point_pt) && anc.point_pt.length === 2 && isFinite(anc.point_pt[0]) && isFinite(anc.point_pt[1])) {
      return [Number(anc.point_pt[0]), Number(anc.point_pt[1])];
    }
    if (Array.isArray(anc.box_pt) && anc.box_pt.length === 4) {
      return [Number(anc.box_pt[2]), Number(anc.box_pt[1])];
    }
    if (anc.element_ids && anc.element_ids.length) {
      var em = crys.elMeta[anc.element_ids[0]];
      if (em && em.center) return [em.center[0] + 6, em.center[1] - 6];
    }
    if (anc.entities && anc.entities.length) {
      var hits = findEntityHitsInCrystal(crys, anc.entities);
      var firstMark = Object.keys(hits.marks)[0] || Object.keys(hits.labels)[0];
      if (firstMark && crys.elMeta[firstMark] && crys.elMeta[firstMark].center) {
        return [crys.elMeta[firstMark].center[0] + 6, crys.elMeta[firstMark].center[1] - 6];
      }
    }
    return [Math.max(18, crys.widthPt - 18 - (idx % 6) * 20), 18 + Math.floor(idx / 6) * 20];
  }

  function svgPtToClient(svg, xPt, yPt) {
    var ctm = svg && svg.getScreenCTM ? svg.getScreenCTM() : null;
    if (!ctm) return { x: window.innerWidth / 2, y: window.innerHeight / 2 };
    var pt = svg.createSVGPoint();
    pt.x = xPt; pt.y = yPt;
    var res = pt.matrixTransform(ctm);
    return { x: res.x, y: res.y };
  }

  function renderCommentOverlays(crys, svg) {
    var ns = "http://www.w3.org/2000/svg";
    var prev = svg.querySelector("#gloss-comments-overlay");
    if (prev) prev.remove();

    var comments = getCommentsForCrystal(crys);
    var visible = comments.filter(function (cm) {
      return !(state.hideResolvedPins && cm.status === "resolved");
    });

    // Also render active marquee region outline when a box was just brushed
    var hasBrushedBox = state.brushedBoxPt && state.activeFigId === crys.figure_id;
    if (!visible.length && !hasBrushedBox) return;

    var cg = document.createElementNS(ns, "g");
    cg.setAttribute("id", "gloss-comments-overlay");

    if (hasBrushedBox) {
      var bb = state.brushedBoxPt;
      var brRect = document.createElementNS(ns, "rect");
      brRect.setAttribute("x", bb[0].toFixed(2));
      brRect.setAttribute("y", bb[1].toFixed(2));
      brRect.setAttribute("width", Math.max(2, bb[2] - bb[0]).toFixed(2));
      brRect.setAttribute("height", Math.max(2, bb[3] - bb[1]).toFixed(2));
      brRect.setAttribute("rx", "3");
      brRect.setAttribute("fill", "rgba(29, 78, 137, 0.08)");
      brRect.setAttribute("stroke", "#1d4e89");
      brRect.setAttribute("stroke-width", "1.2");
      brRect.setAttribute("stroke-dasharray", "4,2.5");
      brRect.setAttribute("pointer-events", "none");
      cg.appendChild(brRect);
    }

    // Scale pin radius mildly to the figure's point dimensions so pins look crisp across 300pt–900pt figures
    var baseScale = Math.max(0.85, Math.min(1.35, Math.min(crys.widthPt, crys.heightPt) / 360));
    var pinR = 8.2 * baseScale;

    visible.forEach(function (cm, idx) {
      var isRes = cm.status === "resolved";
      var isAct = state.activeCommentId === cm.comment_id;
      var color = isRes ? "#0d684c" : "#d97706";
      var anc = cm.anchor || {};

      // Optional dashed region frame for region-anchored comments
      if (Array.isArray(anc.box_pt) && anc.box_pt.length === 4) {
        var bx = anc.box_pt;
        var rEl = document.createElementNS(ns, "rect");
        rEl.setAttribute("x", bx[0].toFixed(2));
        rEl.setAttribute("y", bx[1].toFixed(2));
        rEl.setAttribute("width", Math.max(2, bx[2] - bx[0]).toFixed(2));
        rEl.setAttribute("height", Math.max(2, bx[3] - bx[1]).toFixed(2));
        rEl.setAttribute("rx", "3");
        rEl.setAttribute("fill", isAct ? (isRes ? "rgba(13,104,76,0.10)" : "rgba(217,119,6,0.12)") : "none");
        rEl.setAttribute("stroke", color);
        rEl.setAttribute("stroke-width", isAct ? "1.6" : "1.1");
        rEl.setAttribute("stroke-dasharray", "4,2.5");
        rEl.setAttribute("pointer-events", "none");
        cg.appendChild(rEl);
      }

      var pt = getCommentPinCoords(crys, cm, idx);
      var px = Math.max(pinR + 2, Math.min(crys.widthPt - pinR - 2, pt[0]));
      var py = Math.max(pinR + 2, Math.min(crys.heightPt - pinR - 2, pt[1]));

      var pg = document.createElementNS(ns, "g");
      pg.setAttribute("data-comment-pin", cm.comment_id);
      pg.style.cursor = "pointer";

      if (isAct) {
        var ring = document.createElementNS(ns, "circle");
        ring.setAttribute("cx", px.toFixed(2));
        ring.setAttribute("cy", py.toFixed(2));
        ring.setAttribute("r", (pinR + 3.2).toFixed(2));
        ring.setAttribute("fill", "none");
        ring.setAttribute("stroke", color);
        ring.setAttribute("stroke-width", "1.6");
        ring.setAttribute("opacity", "0.55");
        pg.appendChild(ring);
      }

      var circ = document.createElementNS(ns, "circle");
      circ.setAttribute("cx", px.toFixed(2));
      circ.setAttribute("cy", py.toFixed(2));
      circ.setAttribute("r", pinR.toFixed(2));
      circ.setAttribute("fill", color);
      circ.setAttribute("stroke", "#ffffff");
      circ.setAttribute("stroke-width", "1.8");
      circ.style.filter = "drop-shadow(0 1.5px 3px rgba(15,23,42,0.34))";
      pg.appendChild(circ);

      var numTxt = document.createElementNS(ns, "text");
      numTxt.setAttribute("x", px.toFixed(2));
      numTxt.setAttribute("y", (py + 0.5).toFixed(2));
      numTxt.setAttribute("text-anchor", "middle");
      numTxt.setAttribute("dominant-baseline", "central");
      numTxt.setAttribute("fill", "#ffffff");
      numTxt.setAttribute("font-size", (9.0 * baseScale).toFixed(1));
      numTxt.setAttribute("font-weight", "700");
      numTxt.setAttribute("font-family", "ui-monospace, Menlo, Arial, sans-serif");
      numTxt.setAttribute("pointer-events", "none");
      numTxt.textContent = isRes ? "✓" : String(cm.number || (idx + 1));
      pg.appendChild(numTxt);

      pg.addEventListener("mousedown", function (ev) { ev.stopPropagation(); });
      pg.addEventListener("click", function (ev) {
        ev.stopPropagation();
        focusSpatialComment(crys.figure_id, cm.comment_id, svgPtToClient(svg, px, py));
      });

      cg.appendChild(pg);
    });

    svg.appendChild(cg);
  }

  function hideCanvasActionPill() {
    var pill = document.getElementById("canvas-action-pill");
    if (pill) pill.style.display = "none";
  }

  function showCanvasActionPill(clientX, clientY, label, onCommentClick, extraActions) {
    var pill = document.getElementById("canvas-action-pill");
    if (!pill) return;
    var acts = Array.isArray(extraActions) ? extraActions : [];
    var extraHtml = acts.length
      ? '<span class="cap-sep"></span>' + acts.map(function (a, i) {
          return '<button class="cap-act' + (a.active ? " active" : "") + (a.danger ? " danger" : "") + '" data-cap-act="' + i + '" title="' + escHtml(a.title || a.label) + '" type="button">' + a.html + "</button>";
        }).join("") + '<span class="cap-sep"></span>'
      : "";
    pill.innerHTML =
      '<span class="cap-lbl">' + escHtml(label) + "</span>" +
      extraHtml +
      '<button class="cap-btn" id="btn-cap-comment" type="button">' + ico("comment", "sm") + "<span>+ 批注</span></button>";
    pill.style.display = "inline-flex";
    GlossMotion.positionAnchoredPopover({ x: clientX, y: clientY }, pill, { placement: "top", offset: 12, fallbackOrigin: "bottom center" });
    pill.onmousedown = function (ev) { ev.stopPropagation(); };
    pill.querySelectorAll("[data-cap-act]").forEach(function (b) {
      b.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var act = acts[Number(b.getAttribute("data-cap-act"))];
        if (act && act.onClick) act.onClick();
      });
    });
    var btn = pill.querySelector("#btn-cap-comment");
    if (btn) btn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      hideCanvasActionPill();
      if (onCommentClick) onCommentClick();
    });
  }

  function closeCommentPopover() {
    var pop = document.getElementById("comment-popover");
    if (pop) pop.style.display = "none";
  }

  function positionCommentPopover(pop, clientX, clientY) {
    GlossMotion.positionAnchoredPopover({ x: clientX, y: clientY }, pop, { placement: "right-start", offset: 14, fallbackOrigin: "top left" });
  }

  function openCommentComposer(figId, anchor, clientPos) {
    var pop = document.getElementById("comment-popover");
    var crys = state.crystals[figId] || getActiveCrystal();
    if (!pop || !crys) return;
    hideCanvasActionPill();

    var anc = anchor || {};
    var ents = (anc.entities || []).slice(0, 6);
    var ancTags = ents.map(function (e) { return '<span class="chip active">' + escHtml(e) + "</span>"; }).join("");
    if (!ancTags && Array.isArray(anc.box_pt)) {
      ancTags = '<span class="chip">选定区域 (' + anc.box_pt.map(function (n) { return Math.round(n); }).join(", ") + ")</span>";
    } else if (!ancTags && Array.isArray(anc.point_pt)) {
      ancTags = '<span class="chip">坐标 (' + Math.round(anc.point_pt[0]) + ", " + Math.round(anc.point_pt[1]) + ")</span>";
    }

    pop.innerHTML =
      '<div class="cp-hdr">' +
        '<span class="cp-title">' + ico("comment", "sm") + "<span>新建图面批注 · " + escHtml(crys.figure_id) + "</span></span>" +
        '<button class="icon-btn" id="btn-cp-close" type="button" style="width:22px;height:22px;border:0;">' + ico("close", "sm") + "</button>" +
      "</div>" +
      '<div class="cp-body">' +
        (ancTags ? '<div class="chip-row">' + ancTags + "</div>" : "") +
        '<textarea class="textarea" id="inp-cp-body" placeholder="' +
          (state.liveServer
            ? "写下你的疑问、核查要求或改图意见… 保存后可让 AI 助手读取处理。"
            : "写下您的审阅意见、数据疑问或改图要求… 全部批注完成后可在右侧「批注」栏导出 2 KB 批注回执发回作者。") +
        '"></textarea>' +
      "</div>" +
      '<div class="cp-ftr">' +
        '<span style="font-size:10px;color:var(--text-muted);">⌘Enter 保存 · Esc 取消</span>' +
        '<div style="display:flex;gap:6px;">' +
          '<button class="btn sm" id="btn-cp-cancel" type="button">取消</button>' +
          '<button class="btn sm ink" id="btn-cp-save" type="button">保存批注</button>' +
        "</div>" +
      "</div>";

    pop.style.display = "flex";
    positionCommentPopover(pop, clientPos ? clientPos.x : window.innerWidth / 2, clientPos ? clientPos.y : 180);
    pop.onmousedown = function (ev) { ev.stopPropagation(); };

    var ta = pop.querySelector("#inp-cp-body");
    function doSave() {
      var val = (ta.value || "").trim();
      if (!val) { ta.focus(); return; }
      closeCommentPopover();
      state.commentTool = false;
      state.brushedBoxPt = null;
      updateStageToolButtons();
      createSpatialComment(crys.figure_id, val, anc);
    }
    pop.querySelector("#btn-cp-close").addEventListener("click", closeCommentPopover);
    pop.querySelector("#btn-cp-cancel").addEventListener("click", closeCommentPopover);
    pop.querySelector("#btn-cp-save").addEventListener("click", doSave);
    ta.addEventListener("keydown", function (ev) {
      if ((ev.metaKey || ev.ctrlKey) && ev.key === "Enter") { ev.preventDefault(); doSave(); }
      else if (ev.key === "Escape") { ev.preventDefault(); closeCommentPopover(); }
    });
    setTimeout(function () { ta.focus(); }, 10);
  }

  function openCommentThreadPopover(figId, commentId, clientPos) {
    var pop = document.getElementById("comment-popover");
    var crys = state.crystals[figId];
    if (!pop || !crys) return;
    var cm = getCommentsForCrystal(crys).find(function (x) { return x.comment_id === commentId; });
    if (!cm) return;
    hideCanvasActionPill();

    var isRes = cm.status === "resolved";
    var anc = cm.anchor || {};
    var ents = (anc.entities || []).slice(0, 6);
    var msgsHtml = (cm.messages || []).map(function (m) {
      var isAg = String(m.author || "").toLowerCase() !== "user";
      var linkedHtml = "";
      if ((m.linked_artifacts && m.linked_artifacts.length) || (m.linked_views && m.linked_views.length)) {
        linkedHtml = '<div class="chip-row" style="margin-top:3px;">' +
          (m.linked_artifacts || []).map(function (aid) { return '<button class="chip active" data-jump-art="' + escHtml(aid) + '" type="button">打开微件: ' + escHtml(aid) + "</button>"; }).join("") +
          (m.linked_views || []).map(function (vid) { return '<button class="chip ok" data-jump-view="' + escHtml(vid) + '" type="button">切换视图: ' + escHtml(vid) + "</button>"; }).join("") +
        "</div>";
      }
      return (
        '<div class="comment-msg' + (isAg ? " agent" : "") + '">' +
          '<div class="comment-msg-meta"><strong>' + escHtml(isAg ? "Agent" : "我") + "</strong><span>" + escHtml((m.at || "").slice(11, 16)) + "</span></div>" +
          '<div class="comment-msg-body">' + escHtml(m.body || "") + "</div>" +
          linkedHtml +
        "</div>"
      );
    }).join("");

    var allLinkedArts = cm.linked_artifacts || [];
    var allLinkedViews = cm.linked_views || [];
    var quickLinksHtml = (allLinkedArts.length || allLinkedViews.length)
      ? '<div class="chip-row" style="padding:7px 10px;border-top:1px solid var(--border-subtle);background:var(--bg-surface);">' +
          allLinkedArts.map(function (aid) { return '<button class="chip active" data-jump-art="' + escHtml(aid) + '" type="button">打开微件: ' + escHtml(aid) + "</button>"; }).join("") +
          allLinkedViews.map(function (vid) { return '<button class="chip ok" data-jump-view="' + escHtml(vid) + '" type="button">切换视图: ' + escHtml(vid) + "</button>"; }).join("") +
        "</div>"
      : "";

    pop.innerHTML =
      '<div class="cp-hdr">' +
        '<span class="cp-title"><span class="pin-num' + (isRes ? " resolved" : "") + '">' + (isRes ? "✓" : ("#" + cm.number)) + '</span><span>' + (isRes ? "已解决" : "待处理") + "</span></span>" +
        '<div style="display:flex;gap:4px;align-items:center;">' +
          '<button class="btn sm" id="btn-cp-toggle-res" type="button">' + (isRes ? "重开" : "解决") + "</button>" +
          '<button class="icon-btn" id="btn-cp-close" type="button" style="width:22px;height:22px;border:0;">' + ico("close", "sm") + "</button>" +
        "</div>" +
      "</div>" +
      '<div class="cp-body">' +
        (ents.length ? '<div class="chip-row">' + ents.map(function (e) { return '<span class="chip">' + escHtml(e) + "</span>"; }).join("") + "</div>" : "") +
        msgsHtml +
        '<div style="display:flex;gap:5px;margin-top:2px;">' +
          '<input class="input" id="inp-cp-reply" placeholder="补充追问或备注…" />' +
          '<button class="btn sm ink" id="btn-cp-reply" type="button">回复</button>' +
        "</div>" +
      "</div>" +
      quickLinksHtml +
      '<div class="cp-ftr">' +
        '<button class="btn sm" id="btn-cp-copy" type="button">' + ico("copy", "sm") + "复制引用</button>" +
        '<button class="btn sm" id="btn-cp-dock" type="button">在批注栏查看</button>' +
      "</div>";

    pop.style.display = "flex";
    positionCommentPopover(pop, clientPos ? clientPos.x : window.innerWidth / 2, clientPos ? clientPos.y : 160);
    pop.onmousedown = function (ev) { ev.stopPropagation(); };

    pop.querySelector("#btn-cp-close").addEventListener("click", closeCommentPopover);
    pop.querySelector("#btn-cp-toggle-res").addEventListener("click", function () {
      setSpatialCommentStatus(figId, commentId, isRes ? "open" : "resolved").then(function () {
        openCommentThreadPopover(figId, commentId, clientPos);
      });
    });
    pop.querySelector("#btn-cp-copy").addEventListener("click", copyCommentsReferencePrompt);
    pop.querySelector("#btn-cp-dock").addEventListener("click", function () {
      closeCommentPopover();
      state.dockOpen = true;
      state.dockTab = "comments";
      renderDock();
      renderTopbar();
    });

    var rInp = pop.querySelector("#inp-cp-reply");
    function sendReply() {
      var v = (rInp.value || "").trim();
      if (!v) return;
      rInp.value = "";
      replySpatialComment(figId, commentId, v, { author: "user" }).then(function () {
        openCommentThreadPopover(figId, commentId, clientPos);
      });
    }
    pop.querySelector("#btn-cp-reply").addEventListener("click", sendReply);
    rInp.addEventListener("keydown", function (ev) { if (ev.key === "Enter") sendReply(); else if (ev.key === "Escape") closeCommentPopover(); });

    pop.querySelectorAll("[data-jump-art]").forEach(function (b) {
      b.addEventListener("click", function () {
        var aid = b.getAttribute("data-jump-art");
        delete state.disabledArtifactIds[aid];
        state.activeDockArtifactId = aid;
        state.dockOpen = true;
        state.dockTab = "artifacts";
        closeCommentPopover();
        renderAll();
      });
    });
    pop.querySelectorAll("[data-jump-view]").forEach(function (b) {
      b.addEventListener("click", function () {
        var vid = b.getAttribute("data-jump-view");
        if (crys.views && crys.views[vid]) {
          crys.editDoc.activeViewId = vid;
          closeCommentPopover();
          renderAll();
        }
      });
    });
  }

  function focusSpatialComment(figId, commentId, clientPos) {
    var crys = state.crystals[figId];
    if (!crys) return;
    var cm = getCommentsForCrystal(crys).find(function (x) { return x.comment_id === commentId; });
    if (!cm) return;
    var stageChanged = state.stageFigIds.indexOf(figId) < 0;
    state.activeFigId = figId;
    if (stageChanged) state.stageFigIds = [figId];
    state.activeCommentId = commentId;
    var ents = (cm.anchor && cm.anchor.entities) || [];
    if (ents.length) {
      state.selectedEntities = ents.slice();
      state.hoveredEntities = [];
    }
    syncDefaultArtifactSlots();
    renderTopbar();
    if (stageChanged) {
      renderStage();
      renderDrawerSlot();
      renderOverlaySlot();
    } else {
      updateAllStageHighlights();
    }
    renderDock();
    broadcastRuntimeState();
    if (clientPos) openCommentThreadPopover(figId, commentId, clientPos);
  }

  function updateAllStageHighlights() {
    Object.keys(_svgMountCache).forEach(function (fid) {
      if (state.crystals[fid]) renderSvgOverlays(state.crystals[fid], _svgMountCache[fid]);
    });
    if (state.activeSurface === "workspace" && typeof refreshWorkspaceViewsOnSelection === "function") {
      refreshWorkspaceViewsOnSelection();
    } else if (state.activeSurface !== "workbench") {
      renderPlateSurfaceHighlights();
    }
    renderObjectStrip();
  }

  function buildHoverPayload(crys, em) {
    if (!em) return null;
    if (state.calloutTool && em.semantic_role === "data_mark") {
      return { dotColor: "#1d4e89", title: em.tokens[0] || em.element_id, kvs: [["操作", "物理锚定引线"]], badge: "点击添加标注" };
    }
    if (em.tag === "text") {
      var locked = em.edit_policy === "geometry_locked";
      return {
        dotColor: locked ? "#924c08" : "#1d4e89",
        title: cleanToken(em.text).slice(0, 44) || em.element_id,
        kvs: [["角色", em.semantic_role]],
        badge: locked ? "Data-Rail 锁定" : "拖拽移动 · 双击改字",
      };
    }
    if (em.semantic_role !== "data_mark") return null;
    var kvs = [];
    if (em.row_label && em.col_label) {
      kvs.push(["行", em.row_label], ["列", em.col_label]);
      if (em.cell_val !== null && em.cell_val !== undefined) kvs.push(["值", String(em.cell_val)]);
    } else if (em.row) {
      var hKeys = Object.keys(em.row).filter(function (k) {
        return em.row[k] !== "" && !isHiddenGeomField(k, em.row[k]);
      });
      if (!hKeys.length) {
        hKeys = Object.keys(em.row).filter(function (k) {
          return k !== "_row_id" && k !== "_raw_row_id" && em.row[k] !== "" && !isWktGeometryValue(em.row[k]);
        });
      }
      hKeys.slice(0, 3).forEach(function (k) {
        kvs.push([k, String(em.row[k]).slice(0, 22)]);
      });
    }
    return {
      dotColor: (em.fill && em.fill !== "none") ? em.fill : "#1d4e89",
      title: em.primary_token || em.row_label || em.tokens[0] || em.element_id,
      kvs: kvs,
      badge: "坐标锁定 · 点击查真值",
    };
  }

  function openInlineTextEditor(crys, svg, node, em) {
    var box = document.getElementById("inline-editor");
    var inp = document.getElementById("inline-editor-input");
    if (!box || !inp) return;
    var rect = node.getBoundingClientRect();
    _inlineEditCtx = { kind: "text", crys: crys, svg: svg, eid: em.element_id };
    inp.value = crys.editDoc.textOverrides[em.element_id] !== undefined ? crys.editDoc.textOverrides[em.element_id] : (node.textContent || "");
    var boxW = Math.max(260, Math.min(540, Math.round(rect.width + 48)));
    inp.style.width = boxW + "px";
    box.style.display = "flex";
    box.style.left = Math.max(12, Math.min(window.innerWidth - boxW - 120, rect.left)) + "px";
    box.style.top = Math.max(54, Math.min(window.innerHeight - 60, rect.top - 36)) + "px";
    inp.focus();
    inp.select();
  }

  function openInlineCalloutEditor(crys, svg, node, co) {
    var box = document.getElementById("inline-editor");
    var inp = document.getElementById("inline-editor-input");
    if (!box || !inp) return;
    var rect = node.getBoundingClientRect();
    _inlineEditCtx = { kind: "callout", crys: crys, svg: svg, callout: co };
    inp.value = co.text || "";
    var boxW = Math.max(220, Math.min(420, Math.round(rect.width + 48)));
    inp.style.width = boxW + "px";
    box.style.display = "flex";
    box.style.left = Math.max(12, Math.min(window.innerWidth - boxW - 120, rect.left)) + "px";
    box.style.top = Math.max(54, Math.min(window.innerHeight - 60, rect.top - 36)) + "px";
    inp.focus();
    inp.select();
  }

  function closeInlineEditor(commit) {
    var box = document.getElementById("inline-editor");
    var inp = document.getElementById("inline-editor-input");
    if (!box) return;
    if (commit && _inlineEditCtx && inp) {
      var ctx = _inlineEditCtx;
      pushEditHistory(ctx.crys);
      if (ctx.kind === "callout" && ctx.callout) {
        ctx.callout.text = inp.value;
        renderAnchoredCallouts(ctx.crys, ctx.svg);
      } else {
        ctx.crys.editDoc.textOverrides[ctx.eid] = inp.value;
        applyEditDocToSvg(ctx.crys, ctx.svg);
        renderSvgOverlays(ctx.crys, ctx.svg);
      }
      updateUndoRedoButtons();
      scheduleSaveCanvasEdits(ctx.crys);
      renderTopbar();
      renderDock();
    }
    _inlineEditCtx = null;
    box.style.display = "none";
  }

  function addLockedCallout(crys, svg, em) {
    if (!em || !em.center) return;
    pushEditHistory(crys);
    var labelTxt = em.row_label || em.tokens[0] || em.element_id;
    if (labelTxt.length > 26) labelTxt = labelTxt.slice(0, 24) + "…";
    var ax = em.center[0], ay = em.center[1];
    var co = {
      id: "CO-" + Date.now().toString(36).slice(-5),
      elementId: em.element_id,
      anchorX: ax,
      anchorY: ay,
      labelX: Math.max(12, Math.min(crys.widthPt - 16, ax + (ax > crys.widthPt * 0.62 ? -28 : 24))),
      labelY: Math.max(14, Math.min(crys.heightPt - 10, ay + (ay < crys.heightPt * 0.25 ? 20 : -20))),
      text: labelTxt,
    };
    crys.editDoc.callouts.push(co);
    state.calloutTool = false;
    state.selectedCalloutId = co.id;
    renderAnchoredCallouts(crys, svg);
    updateStageToolButtons();
    updateUndoRedoButtons();
    scheduleSaveCanvasEdits(crys);
    renderDock();
    showToast("已添加物理锚定标注（拖动文字自动重连引线）");
  }

  function wireBoardInteractions(crys, boardEl, svg) {
    svg.querySelectorAll("[data-gloss-el]").forEach(function (node) {
      var eid = node.getAttribute("data-gloss-el");
      var em = crys.elMeta[eid];
      if (!em) return;
      node.setAttribute("data-gloss-role", em.semantic_role || "other");
      if (em.semantic_role === "panel_grid" || em.semantic_role === "panel_background" || em.semantic_role === "panel_border" || em.semantic_role === "panel_frame" || em.is_halo_clone) {
        node.style.pointerEvents = "none";
      } else if (em.semantic_role === "data_mark") {
        node.style.cursor = "pointer";
      } else if (em.tag === "text" && em.edit_policy !== "geometry_locked") {
        node.style.cursor = "grab";
      }
    });

    var lastHoverKey = "";

    svg.addEventListener("mousemove", function (ev) {
      var node = ev.target && ev.target.closest ? ev.target.closest("[data-gloss-el]") : null;
      if (!node) {
        hideHoverHud();
        if (lastHoverKey) {
          lastHoverKey = "";
          state.hoveredEntities = [];
          updateAllStageHighlights();
          broadcastRuntimeState();
        }
        return;
      }
      var eid = node.getAttribute("data-gloss-el");
      var em = crys.elMeta[eid];
      var payload = buildHoverPayload(crys, em);
      if (payload) {
        payload.extraHtml = collectHudDecorations(crys, em, payload);
        showHoverHud(payload);
      } else {
        hideHoverHud();
      }

      if (em && em.semantic_role === "data_mark") {
        var capsH = ensureCrystalCapabilities(crys);
        if (capsH && capsH.has_matrix_2d && em.center) {
          state.matrixHoverPt = { figId: crys.figure_id, x: em.center[0], y: em.center[1] };
        }
        var primaryH = em.primary_token || em.row_label || em.tokens[0];
        var hEnts = primaryH ? [primaryH] : [];
        var hk = hEnts.join("|") + (state.matrixHoverPt ? (":" + Math.round(state.matrixHoverPt.x) + "," + Math.round(state.matrixHoverPt.y)) : "");
        if (hk !== lastHoverKey) {
          lastHoverKey = hk;
          state.hoveredEntities = hEnts;
          updateAllStageHighlights();
          broadcastRuntimeState();
        }
      }
    });

    svg.addEventListener("mouseleave", function () {
      hideHoverHud();
      state.matrixHoverPt = null;
      if (lastHoverKey) {
        lastHoverKey = "";
        state.hoveredEntities = [];
        updateAllStageHighlights();
        broadcastRuntimeState();
      }
    });

    svg.addEventListener("mousedown", function (ev) {
      if (ev.button !== 0 || state.spacePressed) return;

      // Comment Pin Tool (M): drop a comment anywhere on the SVG canvas!
      if (state.commentTool && !ev.shiftKey) {
        ev.stopPropagation();
        ev.preventDefault();
        var ctmC = svg.getScreenCTM();
        if (!ctmC) return;
        var ptC = svg.createSVGPoint();
        ptC.x = ev.clientX; ptC.y = ev.clientY;
        var svgPt = ptC.matrixTransform(ctmC.inverse());
        var hitNode = ev.target && ev.target.closest ? ev.target.closest("[data-gloss-el]") : null;
        var hitEid = hitNode ? hitNode.getAttribute("data-gloss-el") : null;
        var hitEm = hitEid ? crys.elMeta[hitEid] : null;
        var hitEnts = [];
        if (hitEm) {
          var pTok = hitEm.primary_token || hitEm.row_label || (hitEm.tokens && hitEm.tokens[0]);
          if (pTok) hitEnts.push(pTok);
        }
        state.activeFigId = crys.figure_id;
        openCommentComposer(
          crys.figure_id,
          {
            kind: hitEm ? "element" : "point",
            point_pt: [Number(svgPt.x.toFixed(2)), Number(svgPt.y.toFixed(2))],
            box_pt: null,
            element_ids: hitEid ? [hitEid] : [],
            entities: hitEnts,
            view_id: crys.editDoc.activeViewId || "original",
          },
          { x: ev.clientX, y: ev.clientY }
        );
        return;
      }

      // Marquee Box-Brush (Brush tool active OR Shift+drag — but let Shift+Click on editable text toggle multi-select!)
      var hitEditableTextNode = ev.target && ev.target.closest ? ev.target.closest("text[data-gloss-el]") : null;
      var hitEditableTextEm = hitEditableTextNode ? crys.elMeta[hitEditableTextNode.getAttribute("data-gloss-el")] : null;
      var isShiftMultiText = ev.shiftKey && !state.brushTool && hitEditableTextEm && hitEditableTextEm.edit_policy !== "geometry_locked";
      if ((state.brushTool || ev.shiftKey) && !isShiftMultiText) {
        ev.stopPropagation();
        ev.preventDefault();
        var hostRect = boardEl.getBoundingClientRect();
        var sx = ev.clientX - hostRect.left, sy = ev.clientY - hostRect.top;
        var rectEl = document.createElement("div");
        rectEl.className = "brush-rect";
        boardEl.appendChild(rectEl);
        var curX = sx, curY = sy;

        function onBrushMove(mv) {
          curX = Math.max(0, Math.min(hostRect.width, mv.clientX - hostRect.left));
          curY = Math.max(0, Math.min(hostRect.height, mv.clientY - hostRect.top));
          rectEl.style.left = Math.min(sx, curX) + "px";
          rectEl.style.top = Math.min(sy, curY) + "px";
          rectEl.style.width = Math.abs(curX - sx) + "px";
          rectEl.style.height = Math.abs(curY - sy) + "px";
        }
        function onBrushUp() {
          window.removeEventListener("mousemove", onBrushMove);
          window.removeEventListener("mouseup", onBrushUp);
          rectEl.remove();
          if (Math.hypot(curX - sx, curY - sy) < 6) return;
          var ctm = svg.getScreenCTM();
          if (!ctm) return;
          var inv = ctm.inverse();
          var p0 = svg.createSVGPoint(); p0.x = hostRect.left + Math.min(sx, curX); p0.y = hostRect.top + Math.min(sy, curY);
          var p1 = svg.createSVGPoint(); p1.x = hostRect.left + Math.max(sx, curX); p1.y = hostRect.top + Math.max(sy, curY);
          var s0 = p0.matrixTransform(inv), s1 = p1.matrixTransform(inv);

          var hitMarks = [], entSet = {}, entList = [], hitEids = [];
          Object.keys(crys.elMeta).forEach(function (eid) {
            var em = crys.elMeta[eid];
            if (em.semantic_role !== "data_mark" || !em.center) return;
            if (em.center[0] >= s0.x && em.center[0] <= s1.x && em.center[1] >= s0.y && em.center[1] <= s1.y) {
              hitMarks.push({ figId: crys.figure_id, elementId: eid, entities: em.tokens, row: em.row });
              hitEids.push(eid);
              var pTok = em.primary_token || em.row_label || em.tokens[0];
              if (pTok && !entSet[pTok]) { entSet[pTok] = true; entList.push(pTok); }
            }
          });
          var boxPt = [Number(s0.x.toFixed(2)), Number(s0.y.toFixed(2)), Number(s1.x.toFixed(2)), Number(s1.y.toFixed(2))];
          state.activeFigId = crys.figure_id;
          state.brushedMarks = hitMarks;
          state.brushedBoxPt = boxPt;
          state.selectedEntities = entList.slice(0, 60);
          state.selectedMark = null;
          state.selectedTextEl = null;
          state.brushTool = false;
          updateStageToolButtons();
          updateAllStageHighlights();
          renderDock();
          broadcastRuntimeState();
          var pillLabel = hitMarks.length ? ("已选 " + hitMarks.length + " 项") : "选定区域";
          showCanvasActionPill(
            hostRect.left + Math.max(sx, curX),
            hostRect.top + Math.min(sy, curY),
            pillLabel,
            function () {
              openCommentComposer(
                crys.figure_id,
                {
                  kind: "region",
                  point_pt: [boxPt[2], boxPt[1]],
                  box_pt: boxPt,
                  element_ids: hitEids.slice(0, 40),
                  entities: entList.slice(0, 20),
                  view_id: crys.editDoc.activeViewId || "original",
                },
                { x: hostRect.left + Math.max(sx, curX), y: hostRect.top + Math.min(sy, curY) }
              );
            }
          );
          if (hitMarks.length) {
            showToast("框选命中 " + hitMarks.length + " 个图元 · 可直接点「+ 批注」");
          }
        }
        window.addEventListener("mousemove", onBrushMove);
        window.addEventListener("mouseup", onBrushUp);
        return;
      }

      var node = ev.target && ev.target.closest ? ev.target.closest("[data-gloss-el]") : null;
      if (!node) return;
      var eid = node.getAttribute("data-gloss-el");
      var em = crys.elMeta[eid];
      if (!em) return;
      ev.stopPropagation();

      if (state.calloutTool && em.semantic_role === "data_mark") {
        addLockedCallout(crys, svg, em);
        return;
      }

      // Editable text -> single or Shift/⌘ multi-select + group drag with Figma-style Snap Alignment Guides!
      if (em.tag === "text" && em.edit_policy !== "geometry_locked") {
        var multiMod = ev.shiftKey || ev.metaKey || ev.ctrlKey;
        var prevSameFig = state.selectedTextEl && state.selectedTextEl.figId === crys.figure_id;
        state.activeFigId = crys.figure_id;
        state.selectedCalloutId = null;
        if (multiMod && prevSameFig) {
          var curList = getSelectedTextIds(crys).slice();
          var pos = curList.indexOf(eid);
          if (pos >= 0 && curList.length > 1) curList.splice(pos, 1);
          else if (pos < 0) curList.push(eid);
          state.selectedTextIds = curList;
          state.selectedTextEl = { figId: crys.figure_id, elementId: curList[curList.length - 1] };
        } else if (prevSameFig && state.selectedTextIds.length > 1 && state.selectedTextIds.indexOf(eid) >= 0) {
          // Clicking an already multi-selected text starts a group drag of all selected items
          state.selectedTextEl = { figId: crys.figure_id, elementId: eid };
        } else {
          state.selectedTextIds = [eid];
          state.selectedTextEl = { figId: crys.figure_id, elementId: eid };
        }
        if (state.dockOpen) { state.dockTab = "inspect"; state.inspectSubTab = "selection"; }
        renderSvgOverlays(crys, svg);
        renderDock();

        var ctmT = svg.getScreenCTM();
        if (!ctmT) return;
        var invT = ctmT.inverse();
        var spT = svg.createSVGPoint(); spT.x = ev.clientX; spT.y = ev.clientY;
        var svgStart = spT.matrixTransform(invT);
        var dragIds = getSelectedTextIds(crys);
        var origOffMap = {};
        dragIds.forEach(function (id) {
          origOffMap[id] = crys.editDoc.textOffsets[id] ? Object.assign({}, crys.editDoc.textOffsets[id]) : { dx: 0, dy: 0 };
        });
        var origOff = origOffMap[eid] || { dx: 0, dy: 0 };
        var myBox = null;
        try { myBox = node.getBBox(); } catch (e) {}
        var snapPeers = myBox ? collectPeerTextSnapTargets(crys, svg, eid) : [];
        var moved = false;

        function onDragMove(mv) {
          var p = svg.createSVGPoint(); p.x = mv.clientX; p.y = mv.clientY;
          var cur = p.matrixTransform(invT);
          var dx = cur.x - svgStart.x, dy = cur.y - svgStart.y;
          if (!moved && Math.hypot(dx, dy) > 1.2) { pushEditHistory(crys); hideCanvasActionPill(); moved = true; }
          if (!moved) return;
          var nextDx = origOff.dx + dx, nextDy = origOff.dy + dy;
          var guides = [];

          // Smart alignment snap on primary dragged text (hold Alt to temporarily bypass snap)
          if (myBox && snapPeers.length && !mv.altKey) {
            var tol = 2.6;
            var myL = myBox.x + nextDx, myCx = myBox.x + myBox.width / 2 + nextDx;
            var myCy = myBox.y + myBox.height / 2 + nextDy, myB = myBox.y + myBox.height + nextDy;
            var bestX = tol, snapX = null, bestY = tol, snapY = null;
            snapPeers.forEach(function (pr) {
              var dl = Math.abs(myL - pr.left);
              if (dl < bestX) { bestX = dl; snapX = { delta: pr.left - myL, pos: pr.left }; }
              var dcx = Math.abs(myCx - pr.cx);
              if (dcx < bestX) { bestX = dcx; snapX = { delta: pr.cx - myCx, pos: pr.cx }; }
              var dcy = Math.abs(myCy - pr.cy);
              if (dcy < bestY) { bestY = dcy; snapY = { delta: pr.cy - myCy, pos: pr.cy }; }
              var db = Math.abs(myB - pr.bottom);
              if (db < bestY) { bestY = db; snapY = { delta: pr.bottom - myB, pos: pr.bottom }; }
            });
            if (snapX) { nextDx += snapX.delta; guides.push({ axis: "x", pos: snapX.pos }); }
            if (snapY) { nextDy += snapY.delta; guides.push({ axis: "y", pos: snapY.pos }); }
          }

          var appliedDx = nextDx - origOff.dx, appliedDy = nextDy - origOff.dy;
          dragIds.forEach(function (id) {
            var bOff = origOffMap[id] || { dx: 0, dy: 0 };
            crys.editDoc.textOffsets[id] = { dx: Number((bOff.dx + appliedDx).toFixed(2)), dy: Number((bOff.dy + appliedDy).toFixed(2)) };
          });
          applyEditDocToSvg(crys, svg);
          renderSvgOverlays(crys, svg);
          renderSnapGuides(svg, crys, guides);
        }
        function onDragUp() {
          window.removeEventListener("mousemove", onDragMove);
          window.removeEventListener("mouseup", onDragUp);
          clearSnapGuides(svg);
          updateUndoRedoButtons();
          if (moved) {
            scheduleSaveCanvasEdits(crys);
            renderDock();
          } else {
            var activeIds = getSelectedTextIds(crys);
            var isMulti = activeIds.length > 1;
            var tLbl = isMulti ? ("已选 " + activeIds.length + " 项") : (cleanToken(em.text).slice(0, 22) || eid);
            var curSty = (crys.editDoc.textStyles && crys.editDoc.textStyles[eid]) || {};
            var isBold = curSty.fontWeight === "700" || curSty.fontWeight === "bold";
            var isItal = curSty.fontStyle === "italic";
            var quickActs = [];
            if (!isMulti) {
              quickActs.push({
                html: "改字",
                title: "双击或点击原位改字",
                onClick: function () { hideCanvasActionPill(); openInlineTextEditor(crys, svg, node, em); },
              });
            }
            quickActs.push(
              {
                html: "<strong>B</strong>",
                title: "切换加粗",
                active: isBold,
                onClick: function () {
                  pushEditHistory(crys);
                  if (!crys.editDoc.textStyles) crys.editDoc.textStyles = {};
                  activeIds.forEach(function (id) {
                    if (!crys.editDoc.textStyles[id]) crys.editDoc.textStyles[id] = {};
                    crys.editDoc.textStyles[id].fontWeight = isBold ? "400" : "700";
                  });
                  applyEditDocToSvg(crys, svg); renderSvgOverlays(crys, svg); updateUndoRedoButtons(); scheduleSaveCanvasEdits(crys); renderDock(); hideCanvasActionPill();
                },
              },
              {
                html: "<em>I</em>",
                title: "切换斜体（如基因名）",
                active: isItal,
                onClick: function () {
                  pushEditHistory(crys);
                  if (!crys.editDoc.textStyles) crys.editDoc.textStyles = {};
                  activeIds.forEach(function (id) {
                    if (!crys.editDoc.textStyles[id]) crys.editDoc.textStyles[id] = {};
                    crys.editDoc.textStyles[id].fontStyle = isItal ? "normal" : "italic";
                  });
                  applyEditDocToSvg(crys, svg); renderSvgOverlays(crys, svg); updateUndoRedoButtons(); scheduleSaveCanvasEdits(crys); renderDock(); hideCanvasActionPill();
                },
              },
              {
                html: "隐藏",
                title: "隐藏选中标签及白边克隆 (Delete)",
                danger: true,
                onClick: function () {
                  pushEditHistory(crys);
                  if (!crys.editDoc.textStyles) crys.editDoc.textStyles = {};
                  activeIds.forEach(function (id) {
                    if (!crys.editDoc.textStyles[id]) crys.editDoc.textStyles[id] = {};
                    crys.editDoc.textStyles[id].hidden = true;
                  });
                  state.selectedTextEl = null; state.selectedTextIds = [];
                  applyEditDocToSvg(crys, svg); renderSvgOverlays(crys, svg); updateUndoRedoButtons(); scheduleSaveCanvasEdits(crys); renderDock(); hideCanvasActionPill();
                  showToast("已隐藏 " + activeIds.length + " 个标签及关联白边（⌘Z 可撤销）");
                },
              }
            );
            showCanvasActionPill(
              ev.clientX,
              ev.clientY,
              tLbl,
              function () {
                openCommentComposer(
                  crys.figure_id,
                  {
                    kind: "element",
                    point_pt: em.center ? [Number(em.center[0].toFixed(2)), Number(em.center[1].toFixed(2))] : null,
                    box_pt: em.bbox ? em.bbox.map(function (n) { return Number(n.toFixed(2)); }) : null,
                    element_ids: activeIds.slice(0, 20),
                    entities: em.tokens.slice(0, 4),
                    view_id: crys.editDoc.activeViewId || "original",
                  },
                  { x: ev.clientX, y: ev.clientY }
                );
              },
              quickActs
            );
          }
        }
        window.addEventListener("mousemove", onDragMove);
        window.addEventListener("mouseup", onDragUp);
        return;
      }

      // Locked data_mark -> Select & inspect (and guard against attempted drag!)
      if (em.semantic_role === "data_mark") {
        var sx0 = ev.clientX, sy0 = ev.clientY, warned = false;
        function onGuardMove(mv) {
          if (!warned && Math.hypot(mv.clientX - sx0, mv.clientY - sy0) > 6) {
            warned = true;
            showToast("Data-Rail 物理护栏：数据坐标已锁死 (Δ = 0.000 pt)");
          }
        }
        function onGuardUp() {
          window.removeEventListener("mousemove", onGuardMove);
          window.removeEventListener("mouseup", onGuardUp);
        }
        window.addEventListener("mousemove", onGuardMove);
        window.addEventListener("mouseup", onGuardUp);

        var primaryEnt = em.primary_token || em.row_label || em.tokens[0];
        var hasDockWidget = getAllVisibleArtifacts().some(function (a) {
          return a.slot === "dock" && !state.disabledArtifactIds[a.artifact_id];
        });
        state.brushedBoxPt = null;
        setSelection(primaryEnt ? [primaryEnt] : [], {
          openInspect: !hasDockWidget,
          mark: {
            figId: crys.figure_id,
            elementId: eid,
            role: em.semantic_role,
            editPolicy: em.edit_policy,
            row: em.row,
            rowLabel: em.row_label,
            colLabel: em.col_label,
            cellVal: em.cell_val,
            entities: em.tokens,
          },
        });
        showCanvasActionPill(ev.clientX, ev.clientY, primaryEnt || eid, function () {
          openCommentComposer(
            crys.figure_id,
            {
              kind: "element",
              point_pt: em.center ? [Number((em.center[0] + 6).toFixed(2)), Number((em.center[1] - 6).toFixed(2))] : null,
              box_pt: null,
              element_ids: [eid],
              entities: primaryEnt ? [primaryEnt] : em.tokens.slice(0, 4),
              view_id: crys.editDoc.activeViewId || "original",
            },
            { x: ev.clientX, y: ev.clientY }
          );
        });
      }
    });

    svg.addEventListener("dblclick", function (ev) {
      var node = ev.target && ev.target.closest ? ev.target.closest("text[data-gloss-el]") : null;
      if (!node) return;
      var eid = node.getAttribute("data-gloss-el");
      var em = crys.elMeta[eid];
      if (!em || em.edit_policy === "geometry_locked") {
        showToast("Data-Rail 锁定：刻度/数据文本不可直接改写");
        return;
      }
      ev.stopPropagation();
      openInlineTextEditor(crys, svg, node, em);
    });
  }

  function setSelection(entities, opts) {
    var o = opts || {};
    state.selectedEntities = (entities || []).filter(Boolean);
    state.hoveredEntities = [];
    state.selectedMark = o.mark !== undefined ? o.mark : null;
    state.brushedMarks = o.brushedMarks || [];
    state.selectedTextEl = null;
    state.selectedTextIds = [];
    state.selectedCalloutId = null;
    if (o.mark && o.mark.figId) state.activeFigId = o.mark.figId;
    if (o.openInspect && state.dockOpen) state.dockTab = "inspect";
    updateAllStageHighlights();
    renderDock();
    broadcastRuntimeState();
  }

  function clearSelection() {
    state.selectedEntities = [];
    state.hoveredEntities = [];
    state.selectedMark = null;
    state.brushedMarks = [];
    state.brushedBoxPt = null;
    state.selectedTextEl = null;
    state.selectedTextIds = [];
    state.selectedCalloutId = null;
    state.activeCommentId = null;
    state.activeClade = null;
    state.matrixHoverPt = null;
    hideCanvasActionPill();
    closeCommentPopover();
    updateAllStageHighlights();
    renderDock();
    broadcastRuntimeState();
  }

  function fitBox(availW, availH, wPt, hPt) {
    var aspect = wPt / Math.max(1, hPt);
    var w = availW, h = w / aspect;
    if (h > availH) { h = availH; w = h * aspect; }
    return { w: Math.max(160, Math.round(w)), h: Math.max(110, Math.round(h)) };
  }

  function updateStripNavButtons() {
    var strip = document.getElementById("object-strip");
    var bL = document.getElementById("btn-strip-left");
    var bR = document.getElementById("btn-strip-right");
    if (!strip || !bL || !bR) return;
    var overflow = strip.scrollWidth > strip.clientWidth + 4;
    bL.style.display = overflow ? "inline-flex" : "none";
    bR.style.display = overflow ? "inline-flex" : "none";
  }

  function renderObjectStrip() {
    var wrap = document.getElementById("object-strip-wrap");
    var strip = document.getElementById("object-strip");
    if (!strip || !wrap) return;
    if (state.figureOrder.length <= 1) {
      wrap.style.display = "none";
      return;
    }
    wrap.style.display = "flex";
    var ents = state.hoveredEntities.length ? state.hoveredEntities : state.selectedEntities;
    strip.innerHTML = state.figureOrder.map(function (fid, idx) {
      var c = state.crystals[fid];
      var isAct = fid === state.activeFigId;
      var isPinned = state.stageFigIds.indexOf(fid) >= 0;
      var hits = ents.length ? findEntityHitsInCrystal(c, ents).count : 0;
      var openC = getCommentsForCrystal(c).filter(function (cm) { return (cm.status || "open") === "open"; }).length;
      return (
        '<div class="obj-chip' + (isAct ? " active" : "") + (isPinned ? " pinned" : "") + '" data-obj-fig="' + escHtml(fid) + '" title="' + escHtml(getLiveDisplayName(c) + " (" + c.figure_id + ")") + '">' +
          '<span>' + escHtml(getShortObjectLabel(c, idx)) + "</span>" +
          (hits > 0 ? '<span class="obj-hit">' + hits + "</span>" : "") +
          (openC > 0 ? '<span class="obj-hit" style="background:#d97706;">' + openC + "</span>" : "") +
          '<span class="obj-pin-btn" data-pin-fig="' + escHtml(fid) + '" title="' + (isPinned ? "移出舞台并排" : "钉选到舞台并排对比") + '">' + (isPinned ? "×" : "+") + "</span>" +
        "</div>"
      );
    }).join("");

    strip.querySelectorAll("[data-obj-fig]").forEach(function (el) {
      el.addEventListener("click", function () {
        setActiveFigure(el.getAttribute("data-obj-fig"), false);
      });
    });
    strip.querySelectorAll("[data-pin-fig]").forEach(function (el) {
      el.addEventListener("click", function (ev) {
        ev.stopPropagation();
        toggleStagePin(el.getAttribute("data-pin-fig"));
      });
    });
    setTimeout(function () {
      var actChip = strip.querySelector(".obj-chip.active");
      if (actChip) {
        var cLeft = actChip.offsetLeft, cRight = cLeft + actChip.offsetWidth;
        if (cLeft < strip.scrollLeft) strip.scrollLeft = Math.max(0, cLeft - 8);
        else if (cRight > strip.scrollLeft + strip.clientWidth) strip.scrollLeft = cRight - strip.clientWidth + 8;
      }
      updateStripNavButtons();
    }, 20);
  }

  function toggleStagePin(fid) {
    if (!state.crystals[fid]) return;
    var idx = state.stageFigIds.indexOf(fid);
    if (idx >= 0) {
      if (state.stageFigIds.length <= 1) return;
      state.stageFigIds.splice(idx, 1);
      if (state.activeFigId === fid) state.activeFigId = state.stageFigIds[0];
    } else {
      state.stageFigIds.push(fid);
      // Anti-"postage-stamp" yield on laptop viewports (<1220px) when opening 2+ charts side-by-side
      if (state.stageFigIds.length >= 2 && window.innerWidth < 1220) {
        var yielded = false;
        if (state.drawerOpen) { state.drawerOpen = false; state._drawerUserToggled = true; yielded = true; }
        if (window.innerWidth < 1060 && state.dockOpen) { state.dockOpen = false; yielded = true; }
        if (yielded) showToast("已自动收起边栏以确保双图清晰可读（可随时从右上角重新展开）");
      }
    }
    renderAll();
  }

  function setActiveFigure(fid, keepStagePins) {
    if (!state.crystals[fid]) return;
    state.activeFigId = fid;
    if (!keepStagePins) {
      if (state.stageFigIds.indexOf(fid) < 0) state.stageFigIds = [fid];
    } else if (state.stageFigIds.indexOf(fid) < 0) {
      state.stageFigIds.push(fid);
    }
    state.activeTableId = state.crystals[fid].primaryTableId;
    state.activeSourceIdx = 0;
    syncDefaultArtifactSlots();
    renderAll();
  }

  function updateStageToolButtons() {
    var bCmt = document.getElementById("btn-tool-comment");
    var bBrush = document.getElementById("btn-tool-brush");
    var bCall = document.getElementById("btn-tool-callout");
    var bXray = document.getElementById("btn-tool-xray");
    var bPins = document.getElementById("btn-toggle-pins");
    var crys = getActiveCrystal();
    if (bCmt) bCmt.classList.toggle("active", state.commentTool);
    if (bBrush) bBrush.classList.toggle("active", state.brushTool);
    if (bCall) bCall.classList.toggle("active", state.calloutTool);
    if (bXray) {
      var hasDrops = Boolean(crys && crys.dropXray && crys.dropXray.n_unique_layer_drops > 0);
      bXray.style.display = hasDrops ? "inline-flex" : "none";
      bXray.classList.toggle("active", state.showOobXray);
    }
    if (bPins) {
      var hasRes = crys && getCommentsForCrystal(crys).some(function (c) { return c.status === "resolved"; });
      bPins.style.display = hasRes ? "inline-flex" : "none";
      bPins.classList.toggle("active", state.hideResolvedPins);
      bPins.title = state.hideResolvedPins ? "已隐藏已解决图钉（点击显示全部）" : "隐藏已解决的图面批注图钉";
      bPins.innerHTML = ico(state.hideResolvedPins ? "eyeOff" : "check", "sm");
    }
    applyViewportTransform();
  }

  function updateUndoRedoButtons() {
    var crys = getActiveCrystal();
    var u = document.getElementById("btn-undo");
    var r = document.getElementById("btn-redo");
    if (u) u.disabled = !(crys && crys.editUndo.length > 0);
    if (r) r.disabled = !(crys && crys.editRedo.length > 0);
  }

  function renderStage() {
    var deck = document.getElementById("board-deck");
    var empty = document.getElementById("stage-empty");
    var vp = document.getElementById("stage-viewport");
    if (!deck || !vp) return;

    _svgMountCache = {};
    deck.innerHTML = "";

    var stageArts = getAllVisibleArtifacts().filter(function (a) {
      return a.slot === "stage" && !state.disabledArtifactIds[a.artifact_id];
    });

    if (!state.stageFigIds.length && !stageArts.length) {
      if (empty) empty.style.display = "block";
      renderObjectStrip();
      return;
    }
    if (empty) empty.style.display = "none";

    var totalBoards = state.stageFigIds.length + stageArts.length;
    var vpRect = vp.getBoundingClientRect();
    var availW = Math.max(300, (vpRect.width || 800) - 36);
    var availH = Math.max(240, (vpRect.height || 560) - 74);
    var cols = totalBoards === 1 ? 1 : (totalBoards <= 2 ? 2 : Math.min(3, Math.ceil(Math.sqrt(totalBoards))));
    var rows = Math.ceil(totalBoards / cols);
    var cellW = (availW - (cols - 1) * 14) / cols;
    var cellH = (availH - (rows - 1) * 14) / rows;
    var headerH = 30;

    state.stageFigIds.forEach(function (fid) {
      var crys = state.crystals[fid];
      if (!crys) return;
      var dim = fitBox(cellW, Math.max(120, cellH - headerH), crys.widthPt, crys.heightPt);
      var board = document.createElement("div");
      board.className = "crystal-board" + (fid === state.activeFigId ? " active-board" : "") + (totalBoards > 1 ? " multi" : "");
      board.style.width = dim.w + "px";
      board.style.height = (dim.h + headerH) + "px";

      var bar = document.createElement("div");
      bar.className = "board-bar";
      var viewIds = Object.keys(crys.views || {});
      var activeVid = crys.editDoc.activeViewId || "__original__";
      var trTag = crys.editDoc.translationActive ? '<span class="chip ok" style="font-size:10px;padding:1px 6px;margin-left:6px;">中文译层</span>' : "";
      var figOrderIdx = state.figureOrder.indexOf(fid);
      var humanLabel = getShortObjectLabel(crys, figOrderIdx >= 0 ? figOrderIdx : undefined);

      var viewPillsHtml = "";
      if (viewIds.length > 0) {
        viewPillsHtml =
          '<div class="board-view-bar">' +
            '<button class="bv-chip' + (activeVid === "__original__" ? " active" : "") + '" data-bvid="__original__" title="' + escHtml(describeViewTooltip("__original__")) + '" type="button">原图</button>' +
            viewIds.slice(0, 3).map(function (vid) {
              return '<button class="bv-chip' + (activeVid === vid ? " active" : "") + '" data-bvid="' + escHtml(vid) + '" title="' + escHtml(describeViewTooltip(vid)) + '" type="button">' + escHtml(humanizeViewName(vid)) + "</button>";
            }).join("") +
            (activeVid !== "__original__" && totalBoards === 1
              ? '<button class="bv-chip curtain' + (state.curtainCompare ? " active" : "") + '" data-bcurtain="1" title="拖动卷帘分割线左右对比原图与当前改版" type="button">⇆ 对比原图</button>'
              : "") +
          "</div>";
      }

      bar.innerHTML =
        '<div style="display:flex;align-items:center;min-width:0;overflow:hidden;"><span class="board-badge" title="' + escHtml(getLiveDisplayName(crys) + " (" + crys.figure_id + ")") + '">' + escHtml(humanLabel) + "</span>" + trTag + "</div>" +
        '<div style="display:flex;align-items:center;gap:6px;flex-shrink:0;">' +
          viewPillsHtml +
          (state.stageFigIds.length > 1 ? '<button class="board-close" type="button" title="移出并排">' + ico("close", "sm") + "</button>" : "") +
        "</div>";
      board.appendChild(bar);
      var closeBtn = bar.querySelector(".board-close");
      if (closeBtn) closeBtn.addEventListener("click", function (ev) { ev.stopPropagation(); toggleStagePin(fid); });
      bar.querySelectorAll("[data-bvid]").forEach(function (vb) {
        vb.addEventListener("click", function (ev) {
          ev.stopPropagation();
          var nextV = vb.getAttribute("data-bvid");
          crys.editDoc.activeViewId = nextV;
          if (nextV === "__original__") state.curtainCompare = false;
          state.activeFigId = fid;
          scheduleSaveCanvasEdits(crys);
          renderAll();
        });
      });
      var curBtn = bar.querySelector("[data-bcurtain]");
      if (curBtn) {
        curBtn.addEventListener("click", function (ev) {
          ev.stopPropagation();
          state.curtainCompare = !state.curtainCompare;
          renderStage();
        });
      }

      var host = document.createElement("div");
      host.className = "board-svg-host";
      host.style.width = dim.w + "px";
      host.style.height = dim.h + "px";
      host.innerHTML = getActiveSvgMarkup(crys) || '<div class="muted-empty">无矢量底图</div>';
      board.appendChild(host);

      // Mount board into live DOM BEFORE applying edits/overlays so SVG getBBox() returns exact layout metrics!
      deck.appendChild(board);

      var svg = host.querySelector("svg");
      if (svg) {
        prepareSafeSvgViewport(crys, svg);
        svg.removeAttribute("width");
        svg.removeAttribute("height");
        _svgMountCache[fid] = svg;
        applyEditDocToSvg(crys, svg);
        renderSvgOverlays(crys, svg);
        wireBoardInteractions(crys, board, svg);
      }

      // Interactive Curtain Diff overlay (Original left vs Derived View right)
      if (state.curtainCompare && activeVid !== "__original__" && totalBoards === 1 && crys.origSvg) {
        var origLayer = document.createElement("div");
        origLayer.className = "curtain-orig-layer";
        origLayer.style.clipPath = "inset(0 " + (100 - state.curtainPct).toFixed(1) + "% 0 0)";
        origLayer.innerHTML = crys.origSvg;
        var origSvgEl = origLayer.querySelector("svg");
        if (origSvgEl) {
          prepareSafeSvgViewport(crys, origSvgEl);
          origSvgEl.removeAttribute("width");
          origSvgEl.removeAttribute("height");
        }
        var divider = document.createElement("div");
        divider.className = "curtain-divider";
        divider.style.left = state.curtainPct.toFixed(1) + "%";
        divider.innerHTML = '<span class="curtain-knob">◀ 原图 ｜ ' + escHtml(humanizeViewName(activeVid)) + " ▶</span>";
        host.appendChild(origLayer);
        host.appendChild(divider);
        divider.addEventListener("mousedown", function (ev) {
          ev.preventDefault();
          ev.stopPropagation();
          function onMove(mv) {
            var r = host.getBoundingClientRect();
            var pct = Math.max(5, Math.min(95, ((mv.clientX - r.left) / Math.max(1, r.width)) * 100));
            state.curtainPct = pct;
            origLayer.style.clipPath = "inset(0 " + (100 - pct).toFixed(1) + "% 0 0)";
            divider.style.left = pct.toFixed(1) + "%";
          }
          function onUp() {
            window.removeEventListener("mousemove", onMove);
            window.removeEventListener("mouseup", onUp);
          }
          window.addEventListener("mousemove", onMove);
          window.addEventListener("mouseup", onUp);
        });
      }

      board.addEventListener("click", function () {
        if (state.activeFigId !== fid) {
          state.activeFigId = fid;
          renderTopbar();
          renderDock();
          renderObjectStrip();
          deck.querySelectorAll(".crystal-board").forEach(function (b) { b.classList.remove("active-board"); });
          board.classList.add("active-board");
          broadcastRuntimeState();
        }
      });
    });

    // Mount any slot="stage" Agent artifacts natively alongside crystals!
    stageArts.forEach(function (art) {
      var sb = document.createElement("div");
      sb.className = "stage-artifact-board";
      sb.style.width = Math.max(260, Math.round(cellW)) + "px";
      sb.style.height = Math.max(220, Math.round(cellH)) + "px";
      sb.innerHTML =
        '<div class="stage-artifact-hdr"><span>' + escHtml(art.title || art.artifact_id) + '</span><span class="mono">' + escHtml(art.kind) + "</span></div>";
      var body = mountArtifactNode(art, "stage-artifact-frame");
      sb.appendChild(body);
      deck.appendChild(sb);
    });

    applyViewportTransform();
    renderObjectStrip();
    updateStageToolButtons();
    updateUndoRedoButtons();
  }
