"""T04, T05, A5, A6 tests: Single-figure isolation, canary-marked sharing boundaries, review/archive/public modes, and unpack verification."""

from __future__ import annotations

import base64
import gzip
import json
from pathlib import Path
import shutil

import pytest

from fixtures_ground_truth import build_scatter_text_ground_truth
from gloss_tools import (
    GlossBundle,
    add_comment,
    add_evidence,
    audit_bundle,
    build_project_index,
    export_living_unit,
    preview_share_package,
    put_artifact,
    submit_agent_inbox,
    verify_exported_living_unit,
)
from gloss_tools.living_unit import _unpack_living_html

REPO_ROOT = Path(__file__).resolve().parents[3]


def _setup_canary_project(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    """Create a 2-figure project with distinct canary strings in every sensitive surface (A5)."""
    canaries = {
        "sibling_title": "CANARY_SIBLING_TITLE_9911",
        "source_code": "CANARY_SOURCE_SCRIPT_8822",
        "private_evidence": "CANARY_PRIVATE_EVIDENCE_7733",
        "approved_evidence": "CANARY_APPROVED_EVIDENCE_7734",
        "exec_widget": "CANARY_EXECUTABLE_WIDGET_6644",
        "private_comment": "CANARY_PRIVATE_COMMENT_5555",
        "approved_comment": "CANARY_APPROVED_COMMENT_5556",
        "unmapped_col_val": "CANARY_UNMAPPED_SECRET_COL_4466",
        "agent_inbox": "CANARY_AGENT_INBOX_3377",
        "sibling_lazy": "CANARY_SIBLING_LAZY_CHUNK_2288",
    }

    b1, _ = build_scatter_text_ground_truth(
        tmp_path,
        fig_name="fig1_primary",
        version=1,
        source_code=f"# {canaries['source_code']}\nplot(1:10)\n",
        extra_title="Primary Cohort Scatter",
    )
    b2, _ = build_scatter_text_ground_truth(
        tmp_path,
        fig_name="fig2_sibling",
        version=2,
        source_code="# sibling code\n",
        extra_title=canaries["sibling_title"],
    )

    # Inject an unmapped secret column into fig1 raw.csv and re-sign manifest
    raw_p = b1 / "tables" / "raw.csv"
    raw_lines = raw_p.read_text(encoding="utf-8").splitlines()
    new_lines = [raw_lines[0] + ",secret_notes"] + [
        f"{ln},{canaries['unmapped_col_val']}_{i}" for i, ln in enumerate(raw_lines[1:], 1)
    ]
    raw_p.write_text("\n".join(new_lines) + "\n", encoding="utf-8")

    # Inject a >360KB table into sibling so sibling generates a lazy gzip chunk
    big_sib = b2 / "tables" / "extra_big.csv"
    big_rows = ["_row_id,note"] + [f"{i},{canaries['sibling_lazy']}_{i:05d}_" + ("X" * 30) for i in range(1, 6500)]
    big_sib.write_text("\n".join(big_rows) + "\n", encoding="utf-8")

    # Re-sign both manifests cleanly
    from gloss_tools import resign_bundle_manifest

    resign_bundle_manifest(b1)
    resign_bundle_manifest(b2)

    # Populate private & approved workspace artifacts on fig1
    ev_priv = add_evidence(
        b1,
        domain="local_field",
        title="Internal memo",
        claim_summary=canaries["private_evidence"],
        source_uri="local://private-eln",
        anchors={"entity_ids": ["S01"]},
    )
    ev_appr = add_evidence(
        b1,
        domain="public_world",
        title="Published benchmark",
        claim_summary=canaries["approved_evidence"],
        source_uri="https://doi.org/10.1000/approved",
        anchors={"entity_ids": ["S01"]},
    )
    cm_priv = add_comment(b1, body=canaries["private_comment"], author="PI", anchor={"entities": ["S01"]})
    cm_appr = add_comment(b1, body=canaries["approved_comment"], author="Reviewer", anchor={"entities": ["S02"]})
    put_artifact(
        b1,
        artifact_id="secret-widget",
        kind="widget",
        title="Private Widget",
        content=f"<script>console.log('{canaries['exec_widget']}')</script>",
    )
    submit_agent_inbox(b1, prompt=canaries["agent_inbox"], entities=["S01"])

    build_project_index(tmp_path)
    canaries["_ev_priv_id"] = ev_priv["evidence"]["evidence_id"]
    canaries["_ev_appr_id"] = ev_appr["evidence"]["evidence_id"]
    canaries["_cm_priv_id"] = cm_priv["comment"]["comment_id"]
    canaries["_cm_appr_id"] = cm_appr["comment"]["comment_id"]
    return b1, b2, canaries


def _all_unpacked_text(html_path: Path) -> str:
    env, lazy_map, raw_html = _unpack_living_html(html_path)
    parts = [raw_html, json.dumps(env, ensure_ascii=False)]
    for raw_b in lazy_map.values():
        parts.append(raw_b.decode("utf-8", errors="replace"))
    return "\n".join(parts)


@pytest.mark.parametrize("compress", [False, True])
def test_a5_single_figure_and_review_and_public_canary_boundaries(tmp_path: Path, compress: bool) -> None:
    b1, _b2, can = _setup_canary_project(tmp_path)

    # 1. Single-figure archive: ZERO sibling leaks (title, index, graph, lazy chunk), primary manifest intact!
    out_single = tmp_path / f"single_arch_{compress}.gloss.html"
    prev_s = preview_share_package(b1, project_dir=tmp_path, include_project_crystals=False, share_mode="archive")
    assert prev_s["written"] is False and prev_s["preview_only"] is True
    assert prev_s["share_preview"]["included_figures"] == ["fig1_primary"]
    assert prev_s["share_preview"]["project_slice_figures"] == []
    assert prev_s["share_preview"]["semantic_graph_figures"] == []

    rec_s = export_living_unit(
        b1,
        out_html_path=out_single,
        project_dir=tmp_path,
        include_project_crystals=False,
        share_mode="archive",
        compress=compress,
    )
    assert rec_s["ok"] is True and rec_s["written"] is True and rec_s["unpack_verified"] is True
    blob_s = _all_unpacked_text(out_single)
    assert can["sibling_title"] not in blob_s
    assert can["sibling_lazy"] not in blob_s
    assert "fig2_sibling" not in blob_s
    assert audit_bundle(out_single)["manifest_integrity"]["valid"] is True

    # 2. External Review mode (allowlist-from-empty): ONLY approved evidence & comment & plot-mapped columns survive!
    out_rev = tmp_path / f"review_{compress}.gloss.html"
    rec_r = export_living_unit(
        b1,
        out_html_path=out_rev,
        project_dir=tmp_path,
        include_project_crystals=False,
        share_mode="review",
        allowed_evidence_ids=[can["_ev_appr_id"]],
        allowed_comment_ids=[can["_cm_appr_id"]],
        compress=compress,
    )
    assert rec_r["ok"] is True and rec_r["written"] is True and rec_r["derived_package"] is True
    blob_r = _all_unpacked_text(out_rev)
    for forbidden in (
        can["sibling_title"],
        can["sibling_lazy"],
        can["source_code"],
        can["private_evidence"],
        can["exec_widget"],
        can["private_comment"],
        can["unmapped_col_val"],
        can["agent_inbox"],
        "secret_notes",
    ):
        assert forbidden not in blob_r, f"Canary leaked into review pack: {forbidden}"
    # Approved items MUST be present!
    assert can["approved_evidence"] in blob_r
    assert can["approved_comment"] in blob_r

    # Derived review package CANNOT be re-audited as an intact full .gloss/ bundle!
    aud_rev = audit_bundle(out_rev)
    assert aud_rev["ok"] is False and aud_rev["error_code"] == "ERR_DERIVED_PACKAGE_NOT_FULL_BUNDLE"
    # Derived review package CANNOT be upgraded back to archive!
    re_up = export_living_unit(out_rev, out_html_path=tmp_path / "illegal_upgrade.gloss.html", share_mode="archive")
    assert re_up["ok"] is False and re_up["written"] is False and re_up["error_code"] == "ERR_CANNOT_UPGRADE_DERIVED_TO_ARCHIVE"

    # 3. Public mode: blocked without allow_public=True; zero raw data/canaries when confirmed!
    blocked_pub = export_living_unit(b1, out_html_path=tmp_path / "pub_blocked.gloss.html", share_mode="public", include_project_crystals=False)
    assert blocked_pub["ok"] is False and blocked_pub["written"] is False and blocked_pub["error_code"] == "ERR_PUBLIC_SHARE_NOT_CONFIRMED"

    out_pub = tmp_path / f"public_{compress}.gloss.html"
    rec_p = export_living_unit(
        b1,
        out_html_path=out_pub,
        project_dir=tmp_path,
        include_project_crystals=False,
        share_mode="public",
        allow_public=True,
        public_summary_values={"promo_rendered_n": 3, "regular_rendered_n": 4},
        compress=compress,
    )
    assert rec_p["ok"] is True and rec_p["written"] is True and rec_p["derived_package"] is True
    blob_p = _all_unpacked_text(out_pub)
    for k, v in can.items():
        if not k.startswith("_"):
            assert v not in blob_p, f"Canary {k} leaked into public pack!"
    assert "promo_rendered_n" in blob_p


def test_a6_complete_archive_byte_hash_verification_and_incompleteness_blocking(tmp_path: Path) -> None:
    b1, b2, _can = _setup_canary_project(tmp_path)

    # 1. Full archive with both figures intact -> passes byte-hash verification on EVERY embedded crystal!
    out_arch = tmp_path / "complete_archive.gloss.html"
    rec = export_living_unit(
        b1,
        out_html_path=out_arch,
        project_dir=tmp_path,
        include_project_crystals=True,
        share_mode="archive",
        max_project_figures=10,
    )
    assert rec["ok"] is True and rec["written"] is True and rec["unpack_verified"] is True
    ver = verify_exported_living_unit(out_arch, share_mode="archive", verify_archive_hashes=True)
    assert ver["ok"] is True
    assert set(ver["actual_manifest"]["included_figures"]) == {"fig1_primary", "fig2_sibling"}

    # 2. Exceeding max_project_figures MUST fail archive mode (refuse to label omitted copy as complete archive!)
    out_trunc = tmp_path / "trunc_archive.gloss.html"
    rec_trunc = export_living_unit(
        b1,
        out_html_path=out_trunc,
        project_dir=tmp_path,
        include_project_crystals=True,
        share_mode="archive",
        max_project_figures=1,
    )
    assert rec_trunc["ok"] is False and rec_trunc["written"] is False
    assert rec_trunc["error_code"] == "ERR_ARCHIVE_INCOMPLETE"
    assert not out_trunc.exists()

    # 3. Missing sibling bundle referenced in .gloss-project.json MUST fail archive mode!
    shutil.rmtree(b2)
    out_miss = tmp_path / "missing_sib_archive.gloss.html"
    rec_miss = export_living_unit(
        b1,
        out_html_path=out_miss,
        project_dir=tmp_path,
        include_project_crystals=True,
        share_mode="archive",
    )
    assert rec_miss["ok"] is False and rec_miss["written"] is False
    assert rec_miss["error_code"] == "ERR_ARCHIVE_INCOMPLETE"


def test_baseline_fig2_single_figure_export_zero_siblings(tmp_path: Path) -> None:
    """Verify baseline defect #4 on real showcase fig2_store_promo.gloss: single-figure carries 0 sibling index/graph."""
    src = REPO_ROOT / "showcase" / "output"
    fig2 = src / "fig2_store_promo.gloss"
    if not (fig2 / "manifest.json").is_file():
        pytest.skip("showcase/output bundles not built locally")

    out = tmp_path / "fig2_single.gloss.html"
    rec = export_living_unit(
        fig2,
        out_html_path=out,
        project_dir=src,
        claims=[{"op": "n_rendered", "table": "raw", "expected": 50, "tol": 0}],
        work_dir=tmp_path / "w",
        include_project_crystals=False,
    )
    # Claim fails -> receipt is FAIL, diagnostic file written, AND single-figure has 0 sibling index/graph!
    assert rec["gate_status"] == "FAIL" and rec["ok"] is False and rec["written"] is True
    env = GlossBundle(out).living_envelope
    assert env is not None
    assert env["audit_summary"]["gate_status"] == "FAIL"
    assert list(env["project_crystals"].keys()) == ["fig2_store_promo"]
    assert len(env["project_slice"]["figures"]) == 0
    assert env["semantic_graph"] is None
