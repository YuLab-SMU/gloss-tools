"""Phylogeny (`ggtree` / `phylo`) closed-loop domain plugin.

Implements deterministic evolutionary diagnostics & operators:
  - Terminal taxa (`isTip`) sample-size scoping hook for Gate C audit
  - Rootedness check (`UNROOTED_OR_OUTGROUP_MISPLACED`)
  - Root-to-Tip molecular clock regression separating isolated `CLOCK_OUTLIER`
    (contamination / mislabeled date) from monophyletic `CLADE_CLOCK_SHIFT`
    (e.g., 1977 frozen/re-emerged H1N1 lineage that MUST NOT be naively deleted)
  - Branch support screening (`LOW_SUPPORT_CLADE`)
  - Discrete trait monophyly / Fitch parsimony (`TRAIT_NON_MONOPHYLETIC`)
  - Ancestral state reconstruction entropy (`ASR_HIGH_ENTROPY`)
  - Geographic / ward oversampling bias (`SAMPLING_BIAS_WARN`)
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import re
from typing import Any, Callable

from ..bundle import GlossBundle, parse_float
from .base import (
    DomainPlugin,
    counter_fraction,
    find_first_column,
    fitch_parsimony_steps,
    make_finding,
    normalized_shannon_entropy,
    ols_fit,
    robust_mad,
    theil_sen_fit,
)

DATE_COL_CANDIDATES = [
    "decimal_year",
    "sample_year",
    "collection_year",
    "year",
    "date",
    "collection_date",
    "sampling_date",
    "time",
]

SUPPORT_COL_CANDIDATES = ["support", "bootstrap", "ufboot", "sh_alrt", "posterior", "prob"]
LOCATION_COL_CANDIDATES = ["location", "region", "country", "state", "ward", "room", "site", "hospital", "province"]
TRAIT_COL_CANDIDATES = [
    "resistance",
    "amr_gene",
    "carbapenemase",
    "blakpc",
    "blaoxa",
    "blandm",
    "pb2_627",
    "na_275",
    "host",
    "host_species",
    "phenotype",
    "clade_trait",
    "drug_resistance",
    "plasmid_type",
]

YEAR_SUFFIX_RE = re.compile(r"(?:_|/|\b)((?:19|20)\d{2}(?:\.\d+)?)\b")


def _parse_decimal_year(raw: Any) -> float | None:
    if raw is None:
        return None
    nv = parse_float(raw)
    if nv is not None and 1800.0 <= nv <= 2100.0:
        return nv
    s = str(raw).strip()
    if not s or s.upper() in ("NA", "NAN", "NULL", "NONE"):
        return None
    # ISO date YYYY-MM-DD
    m_iso = re.match(r"^((?:19|20)\d{2})-(\d{1,2})(?:-(\d{1,2}))?", s)
    if m_iso:
        yr = int(m_iso.group(1))
        mo = max(1, min(12, int(m_iso.group(2))))
        dy = max(1, min(31, int(m_iso.group(3)))) if m_iso.group(3) else 15
        return yr + ((mo - 1) * 30.4375 + (dy - 1)) / 365.25
    m_yr = YEAR_SUFFIX_RE.search(s)
    if m_yr:
        return float(m_yr.group(1))
    return None


def _select_phylogeny_tree(bundle: GlossBundle) -> dict[str, Any] | None:
    trees = (bundle.asset_map.get("ir") or {}).get("trees") or []
    for tr in trees:
        if not isinstance(tr, dict):
            continue
        kind = str(tr.get("tree_kind") or tr.get("kind") or "").lower()
        if kind == "phylogeny" or tr.get("table_id") or any(
            isinstance(nd, dict) and nd.get("branch_length") is not None for nd in (tr.get("nodes") or [])[:5]
        ):
            return tr
    return None


def _find_tree_table(bundle: GlossBundle, tree: dict[str, Any] | None) -> str | None:
    if tree and tree.get("table_id") and bundle.has_table(str(tree["table_id"])):
        return str(tree["table_id"])
    for tid in bundle.list_tables():
        cols = set(bundle.table_columns(tid))
        if {"parent", "node"}.issubset(cols) and ("isTip" in cols or "is_leaf" in cols):
            return tid
    for tid in bundle.list_tables():
        if tid == "raw" or tid.endswith("_raw"):
            return tid
    return None


def _extract_tip_records(bundle: GlossBundle, tree: dict[str, Any] | None, tid: str | None) -> list[dict[str, Any]]:
    """Return tip records with label, root_to_tip distance, sampling decimal year, and metadata."""
    rows_by_label: dict[str, dict[str, str]] = {}
    rows_list: list[dict[str, str]] = []
    cols: list[str] = []
    if tid:
        loaded = bundle.load_table(tid)
        if loaded:
            cols, rows_list = loaded
            tip_col = "isTip" if "isTip" in cols else ("is_leaf" if "is_leaf" in cols else None)
            lbl_col = find_first_column(cols, ["label", "tip_label", "taxon", "strain", "isolate", "sample_id", "id"])
            for r in rows_list:
                if tip_col and str(r.get(tip_col) or "").strip().upper() not in ("TRUE", "1", "T"):
                    continue
                lbl = str(r.get(lbl_col) or "").strip() if lbl_col else ""
                if lbl:
                    rows_by_label[lbl] = r

    # Compute root-to-tip distances from `ir.trees` if present, else fallback to table `x`
    rtt_by_label: dict[str, float] = {}
    if tree and tree.get("nodes"):
        nodes = tree["nodes"]
        by_id = {str(nd.get("node_id")): nd for nd in nodes if nd.get("node_id") is not None}
        cache: dict[str, float] = {}

        def _dist(nid: str, seen: set[str]) -> float:
            if nid in cache:
                return cache[nid]
            if nid in seen or nid not in by_id:
                return 0.0
            seen.add(nid)
            nd = by_id[nid]
            bl = parse_float(nd.get("branch_length")) or 0.0
            pid = str(nd.get("parent_id") or "")
            if pid and pid != nid and pid in by_id:
                d = bl + _dist(pid, seen)
            else:
                d = bl
            cache[nid] = d
            return d

        for nid, nd in by_id.items():
            if nd.get("is_leaf") or not (nd.get("children") or []):
                lbl = str(nd.get("label") or "").strip()
                if not lbl and nd.get("member_labels"):
                    lbl = str(nd["member_labels"][0]).strip()
                if lbl:
                    rtt_by_label[lbl] = _dist(nid, set())

    # Fallback: table `x` column in ggtree raw data equals root-to-tip distance
    if not rtt_by_label and "x" in cols:
        for lbl, r in rows_by_label.items():
            xv = parse_float(r.get("x"))
            if xv is not None:
                rtt_by_label[lbl] = xv

    date_col = find_first_column(cols, DATE_COL_CANDIDATES)
    all_labels = sorted(set(rtt_by_label.keys()) | set(rows_by_label.keys()))
    out: list[dict[str, Any]] = []
    for lbl in all_labels:
        r = rows_by_label.get(lbl, {})
        yr = _parse_decimal_year(r.get(date_col)) if date_col else None
        if yr is None:
            yr = _parse_decimal_year(lbl)
        rtt = rtt_by_label.get(lbl)
        if rtt is None and "x" in r:
            rtt = parse_float(r.get("x"))
        out.append({"label": lbl, "rtt": rtt, "year": yr, "row": r})
    return out


def _analyze_clock_and_clade_shifts(
    tree: dict[str, Any] | None,
    tip_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run Root-to-Tip OLS and distinguish isolated CLOCK_OUTLIER from monophyletic CLADE_CLOCK_SHIFT."""
    valid = [rec for rec in tip_records if rec["rtt"] is not None and rec["year"] is not None]
    if len(valid) < 6:
        return {"available": False, "n_dated": len(valid)}

    years = [float(rec["year"]) for rec in valid]
    rtts = [float(rec["rtt"]) for rec in valid]
    if max(years) - min(years) < 1e-6:
        return {"available": False, "n_dated": len(valid), "reason": "zero_time_span"}

    fit = ols_fit(years, rtts)
    if not fit:
        return {"available": False, "n_dated": len(valid)}

    resids = fit["residuals"]
    med_r, mad_r = robust_mad(resids)
    scale = mad_r if mad_r > 1e-9 else max(fit["rmse"], 1e-9)

    resid_by_lbl: dict[str, float] = {}
    z_by_lbl: dict[str, float] = {}
    yr_by_lbl: dict[str, float] = {}
    rtt_by_lbl: dict[str, float] = {}
    for i, rec in enumerate(valid):
        lbl = rec["label"]
        resid_by_lbl[lbl] = resids[i]
        z_by_lbl[lbl] = (resids[i] - med_r) / scale
        yr_by_lbl[lbl] = years[i]
        rtt_by_lbl[lbl] = rtts[i]

    # Detect monophyletic clades whose tips share a coherent clock shift (e.g., 1977 frozen H1N1 clade)
    clade_shifts: list[dict[str, Any]] = []
    clade_member_set: set[str] = set()
    if tree and tree.get("nodes"):
        cand_clades: list[tuple[int, dict[str, Any]]] = []
        n_tot = len(valid)
        for nd in tree["nodes"]:
            mems = [str(m).strip() for m in (nd.get("member_labels") or []) if str(m).strip() in resid_by_lbl]
            # Shifted clade must be a strict minority (< 50% of dated tips) so the majority remains the baseline clock
            if len(mems) < 4 or len(mems) > int(0.48 * n_tot):
                continue
            clade_res = [resid_by_lbl[m] for m in mems]
            bg_mems = [m for m in resid_by_lbl if m not in set(mems)]
            if len(bg_mems) < 4:
                continue
            bg_res = [resid_by_lbl[m] for m in bg_mems]
            c_med, c_mad = robust_mad(clade_res)
            b_med, b_mad = robust_mad(bg_res)

            # Fit outlier-resistant Theil-Sen clock on background so 1-2 extreme contaminants
            # (e.g. 1917 goose lab artifact) never flip the background clock slope negative!
            c_fit = ols_fit([yr_by_lbl[m] for m in mems], [rtt_by_lbl[m] for m in mems])
            b_ts = theil_sen_fit([yr_by_lbl[m] for m in bg_mems], [rtt_by_lbl[m] for m in bg_mems])
            if not c_fit or not b_ts:
                continue
            if b_ts["slope"] <= 0 or c_fit["slope"] <= 0:
                continue

            # Exclude extreme isolated outliers (> max(4 MAD, 0.02) from Theil-Sen line) when computing clean background R^2 & SSE
            bg_r_med, bg_r_mad = robust_mad(b_ts["residuals"])
            bg_inliers = [
                m
                for idx, m in enumerate(bg_mems)
                if abs(b_ts["residuals"][idx] - bg_r_med) <= max(4.0 * bg_r_mad, 0.02)
            ]
            if len(bg_inliers) < 4:
                bg_inliers = bg_mems
            b_fit = ols_fit([yr_by_lbl[m] for m in bg_inliers], [rtt_by_lbl[m] for m in bg_inliers])
            if not b_fit or b_fit["slope"] <= 0:
                continue

            # Check if clade tips are coherently shifted relative to clean background regression line
            bg_preds_for_clade = [b_fit["intercept"] + b_fit["slope"] * yr_by_lbl[m] for m in mems]
            offsets_from_bg = [rtt_by_lbl[m] - bg_preds_for_clade[idx] for idx, m in enumerate(mems)]
            off_med, off_mad = robust_mad(offsets_from_bg)
            same_sign_frac = sum(1 for o in offsets_from_bg if (o < 0 if off_med < 0 else o > 0)) / len(offsets_from_bg)
            time_shift_years = abs(off_med) / max(b_fit["slope"], 1e-12)

            # Evaluate single-clock vs two-regime R^2 on clean (non-contaminant) tips = bg_inliers + mems
            clean_mems = bg_inliers + mems
            clean_single = ols_fit([yr_by_lbl[m] for m in clean_mems], [rtt_by_lbl[m] for m in clean_mems])
            clean_rtts = [rtt_by_lbl[m] for m in clean_mems]
            ss_tot = sum((r - (sum(clean_rtts) / len(clean_rtts))) ** 2 for r in clean_rtts)
            two_sse = c_fit["sse"] + b_fit["sse"]
            two_r2 = max(0.0, 1.0 - two_sse / ss_tot) if ss_tot > 1e-15 else fit["r2"]
            single_r2_ref = clean_single["r2"] if clean_single else fit["r2"]
            b_inlier_med, b_inlier_mad = robust_mad(b_fit["residuals"])

            if (
                same_sign_frac >= 0.85
                and c_fit["r2"] >= 0.55
                and (two_r2 - single_r2_ref) >= 0.08
                and time_shift_years >= 4.0
                and abs(off_med) > max(2.2 * b_inlier_mad, 1.8 * off_mad, 1e-6)
            ):
                cand_clades.append(
                    (
                        len(mems),
                        {
                            "node_id": str(nd.get("node_id")),
                            "clade_sha256": nd.get("clade_sha256"),
                            "n_members": len(mems),
                            "member_labels": mems,
                            "estimated_time_shift_years": round(time_shift_years, 2),
                            "shift_direction": "frozen_lag" if off_med < 0 else "accelerated_jump",
                            "clade_internal_r2": round(c_fit["r2"], 4),
                            "background_r2": round(b_fit["r2"], 4),
                            "global_single_clock_r2": round(single_r2_ref, 4),
                            "two_regime_clock_r2": round(two_r2, 4),
                            "r2_gain": round(two_r2 - single_r2_ref, 4),
                        },
                    )
                )

        # Pick maximal non-overlapping shifted clades by highest two_regime_clock_r2 then size
        cand_clades.sort(key=lambda item: (item[1]["two_regime_clock_r2"], item[0]), reverse=True)
        for _, info in cand_clades:
            mset = set(info["member_labels"])
            if not (mset & clade_member_set):
                clade_shifts.append(info)
                clade_member_set.update(mset)

    # Now find isolated single-tip clock outliers using outlier-resistant Theil-Sen background fit
    isolated_outliers: list[dict[str, Any]] = []
    bg_recs = [rec for rec in valid if rec["label"] not in clade_member_set] if clade_shifts else valid
    ts_bg = theil_sen_fit([float(r["year"]) for r in bg_recs], [float(r["rtt"]) for r in bg_recs]) if len(bg_recs) >= 4 else None
    if ts_bg:
        bg_med, bg_mad = robust_mad(ts_bg["residuals"])
        bg_scale = bg_mad if bg_mad > 1e-9 else max(fit["rmse"] * 0.25, 1e-6)
        for i, rec in enumerate(bg_recs):
            rz = (ts_bg["residuals"][i] - bg_med) / bg_scale
            if abs(rz) >= 3.8 and abs(ts_bg["residuals"][i]) >= 0.012:
                isolated_outliers.append(
                    {
                        "label": rec["label"],
                        "year": round(float(rec["year"]), 3),
                        "rtt": round(float(rec["rtt"]), 6),
                        "residual": round(ts_bg["residuals"][i], 6),
                        "robust_z": round(rz, 3),
                    }
                )
    isolated_outliers.sort(key=lambda x: abs(x["robust_z"]), reverse=True)

    return {
        "available": True,
        "n_dated": len(valid),
        "r2": round(fit["r2"], 4),
        "slope": round(fit["slope"], 8),
        "rmse": round(fit["rmse"], 6),
        "isolated_outliers": isolated_outliers,
        "clade_shifts": clade_shifts,
    }


