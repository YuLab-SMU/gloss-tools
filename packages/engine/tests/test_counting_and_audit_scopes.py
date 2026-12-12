"""T02, A1, A2, A3 tests: Unified counting scope, grouped n_rendered, multi-layer conflicts, errorbars, and provenance."""

from __future__ import annotations

from pathlib import Path
import pytest

from fixtures_ground_truth import (
    build_faceted_repeated_entity_bundle,
    build_multilayer_conflict_bundle,
    build_scatter_text_ground_truth,
    build_unmapped_layer_bundle,
)
from gloss_tools import audit_bundle, focus_decode, resolve_count_scope

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_a1_grouped_n_rendered_empty_group_real_zero_and_missing_column(tmp_path: Path) -> None:
    b1, gt = build_scatter_text_ground_truth(tmp_path, version=1)

    claims = [
        # Full table vs full rendered
        {"id": "tot_raw", "table": "raw", "op": "nrow", "expected": gt["total_raw"], "tol": 0},
        {"id": "tot_ren_ok", "table": "raw", "op": "n_rendered", "expected": gt["total_rendered"], "tol": 0},
        {"id": "tot_ren_bad", "table": "raw", "op": "n_rendered", "expected": gt["total_raw"], "tol": 0},
        # Grouped Promo: raw=5, rendered=3 (S04 OOB + S05 NA excluded!)
        {"id": "promo_raw", "table": "raw", "where": {"campaign": "Promo"}, "op": "nrow", "expected": gt["promo_raw"], "tol": 0},
        {"id": "promo_ren_ok", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": gt["promo_rendered"], "tol": 0},
        {"id": "promo_ren_bad", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": gt["promo_raw"], "tol": 0},
        # Grouped Regular: raw=4, rendered=4
        {"id": "reg_ren_ok", "table": "raw", "where": {"campaign": "Regular"}, "op": "n_rendered", "expected": gt["regular_rendered"], "tol": 0},
        # Legitimate empty group -> observed=0 (VERIFIED!)
        {"id": "empty_grp", "table": "raw", "where": {"campaign": "VIP_NONE"}, "op": "n_rendered", "expected": 0, "tol": 0},
        # Real zero numeric value -> 0.0 (not treated as missing/None!)
        {"id": "real_zero", "table": "raw", "where": {"store_id": "S02"}, "op": "min", "column": "rating_pct", "expected": 0.0, "tol": 0},
        # Nonexistent filter column -> UNVERIFIABLE_FROM_BUNDLE (never silent 0!)
        {"id": "bad_col_where", "table": "raw", "where": {"no_such_col": "X"}, "op": "n_rendered", "expected": 0, "tol": 0},
    ]

    aud = audit_bundle(b1, claims=claims)
    by_id = {r["id"]: r for r in aud["claim_results"]}

    assert by_id["tot_raw"]["status"] == "VERIFIED" and by_id["tot_raw"]["observed"] == 9
    assert by_id["tot_ren_ok"]["status"] == "VERIFIED" and by_id["tot_ren_ok"]["observed"] == 7
    assert by_id["tot_ren_bad"]["status"] == "MISMATCH" and by_id["tot_ren_bad"]["observed"] == 7

    assert by_id["promo_raw"]["status"] == "VERIFIED" and by_id["promo_raw"]["observed"] == 5
    assert by_id["promo_ren_ok"]["status"] == "VERIFIED" and by_id["promo_ren_ok"]["observed"] == 3
    assert by_id["promo_ren_bad"]["status"] == "MISMATCH" and by_id["promo_ren_bad"]["observed"] == 3
    # Returned matched_row_ids & sample_ids MUST exclude dropped rows (4=S04, 5=S05)
    assert by_id["promo_ren_ok"]["matched_row_ids"] == gt["promo_rendered_row_ids"]
    assert set(by_id["promo_ren_ok"]["sample_ids"]) == set(gt["promo_rendered_entities"])
    assert set(by_id["promo_ren_ok"]["excluded_sample_ids"]) == {"S04", "S05"}
    # Full provenance fields present
    assert by_id["promo_ren_ok"]["capture_id"] == aud["capture_id"]
    assert by_id["promo_ren_ok"]["layer_key"] == gt["scatter_layer_key"]
    assert by_id["promo_ren_ok"]["unit"] == "rendered_marks"
    assert by_id["promo_ren_ok"]["evidence_paths"]

    assert by_id["reg_ren_ok"]["status"] == "VERIFIED" and by_id["reg_ren_ok"]["observed"] == 4
    assert by_id["empty_grp"]["status"] == "VERIFIED" and by_id["empty_grp"]["observed"] == 0
    assert by_id["real_zero"]["status"] == "VERIFIED" and by_id["real_zero"]["observed"] == 0.0
    assert by_id["bad_col_where"]["status"] == "UNVERIFIABLE_FROM_BUNDLE"
    assert by_id["bad_col_where"]["error_code"] == "MISSING_FILTER_COLUMN"


def test_a2_multilayer_text_facets_summary_and_unmapped_degradation(tmp_path: Path) -> None:
    # 1. Text layer sharing raw table must NOT inflate scatter count, and can be queried explicitly via layer_key
    b1, gt = build_scatter_text_ground_truth(tmp_path, version=1)
    aud_txt = audit_bundle(
        b1,
        claims=[
            {"id": "txt_total", "table": "raw", "layer_key": gt["text_layer_key"], "op": "n_rendered", "expected": 2, "tol": 0},
            {"id": "txt_promo", "table": "raw", "layer_key": gt["text_layer_key"], "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 1, "tol": 0},
            # Stat-aggregated summary layer: stat marks vs contributing observations!
            {"id": "err_marks", "table": "raw", "layer_key": gt["errorbar_se_layer_key"], "op": "n_rendered", "expected": 2, "tol": 0},
            {"id": "err_obs_promo", "table": "raw", "layer_key": gt["errorbar_se_layer_key"], "where": {"campaign": "Promo"}, "op": "n_observations", "expected": 3, "tol": 0},
        ],
    )
    by_id = {r["id"]: r for r in aud_txt["claim_results"]}
    assert by_id["txt_total"]["status"] == "VERIFIED" and by_id["txt_total"]["observed"] == 2
    assert by_id["txt_promo"]["status"] == "VERIFIED" and by_id["txt_promo"]["observed"] == 1
    assert by_id["err_marks"]["status"] == "VERIFIED" and by_id["err_marks"]["unit"] == "stat_marks"
    assert by_id["err_obs_promo"]["status"] == "VERIFIED" and by_id["err_obs_promo"]["unit"] == "summary_observations"

    # 2. Faceted repeated entities: distinguish rendered_marks (4) vs distinct_entities (2) vs panel-scoped (2)
    bf, gtf = build_faceted_repeated_entity_bundle(tmp_path)
    aud_f = audit_bundle(
        bf,
        claims=[
            {"id": "marks_all", "table": "raw", "op": "n_rendered", "expected": gtf["total_marks"], "tol": 0},
            {"id": "marks_p1", "table": "raw", "panel_id": "P1", "op": "n_rendered", "expected": gtf["panel_p1_marks"], "tol": 0},
            {"id": "distinct_all", "table": "raw", "scope": "rendered", "op": "distinct_entities", "expected": gtf["distinct_subjects_total"], "tol": 0},
            # Missing explicit entity column must NOT fall back to row count
            {"id": "distinct_bad_col", "table": "raw", "op": "distinct", "column": "missing_id", "expected": 2, "tol": 0},
        ],
    )
    f_by_id = {r["id"]: r for r in aud_f["claim_results"]}
    assert f_by_id["marks_all"]["status"] == "VERIFIED" and f_by_id["marks_all"]["n_distinct_entities"] == 2
    assert f_by_id["marks_p1"]["status"] == "VERIFIED" and f_by_id["marks_p1"]["panel_id"] == "P1"
    assert f_by_id["distinct_all"]["status"] == "VERIFIED" and f_by_id["distinct_all"]["unit"] == "distinct_entities"
    assert f_by_id["distinct_bad_col"]["status"] == "UNVERIFIABLE_FROM_BUNDLE"

    # 3. Conflicting data_mark layers on same table without layer_key -> UNVERIFIABLE_FROM_BUNDLE with candidates
    bc = build_multilayer_conflict_bundle(tmp_path)
    aud_c = audit_bundle(
        bc,
        claims=[
            {"id": "ambig", "table": "raw", "where": {"grp": "A"}, "op": "n_rendered", "expected": 2, "tol": 0},
            {"id": "explicit_l1", "table": "raw", "layer_key": "GeomPoint::StatIdentity::layer=filtered", "where": {"grp": "A"}, "op": "n_rendered", "expected": 2, "tol": 0},
            {"id": "explicit_l2", "table": "raw", "layer_key": "GeomPoint::StatIdentity::layer=full", "where": {"grp": "A"}, "op": "n_rendered", "expected": 3, "tol": 0},
        ],
    )
    c_by_id = {r["id"]: r for r in aud_c["claim_results"]}
    assert c_by_id["ambig"]["status"] == "UNVERIFIABLE_FROM_BUNDLE"
    assert c_by_id["ambig"]["error_code"] == "AMBIGUOUS_MULTILAYER_COUNT"
    assert len(c_by_id["ambig"]["candidate_layers"]) == 2
    assert c_by_id["explicit_l1"]["status"] == "VERIFIED"
    assert c_by_id["explicit_l2"]["status"] == "VERIFIED"

    # 4. Unmapped / degraded rasterized layer with drops -> subgroup n_rendered MUST be UNVERIFIABLE_FROM_BUNDLE!
    bu = build_unmapped_layer_bundle(tmp_path)
    aud_u = audit_bundle(
        bu,
        claims=[
            {"id": "unmapped_grp", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 1, "tol": 0},
            {"id": "unmapped_global", "table": "raw", "op": "n_rendered", "expected": 2, "tol": 0},
        ],
    )
    u_by_id = {r["id"]: r for r in aud_u["claim_results"]}
    assert u_by_id["unmapped_grp"]["status"] == "UNVERIFIABLE_FROM_BUNDLE"
    assert u_by_id["unmapped_grp"]["error_code"] == "MISSING_RENDERED_ROW_MAPPING"
    # Global aggregate n_built from row_accounting is still provably 2
    assert u_by_id["unmapped_global"]["status"] == "VERIFIED" and u_by_id["unmapped_global"]["observed"] == 2


def test_a3_errorbar_disambiguation_and_focus_denominator(tmp_path: Path) -> None:
    bc = build_multilayer_conflict_bundle(tmp_path)
    aud = audit_bundle(
        bc,
        claims=[
            {"id": "eb_ambig", "op": "errorbar_kind", "expected": "se"},
            {"id": "eb_l1", "op": "errorbar_kind", "layer_key": "GeomPoint::StatIdentity::layer=filtered", "expected": "se"},
            {"id": "eb_l2", "op": "errorbar_kind", "layer_key": "GeomPoint::StatIdentity::layer=full", "expected": "sd"},
        ],
    )
    by_id = {r["id"]: r for r in aud["claim_results"]}
    assert by_id["eb_ambig"]["status"] == "UNVERIFIABLE_FROM_BUNDLE"
    assert by_id["eb_ambig"]["error_code"] == "AMBIGUOUS_ERRORBAR_LAYERS"
    assert by_id["eb_l1"]["status"] == "VERIFIED"
    assert by_id["eb_l2"]["status"] == "VERIFIED"

    # Focus decode records unified denominator_summary
    b1, gt = build_scatter_text_ground_truth(tmp_path, version=1)
    probe = focus_decode(b1, element_ids=["E0001"])
    assert probe["ok"] is True
    assert probe["denominator_summary"]
    d0 = probe["denominator_summary"][0]
    assert d0["rendered_denominator"] == gt["total_rendered"]
    assert d0["raw_denominator"] == gt["total_raw"]
    assert d0["selected_count"] == 1


def test_baseline_fig2_promo_counts_fixed() -> None:
    """Verify the two real coffee-shop baseline cases from docs/upgrade-acceptance.md §2."""
    src = REPO_ROOT / "showcase" / "output"
    f1 = src / "fig2_store_promo.gloss"
    f2 = src / "fig2_store_promo_v2.gloss"
    if not ((f1 / "manifest.json").is_file() and (f2 / "manifest.json").is_file()):
        pytest.skip("showcase/output bundles not built locally")

    r1_ok = audit_bundle(f1, claims=[{"id": "p1", "op": "n_rendered", "table": "raw", "where": {"campaign": "Promo"}, "expected": 24, "tol": 0}])["claim_results"][0]
    r1_bad = audit_bundle(f1, claims=[{"id": "p1_bad", "op": "n_rendered", "table": "raw", "where": {"campaign": "Promo"}, "expected": 26, "tol": 0}])["claim_results"][0]
    assert r1_ok["observed"] == 24 and r1_ok["status"] == "VERIFIED"
    assert r1_bad["observed"] == 24 and r1_bad["status"] == "MISMATCH"
    assert set(r1_ok["excluded_sample_ids"]) == {"S25", "S26"}
    assert 25 not in r1_ok["matched_row_ids"] and 26 not in r1_ok["matched_row_ids"]

    r2_ok = audit_bundle(f2, claims=[{"id": "p2", "op": "n_rendered", "table": "raw", "where": {"campaign": "Promo"}, "expected": 28, "tol": 0}])["claim_results"][0]
    r2_bad = audit_bundle(f2, claims=[{"id": "p2_bad", "op": "n_rendered", "table": "raw", "where": {"campaign": "Promo"}, "expected": 30, "tol": 0}])["claim_results"][0]
    assert r2_ok["observed"] == 28 and r2_ok["status"] == "VERIFIED"
    assert r2_bad["observed"] == 28 and r2_bad["status"] == "MISMATCH"
    assert set(r2_ok["excluded_sample_ids"]) == {"S25", "S26"}
