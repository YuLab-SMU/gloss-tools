"""Unit & integration tests for the Four-Layer Multi-Level Semantic Graph Engine (`semantic_graph.py`)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil

import pytest

from gloss_tools.living_grammar import detect_figure_capabilities
from gloss_tools.living_unit import select_canvas_template_profile
from gloss_tools.semantic_graph import (
    build_graph_digest,
    build_semantic_graph,
    compute_claim_dual_hash,
    export_compact_canvas_graph,
    normalize_entity_token,
    read_semantic_graph,
    search_semantic_graph,
    spearman_rho,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
LIVE_PROJ = REPO_ROOT / "showcase" / "output_cellgemma_live"
CG_PROJ = REPO_ROOT / "showcase" / "output_cellgemma"
NATMED_PROJ = REPO_ROOT / "showcase" / "output_natmed"
COFFEE_PROJ = REPO_ROOT / "showcase" / "output"


def test_canonical_normalization_and_set_unpacking():
    assert normalize_entity_token("CRISPR_KD_MAP2K1\n(35)") == "CRISPR_KD_MAP2K1"
    assert normalize_entity_token("Cluster_A (n=14)") == "Cluster_A"

    g = build_semantic_graph(LIVE_PROJ, write_cache=True, refresh=True)
    nodes = g["nodes"]
    # Normalized entity super-node unifies cg2 (`CRISPR_KD_MAP2K1\n(35)`) and cg4 (`CRISPR_KD_MAP2K1`)
    cond_nid = "ent:condition:CRISPR_KD_MAP2K1"
    assert cond_nid in nodes
    assert "cg2_live_comparecluster" in nodes[cond_nid]["figures_direct"]
    assert "cg4_live_lfc_heatmap" in nodes[cond_nid]["figures_direct"]
    assert any("(35)" in a for a in nodes[cond_nid]["aliases"])

    # Compound `geneID` unpacking creates `expands_to` normalized edge from dotplot -> heatmap/scatter
    exp_edges = [
        e for e in g["edges"]
        if e["rel"] == "expands_to" and e["source"] == "fig:cg2_live_comparecluster"
    ]
    assert len(exp_edges) >= 2
    assert all(e["basis"] == "normalized" for e in exp_edges)


def test_intra_figure_clades_and_network_topology():
    g = build_semantic_graph(LIVE_PROJ, write_cache=False, refresh=True)
    res = read_semantic_graph(g, mode="node", node_id="PHGDH", hops=1)
    assert res["ok"] is True
    co_sibs = {
        (e["target"] if e["source"] == res["node_id"] else e["source"]).split(":")[-1]
        for e in res["edges"]
        if e["rel"] == "co_clustered_with" and e["basis"] == "compiled"
    }
    assert {"ATF4", "TRIB3", "SHMT2"}.issubset(co_sibs)

    net_nbrs = {
        (e["target"] if e["source"] == res["node_id"] else e["source"]).split(":")[-1]
        for e in res["edges"]
        if e["rel"] == "connects_to" and e["basis"] == "compiled"
    }
    assert "L-serine metabolic process" in net_nbrs or "glycine metabolic process" in net_nbrs


def test_anti_collapse_boilerplate_gating(tmp_path: Path):
    """Two unrelated figures sharing ONLY boilerplate tokens (`Control`, `Cluster_1`) must NOT link."""
    def _make_mini_bundle(name: str, unique_genes: list[str]) -> None:
        bdir = tmp_path / f"{name}.gloss"
        (bdir / "tables").mkdir(parents=True)
        (bdir / "scene").mkdir(parents=True)
        rows = ["_row_id,gene,group,val"]
        for idx, g in enumerate(unique_genes, start=1):
            grp = "Control" if idx % 2 == 0 else "Cluster_1"
            rows.append(f"{idx},{g},{grp},{idx * 0.25}")
        (bdir / "tables" / "raw.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
        (bdir / "scene" / "scene.svg").write_text('<svg width="100pt" height="100pt"></svg>', encoding="utf-8")
        am = {
            "schema_version": "1.3.0",
            "capture_id": f"sha256:{name}",
            "page": {"engine": "ggplot", "width_pt": 100, "height_pt": 100},
            "entities": [
                {"entity_role": "gene_symbol", "name": "gene", "bindings": [{"table_id": "raw", "axis": "row", "column": "gene"}]},
                {"entity_role": "group", "name": "group", "bindings": [{"table_id": "raw", "axis": "row", "column": "group"}]},
            ],
            "ir": {"layers": [{"geom": "GeomPoint", "raw_table": "raw", "aes": {"x": "group", "y": "val"}}], "scales": []},
            "scene": {"n_panels": 1, "texts": []},
        }
        (bdir / "asset-map.json").write_text(json.dumps(am), encoding="utf-8")

    _make_mini_bundle("study_alpha", ["GENE_A1", "GENE_A2", "GENE_A3", "GENE_A4", "GENE_A5", "GENE_A6"])
    _make_mini_bundle("study_beta", ["GENE_B1", "GENE_B2", "GENE_B3", "GENE_B4", "GENE_B5", "GENE_B6"])

    g = build_semantic_graph(tmp_path, write_cache=True, refresh=True)
    fig_links = [e for e in g["edges"] if e["rel"] in ("shares_domain", "expands_to", "derived_from")]
    assert fig_links == [], f"Boilerplate tokens falsely collapsed unrelated figures: {fig_links}"


def test_cross_figure_variable_bridges_and_sign_flip_radar():
    assert spearman_rho([1, 2, 3, 4, 5], [2, 4, 6, 8, 10]) == pytest.approx(1.0)
    assert spearman_rho([1, 2, 3, 4, 5], [10, 8, 6, 4, 2]) == pytest.approx(-1.0)

    g_live = build_semantic_graph(LIVE_PROJ, write_cache=False, refresh=True)
    flips = g_live["sign_flip_alerts"]
    assert any(
        f["entity"] == "DDIT3"
        and {f["fig_a"], f["fig_b"]} == {"cg1_live_residual_scatter", "cg4_live_lfc_heatmap"}
        and f["basis"] == "computed"
        for f in flips
    )
    # Deduplicated: no duplicate (entity_key, fig_a.var_a, fig_b.var_b)
    keys = [(f["entity_key"], tuple(sorted([f"{f['fig_a']}.{f['var_a']}", f"{f['fig_b']}.{f['var_b']}"]))) for f in flips]
    assert len(keys) == len(set(keys))

    # Coffee ops inverse-unit covariates (rating_change_pct vs wait_z) must appear in variable_bridges, NOT false sign_flip alerts
    g_coffee = build_semantic_graph(COFFEE_PROJ, write_cache=False, refresh=True)
    assert len(g_coffee["variable_bridges"]) >= 1
    assert g_coffee["sign_flip_alerts"] == []


def test_dual_hash_staleness_and_zero_false_fresh():
    # Prose typo/punctuation polish must NOT alter `substantive_sig`
    h_orig = compute_claim_dual_hash(
        "fig2_store_promo",
        "HYP-1",
        "FDR < 0.05 yields 184 genes with median LFC -0.063.",
        ["sha256:old_cap"],
    )
    h_polished = compute_claim_dual_hash(
        "fig2_store_promo",
        "HYP-1",
        "经过文字润色后，FDR < 0.05 共检出 184 个基因（中位 LFC 为 -0.063）！",
        ["sha256:old_cap"],
    )
    assert h_orig["anchor_hash"] == h_polished["anchor_hash"]
    assert h_orig["substantive_sig"] == h_polished["substantive_sig"]

    # Substantive quantitative update OR re-verification against a new capture_id MUST change `substantive_sig`
    h_reverified = compute_claim_dual_hash(
        "fig2_store_promo",
        "HYP-1",
        "FDR < 0.05 yields 192 genes with median LFC -0.063.",
        ["sha256:new_cap"],
    )
    assert h_reverified["substantive_sig"] != h_orig["substantive_sig"]

    # Real project check: `fig2_store_promo -> fig2_store_promo_v2` flags stale hypotheses;
    # `cg2 (dotplot) -> cg3 (cnetplot)` distinct downstream charts must NOT trigger false staleness!
    g_coffee = build_semantic_graph(COFFEE_PROJ, write_cache=False, refresh=True)
    assert len(g_coffee["stale_hypotheses"]) >= 1
    assert all(sh["changed_by_figure"] == "fig2_store_promo_v2" for sh in g_coffee["stale_hypotheses"])

    g_live = build_semantic_graph(LIVE_PROJ, write_cache=False, refresh=True)
    assert g_live["stale_hypotheses"] == []


def test_disposable_sqlite_wal_cache_and_bilingual_bm25(tmp_path: Path):
    # Copy a small showcase to tmp_path so cache deletion is isolated
    dst = tmp_path / "proj"
    dst.mkdir()
    for p in LIVE_PROJ.glob("*.gloss*"):
        if p.is_dir():
            shutil.copytree(p, dst / p.name)

    g1 = build_semantic_graph(dst, write_cache=True, refresh=True)
    cache_db = dst / ".gloss-cache" / "semantic-graph.sqlite"
    assert cache_db.is_file()

    g2 = build_semantic_graph(dst, write_cache=True, refresh=False)
    assert g2.get("cache_hit") is True
    assert g2["stats"] == g1["stats"]

    # Deleting disposable cache rebuilds identically
    shutil.rmtree(dst / ".gloss-cache")
    g3 = build_semantic_graph(dst, write_cache=True, refresh=False)
    assert g3["stats"] == g1["stats"]

    # Bilingual CJK 2-char & short ASCII BM25+ search
    hits_hm = search_semantic_graph(g3, "热图")
    assert hits_hm and hits_hm[0]["node_id"] == "fig:cg4_live_lfc_heatmap"
    hits_sf = search_semantic_graph(g3, "反转")
    assert hits_sf and hits_sf[0]["kind"] == "sign_flip_alert"
    hits_go = search_semantic_graph(g3, "GO")
    assert len(hits_go) >= 1

    # Digest strictly respects <= 350 token ceiling & compact canvas graph stays lean
    dig = build_graph_digest(dst, max_tokens=350)
    assert dig["ok"] is True
    assert dig["estimated_tokens"] <= 350
    assert "<gloss_graph_digest>" in dig["digest"]

    compact = export_compact_canvas_graph(g3)
    assert len(json.dumps(compact, ensure_ascii=False).encode("utf-8")) < 150_000


def test_membership_is_scoped_to_set_row_and_literal_binding(tmp_path: Path):
    bundle = tmp_path / "sets.gloss"
    (bundle / "tables").mkdir(parents=True)
    (bundle / "scene").mkdir()
    (bundle / "scene/scene.svg").write_text('<svg width="100pt" height="100pt"></svg>')
    (bundle / "tables/raw.csv").write_text(
        "_row_id,Cluster,Description,geneID,proteins,gene_id,p.adjust\n"
        "6,X,Term,A/B/A/NA,P+Q,101,0.05\n"
        "11,Y,Term,B/C,R+S,102,0.03\n"
        "20,Y,Term,B/C,P+Q,103,0.01\n"
    )
    (bundle / "tables/second.csv").write_text("_row_id,Description,items2\n6,Term,Z|Y\n")
    fields = [("raw", "geneID", "/"), ("raw", "proteins", "+"), ("second", "items2", "|")]
    (bundle / "asset-map.json").write_text(json.dumps({
        "schema_version": "1.3.0", "capture_id": "sha256:demo",
        "page": {"engine": "ggplot", "width_pt": 100, "height_pt": 100},
        "entities": [
            {"entity_role": "feature", "name": col,
             "bindings": [{"table_id": tid, "column": col, "axis": "row", "delimiter": delim}]}
            for tid, col, delim in fields
        ],
    }))
    graph = build_semantic_graph(tmp_path, write_cache=False)
    compact = export_compact_canvas_graph(graph)
    sets = compact["sets_by_id"]
    assert len(sets) == 7
    assert not any(item["column"] == "gene_id" for item in sets.values())
    by_row = {(s["table_id"], s["column"], s["row_id"]): s["members"] for s in sets.values()}
    assert by_row["raw", "geneID", "6"] == ["A", "B"]
    assert by_row["raw", "geneID", "11"] == ["B", "C"]
    assert by_row["raw", "proteins", "6"] == ["P", "Q"]
    assert by_row["second", "items2", "6"] == ["Z", "Y"]
    origins = [sets[x["set_id"]] for x in compact["member_to_sets"]["B"]]
    assert [(s["condition"], s["row_id"]) for s in origins] == [("X", "6"), ("Y", "11"), ("Y", "20")]
    assert "ent:feature:P+Q" not in graph["nodes"]
    assert "p_adjust" not in graph["nodes"]["ent:feature:B"]
    caps = detect_figure_capabilities(bundle, include_entity_tokens=True)
    assert caps["has_member_sets"]
    assert {"A", "B", "C", "P", "Q", "Z", "Y"} <= caps["_entity_tokens"]
    assert "A/B/A/NA" not in caps["_entity_tokens"]
    assert select_canvas_template_profile({"capabilities": {"has_member_sets": True}}) == "lite-accel"
    for key in ("evidence", "hypotheses"):
        assert select_canvas_template_profile({"workspace": {key: [{"title": "one"}]}}) == "lite-accel"
