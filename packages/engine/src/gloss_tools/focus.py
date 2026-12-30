"""Bidirectional Crystallization Focus Probe & Spatial/Dendrogram Grounding (Module 03)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from .bundle import GlossBundle, load_bundle, parse_float, quantile_r7
from .counting import resolve_count_scope
from .scene_graph import (
    SVG_NS,
    SemanticSceneGraph,
    apply_axis_trans,
    panel_px_to_rendered,
    panel_rendered_to_px,
)


def _boxes_intersect(a: list[float], b: list[float]) -> bool:
    return (a[2] >= b[0]) and (a[0] <= b[2]) and (a[3] >= b[1]) and (a[1] <= b[3])


def _point_in_ring(px: float, py: float, ring: list[list[float]]) -> bool:
    """Ray-casting point-in-polygon test for a 2D closed/open coordinate ring."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = float(ring[i][0]), float(ring[i][1])
        xj, yj = float(ring[j][0]), float(ring[j][1])
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def _orient(ax: float, ay: float, bx: float, by: float, cx: float, cy: float) -> float:
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _segments_intersect(
    ax: float, ay: float, bx: float, by: float, cx: float, cy: float, dx: float, dy: float
) -> bool:
    if max(ax, bx) < min(cx, dx) or max(cx, dx) < min(ax, bx) or max(ay, by) < min(cy, dy) or max(cy, dy) < min(ay, by):
        return False
    o1 = _orient(ax, ay, bx, by, cx, cy)
    o2 = _orient(ax, ay, bx, by, dx, dy)
    o3 = _orient(cx, cy, dx, dy, ax, ay)
    o4 = _orient(cx, cy, dx, dy, bx, by)
    if (o1 > 0 and o2 < 0 or o1 < 0 and o2 > 0) and (o3 > 0 and o4 < 0 or o3 < 0 and o4 > 0):
        return True
    eps = 1e-12
    return abs(o1) <= eps or abs(o2) <= eps or abs(o3) <= eps or abs(o4) <= eps


def _box_intersects_polygon(bx: list[float], poly_bbox: list[float], ring: list[list[float]] | None) -> bool:
    if not _boxes_intersect(poly_bbox, bx):
        return False
    if not ring or len(ring) < 3:
        return True
    x0, y0, x1, y1 = bx
    # 1. Any vertex of polygon inside box
    for pt in ring:
        px, py = float(pt[0]), float(pt[1])
        if x0 <= px <= x1 and y0 <= py <= y1:
            return True
    # 2. Any corner of box inside polygon
    for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        if _point_in_ring(cx, cy, ring):
            return True
    # 3. Any polygon edge intersects any box edge
    box_edges = ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0))
    n = len(ring)
    for i in range(n):
        p1 = ring[i]
        p2 = ring[(i + 1) % n]
        ax, ay, ex, ey = float(p1[0]), float(p1[1]), float(p2[0]), float(p2[1])
        for b1x, b1y, b2x, b2y in box_edges:
            if _segments_intersect(ax, ay, ex, ey, b1x, b1y, b2x, b2y):
                return True
    return False


def _query_polygon_sidecar(b: GlossBundle, leaf_id: str, bx: list[float]) -> list[dict[str, Any]]:
    """Fast 2D uniform-grid accelerated exact box-vs-polygon query over `scene/polygons/<leaf_id>.json`."""
    doc = b.load_polygons(leaf_id)
    if not doc:
        return []
    polys = doc.get("polygons") or []
    if not polys:
        return []

    # Build cached 64x64 grid bucket index on first query for O(1) spatial candidate pruning
    idx_cache = doc.get("_grid_cache")
    if idx_cache is None:
        xs0 = [float(p["bbox_pt"][0]) for p in polys if p.get("bbox_pt")]
        ys0 = [float(p["bbox_pt"][1]) for p in polys if p.get("bbox_pt")]
        xs1 = [float(p["bbox_pt"][2]) for p in polys if p.get("bbox_pt")]
        ys1 = [float(p["bbox_pt"][3]) for p in polys if p.get("bbox_pt")]
        if not xs0:
            return []
        min_x, max_x = min(xs0), max(xs1)
        min_y, max_y = min(ys0), max(ys1)
        gdim = 64
        sx = max((max_x - min_x) / gdim, 1e-6)
        sy = max((max_y - min_y) / gdim, 1e-6)
        buckets: dict[tuple[int, int], list[int]] = {}
        for i, p in enumerate(polys):
            bb = p.get("bbox_pt")
            if not bb or len(bb) < 4:
                continue
            gx0 = max(0, min(gdim - 1, int((float(bb[0]) - min_x) / sx)))
            gx1 = max(0, min(gdim - 1, int((float(bb[2]) - min_x) / sx)))
            gy0 = max(0, min(gdim - 1, int((float(bb[1]) - min_y) / sy)))
            gy1 = max(0, min(gdim - 1, int((float(bb[3]) - min_y) / sy)))
            for gx in range(gx0, gx1 + 1):
                for gy in range(gy0, gy1 + 1):
                    buckets.setdefault((gx, gy), []).append(i)
        idx_cache = {"min_x": min_x, "min_y": min_y, "sx": sx, "sy": sy, "gdim": gdim, "buckets": buckets}
        doc["_grid_cache"] = idx_cache

    gdim = idx_cache["gdim"]
    gx0 = max(0, min(gdim - 1, int((bx[0] - idx_cache["min_x"]) / idx_cache["sx"])))
    gx1 = max(0, min(gdim - 1, int((bx[2] - idx_cache["min_x"]) / idx_cache["sx"])))
    gy0 = max(0, min(gdim - 1, int((bx[1] - idx_cache["min_y"]) / idx_cache["sy"])))
    gy1 = max(0, min(gdim - 1, int((bx[3] - idx_cache["min_y"]) / idx_cache["sy"])))

    cand_indices: set[int] = set()
    buckets = idx_cache["buckets"]
    for gx in range(gx0, gx1 + 1):
        for gy in range(gy0, gy1 + 1):
            b_list = buckets.get((gx, gy))
            if b_list:
                cand_indices.update(b_list)

    hits: list[dict[str, Any]] = []
    for i in sorted(cand_indices):
        p = polys[i]
        bb = [float(v) for v in p["bbox_pt"]]
        if _box_intersects_polygon(bx, bb, p.get("ring_pt")):
            hits.append(p)
    return hits


