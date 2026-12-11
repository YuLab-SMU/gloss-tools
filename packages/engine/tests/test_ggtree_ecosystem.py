"""Regression suite for phylogenetic ir.trees, MRCA focus/replay, ggnewscale fidelity, and polar collisions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from gloss_tools.audit import audit_bundle
from gloss_tools.bundle import GlossBundle
from gloss_tools.fidelity_gate import verify_view
from gloss_tools.focus import focus_decode, focus_locate
from gloss_tools.semantic_graph import build_semantic_graph
from gloss_tools.view_compiler import compile_view, replay_view


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_phylo_bundle(
    root: Path,
    *,
    tips: list[str],
    root_node_id: str = "5",
    clade_node_id: str = "6",
    clade_members: list[str] | None = None,
    include_ggnewscale_and_const_bar: bool = False,
    polar_rotated: bool = False,
    clipped_tip_idx: int | None = None,
    tip_spacing_pt: float = 35.0,
    label_font_px: float = 9.0,
) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "assets").mkdir(exist_ok=True)
    (root / "scene").mkdir(exist_ok=True)
    (root / "tables").mkdir(exist_ok=True)

    clade_members = clade_members or tips[:2]
    n_tips = len(tips)
    # Build raw.csv with tips + 2 internal nodes (root + clade)
    raw_lines = ["_row_id,parent,node,branch.length,label,isTip,x,y,host,titer"]
    for i, t in enumerate(tips, start=1):
        par = clade_node_id if t in clade_members else root_node_id
        host = "Human" if "human" in t else "Avian"
        raw_lines.append(f"{i},{par},{i},0.2,{t},TRUE,0.5,{i},{host},{6.0 + i * 0.5:.2f}")
    raw_lines.append(f"{n_tips + 1},{root_node_id},{root_node_id},0.0,Node_1,FALSE,0.0,2.5,,")
    raw_lines.append(f"{n_tips + 2},{root_node_id},{clade_node_id},0.3,Node_2,FALSE,0.2,1.5,,")
    raw_csv = "\n".join(raw_lines) + "\n"

    # Built layer 1: tip points with _raw_row_id
    b1_lines = ["_row_id,node,x,y,colour,PANEL,group,_group_key,_raw_row_id"]
    for i, t in enumerate(tips, start=1):
        col = "#DC2626" if "human" in t else "#2563EB"
        b1_lines.append(f"{i},{i},0.5,{i},{col},1,1,P1_G1,{i}")
    b1_csv = "\n".join(b1_lines) + "\n"

    # Build SVG + elements + leaves + scales + guides
    svg_groups = [
        '<g id="L001" data-gloss-leaf="L001"><rect x="20" y="20" width="360" height="240" data-gloss-el="E0001" style="fill: #FFFFFF; stroke: #CBD5E1;" /></g>'
    ]
    elements = [
        {
            "element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "rect",
            "bbox_x0": 20.0, "bbox_y0": 20.0, "bbox_x1": 380.0, "bbox_y1": 260.0,
            "fill": "#FFFFFF", "stroke": "#CBD5E1", "color_token": None, "fill_token": None,
        }
    ]
    leaves = [
        {"leaf_id": "L001", "grob_name": "panel.background", "layout_slot": "panel", "semantic_role": "panel_frame", "edit_policy": "style_only", "n_elements": 1}
    ]
    lineage = [
        {"leaf_id": "L001", "panel_id": "P1", "layer_id": None, "table_id": None, "semantic_role": "panel_frame", "edit_policy": "style_only"}
    ]

    eid_seq = 1
    # L002: tip points (data_mark)
    pt_tags = []
    for i, t in enumerate(tips, start=1):
        eid_seq += 1
        eid = f"E{eid_seq:04d}"
        col = "#DC2626" if "human" in t else "#2563EB"
        dom = "Human" if "human" in t else "Avian"
        cx, cy = 120.0, 50.0 + i * tip_spacing_pt
        pt_tags.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="3.50" data-gloss-el="{eid}" style="stroke: {col}; fill: {col};" />')
        elements.append({
            "element_id": eid, "leaf_id": "L002", "ordinal": i, "tag": "circle",
            "bbox_x0": cx - 3.5, "bbox_y0": cy - 3.5, "bbox_x1": cx + 3.5, "bbox_y1": cy + 3.5,
            "fill": col, "stroke": col, "built_row_id": i,
            "color_token": f"S3_colour::{dom}", "fill_token": None,
            "clipped_out": (clipped_tip_idx == i),
        })
    svg_groups.append(f'<g id="L002" data-gloss-leaf="L002">{"".join(pt_tags)}</g>')
    leaves.append({"leaf_id": "L002", "grob_name": "geom_point.points", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": n_tips})
    lineage.append({"leaf_id": "L002", "panel_id": "P1", "layer_id": 1, "table_id": "built_layer1", "semantic_role": "data_mark", "edit_policy": "geometry_locked"})

    # L003: tip labels (data_label; optionally overlapping rotated polar labels!)
    lbl_tags = []
    for i, t in enumerate(tips, start=1):
        eid_seq += 1
        eid = f"E{eid_seq:04d}"
        if polar_rotated:
            # Deliberately collide rotated labels near the same angle
            tx, ty, deg = 210.0, 140.0 + (i - 1) * 1.5, -25.0
            lbl_tags.append(f'<text transform="translate({tx:.2f},{ty:.2f}) rotate({deg:.1f})" data-gloss-el="{eid}" style="font-size: 9.00px; font-family: Arial;">{t}</text>')
            elements.append({
                "element_id": eid, "leaf_id": "L003", "ordinal": i, "tag": "text", "text": t,
                "bbox_x0": tx, "bbox_y0": ty - 8, "bbox_x1": tx + 80, "bbox_y1": ty + 2,
                "built_row_id": i, "color_token": None, "fill_token": None, "rotation": deg,
            })
        else:
            tx, ty = 132.0, 50.0 + i * tip_spacing_pt
            lbl_tags.append(f'<text x="{tx:.2f}" y="{ty:.2f}" data-gloss-el="{eid}" style="font-size: {label_font_px:.2f}px; font-family: Arial;">{t}</text>')
            elements.append({
                "element_id": eid, "leaf_id": "L003", "ordinal": i, "tag": "text", "text": t,
                "bbox_x0": tx, "bbox_y0": ty - 0.8 * label_font_px, "bbox_x1": tx + 80, "bbox_y1": ty + 0.25 * label_font_px,
                "built_row_id": i, "color_token": None, "fill_token": None,
            })
    svg_groups.append(f'<g id="L003" data-gloss-leaf="L003">{"".join(lbl_tags)}</g>')
    leaves.append({"leaf_id": "L003", "grob_name": "GRID.text", "layout_slot": "panel", "semantic_role": "data_label", "edit_policy": "movable", "n_elements": n_tips})
    lineage.append({"leaf_id": "L003", "panel_id": "P1", "layer_id": 2, "table_id": "built_layer1", "semantic_role": "data_label", "edit_policy": "movable"})

    # L004: locked scale_bar text ("0.5")
    eid_seq += 1
    sb_eid = f"E{eid_seq:04d}"
    svg_groups.append(f'<g id="L004" data-gloss-leaf="L004"><text x="45.00" y="245.00" data-gloss-el="{sb_eid}" style="font-size: 9.00px; font-family: Arial;">0.5</text></g>')
    elements.append({
        "element_id": sb_eid, "leaf_id": "L004", "ordinal": 1, "tag": "text", "text": "0.5",
        "bbox_x0": 45.0, "bbox_y0": 236.0, "bbox_x1": 60.0, "bbox_y1": 246.0,
        "color_token": None, "fill_token": None,
    })
    leaves.append({"leaf_id": "L004", "grob_name": "GRID.text.sb", "layout_slot": "panel", "semantic_role": "scale_bar", "edit_policy": "geometry_locked", "n_elements": 1})
    lineage.append({"leaf_id": "L004", "panel_id": "P1", "layer_id": 3, "table_id": None, "semantic_role": "scale_bar", "edit_policy": "geometry_locked"})

    scales = [
        {
            "scale_id": "S3_colour", "semantic_key": "colour::host", "aesthetic": "colour", "channel": "colour",
            "field": "host", "scale_type": "discrete",
            "map": [{"domain": "Avian", "value": "#2563EB", "label": "Avian"}, {"domain": "Human", "value": "#DC2626", "label": "Human"}],
        }
    ]
    # Guide swatches for S3_colour
    eid_seq += 1
    sw_a = f"E{eid_seq:04d}"
    eid_seq += 1
    sw_h = f"E{eid_seq:04d}"
    svg_groups.append(
        f'<g id="L005" data-gloss-leaf="L005">'
        f'<circle cx="400.00" cy="60.00" r="3.50" data-gloss-el="{sw_a}" style="fill: #2563EB; stroke: #2563EB;" />'
        f'<circle cx="400.00" cy="80.00" r="3.50" data-gloss-el="{sw_h}" style="fill: #DC2626; stroke: #DC2626;" />'
        f'</g>'
    )
    elements.extend([
        {"element_id": sw_a, "leaf_id": "L005", "ordinal": 1, "tag": "circle", "bbox_x0": 396.5, "bbox_y0": 56.5, "bbox_x1": 403.5, "bbox_y1": 63.5, "fill": "#2563EB", "stroke": "#2563EB", "color_token": "S3_colour::Avian", "fill_token": None},
        {"element_id": sw_h, "leaf_id": "L005", "ordinal": 2, "tag": "circle", "bbox_x0": 396.5, "bbox_y0": 76.5, "bbox_x1": 403.5, "bbox_y1": 83.5, "fill": "#DC2626", "stroke": "#DC2626", "color_token": "S3_colour::Human", "fill_token": None},
    ])
    leaves.append({"leaf_id": "L005", "grob_name": "GRID.points.leg", "layout_slot": "guide-box-right", "semantic_role": "guide_key", "edit_policy": "style_only", "n_elements": 2})
    lineage.append({"leaf_id": "L005", "panel_id": None, "layer_id": None, "table_id": None, "semantic_role": "guide_key", "edit_policy": "style_only"})

    guides_entries = [
        {
            "guide_id": "G1", "title": "Host", "kind": "legend", "scale_id": "S3_colour", "scale_ids": ["S3_colour"],
            "items": [
                {"domain": "Avian", "label": "Avian", "swatch_elements": [sw_a]},
                {"domain": "Human", "label": "Human", "swatch_elements": [sw_h]},
            ],
        }
    ]
    layers = [
        {
            "layer_id": 1, "semantic_key": "GeomInteractivePointGGtree::StatTreeLabel",
            "geom": "GeomInteractivePointGGtree", "stat": "StatTreeLabel", "archetype": "unit_mark",
            "raw_table": "raw", "built_table": "built_layer1",
            "scale_refs": {"colour": "S3_colour"},
            "row_accounting": {
                "n_raw": n_tips + 2, "n_built": n_tips, "n_dropped_na": 0, "n_dropped_oob": 0, "n_filtered_subset": 2,
                **({"n_clipped_viewport": 1, "clipped_raw_row_ids": [clipped_tip_idx]} if clipped_tip_idx else {}),
            },
        },
        {
            "layer_id": 2, "semantic_key": "GeomInteractiveTextGGtree::StatTreeLabel",
            "geom": "GeomInteractiveTextGGtree", "stat": "StatTreeLabel", "archetype": "label",
            "raw_table": "raw", "built_table": "built_layer1",
            "row_accounting": {"n_raw": n_tips + 2, "n_built": n_tips, "n_dropped_na": 0, "n_dropped_oob": 0, "n_filtered_subset": 2},
        },
        {
            "layer_id": 3, "semantic_key": "GeomText::StatTreeScaleText",
            "geom": "GeomText", "stat": "StatTreeScaleText", "archetype": "scale_bar",
            "raw_table": None, "built_table": None,
        },
    ]

    if include_ggnewscale_and_const_bar:
        # L006: ggnewscale discrete fill tiles (S4_fill_ggnewscale_2)
        eid_seq += 1
        t1 = f"E{eid_seq:04d}"
        eid_seq += 1
        t2 = f"E{eid_seq:04d}"
        svg_groups.append(
            f'<g id="L006" data-gloss-leaf="L006">'
            f'<rect x="240" y="50" width="16" height="20" data-gloss-el="{t1}" style="fill: #CBD5E1; stroke: none;" />'
            f'<rect x="240" y="90" width="16" height="20" data-gloss-el="{t2}" style="fill: #EF4444; stroke: none;" />'
            f'</g>'
        )
        elements.extend([
            {"element_id": t1, "leaf_id": "L006", "ordinal": 1, "tag": "rect", "bbox_x0": 240.0, "bbox_y0": 50.0, "bbox_x1": 256.0, "bbox_y1": 70.0, "fill": "#CBD5E1", "stroke": None, "color_token": None, "fill_token": "S4_fill_ggnewscale_2::WT"},
            {"element_id": t2, "leaf_id": "L006", "ordinal": 2, "tag": "rect", "bbox_x0": 240.0, "bbox_y0": 90.0, "bbox_x1": 256.0, "bbox_y1": 110.0, "fill": "#EF4444", "stroke": None, "color_token": None, "fill_token": "S4_fill_ggnewscale_2::Mut"},
        ])
        leaves.append({"leaf_id": "L006", "grob_name": "geom_rect.tile1", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 2})
        lineage.append({"leaf_id": "L006", "panel_id": "P1", "layer_id": 4, "table_id": None, "semantic_role": "data_mark", "edit_policy": "geometry_locked"})

        # L007: continuous fill tile (S5_fill)
        eid_seq += 1
        c1 = f"E{eid_seq:04d}"
        svg_groups.append(f'<g id="L007" data-gloss-leaf="L007"><rect x="270" y="50" width="16" height="20" data-gloss-el="{c1}" style="fill: #440154; stroke: none;" /></g>')
        elements.append({"element_id": c1, "leaf_id": "L007", "ordinal": 1, "tag": "rect", "bbox_x0": 270.0, "bbox_y0": 50.0, "bbox_x1": 286.0, "bbox_y1": 70.0, "fill": "#440154", "stroke": None, "color_token": None, "fill_token": "S5_fill::continuous"})
        leaves.append({"leaf_id": "L007", "grob_name": "geom_rect.tile2", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 1})
        lineage.append({"leaf_id": "L007", "panel_id": "P1", "layer_id": 5, "table_id": None, "semantic_role": "data_mark", "edit_policy": "geometry_locked"})

        # L008: constant-fill unmapped bar (#3B82F6, NO tokens!)
        eid_seq += 1
        b_const = f"E{eid_seq:04d}"
        svg_groups.append(f'<g id="L008" data-gloss-leaf="L008"><rect x="300" y="50" width="30" height="20" data-gloss-el="{b_const}" style="fill: #3B82F6; stroke: none;" /></g>')
        elements.append({"element_id": b_const, "leaf_id": "L008", "ordinal": 1, "tag": "rect", "bbox_x0": 300.0, "bbox_y0": 50.0, "bbox_x1": 330.0, "bbox_y1": 70.0, "fill": "#3B82F6", "stroke": None, "color_token": None, "fill_token": None})
        leaves.append({"leaf_id": "L008", "grob_name": "geom_rect.constbar", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 1})
        lineage.append({"leaf_id": "L008", "panel_id": "P1", "layer_id": 6, "table_id": None, "semantic_role": "data_mark", "edit_policy": "geometry_locked"})

        # L009: guide swatches for S4_fill_ggnewscale_2 + colorbar image for S5_fill
        eid_seq += 1
        sw_wt = f"E{eid_seq:04d}"
        eid_seq += 1
        sw_mut = f"E{eid_seq:04d}"
        eid_seq += 1
        cb_img = f"E{eid_seq:04d}"
        svg_groups.append(
            f'<g id="L009" data-gloss-leaf="L009">'
            f'<rect x="400" y="120" width="10" height="10" data-gloss-el="{sw_wt}" style="fill: #CBD5E1; stroke: none;" />'
            f'<rect x="400" y="140" width="10" height="10" data-gloss-el="{sw_mut}" style="fill: #EF4444; stroke: none;" />'
            f'<image x="400" y="170" width="10" height="60" data-gloss-el="{cb_img}" href="data:image/png;base64,AAAA" />'
            f'</g>'
        )
        elements.extend([
            {"element_id": sw_wt, "leaf_id": "L009", "ordinal": 1, "tag": "rect", "bbox_x0": 400.0, "bbox_y0": 120.0, "bbox_x1": 410.0, "bbox_y1": 130.0, "fill": "#CBD5E1", "stroke": None, "color_token": None, "fill_token": "S4_fill_ggnewscale_2::WT"},
            {"element_id": sw_mut, "leaf_id": "L009", "ordinal": 2, "tag": "rect", "bbox_x0": 400.0, "bbox_y0": 140.0, "bbox_x1": 410.0, "bbox_y1": 150.0, "fill": "#EF4444", "stroke": None, "color_token": None, "fill_token": "S4_fill_ggnewscale_2::Mut"},
            {"element_id": cb_img, "leaf_id": "L009", "ordinal": 3, "tag": "image", "bbox_x0": 400.0, "bbox_y0": 170.0, "bbox_x1": 410.0, "bbox_y1": 230.0, "fill": None, "stroke": None, "color_token": None, "fill_token": "S5_fill::continuous"},
        ])
        leaves.append({"leaf_id": "L009", "grob_name": "guide.ggnewscale", "layout_slot": "guide-box-right", "semantic_role": "guide_key", "edit_policy": "style_only", "n_elements": 3})
        lineage.append({"leaf_id": "L009", "panel_id": None, "layer_id": None, "table_id": None, "semantic_role": "guide_key", "edit_policy": "style_only"})

        scales.extend([
            {
                "scale_id": "S4_fill_ggnewscale_2", "semantic_key": "fill_ggnewscale_2::pb2", "aesthetic": "fill_ggnewscale_2", "channel": "fill",
                "field": "pb2", "scale_type": "discrete",
                "map": [{"domain": "WT", "value": "#CBD5E1", "label": "WT"}, {"domain": "Mut", "value": "#EF4444", "label": "Mut"}],
            },
            {
                "scale_id": "S5_fill", "semantic_key": "fill::ic50", "aesthetic": "fill", "channel": "fill",
                "field": "ic50", "scale_type": "continuous", "domain": [0.5, 15.0],
                "stops": [{"pos": 0.0, "value": "#440154"}, {"pos": 0.5, "value": "#21908C"}, {"pos": 1.0, "value": "#FDE725"}],
            },
        ])
        guides_entries.extend([
            {
                "guide_id": "G2", "title": "PB2", "kind": "legend", "scale_id": "S4_fill_ggnewscale_2", "scale_ids": ["S4_fill_ggnewscale_2"],
                "items": [
                    {"domain": "WT", "label": "WT", "swatch_elements": [sw_wt]},
                    {"domain": "Mut", "label": "Mut", "swatch_elements": [sw_mut]},
                ],
            },
            {
                "guide_id": "G3", "title": "IC50", "kind": "colorbar", "scale_id": "S5_fill", "scale_ids": ["S5_fill"],
                "items": [{"bar_elements": [cb_img]}],
            },
        ])
        layers.extend([
            {"layer_id": 4, "geom": "NewGeomTile", "stat": "NewStatIdentity", "archetype": "unit_mark", "scale_refs": {"fill_ggnewscale_2": "S4_fill_ggnewscale_2"}},
            {"layer_id": 5, "geom": "GeomTile", "stat": "StatIdentity", "archetype": "unit_mark", "scale_refs": {"fill": "S5_fill"}},
            {"layer_id": 6, "geom": "GeomCol", "stat": "StatIdentity", "archetype": "unit_mark", "scale_refs": {}},
        ])

    svg_text = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 280" width="460pt" height="280pt">\n'
        + "\n".join(svg_groups)
        + "\n</svg>\n"
    )
    svg_bytes = svg_text.encode("utf-8")

    clade_indices = [i for i, t in enumerate(tips, start=1) if t in clade_members]
    clade_sha = "sha256:" + hashlib.sha256("\n".join(sorted(clade_members)).encode("utf-8")).hexdigest()
    root_sha = "sha256:" + hashlib.sha256("\n".join(sorted(tips)).encode("utf-8")).hexdigest()

    asset_map = {
        "schema_version": "1.3.0",
        "capture_id": "sha256:" + _sha256_bytes(svg_bytes),
        "page": {"width_pt": 460.0, "height_pt": 280.0, "engine": "ggplot"},
        "scene": {
            "scene_svg": {"path": "scene/scene.svg", "sha256": _sha256_bytes(svg_bytes)},
            "role_contracts": {
                "data_mark": {"locked": ["data_position"], "editable": ["color_token_palette", "point_size", "opacity"], "gated": []},
                "data_label": {"locked": ["text_content"], "editable": ["label_offset", "font_size"], "gated": []},
                "scale_bar": {"locked": ["scale_bar_length", "text_content", "anchor_coord"], "editable": ["font_size", "color"], "gated": ["scale_bar_reposition"]},
                "axis_tick": {"locked": ["text_content", "tick_anchor_coord"], "editable": ["font_size", "color"], "gated": []},
            },
        },
        "entities": [
            {
                "entity_role": "primary_key", "name": "label",
                "bindings": [{"table_id": "raw", "axis": "row", "column": "label", "unique": True, "row_filter": "isTip == TRUE"}],
                "n_distinct": n_tips,
            }
        ],
        "ir": {
            "panels": [
                {
                    "panel_id": "P1", "bbox_pt": [20.0, 20.0, 380.0, 260.0],
                    "coord": "CoordPolar" if polar_rotated else "CoordCartesian",
                    "x_domain": [0.0, 1.0], "y_domain": [0.0, float(n_tips + 1)],
                    "resize_mode": "proportional_only" if polar_rotated else "free_xy",
                    "aspect_lock": 1.0 if polar_rotated else None,
                }
            ],
            "layers": layers,
            "scales": scales,
            "guides": {"entries": guides_entries},
            "trees": [
                {
                    "tree_id": "P1_tree", "kind": "phylogeny", "panel_id": "P1", "table_id": "raw",
                    "axis": "tip", "n_leaves": n_tips, "n_internal_nodes": 2,
                    "root_node_id": root_node_id, "has_branch_length": True,
                    "newick": f"(({','.join(t + ':0.2' for t in clade_members)})Node_2:0.3,{','.join(t + ':0.2' for t in tips if t not in clade_members)})Node_1;",
                    "nodes": [
                        {"node_id": root_node_id, "raw_row_id": n_tips + 1, "height": 0.5, "n_members": n_tips, "member_indices": list(range(1, n_tips + 1)), "member_labels": tips, "clade_sha256": root_sha},
                        {"node_id": clade_node_id, "raw_row_id": n_tips + 2, "height": 0.2, "n_members": len(clade_members), "member_indices": clade_indices, "member_labels": clade_members, "clade_sha256": clade_sha},
                    ],
                }
            ],
        },
        "lineage": lineage,
    }

    schemas = {
        "raw": {
            "role": "raw", "path": "tables/raw.csv",
            "columns": [
                {"name": "_row_id", "type": "integer"}, {"name": "parent", "type": "integer"},
                {"name": "node", "type": "integer"}, {"name": "branch.length", "type": "double"},
                {"name": "label", "type": "character"}, {"name": "isTip", "type": "logical"},
                {"name": "x", "type": "double"}, {"name": "y", "type": "double"},
                {"name": "host", "type": "character"}, {"name": "titer", "type": "double"},
            ],
        },
        "built_layer1": {"role": "built", "path": "tables/built_layer1.csv", "columns": []},
    }

    files_to_write = {
        "assets/original.svg": svg_bytes,
        "scene/scene.svg": svg_bytes,
        "scene/leaves.json": json.dumps(leaves, indent=2).encode("utf-8"),
        "scene/elements.json": json.dumps(elements, indent=2).encode("utf-8"),
        "scene/texts.json": b"[]",
        "tables/raw.csv": raw_csv.encode("utf-8"),
        "tables/built_layer1.csv": b1_csv.encode("utf-8"),
        "tables/schema.json": json.dumps({"tables": schemas}, indent=2).encode("utf-8"),
        "asset-map.json": json.dumps(asset_map, indent=2).encode("utf-8"),
        "omitted.json": b'{"omitted": []}',
    }
    manifest_files = []
    for rel, content in files_to_write.items():
        fp = root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(content)
        manifest_files.append({"path": rel, "bytes": len(content), "sha256": _sha256_bytes(content)})
    manifest = {"schema_version": "1.3.0", "capture_id": asset_map["capture_id"], "files": manifest_files}
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return root


def test_phylogeny_focus_mrca_replay_and_audit(tmp_path: Path) -> None:
    tips_v1 = ["A/human/TX/18/2024", "A/human/CO/20/2024", "A/goose/GD/01/2023", "A/duck/JX/02/2023"]
    b1_dir = _write_phylo_bundle(
        tmp_path / "tree_v1.gloss",
        tips=tips_v1,
        root_node_id="5",
        clade_node_id="6",
        clade_members=["A/human/TX/18/2024", "A/human/CO/20/2024"],
        clipped_tip_idx=4,
    )
    b1 = GlossBundle(b1_dir)

    # 1. Focus locate hits tree marks via _raw_row_id
    loc = focus_locate(b1, entities=["A/human/TX/18/2024"])
    assert loc["gate_status"] == "PASS"
    assert len(loc["located_anchors"]) == 1

    # 2. Focus decode works by tree_node_id AND mrca_entities on phylogeny trees
    f_nd = focus_decode(b1, tree_node_id="6")
    assert f_nd["gate_status"] == "PASS"
    assert f_nd["targets"][0]["kind"] == "phylogeny_clade"
    assert set(f_nd["targets"][0]["member_labels"]) == {"A/human/TX/18/2024", "A/human/CO/20/2024"}

    f_mrca = focus_decode(b1, mrca_entities=["A/human/TX/18/2024", "A/human/CO/20/2024"])
    assert f_mrca["gate_status"] == "PASS"
    assert f_mrca["targets"][0]["node_id"] == "6"

    # 3. Audit evaluates claims on terminal tips (4 tips, NOT 6 total rows) and surfaces viewport clipping
    aud = audit_bundle(b1, claims=[{"id": "c_n", "op": "nrow", "expected": 4}])
    assert aud["claim_results"][0]["status"] == "VERIFIED"
    assert aud["table_profiles"]["raw"]["n_tips"] == 4
    assert "parent" not in aud["table_profiles"]["raw"]["numeric_summaries"]
    assert any(f["code"] == "VIEWPORT_CLIP_WARNING" for f in aud["findings"])

    # 4. MRCA spotlight compiles on v1 and replays seamlessly onto v2 with shifted internal node IDs!
    v1_res = compile_view(b1, view_id="clade_spot", operations=[{"op": "spotlight_entities", "mrca_entities": ["A/human/TX/18/2024", "A/human/CO/20/2024"]}])
    assert v1_res["gate_status"] == "PASS"
    assert len(v1_res["applied_operations"][0]["matched_entities"]) == 2

    tips_v2 = tips_v1 + ["A/human/CA/25/2025", "A/cattle/CA/26/2025"]
    b2_dir = _write_phylo_bundle(
        tmp_path / "tree_v2.gloss",
        tips=tips_v2,
        root_node_id="7",
        clade_node_id="8",
        clade_members=["A/human/TX/18/2024", "A/human/CO/20/2024", "A/human/CA/25/2025"],
    )
    v2_rep = replay_view(v1_res["spec_path"], b2_dir)
    assert v2_rep["gate_status"] == "PASS"
    assert v2_rep["applied_operations"][0]["resolved_clade"]["node_id"] == "8"
    assert len(v2_rep["applied_operations"][0]["matched_entities"]) == 3

    # 5. Unmatched spotlight emits WARN (never silent PASS)
    miss = compile_view(b1, view_id="miss", operations=[{"op": "spotlight_entities", "entities": ["MISSING_STRAIN"]}])
    assert miss["gate_status"] == "WARN"
    assert any(w["code"] == "UNMATCHED_SPOTLIGHT_ENTITIES" for w in miss["warnings"])


def test_ggnewscale_remap_and_fidelity_gate_color_invariants(tmp_path: Path) -> None:
    tips = ["A/human/TX/18/2024", "A/human/CO/20/2024", "A/goose/GD/01/2023", "A/duck/JX/02/2023"]
    b_dir = _write_phylo_bundle(
        tmp_path / "multi_ring.gloss",
        tips=tips,
        include_ggnewscale_and_const_bar=True,
    )
    b = GlossBundle(b_dir)

    # 1. colorblind-safe updates S3_colour, S4_fill_ggnewscale_2 + its swatches, S5_fill + its colorbar,
    #    while leaving unmapped constant bar L008 (#3B82F6) untouched!
    res = compile_view(b, view_id="cb", profile="colorblind-safe")
    assert res["ok"] is True
    assert res["gate_status"] == "PASS"
    out_svg_txt = Path(res["output_svg"]).read_text(encoding="utf-8")
    assert "#3B82F6" in out_svg_txt

    # 2. Tampering unmapped constant bar color must FAIL fidelity gate
    tampered_bar = tmp_path / "tampered_bar.svg"
    tampered_bar.write_text(out_svg_txt.replace("#3B82F6", "#999999"), encoding="utf-8")
    v_bar = verify_view(b, tampered_bar)
    assert v_bar["ok"] is False
    assert any(v["kind"] == "unmapped_mark_recolored" for v in v_bar["violations"])

    # 3. Leaving continuous colorbar <image> stale while continuous data changed must FAIL fidelity gate
    orig_svg_txt = b.read_text("scene/scene.svg")
    stale_cb = tmp_path / "stale_cb.svg"
    stale_cb.write_text(orig_svg_txt.replace("#440154", "#00204C"), encoding="utf-8")
    v_cb = verify_view(b, stale_cb)
    assert v_cb["ok"] is False
    assert any(v["kind"] == "stale_colorbar_guide" for v in v_cb["violations"])

    # 4. nature-single scales locked scale_bar font cleanly (0.0 pt anchor drift)
    nat = compile_view(b, view_id="nat", profile="nature-single")
    assert nat["ok"] is True
    assert nat["gate_status"] == "PASS"


def test_polar_rotated_label_collision_and_semantic_graph_clades(tmp_path: Path) -> None:
    tips = ["A/human/TX/18/2024", "A/human/CO/20/2024", "A/goose/GD/01/2023", "A/duck/JX/02/2023"]
    b_dir = _write_phylo_bundle(tmp_path / "polar_tree.gloss", tips=tips, polar_rotated=True)
    b = GlossBundle(b_dir)

    # 1. Polar rotated labels resolve collisions while preserving rotate(...) and passing fidelity gate
    res = compile_view(b, view_id="polar_nat", profile="nature-single")
    assert res["ok"] is True
    assert res["gate_status"] == "PASS"
    col_op = [o for o in res["applied_operations"] if o["op"] == "avoid_label_collisions"][0]
    assert col_op["moved_labels"] >= 1
    out_svg = Path(res["output_svg"]).read_text(encoding="utf-8")
    assert out_svg.count("rotate(-25.0)") == len(tips)

    # 2. Semantic graph extracts true phylogenetic clades with zero Node_* internal node pollution
    sg = build_semantic_graph(tmp_path, write_cache=False, refresh=True)
    nodes = list(sg["nodes"].values())
    clades = [n for n in nodes if n["kind"] == "clade" and n.get("tree_kind") == "phylogeny"]
    assert len(clades) >= 1
    ent_ids = [n["canonical_id"] for n in nodes if n["kind"] == "entity"]
    assert not any(e.startswith("Node_") for e in ent_ids)


def test_rectangular_tree_tight_rows_no_spurious_collision_or_piercing_leaders(tmp_path: Path) -> None:
    tips = [
        "A.swine.Iowa.15.1930.EU139823_1930",
        "A.swine.Iowa.15.1930.U47305_1930",
        "A.swine.Iowa.15.1930.X57492_1930",
        "A.swine.29.37.U04857_1937",
    ]
    b_dir = _write_phylo_bundle(
        tmp_path / "tight_rect_tree.gloss",
        tips=tips,
        polar_rotated=False,
        tip_spacing_pt=9.33,
        label_font_px=6.0,
    )
    b = GlossBundle(b_dir)

    # 1. Pure colorblind-safe remaps palette without running label displacement
    cb_res = compile_view(b, view_id="natcomm_cb_safe", profile="colorblind-safe")
    assert cb_res["ok"] is True
    assert all(op["op"] != "avoid_label_collisions" for op in cb_res["applied_operations"])
    assert 'data-gloss-leader="true"' not in Path(cb_res["output_svg"]).read_text(encoding="utf-8")

    # 2. Explicit avoid_label_collisions on a clean 9.33 pt rectangular tree moves 0 labels & adds 0 leaders
    col_res = compile_view(b, view_id="rect_collision_check", operations=[{"op": "avoid_label_collisions"}])
    assert col_res["ok"] is True
    col_op = [o for o in col_res["applied_operations"] if o["op"] == "avoid_label_collisions"][0]
    assert col_op["moved_labels"] == 0
    assert 'data-gloss-leader="true"' not in Path(col_res["output_svg"]).read_text(encoding="utf-8")

