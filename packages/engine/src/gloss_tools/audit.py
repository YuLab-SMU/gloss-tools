"""Deterministic 4-Gate Trust & Quantitative Claim Auditor for .gloss bundles (Module 01)."""

from __future__ import annotations

import json
import math
from pathlib import Path
import statistics
from typing import Any

from .bundle import GlossBundle, load_bundle, parse_float, quantile_r7, sha256_bytes
from .counting import resolve_count_scope
from .lineage import diff_lineage
from .perceptual_gate import audit_perceptual
from .plugins import get_plugin_registry
from .receipts import aggregate_checks, build_audit_checks


def summarize_numeric_series(vals: list[float]) -> dict[str, Any] | None:
    finite = sorted(v for v in vals if math.isfinite(v))
    if not finite:
        return None
    n = len(finite)
    mean_v = statistics.fmean(finite)
    sd_v = statistics.stdev(finite) if n >= 2 else 0.0
    se_v = sd_v / math.sqrt(n) if n >= 2 else 0.0
    q25 = quantile_r7(finite, 0.25)
    med = quantile_r7(finite, 0.50)
    q75 = quantile_r7(finite, 0.75)
    return {
        "n": n,
        "mean": round(mean_v, 6),
        "sd": round(sd_v, 6),
        "se": round(se_v, 6),
        "min": round(finite[0], 6),
        "q25": round(q25, 6),
        "median": round(med, 6),
        "q75": round(q75, 6),
        "iqr": round(q75 - q25, 6),
        "max": round(finite[-1], 6),
    }


def verify_manifest_integrity(b: GlossBundle) -> dict[str, Any]:
    if not b.exists("manifest.json"):
        return {
            "valid": False,
            "checked_files": 0,
            "mismatches": [{"path": "manifest.json", "reason": "missing_manifest"}],
        }

    manifest = b.manifest
    files = manifest.get("files") or []
    mismatches: list[dict[str, Any]] = []
    declared_paths: set[str] = {"manifest.json"}

    for entry in files:
        rel = str(entry.get("path") or "")
        declared_paths.add(rel)
        if not b.exists(rel):
            mismatches.append({"path": rel, "reason": "missing_file"})
            continue
        raw = b.read_bytes(rel)
        actual_sha = sha256_bytes(raw)
        if entry.get("sha256") and actual_sha != entry.get("sha256"):
            mismatches.append(
                {
                    "path": rel,
                    "reason": "sha256_mismatch",
                    "expected": entry.get("sha256"),
                    "actual": actual_sha,
                }
            )
        elif entry.get("bytes") is not None and len(raw) != int(entry["bytes"]):
            mismatches.append(
                {
                    "path": rel,
                    "reason": "byte_length_mismatch",
                    "expected": int(entry["bytes"]),
                    "actual": len(raw),
                }
            )

    if b.container_kind == "dir":
        for actual_rel in b.list_files():
            if actual_rel not in declared_paths:
                mismatches.append({"path": actual_rel, "reason": "undeclared_extra_file"})

    return {
        "valid": len(mismatches) == 0,
        "checked_files": len(files),
        "mismatches": mismatches,
    }


def _match_rows(rows: list[dict[str, str]], where: dict[str, Any]) -> list[dict[str, str]]:
    if not where:
        return rows
    out: list[dict[str, str]] = []
    for r in rows:
        ok = True
        for k, cond in where.items():
            rv = str(r.get(k, ""))
            if isinstance(cond, list):
                if rv not in {str(x) for x in cond}:
                    ok = False
                    break
            else:
                if rv != str(cond):
                    ok = False
                    break
        if ok:
            out.append(r)
    return out


def _detect_layer_errorbar_kind(lyr: dict[str, Any]) -> str | None:
    params = lyr.get("params") or {}
    fn_data = str(params.get("fun.data") or params.get("fun_data") or "").lower()
    if "mean_se" in fn_data:
        return "se"
    if "mean_sdl" in fn_data:
        mult = params.get("fun.args") or params.get("mult")
        if isinstance(mult, dict):
            mult = mult.get("mult")
        return "sd" if mult in (None, 1, 1.0, "1") else "2sd"
    if "mean_cl" in fn_data or lyr.get("geom") == "GeomSmooth":
        return "ci"
    scols = lyr.get("stat_columns") or {}
    if "se" in scols:
        return "se"
    if "sd" in scols:
        return "sd"
    if "ci" in scols or ("ymin" in scols and "ymax" in scols and str(lyr.get("geom") or "") in ("GeomSmooth", "GeomRibbon")):
        return "ci"
    return None


