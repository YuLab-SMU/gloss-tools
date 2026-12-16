"""Bound label leaders must survive layout, serialization and semantic replay."""

import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from gloss_tools import compile_view, verify_view
from gloss_tools.bundle import load_bundle
from gloss_tools.scene_graph import get_style_prop, leader_points
from gloss_tools.view_compiler import canvas_edits_to_operations
from gloss_tools.workspace import read_workspace, save_canvas_edits


def _fixture(tmp_path: Path, line: str):
    root = tmp_path / "labels.gloss"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100">'
        '<g id="L001"><circle data-gloss-el="point" cx="150" cy="50" r="4"/></g>'
        f'<g id="L002">{line}</g>'
        '<g id="L003"><text data-gloss-el="label" x="120" y="53" text-anchor="middle" '
        'font-size="10" textLength="22">ETV4</text></g></svg>'
    )
    leaves = [
        {"leaf_id": "L001", "semantic_role": "data_mark", "edit_policy": "geometry_locked"},
        {"leaf_id": "L002", "semantic_role": "leader_line", "edit_policy": "movable"},
        {"leaf_id": "L003", "semantic_role": "data_label", "edit_policy": "movable"},
    ]
    elements = [
        {"element_id": "point", "leaf_id": "L001", "tag": "circle", "built_row_id": 1},
        {"element_id": "leader", "leaf_id": "L002", "tag": "line" if "<line " in line else "polyline"},
        {"element_id": "label", "leaf_id": "L003", "tag": "text", "text": "ETV4", "built_row_id": 1},
    ]
    asset_map = {
        "schema_version": "1.4.0", "capture_id": "test-leader",
        "page": {"engine": "ggplot", "width_pt": 200, "height_pt": 100},
        "ir": {"layers": [{"layer_id": 1, "geom": "GeomPoint"}], "panels": []},
        "scene": {
            "label_links": [{"label_element_id": "label", "leader_element_id": "leader", "target_anchor_pt": [150, 50]}],
            "role_contracts": {"leader_line": {
                "editable": ["label_endpoint", "stroke_color", "stroke_width", "stroke_dasharray"],
                "locked": ["target_anchor_coord"], "gated": ["leader_visibility"],
            }},
        },
        "lineage": [dict(leaf, layer_id=1) for leaf in leaves],
    }
    manifest = []
    for name, data in {
        "asset-map.json": json.dumps(asset_map), "scene/scene.svg": svg, "assets/original.svg": svg,
        "scene/leaves.json": json.dumps(leaves), "scene/elements.json": json.dumps(elements),
        "scene/texts.json": json.dumps([elements[-1]]),
    }.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        buf = data.encode()
        (root / name).write_bytes(buf)
        manifest.append({"path": name, "bytes": len(buf), "sha256": hashlib.sha256(buf).hexdigest()})
    (root / "manifest.json").write_text(json.dumps({"files": manifest, "capture_id": "test-leader"}))
    return load_bundle(root)


@pytest.mark.parametrize(("line", "fixed"), [
    ('<line data-gloss-el="leader" x1="134" y1="50" x2="144" y2="50"/>', -1),
    ('<polyline data-gloss-el="leader" points="144,50 139,48 134,50"/>', 0),
])
def test_move_and_replay_bound_leader(tmp_path, line, fixed):
    bundle = _fixture(tmp_path, line)
    edits = {"textOffsets": {"label": {"dx": -25, "dy": -6}},
             "leaderStyles": {"label": {"width": 1.2, "stroke": "#D81150", "dash": "dash", "gap": 3}}}
    assert save_canvas_edits(bundle, edits)["ok"]
    ops = canvas_edits_to_operations(bundle, read_workspace(bundle)["canvas_edits"])
    assert [op["op"] for op in ops] == ["translate_label", "style_leader"]
    result = compile_view(bundle, operations=ops)
    assert result["gate_status"] == "PASS", result
    svg = ET.parse(result["output_svg"])
    leader = svg.find('.//*[@data-gloss-el="leader"]')
    points = leader_points(leader)
    assert points[fixed] == (144, 50)
    assert 106 < points[-1 if fixed == 0 else 0][0] < 110
    if len(points) > 2:
        assert points[1] == (139, 48)
    assert get_style_prop(leader, "stroke-width") == "1.2"
    assert get_style_prop(leader, "stroke-dasharray") == "4,2.5"
    assert get_style_prop(leader, "stroke") == "#D81150"
    assert svg.find('.//*[@data-gloss-el="point"]').get("cx") == "150"

    leader.set("transform", "translate(6,0)")
    svg.write(tmp_path / "drift.svg")
    receipt = verify_view(bundle, tmp_path / "drift.svg")
    assert not receipt["ok"]
    assert any(v["kind"] == "leader_anchor_drift" and v["max_delta_pt"] == 6 for v in receipt["violations"])


def test_leader_rejects_unbound_and_unsafe_edits(tmp_path):
    bundle = _fixture(tmp_path, '<line data-gloss-el="leader" x1="134" y1="50" x2="144" y2="50"/>')
    for style in ({"target": [1, 2]}, {"hidden": True}, {"stroke": "none"}, {"width": 0}, {"gap": 100}):
        result = compile_view(bundle, operations=[{"op": "style_leader", "element_id": "label", "style": style}])
        assert result["gate_status"] == "FAIL"
    result = compile_view(bundle, operations=[{"op": "style_leader", "element_id": "label",
                                               "label_text": "OTHER", "style": {"dash": "solid"}}])
    assert result["error_code"] == "MISSING_LEADER"
