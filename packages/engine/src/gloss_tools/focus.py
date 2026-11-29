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
from .scene_graph import (
    SVG_NS,
    SemanticSceneGraph,
    apply_axis_trans,
    panel_px_to_rendered,
    panel_rendered_to_px,
)


def _boxes_intersect(a: list[float], b: list[float]) -> bool:
    return (a[2] >= b[0]) and (a[0] <= b[2]) and (a[3] >= b[1]) and (a[1] <= b[3])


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
        sel_rows = [r for r in rows if r.get("_row_id", "").isdigit() and int(r["_row_id"]) in rset]
        rest_rows = [r for r in rows if not (r.get("_row_id", "").isdigit() and int(r["_row_id"]) in rset)]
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
                all_vals = [(r.get(col) or "").strip() for r in rows if (r.get(col) or "").strip() not in ("", "NA")]
                if s_vals and 1 < len(set(all_vals)) <= 12:
                    cnt = Counter(s_vals)
                    top_val, top_n = cnt.most_common(1)[0]
                    bg_rate = all_vals.count(top_val) / len(all_vals)
                    sel_rate = top_n / len(s_vals)
                    if len(s_vals) >= 2 and sel_rate >= 0.75 and sel_rate - bg_rate >= 0.25:
                        clues.append(
                            {
                                "table_id": tid,
                                "column": col,
                                "kind": "category_enrichment",
                                "dominant_value": top_val,
                                "selected_fraction": f"{top_n}/{len(s_vals)}",
                                "overall_fraction": f"{all_vals.count(top_val)}/{len(all_vals)}",
                            }
                        )
    return clues[:10]


