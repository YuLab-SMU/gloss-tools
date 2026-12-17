"""Comprehensive tests for Living Figure Grammar (`gloss-living/v1`), 6 Anti-Abuse Gates, CLI & MCP integration."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from gloss_tools import (
    GlossBundle,
    audit_bundle,
    auto_compose_living_spec,
    detect_capabilities,
    export_living_unit,
    parse_layout_algebra,
    put_artifact,
    upsert_hypothesis,
    validate_living_spec,
)
from gloss_tools.cli import main as cli_main
from gloss_mcp.server import call_mcp_tool


def _make_rich_bundle(root: Path, fig_name: str = "fig_volcano", *, with_tree: bool = False) -> Path:
    bdir = root / f"{fig_name}.gloss"
    (bdir / "assets").mkdir(parents=True, exist_ok=True)
    (bdir / "scene").mkdir(parents=True, exist_ok=True)
    (bdir / "tables").mkdir(parents=True, exist_ok=True)

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="360pt" height="240pt" viewBox="0 0 360 240">'
        '<g id="L001" data-gloss-leaf="L001">'
        '<circle cx="80" cy="180" r="4" data-gloss-el="E0001" style="fill:#2563EB;" />'
        '<circle cx="140" cy="140" r="4" data-gloss-el="E0002" style="fill:#2563EB;" />'
        '<circle cx="200" cy="110" r="4" data-gloss-el="E0003" style="fill:#2563EB;" />'
        '<circle cx="250" cy="70" r="4" data-gloss-el="E0004" style="fill:#DC2626;" />'
        '<circle cx="290" cy="50" r="4" data-gloss-el="E0005" style="fill:#DC2626;" />'
        '<text x="296" y="54" data-gloss-el="E0006" style="font-size:10px;">SPP1</text>'
        "</g></svg>"
    )
    raw_csv = (
        "_row_id,gene,cohort,log2fc,padj,PANEL,x,y\n"
        "1,GAPDH,Control,0.12,0.82,1,80,180\n"
        "2,ACTB,Control,-0.25,0.61,1,140,140\n"
        "3,CXCL9,Responder,-1.45,0.012,1,200,110\n"
        "4,TJP1,NonResponder,-1.92,0.003,1,250,70\n"
        "5,SPP1,NonResponder,2.85,0.0004,1,290,50\n"
    )
    built_csv = "_row_id,x,y,PANEL,group,_raw_row_id\n1,80,180,1,1,1\n2,140,140,1,1,2\n3,200,110,1,2,3\n4,250,70,1,3,4\n5,290,50,1,3,5\n"

    def sha(b: bytes) -> str:
        return hashlib.sha256(b).hexdigest()

    svg_b = svg.encode("utf-8")
    trees = (
        [
            {
                "tree_id": "T1",
                "axis": "y",
                "n_leaves": 5,
                "root_node_id": "N1",
                "nodes": [
                    {
                        "node_id": "N1",
                        "is_leaf": False,
                        "n_members": 3,
                        "member_labels": ["CXCL9", "TJP1", "SPP1"],
                        "merge_pt": [60.0, 90.0],
                    }
                ],
            }
        ]
        if with_tree
        else []
    )
    am = {
        "format": "gloss-asset-map",
        "schema_version": "1.3.0",
        "capture_id": "sha256:" + sha(svg_b),
        "page": {"engine": "ggplot", "width_pt": 360.0, "height_pt": 240.0},
        "scene": {
            "n_panels": 1,
            "n_leaves": 1,
            "n_elements": 6,
            "scene_svg": {"path": "scene/scene.svg", "bytes": len(svg_b), "sha256": sha(svg_b)},
            "role_contracts": {"data_mark": {"locked": ["data_position"], "editable": ["color_token_palette"], "gated": []}},
        },
        "entities": [
            {"entity_role": "feature", "name": "gene", "bindings": [{"table_id": "raw", "axis": "row", "column": "gene", "unique": True}], "n_distinct": 5}
        ],
        "ir": {
            "panels": [
                {
                    "panel_id": "P1",
                    "bbox_pt": [40.0, 20.0, 330.0, 210.0],
                    "x_domain": [-3.0, 3.5],
                    "y_domain": [0.0, 4.0],
                    "x_data_domain": [-2.5, 3.0],
                    "y_data_domain": [0.0, 3.5],
                }
            ],
            "layers": [{"layer_id": 1, "geom": "GeomPoint", "raw_table": "raw", "aes": {"x": "log2fc", "y": "padj"}}],
            "scales": [],
            "trees": trees,
        },
        "lineage": [{"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "raw", "semantic_role": "data_mark", "edit_policy": "geometry_locked"}],
    }
    files = {
        "assets/original.svg": svg_b,
        "scene/scene.svg": svg_b,
        "scene/leaves.json": json.dumps([{"leaf_id": "L001", "grob_name": "pts", "layout_slot": "panel", "semantic_role": "data_mark", "edit_policy": "geometry_locked", "n_elements": 6}]).encode(),
        "scene/elements.json": json.dumps(
            [
                {"element_id": "E0001", "leaf_id": "L001", "ordinal": 1, "tag": "circle", "bbox_x0": 76, "bbox_y0": 176, "bbox_x1": 84, "bbox_y1": 184, "built_row_id": 1},
                {"element_id": "E0002", "leaf_id": "L001", "ordinal": 2, "tag": "circle", "bbox_x0": 136, "bbox_y0": 136, "bbox_x1": 144, "bbox_y1": 144, "built_row_id": 2},
                {"element_id": "E0003", "leaf_id": "L001", "ordinal": 3, "tag": "circle", "bbox_x0": 196, "bbox_y0": 106, "bbox_x1": 204, "bbox_y1": 114, "built_row_id": 3},
                {"element_id": "E0004", "leaf_id": "L001", "ordinal": 4, "tag": "circle", "bbox_x0": 246, "bbox_y0": 66, "bbox_x1": 254, "bbox_y1": 74, "built_row_id": 4},
                {"element_id": "E0005", "leaf_id": "L001", "ordinal": 5, "tag": "circle", "bbox_x0": 286, "bbox_y0": 46, "bbox_x1": 294, "bbox_y1": 54, "built_row_id": 5},
                {"element_id": "E0006", "leaf_id": "L001", "ordinal": 6, "tag": "text", "text": "SPP1", "bbox_x0": 296, "bbox_y0": 44, "bbox_x1": 330, "bbox_y1": 54, "built_row_id": 5},
            ]
        ).encode(),
        "scene/texts.json": json.dumps([{"element_id": "E0006", "semantic_role": "plot_title", "text": "Volcano Test"}]).encode(),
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


def test_layout_algebra_parser() -> None:
    ok_res = parse_layout_algebra("(figA | figB) / figC")
    assert ok_res["ok"] is True
    assert ok_res["figures"] == ["figA", "figB", "figC"]
    assert ok_res["ast"]["op"] == "col"
    assert ok_res["ast"]["children"][0]["op"] == "row"

    # Extended composable view + tab group + split weight algebra
    ws_res = parse_layout_algebra("figure:figA@0.65 | [inspector, *table:figA.raw, graph]@0.35")
    assert ws_res["ok"] is True
    assert ws_res["has_composable_views"] is True
    assert ws_res["figures"] == ["figA"]
    assert ws_res["ast"]["op"] == "row"
    assert ws_res["ast"]["weights"] == [0.65, 0.35]
    assert ws_res["ast"]["children"][1]["op"] == "tabs"
    assert ws_res["ast"]["children"][1]["active"] == 1

    bad = parse_layout_algebra("(figA | / figB")
    assert bad["ok"] is False

    bad_kind = parse_layout_algebra("bogus_widget:figA | graph")
    assert bad_kind["ok"] is False


def test_workspace_composable_living_spec_validation(tmp_path: Path) -> None:
    bdir = _make_rich_bundle(tmp_path, "fig_ws", with_tree=False)
    comp = auto_compose_living_spec(bdir, surface="workspace")
    assert comp["ok"] is True
    assert comp["spec"]["surface"]["type"] == "workspace"
    assert "figure:fig_ws" in str(comp["spec"]["surface"]["workspace_layout"] or "")

    # Valid typed workspace layout with table binding passes all gates
    ok_ws = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {
                "type": "workspace",
                "layout": "figure:fig_ws@0.65 | [inspector, table:fig_ws.raw, comments]@0.35",
            },
            "views": [],
        },
    )
    assert ok_ws["ok"] is True

    # Unknown table referenced inside typed layout fails loudly
    bad_tbl = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {
                "type": "workspace",
                "layout": "figure:fig_ws | table:fig_ws.nonexistent_table",
            },
            "views": [],
        },
    )
    assert bad_tbl["ok"] is False and bad_tbl["error_code"] == "ERR_GRAMMAR_BINDING_NOT_FOUND"


def test_six_anti_abuse_grammar_gates(tmp_path: Path) -> None:
    bdir = _make_rich_bundle(tmp_path, "fig_volcano", with_tree=False)
    # Seed 1 refuted hypothesis so Gate 6 anti-cherry-picking can trigger
    h_res = upsert_hypothesis(
        bdir,
        hypothesis_id="H_BATCH_REFUTED",
        statement="FFPE batch explains SPP1 outlier.",
        reverification_checks=[
            {"method": "table_recheck", "verdict": "refutes", "observed_result": "SPP1 log2fc=+2.85 with high RIN."}
        ],
    )
    assert h_res["hypothesis"]["reverification_status"] == "refutes"

    # Gate 1: Invalid grammar version
    r1 = validate_living_spec(bdir, {"grammar": "bad/v0", "surface": {"type": "workbench"}, "views": []})
    assert r1["ok"] is False and r1["error_code"] == "ERR_GRAMMAR_SCHEMA_INVALID"

    # Gate 2: Hallucinated nonexistent column
    r2 = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "selections": {"g1": {"trigger": "cutoff_gate", "bind": {"table": "raw", "field": "fake_col", "op": "gte"}}},
            "views": [],
        },
    )
    assert r2["ok"] is False and r2["error_code"] == "ERR_GRAMMAR_BINDING_NOT_FOUND"

    # Gate 3a: Categorical column bound to continuous cutoff_gate
    r3a = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "selections": {"g1": {"trigger": "cutoff_gate", "bind": {"table": "raw", "field": "cohort", "op": "gte"}}},
            "views": [],
        },
    )
    assert r3a["ok"] is False and r3a["error_code"] == "ERR_GRAMMAR_SCALE_MISMATCH"

    # Gate 3b: Internal geometry column (`x` / `built_layer1`) bound to cutoff_gate
    r3b = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "selections": {"g1": {"trigger": "cutoff_gate", "bind": {"table": "built_layer1", "field": "x", "op": "gte"}}},
            "views": [],
        },
    )
    assert r3b["ok"] is False and r3b["error_code"] == "ERR_GRAMMAR_SCALE_MISMATCH"

    # Gate 4: CladeHotspots on figure without ir.trees
    r4 = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "views": [{"zone": "in_coord", "mark": "CladeHotspots"}],
        },
    )
    assert r4["ok"] is False and r4["error_code"] == "ERR_GRAMMAR_CAPABILITY_MISSING"

    # Gate 5: Forbidden mark-deleting projection
    r5 = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "selections": {"g1": {"trigger": "cutoff_gate", "bind": {"table": "raw", "field": "log2fc", "op": "abs_gte"}, "init": 1.0}},
            "views": [{"zone": "in_coord", "mark": "ThresholdRule", "from": "g1", "projection": "delete_marks"}],
        },
    )
    assert r5["ok"] is False and r5["error_code"] == "ERR_GRAMMAR_PROJECTION_FORBIDDEN"

    # Gate 6a: Epistemic cherry-picking (hiding refuted hypothesis!)
    r6a = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "views": [{"zone": "context_rail", "mark": "EpistemicBalanceTree", "include_refuted": False}],
        },
    )
    assert r6a["ok"] is False and r6a["error_code"] == "ERR_GRAMMAR_EPISTEMIC_IMBALANCE"

    # Gate 6b: Dangling @entity(...) citation in Living Figure Legend
    r6b = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "manuscript-plate", "legend": "Outlier @entity(HALLUCINATED_GENE_999) drives resistance."},
            "views": [],
        },
    )
    assert r6b["ok"] is False and r6b["error_code"] == "ERR_GRAMMAR_EPISTEMIC_IMBALANCE"

    # Gate 7: Layout Cognitive Budget exceeded (> 2 persistent controls + > 3 default context_rail cards)
    r7 = validate_living_spec(
        bdir,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "selections": {
                "c1": {"trigger": "cutoff_gate", "bind": {"table": "raw", "field": "log2fc", "op": "abs_gte"}, "init": 1.0},
                "c2": {"trigger": "cutoff_gate", "bind": {"table": "raw", "field": "padj", "op": "lte"}, "init": 0.05},
                "c3": {"trigger": "entity_filter"},
            },
            "views": [],
        },
    )
    assert r7["ok"] is False and r7["error_code"] == "ERR_GRAMMAR_BUDGET_EXCEEDED"


def test_put_artifact_gate_auto_compose_mcp_cli_and_living_roundtrip(tmp_path: Path) -> None:
    bdir = _make_rich_bundle(tmp_path, "fig_tree_volcano", with_tree=True)

    # 1. Auto-composer produces a PASS spec matching capabilities
    comp = auto_compose_living_spec(bdir)
    assert comp["ok"] is True
    assert comp["capabilities"]["figures"]["fig_tree_volcano"]["has_trees"] is True
    assert "CladeHotspots" in [v["mark"] for v in comp["spec"]["views"]]

    # 2. put_artifact refuses invalid living_spec loudly without writing file
    bad_put = put_artifact(
        bdir,
        artifact_id="bad-spec",
        kind="living_spec",
        slot="headless",
        content={"grammar": "gloss-living/v1", "surface": {"type": "manuscript-plate", "legend": "Fake @entity(NOPE)"}, "views": []},
    )
    assert bad_put["ok"] is False
    assert bad_put["error_code"] == "ERR_GRAMMAR_EPISTEMIC_IMBALANCE"
    assert not (bdir.parent / "fig_tree_volcano.gloss.work" / "artifacts" / "files" / "bad-spec.json").exists()

    # 3. put_artifact accepts valid living_spec via MCP tool
    valid_spec = {
        "grammar": "gloss-living/v1",
        "title": "Validated Tree-Volcano Plate",
        "surface": {
            "type": "manuscript-plate",
            "layout": "fig_tree_volcano",
            "legend": "Gene @entity(SPP1) and @entity(TJP1) separate clearly across branches.",
        },
        "selections": {
            "lfc_gate": {
                "trigger": "cutoff_gate",
                "bind": {"figure": "fig_tree_volcano", "table": "raw", "field": "log2fc", "op": "abs_gte"},
                "init": 1.2,
                "scope": "display_subset",
            }
        },
        "views": [
            {"zone": "in_coord", "figure": "fig_tree_volcano", "mark": "CladeHotspots", "projection": "dim_unmatched"},
            {"zone": "in_coord", "figure": "fig_tree_volcano", "mark": "ThresholdRule", "from": "lfc_gate", "projection": "dim_unmatched"},
            {"zone": "context_rail", "figure": "fig_tree_volcano", "table": "raw", "fields": ["log2fc", "padj"], "slot_order": "contrast", "mark": "GroupContrastCard", "when": "has_selection"},
        ],
    }
    r_mcp_cmp = call_mcp_tool("gloss_artifact", {"action": "compose", "target_path": str(bdir)})
    assert r_mcp_cmp["isError"] is False and r_mcp_cmp["structuredContent"]["ok"] is True

    r_mcp_put = call_mcp_tool(
        "gloss_artifact",
        {
            "action": "put",
            "target_path": str(bdir),
            "artifact_id": "plate-spec",
            "kind": "living_spec",
            "slot": "headless",
            "content": json.dumps(valid_spec),
        },
    )
    assert r_mcp_put["isError"] is False
    assert r_mcp_put["structuredContent"]["ok"] is True
    assert r_mcp_put["structuredContent"]["grammar_validation"]["gate_status"] == "PASS"

    # 4. CLI `glt grammar inspect` & `validate`
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(valid_spec), encoding="utf-8")
    assert cli_main(["grammar", "inspect", str(bdir)]) == 0
    assert cli_main(["grammar", "validate", str(bdir), str(spec_file)]) == 0

    # 5. Export `.gloss.html` embeds living_grammar + capabilities and passes GlossBundle SHA-256 round-trip
    out_html = tmp_path / "tree_volcano.gloss.html"
    exp = export_living_unit(bdir, out_html_path=out_html, include_project_crystals=False, compress=True, surface="manuscript-plate")
    assert exp["ok"] is True
    assert exp["default_surface"] == "manuscript-plate"
    assert exp["living_spec_source"] == "artifact"

    reloaded = GlossBundle(out_html)
    aud = audit_bundle(reloaded)
    assert aud["manifest_integrity"]["valid"] is True
    env = reloaded.living_envelope
    assert env is not None
    assert env["capabilities"]["has_trees"] is True
    assert env["living_grammar"]["spec"]["surface"]["type"] == "manuscript-plate"


def test_record_guides_are_display_only_and_private(tmp_path: Path) -> None:
    from gloss_tools.living_unit import build_crystal_envelope

    bdir = _make_rich_bundle(tmp_path)
    guide = {
        "source": "Private notes comparing SPP1 and TJP1",
        "title": "Which value is higher?",
        "objects": [["Genes", ["SPP1", "TJP1"]]],
    }
    spec = {
        "grammar": "gloss-living/v1",
        "surface": {"type": "workbench"},
        "views": [],
        "record_guides": {"h": {**guide, "verdict": "supports"}},
    }
    result = validate_living_spec(bdir, spec)
    assert result["ok"], result["diagnostics"]
    assert result["normalized_spec"]["record_guides"] == {"h": guide}

    invalid = {**guide, "objects": [["Genes", ["absent"]]]}
    bad = validate_living_spec(bdir, {**spec, "record_guides": {"h": invalid}})
    assert not bad["ok"]
    assert "record_guides.h" in str(bad["diagnostics"])

    saved = put_artifact(bdir, artifact_id="read-guide", kind="living_spec", slot="headless", content=spec)
    assert saved["ok"]
    archive = build_crystal_envelope(bdir)
    assert archive["living_grammar"]["spec"]["record_guides"] == {"h": guide}
    isolated = build_crystal_envelope(bdir, include_project_crystals=False)
    assert "record_guides" not in isolated["living_grammar"]["spec"]
    for mode in ("review", "public"):
        for whole_project in (True, False):
            env = build_crystal_envelope(bdir, include_project_crystals=whole_project, share_mode=mode)
            assert "record_guides" not in env["living_grammar"]["spec"]
            assert guide["source"] not in json.dumps(env)
