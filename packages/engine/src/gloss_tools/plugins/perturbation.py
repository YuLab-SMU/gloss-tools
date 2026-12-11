"""Genome-scale Perturb-seq closed-loop domain plugin.

Implements deterministic single-cell & combinatorial CRISPR perturbation diagnostics:
  - Escaper cell detection (`ESCAPER_CELLS_DETECTED`: Mixscape NP fraction or ctrl-overlap)
  - Cell cycle confounding (`CELL_CYCLE_CONFOUNDING`: embedding-axis correlation with S/G2M scores)
  - Non-additive genetic interaction / synergy (`NON_ADDITIVE_SYNERGY`: |delta_AB - (delta_A + delta_B)|)
  - Low cell-count variance warning (`LOW_CELL_COUNT_PERTURB`: n_cells < 30)
  - Single-sgRNA off-target bias (`SINGLE_GUIDE_BIAS`: dominance or discordant guide direction)
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import math
from typing import Any, Callable

from ..bundle import GlossBundle, parse_float, quantile_r7
from .base import (
    DomainPlugin,
    find_first_column,
    make_finding,
    robust_mad,
    spearman_corr,
)

PERT_COL_CANDIDATES = ["perturbation", "condition", "gene_target", "target_gene", "pert_id", "combo", "crispr_target"]
GUIDE_COL_CANDIDATES = ["guide_identity", "guide_id", "sgrna", "sgRNA", "guide", "grna"]
MIXSCAPE_COL_CANDIDATES = ["mixscape_class", "mixscape_class.global", "pert_status", "is_escaper"]
SCORE_COL_CANDIDATES = ["perturb_score", "mixscape_score", "target_expr", "target_activation", "effect_size", "lfc", "gi_score"]
CC_COL_CANDIDATES = ["G2M.Score", "S.Score", "cc_score", "cell_cycle_score", "g2m_score", "s_score"]
EMBED_X_CANDIDATES = ["UMAP_1", "umap_1", "PC_1", "pc_1", "x"]
EMBED_Y_CANDIDATES = ["UMAP_2", "umap_2", "PC_2", "pc_2", "y"]
CTRL_TOKENS = {"ctrl", "control", "nt", "non-targeting", "nontargeting", "ntc", "unperturbed", "scramble"}


def _is_ctrl(label: str) -> bool:
    s = label.strip().lower()
    return s in CTRL_TOKENS or s.startswith("ctrl") or s.startswith("nt_") or s.startswith("non-targeting")


def _find_pert_tables(bundle: GlossBundle) -> dict[str, Any]:
    """Identify primary cell-level perturbation table and/or epistasis summary table."""
    cell_tid: str | None = None
    summary_tid: str | None = None
    for tid in bundle.list_tables():
        if tid.startswith("built_layer") or tid.startswith("bridge_"):
            continue
        cols = bundle.table_columns(tid)
        pcol = find_first_column(cols, PERT_COL_CANDIDATES)
        if not pcol:
            continue
        has_gi = bool(find_first_column(cols, ["gi_residual", "epistasis_residual", "additive_expected", "gi_score"]))
        has_ncells = bool(find_first_column(cols, ["n_cells", "cell_count"]))
        if has_gi or (has_ncells and summary_tid is None):
            summary_tid = tid
        if cell_tid is None and not has_gi:
            cell_tid = tid
    return {"cell_table": cell_tid, "summary_table": summary_tid}


def _scan_escapers(bundle: GlossBundle, tid: str) -> dict[str, Any]:
    cols = bundle.table_columns(tid)
    pcol = find_first_column(cols, PERT_COL_CANDIDATES)
    if not pcol:
        return {"available": False}

    mcol = find_first_column(cols, MIXSCAPE_COL_CANDIDATES)
    scol = find_first_column(cols, SCORE_COL_CANDIDATES)
    req_cols = [pcol] + ([mcol] if mcol else []) + ([scol] if scol else [])
    data = bundle.load_columns(tid, req_cols)
    if not data:
        return {"available": False}

    perts = [str(v or "").strip() for v in data[pcol]]
    n_rows = len(perts)
    if n_rows < 20:
        return {"available": False}

    per_pert_escaper: dict[str, float] = {}
    overall_perturbed = 0
    overall_escapers = 0
    method_used = "none"

    if mcol and mcol in data:
        method_used = "mixscape_class"
        mvals = [str(v or "").strip().lower() for v in data[mcol]]
        tot_by_p: Counter[str] = Counter()
        np_by_p: Counter[str] = Counter()
        for p, mv in zip(perts, mvals):
            if not p or _is_ctrl(p):
                continue
            tot_by_p[p] += 1
            if mv in ("np", "non-perturbed", "escaper", "true", "unperturbed"):
                np_by_p[p] += 1
        for p, cnt in tot_by_p.items():
            if cnt >= 10:
                frac = np_by_p[p] / cnt
                per_pert_escaper[p] = round(frac, 4)
                overall_perturbed += cnt
                overall_escapers += np_by_p[p]
    elif scol and scol in data:
        method_used = "ctrl_overlap"
        svals = [parse_float(v) for v in data[scol]]
        ctrl_vals = [svals[i] for i in range(n_rows) if _is_ctrl(perts[i]) and svals[i] is not None]
        if len(ctrl_vals) >= 10:
            c_med, c_mad = robust_mad(ctrl_vals)
            band = max(1.5 * c_mad, 0.25)
            by_p: dict[str, list[float]] = defaultdict(list)
            for i in range(n_rows):
                if perts[i] and not _is_ctrl(perts[i]) and svals[i] is not None:
                    by_p[perts[i]].append(float(svals[i]))
            for p, vals in by_p.items():
                if len(vals) < 10:
                    continue
                p_med = quantile_r7(sorted(vals), 0.5)
                if abs(p_med - c_med) < band * 0.5:
                    # weak perturbation overall, still check overlap against active tail
                    esc = sum(1 for v in vals if abs(v - c_med) <= band)
                else:
                    esc = sum(1 for v in vals if abs(v - c_med) <= band)
                frac = esc / len(vals)
                per_pert_escaper[p] = round(frac, 4)
                overall_perturbed += len(vals)
                overall_escapers += esc

    # Also inspect compact sparse feature sidecar if present and no explicit score/mixscape column triggered
    if not per_pert_escaper:
        sp_ids = bundle.list_sparse_matrices()
        if sp_ids:
            sp_id = sp_ids[0]
            genes = set(bundle.sparse_genes(sp_id))
            ctrl_idx = [i for i, p in enumerate(perts) if _is_ctrl(p)]
            by_p_idx: dict[str, list[int]] = defaultdict(list)
            for i, p in enumerate(perts):
                if p and not _is_ctrl(p):
                    by_p_idx[p].append(i)
            for p, idxs in by_p_idx.items():
                target_g = p.split("+")[0].strip()
                if target_g not in genes or len(idxs) < 10 or len(ctrl_idx) < 10:
                    continue
                vec = bundle.load_sparse_feature(sp_id, target_g)
                if not vec:
                    continue
                c_vals = [vec[i] for i in ctrl_idx if i < len(vec)]
                p_vals = [vec[i] for i in idxs if i < len(vec)]
                c_med, c_mad = robust_mad(c_vals)
                band = max(1.5 * c_mad, 0.25)
                esc = sum(1 for v in p_vals if abs(v - c_med) <= band)
                frac = esc / len(p_vals)
                per_pert_escaper[p] = round(frac, 4)
                overall_perturbed += len(p_vals)
                overall_escapers += esc
                method_used = f"sparse_target_expr:{sp_id}"

    if overall_perturbed == 0:
        return {"available": False}

    mean_esc = overall_escapers / overall_perturbed
    flagged = sorted(
        [(p, f) for p, f in per_pert_escaper.items() if f >= 0.20],
        key=lambda kv: kv[1],
        reverse=True,
    )
    return {
        "available": True,
        "method": method_used,
        "n_perturbed_cells": overall_perturbed,
        "n_escaper_cells": overall_escapers,
        "mean_escaper_fraction": round(mean_esc, 4),
        "flagged_perturbations": [{"perturbation": p, "escaper_fraction": f} for p, f in flagged[:20]],
    }


def _scan_cell_cycle(bundle: GlossBundle, tid: str) -> dict[str, Any]:
    cols = bundle.table_columns(tid)
    cc_cols = [c for c in cols if c.lower() in {x.lower() for x in CC_COL_CANDIDATES}]
    ex_col = find_first_column(cols, EMBED_X_CANDIDATES)
    ey_col = find_first_column(cols, EMBED_Y_CANDIDATES)
    if not cc_cols or not (ex_col or ey_col):
        return {"available": False}

    req = list(dict.fromkeys(cc_cols + [c for c in (ex_col, ey_col) if c]))
    data = bundle.load_columns(tid, req)
    if not data:
        return {"available": False}

    # Subsample evenly to at most 8,000 cells for fast deterministic Spearman
    n = len(data[req[0]])
    step = max(1, n // 8000)
    idx = list(range(0, n, step))

    best_abs_rho = 0.0
    best_pair: dict[str, Any] = {}
    for cc in cc_cols:
        cc_v = [parse_float(data[cc][i]) for i in idx]
        for ax in [c for c in (ex_col, ey_col) if c]:
            ax_v = [parse_float(data[ax][i]) for i in idx]
            xs, ys = [], []
            for a, b in zip(cc_v, ax_v):
                if a is not None and b is not None:
                    xs.append(a)
                    ys.append(b)
            rho = spearman_corr(xs, ys)
            if rho is not None and abs(rho) > best_abs_rho:
                best_abs_rho = abs(rho)
                best_pair = {"cc_column": cc, "embed_axis": ax, "spearman_rho": round(rho, 4), "n": len(xs)}

    if not best_pair:
        return {"available": False}
    return {"available": True, "max_abs_rho": round(best_abs_rho, 4), **best_pair}


def _scan_guide_concordance(bundle: GlossBundle, tid: str) -> dict[str, Any]:
    cols = bundle.table_columns(tid)
    pcol = find_first_column(cols, PERT_COL_CANDIDATES)
    gcol = find_first_column(cols, GUIDE_COL_CANDIDATES)
    scol = find_first_column(cols, SCORE_COL_CANDIDATES)
    if not pcol or not gcol:
        return {"available": False}

    req = [pcol, gcol] + ([scol] if scol else [])
    data = bundle.load_columns(tid, req)
    if not data:
        return {"available": False}

    perts = [str(v or "").strip() for v in data[pcol]]
    guides = [str(v or "").strip() for v in data[gcol]]
    scores = [parse_float(v) for v in data[scol]] if scol and scol in data else [None] * len(perts)

    # Ctrl baseline score
    ctrl_scores = [scores[i] for i in range(len(perts)) if _is_ctrl(perts[i]) and scores[i] is not None]
    ctrl_med = quantile_r7(sorted(ctrl_scores), 0.5) if ctrl_scores else 0.0

    by_pert_guide: dict[str, dict[str, list[float | None]]] = defaultdict(lambda: defaultdict(list))
    for p, g, s in zip(perts, guides, scores):
        if not p or not g or _is_ctrl(p):
            continue
        by_pert_guide[p][g].append(s)

    biased: list[dict[str, Any]] = []
    tested = 0
    concordant = 0
    for p, gmap in by_pert_guide.items():
        if len(gmap) < 2:
            continue
        tested += 1
        counts = {g: len(vs) for g, vs in gmap.items()}
        tot = sum(counts.values())
        if tot < 10:
            continue
        top_g, top_cnt = max(counts.items(), key=lambda kv: kv[1])
        dom_frac = top_cnt / tot

        # Compare guide-level shifts vs ctrl_med
        guide_shifts: dict[str, float] = {}
        for g, vs in gmap.items():
            fvs = [float(v) for v in vs if v is not None]
            if len(fvs) >= 3:
                guide_shifts[g] = round(quantile_r7(sorted(fvs), 0.5) - ctrl_med, 4)

        discordant = False
        reason = ""
        if len(guide_shifts) >= 2:
            vals = list(guide_shifts.values())
            max_abs = max(abs(v) for v in vals)
            min_abs = min(abs(v) for v in vals)
            # Discordant if one guide drives strong phenotype while sibling guide is near zero or opposite sign
            if max_abs >= 0.8 and (
                (min(vals) < -0.25 and max(vals) > 0.25) or (min_abs / max(max_abs, 1e-9) < 0.20)
            ):
                discordant = True
                reason = "discordant_guide_effects"

        if not discordant and dom_frac >= 0.80:
            discordant = True
            reason = "single_guide_cell_dominance"

        if discordant:
            biased.append(
                {
                    "perturbation": p,
                    "reason": reason,
                    "dominant_guide": top_g,
                    "dominant_fraction": round(dom_frac, 4),
                    "guide_shifts": guide_shifts,
                    "guide_counts": counts,
                }
            )
        else:
            concordant += 1

    return {
        "available": tested > 0,
        "n_multi_guide_perturbations": tested,
        "concordance_rate": round(concordant / tested, 4) if tested > 0 else None,
        "biased_perturbations": biased,
    }


def _scan_epistasis(bundle: GlossBundle, tid: str) -> dict[str, Any]:
    cols = bundle.table_columns(tid)
    pcol = find_first_column(cols, PERT_COL_CANDIDATES)
    if not pcol:
        return {"available": False}

    gi_col = find_first_column(cols, ["gi_residual", "epistasis_residual", "gi_score", "non_additive_residual"])
    obs_col = find_first_column(cols, ["obs_effect", "observed_effect", "effect_size", "perturb_score", "lfc"])
    exp_col = find_first_column(cols, ["additive_expected", "expected_effect"])

    req = [pcol] + [c for c in (gi_col, obs_col, exp_col) if c]
    data = bundle.load_columns(tid, list(dict.fromkeys(req)))
    if not data:
        return {"available": False}

    perts = [str(v or "").strip() for v in data[pcol]]
    synergies: list[dict[str, Any]] = []

    if gi_col and gi_col in data:
        gvals = [parse_float(v) for v in data[gi_col]]
        by_p: dict[str, list[float]] = defaultdict(list)
        for p, gv in zip(perts, gvals):
            if "+" in p and gv is not None:
                by_p[p].append(gv)
        meds = {p: quantile_r7(sorted(vs), 0.5) for p, vs in by_p.items() if vs}
        if meds:
            m_all, mad_all = robust_mad(list(meds.values()))
            scale = mad_all if mad_all > 1e-6 else 0.5
            for p, val in sorted(meds.items(), key=lambda kv: abs(kv[1]), reverse=True):
                rz = (val - m_all) / scale
                if abs(val) >= 0.6 and abs(rz) >= 2.0:
                    synergies.append({"perturbation": p, "gi_residual": round(val, 4), "robust_z": round(rz, 3)})
    elif obs_col and obs_col in data:
        # Compute single-gene baseline effects vs A+B double perturbation observed effects directly
        ovals = [parse_float(v) for v in data[obs_col]]
        ctrl_vals = [ovals[i] for i in range(len(perts)) if _is_ctrl(perts[i]) and ovals[i] is not None]
        ctrl_med = quantile_r7(sorted(ctrl_vals), 0.5) if ctrl_vals else 0.0
        by_p: dict[str, list[float]] = defaultdict(list)
        for p, ov in zip(perts, ovals):
            if p and not _is_ctrl(p) and ov is not None:
                by_p[p].append(ov - ctrl_med)
        single_eff = {p: quantile_r7(sorted(vs), 0.5) for p, vs in by_p.items() if "+" not in p and vs}
        combo_resids: dict[str, tuple[float, float, float]] = {}
        for p, vs in by_p.items():
            if "+" not in p or not vs:
                continue
            parts = [x.strip() for x in p.split("+") if x.strip()]
            if len(parts) == 2 and parts[0] in single_eff and parts[1] in single_eff:
                obs_m = quantile_r7(sorted(vs), 0.5)
                exp_m = single_eff[parts[0]] + single_eff[parts[1]]
                combo_resids[p] = (obs_m, exp_m, obs_m - exp_m)
        if combo_resids:
            res_vals = [v[2] for v in combo_resids.values()]
            m_all, mad_all = robust_mad(res_vals)
            scale = mad_all if mad_all > 1e-6 else 0.5
            for p, (obs_m, exp_m, resid) in sorted(combo_resids.items(), key=lambda kv: abs(kv[1][2]), reverse=True):
                # Null hypothesis of linear additivity is gi_residual == 0 (never center by m_all on small candidate panels!)
                if len(combo_resids) >= 12:
                    rz = (resid - m_all) / scale
                    is_hit = abs(resid) >= 0.6 and abs(rz) >= 2.0
                else:
                    rz = resid / max(abs(exp_m) * 0.25, 0.35)
                    is_hit = abs(resid) >= max(0.55, 0.28 * abs(exp_m))
                if is_hit:
                    synergies.append(
                        {
                            "perturbation": p,
                            "observed_effect": round(obs_m, 4),
                            "additive_expected": round(exp_m, 4),
                            "gi_residual": round(resid, 4),
                            "robust_z": round(rz, 3),
                        }
                    )

    return {"available": bool(synergies), "n_synergy_hits": len(synergies), "synergies": synergies[:15]}


class PerturbationPlugin(DomainPlugin):
    plugin_id = "perturbation"
    display_name = "Genome-Scale Cell Perturbation (Perturb-seq)"
    version = "1.0.0"
    skill_name = "gloss-perturbation-loop"
    description = (
        "Deterministic closed-loop diagnostics for Perturb-seq: escaper cells, cell-cycle confounding, "
        "non-additive genetic interaction synergy, low cell counts, and single-sgRNA off-target bias."
    )

    def detect(self, bundle: GlossBundle) -> dict[str, Any] | None:
        tbls = _find_pert_tables(bundle)
        if not tbls["cell_table"] and not tbls["summary_table"]:
            return None
        # Confirm it's genuinely a perturbation dataset (not a generic clinical treatment table)
        primary = tbls["cell_table"] or tbls["summary_table"]
        assert primary is not None
        cols_lower = {c.lower() for c in bundle.table_columns(primary)}
        strong_markers = {
            "perturbation",
            "guide_identity",
            "sgrna",
            "guide_id",
            "mixscape_class",
            "mixscape_class.global",
            "perturb_score",
            "gi_residual",
            "epistasis_residual",
            "gi_score",
            "g2m.score",
            "s.score",
        }
        if cols_lower & strong_markers:
            return tbls
        # Check if `condition` has combinatorial `A+B` or `ctrl` + sparse matrix
        if "condition" in cols_lower and bundle.list_sparse_matrices():
            return tbls
        return None

    def compute_metrics(self, bundle: GlossBundle, match: dict[str, Any] | None = None) -> dict[str, Any]:
        m = match or self.detect(bundle)
        if not m:
            return {}
        ctid = m.get("cell_table")
        stid = m.get("summary_table")
        metrics: dict[str, Any] = {}
        if ctid:
            esc = _scan_escapers(bundle, ctid)
            if esc.get("available"):
                metrics["mean_escaper_fraction"] = esc["mean_escaper_fraction"]
                metrics["n_escaper_flagged_perts"] = len(esc["flagged_perturbations"])
            cc = _scan_cell_cycle(bundle, ctid)
            if cc.get("available"):
                metrics["cell_cycle_max_abs_rho"] = cc["max_abs_rho"]
            gc = _scan_guide_concordance(bundle, ctid)
            if gc.get("available"):
                metrics["guide_concordance_rate"] = gc["concordance_rate"]
                metrics["n_guide_biased_perts"] = len(gc["biased_perturbations"])
        epi_tid = stid or ctid
        if epi_tid:
            epi = _scan_epistasis(bundle, epi_tid)
            metrics["n_non_additive_hits"] = epi.get("n_synergy_hits", 0)
        return metrics

    def diagnose(
        self,
        bundle: GlossBundle,
        workspace: dict[str, Any] | None = None,
        match: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        m = match or self.detect(bundle)
        if not m:
            return []
        ctid = m.get("cell_table")
        stid = m.get("summary_table")
        findings: list[dict[str, Any]] = []

        if ctid:
            # 1. Escaper cells
            esc = _scan_escapers(bundle, ctid)
            has_severe_single = any(x["escaper_fraction"] >= 0.25 for x in (esc.get("flagged_perturbations") or []))
            if esc.get("available") and (
                esc["mean_escaper_fraction"] >= 0.15 or has_severe_single or len(esc["flagged_perturbations"]) >= 2
            ):
                flagged_names = [x["perturbation"] for x in esc["flagged_perturbations"]]
                findings.append(
                    make_finding(
                        plugin_id=self.plugin_id,
                        code="ESCAPER_CELLS_DETECTED",
                        severity="WARN",
                        summary=(
                            f"Detected high non-perturbed escaper cell fraction (mean={esc['mean_escaper_fraction']:.1%}; "
                            f"{len(flagged_names)} perturbations >=20% escapers via {esc['method']}). "
                            "Unfiltered escapers dilute true perturbation effect sizes."
                        ),
                        affected_entities=flagged_names,
                        observed_metrics=esc,
                        action_code="RUN_MIXSCAPE_AND_FILTER_ESCAPERS",
                        suggested_methods=[
                            "Run Seurat::CalcPerturbSig() + RunMixscape() to classify KO/activated vs NP escapers",
                            "Remove NP escapers and disclose removed cell counts in child ir.data_funnel",
                        ],
                        required_disclosure="Record exact removed escaper counts in child ir.data_funnel",
                    )
                )

            # 2. Cell cycle confounding
            cc = _scan_cell_cycle(bundle, ctid)
            if cc.get("available") and cc["max_abs_rho"] >= 0.35:
                findings.append(
                    make_finding(
                        plugin_id=self.plugin_id,
                        code="CELL_CYCLE_CONFOUNDING",
                        severity="WARN",
                        summary=(
                            f"Primary embedding axis '{cc['embed_axis']}' is strongly confounded by cell-cycle score "
                            f"'{cc['cc_column']}' (Spearman rho={cc['spearman_rho']}, |rho|>=0.35)."
                        ),
                        observed_metrics=cc,
                        action_code="REGRESS_CELL_CYCLE_AND_REEMBED",
                        suggested_methods=[
                            "Score S.Score & G2M.Score via CellCycleScoring() and regress out in ScaleData()/SCTransform()",
                            "Recompute PCA/UMAP and verify |rho| drops below 0.20 in child crystal",
                        ],
                    )
                )

            # 3. Low cell count perturbations
            cols = bundle.table_columns(ctid)
            pcol = find_first_column(cols, PERT_COL_CANDIDATES)
            if pcol:
                pvals = [str(v or "").strip() for v in (bundle.load_columns(ctid, [pcol]) or {}).get(pcol, [])]
                cnt = Counter(p for p in pvals if p and not _is_ctrl(p))
                low_perts = sorted([(p, n) for p, n in cnt.items() if n < 30], key=lambda kv: kv[1])
                if low_perts:
                    findings.append(
                        make_finding(
                            plugin_id=self.plugin_id,
                            code="LOW_CELL_COUNT_PERTURB",
                            severity="WARN",
                            summary=(
                                f"{len(low_perts)} perturbation group(s) have <30 effective cells "
                                f"(lowest: {low_perts[0][0]} n={low_perts[0][1]}), inflating differential/epistasis variance."
                            ),
                            affected_entities=[p for p, _ in low_perts],
                            observed_metrics={"low_count_groups": [{"perturbation": p, "n_cells": n} for p, n in low_perts[:15]]},
                            action_code="BOOTSTRAP_CI_AND_MIN_CELL_GATE",
                            suggested_methods=[
                                "Compute bootstrap confidence intervals for small-N combinations",
                                "Apply min_cells >= 30 sensitivity filter and disclose excluded groups in ir.data_funnel",
                            ],
                        )
                    )

            # 4. Single-sgRNA off-target bias
            gc = _scan_guide_concordance(bundle, ctid)
            if gc.get("available") and gc["biased_perturbations"]:
                b_names = [x["perturbation"] for x in gc["biased_perturbations"]]
                findings.append(
                    make_finding(
                        plugin_id=self.plugin_id,
                        code="SINGLE_GUIDE_BIAS",
                        severity="WARN",
                        summary=(
                            f"{len(b_names)} perturbation(s) exhibit single-sgRNA off-target bias or discordant sibling guides: "
                            f"{', '.join(b_names[:6])} (guide concordance={gc['concordance_rate']})."
                        ),
                        affected_entities=b_names,
                        observed_metrics=gc,
                        action_code="SPLIT_BY_SGRNA_AND_DROP_OFFTARGET",
                        suggested_methods=[
                            "Evaluate effect size separately per guide_identity",
                            "Reject combinations driven solely by a single discordant sgRNA as putative off-target artifacts",
                        ],
                    )
                )

        # 5. Non-additive synergy / genetic interaction discovery
        epi_tid = stid or ctid
        if epi_tid:
            # Skip nominating synergy as an unexplored alert if already on final guide-validated GI model
            epi_stage = str((bundle.asset_map.get("ir") or {}).get("analysis_stage") or "")
            epi = _scan_epistasis(bundle, epi_tid)
            if epi.get("available") and epi_stage not in ("epistasis_validated", "final_guide_validated"):
                s_names = [x["perturbation"] for x in epi["synergies"]]
                findings.append(
                    make_finding(
                        plugin_id=self.plugin_id,
                        code="NON_ADDITIVE_SYNERGY",
                        severity="INFO",
                        summary=(
                            f"Detected {len(s_names)} combinatorial perturbation(s) deviating significantly from linear "
                            f"additivity (delta_AB != delta_A + delta_B): {', '.join(s_names[:6])}."
                        ),
                        affected_entities=s_names,
                        observed_metrics=epi,
                        action_code="FIT_GENETIC_INTERACTION_MODEL",
                        suggested_methods=[
                            "Fit linear-additive vs synergistic genetic interaction (GI) model and decompose gene modules",
                            "Verify candidate synergies for single-sgRNA concordance and cell count >= 30",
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
        tbls = _find_pert_tables(bundle)
        ctid = str(check_spec.get("table_id") or tbls.get("cell_table") or "")

        if method == "single_guide_concordance_check":
            if not ctid:
                return None
            gc = _scan_guide_concordance(bundle, ctid)
            target = str(check_spec.get("perturbation") or "")
            if not gc.get("available"):
                return {
                    "check_id": check_spec.get("check_id", "CHK-PERT-SG"),
                    "target_scope": f"{bundle.path.name}:{ctid}",
                    "method": method,
                    "verdict": "unmeasured",
                    "observed_result": "No multi-sgRNA guide_identity metadata available in bundle.",
                    "verified_at": now,
                }
            biased_map = {x["perturbation"]: x for x in gc["biased_perturbations"]}
            if target:
                hit = biased_map.get(target)
                expect_offtarget = bool(check_spec.get("expect_offtarget", False))
                if hit:
                    verdict = "supports" if expect_offtarget else "refutes"
                    obs = f"Perturbation '{target}' FAILED guide concordance ({hit['reason']}: {hit['guide_shifts']})."
                else:
                    verdict = "refutes" if expect_offtarget else "supports"
                    obs = f"Perturbation '{target}' PASSED multi-guide concordance across sibling sgRNAs."
            else:
                verdict = "supports" if (gc.get("concordance_rate") or 0.0) >= 0.80 else "refutes"
                obs = f"Overall guide concordance={gc.get('concordance_rate')}, biased={list(biased_map.keys())}."
            return {
                "check_id": check_spec.get("check_id", "CHK-PERT-SG"),
                "target_scope": f"{bundle.path.name}:{ctid}",
                "method": method,
                "verdict": verdict,
                "observed_result": obs,
                "verified_at": now,
            }

        if method == "non_additive_epistasis_check":
            epi_tid = str(check_spec.get("table_id") or tbls.get("summary_table") or ctid or "")
            if not epi_tid:
                return None
            epi = _scan_epistasis(bundle, epi_tid)
            target = str(check_spec.get("perturbation") or "")
            hits = {x["perturbation"]: x for x in (epi.get("synergies") or [])}
            if target:
                hit = hits.get(target)
                return {
                    "check_id": check_spec.get("check_id", "CHK-PERT-GI"),
                    "target_scope": f"{bundle.path.name}:{epi_tid}",
                    "method": method,
                    "verdict": "supports" if hit else "refutes",
                    "observed_result": f"Epistasis hit for '{target}': {hit}" if hit else f"'{target}' follows linear additivity.",
                    "verified_at": now,
                }
        return None

    def _op_guide_concordance(self, bundle: GlossBundle, args: dict[str, Any]) -> dict[str, Any]:
        tbls = _find_pert_tables(bundle)
        tid = str(args.get("table_id") or tbls.get("cell_table") or "")
        if not tid:
            return {"ok": False, "gate_status": "FAIL", "summary": "No cell-level perturbation table found."}
        res = _scan_guide_concordance(bundle, tid)
        return {"ok": bool(res.get("available")), "gate_status": "PASS" if res.get("available") else "WARN", **res}

    def _op_escaper_profile(self, bundle: GlossBundle, args: dict[str, Any]) -> dict[str, Any]:
        tbls = _find_pert_tables(bundle)
        tid = str(args.get("table_id") or tbls.get("cell_table") or "")
        if not tid:
            return {"ok": False, "gate_status": "FAIL", "summary": "No cell-level perturbation table found."}
        res = _scan_escapers(bundle, tid)
        return {"ok": bool(res.get("available")), "gate_status": "PASS" if res.get("available") else "WARN", **res}

    def operators(self) -> dict[str, Callable[[GlossBundle, dict[str, Any]], dict[str, Any]]]:
        return {
            "escaper_profile": self._op_escaper_profile,
            "guide_concordance": self._op_guide_concordance,
        }
