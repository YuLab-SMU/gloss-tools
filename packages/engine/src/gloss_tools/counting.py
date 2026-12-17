"""Unified Counting Scope & Denominator Resolver for `.gloss` bundles (T02).

Shared by `audit.py`, `focus.py`, and `figure_diff.py` so every sample count, rendered mark
count, distinct entity count, and summary-layer observation count uses the exact same
deterministic scope rules and returns full provenance (capture_id, layer_key, panel_id,
table, where, unit, excluded_reasons, evidence_paths, sample_ids).
"""

from __future__ import annotations

from typing import Any

from .bundle import GlossBundle, parse_float

_DATA_LABEL_GEOMS = {"GeomText", "GeomLabel", "GeomTextRepel", "GeomLabelRepel"}
_NON_DATA_ROLES = {
    "guide_key",
    "guide_label",
    "guide_frame",
    "guide_legend",
    "panel_grid",
    "panel_frame",
    "panel_bg",
    "axis_tick",
    "axis_line",
    "axis_title",
    "plot_title",
    "plot_subtitle",
    "plot_caption",
    "strip_label",
}
_STAT_AGG_STATS = {
    "StatSummary",
    "StatBoxplot",
    "StatBin",
    "StatBin2d",
    "StatCount",
    "StatDensity",
    "StatYdensity",
    "StatSmooth",
    "StatContour",
    "StatSummaryBin",
    "StatSummary2d",
}


def _row_id_of(row: dict[str, str], fallback_idx: int) -> int:
    raw = str(row.get("_row_id") or "").strip()
    return int(raw) if raw.isdigit() else fallback_idx


def _normalize_panel_num(panel_id: str | None) -> str | None:
    if not panel_id:
        return None
    s = str(panel_id).strip()
    if not s or s.lower() == "all":
        return None
    if s.upper().startswith("P") and s[1:].isdigit():
        return s[1:]
    return s


def _canonical_panel_id(panel_id: str | None) -> str | None:
    if not panel_id:
        return None
    s = str(panel_id).strip()
    if not s or s.lower() == "all":
        return None
    if s.isdigit():
        return f"P{s}"
    return s


def _match_rows_checked(
    cols: list[str],
    rows: list[dict[str, str]],
    where: dict[str, Any] | None,
) -> tuple[list[tuple[int, dict[str, str]]], list[str]]:
    """Filter rows by `where`, returning `([(raw_row_id, row), ...], missing_columns)`."""
    if not where:
        return [(_row_id_of(r, idx + 1), r) for idx, r in enumerate(rows)], []

    col_set = set(cols)
    missing = [str(k) for k in where.keys() if str(k) not in col_set]
    if missing:
        return [], missing

    out: list[tuple[int, dict[str, str]]] = []
    for idx, r in enumerate(rows):
        ok = True
        for k, cond in where.items():
            rv = str(r.get(k, ""))
            if isinstance(cond, (list, tuple, set)):
                if rv not in {str(x) for x in cond}:
                    ok = False
                    break
            else:
                if rv != str(cond):
                    ok = False
                    break
        if ok:
            out.append((_row_id_of(r, idx + 1), r))
    return out, []


def _default_table_id(b: GlossBundle, requested: str | None) -> str:
    if requested:
        return str(requested)
    if b.has_table("raw"):
        return "raw"
    am = b.asset_map
    for t in am.get("tables") or []:
        if isinstance(t, dict) and t.get("role") == "raw" and t.get("table_id"):
            return str(t["table_id"])
    for tid, sch in b.table_schemas.items():
        if isinstance(sch, dict) and sch.get("role") == "raw":
            return str(tid)
    return "raw"


def _find_entity_column(
    b: GlossBundle,
    tid: str,
    cols: list[str],
    *,
    explicit_column: str | None = None,
    entity_role: str | None = None,
) -> tuple[str | None, str | None]:
    """Return `(column_name, entity_role)` for distinct-entity counting, or `(None, None)`."""
    col_set = set(cols)
    if explicit_column:
        if explicit_column in col_set:
            return explicit_column, entity_role
        return None, None

    entities = b.asset_map.get("entities") or []
    # Prefer requested entity_role, else primary subject/sample/observation key
    role_priority = [entity_role] if entity_role else ["subject", "sample", "patient", "store", "cell_id", "entity"]
    for want_role in role_priority:
        for ent in entities:
            if want_role and ent.get("entity_role") != want_role:
                continue
            for bind in ent.get("bindings") or []:
                if bind.get("table_id") == tid and bind.get("axis", "row") == "row":
                    c = str(bind.get("column") or "")
                    if c in col_set:
                        return c, str(ent.get("entity_role") or want_role or "entity")

    # Fallback: any unique row-bound entity on this table
    if not entity_role:
        for ent in entities:
            for bind in ent.get("bindings") or []:
                if bind.get("table_id") == tid and bind.get("axis", "row") == "row" and bind.get("unique"):
                    c = str(bind.get("column") or "")
                    if c in col_set:
                        return c, str(ent.get("entity_role") or "entity")
    return None, None


