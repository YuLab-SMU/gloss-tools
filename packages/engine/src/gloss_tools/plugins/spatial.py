"""High-resolution Spatial Transcriptomics (Visium HD) closed-loop domain plugin.

Implements deterministic spatial diagnostics & operators:
  - Spatial fragmentation (`SPATIAL_FRAGMENTATION`: KNN neighborhood purity & Moran's I)
  - Tissue edge low-UMI artifact cluster (`EDGE_UMI_ARTIFACT`)
  - Domain-boundary mixed lineage signal (`BOUNDARY_MIXED_SIGNAL`: 8 um bin spillover vs cell polygons)
  - Spatial autocorrelation p-value inflation (`SPATIAL_AUTOCORRELATION_BIAS`)
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import math
from typing import Any, Callable

from ..bundle import GlossBundle, parse_float, quantile_r7
from .base import (
    DomainPlugin,
    build_spatial_knn,
    compute_morans_i,
    find_first_column,
    make_finding,
)

SX_CANDIDATES = ["tissue_x_um", "tissue_x", "x_um", "pxl_col_in_fullres", "imagecol", "spatial_x", "x"]
SY_CANDIDATES = ["tissue_y_um", "tissue_y", "y_um", "pxl_row_in_fullres", "imagerow", "spatial_y", "y"]
CLUSTER_CANDIDATES = ["spatial_domain", "banksy_domain", "domain", "seurat_clusters", "cluster", "cell_type", "celltype"]
UMI_CANDIDATES = ["nCount_Spatial", "nCount_Spatial.008um", "nCount_RNA", "total_counts", "umi_count", "n_umi", "umi"]


def _find_spatial_table(bundle: GlossBundle) -> dict[str, Any] | None:
    am = bundle.asset_map
    has_polys = bool(bundle.list_polygon_files())
    has_backdrops = bool((am.get("scene") or {}).get("spatial_backdrops"))
    has_sf_layer = any(
        str(l.get("geom") or "").lower() in ("geomsf", "geompolygon", "geomtile", "geomspatial")
        for l in ((am.get("ir") or {}).get("layers") or [])
    )

    for tid in bundle.list_tables():
        if tid.startswith("built_layer") or tid.startswith("bridge_"):
            continue
        cols = bundle.table_columns(tid)
        xcol = find_first_column(cols, SX_CANDIDATES)
        ycol = find_first_column(cols, SY_CANDIDATES)
        ccol = find_first_column(cols, CLUSTER_CANDIDATES)
        if not (xcol and ycol):
            continue
        explicit_spatial_cols = xcol.lower() not in ("x",) or ycol.lower() not in ("y",)
        if explicit_spatial_cols or has_polys or has_backdrops or has_sf_layer:
            return {
                "table_id": tid,
                "x_col": xcol,
                "y_col": ycol,
                "cluster_col": ccol,
                "umi_col": find_first_column(cols, UMI_CANDIDATES),
                "has_polygons": has_polys,
                "has_backdrops": has_backdrops,
            }
    return None


def _compute_spatial_diagnostics_core(bundle: GlossBundle, m: dict[str, Any]) -> dict[str, Any]:
    tid = m["table_id"]
    xcol, ycol = m["x_col"], m["y_col"]
    ccol, ucol = m.get("cluster_col"), m.get("umi_col")
    cols = bundle.table_columns(tid)

    # Identify mutually exclusive lineage marker score columns (e.g. marker_a / marker_b or lineage_*)
    marker_cols = [
        c
        for c in cols
        if any(c.lower().startswith(pref) for pref in ("marker_", "lineage_", "score_"))
        and c.lower() not in ("s.score", "g2m.score", "cc_score")
    ]
    edge_col = find_first_column(cols, ["is_edge", "edge_flag", "tissue_edge"])
    pval_col = find_first_column(cols, ["naive_p_val", "p_val", "p_val_adj"])
    perm_col = find_first_column(cols, ["spatial_perm_p", "perm_p_val", "moran_adjusted_p"])

    req = list(dict.fromkeys([c for c in [xcol, ycol, ccol, ucol, edge_col, pval_col, perm_col, *marker_cols[:4]] if c]))
    data = bundle.load_columns(tid, req)
    if not data:
        return {"available": False}

    raw_x = [parse_float(v) for v in data[xcol]]
    raw_y = [parse_float(v) for v in data[ycol]]
    valid_rows = [i for i in range(len(raw_x)) if raw_x[i] is not None and raw_y[i] is not None]
    if len(valid_rows) < 20:
        return {"available": False}

    xs = [float(raw_x[i]) for i in valid_rows]
    ys = [float(raw_y[i]) for i in valid_rows]
    samp_pos, neighbors = build_spatial_knn(xs, ys, k=6, max_points=10000)
    samp_rows = [valid_rows[p] for p in samp_pos]
    n_s = len(samp_rows)

    out: dict[str, Any] = {
        "available": True,
        "n_observations": len(valid_rows),
        "n_evaluated_knn": n_s,
        "resolution_mode": str((bundle.asset_map.get("ir") or {}).get("spatial_resolution") or ("cell_polygon" if m.get("has_polygons") else "grid_bin")),
    }

    # 1. Spatial fragmentation (cluster neighborhood purity)
    clusters_s: list[str] = []
    if ccol and ccol in data:
        clusters_s = [str(data[ccol][r] or "").strip() for r in samp_rows]
        per_cl_same: dict[str, list[float]] = defaultdict(list)
        boundary_flags: list[bool] = []
        for pos in range(n_s):
            cl = clusters_s[pos]
            nbrs = neighbors[pos]
            if not cl or not nbrs:
                boundary_flags.append(False)
                continue
            same = sum(1 for j in nbrs if clusters_s[j] == cl) / len(nbrs)
            per_cl_same[cl].append(same)
            boundary_flags.append(same <= 0.67)  # >= 2 of 6 neighbors in different domain

        all_purities = [v for vals in per_cl_same.values() for v in vals]
        mean_purity = sum(all_purities) / len(all_purities) if all_purities else 1.0
        cl_purity = {
            cl: round(sum(vs) / len(vs), 4)
            for cl, vs in per_cl_same.items()
            if len(vs) >= 8
        }
        frag_clusters = sorted([cl for cl, p in cl_purity.items() if p < 0.55])
        out["mean_neighborhood_purity"] = round(mean_purity, 4)
        out["cluster_purity"] = cl_purity
        out["fragmented_clusters"] = frag_clusters

        # 2. Edge low-UMI artifact cluster detection
        if ucol and ucol in data:
            umis = [parse_float(data[ucol][r]) for r in samp_rows]
            valid_umis = sorted(u for u in umis if u is not None)
            global_med_umi = quantile_r7(valid_umis, 0.5) if valid_umis else 0.0
            min_x, max_x = min(xs[p] for p in samp_pos), max(xs[p] for p in samp_pos)
            min_y, max_y = min(ys[p] for p in samp_pos), max(ys[p] for p in samp_pos)
            mx_span = max(max_x - min_x, 1e-9)
            my_span = max(max_y - min_y, 1e-9)

            edge_flags: list[bool] = []
            for idx_pos, r_idx in enumerate(samp_rows):
                if edge_col and edge_col in data:
                    edge_flags.append(str(data[edge_col][r_idx] or "").strip().upper() in ("TRUE", "1", "YES"))
                else:
                    px, py = xs[samp_pos[idx_pos]], ys[samp_pos[idx_pos]]
                    near_border = (
                        (px - min_x) / mx_span <= 0.08
                        or (max_x - px) / mx_span <= 0.08
                        or (py - min_y) / my_span <= 0.08
                        or (max_y - py) / my_span <= 0.08
                    )
                    edge_flags.append(near_border)

            edge_artifacts: list[dict[str, Any]] = []
            by_cl_idx: dict[str, list[int]] = defaultdict(list)
            for pos, cl in enumerate(clusters_s):
                if cl:
                    by_cl_idx[cl].append(pos)
            for cl, idxs in by_cl_idx.items():
                if len(idxs) < 8:
                    continue
                efrac = sum(1 for i in idxs if edge_flags[i]) / len(idxs)
                cl_umis = sorted(umis[i] for i in idxs if umis[i] is not None)
                if not cl_umis or global_med_umi <= 0:
                    continue
                cl_med = quantile_r7(cl_umis, 0.5)
                if efrac >= 0.55 and (cl_med / global_med_umi) <= 0.55:
                    edge_artifacts.append(
                        {
                            "cluster": cl,
                            "n_obs": len(idxs),
                            "edge_fraction": round(efrac, 4),
                            "cluster_median_umi": round(cl_med, 2),
                            "global_median_umi": round(global_med_umi, 2),
                            "umi_ratio": round(cl_med / global_med_umi, 4),
                        }
                    )
            out["edge_artifact_clusters"] = edge_artifacts

        # 3. Domain-boundary mixed lineage signal (8 um spillover check)
        # Check pairs of marker columns (or top 2 sparse marker genes)
        pair_vecs: list[tuple[str, list[float]]] = []
        for mc in marker_cols[:2]:
            vals = [parse_float(data[mc][r]) for r in samp_rows]
            if sum(1 for v in vals if v is not None) >= int(0.8 * n_s):
                pair_vecs.append((mc, [float(v or 0.0) for v in vals]))
        if len(pair_vecs) < 2:
            sp_ids = bundle.list_sparse_matrices()
            if sp_ids:
                genes = bundle.sparse_genes(sp_ids[0])[:2]
                for g in genes:
                    full_vec = bundle.load_sparse_feature(sp_ids[0], g)
                    if full_vec and len(full_vec) >= max(samp_rows) + 1:
                        pair_vecs.append((g, [float(full_vec[r]) for r in samp_rows]))

        if len(pair_vecs) >= 2:
            (m1_name, m1_vals), (m2_name, m2_vals) = pair_vecs[0], pair_vecs[1]
            t1 = quantile_r7(sorted(m1_vals), 0.70)
            t2 = quantile_r7(sorted(m2_vals), 0.70)
            t1 = max(t1, 0.5)
            t2 = max(t2, 0.5)
            bnd_tot = bnd_dp = core_tot = core_dp = 0
            for pos in range(n_s):
                is_dp = m1_vals[pos] >= t1 and m2_vals[pos] >= t2
                if boundary_flags[pos]:
                    bnd_tot += 1
                    if is_dp:
                        bnd_dp += 1
                else:
                    core_tot += 1
                    if is_dp:
                        core_dp += 1
            if bnd_tot >= 10 and core_tot >= 10:
                bnd_rate = bnd_dp / bnd_tot
                core_rate = core_dp / core_tot
                out["boundary_double_positive_rate"] = round(bnd_rate, 4)
                out["core_double_positive_rate"] = round(core_rate, 4)
                out["boundary_marker_pair"] = [m1_name, m2_name]

            # Global Moran's I on primary marker for spatial autocorrelation check
            mi = compute_morans_i(m1_vals, neighbors)
            if mi is not None:
                out["morans_i_primary_marker"] = round(mi, 4)

    # Moran's I on UMI or numeric cluster encoding if marker Moran's I not yet computed
    if "morans_i_primary_marker" not in out and ucol and ucol in data:
        u_vals = [float(parse_float(data[ucol][r]) or 0.0) for r in samp_rows]
        mi = compute_morans_i(u_vals, neighbors)
        if mi is not None:
            out["morans_i_umi"] = round(mi, 4)

    # Check if naive unadjusted spatial DE p-values are reported without permutation correction
    has_naive_p = bool(pval_col and pval_col in data)
    has_perm_p = bool(perm_col and perm_col in data)
    out["has_naive_spatial_pval"] = has_naive_p
    out["has_spatial_perm_pval"] = has_perm_p
    return out


class SpatialPlugin(DomainPlugin):
    plugin_id = "spatial"
    display_name = "High-Resolution Spatial Transcriptomics (Visium HD)"
    version = "1.0.0"
    skill_name = "gloss-spatial-loop"
    description = (
        "Deterministic closed-loop diagnostics for Visium HD spatial transcriptomics: spatial fragmentation, "
        "tissue edge low-UMI artifacts, domain-boundary spillover mixing, and spatial autocorrelation p-value inflation."
    )

    def detect(self, bundle: GlossBundle) -> dict[str, Any] | None:
        return _find_spatial_table(bundle)

    def compute_metrics(self, bundle: GlossBundle, match: dict[str, Any] | None = None) -> dict[str, Any]:
        m = match or self.detect(bundle)
        if not m:
            return {}
        core = _compute_spatial_diagnostics_core(bundle, m)
        if not core.get("available"):
            return {}
        out: dict[str, Any] = {
            "n_observations": core["n_observations"],
            "resolution_mode": core["resolution_mode"],
            "mean_neighborhood_purity": core.get("mean_neighborhood_purity"),
            "n_edge_artifact_clusters": len(core.get("edge_artifact_clusters") or []),
            "boundary_double_positive_rate": core.get("boundary_double_positive_rate"),
            "core_double_positive_rate": core.get("core_double_positive_rate"),
            "morans_i": core.get("morans_i_primary_marker", core.get("morans_i_umi")),
            "has_spatial_perm_pval": core.get("has_spatial_perm_pval"),
        }
        return {k: v for k, v in out.items() if v is not None}

    def diagnose(
        self,
        bundle: GlossBundle,
        workspace: dict[str, Any] | None = None,
        match: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        m = match or self.detect(bundle)
        if not m:
            return []
        core = _compute_spatial_diagnostics_core(bundle, m)
        if not core.get("available"):
            return []

        findings: list[dict[str, Any]] = []
        purity = core.get("mean_neighborhood_purity")
        frags = core.get("fragmented_clusters") or []
        if purity is not None and (purity < 0.68 or len(frags) >= 1):
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="SPATIAL_FRAGMENTATION",
                    severity="WARN",
                    summary=(
                        f"Transcriptome-only clusters are spatially fragmented (mean KNN purity={purity:.3f}; "
                        f"salt-and-pepper clusters: {', '.join(frags) if frags else 'multiple'})."
                    ),
                    affected_entities=frags,
                    observed_metrics={
                        "mean_neighborhood_purity": purity,
                        "cluster_purity": core.get("cluster_purity"),
                    },
                    action_code="RUN_SPATIAL_AWARE_CLUSTERING",
                    suggested_methods=[
                        "Run spatially aware clustering (BANKSY lambda=0.2-0.5 or spatial neighbor-augmented PCA)",
                        "Verify mean KNN neighborhood purity rises above 0.78 in child crystal",
                    ],
                )
            )

        edge_arts = core.get("edge_artifact_clusters") or []
        if edge_arts:
            cl_names = [e["cluster"] for e in edge_arts]
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="EDGE_UMI_ARTIFACT",
                    severity="WARN",
                    summary=(
                        f"Cluster(s) {', '.join(cl_names)} concentrate on the tissue border "
                        f"(edge_fraction={edge_arts[0]['edge_fraction']:.1%}) with low UMI "
                        f"({edge_arts[0]['umi_ratio']:.2f}x global median), indicating a technical border artifact."
                    ),
                    affected_entities=cl_names,
                    observed_metrics={"edge_artifact_clusters": edge_arts},
                    action_code="FILTER_LOW_UMI_EDGE_BINS",
                    suggested_methods=[
                        "Filter low-UMI tissue border bins and disclose excluded bin count in child ir.data_funnel",
                        "Re-run spatial domain identification on clean interior tissue",
                    ],
                    required_disclosure="Record excluded edge low-UMI bin counts in child ir.data_funnel",
                )
            )

        bnd_dp = core.get("boundary_double_positive_rate")
        core_dp = core.get("core_double_positive_rate")
        res_mode = core.get("resolution_mode")
        if (
            bnd_dp is not None
            and core_dp is not None
            and res_mode != "cell_polygon"
            and bnd_dp >= 0.15
            and bnd_dp >= max(1.8 * core_dp, core_dp + 0.08)
        ):
            mpair = core.get("boundary_marker_pair") or []
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="BOUNDARY_MIXED_SIGNAL",
                    severity="WARN",
                    summary=(
                        f"Domain-boundary bins show {bnd_dp:.1%} double-positive co-expression of {mpair} "
                        f"vs only {core_dp:.1%} in domain cores — strong signature of 8 um grid cross-cell spillover "
                        "rather than a genuine hybrid cell type."
                    ),
                    affected_entities=mpair,
                    observed_metrics={
                        "boundary_double_positive_rate": bnd_dp,
                        "core_double_positive_rate": core_dp,
                        "marker_pair": mpair,
                        "resolution_mode": res_mode,
                    },
                    action_code="SWITCH_TO_CELL_POLYGONS_OR_DECONV",
                    suggested_methods=[
                        "Load Space Ranger cell segmentation polygons (segmented_outputs) and re-project boundary markers",
                        "Or run RCTD / NNLS spatial deconvolution and link 8 um bins to polygons via ir.entity_bridges",
                    ],
                )
            )

        mi = core.get("morans_i_primary_marker", core.get("morans_i_umi"))
        if mi is not None and mi >= 0.35 and core.get("has_naive_spatial_pval") and not core.get("has_spatial_perm_pval"):
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="SPATIAL_AUTOCORRELATION_BIAS",
                    severity="WARN",
                    summary=(
                        f"Strong spatial autocorrelation (Moran's I={mi:.3f}) with unadjusted naive p-values; "
                        "treating adjacent bins/cells as independent replicates severely inflates statistical significance."
                    ),
                    observed_metrics={"morans_i": mi, "has_spatial_perm_pval": False},
                    action_code="RUN_SPATIAL_PERMUTATION_TEST",
                    suggested_methods=[
                        "Run spatial block/torus permutation test (Spatial Permutation) within the ROI",
                        "Verify multi-resolution concordance (8 um vs 16 um vs segmented cell polygons)",
                    ],
                )
            )

        return findings

    def check_hypothesis(
        self,
        bundle: GlossBundle,
        check_spec: dict[str, Any],
    ) -> dict[str, Any] | None:
        method = str(check_spec.get("method") or "")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        m = self.detect(bundle)
        if not m:
            return None
        core = _compute_spatial_diagnostics_core(bundle, m)
        if method == "boundary_double_positive_check":
            bnd_dp = core.get("boundary_double_positive_rate")
            core_dp = core.get("core_double_positive_rate")
            if bnd_dp is None:
                return {
                    "check_id": check_spec.get("check_id", "CHK-SP-1"),
                    "target_scope": bundle.path.name,
                    "method": method,
                    "verdict": "unmeasured",
                    "observed_result": "Boundary marker pair not measured in spatial crystal.",
                    "verified_at": now,
                }
            expect_hybrid = bool(check_spec.get("expect_true_hybrid", False))
            has_hybrid = bnd_dp >= 0.15 and core.get("resolution_mode") == "cell_polygon"
            verdict = "supports" if (has_hybrid == expect_hybrid) else "refutes"
            return {
                "check_id": check_spec.get("check_id", "CHK-SP-1"),
                "target_scope": bundle.path.name,
                "method": method,
                "verdict": verdict,
                "observed_result": (
                    f"Resolution={core.get('resolution_mode')}: boundary double-positive={bnd_dp:.1%}, "
                    f"core={core_dp:.1%}."
                ),
                "verified_at": now,
            }
        return None

    def _op_spatial_autocorrelation(self, bundle: GlossBundle, args: dict[str, Any]) -> dict[str, Any]:
        m = self.detect(bundle)
        if not m:
            return {"ok": False, "gate_status": "FAIL", "summary": "No spatial table detected."}
        core = _compute_spatial_diagnostics_core(bundle, m)
        return {"ok": bool(core.get("available")), "gate_status": "PASS" if core.get("available") else "WARN", **core}

    def operators(self) -> dict[str, Callable[[GlossBundle, dict[str, Any]], dict[str, Any]]]:
        return {
            "spatial_autocorrelation": self._op_spatial_autocorrelation,
        }
