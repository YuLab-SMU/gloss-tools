"""Unit tests for Gate E Points-of-View Perceptual & Visual Honesty Gate and PoV Skill references."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "packages" / "mcp" / "src"))

from gloss_tools import audit_bundle, audit_perceptual, ciede2000, read_skill, wcag_contrast_ratio
from gloss_tools.perceptual_gate import hex_to_srgb01, simulate_cvd_rgb, srgb_to_lab
from gloss_mcp.server import call_mcp_tool, handle_jsonrpc_request


def _write_synthetic_bundle(
    dest: Path,
    *,
    svg_text: str,
    leaves: list[dict],
    elements: list[dict],
    panels: list[dict],
    layers: list[dict],
    scales: list[dict],
    guides: dict | None = None,
    trees: list[dict] | None = None,
    tables: dict[str, tuple[list[str], list[list]]] | None = None,
    lineage: list[dict] | None = None,
    engine: str = "ggplot",
) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "assets").mkdir(exist_ok=True)
    (dest / "scene").mkdir(exist_ok=True)
    (dest / "tables").mkdir(exist_ok=True)
    (dest / "sources").mkdir(exist_ok=True)

    (dest / "assets" / "original.svg").write_text(svg_text, encoding="utf-8")
    (dest / "scene" / "scene.svg").write_text(svg_text, encoding="utf-8")
    (dest / "scene" / "leaves.json").write_text(json.dumps(leaves, indent=2), encoding="utf-8")
    (dest / "scene" / "texts.json").write_text("[]", encoding="utf-8")
    (dest / "scene" / "elements.json").write_text(json.dumps(elements, indent=2), encoding="utf-8")
    (dest / "omitted.json").write_text('{"omitted": []}', encoding="utf-8")
    (dest / "sources" / "session.json").write_text("{}", encoding="utf-8")

    schema_tables = []
    if tables:
        for tid, (cols, rows) in tables.items():
            tpath = dest / "tables" / f"{tid}.csv"
            with tpath.open("w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["_row_id", *cols])
                for idx, row in enumerate(rows, 1):
                    w.writerow([idx, *row])
            schema_tables.append(
                {
                    "table_id": tid,
                    "path": f"tables/{tid}.csv",
                    "role": "raw",
                    "columns": [{"name": "_row_id", "type": "integer"}] + [{"name": c, "type": "character"} for c in cols],
                }
            )
    (dest / "tables" / "schema.json").write_text(json.dumps({"tables": schema_tables}, indent=2), encoding="utf-8")

    am = {
        "format": "gloss-asset-map",
        "schema_version": "1.3.0",
        "capture_id": f"sha256:{hashlib.sha256(dest.name.encode()).hexdigest()}",
        "page": {"engine": engine, "width_pt": 500, "height_pt": 350},
        "scene": {
            "coord": {"unit": "pt", "viewBox": [0, 0, 500, 350]},
            "scene_svg": {
                "path": "scene/scene.svg",
                "sha256": hashlib.sha256(svg_text.encode("utf-8")).hexdigest(),
            },
            "role_contracts": {
                "data_mark": {"locked": ["data_position"], "editable": ["color_token_palette", "point_size", "opacity"], "gated": ["subset_visibility"]},
                "panel_bg": {"locked": [], "editable": ["fill"], "gated": []},
                "panel_frame": {"locked": ["panel_bounds"], "editable": ["stroke_color", "stroke_width", "opacity"], "gated": []},
                "panel_grid": {"locked": [], "editable": ["opacity", "stroke_color"], "gated": []},
                "axis_line": {"locked": ["panel_edge_alignment"], "editable": ["stroke_color", "stroke_width", "opacity"], "gated": []},
            },
        },
        "ir": {
            "panels": panels,
            "layers": layers,
            "scales": scales,
            "guides": guides or {"entries": [], "leaf_ids": []},
            "trees": trees or [],
        },
        "tables": schema_tables,
        "lineage": lineage or [],
    }
    (dest / "asset-map.json").write_text(json.dumps(am, indent=2), encoding="utf-8")

    manifest_files = []
    for p in sorted(dest.rglob("*")):
        if p.is_file() and p.name != "manifest.json":
            raw = p.read_bytes()
            manifest_files.append(
                {
                    "path": p.relative_to(dest).as_posix(),
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
    manifest = {
        "schema_version": "1.3.0",
        "package_version": "0.2.0",
        "capture_id": am["capture_id"],
        "files": manifest_files,
    }
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return dest


def test_color_math_and_cvd_calibration():
    # Classic red-green pair collapses under deuteranopia
    r_rgb = hex_to_srgb01("#F8766D")
    g_rgb = hex_to_srgb01("#00BA38")
    assert r_rgb and g_rgb
    de_norm = ciede2000(srgb_to_lab(r_rgb), srgb_to_lab(g_rgb))
    de_deut = ciede2000(srgb_to_lab(simulate_cvd_rgb(r_rgb, "deuteranopia")), srgb_to_lab(simulate_cvd_rgb(g_rgb, "deuteranopia")))
    assert de_norm > 60.0
    assert de_deut < 10.0

    # Okabe-Ito blue vs vermilion remains strongly separated under deuteranopia
    b_rgb = hex_to_srgb01("#0072B2")
    v_rgb = hex_to_srgb01("#D55E00")
    assert b_rgb and v_rgb
    de_okabe = ciede2000(srgb_to_lab(simulate_cvd_rgb(b_rgb, "deuteranopia")), srgb_to_lab(simulate_cvd_rgb(v_rgb, "deuteranopia")))
    assert de_okabe > 40.0

    # WCAG contrast black on white = 21.0
    cr = wcag_contrast_ratio("#000000", "#FFFFFF")
    assert cr is not None and abs(cr - 21.0) < 0.05


def test_perceptual_gate_detects_cvd_rainbow_and_diverging_flaws(tmp_path: Path):
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"><g id="L001" data-gloss-leaf="L001"><rect x="40" y="20" width="340" height="280" style="fill: #EBEBEB;"/></g></svg>'
    b_dir = _write_synthetic_bundle(
        tmp_path / "cvd_and_diverging.gloss",
        svg_text=svg,
        leaves=[{"leaf_id": "L001", "semantic_role": "panel_bg"}],
        elements=[],
        panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 380, 300], "x_domain": [0, 10], "y_domain": [0, 10]}],
        layers=[{"layer_id": 1, "geom": "GeomPoint", "aes": {"x": "x", "y": "y", "colour": "grp"}}],
        scales=[
            {
                "scale_id": "S_cat",
                "aesthetic": "colour",
                "field": "grp",
                "scale_type": "discrete",
                "map": [
                    {"domain": "A", "value": "#F8766D"},
                    {"domain": "B", "value": "#00BA38"},
                    {"domain": "C", "value": "#619CFF"},
                ],
            },
            {
                "scale_id": "S_signed",
                "aesthetic": "fill",
                "field": "log2fc",
                "scale_type": "continuous",
                "domain": [-3.0, 3.0],
                "stops": [
                    {"pos": 0.0, "domain": -3.0, "value": "#132B43"},
                    {"pos": 0.5, "domain": 0.0, "value": "#336A98"},
                    {"pos": 1.0, "domain": 3.0, "value": "#56B1F7"},
                ],
            },
            {
                "scale_id": "S_rainbow",
                "aesthetic": "colour_2",
                "field": "expr",
                "scale_type": "continuous",
                "domain": [0.0, 10.0],
                "stops": [
                    {"pos": 0.0, "domain": 0.0, "value": "#0000FF"},
                    {"pos": 0.25, "domain": 2.5, "value": "#00FFFF"},
                    {"pos": 0.5, "domain": 5.0, "value": "#00FF00"},
                    {"pos": 0.75, "domain": 7.5, "value": "#FFFF00"},
                    {"pos": 1.0, "domain": 10.0, "value": "#FF0000"},
                ],
            },
        ],
    )

    rep = audit_perceptual(b_dir)
    codes = {f["code"] for f in rep["findings"]}
    assert "PERCEPTUAL_CVD_COLLISION" in codes
    assert "PERCEPTUAL_DIVERGING_ASYMMETRY" in codes
    assert "PERCEPTUAL_NON_MONOTONIC_RAMP" in codes
    assert "PERCEPTUAL_CHROME_AND_LEGEND_FRICTION" in codes
    assert rep["ok"] is True  # Never triggers hard integrity FAIL
    assert rep["perceptual_status"] == "WARN"
    assert any(op["op"] == "remap_palette" and op["palette"] == "okabe-ito" for op in rep["recommended_view_ops"])
    assert any(op["op"] == "style_chrome" and op["panel_bg_fill"] == "#FFFFFF" for op in rep["recommended_view_ops"])

    # Default audit_bundle keeps backward compatibility when include_perceptual=False
    aud_default = audit_bundle(b_dir)
    assert "perceptual_audit" not in aud_default
    assert aud_default["gate_status"] == "PASS"

    # With include_perceptual=True, Gate E merges WARN without causing ok=False
    aud_perc = audit_bundle(b_dir, include_perceptual=True)
    assert aud_perc["ok"] is True
    assert aud_perc["gate_status"] == "WARN"
    assert "perceptual_audit" in aud_perc


def test_perceptual_gate_detects_dynamite_truncated_bar_small_n_box_and_overplot(tmp_path: Path):
    # 1. Truncated bar + bimodal dynamite plot
    bimodal_rows = [["Ctrl", 10.0 + i * 0.2] for i in range(10)]
    bimodal_rows += [["Treat", 2.0 + i * 0.1] for i in range(6)] + [["Treat", 42.0 + i * 0.1] for i in range(6)]
    b_bar = _write_synthetic_bundle(
        tmp_path / "dynamite.gloss",
        svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
        leaves=[],
        elements=[],
        panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 440, 300], "x_domain": [0, 2], "y_domain": [15, 50], "y_data_domain": [15, 50], "y_trans": "identity", "flipped": False}],
        layers=[
            {"layer_id": 1, "geom": "GeomCol", "stat": "StatSummary", "aes": {"x": "grp", "y": "val"}, "raw_table": "raw"},
            {"layer_id": 2, "geom": "GeomErrorbar", "stat": "StatSummary", "aes": {"x": "grp", "y": "val"}, "raw_table": "raw"},
        ],
        scales=[],
        tables={"raw": (["grp", "val"], bimodal_rows)},
    )
    rep_bar = audit_perceptual(b_bar)
    codes_bar = {f["code"] for f in rep_bar["findings"]}
    assert "PERCEPTUAL_TRUNCATED_BAR_BASELINE" in codes_bar
    assert "PERCEPTUAL_DYNAMITE_DISTRIBUTION_LOSS" in codes_bar

    # 2. Small-n boxplot (n=3 in one group)
    box_rows = [["A", 1.0], ["A", 2.0], ["A", 3.0], ["B", 4.0], ["B", 5.0], ["B", 6.0], ["B", 7.0], ["B", 8.0]]
    b_box = _write_synthetic_bundle(
        tmp_path / "small_box.gloss",
        svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
        leaves=[],
        elements=[],
        panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 440, 300], "y_domain": [0, 10]}],
        layers=[{"layer_id": 1, "geom": "GeomBoxplot", "aes": {"x": "grp", "y": "val"}, "raw_table": "raw"}],
        scales=[],
        tables={"raw": (["grp", "val"], box_rows)},
    )
    rep_box = audit_perceptual(b_box)
    assert any(f["code"] == "PERCEPTUAL_SMALL_N_BOXPLOT" for f in rep_box["findings"])

    # 3. Severe opaque overplotting (30 solid circles piled in tight cluster)
    els = [
        {
            "element_id": f"E{i:04d}",
            "leaf_id": "L001",
            "tag": "circle",
            "bbox_x0": 100.0 + (i % 5) * 0.8,
            "bbox_y0": 100.0 + (i // 5) * 0.8,
            "bbox_x1": 106.0 + (i % 5) * 0.8,
            "bbox_y1": 106.0 + (i // 5) * 0.8,
            "fill": "#0072B2",
            "opacity": 1.0,
        }
        for i in range(30)
    ]
    b_ov = _write_synthetic_bundle(
        tmp_path / "overplot.gloss",
        svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
        leaves=[{"leaf_id": "L001", "semantic_role": "data_mark"}],
        elements=els,
        panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 440, 300]}],
        layers=[{"layer_id": 1, "geom": "GeomPoint", "aes": {"x": "x", "y": "y"}}],
        scales=[],
        lineage=[{"leaf_id": "L001", "layer_id": 1, "semantic_role": "data_mark"}],
    )
    rep_ov = audit_perceptual(b_ov)
    assert any(f["code"] == "PERCEPTUAL_OPAQUE_OVERPLOTTING" for f in rep_ov["findings"])
    assert rep_ov["metrics"]["scatter_overlap_fraction"] >= 0.9

    # 4. Heatmap range crush (98% values in [-0.5, 0.5], 1 extreme outlier at 50)
    hm_rows = [[f"G{r}", 0.1 * ((r % 5) - 2), 0.2 * ((r % 3) - 1), -0.1, 0.05] for r in range(12)]
    hm_rows[0][1] = 45.0
    b_hm = _write_synthetic_bundle(
        tmp_path / "hm_crush.gloss",
        svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
        leaves=[],
        elements=[],
        panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 440, 300]}],
        layers=[{"layer_id": 1, "geom": "HeatmapBody", "aes": {"fill": "mat"}, "raw_table": "mat"}],
        scales=[],
        tables={"mat": (["gene", "S1", "S2", "S3", "S4"], hm_rows)},
    )
    rep_hm = audit_perceptual(b_hm)
    hm_codes = {f["code"] for f in rep_hm["findings"]}
    assert "PERCEPTUAL_HEATMAP_RANGE_CRUSH" in hm_codes
    assert "PERCEPTUAL_HEATMAP_UNCLUSTERED" in hm_codes


def test_skill_rubric_and_mcp_integration(tmp_path: Path):
    # Direct skill reference lookup + path traversal rejection
    sk = read_skill("gloss-view-design")
    assert sk["ok"] is True
    assert "references/points-of-view-rubric.md" in (sk.get("references") or [])

    ref = read_skill("gloss-view-design", ref_path="references/points-of-view-rubric.md")
    assert ref["ok"] is True
    assert "Salience-to-Relevance" in ref["content"]

    bad = read_skill("gloss-view-design", ref_path="../../README.md")
    assert bad["ok"] is False
    assert bad["error_code"] == "INVALID_SKILL_REFERENCE_PATH"

    # MCP resource read for nested skill reference
    resp = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "resources/read",
            "params": {"uri": "gloss://skill/gloss-view-design/references/points-of-view-rubric.md"},
        }
    )
    assert resp and "result" in resp
    assert "Points of View" in resp["result"]["contents"][0]["text"]

    # MCP gloss_audit with include_perceptual=True
    fig3 = REPO_ROOT / "showcase" / "output" / "fig3_ops_heatmap.gloss"
    if fig3.is_dir():
        mcp_res = call_mcp_tool("gloss_audit", {"bundle_path": str(fig3), "include_perceptual": True})
        assert mcp_res["isError"] is False
        parsed = json.loads(mcp_res["content"][0]["text"])
        assert "perceptual_audit" in parsed
        assert parsed["perceptual_audit"]["perceptual_status"] == "PASS"
