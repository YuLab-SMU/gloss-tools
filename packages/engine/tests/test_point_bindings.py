"""Filtered point layers can restart row numbering after a subset."""

import json
from pathlib import Path

from fixtures_ground_truth import _write_bundle
from gloss_tools import audit_bundle, focus_decode, focus_locate, resolve_count_scope
from gloss_tools.bundle import load_bundle


def point_bundle(tmp_path: Path, *, duplicate: bool = False):
    layer = {
        "layer_id": 3, "geom": "GeomPoint", "stat": "StatIdentity", "position": "PositionIdentity",
        "raw_table": "raw", "built_table": "members", "aes": {"x": "u", "y": "v"},
        "row_accounting": {"n_raw": 3, "n_built": 2, "n_filtered_subset": 1},
    }
    lineage = {"leaf_id": "L", "layer_id": 3, "table_id": "members", "semantic_role": "data_mark", "panel_id": "P1"}
    asset_map = {
        "ir": {"layers": [layer], "panels": [{"panel_id": "P1", "bbox_pt": [0, 0, 100, 100]}]},
        "lineage": [lineage],
        "entities": [{"name": "label", "entity_role": "primary_key",
                      "bindings": [{"table_id": "raw", "axis": "row", "column": "label"}]}],
    }
    elements = [
        {"leaf_id": "L", "element_id": f"p{i}", "tag": "circle", "built_row_id": i,
         "bbox_x0": 10*i-1, "bbox_y0": 8, "bbox_x1": 10*i+1, "bbox_y1": 10}
        for i in (1, 2)
    ]
    xy = "2,3" if duplicate else "4,5"
    files = {
        "asset-map.json": json.dumps(asset_map).encode(),
        "tables/raw.csv": f"_row_id,u,v,label\n1,0,0,Term\n2,2,3,HLA-C\n3,{xy},ICAM1\n".encode(),
        "tables/members.csv": f"_row_id,x,y,_raw_row_id\n1,2.0,3,1\n2,{xy},2\n".encode(),
        "scene/elements.json": json.dumps(elements).encode(),
        "scene/leaves.json": json.dumps([lineage]).encode(),
        "scene/scene.svg": b'<svg><g data-gloss-leaf="L"><circle data-gloss-el="p1" cx="10" cy="9"/>'
                           b'<circle data-gloss-el="p2" cx="20" cy="9"/></g></svg>',
    }
    return load_bundle(_write_bundle(tmp_path / "network.gloss", files, capture_id="test-network"))


def test_filtered_points_round_trip_and_audit(tmp_path: Path):
    b = point_bundle(tmp_path)
    for i, name in enumerate(("HLA-C", "ICAM1"), 1):
        element = f"p{i}"
        decoded = focus_decode(b, element_ids=[element])
        assert decoded["targets"][0]["row_ids"] == [i+1]
        assert decoded["entities"]["label"]["values"] == [name]
        located = focus_locate(b, entities=[name])
        assert [a["element_id"] for a in located["located_anchors"]] == [element]
        counts = resolve_count_scope(b, table_id="raw", layer_id=3, where={"label": name})
        assert counts["matched_row_ids"] == [i+1]
    audit = audit_bundle(b)
    finding = next(f for f in audit["findings"] if f["code"] == "POINT_ROW_BINDING_MISMATCH")
    assert finding["severity"] == "WARN" and finding["n_resolved"] == 2 and finding["n_unresolved"] == 0
    assert b.load_columns("members", ["_raw_row_id"])["_raw_row_id"] == ["1", "2"]
    assert b.load_table("members")[1][1]["_raw_row_id"] == "2"


def test_ambiguous_point_does_not_pick_an_arbitrary_row(tmp_path: Path):
    b = point_bundle(tmp_path, duplicate=True)
    decoded = focus_decode(b, element_ids=["p1"])
    assert decoded["gate_status"] == "WARN"
    assert decoded["targets"][0]["row_ids"] == []
    assert not focus_locate(b, entities=["Term"])["located_anchors"]
    assert focus_decode(b, element_ids=["p2"])["targets"][0]["row_ids"] == [2]
    assert not resolve_count_scope(b, table_id="raw", layer_id=3, where={"label": "HLA-C"})["verifiable"]
