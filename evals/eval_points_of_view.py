#!/usr/bin/env python3
"""Suite 6: Points of Review Perceptual Diagnosis & Zero-Distortion Redesign Benchmark (`evals/`).

Tests 6 canonical biological figure anti-patterns from *Nature Methods: Points of View*
plus 2 clean controls (0% false WARN rate), then compiles deterministic semantic view
remediations and verifies both measurable perceptual uplift and 100% Fidelity Gate
conservation (`max_affine_residual_pt < 0.001 pt`).
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))

from gloss_tools import audit_perceptual, compile_view, verify_view  # noqa: E402


def _make_bundle(
    dest: Path,
    *,
    svg_text: str,
    leaves: list[dict[str, Any]],
    elements: list[dict[str, Any]],
    panels: list[dict[str, Any]],
    layers: list[dict[str, Any]],
    scales: list[dict[str, Any]],
    guides: dict[str, Any] | None = None,
    trees: list[dict[str, Any]] | None = None,
    tables: dict[str, tuple[list[str], list[list[Any]]]] | None = None,
    lineage: list[dict[str, Any]] | None = None,
    engine: str = "ggplot",
) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    for sub in ("assets", "scene", "tables", "sources"):
        (dest / sub).mkdir(exist_ok=True)

    (dest / "assets" / "original.svg").write_text(svg_text, encoding="utf-8")
    (dest / "scene" / "scene.svg").write_text(svg_text, encoding="utf-8")
    (dest / "scene" / "leaves.json").write_text(json.dumps(leaves, indent=2), encoding="utf-8")
    (dest / "scene" / "texts.json").write_text("[]", encoding="utf-8")
    (dest / "scene" / "elements.json").write_text(json.dumps(elements, indent=2), encoding="utf-8")
    (dest / "omitted.json").write_text('{"omitted": []}', encoding="utf-8")
    (dest / "sources" / "session.json").write_text("{}", encoding="utf-8")

    schema_tables = []
    if tables:
        for tid, (cols, rows) in tables.items():
            tpath = dest / "tables" / f"{tid}.csv"
            with tpath.open("w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["_row_id", *cols])
                for idx, row in enumerate(rows, 1):
                    w.writerow([idx, *row])
            schema_tables.append(
                {
                    "table_id": tid,
                    "path": f"tables/{tid}.csv",
                    "role": "raw",
                    "columns": [{"name": "_row_id", "type": "integer"}] + [{"name": c, "type": "character"} for c in cols],
                }
            )
    (dest / "tables" / "schema.json").write_text(json.dumps({"tables": schema_tables}, indent=2), encoding="utf-8")

    am = {
        "format": "gloss-asset-map",
        "schema_version": "1.3.0",
        "capture_id": f"sha256:{hashlib.sha256(dest.name.encode()).hexdigest()}",
        "page": {"engine": engine, "width_pt": 500, "height_pt": 350},
        "scene": {
            "coord": {"unit": "pt", "viewBox": [0, 0, 500, 350]},
            "scene_svg": {
                "path": "scene/scene.svg",
                "sha256": hashlib.sha256(svg_text.encode("utf-8")).hexdigest(),
            },
            "role_contracts": {
                "data_mark": {"locked": ["data_position"], "editable": ["color_token_palette", "point_size", "opacity"], "gated": ["subset_visibility"]},
                "panel_bg": {"locked": [], "editable": ["fill"], "gated": []},
                "panel_frame": {"locked": ["panel_bounds"], "editable": ["stroke_color", "stroke_width", "opacity"], "gated": []},
                "panel_grid": {"locked": [], "editable": ["opacity", "stroke_color"], "gated": []},
                "axis_line": {"locked": ["panel_edge_alignment"], "editable": ["stroke_color", "stroke_width", "opacity"], "gated": []},
                "guide_legend": {"locked": [], "editable": ["position", "color"], "gated": []},
            },
        },
        "ir": {
            "panels": panels,
            "layers": layers,
            "scales": scales,
            "guides": guides or {"entries": [], "leaf_ids": []},
            "trees": trees or [],
        },
        "tables": schema_tables,
        "lineage": lineage or [],
    }
    (dest / "asset-map.json").write_text(json.dumps(am, indent=2), encoding="utf-8")

    m_files = []
    for p in sorted(dest.rglob("*")):
        if p.is_file() and p.name != "manifest.json":
            raw = p.read_bytes()
            m_files.append({"path": p.relative_to(dest).as_posix(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    (dest / "manifest.json").write_text(
        json.dumps({"schema_version": "1.3.0", "package_version": "0.2.0", "capture_id": am["capture_id"], "files": m_files}, indent=2),
        encoding="utf-8",
    )
    return dest


def _build_red_green_scatter_bundle(dest: Path, *, palette: tuple[str, str], bg_fill: str, dense_overplot: bool = False) -> Path:
    c1, c2 = palette
    circles = []
    els = [
        {"element_id": "E0001", "leaf_id": "L001", "tag": "rect", "bbox_x0": 40, "bbox_y0": 20, "bbox_x1": 380, "bbox_y1": 300, "fill": bg_fill},
        {"element_id": "E0002", "leaf_id": "L002", "tag": "rect", "bbox_x0": 40, "bbox_y0": 20, "bbox_x1": 380, "bbox_y1": 300, "fill": "none", "stroke": "#333333"},
    ]
    n_pts = 32 if dense_overplot else 16
    for i in range(n_pts):
        is_a = i < (n_pts // 2)
        cx = (130.0 + (i % 4) * 1.1) if dense_overplot else (80.0 + i * 16.0)
        cy = (150.0 + ((i // 4) % 4) * 1.1) if dense_overplot else (100.0 if is_a else 210.0)
        r = 3.5
        col = c1 if is_a else c2
        dom = "Treat" if is_a else "Control"
        eid = f"E{i + 10:04d}"
        circles.append(f'<circle data-gloss-el="{eid}" cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" style="fill: {col}; stroke: {col}; opacity: 1;"/>')
        els.append(
            {
                "element_id": eid,
                "leaf_id": "L003",
                "tag": "circle",
                "bbox_x0": cx - r,
                "bbox_y0": cy - r,
                "bbox_x1": cx + r,
                "bbox_y1": cy + r,
                "fill": col,
                "stroke": col,
                "opacity": 1.0,
                "color_token": f"S_col::{dom}",
                "fill_token": None,
            }
        )
    # Legend swatches on far right
    els.append({"element_id": "E9001", "leaf_id": "L004", "tag": "circle", "bbox_x0": 442, "bbox_y0": 142, "bbox_x1": 449, "bbox_y1": 149, "fill": c1, "stroke": c1})
    els.append({"element_id": "E9002", "leaf_id": "L004", "tag": "circle", "bbox_x0": 442, "bbox_y0": 162, "bbox_x1": 449, "bbox_y1": 169, "fill": c2, "stroke": c2})

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350">'
        f'<g id="L001" data-gloss-leaf="L001"><rect data-gloss-el="E0001" x="40" y="20" width="340" height="280" style="fill: {bg_fill}; stroke: none;"/></g>'
        '<g id="L002" data-gloss-leaf="L002"><rect data-gloss-el="E0002" x="40" y="20" width="340" height="280" style="fill: none; stroke: #333333; stroke-width: 1;"/></g>'
        f'<g id="L003" data-gloss-leaf="L003">{"".join(circles)}</g>'
        '<g id="L004" data-gloss-leaf="L004">'
        f'<circle data-gloss-el="E9001" cx="445.5" cy="145.5" r="3.5" style="fill: {c1}; stroke: {c1};"/>'
        '<text data-gloss-el="E9003" x="455" y="149" style="font-size: 9px; fill: #222222;">Treat</text>'
        f'<circle data-gloss-el="E9002" cx="445.5" cy="165.5" r="3.5" style="fill: {c2}; stroke: {c2};"/>'
        '<text data-gloss-el="E9004" x="455" y="169" style="font-size: 9px; fill: #222222;">Control</text>'
        "</g></svg>"
    )
    return _make_bundle(
        dest,
        svg_text=svg,
        leaves=[
            {"leaf_id": "L001", "semantic_role": "panel_bg", "panel_id": "P1"},
            {"leaf_id": "L002", "semantic_role": "panel_frame", "panel_id": "P1"},
            {"leaf_id": "L003", "semantic_role": "data_mark", "panel_id": "P1"},
            {"leaf_id": "L004", "semantic_role": "guide_legend"},
        ],
        elements=els,
        panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 380, 300], "x_domain": [0, 10], "y_domain": [0, 10]}],
        layers=[{"layer_id": 1, "geom": "GeomPoint", "aes": {"x": "x", "y": "y", "colour": "grp"}, "scale_refs": {"colour": "S_col"}}],
        scales=[
            {
                "scale_id": "S_col",
                "aesthetic": "colour",
                "field": "grp",
                "scale_type": "discrete",
                "map": [
                    {"domain": "Treat", "value": c1, "label": "Treat"},
                    {"domain": "Control", "value": c2, "label": "Control"},
                ],
            }
        ],
        guides={
            "leaf_ids": ["L004"],
            "entries": [
                {
                    "guide_id": "G1",
                    "kind": "legend",
                    "scale_id": "S_col",
                    "scale_ids": ["S_col"],
                    "aesthetics": ["colour"],
                    "bbox_pt": [438, 138, 494, 178],
                    "leaf_ids": ["L004"],
                    "items": [
                        {"domain": "Treat", "label": "Treat", "swatch_elements": ["E9001"]},
                        {"domain": "Control", "label": "Control", "swatch_elements": ["E9002"]},
                    ],
                }
            ],
        },
        lineage=[
            {"leaf_id": "L001", "panel_id": "P1", "semantic_role": "panel_bg"},
            {"leaf_id": "L002", "panel_id": "P1", "semantic_role": "panel_frame"},
            {"leaf_id": "L003", "panel_id": "P1", "layer_id": 1, "semantic_role": "data_mark"},
        ],
    )


def run_points_of_view_eval(work_root: Path | None = None) -> dict[str, Any]:
    """Run the 6-case + 2-control Points-of-Review perceptual diagnosis & redesign benchmark."""
    tmp_ctx = None
    if work_root is None:
        tmp_ctx = tempfile.TemporaryDirectory(prefix="gloss_pov_eval_")
        base = Path(tmp_ctx.name)
    else:
        base = Path(work_root)
        base.mkdir(parents=True, exist_ok=True)

    try:
        # Case 1: Red-green CVD collision + gray ggplot background + distant legend
        c1 = _build_red_green_scatter_bundle(base / "pov_01_cvd.gloss", palette=("#F8766D", "#00BA38"), bg_fill="#EBEBEB")
        # Case 2: Signed log2FC diverging asymmetry + heatmap dynamic range crush
        hm_rows = [[f"G{i}", 0.1 * ((i % 5) - 2), -0.15, 0.2, 0.05] for i in range(12)]
        hm_rows[0][1] = 48.0
        c2 = _make_bundle(
            base / "pov_02_diverging_hm.gloss",
            svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
            leaves=[],
            elements=[],
            panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 420, 300]}],
            layers=[{"layer_id": 1, "geom": "HeatmapBody", "aes": {"fill": "mat"}, "raw_table": "mat", "scale_refs": {"fill": "S_hm"}}],
            scales=[
                {
                    "scale_id": "S_hm",
                    "aesthetic": "fill",
                    "field": "log2fc",
                    "scale_type": "continuous",
                    "domain": [-4.0, 4.0],
                    "stops": [
                        {"pos": 0.0, "domain": -4.0, "value": "#132B43"},
                        {"pos": 0.5, "domain": 0.0, "value": "#336A98"},
                        {"pos": 1.0, "domain": 4.0, "value": "#56B1F7"},
                    ],
                }
            ],
            tables={"mat": (["gene", "S1", "S2", "S3", "S4"], hm_rows)},
            engine="heatmap",
        )
        # Case 3: Dynamite bar+errorbar hiding bimodal distribution
        bi_rows = [["Ctrl", 12.0 + i * 0.2] for i in range(10)] + [["Treat", 3.0 + i * 0.1] for i in range(6)] + [["Treat", 45.0 + i * 0.1] for i in range(6)]
        c3 = _make_bundle(
            base / "pov_03_dynamite.gloss",
            svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
            leaves=[],
            elements=[],
            panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 420, 300], "y_domain": [0, 55], "y_data_domain": [0, 55]}],
            layers=[
                {"layer_id": 1, "geom": "GeomCol", "stat": "StatSummary", "aes": {"x": "grp", "y": "val"}, "raw_table": "raw"},
                {"layer_id": 2, "geom": "GeomErrorbar", "stat": "StatSummary", "aes": {"x": "grp", "y": "val"}, "raw_table": "raw"},
            ],
            scales=[],
            tables={"raw": (["grp", "val"], bi_rows)},
        )
        # Case 4: Truncated non-zero bar baseline
        c4 = _make_bundle(
            base / "pov_04_truncated_bar.gloss",
            svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
            leaves=[],
            elements=[],
            panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 420, 300], "y_domain": [50, 100], "y_data_domain": [50, 100], "y_trans": "identity"}],
            layers=[{"layer_id": 1, "geom": "GeomCol", "aes": {"x": "grp", "y": "val"}}],
            scales=[],
        )
        # Case 5: Dense opaque overplotting
        c5 = _build_red_green_scatter_bundle(base / "pov_05_overplot.gloss", palette=("#0072B2", "#D55E00"), bg_fill="#FFFFFF", dense_overplot=True)
        # Case 6: Small-n boxplot (n=3) + rainbow continuous scale
        c6 = _make_bundle(
            base / "pov_06_smallbox_rainbow.gloss",
            svg_text='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 350"></svg>',
            leaves=[],
            elements=[],
            panels=[{"panel_id": "P1", "bbox_pt": [40, 20, 420, 300], "y_domain": [0, 10]}],
            layers=[{"layer_id": 1, "geom": "GeomBoxplot", "aes": {"x": "grp", "y": "val"}, "raw_table": "raw"}],
            scales=[
                {
                    "scale_id": "S_rb",
                    "aesthetic": "fill",
                    "field": "expr",
                    "scale_type": "continuous",
                    "domain": [0.0, 10.0],
                    "stops": [
                        {"pos": 0.0, "domain": 0.0, "value": "#0000FF"},
                        {"pos": 0.3, "domain": 3.0, "value": "#00FFFF"},
                        {"pos": 0.7, "domain": 7.0, "value": "#FFFF00"},
                        {"pos": 1.0, "domain": 10.0, "value": "#FF0000"},
                    ],
                }
            ],
            tables={"raw": (["grp", "val"], [["Low", 1.0], ["Low", 2.0], ["Low", 3.0], ["High", 5.0], ["High", 6.0], ["High", 7.0], ["High", 8.0], ["High", 9.0]])},
        )

        # Clean Controls (must emit 0 WARN findings!)
        ctrl1 = _build_red_green_scatter_bundle(base / "ctrl_01_okabe.gloss", palette=("#0072B2", "#D55E00"), bg_fill="#FFFFFF", dense_overplot=False)
        ctrl2 = REPO_ROOT / "showcase" / "output" / "fig3_ops_heatmap.gloss"

        expected_flaws = [
            ("pov_01_cvd", c1, {"PERCEPTUAL_CVD_COLLISION", "PERCEPTUAL_CHROME_AND_LEGEND_FRICTION"}),
            ("pov_02_diverging_hm", c2, {"PERCEPTUAL_DIVERGING_ASYMMETRY", "PERCEPTUAL_HEATMAP_RANGE_CRUSH"}),
            ("pov_03_dynamite", c3, {"PERCEPTUAL_DYNAMITE_DISTRIBUTION_LOSS"}),
            ("pov_04_truncated_bar", c4, {"PERCEPTUAL_TRUNCATED_BAR_BASELINE"}),
            ("pov_05_overplot", c5, {"PERCEPTUAL_OPAQUE_OVERPLOTTING"}),
            ("pov_06_smallbox_rainbow", c6, {"PERCEPTUAL_SMALL_N_BOXPLOT", "PERCEPTUAL_NON_MONOTONIC_RAMP"}),
        ]

        detected = 0
        total_expected = 0
        case_details = []
        for cname, bpath, exp_codes in expected_flaws:
            rep = audit_perceptual(bpath)
            got_codes = {f["code"] for f in rep["findings"]}
            hits = exp_codes & got_codes
            detected += len(hits)
            total_expected += len(exp_codes)
            case_details.append({"case": cname, "expected": sorted(exp_codes), "detected": sorted(hits), "score_before": rep["score"]})

        # Clean control zero false WARN check
        ctrl_warns = 0
        for cp in (ctrl1, ctrl2):
            if cp.is_dir():
                ctrl_warns += audit_perceptual(cp)["counts"]["warn"]

        # Closed-loop auto-remediation on Case 1 (CVD + gray bg + distant legend) & Case 5 (opaque overplotting)
        r1_before = audit_perceptual(c1)
        v1 = compile_view(c1, view_id="pov-fix-c1", operations=r1_before["recommended_view_ops"], out_dir=base / "views_c1")
        r1_after = audit_perceptual(c1, derived_svg_path=v1["output_svg"]) if v1["ok"] else None
        v1_fid = verify_view(c1, v1["output_svg"]) if v1["ok"] else {"ok": False, "max_affine_residual_pt": 999.0}

        r5_before = audit_perceptual(c5)
        v5 = compile_view(c5, view_id="pov-fix-c5", operations=r5_before["recommended_view_ops"], out_dir=base / "views_c5")
        r5_after = audit_perceptual(c5, derived_svg_path=v5["output_svg"]) if v5["ok"] else None
        v5_fid = verify_view(c5, v5["output_svg"]) if v5["ok"] else {"ok": False, "max_affine_residual_pt": 999.0}

        c1_uplift_ok = bool(
            v1["ok"]
            and v1_fid["ok"]
            and r1_after
            and (r1_before["metrics"]["min_cvd_delta_e"] or 0.0) < 10.0
            and (r1_after["metrics"]["min_cvd_delta_e"] or 0.0) > 25.0
            and r1_after["metrics"]["has_gray_panel_bg"] is False
            and r1_after["metrics"]["has_direct_labels"] is True
            and r1_after["counts"]["warn"] == 0
        )
        c5_uplift_ok = bool(
            v5["ok"]
            and v5_fid["ok"]
            and r5_after
            and r5_before["metrics"]["scatter_opaque_fraction"] == 1.0
            and r5_after["metrics"]["scatter_opaque_fraction"] == 0.0
            and all(f["code"] != "PERCEPTUAL_OPAQUE_OVERPLOTTING" for f in r5_after["findings"])
        )

        recall = round(detected / max(1, total_expected), 4)
        redesign_pass = round((int(c1_uplift_ok) + int(c5_uplift_ok)) / 2.0, 4)
        max_resid = max(float(v1_fid.get("max_affine_residual_pt", 0.0)), float(v5_fid.get("max_affine_residual_pt", 0.0)))

        return {
            "ok": recall == 1.0 and ctrl_warns == 0 and redesign_pass == 1.0 and max_resid < 0.001,
            "flaw_detection_recall": recall,
            "flaws_detected": detected,
            "flaws_total": total_expected,
            "clean_control_false_warns": ctrl_warns,
            "auto_redesign_zero_distortion_rate": redesign_pass,
            "max_affine_residual_pt": round(max_resid, 6),
            "cvd_delta_e_before": r1_before["metrics"]["min_cvd_delta_e"],
            "cvd_delta_e_after": r1_after["metrics"]["min_cvd_delta_e"] if r1_after else None,
            "overplot_opaque_before": r5_before["metrics"]["scatter_opaque_fraction"],
            "overplot_opaque_after": r5_after["metrics"]["scatter_opaque_fraction"] if r5_after else None,
            "cases": case_details,
        }
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


if __name__ == "__main__":
    out = run_points_of_view_eval()
    print(json.dumps(out, indent=2))
    if not out["ok"]:
        raise SystemExit(1)
