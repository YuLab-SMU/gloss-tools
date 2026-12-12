"""Unit tests for Phase 2 Points-of-View Semantic View Compiler operators & Fidelity Gate conservation."""

from __future__ import annotations

from pathlib import Path
import sys
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))

from gloss_tools import (
    THEME_PROFILES,
    audit_perceptual,
    compile_view,
    replay_view,
    verify_view,
)


def test_pov_minimal_and_grayscale_dual_channel_on_showcase_fig2(tmp_path: Path):
    fig2 = REPO_ROOT / "showcase" / "output" / "fig2_store_promo.gloss"
    fig2_v2 = REPO_ROOT / "showcase" / "output" / "fig2_store_promo_v2.gloss"
    assert "pov-minimal" in THEME_PROFILES

    # 1. Compile pov-minimal profile -> must pass Fidelity Gate with ~0 affine drift
    res_pov = compile_view(fig2, view_id="pov-clean", profile="pov-minimal", out_dir=tmp_path / "views")
    assert res_pov["ok"] is True, res_pov
    assert res_pov["max_affine_residual_pt"] < 0.001

    svg_text = Path(res_pov["output_svg"]).read_text(encoding="utf-8")
    assert "data-gloss-direct-labels" in svg_text
    assert "tabular-nums" in svg_text

    # Before/After perceptual check confirms direct labels eliminated distant legend friction
    before = audit_perceptual(fig2)
    after = audit_perceptual(fig2, derived_svg_path=res_pov["output_svg"])
    assert before["metrics"].get("has_direct_labels") is False
    assert after["metrics"].get("has_direct_labels") is True
    assert after["score"] >= before["score"]
    assert all(f["code"] != "PERCEPTUAL_CHROME_AND_LEGEND_FRICTION" for f in after["findings"])

    # 2. Replay pov-minimal onto updated fig2_v2 -> zero distortion!
    if fig2_v2.is_dir():
        rep = replay_view(res_pov["spec_path"], target_bundle=fig2_v2, out_dir=tmp_path / "views_v2")
        assert rep["ok"] is True, rep
        assert rep["max_affine_residual_pt"] < 0.001

    # 3. Compile grayscale-print with dual-channel hollow rings + dasharray -> zero distortion & legend sync!
    res_gray = compile_view(fig2, view_id="gray-dual", profile="grayscale-print", out_dir=tmp_path / "views")
    assert res_gray["ok"] is True, res_gray
    assert res_gray["max_affine_residual_pt"] < 0.001
    dual_log = next(op for op in res_gray["applied_operations"] if op.get("op") == "encode_dual_channel")
    assert dual_log["n_hollow_marks"] > 0
    assert dual_log["n_guide_swatches_synced"] > 0
    ver_gray = verify_view(fig2, res_gray["output_svg"])
    assert ver_gray["ok"] is True

    # Confirm hollow marks drop scatter_opaque_fraction to 0.0 in perceptual check
    after_gray = audit_perceptual(fig2, derived_svg_path=res_gray["output_svg"])
    assert after_gray["metrics"].get("scatter_opaque_fraction") == 0.0


def test_desaturated_spotlight_preserves_color_tokens_and_fidelity_gate(tmp_path: Path):
    fig2 = REPO_ROOT / "showcase" / "output" / "fig2_store_promo.gloss"

    # Spotlight specific outlier entities with desaturated background filter
    res_ent = compile_view(
        fig2,
        view_id="spot-desat",
        operations=[
            {"op": "spotlight_entities", "entities": ["S47", "S48", "S49", "S50"], "background_mode": "desaturate"},
            {"op": "avoid_label_collisions", "mode": "rail"},
        ],
        out_dir=tmp_path / "views",
    )
    assert res_ent["ok"] is True, res_ent
    assert res_ent["max_affine_residual_pt"] < 0.001
    svg_txt = Path(res_ent["output_svg"]).read_text(encoding="utf-8")
    assert 'id="gloss-pov-desat"' in svg_txt
    assert 'url(#gloss-pov-desat)' in svg_txt

    # Spotlight an entire discrete group ("Promo") while desaturating "Regular"
    res_grp = compile_view(
        fig2,
        view_id="spot-group",
        operations=[
            {"op": "spotlight_groups", "groups": ["Promo"], "background_mode": "desaturate"},
        ],
        out_dir=tmp_path / "views",
    )
    assert res_grp["ok"] is True, res_grp
    grp_log = next(op for op in res_grp["applied_operations"] if op.get("op") == "spotlight_groups")
    assert grp_log["matched_marks"] > 0
    assert res_grp["max_affine_residual_pt"] < 0.001


