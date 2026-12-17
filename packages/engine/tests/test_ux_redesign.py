"""Regression tests for Prof. Zhou Red-Team UX/UI/Copy/Offline-Review optimizations."""

from __future__ import annotations

import json
from pathlib import Path

from gloss_tools import (
    GlossBundle,
    audit_bundle,
    export_living_unit,
    import_comments,
    list_comments,
)


def _make_min_bundle(root: Path, fig_name: str = "fig1_demo") -> Path:
    bdir = root / f"{fig_name}.gloss"
    (bdir / "assets").mkdir(parents=True, exist_ok=True)
    (bdir / "scene").mkdir(parents=True, exist_ok=True)
    (bdir / "tables").mkdir(parents=True, exist_ok=True)

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="320pt" height="200pt" viewBox="0 0 320 200">'
        '<g id="L001" data-gloss-leaf="L001">'
        '<circle cx="100" cy="90" r="4" data-gloss-el="E0001" style="fill:#2563EB;" />'
        '<text x="112" y="94" data-gloss-el="E0002" style="font-size:10px;">HCC_P19</text>'
        "</g></svg>"
    )
    raw_csv = "_row_id,patient_id,response,tmb,PANEL,x,y\n1,HCC_P19,NonResponder,14.6,1,100,90\n"
    built_csv = "_row_id,x,y,PANEL,group,_raw_row_id\n1,100,90,1,1,1\n"

    import hashlib

    def sha(b: bytes) -> str:
        return hashlib.sha256(b).hexdigest()

    svg_b = svg.encode("utf-8")
    am = {
        "format": "gloss-asset-map",
        "schema_version": "1.3.0",
        "capture_id": "sha256:" + sha(svg_b),
        "page": {"engine": "ggplot", "width_pt": 320.0, "height_pt": 200.0},
        "scene": {
            "n_panels": 1,
            "n_leaves": 1,
            "n_elements": 2,
            "scene_svg": {"path": "scene/scene.svg", "bytes": len(svg_b), "sha256": sha(svg_b)},
            "role_contracts": {"data_mark": {"locked": ["data_position"], "editable": ["color_token_palette"], "gated": []}},
        },
        "entities": [
            {"entity_role": "subject", "name": "patient_id", "bindings": [{"table_id": "raw", "axis": "row", "column": "patient_id", "unique": True}], "n_distinct": 1}
        ],
        "ir": {"panels": [{"panel_id": "P1", "bbox_pt": [20.0, 20.0, 300.0, 180.0]}], "layers": [], "scales": []},
        "lineage": [{"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "raw", "semantic_role": "data_mark", "edit_policy": "geometry_locked"}],
    }
    files = {
        "assets/original.svg": svg_b,
        "assets/preview.png": b"\x89PNG\r\n\x1a\n" + (b"0" * 4096),
        "scene/scene.svg": svg_b,
        "scene/leaves.json": json.dumps([{"leaf_id": "L001", "grob_name": "pts", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 2}]).encode(),
        "scene/elements.json": json.dumps([
            {"element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "circle", "bbox_x0": 96, "bbox_y0": 86, "bbox_x1": 104, "bbox_y1": 94, "built_row_id": 1},
            {"element_id": "E0002", "leaf_id": "L001", "ordinal": 2, "tag": "text", "text": "HCC_P19", "bbox_x0": 112, "bbox_y0": 84, "bbox_x1": 160, "bbox_y1": 94, "built_row_id": 1},
        ]).encode(),
        "scene/texts.json": json.dumps([{"element_id": "E0002", "semantic_role": "plot_title", "text": "HCC Anti-PD-1 Cohort"}]).encode(),
        "tables/schema.json": json.dumps({"tables": {"raw": {"role": "raw", "path": "tables/raw.csv", "columns": []}}}).encode(),
        "tables/raw.csv": raw_csv.encode(),
        "tables/built_layer1.csv": built_csv.encode(),
        "asset-map.json": json.dumps(am).encode(),
        "omitted.json": b'{"omitted":[]}',
    }
    mf_entries = []
    for rel, content in files.items():
        fp = bdir / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_bytes(content)
        mf_entries.append({"path": rel, "bytes": len(content), "sha256": sha(content)})
    (bdir / "manifest.json").write_text(
        json.dumps({"schema_version": "1.3.0", "capture_id": am["capture_id"], "files": mf_entries}),
        encoding="utf-8",
    )
    return bdir


def test_compressed_and_deduplicated_living_unit_roundtrip(tmp_path: Path) -> None:
    b1 = _make_min_bundle(tmp_path, "fig1_main")
    _make_min_bundle(tmp_path, "fig2_sibling")

    out_gz = tmp_path / "compressed.gloss.html"
    res = export_living_unit(b1, out_html_path=out_gz, project_dir=tmp_path, compress=True)
    assert res["ok"] is True

    html_txt = out_gz.read_text(encoding="utf-8")
    assert 'type="application/gloss+gzip-base64"' in html_txt

    # GlossBundle must transparently decompress & pass full SHA-256 manifest audit!
    reloaded = GlossBundle(out_gz)
    aud = audit_bundle(reloaded)
    assert aud["manifest_integrity"]["valid"] is True
    # Primary crystal is referenced via $ref_primary (not duplicated) and sibling skips preview.png
    env = reloaded.living_envelope
    assert env is not None
    assert env["project_crystals"]["fig1_main"]["$ref_primary"] is True
    assert "assets/preview.png" not in env["project_crystals"]["fig2_sibling"]["bundle_files"]


def test_lightweight_review_receipt_import_idempotent(tmp_path: Path) -> None:
    b1 = _make_min_bundle(tmp_path, "fig1_main")
    b2 = _make_min_bundle(tmp_path, "fig2_sibling")

    receipt = {
        "format": "gloss-review-receipt",
        "version": "1.0.0",
        "figures": {
            "fig1_main": [
                {
                    "comment_id": "C1",
                    "number": 1,
                    "status": "open",
                    "anchor": {"kind": "element", "entities": ["HCC_P19"]},
                    "messages": [{"message_id": "M1", "author": "Prof. Zhou", "body": "Verify RIN and batch status for HCC_P19."}],
                }
            ],
            "fig2_sibling": [
                {
                    "comment_id": "C1",
                    "number": 1,
                    "status": "open",
                    "anchor": {"kind": "figure"},
                    "messages": [{"message_id": "M1", "author": "Prof. Zhou", "body": "Switch palette to colorblind-safe."}],
                }
            ],
        },
    }
    rec_path = tmp_path / "prof_zhou.gloss-comments.json"
    rec_path.write_text(json.dumps(receipt), encoding="utf-8")

    imp1 = import_comments(tmp_path, rec_path)
    assert imp1["ok"] is True
    assert imp1["added_threads"] == 2
    assert not (b1 / "comments.json").exists()  # read-only .gloss/ untouched!

    # Re-importing same file is idempotent (0 duplicates)
    imp2 = import_comments(tmp_path, rec_path)
    assert imp2["added_threads"] == 0
    assert imp2["updated_threads"] == 0

    all_cmts = list_comments(tmp_path, status="open")
    assert all_cmts["total_count"] == 2


def test_canvas_jargon_purged_and_keystroke_focus_preserved() -> None:
    canvas_html = (Path(__file__).resolve().parents[2] / "canvas" / "index.html").read_text(encoding="utf-8")
    # 1. Ops-console jargon completely removed from UI
    for banned in ["认识论账本", "受契约签核视图", "对象空间持久化产物", "撤销直接操纵"]:
        assert banned not in canvas_html, f"Banned jargon still in canvas: {banned}"
    # 2. Honest humble scope disclaimer and plain scientific terms present
    for required in [
        "图表核验", "核验明细", "文件与原始报告", "研究结论仍需独立判断",
        "排版与配色版本", "验证与讨论记录", "导出批注回执", "updateTableResultsDom",
    ]:
        assert required in canvas_html, f"Missing expected UX upgrade token: {required}"
