"""Permanent regression tests for multi-omics heatmaps, survival audits, fidelity gates, Canvas, and graph coalescing."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from gloss_tools.audit import audit_bundle
from gloss_tools.bundle import GlossBundle
from gloss_tools.fidelity_gate import verify_view
from gloss_tools.focus import focus_locate
from gloss_tools.semantic_graph import build_semantic_graph
from gloss_tools.view_compiler import compile_view


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _write_bundle(root: Path, asset_map: dict[str, Any], svg: str, leaves: list[dict[str, Any]], elements: list[dict[str, Any]], texts: list[dict[str, Any]], tables_csv: dict[str, str], schemas: dict[str, Any]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    svg_b = svg.encode("utf-8")
    asset_map = dict(asset_map)
    asset_map.setdefault("format", "gloss-asset-map")
    asset_map.setdefault("schema_version", "1.3.0")
    asset_map.setdefault("scene", {})
    asset_map["scene"]["scene_svg"] = {"path": "scene/scene.svg", "bytes": len(svg_b), "sha256": _sha256_bytes(svg_b)}
    files: dict[str, bytes] = {
        "assets/original.svg": svg_b,
        "scene/scene.svg": svg_b,
        "scene/leaves.json": json.dumps(leaves, indent=2).encode("utf-8"),
        "scene/elements.json": json.dumps(elements, indent=2).encode("utf-8"),
        "scene/texts.json": json.dumps(texts, indent=2).encode("utf-8"),
        "tables/schema.json": json.dumps({"tables": schemas}, indent=2).encode("utf-8"),
        "asset-map.json": json.dumps(asset_map, indent=2).encode("utf-8"),
        "omitted.json": b'{"omitted": []}',
    }
    for tid, csv_txt in tables_csv.items():
        files[f"tables/{tid}.csv"] = csv_txt.encode("utf-8")
    mf_files = []
    for rel, content in files.items():
        fp = root / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(content)
        mf_files.append({"path": rel, "bytes": len(content), "sha256": _sha256_bytes(content)})
    manifest = {"schema_version": "1.3.0", "capture_id": asset_map["capture_id"], "files": mf_files}
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return root


def test_typography_skips_data_mark_glyphs_and_affine_ignores_panel_grid_text(tmp_path: Path) -> None:
    """Verify BUG-01 (panel_grid text cannot corrupt affine frame fit) and BUG-06 (data_mark '+' untouched by set_typography)."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="400pt" height="300pt" viewBox="0 0 400 300">'
        '<g id="L001" data-gloss-leaf="L001">'
        '<text x="200" y="25" data-gloss-el="E0001" style="font-size: 11px; fill: #111111;">Responder</text>'
        '</g>'
        '<g id="L002" data-gloss-leaf="L002">'
        '<rect x="60" y="60" width="40" height="30" data-gloss-el="E0002" style="fill: #2166AC; stroke: none;" />'
        '<text x="80" y="78" data-gloss-el="E0003" style="font-size: 10px; fill: #000000;">+</text>'
        '</g>'
        '</svg>'
    )
    leaves = [
        {"leaf_id": "L001", "grob_name": "GRID.text.1", "layout_slot": "col_title", "semantic_role": "panel_grid", "edit_policy": "style_only", "n_elements": 1, "attached_to": {"panel_ids": ["P1"], "side": "top", "align_axis": "x"}},
        {"leaf_id": "L002", "grob_name": "geom_point.1", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 2},
    ]
    elements = [
        {"element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "text", "text": "Responder", "bbox_x0": 170.0, "bbox_y0": 14.0, "bbox_x1": 230.0, "bbox_y1": 25.0},
        {"element_id": "E0002", "leaf_id": "L002", "ordinal": 1, "tag": "rect", "bbox_x0": 60.0, "bbox_y0": 60.0, "bbox_x1": 100.0, "bbox_y1": 90.0, "fill": "#2166AC"},
        {"element_id": "E0003", "leaf_id": "L002", "ordinal": 2, "tag": "text", "text": "+", "bbox_x0": 77.0, "bbox_y0": 68.0, "bbox_x1": 83.0, "bbox_y1": 78.0, "fill": "#000000"},
    ]
    am = {
        "capture_id": "sha256:test-typo-affine",
        "page": {"engine": "heatmap", "width_pt": 400.0, "height_pt": 300.0},
        "scene": {
            "n_panels": 1, "n_leaves": 2, "n_elements": 3,
            "role_contracts": {
                "data_mark": {"locked": ["data_position", "mark_count"], "editable": ["color_token_palette"], "gated": []},
                "panel_grid": {"locked": [], "editable": ["opacity"], "gated": []},
            },
        },
        "ir": {
            "panels": [{"panel_id": "P1", "bbox_pt": [60.0, 60.0, 100.0, 90.0]}],
            "layers": [{"layer_id": 1, "geom": "HeatmapBody", "raw_table": None, "built_table": None}],
            "scales": [],
        },
        "lineage": [
            {"leaf_id": "L001", "panel_id": None, "layer_id": None, "semantic_role": "panel_grid", "edit_policy": "style_only", "attached_to": {"panel_ids": ["P1"]}},
            {"leaf_id": "L002", "panel_id": "P1", "layer_id": 1, "semantic_role": "data_mark", "edit_policy": "geometry_locked"},
        ],
    }
    bdir = _write_bundle(tmp_path / "typo_affine.gloss", am, svg, leaves, elements, [], {}, {})
    res = compile_view(GlossBundle(bdir), view_id="nat", profile="nature-single")
    assert res["gate_status"] == "PASS", res


def test_orphaned_guide_recolor_blocked_by_fidelity_gate(tmp_path: Path) -> None:
    """Verify BUG-03 guard: recoloring a legend swatch while bound data marks keep old color FAILS fidelity gate."""
    orig_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="300pt" height="200pt" viewBox="0 0 300 200">'
        '<g id="L001" data-gloss-leaf="L001">'
        '<rect x="20" y="20" width="20" height="20" data-gloss-el="E0001" style="fill: #059669; stroke: none;" />'
        '</g>'
        '<g id="L002" data-gloss-leaf="L002">'
        '<rect x="200" y="20" width="12" height="12" data-gloss-el="E0002" style="fill: #059669; stroke: none;" />'
        '</g>'
        '</svg>'
    )
    # Tampered derived SVG: legend swatch E0002 changed to #0072B2 while body mark E0001 stayed #059669!
    bad_svg = orig_svg.replace('data-gloss-el="E0002" style="fill: #059669;', 'data-gloss-el="E0002" style="fill: #0072B2;')
    leaves = [
        {"leaf_id": "L001", "grob_name": "onco_body", "layout_slot": "body", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 1},
        {"leaf_id": "L002", "grob_name": "legend", "layout_slot": "heatmap_legend", "semantic_role": "guide_key", "edit_policy": "style_only", "n_elements": 1},
    ]
    # Simulate an un-tokenized body mark (E0001 has fill_token=None) while guide swatch E0002 HAS fill_token
    elements = [
        {"element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "rect", "bbox_x0": 20.0, "bbox_y0": 20.0, "bbox_x1": 40.0, "bbox_y1": 40.0, "fill": "#059669", "fill_token": None},
        {"element_id": "E0002", "leaf_id": "L002", "ordinal": 1, "tag": "rect", "bbox_x0": 200.0, "bbox_y0": 20.0, "bbox_x1": 212.0, "bbox_y1": 32.0, "fill": "#059669", "fill_token": "S1::Missense"},
    ]
    am = {
        "capture_id": "sha256:test-orphan-guide",
        "page": {"engine": "heatmap", "width_pt": 300.0, "height_pt": 200.0},
        "scene": {"n_panels": 1, "n_leaves": 2, "n_elements": 2, "role_contracts": {"data_mark": {"locked": ["data_position"], "editable": ["color_token_palette"], "gated": []}}},
        "ir": {
            "panels": [{"panel_id": "P1", "bbox_pt": [20.0, 20.0, 40.0, 40.0]}],
            "layers": [{"layer_id": 1, "geom": "HeatmapBody", "scale_refs": {"fill": "S1"}}],
            "scales": [{"scale_id": "S1", "aesthetic": "fill", "channel": "fill", "scale_type": "discrete", "map": [{"domain": "Missense", "value": "#059669"}]}],
            "guides": {"entries": [{"guide_id": "G1", "kind": "legend", "scale_id": "S1", "scale_ids": ["S1"], "items": [{"domain": "Missense", "swatch_elements": ["E0002"]}]}]},
        },
        "lineage": [
            {"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "semantic_role": "data_mark", "edit_policy": "geometry_locked"},
            {"leaf_id": "L002", "panel_id": None, "layer_id": None, "semantic_role": "guide_key", "edit_policy": "style_only"},
        ],
    }
    bdir = _write_bundle(tmp_path / "orphan_guide.gloss", am, orig_svg, leaves, elements, [], {}, {})
    bad_p = tmp_path / "bad.svg"
    bad_p.write_text(bad_svg, encoding="utf-8")
    ver = verify_view(GlossBundle(bdir), bad_p)
    assert not ver["ok"]
    assert any(v.get("kind") == "orphaned_guide_recolor" for v in ver["violations"])


def test_raster_heatmap_focus_survival_audit_graph_coalescing_and_canvas(tmp_path: Path) -> None:
    """Verify BUG-06 survival cohort_n, BUG-08 raster focus + Canvas multi-table routing, BUG-07 bg_ranked throttling, BUG-13 coalescing."""
    proj = tmp_path / "onco_proj"
    proj.mkdir()

    # Figure 1: Rasterized ComplexHeatmap with col_label=HCC_P19 (role=sample -> condition) and row_label=SPP1
    hm_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="400pt" height="300pt" viewBox="0 0 400 300">'
        '<g id="L001" data-gloss-leaf="L001">'
        '<image x="50" y="50" width="200" height="160" data-gloss-el="E0001" href="data:image/png;base64,AAAA" />'
        '</g></svg>'
    )
    hm_am = {
        "capture_id": "sha256:fig-hm-raster",
        "page": {"engine": "heatmap", "width_pt": 400.0, "height_pt": 300.0},
        "scene": {"n_panels": 1, "n_leaves": 1, "n_elements": 1, "role_contracts": {"data_mark": {"locked": ["data_position"], "editable": ["color_token_palette"], "gated": []}}},
        "ir": {
            "panels": [{"panel_id": "P1", "panel_role": "heatmap_body", "facet_vars": {"heatmap": "Z", "row_slice": 1, "col_slice": 1}, "bbox_pt": [50.0, 50.0, 250.0, 210.0]}],
            "layers": [{"layer_id": 1, "geom": "HeatmapBody", "raw_table": "matrix_Z", "built_table": "matrix_Z"}],
            "scales": [],
            "orders": {"Z": {"heatmap": "Z", "nrow": 2, "ncol": 2, "row_order": [{"slice": 1, "indices": [1, 2], "labels": ["PDCD1", "SPP1"]}], "column_order": [{"slice": 1, "indices": [1, 2], "labels": ["HCC_P01", "HCC_P19"]}]}},
        },
        "entities": [
            {"entity_role": "feature", "name": "row_label", "bindings": [{"table_id": "matrix_Z", "axis": "row", "column": "row_label", "unique": True}], "n_distinct": 2},
            {"entity_role": "sample", "name": "col_label", "bindings": [{"table_id": "matrix_Z", "axis": "col", "column": None, "unique": True}], "n_distinct": 2},
        ],
        "lineage": [{"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "matrix_Z", "cardinality": "N:1", "degradation_reason": "rasterized_heatmap_body", "semantic_role": "data_mark", "edit_policy": "geometry_locked"}],
    }
    hm_dir = _write_bundle(
        proj / "fig1_raster_hm.gloss",
        hm_am, hm_svg,
        [{"leaf_id": "L001", "grob_name": "GRID.rastergrob.1", "layout_slot": "Z_heatmap_body_1_1", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 1}],
        [{"element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "image", "bbox_x0": 50.0, "bbox_y0": 50.0, "bbox_x1": 250.0, "bbox_y1": 210.0}],
        [],
        {"matrix_Z": "_row_id,row_label,HCC_P01,HCC_P19\n1,PDCD1,1.2,-0.5\n2,SPP1,-0.3,3.4\n"},
        {"matrix_Z": {"role": "raw", "path": "tables/matrix_Z.csv", "columns": [{"name": "row_label", "type": "character"}]}},
    )

    # Analytical focus_locate + spotlight on rasterized heatmap!
    b_hm = GlossBundle(hm_dir)
    loc = focus_locate(b_hm, entities=["HCC_P19", "SPP1"])
    assert loc["gate_status"] == "PASS"
    assert {a["entity"] for a in loc["located_anchors"]} == {"HCC_P19", "SPP1"}
    spot = compile_view(b_hm, view_id="spot", operations=[{"op": "spotlight_entities", "entities": ["HCC_P19", "SPP1"]}])
    assert spot["gate_status"] == "PASS"

    # Figure 2: Clinical ggplot with patient_id=HCC_P19 (role=subject) + survival KM summary (49 timepoint rows, cohort_n=48!) + background_ranked 600-gene table!
    bg_rows = ["_row_id,gene,runningScore"] + [f"{i},BG_{i:04d},0.1" for i in range(1, 600)] + ["600,SPP1,0.85"]
    surv_rows = [
        "_row_id,time,n.risk,n.event,surv,strata",
        "1,0,22,0,1.0,response=Responder",
        "2,10,18,4,0.82,response=Responder",
        "3,0,26,0,1.0,response=NonResponder",
        "4,8,20,6,0.77,response=NonResponder",
        "5,15,12,8,0.46,response=NonResponder",
    ]
    clin_svg = '<svg xmlns="http://www.w3.org/2000/svg" width="300pt" height="200pt" viewBox="0 0 300 200"></svg>'
    clin_am = {
        "capture_id": "sha256:fig-clin-surv",
        "page": {"engine": "ggplot", "width_pt": 300.0, "height_pt": 200.0, "degraded": "pre_composed_grob_canvas"},
        "scene": {"n_panels": 1, "n_leaves": 0, "n_elements": 0, "role_contracts": {}},
        "ir": {"panels": [], "layers": [], "scales": []},
        "entities": [
            {"entity_role": "subject", "name": "patient_id", "bindings": [{"table_id": "raw", "axis": "row", "column": "patient_id", "unique": True}], "n_distinct": 2},
            {"entity_role": "group", "name": "strata", "bindings": [{"table_id": "surv", "axis": "row", "column": "strata", "unique": False}], "n_distinct": 2},
            {"entity_role": "feature", "name": "gene", "bindings": [{"table_id": "gsea_bg", "axis": "row", "column": "gene", "unique": True, "scope": "background_ranked"}], "n_distinct": 600},
        ],
        "lineage": [],
    }
    clin_dir = _write_bundle(
        proj / "fig2_clin_surv.gloss",
        clin_am, clin_svg, [], [], [],
        {
            "raw": "_row_id,patient_id,response\n1,HCC_P01,Responder\n2,HCC_P19,NonResponder\n",
            "surv": "\n".join(surv_rows) + "\n",
            "gsea_bg": "\n".join(bg_rows) + "\n",
        },
        {
            "raw": {"role": "raw", "path": "tables/raw.csv", "columns": [{"name": "patient_id", "type": "character"}]},
            "surv": {"role": "raw", "path": "tables/surv.csv", "columns": [{"name": "time", "type": "double"}, {"name": "n.risk", "type": "integer"}, {"name": "n.event", "type": "integer"}, {"name": "surv", "type": "double"}, {"name": "strata", "type": "character"}]},
            "gsea_bg": {"role": "raw", "path": "tables/gsea_bg.csv", "columns": [{"name": "gene", "type": "character"}]},
        },
    )

    # Audit checks: survival cohort_n == 48 (NOT 5 timepoint rows) & pre_composed_grob_canvas notice
    aud = audit_bundle(GlossBundle(clin_dir), claims=[{"id": "c_km", "table": "surv", "op": "nrow", "expected": 48}])
    assert aud["claim_results"][0]["status"] == "VERIFIED", aud["claim_results"]
    assert aud["table_profiles"]["surv"]["cohort_n"] == 48
    assert any(f["code"] == "PRE_COMPOSED_GROB_WRAPPER" for f in aud["findings"])

    # Semantic graph checks:
    # 1. HCC_P19 coalesced into ONE canonical node linking BOTH fig1_raster_hm and fig2_clin_surv!
    # 2. response=Responder stripped cleanly to Responder!
    # 3. 599 unreferenced BG_* genes throttled out, while foreground SPP1 links to fig2_clin_surv!
    sg = build_semantic_graph(proj, write_cache=False)
    ent_nodes = [n for n in sg["nodes"].values() if n.get("kind") == "entity"]
    p19_nodes = [n for n in ent_nodes if n.get("canonical_id") == "HCC_P19"]
    assert len(p19_nodes) == 1, p19_nodes
    assert set(p19_nodes[0]["figures_direct"]) == {"fig1_raster_hm", "fig2_clin_surv"}
    assert any(n.get("canonical_id") == "Responder" for n in ent_nodes)
    assert not any("response=" in str(n.get("canonical_id")) for n in ent_nodes)
    assert not any(str(n.get("canonical_id")).startswith("BG_") for n in ent_nodes)
    spp1_node = next(n for n in ent_nodes if n.get("canonical_id") == "SPP1")
    assert "fig2_clin_surv" in spp1_node["figures_embedded"]

    # Canvas built index.html includes multi-matrix & anno_ routing (tolerant of minified whitespace)
    canvas_html = Path(__file__).resolve().parents[2] / "canvas" / "index.html"
    txt = canvas_html.read_text(encoding="utf-8")
    assert "matrixColsByTid" in txt and ('bTid.indexOf("anno_") === 0' in txt or 'bTid.indexOf("anno_")===0' in txt)
