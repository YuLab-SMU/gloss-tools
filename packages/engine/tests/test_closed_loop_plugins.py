"""Comprehensive tests for backend DomainPlugin microkernel, closed-loop feedback/convergence,
50k-row/80k-bin scale guardrails, CSC sparse feature sidecars, 15k-polygon probing, and MCP integration.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import time
from typing import Any

import pytest

from gloss_tools import (
    GlossBundle,
    add_comment,
    augment_bundle_v14,
    build_project_index,
    compile_feedback_packet,
    evaluate_convergence,
    export_living_unit,
    focus_decode,
    list_plugins,
    load_bundle,
    read_semantic_graph,
    resign_bundle_manifest,
    run_plugin_operator,
    upsert_hypothesis,
    write_sparse_feature_sidecar,
)
from gloss_mcp.server import call_mcp_tool


def _make_minimal_bundle(
    bdir: Path,
    *,
    capture_id: str,
    parent_capture_id: str | None = None,
    raw_cols: list[str],
    raw_rows: list[list[Any]],
    entities: list[dict[str, Any]] | None = None,
    trees: list[dict[str, Any]] | None = None,
    layers: list[dict[str, Any]] | None = None,
    panels: list[dict[str, Any]] | None = None,
    leaves: list[dict[str, Any]] | None = None,
    lineage: list[dict[str, Any]] | None = None,
    data_funnel: dict[str, Any] | None = None,
    extra_ir: dict[str, Any] | None = None,
) -> Path:
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / "tables").mkdir(exist_ok=True)
    (bdir / "scene").mkdir(exist_ok=True)
    (bdir / "assets").mkdir(exist_ok=True)

    with (bdir / "tables" / "raw.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["_row_id", *raw_cols])
        for i, row in enumerate(raw_rows, start=1):
            w.writerow([i, *row])

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 500 400" width="500" height="400">'
        '<g id="L001" data-gloss-leaf="L001"><rect x="40" y="30" width="420" height="330" fill="#fff"/></g></svg>'
    )
    (bdir / "scene" / "scene.svg").write_text(svg, encoding="utf-8")
    (bdir / "assets" / "original.svg").write_text(svg, encoding="utf-8")
    (bdir / "scene" / "elements.json").write_text("[]\n", encoding="utf-8")
    (bdir / "scene" / "texts.json").write_text("[]\n", encoding="utf-8")
    (bdir / "scene" / "leaves.json").write_text(
        json.dumps(leaves or [{"leaf_id": "L001", "semantic_role": "data_mark", "dense": False}], indent=2) + "\n",
        encoding="utf-8",
    )

    ir: dict[str, Any] = {
        "panels": panels
        or [
            {
                "panel_id": "P1",
                "coord": "CoordCartesian",
                "bbox_pt": [40.0, 30.0, 460.0, 360.0],
                "x_domain": [0.0, 100.0],
                "y_domain": [0.0, 100.0],
            }
        ],
        "layers": layers
        or [{"layer_id": 1, "geom": "GeomPoint", "stat": "StatIdentity", "raw_table": "raw", "built_table": "raw"}],
        "scales": [],
        "guides": [],
        "trees": trees or [],
    }
    if data_funnel is not None:
        ir["data_funnel"] = data_funnel
    if extra_ir:
        ir.update(extra_ir)

    am: dict[str, Any] = {
        "format": "gloss-asset-map",
        "schema_version": "1.4.0",
        "capture_id": capture_id,
        "page": {"engine": "ggplot", "width_pt": 500.0, "height_pt": 400.0},
        "scene": {
            "coord": {"unit": "pt", "viewBox": [0, 0, 500, 400]},
            "n_panels": len(ir["panels"]),
            "n_leaves": len(leaves or [1]),
            "n_elements": 0,
            "role_contracts": {},
        },
        "ir": ir,
        "entities": entities or [],
        "tables": [{"table_id": "raw", "role": "raw", "path": "tables/raw.csv"}],
        "lineage": lineage or [{"leaf_id": "L001", "panel_id": "P1", "layer_id": 1, "table_id": "raw"}],
        "sources": [],
    }
    if parent_capture_id:
        am["parent_capture_id"] = parent_capture_id
    (bdir / "asset-map.json").write_text(json.dumps(am, indent=2) + "\n", encoding="utf-8")
    resign_bundle_manifest(bdir)
    return bdir


def test_plugin_registry_lists_all_four_domains() -> None:
    pids = {p["plugin_id"] for p in list_plugins()}
    assert {"survival", "phylogeny", "perturbation", "spatial"}.issubset(pids)


def test_phylogeny_clade_shift_vs_outlier_and_human_override_convergence(tmp_path: Path) -> None:
    # Build synthetic H1N1-like phylogeny with:
    # - 10 background tips (1933..1957, rate = 0.002/yr)
    # - 6 frozen 1977 clade tips (1977..1987, shifted ~27 yrs down, same slope!)
    # - 1 isolated contaminant outlier (A/goose/1917 with huge RTT!)
    nodes: list[dict[str, Any]] = []
    raw_rows: list[list[Any]] = []
    bg_years = [1933, 1935, 1938, 1941, 1944, 1947, 1950, 1952, 1955, 1957]
    fz_years = [1977, 1979, 1981, 1983, 1985, 1987]
    bg_labels = [f"A/bg/{y}" for y in bg_years]
    fz_labels = [f"A/frozen/{y}" for y in fz_years]
    contam_lbl = "A/goose/1917"

    # Root trifurcation (unrooted!) in v1 -> bg_clade, frozen_clade, contaminant
    nid = 1
    bg_ids, fz_ids = [], []
    for y, lbl in zip(bg_years, bg_labels):
        rtt = 0.002 * (y - 1918)
        nodes.append({"node_id": f"T{nid}", "parent_id": "N_BG", "is_leaf": True, "label": lbl, "member_labels": [lbl], "branch_length": rtt})
        raw_rows.append(["N_BG", f"T{nid}", "TRUE", lbl, y, rtt, "Human"])
        bg_ids.append(f"T{nid}")
        nid += 1
    for y, lbl in zip(fz_years, fz_labels):
        rtt = 0.002 * ((y - 27.0) - 1918)  # 27-year frozen stasis!
        nodes.append({"node_id": f"T{nid}", "parent_id": "N_FZ", "is_leaf": True, "label": lbl, "member_labels": [lbl], "branch_length": rtt})
        raw_rows.append(["N_FZ", f"T{nid}", "TRUE", lbl, y, rtt, "Human"])
        fz_ids.append(f"T{nid}")
        nid += 1
    nodes.append({"node_id": "T_CONTAM", "parent_id": "N_ROOT", "is_leaf": True, "label": contam_lbl, "member_labels": [contam_lbl], "branch_length": 0.16})
    raw_rows.append(["N_ROOT", "T_CONTAM", "TRUE", contam_lbl, 1917, 0.16, "Avian"])

    nodes.append({"node_id": "N_BG", "parent_id": "N_ROOT", "is_leaf": False, "children": bg_ids, "member_labels": bg_labels, "n_members": len(bg_labels), "branch_length": 0.0, "support": 95})
    nodes.append({"node_id": "N_FZ", "parent_id": "N_ROOT", "is_leaf": False, "children": fz_ids, "member_labels": fz_labels, "n_members": len(fz_labels), "branch_length": 0.0, "support": 98, "clade_sha256": "sha_fz_1977"})
    nodes.append({"node_id": "N_ROOT", "parent_id": "N_ROOT", "is_leaf": False, "children": ["N_BG", "N_FZ", "T_CONTAM"], "member_labels": bg_labels + fz_labels + [contam_lbl], "n_members": len(raw_rows), "branch_length": 0.0})

    v1 = _make_minimal_bundle(
        tmp_path / "h1n1_v1.gloss",
        capture_id="cap_v1",
        raw_cols=["parent", "node", "isTip", "label", "year", "x", "host"],
        raw_rows=raw_rows,
        trees=[{"tree_id": "T1", "tree_kind": "phylogeny", "table_id": "raw", "is_rooted": False, "root_node_id": "N_ROOT", "nodes": nodes}],
    )
    # Human adds canvas comment preserving 1977 frozen clade
    add_comment(v1, body="保留 1977 冰封支系，勿按普通离群点删掉，仅剔除 1917 雁株污染！", author="Dr.Lin", anchor={"entities": ["A/frozen/1977"]})

    fb1 = compile_feedback_packet(v1)
    codes1 = {f["code"] for f in fb1["findings"]}
    assert "UNROOTED_OR_OUTGROUP_MISPLACED" in codes1
    assert "CLOCK_OUTLIER" in codes1
    assert "CLADE_CLOCK_SHIFT" in codes1
    cs_finding = next(f for f in fb1["findings"] if f["code"] == "CLADE_CLOCK_SHIFT")
    assert cs_finding.get("human_priority_override") is True
    assert 24.0 <= cs_finding["observed_metrics"]["estimated_time_shift_years"] <= 30.0

    # Round 2/3: clean contaminant (disclosed in data_funnel), root properly, fit piecewise clade-shift clock
    nodes_v2 = [nd for nd in nodes if nd["node_id"] not in ("T_CONTAM", "N_ROOT")]
    nodes_v2.append({"node_id": "N_ROOT", "parent_id": "N_ROOT", "is_leaf": False, "children": ["N_BG", "N_FZ"], "member_labels": bg_labels + fz_labels, "n_members": len(bg_labels) + len(fz_labels), "branch_length": 0.0})
    raw_v2 = [r for r in raw_rows if r[3] != contam_lbl]
    v2 = _make_minimal_bundle(
        tmp_path / "h1n1_v2.gloss",
        capture_id="cap_v2",
        parent_capture_id="cap_v1",
        raw_cols=["parent", "node", "isTip", "label", "year", "x", "host"],
        raw_rows=raw_v2,
        trees=[{"tree_id": "T1", "tree_kind": "phylogeny", "table_id": "raw", "is_rooted": True, "clock_model": "piecewise_clade_shift", "root_node_id": "N_ROOT", "nodes": nodes_v2}],
        data_funnel={"n_upstream": 17, "n_plot_input": 16, "n_upstream_excluded": 1, "excluded_entities_sample": [contam_lbl], "filter_hint": "Removed 1917 contaminant"},
    )
    conv = evaluate_convergence(v1, v2)
    assert conv["convergence_status"] == "CONVERGED"
    assert conv["funnel_disclosure_ok"] is True
    assert {"UNROOTED_OR_OUTGROUP_MISPLACED", "CLOCK_OUTLIER", "CLADE_CLOCK_SHIFT"}.issubset(set(conv["resolved_codes"]))
    assert conv["metric_deltas"]["phylogeny.rtt_r2"]["child"] > 0.99


def test_perturbation_loop_and_single_guide_offtarget_mcp(tmp_path: Path) -> None:
    # Build Perturb-seq crystal with: escapers, cell-cycle confounding, non-additive synergy, low-N, single-guide bias
    rows: list[list[Any]] = []
    idx = 0
    # 60 ctrl cells
    for i in range(60):
        cc = -1.5 + 3.0 * (i / 59.0)
        rows.append([f"cell_{idx}", "ctrl", "NT_g1", "NP", round(0.05 * ((i % 5) - 2), 3), round(cc, 3), round(cc * 1.4, 3), 0.1])
        idx += 1
    # 50 GENE_A cells (40% escapers + concordant 2 guides)
    for i in range(50):
        is_esc = i < 20
        sc = 0.05 if is_esc else 1.6
        cc = -1.0 + 2.0 * (i / 49.0)
        rows.append([f"cell_{idx}", "GENE_A", "gA_1" if i % 2 == 0 else "gA_2", "NP" if is_esc else "KO", sc, round(cc, 3), round(cc * 1.3, 3), 1.0])
        idx += 1
    # 50 GENE_B cells (concordant 2 guides)
    for i in range(50):
        cc = -1.0 + 2.0 * (i / 49.0)
        rows.append([f"cell_{idx}", "GENE_B", "gB_1" if i % 2 == 0 else "gB_2", "KO", 1.4, round(cc, 3), round(cc * 1.2, 3), 1.2])
        idx += 1
    # 40 GENE_A+GENE_B cells -> true strong non-additive synergy (obs=5.2 vs additive 3.0) across BOTH guides!
    for i in range(40):
        rows.append([f"cell_{idx}", "GENE_A+GENE_B", "gAB_1" if i % 2 == 0 else "gAB_2", "KO", 5.2, 0.1, 0.1, 4.0])
        idx += 1
    # 20 FAKE_X+GENE_B cells -> LOW_CELL_COUNT + SINGLE_GUIDE_BIAS (g1=+4.5, g2=0.05 -> off-target!)
    for i in range(20):
        g = "gFake_1" if i < 10 else "gFake_2"
        sc = 4.5 if i < 10 else 0.05
        rows.append([f"cell_{idx}", "FAKE_X+GENE_B", g, "KO", sc, 0.0, 0.0, 3.0])
        idx += 1

    bdir = _make_minimal_bundle(
        tmp_path / "pert_v1.gloss",
        capture_id="pert_v1",
        raw_cols=["cell_id", "perturbation", "guide_identity", "mixscape_class", "perturb_score", "G2M.Score", "UMAP_1", "UMAP_2"],
        raw_rows=rows,
    )

    # Test via MCP `gloss_feedback_loop`
    mcp_res = call_mcp_tool("gloss_feedback_loop", {"action": "compile_packet", "bundle_path": str(bdir)})
    pkt = json.loads(mcp_res["content"][0]["text"])
    codes = {f["code"] for f in pkt["findings"]}
    assert "ESCAPER_CELLS_DETECTED" in codes
    assert "CELL_CYCLE_CONFOUNDING" in codes
    assert "LOW_CELL_COUNT_PERTURB" in codes
    assert "SINGLE_GUIDE_BIAS" in codes
    assert "NON_ADDITIVE_SYNERGY" in codes

    # Deterministic hypothesis reverification via plugin hook refutes FAKE_X+GENE_B
    h_res = upsert_hypothesis(
        bdir,
        hypothesis_id="HYP-FAKE-SYNERGY",
        statement="FAKE_X+GENE_B is a genuine on-target genetic interaction",
        check_spec={"method": "single_guide_concordance_check", "perturbation": "FAKE_X+GENE_B", "expect_offtarget": False},
    )
    assert h_res["hypothesis"]["reverification_status"] == "refutes"

    # Run operator via MCP
    op_res = call_mcp_tool("gloss_feedback_loop", {"action": "run_operator", "bundle_path": str(bdir), "plugin_id": "perturbation", "operator": "guide_concordance"})
    op_json = json.loads(op_res["content"][0]["text"])
    assert op_json["ok"] is True
    assert any(x["perturbation"] == "FAKE_X+GENE_B" for x in op_json["biased_perturbations"])


def test_spatial_visium_hd_polygon_probing_bridge_and_diagnostics(tmp_path: Path) -> None:
    # Round 1: fragmented transcriptome clusters + low-UMI edge artifact
    rows_v1: list[list[Any]] = []
    # Round 2: spatially coherent domains + 8um boundary spillover + naive spatial p-val
    rows_v2: list[list[Any]] = []
    polys: list[dict[str, Any]] = []
    bridge_rows: list[list[Any]] = []
    rid = 0
    for gx in range(20):
        for gy in range(20):
            rid += 1
            bid = f"bin_{gx:02d}_{gy:02d}"
            cid = f"cell_{(gx // 2):02d}_{(gy // 2):02d}"
            is_edge = gx == 0 or gx == 19 or gy == 0 or gy == 19
            if is_edge:
                cl1, umi1 = "EdgeLowUMI", 120
            else:
                cl1 = "DomA" if ((gx < 10) ^ ((gx + gy) % 3 == 0)) else "DomB"
                umi1 = 1500
            cl2 = "DomA" if gx < 10 else "DomB"
            is_bnd = 9 <= gx <= 10
            m_epi = 3.5 if (gx < 10 or is_bnd) else 0.1
            m_imm = 3.5 if (gx >= 10 or is_bnd) else 0.1
            rows_v1.append([bid, gx * 8.0, gy * 8.0, cl1, umi1, m_epi, m_imm, 1e-12])
            rows_v2.append([bid, gx * 8.0, gy * 8.0, cl2, 1500, m_epi, m_imm, 1e-12])
            # Polygon in page pt coordinates [40..440, 30..350]
            px0 = 40.0 + gx * 20.0
            py0 = 30.0 + gy * 16.0
            polys.append(
                {
                    "poly_id": bid,
                    "built_row_id": rid,
                    "raw_row_id": rid,
                    "bbox_pt": [px0, py0, px0 + 18.0, py0 + 14.0],
                    "ring_pt": [[px0, py0], [px0 + 18.0, py0], [px0 + 18.0, py0 + 14.0], [px0, py0 + 14.0]],
                    "tissue_centroid": [gx * 8.0, gy * 8.0],
                }
            )
            bridge_rows.append([bid, cid, 0.92])

    bdir1 = _make_minimal_bundle(
        tmp_path / "visium_v1.gloss",
        capture_id="vis_v1",
        raw_cols=["bin_id", "tissue_x_um", "tissue_y_um", "spatial_domain", "nCount_Spatial", "marker_epi", "marker_imm", "p_val"],
        raw_rows=rows_v1,
        entities=[{"entity_role": "spatial_bin", "name": "bin_id", "granularity": "micro", "bindings": [{"table_id": "raw", "axis": "row", "column": "bin_id"}]}],
        leaves=[{"leaf_id": "L001", "semantic_role": "data_mark", "dense": True}],
    )
    augment_bundle_v14(bdir1, spatial_resolution="bin_8um")
    fb1 = compile_feedback_packet(bdir1)
    codes1 = {f["code"] for f in fb1["findings"]}
    assert "SPATIAL_FRAGMENTATION" in codes1
    assert "EDGE_UMI_ARTIFACT" in codes1

    bdir2 = _make_minimal_bundle(
        tmp_path / "visium_v2.gloss",
        capture_id="vis_v2",
        parent_capture_id="vis_v1",
        raw_cols=["bin_id", "tissue_x_um", "tissue_y_um", "spatial_domain", "nCount_Spatial", "marker_epi", "marker_imm", "p_val"],
        raw_rows=rows_v2,
        entities=[{"entity_role": "spatial_bin", "name": "bin_id", "granularity": "micro", "bindings": [{"table_id": "raw", "axis": "row", "column": "bin_id"}]}],
        leaves=[{"leaf_id": "L001", "semantic_role": "data_mark", "dense": True}],
    )
    augment_bundle_v14(
        bdir2,
        spatial_resolution="bin_8um",
        polygons_leaf_id="L001",
        polygons_payload={"format": "gloss-polygons-v1", "leaf_id": "L001", "panel_id": "P1", "table_id": "raw", "polygons": polys},
        bridge_tables={"bridge_bin8um_to_cell": (["bin_id", "cell_id", "overlap_frac"], bridge_rows)},
        entity_bridges=[{"bridge_id": "bin8um_to_cell", "source_role": "spatial_bin", "target_role": "cell_polygon", "table_id": "bridge_bin8um_to_cell", "source_col": "bin_id", "target_col": "cell_id"}],
    )

    fb2 = compile_feedback_packet(bdir2)
    codes2 = {f["code"] for f in fb2["findings"]}
    assert "BOUNDARY_MIXED_SIGNAL" in codes2
    assert "SPATIAL_AUTOCORRELATION_BIAS" in codes2

    conv12 = evaluate_convergence(bdir1, bdir2)
    assert {"SPATIAL_FRAGMENTATION", "EDGE_UMI_ARTIFACT"}.issubset(set(conv12["resolved_codes"]))
    assert conv12["metric_deltas"]["spatial.mean_neighborhood_purity"]["delta"] > 0.30

    # Dense polygon sidecar probing hits EXACT 2x2 grid region and bridges bin_id -> cell_id!
    probe = focus_decode(bdir2, box=[122.0, 96.0, 155.0, 120.0])
    assert probe["ok"] is True
    assert probe["targets"][0]["resolved_via"] == "polygon_grid_sidecar"
    hit_bins = set(probe["entities"]["bin_id"]["values"])
    assert hit_bins == {"bin_04_04", "bin_04_05", "bin_05_04", "bin_05_05"}
    sb = probe["context_summary"]["spatial_bridge"]
    assert sb["physical_bbox"] == [32.0, 32.0, 40.0, 40.0]
    assert sb["entity_bridges"][0]["mapped_targets"] == ["cell_02_02"]


def test_scale_guardrails_50k_rows_sparse_csc_80k_micro_and_lazy_html(tmp_path: Path) -> None:
    # 1. 50,000-row table + 200-gene sparse CSC sidecar + 15,000 polygons
    n_rows = 50_000
    raw_rows = [[f"bc_{i:06d}", "ctrl" if i % 5 == 0 else f"PERT_{i % 20}", round((i % 100) * 0.01, 3)] for i in range(n_rows)]
    bdir = _make_minimal_bundle(
        tmp_path / "scale_50k.gloss",
        capture_id="scale_50k",
        raw_cols=["cell_id", "perturbation", "perturb_score"],
        raw_rows=raw_rows,
        entities=[
            {"entity_role": "cell_barcode", "name": "cell_id", "bindings": [{"table_id": "raw", "axis": "row", "column": "cell_id"}]},
            {"entity_role": "perturbation", "name": "perturbation", "bindings": [{"table_id": "raw", "axis": "row", "column": "perturbation"}]},
        ],
        leaves=[{"leaf_id": "L001", "semantic_role": "data_mark", "dense": True}],
    )

    # Write 200-gene sparse CSC sidecar
    genes = [f"GENE_{g:03d}" for g in range(200)]
    csc = {g: (list(range(idx, n_rows, 50)), [2.5] * len(range(idx, n_rows, 50))) for idx, g in enumerate(genes)}
    write_sparse_feature_sidecar(bdir, "targets", genes, n_rows, csc)

    # Write 15,000 polygons for dense grid benchmark
    polys = []
    for k in range(15_000):
        gx, gy = k % 150, k // 150
        x0, y0 = 40.0 + gx * 2.5, 30.0 + gy * 3.0
        polys.append(
            {
                "poly_id": f"p_{k}",
                "built_row_id": k + 1,
                "raw_row_id": k + 1,
                "bbox_pt": [x0, y0, x0 + 2.0, y0 + 2.5],
                "ring_pt": [[x0, y0], [x0 + 2.0, y0], [x0 + 2.0, y0 + 2.5], [x0, y0 + 2.5]],
            }
        )
    augment_bundle_v14(
        bdir,
        polygons_leaf_id="L001",
        polygons_payload={"format": "gloss-polygons-v1", "leaf_id": "L001", "panel_id": "P1", "table_id": "raw", "polygons": polys},
    )

    b = load_bundle(bdir)
    # Columnar projection & sparse single-gene lookup speed
    t0 = time.perf_counter()
    vec = b.load_sparse_feature("targets", "GENE_042")
    dt_sparse_ms = (time.perf_counter() - t0) * 1000.0
    assert vec is not None and len(vec) == n_rows and vec[42] == pytest.approx(2.5)
    assert dt_sparse_ms < 50.0

    # 15k polygon box query accuracy & latency (second query hits cached 64x64 grid)
    _ = focus_decode(b, box=[40.5, 30.5, 44.0, 34.0])
    t1 = time.perf_counter()
    p_hit = focus_decode(b, box=[40.5, 30.5, 44.0, 34.0])
    dt_poly_ms = (time.perf_counter() - t1) * 1000.0
    assert p_hit["ok"] is True
    assert len(p_hit["targets"][0]["row_ids"]) == 4  # gx in {0,1} x gy in {0,1}
    assert dt_poly_ms < 50.0

    # Project index with 50,000 barcodes must stay compact (< 500 KB!) via micro_unit_pools
    idx_res = build_project_index(tmp_path, write_index=True)
    proj_bytes = (tmp_path / ".gloss-project.json").stat().st_size
    assert proj_bytes < 500_000, f".gloss-project.json bloated to {proj_bytes} bytes!"
    assert any(p["n_unique"] == n_rows for p in idx_res["micro_unit_pools"])

    # Two-tier lazy `.gloss.html` export & lossless round-trip via GlossBundle(html_path)
    out_html = tmp_path / "scale_50k.gloss.html"
    exp = export_living_unit(bdir, out_html_path=out_html, project_dir=tmp_path, include_project_crystals=False)
    assert exp["ok"] is True
    assert any("tables/raw.csv" in x for x in exp["lazy_chunk_files"])
    b_html = load_bundle(out_html)
    assert hashlib.sha256(b_html.read_bytes("tables/raw.csv")).hexdigest() == hashlib.sha256(b.read_bytes("tables/raw.csv")).hexdigest()
    vec_html = b_html.load_sparse_feature("targets", "GENE_042")
    assert vec_html is not None and vec_html[42] == pytest.approx(2.5)


def test_repeated_focus_preserves_explicit_rows_and_category_denominators(tmp_path: Path) -> None:
    from gloss_tools.focus import _scan_covariate_clues

    path = _make_minimal_bundle(
        tmp_path / "mixed.gloss", capture_id="mixed", raw_cols=["name", "region"], raw_rows=[],
        entities=[{"name": c, "bindings": [{"table_id": "raw", "column": c}]} for c in ("name", "region")],
    )
    (path / "tables/raw.csv").write_text(
        "_row_id,name,region\n8,C,north\n2,A,south\n8,B, north \n4,D,NA\n5,E,south\n6,F,south\n",
        encoding="utf-8",
    )
    resign_bundle_manifest(path)
    b = load_bundle(path)
    for ids, expected in [({8}, ["B", "C"]), ({1, 2, 6}, ["A", "F"]), ({8}, ["B", "C"])]:
        assert b.resolve_entities_for_rows({"raw": ids})["name"]["values"] == expected
    [clue] = _scan_covariate_clues(b, {"raw": {8}})
    assert (clue["column"], clue["dominant_value"], clue["overall_fraction"]) == ("region", "north", "2/5")
    assert clue["selected_fraction"] == "2/2"
