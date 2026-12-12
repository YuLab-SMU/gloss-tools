"""T06, T07, D1, D2 tests: Figure Diff alignment, manuscript anchoring, revision checklist, zero-write & determinism."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import pytest

from fixtures_ground_truth import build_scatter_text_ground_truth
from gloss_mcp import call_mcp_tool
from gloss_tools import audit_bundle, diff_figures, resign_bundle_manifest
from gloss_tools.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[3]


def _tree_digest(path: Path) -> str:
    h = hashlib.sha256()
    if path.is_file():
        h.update(path.read_bytes())
        return h.hexdigest()
    for fp in sorted(path.rglob("*")):
        if fp.is_file():
            h.update(fp.relative_to(path).as_posix().encode("utf-8"))
            h.update(fp.read_bytes())
    return h.hexdigest()


def test_d1_entity_alignment_reordering_value_change_replacement_palette_homonym_dup_keys_and_parent(tmp_path: Path) -> None:
    b1, _ = build_scatter_text_ground_truth(tmp_path, fig_name="v1", version=1)
    cap1 = audit_bundle(b1)["capture_id"]

    # 1. Row-order-only change -> ZERO substantive data changes, ZERO value changes!
    b_reord = tmp_path / "v_reord.gloss"
    shutil.copytree(b1, b_reord)
    raw_lines = (b_reord / "tables" / "raw.csv").read_text(encoding="utf-8").splitlines()
    hdr, body = raw_lines[0], raw_lines[1:]
    (b_reord / "tables" / "raw.csv").write_text("\n".join([hdr, *reversed(body)]) + "\n", encoding="utf-8")
    am_r = json.loads((b_reord / "asset-map.json").read_text(encoding="utf-8"))
    am_r["parent_capture_id"] = cap1
    am_r["capture_id"] = "sha256:reordered"
    (b_reord / "asset-map.json").write_text(json.dumps(am_r, indent=2), encoding="utf-8")
    resign_bundle_manifest(b_reord)

    d_reord = diff_figures(b1, b_reord)
    assert d_reord["ok"] is True
    assert d_reord["lineage_status"] == "CONFIRMED_CHILD"
    assert d_reord["auto_migration_allowed"] is True
    assert d_reord["has_substantive_data_change"] is False
    assert d_reord["value_changes"] == []

    # 2. Color-only change -> recorded under visual_only_changes, NOT substantive data change!
    b_color = tmp_path / "v_color.gloss"
    shutil.copytree(b1, b_color)
    am_c = json.loads((b_color / "asset-map.json").read_text(encoding="utf-8"))
    am_c["parent_capture_id"] = cap1
    am_c["capture_id"] = "sha256:recolored"
    am_c["ir"]["scales"][0]["mapping"] = {"Promo": "#D95F02", "Regular": "#1B9E77"}
    (b_color / "asset-map.json").write_text(json.dumps(am_c, indent=2), encoding="utf-8")
    resign_bundle_manifest(b_color)

    d_col = diff_figures(b1, b_color)
    assert d_col["has_substantive_data_change"] is False
    assert any(v["kind"] == "scale_palette_remap" for v in d_col["layer_diffs"]["visual_only_changes"])

    # 3. Same-entity value change + member additions + drop resolution (v1 -> v2)
    b2, _ = build_scatter_text_ground_truth(tmp_path, fig_name="v2", parent_capture_id=cap1, version=2)
    d_v2 = diff_figures(b1, b2)
    assert d_v2["has_substantive_data_change"] is True
    assert any(vc["entity_id"] == "S01" and vc["column"] == "rating_pct" and vc["old_value"] == 12.0 and vc["new_value"] == 16.0 for vc in d_v2["value_changes"])
    subj = next(e for e in d_v2["entity_alignment"] if e["namespace"] == "subject::store_id")
    assert set(subj["added_entities"]) == {"S10", "S11"}
    drop0 = d_v2["layer_diffs"]["drop_changes"][0]
    assert "S04" in drop0["persisting_dropped_entities"]
    assert "S05" in drop0["resolved_dropped_entities"]

    # 4. Equal-N replacement (remove S09, add S99) & funnel coverage verification!
    b_rep = tmp_path / "v_replace.gloss"
    shutil.copytree(b1, b_rep)
    raw_txt = (b_rep / "tables" / "raw.csv").read_text(encoding="utf-8").replace(",S09,", ",S99,")
    (b_rep / "tables" / "raw.csv").write_text(raw_txt, encoding="utf-8")
    am_rep = json.loads((b_rep / "asset-map.json").read_text(encoding="utf-8"))
    am_rep["capture_id"] = "sha256:replaced"
    am_rep["parent_capture_id"] = "sha256:wrong_parent"  # Parent ID mismatch!
    am_rep["ir"]["data_funnel"] = {"n_upstream": 10, "n_plot_input": 9, "n_upstream_excluded": 1, "excluded_entities_sample": ["S_OTHER"]}
    # Add duplicate semantic key layer AND homonym namespace entity
    am_rep["ir"]["layers"].append(dict(am_rep["ir"]["layers"][0], layer_id=99))
    am_rep["entities"].append(
        {"entity_role": "batch", "name": "store_id", "bindings": [{"table_id": "raw", "axis": "row", "column": "store_id", "unique": False}], "n_distinct": 9}
    )
    (b_rep / "asset-map.json").write_text(json.dumps(am_rep, indent=2), encoding="utf-8")
    resign_bundle_manifest(b_rep)

    d_rep = diff_figures(b1, b_rep)
    assert d_rep["lineage_status"] == "PARENT_MISMATCH"
    assert d_rep["auto_migration_allowed"] is False
    subj_rep = next(e for e in d_rep["entity_alignment"] if e["namespace"] == "subject::store_id")
    assert subj_rep["equal_n_replacement"] is True
    assert subj_rep["added_entities"] == ["S99"]
    assert subj_rep["removed_entities"] == ["S09"]
    # Funnel mentioned S_OTHER, NOT S09 -> S09 flagged as undisclosed!
    assert subj_rep["undisclosed_removed_entities"] == ["S09"]
    assert subj_rep["funnel_coverage_verified"] is False
    # Duplicate semantic key explicitly surfaced (not overwritten!)
    assert d_rep["layer_diffs"]["duplicate_semantic_keys"]
    # Homonym entities flagged across subject::store_id vs batch::store_id
    assert any(h["entity_value"] == "S01" for h in d_rep["homonym_warnings"])


def test_d2_manuscript_anchoring_revision_checklist_zero_write_and_determinism(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    b1, gt1 = build_scatter_text_ground_truth(tmp_path, fig_name="fig_old", version=1)
    cap1 = audit_bundle(b1)["capture_id"]
    b2, gt2 = build_scatter_text_ground_truth(tmp_path, fig_name="fig_new", parent_capture_id=cap1, version=2)

    ms_path = tmp_path / "paper.md"
    ms_path.write_text(
        "\n".join(
            [
                "# Abstract",
                "图中共显示 7 家门店。",
                "",
                "# Results",
                "## 图 2",
                "图中共显示 7 家门店。",
                "促销组显示 3 家。",
                "旧图展示全部 9 家门店。",
                "对照组显示 4 家，且平均评分为 12.50%。",
                "等待时间导致评分下降。",
                "补充实验共纳入 120 例患者用于验证。",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    claims = [
        # 1. Held in old (7), invalidated in new (10) -> MUST_UPDATE + MULTIPLE_MATCHES (Abstract & 图 2!)
        {
            "id": "c_total_rendered",
            "statement": "图中共显示 7 家门店。",
            "table": "raw",
            "layer_key": gt1["scatter_layer_key"],
            "op": "n_rendered",
            "expected": 7,
            "tol": 0,
        },
        # 2. Held in old (3), invalidated in new (5, with S04 still OOB!) -> MUST_UPDATE
        {
            "id": "c_promo_rendered",
            "statement": "促销组显示 3 家。",
            "anchor": {"file": "paper.md", "section": "图 2"},
            "table": "raw",
            "layer_key": gt1["scatter_layer_key"],
            "where": {"campaign": "Promo"},
            "op": "n_rendered",
            "expected": 3,
            "tol": 0,
        },
        # 3. Already mismatched in old (claimed 9 rendered, old only had 7!) -> PREEXISTING_ISSUE
        {
            "id": "c_preexisting",
            "statement": "旧图展示全部 9 家门店。",
            "anchor": {"file": "paper.md", "section": "图 2"},
            "table": "raw",
            "layer_key": gt1["scatter_layer_key"],
            "op": "n_rendered",
            "expected": 9,
            "tol": 0,
        },
        # 4. Causal statement -> NEEDS_REVIEW (never proven from figure!)
        {
            "id": "c_causal",
            "statement": "等待时间导致评分下降。",
            "anchor": {"file": "paper.md", "section": "图 2"},
            "kind": "causal",
        },
        # 5. Rounding drift claim -> NEEDS_REVIEW
        {
            "id": "c_rounding",
            "statement": "对照组显示 4 家，且平均评分为 12.50%。",
            "anchor": {"file": "paper.md", "section": "图 2"},
            "table": "raw",
            "where": {"campaign": "Regular"},
            "op": "mean",
            "column": "rating_pct",
            "expected": 12.52,
            "tol": 0.01,
            "rounding_tol": 0.05,
        },
        # 6. Still holds in both versions (errorbar = se) -> STILL_HOLDS
        {
            "id": "c_errorbar",
            "statement": "误差棒表示 SE。",
            "op": "errorbar_kind",
            "layer_key": gt1["errorbar_se_layer_key"],
            "expected": "se",
        },
        # 7. Missing metric column -> NEEDS_REVIEW (UNVERIFIABLE_FROM_BUNDLE)
        {
            "id": "c_missing",
            "statement": "中位转化率为 3.2。",
            "table": "raw",
            "op": "median",
            "column": "missing_metric",
            "expected": 3.2,
        },
        # 8. Text fingerprint mismatch (manuscript sentence edited since binding!) -> NEEDS_REVIEW
        {
            "id": "c_edited_anchor",
            "statement": "促销组显示 3 家。",
            "anchor": {"file": "paper.md", "section": "图 2", "text_sha256": "sha256:stale_fingerprint"},
            "table": "raw",
            "where": {"campaign": "Promo"},
            "op": "n_rendered",
            "expected": 3,
            "tol": 0,
        },
    ]

    # Record before-digests to verify STRICT ZERO-WRITE invariance (D1-D5)!
    dig_old_before = _tree_digest(b1)
    dig_new_before = _tree_digest(b2)
    dig_ms_before = _tree_digest(ms_path)

    res1 = diff_figures(b1, b2, claims=claims, manuscript=ms_path, save=False)
    res2 = diff_figures(b1, b2, claims=claims, manuscript=ms_path, save=False)

    assert _tree_digest(b1) == dig_old_before
    assert _tree_digest(b2) == dig_new_before
    assert _tree_digest(ms_path) == dig_ms_before
    assert not b2.with_suffix(".gloss.work").exists()
    assert res1["written"] is False

    # Deterministic repeatability (ignoring generated_at)
    r1_clean = {k: v for k, v in res1.items() if k != "generated_at"}
    r2_clean = {k: v for k, v in res2.items() if k != "generated_at"}
    assert r1_clean == r2_clean

    by_id = {x["claim_id"]: x for x in res1["revision_items"]}
    assert by_id["c_total_rendered"]["action"] == "MUST_UPDATE"
    assert by_id["c_total_rendered"]["anchor"]["status"] == "MULTIPLE_MATCHES"
    assert len(by_id["c_total_rendered"]["anchor"]["locations"]) == 2
    assert by_id["c_promo_rendered"]["action"] == "MUST_UPDATE"
    assert by_id["c_promo_rendered"]["evidence_diff"]["old_observed"] == 3
    assert by_id["c_promo_rendered"]["evidence_diff"]["new_observed"] == 5
    assert "S04" in by_id["c_promo_rendered"]["evidence_diff"]["new_excluded_sample_ids"]
    assert by_id["c_preexisting"]["action"] == "PREEXISTING_ISSUE"
    assert by_id["c_causal"]["action"] == "NEEDS_REVIEW"
    assert by_id["c_causal"]["reason_code"] == "CAUSAL_CLAIM_NOT_DECIDABLE_FROM_FIGURE"
    assert by_id["c_rounding"]["action"] == "NEEDS_REVIEW"
    assert by_id["c_rounding"]["reason_code"] == "ROUNDING_DRIFT"
    assert by_id["c_errorbar"]["action"] == "STILL_HOLDS"
    assert by_id["c_missing"]["action"] == "NEEDS_REVIEW"
    assert by_id["c_edited_anchor"]["action"] == "NEEDS_REVIEW"
    assert by_id["c_edited_anchor"]["anchor"]["status"] == "TEXT_CHANGED"

    # Coverage gaps MUST list the unbound quantitative sentence ("120 例患者")!
    unbound = res1["coverage_gaps"]["unbound_manuscript_sentences"]
    assert any("120" in s["text"] for s in unbound)
    assert res1["coverage_gaps"]["full_manuscript_verified"] is False

    # Unit switch test -> NEEDS_REVIEW (forbids direct replacement!)
    b_unit = tmp_path / "fig_unit.gloss"
    shutil.copytree(b2, b_unit)
    am_u = json.loads((b_unit / "asset-map.json").read_text(encoding="utf-8"))
    am_u["ir"]["scales"][1]["units"] = "ratio"  # changed from pct -> ratio!
    (b_unit / "asset-map.json").write_text(json.dumps(am_u, indent=2), encoding="utf-8")
    resign_bundle_manifest(b_unit)
    res_unit = diff_figures(
        b1,
        b_unit,
        claims=[{"id": "c_mean", "statement": "Promo mean", "table": "raw", "where": {"campaign": "Regular"}, "op": "mean", "column": "rating_pct", "expected": 12.5, "tol": 0.1}],
    )
    assert res_unit["revision_items"][0]["action"] == "NEEDS_REVIEW"
    assert res_unit["revision_items"][0]["reason_code"] == "UNIT_OR_SCOPE_INCOMPARABLE"

    # No manuscript -> must NOT claim manuscript verified!
    res_noms = diff_figures(b1, b2, claims=claims[:1])
    assert res_noms["manuscript_checked"] is False
    assert res_noms["coverage_gaps"]["full_manuscript_verified"] is False

    # CLI `glt diff` + MCP `gloss_diff` + optional `--save`
    claims_p = tmp_path / "claims.json"
    claims_p.write_text(json.dumps({"claims": claims[:4]}, ensure_ascii=False), encoding="utf-8")
    rc = cli_main(["diff", str(b1), str(b2), "--claims", str(claims_p), "--manuscript", str(ms_path)])
    out_cli = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out_cli["written"] is False
    assert len(out_cli["revision_items"]) == 4

    mcp_res = call_mcp_tool("gloss_diff", {"old_bundle": str(b1), "new_bundle": str(b2), "claims": claims[:4], "manuscript": str(ms_path)})
    assert mcp_res["isError"] is False
    assert mcp_res["structuredContent"]["written"] is False
    assert mcp_res["structuredContent"]["summary_counts"]["MUST_UPDATE"] == 2

    # Save revision into new .gloss.work/revisions/
    saved = diff_figures(b1, b2, claims=claims[:2], manuscript=ms_path, save=True)
    assert saved["written"] is True
    assert Path(saved["saved_path"]).is_file()
    assert Path(saved["saved_path"]).parent.name == "revisions"


def test_flagship_coffee_shop_4_claim_revision_report(tmp_path: Path) -> None:
    """Reproduce the exact 4-sentence flagship scenario from docs/upgrade-plan.md §1 on real fig2 -> fig2_v2."""
    src = REPO_ROOT / "showcase" / "output"
    old = src / "fig2_store_promo.gloss"
    new = src / "fig2_store_promo_v2.gloss"
    if not ((old / "manifest.json").is_file() and (new / "manifest.json").is_file()):
        pytest.skip("showcase/output bundles not built locally")

    ms = tmp_path / "coffee_paper.md"
    ms.write_text(
        "# 图 2\n图中共显示 48 家门店。\n促销组显示 24 家。\n旧图展示全部 50 家门店。\n等待时间导致评分下降。\n",
        encoding="utf-8",
    )
    lkey = "GeomPoint::StatIdentity::colour=campaign,x=promo_budget_k,y=rating_change_pct"
    claims = [
        {"id": "f1", "statement": "图中共显示 48 家门店。", "anchor": {"file": "coffee_paper.md", "section": "图 2"}, "table": "raw", "layer_key": lkey, "op": "n_rendered", "expected": 48, "tol": 0},
        {"id": "f2", "statement": "促销组显示 24 家。", "anchor": {"file": "coffee_paper.md", "section": "图 2"}, "table": "raw", "layer_key": lkey, "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 24, "tol": 0},
        {"id": "f3", "statement": "旧图展示全部 50 家门店。", "anchor": {"file": "coffee_paper.md", "section": "图 2"}, "table": "raw", "layer_key": lkey, "op": "n_rendered", "expected": 50, "tol": 0},
        {"id": "f4", "statement": "等待时间导致评分下降。", "anchor": {"file": "coffee_paper.md", "section": "图 2"}, "kind": "causal"},
    ]
    res = diff_figures(old, new, claims=claims, manuscript=ms, save=False)
    by_id = {x["claim_id"]: x for x in res["revision_items"]}
    assert by_id["f1"]["action"] == "MUST_UPDATE" and by_id["f1"]["evidence_diff"]["old_observed"] == 48 and by_id["f1"]["evidence_diff"]["new_observed"] == 56
    assert by_id["f2"]["action"] == "MUST_UPDATE" and by_id["f2"]["evidence_diff"]["old_observed"] == 24 and by_id["f2"]["evidence_diff"]["new_observed"] == 28
    assert {"S25", "S26"}.issubset(set(by_id["f2"]["evidence_diff"]["new_excluded_sample_ids"]))
    assert by_id["f3"]["action"] == "PREEXISTING_ISSUE" and by_id["f3"]["evidence_diff"]["old_observed"] == 48
    assert by_id["f4"]["action"] == "NEEDS_REVIEW" and by_id["f4"]["reason_code"] == "CAUSAL_CLAIM_NOT_DECIDABLE_FROM_FIGURE"


def test_saved_revision_packs_into_archive_not_public(tmp_path: Path) -> None:
    """Saved `.gloss.work/revisions/*.json` loads in read_workspace & archive living HTML, never in public/review."""
    from gloss_tools import export_living_unit, load_bundle, read_workspace
    from gloss_tools.living_unit import _unpack_living_html

    b1, _ = build_scatter_text_ground_truth(tmp_path, fig_name="rev_v1", version=1)
    b2, _ = build_scatter_text_ground_truth(tmp_path, fig_name="rev_v2", version=2, parent_capture_id=load_bundle(b1).capture_id)
    ms = tmp_path / "ms.md"
    ms.write_text("# Fig 1\nTotal rendered is 8.\n", encoding="utf-8")
    claims = [
        {"id": "c1", "statement": "Total rendered is 8.", "anchor": {"file": "ms.md", "section": "Fig 1"}, "table": "raw", "op": "n_rendered", "expected": 8, "tol": 0},
    ]
    saved = diff_figures(b1, b2, claims=claims, manuscript=ms, save=True)
    assert saved["written"] is True

    ws = read_workspace(b2)
    assert len(ws["revisions"]) == 1
    assert ws["revisions"][0]["revision_id"] == saved["revision_id"]

    arch_html = tmp_path / "arch.gloss.html"
    export_living_unit(b2, out_html_path=arch_html, share_mode="archive", include_project_crystals=True)
    env_a, _, _ = _unpack_living_html(arch_html)
    assert len(env_a["workspace"]["revisions"]) == 1

    pub_html = tmp_path / "pub.gloss.html"
    export_living_unit(b2, out_html_path=pub_html, share_mode="public", allow_public=True, include_project_crystals=False)
    env_p, _, _ = _unpack_living_html(pub_html)
    assert env_p["workspace"]["revisions"] == []