def _sample_entity_ids(b: GlossBundle, tid: str, row_ids: list[int], limit: int = 12) -> list[str]:
    if not row_ids:
        return []
    subset = set(row_ids[: max(limit * 3, 50)])
    ent_map = b.resolve_entities_for_rows({tid: subset})
    if ent_map:
        # Prefer subject/sample entity values
        for info in ent_map.values():
            if info.get("entity_role") in ("subject", "sample", "patient") and info.get("values"):
                return list(info["values"])[:limit]
        first = next(iter(ent_map.values()))
        if first.get("values"):
            return list(first["values"])[:limit]
    return [f"row:{r}" for r in row_ids[:limit]]


def _layer_is_data_label(lyr: dict[str, Any], lins: list[dict[str, Any]]) -> bool:
    geom = str(lyr.get("geom") or "")
    if geom in _DATA_LABEL_GEOMS:
        return True
    roles = {str(lin.get("semantic_role") or "") for lin in lins if lin.get("semantic_role")}
    return bool(roles) and roles.issubset({"data_label", "text_annotation"})


def _layer_is_stat_aggregated(lyr: dict[str, Any], lins: list[dict[str, Any]]) -> bool:
    if str(lyr.get("stat") or "") in _STAT_AGG_STATS:
        return True
    cards = {str(lin.get("cardinality") or "") for lin in lins if lin.get("cardinality")}
    return "stat_aggregated" in cards