class PhylogenyPlugin(DomainPlugin):
    plugin_id = "phylogeny"
    display_name = "Phylogenetic & Evolutionary Analysis (ggtree)"
    version = "1.0.0"
    skill_name = "gloss-phylogeny-loop"
    description = (
        "Deterministic closed-loop diagnostics for phylogenetic trees: rootedness, molecular clock "
        "outliers vs. monophyletic clade shifts, branch support, Fitch trait monophyly, ASR entropy, and sampling bias."
    )

    def detect(self, bundle: GlossBundle) -> dict[str, Any] | None:
        tr = _select_phylogeny_tree(bundle)
        tid = _find_tree_table(bundle, tr)
        if tr is None and tid is None:
            return None
        if tr is None and tid is not None:
            cols = set(bundle.table_columns(tid))
            if not ({"parent", "node"}.issubset(cols) and ("isTip" in cols or "is_leaf" in cols)):
                return None
        return {"tree_id": tr.get("tree_id") if tr else None, "table_id": tid}

    def compute_metrics(self, bundle: GlossBundle, match: dict[str, Any] | None = None) -> dict[str, Any]:
        m = match or self.detect(bundle)
        if not m:
            return {}
        tr = _select_phylogeny_tree(bundle)
        tid = m.get("table_id")
        tips = _extract_tip_records(bundle, tr, tid)
        clock = _analyze_clock_and_clade_shifts(tr, tips)

        # Rootedness check
        is_rooted = True
        if tr:
            if tr.get("is_rooted") is False:
                is_rooted = False
            else:
                root_id = str(tr.get("root_node_id") or "")
                nodes = tr.get("nodes") or []
                root_nd = next((n for n in nodes if str(n.get("node_id")) == root_id), None)
                if root_nd and len(root_nd.get("children") or []) > 2:
                    is_rooted = False

        # Branch support stats
        support_vals: list[float] = []
        low_support_nodes: list[str] = []
        if tr and tr.get("nodes"):
            for nd in tr["nodes"]:
                if nd.get("is_leaf"):
                    continue
                sv = parse_float(nd.get("support"))
                if sv is not None:
                    norm_sv = sv * 100.0 if 0.0 <= sv <= 1.0 else sv
                    support_vals.append(norm_sv)
                    if norm_sv < 70.0:
                        low_support_nodes.append(str(nd.get("node_id")))
        if not support_vals and tid:
            cols = bundle.table_columns(tid)
            scol = find_first_column(cols, SUPPORT_COL_CANDIDATES)
            if scol:
                loaded = bundle.load_table(tid)
                if loaded:
                    _, rows = loaded
                    tip_col = "isTip" if "isTip" in cols else ("is_leaf" if "is_leaf" in cols else None)
                    for r in rows:
                        if tip_col and str(r.get(tip_col) or "").strip().upper() == "TRUE":
                            continue
                        sv = parse_float(r.get(scol))
                        if sv is not None:
                            norm_sv = sv * 100.0 if 0.0 <= sv <= 1.0 else sv
                            support_vals.append(norm_sv)
                            if norm_sv < 70.0:
                                low_support_nodes.append(str(r.get("node") or r.get("_row_id") or ""))

        # ASR entropy stats
        high_entropy_nodes: list[str] = []
        max_asr_entropy: float | None = None
        if tr and tr.get("nodes"):
            for nd in tr["nodes"]:
                ap = nd.get("ancestral_probs")
                if isinstance(ap, dict) and len(ap) >= 2:
                    probs = [float(v) for v in ap.values() if parse_float(v) is not None]
                    ent = normalized_shannon_entropy(probs)
                    if ent is not None:
                        max_asr_entropy = ent if max_asr_entropy is None else max(max_asr_entropy, ent)
                        if ent >= 0.85:
                            high_entropy_nodes.append(str(nd.get("node_id")))

        # Check explicit clade_clock_mode recorded on tree metadata (v3 piecewise model)
        clock_model = str((tr or {}).get("clock_model") or "single_global")
        effective_r2 = clock.get("r2")
        if clock_model in ("piecewise_clade_shift", "two_regime") and clock.get("clade_shifts"):
            effective_r2 = max(
                float(clock.get("r2") or 0.0),
                max(float(cs["two_regime_clock_r2"]) for cs in clock["clade_shifts"]),
            )

        out: dict[str, Any] = {
            "n_tips": len(tips),
            "is_rooted": is_rooted,
            "clock_model": clock_model,
            "n_low_support_nodes": len(low_support_nodes),
            "mean_support": round(sum(support_vals) / len(support_vals), 2) if support_vals else None,
            "n_high_entropy_asr_nodes": len(high_entropy_nodes),
            "max_asr_entropy": round(max_asr_entropy, 4) if max_asr_entropy is not None else None,
        }
        if clock.get("available"):
            out["rtt_r2"] = round(float(effective_r2), 4) if effective_r2 is not None else clock["r2"]
            out["rtt_global_r2"] = clock["r2"]
            out["n_clock_outliers"] = len(clock["isolated_outliers"])
            out["n_clade_clock_shifts"] = len(clock["clade_shifts"])
        return out

    def diagnose(
        self,
        bundle: GlossBundle,
        workspace: dict[str, Any] | None = None,
        match: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        m = match or self.detect(bundle)
        if not m:
            return []
        tr = _select_phylogeny_tree(bundle)
        tid = m.get("table_id")
        tips = _extract_tip_records(bundle, tr, tid)
        metrics = self.compute_metrics(bundle, m)
        findings: list[dict[str, Any]] = []

        # 1. Rootedness
        if metrics.get("is_rooted") is False:
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="UNROOTED_OR_OUTGROUP_MISPLACED",
                    severity="WARN",
                    summary="Phylogenetic tree is unrooted (root trifurcation or is_rooted=false); evolutionary directionality and ancestral polarity cannot be inferred.",
                    observed_metrics={"is_rooted": False, "n_tips": metrics.get("n_tips")},
                    action_code="REROOT_WITH_OUTGROUP_OR_RTT",
                    suggested_methods=[
                        "Root with verified biological outgroup via ape::root()",
                        "Or find best-fitting molecular-clock root via ape::rtt() / BactDating::initRoot()",
                    ],
                )
            )

        # 2. Clock outliers vs monophyletic clade shifts
        clock = _analyze_clock_and_clade_shifts(tr, tips)
        clock_model = str((tr or {}).get("clock_model") or "single_global")
        if clock.get("available"):
            if clock["isolated_outliers"]:
                ol_labels = [o["label"] for o in clock["isolated_outliers"]]
                findings.append(
                    make_finding(
                        plugin_id=self.plugin_id,
                        code="CLOCK_OUTLIER",
                        severity="WARN",
                        summary=(
                            f"Detected {len(ol_labels)} isolated root-to-tip molecular clock outlier(s) "
                            f"(global R^2={clock['r2']:.3f}): {', '.join(ol_labels[:6])}. "
                            "Investigate sequencing error, contamination, mislabeled sampling date, or host-jump artifact."
                        ),
                        affected_entities=ol_labels,
                        observed_metrics={
                            "global_r2": clock["r2"],
                            "outliers": clock["isolated_outliers"][:10],
                        },
                        action_code="AUDIT_AND_CLEAN_CLOCK_OUTLIERS",
                        suggested_methods=[
                            "Inspect alignment coverage/N-fraction and sampling year metadata for flagged tips",
                            "Run sliding-window recombination scan before dropping any outlier",
                            "Record excluded contaminants in child ir.data_funnel and recompute ML tree",
                        ],
                        required_disclosure="Must document every removed isolate and reason in child ir.data_funnel",
                    )
                )

            if clock["clade_shifts"] and clock_model not in ("piecewise_clade_shift", "two_regime"):
                top_cs = clock["clade_shifts"][0]
                findings.append(
                    make_finding(
                        plugin_id=self.plugin_id,
                        code="CLADE_CLOCK_SHIFT",
                        severity="WARN",
                        summary=(
                            f"Monophyletic clade {top_cs['node_id']} ({top_cs['n_members']} tips) exhibits a coherent "
                            f"~{top_cs['estimated_time_shift_years']:.1f}-year {top_cs['shift_direction']} "
                            f"(single global clock R^2={top_cs['global_single_clock_r2']:.3f} vs two-regime R^2={top_cs['two_regime_clock_r2']:.3f}). "
                            "Do NOT blindly drop this clade as dirty data — inspect for evolutionary stasis / re-emergence or host-regime shift."
                        ),
                        affected_entities=top_cs["member_labels"],
                        observed_metrics=top_cs,
                        action_code="FIT_CLADE_SHIFT_CLOCK_MODEL",
                        suggested_methods=[
                            "Confirm biological identity with domain researcher before filtering",
                            "Fit two-intercept / clade-shift piecewise clock model separating frozen/shifted clade from baseline",
                            "Recompute time-calibrated phylogeny with clock_model='piecewise_clade_shift'",
                        ],
                        target_selector={
                            "tree_id": tr.get("tree_id") if tr else None,
                            "tree_node_id": top_cs["node_id"],
                            "clade_sha256": top_cs.get("clade_sha256"),
                        },
                    )
                )

        # 3. Low branch support
        if metrics.get("n_low_support_nodes", 0) > 0:
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="LOW_SUPPORT_CLADE",
                    severity="WARN",
                    summary=(
                        f"{metrics['n_low_support_nodes']} internal node(s) have weak branch support (<70% bootstrap / <0.70 posterior); "
                        "avoid strong ordering or transmission claims across collapsed/weakly supported splits."
                    ),
                    observed_metrics={
                        "n_low_support_nodes": metrics["n_low_support_nodes"],
                        "mean_support": metrics.get("mean_support"),
                    },
                    action_code="COLLAPSE_OR_MASK_LOW_SUPPORT_SPLITS",
                    suggested_methods=[
                        "Run >=1000 UFBoot replicates or prune gappy alignment sites (trimAl)",
                        "Visually dim or annotate splits with support < 70% rather than asserting branching order",
                    ],
                )
            )

        # 4. Non-monophyletic discrete trait (convergent evolution / plasmid HGT radar)
        trait_model = str((tr or {}).get("trait_model") or "")
        if tr and tr.get("nodes") and tid and trait_model != "asr_modeled":
            cols = bundle.table_columns(tid)
            trait_col = find_first_column(cols, TRAIT_COL_CANDIDATES)
            if trait_col:
                tip_states = {
                    rec["label"]: str(rec["row"].get(trait_col) or "").strip()
                    for rec in tips
                    if str(rec["row"].get(trait_col) or "").strip() not in ("", "NA", "None")
                }
                counts = Counter(tip_states.values())
                if 2 <= len(counts) <= 8 and len(tip_states) >= 6:
                    total_steps, pure_clades = fitch_parsimony_steps(
                        tr["nodes"], tip_states, root_node_id=tr.get("root_node_id")
                    )
                    # Check non-majority states that appear in >= 2 disjoint clades
                    majority_state = counts.most_common(1)[0][0]
                    polyphyletic_states: dict[str, list[str]] = {}
                    for st, clade_ids in pure_clades.items():
                        if st == majority_state:
                            continue
                        if counts[st] >= 2 and len(clade_ids) >= 2:
                            polyphyletic_states[st] = sorted(clade_ids)
                    if polyphyletic_states:
                        affected = [
                            lbl for lbl, st in tip_states.items() if st in polyphyletic_states
                        ]
                        findings.append(
                            make_finding(
                                plugin_id=self.plugin_id,
                                code="TRAIT_NON_MONOPHYLETIC",
                                severity="WARN",
                                summary=(
                                    f"Trait '{trait_col}' is non-monophyletic across the phylogeny "
                                    f"(Fitch parsimony steps={total_steps}; polyphyletic states: {list(polyphyletic_states.keys())}). "
                                    "Distinguish independent convergent evolution vs. horizontal gene/plasmid transfer (HGT)."
                                ),
                                affected_entities=affected,
                                observed_metrics={
                                    "trait_column": trait_col,
                                    "fitch_steps": total_steps,
                                    "polyphyletic_states": polyphyletic_states,
                                    "state_counts": dict(counts),
                                },
                                action_code="RUN_ASR_AND_HGT_CONGRUENCE_TEST",
                                suggested_methods=[
                                    "Fit ER vs ARD ancestral state reconstruction via ape::ace() / phytools",
                                    "Compare core-genome tree vs resistance/plasmid gene tree (tanglegram / Robinson-Foulds distance)",
                                ],
                            )
                        )

        # 5. ASR high entropy
        if metrics.get("n_high_entropy_asr_nodes", 0) > 0:
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="ASR_HIGH_ENTROPY",
                    severity="WARN",
                    summary=(
                        f"{metrics['n_high_entropy_asr_nodes']} internal ancestral node(s) have high posterior uncertainty "
                        f"(max normalized entropy={metrics.get('max_asr_entropy')}); avoid asserting a single ancestral state."
                    ),
                    observed_metrics={
                        "n_high_entropy_asr_nodes": metrics["n_high_entropy_asr_nodes"],
                        "max_asr_entropy": metrics.get("max_asr_entropy"),
                    },
                    action_code="SENSITIVITY_DOWNSAMPLE_OR_MARK_UNCERTAIN",
                    suggested_methods=[
                        "Run stratified subsampling sensitivity analysis to test ancestral stability",
                        "Record deep ambiguous nodes explicitly as UNMEASURED / UNCERTAIN in decisions ledger",
                    ],
                )
            )

        # 6. Geographic / ward oversampling bias
        if tid and len(tips) >= 15:
            cols = bundle.table_columns(tid)
            loc_col = find_first_column(cols, LOCATION_COL_CANDIDATES)
            if loc_col:
                loc_vals = [
                    str(rec["row"].get(loc_col) or "").strip()
                    for rec in tips
                    if str(rec["row"].get(loc_col) or "").strip() not in ("", "NA", "None")
                ]
                if len(set(loc_vals)) >= 3:
                    top_loc, top_n, top_frac = counter_fraction(loc_vals)
                    if top_loc and top_frac > 0.50:
                        findings.append(
                            make_finding(
                                plugin_id=self.plugin_id,
                                code="SAMPLING_BIAS_WARN",
                                severity="WARN",
                                summary=(
                                    f"Oversampling bias in '{loc_col}': '{top_loc}' accounts for "
                                    f"{top_n}/{len(loc_vals)} ({top_frac:.1%}) of tips, which can skew discrete phylogeography / ASR."
                                ),
                                affected_entities=[rec["label"] for rec in tips if str(rec["row"].get(loc_col) or "").strip() == top_loc],
                                observed_metrics={
                                    "location_column": loc_col,
                                    "dominant_value": top_loc,
                                    "dominant_count": top_n,
                                    "total_tips": len(loc_vals),
                                    "dominant_fraction": round(top_frac, 4),
                                },
                                action_code="STRATIFIED_DOWNSAMPLING_AND_TIPSWAP",
                                suggested_methods=[
                                    "Run stratified random subsampling across regions and re-estimate ancestral origins",
                                    "Run tip-trait randomization null test to filter oversampling-induced migration edges",
                                ],
                            )
                        )

        return findings

    def evaluate_claim_hook(
        self,
        bundle: GlossBundle,
        table_id: str,
        cols: list[str],
        rows: list[dict[str, str]],
        claim: dict[str, Any],
    ) -> dict[str, Any] | None:
        is_phylo_tbl = "parent" in cols and "node" in cols and ("isTip" in cols or "is_leaf" in cols)
        tip_col = "isTip" if "isTip" in cols else ("is_leaf" if "is_leaf" in cols else None)
        where = claim.get("where") or {}
        if not (is_phylo_tbl and tip_col and tip_col not in where and str(claim.get("scope") or "").lower() != "all_nodes"):
            return None
        tip_rows = [r for r in rows if str(r.get(tip_col) or "").strip().upper() == "TRUE"]
        if tip_rows and len(tip_rows) < len(rows):
            return {
                "mode": "scope_rows",
                "rows": tip_rows,
                "note": f"Scoped to {len(tip_rows)} terminal taxa ({len(rows) - len(tip_rows)} internal nodes excluded).",
            }
        return None

    def check_hypothesis(
        self,
        bundle: GlossBundle,
        check_spec: dict[str, Any],
    ) -> dict[str, Any] | None:
        method = str(check_spec.get("method") or "")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if method == "phylogeny_monophyly_check":
            res = self._op_check_monophyly(bundle, check_spec)
            if not res.get("ok"):
                return {
                    "check_id": check_spec.get("check_id", "CHK-PHYLO-1"),
                    "target_scope": bundle.path.name,
                    "method": method,
                    "verdict": "unmeasured",
                    "observed_result": res.get("summary", "Could not evaluate monophyly."),
                    "verified_at": now,
                }
            expect_mono = bool(check_spec.get("expect_monophyletic", True))
            is_mono = bool(res.get("is_monophyletic"))
            verdict = "supports" if (is_mono == expect_mono) else "refutes"
            return {
                "check_id": check_spec.get("check_id", "CHK-PHYLO-1"),
                "target_scope": bundle.path.name,
                "method": method,
                "verdict": verdict,
                "observed_result": (
                    f"Target trait={res.get('trait_column')}=='{res.get('target_value')}': "
                    f"is_monophyletic={is_mono}, n_disjoint_clades={res.get('n_disjoint_clades')}, "
                    f"fitch_steps={res.get('fitch_steps')}."
                ),
                "verified_at": now,
            }

        if method == "phylogeny_clade_shift_check":
            res = self._op_root_to_tip(bundle, check_spec)
            shifts = res.get("clade_shifts") or []
            verdict = "supports" if shifts else "refutes"
            top = shifts[0] if shifts else {}
            return {
                "check_id": check_spec.get("check_id", "CHK-PHYLO-2"),
                "target_scope": bundle.path.name,
                "method": method,
                "verdict": verdict,
                "observed_result": (
                    f"Found {len(shifts)} coherent shifted clade(s); top shift={top.get('estimated_time_shift_years')} yrs "
                    f"(global R^2={res.get('r2')} -> two-regime R^2={top.get('two_regime_clock_r2')})."
                    if shifts
                    else f"No coherent monophyletic clade clock shift detected (global R^2={res.get('r2')})."
                ),
                "verified_at": now,
            }
        return None

    def _op_root_to_tip(self, bundle: GlossBundle, args: dict[str, Any]) -> dict[str, Any]:
        tr = _select_phylogeny_tree(bundle)
        tid = _find_tree_table(bundle, tr)
        tips = _extract_tip_records(bundle, tr, tid)
        where = args.get("where") or {}
        if where:
            tips = [
                rec
                for rec in tips
                if all(str(rec["row"].get(k) or "").strip() == str(v) for k, v in where.items())
            ]
        res = _analyze_clock_and_clade_shifts(tr, tips)
        return {"ok": bool(res.get("available")), "gate_status": "PASS" if res.get("available") else "WARN", **res}

    def _op_check_monophyly(self, bundle: GlossBundle, args: dict[str, Any]) -> dict[str, Any]:
        tr = _select_phylogeny_tree(bundle)
        tid = _find_tree_table(bundle, tr)
        if not tr or not tid:
            return {"ok": False, "gate_status": "FAIL", "summary": "No phylogeny tree/table available."}
        cols = bundle.table_columns(tid)
        trait_col = str(args.get("trait_column") or find_first_column(cols, TRAIT_COL_CANDIDATES) or "")
        if not trait_col or trait_col not in cols:
            return {"ok": False, "gate_status": "FAIL", "summary": f"Trait column '{trait_col}' not found."}
        tips = _extract_tip_records(bundle, tr, tid)
        tip_states = {
            rec["label"]: str(rec["row"].get(trait_col) or "").strip()
            for rec in tips
            if str(rec["row"].get(trait_col) or "").strip() not in ("", "NA", "None")
        }
        steps, pure_clades = fitch_parsimony_steps(tr["nodes"], tip_states, root_node_id=tr.get("root_node_id"))
        target_val = str(args.get("target_value") or "")
        if not target_val:
            cnt = Counter(tip_states.values())
            non_maj = [k for k, _ in cnt.most_common()[1:]]
            target_val = non_maj[0] if non_maj else (cnt.most_common(1)[0][0] if cnt else "")
        clades_for_target = sorted(pure_clades.get(target_val, set()))
        return {
            "ok": True,
            "gate_status": "PASS",
            "trait_column": trait_col,
            "target_value": target_val,
            "fitch_steps": steps,
            "n_disjoint_clades": len(clades_for_target),
            "clade_node_ids": clades_for_target,
            "is_monophyletic": len(clades_for_target) == 1,
        }

    def operators(self) -> dict[str, Callable[[GlossBundle, dict[str, Any]], dict[str, Any]]]:
        return {
            "root_to_tip": self._op_root_to_tip,
            "check_monophyly": self._op_check_monophyly,
        }
