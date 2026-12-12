"""Tests for T10 (Epistemic Falsification Hygiene & Follow-Up Figure Planner) and T11 (5-Condition Ablation & Pilot Harness)."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT / "evals") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "evals"))

from gloss_tools import (  # noqa: E402
    focus_decode,
    propose_investigation_plan,
    upsert_hypothesis,
)
from gloss_tools.cli import main as cli_main  # noqa: E402
from gloss_mcp.server import call_mcp_tool  # noqa: E402

import benchmark_ablation as ba  # noqa: E402
from fixtures_ground_truth import build_scatter_text_ground_truth  # noqa: E402

SHOWCASE_OUT = REPO_ROOT / "showcase" / "output"
FIG2 = SHOWCASE_OUT / "fig2_store_promo.gloss"
FIG3 = SHOWCASE_OUT / "fig3_ops_heatmap.gloss"


def _make_custom_drug_project_bundle(tmp_path: Path) -> Path:
    """Build a fresh non-coffee-shop synthetic bundle (oncology drug resistance) for T10 generalization tests."""
    bdir, _ = build_scatter_text_ground_truth(tmp_path, fig_name="fig_drug_cohort", version=1)
    # Inject a custom drug-response raw table with 20 treated + 10 vehicle patients;
    # 4 non-responders (P01..P04) have only a WEAK elevation in drug_exposure_uM (z ~ 0.65),
    # a confounder column `hospital_site` with 3/5 = 60% overlap, and no `efflux_pump_score` column.
    rows = [
        "_row_id,store_id,campaign,supply_hub,promo_budget_k,rating_change_pct,drug_exposure_uM,hospital_site",
    ]
    # 4 focus outliers (in Promo / Treated arm): weak drug_exposure_uM (mean ~11.1 vs control mean ~10.0, sd ~1.6 -> z ~ 0.68)
    focus_specs = [
        (1, "S47", "Promo", "Site_A", 42.0, -34.0, 11.2, "Site_A"),
        (2, "S48", "Promo", "Site_A", 41.0, -31.0, 10.9, "Site_A"),
        (3, "S49", "Promo", "Site_A", 40.0, -29.0, 11.4, "Site_A"),
        (4, "S50", "Promo", "Site_B", 39.0, -28.0, 10.7, "Site_B"),
        (5, "S51", "Promo", "Site_B", 38.0, -26.0, 11.0, "Site_B"),
    ]
    for r in focus_specs:
        rows.append(",".join(str(x) for x in r))
    # 15 matched control peers in Promo with drug_exposure_uM around 10.0 (sd ~1.7)
    ctrl_exposures = [8.2, 9.1, 11.5, 10.2, 7.8, 12.1, 9.9, 10.6, 8.9, 11.8, 9.4, 12.4, 8.5, 10.0, 9.6]
    for i, exp_v in enumerate(ctrl_exposures, start=6):
        site = "Site_A" if i % 2 == 0 else "Site_B"
        rows.append(f"{i},S{i:02d},Promo,{site},25.0,15.0,{exp_v},{site}")
    # 10 Regular / Vehicle peers
    for i in range(21, 31):
        rows.append(f"{i},S{i:02d},Regular,Site_C,10.0,1.0,2.0,Site_C")

    (bdir / "tables" / "raw.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return bdir


def test_t10_s47_s50_three_branches_and_weak_evidence_not_refuted(tmp_path: Path) -> None:
    if not (FIG2.is_dir() and FIG3.is_dir()):
        pytest.skip("Coffee-shop showcase bundles not present")

    wdir = tmp_path / "fig2_work"
    outliers = ["S47", "S48", "S49", "S50"]

    # Branch 1: Supply hub confounder -> REFUTES with preserved counterexamples
    h_hub = upsert_hypothesis(
        FIG2,
        hypothesis_id="HYP-HUB-B",
        statement="S47..S50 crash caused by Hub_B cold-chain delay",
        check_spec={
            "check_id": "CHK-HUB-B",
            "method": "batch_confounder_check",
            "table_id": "raw",
            "confounder_column": "supply_hub",
            "suspected_value": "Hub_B",
            "outcome_column": "rating_change_pct",
            "focus_entities": outliers,
        },
        work_dir=wdir,
    )
    assert h_hub["hypothesis"]["reverification_status"] == "refutes"
    chk_hub = h_hub["hypothesis"]["reverification_checks"][0]
    assert chk_hub["refutation_triggered"] is True
    assert len(chk_hub["counterexamples"]) >= 2
    ce_kinds = {c["kind"] for c in chk_hub["counterexamples"]}
    assert "focus_entities_outside_suspected_group" in ce_kinds
    assert "non_outlier_peers_in_suspected_group" in ce_kinds

    # Branch 2: Peak Wait_Mins in fig3 heatmap -> SUPPORTS with quantitative evidence
    h_wait = upsert_hypothesis(
        FIG2,
        hypothesis_id="HYP-WAIT-OVERLOAD",
        statement="Peak-hour wait time overload drives S47..S50 rating drop",
        check_spec={
            "check_id": "CHK-WAIT",
            "target_bundle": str(FIG3),
            "feature_row": "Wait_Mins",
            "focus_entities": outliers,
            "expect_direction": "higher",
            "min_abs_z": 2.0,
        },
        work_dir=wdir,
    )
    assert h_wait["hypothesis"]["reverification_status"] == "supports"
    assert h_wait["hypothesis"]["reverification_checks"][0]["z_diff"] >= 2.0

    # Branch 3: Unmeasured app crash log -> UNMEASURED
    h_app = upsert_hypothesis(
        FIG2,
        hypothesis_id="HYP-APP-CRASH",
        statement="Mini-program crash rate caused S47..S50 complaints",
        check_spec={
            "check_id": "CHK-APP",
            "table_id": "raw",
            "metric_column": "app_crash_rate",
            "focus_entities": outliers,
        },
        work_dir=wdir,
    )
    assert h_app["hypothesis"]["reverification_status"] == "unmeasured"

    # Follow-up investigation plan (read-only by default!)
    plan = propose_investigation_plan(
        FIG2,
        focus_entities=outliers,
        work_dir=wdir,
    )
    assert plan["ok"] is True
    assert plan["written"] is False
    assert not (wdir / "investigation_plan.json").exists()

    # Exact denominator & matched control group under same inclusion criteria (`campaign=Promo`)
    fden = plan["focus_denominator"]
    assert fden["figure_n_rendered"] == 48
    assert fden["stratum_n_rendered"] == 24
    ctrl = plan["matched_control_group"]
    assert ctrl["inclusion_criteria"] == {"campaign": "Promo"}
    assert ctrl["n_focus"] == 4
    assert ctrl["n_control"] == 20
    assert set(ctrl["excluded_from_stratum"]) == {"S25", "S26"}

    # Single discriminating follow-up figure separates Wait_Mins vs unmeasured app_crash_rate
    fu = plan["recommended_followup_figure"]
    assert set(fu["discriminates_between"]) == {"HYP-WAIT-OVERLOAD", "HYP-APP-CRASH"}
    assert "HYP-HUB-B" in fu["already_ruled_out"]
    assert "app_crash_rate" in fu["required_data"]["missing_fields_to_collect"]
    assert len(fu["decision_matrix"]) == 2
    assert all(
        dm.get("outcome_confirming") and dm.get("outcome_refuting") and dm.get("outcome_inconclusive")
        for dm in fu["decision_matrix"]
    )
    assert "glt diff" in fu["reentry_workflow"]


def test_t10_weak_signal_disclosed_as_insufficient_evidence_and_fresh_project_plan(tmp_path: Path, capsys) -> None:
    bdir = _make_custom_drug_project_bundle(tmp_path)
    wdir = tmp_path / "drug_work"
    focus_ents = ["S47", "S48", "S49", "S50", "S51"]

    # 1. Weakened continuous signal (z_diff ~ 0.68 < min_abs_z=2.0, fc ~ 1.1 < 1.5) -> MUST NOT become `refutes`!
    h_weak_num = upsert_hypothesis(
        bdir,
        hypothesis_id="HYP-EXPOSURE",
        statement="Elevated drug exposure explains resistance",
        check_spec={
            "method": "compare_groups",
            "table_id": "raw",
            "metric_column": "drug_exposure_uM",
            "focus_entities": focus_ents,
            "reference_where": {"campaign": "Promo"},
            "expect_direction": "higher",
            "min_abs_z": 2.0,
            "min_fold_change": 1.5,
        },
        work_dir=wdir,
    )
    assert h_weak_num["hypothesis"]["reverification_status"] == "insufficient_evidence"
    assert h_weak_num["gate_status"] == "WARN"
    chk_num = h_weak_num["hypothesis"]["reverification_checks"][0]
    assert chk_num["refutation_triggered"] is False
    assert "insufficient evidence" in chk_num["disclosure"].lower()

    # 2. Weak confounder overlap (3/5 = 0.60, strictly between refute_max_fraction=0.50 and min_support=0.75)
    h_weak_batch = upsert_hypothesis(
        bdir,
        hypothesis_id="HYP-SITE",
        statement="Hospital Site_A explains cluster",
        check_spec={
            "method": "batch_confounder_check",
            "table_id": "raw",
            "confounder_column": "hospital_site",
            "suspected_value": "Site_A",
            "focus_entities": focus_ents,
        },
        work_dir=wdir,
    )
    assert h_weak_batch["hypothesis"]["reverification_status"] == "insufficient_evidence"
    assert h_weak_batch["hypothesis"]["reverification_checks"][0]["refutation_triggered"] is False

    # 3. Explicit pre-agreed refutation criterion (opposite direction OR pre-agreed null bound) DOES trigger `refutes`
    h_refuted_opp = upsert_hypothesis(
        bdir,
        hypothesis_id="HYP-OPPOSITE",
        statement="Expect lower rating change to be higher in focus (contradicted strongly by data)",
        check_spec={
            "method": "compare_groups",
            "table_id": "raw",
            "metric_column": "rating_change_pct",
            "focus_entities": focus_ents,
            "reference_where": {"campaign": "Promo"},
            "expect_direction": "higher",
            "min_abs_z": 1.2,
        },
        work_dir=wdir,
    )
    assert h_refuted_opp["hypothesis"]["reverification_status"] == "refutes"
    assert h_refuted_opp["hypothesis"]["reverification_checks"][0]["refutation_triggered"] is True

    # 4. Unmeasured competing mechanism on the fresh project
    h_unm = upsert_hypothesis(
        bdir,
        hypothesis_id="HYP-EFFLUX",
        statement="Drug efflux pump overexpression drives non-response",
        check_spec={
            "method": "compare_groups",
            "table_id": "raw",
            "metric_column": "efflux_pump_score",
            "focus_entities": focus_ents,
        },
        work_dir=wdir,
    )
    assert h_unm["hypothesis"]["reverification_status"] == "unmeasured"

    # 5. CLI `glt work plan` and MCP `gloss_work_ledger(action="propose_plan")` both work on fresh project
    rc = cli_main(["work", "plan", str(bdir), "--focus-entities", ",".join(focus_ents), "--work-dir", str(wdir)])
    assert rc == 0
    cli_out = json.loads(capsys.readouterr().out)
    assert cli_out["ok"] is True
    assert cli_out["recommended_followup_figure"]["discriminates_between"]
    assert "HYP-OPPOSITE" in cli_out["recommended_followup_figure"]["already_ruled_out"]

    mcp_res = call_mcp_tool(
        "gloss_work_ledger",
        {
            "action": "propose_plan",
            "bundle_path": str(bdir),
            "focus_entities": focus_ents,
            "work_dir": str(wdir),
        },
    )
    assert not mcp_res.get("isError")
    mcp_payload = json.loads(mcp_res["content"][0]["text"])
    assert mcp_payload["ok"] is True
    assert len(mcp_payload["recommended_followup_figure"]["decision_matrix"]) == 2


def test_t11_ablation_packets_isolation_scorer_and_pilot_gates(tmp_path: Path) -> None:
    # 1. Self-test covers end-to-end R-free packet isolation, schedule overlap rejection, scorer & pilot math
    st = ba.run_harness_self_test()
    assert st["ok"] is True, st

    # 2. Verify SVG semantic stripping removes ALL data-gloss-* attributes and gloss metadata cleanly
    raw_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<!-- gloss provenance -->'
        '<metadata><gloss-meta>secret</gloss-meta></metadata>'
        '<g id="L008" data-gloss-layer="GeomPoint">'
        '<circle cx="10" cy="20" r="3" data-gloss-el="E01" data-gloss-row="1" />'
        '</g></svg>'
    )
    stripped = ba.strip_svg_gloss_semantics(raw_svg)
    assert "data-gloss-" not in stripped
    assert "gloss-meta" not in stripped
    assert "<circle" in stripped

    # 3. Verify pilot evaluator enforces exact 1 - tool/manual formula and strict gate ordering
    # Empty pilot -> MISSING_INPUT (never PASS)
    empty_pilot = ba.evaluate_pilot_records([])
    assert empty_pilot["ok"] is False and empty_pilot["status"] == "MISSING_INPUT"

    # Correctness passes, median saving = 35% >= 30% -> PASS
    good_pilot = ba.evaluate_pilot_records(
        [
            {"pair_id": "F1", "manual_time_sec": 1200, "tool_time_sec": 720, "critical_errors_missed": 0, "comments_misattached": 0, "unauthorized_content_leaked": 0, "total_claims": 12, "auto_matched_claims": 10, "unchecked_claims": 2},
            {"pair_id": "F2", "manual_time_sec": 1000, "tool_time_sec": 650, "critical_errors_missed": 0, "comments_misattached": 0, "unauthorized_content_leaked": 0, "total_claims": 8, "auto_matched_claims": 6, "unchecked_claims": 2},
            {"pair_id": "F3", "manual_time_sec": 900, "tool_time_sec": 630, "critical_errors_missed": 0, "comments_misattached": 0, "unauthorized_content_leaked": 0, "total_claims": 10, "auto_matched_claims": 9, "unchecked_claims": 1},
        ]
    )
    assert good_pilot["ok"] is True
    assert good_pilot["median_time_saving"] == pytest.approx(0.35, abs=1e-4)
    assert good_pilot["auto_match_rate"] == pytest.approx(25 / 30, abs=1e-4)

    # Misattached comment fails even with 60% time saving!
    misattach_pilot = ba.evaluate_pilot_records(
        [
            {"pair_id": "F1", "manual_time_sec": 1000, "tool_time_sec": 400, "critical_errors_missed": 0, "comments_misattached": 1, "unauthorized_content_leaked": 0, "total_claims": 10, "auto_matched_claims": 9, "unchecked_claims": 1},
        ]
    )
    assert misattach_pilot["ok"] is False
    assert misattach_pilot["correctness_gate_passed"] is False
    assert misattach_pilot["time_saving_target_met"] is False