def _resolve_layer_rendered(
    b: GlossBundle,
    lyr: dict[str, Any],
    lyr_idx: int,
    tid: str,
    matched_raw_ids: set[int],
    where: dict[str, Any],
    panel_id: str | None,
    want_summary_obs: bool,
) -> dict[str, Any]:
    """Evaluate verifiable rendered mark & contributing row count for ONE layer."""
    am = b.asset_map
    ir = am.get("ir") or {}
    guide_leaf_ids = set(((ir.get("guides") or {}).get("leaf_ids") or []))
    leaves_by_id = {str(lf.get("leaf_id")): lf for lf in b.leaves if lf.get("leaf_id")}

    lid_num = lyr.get("layer_id")
    lkey = lyr.get("semantic_key") or f"layer_{lid_num}"
    built_tid = str(lyr.get("built_table") or "")
    r_acc = lyr.get("row_accounting") or {}

    canon_pid = _canonical_panel_id(panel_id)
    panel_num = _normalize_panel_num(panel_id)

    all_lins = [
        lin
        for lin in (am.get("lineage") or [])
        if lin.get("layer_id") == lid_num
        and str(lin.get("leaf_id") or "") not in guide_leaf_ids
        and str(lin.get("semantic_role") or "") not in _NON_DATA_ROLES
    ]
    scoped_lins = (
        [lin for lin in all_lins if _canonical_panel_id(lin.get("panel_id")) == canon_pid]
        if canon_pid
        else all_lins
    )
    scoped_leaf_ids = {str(lin["leaf_id"]) for lin in scoped_lins if lin.get("leaf_id")}

    n_raw = r_acc.get("n_raw")
    n_built_acc = r_acc.get("n_built")
    n_na = int(r_acc.get("n_dropped_na") or 0)
    n_oob = int(r_acc.get("n_dropped_oob") or 0)
    n_clip = int(r_acc.get("n_clipped_viewport") or 0)
    dropped_ledger_raw = [int(x) for x in (r_acc.get("dropped_raw_row_ids") or []) if str(x).isdigit()]
    dropped_ledger_set = set(dropped_ledger_raw)
    clipped_ledger_set = {int(x) for x in (r_acc.get("clipped_raw_row_ids") or []) if str(x).isdigit()}

    funnel = ir.get("data_funnel") or {}
    excluded_reasons: dict[str, Any] = {
        "dropped_na": n_na,
        "dropped_oob": n_oob,
        "viewport_clipped": n_clip,
        "upstream_funnel": int(funnel.get("n_upstream_excluded") or 0),
    }
    evidence_paths = [
        f"tables/{tid}.csv",
        f"asset-map.json#ir.layers[{lyr_idx}]",
    ]
    if built_tid and b.has_table(built_tid):
        evidence_paths.append(f"tables/{built_tid}.csv")

    is_stat_agg = _layer_is_stat_aggregated(lyr, all_lins)

    # Case 1: Stat-aggregated layer (errorbar / summary / boxplot / bin)
    if is_stat_agg:
        gidx = b.load_group_index(built_tid) if built_tid else {}
        if gidx:
            evidence_paths.append(f"tables/groups_{built_tid}.json")
        # Determine rendered stat marks via elements or built_table
        built_loaded = b.load_table(built_tid) if built_tid else None
        built_rows = built_loaded[1] if built_loaded else []
        by_brid = {_row_id_of(r, i + 1): r for i, r in enumerate(built_rows)}

        el_marks: list[tuple[int | None, str | None]] = []
        if scoped_leaf_ids:
            for el in b.elements:
                if str(el.get("leaf_id") or "") in scoped_leaf_ids:
                    br = el.get("built_row_id")
                    gk = el.get("group_id")
                    if br is not None or gk is not None:
                        el_marks.append((int(br) if br is not None else None, str(gk) if gk else None))

        if want_summary_obs:
            if not gidx:
                return {
                    "verifiable": False,
                    "status": "UNVERIFIABLE_FROM_BUNDLE",
                    "error_code": "MISSING_GROUP_MEMBER_INDEX",
                    "reason": (
                        f"Summary layer '{lkey}' lacks 'tables/groups_{built_tid}.json' member mapping; "
                        "cannot prove contributing observation count from bundle."
                    ),
                    "remediation": "Re-capture with group member index enabled or query `n_stat_marks` instead.",
                    "layer_id": lid_num,
                    "layer_key": lkey,
                    "panel_id": canon_pid or "all",
                    "n_stat_marks": len(el_marks) if el_marks else len(built_rows),
                    "evidence_paths": evidence_paths,
                    "excluded_reasons": excluded_reasons,
                }
            # Collect contributing raw rows for stat marks in scope
            contrib_raw: set[int] = set()
            active_gkeys: set[str] = set()
            for br, gk in el_marks:
                if gk:
                    active_gkeys.add(gk)
                elif br is not None and br in by_brid:
                    bgk = str(by_brid[br].get("_group_key") or "")
                    if bgk:
                        active_gkeys.add(bgk)
            if not active_gkeys and not canon_pid:
                active_gkeys = set(gidx.keys())
            elif not active_gkeys and panel_num:
                active_gkeys = {
                    str(r.get("_group_key") or "")
                    for r in built_rows
                    if str(r.get("PANEL") or "") == panel_num and r.get("_group_key")
                }
            for gk in active_gkeys:
                for rid in gidx.get(gk, []):
                    if rid in matched_raw_ids and rid not in dropped_ledger_set:
                        contrib_raw.add(int(rid))
            sorted_rids = sorted(contrib_raw)
            return {
                "verifiable": True,
                "status": "OK",
                "verification_basis": "summary_group_index",
                "layer_id": lid_num,
                "layer_key": lkey,
                "geom": lyr.get("geom"),
                "panel_id": canon_pid or "all",
                "unit": "summary_observations",
                "count": len(sorted_rids),
                "n_stat_marks": len(el_marks) if el_marks else len(built_rows),
                "n_observations": len(sorted_rids),
                "matched_row_ids": sorted_rids,
                "excluded_row_ids": sorted((matched_raw_ids - contrib_raw) & dropped_ledger_set),
                "excluded_reasons": excluded_reasons,
                "evidence_paths": evidence_paths,
            }

        # Counting stat marks themselves on a stat-aggregated layer
        if where and not gidx:
            return {
                "verifiable": False,
                "status": "UNVERIFIABLE_FROM_BUNDLE",
                "error_code": "MISSING_GROUP_MEMBER_INDEX",
                "reason": (
                    f"Summary layer '{lkey}' lacks 'tables/groups_{built_tid}.json'; "
                    "cannot map filter condition `where` onto aggregated stat marks."
                ),
                "remediation": "Provide group member mapping or query unfiltered summary mark count.",
                "layer_id": lid_num,
                "layer_key": lkey,
                "panel_id": canon_pid or "all",
                "evidence_paths": evidence_paths,
                "excluded_reasons": excluded_reasons,
            }
        matched_marks = 0
        contrib_raw_all: set[int] = set()
        if el_marks:
            evidence_paths.append("scene/elements.json")
            for br, gk in el_marks:
                eff_gk = gk or (str(by_brid[br].get("_group_key") or "") if (br is not None and br in by_brid) else "")
                if not where:
                    matched_marks += 1
                    if eff_gk in gidx:
                        contrib_raw_all.update(gidx[eff_gk])
                elif eff_gk in gidx:
                    hits = set(gidx[eff_gk]) & matched_raw_ids
                    if hits:
                        matched_marks += 1
                        contrib_raw_all.update(hits)
        else:
            for r in built_rows:
                if panel_num and str(r.get("PANEL") or "") != panel_num:
                    continue
                eff_gk = str(r.get("_group_key") or "")
                if not where:
                    matched_marks += 1
                    if eff_gk in gidx:
                        contrib_raw_all.update(gidx[eff_gk])
                elif eff_gk in gidx and (set(gidx[eff_gk]) & matched_raw_ids):
                    matched_marks += 1
                    contrib_raw_all.update(set(gidx[eff_gk]) & matched_raw_ids)

        return {
            "verifiable": True,
            "status": "OK",
            "verification_basis": "stat_aggregated_marks",
            "layer_id": lid_num,
            "layer_key": lkey,
            "geom": lyr.get("geom"),
            "panel_id": canon_pid or "all",
            "unit": "stat_marks",
            "count": matched_marks,
            "n_stat_marks": matched_marks,
            "n_observations": len(contrib_raw_all) if gidx else None,
            "observations_unverifiable": not bool(gidx),
            "matched_row_ids": sorted(contrib_raw_all),
            "excluded_row_ids": sorted(matched_raw_ids & dropped_ledger_set),
            "excluded_reasons": excluded_reasons,
            "evidence_paths": evidence_paths,
        }

    # Case 2: 1:1 / StatIdentity / Observation-level layer
    # Build built_row_id -> (raw_row_id, panel_num, is_finite_xy) map from built_table
    built_to_raw: dict[int, int] = {}
    built_panel: dict[int, str] = {}
    built_has_raw_col = False
    built_missing_xy_raw_ids: set[int] = set()
    overrides = b.point_row_overrides(lyr)
    ambiguous = "" in overrides.values()

    if built_tid and b.has_table(built_tid):
        bcols = b.table_columns(built_tid)
        built_has_raw_col = "_raw_row_id" in bcols
        req = [c for c in ("_row_id", "_raw_row_id", "PANEL", "x", "y") if c in bcols]
        cdata = b.load_columns(built_tid, req) if req else None
        if cdata and req:
            n_b = len(cdata[req[0]])
            id_a = cdata.get("_row_id")
            rr_a = cdata.get("_raw_row_id")
            p_a = cdata.get("PANEL")
            x_a = cdata.get("x")
            y_a = cdata.get("y")
            for idx in range(n_b):
                brid = int(id_a[idx]) if (id_a and str(id_a[idx]).isdigit()) else (idx + 1)
                if p_a and idx < len(p_a):
                    built_panel[brid] = str(p_a[idx]).strip()
                raw_id = overrides.get(str(brid), str(rr_a[idx]) if rr_a and idx < len(rr_a) else "")
                if raw_id.isdigit():
                    rrid = int(raw_id)
                    built_to_raw[brid] = rrid
                    if (x_a and parse_float(x_a[idx]) is None) or (y_a and parse_float(y_a[idx]) is None):
                        built_missing_xy_raw_ids.add(rrid)

    # Try Method A: Verifiable SVG primitive bindings in `scene/elements.json`
    element_rendered_pairs: list[tuple[int, int, str]] = []  # (built_row_id, raw_row_id, leaf_id)
    has_element_bindings = False
    is_degraded_or_dense = any(
        str(lin.get("lineage_tier") or "") in ("degraded", "rasterized")
        or str(lin.get("cardinality") or "") == "rasterized"
        or bool(leaves_by_id.get(str(lin.get("leaf_id") or ""), {}).get("dense"))
        for lin in scoped_lins
    )

    if scoped_leaf_ids and b.elements:
        for el in b.elements:
            lid = str(el.get("leaf_id") or "")
            if lid not in scoped_leaf_ids:
                continue
            br = el.get("built_row_id")
            if br is None:
                continue
            has_element_bindings = True
            brid = int(br)
            if built_has_raw_col:
                rrid = built_to_raw.get(brid)
            elif built_tid == tid or not built_tid:
                rrid = brid
            else:
                rrid = None
            if rrid is not None and rrid not in dropped_ledger_set:
                element_rendered_pairs.append((brid, rrid, lid))

    if not ambiguous and has_element_bindings and element_rendered_pairs and (built_has_raw_col or built_tid == tid or not built_tid):
        evidence_paths.append("scene/elements.json")
        # Deduplicate multiple primitives belonging to the same (leaf_id, built_row_id) (e.g., errorbar/composite mark)
        # while preserving distinct marks across different panels/leaves!
        seen_mark_keys: set[tuple[str, int]] = set()
        rendered_marks_in_filter: list[int] = []
        for brid, rrid, lid in element_rendered_pairs:
            mk = (lid, brid)
            if mk in seen_mark_keys:
                continue
            seen_mark_keys.add(mk)
            if rrid in matched_raw_ids:
                rendered_marks_in_filter.append(rrid)

        rendered_raw_set = set(rendered_marks_in_filter)
        excluded_in_filter = sorted((matched_raw_ids - rendered_raw_set) & (dropped_ledger_set | built_missing_xy_raw_ids))
        excluded_reasons["dropped_in_filter"] = len(excluded_in_filter)
        return {
            "verifiable": True,
            "status": "OK",
            "verification_basis": "element_primitive_binding",
            "layer_id": lid_num,
            "layer_key": lkey,
            "geom": lyr.get("geom"),
            "panel_id": canon_pid or "all",
            "unit": "rendered_marks",
            "count": len(rendered_marks_in_filter),
            "matched_row_ids": sorted(rendered_raw_set),
            "mark_row_ids": rendered_marks_in_filter,
            "excluded_row_ids": excluded_in_filter,
            "clipped_row_ids": sorted(rendered_raw_set & clipped_ledger_set),
            "excluded_reasons": excluded_reasons,
            "evidence_paths": evidence_paths,
        }

    # Try Method B: Built-table `_raw_row_id` + complete `dropped_raw_row_ids` ledger
    total_dropped = n_na + n_oob
    drop_ledger_complete = (
        total_dropped == 0
        or (len(dropped_ledger_set) == total_dropped and (n_raw is None or n_built_acc is None or (int(n_raw) - total_dropped == int(n_built_acc))))
    )

    if not ambiguous and built_has_raw_col and drop_ledger_complete:
        rendered_marks_in_filter = []
        for brid, rrid in sorted(built_to_raw.items()):
            if panel_num and built_panel.get(brid) and built_panel[brid] != panel_num:
                continue
            if rrid in dropped_ledger_set or rrid in built_missing_xy_raw_ids:
                continue
            if rrid in matched_raw_ids:
                rendered_marks_in_filter.append(rrid)
        rendered_raw_set = set(rendered_marks_in_filter)
        excluded_in_filter = sorted((matched_raw_ids - rendered_raw_set) & (dropped_ledger_set | built_missing_xy_raw_ids))
        excluded_reasons["dropped_in_filter"] = len(excluded_in_filter)
        return {
            "verifiable": True,
            "status": "OK",
            "verification_basis": "built_table_and_drop_ledger",
            "layer_id": lid_num,
            "layer_key": lkey,
            "geom": lyr.get("geom"),
            "panel_id": canon_pid or "all",
            "unit": "rendered_marks",
            "count": len(rendered_marks_in_filter),
            "matched_row_ids": sorted(rendered_raw_set),
            "mark_row_ids": rendered_marks_in_filter,
            "excluded_row_ids": excluded_in_filter,
            "clipped_row_ids": sorted(rendered_raw_set & clipped_ledger_set),
            "excluded_reasons": excluded_reasons,
            "evidence_paths": evidence_paths,
        }

    # Method C: Complete drop ledger alone (when no panel filter and not degraded without drop IDs)
    if not ambiguous and not panel_num and drop_ledger_complete and not is_degraded_or_dense:
        surviving = sorted(matched_raw_ids - dropped_ledger_set)
        excluded_in_filter = sorted(matched_raw_ids & dropped_ledger_set)
        excluded_reasons["dropped_in_filter"] = len(excluded_in_filter)
        return {
            "verifiable": True,
            "status": "OK",
            "verification_basis": "row_accounting_drop_ledger",
            "layer_id": lid_num,
            "layer_key": lkey,
            "geom": lyr.get("geom"),
            "panel_id": "all",
            "unit": "rendered_marks",
            "count": len(surviving),
            "matched_row_ids": surviving,
            "mark_row_ids": surviving,
            "excluded_row_ids": excluded_in_filter,
            "clipped_row_ids": sorted(set(surviving) & clipped_ledger_set),
            "excluded_reasons": excluded_reasons,
            "evidence_paths": evidence_paths,
        }

    # Method D: Unfiltered global n_built from row_accounting when no `where` and no `panel_id`
    if not where and not panel_num and n_built_acc is not None:
        return {
            "verifiable": True,
            "status": "OK",
            "verification_basis": "layer_row_accounting_aggregate",
            "layer_id": lid_num,
            "layer_key": lkey,
            "geom": lyr.get("geom"),
            "panel_id": "all",
            "unit": "rendered_marks",
            "count": int(n_built_acc),
            "matched_row_ids": [],
            "excluded_row_ids": sorted(dropped_ledger_set),
            "excluded_reasons": excluded_reasons,
            "evidence_paths": evidence_paths,
        }

    # Otherwise: insufficient per-row evidence (e.g., rasterized/degraded layer with drops and no row mapping)
    return {
        "verifiable": False,
        "status": "UNVERIFIABLE_FROM_BUNDLE",
        "error_code": "MISSING_RENDERED_ROW_MAPPING",
        "reason": (
            f"Cannot verify filtered/panel rendered count for layer '{lkey}': "
            "bundle lacks verifiable per-row mapping (`_raw_row_id` + element bindings or complete `dropped_raw_row_ids`)."
        ),
        "remediation": (
            "Re-capture with row-exact lineage (`_raw_row_id` and `dropped_raw_row_ids`), "
            "or query unfiltered `n_rendered` / table-level `nrow`."
        ),
        "layer_id": lid_num,
        "layer_key": lkey,
        "geom": lyr.get("geom"),
        "panel_id": canon_pid or "all",
        "excluded_reasons": excluded_reasons,
        "evidence_paths": evidence_paths,
    }