def test_style_chrome_l_axes_minor_grid_and_italic_typography(tmp_path: Path):
    fig2 = REPO_ROOT / "showcase" / "output" / "fig2_store_promo.gloss"
    res = compile_view(
        fig2,
        view_id="chrome-typo",
        operations=[
            {
                "op": "style_chrome",
                "panel_bg_fill": "#FFFFFF",
                "frame_mode": "l_axes",
                "minor_grid": "hide",
                "axis_color": "#334155",
                "axis_stroke_width": 0.65,
                "grid_opacity": 0.18,
            },
            {
                "op": "set_typography",
                "font_family": "Helvetica, Arial, sans-serif",
                "tabular_nums": True,
                "italicize_terms": ["Promo"],
            },
        ],
        out_dir=tmp_path / "views",
    )
    assert res["ok"] is True, res
    assert res["max_affine_residual_pt"] < 0.001

    root = ET.fromstring(Path(res["output_svg"]).read_text(encoding="utf-8"))
    ns = "{http://www.w3.org/2000/svg}"
    has_italic_promo = any(
        ("".join(t.itertext()).strip() == "Promo") and ("font-style: italic" in t.attrib.get("style", ""))
        for t in root.iter(f"{ns}text")
    )
    assert has_italic_promo

    # Verify independent Fidelity Gate pass on the compiled SVG
    ver = verify_view(fig2, res["output_svg"])
    assert ver["ok"] is True
    assert ver["max_affine_residual_pt"] < 0.001


def test_phase3_living_grammar_pov_primitives_and_living_unit_embedding(tmp_path: Path):
    from gloss_tools import (
        auto_compose_living_spec,
        detect_figure_capabilities,
        export_living_unit,
        validate_living_spec,
    )

    fig2 = REPO_ROOT / "showcase" / "output" / "fig2_store_promo.gloss"
    fig3 = REPO_ROOT / "showcase" / "output" / "fig3_ops_heatmap.gloss"
    showcase_dir = REPO_ROOT / "showcase" / "output"

    # 1. Heatmap figure exposes has_matrix_2d and auto-composes ParallelProfileCard (when='has_selection')
    caps3 = detect_figure_capabilities(fig3)
    assert caps3["has_matrix_2d"] is True
    comp3 = auto_compose_living_spec(fig3)
    assert comp3["ok"] is True
    assert any(v["mark"] == "ParallelProfileCard" and v["when"] == "has_selection" for v in comp3["spec"]["views"])

    # Capability gate rejects ParallelProfileCard on non-matrix scatter figure
    bad_pp = validate_living_spec(
        fig2,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "views": [{"zone": "context_rail", "figure": "fig2_store_promo", "mark": "ParallelProfileCard"}],
        },
    )
    assert bad_pp["ok"] is False
    assert bad_pp["error_code"] == "ERR_GRAMMAR_CAPABILITY_MISSING"

    # 2. Discrete-group scatter exposes has_discrete_groups & validates UnentangleGrid
    caps2 = detect_figure_capabilities(fig2)
    assert caps2["has_discrete_groups"] is True
    assert caps2["discrete_group_count"] >= 2
    ok_un = validate_living_spec(
        fig2,
        {
            "grammar": "gloss-living/v1",
            "surface": {"type": "workbench"},
            "views": [{"zone": "drawer", "figure": "fig2_store_promo", "mark": "UnentangleGrid", "when": "has_selection"}],
        },
    )
    assert ok_un["ok"] is True

    # 3. Multi-figure space auto-composes Step 0 overview_flow and rejects unknown figures in overview_flow
    comp_proj = auto_compose_living_spec(showcase_dir, surface="scrolly-story")
    assert comp_proj["ok"] is True
    assert len(comp_proj["spec"]["surface"].get("overview_flow") or []) >= 2

    bad_ov = validate_living_spec(
        showcase_dir,
        {
            "grammar": "gloss-living/v1",
            "surface": {
                "type": "scrolly-story",
                "overview_flow": [{"figure_id": "nonexistent_fig", "stage_label": "Bad"}],
            },
            "views": [],
        },
    )
    assert bad_ov["ok"] is False
    assert bad_ov["error_code"] == "ERR_GRAMMAR_BINDING_NOT_FOUND"

    # 4. Exported .gloss.html bundles compact perceptual_audit + updated Canvas microkernel packs
    out_html = tmp_path / "fig2_pov.gloss.html"
    exp = export_living_unit(fig2, out_html_path=out_html, work_dir=tmp_path / "clean.work", include_project_crystals=False, compress=False)
    assert exp["ok"] is True and exp["written"] is True
    html_txt = out_html.read_text(encoding="utf-8")
    assert '"perceptual_audit"' in html_txt
    assert "pack-matrix-2d:parallel-profile" in html_txt
    assert "pack-unentangle-facets:card" in html_txt
    assert "story-overview-flow" in html_txt

