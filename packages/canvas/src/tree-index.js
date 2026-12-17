  /* Unified Read-Only Tree & Dendrogram Structural Index (phylogeny + heatmap dendrograms).
   * Resolves full descendant closures, phylogeny subtree branch elements (H+V), viewport clipping
   * (`viewClade`), and read-only coordinate healing for mirrored ComplexHeatmap/pheatmap dendrograms. */
  function buildTreeIndex(am, elements, leaves, tables, elMeta, primaryRawTid, widthPt, heightPt, origSvg) {
    var empty = { trees: [], byTreeId: {}, byNodeKey: {}, elToNodeKey: {} };
    var ir = (am && am.ir) || {};
    var rawTrees = ir.trees || [];
    if (!Array.isArray(rawTrees) || !rawTrees.length) return empty;

    var panels = ir.panels || [];
    var irLayers = ir.layers || [];
    var lineage = (am && am.lineage) || [];
    var els = Array.isArray(elements) ? elements : [];

    // Pre-index heatmap cell centers once (used to verify/heal row & col dendrogram orientation)
    var rowCenterY = {}, colCenterX = {};
    var cellXSum = 0, cellYSum = 0, cellCnt = 0;
    var hasDend = rawTrees.some(function (t) { return t && t.kind !== "phylogeny" && !t.table_id; });
    if (hasDend) {
      Object.keys(elMeta || {}).forEach(function (eid) {
        var em = elMeta[eid];
        if (!em || em.semantic_role !== "data_mark" || !em.center) return;
        if (em.row_label && rowCenterY[em.row_label] === undefined) rowCenterY[em.row_label] = em.center[1];
        if (em.col_label && colCenterX[em.col_label] === undefined) colCenterX[em.col_label] = em.center[0];
        if (em.row_label && em.col_label) {
          cellXSum += em.center[0];
          cellYSum += em.center[1];
          cellCnt++;
        }
      });
    }
    var avgCellX = cellCnt ? (cellXSum / cellCnt) : null;
    var avgCellY = cellCnt ? (cellYSum / cellCnt) : null;

    var out = { trees: [], byTreeId: {}, byNodeKey: {}, elToNodeKey: {} };

    function resolveMembersFull(tr, nd) {
      if (Array.isArray(nd.member_labels) && nd.member_labels.length) {
        return nd.member_labels.map(function (x) { return String(x); }).filter(Boolean);
      }
      if (Array.isArray(nd.member_indices) && nd.member_indices.length) {
        var tid = (tr.table_id && tables[tr.table_id]) ? tr.table_id : primaryRawTid;
        var tbl = tid ? tables[tid] : null;
        if (tbl && tbl.rows) {
          var res = [];
          nd.member_indices.forEach(function (idx1) {
            var r = tbl.rows[Number(idx1) - 1];
            if (!r) return;
            var labelCol = Object.keys(r).find(function (k) {
              if (isInternalGeomCol(k) || !r[k]) return false;
              var sv = String(r[k]).trim();
              return sv && sv !== "NA" && !isFinite(Number(sv));
            });
            if (labelCol && r[labelCol]) res.push(String(r[labelCol]));
          });
          if (res.length) return res;
        }
        return nd.member_indices.map(function (i) { return "项#" + i; });
      }
      return [];
    }

    rawTrees.forEach(function (tr, tIdx) {
      if (!tr || !Array.isArray(tr.nodes) || !tr.nodes.length) return;
      var treeId = String(tr.tree_id || ("T" + (tIdx + 1)));
      var kind = String(tr.kind || (tr.table_id ? "phylogeny" : "dendrogram"));
      var axis = String(tr.axis || (kind === "phylogeny" ? "tip" : "row"));
      var tableId = tr.table_id || primaryRawTid || null;

      var rawNodes = tr.nodes.filter(function (nd) { return nd && nd.node_id !== undefined && nd.node_id !== null; });
      var rawById = {};
      var parentById = {};
      var childrenById = {};
      rawNodes.forEach(function (nd) {
        var nid = String(nd.node_id);
        rawById[nid] = nd;
        if (nd.parent_id !== undefined && nd.parent_id !== null && String(nd.parent_id) !== nid) {
          parentById[nid] = String(nd.parent_id);
        }
        var ch = Array.isArray(nd.children) ? nd.children.map(String) : [];
        childrenById[nid] = ch;
        ch.forEach(function (cid) {
          if (cid !== nid && !parentById[cid]) parentById[cid] = nid;
        });
      });

      var rootId = (tr.root_node_id !== undefined && tr.root_node_id !== null && rawById[String(tr.root_node_id)])
        ? String(tr.root_node_id)
        : null;
      if (!rootId) {
        var bestR = null, bestN = -1;
        rawNodes.forEach(function (nd) {
          var nid = String(nd.node_id);
          var nm = Number(nd.n_members || (nd.member_labels && nd.member_labels.length) || 0);
          if (nm > bestN) { bestN = nm; bestR = nid; }
        });
        rootId = bestR;
      }

      // Compute full strict-descendant closure for every internal node
      var descMemo = {};
      function getStrictDesc(nid, guard) {
        if (descMemo[nid]) return descMemo[nid];
        var g = guard || {};
        if (g[nid]) return [];
        g[nid] = true;
        var acc = [];
        var seen = {};
        (childrenById[nid] || []).forEach(function (cid) {
          if (!seen[cid]) { seen[cid] = true; acc.push(cid); }
          if (rawById[cid]) {
            getStrictDesc(cid, g).forEach(function (sub) {
              if (!seen[sub]) { seen[sub] = true; acc.push(sub); }
            });
          }
        });
        delete g[nid];
        descMemo[nid] = acc;
        return acc;
      }

      // Per-node coordinates, viewport visibility, and branch bindings
      var nodeCoords = {};       // nid -> [cx, cy]
      var nodeInView = {};       // nid -> boolean
      var nodeSubtreeEids = {};  // nid -> [eid, ...]
      var tips = [], polar = false;
      var healed = false;

      if (kind === "phylogeny") {
        var panel = panels.find(function (p) { return p && tr.panel_id && p.panel_id === tr.panel_id; }) || panels[0] || null;
        var pBox = (panel && Array.isArray(panel.bbox_pt) && panel.bbox_pt.length === 4) ? panel.bbox_pt : null;

        polar = /^(CoordPolar|CoordRadial)$/i.test(panel?.coord || "");
        // Match StatTreeHorizontal / StatTreeVertical layers belonging to this tree's table/panel
        var hLayerIds = {}, vLayerIds = {};
        irLayers.forEach(function (lyr) {
          if (!lyr) return;
          var st = String(lyr.stat || "") + "::" + String(lyr.semantic_key || "");
          var isH = /TreeHorizontal/i.test(st);
          var isV = /TreeVertical/i.test(st);
          if (!isH && !isV) return;
          if (tr.table_id && lyr.raw_table && String(lyr.raw_table) !== String(tr.table_id)) return;
          if (isH) hLayerIds[String(lyr.layer_id)] = true;
          if (isV) vLayerIds[String(lyr.layer_id)] = true;
        });
        var hLeafIds = {}, vLeafIds = {};
        lineage.forEach(function (ln) {
          if (!ln || !ln.leaf_id || ln.layer_id === null || ln.layer_id === undefined) return;
          if (tr.panel_id && ln.panel_id && String(ln.panel_id) !== String(tr.panel_id)) return;
          var lidStr = String(ln.layer_id);
          if (hLayerIds[lidStr]) hLeafIds[ln.leaf_id] = true;
          if (vLayerIds[lidStr]) vLeafIds[ln.leaf_id] = true;
        });

        // Map every node_id (tip OR internal) to its horizontal & vertical SVG branch elements
        var nodeBranchMap = {}; // nid -> { h: [], v: [] }
        els.forEach(function (el) {
          if (!el || !el.element_id || !el.leaf_id) return;
          var isH = Boolean(hLeafIds[el.leaf_id]);
          var isV = Boolean(vLeafIds[el.leaf_id]);
          if (!isH && !isV) return;
          var em = elMeta[el.element_id];
          var rnid = (em && em.row && em.row.node !== undefined && em.row.node !== null && String(em.row.node).trim() !== "")
            ? String(em.row.node).trim()
            : (el.built_row_id !== undefined && el.built_row_id !== null ? String(el.built_row_id).trim() : "");
          if (!rnid) return;
          if (!nodeBranchMap[rnid]) nodeBranchMap[rnid] = { h: [], v: [] };
          if (isH) nodeBranchMap[rnid].h.push(el.element_id);
          if (isV) nodeBranchMap[rnid].v.push(el.element_id);
          // Bind internal branch segments directly to their owning clade node!
          var isTipRow = em && em.row && String(em.row.isTip || "").toUpperCase() === "TRUE";
          if (!isTipRow && rawById[rnid]) {
            out.elToNodeKey[el.element_id] = treeId + "::" + rnid;
          }
        });

        // Use only the horizontal branch belonging to this tree and this
        // tip row. A vertical segment belongs to the same row but spans
        // several tips, so its centre cannot anchor an arrow or a band.
        Object.keys(nodeBranchMap).forEach(function (id) {
          var ids = nodeBranchMap[id].h;
          if (ids.length !== 1) return;
          var em = elMeta[ids[0]], row = em && em.row;
          if (!row || !/^true$/i.test(row.isTip) || !row.label || !em.bbox || !em.center ||
              (!polar && Math.abs(em.bbox[1] - em.bbox[3]) > 0.1)) return;
          tips.push({ key: treeId + "::tip:" + id, branch: ids[0], name: String(row.label),
            nodeId: id, y: em.center[1], x: em.bbox[2] });
        });

        rawNodes.forEach(function (nd) {
          var nid = String(nd.node_id);
          var mp = nd.merge_pt;
          var validPt = Array.isArray(mp) && mp.length === 2 && isFinite(Number(mp[0])) && isFinite(Number(mp[1]));
          var cx = validPt ? Number(mp[0]) : NaN;
          var cy = validPt ? Number(mp[1]) : NaN;
          nodeCoords[nid] = validPt ? [cx, cy] : null;
          var inView = validPt && nd.clipped_out !== true;
          if (inView && pBox) {
            inView = cx >= pBox[0] - 2.5 && cx <= pBox[2] + 2.5 && cy >= pBox[1] - 2.5 && cy <= pBox[3] + 2.5;
          } else if (inView && widthPt && heightPt) {
            inView = cx >= -2 && cx <= widthPt + 2 && cy >= -2 && cy <= heightPt + 2;
          }
          nodeInView[nid] = inView;

          // Subtree branches = incoming horizontal stem of nid + ALL H & V branches of strict descendants
          var bSet = {};
          var ownB = nodeBranchMap[nid];
          if (ownB) ownB.h.forEach(function (eid) { bSet[eid] = true; });
          getStrictDesc(nid).forEach(function (did) {
            var db = nodeBranchMap[did];
            if (!db) return;
            db.h.forEach(function (eid) { bSet[eid] = true; });
            db.v.forEach(function (eid) { bSet[eid] = true; });
          });
          nodeSubtreeEids[nid] = Object.keys(bSet);
        });
      } else {
        // Heatmap dendrogram (ComplexHeatmap / pheatmap): validate & heal mirrored/OOB merge_pt from actual dendrogram SVG leaf
        var dEls = tr.leaf_id
          ? els.filter(function (e) {
              return e && e.leaf_id === tr.leaf_id &&
                isFinite(Number(e.bbox_x0)) && isFinite(Number(e.bbox_y0)) &&
                isFinite(Number(e.bbox_x1)) && isFinite(Number(e.bbox_y1));
            })
          : [];
        var dendBox = null;
        if (dEls.length) {
          var dx0 = Infinity, dy0 = Infinity, dx1 = -Infinity, dy1 = -Infinity;
          dEls.forEach(function (e) {
            var x0 = Number(e.bbox_x0), y0 = Number(e.bbox_y0), x1 = Number(e.bbox_x1), y1 = Number(e.bbox_y1);
            if (x0 < dx0) dx0 = x0; if (x1 < dx0) dx0 = x1;
            if (x0 > dx1) dx1 = x0; if (x1 > dx1) dx1 = x1;
            if (y0 < dy0) dy0 = y0; if (y1 < dy0) dy0 = y1;
            if (y0 > dy1) dy1 = y0; if (y1 > dy1) dy1 = y1;
          });
          if (isFinite(dx0) && isFinite(dy0)) dendBox = [dx0, dy0, dx1, dy1];
        }

        // Reconstruct topology-exact fork positions in SVG space when dendrogram leaf geometry exists
        var reconCoords = {};
        var reconChildPos = {};
        var leafEdge = null, rootEdge = null;
        if (dendBox && rootId && rawById[rootId]) {
          var rootNd = rawById[rootId];
          var leafOrder = Array.isArray(rootNd.member_indices) ? rootNd.member_indices : [];
          var leafLbls = Array.isArray(rootNd.member_labels) ? rootNd.member_labels : [];
          var nL = Math.max(leafOrder.length, leafLbls.length);
          var maxH = 0;
          rawNodes.forEach(function (nd) {
            var h = Number(nd.height);
            if (isFinite(h) && h > maxH) maxH = h;
          });
          if (maxH <= 1e-9) maxH = 1;

          if (axis === "row") {
            var nAtLeft = 0, nAtRight = 0;
            dEls.forEach(function (e) {
              if (Math.abs(Number(e.bbox_x0) - dendBox[0]) < 0.8 || Math.abs(Number(e.bbox_x1) - dendBox[0]) < 0.8) nAtLeft++;
              if (Math.abs(Number(e.bbox_x0) - dendBox[2]) < 0.8 || Math.abs(Number(e.bbox_x1) - dendBox[2]) < 0.8) nAtRight++;
            });
            var bodyRight = avgCellX !== null ? (avgCellX > (dendBox[0] + dendBox[2]) * 0.5) : (nAtRight >= nAtLeft);
            leafEdge = bodyRight ? dendBox[2] : dendBox[0];
            rootEdge = bodyRight ? dendBox[0] : dendBox[2];
          } else {
            var nAtTop = 0, nAtBot = 0;
            dEls.forEach(function (e) {
              if (Math.abs(Number(e.bbox_y0) - dendBox[1]) < 0.8 || Math.abs(Number(e.bbox_y1) - dendBox[1]) < 0.8) nAtTop++;
              if (Math.abs(Number(e.bbox_y0) - dendBox[3]) < 0.8 || Math.abs(Number(e.bbox_y1) - dendBox[3]) < 0.8) nAtBot++;
            });
            var bodyBelow = avgCellY !== null ? (avgCellY > (dendBox[1] + dendBox[3]) * 0.5) : (nAtBot >= nAtTop);
            leafEdge = bodyBelow ? dendBox[3] : dendBox[1];
            rootEdge = bodyBelow ? dendBox[1] : dendBox[3];
          }

          if (nL >= 2) {
            var leafPosMap = {};
            var cellCenterMap = axis === "row" ? rowCenterY : colCenterX;
            var span0 = axis === "row" ? dendBox[1] : dendBox[0];
            var span1 = axis === "row" ? dendBox[3] : dendBox[2];
            // Check whether rendered cell centers reverse leaf order vs dendBox
            var matchedCellCoords = [];
            for (var li0 = 0; li0 < leafLbls.length; li0++) {
              var cc = cellCenterMap[String(leafLbls[li0])];
              if (cc !== undefined && isFinite(cc)) matchedCellCoords.push({ idx: li0, pos: cc });
            }
            var useExactCells = matchedCellCoords.length === nL && leafOrder.length === nL;
            var isRevOrder = matchedCellCoords.length >= 2 &&
              matchedCellCoords[0].pos > matchedCellCoords[matchedCellCoords.length - 1].pos;

            for (var li = 0; li < nL; li++) {
              var lKey = leafOrder[li] !== undefined ? ("leaf:" + String(leafOrder[li])) : ("leaf_pos:" + li);
              var pVal;
              if (useExactCells && cellCenterMap[String(leafLbls[li])] !== undefined) {
                pVal = cellCenterMap[String(leafLbls[li])];
              } else {
                var frac = li / (nL - 1);
                pVal = isRevOrder ? (span1 - frac * (span1 - span0)) : (span0 + frac * (span1 - span0));
              }
              leafPosMap[lKey] = pVal;
            }

            var posMemo = {};
            function calcPos(cid, guard) {
              if (posMemo[cid] !== undefined) return posMemo[cid];
              if (leafPosMap[cid] !== undefined) { posMemo[cid] = leafPosMap[cid]; return posMemo[cid]; }
              var g = guard || {};
              if (g[cid]) return (span0 + span1) * 0.5;
              g[cid] = true;
              var nd = rawById[cid];
              var val = (span0 + span1) * 0.5;
              if (nd) {
                var ch = childrenById[cid] || [];
                if (ch.length >= 2) {
                  var sum = 0;
                  ch.forEach(function (sub) { sum += calcPos(sub, g); });
                  val = sum / ch.length;
                } else if (Array.isArray(nd.member_indices) && nd.member_indices.length) {
                  var ms = 0, mc = 0;
                  nd.member_indices.forEach(function (mi) {
                    var lp = leafPosMap["leaf:" + String(mi)];
                    if (lp !== undefined) { ms += lp; mc++; }
                  });
                  if (mc) val = ms / mc;
                }
              }
              delete g[cid];
              posMemo[cid] = val;
              return val;
            }

            rawNodes.forEach(function (nd) {
              var nid = String(nd.node_id);
              var pAxis = calcPos(nid);
              var h = Number(nd.height);
              var hFrac = isFinite(h) ? Math.max(0, Math.min(1, h / maxH)) : 0;
              var hPos = leafEdge + (rootEdge - leafEdge) * hFrac;
              reconCoords[nid] = axis === "row" ? [hPos, pAxis] : [pAxis, hPos];
              var ch = childrenById[nid] || [];
              reconChildPos[nid] = ch.map(function (c) { return calcPos(c); });
            });
          }
        }

        // Decide whether existing merge_pt is valid or mirrored/OOB
        var useRecon = false;
        if (dendBox && Object.keys(reconCoords).length) {
          var nOob = 0, nValid = 0, rawAxisErr = 0, reconCheckCnt = 0;
          rawNodes.forEach(function (nd) {
            var nid = String(nd.node_id);
            var mp = nd.merge_pt;
            if (!Array.isArray(mp) || mp.length !== 2 || !isFinite(Number(mp[0])) || !isFinite(Number(mp[1]))) return;
            nValid++;
            var rx = Number(mp[0]), ry = Number(mp[1]);
            if (rx < dendBox[0] - 4 || rx > dendBox[2] + 4 || ry < dendBox[1] - 4 || ry > dendBox[3] + 4) {
              nOob++;
            }
            if (reconCoords[nid]) {
              rawAxisErr += axis === "row" ? Math.abs(ry - reconCoords[nid][1]) : Math.abs(rx - reconCoords[nid][0]);
              reconCheckCnt++;
            }
          });
          var rootRaw = rootId && rawById[rootId] && rawById[rootId].merge_pt;
          var rootOnLeafSide = false;
          if (Array.isArray(rootRaw) && rootRaw.length === 2 && leafEdge !== null && rootEdge !== null) {
            var rCoord = axis === "row" ? Number(rootRaw[0]) : Number(rootRaw[1]);
            rootOnLeafSide = Math.abs(rCoord - leafEdge) < Math.abs(rCoord - rootEdge);
          }
          var leafSpan = Math.max(10, axis === "row" ? (dendBox[3] - dendBox[1]) : (dendBox[2] - dendBox[0]));
          if (!nValid || nOob > nValid * 0.15 || rootOnLeafSide || (reconCheckCnt && (rawAxisErr / reconCheckCnt) > leafSpan * 0.18)) {
            useRecon = true;
            healed = true;
          }
        }

        rawNodes.forEach(function (nd) {
          var nid = String(nd.node_id);
          var pt = null;
          if (useRecon && reconCoords[nid]) {
            pt = reconCoords[nid];
          } else if (Array.isArray(nd.merge_pt) && nd.merge_pt.length === 2 && isFinite(Number(nd.merge_pt[0])) && isFinite(Number(nd.merge_pt[1]))) {
            pt = [Number(nd.merge_pt[0]), Number(nd.merge_pt[1])];
          } else if (reconCoords[nid]) {
            pt = reconCoords[nid];
          }
          nodeCoords[nid] = pt;
          var inView = Boolean(pt);
          if (inView && widthPt && heightPt) {
            inView = pt[0] >= -2 && pt[0] <= widthPt + 2 && pt[1] >= -2 && pt[1] <= heightPt + 2;
          }
          nodeInView[nid] = inView;
        });

        // Bind dendrogram SVG segments (<line> / <polyline>) to internal nodes for subtree highlighting & click-on-branch
        if (dEls.length && leafEdge !== null && rootEdge !== null) {
          var ownEids = {};
          rawNodes.forEach(function (nd) { ownEids[String(nd.node_id)] = []; });
          var hasPoly = dEls.some(function (e) { return e.tag === "polyline"; });

          if (hasPoly) {
            // pheatmap: 1 U-bracket <polyline> per internal node
            dEls.forEach(function (e) {
              var ex0 = Number(e.bbox_x0), ey0 = Number(e.bbox_y0), ex1 = Number(e.bbox_x1), ey1 = Number(e.bbox_y1);
              var px = axis === "row" ? (leafEdge > rootEdge ? ex0 : ex1) : (ex0 + ex1) * 0.5;
              var py = axis === "row" ? (ey0 + ey1) * 0.5 : (leafEdge > rootEdge ? ey0 : ey1);
              var bestId = null, bestD = 8.0;
              rawNodes.forEach(function (nd) {
                var nid = String(nd.node_id);
                var pt = nodeCoords[nid];
                if (!pt) return;
                var d = Math.hypot(pt[0] - px, pt[1] - py);
                if (d < bestD) { bestD = d; bestId = nid; }
              });
              if (bestId) {
                ownEids[bestId].push(e.element_id);
                out.elToNodeKey[e.element_id] = treeId + "::" + bestId;
              }
            });
          } else {
            // ComplexHeatmap: bucket internal nodes by height coordinate for O(N) segment matching
            var nodeBuckets = {};
            rawNodes.forEach(function (nd) {
              var nid = String(nd.node_id);
              var pt = nodeCoords[nid];
              if (!pt) return;
              var hKey = Math.round((axis === "row" ? pt[0] : pt[1]) * 0.5);
              if (!nodeBuckets[hKey]) nodeBuckets[hKey] = [];
              var cp = reconChildPos[nid];
              var cMin = (cp && cp.length) ? Math.min.apply(null, cp) : (axis === "row" ? pt[1] : pt[0]);
              var cMax = (cp && cp.length) ? Math.max.apply(null, cp) : (axis === "row" ? pt[1] : pt[0]);
              nodeBuckets[hKey].push({ nid: nid, cx: pt[0], cy: pt[1], cMin: cMin, cMax: cMax });
            });
            dEls.forEach(function (e) {
              var ex0 = Number(e.bbox_x0), ey0 = Number(e.bbox_y0), ex1 = Number(e.bbox_x1), ey1 = Number(e.bbox_y1);
              var isCross = axis === "row" ? (Math.abs(ex1 - ex0) < 0.35) : (Math.abs(ey1 - ey0) < 0.35);
              var hRef;
              if (isCross) {
                hRef = axis === "row" ? ex0 : ey0;
              } else {
                hRef = axis === "row"
                  ? (leafEdge > rootEdge ? ex0 : ex1)
                  : (leafEdge > rootEdge ? ey0 : ey1);
              }
              var baseB = Math.round(hRef * 0.5);
              var bestId = null, bestScore = 3.2;
              for (var db = -1; db <= 1; db++) {
                var arr = nodeBuckets[baseB + db];
                if (!arr) continue;
                for (var bi = 0; bi < arr.length; bi++) {
                  var cand = arr[bi];
                  var dh = Math.abs(hRef - (axis === "row" ? cand.cx : cand.cy));
                  if (dh > bestScore) continue;
                  if (isCross) {
                    var segMid = axis === "row" ? (ey0 + ey1) * 0.5 : (ex0 + ex1) * 0.5;
                    if (segMid >= cand.cMin - 2.5 && segMid <= cand.cMax + 2.5) {
                      bestScore = dh; bestId = cand.nid;
                    }
                  } else {
                    var armPos = axis === "row" ? (ey0 + ey1) * 0.5 : (ex0 + ex1) * 0.5;
                    if (Math.abs(armPos - cand.cMin) <= 2.8 || Math.abs(armPos - cand.cMax) <= 2.8) {
                      bestScore = dh; bestId = cand.nid;
                    }
                  }
                }
              }
              if (bestId) {
                ownEids[bestId].push(e.element_id);
                out.elToNodeKey[e.element_id] = treeId + "::" + bestId;
              }
            });
          }

          // Propagate subtree dendrogram elements bottom-up
          rawNodes.forEach(function (nd) {
            var nid = String(nd.node_id);
            var set = {};
            (ownEids[nid] || []).forEach(function (eid) { set[eid] = true; });
            getStrictDesc(nid).forEach(function (did) {
              (ownEids[did] || []).forEach(function (eid) { set[eid] = true; });
            });
            nodeSubtreeEids[nid] = Object.keys(set);
          });
        }
      }

      // Assemble normalized node entries
      var normNodes = [];
      rawNodes.forEach(function (nd) {
        if (nd.is_leaf === true) return;
        var nid = String(nd.node_id);
        var members = resolveMembersFull(tr, nd);
        var nMem = Number(nd.n_members || members.length || 0);
        if (nMem < 2 && members.length < 2) return;
        var pt = nodeCoords[nid] || null;
        var nKey = treeId + "::" + nid;
        var internalChildren = (childrenById[nid] || []).filter(function (c) { return Boolean(rawById[c]) && rawById[c].is_leaf !== true; });
        var entry = {
          treeId: treeId,
          treeKind: kind,
          axis: axis,
          tableId: tableId,
          nodeId: nid,
          nodeKey: nKey,
          cladeHash: nd.clade_sha256 || "",
          parentId: parentById[nid] || null,
          parentKey: parentById[nid] ? (treeId + "::" + parentById[nid]) : null,
          children: childrenById[nid] || [],
          internalChildren: internalChildren,
          internalChildKeys: internalChildren.map(function (c) { return treeId + "::" + c; }),
          members: members,
          nMembers: nMem,
          height: nd.height !== undefined && nd.height !== null && isFinite(Number(nd.height)) ? Number(nd.height) : null,
          depth: nd.depth !== undefined && nd.depth !== null && isFinite(Number(nd.depth)) ? Number(nd.depth) : null,
          branchLength: nd.branch_length !== undefined && nd.branch_length !== null && isFinite(Number(nd.branch_length)) ? Number(nd.branch_length) : null,
          cx: pt ? pt[0] : null,
          cy: pt ? pt[1] : null,
          inViewport: Boolean(nodeInView[nid]),
          subtreeBranchEids: nodeSubtreeEids[nid] || [],
        };
        normNodes.push(entry);
        out.byNodeKey[nKey] = entry;
      });

      var treeDesc = {
        treeId: treeId,
        kind: kind,
        axis: axis,
        tableId: tableId,
        panelId: tr.panel_id || null,
        panelBox: kind === "phylogeny" ? pBox : null,
        leafId: tr.leaf_id || null,
        rootNodeId: rootId,
        nLeaves: Number(tr.n_leaves || 0),
        tips: tips,
        healed: healed,
        nodes: normNodes,
      };
      if (polar && (typeof GlossRadial === "undefined" ||
          !GlossRadial.attach(treeDesc,elMeta,lineage,origSvg,irLayers))) {
        // A rectangular band on an unverified polar projection would be misleading.
        treeDesc.tips = [];
      }
      out.trees.push(treeDesc);
      out.byTreeId[treeId] = treeDesc;
    });

    return out;
  }