def resolve_count_scope(
    b: GlossBundle,
    *,
    table_id: str | None = None,
    where: dict[str, Any] | None = None,
    scope: str = "rendered",
    op: str = "n_rendered",
    layer_key: str | None = None,
    layer_id: int | None = None,
    panel_id: str | None = None,
    column: str | None = None,
    entity_role: str | None = None,
    unit: str | None = None,
    base_rows_override: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Unified deterministic counting & denominator resolver shared across audit, focus, and diff."""
    tid = _default_table_id(b, table_id)
    omitted_by_id = {
        o.get("id"): o for o in b.omitted if o.get("kind") in ("table", "table_rows", "table_columns")
    }
    eff_where = dict(where or {})
    op_l = str(op or "nrow").lower()
    want_distinct = op_l in ("distinct", "n_distinct", "distinct_entities") or unit == "distinct_entities"
    want_summary_obs = op_l in ("n_observations", "summary_observations") or unit == "summary_observations"

    # Fast columnar path when `where` is empty and no `base_rows_override` (avoids 50k-row dict inflation!)
    if not eff_where and base_rows_override is None and op_l in ("nrow", "count", "n_rendered", "rendered_count"):
        cols_fast = b.table_columns(tid)
        if not cols_fast and not b.has_table(tid):
            return {
                "verifiable": False,
                "status": "UNVERIFIABLE_FROM_BUNDLE",
                "error_code": "MISSING_TABLE",
                "reason": f"Table '{tid}' is not packaged in this bundle.",
                "omission_note": omitted_by_id.get(tid),
                "capture_id": b.capture_id,
                "table": tid,
                "where": {},
                "scope": scope,
                "panel_id": _canonical_panel_id(panel_id) or "all",
                "evidence_paths": [],
            }
        first_col = "_row_id" if "_row_id" in cols_fast else (cols_fast[0] if cols_fast else None)
        if first_col:
            cdata_fast = b.load_columns(tid, [first_col])
            n_rows_fast = len(cdata_fast[first_col]) if (cdata_fast and first_col in cdata_fast) else 0
        else:
            n_rows_fast = 0
        if scope == "table" and not layer_key and layer_id is None:
            sample_rids = list(range(1, min(n_rows_fast, 25) + 1))
            return {
                "verifiable": True,
                "status": "OK",
                "capture_id": b.capture_id,
                "table": tid,
                "where": {},
                "scope": "table",
                "layer_id": None,
                "layer_key": None,
                "panel_id": _canonical_panel_id(panel_id) or "all",
                "unit": "table_rows",
                "count": n_rows_fast,
                "matched_row_ids": sample_rids if n_rows_fast > 5000 else list(range(1, n_rows_fast + 1)),
                "sample_ids": _sample_entity_ids(b, tid, sample_rids),
                "excluded_sample_ids": [],
                "excluded_reasons": {},
                "evidence_paths": [f"tables/{tid}.csv"],
            }
        if n_rows_fast > 5000 and scope == "rendered":
            am_f = b.asset_map
            ir_f = am_f.get("ir") or {}
            cand_f = [
                (i, l)
                for i, l in enumerate(ir_f.get("layers") or [])
                if (l.get("raw_table") == tid or not l.get("raw_table"))
                and (layer_key is None or str(l.get("semantic_key") or "") == str(layer_key))
                and (layer_id is None or str(l.get("layer_id")) == str(layer_id))
            ]
            if len(cand_f) == 1 and not panel_id:
                idx_f, lyr_f = cand_f[0]
                r_acc_f = lyr_f.get("row_accounting") or {}
                n_built_f = r_acc_f.get("n_built")
                if n_built_f is not None:
                    return {
                        "verifiable": True,
                        "status": "OK",
                        "verification_basis": "layer_row_accounting_aggregate",
                        "capture_id": b.capture_id,
                        "table": tid,
                        "where": {},
                        "scope": "rendered",
                        "layer_id": lyr_f.get("layer_id"),
                        "layer_key": lyr_f.get("semantic_key"),
                        "panel_id": "all",
                        "unit": "rendered_marks",
                        "count": int(n_built_f),
                        "matched_row_ids": [],
                        "sample_ids": [],
                        "excluded_sample_ids": [],
                        "excluded_reasons": {
                            "dropped_na": int(r_acc_f.get("n_dropped_na") or 0),
                            "dropped_oob": int(r_acc_f.get("n_dropped_oob") or 0),
                            "viewport_clipped": int(r_acc_f.get("n_clipped_viewport") or 0),
                            "upstream_funnel": int((ir_f.get("data_funnel") or {}).get("n_upstream_excluded") or 0),
                        },
                        "evidence_paths": [f"tables/{tid}.csv", f"asset-map.json#ir.layers[{idx_f}]"],
                    }
            elif not cand_f:
                return {
                    "verifiable": False,
                    "status": "UNVERIFIABLE_FROM_BUNDLE",
                    "error_code": "NO_LAYER_FOR_TABLE",
                    "reason": f"No renderable layer bound to table '{tid}' found in asset-map.json.",
                    "capture_id": b.capture_id,
                    "table": tid,
                    "where": {},
                    "scope": "rendered",
                    "panel_id": _canonical_panel_id(panel_id) or "all",
                    "evidence_paths": ["asset-map.json#ir.layers"],
                }

    loaded = b.load_table(tid)
    if loaded is None:
        return {
            "verifiable": False,
            "status": "UNVERIFIABLE_FROM_BUNDLE",
            "error_code": "MISSING_TABLE",
            "reason": f"Table '{tid}' is not packaged in this bundle.",
            "omission_note": omitted_by_id.get(tid),
            "capture_id": b.capture_id,
            "table": tid,
            "where": dict(where or {}),
            "scope": scope,
            "panel_id": _canonical_panel_id(panel_id) or "all",
            "evidence_paths": [],
        }

    cols, orig_rows = loaded
    rows = base_rows_override if base_rows_override is not None else orig_rows
    matched_pairs, missing_where_cols = _match_rows_checked(cols, rows, eff_where)
    if missing_where_cols:
        return {
            "verifiable": False,
            "status": "UNVERIFIABLE_FROM_BUNDLE",
            "error_code": "MISSING_FILTER_COLUMN",
            "reason": f"Filter column(s) {missing_where_cols} do not exist in table '{tid}'.",
            "remediation": f"Use valid column names from table '{tid}': {cols[:15]}.",
            "omission_note": omitted_by_id.get(tid),
            "capture_id": b.capture_id,
            "table": tid,
            "where": eff_where,
            "scope": scope,
            "panel_id": _canonical_panel_id(panel_id) or "all",
            "evidence_paths": [f"tables/{tid}.csv"],
        }

    matched_raw_ids = {rid for rid, _ in matched_pairs}
    rows_by_id = {rid: r for rid, r in matched_pairs}

    # Table scope (e.g. `nrow`, `count`, `distinct` on raw table)
    if scope == "table" and not layer_key and layer_id is None and not want_summary_obs:
        sorted_rids = sorted(matched_raw_ids)
        if want_distinct:
            ecol, erole = _find_entity_column(b, tid, cols, explicit_column=column, entity_role=entity_role)
            if not ecol:
                return {
                    "verifiable": False,
                    "status": "UNVERIFIABLE_FROM_BUNDLE",
                    "error_code": "MISSING_ENTITY_KEY",
                    "reason": (
                        f"Missing stable entity key column ({column or entity_role or 'subject'}) in table '{tid}'; "
                        "refusing to substitute row count for distinct entity count."
                    ),
                    "remediation": "Specify `column` or declare an entity binding in asset-map.json.",
                    "capture_id": b.capture_id,
                    "table": tid,
                    "where": eff_where,
                    "scope": "table",
                    "panel_id": _canonical_panel_id(panel_id) or "all",
                    "evidence_paths": [f"tables/{tid}.csv"],
                }
            vals = sorted({(r.get(ecol) or "").strip() for _, r in matched_pairs if (r.get(ecol) or "").strip() not in ("", "NA")})
            return {
                "verifiable": True,
                "status": "OK",
                "capture_id": b.capture_id,
                "table": tid,
                "where": eff_where,
                "scope": "table",
                "layer_id": None,
                "layer_key": None,
                "panel_id": _canonical_panel_id(panel_id) or "all",
                "unit": "distinct_entities",
                "entity_column": ecol,
                "entity_role": erole,
                "count": len(vals),
                "matched_row_ids": sorted_rids,
                "sample_ids": vals[:12],
                "excluded_sample_ids": [],
                "excluded_reasons": {},
                "evidence_paths": [f"tables/{tid}.csv"],
            }

        return {
            "verifiable": True,
            "status": "OK",
            "capture_id": b.capture_id,
            "table": tid,
            "where": eff_where,
            "scope": "table",
            "layer_id": None,
            "layer_key": None,
            "panel_id": _canonical_panel_id(panel_id) or "all",
            "unit": "table_rows",
            "count": len(sorted_rids),
            "matched_row_ids": sorted_rids,
            "sample_ids": _sample_entity_ids(b, tid, sorted_rids),
            "excluded_sample_ids": [],
            "excluded_reasons": {},
            "evidence_paths": [f"tables/{tid}.csv"],
        }

    # Rendered / layer-scoped resolution
    am = b.asset_map
    ir = am.get("ir") or {}
    layers = list(ir.get("layers") or [])
    all_lineage = list(am.get("lineage") or [])

    # Match layers referencing `tid`
    indexed_layers: list[tuple[int, dict[str, Any], list[dict[str, Any]]]] = []
    for idx, lyr in enumerate(layers):
        lid_num = lyr.get("layer_id")
        lins = [lin for lin in all_lineage if lin.get("layer_id") == lid_num]
        if lyr.get("raw_table") == tid or (not lyr.get("raw_table") and any(lin.get("table_id") == tid for lin in lins)):
            indexed_layers.append((idx, lyr, lins))

    # Apply explicit layer selector (`layer_key` or `layer_id`) if provided
    if layer_key is not None or layer_id is not None:
        selected = [
            tup
            for tup in indexed_layers
            if (layer_key is None or str(tup[1].get("semantic_key") or "") == str(layer_key))
            and (layer_id is None or str(tup[1].get("layer_id")) == str(layer_id))
        ]
        if not selected:
            return {
                "verifiable": False,
                "status": "UNVERIFIABLE_FROM_BUNDLE",
                "error_code": "UNKNOWN_LAYER_SCOPE",
                "reason": f"No layer on table '{tid}' matched layer_key={layer_key!r}, layer_id={layer_id!r}.",
                "candidate_layers": [
                    {"layer_id": l.get("layer_id"), "layer_key": l.get("semantic_key"), "geom": l.get("geom")}
                    for _, l, _ in indexed_layers
                ],
                "capture_id": b.capture_id,
                "table": tid,
                "where": eff_where,
                "scope": scope,
                "panel_id": _canonical_panel_id(panel_id) or "all",
                "evidence_paths": ["asset-map.json#ir.layers"],
            }
        candidates = selected
    else:
        if want_summary_obs:
            candidates = [t for t in indexed_layers if _layer_is_stat_aggregated(t[1], t[2])]
        else:
            # Prefer primary 1:1 data_mark layers (exclude GeomText/data_label and stat_aggregated summaries!)
            primary_marks = [
                t
                for t in indexed_layers
                if not _layer_is_data_label(t[1], t[2]) and not _layer_is_stat_aggregated(t[1], t[2])
            ]
            if primary_marks:
                candidates = primary_marks
            else:
                non_label = [t for t in indexed_layers if not _layer_is_data_label(t[1], t[2])]
                candidates = non_label or indexed_layers

    if not candidates:
        # Fallback for minimal legacy bundles with lineage but empty ir.layers
        guide_leaf_ids = set(((ir.get("guides") or {}).get("leaf_ids") or []))
        direct_lins = [
            lin
            for lin in all_lineage
            if lin.get("table_id") == tid
            and str(lin.get("leaf_id") or "") not in guide_leaf_ids
            and str(lin.get("semantic_role") or "") == "data_mark"
        ]
        if direct_lins and b.elements:
            leaf_ids = {str(lin["leaf_id"]) for lin in direct_lins if lin.get("leaf_id")}
            seen_marks: set[tuple[str, int]] = set()
            hit_rids: list[int] = []
            for el in b.elements:
                lid = str(el.get("leaf_id") or "")
                br = el.get("built_row_id")
                if lid in leaf_ids and br is not None:
                    mk = (lid, int(br))
                    if mk not in seen_marks and int(br) in matched_raw_ids:
                        seen_marks.add(mk)
                        hit_rids.append(int(br))
            sorted_rids = sorted(set(hit_rids))
            return {
                "verifiable": True,
                "status": "OK",
                "verification_basis": "lineage_element_binding",
                "capture_id": b.capture_id,
                "table": tid,
                "where": eff_where,
                "scope": "rendered",
                "layer_id": None,
                "layer_key": None,
                "panel_id": _canonical_panel_id(panel_id) or "all",
                "unit": "rendered_marks",
                "count": len(hit_rids),
                "matched_row_ids": sorted_rids,
                "sample_ids": _sample_entity_ids(b, tid, sorted_rids),
                "excluded_sample_ids": [],
                "excluded_reasons": {},
                "evidence_paths": [f"tables/{tid}.csv", "scene/elements.json"],
            }

        return {
            "verifiable": False,
            "status": "UNVERIFIABLE_FROM_BUNDLE",
            "error_code": "NO_LAYER_FOR_TABLE",
            "reason": f"No renderable layer bound to table '{tid}' found in asset-map.json.",
            "remediation": "Specify a valid `table` or query table-level `op='nrow'`.",
            "capture_id": b.capture_id,
            "table": tid,
            "where": eff_where,
            "scope": scope,
            "panel_id": _canonical_panel_id(panel_id) or "all",
            "evidence_paths": ["asset-map.json#ir.layers"],
        }

    # Evaluate every candidate layer
    evaluated = [
        _resolve_layer_rendered(b, lyr, idx, tid, matched_raw_ids, eff_where, panel_id, want_summary_obs)
        for idx, lyr, _ in candidates
    ]

    # Detect multi-layer conflict when caller did not specify `layer_key`/`layer_id`
    if len(evaluated) > 1:
        verifiable_evals = [e for e in evaluated if e.get("verifiable")]
        distinct_counts = {e.get("count") for e in verifiable_evals}
        distinct_row_sets = {tuple(e.get("matched_row_ids") or []) for e in verifiable_evals}
        if len(distinct_counts) > 1 or len(distinct_row_sets) > 1 or (verifiable_evals and len(verifiable_evals) < len(evaluated)):
            return {
                "verifiable": False,
                "status": "UNVERIFIABLE_FROM_BUNDLE",
                "error_code": "AMBIGUOUS_MULTILAYER_COUNT",
                "reason": (
                    f"Multiple data_mark layers bound to table '{tid}' yield conflicting rendered counts "
                    f"({sorted(distinct_counts)}); specify `layer_key` or `layer_id` explicitly."
                ),
                "remediation": "Add `layer_key` or `layer_id` to the claim to disambiguate which layer is counted.",
                "candidate_layers": [
                    {
                        "layer_id": e.get("layer_id"),
                        "layer_key": e.get("layer_key"),
                        "geom": e.get("geom"),
                        "verifiable": e.get("verifiable"),
                        "observed": e.get("count"),
                    }
                    for e in evaluated
                ],
                "capture_id": b.capture_id,
                "table": tid,
                "where": eff_where,
                "scope": scope,
                "panel_id": _canonical_panel_id(panel_id) or "all",
                "evidence_paths": ["asset-map.json#ir.layers"],
            }

    chosen = evaluated[0]
    if not chosen.get("verifiable"):
        return {
            **chosen,
            "capture_id": b.capture_id,
            "table": tid,
            "where": eff_where,
            "scope": scope,
        }

    matched_rids = list(chosen.get("matched_row_ids") or [])
    excluded_rids = list(chosen.get("excluded_row_ids") or [])

    # Check distinct entities on the rendered scope (e.g., faceted plots with repeated subjects!)
    ecol, erole = _find_entity_column(b, tid, cols, explicit_column=column, entity_role=entity_role)
    n_distinct_entities: int | None = None
    distinct_vals: list[str] = []
    if ecol:
        distinct_vals = sorted(
            {
                (rows_by_id[rid].get(ecol) or "").strip()
                for rid in matched_rids
                if rid in rows_by_id and (rows_by_id[rid].get(ecol) or "").strip() not in ("", "NA")
            }
        )
        n_distinct_entities = len(distinct_vals)

    if want_distinct:
        if not ecol:
            return {
                "verifiable": False,
                "status": "UNVERIFIABLE_FROM_BUNDLE",
                "error_code": "MISSING_ENTITY_KEY",
                "reason": (
                    f"Missing stable entity key column ({column or entity_role or 'subject'}) in table '{tid}'; "
                    "refusing to substitute mark/row count for distinct entities."
                ),
                "remediation": "Specify `column` or declare an entity binding in asset-map.json.",
                "capture_id": b.capture_id,
                "table": tid,
                "where": eff_where,
                "scope": "rendered",
                "layer_id": chosen.get("layer_id"),
                "layer_key": chosen.get("layer_key"),
                "panel_id": chosen.get("panel_id"),
                "evidence_paths": chosen.get("evidence_paths") or [],
            }
        return {
            **chosen,
            "capture_id": b.capture_id,
            "table": tid,
            "where": eff_where,
            "scope": "rendered",
            "unit": "distinct_entities",
            "entity_column": ecol,
            "entity_role": erole,
            "n_rendered_marks": chosen["count"],
            "count": n_distinct_entities,
            "sample_ids": distinct_vals[:12],
            "excluded_sample_ids": _sample_entity_ids(b, tid, excluded_rids),
        }

    out: dict[str, Any] = {
        **chosen,
        "capture_id": b.capture_id,
        "table": tid,
        "where": eff_where,
        "scope": "rendered",
        "sample_ids": _sample_entity_ids(b, tid, matched_rids),
        "excluded_sample_ids": _sample_entity_ids(b, tid, excluded_rids),
    }
    if n_distinct_entities is not None:
        out["n_distinct_entities"] = n_distinct_entities
        if ecol:
            out["entity_column"] = ecol
    return out
