  /* ===== HYBRID VECTOR-SHELL + CANVAS2D DENSE SCATTER ACCELERATOR & SPATIAL INDEX =====
   * Accelerates dense point/UMAP leaves (>= DENSE_POINT_THRESHOLD circles, or R-side
   * `data-gloss-raster` / `rasters_meta` leaves) from thousands of SVG DOM nodes down to
   * a single HiDPI rasterized `<image>` sitting in the exact SVG leaf z-order, paired with
   * a 64x64 uniform spatial hash grid for O(1) hover/click/brush hit-testing and O(K)
   * dynamic highlights. Canonical full-vector SVG export remains 100% lossless!
   */

  var GlossDenseScatter = (function () {
    var DENSE_POINT_THRESHOLD = 400;
    var GRID_DIM = 64;
    var SVG_HIGHLIGHT_CAP = 180;
    var DEFAULT_HIT_PAD_PT = 4.5;

    function _parseInlineStyle(styleStr) {
      var out = {};
      if (!styleStr) return out;
      var parts = String(styleStr).split(";");
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i];
        var colon = kv.indexOf(":");
        if (colon <= 0) continue;
        var k = kv.slice(0, colon).trim().toLowerCase();
        var v = kv.slice(colon + 1).trim();
        if (k && v) out[k] = v;
      }
      return out;
    }

    function _parseNum(v, fallback) {
      if (v === null || v === undefined || v === "") return fallback;
      var n = parseFloat(String(v));
      return isFinite(n) ? n : fallback;
    }

    function _normalizeColorKey(c) {
      if (!c) return "";
      var s = String(c).trim().toLowerCase();
      if (s === "none" || s === "transparent") return "none";
      var m = s.match(/^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$/);
      if (m) {
        var hex = "#" + [m[1], m[2], m[3]].map(function (x) {
          var h = Math.max(0, Math.min(255, parseInt(x, 10) || 0)).toString(16);
          return h.length < 2 ? ("0" + h) : h;
        }).join("");
        return hex;
      }
      if (/^#[0-9a-f]{3}$/.test(s)) {
        return "#" + s[1] + s[1] + s[2] + s[2] + s[3] + s[3];
      }
      return s;
    }

    function _extractCircleVisual(node, em) {
      var st = _parseInlineStyle(node.getAttribute ? node.getAttribute("style") : "");
      var fill = st.fill || (node.getAttribute && node.getAttribute("fill")) || (em && em.fill) || "#1d4e89";
      var stroke = st.stroke !== undefined ? st.stroke : ((node.getAttribute && node.getAttribute("stroke")) || (em && em.stroke) || "none");
      var opacity = _parseNum(st.opacity !== undefined ? st.opacity : (node.getAttribute && node.getAttribute("opacity")), 1.0);
      var fillOpacity = _parseNum(st["fill-opacity"] !== undefined ? st["fill-opacity"] : (node.getAttribute && node.getAttribute("fill-opacity")), 1.0);
      var strokeOpacity = _parseNum(st["stroke-opacity"] !== undefined ? st["stroke-opacity"] : (node.getAttribute && node.getAttribute("stroke-opacity")), 1.0);
      var strokeWidth = _parseNum(st["stroke-width"] !== undefined ? st["stroke-width"] : (node.getAttribute && node.getAttribute("stroke-width")), 0.75);
      return {
        fill: fill || "none",
        fillNorm: _normalizeColorKey(fill),
        fillAlpha: Math.max(0, Math.min(1, opacity * fillOpacity)),
        stroke: stroke || "none",
        strokeNorm: _normalizeColorKey(stroke),
        strokeAlpha: Math.max(0, Math.min(1, opacity * strokeOpacity)),
        strokeWidth: Math.max(0, strokeWidth),
      };
    }

    function _findClipBoxForLeaf(svg, leafG, leafMeta) {
      if (leafMeta && Array.isArray(leafMeta.clip_bbox_pt) && leafMeta.clip_bbox_pt.length === 4) {
        var cb = leafMeta.clip_bbox_pt.map(Number);
        if (cb.every(isFinite) && cb[2] > cb[0] && cb[3] > cb[1]) {
          return { box: cb, hasClip: true };
        }
      }
      var cur = leafG;
      var clipId = null;
      for (var d = 0; d < 4 && cur && cur !== svg; d++) {
        var cp = cur.getAttribute && cur.getAttribute("clip-path");
        if (cp) {
          var m = String(cp).match(/#([^)]+)\)/);
          if (m && m[1]) { clipId = m[1]; break; }
        }
        cur = cur.parentNode;
      }
      if (clipId && svg.querySelectorAll) {
        var cps = svg.querySelectorAll("clipPath");
        for (var i = 0; i < cps.length; i++) {
          if ((cps[i].getAttribute && cps[i].getAttribute("id")) === clipId) {
            var r = cps[i].querySelector && cps[i].querySelector("rect");
            if (r) {
              var x = _parseNum(r.getAttribute("x"), NaN);
              var y = _parseNum(r.getAttribute("y"), NaN);
              var w = _parseNum(r.getAttribute("width"), NaN);
              var h = _parseNum(r.getAttribute("height"), NaN);
              if (isFinite(x) && isFinite(y) && isFinite(w) && isFinite(h) && w > 2 && h > 2) {
                return { box: [x, y, x + w, y + h], hasClip: true };
              }
            }
          }
        }
      }
      return { box: null, hasClip: false };
    }

    function buildSpatialGrid(xs, ys, rs, count) {
      var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity, maxR = 1.5;
      for (var i = 0; i < count; i++) {
        var x = xs[i], y = ys[i], r = rs[i];
        if (!isFinite(x) || !isFinite(y)) continue;
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
        if (r > maxR) maxR = r;
      }
      if (!isFinite(minX)) {
        return { dim: GRID_DIM, minX: 0, minY: 0, maxX: 1, maxY: 1, invW: 1, invH: 1, maxR: 1.5, buckets: new Array(GRID_DIM * GRID_DIM) };
      }
      var spanX = Math.max(1e-3, maxX - minX);
      var spanY = Math.max(1e-3, maxY - minY);
      var invW = GRID_DIM / spanX;
      var invH = GRID_DIM / spanY;
      var buckets = new Array(GRID_DIM * GRID_DIM);
      for (var j = 0; j < count; j++) {
        var px = xs[j], py = ys[j];
        if (!isFinite(px) || !isFinite(py)) continue;
        var gx = Math.floor((px - minX) * invW);
        var gy = Math.floor((py - minY) * invH);
        if (gx < 0) gx = 0; else if (gx >= GRID_DIM) gx = GRID_DIM - 1;
        if (gy < 0) gy = 0; else if (gy >= GRID_DIM) gy = GRID_DIM - 1;
        var bIdx = gy * GRID_DIM + gx;
        var arr = buckets[bIdx];
        if (!arr) { arr = [j]; buckets[bIdx] = arr; }
        else arr.push(j);
      }
      return {
        dim: GRID_DIM,
        minX: minX,
        minY: minY,
        maxX: maxX,
        maxY: maxY,
        invW: invW,
        invH: invH,
        maxR: maxR,
        buckets: buckets,
      };
    }

    function hitTestLayer(layer, ptX, ptY, hitPadPt) {
      if (!layer || !layer.count || !layer.grid) return null;
      var g = layer.grid;
      var pad = hitPadPt !== undefined ? hitPadPt : DEFAULT_HIT_PAD_PT;
      var reach = g.maxR + pad;
      if (ptX < g.minX - reach || ptX > g.maxX + reach || ptY < g.minY - reach || ptY > g.maxY + reach) {
        return null;
      }
      var rx = Math.min(3, Math.max(1, Math.ceil(reach * g.invW)));
      var ry = Math.min(3, Math.max(1, Math.ceil(reach * g.invH)));
      var gx0 = Math.max(0, Math.min(g.dim - 1, Math.floor((ptX - g.minX) * g.invW)));
      var gy0 = Math.max(0, Math.min(g.dim - 1, Math.floor((ptY - g.minY) * g.invH)));

      var xs = layer.xs, ys = layer.ys, rs = layer.rs;
      var directBestIdx = -1;
      var nearBestIdx = -1;
      var nearBestDistSq = Infinity;

      for (var gx = Math.max(0, gx0 - rx); gx <= Math.min(g.dim - 1, gx0 + rx); gx++) {
        for (var gy = Math.max(0, gy0 - ry); gy <= Math.min(g.dim - 1, gy0 + ry); gy++) {
          var arr = g.buckets[gy * g.dim + gx];
          if (!arr) continue;
          for (var k = 0; k < arr.length; k++) {
            var idx = arr[k];
            var dx = ptX - xs[idx];
            var dy = ptY - ys[idx];
            var d2 = dx * dx + dy * dy;
            var r = rs[idx];
            var directR = r + 0.65;
            if (d2 <= directR * directR) {
              // Painter's order: topmost (highest index) wins on direct circle overlap
              if (idx > directBestIdx) directBestIdx = idx;
            } else if (directBestIdx < 0) {
              var maxR = r + pad;
              if (d2 <= maxR * maxR && d2 < nearBestDistSq) {
                nearBestDistSq = d2;
                nearBestIdx = idx;
              }
            }
          }
        }
      }

      var best = directBestIdx >= 0 ? directBestIdx : nearBestIdx;
      if (best < 0) return null;
      return {
        layer: layer,
        index: best,
        eid: layer.eids[best],
        cx: xs[best],
        cy: ys[best],
        r: rs[best],
        style: layer.styles[layer.styleIdx[best]],
      };
    }

    function queryBoxLayer(layer, x0, y0, x1, y1) {
      var out = [];
      if (!layer || !layer.count || !layer.grid) return out;
      var loX = Math.min(x0, x1), hiX = Math.max(x0, x1);
      var loY = Math.min(y0, y1), hiY = Math.max(y0, y1);
      var g = layer.grid;
      if (hiX < g.minX || loX > g.maxX || hiY < g.minY || loY > g.maxY) return out;
      var gx0 = Math.max(0, Math.min(g.dim - 1, Math.floor((loX - g.minX) * g.invW)));
      var gx1 = Math.max(0, Math.min(g.dim - 1, Math.floor((hiX - g.minX) * g.invW)));
      var gy0 = Math.max(0, Math.min(g.dim - 1, Math.floor((loY - g.minY) * g.invH)));
      var gy1 = Math.max(0, Math.min(g.dim - 1, Math.floor((hiY - g.minY) * g.invH)));
      var xs = layer.xs, ys = layer.ys;
      for (var gx = gx0; gx <= gx1; gx++) {
        for (var gy = gy0; gy <= gy1; gy++) {
          var arr = g.buckets[gy * g.dim + gx];
          if (!arr) continue;
          for (var k = 0; k < arr.length; k++) {
            var idx = arr[k];
            var px = xs[idx], py = ys[idx];
            if (px >= loX && px <= hiX && py >= loY && py <= hiY) out.push(idx);
          }
        }
      }
      return out;
    }

    function _canUseCanvas2D() {
      if (typeof document === "undefined" || !document.createElement) return false;
      try {
        var cv = document.createElement("canvas");
        return Boolean(cv && typeof cv.getContext === "function" && cv.getContext("2d"));
      } catch (e) {
        return false;
      }
    }

    function _computeRenderScale(bw, bh, opts) {
      var o = opts || {};
      var dpr = (typeof window !== "undefined" && isFinite(window.devicePixelRatio)) ? window.devicePixelRatio : 1;
      var desired = o.scale || Math.min(3.2, Math.max(2.0, dpr * 1.5));
      var maxPx = o.maxPx || 2200;
      var maxDim = Math.max(1, bw, bh);
      return Math.min(desired, maxPx / maxDim);
    }

    function drawLayerPointsToCtx(ctx, layer, opts) {
      var o = opts || {};
      var bx0 = layer.bounds[0], by0 = layer.bounds[1];
      var scale = o.scale || 2.0;
      var indices = o.indices || null;
      var strokeOverride = o.strokeOverride || null;
      var strokeWidthOverride = o.strokeWidthOverride || null;
      var radiusBoost = o.radiusBoost || 0;
      var fillOverride = o.fillOverride || null;
      var alphaOverride = o.alphaOverride !== undefined ? o.alphaOverride : null;

      ctx.save();
      ctx.scale(scale, scale);
      ctx.translate(-bx0, -by0);
      if (layer.hasClip && layer.clipBox && !o.skipClip) {
        var cb = layer.clipBox;
        ctx.beginPath();
        ctx.rect(cb[0], cb[1], cb[2] - cb[0], cb[3] - cb[1]);
        ctx.clip();
      }

      var xs = layer.xs, ys = layer.ys, rs = layer.rs;
      var styleIdx = layer.styleIdx, styles = layer.styles;
      var total = indices ? indices.length : layer.count;
      var TWO_PI = Math.PI * 2;
      var lastFill = null, lastFillA = -1, lastStroke = null, lastStrokeA = -1, lastSw = -1;

      for (var i = 0; i < total; i++) {
        var idx = indices ? indices[i] : i;
        var cx = xs[idx], cy = ys[idx], r = rs[idx] + radiusBoost;
        if (r <= 0 || !isFinite(cx) || !isFinite(cy)) continue;
        var st = styles[styleIdx[idx]];
        var fCol = fillOverride || (st && st.fill) || "#1d4e89";
        var fAlp = alphaOverride !== null ? alphaOverride : ((st && isFinite(st.fillAlpha)) ? st.fillAlpha : 0.85);
        var sCol = strokeOverride || (st && st.stroke) || "none";
        var sAlp = strokeOverride ? 1.0 : ((st && isFinite(st.strokeAlpha)) ? st.strokeAlpha : 0);
        var sW = strokeWidthOverride !== null ? strokeWidthOverride : ((st && isFinite(st.strokeWidth)) ? st.strokeWidth : 0);

        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, TWO_PI);

        if (fCol && fCol !== "none" && fAlp > 0.004) {
          if (fCol !== lastFill) { ctx.fillStyle = fCol; lastFill = fCol; }
          if (Math.abs(fAlp - lastFillA) > 0.002) { ctx.globalAlpha = fAlp; lastFillA = fAlp; }
          else if (ctx.globalAlpha !== fAlp) { ctx.globalAlpha = fAlp; }
          ctx.fill();
        }

        if (sCol && sCol !== "none" && sW > 0.05 && sAlp > 0.004) {
          // When stroke === fill and no override, half-stroke matches svglite filled circle edge smoothly
          if (sCol !== lastStroke) { ctx.strokeStyle = sCol; lastStroke = sCol; }
          if (Math.abs(sW - lastSw) > 0.01) { ctx.lineWidth = sW; lastSw = sW; }
          if (Math.abs(sAlp - lastStrokeA) > 0.002 || ctx.globalAlpha !== sAlp) {
            ctx.globalAlpha = sAlp;
            lastStrokeA = sAlp;
            lastFillA = -1;
          }
          ctx.stroke();
        }
      }
      ctx.restore();
    }

    function renderLayerBaseDataUrl(layer, opts) {
      var o = opts || {};
      var cacheTag = o.maxPx ? ("px" + o.maxPx) : "hd";
      if (layer._baseUrlCache && layer._baseUrlCache[cacheTag]) {
        return layer._baseUrlCache[cacheTag];
      }
      if (!_canUseCanvas2D()) return null;
      var bw = Math.max(1, layer.bounds[2] - layer.bounds[0]);
      var bh = Math.max(1, layer.bounds[3] - layer.bounds[1]);
      var scale = _computeRenderScale(bw, bh, o);
      var cv = document.createElement("canvas");
      cv.width = Math.max(2, Math.ceil(bw * scale));
      cv.height = Math.max(2, Math.ceil(bh * scale));
      var ctx = cv.getContext("2d");
      if (!ctx) return null;
      drawLayerPointsToCtx(ctx, layer, { scale: scale });
      var url = cv.toDataURL("image/png");
      if (!layer._baseUrlCache) layer._baseUrlCache = {};
      layer._baseUrlCache[cacheTag] = url;
      return url;
    }

    function renderHighlightSubsetDataUrl(layer, indices, opts) {
      if (!indices || !indices.length || !_canUseCanvas2D()) return null;
      var bw = Math.max(1, layer.bounds[2] - layer.bounds[0]);
      var bh = Math.max(1, layer.bounds[3] - layer.bounds[1]);
      var scale = _computeRenderScale(bw, bh, opts || { maxPx: 1800 });
      var cv = document.createElement("canvas");
      cv.width = Math.max(2, Math.ceil(bw * scale));
      cv.height = Math.max(2, Math.ceil(bh * scale));
      var ctx = cv.getContext("2d");
      if (!ctx) return null;
      drawLayerPointsToCtx(ctx, layer, Object.assign({ scale: scale, indices: indices }, opts || {}));
      return cv.toDataURL("image/png");
    }

    function _extractLeafModelFromGroup(crys, svg, leafG, leafId, circles, leafMeta) {
      var n = circles.length;
      var xs = new Float32Array(n);
      var ys = new Float32Array(n);
      var rs = new Float32Array(n);
      var styleIdx = new Uint16Array(n);
      var eids = new Array(n);
      var eidToIdx = {};
      var styles = [];
      var styleMap = {};

      var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity, maxR = 1.5;
      for (var i = 0; i < n; i++) {
        var c = circles[i];
        var eid = c.getAttribute("data-gloss-el");
        var em = crys && crys.elMeta ? crys.elMeta[eid] : null;
        var cx = _parseNum(c.getAttribute("cx"), em && em.center ? em.center[0] : NaN);
        var cy = _parseNum(c.getAttribute("cy"), em && em.center ? em.center[1] : NaN);
        var r = _parseNum(c.getAttribute("r"), 1.2);
        xs[i] = cx;
        ys[i] = cy;
        rs[i] = r;
        eids[i] = eid;
        if (eid) eidToIdx[eid] = i;
        if (isFinite(cx) && isFinite(cy)) {
          if (cx < minX) minX = cx;
          if (cx > maxX) maxX = cx;
          if (cy < minY) minY = cy;
          if (cy > maxY) maxY = cy;
          if (r > maxR) maxR = r;
        }
        var vis = _extractCircleVisual(c, em);
        var sk = vis.fill + "|" + vis.fillAlpha.toFixed(3) + "|" + vis.stroke + "|" + vis.strokeAlpha.toFixed(3) + "|" + vis.strokeWidth.toFixed(2);
        var si = styleMap[sk];
        if (si === undefined) {
          si = styles.length;
          styleMap[sk] = si;
          styles.push(vis);
        }
        styleIdx[i] = si;
      }

      var clipInfo = _findClipBoxForLeaf(svg, leafG, leafMeta);
      var bounds;
      if (clipInfo.hasClip && clipInfo.box) {
        bounds = clipInfo.box.slice();
      } else {
        var pad = Math.max(4, maxR + 2);
        bounds = [
          isFinite(minX) ? minX - pad : 0,
          isFinite(minY) ? minY - pad : 0,
          isFinite(maxX) ? maxX + pad : ((crys && crys.widthPt) || 600),
          isFinite(maxY) ? maxY + pad : ((crys && crys.heightPt) || 400),
        ];
      }

      return {
        kind: "vector_circles",
        leafId: leafId,
        count: n,
        xs: xs,
        ys: ys,
        rs: rs,
        eids: eids,
        eidToIdx: eidToIdx,
        styles: styles,
        styleIdx: styleIdx,
        hasClip: clipInfo.hasClip,
        clipBox: clipInfo.box,
        bounds: bounds,
        grid: buildSpatialGrid(xs, ys, rs, n),
        _baseUrlCache: {},
      };
    }

    /* Build interactive spatial index for R-side pre-rasterized dense leaves (`scene/rasters/*.png` + `rasters_meta`) */
    function _buildRasterLeafModel(crys, rmeta) {
      if (!crys || !rmeta || !rmeta.leaf_id) return null;
      var am = crys.assetMap || {};
      var ir = am.ir || {};
      var panels = ir.panels || [];
      var panel = panels.find(function (p) { return p.panel_id === rmeta.panel_id; }) || panels[0];
      if (!panel || !Array.isArray(panel.bbox_pt) || panel.bbox_pt.length !== 4) return null;
      var xDom = panel.x_domain || panel.x_data_domain;
      var yDom = panel.y_domain || panel.y_data_domain;
      if (!Array.isArray(xDom) || !Array.isArray(yDom) || typeof xDom[0] !== "number" || typeof yDom[0] !== "number") return null;

      var tid = rmeta.table_id || crys.primaryTableId;
      var tbl = tid && crys.tables ? crys.tables[tid] : null;
      if (!tbl || !tbl.rows || !tbl.rows.length) return null;

      var lyr = (ir.layers || []).find(function (l) { return String(l.layer_id) === String(rmeta.layer_id); }) || (ir.layers || [])[0];
      var aes = (lyr && lyr.aes) || {};
      var xCol = (tbl.cols.indexOf("x") >= 0) ? "x" : (aes.x || null);
      var yCol = (tbl.cols.indexOf("y") >= 0) ? "y" : (aes.y || null);
      if (!xCol || !yCol) return null;

      var rawTid = (lyr && lyr.raw_table) || crys.primaryTableId;
      var rawTbl = rawTid && crys.tables ? crys.tables[rawTid] : null;
      var rawById = null;
      if (rawTbl && rawTbl.rows) {
        rawById = {};
        for (var rr = 0; rr < rawTbl.rows.length; rr++) {
          var rObj = rawTbl.rows[rr];
          var ridKey = (rObj._row_id !== undefined && rObj._row_id !== "") ? String(rObj._row_id) : String(rr + 1);
          rawById[ridKey] = rObj;
        }
      }

      var bb = panel.bbox_pt;
      var flipped = Boolean(panel.flipped);
      var xSpan = Math.max(1e-9, xDom[1] - xDom[0]);
      var ySpan = Math.max(1e-9, yDom[1] - yDom[0]);
      var rows = tbl.rows;
      var n = rows.length;
      var xs = new Float32Array(n);
      var ys = new Float32Array(n);
      var rs = new Float32Array(n);
      var styleIdx = new Uint16Array(n);
      var eids = new Array(n);
      var eidToIdx = {};
      var styles = [];
      var styleMap = {};
      var defR = Math.max(0.9, Math.min(3.5, Number(rmeta.default_size || 1.2) * 0.9));
      var defAlpha = isFinite(Number(rmeta.default_alpha)) ? Number(rmeta.default_alpha) : 0.8;
      var validN = 0;

      for (var i = 0; i < n; i++) {
        var row = rows[i];
        var xv = _parseNum(row[xCol], NaN);
        var yv = _parseNum(row[yCol], NaN);
        if (!isFinite(xv) || !isFinite(yv)) continue;
        var fx = (xv - xDom[0]) / xSpan;
        var fy = (yv - yDom[0]) / ySpan;
        var px = flipped ? (bb[0] + fy * (bb[2] - bb[0])) : (bb[0] + fx * (bb[2] - bb[0]));
        var py = flipped ? (bb[3] - fx * (bb[3] - bb[1])) : (bb[3] - fy * (bb[3] - bb[1]));

        var eid = "R_" + rmeta.leaf_id + "_" + (i + 1);
        var rawRow = row;
        if (crys.pointRows && crys.pointRows.has(row)) {
          rawRow = crys.pointRows.get(row);
        } else if (rawById && (row._raw_row_id || row.raw_row_id)) {
          rawRow = rawById[String(row._raw_row_id || row.raw_row_id)] || row;
        } else if (rawById && rawTbl && rawTbl.rows.length === rows.length && rawById[String(i + 1)]) {
          rawRow = rawById[String(i + 1)];
        }
        var col = row.colour || row.fill || "#1d4e89";
        var vis = {
          fill: col,
          fillNorm: _normalizeColorKey(col),
          fillAlpha: defAlpha,
          stroke: col,
          strokeNorm: _normalizeColorKey(col),
          strokeAlpha: defAlpha,
          strokeWidth: 0.5,
        };
        var sk = vis.fill + "|" + vis.fillAlpha.toFixed(2);
        var si = styleMap[sk];
        if (si === undefined) { si = styles.length; styleMap[sk] = si; styles.push(vis); }

        xs[validN] = px;
        ys[validN] = py;
        rs[validN] = defR;
        styleIdx[validN] = si;
        eids[validN] = eid;
        eidToIdx[eid] = validN;

        // Register synthetic elMeta entry so hover/click/inspector/brush work seamlessly!
        if (!crys.elMeta[eid]) {
          var toks = [];
          var pTok = null;
          Object.keys(rawRow || {}).forEach(function (k) {
            if (k === "_row_id" || k === "_raw_row_id") return;
            var sv = String(rawRow[k] || "").trim();
            if (!sv || sv === "NA" || sv.length > (k === "label" ? 512 : 64)) return;
            if (isNaN(Number(sv))) {
              if (!pTok) pTok = sv;
              if (toks.indexOf(sv) < 0) toks.push(sv);
            }
          });
          crys.elMeta[eid] = {
            element_id: eid,
            leaf_id: rmeta.leaf_id,
            tag: "circle",
            semantic_role: "data_mark",
            edit_policy: "geometry_locked",
            text: "",
            bbox: [px - defR, py - defR, px + defR, py + defR],
            center: [px, py],
            fill: col,
            stroke: col,
            row: rawRow,
            tokens: toks,
            specific_tokens: pTok ? [pTok] : [],
            primary_token: rawRow ? pTok || ("Row #" + (i + 1)) : null,
            unresolvedPoint: !rawRow,
            _syntheticRaster: true,
          };
          if (crys.entityToMarks) {
            toks.forEach(function (t) {
              if (!crys.entityToMarks[t]) crys.entityToMarks[t] = [];
              crys.entityToMarks[t].push(eid);
            });
          }
        }
        validN++;
      }

      if (!validN) return null;
      var clipBox = (Array.isArray(rmeta.clip_bbox_pt) && rmeta.clip_bbox_pt.length === 4) ? rmeta.clip_bbox_pt.map(Number) : bb.slice();
      return {
        kind: "raster_prebaked",
        leafId: rmeta.leaf_id,
        rasterPath: rmeta.path || ("scene/rasters/" + rmeta.leaf_id + ".png"),
        count: validN,
        xs: xs.subarray(0, validN),
        ys: ys.subarray(0, validN),
        rs: rs.subarray(0, validN),
        eids: eids.slice(0, validN),
        eidToIdx: eidToIdx,
        styles: styles,
        styleIdx: styleIdx.subarray(0, validN),
        hasClip: true,
        clipBox: clipBox,
        bounds: clipBox,
        grid: buildSpatialGrid(xs, ys, rs, validN),
        _baseUrlCache: {},
      };
    }

    /* Accelerate a mounted live SVG in-place: strip dense `<circle>` DOM leaves into HiDPI `<image>` + spatial index */
    function accelerateSvg(crys, svg, opts) {
      if (!crys || !svg || !svg.querySelectorAll) return null;
      var o = opts || {};
      var threshold = o.threshold !== undefined ? o.threshold : DENSE_POINT_THRESHOLD;
      var viewId = (crys.editDoc && crys.editDoc.activeViewId) || "__original__";
      var cacheKey = viewId;
      if (!crys._denseCache) crys._denseCache = {};

      var leafMetaById = {};
      var leavesArr = (crys.assetMap && crys.assetMap.scene && crys.assetMap.scene.leaves) || [];
      leavesArr.forEach(function (lf) { if (lf && lf.leaf_id) leafMetaById[lf.leaf_id] = lf; });

      var rastersMeta = (crys.assetMap && crys.assetMap.scene && crys.assetMap.scene.rasters_meta) || [];
      var rasterMetaByLeaf = {};
      rastersMeta.forEach(function (rm) { if (rm && rm.leaf_id) rasterMetaByLeaf[rm.leaf_id] = rm; });

      var ns = "http://www.w3.org/2000/svg";
      var cachedModels = crys._denseCache[cacheKey] || null;
      var layers = [];
      var byLeafId = {};
      var byEid = {};
      var baseImages = {};
      var totalPoints = 0;

      // 1. Inspect every <g data-gloss-leaf> in SVG
      var leafGroups = svg.querySelectorAll("g[data-gloss-leaf]");
      for (var gi = 0; gi < leafGroups.length; gi++) {
        var leafG = leafGroups[gi];
        var lid = leafG.getAttribute("data-gloss-leaf") || "";
        if (!lid) continue;

        // 1a. R-side pre-rasterized dense leaf (`data-gloss-raster="true"`)
        if (leafG.getAttribute("data-gloss-raster") === "true" || rasterMetaByLeaf[lid]) {
          var rmeta = rasterMetaByLeaf[lid] || { leaf_id: lid, path: "scene/rasters/" + lid + ".png" };
          var imgEl = leafG.querySelector("image");
          if (imgEl && crys.rasters && crys.rasters[rmeta.path]) {
            var dataHref = "data:image/png;base64," + crys.rasters[rmeta.path];
            imgEl.setAttribute("href", dataHref);
            imgEl.setAttribute("class", "gloss-dense-base");
            imgEl.setAttribute("data-gloss-dense-leaf", lid);
            imgEl.setAttribute("pointer-events", "all");
            imgEl.style.cursor = "pointer";
          }
          var rModel = cachedModels && cachedModels[lid] ? cachedModels[lid] : _buildRasterLeafModel(crys, rmeta);
          if (rModel) {
            if (!cachedModels) cachedModels = {};
            cachedModels[lid] = rModel;
            layers.push(rModel);
            byLeafId[lid] = rModel;
            if (imgEl) baseImages[lid] = imgEl;
            totalPoints += rModel.count;
            for (var rk = 0; rk < rModel.count; rk++) byEid[rModel.eids[rk]] = rModel;
          }
          continue;
        }

        // 1b. Vector dense circle leaf (`>= threshold` direct `<circle data-gloss-el>` children)
        var directCircles = [];
        var ch = leafG.children || leafG.childNodes || [];
        var hasNonCircleData = false;
        for (var ci = 0; ci < ch.length; ci++) {
          var child = ch[ci];
          if (!child || !child.tagName) continue;
          var tLow = String(child.tagName).toLowerCase();
          if (tLow === "circle" && child.getAttribute && child.getAttribute("data-gloss-el")) {
            directCircles.push(child);
          } else if (tLow !== "defs" && tLow !== "title") {
            hasNonCircleData = true;
          }
        }
        if (hasNonCircleData || directCircles.length < threshold) continue;

        var model = (cachedModels && cachedModels[lid] && cachedModels[lid].count === directCircles.length)
          ? cachedModels[lid]
          : _extractLeafModelFromGroup(crys, svg, leafG, lid, directCircles, leafMetaById[lid]);

        if (!cachedModels) cachedModels = {};
        cachedModels[lid] = model;

        var baseUrl = renderLayerBaseDataUrl(model, o);
        if (!baseUrl) continue; // Headless non-canvas fallback keeps SVG intact

        // Replace thousands of <circle> nodes with ONE crisp <image> in exact SVG z-order!
        while (leafG.firstChild) leafG.removeChild(leafG.firstChild);
        var b = model.bounds;
        var img = document.createElementNS(ns, "image");
        img.setAttribute("class", "gloss-dense-base");
        img.setAttribute("data-gloss-dense-leaf", lid);
        img.setAttribute("x", b[0].toFixed(2));
        img.setAttribute("y", b[1].toFixed(2));
        img.setAttribute("width", Math.max(1, b[2] - b[0]).toFixed(2));
        img.setAttribute("height", Math.max(1, b[3] - b[1]).toFixed(2));
        img.setAttribute("preserveAspectRatio", "none");
        img.setAttribute("href", baseUrl);
        img.setAttribute("pointer-events", o.interactive === false ? "none" : "all");
        if (o.interactive !== false) img.style.cursor = "pointer";
        leafG.appendChild(img);

        layers.push(model);
        byLeafId[lid] = model;
        baseImages[lid] = img;
        totalPoints += model.count;
        for (var pk = 0; pk < model.count; pk++) byEid[model.eids[pk]] = model;
      }

      if (cachedModels) crys._denseCache[cacheKey] = cachedModels;
      if (!layers.length) {
        svg.__glossDense = null;
        return null;
      }

      var ctx = {
        viewId: viewId,
        layers: layers,
        byLeafId: byLeafId,
        byEid: byEid,
        baseImages: baseImages,
        totalPoints: totalPoints,
        lastHlSig: "",
        lastHlUrlByLeaf: {},
      };
      svg.__glossDense = ctx;
      svg.setAttribute("data-gloss-dense-accelerated", String(totalPoints));
      return ctx;
    }

    function getCachedLayersForCrystal(crys) {
      if (!crys) return null;
      var viewId = (crys.editDoc && crys.editDoc.activeViewId) || "__original__";
      var cached = crys._denseCache && crys._denseCache[viewId];
      if (cached) {
        var arr = Object.keys(cached).map(function (k) { return cached[k]; });
        if (arr.length) return arr;
      }
      return null;
    }

    function hitTestSvg(svg, ptX, ptY, hitPadPt) {
      var dctx = svg && svg.__glossDense;
      if (!dctx || !dctx.layers || !dctx.layers.length) return null;
      // Search top-to-bottom in z-order (last leaf rendered on top)
      for (var i = dctx.layers.length - 1; i >= 0; i--) {
        var hit = hitTestLayer(dctx.layers[i], ptX, ptY, hitPadPt);
        if (hit) return hit;
      }
      return null;
    }

    function queryBoxSvg(svg, x0, y0, x1, y1) {
      var dctx = svg && svg.__glossDense;
      if (!dctx || !dctx.layers || !dctx.layers.length) return [];
      var out = [];
      for (var i = 0; i < dctx.layers.length; i++) {
        var lyr = dctx.layers[i];
        var idxs = queryBoxLayer(lyr, x0, y0, x1, y1);
        for (var k = 0; k < idxs.length; k++) {
          out.push(lyr.eids[idxs[k]]);
        }
      }
      return out;
    }

    function _hashIndices(arr) {
      var h = 2166136261;
      for (var i = 0; i < arr.length; i++) {
        h ^= (arr[i] + 1);
        h = Math.imul(h, 16777619);
      }
      return (h >>> 0).toString(36);
    }

    function _appendSvgHighlightCircle(ns, parentG, layer, idx, opts) {
      var o = opts || {};
      var cx = layer.xs[idx], cy = layer.ys[idx], r = layer.rs[idx];
      var st = layer.styles[layer.styleIdx[idx]];
      var fillCol = (st && st.fill && st.fill !== "none") ? st.fill : "#1d4e89";
      var boostR = Math.max(r + (o.radiusBoost || 0.75), o.minRadius || 2.1);

      if (o.halo) {
        var halo = document.createElementNS(ns, "circle");
        halo.setAttribute("cx", cx.toFixed(2));
        halo.setAttribute("cy", cy.toFixed(2));
        halo.setAttribute("r", (boostR + 1.8).toFixed(2));
        halo.setAttribute("fill", "none");
        halo.setAttribute("stroke", "#ffffff");
        halo.setAttribute("stroke-width", "1.9");
        halo.setAttribute("opacity", "0.92");
        parentG.appendChild(halo);
      }

      var c = document.createElementNS(ns, "circle");
      c.setAttribute("cx", cx.toFixed(2));
      c.setAttribute("cy", cy.toFixed(2));
      c.setAttribute("r", boostR.toFixed(2));
      c.setAttribute("fill", fillCol);
      c.setAttribute("fill-opacity", o.opacity !== undefined ? String(o.opacity) : "1");
      c.setAttribute("stroke", o.stroke || "#111827");
      c.setAttribute("stroke-width", String(o.strokeWidth || 1.55));
      c.setAttribute("data-gloss-el", layer.eids[idx]);
      c.setAttribute("data-hl-stroked", "1");
      parentG.appendChild(c);
    }

    /* Render O(K) highlights & GPU-composited single-element dimming for dense leaves */
    function renderHighlights(crys, svg, uiG, hCtx) {
      var dctx = svg && svg.__glossDense;
      if (!dctx || !dctx.layers || !dctx.layers.length) return false;
      var ns = "http://www.w3.org/2000/svg";
      var selMarks = (hCtx && hCtx.selMarks) || {};
      var hovMarks = (hCtx && hCtx.hovMarks) || {};
      var cutoffMarks = (hCtx && hCtx.cutoffMarks) || null;
      var cutoffActive = Boolean(hCtx && hCtx.hasCutoffMarks && cutoffMarks);
      var curtainActive = Boolean(hCtx && hCtx.curtainActive);
      var isDistinctHover = Boolean(hCtx && hCtx.isDistinctHoverOverSelection);
      var hasSelFocus = Boolean(hCtx && hCtx.hasSelFocus);
      var hasHovFocus = Boolean(hCtx && hCtx.hasHovFocus);

      for (var li = 0; li < dctx.layers.length; li++) {
        var lyr = dctx.layers[li];
        var baseImg = dctx.baseImages[lyr.leafId];
        var hasCutoff = cutoffActive && (!hCtx.cutoffScope || Object.keys(lyr.eidToIdx).some(function (id) { return hCtx.cutoffScope[id]; }));
        var selIdxs = [];
        var hovIdxs = [];
        var cutIdxs = [];

        var selKeys = Object.keys(selMarks);
        for (var sk = 0; sk < selKeys.length; sk++) {
          var sIdx = lyr.eidToIdx[selKeys[sk]];
          if (sIdx !== undefined) selIdxs.push(sIdx);
        }
        var hovKeys = Object.keys(hovMarks);
        for (var hk = 0; hk < hovKeys.length; hk++) {
          var hIdx = lyr.eidToIdx[hovKeys[hk]];
          if (hIdx !== undefined) hovIdxs.push(hIdx);
        }
        if (!hasSelFocus && !hasHovFocus && hasCutoff) {
          var cKeys = Object.keys(cutoffMarks);
          for (var ck = 0; ck < cKeys.length; ck++) {
            var cIdx = lyr.eidToIdx[cKeys[ck]];
            if (cIdx !== undefined) cutIdxs.push(cIdx);
          }
        }

        // Single-cell casual hover over an unfocused UMAP -> crisp spotlight ring WITHOUT strobing all 3,764 background points!
        var isCasualSingleHover = !hasSelFocus && !hasCutoff && hovIdxs.length === 1 && !hCtx.forceDimOnHover;
        var shouldDimBase = !curtainActive && (
          selIdxs.length > 0 ||
          (hovIdxs.length > 0 && !isCasualSingleHover) ||
          (!hasSelFocus && !hasHovFocus && hasCutoff)
        );

        if (baseImg) {
          if (shouldDimBase) {
            baseImg.style.opacity = isDistinctHover ? "0.15" : (hasCutoff && !hasSelFocus && !hasHovFocus ? "0.16" : "0.18");
          } else {
            baseImg.style.opacity = "";
          }
        }

        // 1. Cutoff-gate active subset (when no selection/hover)
        if (!hasSelFocus && !hasHovFocus && hasCutoff && cutIdxs.length) {
          if (cutIdxs.length <= SVG_HIGHLIGHT_CAP) {
            for (var ci = 0; ci < cutIdxs.length; ci++) {
              _appendSvgHighlightCircle(ns, uiG, lyr, cutIdxs[ci], { stroke: "none", strokeWidth: 0, radiusBoost: 0, minRadius: lyr.rs[cutIdxs[ci]] });
            }
          } else {
            var cutSig = "cut:" + cutIdxs.length + ":" + _hashIndices(cutIdxs);
            var cutUrl = (dctx.lastHlSig === cutSig && dctx.lastHlUrlByLeaf[lyr.leafId])
              ? dctx.lastHlUrlByLeaf[lyr.leafId]
              : renderHighlightSubsetDataUrl(lyr, cutIdxs, { alphaOverride: 0.92 });
            if (cutUrl) {
              dctx.lastHlSig = cutSig;
              dctx.lastHlUrlByLeaf[lyr.leafId] = cutUrl;
              var cImg = document.createElementNS(ns, "image");
              cImg.setAttribute("class", "gloss-dense-hl");
              cImg.setAttribute("x", lyr.bounds[0].toFixed(2));
              cImg.setAttribute("y", lyr.bounds[1].toFixed(2));
              cImg.setAttribute("width", Math.max(1, lyr.bounds[2] - lyr.bounds[0]).toFixed(2));
              cImg.setAttribute("height", Math.max(1, lyr.bounds[3] - lyr.bounds[1]).toFixed(2));
              cImg.setAttribute("preserveAspectRatio", "none");
              cImg.setAttribute("href", cutUrl);
              uiG.appendChild(cImg);
            }
          }
        }

        // 2. Active Selection / Brushed marks
        if (selIdxs.length) {
          if (selIdxs.length <= SVG_HIGHLIGHT_CAP) {
            var showHalo = selIdxs.length <= 6 && !isDistinctHover;
            for (var si = 0; si < selIdxs.length; si++) {
              _appendSvgHighlightCircle(ns, uiG, lyr, selIdxs[si], {
                halo: showHalo,
                stroke: "#111827",
                strokeWidth: isDistinctHover ? 1.15 : (selIdxs.length <= 12 ? 1.6 : 1.1),
                radiusBoost: selIdxs.length <= 12 ? 0.9 : 0.35,
                minRadius: selIdxs.length <= 12 ? 2.4 : 1.4,
                opacity: isDistinctHover ? 0.72 : 1,
              });
            }
          } else {
            var selSig = "sel:" + (isDistinctHover ? "d:" : "s:") + selIdxs.length + ":" + _hashIndices(selIdxs);
            var selUrl = (dctx.lastHlSig === selSig && dctx.lastHlUrlByLeaf[lyr.leafId])
              ? dctx.lastHlUrlByLeaf[lyr.leafId]
              : renderHighlightSubsetDataUrl(lyr, selIdxs, {
                  alphaOverride: isDistinctHover ? 0.72 : 0.95,
                  strokeOverride: "#111827",
                  strokeWidthOverride: 0.55,
                  radiusBoost: 0.2,
                });
            if (selUrl) {
              dctx.lastHlSig = selSig;
              dctx.lastHlUrlByLeaf[lyr.leafId] = selUrl;
              var sImg = document.createElementNS(ns, "image");
              sImg.setAttribute("class", "gloss-dense-hl");
              sImg.setAttribute("x", lyr.bounds[0].toFixed(2));
              sImg.setAttribute("y", lyr.bounds[1].toFixed(2));
              sImg.setAttribute("width", Math.max(1, lyr.bounds[2] - lyr.bounds[0]).toFixed(2));
              sImg.setAttribute("height", Math.max(1, lyr.bounds[3] - lyr.bounds[1]).toFixed(2));
              sImg.setAttribute("preserveAspectRatio", "none");
              sImg.setAttribute("href", selUrl);
              uiG.appendChild(sImg);
            }
          }
        }

        // 3. Hover marks (always crisp on top!)
        if (hovIdxs.length) {
          if (hovIdxs.length <= SVG_HIGHLIGHT_CAP) {
            var hovStroke = (isDistinctHover || (hCtx && hCtx.hovClade)) ? "#0284c7" : "#111827";
            var hovHalo = hovIdxs.length <= 8;
            for (var hi = 0; hi < hovIdxs.length; hi++) {
              _appendSvgHighlightCircle(ns, uiG, lyr, hovIdxs[hi], {
                halo: hovHalo,
                stroke: hovStroke,
                strokeWidth: hovIdxs.length <= 10 ? 1.85 : 1.15,
                radiusBoost: hovIdxs.length <= 10 ? 1.35 : 0.35,
                minRadius: hovIdxs.length <= 10 ? 3.0 : 1.5,
                opacity: 1,
              });
            }
          } else {
            var hovUrl = renderHighlightSubsetDataUrl(lyr, hovIdxs, {
              alphaOverride: 0.96,
              strokeOverride: isDistinctHover ? "#0284c7" : "#111827",
              strokeWidthOverride: 0.65,
              radiusBoost: 0.25,
            });
            if (hovUrl) {
              var hImg = document.createElementNS(ns, "image");
              hImg.setAttribute("class", "gloss-dense-hl");
              hImg.setAttribute("x", lyr.bounds[0].toFixed(2));
              hImg.setAttribute("y", lyr.bounds[1].toFixed(2));
              hImg.setAttribute("width", Math.max(1, lyr.bounds[2] - lyr.bounds[0]).toFixed(2));
              hImg.setAttribute("height", Math.max(1, lyr.bounds[3] - lyr.bounds[1]).toFixed(2));
              hImg.setAttribute("preserveAspectRatio", "none");
              hImg.setAttribute("href", hovUrl);
              uiG.appendChild(hImg);
            }
          }
        }
      }
      return true;
    }

    /* Fast Canvas2D Unentangle small-multiples renderer (replaces 6x full-SVG clones + 20k grayscale filters!) */
    function renderUnentangleFacetCanvas(crys, level, scaleId, widthPx, heightPx) {
      if (!crys || !_canUseCanvas2D()) return null;
      var layers = getCachedLayersForCrystal(crys);
      if (!layers || !layers.length) return null;

      var w = widthPx || 168;
      var h = heightPx || 118;
      var dpr = (typeof window !== "undefined" && isFinite(window.devicePixelRatio)) ? Math.min(2, window.devicePixelRatio) : 1;
      var cv = document.createElement("canvas");
      cv.className = "pov-unentangle-canvas";
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
      cv.style.width = "100%";
      cv.style.height = "auto";
      cv.style.display = "block";
      var ctx = cv.getContext("2d");
      if (!ctx) return null;

      var tokMatch = scaleId + "::" + level.domain;
      var lvColorNorm = _normalizeColorKey(level.color);
      var lvDomStr = String(level.domain || "");

      // Compute shared coordinate viewport across all dense layers so every facet locks identical axes!
      var bx0 = Infinity, by0 = Infinity, bx1 = -Infinity, by1 = -Infinity;
      layers.forEach(function (l) {
        if (l.bounds[0] < bx0) bx0 = l.bounds[0];
        if (l.bounds[1] < by0) by0 = l.bounds[1];
        if (l.bounds[2] > bx1) bx1 = l.bounds[2];
        if (l.bounds[3] > by1) by1 = l.bounds[3];
      });
      if (!isFinite(bx0)) return null;

      var pad = 6;
      var spanX = Math.max(1, bx1 - bx0);
      var spanY = Math.max(1, by1 - by0);
      var sc = Math.min((w - pad * 2) / spanX, (h - pad * 2) / spanY);
      var offX = (w - spanX * sc) * 0.5;
      var offY = (h - spanY * sc) * 0.5;

      ctx.save();
      ctx.scale(dpr, dpr);
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, w, h);

      // Subtle locked coordinate frame
      ctx.strokeStyle = "#e2e8f0";
      ctx.lineWidth = 1;
      ctx.strokeRect(offX + 0.5, offY + 0.5, spanX * sc - 1, spanY * sc - 1);

      var TWO_PI = Math.PI * 2;
      layers.forEach(function (lyr) {
        var xs = lyr.xs, ys = lyr.ys, rs = lyr.rs, eids = lyr.eids, styles = lyr.styles, sIdx = lyr.styleIdx;
        var fgIdx = [];
        var bgIdx = [];

        for (var i = 0; i < lyr.count; i++) {
          var eid = eids[i];
          var em = crys.elMeta && crys.elMeta[eid];
          var belongs = false;
          if (em) {
            if (em.color_token === tokMatch || em.fill_token === tokMatch) belongs = true;
            else if (em.tokens && em.tokens.indexOf(lvDomStr) >= 0) belongs = true;
          }
          if (!belongs && lvColorNorm && lvColorNorm !== "none") {
            var st = styles[sIdx[i]];
            if (st && (st.fillNorm === lvColorNorm || st.strokeNorm === lvColorNorm)) belongs = true;
          }
          if (belongs) fgIdx.push(i);
          else bgIdx.push(i);
        }

        // Pass 1: neutral desaturated denominator context
        ctx.fillStyle = "#cbd5e1";
        ctx.globalAlpha = 0.34;
        ctx.beginPath();
        for (var b = 0; b < bgIdx.length; b++) {
          var bi = bgIdx[b];
          var px = offX + (xs[bi] - bx0) * sc;
          var py = offY + (ys[bi] - by0) * sc;
          var pr = Math.max(0.85, Math.min(2.2, rs[bi] * sc * 0.95));
          ctx.moveTo(px + pr, py);
          ctx.arc(px, py, pr, 0, TWO_PI);
        }
        ctx.fill();

        // Pass 2: vivid focal group points on top
        ctx.fillStyle = level.color || "#1d4e89";
        ctx.globalAlpha = 0.92;
        ctx.beginPath();
        for (var f = 0; f < fgIdx.length; f++) {
          var fi = fgIdx[f];
          var fx = offX + (xs[fi] - bx0) * sc;
          var fy = offY + (ys[fi] - by0) * sc;
          var fr = Math.max(1.15, Math.min(2.8, rs[fi] * sc * 1.18));
          ctx.moveTo(fx + fr, fy);
          ctx.arc(fx, fy, fr, 0, TWO_PI);
        }
        ctx.fill();
      });
      ctx.restore();
      return cv;
    }

    return {
      DENSE_POINT_THRESHOLD: DENSE_POINT_THRESHOLD,
      GRID_DIM: GRID_DIM,
      SVG_HIGHLIGHT_CAP: SVG_HIGHLIGHT_CAP,
      buildSpatialGrid: buildSpatialGrid,
      hitTestLayer: hitTestLayer,
      queryBoxLayer: queryBoxLayer,
      accelerateSvg: accelerateSvg,
      getCachedLayersForCrystal: getCachedLayersForCrystal,
      hitTestSvg: hitTestSvg,
      queryBoxSvg: queryBoxSvg,
      renderHighlights: renderHighlights,
      renderUnentangleFacetCanvas: renderUnentangleFacetCanvas,
      _normalizeColorKey: _normalizeColorKey,
      _parseInlineStyle: _parseInlineStyle,
    };
  })();
