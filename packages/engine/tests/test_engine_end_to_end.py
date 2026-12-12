"""End-to-end unit & integration tests for `gloss_tools` across all modules and CLI."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import zipfile

import pytest

from gloss_tools import (
    GlossBundle,
    add_evidence,
    audit_bundle,
    compile_view,
    diff_lineage,
    export_living_unit,
    focus_decode,
    focus_locate,
    inspect_bundle,
    read_workspace,
    record_decision,
    replay_view,
    reverify_hypothesis,
    upsert_hypothesis,
)
from gloss_tools.cli import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="session")
def showcase_env(tmp_path_factory: pytest.TempPathFactory) -> Path:
    prebaked = REPO_ROOT / "showcase" / "output"
    out = tmp_path_factory.mktemp("gloss_showcase_fixture")
    if (prebaked / "fig2_store_promo.gloss" / "asset-map.json").is_file():
        for child in prebaked.iterdir():
            dst = out / child.name
            if child.is_dir():
                shutil.copytree(child, dst)
            else:
                shutil.copy2(child, dst)
        return out

    import sys

    sys.path.insert(0, str(REPO_ROOT / "showcase"))
    from run_showcase import run_showcase

    run_showcase(out)
    return out


def test_bundle_containers_dir_zip_and_living_html(showcase_env: Path, tmp_path: Path) -> None:
    fig2_dir = showcase_env / "fig2_store_promo.gloss"
    b_dir = GlossBundle(fig2_dir)
    assert b_dir.container_kind == "dir"
    assert b_dir.schema_version.startswith("1.3")

    zip_path = tmp_path / "fig2_store_promo.gloss.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in b_dir.list_files():
            zf.writestr(f"fig2_store_promo.gloss/{rel}", b_dir.read_bytes(rel))

    b_zip = GlossBundle(zip_path)
    assert b_zip.container_kind == "zip"
    assert b_zip.capture_id == b_dir.capture_id
    assert audit_bundle(b_zip)["manifest_integrity"]["valid"] is True

    html_path = tmp_path / "fig2_store_promo.gloss.html"
    exp = export_living_unit(b_dir, out_html_path=html_path, project_dir=showcase_env)
    assert exp["written"] is True
    assert exp["checks"]["bundle_integrity"]["status"] == "PASS"
    # showcase fig2.work/claims.json intentionally carries mismatched claims -> diagnostic export surfaces FAIL honestly!
    assert exp["gate_status"] == "FAIL" and exp["ok"] is False and exp["checks"]["claims"]["status"] == "FAIL"
    b_html = GlossBundle(html_path)
    assert b_html.container_kind == "html"
    assert b_html.capture_id == b_dir.capture_id
    assert audit_bundle(b_html)["manifest_integrity"]["valid"] is True

    blocked = export_living_unit(b_dir, out_html_path=fig2_dir / "illegal.html")
    assert blocked["ok"] is False
    assert blocked["error_code"] == "ERR_MUTATE_READONLY_CRYSTAL"


def test_inspect_and_4gate_audit_tamper_detection(showcase_env: Path, tmp_path: Path) -> None:
    fig2 = showcase_env / "fig2_store_promo.gloss"
    ins = inspect_bundle(fig2)
    assert ins["ok"] is True
    assert len(json.dumps(ins)) < 8192
    alert_codes = {a["code"] for a in ins["alerts"]}
    assert "PRE_PLOT_EXCLUSIONS" in alert_codes
    assert "SILENT_LAYER_ROW_DROP" in alert_codes

    tampered = tmp_path / "tampered.gloss"
    shutil.copytree(fig2, tampered)
    (tampered / "sneaky_extra.txt").write_text("tamper", encoding="utf-8")
    aud_t = audit_bundle(tampered)
    assert aud_t["ok"] is False
    assert aud_t["gate_status"] == "FAIL"
    assert any(f["code"] == "ERR_MANIFEST_TAMPERED" for f in aud_t["findings"])


def test_view_compiler_label_leaders_and_replay(showcase_env: Path, tmp_path: Path) -> None:
    fig2 = showcase_env / "fig2_store_promo.gloss"
    fig2_v2 = showcase_env / "fig2_store_promo_v2.gloss"
    vdir = tmp_path / "fig2.gloss.view"

    res = compile_view(
        fig2,
        view_id="custom-callout",
        profile="nature-double",
        operations=[
            {"op": "remap_palette", "palette": "nature-npg"},
            {"op": "translate_label", "label_text": "S47", "dx": 16.0, "dy": -14.0},
            {"op": "dock_legend", "position": "top"},
        ],
        out_dir=vdir,
    )
    assert res["ok"] is True
    assert res["max_affine_residual_pt"] <= 0.01
    svg_text = Path(res["output_svg"]).read_text(encoding="utf-8")
    assert 'data-gloss-leader="true"' in svg_text

    b = GlossBundle(fig2)
    mark_eid = next(
        el["element_id"]
        for el in b.elements
        if el.get("built_row_id") is not None and str(el.get("element_id", "")).startswith("E")
        and any(l["leaf_id"] == el["leaf_id"] and l["semantic_role"] == "data_mark" for l in b.leaves)
    )
    bad = compile_view(fig2, operations=[{"op": "translate_label", "element_id": mark_eid, "dx": 10.0, "dy": 5.0}], out_dir=vdir)
    assert bad["ok"] is False
    assert bad["error_code"] == "CONTRACT_LOCKED_VIOLATION"

    rep = replay_view(res["spec_path"], target_bundle=fig2_v2, out_dir=tmp_path / "v2.gloss.view")
    assert rep["ok"] is True
    lin = diff_lineage(fig2, fig2_v2)
    assert lin["explicit_parent_link"] is True
    subj_diff = next(d for d in lin["entity_diffs"] if d["entity_key"] == "subject::store_id")
    assert subj_diff["added_n"] == 8


def test_focus_probe_2d_heatmap_and_reverse_locate(showcase_env: Path, tmp_path: Path) -> None:
    fig2 = showcase_env / "fig2_store_promo.gloss"
    fig3 = showcase_env / "fig3_ops_heatmap.gloss"

    overlay_svg = tmp_path / "located.svg"
    loc = focus_locate(
        fig2,
        entities=["S47", "S25", "S52"],
        note="Inspect S47",
        svg_out=overlay_svg,
    )
    assert loc["ok"] is True
    assert any(a["entity"] == "S47" for a in loc["located_anchors"])
    assert loc["unrendered_entities"]["S25"] == "dropped_in_layer_na_or_oob"
    assert loc["unrendered_entities"]["S52"] == "excluded_in_pre_plot_data_funnel"
    assert overlay_svg.is_file()

    b3 = GlossBundle(fig3)
    cell_el = next(el for el in b3.elements if el.get("built_row_id") == 1 and el.get("built_col_id") == 47)
    probe_cell = focus_decode(fig3, element_ids=[cell_el["element_id"]])
    assert probe_cell["ok"] is True
    assert "metric_name" in probe_cell["entities"]
    assert "store_id" in probe_cell["entities"]


def test_epistemic_hygiene_gates(showcase_env: Path, tmp_path: Path) -> None:
    fig2 = showcase_env / "fig2_store_promo.gloss"
    wdir = tmp_path / "epistemic.work"

    e_bad1 = add_evidence(
        fig2, domain="local_field", title="Rumor", claim_summary="Maybe swapped", source_uri="", anchors={"entity_ids": ["S47"]}, work_dir=wdir
    )
    assert e_bad1["ok"] is False
    assert e_bad1["error_code"] == "ERR_MISSING_SOURCE_URI"

    e_bad2 = add_evidence(
        fig2, domain="public_world", title="Report", claim_summary="General review", source_uri="https://example.org/r", anchors={}, work_dir=wdir
    )
    assert e_bad2["ok"] is False
    assert e_bad2["error_code"] == "ERR_UNANCHORED_EVIDENCE"

    h_pend = upsert_hypothesis(fig2, statement="Unchecked speculation", hypothesis_id="HYP-UNCHECKED", work_dir=wdir)
    assert h_pend["hypothesis"]["reverification_status"] == "pending_check"
    d_bad = record_decision(
        fig2, target_id="HYP-UNCHECKED", disposition="accepted", rationale="Looks plausible", work_dir=wdir
    )
    assert d_bad["ok"] is False
    assert d_bad["error_code"] == "ERR_UNVERIFIED_HYPOTHESIS"

    rev = reverify_hypothesis(
        fig2,
        hypothesis_id="HYP-UNCHECKED",
        check_spec={"table_id": "raw", "metric_column": "promo_budget_k", "focus_entities": ["S47", "S48", "S49", "S50"], "expect_direction": "higher"},
        work_dir=wdir,
    )
    assert rev["hypothesis"]["reverification_status"] == "supports"
    d_ok = record_decision(fig2, target_id="HYP-UNCHECKED", disposition="accepted", rationale="Verified high budget", work_dir=wdir)
    assert d_ok["ok"] is True

    ws = read_workspace(fig2, work_dir=wdir)
    assert len(ws["decisions"]) == 1

    e_sim = add_evidence(
        fig2,
        domain="in_silico_model",
        category="cellgemma_simulation",
        title="CellGemma virtual perturbation",
        claim_summary="Predicted reversal of suppressed pathway.",
        source_uri="https://aistudio.google.com/apps/bundled/cellgemma-studio",
        anchors={"entity_ids": ["S47"]},
        metadata={"model_id": "google/cellgemma-e4b", "compute_backend": "colab-mcp"},
        work_dir=wdir,
    )
    assert e_sim["ok"] is True
    assert e_sim["evidence"]["domain"] == "in_silico_model"
    assert e_sim["evidence"]["metadata"]["model_id"] == "google/cellgemma-e4b"


def test_cli_exit_codes_and_project_commands(showcase_env: Path, tmp_path: Path) -> None:
    fig1 = showcase_env / "fig1_delivery_qc.gloss"
    fig2 = showcase_env / "fig2_store_promo.gloss"

    assert cli_main(["inspect", str(fig2)]) == 0
    assert cli_main(["--fail-on-warn", "inspect", str(fig2)]) == 2

    bad_claims = json.dumps([{"id": "c1", "table": "raw", "op": "n_rendered", "expected": 999}])
    assert cli_main(["audit", str(fig2), "--claims", bad_claims]) == 1

    vout = tmp_path / "cli.view"
    assert cli_main(["view", "compile", str(fig1), "--profile", "science-col", "--out-dir", str(vout)]) == 0
    assert cli_main(["view", "verify", str(fig1), str(vout / "outputs" / "science-col.svg")]) == 0
    assert cli_main(["project", "lookup", str(showcase_env), "--entities", "S47,S48"]) == 0

    assert audit_bundle(fig2)["manifest_integrity"]["valid"] is True