def focus_decode(
    bundle_or_path: GlossBundle | str | Path,
    box: list[float] | None = None,
    normalized_box: bool = False,
    element_ids: list[str] | None = None,
    tree_id: str | None = None,
    tree_node_id: str | None = None,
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

    # Mode 1: Dendrogram branch selection (`ir.trees`)
    if tree_node_id:
        trees = ir.get("trees") or []
        matched_tree = None
        matched_node = None
        for tr in trees:
            if tree_id and tr.get("tree_id") != tree_id:
                continue
            for nd in tr.get("nodes") or []:
                if nd.get("node_id") == tree_node_id:
                    matched_tree = tr
                    matched_node = nd
                    break
            if matched_node:
                break

        if not matched_tree or not matched_node:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_TREE_BRANCH",
                "summary": f"Could not find tree_node_id='{tree_node_id}' (tree_id={tree_id}).",
                "retry_guidance": "Call gloss_inspect to list available ir.trees and root/branch node_ids.",
            }

        ht_name = str(matched_tree.get("heatmap") or "")
        axis = str(matched_tree.get("axis") or "col")
        mem_indices = [int(i) for i in (matched_node.get("member_indices") or [])]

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
            "tree_node_id": tree_node_id,
            "axis": axis,
            "branch_height": matched_node.get("height"),
            "merge_pt": matched_node.get("merge_pt"),
        }
        targets.append(
            {
                "kind": "dendrogram_subtree",
                "tree_id": matched_tree.get("tree_id"),
                "node_id": tree_node_id,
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

        for lin in am.get("lineage") or []:
            lid = str(lin.get("leaf_id") or "")
            tid = lin.get("table_id")
            pid = lin.get("panel_id")
            layer_id = lin.get("layer_id")
            if not lid or not tid:
                continue

            leaf = leaf_by_id.get(lid, {})
            is_dense = bool(leaf.get("dense"))
            pan = panel_by_id.get(str(pid)) if pid else None
            pbb = pan.get("bbox_pt") if pan else None
            panel_hits = bool(bx and pbb and _boxes_intersect([float(v) for v in pbb], bx))

            el_hits = matched_els_by_leaf.get(lid, [])
            if not el_hits and not (is_dense and panel_hits):
                continue

            loaded_t = b.load_table(tid)
            t_rows = loaded_t[1] if loaded_t else []
            by_rid = {int(r["_row_id"]): r for r in t_rows if r.get("_row_id", "").isdigit()}

            matched_brows: set[int] = set()
            matched_bcols: set[int] = set()
            matched_gids: set[str] = set()

            if not is_dense and el_hits:
                for el in el_hits:
                    if el.get("built_row_id") is not None:
                        matched_brows.add(int(el["built_row_id"]))
                    elif el.get("group_id"):
                        matched_gids.add(str(el["group_id"]))
                    if el.get("built_col_id") is not None:
                        matched_bcols.add(int(el["built_col_id"]))

            # Inverse coordinate projection fallback for dense rasterized layers
            if not matched_brows and not matched_gids and bx and pan and panel_hits and t_rows:
                assert pbb is not None
                qx0, qy0 = max(bx[0], float(pbb[0])), max(bx[1], float(pbb[1]))
                qx1, qy1 = min(bx[2], float(pbb[2])), min(bx[3], float(pbb[3]))
                c1 = panel_px_to_rendered(pan, qx0, qy0)
                c2 = panel_px_to_rendered(pan, qx1, qy1)
                if c1 and c2:
                    rx_lo, rx_hi = min(c1[0], c2[0]), max(c1[0], c2[0])
                    ry_lo, ry_hi = min(c1[1], c2[1]), max(c1[1], c2[1])
                    pnum = int(str(pid).rsplit("P", 1)[-1]) if (pid and "P" in str(pid) and str(pid).rsplit("P", 1)[-1].isdigit()) else None
                    is_base = pan.get("coord") == "BaseGraphics"
                    for r in t_rows:
                        if pnum is not None and "PANEL" in r and str(r["PANEL"]).isdigit() and int(r["PANEL"]) != pnum:
                            continue
                        xv, yv = parse_float(r.get("x")), parse_float(r.get("y"))
                        if xv is None or yv is None:
                            continue
                        if is_base:
                            xv = apply_axis_trans(xv, pan.get("x_trans"))
                            yv = apply_axis_trans(yv, pan.get("y_trans"))
                            if xv is None or yv is None:
                                continue
                        if rx_lo <= xv <= rx_hi and ry_lo <= yv <= ry_hi and r.get("_row_id", "").isdigit():
                            matched_brows.add(int(r["_row_id"]))

            if matched_gids and not matched_brows:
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
                for br in sorted(matched_brows):
                    row = by_rid.get(br, {})
                    rr = row.get("_raw_row_id", "")
                    if rr.isdigit():
                        raw_rids.add(int(rr))
                    else:
                        gk = row.get("_group_key", "")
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
                "resolved_via": "inverse_coord_projection" if is_dense else "element_bridge",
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
        _, full_rows = loaded_b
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

    focus_id = save_focus_id or f"FOC-{datetime.now(timezone.utc).strftime('%H%M%S')}"
    probe: dict[str, Any] = {
        "ok": len(targets) > 0,
        "gate_status": "PASS" if targets else "WARN",
        "format": "gloss-focus-probe",
        "focus_id": focus_id,
        "schema_version": b.schema_version,
        "capture_id": b.capture_id,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "query": query_descriptor,
        "targets": targets,
        "entities": entities_hit,
        "context_summary": {
            "entities": entities_hit,
            "comparisons": comparisons,
            "covariate_clues": covariate_clues,
            "unrendered_peers": unrendered_peers,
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
                b_hits = {
                    int(r["_row_id"])
                    for r in brows
                    if r.get("_row_id", "").isdigit()
                    and (
                        (table_id == btid and int(r["_row_id"]) in rset)
                        or (r.get("_raw_row_id", "").isdigit() and int(r["_raw_row_id"]) in rset)
                    )
                }
                for eid, em in sg.el_meta_by_id.items():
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