def _resolve_spatial_bridge(
    b: GlossBundle,
    raw_rows_by_tid: dict[str, set[int]],
    entities_hit: dict[str, Any],
) -> dict[str, Any] | None:
    """Compute physical tissue bounding box (um) & map cross-resolution IDs via `ir.entity_bridges`."""
    am = b.asset_map
    ir = am.get("ir") or {}
    phys_xs: list[float] = []
    phys_ys: list[float] = []

    for tid, rids in raw_rows_by_tid.items():
        if not rids:
            continue
        cols = b.table_columns(tid)
        xcol = next((c for c in ("tissue_x_um", "tissue_x", "x_um", "pxl_col_in_fullres", "imagecol") if c in cols), None)
        ycol = next((c for c in ("tissue_y_um", "tissue_y", "y_um", "pxl_row_in_fullres", "imagerow") if c in cols), None)
        if not (xcol and ycol):
            continue
        req = [c for c in ("_row_id", xcol, ycol) if c in cols]
        cdata = b.load_columns(tid, req)
        if not cdata:
            continue
        id_col = cdata.get("_row_id")
        xs_c = cdata.get(xcol) or []
        ys_c = cdata.get(ycol) or []
        for idx in range(len(xs_c)):
            rid = int(id_col[idx]) if (id_col and idx < len(id_col) and str(id_col[idx]).isdigit()) else (idx + 1)
            if rid in rids:
                xv = parse_float(xs_c[idx])
                yv = parse_float(ys_c[idx])
                if xv is not None and yv is not None:
                    phys_xs.append(xv)
                    phys_ys.append(yv)

    bridges_resolved: list[dict[str, Any]] = []
    # Collect all hit entity values across roles
    all_hit_vals: set[str] = set()
    for einfo in entities_hit.values():
        all_hit_vals.update(str(v).strip() for v in (einfo.get("values") or []) if str(v).strip())

    for br in ir.get("entity_bridges") or []:
        btid = str(br.get("table_id") or "")
        scol = str(br.get("source_col") or "")
        tcol = str(br.get("target_col") or "")
        if not (btid and scol and tcol and all_hit_vals):
            continue
        bcols = b.load_columns(btid, [scol, tcol])
        if not bcols or scol not in bcols or tcol not in bcols:
            continue
        mapped_targets: set[str] = set()
        mapped_sources: set[str] = set()
        for sv, tv in zip(bcols[scol], bcols[tcol]):
            svs, tvs = str(sv or "").strip(), str(tv or "").strip()
            if svs in all_hit_vals and tvs:
                mapped_targets.add(tvs)
            elif tvs in all_hit_vals and svs:
                mapped_sources.add(svs)
        if mapped_targets or mapped_sources:
            bridges_resolved.append(
                {
                    "bridge_id": br.get("bridge_id"),
                    "source_role": br.get("source_role"),
                    "target_role": br.get("target_role"),
                    "mapped_targets": sorted(mapped_targets)[:200],
                    "n_mapped_targets": len(mapped_targets),
                    "mapped_sources": sorted(mapped_sources)[:200],
                    "n_mapped_sources": len(mapped_sources),
                }
            )

    if not phys_xs and not bridges_resolved:
        return None
    out: dict[str, Any] = {}
    if phys_xs and phys_ys:
        out["physical_bbox"] = [round(min(phys_xs), 3), round(min(phys_ys), 3), round(max(phys_xs), 3), round(max(phys_ys), 3)]
        out["n_physical_points"] = len(phys_xs)
    if bridges_resolved:
        out["entity_bridges"] = bridges_resolved
    return out


def _metric_deviation(sel_vals: list[float], grp_vals: list[float], col_name: str, raw_col: str | None = None) -> dict[str, Any] | None:
    if not sel_vals or not grp_vals:
        return None
    g_mean = sum(grp_vals) / len(grp_vals)
    g_sd = math.sqrt(sum((v - g_mean) ** 2 for v in grp_vals) / (len(grp_vals) - 1)) if len(grp_vals) >= 2 else None
    gs = sorted(grp_vals)
    ss = sorted(sel_vals)
    g_med = quantile_r7(gs, 0.5)
    s_med = quantile_r7(ss, 0.5)
    g_iqr = quantile_r7(gs, 0.75) - quantile_r7(gs, 0.25)
    max_z = max(abs(v - g_mean) / g_sd for v in sel_vals) if (g_sd and g_sd > 0) else None
    max_iqr = max(abs(v - g_med) / g_iqr for v in sel_vals) if g_iqr > 0 else None
    fc = (s_med / g_med) if (abs(g_med) > 1e-9) else None

    out: dict[str, Any] = {
        "column": col_name,
        "selected_mean": round(sum(sel_vals) / len(sel_vals), 6),
        "selected_median": round(s_med, 6),
        "group_mean": round(g_mean, 6),
        "group_sd": round(g_sd, 6) if g_sd is not None else None,
        "group_median": round(g_med, 6),
        "group_iqr": round(g_iqr, 6),
        "fold_change_vs_median": round(fc, 4) if fc is not None else None,
        "max_abs_z": round(max_z, 4) if max_z is not None else None,
        "max_iqr_multiple": round(max_iqr, 4) if max_iqr is not None else None,
    }
    if raw_col and raw_col != col_name:
        out["raw_column"] = raw_col
    return out