def _detect_bundle_errorbar_convention(
    am: dict[str, Any],
    *,
    layer_key: str | None = None,
    layer_id: int | None = None,
) -> dict[str, Any]:
    """Detect interval/errorbar convention scoped to `layer_key`/`layer_id`, flagging multi-layer conflicts."""
    layers = (am.get("ir") or {}).get("layers") or []
    matches: list[dict[str, Any]] = []
    for idx, lyr in enumerate(layers):
        if layer_key is not None and str(lyr.get("semantic_key") or "") != str(layer_key):
            continue
        if layer_id is not None and str(lyr.get("layer_id")) != str(layer_id):
            continue
        kind = _detect_layer_errorbar_kind(lyr)
        if kind is not None:
            matches.append(
                {
                    "layer_index": idx,
                    "layer_id": lyr.get("layer_id"),
                    "layer_key": lyr.get("semantic_key"),
                    "geom": lyr.get("geom"),
                    "kind": kind,
                }
            )
    if not matches:
        return {"status": "NONE", "candidates": []}
    kinds = sorted({m["kind"] for m in matches})
    if len(kinds) > 1:
        return {"status": "AMBIGUOUS", "candidates": matches}
    m0 = matches[0]
    return {
        "status": "OK",
        "observed": m0["kind"],
        "layer_id": m0["layer_id"],
        "layer_key": m0["layer_key"],
        "evidence_paths": [f"asset-map.json#ir.layers[{m0['layer_index']}]"],
        "candidates": matches,
    }


