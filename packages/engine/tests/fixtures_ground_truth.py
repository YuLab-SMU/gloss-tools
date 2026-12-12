"""Independent, R-free synthetic ground-truth `.gloss` fixture builders for deterministic tests.

All expected counts, entity sets, row IDs, and layer metrics are declared directly from the
fixed synthetic input tables and primitive manifests below — never computed by calling the
engine functions under test.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _csv_bytes(cols: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(cols)
    for row in rows:
        w.writerow(["" if v is None else v for v in row])
    return buf.getvalue().encode("utf-8")


def _write_bundle(bdir: Path, files: dict[str, bytes], *, capture_id: str, parent_capture_id: str | None = None) -> Path:
    bdir.mkdir(parents=True, exist_ok=True)
    mf_entries: list[dict[str, Any]] = []
    for rel, content in sorted(files.items()):
        fp = bdir / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(content)
        mf_entries.append({"path": rel, "bytes": len(content), "sha256": _sha256(content)})
    manifest: dict[str, Any] = {
        "schema_version": "1.3.0",
        "package_version": "0.2.0",
        "capture_id": capture_id,
        "files": mf_entries,
    }
    if parent_capture_id:
        manifest["parent_capture_id"] = parent_capture_id
    (bdir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return bdir


def build_scatter_text_ground_truth(
    root: Path,
    *,
    fig_name: str = "fig_gt_scatter",
    parent_capture_id: str | None = None,
    version: int = 1,
    include_errorbar_layers: bool = True,
    source_code: str | None = None,
    extra_title: str | None = None,
) -> tuple[Path, dict[str, Any]]:
    """Build a minimal deterministic `.gloss` bundle with:

    - A scatter layer (`GeomPoint`, `StatIdentity`, `data_mark`)
    - A text layer (`GeomText`, `StatIdentity`, `data_label`) sharing the same `raw` table
    - Optional errorbar layer(s) (`GeomErrorbar`, `StatSummary`) with explicit `fun.data`
    - Two groups (`Promo`, `Regular`), one OOB dropped row, one NA dropped row, and a real zero value.

    Version 1 (`version=1`):
      - Promo (5 raw rows): S01(y=12), S02(y=0.0), S03(y=-8), S04(y=85 -> OOB dropped), S05(y=NA -> NA dropped)
        => raw=5, rendered=3 (row_ids [1,2,3], entities [S01,S02,S03])
      - Regular (4 raw rows): S06(y=5), S07(y=10), S08(y=15), S09(y=20)
        => raw=4, rendered=4 (row_ids [6,7,8,9], entities [S06,S07,S08,S09])
      - Text layer renders ONLY 2 labels (S01, S06) -> must never be conflated with point count!
      - Total raw=9, total rendered=7, dropped=[S04 (row 4, OOB), S05 (row 5, NA)].

    Version 2 (`version=2`):
      - Keeps S01..S09 (S04 still OOB dropped; S05 fixed with y=4.0 and now rendered!)
      - Adds S10 (Promo, y=18.0, rendered) and S11 (Regular, y=22.0, rendered)
      - Modifies S01 y from 12.0 -> 16.0
      - Promo: raw=6, rendered=5 (S01, S02, S03, S05, S10; S04 still OOB)
      - Regular: raw=5, rendered=5 (S06, S07, S08, S09, S11)
      - Total raw=11, total rendered=10, dropped=[S04 (row 4, OOB)].
    """
    bdir = root / f"{fig_name}.gloss"

    if version == 1:
        raw_rows = [
            # _row_id, store_id, campaign, budget_k, rating_pct, zero_metric, label
            [1, "S01", "Promo", 20.0, 12.0, 0.0, "S01"],
            [2, "S02", "Promo", 25.0, 0.0, 0.0, ""],
            [3, "S03", "Promo", 30.0, -8.0, 1.5, ""],
            [4, "S04", "Promo", 35.0, 85.0, 2.0, ""],   # OOB (y > 50)
            [5, "S05", "Promo", 40.0, "NA", 3.0, ""],   # NA
            [6, "S06", "Regular", 18.0, 5.0, 0.0, "S06"],
            [7, "S07", "Regular", 22.0, 10.0, 4.0, ""],
            [8, "S08", "Regular", 28.0, 15.0, 5.0, ""],
            [9, "S09", "Regular", 32.0, 20.0, 6.0, ""],
        ]
        dropped_oob_ids = [4]
        dropped_na_ids = [5]
        dropped_all_ids = [4, 5]
        rendered_ids = [1, 2, 3, 6, 7, 8, 9]
        text_rendered_ids = [1, 6]
        ground_truth = {
            "total_raw": 9,
            "total_rendered": 7,
            "promo_raw": 5,
            "promo_rendered": 3,
            "promo_rendered_row_ids": [1, 2, 3],
            "promo_rendered_entities": ["S01", "S02", "S03"],
            "regular_raw": 4,
            "regular_rendered": 4,
            "regular_rendered_row_ids": [6, 7, 8, 9],
            "regular_rendered_entities": ["S06", "S07", "S08", "S09"],
            "dropped_row_ids": [4, 5],
            "dropped_oob_entities": ["S04"],
            "dropped_na_entities": ["S05"],
            "text_rendered_total": 2,
            "text_rendered_promo": 1,
            "s02_rating_pct": 0.0,
            "promo_zero_metric_min": 0.0,
            "scatter_layer_key": "GeomPoint::StatIdentity::colour=campaign,x=budget_k,y=rating_pct",
            "text_layer_key": "GeomText::StatIdentity::colour=campaign,label=label,x=budget_k,y=rating_pct",
            "errorbar_se_layer_key": "GeomErrorbar::StatSummary::colour=campaign,group=campaign,x=budget_k,y=rating_pct",
        }
    else:
        raw_rows = [
            [1, "S01", "Promo", 20.0, 16.0, 0.0, "S01"],   # value changed 12 -> 16
            [2, "S02", "Promo", 25.0, 0.0, 0.0, ""],
            [3, "S03", "Promo", 30.0, -8.0, 1.5, ""],
            [4, "S04", "Promo", 35.0, 85.0, 2.0, ""],      # STILL OOB
            [5, "S05", "Promo", 40.0, 4.0, 3.0, ""],       # NA fixed -> now rendered!
            [6, "S06", "Regular", 18.0, 5.0, 0.0, "S06"],
            [7, "S07", "Regular", 22.0, 10.0, 4.0, ""],
            [8, "S08", "Regular", 28.0, 15.0, 5.0, ""],
            [9, "S09", "Regular", 32.0, 20.0, 6.0, ""],
            [10, "S10", "Promo", 45.0, 18.0, 2.5, ""],     # new Promo
            [11, "S11", "Regular", 36.0, 22.0, 7.0, ""],   # new Regular
        ]
        dropped_oob_ids = [4]
        dropped_na_ids = []
        dropped_all_ids = [4]
        rendered_ids = [1, 2, 3, 5, 6, 7, 8, 9, 10, 11]
        text_rendered_ids = [1, 6]
        ground_truth = {
            "total_raw": 11,
            "total_rendered": 10,
            "promo_raw": 6,
            "promo_rendered": 5,
            "promo_rendered_row_ids": [1, 2, 3, 5, 10],
            "promo_rendered_entities": ["S01", "S02", "S03", "S05", "S10"],
            "regular_raw": 5,
            "regular_rendered": 5,
            "regular_rendered_row_ids": [6, 7, 8, 9, 11],
            "regular_rendered_entities": ["S06", "S07", "S08", "S09", "S11"],
            "dropped_row_ids": [4],
            "dropped_oob_entities": ["S04"],
            "dropped_na_entities": [],
            "text_rendered_total": 2,
            "text_rendered_promo": 1,
            "s02_rating_pct": 0.0,
            "promo_zero_metric_min": 0.0,
            "scatter_layer_key": "GeomPoint::StatIdentity::colour=campaign,x=budget_k,y=rating_pct",
            "text_layer_key": "GeomText::StatIdentity::colour=campaign,label=label,x=budget_k,y=rating_pct",
            "errorbar_se_layer_key": "GeomErrorbar::StatSummary::colour=campaign,group=campaign,x=budget_k,y=rating_pct",
        }

    # Panel mapping: x in [10, 50] -> px [50, 350], y in [-60, 50] -> py [230, 30]
    def _px_x(xv: float) -> float:
        return round(50.0 + ((xv - 10.0) / 40.0) * 300.0, 2)

    def _px_y(yv: float) -> float:
        return round(230.0 - ((yv - (-60.0)) / 110.0) * 200.0, 2)

    built_point_rows: list[list[Any]] = []
    built_text_rows: list[list[Any]] = []
    elements: list[dict[str, Any]] = []
    circle_svg: list[str] = []
    text_svg: list[str] = []

    el_seq = 1
    for r in raw_rows:
        rid, sid, camp, bx, by, _zm, lbl = r
        colour = "#F8766D" if camp == "Promo" else "#00BFC4"
        grp = "1" if camp == "Promo" else "2"
        gkey = f"P1_G{grp}"
        is_rendered = rid in rendered_ids
        y_built = by if is_rendered else ""
        # Mirror ggplot2 built_layer behavior: dropped OOB/NA rows remain in built_layer with empty y!
        built_point_rows.append([rid, bx, y_built, colour, "1", grp, gkey, rid])
        built_text_rows.append([rid, lbl, bx, y_built, colour, "1", grp, gkey, rid])

        if is_rendered:
            cx = _px_x(float(bx))
            cy = _px_y(float(by))
            eid = f"E{el_seq:04d}"
            el_seq += 1
            elements.append(
                {
                    "element_id": eid,
                    "leaf_id": "L001",
                    "ordinal": len(circle_svg) + 1,
                    "tag": "circle",
                    "bbox_x0": round(cx - 3.0, 2),
                    "bbox_y0": round(cy - 3.0, 2),
                    "bbox_x1": round(cx + 3.0, 2),
                    "bbox_y1": round(cy + 3.0, 2),
                    "built_row_id": rid,
                    "style": f"fill:{colour};stroke:{colour};",
                }
            )
            circle_svg.append(
                f'<circle cx="{cx}" cy="{cy}" r="3" data-gloss-el="{eid}" style="fill:{colour};stroke:{colour};" />'
            )

        if rid in text_rendered_ids:
            cx = _px_x(float(bx))
            cy = _px_y(float(by)) - 8.0
            eid = f"E{el_seq:04d}"
            el_seq += 1
            elements.append(
                {
                    "element_id": eid,
                    "leaf_id": "L002",
                    "ordinal": len(text_svg) + 1,
                    "tag": "text",
                    "text": lbl,
                    "bbox_x0": round(cx - 10.0, 2),
                    "bbox_y0": round(cy - 5.0, 2),
                    "bbox_x1": round(cx + 10.0, 2),
                    "bbox_y1": round(cy + 5.0, 2),
                    "built_row_id": rid,
                }
            )
            text_svg.append(
                f'<text x="{cx}" y="{cy}" data-gloss-el="{eid}" style="font-size:9px;fill:{colour};">{lbl}</text>'
            )

    # Errorbar stat_summary layer (layer 3)
    err_svg: list[str] = []
    built_err_rows: list[list[Any]] = []
    groups_err: dict[str, list[int]] = {
        "P1_G1": ground_truth["promo_rendered_row_ids"],
        "P1_G2": ground_truth["regular_rendered_row_ids"],
    }
    if include_errorbar_layers:
        for gi, (gkey, camp, colour, x_pos, y_mean, se_val) in enumerate(
            [
                ("P1_G1", "Promo", "#F8766D", 25.0, 1.33, 5.81),
                ("P1_G2", "Regular", "#00BFC4", 25.0, 12.5, 3.23),
            ],
            start=1,
        ):
            built_err_rows.append([gi, x_pos, y_mean, y_mean - se_val, y_mean + se_val, colour, "1", str(gi), gkey])
            eid = f"E{el_seq:04d}"
            el_seq += 1
            xpt = _px_x(x_pos)
            y0pt = _px_y(y_mean + se_val)
            y1pt = _px_y(y_mean - se_val)
            elements.append(
                {
                    "element_id": eid,
                    "leaf_id": "L003",
                    "ordinal": gi,
                    "tag": "line",
                    "bbox_x0": xpt,
                    "bbox_y0": min(y0pt, y1pt),
                    "bbox_x1": xpt,
                    "bbox_y1": max(y0pt, y1pt),
                    "built_row_id": gi,
                    "group_id": gkey,
                }
            )
            err_svg.append(
                f'<line x1="{xpt}" y1="{y0pt}" x2="{xpt}" y2="{y1pt}" data-gloss-el="{eid}" style="stroke:{colour};" />'
            )

    # Legend / guide elements & axis tick labels (must NEVER be counted as data points!)
    leg_eid1 = f"E{el_seq:04d}"
    el_seq += 1
    leg_eid2 = f"E{el_seq:04d}"
    el_seq += 1
    title_eid = f"E{el_seq:04d}"
    el_seq += 1
    tick0_eid = f"E{el_seq:04d}"
    el_seq += 1
    tick50_eid = f"E{el_seq:04d}"
    el_seq += 1
    title_str = extra_title or f"Ground Truth Scatter v{version}"

    elements.extend(
        [
            {"element_id": leg_eid1, "leaf_id": "L004", "ordinal": 1, "tag": "circle", "bbox_x0": 370, "bbox_y0": 80, "bbox_x1": 376, "bbox_y1": 86},
            {"element_id": leg_eid2, "leaf_id": "L004", "ordinal": 2, "tag": "circle", "bbox_x0": 370, "bbox_y0": 100, "bbox_x1": 376, "bbox_y1": 106},
            {"element_id": title_eid, "leaf_id": "L005", "ordinal": 1, "tag": "text", "text": title_str, "bbox_x0": 50, "bbox_y0": 8, "bbox_x1": 240, "bbox_y1": 22},
            {"element_id": tick0_eid, "leaf_id": "L006", "ordinal": 1, "tag": "text", "text": "0", "bbox_x0": 25, "bbox_y0": 116, "bbox_x1": 40, "bbox_y1": 126},
            {"element_id": tick50_eid, "leaf_id": "L006", "ordinal": 2, "tag": "text", "text": "50", "bbox_x0": 22, "bbox_y0": 26, "bbox_x1": 40, "bbox_y1": 36},
        ]
    )

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="440pt" height="260pt" viewBox="0 0 440 260">'
        '<g id="L005" data-gloss-leaf="L005">'
        f'<text x="50" y="18" data-gloss-el="{title_eid}" style="font-size:12px;">{title_str}</text>'
        "</g>"
        '<g id="L006" data-gloss-leaf="L006">'
        f'<text x="38" y="121" data-gloss-el="{tick0_eid}" style="font-size:9px;">0</text>'
        f'<text x="38" y="31" data-gloss-el="{tick50_eid}" style="font-size:9px;">50</text>'
        "</g>"
        '<g id="L001" data-gloss-leaf="L001">'
        + "".join(circle_svg)
        + "</g>"
        '<g id="L002" data-gloss-leaf="L002">'
        + "".join(text_svg)
        + "</g>"
        + (f'<g id="L003" data-gloss-leaf="L003">{"".join(err_svg)}</g>' if include_errorbar_layers else "")
        + '<g id="L004" data-gloss-leaf="L004">'
        f'<circle cx="373" cy="83" r="3" data-gloss-el="{leg_eid1}" style="fill:#F8766D;stroke:#F8766D;" />'
        f'<circle cx="373" cy="103" r="3" data-gloss-el="{leg_eid2}" style="fill:#00BFC4;stroke:#00BFC4;" />'
        "</g></svg>"
    )
    svg_b = svg.encode("utf-8")

    layers: list[dict[str, Any]] = [
        {
            "layer_id": 1,
            "geom": "GeomPoint",
            "stat": "StatIdentity",
            "semantic_key": ground_truth["scatter_layer_key"],
            "raw_table": "raw",
            "built_table": "built_layer1",
            "aes": {"x": "budget_k", "y": "rating_pct", "colour": "campaign"},
            "scale_refs": {"colour": "scale_colour_1"},
            "params": {"na.rm": False, "size": 2.5},
            "row_accounting": {
                "n_raw": len(raw_rows),
                "n_built": len(rendered_ids),
                "n_dropped_na": len(dropped_na_ids),
                "n_dropped_oob": len(dropped_oob_ids),
                "dropped_raw_row_ids": dropped_all_ids,
            },
        },
        {
            "layer_id": 2,
            "geom": "GeomText",
            "stat": "StatIdentity",
            "semantic_key": ground_truth["text_layer_key"],
            "raw_table": "raw",
            "built_table": "built_layer2",
            "aes": {"x": "budget_k", "y": "rating_pct", "colour": "campaign", "label": "label"},
            "scale_refs": {"colour": "scale_colour_1"},
            "params": {"na.rm": False},
            "row_accounting": {
                "n_raw": len(raw_rows),
                "n_built": len(text_rendered_ids),
                "n_dropped_na": len(dropped_na_ids),
                "n_dropped_oob": len(dropped_oob_ids),
                "dropped_raw_row_ids": dropped_all_ids,
            },
        },
    ]
    leaves: list[dict[str, Any]] = [
        {"leaf_id": "L001", "grob_name": "geom_point.points.1", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": len(rendered_ids)},
        {"leaf_id": "L002", "grob_name": "GRID.text.2", "layout_slot": "panel", "semantic_role": "data_label", "edit_policy": "movable", "n_elements": len(text_rendered_ids)},
        {"leaf_id": "L004", "grob_name": "legend.key.points", "layout_slot": "guide-box-right", "semantic_role": "guide_key", "edit_policy": "style_only", "n_elements": 2},
        {"leaf_id": "L005", "grob_name": "plot.title", "layout_slot": "title", "semantic_role": "plot_title", "edit_policy": "movable", "n_elements": 1},
        {"leaf_id": "L006", "grob_name": "axis.text.y", "layout_slot": "axis-l", "semantic_role": "axis_tick", "edit_policy": "style_only", "n_elements": 2},
    ]
    lineage: list[dict[str, Any]] = [
        {"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "built_layer1", "cardinality": "N:1", "n_rows": len(raw_rows), "n_elements": len(rendered_ids), "semantic_role": "data_mark", "edit_policy": "geometry_locked", "lineage_tier": "row_exact"},
        {"leaf_id": "L002", "panel_id": "P1", "layer_id": 2, "table_id": "built_layer2", "cardinality": "N:1", "n_rows": len(raw_rows), "n_elements": len(text_rendered_ids), "semantic_role": "data_label", "edit_policy": "movable", "lineage_tier": "row_exact"},
        {"leaf_id": "L004", "panel_id": None, "layer_id": None, "table_id": None, "cardinality": "unlinked", "n_elements": 2, "semantic_role": "guide_key", "edit_policy": "style_only", "lineage_tier": "chrome"},
        {"leaf_id": "L005", "panel_id": None, "layer_id": None, "table_id": None, "cardinality": "unlinked", "n_elements": 1, "semantic_role": "plot_title", "edit_policy": "movable", "lineage_tier": "chrome"},
        {"leaf_id": "L006", "panel_id": None, "layer_id": None, "table_id": None, "cardinality": "unlinked", "n_elements": 2, "semantic_role": "axis_tick", "edit_policy": "style_only", "lineage_tier": "chrome", "attached_to": {"panel_ids": ["P1"], "side": "left", "align_axis": "y"}},
    ]

    if include_errorbar_layers:
        layers.append(
            {
                "layer_id": 3,
                "geom": "GeomErrorbar",
                "stat": "StatSummary",
                "semantic_key": ground_truth["errorbar_se_layer_key"],
                "raw_table": "raw",
                "built_table": "built_layer3",
                "aes": {"x": "budget_k", "y": "rating_pct", "colour": "campaign", "group": "campaign"},
                "params": {"fun.data": "mean_se", "na.rm": False},
                "row_accounting": {"n_raw": len(raw_rows), "n_built": len(built_err_rows), "n_dropped_na": 0, "n_dropped_oob": 0},
            }
        )
        leaves.append(
            {"leaf_id": "L003", "grob_name": "geom_errorbar.3", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": len(built_err_rows)}
        )
        lineage.append(
            {"leaf_id": "L003", "panel_id": "P1", "layer_id": 3, "table_id": "built_layer3", "cardinality": "stat_aggregated", "n_rows": len(built_err_rows), "n_elements": len(built_err_rows), "semantic_role": "data_mark", "edit_policy": "geometry_locked", "lineage_tier": "row_exact"}
        )

    capture_id = "sha256:" + _sha256(f"{fig_name}:v{version}:".encode("utf-8") + svg_b)
    am: dict[str, Any] = {
        "format": "gloss-asset-map",
        "package_version": "0.2.0",
        "schema_version": "1.3.0",
        "capture_id": capture_id,
        "page": {"engine": "ggplot", "width_pt": 440.0, "height_pt": 260.0},
        "scene": {
            "coord": {"unit": "pt", "origin": "top-left", "y_direction": "down", "viewBox": [0, 0, 440, 260]},
            "scene_svg": {"path": "scene/scene.svg", "bytes": len(svg_b), "sha256": _sha256(svg_b)},
            "n_panels": 1,
            "n_leaves": len(leaves),
            "n_elements": len(elements),
            "role_contracts": {
                "data_mark": {"locked": ["data_position", "row_binding", "mark_count"], "editable": ["color_token_palette", "point_size", "opacity"], "gated": ["subset_visibility", "axis_domain_clip"]},
                "data_label": {"locked": ["text_content", "target_row_binding"], "editable": ["label_offset", "font_size", "color"], "gated": ["label_text_override"]},
                "plot_title": {"locked": [], "editable": ["font_family", "font_size", "color"], "gated": []},
                "guide_key": {"locked": ["legend_mapping"], "editable": ["color"], "gated": []},
            },
        },
        "entities": [
            {
                "entity_role": "subject",
                "name": "store_id",
                "bindings": [{"table_id": "raw", "axis": "row", "column": "store_id", "unique": True}],
                "n_distinct": len(raw_rows),
                "sample_values": [r[1] for r in raw_rows[:5]],
            },
            {
                "entity_role": "group",
                "name": "campaign",
                "bindings": [{"table_id": "raw", "axis": "row", "column": "campaign", "unique": False}],
                "n_distinct": 2,
                "sample_values": ["Promo", "Regular"],
            },
        ],
        "ir": {
            "panels": [
                {
                    "panel_id": "P1",
                    "facet_vars": {},
                    "bbox_pt": [50.0, 30.0, 350.0, 230.0],
                    "x_domain": [10.0, 50.0],
                    "y_domain": [-60.0, 50.0],
                    "x_data_domain": [10.0, 50.0],
                    "y_data_domain": [-60.0, 50.0],
                    "x_trans": "identity",
                    "y_trans": "identity",
                    "coord": "CoordCartesian",
                }
            ],
            "layers": layers,
            "scales": [
                {
                    "scale_id": "scale_colour_1",
                    "aesthetics": ["colour"],
                    "type": "discrete",
                    "map": [
                        {"domain": "Promo", "value": "#F8766D"},
                        {"domain": "Regular", "value": "#00BFC4"},
                    ],
                    "mapping": {"Promo": "#F8766D", "Regular": "#00BFC4"},
                    "levels": ["Promo", "Regular"],
                },
                {
                    "scale_id": "scale_y_1",
                    "aesthetics": ["y"],
                    "type": "continuous",
                    "trans": "identity",
                    "limits": [-60.0, 50.0],
                    "units": "pct",
                },
            ],
            "guides": {
                "leaf_ids": ["L004"],
                "entries": [
                    {
                        "guide_id": "G1",
                        "kind": "legend",
                        "scale_ids": ["scale_colour_1"],
                        "items": [
                            {"domain": "Promo", "label": "Promo", "color": "#F8766D", "swatch_elements": [leg_eid1]},
                            {"domain": "Regular", "label": "Regular", "color": "#00BFC4", "swatch_elements": [leg_eid2]},
                        ],
                    }
                ],
            },
            "trees": [],
        },
        "lineage": lineage,
    }
    if parent_capture_id:
        am["parent_capture_id"] = parent_capture_id

    schema_tables = {
        "raw": {
            "role": "raw",
            "path": "tables/raw.csv",
            "columns": [
                {"name": "_row_id", "type": "integer"},
                {"name": "store_id", "type": "character", "entity_role": "subject"},
                {"name": "campaign", "type": "character", "entity_role": "group"},
                {"name": "budget_k", "type": "double"},
                {"name": "rating_pct", "type": "double"},
                {"name": "zero_metric", "type": "double"},
                {"name": "label", "type": "character"},
            ],
        },
        "built_layer1": {"role": "built", "path": "tables/built_layer1.csv", "columns": []},
        "built_layer2": {"role": "built", "path": "tables/built_layer2.csv", "columns": []},
    }
    files: dict[str, bytes] = {
        "assets/original.svg": svg_b,
        "assets/preview.png": b"\x89PNG\r\n\x1a\n" + (b"0" * 256),
        "scene/scene.svg": svg_b,
        "scene/leaves.json": json.dumps(leaves, indent=2).encode("utf-8"),
        "scene/elements.json": json.dumps(elements, indent=2).encode("utf-8"),
        "scene/texts.json": json.dumps(
            [{"element_id": title_eid, "semantic_role": "plot_title", "text": title_str}],
            indent=2,
        ).encode("utf-8"),
        "tables/raw.csv": _csv_bytes(["_row_id", "store_id", "campaign", "budget_k", "rating_pct", "zero_metric", "label"], raw_rows),
        "tables/built_layer1.csv": _csv_bytes(["_row_id", "x", "y", "colour", "PANEL", "group", "_group_key", "_raw_row_id"], built_point_rows),
        "tables/built_layer2.csv": _csv_bytes(["_row_id", "label", "x", "y", "colour", "PANEL", "group", "_group_key", "_raw_row_id"], built_text_rows),
        "sources/session.json": json.dumps({"r_version": "synthetic-test", "platform": "r-free"}).encode("utf-8"),
        "sources/code/plot.R": (source_code or f"# synthetic script for {fig_name} v{version}\n").encode("utf-8"),
        "omitted.json": b'{"omitted":[]}\n',
    }
    if include_errorbar_layers:
        schema_tables["built_layer3"] = {"role": "built", "path": "tables/built_layer3.csv", "columns": []}
        files["tables/built_layer3.csv"] = _csv_bytes(
            ["_row_id", "x", "y", "ymin", "ymax", "colour", "PANEL", "group", "_group_key"],
            built_err_rows,
        )
        files["tables/groups_built_layer3.json"] = json.dumps(groups_err, indent=2).encode("utf-8")

    files["tables/schema.json"] = json.dumps({"tables": schema_tables}, indent=2).encode("utf-8")
    files["asset-map.json"] = json.dumps(am, indent=2).encode("utf-8")

    _write_bundle(bdir, files, capture_id=capture_id, parent_capture_id=parent_capture_id)
    return bdir, ground_truth


def build_faceted_repeated_entity_bundle(root: Path, *, fig_name: str = "fig_gt_faceted") -> tuple[Path, dict[str, Any]]:
    """Build a 2-panel faceted bundle where the same subjects (S01, S02) appear in both panels (4 marks, 2 distinct subjects)."""
    bdir = root / f"{fig_name}.gloss"
    raw_rows = [
        [1, "S01", "P1", 10.0, 20.0],
        [2, "S02", "P1", 15.0, 25.0],
        [3, "S01", "P2", 12.0, 30.0],
        [4, "S02", "P2", 18.0, 35.0],
    ]
    built_rows = [
        [1, 10.0, 20.0, "1", "1", "P1_G1", 1],
        [2, 15.0, 25.0, "1", "1", "P1_G1", 2],
        [3, 12.0, 30.0, "2", "1", "P2_G1", 3],
        [4, 18.0, 35.0, "2", "1", "P2_G1", 4],
    ]
    elements = [
        {"element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "circle", "bbox_x0": 47, "bbox_y0": 97, "bbox_x1": 53, "bbox_y1": 103, "built_row_id": 1},
        {"element_id": "E0002", "leaf_id": "L001", "ordinal": 2, "tag": "circle", "bbox_x0": 97, "bbox_y0": 77, "bbox_x1": 103, "bbox_y1": 83, "built_row_id": 2},
        {"element_id": "E0003", "leaf_id": "L002", "ordinal": 1, "tag": "circle", "bbox_x0": 247, "bbox_y0": 67, "bbox_x1": 253, "bbox_y1": 73, "built_row_id": 3},
        {"element_id": "E0004", "leaf_id": "L002", "ordinal": 2, "tag": "circle", "bbox_x0": 297, "bbox_y0": 47, "bbox_x1": 303, "bbox_y1": 53, "built_row_id": 4},
    ]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="400pt" height="200pt" viewBox="0 0 400 200">'
        '<g id="L001" data-gloss-leaf="L001">'
        '<circle cx="50" cy="100" r="3" data-gloss-el="E0001" style="fill:#2563EB;" />'
        '<circle cx="100" cy="80" r="3" data-gloss-el="E0002" style="fill:#2563EB;" />'
        "</g>"
        '<g id="L002" data-gloss-leaf="L002">'
        '<circle cx="250" cy="70" r="3" data-gloss-el="E0003" style="fill:#2563EB;" />'
        '<circle cx="300" cy="50" r="3" data-gloss-el="E0004" style="fill:#2563EB;" />'
        "</g></svg>"
    )
    svg_b = svg.encode("utf-8")
    capture_id = "sha256:" + _sha256(f"{fig_name}:".encode("utf-8") + svg_b)
    am = {
        "format": "gloss-asset-map",
        "schema_version": "1.3.0",
        "capture_id": capture_id,
        "page": {"engine": "ggplot", "width_pt": 400.0, "height_pt": 200.0},
        "scene": {
            "scene_svg": {"path": "scene/scene.svg", "bytes": len(svg_b), "sha256": _sha256(svg_b)},
            "n_panels": 2,
            "n_leaves": 2,
            "n_elements": 4,
            "role_contracts": {"data_mark": {"locked": ["data_position"], "editable": ["color_token_palette"], "gated": []}},
        },
        "entities": [
            {"entity_role": "subject", "name": "store_id", "bindings": [{"table_id": "raw", "axis": "row", "column": "store_id", "unique": False}], "n_distinct": 2, "sample_values": ["S01", "S02"]},
        ],
        "ir": {
            "panels": [
                {"panel_id": "P1", "facet_vars": {"visit": "P1"}, "bbox_pt": [20.0, 20.0, 180.0, 180.0], "x_domain": [0, 20], "y_domain": [0, 40]},
                {"panel_id": "P2", "facet_vars": {"visit": "P2"}, "bbox_pt": [220.0, 20.0, 380.0, 180.0], "x_domain": [0, 20], "y_domain": [0, 40]},
            ],
            "layers": [
                {
                    "layer_id": 1,
                    "geom": "GeomPoint",
                    "stat": "StatIdentity",
                    "semantic_key": "GeomPoint::StatIdentity::x=x,y=y",
                    "raw_table": "raw",
                    "built_table": "built_layer1",
                    "aes": {"x": "x", "y": "y"},
                    "row_accounting": {"n_raw": 4, "n_built": 4, "n_dropped_na": 0, "n_dropped_oob": 0},
                }
            ],
            "scales": [],
        },
        "lineage": [
            {"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "built_layer1", "cardinality": "N:1", "n_rows": 2, "n_elements": 2, "semantic_role": "data_mark", "edit_policy": "geometry_locked", "lineage_tier": "row_exact"},
            {"leaf_id": "L002", "panel_id": "P2", "layer_id": 1, "table_id": "built_layer1", "cardinality": "N:1", "n_rows": 2, "n_elements": 2, "semantic_role": "data_mark", "edit_policy": "geometry_locked", "lineage_tier": "row_exact"},
        ],
    }
    files = {
        "assets/original.svg": svg_b,
        "scene/scene.svg": svg_b,
        "scene/leaves.json": json.dumps([
            {"leaf_id": "L001", "semantic_role": "data_mark", "n_elements": 2},
            {"leaf_id": "L002", "semantic_role": "data_mark", "n_elements": 2},
        ]).encode("utf-8"),
        "scene/elements.json": json.dumps(elements).encode("utf-8"),
        "scene/texts.json": b"[]",
        "tables/raw.csv": _csv_bytes(["_row_id", "store_id", "visit", "x", "y"], raw_rows),
        "tables/built_layer1.csv": _csv_bytes(["_row_id", "x", "y", "PANEL", "group", "_group_key", "_raw_row_id"], built_rows),
        "tables/schema.json": json.dumps({"tables": {"raw": {"role": "raw", "path": "tables/raw.csv", "columns": []}}}).encode("utf-8"),
        "asset-map.json": json.dumps(am, indent=2).encode("utf-8"),
        "omitted.json": b'{"omitted":[]}\n',
    }
    _write_bundle(bdir, files, capture_id=capture_id)
    return bdir, {
        "total_marks": 4,
        "panel_p1_marks": 2,
        "panel_p2_marks": 2,
        "distinct_subjects_total": 2,
        "distinct_subjects_p1": 2,
    }


def build_multilayer_conflict_bundle(root: Path, *, fig_name: str = "fig_gt_conflict") -> Path:
    """Build a bundle with TWO `data_mark` point layers sharing `raw` but having DIFFERENT rendered counts (conflict without layer_key)."""
    bdir = root / f"{fig_name}.gloss"
    raw_rows = [
        [1, "S01", "A", 1.0, 2.0],
        [2, "S02", "A", 2.0, 4.0],
        [3, "S03", "A", 3.0, 6.0],
        [4, "S04", "B", 4.0, 8.0],
    ]
    built1 = [
        [1, 1.0, 2.0, "1", "1", "P1_G1", 1],
        [2, 2.0, 4.0, "1", "1", "P1_G1", 2],
        [3, 3.0, "", "1", "1", "P1_G1", 3],  # dropped in layer 1
        [4, 4.0, 8.0, "1", "2", "P1_G2", 4],
    ]
    built2 = [
        [1, 1.0, 2.0, "1", "1", "P1_G1", 1],
        [2, 2.0, 4.0, "1", "1", "P1_G1", 2],
        [3, 3.0, 6.0, "1", "1", "P1_G1", 3],  # rendered in layer 2!
        [4, 4.0, 8.0, "1", "2", "P1_G2", 4],
    ]
    elements = [
        {"element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "circle", "bbox_x0": 47, "bbox_y0": 97, "bbox_x1": 53, "bbox_y1": 103, "built_row_id": 1},
        {"element_id": "E0002", "leaf_id": "L001", "ordinal": 2, "tag": "circle", "bbox_x0": 77, "bbox_y0": 87, "bbox_x1": 83, "bbox_y1": 93, "built_row_id": 2},
        {"element_id": "E0003", "leaf_id": "L001", "ordinal": 3, "tag": "circle", "bbox_x0": 137, "bbox_y0": 67, "bbox_x1": 143, "bbox_y1": 73, "built_row_id": 4},
        {"element_id": "E0004", "leaf_id": "L002", "ordinal": 1, "tag": "circle", "bbox_x0": 47, "bbox_y0": 97, "bbox_x1": 53, "bbox_y1": 103, "built_row_id": 1},
        {"element_id": "E0005", "leaf_id": "L002", "ordinal": 2, "tag": "circle", "bbox_x0": 77, "bbox_y0": 87, "bbox_x1": 83, "bbox_y1": 93, "built_row_id": 2},
        {"element_id": "E0006", "leaf_id": "L002", "ordinal": 3, "tag": "circle", "bbox_x0": 107, "bbox_y0": 77, "bbox_x1": 113, "bbox_y1": 83, "built_row_id": 3},
        {"element_id": "E0007", "leaf_id": "L002", "ordinal": 4, "tag": "circle", "bbox_x0": 137, "bbox_y0": 67, "bbox_x1": 143, "bbox_y1": 73, "built_row_id": 4},
    ]
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="200pt" height="150pt" viewBox="0 0 200 150"><g id="L001"></g><g id="L002"></g></svg>'
    svg_b = svg.encode("utf-8")
    capture_id = "sha256:" + _sha256(f"{fig_name}:".encode("utf-8") + svg_b)
    am = {
        "format": "gloss-asset-map",
        "schema_version": "1.3.0",
        "capture_id": capture_id,
        "page": {"engine": "ggplot", "width_pt": 200.0, "height_pt": 150.0},
        "scene": {"scene_svg": {"path": "scene/scene.svg", "bytes": len(svg_b), "sha256": _sha256(svg_b)}, "n_panels": 1, "n_leaves": 2, "n_elements": 7},
        "entities": [{"entity_role": "subject", "name": "store_id", "bindings": [{"table_id": "raw", "axis": "row", "column": "store_id", "unique": True}], "n_distinct": 4}],
        "ir": {
            "panels": [{"panel_id": "P1", "bbox_pt": [10, 10, 190, 140]}],
            "layers": [
                {
                    "layer_id": 1,
                    "geom": "GeomPoint",
                    "stat": "StatIdentity",
                    "semantic_key": "GeomPoint::StatIdentity::layer=filtered",
                    "raw_table": "raw",
                    "built_table": "built_layer1",
                    "params": {"fun.data": "mean_se"},
                    "row_accounting": {"n_raw": 4, "n_built": 3, "n_dropped_na": 0, "n_dropped_oob": 1, "dropped_raw_row_ids": [3]},
                },
                {
                    "layer_id": 2,
                    "geom": "GeomPoint",
                    "stat": "StatIdentity",
                    "semantic_key": "GeomPoint::StatIdentity::layer=full",
                    "raw_table": "raw",
                    "built_table": "built_layer2",
                    "params": {"fun.data": "mean_sdl"},
                    "row_accounting": {"n_raw": 4, "n_built": 4, "n_dropped_na": 0, "n_dropped_oob": 0},
                },
            ],
            "scales": [],
        },
        "lineage": [
            {"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "built_layer1", "cardinality": "N:1", "n_rows": 4, "n_elements": 3, "semantic_role": "data_mark", "lineage_tier": "row_exact"},
            {"leaf_id": "L002", "panel_id": "P1", "layer_id": 2, "table_id": "built_layer2", "cardinality": "N:1", "n_rows": 4, "n_elements": 4, "semantic_role": "data_mark", "lineage_tier": "row_exact"},
        ],
    }
    files = {
        "assets/original.svg": svg_b,
        "scene/scene.svg": svg_b,
        "scene/leaves.json": json.dumps([
            {"leaf_id": "L001", "semantic_role": "data_mark", "n_elements": 3},
            {"leaf_id": "L002", "semantic_role": "data_mark", "n_elements": 4},
        ]).encode("utf-8"),
        "scene/elements.json": json.dumps(elements).encode("utf-8"),
        "scene/texts.json": b"[]",
        "tables/raw.csv": _csv_bytes(["_row_id", "store_id", "grp", "x", "y"], raw_rows),
        "tables/built_layer1.csv": _csv_bytes(["_row_id", "x", "y", "PANEL", "group", "_group_key", "_raw_row_id"], built1),
        "tables/built_layer2.csv": _csv_bytes(["_row_id", "x", "y", "PANEL", "group", "_group_key", "_raw_row_id"], built2),
        "tables/schema.json": json.dumps({"tables": {"raw": {"role": "raw", "path": "tables/raw.csv", "columns": []}}}).encode("utf-8"),
        "asset-map.json": json.dumps(am, indent=2).encode("utf-8"),
        "omitted.json": b'{"omitted":[]}\n',
    }
    return _write_bundle(bdir, files, capture_id=capture_id)


def build_unmapped_layer_bundle(root: Path, *, fig_name: str = "fig_gt_unmapped") -> Path:
    """Build a bundle where `built_layer1` lacks `_raw_row_id` and elements lack `built_row_id` so grouped `n_rendered` is UNVERIFIABLE."""
    bdir = root / f"{fig_name}.gloss"
    raw_rows = [
        [1, "S01", "Promo", 10.0, 20.0],
        [2, "S02", "Promo", 20.0, 85.0],
        [3, "S03", "Regular", 30.0, 15.0],
    ]
    built_rows = [
        [1, 10.0, 20.0, "1", "1"],
        [2, 30.0, 15.0, "1", "2"],
    ]
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="200pt" height="150pt" viewBox="0 0 200 150"><g id="L001"><image x="0" y="0" width="200" height="150"/></g></svg>'
    svg_b = svg.encode("utf-8")
    capture_id = "sha256:" + _sha256(f"{fig_name}:".encode("utf-8") + svg_b)
    am = {
        "format": "gloss-asset-map",
        "schema_version": "1.3.0",
        "capture_id": capture_id,
        "page": {"engine": "ggplot", "width_pt": 200.0, "height_pt": 150.0},
        "scene": {"scene_svg": {"path": "scene/scene.svg", "bytes": len(svg_b), "sha256": _sha256(svg_b)}, "n_panels": 1, "n_leaves": 1, "n_elements": 1},
        "entities": [{"entity_role": "subject", "name": "store_id", "bindings": [{"table_id": "raw", "axis": "row", "column": "store_id", "unique": True}], "n_distinct": 3}],
        "ir": {
            "panels": [{"panel_id": "P1", "bbox_pt": [10, 10, 190, 140]}],
            "layers": [
                {
                    "layer_id": 1,
                    "geom": "GeomPoint",
                    "stat": "StatIdentity",
                    "semantic_key": "GeomPoint::StatIdentity::x=x,y=y",
                    "raw_table": "raw",
                    "built_table": "built_layer1",
                    # Notice: n_dropped_oob=1 but NO dropped_raw_row_ids and NO _raw_row_id mapping!
                    "row_accounting": {"n_raw": 3, "n_built": 2, "n_dropped_na": 0, "n_dropped_oob": 1},
                }
            ],
            "scales": [],
        },
        "lineage": [
            {"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "built_layer1", "cardinality": "rasterized", "n_rows": 2, "n_elements": 1, "semantic_role": "data_mark", "lineage_tier": "degraded"},
        ],
    }
    files = {
        "assets/original.svg": svg_b,
        "scene/scene.svg": svg_b,
        "scene/leaves.json": json.dumps([{"leaf_id": "L001", "semantic_role": "data_mark", "n_elements": 1, "dense": True}]).encode("utf-8"),
        "scene/elements.json": json.dumps([{"element_id": "E0001", "leaf_id": "L001", "tag": "image"}]).encode("utf-8"),
        "scene/texts.json": b"[]",
        "tables/raw.csv": _csv_bytes(["_row_id", "store_id", "campaign", "x", "y"], raw_rows),
        "tables/built_layer1.csv": _csv_bytes(["_row_id", "x", "y", "PANEL", "group"], built_rows),
        "tables/schema.json": json.dumps({"tables": {"raw": {"role": "raw", "path": "tables/raw.csv", "columns": []}}}).encode("utf-8"),
        "asset-map.json": json.dumps(am, indent=2).encode("utf-8"),
        "omitted.json": b'{"omitted":[]}\n',
    }
    return _write_bundle(bdir, files, capture_id=capture_id)