def _scan_covariate_clues(b: GlossBundle, raw_rows_by_tid: dict[str, set[int]]) -> list[dict[str, Any]]:
    """Scan non-axis columns of `raw` tables to surface enriched categories or shifted covariates."""
    clues: list[dict[str, Any]] = []
    for tid, rset in raw_rows_by_tid.items():
        if not rset:
            continue
        loaded = b.load_table(tid)
        if not loaded:
            continue
        cols, rows = loaded
        if len(rows) <= len(rset):
            continue
        sel_rows, rest_rows = [], []
        for row in rows:
            rid = row.get("_row_id") or ""
            if rid.isdigit() and int(rid) in rset:
                sel_rows.append(row)
            else:
                rest_rows.append(row)
        if not sel_rows or not rest_rows:
            continue

        s_ent = b.table_schemas.get(tid, {})
        col_specs = {c["name"]: c for c in (s_ent.get("columns") or [])}

        for col in cols:
            if col in ("_row_id", "row_label"):
                continue
            spec = col_specs.get(col, {})
            if spec.get("entity_role") in ("subject", "sample", "primary_key"):
                continue
            ctype = spec.get("type", "")
            if ctype in ("integer", "double"):
                sv = [v for v in (parse_float(r.get(col)) for r in sel_rows) if v is not None]
                rv = [v for v in (parse_float(r.get(col)) for r in rest_rows) if v is not None]
                if len(sv) >= 1 and len(rv) >= 3:
                    m_r = sum(rv) / len(rv)
                    sd_r = math.sqrt(sum((x - m_r) ** 2 for x in rv) / (len(rv) - 1))
                    if sd_r > 0:
                        m_s = sum(sv) / len(sv)
                        z = (m_s - m_r) / sd_r
                        if abs(z) >= 1.5:
                            clues.append(
                                {
                                    "table_id": tid,
                                    "column": col,
                                    "kind": "numeric_shift",
                                    "selected_mean": round(m_s, 4),
                                    "background_mean": round(m_r, 4),
                                    "z_shift": round(z, 3),
                                }
                            )
            else:
                s_vals = [(r.get(col) or "").strip() for r in sel_rows if (r.get(col) or "").strip() not in ("", "NA")]
                if not s_vals:
                    continue
                # The enrichment rule excludes high-cardinality fields. Stop at
                # the thirteenth distinct value instead of copying every barcode.
                counts: Counter[str] = Counter()
                for row in rows:
                    value = (row.get(col) or "").strip()
                    if value and value != "NA":
                        counts[value] += 1
                        if len(counts) > 12:
                            break
                if 1 < len(counts) <= 12:
                    total = sum(counts.values())
                    cnt = Counter(s_vals)
                    top_val, top_n = cnt.most_common(1)[0]
                    bg_rate = counts[top_val] / total
                    sel_rate = top_n / len(s_vals)
                    if len(s_vals) >= 2 and sel_rate >= 0.75 and sel_rate - bg_rate >= 0.25:
                        clues.append(
                            {
                                "table_id": tid,
                                "column": col,
                                "kind": "category_enrichment",
                                "dominant_value": top_val,
                                "selected_fraction": f"{top_n}/{len(s_vals)}",
                                "overall_fraction": f"{counts[top_val]}/{total}",
                            }
                        )
    return clues[:10]


