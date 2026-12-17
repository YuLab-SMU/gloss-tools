"""Replay an anchored tree highlight and a tip arrow without changing the tree."""

from pathlib import Path
from xml.etree import ElementTree as ET

from gloss_tools import compile_view, promote_canvas_edits
from gloss_tools.bundle import load_bundle

TREE = Path(__file__).resolve().parents[3] / "showcase/data/tree-notes/tree-notes.gloss.zip"


def test_replay_tree_marks(tmp_path):
    bundle = load_bundle(TREE)
    tree = bundle.asset_map["ir"]["trees"][0]
    fork = next(n for n in tree["nodes"] if str(n["node_id"]) == "21")
    clade = {
        "treeAnchor": {"key": "P1_tree::21", "branch": "E0024", "captureId": bundle.capture_id,
                       "signature": fork["clade_sha256"]},
        "kind": "band", "x": 158.47, "y": 64.41, "w": 240.98, "h": 102.81,
        "label": "支系_A", "labelX": 409.45, "labelY": 119.73,
    }
    tip = {
        "treeAnchor": {"key": "P1_tree::tip:9", "branch": "E0012", "captureId": bundle.capture_id,
                       "signature": "S09"},
        "kind": "arrow", "x": 426.45, "y": 155.77, "x2": 399.45, "y2": 155.77,
        "label": "核对地点", "labelX": 432.45, "labelY": 159.68,
    }
    result = promote_canvas_edits(bundle, edit_doc={"shapes": [clade, tip]}, out_dir=tmp_path)
    assert result["gate_status"] == "PASS", result
    assert result["max_affine_residual_pt"] == 0
    root = ET.parse(result["output_svg"]).getroot()
    band = root.find('.//*[@data-gloss-tree-band="P1_tree::21"]')
    branch = root.find('.//*[@data-gloss-el="E0024"]')
    assert list(root.iter()).index(band) < list(root.iter()).index(branch)
    for shape in (clade, tip):
        group = root.find(f'.//*[@data-gloss-shape="{shape["kind"]}"]')
        text = group.find("{*}text")
        assert text.text == shape["label"]
        assert text.get("text-anchor") == "start"
        assert (float(text.get("x")), float(text.get("y"))) == (shape["labelX"], shape["labelY"])
    arrow = root.find('.//*[@data-gloss-shape="arrow"]/{*}line')
    assert arrow.get("marker-end") and float(arrow.get("y2")) == 155.77

    # A new capture may assign node 21 to an entirely different set of tips.
    clade["treeAnchor"]["captureId"] = "previous-capture"
    rejected = compile_view(bundle, operations=[dict(clade, op="add_annotation_shape")], out_dir=tmp_path)
    assert rejected["gate_status"] == "FAIL"
    assert rejected["error_code"] == "STALE_TREE_ANNOTATION"


def test_replay_ring_sector_and_leader(tmp_path):
    bundle = load_bundle(TREE.with_name("ring-notes.gloss.zip"))
    fork = next(n for n in bundle.asset_map["ir"]["trees"][0]["nodes"] if str(n["node_id"]) == "26")
    clade = {
        "treeAnchor": {"key": "P1_tree::26", "branch": "E0029", "captureId": bundle.capture_id,
                       "signature": fork["clade_sha256"]},
        "kind": "band", "label": "支系 A", "labelX": 122.35, "labelY": 402.37,
        "x": 143.85, "y": 398.67, "x2": 193.43, "y2": 394.09, "fillOpacity": 0.14,
        "polar": {"cx": 316.8, "cy": 267.3945, "start": 1.63294, "end": 3.05281,
                  "inner": 45.801, "outer": 176.84, "level": 3, "kx": 188.55, "ky": 399.11, "manual": True},
    }
    arrow = {
        "treeAnchor": {"key": "P1_tree::tip:2::ring:3", "signature": "S02::E0131", "branch": "E0005",
                       "captureId": bundle.capture_id},
        "kind": "arrow", "x": 443.22, "y": 112.92, "x2": 425.28, "y2": 124.05,
        "polar": {"cx": 316.8, "cy": 267.3945, "start": 5.18274, "end": 5.53771,
                  "inner": 84.842, "outer": 181.762, "level": 3, "kx": 430.11, "ky": 117.68},
    }
    result = promote_canvas_edits(bundle, edit_doc={"shapes": [clade, arrow]}, out_dir=tmp_path)
    assert result["gate_status"] == "PASS", result
    assert result["max_affine_residual_pt"] == 0
    root = ET.parse(result["output_svg"]).getroot()
    band = root.find('.//*[@data-gloss-tree-band="P1_tree::26"]')
    assert band.tag.endswith("}path") and band.get("d").count("A") == 4
    assert list(root.iter()).index(band) < list(root.iter()).index(root.find('.//*[@data-gloss-el="E0029"]'))
    assert root.find('.//*[@data-gloss-shape="band"]/{*}text').get("text-anchor") == "middle"
    leader = root.find('.//*[@data-gloss-shape="arrow"]/{*}polyline[@marker-end]')
    assert leader.get("points").endswith("430.11,117.68 425.28,124.05")
    for invalid in ({"outer": 5}, {"end": 99}, {"cx": None}, {"kx": "bad"}):
        op = dict(clade, op="add_annotation_shape", polar={**clade["polar"], **invalid})
        rejected = compile_view(bundle, operations=[op], out_dir=tmp_path)
        assert rejected["gate_status"] == "FAIL"
        assert rejected["error_code"] == "INVALID_TREE_ANNOTATION"
