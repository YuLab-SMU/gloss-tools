  // Reading is a projection of one figure and one selection. It never changes
  // the scene, creates a verdict or infers a link from a word in prose.
  var GlossReadingData = (function () {
    function list(v) { return Array.isArray(v) ? v : []; }
    function rows(v) { return list(v).filter(function (x) { return x && typeof x === "object"; }); }
    function present(x) { return x != null && String(x).trim() !== ""; }
    function numeric(x) { return (typeof x === "number" || typeof x === "string") && present(x) && Number.isFinite(Number(x)); }
    function own(map, id) { return map && Object.prototype.hasOwnProperty.call(map, id) ? map[id] : undefined; }

    function marks(c, entity) {
      return list(own(c.entityToMarks, entity)).map(function (id) { return c.elMeta[id]; }).filter(Boolean);
    }

    function asMark(c, m) {
      return { figId: c.figure_id, elementId: m.element_id, role: m.semantic_role,
        row: m.row, entities: m.tokens, rowLabel: m.row_label, colLabel: m.col_label, cellVal: m.cell_val };
    }

    // Compute hints from the plotted field bindings, not from a demo ID, a
    // matching column elsewhere in the project, or the sign of a prediction.
    var descriptions = new WeakMap();
    function describe(c) {
      if (descriptions.has(c)) return descriptions.get(c);
      var ir = c.assetMap.ir || {};
      var layers = rows(ir.layers);
      var pointLayers = layers.filter(function (l) { return /^(new)?(geom)?point$/i.test(l.geom) && l.aes; });
      var points = pointLayers[0];
      if (pointLayers.some(function (l) {
        return l.aes.x !== points.aes.x || l.aes.y !== points.aes.y || l.raw_table !== points.raw_table;
      })) points = null;
      var a = (points && points.aes) || {};
      var caps = c.capabilities || {};
      var tree = Boolean(c.treeIndex && list(c.treeIndex.trees).length || caps.has_trees);
      var matrix = Boolean(caps.has_matrix_2d || c.engine === "heatmap" ||
        rows(ir.panels).some(function (p) { return p.panel_role === "heatmap_body"; }));
      var lfc = /^log2_?(?:fold_?change|fc)$/i.test(a.x);
      var volcano = Boolean(lfc && /^(?:neg(?:ative)?_?|minus_?)log10_?(?:padj|adj_?p(?:_?val(?:ue)?)?|fdr)$/i.test(a.y));
      var table = points && c.tables[points.raw_table || c.primaryTableId];
      var cols = list(table && table.cols);
      var network = cols.includes(".isCategory") && cols.includes(".ggtangle_id") && layers.some(function (l) {
        return /segment$/i.test(l.geom) && l.aes && l.aes.xend && l.aes.yend;
      });
      var enrichment = a.x === "Cluster" && a.y === "Description" && a.size === "GeneRatio" &&
        (a.fill || a.colour) === "p.adjust";
      var gene = cols.some(function (key) { return /^(gene(_?name|_?id)?|symbol)$/i.test(key); });
      var unit = gene && !enrichment ? "基因" : "数据点";
      var axes = [];
      var examples = [];
      // In these point-based figures a plot can also label the shaded
      // regions, reference lines or network edges as generic data marks.
      // Only restrict brushing if the point layer is actually bound.
      var pointLeaves = new Set(), hasBoundPoints = false;
      if (volcano || enrichment || network) {
        var ids = new Set(pointLayers.map(function (l) { return l.layer_id; }).filter(present).map(String));
        rows(c.assetMap.lineage).forEach(function (link) {
          if (link.leaf_id && ids.has(String(link.layer_id))) pointLeaves.add(link.leaf_id);
        });
      }
      var labels = new Set();
      Object.keys(c.entityToLabels || {}).forEach(function (e) {
        if (own(c.entityToMarks, e) && c.entityToLabels[e].some(function (id) {
          var m = c.elMeta[id];
          return m && m.semantic_role === "data_label" && m.text === e;
        })) labels.add(e);
      });
      Object.values(c.elMeta).forEach(function (m) {
        if (m.semantic_role === "axis_title" && m.text) axes.push(m.text);
        if (m.semantic_role === "data_mark" && pointLeaves.has(m.leaf_id)) hasBoundPoints = true;
        if (m.semantic_role !== "data_mark" || !m.row || !m.primary_token) return;
        if (examples.length < 2 || labels.has(m.primary_token)) examples.push(m);
      });
      // Only use names for a directional statement if the source axis
      // explicitly identifies both groups and the order of the ratio.
      var contrasts = Array.from(new Set(axes)).map(function (t) {
        return t.match(/^log2\s*(?:fold[ _]?change|fc)\s*\(([^()]+?)\s+vs\.?\s+([^()]+)\)$/i);
      }).filter(Boolean);
      var contrast = contrasts.length === 1 && contrasts[0];
      var groups = contrast && [contrast[1], contrast[2]].map(function (s) {
        return own({ resistant: "耐药组", "immune-sensitive": "免疫敏感组", sensitive: "敏感组",
          control: "对照组", treated: "处理组" },s.trim().toLowerCase()) || s.trim();
      });
      var info = { x: a.x, y: a.y, volcano: volcano, groups: groups, unit: unit, network: network, enrichment: enrichment,
        pointLeaves: hasBoundPoints ? pointLeaves : null,
        kind: matrix ? "热图" : tree ? "树图" : network ? "网络图" : enrichment ? "富集气泡图" :
          volcano ? "火山图" : points && a.x && a.y ? "散点图" : "",
        title: "想了解图中的哪一项？", description: "点选图中的对象，查看它对应的数据。" };
      if (matrix) {
        info.title = "每个格子代表什么？";
        info.description = "点一个色块，查看交叉位置的行、列和数值。" + (tree ? "点树枝可选中整组。" : "");
      } else if (tree) {
        info.title = "哪些样本聚在一起？";
        info.description = "点树的末端查看单个样本，或选一条分支查看它包含的成员。";
        if (c.treeIndex?.trees?.some(function (tr) { return tr.radial?.count; })) {
          info.description = "点分叉，给整支上色或起名。点外圈的色块或柱条，给这个样本的这一圈加箭头。";
        } else if (c.treeIndex?.trees?.some(function (tr) { return tr.tips?.length; })) {
          info.description = "点分叉，查看成员、给整支加高亮或起名字。点样本名，可以加一支箭头。";
        }
      } else if (network) {
        info.title = "哪些条目和成员相连？";
        info.description = "沿连线看条目与成员的关系。点选节点查看它的类型，节点位置仅用于排版。";
      } else if (enrichment) {
        info.title = "各组富集了哪些条目？";
        info.description = "每列是一组，每行是一个条目。气泡大小表示基因比例，颜色表示校正后的 P 值。";
      } else if (volcano) {
        info.title = groups && unit === "基因" ? "相比" + groups[1] + "，" + groups[0] + "的基因表达有什么变化？" : "哪些点的差异比较大？";
        info.description = (groups && unit === "基因" ? "零点右侧的基因在" + groups[0] + "中表达更高，左侧更低。" :
          "离横轴的零点越远，变化幅度越大。") + "点越高，校正后的 P 值越小。";
      } else if (points && a.x && a.y) {
        info.title = "这些点是怎样分布的？";
        info.description = "横轴表示 " + a.x + "，纵轴表示 " + a.y + "。点选一个点可以查看具体数值。";
      }
      var labeled = examples.filter(function (m) { return labels.has(m.primary_token); });
      if (labeled.length) examples = labeled;
      if (volcano) examples = examples.filter(function (m) {
        return numeric(m.row[a.x]) && numeric(m.row[a.y]);
      }).sort(function (m,n) { return Number(n.row[a.y]) - Number(m.row[a.y]); });
      var first = examples[0];
      var second = examples.find(function (m) {
        return m.primary_token !== first.primary_token && (!volcano || m.row[a.x] * first.row[a.x] < 0) &&
          (!network || first.row[".isCategory"] !== m.row[".isCategory"]);
      });
      info.examples = [first, second].filter(Boolean);
      descriptions.set(c, info);
      return info;
    }

    function fact(info, mark) {
      var row = mark.row || {};
      if (mark.rowLabel && mark.colLabel) {
        return { text: mark.rowLabel + " × " + mark.colLabel,
          pairs: [["格子数值", present(mark.cellVal) ? mark.cellVal : "缺失"]] };
      }
      if (info.network) {
        var cat = String(row[".isCategory"]).toLowerCase();
        return { text: "", pairs: cat === "true" || cat === "false" ? [["节点类型",cat === "true" ? "条目" : "成员"]] : [] };
      }
      if (info.enrichment) {
        return { text: present(row.Description) ? row.Description : "",
          pairs: [["分组",row.Cluster], ["基因数",row.Count],
            ["基因比例",numeric(row.GeneRatio) ? Number((100 * row.GeneRatio).toPrecision(3)) + "%" : row.GeneRatio],
            ["校正 P 值",numeric(row["p.adjust"]) ? Number(Number(row["p.adjust"]).toPrecision(3)) : row["p.adjust"]]]
            .filter(function (p) { return present(p[1]); }) };
      }
      var x = row[info.x], y = row[info.y];
      if (info.volcano && numeric(x) && numeric(y)) {
        var fc = Number(x), ratio = Math.pow(2, fc), text = "";
        if (info.groups && Number.isFinite(ratio) && ratio > 0) {
          var value = ratio < 0.001 || ratio >= 10000 ? ratio.toExponential(2) + " 倍" :
            (ratio < 1 ? Number((ratio * 100).toPrecision(3)) + "%" : Number(ratio.toPrecision(3)) + " 倍");
          text = info.groups[0] + "的" + (info.unit === "基因" ? "表达量" : "数值") + "约为" + info.groups[1] + "的 " + value + "。";
        } else {
          text = "横轴数值为 " + x + "，比较方向以原图的分组定义为准。";
        }
        return { text: text, pairs: [["log₂FC", fc > 0 ? "+" + fc : String(fc)], ["−log₁₀ (校正 P 值)", y]] };
      }
      var pairs = [info.x, info.y].filter(function (k) { return k && present(row[k]); });
      if (!pairs.length) pairs = Object.keys(row).filter(function (k) {
        return numeric(row[k]) && !isHiddenGeomField(k, row[k]) && !/^(_?row[._]?id|row_name|id)$/i.test(k);
      }).slice(0, 2);
      return { text: "", pairs: pairs.map(function (k) { return [k, row[k]]; }) };
    }

    function omitted(c, query) {
      return rows(c.dropXray && c.dropXray.dropped_records).filter(function (r) {
        return r.entity && String(r.entity).toLowerCase() === query && r.reason === "oob";
      });
    }

    function stale(c) {
      var meta = c && c.workspace && c.workspace.workspace;
      var capture = (meta && (meta.source_capture_id || meta.capture_id)) || c?.workspace?.source_capture_id;
      return Boolean(capture && c.capture_id && capture !== c.capture_id);
    }

    function related(c, entity, elementId, directOnly) {
      var found = [];
      var ws = c.workspace || {};
      if (stale(c)) return found;
      var acc = ws.accretions || {};
      var focusIds = new Set(), evidenceIds = new Set(), targets = new Set();
      function inFigure(a) {
        return !c || ((!a.figure_id || a.figure_id === c.figure_id) && (!a.capture_id || !c.capture_id || a.capture_id === c.capture_id));
      }
      function direct(a) {
        if (!a) return false;
        // An annotation pinned to one cell cannot be moved to every other
        // cell in the same row just because they share an entity.
        if (a.kind === "element" && elementId && list(a.element_ids).length) {
          return a.element_ids.includes(elementId);
        }
        return Boolean((entity && (a.entity_id === entity || list(a.entity_ids).includes(entity) ||
          list(a.entities).includes(entity) || list(a.selected_entities).includes(entity))) ||
          (elementId && list(a.element_ids).includes(elementId)));
      }
      function matches(r) {
        var a = r.anchor || r.anchors || r;
        return inFigure(r) && inFigure(a) && (direct(a) || focusIds.has(a.focus_id) || focusIds.has(r.focus_id));
      }
      function push(kind, r, link) {
        if (!inFigure(r)) return;
        var time = r.resolved_at || r.updated_at || r.decided_at || r.retrieved_at || r.created_at;
        found.push({ kind: kind, entry: r, link: link || "", time: Date.parse(time) || 0 });
      }
      rows(ws.focus).forEach(function (f) {
        if (!f.focus_id || !inFigure(f)) return;
        var hit = entity && Object.values(f.entities || {}).some(function (group) {
          return group && list(group.values).includes(entity);
        });
        if (hit || direct(f) || direct(f.selection) || direct(f.anchors)) focusIds.add(f.focus_id);
      });
      rows(entity && own(acc.entity_dossiers, entity)).forEach(function (r) {
        if (!r.entity_id || r.entity_id === entity) push("dossier", r);
      });
      rows(acc.facets).filter(matches).forEach(function (r) { push("note", r); });
      rows(ws.comments).filter(matches).forEach(function (r) { push("comment", r); });
      rows(ws.agent_inbox).filter(matches).forEach(function (r) { push("request", r); });
      rows(ws.evidence).filter(matches).forEach(function (r) {
        if (r.evidence_id) evidenceIds.add(r.evidence_id);
        push("evidence", r);
      });
      rows(ws.hypotheses).forEach(function (h) {
        if (!inFigure(h)) return;
        var via = list(h.supporting_evidence_ids).filter(function (eid) { return evidenceIds.has(eid); });
        if (!matches(h) && (directOnly || !via.length)) return;
        if (h.hypothesis_id) targets.add(h.hypothesis_id);
        push("hypothesis", h, via.join("、"));
      });
      rows(ws.decisions).forEach(function (d) {
        if (targets.has(d.target_id) || evidenceIds.has(d.target_id) || matches(d)) push("decision", d, d.target_id);
      });
      return found.sort(function (a, b) { return b.time - a.time; });
    }

    function recordGroups(records) {
      var groups = [];
      function add(kinds, name, icon) {
        var items = records.filter(function (r) { return kinds.includes(r.kind); });
        if (!items.length) return;
        if (kinds.includes("dossier") && items.every(function (r) {
          return String(r.entry.added_by || "").startsWith("agent");
        })) { name = "AI 整理 · 待核对"; icon = "sparkle"; }
        groups.push({name:name, icon:icon, items:items});
      }
      add(["request","comment"], "提问与批注", "comment");
      add(["evidence"], "研究依据", "bookOpen");
      add(["dossier","note"], "补充资料", "fileText");
      add(["hypothesis","decision"], "假说与决定", "gitBranch");
      return groups;
    }

    return { describe: describe, asMark: asMark, marks: marks, fact: fact, related: related, recordGroups: recordGroups, omitted: omitted, stale: stale };
  })();
