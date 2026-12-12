"""T03, A4, A8 tests: Unified structured receipts, multi-surface error propagation, and generic audit convergence."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest

from fixtures_ground_truth import build_scatter_text_ground_truth
from gloss_mcp import call_mcp_tool
from gloss_tools import (
    GlossBundle,
    audit_bundle,
    compile_feedback_packet,
    evaluate_convergence,
    export_living_unit,
)
from gloss_tools.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_a4_unified_receipts_across_python_cli_mcp_and_html(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    b1, gt = build_scatter_text_ground_truth(tmp_path, version=1)

    # 1. No claims -> claims check is NOT_RUN (never PASS!), data_completeness is WARN (OOB+NA drop)
    aud_no_claims = audit_bundle(b1)
    assert aud_no_claims["written"] is False
    assert aud_no_claims["checks"]["claims"]["status"] == "NOT_RUN"
    assert "未检查图注" in aud_no_claims["checks"]["claims"]["summary"]
    assert aud_no_claims["gate_status"] == "WARN"
    assert aud_no_claims["ok"] is True

    # CLI on WARN-only: exit 0 normally, exit 2 with --fail-on-warn
    rc_warn = cli_main(["audit", str(b1)])
    capsys.readouterr()
    assert rc_warn == 0
    rc_warn_strict = cli_main(["--fail-on-warn", "audit", str(b1)])
    capsys.readouterr()
    assert rc_warn_strict == 2

    # 2. Intentional wrong sample size -> FAIL across Python, CLI (exit 1), MCP (isError=True), and HTML envelope!
    bad_claims = [{"id": "bad_n", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 99, "tol": 0}]
    claims_file = tmp_path / "bad_claims.json"
    claims_file.write_text(json.dumps(bad_claims), encoding="utf-8")

    # Python audit
    aud_fail = audit_bundle(b1, claims=bad_claims)
    assert aud_fail["ok"] is False and aud_fail["gate_status"] == "FAIL"
    assert aud_fail["checks"]["claims"]["status"] == "FAIL"

    # CLI audit
    rc_cli_aud = cli_main(["audit", str(b1), "--claims", str(claims_file)])
    out_cli_aud = json.loads(capsys.readouterr().out)
    assert rc_cli_aud == 1
    assert out_cli_aud["gate_status"] == "FAIL"

    # MCP audit
    mcp_aud = call_mcp_tool("gloss_audit", {"bundle_path": str(b1), "claims": bad_claims})
    assert mcp_aud["isError"] is True
    assert mcp_aud["structuredContent"]["gate_status"] == "FAIL"
    assert mcp_aud["structuredContent"]["checks"]["claims"]["status"] == "FAIL"

    # Export diagnostic HTML with bad claims: written=True, gate_status=FAIL, HTML internal audit & receipt BOTH FAIL!
    diag_html = tmp_path / "diag_bad_claims.gloss.html"
    rec = export_living_unit(b1, out_html_path=diag_html, claims=bad_claims, include_project_crystals=False)
    assert rec["written"] is True
    assert rec["ok"] is False
    assert rec["gate_status"] == "FAIL"
    assert rec["diagnostic_only"] is True
    assert rec["checks"]["claims"]["status"] == "FAIL"
    assert diag_html.is_file()

    env = GlossBundle(diag_html).living_envelope
    assert env is not None
    assert env["audit_summary"]["gate_status"] == "FAIL"
    assert env["audit_summary"]["ok"] is False
    assert env["delivery_receipt"]["gate_status"] == "FAIL"

    # CLI export-living with bad claims returns exit code 1 while writing diagnostic HTML
    diag_html2 = tmp_path / "diag_cli.gloss.html"
    rc_exp = cli_main(["export-living", str(b1), "--out-html", str(diag_html2), "--claims", str(claims_file), "--single-figure"])
    out_exp = json.loads(capsys.readouterr().out)
    assert rc_exp == 1
    assert out_exp["written"] is True and out_exp["gate_status"] == "FAIL"

    # MCP gloss_open_canvas with bad claims sets isError=True while returning structured checks
    diag_html3 = tmp_path / "diag_mcp.gloss.html"
    mcp_exp = call_mcp_tool(
        "gloss_open_canvas",
        {"bundle_path": str(b1), "out_html_path": str(diag_html3), "claims": bad_claims, "single_figure": True},
    )
    assert mcp_exp["isError"] is True
    assert mcp_exp["structuredContent"]["gate_status"] == "FAIL"
    assert mcp_exp["structuredContent"]["written"] is True

    # 3. Tampered bundle or distorted view BLOCKS export and preserves previous valid file untouched!
    good_html = tmp_path / "protected.gloss.html"
    good_html.write_text("PREVIOUS_VALID_EXPORT", encoding="utf-8")

    tampered = tmp_path / "tampered.gloss"
    shutil.copytree(b1, tampered)
    (tampered / "sneaky.txt").write_text("tampered!", encoding="utf-8")

    blocked_rec = export_living_unit(tampered, out_html_path=good_html, include_project_crystals=False)
    assert blocked_rec["ok"] is False
    assert blocked_rec["gate_status"] == "FAIL"
    assert blocked_rec["written"] is False
    assert blocked_rec["blocked"] is True
    assert blocked_rec["error_code"] == "ERR_MANIFEST_TAMPERED"
    assert good_html.read_text(encoding="utf-8") == "PREVIOUS_VALID_EXPORT"

    # Distorted derived view receipt also blocks export and preserves previous file!
    bad_vdir = tmp_path / "bad.view"
    (bad_vdir / "outputs").mkdir(parents=True)
    (bad_vdir / "receipts").mkdir(parents=True)
    (bad_vdir / "outputs" / "distorted.svg").write_text("<svg/>", encoding="utf-8")
    (bad_vdir / "receipts" / "distorted.receipt.json").write_text(
        json.dumps({"ok": False, "gate_status": "FAIL", "violations": [{"kind": "geometry_drift"}]}),
        encoding="utf-8",
    )
    blocked_view = export_living_unit(b1, out_html_path=good_html, view_dir=bad_vdir, claims=[], include_project_crystals=False)
    assert blocked_view["ok"] is False and blocked_view["written"] is False
    assert blocked_view["error_code"] == "ERR_VIEW_FIDELITY_FAILED"
    assert good_html.read_text(encoding="utf-8") == "PREVIOUS_VALID_EXPORT"


def test_a8_generic_audit_feedback_and_cross_version_convergence_without_plugins(tmp_path: Path) -> None:
    # Version 1 has S04 (OOB) + S05 (NA); Version 2 fixes S05 (NA resolved!) while S04 (OOB) STILL persists!
    b1, _ = build_scatter_text_ground_truth(tmp_path, fig_name="fig_v1", version=1)
    cap1 = audit_bundle(b1)["capture_id"]
    b2, _ = build_scatter_text_ground_truth(tmp_path, fig_name="fig_v2", parent_capture_id=cap1, version=2)

    fb1 = compile_feedback_packet(b1, save=False)
    assert fb1["activated_plugins"] == []  # NO domain plugins active!
    assert fb1["gate_status"] == "WARN"
    assert fb1["overall_loop_action"] == "RECOMPUTE_REQUIRED"
    assert fb1["written"] is False
    assert any(f["code"] == "SILENT_OOB_DROP" and "S04" in f["affected_entities"] for f in fb1["findings"])

    conv = evaluate_convergence(b1, b2, save=False)
    assert conv["convergence_status"] != "CONVERGED"
    assert "SILENT_OOB_DROP" in conv["remaining_codes"]
    gdiff = conv["generic_audit_diff"]
    assert "S04" in gdiff["unresolved_entities"]
    # S05 was resolved between v1 and v2!
    assert any(x["entity"] == "S05" for x in gdiff["resolved_issues"])
    assert any(x["entity"] == "S04" for x in gdiff["remaining_issues"])
    assert conv["gate_status"] == "WARN"


def test_baseline_fig2_feedback_and_convergence_fixed() -> None:
    """Verify baseline feedback & convergence defect on real showcase fig2_store_promo -> v2."""
    src = REPO_ROOT / "showcase" / "output"
    old = src / "fig2_store_promo.gloss"
    new = src / "fig2_store_promo_v2.gloss"
    if not ((old / "manifest.json").is_file() and (new / "manifest.json").is_file()):
        pytest.skip("showcase/output bundles not built locally")

    fb = compile_feedback_packet(old, save=False)
    assert fb["gate_status"] == "WARN"
    assert fb["overall_loop_action"] == "RECOMPUTE_REQUIRED"
    assert fb["n_generic_findings"] >= 1

    conv = evaluate_convergence(old, new, save=False)
    assert conv["convergence_status"] != "CONVERGED"
    assert conv["gate_status"] == "WARN"
    assert "SILENT_OOB_DROP" in conv["remaining_codes"]
    assert {"S25", "S26"}.issubset(set(conv["generic_audit_diff"]["unresolved_entities"]))
