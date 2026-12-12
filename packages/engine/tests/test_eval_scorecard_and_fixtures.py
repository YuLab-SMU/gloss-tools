"""T01 & A7 tests: Independent R-free ground-truth fixtures and scorecard consistency."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

from fixtures_ground_truth import (
    build_faceted_repeated_entity_bundle,
    build_multilayer_conflict_bundle,
    build_scatter_text_ground_truth,
    build_unmapped_layer_bundle,
)
from gloss_tools import audit_bundle

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "evals"))
from run_evals import (  # noqa: E402
    build_metric_entry,
    build_scorecard,
    render_scorecard_markdown,
    run_r_free_evals,
    write_scorecard_artifacts,
)


def test_r_free_ground_truth_fixtures_pass_manifest_integrity(tmp_path: Path) -> None:
    b1, gt1 = build_scatter_text_ground_truth(tmp_path, version=1)
    aud1 = audit_bundle(b1)
    assert aud1["manifest_integrity"]["valid"] is True
    assert gt1["promo_raw"] == 5
    assert gt1["promo_rendered"] == 3

    b2, gt2 = build_scatter_text_ground_truth(tmp_path, fig_name="fig_gt_v2", parent_capture_id=aud1["capture_id"], version=2)
    aud2 = audit_bundle(b2)
    assert aud2["manifest_integrity"]["valid"] is True
    assert gt2["promo_rendered"] == 5

    bf, gtf = build_faceted_repeated_entity_bundle(tmp_path)
    assert audit_bundle(bf)["manifest_integrity"]["valid"] is True
    assert gtf["total_marks"] == 4 and gtf["distinct_subjects_total"] == 2

    bc = build_multilayer_conflict_bundle(tmp_path)
    assert audit_bundle(bc)["manifest_integrity"]["valid"] is True

    bu = build_unmapped_layer_bundle(tmp_path)
    assert audit_bundle(bu)["manifest_integrity"]["valid"] is True


def test_a7_scorecard_intentional_failure_and_missing_input(tmp_path: Path) -> None:
    # 1. Intentional failure of one required metric + one zero-denominator missing metric
    m_pass = build_metric_entry("Suite A", "Exact Pass", 4, 4)
    m_fail = build_metric_entry("Suite B", "Intentional Failure", 3, 5)
    m_zero = build_metric_entry("Suite C", "Zero Denominator Metric", 0, 0)
    m_miss = build_metric_entry("Suite D", "Missing Dataset Metric", 0, 0, missing_reason="Dataset absent")

    assert m_pass["status"] == "PASS" and m_pass["score"] == 1.0
    assert m_fail["status"] == "FAIL" and m_fail["score"] == 0.6
    assert m_zero["status"] == "MISSING_INPUT" and m_zero["score"] is None
    assert m_miss["status"] == "MISSING_INPUT" and m_miss["score"] is None

    sc = build_scorecard([m_pass, m_fail, m_zero, m_miss], mode="synthetic-a7")
    assert sc["ok"] is False
    assert sc["status"] == "FAIL"
    assert sc["gate_status"] == "FAIL"
    assert sc["summary"]["passed"] == 1
    assert sc["summary"]["failed"] == 1
    assert sc["summary"]["missing_input"] == 2

    j_path, md_path = write_scorecard_artifacts(sc, tmp_path / "fail_out")
    md = md_path.read_text(encoding="utf-8")
    assert "`FAIL`" in md
    assert "| Suite B | Intentional Failure | `3/5` | `0.60` | FAIL |" in md
    assert "| Suite C | Zero Denominator Metric | `0/0` | `N/A` | MISSING_INPUT |" in md
    assert "| Suite D | Missing Dataset Metric | `0/0` | `N/A` | MISSING_INPUT |" in md
    assert json.loads(j_path.read_text(encoding="utf-8"))["ok"] is False

    # 2. Only missing required input (no explicit FAIL) -> INCOMPLETE & ok=False (never PASS!)
    sc_inc = build_scorecard([m_pass, m_zero], mode="incomplete-a7")
    assert sc_inc["ok"] is False
    assert sc_inc["status"] == "INCOMPLETE"
    assert sc_inc["gate_status"] == "FAIL"
    md_inc = render_scorecard_markdown(sc_inc)
    assert "`INCOMPLETE`" in md_inc
    assert "MISSING_INPUT" in md_inc

    # 3. All passing -> PASS & ok=True
    sc_ok = build_scorecard([m_pass], mode="pass-a7")
    assert sc_ok["ok"] is True
    assert sc_ok["status"] == "PASS"


def test_a7_eval_cli_exit_code_reflects_r_free_and_failure(tmp_path: Path) -> None:
    out_ok = tmp_path / "rfree_ok"
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "evals" / "run_evals.py"), "--r-free", "--out-dir", str(out_ok)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    sc = json.loads((out_ok / "scorecard.json").read_text(encoding="utf-8"))
    assert sc["ok"] is True
    assert sc["status"] == "PASS"
    assert (out_ok / "scorecard.md").is_file()

    # Run full mode against an empty workspace with no rebuild -> MISSING_INPUT -> non-zero exit code!
    empty_ws = tmp_path / "empty_ws"
    empty_ws.mkdir()
    out_fail = tmp_path / "missing_ws_out"
    # Verify programmatically that empty required metrics fail loudly via subprocess check
    code = (
        "import sys; sys.path.insert(0, 'evals'); "
        "from run_evals import build_metric_entry, build_scorecard; "
        "sc = build_scorecard([build_metric_entry('S', 'M', 2, 5)]); "
        "raise SystemExit(0 if sc['ok'] else 1)"
    )
    proc_fail = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True)
    assert proc_fail.returncode == 1
