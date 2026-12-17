  // A tree mark is one editable annotation shape. Keep the target with it
  // so selecting the same fork again edits the mark, even after an HTML
  // round trip. The stored vector coordinates are also usable by the
  // ordinary add_annotation_shape export and fidelity pipeline.
  var GlossTreeAnnotations = (function () {
    var colors = [["#315CBD","蓝"], ["#037967","绿"], ["#B54C11","橙"], ["#8741A5","紫"]];
    var indexes = new WeakMap();

    function index(c) {
      var ti = c.treeIndex;
      if (!ti?.trees?.length) return null;
      if (indexes.has(ti)) return indexes.get(ti);
      var byKey = new Map(), byName = new Map(), byMark = new Map();
      ti.trees.forEach(function (tree) {
        if (tree.kind !== "phylogeny" || !tree.tips?.length) return;
        tree.tips.forEach(function (tip) {
          var t = { key: tip.key, signature: tip.name, tip:tip, tree:tree };
          byKey.set(t.key,t);
          byName.set(tip.name, byName.has(tip.name) ? null : t);
          byMark.set(tip.branch,t);
          // A tip may be a line, a coloured point and a label. Treat them
          // as one object only when they point at the very same tip row.
          t.ids = [tip.branch];
          var ids = (c.entityToMarks[tip.name] || []).concat(c.entityToLabels[tip.name] || []);
          ids.forEach(function (id) {
            var m = c.elMeta[id];
            if (!m?.bbox || !m.center || String(m.row?.node) !== tip.nodeId || m.row?.label !== tip.name ||
                /^(line|polyline|path)$/.test(m.tag) || Math.abs(m.center[1]-tip.y) > 3) return;
            if (tree.panelBox && (m.center[0] < tree.panelBox[0] || m.center[0] > tree.panelBox[2])) return;
            t.ids.push(id);
            byMark.set(id, byMark.has(id) ? null : t);
            if (m.tag !== "text") t.point = m;
          });
        });
        tree.nodes.forEach(function (n) {
          if (!n.inViewport || !n.subtreeBranchEids.length) return;
          byKey.set(n.nodeKey, { key:n.nodeKey, signature:n.cladeHash || JSON.stringify(n.members), node:n, tree:tree });
        });
      });
      var result = byKey.size ? { byKey:byKey, byName:byName, byMark:byMark } : null;
      indexes.set(ti,result);
      return result;
    }

    function selected(c,ctx) {
      var idx = index(c);
      if (!idx) return null;
      if (ctx.clade) return idx.byKey.get(ctx.clade.nodeKey);
      if (ctx.many) return null;
      return ctx.mark ? idx.byMark.get(ctx.mark.elementId) : idx.byName.get(ctx.entity);
    }

    function tipMark(c, name) {
      var t = index(c)?.byName.get(name);
      return t && (t.point || c.elMeta[t.tip.branch]);
    }

    function matches(c,shape,t) {
      var a = shape?.treeAnchor;
      return a && t && a.key === t.key && a.captureId === c.capture_id && a.signature === t.signature;
    }

    function current(c,t) {
      return c.editDoc.shapes.find(function (sh) { return matches(c,sh,t); });
    }

    function overview(c) {
      var items = (c.editDoc.shapes || []).filter(function (s) { return s?.treeAnchor; });
      if (!items.length) return "";
      var links = items.map(function (s) {
        var t = index(c)?.byKey.get(s.treeAnchor.key);
        if (!matches(c,s,t)) return '<div class="read-small">树或成员已变化，原标注未显示。请重新选择。</div>';
        var hint = t.node ? t.node.nMembers + " 个成员" : t.tip.name;
        return '<button type="button" class="read-example" data-tree-jump="' + escHtml(t.key) + '"><span>' +
          escHtml(s.label || (t.node ? "分支高亮" : "箭头")) + '</span><small>' + escHtml(hint) +
          '</small>' + ico("arrow","sm") + '</button>';
      });
      return '<div class="read-start"><div class="read-small">图上标注 · ' + items.length +
        '</div>' + links.join("") + '</div>';
    }

    function jump(c,key) {
      var t = index(c)?.byKey.get(key);
      if (!t) return;
      if (t.node) selectTreeClade(c,t.node);
      else GlossReader.pick(c,t.tip.name,t.point || c.elMeta[t.tip.branch]);
    }

    // A rectangular band is valid only when the descendants occupy one
    // contiguous run of rows. Never include a neighbouring branch just
    // because its label is near the selected node.
    function bounds(c,t) {
      var tree = t.tree, n = t.node, tips = tree.tips;
      var ids = n && new Set(n.subtreeBranchEids);
      var rows = n ? tips.filter(function (tip) { return ids.has(tip.branch); }) : [t.tip];
      var box = tree.panelBox || [0,0,c.widthPt,c.heightPt];
      var members = n && new Set(n.members);
      if (!rows.length || (n && (rows.length !== n.nMembers || tips.length !== tree.nLeaves)) ||
          rows.some(function (v) { return v.y < box[1]-1 || v.y > box[3]+1 || (n && !members.has(v.name)); })) return null;
      var lo = Infinity, hi = -Infinity, right = 0, gap = 12;
      rows.forEach(function (tip) {
        lo = Math.min(lo,tip.y);
        hi = Math.max(hi,tip.y);
        var target = index(c).byKey.get(tip.key);
        target.ids.forEach(function (id) {
          var m = c.elMeta[id], doc = c.editDoc;
          if (doc.textStyles[id]?.hidden) return;
          var dx = Number(doc.textOffsets[id]?.dx || 0);
          var scale = m.font_size && doc.textStyles[id]?.fontSize ? Number(doc.textStyles[id].fontSize)/m.font_size : 1;
          right = Math.max(right,m.bbox[2] + dx + (scale-1)*(m.bbox[2]-m.bbox[0]));
        });
      });
      if (n) {
        if (n.cy < lo || n.cy > hi || rows.some(function (v) { return v.x < n.cx; })) return null;
        for (var v of tips) {
          if (ids.has(v.branch)) continue;
          if (v.y >= lo && v.y <= hi) return null;
          gap = Math.min(gap,Math.abs(v.y-lo)*0.43,Math.abs(v.y-hi)*0.43);
        }
      }
      return { top:Math.max(box[1],lo-gap), bottom:Math.min(box[3],hi+gap),
        right:Math.min(box[2]-1,right+7), mid:(lo+hi)/2, limit:box[2]-2 };
    }

    function layout(c,t,label,highlight,ink) {
      var b = bounds(c,t);
      if (!b) return null;
      var n = t.node, x = b.right, y = b.mid;
      var shape = { id:"tree-"+t.key, treeAnchor:{key:t.key,captureId:c.capture_id,signature:t.signature,
          branch:n ? n.subtreeBranchEids[0] : t.tip.branch},
        stroke:ink, fill:ink, strokeWidth:1.6, fontSize:11.5, label:label };
      if (n && highlight) {
        shape.kind = "band";
        shape.x = Math.max(t.tree.panelBox?.[0] || 1,n.cx-8);
        shape.y = b.top;
        shape.w = x-shape.x;
        shape.h = b.bottom-b.top;
        shape.fillOpacity = 0.13;
        shape.rx = 4;
      } else if (n) {
        shape.kind = "line";
        shape.x = shape.x2 = x;
        shape.y = b.top+3;
        shape.y2 = b.bottom-3;
      } else {
        shape.kind = "arrow";
        shape.x2 = x;
        shape.y = shape.y2 = y;
        shape.x = x+Math.min(27,b.limit-x);
        if (shape.x-x < 12) return null;
      }
      // Place the text outside the sample names, with a short arrow
      // pointing inwards. Reject a mark that would be cut off by the page.
      var lx = n ? x+10 : shape.x+6;
      if (label) {
        var pen = document.createElement("canvas").getContext("2d");
        pen.font = "600 " + shape.fontSize + "px Arial, sans-serif";
        var w = pen.measureText(label).width;
        if (!n && lx+w > b.limit) {
          shape.x = b.limit-w-6;
          if (shape.x-x < 12) return null;
          lx = shape.x+6;
        }
        if (lx+w > b.limit+0.01) return null;
        shape.labelX = lx;
        shape.labelY = y+shape.fontSize*0.34;
      }
      return shape;
    }

    function tools(c,t) {
      if (!t) return "";
      if (!bounds(c,t)) return '<div class="read-small">无法确认标注范围，可以写批注。</div>';
      var prev = current(c,t), active = prev?.kind === "band";
      var col = prev?.stroke || colors[t.tip ? 2 : 0][0];
      var placeholder = t.node ? "分支名称" : "箭头说明（可选）";
      var action = t.node ? (prev?.label ? "更新标签" : "加标签") : (prev ? "更新箭头" : "加箭头");
      return '<form class="tree-tools" data-tree-target="' + escHtml(t.key) + '">' +
        '<div class="tree-paint">' + (t.node ?
          '<button type="button" class="tree-highlight" data-tree-highlight title="' + (active ? "取消高亮" : "给整支加底色") + '" aria-pressed="' + active + '">' +
          (active ? ico("check","sm")+"已高亮" : "高亮整支") + '</button>' : '<strong>标注末端</strong>') +
        '<div class="tree-colors" role="group" aria-label="标注颜色">' +
        colors.map(function (v) {
          return '<button type="button" data-tree-color="' + v[0] + '" aria-pressed="' + (v[0] === col) +
            '" title="' + v[1] + '色" aria-label="' + v[1] + '色" style="--tree-ink:' + v[0] + '"></button>';
        }).join("") + '</div></div>' +
        '<div class="tree-entry"><input type="text" maxlength="48" autocomplete="off" data-tree-label aria-label="' +
        placeholder + '" placeholder="' + placeholder + '" value="' + escHtml(prev?.label || "") + '">' +
        '<button type="submit" data-tree-apply>' + action + '</button></div>' +
        (prev ? '<div class="tree-saved"><span>导出图片时保留</span><button type="button" data-tree-remove>移除标注</button></div>' : "") +
        '<div role="status"></div></form>';
    }

    function bind(container,c) {
      var form = container.querySelector(".tree-tools");
      if (!form) return;
      var t = index(c)?.byKey.get(form.dataset.treeTarget);
      if (!t) return;
      var field = form.querySelector("input"), prev = current(c,t);
      var highlighted = prev?.kind === "band";
      var ink = form.querySelector('[data-tree-color][aria-pressed=true]')?.dataset.treeColor || colors[0][0];
      function commit(label,highlight,remove) {
        var next = remove ? null : layout(c,t,label,highlight,ink);
        if (!remove && !next) {
          form.querySelector('[role="status"]').textContent = "图边空间不足，请缩短文字或用编辑工具手动标注。";
          return;
        }
        // Undo replaces editDoc with a clone. Look up the live entry even
        // when the reader has reused a panel with identical visible values.
        var shapes = c.editDoc.shapes;
        var at = shapes.findIndex(function (s) { return matches(c,s,t); });
        if (remove ? at < 0 : JSON.stringify(shapes[at]) === JSON.stringify(next)) return;
        pushEditHistory(c);
        if (remove) shapes.splice(at,1);
        else if (at >= 0) shapes[at] = next;
        else shapes.push(next);
        scheduleSaveCanvasEdits(c);
        renderAll();
      }
      form.onsubmit = function (e) {
        e.preventDefault();
        var label = field.value.trim();
        if (t.node && !label && !prev?.label) { field.focus(); return; }
        commit(label,highlighted,t.node && !label && !highlighted);
      };
      form.onclick = function (e) {
        var b = e.target.closest("button");
        if (!b) return;
        if (b.hasAttribute("data-tree-highlight")) {
          var label = field.value.trim();
          commit(label,!highlighted,highlighted && !label);
        } else if (b.hasAttribute("data-tree-remove")) {
          commit("",false,true);
        } else if (b.dataset.treeColor) {
          ink = b.dataset.treeColor;
          form.querySelectorAll("[data-tree-color]").forEach(function (sw) {
            sw.setAttribute("aria-pressed",String(sw === b));
          });
          if (prev) commit(field.value.trim() || prev.label,highlighted,false);
        }
      };
    }

    function draw(parent,kind,attrs) {
      var e = document.createElementNS("http://www.w3.org/2000/svg",kind);
      Object.keys(attrs).forEach(function (k) { e.setAttribute(k,String(attrs[k])); });
      parent.appendChild(e);
      return e;
    }

    function render(c,svg) {
      if (!c.treeIndex?.trees?.length) return;
      var previous = svg.querySelector("#gloss-tree-annotations");
      if (previous) {
        previous.remove();
        svg.querySelectorAll("[data-tree-band]").forEach(function (el) { el.remove(); });
      }
      var shapes = c.editDoc.shapes?.filter(function (s) { return s?.treeAnchor; });
      if (!shapes?.length) return;
      var idx = index(c);
      var layer = draw(svg,"g",{ id:"gloss-tree-annotations","pointer-events":"none" });
      shapes.forEach(function (s) {
        var t = idx?.byKey.get(s.treeAnchor.key);
        if (!matches(c,s,t)) return;
        var color = colors.find(function (v) { return v[0] === s.stroke; }) || colors[0];
        var sh = layout(c,t,String(s.label || ""),s.kind === "band",color[0]);
        if (!sh) return;
        var g = draw(layer,"g",{"data-tree-ink":t.key,"data-tree-kind":sh.kind});
        if (sh.kind === "band") {
          // Insert behind the first branch layer and all sample marks. A
          // transparent tint *over* the plot would change categorical colours.
          var branch = svg.querySelector('[data-gloss-el="'+ CSS.escape(sh.treeAnchor.branch) +'"]');
          var before = branch?.closest("[data-gloss-leaf]") || branch;
          var band = draw(g,"rect",{"data-tree-band":t.key, x:sh.x,y:sh.y,width:sh.w,height:sh.h,rx:sh.rx,
            "pointer-events":"none","fill-opacity":sh.fillOpacity,style:"stroke:none;fill:"+sh.fill });
          if (before) before.before(band);
        } else {
          var ln = draw(g,"line",{x1:sh.x,y1:sh.y,x2:sh.x2,y2:sh.y2,stroke:sh.stroke,
            "stroke-width":sh.strokeWidth,"stroke-linecap":"round"});
          if (sh.kind === "arrow") {
            var markerId = "gloss-tree-head-" + colors.indexOf(color);
            if (!layer.querySelector("#"+markerId)) {
              var marker = draw(layer,"marker",{id:markerId,markerWidth:6,markerHeight:6,refX:5,refY:3,orient:"auto"});
              draw(marker,"path",{d:"M0 0L6 3L0 6L1.4 3Z",fill:sh.stroke,stroke:"none"});
            }
            ln.setAttribute("marker-end","url(#"+markerId+")");
          }
        }
        if (sh.label) {
          var label = draw(g,"text",{x:sh.labelX,y:sh.labelY,"font-size":sh.fontSize,
            "font-family":"Arial, sans-serif","font-weight":600,fill:sh.stroke});
          label.textContent = sh.label;
        }
        // Only the ink and label are clickable. The shaded area must not
        // block a nested fork, a sample, a comment pin or a brush gesture.
        g.addEventListener("click",function () { jump(c,t.key); });
      });
    }

    return { selected:selected, tipMark:tipMark, tools:tools, bind:bind, render:render, overview:overview, jump:jump };
  })();