def evaluate_claims(b: GlossBundle, claims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    omitted_by_id = {
        o.get("id"): o for o in b.omitted if o.get("kind") in ("table", "table_rows", "table_columns")
    }
    am = b.asset_map

    for idx, cl in enumerate(claims):
        cid = str(cl.get("id") or f"claim_{idx + 1}")
        stmt = str(cl.get("statement") or "")
        op = str(cl.get("op") or "nrow").lower()
        layer_key = cl.get("layer_key")
        layer_id = cl.get("layer_id")
        panel_id = cl.get("panel_id")

        # Qualitative / methodological claims on errorbar convention
        if op == "errorbar_kind":
            expected_kind = str(cl.get("expected") or "").lower()
            eb = _detect_bundle_errorbar_convention(am, layer_key=layer_key, layer_id=layer_id)
            if eb["status"] == "AMBIGUOUS":
                results.append(
                    {
                        "id": cid,
                        "statement": stmt,
                        "status": "UNVERIFIABLE_FROM_BUNDLE",
                        "error_code": "AMBIGUOUS_ERRORBAR_LAYERS",
                        "op": op,
                        "capture_id": b.capture_id,
                        "reason": (
                            "Multiple layers have conflicting errorbar/interval conventions "
                            f"({sorted({c['kind'] for c in eb['candidates']})}); specify `layer_key` or `layer_id`."
                        ),
                        "candidate_layers": eb["candidates"],
                        "remediation": "Add `layer_key` or `layer_id` to target the exact interval layer.",
                    }
                )
            elif eb["status"] == "NONE":
                results.append(
                    {
                        "id": cid,
                        "statement": stmt,
                        "status": "UNVERIFIABLE_FROM_BUNDLE",
                        "op": op,
                        "capture_id": b.capture_id,
                        "layer_key": layer_key,
                        "reason": "No interval/errorbar stat function metadata recorded in matching layers.",
                    }
                )
            elif eb["observed"] == expected_kind:
                results.append(
                    {
                        "id": cid,
                        "statement": stmt,
                        "status": "VERIFIED",
                        "op": op,
                        "capture_id": b.capture_id,
                        "layer_id": eb["layer_id"],
                        "layer_key": eb["layer_key"],
                        "evidence_paths": eb["evidence_paths"],
                        "expected": expected_kind,
                        "observed": eb["observed"],
                    }
                )
            else:
                results.append(
                    {
                        "id": cid,
                        "statement": stmt,
                        "status": "MISMATCH",
                        "op": op,
                        "capture_id": b.capture_id,
                        "layer_id": eb["layer_id"],
                        "layer_key": eb["layer_key"],
                        "evidence_paths": eb["evidence_paths"],
                        "expected": expected_kind,
                        "observed": eb["observed"],
                        "remediation": f"Caption states '{expected_kind.upper()}', but layer recipe computed '{eb['observed'].upper()}'. Update caption or change stat_summary fun.data.",
                    }
                )
            continue

        tid = str(cl.get("table") or "")
        if not tid:
            if b.load_table("raw") is not None:
                tid = "raw"
            else:
                raw_cands = [t.get("table_id") for t in (am.get("tables") or []) if t.get("role") == "raw" and t.get("table_id")]
                tid = str(raw_cands[0]) if raw_cands else "raw"
        loaded = b.load_table(tid)
        if loaded is None:
            results.append(
                {
                    "id": cid,
                    "statement": stmt,
                    "status": "UNVERIFIABLE_FROM_BUNDLE",
                    "error_code": "MISSING_TABLE",
                    "op": op,
                    "capture_id": b.capture_id,
                    "table": tid,
                    "reason": f"Table '{tid}' is not packaged in this bundle.",
                    "omission_note": omitted_by_id.get(tid),
                }
            )
            continue

        cols, rows = loaded
        where = dict(cl.get("where") or {})
        base_rows = rows
        plugin_note: str | None = None
        plugin_observed_override: float | None = None

        hook_res = get_plugin_registry().dispatch_claim_hook(b, tid, cols, rows, cl)
        if hook_res:
            if hook_res.get("mode") == "scope_rows" and isinstance(hook_res.get("rows"), list):
                base_rows = hook_res["rows"]
                plugin_note = hook_res.get("note")
            elif hook_res.get("mode") == "override_observed" and hook_res.get("observed") is not None:
                plugin_observed_override = float(hook_res["observed"])
                plugin_note = hook_res.get("note")

        # Validate filter columns exist in table (missing column -> UNVERIFIABLE_FROM_BUNDLE, never silent 0!)
        missing_where_cols = [str(k) for k in where.keys() if str(k) not in set(cols)]
        if missing_where_cols:
            results.append(
                {
                    "id": cid,
                    "statement": stmt,
                    "status": "UNVERIFIABLE_FROM_BUNDLE",
                    "error_code": "MISSING_FILTER_COLUMN",
                    "op": op,
                    "capture_id": b.capture_id,
                    "table": tid,
                    "where": where,
                    "reason": f"Filter column(s) {missing_where_cols} do not exist in table '{tid}'.",
                    "remediation": f"Use valid columns from table '{tid}': {cols[:15]}.",
                    "omission_note": omitted_by_id.get(tid),
                    "evidence_paths": [f"tables/{tid}.csv"],
                }
            )
            continue

        default_scope = (
            "rendered"
            if (
                op in ("n_rendered", "rendered_count", "n_observations", "summary_observations")
                or (op in ("distinct", "n_distinct", "distinct_entities") and (layer_key or layer_id is not None or panel_id))
            )
            else "table"
        )
        scope = str(cl.get("scope") or default_scope)

        observed: float | None = None
        extra_note: str | None = plugin_note
        count_meta: dict[str, Any] = {
            "capture_id": b.capture_id,
            "scope": scope,
            "layer_id": layer_id,
            "layer_key": layer_key,
            "panel_id": panel_id or "all",
            "evidence_paths": [f"tables/{tid}.csv"],
            "excluded_reasons": {},
        }
        matched: list[dict[str, str]] = []
        matched_row_ids_exact: list[int] | None = None

        if op in (
            "nrow",
            "count",
            "n_rendered",
            "rendered_count",
            "cohort_n",
            "distinct",
            "n_distinct",
            "distinct_entities",
            "n_observations",
            "summary_observations",
        ):
            if plugin_observed_override is not None:
                observed = plugin_observed_override
                count_meta["scope"] = "domain_plugin"
                count_meta["unit"] = "cohort_n"
                matched = _match_rows(base_rows, where)
            else:
                cs = resolve_count_scope(
                    b,
                    table_id=tid,
                    where=where,
                    scope=scope,
                    op=op,
                    layer_key=layer_key,
                    layer_id=int(layer_id) if layer_id is not None else None,
                    panel_id=panel_id,
                    column=cl.get("column"),
                    entity_role=cl.get("entity_role"),
                    unit=cl.get("unit"),
                    base_rows_override=base_rows if base_rows is not rows else None,
                )
                if not cs.get("verifiable"):
                    unv_rec: dict[str, Any] = {
                        "id": cid,
                        "statement": stmt,
                        "status": "UNVERIFIABLE_FROM_BUNDLE",
                        "op": op,
                        "capture_id": b.capture_id,
                        "table": tid,
                        "where": where,
                        "scope": scope,
                        "layer_key": cs.get("layer_key", layer_key),
                        "panel_id": cs.get("panel_id", panel_id or "all"),
                        "reason": cs.get("reason") or "Count could not be verified from bundle.",
                        "evidence_paths": cs.get("evidence_paths") or [],
                    }
                    for opt_k in ("error_code", "remediation", "candidate_layers", "omission_note", "excluded_reasons", "n_stat_marks"):
                        if cs.get(opt_k) is not None:
                            unv_rec[opt_k] = cs[opt_k]
                    results.append(unv_rec)
                    continue

                observed = float(cs["count"])
                matched_row_ids_exact = list(cs.get("matched_row_ids") or [])
                count_meta.update(
                    {
                        "scope": cs.get("scope", scope),
                        "unit": cs.get("unit"),
                        "layer_id": cs.get("layer_id"),
                        "layer_key": cs.get("layer_key"),
                        "panel_id": cs.get("panel_id", "all"),
                        "verification_basis": cs.get("verification_basis"),
                        "excluded_reasons": cs.get("excluded_reasons") or {},
                        "evidence_paths": cs.get("evidence_paths") or [],
                        "sample_ids": cs.get("sample_ids") or [],
                        "excluded_sample_ids": cs.get("excluded_sample_ids") or [],
                    }
                )
                for opt_k in ("n_distinct_entities", "n_rendered_marks", "n_stat_marks", "n_observations", "observations_unverifiable", "entity_column"):
                    if cs.get(opt_k) is not None:
                        count_meta[opt_k] = cs[opt_k]

                ex_r = cs.get("excluded_reasons") or {}
                ex_in_f = int(ex_r.get("dropped_in_filter") or 0)
                ex_tot = int(ex_r.get("dropped_na") or 0) + int(ex_r.get("dropped_oob") or 0)
                if scope == "rendered" and (ex_in_f > 0 or ex_tot > 0):
                    excl_ids = cs.get("excluded_sample_ids") or []
                    excl_str = f", excluded={excl_ids[:6]}" if excl_ids else ""
                    if where:
                        n_raw_in_f = len(matched_row_ids_exact) + ex_in_f
                        extra_note = (
                            f"filtered n_raw={n_raw_in_f}, n_rendered={int(observed)} "
                            f"({ex_in_f} dropped in filter; layer totals: {ex_r.get('dropped_na', 0)} NA, {ex_r.get('dropped_oob', 0)} OOB{excl_str})"
                        )
                    else:
                        extra_note = (
                            f"n_rendered={int(observed)} "
                            f"({ex_r.get('dropped_na', 0)} NA, {ex_r.get('dropped_oob', 0)} OOB dropped{excl_str})"
                        )
        elif op == "fold_change":
            col = str(cl.get("column") or "")
            ref_where = dict(cl.get("reference_where") or {})
            missing_ref_cols = [str(k) for k in ref_where.keys() if str(k) not in set(cols)]
            if col not in cols or missing_ref_cols:
                results.append(
                    {
                        "id": cid,
                        "statement": stmt,
                        "status": "UNVERIFIABLE_FROM_BUNDLE",
                        "op": op,
                        "capture_id": b.capture_id,
                        "table": tid,
                        "reason": (
                            f"Column '{col}' not in '{tid}'."
                            if col not in cols
                            else f"Reference filter column(s) {missing_ref_cols} not in '{tid}'."
                        ),
                        "omission_note": omitted_by_id.get(tid),
                    }
                )
                continue
            matched = _match_rows(base_rows, where)
            ref_rows = _match_rows(rows, ref_where)
            num_vals = [v for v in (parse_float(r.get(col)) for r in matched) if v is not None]
            den_vals = [v for v in (parse_float(r.get(col)) for r in ref_rows) if v is not None]
            if num_vals and den_vals:
                agg = str(cl.get("agg") or "median").lower()
                n_stat = quantile_r7(sorted(num_vals), 0.5) if agg == "median" else statistics.fmean(num_vals)
                d_stat = quantile_r7(sorted(den_vals), 0.5) if agg == "median" else statistics.fmean(den_vals)
                if d_stat != 0:
                    observed = n_stat / d_stat
                count_meta["unit"] = f"fold_change_{agg}"
        else:
            col = str(cl.get("column") or "")
            if col not in cols:
                results.append(
                    {
                        "id": cid,
                        "statement": stmt,
                        "status": "UNVERIFIABLE_FROM_BUNDLE",
                        "error_code": "MISSING_COLUMN",
                        "op": op,
                        "capture_id": b.capture_id,
                        "table": tid,
                        "where": where,
                        "reason": f"Column '{col}' is not present in table '{tid}'.",
                        "omission_note": omitted_by_id.get(tid),
                        "evidence_paths": [f"tables/{tid}.csv"],
                    }
                )
                continue
            if scope == "rendered" or layer_key or layer_id is not None or panel_id:
                cs_num = resolve_count_scope(
                    b,
                    table_id=tid,
                    where=where,
                    scope="rendered",
                    op="n_rendered",
                    layer_key=layer_key,
                    layer_id=int(layer_id) if layer_id is not None else None,
                    panel_id=panel_id,
                    base_rows_override=base_rows if base_rows is not rows else None,
                )
                if not cs_num.get("verifiable"):
                    results.append(
                        {
                            "id": cid,
                            "statement": stmt,
                            "status": "UNVERIFIABLE_FROM_BUNDLE",
                            "op": op,
                            "capture_id": b.capture_id,
                            "table": tid,
                            "where": where,
                            "reason": cs_num.get("reason") or "Could not scope rendered rows for numeric claim.",
                            "evidence_paths": cs_num.get("evidence_paths") or [],
                        }
                    )
                    continue
                keep_ids = set(cs_num.get("matched_row_ids") or [])
                matched = [r for i, r in enumerate(base_rows, 1) if (int(r["_row_id"]) if str(r.get("_row_id", "")).isdigit() else i) in keep_ids]
                matched_row_ids_exact = sorted(keep_ids)
                count_meta.update(
                    {
                        "scope": "rendered",
                        "layer_id": cs_num.get("layer_id"),
                        "layer_key": cs_num.get("layer_key"),
                        "panel_id": cs_num.get("panel_id", "all"),
                        "evidence_paths": cs_num.get("evidence_paths") or [],
                        "excluded_reasons": cs_num.get("excluded_reasons") or {},
                        "sample_ids": cs_num.get("sample_ids") or [],
                    }
                )
            else:
                matched = _match_rows(base_rows, where)

            vals = [v for v in (parse_float(r.get(col)) for r in matched) if v is not None]
            if vals:
                svals = sorted(vals)
                if op == "mean":
                    observed = statistics.fmean(svals)
                elif op == "sd":
                    observed = statistics.stdev(svals) if len(svals) >= 2 else 0.0
                elif op == "se":
                    observed = (statistics.stdev(svals) / math.sqrt(len(svals))) if len(svals) >= 2 else 0.0
                elif op == "median":
                    observed = quantile_r7(svals, 0.50)
                elif op == "q25":
                    observed = quantile_r7(svals, 0.25)
                elif op == "q75":
                    observed = quantile_r7(svals, 0.75)
                elif op == "iqr":
                    observed = quantile_r7(svals, 0.75) - quantile_r7(svals, 0.25)
                elif op == "min":
                    observed = svals[0]
                elif op == "max":
                    observed = svals[-1]
                elif op == "sum":
                    observed = math.fsum(svals)
                count_meta["unit"] = f"stat:{op}({col})"

        if observed is None:
            results.append(
                {
                    "id": cid,
                    "statement": stmt,
                    "status": "UNVERIFIABLE_FROM_BUNDLE",
                    "op": op,
                    "capture_id": b.capture_id,
                    "table": tid,
                    "where": where,
                    "reason": "No finite matching observations found for claim query.",
                    "evidence_paths": count_meta.get("evidence_paths") or [],
                }
            )
            continue

        expected = float(cl["expected"])
        tol = float(cl.get("tol", 1e-6))
        drift_tol = float(cl.get("rounding_tol", max(2.0 * tol, 0.05 if tol >= 0.01 else 2.0 * tol)))
        diff = abs(observed - expected)

        if diff <= tol + 1e-12:
            status = "VERIFIED"
        elif tol > 0 and diff <= drift_tol + 1e-12:
            status = "ROUNDING_DRIFT"
        else:
            status = "MISMATCH"

        row_ids_out = (
            matched_row_ids_exact[:25]
            if matched_row_ids_exact is not None
            else [int(r["_row_id"]) for r in matched[:25] if "_row_id" in r and str(r["_row_id"]).isdigit()]
        )

        rec: dict[str, Any] = {
            "id": cid,
            "statement": stmt,
            "status": status,
            "capture_id": count_meta["capture_id"],
            "table": tid,
            "op": op,
            "scope": count_meta.get("scope", scope),
            "unit": count_meta.get("unit"),
            "layer_id": count_meta.get("layer_id"),
            "layer_key": count_meta.get("layer_key"),
            "panel_id": count_meta.get("panel_id", "all"),
            "where": where,
            "expected": expected,
            "observed": round(observed, 6),
            "abs_diff": round(diff, 6),
            "tol": tol,
            "matched_row_ids": row_ids_out,
            "sample_ids": count_meta.get("sample_ids") or [],
            "excluded_sample_ids": count_meta.get("excluded_sample_ids") or [],
            "excluded_reasons": count_meta.get("excluded_reasons") or {},
            "evidence_paths": count_meta.get("evidence_paths") or [],
        }
        for opt_k in ("verification_basis", "n_distinct_entities", "n_rendered_marks", "n_stat_marks", "n_observations", "observations_unverifiable", "entity_column"):
            if count_meta.get(opt_k) is not None:
                rec[opt_k] = count_meta[opt_k]
        if extra_note:
            rec["accounting_note"] = extra_note
        if status == "MISMATCH":
            rec["remediation"] = (
                f"Replace claimed value {expected} with exact bundle value {round(observed, 4)}"
                + (f" ({extra_note})." if extra_note else ".")
            )
        results.append(rec)

    return results


def audit_bundle(
    bundle_or_path: GlossBundle | str | Path,
    claims: list[dict[str, Any]] | str | Path | None = None,
    parent_bundle: GlossBundle | str | Path | None = None,
    strict: bool = False,
    include_perceptual: bool = False,
    derived_svg_path: str | Path | None = None,
) -> dict[str, Any]:
    """Execute the deterministic 4-Gate (+ optional Gate E Perceptual) audit pipeline on a `.gloss` crystal."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)

    # Guardrail (§3.3 / T04): Derived review/public packages MUST NEVER be treated as intact full `.gloss/` bundles!
    if b.is_derived_package:
        dm = b.derived_manifest or {}
        mode = b.share_mode
        omitted_cats = list(dm.get("omitted_categories") or [])
        unverifiable = list(dm.get("unverifiable_checks") or ["manifest_integrity", "full_source_reaudit"])
        from .receipts import make_check

        checks_d = {
            "bundle_integrity": make_check(
                "FAIL",
                f"Cannot re-audit derived '{mode}' package as an intact full .gloss/ crystal.",
                evidence=[f"derived_id={dm.get('derived_id', 'unknown')}"],
                remediation="Run full audit against the original immutable .gloss/ bundle or archive package.",
                required=True,
                details={"derived_package": True, "share_mode": mode, "omitted_categories": omitted_cats, "unverifiable_checks": unverifiable},
            ),
            "data_completeness": make_check("NOT_RUN", "Skipped on derived subset package."),
            "claims": make_check("NOT_RUN", "Skipped on derived subset package."),
            "view_fidelity": make_check("NOT_RUN", "Skipped on derived subset package."),
            "share_scope": make_check("PASS", f"Recognized derived '{mode}' package.", evidence=[mode]),
        }
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "error_code": "ERR_DERIVED_PACKAGE_NOT_FULL_BUNDLE",
            "summary": (
                f"Input is a derived '{mode}' package (not a full .gloss/ archive); "
                "refusing to run full-bundle audit on redacted subset."
            ),
            "derived_package": True,
            "share_mode": mode,
            "derived_manifest": dm,
            "checks": checks_d,
            "capture_id": b.capture_id,
            "schema_version": b.schema_version,
            "manifest_integrity": {
                "valid": False,
                "checked_files": 0,
                "mismatches": [{"path": "manifest.json", "reason": "derived_package_not_full_bundle"}],
            },
            "claim_results": [],
            "findings": [
                {
                    "code": "ERR_DERIVED_PACKAGE_NOT_FULL_BUNDLE",
                    "severity": "FAIL",
                    "gate": "GateA_Integrity",
                    "detail": {"share_mode": mode, "omitted_categories": omitted_cats, "unverifiable_checks": unverifiable},
                    "remediation": "Re-audit using the full immutable .gloss/ source crystal or complete archive.",
                }
            ],
        }

    am = b.asset_map
    ir = am.get("ir") or {}

    findings: list[dict[str, Any]] = []

    # Gate A: Cryptographic integrity
    integrity = verify_manifest_integrity(b)
    if not integrity["valid"]:
        findings.append(
            {
                "code": "ERR_MANIFEST_TAMPERED",
                "severity": "FAIL",
                "gate": "GateA_Integrity",
                "mismatches": integrity["mismatches"],
                "remediation": "Re-export the .gloss bundle cleanly from the source script; never edit files inside .gloss/ in place.",
            }
        )

    # Gate B: Full-chain sample funnel & silent row drops
    funnel = ir.get("data_funnel")
    silent_drops: list[dict[str, Any]] = []
    if funnel and int(funnel.get("n_upstream_excluded") or 0) > 0:
        findings.append(
            {
                "code": "PRE_PLOT_FUNNEL_EXCLUSION",
                "severity": "WARN",
                "gate": "GateB_Funnel",
                "n_upstream": funnel.get("n_upstream"),
                "n_plot_input": funnel.get("n_plot_input"),
                "n_excluded": funnel.get("n_upstream_excluded"),
                "excluded_entities_sample": (funnel.get("excluded_entities_sample") or [])[:20],
                "filter_hint": funnel.get("filter_hint"),
                "remediation": "Disclose pre-plot exclusion criteria and excluded sample count in Methods/Figure Legend.",
            }
        )

    for lyr in ir.get("layers") or []:
        r_acc = lyr.get("row_accounting") or {}
        overrides = b.point_row_overrides(lyr)
        if overrides:
            resolved = sum(bool(v) for v in overrides.values())
            findings.append({
                "code": "POINT_ROW_BINDING_MISMATCH",
                "severity": "WARN",
                "gate": "GateB_RowAccounting",
                "layer_id": lyr.get("layer_id"),
                "n_resolved": resolved,
                "n_unresolved": len(overrides) - resolved,
                "remediation": "Re-capture with original row IDs preserved across layer filtering. "
                               "Only unique exact coordinate matches were recovered.",
            })
        n_na = int(r_acc.get("n_dropped_na") or 0)
        n_oob = int(r_acc.get("n_dropped_oob") or 0)
        n_clip = int(r_acc.get("n_clipped_viewport") or 0)
        n_coll = int(r_acc.get("n_collapsed") or 0)
        if n_clip > 0:
            clip_rids = [int(x) for x in (r_acc.get("clipped_raw_row_ids") or [])]
            rtid_c = lyr.get("raw_table")
            ent_c = b.resolve_entities_for_rows({rtid_c: set(clip_rids)}) if (rtid_c and clip_rids) else {}
            findings.append(
                {
                    "code": "VIEWPORT_CLIP_WARNING",
                    "severity": "WARN",
                    "gate": "GateB_ViewportClip",
                    "detail": {
                        "layer_id": lyr.get("layer_id"),
                        "geom": lyr.get("geom"),
                        "n_clipped_viewport": n_clip,
                        "clipped_raw_row_ids": clip_rids,
                        "clipped_entities": {k: v["values"] for k, v in ent_c.items()},
                    },
                    "remediation": "Viewport zoom (e.g. coord_cartesian / viewClade) hides out-of-frame observations; disclose that the figure is a zoomed view.",
                }
            )
        if n_coll > 0:
            findings.append(
                {
                    "code": "STRUCTURAL_CLADE_COLLAPSE",
                    "severity": "INFO",
                    "gate": "GateB_RowAccounting",
                    "detail": {
                        "layer_id": lyr.get("layer_id"),
                        "geom": lyr.get("geom"),
                        "n_collapsed": n_coll,
                        "collapsed_raw_row_ids": [int(x) for x in (r_acc.get("collapsed_raw_row_ids") or [])],
                    },
                }
            )
        if n_na > 0 or n_oob > 0:
            dropped_rids = [int(x) for x in (r_acc.get("dropped_raw_row_ids") or [])]
            rtid = lyr.get("raw_table")
            ent_hits = b.resolve_entities_for_rows({rtid: set(dropped_rids)}) if (rtid and dropped_rids) else {}
            drop_rec = {
                "layer_id": lyr.get("layer_id"),
                "semantic_key": lyr.get("semantic_key"),
                "geom": lyr.get("geom"),
                "raw_table": rtid,
                "n_raw": r_acc.get("n_raw"),
                "n_rendered": r_acc.get("n_built"),
                "n_dropped_na": n_na,
                "n_dropped_oob": n_oob,
                "dropped_raw_row_ids": dropped_rids,
                "dropped_entities": {k: v["values"] for k, v in ent_hits.items()},
            }
            silent_drops.append(drop_rec)
            sev = "FAIL" if (strict and n_oob > 0) else "WARN"
            findings.append(
                {
                    "code": "SILENT_OOB_DROP" if n_oob > 0 else "SILENT_NA_DROP",
                    "severity": sev,
                    "gate": "GateB_RowAccounting",
                    "detail": drop_rec,
                    "remediation": (
                        "Scale limits censored out-of-bounds data before stat/rendering; use coord_cartesian() to zoom without dropping data or disclose exact rendered n."
                        if n_oob > 0
                        else "Disclose missing-value exclusions in caption sample size n."
                    ),
                }
            )

    if b.omitted:
        findings.append(
            {
                "code": "BUNDLE_OMITTED_ASSETS",
                "severity": "WARN",
                "gate": "GateB_Omissions",
                "omitted": b.omitted,
                "remediation": "Be aware of omitted tables/columns/rows before extrapolating beyond packaged data.",
            }
        )

    page_deg = (am.get("page") or {}).get("degraded")
    if page_deg == "pre_composed_grob_canvas":
        findings.append(
            {
                "code": "PRE_COMPOSED_GROB_WRAPPER",
                "severity": "INFO",
                "gate": "GateB_Lineage",
                "detail": {
                    "degraded": page_deg,
                    "n_panels": len((am.get("ir") or {}).get("panels") or []),
                },
                "remediation": "Input was pre-composed as static grobs (e.g., cowplot::plot_grid or ggpubr::ggarrange); compose with patchwork or aplot to retain full per-subplot raw tables and entity lineage.",
            }
        )

    # Profile packaged CSV/Parquet tables
    table_profiles: dict[str, Any] = {}
    for tid, s_ent in b.table_schemas.items():
        loaded = b.load_table(tid)
        if loaded is None:
            table_profiles[tid] = {"table_id": tid, "included": False, "schema": s_ent}
            continue
        cols, rows = loaded
        col_specs = {c["name"]: c for c in (s_ent.get("columns") or [])}
        is_phylo_tbl = ("parent" in cols and "node" in cols and ("isTip" in cols or "is_leaf" in cols))
        tip_col = "isTip" if "isTip" in cols else ("is_leaf" if "is_leaf" in cols else None)
        profile_rows = (
            [r for r in rows if str(r.get(tip_col) or "").strip().upper() == "TRUE"]
            if (is_phylo_tbl and tip_col)
            else rows
        ) or rows
        phylo_layout_cols = {"parent", "node", "x", "y", "branch", "angle"} if is_phylo_tbl else set()
        num_summaries: dict[str, Any] = {}
        for col in cols:
            if col == "_row_id" or col in phylo_layout_cols:
                continue
            spec = col_specs.get(col, {})
            if spec.get("type") in ("integer", "double") or spec.get("stat_role"):
                vals = [v for v in (parse_float(r.get(col)) for r in profile_rows) if v is not None]
                s_num = summarize_numeric_series(vals)
                if s_num:
                    if spec.get("stat_role"):
                        s_num["stat_role"] = spec["stat_role"]
                    num_summaries[col] = s_num
        prof_ent: dict[str, Any] = {
            "table_id": tid,
            "role": s_ent.get("role", "raw"),
            "nrow": len(rows),
            "columns": cols,
            "numeric_summaries": num_summaries,
        }
        if is_phylo_tbl and tip_col:
            prof_ent["n_tips"] = len(profile_rows)
            prof_ent["n_internal_nodes"] = len(rows) - len(profile_rows)
        if {"time", "n.risk", "n.event", "surv"}.issubset(set(cols)):
            prof_ent["table_semantics"] = "survival_curve_summary"
            st_col = "strata" if "strata" in cols else None
            init_r: dict[str, tuple[float, float]] = {}
            for r in rows:
                tv = parse_float(r.get("time"))
                nr_v = parse_float(r.get("n.risk"))
                if tv is None or nr_v is None:
                    continue
                sk = str(r.get(st_col) or "_all") if st_col else "_all"
                if sk not in init_r or tv < init_r[sk][0]:
                    init_r[sk] = (tv, nr_v)
            if init_r:
                prof_ent["cohort_n"] = int(round(sum(v[1] for v in init_r.values())))
        table_profiles[tid] = prof_ent

    # Gate C: Quantitative claim reconciliation
    claim_list: list[dict[str, Any]] = []
    if claims is not None:
        if isinstance(claims, (str, Path)):
            raw_c = json.loads(Path(claims).read_text(encoding="utf-8"))
            claim_list = raw_c if isinstance(raw_c, list) else list(raw_c.get("claims") or [])
        else:
            claim_list = list(claims)

    claim_results = evaluate_claims(b, claim_list) if claim_list else []
    for cr in claim_results:
        st = cr["status"]
        if st == "MISMATCH":
            findings.append(
                {
                    "code": "CLAIM_MISMATCH",
                    "severity": "FAIL",
                    "gate": "GateC_Claims",
                    "claim_id": cr["id"],
                    "detail": cr,
                    "remediation": cr.get("remediation") or "Reconcile manuscript claim against exact bundle table values.",
                }
            )
        elif st in ("ROUNDING_DRIFT", "UNVERIFIABLE_FROM_BUNDLE"):
            findings.append(
                {
                    "code": f"CLAIM_{st}",
                    "severity": "WARN",
                    "gate": "GateC_Claims",
                    "claim_id": cr["id"],
                    "detail": cr,
                    "remediation": "Verify rounding precision or attach external calculation script for unverifiable claim.",
                }
            )

    # Gate D: Optional parent lineage audit
    lineage_report: dict[str, Any] | None = None
    if parent_bundle is not None:
        lineage_report = diff_lineage(parent_bundle, b)
        for lf in lineage_report.get("findings") or []:
            findings.append({**lf, "gate": "GateD_Lineage"})

    # Gate E: Optional Points-of-View perceptual & visual honesty audit
    perceptual_report: dict[str, Any] | None = None
    if include_perceptual:
        perceptual_report = audit_perceptual(b, derived_svg_path=derived_svg_path)
        for pf in perceptual_report.get("findings") or []:
            findings.append(pf)

    checks = build_audit_checks(integrity, findings, claim_list, claim_results)
    checks_ok, checks_gate = aggregate_checks(checks)

    has_fail = (not checks_ok) or any(f["severity"] == "FAIL" for f in findings)
    has_warn = (checks_gate == "WARN") or any(f["severity"] == "WARN" for f in findings)
    gate_status = "FAIL" if has_fail else ("WARN" if has_warn else "PASS")

    out_payload: dict[str, Any] = {
        "ok": not has_fail,
        "gate_status": gate_status,
        "written": False,
        "checks": checks,
        "capture_id": b.capture_id,
        "schema_version": b.schema_version,
        "engine": (am.get("page") or {}).get("engine"),
        "manifest_integrity": integrity,
        "data_funnel": funnel,
        "silent_drop_warnings": silent_drops,
        "omissions": b.omitted,
        "table_profiles": table_profiles,
        "claim_results": claim_results,
        "lineage_diff": lineage_report,
        "findings": findings,
    }
    if perceptual_report is not None:
        out_payload["perceptual_audit"] = perceptual_report
    return out_payload
