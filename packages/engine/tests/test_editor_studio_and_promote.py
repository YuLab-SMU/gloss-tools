"""End-to-end tests for P0/P1/P3 Semantic Editor Studio operators, canvas promotion, v1->v2 replay, and Live API."""

from __future__ import annotations

import json
from pathlib import Path
import threading
import urllib.request

from gloss_tools.bundle import load_bundle
from gloss_tools.fidelity_gate import verify_view
from gloss_tools.serve import create_workbench_server
from gloss_tools.view_compiler import (
    canvas_edits_to_operations,
    compile_view,
    promote_canvas_edits,
    replay_view,
)
from fixtures_ground_truth import build_scatter_text_ground_truth


def _make_v1_v2(tmp_path: Path) -> tuple[Path, Path]:
    v1_dir, _ = build_scatter_text_ground_truth(tmp_path, fig_name="fig_studio_v1", version=1)
    v1_cap = load_bundle(v1_dir).capture_id
    v2_dir, _ = build_scatter_text_ground_truth(
        tmp_path, fig_name="fig_studio_v2", version=2, parent_capture_id=v1_cap
    )
    return v1_dir, v2_dir


def test_promote_canvas_edits_and_cross_version_replay_zero_drift(tmp_path: Path) -> None:
    """P0+P1+P3: Promote full Studio editDoc -> signed .gloss.view (Delta=0.000 pt) -> lossless replay onto v2."""
    v1_dir, v2_dir = _make_v1_v2(tmp_path)

    # Rich realistic Canvas editDoc combining P0 + P1 edits
    edit_doc = {
        "activeViewId": "__original__",
        "physicalSize": {"preset": "nature-double", "width_mm": 183.0, "height_mm": 130.0},
        "chrome": {
            "panelBg": "#FFFFFF",
            "frameMode": "l_axes",
            "minorGrid": "hide",
            "gridOpacity": 0.15,
            "axisStrokeWidth": 0.75,
            "axisColor": "#334155",
        },
        "paletteOverrides": {"preset": "okabe-ito", "scales": {}},
        "marks": {
            "pointScale": 1.35,
            "opacity": 0.85,
            "hollowMarks": True,
            "dualDash": False,
            "spotlightGroups": [],
        },
        "legend": {"dx": -18.0, "dy": 10.0, "hidden": False, "directLabels": False},
        "globalTypography": {
            "fontFamily": "Arial, Helvetica, sans-serif",
            "tabularNums": True,
            "roleStyles": {
                "axis_tick": {"fontSize": 7.5, "rotation": -45},
                "axis_title": {"fontSize": 8.5, "fontWeight": "700"},
            },
        },
        "textOffsets": {},
        "textOverrides": {},
        "textStyles": {},
        "callouts": [
            {
                "id": "CO-1",
                "anchorX": 140.0,
                "anchorY": 120.0,
                "labelX": 175.0,
                "labelY": 92.0,
                "text": "*Outlier* (*P* < 10^-4^)",
                "color": "#A61E2A",
                "fontSize": 8.8,
                "lineStyle": "elbow",
                "arrowHead": "arrow",
            }
        ],
        "brackets": [
            {
                "id": "BR-1",
                "x1": 110.0,
                "x2": 220.0,
                "y": 55.0,
                "tipH1": 6.0,
                "tipH2": 8.0,
                "label": "*** (*P* = 1.4 × 10^-4^)",
                "color": "#131822",
                "strokeWidth": 1.0,
                "fontSize": 9.0,
                "style": "square",
            }
        ],
        "shapes": [
            {
                "id": "SH-1",
                "kind": "rect",
                "x": 95.0,
                "y": 80.0,
                "w": 60.0,
                "h": 45.0,
                "fill": "#1D4E89",
                "fillOpacity": 0.10,
                "stroke": "#1D4E89",
                "strokeWidth": 1.2,
                "rx": 3,
                "label": "Peak window",
            }
        ],
        "freeTexts": [
            {
                "id": "FT-1",
                "x": 68.0,
                "y": 42.0,
                "text": "**n = 24**\nlog_2_FC > 1",
                "fontSize": 8.5,
                "fill": "#131822",
                "halo": True,
            }
        ],
        "insets": [
            {
                "id": "IN-1",
                "panelId": "P1",
                "srcBox": [100.0, 90.0, 160.0, 150.0],
                "dstBox": [210.0, 35.0, 290.0, 105.0],
                "borderColor": "#334155",
                "showConnectors": True,
            }
        ],
    }

    # 1. Promote canvas_edits on v1 -> writes specs/, outputs/, receipts/ and runs fidelity_gate
    prom = promote_canvas_edits(v1_dir, edit_doc=edit_doc, view_id="studio-nature")
    assert prom["ok"] is True, prom
    assert prom["gate_status"] == "PASS"
    assert prom["max_affine_residual_pt"] == 0.0
    assert prom["checked_primitives"] > 0

    svg_text = Path(prom["output_svg"]).read_text(encoding="utf-8")
    assert 'width="183.00mm"' in svg_text
    assert 'data-gloss-bracket="true"' in svg_text
    assert 'data-gloss-shape="rect"' in svg_text
    assert 'data-gloss-freetext="true"' in svg_text
    assert 'data-gloss-inset="true"' in svg_text
    # Inset Zoom must use strictly isotropic uniform scale(s) — never anisotropic scale(sx,sy) oval distortion!
    import re as _re

    inset_tfs = _re.findall(r'data-gloss-inset="true".*?transform="([^"]+)"', svg_text, flags=_re.S)
    assert inset_tfs and _re.search(r"scale\(\d+\.\d+\)", inset_tfs[0])
    assert not _re.search(r"scale\([^)]*,[^)]*\)", inset_tfs[0])
    assert "<tspan" in svg_text  # rich scientific markup rendered as standard SVG tspans!
    assert "rotate(-45.0," in svg_text  # axis_tick rotated cleanly around anchor!

    # Independent verify_view confirmation
    ver = verify_view(v1_dir, prom["output_svg"], receipt_path=prom["receipt_path"])
    assert ver["ok"] is True
    assert ver["max_affine_residual_pt"] == 0.0

    # Also verify save_canvas_edits -> disk canvas_edits.json -> promote_canvas_edits() round-trip
    from gloss_tools.workspace import save_canvas_edits

    sv = save_canvas_edits(v1_dir, edit_doc)
    assert sv["ok"] is True
    prom_disk = promote_canvas_edits(v1_dir, view_id="studio-from-disk")
    assert prom_disk["ok"] is True, prom_disk
    assert prom_disk["max_affine_residual_pt"] == 0.0
    disk_svg = Path(prom_disk["output_svg"]).read_text(encoding="utf-8")
    assert 'data-gloss-bracket="true"' in disk_svg
    assert 'data-gloss-inset="true"' in disk_svg

    # 2. Cross-version lossless replay onto v2!
    rep = replay_view(prom["spec_path"], target_bundle=v2_dir)
    assert rep["ok"] is True, rep
    assert rep["max_affine_residual_pt"] == 0.0
    v2_svg = Path(rep["output_svg"]).read_text(encoding="utf-8")
    assert 'width="183.00mm"' in v2_svg
    assert 'data-gloss-bracket="true"' in v2_svg
    assert 'data-gloss-inset="true"' in v2_svg


