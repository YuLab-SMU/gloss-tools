  /* ===== PURE COMPOSABLE LAYOUT TREE & TOPOLOGICAL DAG GRAPH ENGINE =====
   * DOM-free, zero-dependency layout algebra & graph topology kernel inspired by Rho
   * (`shell-layout.ts` + `layers-layout.ts`). Every operation is deterministic and pure.
   */

  var GLOSS_VIEW_TYPES = [
    "figure",
    "graph",
    "table",
    "inspector",
    "diff",
    "epistemic",
    "comments",
    "source",
    "legend",
    "story",
    "artifact",
  ];

  var GLOSS_VIEW_ALIASES = {
    fig: "figure",
    figure: "figure",
    graph: "graph",
    table: "table",
    inspector: "inspector",
    diff: "diff",
    inspect: "inspector",
    epistemic: "epistemic",
    trust: "epistemic",
    comments: "comments",
    comment: "comments",
    source: "source",
    code: "source",
    legend: "legend",
    story: "story",
    artifact: "artifact",
  };

  var GLOSS_BARE_VIEW_KEYWORDS = {
    graph: "graph",
    table: "table",
    inspector: "inspector",
    diff: "diff",
    inspect: "inspector",
    epistemic: "epistemic",
    trust: "epistemic",
    comments: "comments",
    source: "source",
    legend: "legend",
    story: "story",
  };

  var GLOSS_LAYOUT_MIN_WEIGHT = 0.14;

  function _glClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function _glNormWeights(weights, n) {
    var arr = [];
    var sum = 0;
    for (var i = 0; i < n; i++) {
      var w = (Array.isArray(weights) && isFinite(Number(weights[i])) && Number(weights[i]) > 0)
        ? Number(weights[i])
        : 1;
      arr.push(w);
      sum += w;
    }
    if (sum <= 0) sum = n || 1;
    return arr.map(function (w) { return Number((w / sum).toFixed(4)); });
  }

  /* -------------------------------------------------------------------------
   * 1. COMPOSABLE LAYOUT ALGEBRA PARSER (Client mirror of Python living_grammar)
   *    Supports:
   *      `|` horizontal split, `/` vertical split, `( ... )` grouping,
   *      `[a, *b, c]` tab group (`*` marks active tab), `@0.65` split weight,
   *      typed view addresses (`figure:sp4`, `table:sp4.raw`, `graph`,
   *      `inspector`, `epistemic`, `comments`, `source:sp4`, `legend`, `story`,
   *      `artifact:id`), and bare figure IDs (`figA | figB`).
   * ------------------------------------------------------------------------- */
  function parseViewLayoutAlgebra(expr) {
    var raw = String(expr || "").trim();
    if (!raw) return { ok: false, error: "Empty layout expression.", figures: [], views: [], hasComposableViews: false };

    if (!/\bdiff\b/.test(raw) && typeof GlossWasmCore !== "undefined" && GlossWasmCore && GlossWasmCore.isReady && GlossWasmCore.isReady()) {
      try {
        var wr = GlossWasmCore.parseLayoutAlgebra(raw);
        if (wr && typeof wr.ok === "boolean") {
          return {
            ok: wr.ok,
            error: wr.error,
            ast: wr.ast,
            tree: wr.ast,
            figures: wr.figures || [],
            views: wr.views || [],
            hasComposableViews: Boolean(wr.has_composable_views),
          };
        }
      } catch (e) {}
    }

    var tokenRe = /\s*(\(|\)|\[|\]|,|\||\/|\*|@[0-9]+(?:\.[0-9]+)?|[A-Za-z0-9_.:-]+)/y;
    var tokens = [];
    var pos = 0;
    while (pos < raw.length) {
      tokenRe.lastIndex = pos;
      var m = tokenRe.exec(raw);
      if (!m) {
        return {
          ok: false,
          error: "Unexpected token near " + raw.slice(pos, pos + 16),
          figures: [],
          views: [],
          hasComposableViews: false,
        };
      }
      tokens.push(m[1]);
      pos = tokenRe.lastIndex;
    }

    var idx = 0;
    var figs = [];
    var views = [];
    var hasComposable = false;

    function peek() { return idx < tokens.length ? tokens[idx] : null; }
    function consume(expected) {
      var t = peek();
      if (t === null) throw new Error("Unexpected end of layout expression.");
      if (expected && t !== expected) throw new Error("Expected '" + expected + "', got '" + t + "'.");
      idx++;
      return t;
    }
    function maybeWeight() {
      var t = peek();
      if (t && t.charAt(0) === "@") {
        consume();
        var v = parseFloat(t.slice(1));
        if (!isFinite(v) || v <= 0) throw new Error("Invalid split weight " + t);
        return v;
      }
      return null;
    }
    function attachWeights(op, items) {
      var node = { op: op, children: items };
      if (items.some(function (ch) { return ch && ch.weight !== undefined; })) {
        node.weights = _glNormWeights(items.map(function (ch) { return ch.weight !== undefined ? ch.weight : 1; }), items.length);
      }
      return node;
    }
    function parseCol() {
      var items = [parseRow()];
      while (peek() === "/") { consume("/"); items.push(parseRow()); }
      return items.length === 1 ? items[0] : attachWeights("col", items);
    }
    function parseRow() {
      var items = [parseWeightedAtom()];
      while (peek() === "|") { consume("|"); items.push(parseWeightedAtom()); }
      return items.length === 1 ? items[0] : attachWeights("row", items);
    }
    function parseWeightedAtom() {
      var node = parseAtom();
      var w = maybeWeight();
      if (w !== null) node = Object.assign({}, node, { weight: w });
      return node;
    }
    function parseViewToken(tok) {
      if (tok.indexOf(":") >= 0) {
        var colon = tok.indexOf(":");
        var rawKind = tok.slice(0, colon).trim().toLowerCase();
        var target = tok.slice(colon + 1).trim();
        var comp = GLOSS_VIEW_ALIASES[rawKind];
        if (!comp) throw new Error("Unknown view element type '" + rawKind + "'.");
        hasComposable = true;
        var props = {};
        var ref = { component: comp };
        if (comp === "artifact") {
          if (!target) throw new Error("artifact:<id> requires an artifact id.");
          props.artifactId = target;
          ref.artifactId = target;
        } else if (comp === "table") {
          if (target) {
            var dot = target.indexOf(".");
            if (dot >= 0) {
              var fp = target.slice(0, dot), tp = target.slice(dot + 1);
              if (fp) { props.figureId = fp; ref.figure = fp; if (figs.indexOf(fp) < 0) figs.push(fp); }
              if (tp) { props.tableId = tp; ref.table = tp; }
            } else {
              props.figureId = target; ref.figure = target;
              if (figs.indexOf(target) < 0) figs.push(target);
            }
          }
        } else if (comp === "figure") {
          if (target) {
            props.figureId = target; ref.figure = target;
            if (figs.indexOf(target) < 0) figs.push(target);
          }
        } else if (comp === "inspector" || comp === "epistemic" || comp === "comments" || comp === "source") {
          if (target && target !== "active") {
            props.figureId = target; ref.figure = target;
            if (figs.indexOf(target) < 0) figs.push(target);
          }
        } else if (target) {
          props.target = target;
        }
        views.push(ref);
        var out = { op: "view", component: comp, props: props };
        if (props.figureId) out.figure = props.figureId;
        if (props.tableId) out.table = props.tableId;
        if (props.artifactId) out.artifact_id = props.artifactId;
        return out;
      }
      var low = tok.toLowerCase();
      if (GLOSS_BARE_VIEW_KEYWORDS[low]) {
        hasComposable = true;
        var c2 = GLOSS_BARE_VIEW_KEYWORDS[low];
        views.push({ component: c2 });
        return { op: "view", component: c2, props: {} };
      }
      if (figs.indexOf(tok) < 0) figs.push(tok);
      views.push({ component: "figure", figure: tok });
      return { op: "leaf", figure: tok };
    }
    function parseAtom() {
      var t = peek();
      if (t === "(") {
        consume("(");
        var inner = parseCol();
        consume(")");
        return inner;
      }
      if (t === "[") {
        consume("[");
        hasComposable = true;
        var items = [];
        var activeIdx = 0;
        while (true) {
          var isAct = false;
          if (peek() === "*") { consume("*"); isAct = true; }
          var nt = peek();
          if (nt === null || nt === "]" || nt === "," || nt === "(" || nt === ")" || nt === "[" || nt === "|" || nt === "/" || nt.charAt(0) === "@") {
            throw new Error("Expected view element inside tab group, got '" + nt + "'.");
          }
          var vNode = parseViewToken(consume());
          if (isAct) activeIdx = items.length;
          items.push(vNode);
          if (peek() === ",") { consume(","); continue; }
          break;
        }
        consume("]");
        if (!items.length) throw new Error("Tab group [] cannot be empty.");
        return { op: "tabs", children: items, active: activeIdx };
      }
      if (t === null || t === ")" || t === "]" || t === "," || t === "|" || t === "/" || t === "*" || t.charAt(0) === "@") {
        throw new Error("Unexpected operator '" + t + "' in layout expression.");
      }
      return parseViewToken(consume());
    }

    try {
      var ast = parseCol();
      if (idx !== tokens.length) throw new Error("Trailing token '" + tokens[idx] + "'.");
      return { ok: true, ast: ast, figures: figs, views: views, hasComposableViews: hasComposable };
    } catch (err) {
      return { ok: false, error: err && err.message ? err.message : String(err), figures: [], views: [], hasComposableViews: false };
    }
  }

  /* -------------------------------------------------------------------------
   * 2. PURE WORKSPACE LAYOUT TREE ENGINE (Rho `shell-layout.ts` model)
   *    Region = Split { kind: "split", id, axis, weights, children }
   *           | Tabs  { kind: "tabs", id, views: viewId[], active: viewId }
   * ------------------------------------------------------------------------- */
  function _glTidyRegion(region) {
    if (!region) return null;
    if (region.kind === "tabs") {
      var vs = (region.views || []).filter(Boolean);
      if (!vs.length) return null;
      var act = vs.indexOf(region.active) >= 0 ? region.active : vs[0];
      return { kind: "tabs", id: region.id, views: vs, active: act };
    }
    if (region.kind === "split") {
      var rawCh = region.children || [];
      var rawW = _glNormWeights(region.weights, rawCh.length);
      var outCh = [];
      var outW = [];
      for (var i = 0; i < rawCh.length; i++) {
        var tidied = _glTidyRegion(rawCh[i]);
        if (!tidied) continue;
        if (tidied.kind === "split" && tidied.axis === region.axis) {
          var subW = _glNormWeights(tidied.weights, tidied.children.length);
          for (var j = 0; j < tidied.children.length; j++) {
            outCh.push(tidied.children[j]);
            outW.push(rawW[i] * subW[j]);
          }
        } else {
          outCh.push(tidied);
          outW.push(rawW[i]);
        }
      }
      if (!outCh.length) return null;
      if (outCh.length === 1) return outCh[0];
      return {
        kind: "split",
        id: region.id,
        axis: region.axis === "vertical" ? "vertical" : "horizontal",
        weights: _glNormWeights(outW, outCh.length),
        children: outCh,
      };
    }
    return null;
  }

  function _glListGroups(region, out) {
    out = out || [];
    if (!region) return out;
    if (region.kind === "tabs") {
      out.push(region);
      return out;
    }
    if (region.kind === "split") {
      (region.children || []).forEach(function (ch) { _glListGroups(ch, out); });
    }
    return out;
  }

  function _glFindGroupOfView(region, viewId) {
    if (!region) return null;
    if (region.kind === "tabs") return region.views.indexOf(viewId) >= 0 ? region : null;
    if (region.kind === "split") {
      for (var i = 0; i < region.children.length; i++) {
        var hit = _glFindGroupOfView(region.children[i], viewId);
        if (hit) return hit;
      }
    }
    return null;
  }

  function _glFindRegionById(region, id) {
    if (!region) return null;
    if (region.id === id) return region;
    if (region.kind === "split") {
      for (var i = 0; i < region.children.length; i++) {
        var hit = _glFindRegionById(region.children[i], id);
        if (hit) return hit;
      }
    }
    return null;
  }

  function _glMapRegion(region, fn) {
    if (!region) return null;
    var mapped = fn(region);
    if (mapped !== region) return mapped;
    if (region.kind === "split") {
      var changed = false;
      var nextCh = region.children.map(function (ch) {
        var n = _glMapRegion(ch, fn);
        if (n !== ch) changed = true;
        return n;
      });
      return changed ? Object.assign({}, region, { children: nextCh }) : region;
    }
    return region;
  }

  function _glPruneUnusedViews(layout) {
    var groups = _glListGroups(layout.root, []);
    var alive = {};
    groups.forEach(function (g) { g.views.forEach(function (vid) { alive[vid] = true; }); });
    var nextViews = {};
    Object.keys(layout.views || {}).forEach(function (vid) {
      if (alive[vid]) nextViews[vid] = layout.views[vid];
    });
    var maxId = layout.maximizedGroupId;
    if (maxId && !_glFindRegionById(layout.root, maxId)) maxId = null;
    return {
      root: layout.root,
      views: nextViews,
      maximizedGroupId: maxId,
      _seq: layout._seq || 1,
    };
  }

  function _glNextId(layout, prefix) {
    var seq = (layout._seq || 1) + 1;
    layout._seq = seq;
    return prefix + "_" + seq;
  }

  function _glNormalizeViewSpec(spec, fallbackFigId) {
    var rawType = String((spec && (spec.type || spec.component)) || "figure").toLowerCase();
    var type = GLOSS_VIEW_ALIASES[rawType] || "figure";
    var props = Object.assign({}, (spec && spec.props) || {});
    if (spec && spec.figure && !props.figureId) props.figureId = spec.figure;
    if (spec && spec.figureId && !props.figureId) props.figureId = spec.figureId;
    if (spec && spec.table && !props.tableId) props.tableId = spec.table;
    if (spec && spec.tableId && !props.tableId) props.tableId = spec.tableId;
    if (spec && spec.artifact_id && !props.artifactId) props.artifactId = spec.artifact_id;
    if (spec && spec.artifactId && !props.artifactId) props.artifactId = spec.artifactId;
    if (type === "figure" && !props.figureId && fallbackFigId) props.figureId = fallbackFigId;
    return {
      type: type,
      title: spec && spec.title ? String(spec.title) : null,
      props: props,
    };
  }

  function compileAlgebraToWorkspace(exprOrAst, opts) {
    opts = opts || {};
    var fallbackFigId = opts.primaryFigureId || (opts.figureOrder && opts.figureOrder[0]) || "";
    var ast = null;
    if (exprOrAst && typeof exprOrAst === "object" && exprOrAst.op) {
      ast = exprOrAst;
    } else {
      var parsed = parseViewLayoutAlgebra(String(exprOrAst || ""));
      if (!parsed.ok) return null;
      ast = parsed.ast;
    }

    var layout = { root: null, views: {}, maximizedGroupId: null, _seq: 0 };

    function registerViewNode(vAst) {
      var norm = _glNormalizeViewSpec(
        vAst.op === "leaf" ? { type: "figure", figureId: vAst.figure } : vAst,
        fallbackFigId
      );
      var vid = _glNextId(layout, "v");
      layout.views[vid] = { id: vid, type: norm.type, title: norm.title, props: norm.props };
      return vid;
    }

    function build(node) {
      if (!node) return null;
      if (node.op === "row" || node.op === "col") {
        var ch = (node.children || []).map(build).filter(Boolean);
        if (!ch.length) return null;
        if (ch.length === 1) return ch[0];
        var rawW = node.weights || (node.children || []).map(function (c) { return c.weight !== undefined ? c.weight : 1; });
        return {
          kind: "split",
          id: _glNextId(layout, "sp"),
          axis: node.op === "col" ? "vertical" : "horizontal",
          weights: _glNormWeights(rawW, ch.length),
          children: ch,
        };
      }
      if (node.op === "tabs") {
        var vids = (node.children || []).map(registerViewNode);
        var actIdx = Number(node.active || 0);
        if (actIdx < 0 || actIdx >= vids.length) actIdx = 0;
        return { kind: "tabs", id: _glNextId(layout, "gp"), views: vids, active: vids[actIdx] };
      }
      var vid = registerViewNode(node);
      return { kind: "tabs", id: _glNextId(layout, "gp"), views: [vid], active: vid };
    }

    layout.root = _glTidyRegion(build(ast));
    return layout.root ? _glPruneUnusedViews(layout) : null;
  }

  function serializeViewToToken(v) {
    if (!v) return "inspector";
    var p = v.props || {};
    if (v.type === "figure") return p.figureId ? ("figure:" + p.figureId) : "figure";
    if (v.type === "table") {
      if (p.figureId && p.tableId) return "table:" + p.figureId + "." + p.tableId;
      if (p.figureId) return "table:" + p.figureId;
      return "table";
    }
    if (v.type === "artifact") return "artifact:" + (p.artifactId || "widget");
    if ((v.type === "source" || v.type === "epistemic" || v.type === "comments" || v.type === "inspector") && p.figureId) {
      return v.type + ":" + p.figureId;
    }
    return v.type;
  }

  function serializeWorkspaceToAlgebra(layout) {
    if (!layout || !layout.root) return "";
    function fmtWeight(w, n) {
      var eq = 1 / Math.max(1, n);
      if (Math.abs(w - eq) < 0.025) return "";
      return "@" + Number(w).toFixed(2);
    }
    function walk(node, parentAxis) {
      if (!node) return "";
      if (node.kind === "tabs") {
        if (node.views.length === 1) return serializeViewToToken(layout.views[node.views[0]]);
        return "[" + node.views.map(function (vid, i) {
          var prefix = (vid === node.active && i > 0) ? "*" : "";
          return prefix + serializeViewToToken(layout.views[vid]);
        }).join(", ") + "]";
      }
      if (node.kind === "split") {
        var sep = node.axis === "vertical" ? " / " : " | ";
        var ws = _glNormWeights(node.weights, node.children.length);
        var parts = node.children.map(function (ch, i) {
          var s = walk(ch);
          var wStr = fmtWeight(ws[i], node.children.length);
          if (ch.kind === "split" && (ch.axis !== node.axis || wStr)) {
            s = "(" + s + ")";
          }
          return s + wStr;
        });
        return parts.join(sep);
      }
      return "";
    }
    return walk(layout.root);
  }

  function addViewToGroup(layout, groupId, viewSpec, beforeViewId, opts) {
    opts = opts || {};
    var next = _glClone(layout);
    var norm = _glNormalizeViewSpec(viewSpec, opts.primaryFigureId || "");
    var vid = _glNextId(next, "v");
    next.views[vid] = { id: vid, type: norm.type, title: norm.title, props: norm.props };
    var placed = false;
    next.root = _glMapRegion(next.root, function (r) {
      if (r.kind !== "tabs" || r.id !== groupId) return r;
      placed = true;
      var vs = r.views.slice();
      var at = beforeViewId ? vs.indexOf(beforeViewId) : -1;
      if (at >= 0) vs.splice(at, 0, vid);
      else vs.push(vid);
      return { kind: "tabs", id: r.id, views: vs, active: vid };
    });
    if (!placed) {
      var groups = _glListGroups(next.root, []);
      if (groups.length) return addViewToGroup(layout, groups[0].id, viewSpec, null, opts);
      next.root = { kind: "tabs", id: _glNextId(next, "gp"), views: [vid], active: vid };
    }
    next.root = _glTidyRegion(next.root);
    return { layout: _glPruneUnusedViews(next), viewId: vid };
  }

  function splitGroupWithView(layout, targetGroupId, side, viewSpec, ratio, opts) {
    opts = opts || {};
    var next = _glClone(layout);
    var norm = _glNormalizeViewSpec(viewSpec, opts.primaryFigureId || "");
    var vid = _glNextId(next, "v");
    var newGid = _glNextId(next, "gp");
    next.views[vid] = { id: vid, type: norm.type, title: norm.title, props: norm.props };
    var newGroup = { kind: "tabs", id: newGid, views: [vid], active: vid };
    var axis = (side === "top" || side === "bottom") ? "vertical" : "horizontal";
    var before = (side === "left" || side === "top");
    var newW = (isFinite(Number(ratio)) && Number(ratio) >= GLOSS_LAYOUT_MIN_WEIGHT && Number(ratio) <= 1 - GLOSS_LAYOUT_MIN_WEIGHT)
      ? Number(ratio)
      : 0.44;
    var oldW = Number((1 - newW).toFixed(4));

    var didSplit = false;
    next.root = _glMapRegion(next.root, function (r) {
      if (r.kind !== "tabs" || r.id !== targetGroupId) return r;
      didSplit = true;
      return {
        kind: "split",
        id: _glNextId(next, "sp"),
        axis: axis,
        weights: before ? [newW, oldW] : [oldW, newW],
        children: before ? [newGroup, r] : [r, newGroup],
      };
    });
    if (!didSplit) {
      next.root = {
        kind: "split",
        id: _glNextId(next, "sp"),
        axis: axis,
        weights: before ? [newW, oldW] : [oldW, newW],
        children: before ? [newGroup, next.root] : [next.root, newGroup],
      };
    }
    next.maximizedGroupId = null;
    next.root = _glTidyRegion(next.root);
    return { layout: _glPruneUnusedViews(next), viewId: vid, groupId: newGid };
  }

  function closeViewInLayout(layout, viewId) {
    var groups = _glListGroups(layout.root, []);
    var totalViews = 0;
    groups.forEach(function (g) { totalViews += g.views.length; });
    if (totalViews <= 1) return { layout: layout, closed: null };

    var srcGroup = _glFindGroupOfView(layout.root, viewId);
    if (!srcGroup) return { layout: layout, closed: null };
    var prevSnapshot = _glClone(layout);
    var closedView = _glClone(layout.views[viewId]);
    var closedIdx = srcGroup.views.indexOf(viewId);

    var next = _glClone(layout);
    next.root = _glMapRegion(next.root, function (r) {
      if (r.kind !== "tabs" || r.id !== srcGroup.id) return r;
      var vs = r.views.filter(function (v) { return v !== viewId; });
      if (!vs.length) return null;
      var act = r.active === viewId ? vs[Math.min(closedIdx, vs.length - 1)] : r.active;
      return { kind: "tabs", id: r.id, views: vs, active: act };
    });
    next.root = _glTidyRegion(next.root);
    return {
      layout: _glPruneUnusedViews(next),
      closed: { view: closedView, groupId: srcGroup.id, index: closedIdx, prevLayout: prevSnapshot },
    };
  }

  function moveViewInLayout(layout, viewId, target) {
    if (!layout || !layout.root || !target || !layout.views[viewId]) return layout;
    var srcGroup = _glFindGroupOfView(layout.root, viewId);
    if (!srcGroup) return layout;

    // No-op when dragging a lone tab onto its own group (center or split)
    if (target.group && target.group === srcGroup.id && srcGroup.views.length === 1 && target.zone !== "tab") {
      return layout;
    }

    // Reorder inside the SAME group
    if (target.group === srcGroup.id && target.zone === "tab") {
      if (target.before === viewId) return layout;
      var sameNext = _glClone(layout);
      sameNext.root = _glMapRegion(sameNext.root, function (r) {
        if (r.kind !== "tabs" || r.id !== srcGroup.id) return r;
        var vs = r.views.filter(function (v) { return v !== viewId; });
        var at = target.before ? vs.indexOf(target.before) : -1;
        if (at >= 0) vs.splice(at, 0, viewId);
        else vs.push(viewId);
        return { kind: "tabs", id: r.id, views: vs, active: viewId };
      });
      return sameNext;
    }

    var next = _glClone(layout);
    // Remove viewId from source group (preserving view definition in next.views)
    next.root = _glMapRegion(next.root, function (r) {
      if (r.kind !== "tabs" || r.id !== srcGroup.id) return r;
      var idxOld = r.views.indexOf(viewId);
      var vs = r.views.filter(function (v) { return v !== viewId; });
      if (!vs.length) return null;
      var act = r.active === viewId ? vs[Math.min(idxOld, vs.length - 1)] : r.active;
      return { kind: "tabs", id: r.id, views: vs, active: act };
    });
    next.root = _glTidyRegion(next.root);
    if (!next.root) return layout;

    // Outer page edge drop -> wrap root in outer split
    if (target.edge) {
      var eSide = target.edge;
      var eAxis = (eSide === "top" || eSide === "bottom") ? "vertical" : "horizontal";
      var eBefore = (eSide === "left" || eSide === "top");
      var eGroup = { kind: "tabs", id: _glNextId(next, "gp"), views: [viewId], active: viewId };
      next.root = _glTidyRegion({
        kind: "split",
        id: _glNextId(next, "sp"),
        axis: eAxis,
        weights: eBefore ? [0.34, 0.66] : [0.66, 0.34],
        children: eBefore ? [eGroup, next.root] : [next.root, eGroup],
      });
      next.maximizedGroupId = null;
      return _glPruneUnusedViews(next);
    }

    // Target group drop
    var tgId = target.group;
    var zone = target.zone || "center";
    if (zone === "tab" || zone === "center") {
      next.root = _glMapRegion(next.root, function (r) {
        if (r.kind !== "tabs" || r.id !== tgId) return r;
        var vs = r.views.filter(function (v) { return v !== viewId; });
        var at = (zone === "tab" && target.before) ? vs.indexOf(target.before) : -1;
        if (at >= 0) vs.splice(at, 0, viewId);
        else vs.push(viewId);
        return { kind: "tabs", id: r.id, views: vs, active: viewId };
      });
    } else if (zone === "left" || zone === "right" || zone === "top" || zone === "bottom") {
      var sAxis = (zone === "top" || zone === "bottom") ? "vertical" : "horizontal";
      var sBefore = (zone === "left" || zone === "top");
      var nGrp = { kind: "tabs", id: _glNextId(next, "gp"), views: [viewId], active: viewId };
      next.root = _glMapRegion(next.root, function (r) {
        if (r.kind !== "tabs" || r.id !== tgId) return r;
        return {
          kind: "split",
          id: _glNextId(next, "sp"),
          axis: sAxis,
          weights: [0.5, 0.5],
          children: sBefore ? [nGrp, r] : [r, nGrp],
        };
      });
      next.maximizedGroupId = null;
    }

    next.root = _glTidyRegion(next.root);
    return _glPruneUnusedViews(next);
  }

  function resizeSplitInLayout(layout, splitId, dividerIndex, deltaWeight) {
    if (!layout || !layout.root || !isFinite(deltaWeight)) return layout;
    var next = _glClone(layout);
    next.root = _glMapRegion(next.root, function (r) {
      if (r.kind !== "split" || r.id !== splitId) return r;
      var ws = _glNormWeights(r.weights, r.children.length);
      if (dividerIndex < 0 || dividerIndex >= ws.length - 1) return r;
      var a = ws[dividerIndex];
      var b = ws[dividerIndex + 1];
      var pair = a + b;
      var minW = Math.min(GLOSS_LAYOUT_MIN_WEIGHT, pair * 0.45);
      var na = Math.max(minW, Math.min(pair - minW, a + deltaWeight));
      var nb = pair - na;
      ws[dividerIndex] = Number(na.toFixed(4));
      ws[dividerIndex + 1] = Number(nb.toFixed(4));
      return Object.assign({}, r, { weights: ws });
    });
    return next;
  }

  function selectTabInLayout(layout, groupId, viewId) {
    if (!layout || !layout.root) return layout;
    var next = _glClone(layout);
    next.root = _glMapRegion(next.root, function (r) {
      if (r.kind !== "tabs" || r.id !== groupId) return r;
      if (r.views.indexOf(viewId) < 0) return r;
      return Object.assign({}, r, { active: viewId });
    });
    return next;
  }

  function toggleMaximizeGroup(layout, groupId) {
    if (!layout || !layout.root) return layout;
    var next = _glClone(layout);
    next.maximizedGroupId = (next.maximizedGroupId === groupId) ? null : groupId;
    return next;
  }

  function setViewPropsInLayout(layout, viewId, patch) {
    if (!layout || !layout.views || !layout.views[viewId]) return layout;
    var next = _glClone(layout);
    next.views[viewId].props = Object.assign({}, next.views[viewId].props || {}, patch || {});
    return next;
  }

  function buildWorkspacePreset(presetId, ctx) {
    ctx = ctx || {};
    var figOrder = (ctx.figureOrder || []).slice();
    var activeFig = ctx.activeFigId || figOrder[0] || "";
    var secondFig = figOrder.find(function (f) { return f !== activeFig; }) || activeFig;
    var hasMulti = figOrder.length >= 2;
    var hasEpistemic = Boolean(ctx.hasEpistemic);
    var expr = "";

    if (presetId === "compare" && hasMulti) {
      expr = "(figure:" + activeFig + " | figure:" + secondFig + ")@0.70 / [inspector, table:" + activeFig + (hasMulti ? ", graph" : "") + "]@0.30";
    } else if (presetId === "graph-studio" && hasMulti) {
      expr = "graph@0.54 | [figure:" + activeFig + ", inspector, table:" + activeFig + (hasEpistemic ? ", epistemic" : "") + "]@0.46";
    } else if (presetId === "plate-studio" && hasMulti) {
      var picked = figOrder.slice(0, 4);
      var platePart = picked.length === 2
        ? "(figure:" + picked[0] + " | figure:" + picked[1] + ")"
        : picked.length === 3
          ? "((figure:" + picked[0] + " | figure:" + picked[1] + ") / figure:" + picked[2] + ")"
          : "((figure:" + picked[0] + " | figure:" + picked[1] + ") / (figure:" + picked[2] + " | figure:" + picked[3] + "))";
      expr = platePart + "@0.72 | [legend, epistemic, comments]@0.28";
    } else if (presetId === "story-studio") {
      expr = "story@0.32 | figure:" + activeFig + "@0.68";
    } else if (presetId === "table-split") {
      expr = "figure:" + activeFig + "@0.56 / [table:" + activeFig + ", inspector, source:" + activeFig + "]@0.44";
    } else if (presetId === "workbench") {
      var wbTabs = ["inspector", "table:" + activeFig, "comments"];
      if (hasEpistemic) wbTabs.push("epistemic");
      if (hasMulti) wbTabs.push("graph");
      wbTabs.push("source:" + activeFig);
      expr = "figure:" + activeFig + "@0.66 | [" + wbTabs.join(", ") + "]@0.34";
    } else {
      // Adaptive capability-driven default (prefers embedded workspace_layout if present)
      if (ctx.specWorkspaceLayout) {
        var fromSpec = compileAlgebraToWorkspace(ctx.specWorkspaceLayout, { primaryFigureId: activeFig, figureOrder: figOrder });
        if (fromSpec) return fromSpec;
      }
      var rightTabs = ["inspector", "table:" + activeFig];
      if (hasEpistemic) rightTabs.push("epistemic");
      if (hasMulti) rightTabs.push("graph");
      rightTabs.push("comments");
      rightTabs.push("source:" + activeFig);
      expr = "figure:" + activeFig + "@0.65 | [" + rightTabs.join(", ") + "]@0.35";
    }

    return compileAlgebraToWorkspace(expr, { primaryFigureId: activeFig, figureOrder: figOrder });
  }

  var GlossLayout = {
    VIEW_TYPES: GLOSS_VIEW_TYPES,
    parseAlgebra: parseViewLayoutAlgebra,
    compileAlgebra: compileAlgebraToWorkspace,
    serializeAlgebra: serializeWorkspaceToAlgebra,
    tidyRegion: _glTidyRegion,
    listGroups: _glListGroups,
    findGroupOfView: _glFindGroupOfView,
    findRegionById: _glFindRegionById,
    addViewToGroup: addViewToGroup,
    splitGroupWithView: splitGroupWithView,
    closeView: closeViewInLayout,
    moveView: moveViewInLayout,
    resizeSplit: resizeSplitInLayout,
    selectTab: selectTabInLayout,
    toggleMaximize: toggleMaximizeGroup,
    setViewProps: setViewPropsInLayout,
    buildPreset: buildWorkspacePreset,
  };

  /* -------------------------------------------------------------------------
   * 3. PURE TOPOLOGICAL DAG GRAPH LAYOUT & ROUTER (Rho `layers-layout.ts` model)
   *    - Longest-path topological column ranking (parent -> derived / macro -> micro)
   *    - Parent barycenter Y-alignment + balanced peer placement
   *    - Card-edge ports with fan spreading & -2px arrowhead clearance
   *    - Cubic Bézier skip-over arcs above intermediate cards
   *    - Collision-free pill placement along cubic curve
   * ------------------------------------------------------------------------- */
  function _cubicAt(t, p0, c1, c2, p3) {
    var u = 1 - t;
    var tt = t * t, uu = u * u;
    var uuu = uu * u, ttt = tt * t;
    return {
      x: uuu * p0.x + 3 * uu * t * c1.x + 3 * u * tt * c2.x + ttt * p3.x,
      y: uuu * p0.y + 3 * uu * t * c1.y + 3 * u * tt * c2.y + ttt * p3.y,
    };
  }

  function _edgeVisualFlow(edge) {
    // Inspect bundled subEdges too so `derived_from` / `expands_to` never lose DAG direction when bundled with `sign_flip`!
    var subs = Array.isArray(edge.subEdges) && edge.subEdges.length ? edge.subEdges : [edge];
    for (var i = 0; i < subs.length; i++) {
      if (subs[i].rel === "derived_from") {
        return { from: subs[i].target, to: subs[i].source, directed: true, dagRel: "derived_from" };
      }
    }
    for (var j = 0; j < subs.length; j++) {
      if (subs[j].rel === "expands_to") {
        return { from: subs[j].source, to: subs[j].target, directed: true, dagRel: "expands_to" };
      }
    }
    return { from: edge.source, to: edge.target, directed: Boolean(edge.directed), dagRel: null };
  }

  function layoutSemanticGraph(figIds, sg, edges, opts) {
    opts = opts || {};
    var cardW = opts.cardW || 228;
    var cardH = opts.cardH || 152;
    var colGap = opts.colGap || 96;
    var rowGap = opts.rowGap || 40;
    var padX = opts.padX || 64;
    var padY = opts.padY || 56;
    var arcHeadroom = opts.arcHeadroom || 42;
    var savedOffsets = opts.savedOffsets || {};

    var narr = ((sg && sg.narrative_order) || []).filter(function (f) { return figIds.indexOf(f) >= 0; });
    figIds.forEach(function (f) { if (narr.indexOf(f) < 0) narr.push(f); });
    var narrRank = {};
    narr.forEach(function (f, i) { narrRank[f] = i; });

    // Extract directed DAG parents/children (`derived_from` reversed to ancestor -> derived; `expands_to` macro -> micro, including bundled subEdges!)
    var parentsOf = {};
    var childrenOf = {};
    narr.forEach(function (f) { parentsOf[f] = []; childrenOf[f] = []; });
    var hasDirected = false;
    (edges || []).forEach(function (e) {
      var flow = _edgeVisualFlow(e);
      if (!flow.dagRel) return;
      if (!parentsOf[flow.to] || !childrenOf[flow.from] || flow.from === flow.to) return;
      if (parentsOf[flow.to].indexOf(flow.from) < 0) parentsOf[flow.to].push(flow.from);
      if (childrenOf[flow.from].indexOf(flow.to) < 0) childrenOf[flow.from].push(flow.to);
      hasDirected = true;
    });

    var pos = {};
    var colOf = {};
    var rowOf = {};
    var maxCol = 0;

    if (!hasDirected) {
      // No explicit directed lineage/expansion -> clean balanced narrative grid (zero awkward stagger!)
      var n = narr.length;
      var nCols = n <= 3 ? Math.max(1, n) : (n <= 6 ? 3 : 4);
      narr.forEach(function (fid, idx) {
        var r = Math.floor(idx / nCols);
        var c = idx % nCols;
        colOf[fid] = c;
        rowOf[fid] = r;
        if (c > maxCol) maxCol = c;
        var x = padX + c * (cardW + colGap);
        var y = padY + arcHeadroom + r * (cardH + rowGap);
        pos[fid] = { x: x, y: y, w: cardW, h: cardH, cx: x + cardW / 2, cy: y + cardH / 2, col: c, row: r, orderIdx: idx };
      });
    } else {
      // Longest-path DAG ranking (Rho `depthOf` algorithm with cycle guard)
      var depthMemo = {};
      function depthOf(id, seen) {
        if (depthMemo[id] !== undefined) return depthMemo[id];
        if (seen[id]) return 0;
        seen[id] = true;
        var ps = parentsOf[id] || [];
        var d = 0;
        for (var i = 0; i < ps.length; i++) {
          var cand = depthOf(ps[i], seen) + 1;
          if (cand > d) d = cand;
        }
        delete seen[id];
        depthMemo[id] = d;
        return d;
      }

      var dagNodes = [];
      var peerNodes = [];
      narr.forEach(function (fid) {
        if (parentsOf[fid].length > 0 || childrenOf[fid].length > 0) dagNodes.push(fid);
        else peerNodes.push(fid);
      });

      dagNodes.forEach(function (fid) {
        var d = depthOf(fid, {});
        colOf[fid] = d;
        if (d > maxCol) maxCol = d;
      });

      // Place standalone peer figures cleanly: if a peer bridges directly to a DAG node, place it near that neighbor's column;
      // otherwise distribute peers across balanced columns below the DAG band so graph stays compact & wide.
      var columns = [];
      for (var c0 = 0; c0 <= maxCol; c0++) columns.push([]);
      dagNodes.forEach(function (fid) { columns[colOf[fid]].push(fid); });

      if (peerNodes.length) {
        var targetCols = Math.max(maxCol + 1, Math.min(4, Math.max(2, Math.ceil(Math.sqrt(narr.length)))));
        while (columns.length < targetCols) columns.push([]);
        peerNodes.forEach(function (fid, pIdx) {
          var bestCol = pIdx % targetCols;
          colOf[fid] = bestCol;
          if (bestCol > maxCol) maxCol = bestCol;
          columns[bestCol].push(fid);
        });
      }

      // Column 0 sorted by narrative_order (DAG roots first, then peers)
      columns[0].sort(function (a, b) {
        var aDag = (childrenOf[a].length > 0 || parentsOf[a].length > 0) ? 0 : 1;
        var bDag = (childrenOf[b].length > 0 || parentsOf[b].length > 0) ? 0 : 1;
        return (aDag - bDag) || ((narrRank[a] || 0) - (narrRank[b] || 0));
      });

      // Compute Y per column: parent barycenter alignment + strict non-overlap sweep
      var colTopY = padY + arcHeadroom;
      var colHeights = [];

      for (var ci = 0; ci < columns.length; ci++) {
        var colList = columns[ci];
        if (!colList.length) { colHeights.push(0); continue; }

        if (ci > 0) {
          colList.sort(function (a, b) {
            function bary(id) {
              var ps = parentsOf[id] || [];
              var sum = 0, cnt = 0;
              ps.forEach(function (pid) {
                if (pos[pid]) { sum += pos[pid].y; cnt++; }
              });
              return cnt > 0 ? (sum / cnt) : (1e5 + (narrRank[id] || 0));
            }
            return (bary(a) - bary(b)) || ((narrRank[a] || 0) - (narrRank[b] || 0));
          });
        }

        var cursorY = colTopY;
        var x = padX + ci * (cardW + colGap);
        for (var ri = 0; ri < colList.length; ri++) {
          var fid = colList[ri];
          var desiredY = cursorY;
          var ps = parentsOf[fid] || [];
          if (ci > 0 && ps.length) {
            var pSum = 0, pCnt = 0;
            ps.forEach(function (pid) { if (pos[pid]) { pSum += pos[pid].y; pCnt++; } });
            if (pCnt > 0) desiredY = Math.max(cursorY, pSum / pCnt);
          }
          var y = Math.round(desiredY);
          rowOf[fid] = ri;
          pos[fid] = {
            x: x,
            y: y,
            w: cardW,
            h: cardH,
            cx: x + cardW / 2,
            cy: y + cardH / 2,
            col: ci,
            row: ri,
            orderIdx: narrRank[fid] || 0,
          };
          cursorY = y + cardH + rowGap;
        }
        colHeights.push(cursorY - rowGap - colTopY);
      }

      // Vertically center shorter peer-only columns gracefully if they have no parent anchor
      var maxH = Math.max.apply(null, colHeights.concat([cardH]));
      for (var cj = 0; cj < columns.length; cj++) {
        var list = columns[cj];
        if (!list.length) continue;
        var anyAnchored = list.some(function (id) { return (parentsOf[id] || []).length > 0; });
        if (!anyAnchored && colHeights[cj] < maxH - 20) {
          var shift = Math.round((maxH - colHeights[cj]) / 2);
          list.forEach(function (id) {
            pos[id].y += shift;
            pos[id].cy += shift;
          });
        }
      }
    }

    // Apply persisted user drag offsets
    narr.forEach(function (fid) {
      var off = savedOffsets[fid];
      if (off && isFinite(off.x) && isFinite(off.y) && pos[fid]) {
        pos[fid].x = Math.round(off.x);
        pos[fid].y = Math.round(off.y);
        pos[fid].cx = pos[fid].x + cardW / 2;
        pos[fid].cy = pos[fid].y + cardH / 2;
      }
    });

    // Compute world bounds
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    narr.forEach(function (fid) {
      var p = pos[fid];
      if (!p) return;
      if (p.x < minX) minX = p.x;
      if (p.y < minY) minY = p.y;
      if (p.x + p.w > maxX) maxX = p.x + p.w;
      if (p.y + p.h > maxY) maxY = p.y + p.h;
    });
    if (!isFinite(minX)) { minX = 0; minY = 0; maxX = 720; maxY = 440; }

    var boardW = Math.max(760, Math.round(maxX + padX));
    var boardH = Math.max(460, Math.round(maxY + padY + 24));
    return {
      pos: pos,
      order: narr,
      boardW: boardW,
      boardH: boardH,
      bounds: { minX: Math.max(0, minX - padX), minY: Math.max(0, minY - padY), maxX: maxX + padX, maxY: maxY + padY },
      nodeW: cardW,
      nodeH: cardH,
      hasDirected: hasDirected,
    };
  }

  /* Route edges with explicit card-edge ports, fan spreading, skip-over arcs, and collision-free pill positions */
  function routeGraphEdges(displayEdges, pos, opts) {
    opts = opts || {};
    var nodeIds = Object.keys(pos || {});
    var portBuckets = {}; // key: "fid:side" -> [{ edgeIdx, otherY }]
    var prelim = [];

    function sideKey(fid, side) { return fid + ":" + side; }
    function addPort(fid, side, edgeIdx, sortCoord) {
      var k = sideKey(fid, side);
      if (!portBuckets[k]) portBuckets[k] = [];
      portBuckets[k].push({ edgeIdx: edgeIdx, sortCoord: sortCoord });
    }

    // Pass 1: choose best port sides per edge
    displayEdges.forEach(function (e, idx) {
      var flow = _edgeVisualFlow(e);
      var pA = pos[flow.from], pB = pos[flow.to];
      if (!pA || !pB) { prelim.push(null); return; }
      var fromId = flow.from, toId = flow.to;
      // For undirected edges, orient left-to-right (or top-to-bottom) for tidy wiring
      if (!flow.directed && (pA.cx > pB.cx + 12 || (Math.abs(pA.cx - pB.cx) <= 12 && pA.cy > pB.cy))) {
        var tmpId = fromId; fromId = toId; toId = tmpId;
        var tmpP = pA; pA = pB; pB = tmpP;
      }

      var dx = pB.cx - pA.cx;
      var dy = pB.cy - pA.cy;
      var sameCol = Math.abs(dx) < Math.min(pA.w, pB.w) * 0.65;
      var outSide, inSide;
      if (sameCol) {
        if (dy >= 0) { outSide = "bottom"; inSide = "top"; }
        else { outSide = "top"; inSide = "bottom"; }
        addPort(fromId, outSide, idx, pB.cx);
        addPort(toId, inSide, idx, pA.cx);
      } else if (dx >= 0) {
        outSide = "right"; inSide = "left";
        addPort(fromId, outSide, idx, pB.cy);
        addPort(toId, inSide, idx, pA.cy);
      } else {
        outSide = "left"; inSide = "right";
        addPort(fromId, outSide, idx, pB.cy);
        addPort(toId, inSide, idx, pA.cy);
      }
      prelim.push({
        edge: e,
        fromId: fromId,
        toId: toId,
        directed: flow.directed,
        outSide: outSide,
        inSide: inSide,
      });
    });

    // Sort ports on each side so wires don't unnecessarily cross right outside a card
    Object.keys(portBuckets).forEach(function (k) {
      portBuckets[k].sort(function (a, b) { return a.sortCoord - b.sortCoord; });
    });

    function getPortXY(fid, side, edgeIdx, isTargetDirected) {
      var p = pos[fid];
      var bucket = portBuckets[sideKey(fid, side)] || [{ edgeIdx: edgeIdx }];
      var n = bucket.length;
      var rank = 0;
      for (var i = 0; i < n; i++) { if (bucket[i].edgeIdx === edgeIdx) { rank = i; break; } }
      var frac = n === 1 ? 0.5 : (0.24 + (0.52 * rank) / (n - 1));
      var pad = isTargetDirected ? 3 : 0; // -3px outside target border so arrowheads are 100% visible!
      if (side === "right") return { x: p.x + p.w + pad, y: p.y + p.h * frac };
      if (side === "left") return { x: p.x - pad, y: p.y + p.h * frac };
      if (side === "bottom") return { x: p.x + p.w * frac, y: p.y + p.h + pad };
      return { x: p.x + p.w * frac, y: p.y - pad };
    }

    function cardBlocksSpan(x0, x1, yMid, ignoreA, ignoreB) {
      var loX = Math.min(x0, x1) + 8, hiX = Math.max(x0, x1) - 8;
      var blockers = [];
      nodeIds.forEach(function (nid) {
        if (nid === ignoreA || nid === ignoreB) return;
        var np = pos[nid];
        if (np.x < hiX && (np.x + np.w) > loX && yMid > np.y - 16 && yMid < np.y + np.h + 16) {
          blockers.push(np);
        }
      });
      return blockers;
    }

    var placedPills = [];
    var routed = [];

    // Pass 2: build cubic Bézier geometry + skip-over arcs + non-overlapping pill anchors
    prelim.forEach(function (pr, idx) {
      if (!pr) return;
      var p0 = getPortXY(pr.fromId, pr.outSide, idx, false);
      var p3 = getPortXY(pr.toId, pr.inSide, idx, pr.directed);
      var dx = p3.x - p0.x, dy = p3.y - p0.y;
      var c1, c2, bypass, isSkipArc = false;

      if (pr.outSide === "right" || pr.outSide === "left") {
        var dir = pr.outSide === "right" ? 1 : -1;
        var midY = (p0.y + p3.y) / 2;
        var blockers = Math.abs(dx) > 160 ? cardBlocksSpan(p0.x, p3.x, midY, pr.fromId, pr.toId) : [];
        if (blockers.length) {
          // One shallow cubic can still pass behind a card even when
          // both control points are above it. Turn in the two gutters,
          // with a level section for the label above the intervening cards.
          isSkipArc = true;
          var minTop = Math.min(p0.y,p3.y), left = Infinity, right = -Infinity;
          blockers.forEach(function (bp) {
            minTop = Math.min(minTop,bp.y);
            left = Math.min(left,bp.x);
            right = Math.max(right,bp.x + bp.w);
          });
          var a = pos[pr.fromId], b = pos[pr.toId];
          var clearTop = !nodeIds.some(function (id) {
            var n = pos[id];
            return [a,b].some(function (end) {
              return n.y < end.y && n.x <= end.cx && end.cx <= n.x+n.w;
            });
          });
          if (clearTop) {
            pr.outSide = pr.inSide = "top";
            p0 = {x:a.cx, y:a.y};
            p3 = {x:b.cx, y:b.y - (pr.directed ? 3 : 0)};
            minTop = Math.min(minTop,p0.y,p3.y);
          }
          var arcY = minTop - 36;
          c1 = { x: dir > 0 ? left : right, y: arcY };
          c2 = { x: dir > 0 ? right : left, y: arcY };
          var enterX = clearTop ? p0.x : (p0.x + c1.x)/2;
          var exitX = clearTop ? p3.x : (p3.x + c2.x)/2;
          bypass = " C " + enterX + " " + p0.y + ", " + enterX + " " + arcY + ", " + c1.x + " " + arcY +
            " H " + c2.x + " C " + exitX + " " + arcY + ", " + exitX + " " + p3.y + ", " + p3.x + " " + p3.y;
        } else {
          var bend = Math.max(36, Math.min(130, Math.abs(dx) * 0.44));
          c1 = { x: p0.x + dir * bend, y: p0.y };
          c2 = { x: p3.x - dir * bend, y: p3.y };
        }
      } else {
        // Vertical (same column) edge
        var vdir = pr.outSide === "bottom" ? 1 : -1;
        var vbend = Math.max(28, Math.min(90, Math.abs(dy) * 0.45));
        // If vertically separated across an intermediate card in same column, bow gently sideways
        var vBlockers = nodeIds.filter(function (nid) {
          if (nid === pr.fromId || nid === pr.toId) return false;
          var np = pos[nid];
          var loY = Math.min(p0.y, p3.y) + 8, hiY = Math.max(p0.y, p3.y) - 8;
          return np.y < hiY && (np.y + np.h) > loY && Math.abs(np.cx - (p0.x + p3.x) / 2) < np.w * 0.65;
        });
        if (vBlockers.length) {
          isSkipArc = true;
          var bowX = pos[pr.fromId].x + pos[pr.fromId].w + 46;
          c1 = { x: bowX, y: p0.y + vdir * 26 };
          c2 = { x: bowX, y: p3.y - vdir * 26 };
        } else {
          c1 = { x: p0.x, y: p0.y + vdir * vbend };
          c2 = { x: p3.x, y: p3.y - vdir * vbend };
        }
      }

      var d = "M " + p0.x.toFixed(1) + " " + p0.y.toFixed(1) +
        (bypass || " C " + c1.x.toFixed(1) + " " + c1.y.toFixed(1) + ", " +
        c2.x.toFixed(1) + " " + c2.y.toFixed(1) + ", " +
        p3.x.toFixed(1) + " " + p3.y.toFixed(1));

      // Find collision-free pill position along curve (checking both cards and other pills!)
      var pillT = [0.5, 0.42, 0.58, 0.36, 0.64];
      var bestPt = _cubicAt(0.5, p0, c1, c2, p3);
      var foundClean = false;
      function collides(pt) {
        for (var i = 0; i < placedPills.length; i++) {
          if (Math.abs(placedPills[i].x - pt.x) < 92 && Math.abs(placedPills[i].y - pt.y) < 24) return true;
        }
        for (var j = 0; j < nodeIds.length; j++) {
          var np = pos[nodeIds[j]];
          if (pt.x > np.x - 42 && pt.x < np.x + np.w + 42 && pt.y > np.y - 12 && pt.y < np.y + np.h + 12) return true;
        }
        return false;
      }
      for (var ti = 0; ti < pillT.length; ti++) {
        var cand = bypass ? {x:c1.x + (c2.x - c1.x)*pillT[ti], y:c1.y} : _cubicAt(pillT[ti], p0, c1, c2, p3);
        if (!collides(cand)) { bestPt = cand; foundClean = true; break; }
      }
      if (!foundClean) {
        for (var nudge = 1; nudge <= 4; nudge++) {
          var up = { x: bestPt.x, y: bestPt.y - nudge * 22 };
          if (!collides(up)) { bestPt = up; break; }
          var dn = { x: bestPt.x, y: bestPt.y + nudge * 22 };
          if (!collides(dn)) { bestPt = dn; break; }
        }
      }
      placedPills.push(bestPt);

      routed.push({
        edge: pr.edge,
        fromId: pr.fromId,
        toId: pr.toId,
        directed: pr.directed,
        outSide: pr.outSide,
        inSide: pr.inSide,
        isSkipArc: isSkipArc,
        p0: p0,
        c1: c1,
        c2: c2,
        p3: p3,
        d: d,
        labelX: bestPt.x,
        labelY: bestPt.y,
      });
    });

    return routed;
  }

  var GlossGraphLayout = {
    layout: layoutSemanticGraph,
    routeEdges: routeGraphEdges,
    edgeVisualFlow: _edgeVisualFlow,
    cubicAt: _cubicAt,
  };
