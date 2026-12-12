"""T08, D3, D4 tests: Safe view replay (no stale gate inheritance) and version-aware comment migration."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from fixtures_ground_truth import (
    build_faceted_repeated_entity_bundle,
    build_scatter_text_ground_truth,
)
from gloss_tools import (
    add_comment,
    audit_bundle,
    compile_view,
    confirm_comment_migration,
    import_comments,
    list_comments,
    migrate_comments,
    preview_replay_view,
    replay_view,
    resign_bundle_manifest,
    verify_view,
)


def test_d3_view_replay_blocks_stale_gate_auth_and_preserves_prior_view(tmp_path: Path) -> None:
    b1, _ = build_scatter_text_ground_truth(tmp_path, fig_name="fig_v1", version=1)
    cap1 = audit_bundle(b1)["capture_id"]
    b2, _ = build_scatter_text_ground_truth(tmp_path, fig_name="fig_v2", parent_capture_id=cap1, version=2)

    # 1. Editable-only view replays cleanly onto v2 with threshold & residual recorded
    v_edit = compile_view(b1, view_id="cb-safe", profile="colorblind-safe")
    assert v_edit["ok"] is True

    prev_ok = preview_replay_view(v_edit["spec_path"], b2)
    assert prev_ok["ok"] is True
    assert prev_ok["written"] is False
    assert prev_ok["lineage_match"] == "CONFIRMED_CHILD"
    assert prev_ok["blocked_gated_ops"] == []

    rep_ok = replay_view(v_edit["spec_path"], b2, tol_pt=0.05)
    assert rep_ok["ok"] is True and rep_ok["written"] is True
    assert rep_ok["tol_pt"] == 0.05
    assert rep_ok["max_affine_residual_pt"] <= 0.05
    assert rep_ok["verification"]["ok"] is True

    # 2. Gated op authorized on v1 MUST NOT silently inherit onto v2!
    v_gated = compile_view(
        b1,
        view_id="gated-clip",
        operations=[{"op": "clip_axis_domain", "ylim": [-20, 40]}],
        authorize_gates=["axis_domain_clip"],
    )
    assert v_gated["ok"] is True

    # Place a known-good prior output at target location to verify rollback preservation on failure
    v2_view_dir = b2.with_suffix(".gloss.view")
    prior_svg = v2_view_dir / "outputs" / "gated-clip.svg"
    prior_svg.parent.mkdir(parents=True, exist_ok=True)
    prior_svg.write_text("<svg id='PRIOR_VALID_VIEW'/>", encoding="utf-8")

    prev_blk = preview_replay_view(v_gated["spec_path"], b2)
    assert prev_blk["ok"] is False
    assert "axis_domain_clip" in prev_blk["stripped_stale_authorized_gates"]
    assert len(prev_blk["blocked_gated_ops"]) == 1

    rep_blk = replay_view(v_gated["spec_path"], b2)
    assert rep_blk["ok"] is False and rep_blk["written"] is False
    assert rep_blk["error_code"] == "CONTRACT_GATED_UNAUTHORIZED_ON_REPLAY"
    assert "axis_domain_clip" in rep_blk["stripped_stale_authorized_gates"]
    # Prior valid view file MUST remain untouched!
    assert prior_svg.read_text(encoding="utf-8") == "<svg id='PRIOR_VALID_VIEW'/>"

    # 3. Fresh explicit authorization for v2 succeeds cleanly
    rep_auth = replay_view(v_gated["spec_path"], b2, authorize_gates=["axis_domain_clip"])
    assert rep_auth["ok"] is True and rep_auth["written"] is True

    # 4. Data mark nudge & axis tick mutation are rejected by verify_view with max residual recorded
    svg_txt = (b2 / "scene" / "scene.svg").read_text(encoding="utf-8")
    root = ET.fromstring(svg_txt)
    for c in root.iter("{http://www.w3.org/2000/svg}circle"):
        if c.attrib.get("data-gloss-el"):
            c.attrib["cx"] = f"{float(c.attrib['cx']) + 4.0:.2f}"
            break
    tampered_svg = tmp_path / "nudged.svg"
    ET.ElementTree(root).write(tampered_svg, encoding="utf-8")
    ver_bad = verify_view(b2, tampered_svg, tol_pt=0.05)
    assert ver_bad["ok"] is False
    assert ver_bad["max_affine_residual_pt"] > 0.05


def test_d4_comment_migration_all_5_cases_and_idempotency(tmp_path: Path) -> None:
    b1, gt1 = build_scatter_text_ground_truth(tmp_path, fig_name="fig_v1", version=1)
    cap1 = audit_bundle(b1)["capture_id"]
    b2, gt2 = build_scatter_text_ground_truth(tmp_path, fig_name="fig_v2", parent_capture_id=cap1, version=2)

    # Create a v2 copy where S09 is deleted so we can test TARGET_ENTITY_DELETED!
    b2_del = tmp_path / "fig_v2_del.gloss"
    shutil.copytree(b2, b2_del)
    raw_lines = [ln for ln in (b2_del / "tables" / "raw.csv").read_text(encoding="utf-8").splitlines() if ",S09," not in ln]
    (b2_del / "tables" / "raw.csv").write_text("\n".join(raw_lines) + "\n", encoding="utf-8")
    b_lines = [ln for ln in (b2_del / "tables" / "built_layer1.csv").read_text(encoding="utf-8").splitlines() if not ln.startswith("9,")]
    (b2_del / "tables" / "built_layer1.csv").write_text("\n".join(b_lines) + "\n", encoding="utf-8")
    els = [e for e in json.loads((b2_del / "scene" / "elements.json").read_text(encoding="utf-8")) if e.get("built_row_id") != 9]
    (b2_del / "scene" / "elements.json").write_text(json.dumps(els, indent=2), encoding="utf-8")
    resign_bundle_manifest(b2_del)

    # Add 3 comments on v1:
    # C1: Unique semantic entity S01 (survives in v2_del!)
    add_comment(b1, body="核查 S01 评分跃升原因", author="Prof. A", anchor={"kind": "element", "entities": ["S01"], "panel_id": "P1"})
    # C2: Entity S09 (DELETED in v2_del!)
    add_comment(b1, body="确认 S09 是否需要剔除", author="Prof. A", anchor={"kind": "element", "entities": ["S09"], "panel_id": "P1"})
    # C3: Pixel-coordinate-only anchor (no entities!)
    add_comment(b1, body="这里右上角太挤了", author="Prof. B", anchor={"kind": "point", "point_pt": [280.0, 60.0]})

    mig1 = migrate_comments(b1, b2_del)
    assert mig1["ok"] is True
    assert mig1["added_threads"] == 3
    assert mig1["auto_attached_count"] == 1
    assert mig1["pending_confirmation_count"] == 2
    assert mig1["gate_status"] == "WARN"

    # Re-migrating / re-importing the exact same threads MUST be 100% idempotent (0 duplicates!)
    mig2 = migrate_comments(b1, b2_del)
    assert mig2["added_threads"] == 0
    assert mig2["updated_threads"] == 0

    all_c = list_comments(b2_del)["comments"]
    assert len(all_c) == 3
    by_body = {c["messages"][0]["body"]: c for c in all_c}
    assert by_body["核查 S01 评分跃升原因"]["migration_status"] == "ATTACHED"
    assert by_body["核查 S01 评分跃升原因"]["anchor"]["element_ids"]  # uniquely re-bound!
    assert by_body["确认 S09 是否需要剔除"]["migration_status"] == "PENDING_CONFIRMATION"
    assert by_body["确认 S09 是否需要剔除"]["migration_reason"] == "TARGET_ENTITY_DELETED"
    assert by_body["确认 S09 是否需要剔除"]["original_context"]["original_anchor"]["entities"] == ["S09"]
    assert by_body["这里右上角太挤了"]["migration_status"] == "PENDING_CONFIRMATION"
    assert by_body["这里右上角太挤了"]["migration_reason"] == "PIXEL_COORD_ONLY_ANCHOR"

    # Unconfirmed comments are explicitly retrievable via pending filter and can be confirmed!
    pending = list_comments(b2_del, migration_status="pending")
    assert pending["count"] == 2
    s09_cid = by_body["确认 S09 是否需要剔除"]["comment_id"]
    cnf = confirm_comment_migration(b2_del, s09_cid, new_anchor={"kind": "figure", "label": "S09 removed in v2"})
    assert cnf["ok"] is True
    assert cnf["comment"]["migration_status"] == "ATTACHED"
    assert list_comments(b2_del, migration_status="pending")["count"] == 1

    # Case 4: Ambiguous multi-panel entity (S01 appears in P1 AND P2 without panel_id!) -> PENDING_CONFIRMATION
    bf, _ = build_faceted_repeated_entity_bundle(tmp_path, fig_name="fig_facet_v2")
    am_f = json.loads((bf / "asset-map.json").read_text(encoding="utf-8"))
    am_f["parent_capture_id"] = cap1
    (bf / "asset-map.json").write_text(json.dumps(am_f, indent=2), encoding="utf-8")
    resign_bundle_manifest(bf)

    ambig_receipt = {
        "format": "gloss-review-receipt",
        "version": "1.1.0",
        "source_capture_id": cap1,
        "figures": {
            "fig_facet_v2": [
                {
                    "comment_id": "C_AMBIG",
                    "thread_id": "THR-AMBIG-1",
                    "anchor": {"kind": "element", "entities": ["S01"]},  # No panel_id -> ambiguous across P1 & P2!
                    "messages": [{"author": "Reviewer", "body": "Check S01 across visits"}],
                },
                {
                    "comment_id": "C_UNAMBIG",
                    "thread_id": "THR-UNAMBIG-1",
                    "anchor": {"kind": "element", "entities": ["S01"], "panel_id": "P2"},  # Panel disambiguated -> unique!
                    "messages": [{"author": "Reviewer", "body": "Check S01 in P2 specifically"}],
                },
            ]
        },
    }
    imp_amb = import_comments(bf, ambig_receipt)
    assert imp_amb["auto_attached_count"] == 1
    assert imp_amb["pending_confirmation_count"] == 1
    assert imp_amb["pending_confirmation"][0]["reason"] == "AMBIGUOUS_ENTITY_MATCH"
    assert len(imp_amb["pending_confirmation"][0]["original_context"]["candidates"][0]["matches"]) == 2

    # Re-importing ambig_receipt twice creates ZERO duplicates!
    imp_amb2 = import_comments(bf, ambig_receipt)
    assert imp_amb2["added_threads"] == 0 and imp_amb2["updated_threads"] == 0

    # Case 5: Legacy receipt missing source_capture_id -> PENDING_CONFIRMATION (MISSING_SOURCE_VERSION), retrievable!
    legacy_receipt = {
        "format": "gloss-review-receipt",
        "version": "1.0.0",
        "figures": {
            "fig_v2": [
                {
                    "comment_id": "C_OLD_1",
                    "anchor": {"kind": "element", "entities": ["S01"]},
                    "messages": [{"author": "OldReviewer", "body": "Legacy comment without version"}],
                }
            ]
        },
    }
    imp_leg = import_comments(b2, legacy_receipt)
    assert imp_leg["added_threads"] == 1
    assert imp_leg["pending_confirmation_count"] == 1
    assert imp_leg["pending_confirmation"][0]["reason"] == "MISSING_SOURCE_VERSION"
    # Re-import idempotent!
    imp_leg2 = import_comments(b2, legacy_receipt)
    assert imp_leg2["added_threads"] == 0