def test_strict_red_line_blocks_locked_tick_content_edit(tmp_path: Path) -> None:
    """Strict Red Line: edit_text_content MUST reject axis_tick / geometry_locked text tampering."""
    v1_dir, _ = _make_v1_v2(tmp_path)
    leaves = json.loads((v1_dir / "scene" / "leaves.json").read_text(encoding="utf-8"))
    tick_leaf_ids = {lf["leaf_id"] for lf in leaves if lf.get("semantic_role") == "axis_tick"}
    elements = json.loads((v1_dir / "scene" / "elements.json").read_text(encoding="utf-8"))
    tick = next((el for el in elements if el.get("leaf_id") in tick_leaf_ids), None)
    assert tick is not None

    res = compile_view(
        v1_dir,
        view_id="evil-tick-edit",
        operations=[{"op": "edit_text_content", "element_id": tick["element_id"], "text": "99999"}],
    )
    assert res["ok"] is False
    assert res["error_code"] == "CONTRACT_LOCKED_VIOLATION"


def test_live_server_promote_verify_and_export_endpoints(tmp_path: Path) -> None:
    """Live server exposes /api/promote-canvas-edits, /api/verify-canvas-svg, and /api/export-figure."""
    v1_dir, _ = _make_v1_v2(tmp_path)
    srv, ctx = create_workbench_server(v1_dir, port=0)
    token = ctx["session_token"]
    port = ctx["port"]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        def post_json(endpoint: str, payload: dict) -> tuple[int, dict | bytes, str]:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}{endpoint}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Gloss-Token": token},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                ct = resp.headers.get("Content-Type", "")
                raw = resp.read()
                if "application/json" in ct:
                    return resp.status, json.loads(raw.decode("utf-8")), ct
                return resp.status, raw, ct

        # 1. Promote Canvas edits
        st1, body1, _ = post_json(
            "/api/promote-canvas-edits",
            {
                "figure_id": v1_dir.stem,
                "view_id": "live-studio-test",
                "operations": [
                    {"op": "style_chrome", "panel_bg_fill": "#FFFFFF", "frame_mode": "l_axes"},
                    {"op": "add_significance_bracket", "x1": 90, "x2": 180, "y": 50, "label": "***"},
                ],
            },
        )
        assert st1 == 200
        assert isinstance(body1, dict) and body1["ok"] is True
        assert body1["max_affine_residual_pt"] == 0.0
        assert "<svg" in body1["svg"]

        # 2. Verify live SVG via /api/verify-canvas-svg
        st2, body2, _ = post_json(
            "/api/verify-canvas-svg",
            {"figure_id": v1_dir.stem, "derived_svg": body1["svg"]},
        )
        assert st2 == 200
        assert isinstance(body2, dict) and body2["ok"] is True
        assert body2["max_affine_residual_pt"] == 0.0

        # 3. Export PDF (either real PDF binary or clean fallback JSON depending on host binaries)
        st3, body3, ct3 = post_json(
            "/api/export-figure",
            {"format": "pdf", "svg": body1["svg"], "filename": "test_fig.pdf"},
        )
        assert st3 == 200
        if "application/pdf" in ct3:
            assert isinstance(body3, bytes) and body3.startswith(b"%PDF")
        else:
            assert isinstance(body3, dict) and body3.get("fallback") == "browser_print"
    finally:
        srv.shutdown()
        srv.server_close()
