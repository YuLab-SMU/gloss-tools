  // The IR defines membership. Angles come from the captured page, never
  // from row order or ggtree's pre-projection 'angle' column.
  var GlossRadial = (function () {
    var tau = Math.PI*2;
    function wrap(a) { return (a%tau+tau)%tau; }
    function delta(a,b) { return wrap(a-b+Math.PI)-Math.PI; }
    function at(p,r,a) { return [p.cx+r*Math.cos(a),p.cy+r*Math.sin(a)]; }
    function distance(p,x,y) { return Math.hypot(x-p.cx,y-p.cy); }
    function far(p,b) {
      return [b[(b[0]+b[2])/2 < p.cx ? 0 : 2], b[(b[1]+b[3])/2 < p.cy ? 1 : 3]];
    }

    // Read the actual vertices of the flat data polygons emitted by the
    // compiler. A rotated tile's bounding-box corner is NOT a point on it.
    function polygons(svg) {
      var out = new Map();
      for (var m of String(svg || "").matchAll(/<polygon\b[^>]*>/gi)) {
        var id = m[0].match(/\bdata-gloss-el=["']([^"']+)["']/);
        var pts = m[0].match(/\bpoints=["']([^"']+)["']/);
        if (id && pts && !/\btransform=/.test(m[0])) out.set(id[1],pts[1]);
      }
      return out;
    }

    function measure(p,tip,m,vertices) {
      var lo = Infinity, hi = -Infinity, left = Infinity, right = -Infinity;
      if (m.tag === "polygon" && vertices) {
        var pts = vertices.trim().split(/[\s,]+/).map(Number);
        if (pts.length < 6 || pts.length%2 || !pts.every(Number.isFinite)) return null;
        for (var i=0; i<pts.length; i+=2) {
          var r = distance(p,pts[i],pts[i+1]);
          var a = delta(Math.atan2(pts[i+1]-p.cy,pts[i]-p.cx),tip.angle);
          left = Math.min(a,left);
          right = Math.max(a,right);
          lo = Math.min(lo,r);
          hi = Math.max(hi,r);
        }
      } else if (m.tag === "circle") {
        var size = (m.bbox[2]-m.bbox[0])/2;
        lo = distance(p,m.center[0],m.center[1])-size;
        hi = lo+2*size;
        left = right = delta(Math.atan2(m.center[1]-p.cy,m.center[0]-p.cx),tip.angle);
      } else return null;
      if (lo < tip.radius+1 || hi-lo < 0.05 || Math.abs(left+right)/2 > p.step*0.15 ||
          right-left > p.step*1.12) return null;
      return { id:m.element_id, inner:lo, outer:hi };
    }

    function attach(tree,meta,lineage,svg,irLayers) {
      var b = tree.panelBox, tips = tree.tips, names = new Map();
      if (!b || !b.every(Number.isFinite) || tips.length < 2 || tips.length !== tree.nLeaves) return false;
      var p = { cx:(b[0]+b[2])/2, cy:(b[1]+b[3])/2, count:0, obstacles:[] };
      for (var tip of tips) {
        var box = meta[tip.branch].bbox;
        var [x,y] = far(p,box);
        var r = distance(p,x,y);
        // Require a radial stem, not merely a polar panel with an unrelated tree.
        if (!Number.isFinite(r) || r < 0.5 || x < b[0]-1 || x > b[2]+1 || y < b[1]-1 || y > b[3]+1 ||
            Math.abs(Math.abs(x-p.cx)*(box[3]-box[1])-Math.abs(y-p.cy)*(box[2]-box[0]))/r > 0.25 ||
            names.has(tip.name)) return false;
        Object.assign(tip,{x:x,y:y,radius:r,angle:wrap(Math.atan2(y-p.cy,x-p.cx)),rings:[],labelRadius:r+4});
        names.set(tip.name,tip);
      }
      tips.sort(function (a,b) { return a.angle-b.angle; });
      var gaps = tips.map(function (v,i) { return wrap(tips[(i+1)%tips.length].angle-v.angle); });
      var sorted = gaps.slice().sort(function (a,b) { return a-b; });
      p.step = sorted[Math.floor((gaps.length-1)/2)];
      if (sorted[0] < 0.0001) return false;
      var fields = new Map(), columns = new Map();
      (irLayers || []).forEach(function (lyr) {
        var aes = lyr?.aes;
        if (!aes) return;
        var fill = Object.keys(aes).find(function (k) { return /^(fill|colou?r)(_|$)/.test(k); });
        var x = String(aes.x || "").replace(/^new_/,"");
        if (/Tile|Rect/i.test(lyr.geom) && x && !/^(x|x?tmp)$/i.test(x)) columns.set(String(lyr.layer_id),x);
        var key = /Col|Bar/i.test(lyr.geom) ? x : String(aes[fill] || aes.size || x).replace(/^new_/,"");
        if (key && !/^(x|x?tmp|y)$/i.test(key)) fields.set(String(lyr.layer_id),key);
      });
      var layers = new Map(), tracks = new Map(), polys = polygons(svg);
      lineage.forEach(function (ln) {
        if (ln && ln.layer_id != null && (!tree.panelId || !ln.panel_id || tree.panelId === ln.panel_id))
          layers.set(ln.leaf_id,ln.layer_id);
      });
      Object.values(meta).forEach(function (m) {
        if (!m?.bbox || !m.center) return;
        if (/^(guide_|plot_)/.test(m.semantic_role)) { p.obstacles.push(m.bbox); return; }
        if (!layers.has(m.leaf_id) || !m.row) return;
        if (m.tag === "text") {
          var v = names.get(m.text);
          if (v && v.nodeId === String(m.row.node)) v.labelRadius = Math.max(v.labelRadius,distance(p,...far(p,m.bbox)));
          return;
        }
        if (m.semantic_role !== "data_mark" || !/^(polygon|circle)$/.test(m.tag)) return;
        // Join only an exact, unique sample name that also agrees with the
        // drawn angle. A visit count can be the primary token of a bar.
        var matches = new Set();
        Object.entries(m.row).forEach(function (pair) {
          if (!/^(?:_.*|[xy]|angle|x?tmp|new_.*)$/i.test(pair[0]) && names.has(pair[1])) matches.add(pair[1]);
        });
        if (matches.size !== 1) return;
        var t = names.get(matches.values().next().value);
        var ring = measure(p,t,m,polys.get(m.element_id));
        if (!ring) return;
        var layer = String(layers.get(m.leaf_id));
        var key = fields.get(layer), column = columns.get(layer);
        var category = column && m.row[column];
        if (key && Object.hasOwn(m.row,key)) { ring.field = category || key; ring.value = String(m.row[key]); }
        // geom_fruit can map a whole heat map to one layer. Separate its
        // columns, then sort by measured radius, never by category name.
        var id = JSON.stringify([layer,category]);
        if (!tracks.has(id)) tracks.set(id,{ inner:ring.inner, outer:ring.outer, marks:[] });
        var track = tracks.get(id);
        track.inner = Math.min(track.inner,ring.inner);
        track.outer = Math.max(track.outer,ring.outer);
        track.marks.push([t,ring]);
      });
      var ordered = Array.from(tracks.values()).sort(function (a,b) { return a.inner-b.inner; });
      ordered.forEach(function (track,i) {
        // Overplotted layers cannot be treated as nested rings.
        if (track.inner < ordered[i-1]?.outer-0.1 || track.outer > ordered[i+1]?.inner+0.1) return;
        var distinct = new Set(track.marks.map(function (pair) { return pair[0]; }));
        if (distinct.size !== track.marks.length) return;
        p.count++;
        track.marks.forEach(function (pair) {
          pair[1].level = p.count;
          pair[0].rings.push(pair[1]);
        });
      });
      p.extent = ordered.reduce(function (r,track) { return Math.max(r,track.outer); },0);
      tips.forEach(function (v) {
        p.extent = Math.max(p.extent,v.labelRadius,...v.rings.map(function (ring) { return ring.outer; }));
      });
      tree.radial = p;
      return true;
    }

    // Cut the circle in the gap just before the first member. Cap both
    // half-gaps on a fan so its empty wedge remains empty, even at the root.
    function sector(tree,rows,node) {
      var p = tree.radial, tips = tree.tips, n = tips.length, wanted = new Set(rows);
      if (!rows.length || wanted.size !== rows.length || (node && ![node.cx,node.cy].every(Number.isFinite))) return null;
      var start = -1, gap = 0;
      for (var i=0;i<n;i++) {
        var prev = tips[(i+n-1)%n];
        if (!wanted.has(tips[i]) || (rows.length !== n && wanted.has(prev))) continue;
        var d = wrap(tips[i].angle-prev.angle);
        if (d > gap) { start=i; gap=d; }
      }
      if (start < 0) return null;
      var first = tips[start], last = first, span = 0;
      var inner = node ? distance(p,node.cx,node.cy) : first.radius;
      var radii = [0], labels = 0, next = [];
      for (var j=0;j<rows.length;j++) {
        var t = tips[(start+j)%n];
        if (!wanted.has(t) || t.radius+0.1 < inner) return null;
        span += wrap(t.angle-last.angle);
        last = t;
        radii[0] = Math.max(radii[0],t.radius+4);
        labels = Math.max(labels,t.labelRadius);
        t.rings.forEach(function (ring) {
          next[ring.level-1] = Math.min(next[ring.level-1] || Infinity,ring.inner);
          radii[ring.level] = Math.max(radii[ring.level] || 0,ring.outer+3);
        });
      }
      var after = wrap(tips[(start+rows.length)%n].angle-last.angle);
      var a = first.angle-Math.min(p.step,gap)/2;
      var z = first.angle+span+Math.min(p.step,after)/2;
      var mid = rows.length === n && z-a > tau-0.001 ? 0 : first.angle+span/2;
      if (node && inner > 1 && wrap(Math.atan2(node.cy-p.cy,node.cx-p.cx)-a) > z-a+0.001) return null;
      if (!p.count) radii[0] = Math.max(radii[0],labels+3);
      for (var k=1;k<=p.count;k++) radii[k] = Math.max(radii[k-1],radii[k] || 0);
      // Keep the arc in the gutter when the next track starts very close.
      next.forEach(function (r,i) { radii[i] = Math.min(radii[i],r-1); });
      return { start:a, end:z, inner:Math.max(0,inner-3), mid:mid, radii:radii,
        extent:Math.max(labels,radii[p.count]) };
    }

    // Two arcs give the full circle a real midpoint instead of a zero-length arc.
    function paths(p) {
      function arc(r,a,b,cmd) {
        var sweep = a < b ? 1 : 0;
        var part = "A"+r+" "+r+" 0 0 "+sweep+" ";
        return cmd+at(p,r,a)+" "+part+at(p,r,(a+b)/2)+" "+part+at(p,r,b);
      }
      var outer = arc(p.outer,p.start,p.end,"M");
      var back = p.inner ? arc(p.inner,p.end,p.start,"L") : "L"+p.cx+","+p.cy;
      return { arc:outer, band:outer+" "+back+"Z" };
    }

    function labelBox(x,y,w) { return [x-w/2-3,y-8,x+w/2+3,y+8]; }

    // Work in page points. The first segment follows the sample's own
    // radius, even after the user pulls the text aside.
    function layout(c,t,b,sh,opts) {
      var p = t.tree.radial, a = b.mid, tip = t.tip;
      var level = tip ? (t.ring?.level || 0) : (opts.level ?? p.count);
      if (!Number.isInteger(level) || level < 0 || level > p.count) return null;
      var outer = b.radii[level], r = tip ? (t.ring ? t.ring.outer+1 : tip.labelRadius+1) : outer;
      if (!(outer > b.inner)) return null;
      var end = at(p,r,a);
      var knee = at(p,Math.max(b.extent+6,r+7),a);
      var polar = sh.polar = { cx:p.cx,cy:p.cy,start:b.start,end:b.end,inner:b.inner,outer:outer,
        level:level,kx:knee[0],ky:knee[1] };
      sh.kind = tip ? "arrow" : sh.fillOpacity ? "band" : "line";
      sh.strokeWidth = tip ? 1.45 : 1.85;
      sh.x2 = end[0]; sh.y2 = end[1];
      sh.x = knee[0]; sh.y = knee[1];
      if (!tip && !sh.label) return sh;
      var width = 0, x, y;
      var obstacles = p.obstacles.slice();
      if (sh.label) {
        var pen = document.createElement("canvas").getContext("2d");
        pen.font = "600 " + sh.fontSize + "px Arial, sans-serif";
        width = Math.ceil(pen.measureText(sh.label).width);
        polar.width = width;
      }
      c.editDoc.shapes.forEach(function (other) {
        if (other.treeAnchor?.key !== t.key && other.polar && other.label)
          obstacles.push(labelBox(other.labelX,other.labelY-other.fontSize*0.34,other.polar.width));
      });
      function fits(x,y) {
        var box = labelBox(x,y,width);
        if (box[0]<2 || box[2]>c.widthPt-2 || box[1]<2 || box[3]>c.heightPt-2) return false;
        var dx = Math.max(0,Math.abs(x-p.cx)-width/2-3), dy = Math.max(0,Math.abs(y-p.cy)-8);
        return Math.hypot(dx,dy) >= p.extent+4 &&
          (x-p.cx)*Math.cos(a)+(y-p.cy)*Math.sin(a) >= b.extent+6 &&
          !obstacles.some(function (o) { return box[0]<o[2]+4 && box[2]>o[0]-4 && box[1]<o[3]+4 && box[3]>o[1]-4; });
      }
      if (opts.position) {
        [x,y] = opts.position;
        if (![x,y].every(Number.isFinite) || !fits(x,y)) return null;
        polar.manual = true;
      } else {
        // Prefer short leaders and upright text. Search tangentially on
        // either side of the radial before increasing the clearance.
        for (var dr=0;dr<=60 && x===undefined;dr+=10) {
          var centre = at(p,Math.max(b.extent,p.extent)+22+dr,a);
          var dx = Math.abs(Math.cos(a)) > 0.32 ? Math.sign(Math.cos(a))*width/2 : 0;
          for (var j=0;j<=22;j++) {
            var offset = Math.ceil(j/2)*(j%2 ? 1 : -1)*10;
            var xx = centre[0]+dx-offset*Math.sin(a), yy = centre[1]+offset*Math.cos(a);
            if (fits(xx,yy)) { x=xx; y=yy; break; }
          }
        }
        if (x===undefined) return null;
      }
      if (sh.label) {
        sh.labelX=x; sh.labelY=y+sh.fontSize*0.34;
        // End the leader just short of the nearest text edge.
        var vx = knee[0]-x, vy = knee[1]-y;
        var frac = 1/Math.max(1,Math.abs(vx)/(width/2+4),Math.abs(vy)/8);
        sh.x=x+vx*frac; sh.y=y+vy*frac;
      } else { sh.x=x; sh.y=y; }
      return sh;
    }

    function options(sh) {
      var opts = {level:sh?.polar?.level};
      if (sh?.polar?.manual) opts.position = sh.label ? [sh.labelX,sh.labelY-sh.fontSize*0.34] : [sh.x,sh.y];
      return opts;
    }
    return { attach:attach, sector:sector, paths:paths, at:at, layout:layout, options:options };
  })();
