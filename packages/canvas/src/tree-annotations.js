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
          if (tree.radial) tip.rings.forEach(function (ring) {
            var key = tip.key+"::ring:"+ring.level;
            var target = { key:key, tree:tree, tip:tip, ring:ring, point:c.elMeta[ring.id],
              signature:tip.name+"::"+ring.id };
            byKey.set(key,target);
            byMark.set(ring.id,target);
          });
          var ids = (c.entityToMarks[tip.name] || []).concat(c.entityToLabels[tip.name] || []);
          ids.forEach(function (id) {
            var m = c.elMeta[id];
            if (!m?.bbox || !m.center || String(m.row?.node) !== tip.nodeId || m.row?.label !== tip.name ||
                /^(line|polyline|path)$/.test(m.tag)) return;
            if (tree.radial ? (m.tag !== "text" && Math.hypot(m.center[0]-tip.x,m.center[1]-tip.y)>1) :
                Math.abs(m.center[1]-tip.y)>3) return;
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
        var hint = t.node ? t.node.nMembers + " 个成员" : t.tip.name+(t.ring ? " · 第 "+t.ring.level+" 圈" : "");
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
      else {
        GlossReader.pick(c,t.tip.name,t.point || c.elMeta[t.tip.branch]);
        if (!state.reading && GlossBench.active()) openSelectionInspector();
      }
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
      if (tree.radial) return GlossRadial.sector(tree,rows,n);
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

    function layout(c,t,label,highlight,ink,options) {
      var b = bounds(c,t);
      if (!b) return null;
      var n = t.node, x = b.right, y = b.mid;
      var shape = { id:"tree-"+t.key, treeAnchor:{key:t.key,captureId:c.capture_id,signature:t.signature,
          branch:n ? n.subtreeBranchEids[0] : t.tip.branch},
        stroke:ink, fill:ink, strokeWidth:1.6, fontSize:11.5, label:label };
      if (t.tree.radial) {
        if (n && highlight) shape.fillOpacity = 0.14;
        return GlossRadial.layout(c,t,b,shape,options || {});
      }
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

    function trackList(c,t) {
      if (!t.tip?.rings?.length) return "";
      function row(key,title,field,value,fill) {
        var swatch = /^#[a-f0-9]{6}$/i.test(fill) ? fill : "#64748b";
        return '<button type="button" data-tree-track="'+escHtml(key)+'" aria-pressed="'+(t.key===key)+'">'+
          '<i style="background:'+swatch+'"></i><span>'+title+'</span><code>'+escHtml(field || "")+
          '</code><b>'+escHtml(value || "")+'</b></button>';
      }
      return '<div class="tree-tracks" role="group" aria-label="选择箭头落点">'+
        row(t.tip.key,"末端","",t.tip.name)+t.tip.rings.map(function (ring) {
          return row(t.tip.key+"::ring:"+ring.level,"第 "+ring.level+" 圈",ring.field,ring.value,c.elMeta[ring.id].fill);
        }).join("")+'</div>';
    }

    function tools(c,t) {
      if (!t) return "";
      if (!bounds(c,t)) return '<div class="read-small">无法确认标注范围，可以写批注。</div>';
      var prev = current(c,t), active = prev?.kind === "band";
      var col = prev?.stroke || colors[t.tip ? 2 : 0][0];
      var placeholder = t.node ? "分支名称" : "箭头说明（可选）";
      var radial = t.tree.radial, extra = "";
      var scope = prev?.polar?.level ?? radial?.count;
      if (radial && t.node && radial.count) {
        extra = '<label class="tree-level">标到哪一圈<select data-tree-level>';
        for (var i=0;i<=radial.count;i++) {
          var title = i === 0 ? "只标树枝" : i === radial.count ? "全部 "+i+" 圈" : "第 "+i+" 圈";
          extra += '<option value="'+i+'"'+(i===scope ? " selected" : "")+'>'+title+'</option>';
        }
        extra += '</select></label>';
      }
      var action = t.node ? (prev?.label ? "更新标签" : "加标签") : (prev ? "更新箭头" : "加箭头");
      return '<form class="tree-tools" data-tree-target="' + escHtml(t.key) + '">' +
        trackList(c,t) + '<div class="tree-paint">' + (t.node ?
          '<button type="button" class="tree-highlight" data-tree-highlight title="' + (active ? "取消高亮" : "给整支加底色") + '" aria-pressed="' + active + '">' +
          (active ? ico("check","sm")+"已高亮" : "高亮整支") + '</button>' : '<strong>'+(t.ring ? "标注第 "+t.ring.level+" 圈" : "标注末端")+'</strong>') +
        '<div class="tree-colors" role="group" aria-label="标注颜色">' +
        colors.map(function (v) {
          return '<button type="button" data-tree-color="' + v[0] + '" aria-pressed="' + (v[0] === col) +
            '" title="' + v[1] + '色" aria-label="' + v[1] + '色" style="--tree-ink:' + v[0] + '"></button>';
        }).join("") + '</div></div>' +
        extra + '<div class="tree-entry"><input type="text" maxlength="48" autocomplete="off" data-tree-label aria-label="' +
        placeholder + '" placeholder="' + placeholder + '" value="' + escHtml(prev?.label || "") + '">' +
        '<button type="submit" data-tree-apply>' + action + '</button></div>' +
        (!prev && radial && (t.tip || radial.count) ? '<div class="tree-hint">'+
          (t.node ? '也可以拖动图上的菱形，直接高亮到某一圈。' : '也可以拖动图上的空心圆，直接拉出箭头。')+'</div>' : "") +
        (prev && radial ? '<div class="tree-hint">'+
          (t.node && radial.count ? '拖动菱形切换范围。' : '')+(prev.label ? '拖动文字调整位置。' : '')+'</div>' : "") +
        (prev ? '<div class="tree-saved">'+(prev.polar?.manual ? '<button type="button" data-tree-auto>恢复自动位置</button>' :
          '<span>导出图片时保留</span>')+'<button type="button" data-tree-remove>移除标注</button></div>' : "") +
        '<div role="status"></div></form>';
    }

    function bind(container,c) {
      var form = container.querySelector(".tree-tools");
      if (!form) return;
      var t = index(c)?.byKey.get(form.dataset.treeTarget);
      if (!t) return;
      var tracks = form.querySelector(".tree-tracks");
      if (tracks && tracks.scrollHeight > tracks.clientHeight) {
        var row = tracks.querySelector('[aria-pressed="true"]');
        if (row) tracks.scrollTop = row.offsetTop-tracks.offsetTop-(tracks.clientHeight-row.offsetHeight)/2;
      }
      var field = form.querySelector("input"), prev = current(c,t);
      var highlighted = prev?.kind === "band";
      var ink = form.querySelector('[data-tree-color][aria-pressed=true]')?.dataset.treeColor || colors[0][0];
      var level = form.querySelector("[data-tree-level]");
      if (level) level.onchange = function () {
        commit(field.value.trim(),highlighted || !prev,false);
      };
      function commit(label,highlight,remove,reset) {
        var opts = t.tree.radial && !reset ? GlossRadial.options(current(c,t)) : {};
        if (level) opts.level = Number(level.value);
        var next = remove ? null : layout(c,t,label,highlight,ink,opts);
        if (!remove && !next && opts.position && !prev?.label && label) {
          next = layout(c,t,label,highlight,ink,{level:opts.level});
        }
        if (!remove && !next) {
          form.querySelector('[role="status"]').textContent = "这里放不下标签，请缩短文字或调整位置。";
          if (level) level.value = String(prev?.polar?.level ?? t.tree.radial.count);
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
        if (b.dataset.treeTrack) {
          if (b.dataset.treeTrack !== t.key) jump(c,b.dataset.treeTrack);
        } else if (b.hasAttribute("data-tree-highlight")) {
          var label = field.value.trim();
          commit(label,!highlighted,highlighted && !label);
        } else if (b.hasAttribute("data-tree-auto")) {
          commit(field.value.trim(),highlighted,false,true);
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

    function arrow(layer,line,color) {
      var markerId = "gloss-tree-head-" + colors.indexOf(color);
      if (!layer.querySelector("#"+markerId)) {
        var marker = draw(layer,"marker",{id:markerId,markerWidth:6,markerHeight:6,refX:5,refY:3,orient:"auto"});
        draw(marker,"path",{d:"M0 0L6 3L0 6L1.4 3Z",fill:color[0],stroke:"none"});
      }
      line.setAttribute("marker-end","url(#"+markerId+")");
    }

    function render(c,svg,draft) {
      if (!c.treeIndex?.trees?.length) return;
      var previous = svg.querySelector("#gloss-tree-annotations");
      if (previous) {
        previous.remove();
        svg.querySelectorAll("[data-tree-band]").forEach(function (el) { el.remove(); });
      }
      var shapes = c.editDoc.shapes?.filter(function (s) { return s?.treeAnchor; });
      if (draft && !shapes.some(function (s) { return s.id === draft.id; })) shapes.push(draft);
      if (!shapes?.length) return;
      var idx = index(c);
      var layer = draw(svg,"g",{ id:"gloss-tree-annotations","pointer-events":"none" });
      shapes.forEach(function (s) {
        if (draft && draft.id === s.id) s = draft;
        var t = idx?.byKey.get(s.treeAnchor.key);
        if (!matches(c,s,t)) return;
        var color = colors.find(function (v) { return v[0] === s.stroke; }) || colors[0];
        var sh = layout(c,t,String(s.label || ""),s.kind === "band",color[0],t.tree.radial && GlossRadial.options(s));
        if (!sh) return;
        var g = draw(layer,"g",{"data-tree-ink":t.key,"data-tree-kind":sh.kind});
        var polar = sh.polar;
        if (polar) g.setAttribute("data-tree-level-ink",polar.level);
        var paths = polar && t.node && GlossRadial.paths(polar);
        if (sh.kind === "band") {
          // Insert behind the first branch layer and all sample marks. A
          // transparent tint *over* the plot would change categorical colours.
          var branch = svg.querySelector('[data-gloss-el="'+ CSS.escape(sh.treeAnchor.branch) +'"]');
          var before = branch?.closest("[data-gloss-leaf]") || branch;
          var geometry = paths ? {d:paths.band} : {x:sh.x,y:sh.y,width:sh.w,height:sh.h,rx:sh.rx};
          if (before) before.before(draw(g,paths ? "path" : "rect",Object.assign(geometry,{"data-tree-band":t.key,
            "pointer-events":"none","fill-opacity":sh.fillOpacity,style:"stroke:none;fill:"+sh.fill })));
        }
        if (polar) {
          if (paths) draw(g,"path",{d:paths.arc,fill:"none",stroke:sh.stroke,"stroke-width":sh.strokeWidth,
            "stroke-linecap":"round","data-tree-arc":""});
          if (sh.label || t.tip) {
            var points = [sh.x,sh.y]+" "+[polar.kx,polar.ky]+" "+[sh.x2,sh.y2];
            var attrs = {points:points,fill:"none","stroke-linejoin":"round","stroke-linecap":"round"};
            draw(g,"polyline",Object.assign({stroke:"white","stroke-width":3.2},attrs));
            var leader = draw(g,"polyline",Object.assign({stroke:sh.stroke,"stroke-width":1.25},attrs));
            if (t.tip) arrow(layer,leader,color);
          }
        } else if (sh.kind !== "band") {
          var ln = draw(g,"line",{x1:sh.x,y1:sh.y,x2:sh.x2,y2:sh.y2,stroke:sh.stroke,
            "stroke-width":sh.strokeWidth,"stroke-linecap":"round"});
          if (sh.kind === "arrow") arrow(layer,ln,color);
        }
        if (sh.label) {
          var label = draw(g,"text",{x:sh.labelX,y:sh.labelY,"font-size":sh.fontSize,
            "font-family":"Arial, sans-serif","font-weight":600,fill:sh.stroke});
          label.textContent = sh.label;
          if (polar) {
            label.setAttribute("text-anchor","middle");
            label.addEventListener("pointerdown",function (ev) { drag(ev,c,svg,t,sh,false); });
          }
        }
        // Only the ink and label are clickable. The shaded area must not
        // block a nested fork, a sample, a comment pin or a brush gesture.
        g.addEventListener("click",function (ev) {
          if (!polar || ev.target.tagName !== "text") jump(c,t.key);
        });
      });
    }


    // Guides and handles only exist on the interactive stage, never in
    // the annotation shape or the SVG/PNG export.
    function interactive() {
      return state.uiMode === "review" && !state.panTool && !state.brushTool &&
        !state.commentTool && !state.calloutTool && !state.spacePressed;
    }

    function handles(c,svg,ui,draft) {
      if (!interactive() || !c.treeIndex?.trees?.some(function (tree) { return tree.radial; })) return;
      var idx = index(c), mark = state.selectedMark;
      var hover = state.hoveredClade, active = state.activeClade;
      var t = draft ? idx.byKey.get(draft.treeAnchor.key) :
        hover?.figId === c.figure_id ? idx.byKey.get(hover.nodeKey) :
        active?.figId === c.figure_id ? idx.byKey.get(active.nodeKey) :
        mark?.figId === c.figure_id ? idx.byMark.get(mark.elementId) : null;
      if (!t?.tree.radial) return;
      var b = bounds(c,t);
      if (!b) return;
      var p = t.tree.radial, sh = draft || current(c,t), color = sh?.stroke || colors[t.tip ? 2 : 0][0];
      var group = draw(ui,"g",{"data-tree-ui":t.key});
      if (!sh && t.node) {
        var arc = GlossRadial.paths(Object.assign({},p,b,{outer:b.radii[p.count]}));
        draw(group,"path",{d:arc.band,fill:"none",stroke:color,"stroke-width":1.2,"stroke-dasharray":"4 3"});
      }
      if (t.ring) {
        var cell = svg.querySelector('[data-gloss-el="'+CSS.escape(t.ring.id)+'"]');
        if (cell) {
          var outline = cell.cloneNode(false);
          outline.removeAttribute("data-gloss-el");
          outline.removeAttribute("id");
          outline.setAttribute("style","fill:none;stroke:"+color+";stroke-width:2;pointer-events:none");
          group.appendChild(outline);
        }
      }
      if (!draft && hover?.nodeKey === t.key && active?.nodeKey !== t.key) return;
      if (!sh) {
        // Give the user a starting grip before committing any ink.
        sh = layout(c,t,"",Boolean(t.node),color);
        if (t.tip && sh) draw(group,"polyline",{points:[sh.x,sh.y]+" "+[sh.x2,sh.y2],
          stroke:color,"stroke-width":1.25,"stroke-dasharray":"3 2",fill:"none"});
      }
      if (!sh?.polar) return;
      function grip(x,y,scope) {
        var handle = draw(group,"g",{"data-tree-grip":scope ? "scope" : "position",
          transform:"translate("+x+" "+y+")",style:"cursor:grab;touch-action:none;pointer-events:all"});
        draw(handle,"title",{}).textContent = scope ? "拖动以切换标注范围" : "拖动以移动文字或箭尾";
        draw(handle,"circle",{r:10,fill:"transparent",stroke:"none"});
        if (scope) draw(handle,"path",{d:"M0 -5L5 0L0 5L-5 0Z",fill:color,stroke:"white","stroke-width":1.5});
        else draw(handle,"circle",{r:3,fill:"white",stroke:color,"stroke-width":1.4});
        handle.onpointerdown = function (ev) {
          var shape = sh;
          if (!current(c,t)) {
            var form = document.querySelector('.tree-tools[data-tree-target="'+CSS.escape(t.key)+'"]');
            var ink = form?.querySelector('[data-tree-color][aria-pressed=true]')?.dataset.treeColor;
            shape = layout(c,t,form?.querySelector("input")?.value.trim() || "",Boolean(t.node),ink || color);
          }
          if (shape) drag(ev,c,svg,t,shape,scope);
        };
      }
      if (t.node && p.count) grip(sh.x2,sh.y2,true);
      if (sh.label || t.tip) {
        if (sh.label) draw(group,"rect",{x:sh.labelX-sh.polar.width/2-3,y:sh.labelY-sh.fontSize-1,
          width:sh.polar.width+6,height:sh.fontSize+6,rx:2,style:"fill:none;stroke:"+color+";stroke-width:0.8;stroke-dasharray:3 2"});
        grip(sh.x,sh.y,false);
      }
    }

    function drag(ev,c,svg,t,sh,scope) {
      if (!interactive() || !ev.isPrimary || ev.button!==0) return;
      var start = _clientToSvgPt(svg,ev.clientX,ev.clientY,true);
      if (!start) return;
      ev.stopPropagation();
      ev.preventDefault();
      hideHoverHud();
      var b = bounds(c,t), p = t.tree.radial, moved = false, draft = null;
      var source = current(c,t), pointer = ev.pointerId;
      svg.setPointerCapture(pointer);
      function move(e) {
        if (e.pointerId !== pointer || (!moved && Math.hypot(e.clientX-ev.clientX,e.clientY-ev.clientY)<3)) return;
        var pt = _clientToSvgPt(svg,e.clientX,e.clientY,true);
        if (!pt) return;
        moved=true;
        var opts = GlossRadial.options(sh), guide;
        if (scope) {
          var r = Math.hypot(pt.x-p.cx,pt.y-p.cy);
          opts.level = b.radii.reduce(function (best,radius,i) {
            return Math.abs(r-radius)<Math.abs(r-b.radii[best]) ? i : best;
          },0);
          guide = [p.cx,p.cy,pt.x,pt.y];
        } else {
          var x=(sh.label ? sh.labelX : sh.x)+pt.x-start.x;
          var y=(sh.label ? sh.labelY-sh.fontSize*0.34 : sh.y)+pt.y-start.y;
          var ax=Math.cos(b.mid), ay=Math.sin(b.mid), off=(y-p.cy)*ax-(x-p.cx)*ay;
          var snap = 6/Math.max(0.1,svg.getScreenCTM().a);
          if (!e.altKey && Math.abs(off)<snap) {
            x+=off*ay; y-=off*ax;
            guide=[p.cx,p.cy,x,y];
          } else if (!e.altKey) {
            for (var other of c.editDoc.shapes) {
              if (other.id===sh.id || !other.polar || !other.label) continue;
              var baseline = other.labelY-other.fontSize*0.34;
              if (Math.abs(baseline-y)<snap) { y=baseline; guide=[other.labelX,y,x,y]; break; }
            }
          }
          opts.position=[x,y];
        }
        var next=layout(c,t,sh.label,sh.kind==="band",sh.stroke,opts);
        var ui=svg.querySelector("#gloss-ui-overlay");
        if (!ui) return;
        ui.querySelector("[data-tree-guide]")?.remove();
        if (!next) {
          var hint = draw(ui,"text",{"data-tree-guide":"",x:Math.max(60,Math.min(c.widthPt-60,pt.x)),
            y:Math.max(16,pt.y-12),"font-size":10,"text-anchor":"middle",
            style:"fill:#9a3412;stroke:white;stroke-width:3;paint-order:stroke"});
          hint.textContent = "请拖到外圈旁的空白处";
          return;
        }
        draft=next;
        render(c,svg,draft);
        ui.querySelector("[data-tree-ui]")?.remove();
        if (guide) draw(ui,"line",{"data-tree-guide":"",x1:guide[0],y1:guide[1],x2:guide[2],y2:guide[3],
          stroke:"#a21caf","stroke-dasharray":"3 3","stroke-width":0.9});
        handles(c,svg,ui,draft);
      }
      function key(e) {
        if (e.key==="Escape") { e.stopPropagation(); e.preventDefault(); end(e); }
      }
      function end(e) {
        if (e.pointerId!=null && e.pointerId!==pointer) return;
        window.removeEventListener("pointermove",move);
        window.removeEventListener("pointerup",end);
        window.removeEventListener("pointercancel",end);
        window.removeEventListener("blur",end);
        window.removeEventListener("keydown",key,true);
        if (svg.hasPointerCapture(pointer)) svg.releasePointerCapture(pointer);
        var success=e.type==="pointerup", i=c.editDoc.shapes.indexOf(source);
        if (success && !moved && !source) draft=sh;
        if (success && !moved && source) {
          jump(c,t.key);
          if (!scope && sh.label) document.querySelector('.tree-tools[data-tree-target="'+CSS.escape(t.key)+'"] input')?.select();
          return;
        }
        if (success && draft && (i>=0 || !source) && JSON.stringify(source)!==JSON.stringify(draft)) {
          pushEditHistory(c);
          if (source) c.editDoc.shapes[i]=draft;
          else c.editDoc.shapes.push(draft);
          scheduleSaveCanvasEdits(c);
        }
        renderAll();
      }
      window.addEventListener("pointermove",move);
      window.addEventListener("pointerup",end);
      window.addEventListener("pointercancel",end);
      window.addEventListener("blur",end);
      window.addEventListener("keydown",key,true);
    }

    function ring(c,id) {
      var t = index(c)?.byMark.get(id);
      return t?.ring ? t : null;
    }

    return { selected:selected, tipMark:tipMark, tools:tools, bind:bind, render:render, overview:overview, jump:jump,
      handles:handles,ring:ring };
  })();
