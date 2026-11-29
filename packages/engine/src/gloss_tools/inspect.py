"""Progressive perception summary (<4 KB) for .gloss bundles (Module 01)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .bundle import GlossBundle, load_bundle


def inspect_bundle(bundle_or_path: GlossBundle | str | Path) -> dict[str, Any]:
    """Return a compact, high-signal overview without dumping large tables or raw SVG into context."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    am = b.asset_map
    page = am.get("page") or {}
    ir = am.get("ir") or {}
    scene = am.get("scene") or {}

    alerts: list[dict[str, Any]] = []

    if page.get("degraded"):
        alerts.append(
            {
                "code": "DEGRADED_CAPTURE",
                "severity": "WARN",
                "message": f"Bundle captured in degraded mode: {page.get('degraded')}",
            }
        )

    # 1. Pre-plot upstream data funnel alert
    funnel = ir.get("data_funnel")
    if funnel and int(funnel.get("n_upstream_excluded") or 0) > 0:
        alerts.append(
            {
                "code": "PRE_PLOT_EXCLUSIONS",
                "severity": "WARN",
                "n_upstream": funnel.get("n_upstream"),
                "n_plot_input": funnel.get("n_plot_input"),
                "n_excluded": funnel.get("n_upstream_excluded"),
                "provenance_mode": funnel.get("provenance_mode", "explicit"),
                "excluded_entities_sample": (funnel.get("excluded_entities_sample") or [])[:12],
                "filter_hint": funnel.get("filter_hint"),
            }
        )

    # 2. Layers & silent row drops (NA / OOB)
    layers_compact: list[dict[str, Any]] = []
    for lyr in ir.get("layers") or []:
        r_acc = lyr.get("row_accounting") or {}
        n_na = int(r_acc.get("n_dropped_na") or 0)
        n_oob = int(r_acc.get("n_dropped_oob") or 0)
        dropped_ids = [int(x) for x in (r_acc.get("dropped_raw_row_ids") or [])]

        if n_na > 0 or n_oob > 0:
            rtid = lyr.get("raw_table")
            dropped_entities = (
                b.resolve_entities_for_rows({rtid: set(dropped_ids)}) if (rtid and dropped_ids) else {}
            )
            alerts.append(
                {
                    "code": "SILENT_LAYER_ROW_DROP",
                    "severity": "WARN",
                    "layer_id": lyr.get("layer_id"),
                    "geom": lyr.get("geom"),
                    "n_raw": r_acc.get("n_raw"),
                    "n_rendered": r_acc.get("n_built"),
                    "n_dropped_na": n_na,
                    "n_dropped_oob": n_oob,
                    "dropped_entities": {k: v["values"][:12] for k, v in dropped_entities.items()},
                }
            )

        layers_compact.append(
            {
                "layer_id": lyr.get("layer_id"),
                "semantic_key": lyr.get("semantic_key"),
                "subplot": lyr.get("subplot"),
                "geom": lyr.get("geom"),
                "stat": lyr.get("stat"),
                "position": lyr.get("position"),
                "aes": lyr.get("aes") or {},
                "raw_table": lyr.get("raw_table"),
                "built_table": lyr.get("built_table"),
                "scale_refs": lyr.get("scale_refs") or {},
                "stat_columns": lyr.get("stat_columns") or {},
                "params": lyr.get("params") or {},
                "row_accounting": r_acc,
            }
        )

    if b.omitted:
        alerts.append(
            {
                "code": "BUNDLE_OMISSIONS",
                "severity": "WARN",
                "count": len(b.omitted),
                "items": [{"kind": o.get("kind"), "id": o.get("id"), "reason": o.get("reason")} for o in b.omitted[:8]],
            }
        )

    # 3. Panels
    panels_compact = [
        {
            "panel_id": p.get("panel_id"),
            "subplot": p.get("subplot"),
            "panel_role": p.get("panel_role"),
            "facet_vars": p.get("facet_vars") or {},
            "bbox_pt": p.get("bbox_pt"),
            "x_domain": p.get("x_domain"),
            "y_domain": p.get("y_domain"),
            "x_data_domain": p.get("x_data_domain"),
            "y_data_domain": p.get("y_data_domain"),
            "x_trans": p.get("x_trans"),
            "y_trans": p.get("y_trans"),
            "aspect_lock": p.get("aspect_lock"),
            "resize_mode": p.get("resize_mode", "free_xy"),
        }
        for p in (ir.get("panels") or [])
    ]

    # 4. Scales & semantic palette dictionary
    scales_compact = [
        {
            "scale_id": s.get("scale_id"),
            "semantic_key": s.get("semantic_key"),
            "aesthetic": s.get("aesthetic"),
            "field": s.get("field"),
            "name": s.get("name"),
            "scale_type": s.get("scale_type"),
            "trans": s.get("trans"),
            "limits": s.get("limits"),
            "oob": s.get("oob"),
            "palette_map": (s.get("map") or [])[:12],
        }
        for s in (ir.get("scales") or [])
    ]

    # 5. Entities & dendrogram trees
    entities_compact = [
        {
            "entity_role": e.get("entity_role"),
            "name": e.get("name"),
            "n_distinct": e.get("n_distinct"),
            "domain_sha256": e.get("domain_sha256"),
            "sample_values": (e.get("sample_values") or [])[:6],
        }
        for e in (am.get("entities") or [])
    ]

    trees_compact = [
        {
            "tree_id": t.get("tree_id"),
            "heatmap": t.get("heatmap"),
            "axis": t.get("axis"),
            "slice": t.get("slice"),
            "leaf_id": t.get("leaf_id"),
            "n_leaves": t.get("n_leaves"),
            "root_node_id": t.get("root_node_id"),
            "n_branches": len(t.get("nodes") or []),
        }
        for t in (ir.get("trees") or [])
    ]

    # 6. Key text blocks (titles, axis labels, facet strips)
    key_texts: list[dict[str, Any]] = []
    seen_blocks: set[str] = set()
    for tx in b.texts:
        role = tx.get("semantic_role")
        bid = str(tx.get("text_block_id") or tx.get("element_id") or "")
        if role in ("plot_title", "plot_caption", "axis_title", "strip_label") and bid not in seen_blocks:
            seen_blocks.add(bid)
            key_texts.append(
                {
                    "text_block_id": bid,
                    "role": role,
                    "subplot": tx.get("subplot"),
                    "text": tx.get("block_text") or tx.get("text"),
                }
            )

    tables_compact = [
        {
            "table_id": t.get("table_id"),
            "role": t.get("role"),
            "format": t.get("format"),
            "nrow": t.get("nrow"),
            "ncol": t.get("ncol"),
            "included": t.get("included", True),
            "columns": [c.get("name") for c in (t.get("columns") or [])[:20]],
        }
        for t in (am.get("tables") or [])
    ]

    gate_status = "WARN" if alerts else "PASS"
    return {
        "ok": True,
        "gate_status": gate_status,
        "bundle_path": str(b.path),
        "container_kind": b.container_kind,
        "capture_id": b.capture_id,
        "parent_capture_id": b.parent_capture_id,
        "schema_version": b.schema_version,
        "package_version": am.get("package_version"),
        "page": {
            "engine": page.get("engine"),
            "width_in": page.get("width_in"),
            "height_in": page.get("height_in"),
            "width_pt": page.get("width_pt"),
            "height_pt": page.get("height_pt"),
            "n_panels": scene.get("n_panels"),
            "n_leaves": scene.get("n_leaves"),
            "n_elements": scene.get("n_elements"),
            "dense_leaves": scene.get("dense_leaves") or [],
        },
        "alerts": alerts,
        "panels": panels_compact,
        "layers": layers_compact,
        "scales": scales_compact,
        "entities": entities_compact,
        "trees": trees_compact,
        "tables": tables_compact,
        "key_texts": key_texts[:24],
        "has_guides": bool(ir.get("guides")),
        "has_role_contracts": bool(scene.get("role_contracts")),
        "sidecars": {
            "has_view_dir": b.default_view_dir().is_dir(),
            "has_work_dir": b.default_work_dir().is_dir(),
        },
    }