def _resolve_tree_clade(
    trees: list[dict[str, Any]],
    *,
    tree_id: str | None = None,
    tree_node_id: str | None = None,
    mrca_entities: list[str] | None = None,
    clade_sha256: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Resolve a target clade node by explicit tree_node_id, clade_sha256, or MRCA of leaf entities."""
    cand_trees = [tr for tr in trees if not tree_id or tr.get("tree_id") == tree_id]
    if tree_node_id is not None:
        want_id = str(tree_node_id)
        for tr in cand_trees:
            for nd in tr.get("nodes") or []:
                if str(nd.get("node_id")) == want_id:
                    return tr, nd
    if clade_sha256:
        for tr in cand_trees:
            for nd in tr.get("nodes") or []:
                if nd.get("clade_sha256") == clade_sha256:
                    return tr, nd
    if mrca_entities:
        wanted = {str(e).strip() for e in mrca_entities if str(e).strip()}
        if wanted:
            best_pair: tuple[int, dict[str, Any], dict[str, Any]] | None = None
            for tr in cand_trees:
                for nd in tr.get("nodes") or []:
                    mems = {str(m).strip() for m in (nd.get("member_labels") or []) if str(m).strip()}
                    if wanted.issubset(mems):
                        sz = int(nd.get("n_members") or len(mems))
                        if best_pair is None or sz < best_pair[0]:
                            best_pair = (sz, tr, nd)
            if best_pair is not None:
                return best_pair[1], best_pair[2]
    return None, None


def focus_decode(
    bundle_or_path: GlossBundle | str | Path,
    box: list[float] | None = None,
    normalized_box: bool = False,
    element_ids: list[str] | None = None,
    tree_id: str | None = None,
    tree_node_id: str | None = None,
    mrca_entities: list[str] | None = None,
    clade_sha256: str | None = None,
    note: str | None = None,
    save_focus_id: str | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Decode a visual canvas region, element set, or dendrogram branch into a structured `FocusProbe`."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    am = b.asset_map
    ir = am.get("ir") or {}
    page = am.get("page") or {}
    w_pt = float(page.get("width_pt") or 504.0)
    h_pt = float(page.get("height_pt") or 360.0)

    targets: list[dict[str, Any]] = []
    raw_rows_by_tid: dict[str, set[int]] = {}
    col_indices_by_tid: dict[str, set[int]] = {}
    query_descriptor: dict[str, Any] = {}

    # Mode 1: Tree / Dendrogram branch or MRCA selection (`ir.trees`)
    if tree_node_id or mrca_entities or clade_sha256:
        trees = ir.get("trees") or []
        matched_tree, matched_node = _resolve_tree_clade(
            trees,
            tree_id=tree_id,
            tree_node_id=tree_node_id,
            mrca_entities=mrca_entities,
            clade_sha256=clade_sha256,
        )

        if not matched_tree or not matched_node:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_TREE_BRANCH",
                "summary": (
                    f"Could not find tree clade (tree_node_id={tree_node_id!r}, "
                    f"mrca_entities={mrca_entities!r}, tree_id={tree_id!r})."
                ),
                "retry_guidance": "Call gloss_inspect to list available ir.trees, node_ids, and leaf labels.",
            }

        resolved_nid = str(matched_node.get("node_id") or "")
        tree_kind = str(matched_tree.get("kind") or ("phylogeny" if matched_tree.get("table_id") else "dendrogram"))
        mem_indices = [int(i) for i in (matched_node.get("member_indices") or [])]

        if tree_kind == "phylogeny":
            raw_tid = str(matched_tree.get("table_id") or "raw")
            raw_rows_by_tid.setdefault(raw_tid, set()).update(mem_indices)
            query_descriptor = {
                "mode": "phylogeny_mrca" if mrca_entities else "phylogeny_clade",
                "tree_id": matched_tree.get("tree_id"),
                "tree_node_id": resolved_nid,
                "panel_id": matched_tree.get("panel_id"),
                "clade_sha256": matched_node.get("clade_sha256"),
                "mrca_entities": list(mrca_entities) if mrca_entities else None,
                "branch_length": matched_node.get("branch_length"),
                "depth": matched_node.get("depth"),
                "branch_height": matched_node.get("height"),
                "merge_pt": matched_node.get("merge_pt"),
                "collapsed": bool(matched_node.get("collapsed", False)),
            }
            targets.append(
                {
                    "kind": "phylogeny_clade",
                    "tree_id": matched_tree.get("tree_id"),
                    "node_id": resolved_nid,
                    "raw_row_id": matched_node.get("raw_row_id"),
                    "label": matched_node.get("label"),
                    "panel_id": matched_tree.get("panel_id"),
                    "table_id": raw_tid,
                    "clade_sha256": matched_node.get("clade_sha256"),
                    "n_members": len(mem_indices),
                    "member_indices": mem_indices,
                    "member_labels": matched_node.get("member_labels") or [],
                    "collapsed": bool(matched_node.get("collapsed", False)),
                }
            )
        else:
            ht_name = str(matched_tree.get("heatmap") or "")
            axis = str(matched_tree.get("axis") or "col")
            # Locate matrix table for this heatmap
            mat_tid = None
            for lyr in ir.get("layers") or []:
                if lyr.get("geom") == "HeatmapBody":
                    if (lyr.get("aes") or {}).get("fill") == ht_name or mat_tid is None:
                        mat_tid = lyr.get("raw_table") or lyr.get("built_table")
            if mat_tid:
                if axis == "row":
                    raw_rows_by_tid.setdefault(mat_tid, set()).update(mem_indices)
                else:
                    col_indices_by_tid.setdefault(mat_tid, set()).update(mem_indices)

            query_descriptor = {
                "mode": "dendrogram_branch",
                "tree_id": matched_tree.get("tree_id"),
                "tree_node_id": resolved_nid,
                "axis": axis,
                "branch_height": matched_node.get("height"),
                "merge_pt": matched_node.get("merge_pt"),
            }
            targets.append(
                {
                    "kind": "dendrogram_subtree",
                    "tree_id": matched_tree.get("tree_id"),
                    "node_id": resolved_nid,
                    "axis": axis,
                    "table_id": mat_tid,
                    "member_indices": mem_indices,
                    "member_labels": matched_node.get("member_labels") or [],
                }
            )

    # Mode 2: Spatial box or explicit element_ids selection
    else:
        bx: list[float] | None = None
        if box is not None and len(box) == 4:
            if normalized_box:
                bx = [
                    min(box[0], box[2]) * w_pt,
                    min(box[1], box[3]) * h_pt,
                    max(box[0], box[2]) * w_pt,
                    max(box[1], box[3]) * h_pt,
                ]
            else:
                bx = [min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])]
            query_descriptor = {"mode": "spatial_box", "box_pt": [round(v, 3) for v in bx]}
        elif element_ids:
            query_descriptor = {"mode": "element_ids", "element_ids": list(element_ids)}
        else:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "MISSING_FOCUS_SELECTOR",
                "summary": "Supply one of `box`, `element_ids`, or `tree_node_id`.",
                "retry_guidance": "Pass box=[x0,y0,x1,y1] in pt (or normalized_box=True in [0,1]), element_ids=[...], or tree_node_id='N1'.",
            }

        leaf_by_id = {str(l["leaf_id"]): l for l in b.leaves if l.get("leaf_id")}
        panel_by_id = {str(p["panel_id"]): p for p in (ir.get("panels") or []) if p.get("panel_id")}
        layer_by_id = {int(l["layer_id"]): l for l in (ir.get("layers") or []) if l.get("layer_id") is not None}

        wanted_eids = set(element_ids or [])
        matched_els_by_leaf: dict[str, list[dict[str, Any]]] = {}
        for el in b.elements:
            eid = str(el.get("element_id") or "")
            lid = str(el.get("leaf_id") or "")
            if not lid:
                continue
            if wanted_eids and eid in wanted_eids:
                matched_els_by_leaf.setdefault(lid, []).append(el)
            elif bx is not None:
                x0, y0, x1, y1 = el.get("bbox_x0"), el.get("bbox_y0"), el.get("bbox_x1"), el.get("bbox_y1")
                if None not in (x0, y0, x1, y1) and _boxes_intersect([float(x0), float(y0), float(x1), float(y1)], bx):
                    matched_els_by_leaf.setdefault(lid, []).append(el)

        poly_leaves = set(b.list_polygon_files())
        for lin in am.get("lineage") or []:
            lid = str(lin.get("leaf_id") or "")
            tid = lin.get("table_id")
            pid = lin.get("panel_id")
            layer_id = lin.get("layer_id")
            if not lid or not tid:
                continue

            leaf = leaf_by_id.get(lid, {})
            is_dense = bool(leaf.get("dense"))
            has_poly_sidecar = lid in poly_leaves
            pan = panel_by_id.get(str(pid)) if pid else None
            pbb = pan.get("bbox_pt") if pan else None
            panel_hits = bool(bx and pbb and _boxes_intersect([float(v) for v in pbb], bx))

            el_hits = matched_els_by_leaf.get(lid, [])
            if not el_hits and not ((is_dense or has_poly_sidecar) and panel_hits):
                continue

            matched_brows: set[int] = set()
            matched_bcols: set[int] = set()
            matched_gids: set[str] = set()
            resolved_via = "element_bridge"

            # Mode 2a: Exact 2D uniform-grid polygon sidecar hit test (`GeomSf` / `GeomPolygon` / `GeomTile`, works even when rasterized!)
            if has_poly_sidecar and bx is not None:
                poly_hits = _query_polygon_sidecar(b, lid, bx)
                for ph in poly_hits:
                    if ph.get("built_row_id") is not None:
                        matched_brows.add(int(ph["built_row_id"]))
                    elif ph.get("raw_row_id") is not None:
                        matched_brows.add(int(ph["raw_row_id"]))
                if matched_brows:
                    resolved_via = "polygon_grid_sidecar"

            if not matched_brows and not is_dense and el_hits:
                for el in el_hits:
                    if el.get("built_row_id") is not None:
                        matched_brows.add(int(el["built_row_id"]))
                    elif el.get("group_id"):
                        matched_gids.add(str(el["group_id"]))
                    if el.get("built_col_id") is not None:
                        matched_bcols.add(int(el["built_col_id"]))

            # Fast columnar fallback for dense rasterized layers (supports Cartesian, Tile bbox, and CoordPolar!)
            loaded_t = None
            t_rows: list[dict[str, str]] = []
            by_rid: dict[int, dict[str, str]] = {}
            if not matched_brows and not matched_gids and bx and pan and panel_hits:
                assert pbb is not None
                tcols = b.table_columns(tid)
                coord_type = str(pan.get("coord") or "")
                if coord_type == "CoordPolar" and "x" in tcols and "y" in tcols:
                    cx_p = 0.5 * (float(pbb[0]) + float(pbb[2]))
                    cy_p = 0.5 * (float(pbb[1]) + float(pbb[3]))
                    rad_max = 0.5 * min(float(pbb[2]) - float(pbb[0]), float(pbb[3]) - float(pbb[1]))
                    x_dom = pan.get("x_domain") or [0.0, 1.0]
                    y_dom = pan.get("y_domain") or [0.0, 1.0]
                    x_span = max(float(x_dom[1]) - float(x_dom[0]), 1e-9)
                    y_span = max(float(y_dom[1]) - float(y_dom[0]), 1e-9)
                    cdata = b.load_columns(tid, [c for c in ("_row_id", "x", "y") if c in tcols])
                    if cdata:
                        id_arr = cdata.get("_row_id")
                        x_arr, y_arr = cdata.get("x") or [], cdata.get("y") or []
                        for idx in range(len(x_arr)):
                            xv, yv = parse_float(x_arr[idx]), parse_float(y_arr[idx])
                            if xv is None or yv is None:
                                continue
                            theta = ((yv - float(y_dom[0])) / y_span) * 2.0 * math.pi
                            rr = ((xv - float(x_dom[0])) / x_span) * rad_max
                            px = cx_p + rr * math.cos(theta)
                            py = cy_p + rr * math.sin(theta)
                            if bx[0] <= px <= bx[2] and bx[1] <= py <= bx[3]:
                                rid = int(id_arr[idx]) if (id_arr and str(id_arr[idx]).isdigit()) else (idx + 1)
                                matched_brows.add(rid)
                        if matched_brows:
                            resolved_via = "polar_inverse_projection"
                else:
                    qx0, qy0 = max(bx[0], float(pbb[0])), max(bx[1], float(pbb[1]))
                    qx1, qy1 = min(bx[2], float(pbb[2])), min(bx[3], float(pbb[3]))
                    c1 = panel_px_to_rendered(pan, qx0, qy0)
                    c2 = panel_px_to_rendered(pan, qx1, qy1)
                    if c1 and c2:
                        rx_lo, rx_hi = min(c1[0], c2[0]), max(c1[0], c2[0])
                        ry_lo, ry_hi = min(c1[1], c2[1]), max(c1[1], c2[1])
                        pnum = int(str(pid).rsplit("P", 1)[-1]) if (pid and "P" in str(pid) and str(pid).rsplit("P", 1)[-1].isdigit()) else None
                        is_base = coord_type == "BaseGraphics"
                        has_tile_bounds = {"xmin", "xmax", "ymin", "ymax"}.issubset(set(tcols))
                        req_cols = [c for c in ("_row_id", "PANEL", "x", "y", "xmin", "xmax", "ymin", "ymax") if c in tcols]
                        cdata = b.load_columns(tid, req_cols)
                        if cdata:
                            n_c = len(cdata[req_cols[0]])
                            id_arr = cdata.get("_row_id")
                            p_arr = cdata.get("PANEL")
                            if has_tile_bounds:
                                x0a, x1a, y0a, y1a = cdata["xmin"], cdata["xmax"], cdata["ymin"], cdata["ymax"]
                                for idx in range(n_c):
                                    if pnum is not None and p_arr and str(p_arr[idx]).isdigit() and int(p_arr[idx]) != pnum:
                                        continue
                                    tx0, tx1 = parse_float(x0a[idx]), parse_float(x1a[idx])
                                    ty0, ty1 = parse_float(y0a[idx]), parse_float(y1a[idx])
                                    if None not in (tx0, tx1, ty0, ty1) and _boxes_intersect([tx0, ty0, tx1, ty1], [rx_lo, ry_lo, rx_hi, ry_hi]):
                                        rid = int(id_arr[idx]) if (id_arr and str(id_arr[idx]).isdigit()) else (idx + 1)
                                        matched_brows.add(rid)
                                if matched_brows:
                                    resolved_via = "tile_inverse_projection"
                            elif "x" in cdata and "y" in cdata:
                                xa, ya = cdata["x"], cdata["y"]
                                for idx in range(n_c):
                                    if pnum is not None and p_arr and str(p_arr[idx]).isdigit() and int(p_arr[idx]) != pnum:
                                        continue
                                    xv, yv = parse_float(xa[idx]), parse_float(ya[idx])
                                    if xv is None or yv is None:
                                        continue
                                    if is_base:
                                        xv = apply_axis_trans(xv, pan.get("x_trans"))
                                        yv = apply_axis_trans(yv, pan.get("y_trans"))
                                        if xv is None or yv is None:
                                            continue
                                    if rx_lo <= xv <= rx_hi and ry_lo <= yv <= ry_hi:
                                        rid = int(id_arr[idx]) if (id_arr and str(id_arr[idx]).isdigit()) else (idx + 1)
                                        matched_brows.add(rid)
                                if matched_brows:
                                    resolved_via = "inverse_coord_projection"

            if matched_gids and not matched_brows:
                loaded_t = b.load_table(tid)
                t_rows = loaded_t[1] if loaded_t else []
                by_rid = {int(r["_row_id"]): r for r in t_rows if r.get("_row_id", "").isdigit()}
                for rid_i, r in by_rid.items():
                    if r.get("_group_key") in matched_gids:
                        matched_brows.add(rid_i)

            if not matched_brows and not el_hits:
                continue

            lyr = layer_by_id.get(int(layer_id)) if layer_id is not None else None
            raw_tid = lyr.get("raw_table") if lyr else None
            raw_rids: set[int] = set()
            gidx = b.load_group_index(tid)

            if raw_tid == tid:
                raw_rids.update(matched_brows)
            else:
                # Project only `_row_id`, `_raw_row_id`, `_group_key` cleanly without full dict inflation
                mcols = [c for c in ("_row_id", "_raw_row_id", "_group_key") if c in b.table_columns(tid)]
                mc = b.load_columns(tid, mcols) if mcols else None
                if mc:
                    overrides = b.point_row_overrides(lyr)
                    id_a = mc.get("_row_id")
                    rr_a = mc.get("_raw_row_id")
                    gk_a = mc.get("_group_key")
                    n_m = len(mc[mcols[0]])
                    for idx in range(n_m):
                        brid_i = int(id_a[idx]) if (id_a and str(id_a[idx]).isdigit()) else (idx + 1)
                        if brid_i not in matched_brows:
                            continue
                        if str(brid_i) in overrides:
                            raw_id = overrides[str(brid_i)]
                            if raw_id:
                                raw_rids.add(int(raw_id))
                                if resolved_via != "unresolved_point_coordinates":
                                    resolved_via = "verified_point_coordinates"
                            else:
                                resolved_via = "unresolved_point_coordinates"
                            continue
                        rr_s = str(rr_a[idx]) if (rr_a and idx < len(rr_a)) else ""
                        if rr_s.isdigit():
                            raw_rids.add(int(rr_s))
                        elif gk_a and idx < len(gk_a):
                            gk = str(gk_a[idx] or "")
                            if gk and gk in gidx:
                                raw_rids.update(gidx[gk])
                for gk in matched_gids:
                    if gk in gidx:
                        raw_rids.update(gidx[gk])

            eff_tid = raw_tid or tid
            raw_rows_by_tid.setdefault(eff_tid, set()).update(raw_rids if raw_tid else matched_brows)
            if matched_bcols:
                col_indices_by_tid.setdefault(eff_tid, set()).update(matched_bcols)

            t_rec: dict[str, Any] = {
                "panel_id": pid,
                "leaf_id": lid,
                "layer_id": layer_id,
                "built_table": tid,
                "built_row_ids": sorted(matched_brows),
                "table_id": eff_tid,
                "row_ids": sorted(raw_rids if raw_tid else matched_brows),
                "element_ids": [el["element_id"] for el in el_hits],
                "resolved_via": resolved_via,
            }
            if matched_bcols:
                t_rec["col_indices"] = sorted(matched_bcols)
            targets.append(t_rec)

    # 3. Resolve matched entities + statistical deviations + covariate clues + unrendered peers
    entities_hit = b.resolve_entities_for_rows(raw_rows_by_tid, col_indices_by_tid)

    panel_by_id_all = {str(p["panel_id"]): p for p in (ir.get("panels") or []) if p.get("panel_id")}
    layer_by_id_all = {int(l["layer_id"]): l for l in (ir.get("layers") or []) if l.get("layer_id") is not None}
    comparisons: list[dict[str, Any]] = []

    for t in targets:
        btid = t.get("built_table")
        b_rids = set(int(r) for r in (t.get("built_row_ids") or []))
        if not btid or not b_rids:
            continue
        loaded_b = b.load_table(btid)
        if not loaded_b:
            continue
        columns, full_rows = loaded_b
        if "x" not in columns and "y" not in columns:
            continue
        sel_rows = [r for r in full_rows if r.get("_row_id", "").isdigit() and int(r["_row_id"]) in b_rids]
        if not sel_rows:
            continue

        pid = t.get("panel_id")
        pan = panel_by_id_all.get(str(pid)) if pid else None
        lyr = layer_by_id_all.get(int(t["layer_id"])) if t.get("layer_id") is not None else None
        has_group = len({r.get("group", "-1") for r in full_rows if r.get("group")}) > 1

        by_key: dict[tuple[str, str], list[dict[str, str]]] = {}
        for r in sel_rows:
            k = (r.get("PANEL", "1"), r.get("group", "-1") if has_group else "-1")
            by_key.setdefault(k, []).append(r)

        for (pv, gv), s_slice in by_key.items():
            f_slice = [
                r for r in full_rows if r.get("PANEL", "1") == pv and (not has_group or r.get("group", "-1") == gv)
            ]
            metrics: dict[str, Any] = {}
            for ax in ("x", "y"):
                if pan and pan.get(f"{ax}_trans") == "discrete":
                    continue
                sv = [v for v in (parse_float(r.get(ax)) for r in s_slice) if v is not None]
                gv_nums = [v for v in (parse_float(r.get(ax)) for r in f_slice) if v is not None]
                raw_col = (lyr.get("aes") or {}).get(ax) if lyr else None
                m = _metric_deviation(sv, gv_nums, ax, raw_col=raw_col)
                if m:
                    metrics[ax] = m
            if metrics:
                comparisons.append(
                    {
                        "table_id": btid,
                        "panel_id": pid,
                        "group": f"group_{gv}" if has_group else "_all",
                        "selected_n": len(s_slice),
                        "group_n": len(f_slice),
                        "metrics": metrics,
                    }
                )

    covariate_clues = _scan_covariate_clues(b, raw_rows_by_tid)
    spatial_bridge = _resolve_spatial_bridge(b, raw_rows_by_tid, entities_hit)

    unrendered_peers: list[dict[str, Any]] = []
    funnel = ir.get("data_funnel")
    if funnel and int(funnel.get("n_upstream_excluded") or 0) > 0:
        unrendered_peers.append(
            {
                "stage": "pre_plot_funnel",
                "n_excluded": funnel.get("n_upstream_excluded"),
                "sample_entities": (funnel.get("excluded_entities_sample") or [])[:15],
                "filter_hint": funnel.get("filter_hint"),
            }
        )
    for lyr in ir.get("layers") or []:
        r_acc = lyr.get("row_accounting") or {}
        if int(r_acc.get("n_dropped_na") or 0) + int(r_acc.get("n_dropped_oob") or 0) > 0:
            drids = [int(x) for x in (r_acc.get("dropped_raw_row_ids") or [])]
            rtid = lyr.get("raw_table")
            dent = b.resolve_entities_for_rows({rtid: set(drids)}) if (rtid and drids) else {}
            unrendered_peers.append(
                {
                    "stage": "in_layer_drop",
                    "layer_id": lyr.get("layer_id"),
                    "n_dropped_na": r_acc.get("n_dropped_na", 0),
                    "n_dropped_oob": r_acc.get("n_dropped_oob", 0),
                    "dropped_entities": {k: v["values"] for k, v in dent.items()},
                }
            )

    primary_ent_vals: list[str] = []
    for e_info in entities_hit.values():
        primary_ent_vals.extend(e_info["values"][:8])

    # Unified denominator summary via counting.resolve_count_scope (T02 / §3.1 & §6), cached per bundle handle
    den_cache = getattr(b, "_focus_den_cache", None)
    if den_cache is None:
        den_cache = {}
        setattr(b, "_focus_den_cache", den_cache)
    denominator_summary: list[dict[str, Any]] = []
    seen_den_keys: set[tuple[str | None, int | None, str | None]] = set()
    for t in targets:
        eff_tid = t.get("table_id")
        lid_num = t.get("layer_id")
        pid = t.get("panel_id")
        dkey = (eff_tid, lid_num, pid)
        if not eff_tid or dkey in seen_den_keys:
            continue
        seen_den_keys.add(dkey)
        cached_pair = den_cache.get(dkey)
        if cached_pair is None:
            raw_den = resolve_count_scope(b, table_id=eff_tid, scope="table", op="nrow")
            ren_den = resolve_count_scope(
                b,
                table_id=eff_tid,
                scope="rendered",
                op="n_rendered",
                layer_id=int(lid_num) if lid_num is not None else None,
                panel_id=pid,
            )
            cached_pair = (raw_den, ren_den)
            den_cache[dkey] = cached_pair
        else:
            raw_den, ren_den = cached_pair
        sel_n = len(t.get("row_ids") or [])
        den_n = ren_den.get("count") if ren_den.get("verifiable") else (raw_den.get("count") if raw_den.get("verifiable") else None)
        denominator_summary.append(
            {
                "capture_id": b.capture_id,
                "table": eff_tid,
                "layer_id": ren_den.get("layer_id", lid_num),
                "layer_key": ren_den.get("layer_key"),
                "panel_id": ren_den.get("panel_id", pid or "all"),
                "selected_count": sel_n,
                "rendered_denominator": ren_den.get("count") if ren_den.get("verifiable") else None,
                "raw_denominator": raw_den.get("count") if raw_den.get("verifiable") else None,
                "distinct_entities_in_scope": ren_den.get("n_distinct_entities"),
                "selected_fraction": round(sel_n / den_n, 4) if (den_n and den_n > 0) else None,
                "unit": ren_den.get("unit") if ren_den.get("verifiable") else raw_den.get("unit"),
                "excluded_reasons": ren_den.get("excluded_reasons") or {},
                "evidence_paths": ren_den.get("evidence_paths") or raw_den.get("evidence_paths") or [],
            }
        )

    focus_id = save_focus_id or f"FOC-{datetime.now(timezone.utc).strftime('%H%M%S')}"
    probe: dict[str, Any] = {
        "ok": len(targets) > 0,
        "gate_status": "PASS" if targets and all(t.get("resolved_via") != "unresolved_point_coordinates" for t in targets) else "WARN",
        "format": "gloss-focus-probe",
        "focus_id": focus_id,
        "schema_version": b.schema_version,
        "capture_id": b.capture_id,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "query": query_descriptor,
        "targets": targets,
        "entities": entities_hit,
        "denominator_summary": denominator_summary,
        "context_summary": {
            "entities": entities_hit,
            "comparisons": comparisons,
            "covariate_clues": covariate_clues,
            "unrendered_peers": unrendered_peers,
            "spatial_bridge": spatial_bridge,
            "denominator_summary": denominator_summary,
        },
        "suggested_queries": {
            "in_bundle": f"Check cross-figure trajectories for {', '.join(primary_ent_vals[:6]) or 'selected rows'} via gloss_project_graph.",
            "local_field": f"Search lab notebooks, clinical metadata, and git history for {', '.join(primary_ent_vals[:6]) or 'selected batch/subjects'}.",
            "public_world": "Search literature and pathway databases for mechanisms matching the observed phenotypic/feature deviation, then run gloss_work_ledger reverify.",
        },
    }
    if note:
        probe["note"] = note

    if save_focus_id is not None or work_dir is not None:
        wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
        wdir.mkdir(parents=True, exist_ok=True)
        fp = wdir / "focus.json"
        existing_doc = json.loads(fp.read_text(encoding="utf-8")) if fp.is_file() else {"format": "gloss-focus-ledger", "capture_id": b.capture_id, "probes": []}
        probes_list = [p for p in (existing_doc.get("probes") or []) if p.get("focus_id") != focus_id]
        probes_list.append(probe)
        existing_doc["active_focus_id"] = focus_id
        existing_doc["probes"] = probes_list
        fp.write_text(json.dumps(existing_doc, indent=2) + "\n", encoding="utf-8")
        probe["saved_to"] = str(fp)

    return probe


def focus_locate(
    bundle_or_path: GlossBundle | str | Path,
    entities: list[str] | None = None,
    entity_role: str | None = None,
    table_id: str | None = None,
    row_ids: list[int] | None = None,
    note: str | None = None,
    svg_out: str | Path | None = None,
) -> dict[str, Any]:
    """Reverse probe: locate where target entities or table rows appear (or why they were dropped) on the figure."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    sg = SemanticSceneGraph.from_bundle(b)
    ir = b.asset_map.get("ir") or {}

    located: list[dict[str, Any]] = []
    unrendered_reasons: dict[str, str] = {}

    if entities:
        anchors = sg.resolve_entity_anchors(entities, entity_role=entity_role)
        found_set = {a["entity"] for a in anchors}
        located.extend(anchors)

        # Diagnose missing entities (pre-plot funnel vs in-layer NA/OOB drop)
        funnel_excl = set((ir.get("data_funnel") or {}).get("excluded_entities_sample") or [])
        layer_dropped_ents: set[str] = set()
        for lyr in ir.get("layers") or []:
            r_acc = lyr.get("row_accounting") or {}
            drids = [int(x) for x in (r_acc.get("dropped_raw_row_ids") or [])]
            rtid = lyr.get("raw_table")
            if rtid and drids:
                dent = b.resolve_entities_for_rows({rtid: set(drids)})
                for vinfo in dent.values():
                    layer_dropped_ents.update(vinfo["values"])

        for req_e in entities:
            if req_e in found_set:
                continue
            if req_e in funnel_excl:
                unrendered_reasons[req_e] = "excluded_in_pre_plot_data_funnel"
            elif req_e in layer_dropped_ents:
                unrendered_reasons[req_e] = "dropped_in_layer_na_or_oob"
            else:
                unrendered_reasons[req_e] = "not_found_in_bundle"

    elif table_id and row_ids:
        rset = set(int(r) for r in row_ids)
        ent_map = b.resolve_entities_for_rows({table_id: rset})
        ent_vals = [v for info in ent_map.values() for v in info["values"]]
        if ent_vals:
            located.extend(sg.resolve_entity_anchors(ent_vals))
        else:
            # Direct built_row_id / _raw_row_id match
            for lyr_id, lyr in sg.layer_by_id.items():
                btid = lyr.get("built_table")
                rtid = lyr.get("raw_table")
                if table_id not in (btid, rtid) or not btid:
                    continue
                loaded_b = b.load_table(btid)
                if not loaded_b:
                    continue
                _, brows = loaded_b
                overrides = b.point_row_overrides(lyr)
                b_hits = set()
                for r in brows:
                    brid = r.get("_row_id", "")
                    rid = brid if table_id == btid else overrides.get(brid, r.get("_raw_row_id", ""))
                    if brid.isdigit() and rid.isdigit() and int(rid) in rset:
                        b_hits.add(int(brid))
                for eid, em in sg.el_meta_by_id.items():
                    if sg.lineage_by_leaf.get(str(em.get("leaf_id")), {}).get("layer_id") != lyr_id:
                        continue
                    if em.get("built_row_id") is not None and int(em["built_row_id"]) in b_hits:
                        x0, y0, x1, y1 = em.get("bbox_x0"), em.get("bbox_y0"), em.get("bbox_x1"), em.get("bbox_y1")
                        if None not in (x0, y0, x1, y1):
                            lid = str(em.get("leaf_id") or "")
                            located.append(
                                {
                                    "entity": f"row_{em['built_row_id']}",
                                    "panel_id": sg.lineage_by_leaf.get(lid, {}).get("panel_id"),
                                    "leaf_id": lid,
                                    "element_id": eid,
                                    "anchor_pt": [round(0.5 * (float(x0) + float(x1)), 2), round(0.5 * (float(y0) + float(y1)), 2)],
                                }
                            )

    if svg_out is not None and located:
        target_lids = {str(a["leaf_id"]) for a in located if a.get("leaf_id")}
        for lid in target_lids:
            gnode = sg.g_by_leaf.get(lid)
            if gnode is not None:
                gnode.attrib["opacity"] = "0.35"
        ov = ET.SubElement(sg.root, f"{{{SVG_NS}}}g", {"id": "gloss-agent-overlay", "data-gloss-overlay": "true"})
        for a in located:
            px, py = a["anchor_pt"]
            ET.SubElement(
                ov,
                f"{{{SVG_NS}}}circle",
                {"cx": f"{px:.2f}", "cy": f"{py:.2f}", "r": "5.50", "fill": "none", "stroke": "#D9480F", "stroke-width": "1.80"},
            )
        if note:
            mx = sum(a["anchor_pt"][0] for a in located) / len(located)
            my = max(14.0, min(a["anchor_pt"][1] for a in located) - 12.0)
            t_el = ET.SubElement(
                ov,
                f"{{{SVG_NS}}}text",
                {"x": f"{mx:.2f}", "y": f"{my:.2f}", "text-anchor": "middle", "fill": "#D9480F", "font-size": "9.5", "font-weight": "bold"},
            )
            t_el.text = note
        out_p = Path(svg_out).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        sg.tree.write(out_p, encoding="utf-8", xml_declaration=True)

    gate_status = "WARN" if unrendered_reasons else "PASS"
    res: dict[str, Any] = {
        "ok": True,
        "gate_status": gate_status,
        "capture_id": b.capture_id,
        "located_anchors": located,
        "unrendered_entities": unrendered_reasons,
    }
    if svg_out is not None and located:
        res["overlay_svg"] = str(Path(svg_out).resolve())
    return res
