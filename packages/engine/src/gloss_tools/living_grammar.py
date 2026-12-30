"""Gloss Living Figure Grammar (`gloss-living/v1`): Capability Detection, Auto-Composer & Anti-Abuse Gates (Module 07).

Provides a deterministic, zero-dependency compiler and 6-gate validator governing:
- Generation Grammar (scale/type preconditions, sample-size downgrade rules, epistemic anti-cherry-picking)
- Layout Grammar (figure sovereignty, 4 coordinate-coupled zones, canonical Context-Rail order, cognitive budgets, patchwork layout algebra)
- Interaction Grammar (L0..L3 progressive rhythm, context-preserving `dim_unmatched` projection, zero mark deletion)
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from . import _core_bridge
from .bundle import GlossBundle, load_bundle, parse_float, quantile_r7
from .workspace import read_workspace
from .references import record_ref, workspace_capture

GRAMMAR_VERSION = "gloss-living/v1"
LIVING_SPEC_KIND = "living_spec"
LIVING_SPEC_MIME = "application/vnd.gloss.living+json"

VALID_SURFACES = {"workspace", "workbench", "manuscript-plate", "scrolly-story", "figure-graph"}
VALID_VIEW_ELEMENTS = {
    "figure",
    "graph",
    "table",
    "inspector",
    "epistemic",
    "comments",
    "source",
    "legend",
    "story",
    "artifact",
}
VIEW_ELEMENT_ALIASES = {
    "fig": "figure",
    "figure": "figure",
    "graph": "graph",
    "table": "table",
    "inspector": "inspector",
    "inspect": "inspector",
    "epistemic": "epistemic",
    "trust": "epistemic",
    "comments": "comments",
    "comment": "comments",
    "source": "source",
    "code": "source",
    "legend": "legend",
    "story": "story",
    "artifact": "artifact",
}
BARE_VIEW_KEYWORDS = {
    "graph",
    "table",
    "inspector",
    "inspect",
    "epistemic",
    "trust",
    "comments",
    "source",
    "legend",
    "story",
}
VALID_ZONES = {"in_coord", "axis_marginal", "context_rail", "macro_surface", "hud", "drawer"}
VALID_SLOT_ORDERS = {"truth", "contrast", "epistemic", "discourse"}
SLOT_ORDER_RANK = {"truth": 0, "contrast": 1, "epistemic": 2, "discourse": 3}

VALID_PROJECTIONS = {"highlight", "dim_unmatched", "annotate", "pin_callout"}
FORBIDDEN_PROJECTIONS = {
    "delete",
    "delete_marks",
    "hide",
    "hide_marks",
    "remove",
    "remove_marks",
    "drop",
    "drop_marks",
    "move_data",
    "mutate_coords",
}

VALID_TRIGGERS = {"cutoff_gate", "point_or_brush", "clade_select", "entity_filter", "step_focus"}
VALID_OPS = frozenset(json.loads((Path(__file__).parent / "_assets/cutoff-operators.json").read_text(encoding="utf-8")))
VALID_PURPOSES = {"audit", "contrast", "stratify", "provenance", "navigate", "narrative"}

MARK_REGISTRY: dict[str, dict[str, Any]] = {
    "ThresholdRule": {
        "allowed_zones": {"in_coord", "context_rail"},
        "requires_numeric_binding": True,
        "requires_selection": True,
        "default_slot_order": "contrast",
        "default_purpose": "stratify",
    },
    "CladeHotspots": {
        "allowed_zones": {"in_coord", "context_rail"},
        "requires_capability": "has_trees",
        "default_slot_order": "contrast",
        "default_purpose": "stratify",
    },
    "MatrixCrosshair": {
        "allowed_zones": {"in_coord", "axis_marginal"},
        "requires_capability": "has_matrix_2d",
        "default_slot_order": "truth",
        "default_purpose": "navigate",
    },
    "ParallelProfileCard": {
        "allowed_zones": {"context_rail", "drawer"},
        "requires_capability": "has_matrix_2d",
        "default_slot_order": "contrast",
        "default_purpose": "contrast",
    },
    "UnentangleGrid": {
        "allowed_zones": {"drawer", "context_rail"},
        "requires_capability": "has_discrete_groups",
        "default_slot_order": "contrast",
        "default_purpose": "stratify",
    },
    "MarginalSpark": {
        "allowed_zones": {"axis_marginal"},
        "default_slot_order": "contrast",
        "default_purpose": "contrast",
    },
    "OmittedGhosts": {
        "allowed_zones": {"in_coord"},
        "requires_capability": "has_omitted",
        "default_slot_order": "contrast",
        "default_purpose": "audit",
    },
    "QuantileDistBar": {
        "allowed_zones": {"hud", "context_rail"},
        "requires_numeric_binding": True,
        "default_slot_order": "contrast",
        "default_purpose": "contrast",
    },
    "GroupContrastCard": {
        "allowed_zones": {"context_rail"},
        "default_slot_order": "contrast",
        "default_purpose": "contrast",
        "min_group_n": 3,
    },
    "FunnelStepBar": {
        "allowed_zones": {"context_rail"},
        "requires_capability": "has_funnel_or_omitted",
        "default_slot_order": "contrast",
        "default_purpose": "audit",
    },
    "EpistemicBalanceTree": {
        "allowed_zones": {"context_rail", "macro_surface"},
        "requires_capability": "has_epistemic_work",
        "default_slot_order": "epistemic",
        "default_purpose": "provenance",
    },
    "EntityMetroStrip": {
        "allowed_zones": {"context_rail", "macro_surface", "drawer"},
        "requires_capability": "has_multi_figure",
        "default_slot_order": "discourse",
        "default_purpose": "navigate",
    },
    "CustomSandbox": {
        "allowed_zones": {"context_rail", "drawer", "macro_surface"},
        "default_slot_order": "discourse",
        "default_purpose": "narrative",
        "escape_hatch": True,
    },
}

BUDGET_LIMITS = {
    "max_in_coord_default": 2,
    "max_context_rail_default": 3,
    "max_persistent_controls": 2,
    "max_marginal_per_axis": 1,
}

INTERNAL_GEOM_COLS = {
    "_row_id",
    "_raw_row_id",
    "panel",
    "group",
    "x",
    "y",
    "xmin",
    "xmax",
    "ymin",
    "ymax",
    "xend",
    "yend",
    "x0",
    "y0",
    "x1",
    "y1",
    "colour",
    "color",
    "fill",
    "alpha",
    "size",
    "shape",
    "stroke",
    "linetype",
    "linewidth",
    "angle",
    "hjust",
    "vjust",
    "family",
    "fontface",
    "lineheight",
    "node",
    "parent",
    "branch",
    "branch.length",
    "istip",
    "row_index",
    "col_index",
    "slice",
    "geometry",
}

CITATION_RE = re.compile(r"@(entity|evidence|hypothesis|figure)\(([^()\n]{1,512})\)")
LAYOUT_TOKEN_RE = re.compile(r"\s*(\(|\)|\[|\]|,|\||/|\*|@[0-9]+(?:\.[0-9]+)?|[A-Za-z0-9_.:-]+)")


def is_internal_table(table_id: str) -> bool:
    low = str(table_id or "").strip().lower()
    return low.startswith("built_layer") or low.startswith("built_") or low in ("layout", "panel_params")


def is_internal_col(col_name: str) -> bool:
    return str(col_name or "").strip().lower() in INTERNAL_GEOM_COLS


def parse_layout_algebra(expr: str) -> dict[str, Any]:
    """Parse a composable layout grammar expression supporting splits (`|`, `/`),
    tab groups (`[v1, v2]`), optional weights (`@0.65`), and typed view elements
    (e.g. `figure:sp4@0.65 | [inspector, table:sp4.raw, graph]@0.35`) as well as
    backward-compatible patchwork figure expressions like `(figA | figB) / figC`.
    """
    raw = str(expr or "").strip()
    if not raw:
        return {"ok": False, "error": "Empty layout expression.", "figures": [], "views": []}

    rs_parsed = _core_bridge.parse_layout_algebra_fast(raw)
    if rs_parsed is not None:
        return rs_parsed

    tokens: list[str] = []
    pos = 0
    while pos < len(raw):
        m = LAYOUT_TOKEN_RE.match(raw, pos)
        if not m:
            return {"ok": False, "error": f"Unexpected token near {raw[pos:pos + 16]!r}", "figures": [], "views": []}
        tokens.append(m.group(1))
        pos = m.end()

    idx = 0
    figs: list[str] = []
    view_refs: list[dict[str, Any]] = []
    has_composable = False

    def peek() -> str | None:
        return tokens[idx] if idx < len(tokens) else None

    def consume(expected: str | None = None) -> str:
        nonlocal idx
        tok = peek()
        if tok is None:
            raise ValueError("Unexpected end of layout expression.")
        if expected is not None and tok != expected:
            raise ValueError(f"Expected {expected!r}, got {tok!r}.")
        idx += 1
        return tok

    def maybe_weight() -> float | None:
        tok = peek()
        if tok and tok.startswith("@"):
            consume()
            val = parse_float(tok[1:])
            if val is None or val <= 0:
                raise ValueError(f"Invalid split weight {tok!r}; expected positive number.")
            return round(val, 6)
        return None

    def attach_weights(op: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        node: dict[str, Any] = {"op": op, "children": items}
        if any("weight" in ch for ch in items):
            raw_w = [float(ch.get("weight", 1.0)) for ch in items]
            total = sum(raw_w) or 1.0
            node["weights"] = [round(w / total, 4) for w in raw_w]
        return node

    def parse_col() -> dict[str, Any]:
        # `/` has lower precedence (vertical stack of rows)
        items = [parse_row()]
        while peek() == "/":
            consume("/")
            items.append(parse_row())
        return items[0] if len(items) == 1 else attach_weights("col", items)

    def parse_row() -> dict[str, Any]:
        # `|` has higher precedence (horizontal side-by-side panels)
        items = [parse_weighted_atom()]
        while peek() == "|":
            consume("|")
            items.append(parse_weighted_atom())
        return items[0] if len(items) == 1 else attach_weights("row", items)

    def parse_weighted_atom() -> dict[str, Any]:
        node = parse_atom()
        w = maybe_weight()
        if w is not None:
            node = dict(node, weight=w)
        return node

    def parse_view_token(tok: str) -> dict[str, Any]:
        nonlocal has_composable
        if ":" in tok:
            raw_kind, target = tok.split(":", 1)
            kind_low = raw_kind.strip().lower()
            if kind_low not in VIEW_ELEMENT_ALIASES:
                raise ValueError(
                    f"Unknown view element type {raw_kind!r}; expected one of {sorted(VALID_VIEW_ELEMENTS)}."
                )
            comp = VIEW_ELEMENT_ALIASES[kind_low]
            has_composable = True
            target = target.strip()
            props: dict[str, Any] = {}
            ref_entry: dict[str, Any] = {"component": comp}
            if comp == "artifact":
                if not target:
                    raise ValueError("`artifact:<artifact_id>` requires an artifact ID.")
                props["artifact_id"] = target
                ref_entry["artifact_id"] = target
            elif comp == "table":
                if target:
                    if "." in target:
                        fig_part, tbl_part = target.split(".", 1)
                        if fig_part:
                            props["figure"] = fig_part
                            ref_entry["figure"] = fig_part
                            if fig_part not in figs:
                                figs.append(fig_part)
                        if tbl_part:
                            props["table"] = tbl_part
                            ref_entry["table"] = tbl_part
                    else:
                        props["figure"] = target
                        ref_entry["figure"] = target
                        if target not in figs:
                            figs.append(target)
            elif comp == "figure":
                if target:
                    props["figure"] = target
                    ref_entry["figure"] = target
                    if target not in figs:
                        figs.append(target)
            elif comp in ("inspector", "epistemic", "comments", "source"):
                if target and target != "active":
                    props["figure"] = target
                    ref_entry["figure"] = target
                    if target not in figs:
                        figs.append(target)
            elif target:
                props["target"] = target
                ref_entry["target"] = target

            view_refs.append(ref_entry)
            out: dict[str, Any] = {"op": "view", "component": comp, "props": props}
            if "figure" in props:
                out["figure"] = props["figure"]
            if "table" in props:
                out["table"] = props["table"]
            if "artifact_id" in props:
                out["artifact_id"] = props["artifact_id"]
            return out

        low = tok.lower()
        if low in BARE_VIEW_KEYWORDS:
            comp = VIEW_ELEMENT_ALIASES[low]
            has_composable = True
            view_refs.append({"component": comp})
            return {"op": "view", "component": comp, "props": {}}

        if tok not in figs:
            figs.append(tok)
        view_refs.append({"component": "figure", "figure": tok})
        return {"op": "leaf", "figure": tok}

    def parse_atom() -> dict[str, Any]:
        nonlocal has_composable
        tok = peek()
        if tok == "(":
            consume("(")
            node = parse_col()
            consume(")")
            return node
        if tok == "[":
            consume("[")
            has_composable = True
            tab_items: list[dict[str, Any]] = []
            active_idx = 0
            while True:
                is_active = False
                if peek() == "*":
                    consume("*")
                    is_active = True
                t = peek()
                if t is None or t in ("]", ",", "(", ")", "[", "|", "/") or t.startswith("@"):
                    raise ValueError(f"Expected view element inside tab group, got {t!r}.")
                item_node = parse_view_token(consume())
                if is_active:
                    active_idx = len(tab_items)
                tab_items.append(item_node)
                if peek() == ",":
                    consume(",")
                    continue
                break
            consume("]")
            if not tab_items:
                raise ValueError("Tab group `[]` cannot be empty.")
            return {"op": "tabs", "children": tab_items, "active": active_idx}
        if tok is None or tok in (")", "]", ",", "|", "/", "*") or tok.startswith("@"):
            raise ValueError(f"Unexpected operator {tok!r} in layout expression.")
        return parse_view_token(consume())

    try:
        ast = parse_col()
        if idx != len(tokens):
            raise ValueError(f"Trailing token {tokens[idx]!r} in layout expression.")
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "figures": [], "views": []}

    return {
        "ok": True,
        "ast": ast,
        "figures": figs,
        "views": view_refs,
        "has_composable_views": has_composable,
    }


def _collect_table_profiles(b: GlossBundle) -> dict[str, Any]:
    """Profile all non-internal business tables and identify numeric vs categorical columns."""
    schema_tables = b.table_schemas if isinstance(b.table_schemas, dict) else {}
    tids = list(schema_tables.keys())
    if not tids:
        for rel in b.list_files():
            if rel.startswith("tables/") and rel.endswith(".csv"):
                tids.append(Path(rel).stem)

    business: dict[str, Any] = {}
    all_tables: dict[str, Any] = {}
    entity_tokens: set[str] = set()
    primary_table: str | None = None
    member_fields = b.member_delimiters
    identifiers = {(bind.get("table_id"), bind.get("column")) for entity in b.asset_map.get("entities") or []
                   for bind in entity.get("bindings") or []}

    for tid in tids:
        loaded = b.load_table(tid)
        if not loaded:
            continue
        cols, rows = loaded
        internal_tbl = is_internal_table(tid)
        num_fields: dict[str, dict[str, Any]] = {}
        cat_fields: dict[str, dict[str, Any]] = {}

        for col in cols:
            if is_internal_col(col):
                continue
            vals = [str(r.get(col, "")).strip() for r in rows]
            non_empty = [v for v in vals if v and v not in ("NA", "NaN", "null", "None")]
            if not non_empty:
                continue
            delim = member_fields.get((tid, col))
            if delim:
                members = dict.fromkeys(
                    part.strip() for value in non_empty for part in delim.split(value)
                    if part.strip() not in ("", "NA", "NaN", "null", "None")
                )
                cat_fields[col] = {
                    "n_valid": len(non_empty), "n_distinct": len(set(non_empty)),
                    "n_members": len(members), "sample": list(members)[:12],
                }
                if not internal_tbl:
                    entity_tokens.update(members)
                continue

            parsed_nums = [parse_float(v) for v in non_empty]
            valid_nums = [x for x in parsed_nums if x is not None]
            # Treat as numeric if >= 80% of non-empty entries parse cleanly as finite numbers
            is_key = (tid, col) in identifiers or col.lower() in {"id", "row_name", "row_label"} or col.lower().endswith("_id")
            if not is_key and len(valid_nums) >= len(non_empty) * 0.8:
                svals = sorted(valid_nums)
                uniq_n = len(set(svals))
                num_fields[col] = {
                    "min": round(svals[0], 6),
                    "max": round(svals[-1], 6),
                    "median": round(quantile_r7(svals, 0.5), 6),
                    "q25": round(quantile_r7(svals, 0.25), 6),
                    "q75": round(quantile_r7(svals, 0.75), 6),
                    "n_valid": len(svals),
                    "n_distinct": uniq_n,
                }
            else:
                uniq_vals = list(dict.fromkeys(non_empty))
                cat_fields[col] = {
                    "n_valid": len(non_empty),
                    "n_distinct": len(uniq_vals),
                    "sample": uniq_vals[:12],
                }
                if not internal_tbl:
                    for v in uniq_vals[:300]:
                        entity_tokens.add(v)

        profile = {
            "table_id": tid,
            "is_internal": internal_tbl,
            "n_rows": len(rows),
            "columns": cols,
            "numeric_fields": num_fields,
            "categorical_fields": cat_fields,
        }
        all_tables[tid] = profile
        if not internal_tbl:
            business[tid] = profile
            if primary_table is None or tid == "raw" or tid.startswith("matrix_"):
                if primary_table != "raw":
                    primary_table = tid

    # Also harvest entity sample values & text labels for citation resolution
    for ent in b.asset_map.get("entities") or []:
        for sv in ent.get("sample_values") or []:
            tok = str(sv or "").strip()
            if tok:
                entity_tokens.add(tok)
        for bind in ent.get("bindings") or []:
            btid = str(bind.get("table_id") or "")
            bcol = str(bind.get("column") or "")
            if btid and bcol and (btid, bcol) not in member_fields:
                loaded = b.load_table(btid)
                if loaded:
                    for r in loaded[1][:500]:
                        tok = str(r.get(bcol, "")).strip()
                        if tok and tok != "NA":
                            entity_tokens.add(tok)

    for tr in (b.asset_map.get("ir") or {}).get("trees") or []:
        for nd in tr.get("nodes") or []:
            for ml in nd.get("member_labels") or []:
                tok = str(ml or "").strip()
                if tok:
                    entity_tokens.add(tok)

    return {
        "primary_table": primary_table or (next(iter(all_tables.keys()), None)),
        "business_tables": business,
        "all_tables": all_tables,
        "entity_tokens": entity_tokens,
    }


def _extract_panel_scales_and_axes(b: GlossBundle) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Extract read-only panel bounding boxes / data domains and map aesthetic field names to panel axes."""
    ir = b.asset_map.get("ir") or {}
    panels_raw = ir.get("panels") or []
    panels_meta: list[dict[str, Any]] = []
    panel_by_id: dict[str, dict[str, Any]] = {}

    for p in panels_raw:
        pid = str(p.get("panel_id") or "P1")
        entry = {
            "panel_id": pid,
            "panel_role": p.get("panel_role"),
            "coord": p.get("coord"),
            "flipped": bool(p.get("flipped", False)),
            "bbox_pt": p.get("bbox_pt"),
            "x_domain": p.get("x_domain"),
            "y_domain": p.get("y_domain"),
            "x_data_domain": p.get("x_data_domain"),
            "y_data_domain": p.get("y_data_domain"),
            "x_trans": p.get("x_trans"),
            "y_trans": p.get("y_trans"),
            "row_slice_range": p.get("row_slice_range"),
            "col_slice_range": p.get("col_slice_range"),
        }
        panels_meta.append(entry)
        panel_by_id[pid] = entry

    axis_bindings: dict[str, dict[str, Any]] = {}
    default_pid = panels_meta[0]["panel_id"] if panels_meta else "P1"
    for lyr in ir.get("layers") or []:
        aes = lyr.get("aes") or {}
        rtid = str(lyr.get("raw_table") or "raw")
        p0 = panel_by_id.get(default_pid)
        for ax in ("x", "y"):
            fld = str(aes.get(ax) or "").strip()
            if not fld or is_internal_col(fld):
                continue
            if fld not in axis_bindings:
                dom = None
                trans = None
                if p0:
                    dom = p0.get(f"{ax}_data_domain") or p0.get(f"{ax}_domain")
                    trans = p0.get(f"{ax}_trans")
                axis_bindings[fld] = {
                    "field": fld,
                    "table_id": rtid,
                    "panel_id": default_pid,
                    "axis": ax,
                    "domain": dom,
                    "trans": trans,
                    "bbox_pt": p0.get("bbox_pt") if p0 else None,
                }
    return panels_meta, axis_bindings


def detect_figure_capabilities(
    bundle_or_path: GlossBundle | str | Path,
    *,
    work_dir: str | Path | None = None,
    include_entity_tokens: bool = False,
) -> dict[str, Any]:
    """Deterministically detect all structural & epistemic capabilities of a single `.gloss` crystal."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    fig_id = b.stem_path().stem
    am = b.asset_map
    ir = am.get("ir") or {}
    sc = am.get("scene") or {}
    eng = str((am.get("page") or {}).get("engine") or "unknown")

    # Trees
    trees = ir.get("trees") or []
    has_trees = bool(trees and any(isinstance(t, dict) and (t.get("nodes") or []) for t in trees))

    # 2D Matrix detection (vector built_col_id OR heatmap_body panels / matrix_* tables)
    els = b.elements
    has_built_col_id = any(isinstance(e, dict) and e.get("built_col_id") is not None for e in els[:4000])
    panels_meta, axis_bindings = _extract_panel_scales_and_axes(b)
    has_heatmap_panel = any(p.get("panel_role") == "heatmap_body" for p in panels_meta)

    tprof = _collect_table_profiles(b)
    matrix_tables = [tid for tid in tprof["business_tables"] if tid.lower().startswith("matrix_")]
    has_matrix_2d = bool(has_built_col_id or has_heatmap_panel or (eng == "heatmap" and matrix_tables))

    # Funnel & silent row drops
    funnel = ir.get("data_funnel")
    has_data_funnel = bool(isinstance(funnel, dict) and (funnel.get("n_upstream") or funnel.get("steps")))
    omitted_rows = b.omitted if isinstance(b.omitted, list) else ((b.omitted or {}).get("omitted") or [])
    n_layer_drops = sum(
        len(((lyr.get("row_accounting") or {}).get("dropped_raw_row_ids")) or [])
        for lyr in (ir.get("layers") or [])
    )
    has_omitted = bool(omitted_rows or n_layer_drops > 0)

    # Discrete color/fill grouping (for UnentangleGrid small-multiples lens)
    discrete_group_scale_id: str | None = None
    discrete_group_levels: list[dict[str, str]] = []
    if not has_matrix_2d:
        for sc_it in ir.get("scales") or []:
            aes_it = str(sc_it.get("aesthetic") or "").lower()
            if str(sc_it.get("scale_type") or "").lower() == "discrete" and (
                aes_it.startswith("colour") or aes_it.startswith("color") or aes_it.startswith("fill")
            ):
                mp_it = sc_it.get("map") or []
                if 2 <= len(mp_it) <= 8:
                    discrete_group_scale_id = str(sc_it.get("scale_id") or "")
                    discrete_group_levels = [
                        {
                            "domain": str(m.get("domain") or ""),
                            "label": str(m.get("label") or m.get("domain") or ""),
                            "color": str(m.get("value") or "#334155"),
                        }
                        for m in mp_it
                        if str(m.get("domain") or "")
                    ]
                    break
    has_discrete_groups = len(discrete_group_levels) >= 2

    # Dense raster metadata
    rasters_meta = sc.get("rasters_meta") or []
    has_rasters_meta = bool(rasters_meta)

    # Epistemic ledger
    ws = read_workspace(b, work_dir=work_dir)
    hyps = ws.get("hypotheses") or []
    evs = ws.get("evidence") or []
    decs = ws.get("decisions") or []
    by_st = ws.get("hypotheses_by_status") or {}
    n_refuted = int(by_st.get("refutes") or sum(1 for h in hyps if h.get("reverification_status") == "refutes"))
    n_supported = int(by_st.get("supports") or sum(1 for h in hyps if h.get("reverification_status") == "supports"))
    n_unmeasured = int(by_st.get("unmeasured") or sum(1 for h in hyps if h.get("reverification_status") == "unmeasured"))
    has_epistemic_work = bool(hyps or evs or decs)

    # Numeric fields across business tables (for distribution & contrast pack)
    numeric_candidates: list[dict[str, Any]] = []
    for tid, tinfo in tprof["business_tables"].items():
        for col, cmeta in (tinfo.get("numeric_fields") or {}).items():
            if cmeta["n_valid"] >= 5 and cmeta["n_distinct"] >= 3:
                numeric_candidates.append(
                    {
                        "table_id": tid,
                        "field": col,
                        "min": cmeta["min"],
                        "max": cmeta["max"],
                        "median": cmeta["median"],
                        "n_valid": cmeta["n_valid"],
                        "n_distinct": cmeta["n_distinct"],
                        "axis_binding": axis_bindings.get(col),
                    }
                )

    recommended_packs: list[str] = []
    if has_trees:
        recommended_packs.append("pack-dendro-clade")
    if has_matrix_2d:
        recommended_packs.append("pack-matrix-2d")
    if has_discrete_groups:
        recommended_packs.append("pack-unentangle-facets")
    if has_data_funnel or has_omitted:
        recommended_packs.append("pack-funnel-xray")
    if numeric_candidates:
        recommended_packs.append("pack-dist-contrast")
    if has_epistemic_work:
        recommended_packs.append("pack-epistemic-balance")

    out: dict[str, Any] = {
        "figure_id": fig_id,
        "engine": eng,
        "capture_id": b.capture_id,
        "workspace_capture_id": workspace_capture(ws, b.capture_id),
        "has_trees": has_trees,
        "n_trees": len(trees),
        "has_matrix_2d": has_matrix_2d,
        "has_member_sets": bool(b.member_delimiters),
        "has_built_col_id": has_built_col_id,
        "matrix_tables": matrix_tables,
        "has_discrete_groups": has_discrete_groups,
        "discrete_group_count": len(discrete_group_levels),
        "discrete_group_scale_id": discrete_group_scale_id,
        "discrete_group_levels": discrete_group_levels,
        "has_data_funnel": has_data_funnel,
        "has_omitted": has_omitted,
        "has_funnel_or_omitted": has_data_funnel or has_omitted,
        "n_dropped_rows": max(len(omitted_rows), n_layer_drops),
        "has_rasters_meta": has_rasters_meta,
        "n_rasters": len(rasters_meta),
        "has_epistemic_work": has_epistemic_work,
        "n_evidence": len(evs),
        "n_hypotheses": len(hyps),
        "n_supported_hypotheses": n_supported,
        "n_refuted_hypotheses": n_refuted,
        "n_unmeasured_hypotheses": n_unmeasured,
        "evidence_ids": [str(e.get("evidence_id") or "") for e in evs if e.get("evidence_id")],
        "evidence_missing_source_uri": [
            str(e.get("evidence_id") or "")
            for e in evs
            if e.get("evidence_id") and not str(e.get("source_uri") or "").strip()
        ],
        "hypothesis_ids": [str(h.get("hypothesis_id") or "") for h in hyps if h.get("hypothesis_id")],
        "primary_table": tprof["primary_table"],
        "business_tables": {
            tid: {
                "n_rows": info["n_rows"],
                "numeric_fields": info["numeric_fields"],
                "categorical_fields": info["categorical_fields"],
            }
            for tid, info in tprof["business_tables"].items()
        },
        "all_table_columns": {tid: info["columns"] for tid, info in tprof["all_tables"].items()},
        "numeric_candidates": numeric_candidates[:20],
        "axis_bindings": axis_bindings,
        "panels": panels_meta,
        "recommended_packs": recommended_packs,
    }
    if include_entity_tokens:
        out["_entity_tokens"] = tprof["entity_tokens"]
    return out


def _is_bundle_target(p: Path) -> bool:
    if p.is_dir():
        return (p / "asset-map.json").is_file()
    if p.is_file():
        return p.name.lower().endswith((".gloss.zip", ".gloss.tar.gz", ".gloss.tgz", ".gloss.html", ".html", ".zip"))
    return False


def detect_capabilities(
    target_or_bundle: GlossBundle | str | Path,
    *,
    work_dir: str | Path | None = None,
    include_entity_tokens: bool = False,
) -> dict[str, Any]:
    """Detect deterministic structural & epistemic capabilities across a single figure or multi-figure project space."""
    if isinstance(target_or_bundle, GlossBundle):
        fc = detect_figure_capabilities(target_or_bundle, work_dir=work_dir, include_entity_tokens=include_entity_tokens)
        return {
            "ok": True,
            "gate_status": "PASS",
            "scope": "figure",
            "n_figures": 1,
            "primary_figure_id": fc["figure_id"],
            "has_multi_figure": False,
            "figures": {fc["figure_id"]: fc},
            "recommended_packs": fc["recommended_packs"],
        }

    p = Path(target_or_bundle).resolve()
    if _is_bundle_target(p):
        b = load_bundle(p)
        fc = detect_figure_capabilities(b, work_dir=work_dir, include_entity_tokens=include_entity_tokens)
        return {
            "ok": True,
            "gate_status": "PASS",
            "scope": "figure",
            "n_figures": 1,
            "primary_figure_id": fc["figure_id"],
            "has_multi_figure": False,
            "figures": {fc["figure_id"]: fc},
            "recommended_packs": fc["recommended_packs"],
        }

    if not p.is_dir():
        raise FileNotFoundError(f"Gloss target not found: {p}")

    bundle_paths = sorted(
        [c for c in p.glob("*.gloss") if c.is_dir() and (c / "asset-map.json").is_file()]
        + list(p.glob("*.gloss.zip"))
    )
    figs: dict[str, dict[str, Any]] = {}
    packs_set: list[str] = []
    for bp in bundle_paths:
        try:
            b = load_bundle(bp)
            fc = detect_figure_capabilities(b, include_entity_tokens=include_entity_tokens)
            figs[fc["figure_id"]] = fc
            for pk in fc["recommended_packs"]:
                if pk not in packs_set:
                    packs_set.append(pk)
        except Exception:
            continue

    has_multi = len(figs) >= 2
    if has_multi and "pack-entity-metro" not in packs_set:
        packs_set.append("pack-entity-metro")

    return {
        "ok": True,
        "gate_status": "PASS" if figs else "WARN",
        "scope": "project",
        "project_dir": str(p),
        "n_figures": len(figs),
        "primary_figure_id": next(iter(figs.keys()), None),
        "has_multi_figure": has_multi,
        "figures": figs,
        "recommended_packs": packs_set,
    }


def _build_citation_index(caps: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    idx: dict[str, dict[str, list[str]]] = {k: {} for k in ("entity", "figure", "evidence", "hypothesis")}
    for fid, fc in caps["figures"].items():
        idx["figure"][fid] = [fid]
        idx["entity"].update({e: [e] for e in fc.get("_entity_tokens", ())})
        if fc["workspace_capture_id"] != fc["capture_id"]:
            continue
        for kind in ("evidence", "hypothesis"):
            for key in fc[kind + "_ids"]:
                qualified = record_ref(fid, fc["capture_id"], key)
                for alias in (key, qualified):
                    idx[kind].setdefault(alias, []).append(qualified)
    return idx


def _resolve_citation(kind: str, ref_id: str, location: str, cite_idx: dict[str, dict[str, list[str]]],
                      diagnostics: list[dict[str, Any]]) -> str:
    candidates = cite_idx[kind].get(ref_id, [])
    if len(candidates) == 1:
        return candidates[0]
    diagnostics.append({
        "severity": "FAIL", "location": location, "candidates": candidates,
        "error_code": "AMBIGUOUS_RECORD" if candidates else "ERR_GRAMMAR_EPISTEMIC_IMBALANCE",
        "message": f"{'Ambiguous' if candidates else 'Dangling or stale'} @{kind}({ref_id}) citation.",
        "retry_guidance": "Use one fully qualified candidate." if candidates else "Check figure version and record ID.",
    })
    return ref_id


def _check_citations(
    text: str,
    location: str,
    cite_idx: dict[str, dict[str, list[str]]],
    diagnostics: list[dict[str, Any]],
) -> str:
    def resolve(match: re.Match[str]) -> str:
        ref = _resolve_citation(match[1], match[2].strip(), location, cite_idx, diagnostics)
        return f"@{match[1]}({ref})"

    if re.search(r"(?<![a-zA-Z_\d])\d", CITATION_RE.sub(" ", text)):
        diagnostics.append({
            "severity": "WARN", "error_code": "UNVERIFIED_NUMERIC_PROSE", "location": location,
            "message": "Free-text numbers have not been checked against the source data.",
            "retry_guidance": "Use a row-bound value in artifact preview or audit a structured claim.",
        })
    return CITATION_RE.sub(resolve, text)


def validate_living_spec(
    target_or_bundle: GlossBundle | str | Path,
    spec: dict[str, Any] | str,
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Validate and normalize a `gloss-living/v1` AST against all 6 anti-abuse grammar gates."""
    if isinstance(spec, str):
        try:
            raw_spec = json.loads(spec)
        except json.JSONDecodeError as exc:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "ERR_GRAMMAR_SCHEMA_INVALID",
                "summary": f"Invalid JSON in living_spec: {exc}",
                "diagnostics": [
                    {
                        "severity": "FAIL",
                        "error_code": "ERR_GRAMMAR_SCHEMA_INVALID",
                        "location": "root",
                        "message": f"JSON parse error: {exc}",
                    }
                ],
                "retry_guidance": "Provide valid JSON matching the `gloss-living/v1` schema.",
            }
    else:
        raw_spec = spec

    if not isinstance(raw_spec, dict):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_GRAMMAR_SCHEMA_INVALID",
            "summary": "Living spec root must be a JSON object.",
            "diagnostics": [
                {
                    "severity": "FAIL",
                    "error_code": "ERR_GRAMMAR_SCHEMA_INVALID",
                    "location": "root",
                    "message": "Spec must be a JSON object.",
                }
            ],
            "retry_guidance": "Emit a JSON object with `grammar: 'gloss-living/v1'`, `surface`, `selections`, and `views`.",
        }

    caps = detect_capabilities(target_or_bundle, work_dir=work_dir, include_entity_tokens=True)
    figs: dict[str, dict[str, Any]] = caps.get("figures") or {}
    primary_fid = caps.get("primary_figure_id")
    cite_idx = _build_citation_index(caps)
    diagnostics: list[dict[str, Any]] = []

    def fail(code: str, loc: str, msg: str, hint: str) -> None:
        diagnostics.append(
            {"severity": "FAIL", "error_code": code, "location": loc, "message": msg, "retry_guidance": hint}
        )

    def warn(code: str, loc: str, msg: str, hint: str = "") -> None:
        diagnostics.append(
            {"severity": "WARN", "error_code": code, "location": loc, "message": msg, "retry_guidance": hint}
        )

    # Gate 1: Grammar header & Surface schema
    gver = str(raw_spec.get("grammar") or "").strip()
    if gver != GRAMMAR_VERSION:
        fail(
            "ERR_GRAMMAR_SCHEMA_INVALID",
            "grammar",
            f"Unsupported or missing grammar version {gver!r}; expected {GRAMMAR_VERSION!r}.",
            f"Set `\"grammar\": \"{GRAMMAR_VERSION}\"`.",
        )

    surf = raw_spec.get("surface") if isinstance(raw_spec.get("surface"), dict) else {}
    # Optional editorial copy belongs to the presentation. It must never
    # supply verification results, change a statement or create new links.
    guides = raw_spec.get("record_guides", {})
    if not isinstance(guides, dict):
        fail("ERR_GRAMMAR_SCHEMA_INVALID", "record_guides", "Expected a map keyed by record ID.", "Use an object.")
        guides = {}
    for rid, guide in guides.items():
        guide = guide if isinstance(guide, dict) else {}
        source = guide.get("source")
        groups = guide.get("objects")
        if not (
            isinstance(rid, str) and rid and isinstance(source, str) and source.strip()
            and isinstance(guide.get("title"), str) and guide["title"].strip()
            and isinstance(guide.get("summary", ""), str)
            and isinstance(groups, list) and groups and all(
                isinstance(row, list) and len(row) == 2 and isinstance(row[0], str) and row[0].strip()
                and isinstance(row[1], list) and row[1]
                and all(isinstance(name, str) and name.strip() and name in source for name in row[1])
                for row in groups
            )
        ):
            fail("ERR_GRAMMAR_SCHEMA_INVALID", f"record_guides.{rid}", "Invalid reading guide or object absent from source.",
                 "Provide the exact source text, a short title and [label, [verbatim names]] rows.")
    surf_type = str(surf.get("type") or "workbench").strip().lower()
    if surf_type not in VALID_SURFACES:
        fail(
            "ERR_GRAMMAR_SCHEMA_INVALID",
            "surface.type",
            f"Unknown surface type {surf_type!r}.",
            f"Choose one of {sorted(VALID_SURFACES)}.",
        )

    layout_ast = None
    layout_expr = surf.get("layout")
    if layout_expr:
        parsed_lay = parse_layout_algebra(str(layout_expr))
        if not parsed_lay["ok"]:
            fail(
                "ERR_GRAMMAR_SCHEMA_INVALID",
                "surface.layout",
                f"Invalid layout algebra expression {layout_expr!r}: {parsed_lay['error']}",
                "Use composable expressions like `(figA | figB) / figC` or `figure:figA@0.65 | [inspector, table:figA, graph]@0.35`.",
            )
        else:
            layout_ast = parsed_lay["ast"]
            for lfid in parsed_lay["figures"]:
                if lfid not in figs:
                    fail(
                        "ERR_GRAMMAR_BINDING_NOT_FOUND",
                        "surface.layout",
                        f"Figure {lfid!r} referenced in surface.layout does not exist in target space.",
                        f"Use one of available figures: {sorted(figs.keys())}.",
                    )
            for vref in parsed_lay.get("views") or []:
                if vref.get("component") == "table" and vref.get("table") and vref.get("figure") in figs:
                    fc_t = figs[vref["figure"]]
                    known_tbls = set((fc_t.get("all_table_columns") or {}).keys())
                    if known_tbls and vref["table"] not in known_tbls:
                        fail(
                            "ERR_GRAMMAR_BINDING_NOT_FOUND",
                            "surface.layout",
                            f"Table {vref['table']!r} referenced in surface.layout does not exist in figure {vref['figure']!r}.",
                            f"Use one of available tables: {sorted(known_tbls)}.",
                        )

    ws_layout_expr = surf.get("workspace_layout")
    ws_layout_ast = None
    if ws_layout_expr:
        parsed_ws = parse_layout_algebra(str(ws_layout_expr))
        if not parsed_ws["ok"]:
            fail(
                "ERR_GRAMMAR_SCHEMA_INVALID",
                "surface.workspace_layout",
                f"Invalid workspace_layout expression {ws_layout_expr!r}: {parsed_ws['error']}",
                "Use composable expressions like `figure:figA@0.65 | [inspector, table:figA, graph]@0.35`.",
            )
        else:
            ws_layout_ast = parsed_ws["ast"]
            for lfid in parsed_ws["figures"]:
                if lfid not in figs:
                    fail(
                        "ERR_GRAMMAR_BINDING_NOT_FOUND",
                        "surface.workspace_layout",
                        f"Figure {lfid!r} referenced in surface.workspace_layout does not exist in target space.",
                        f"Use one of available figures: {sorted(figs.keys())}.",
                    )

    # Check Living Legend & Story Step citations (Gate 6: Epistemic integrity)
    legend_text = str(surf.get("legend") or "")
    if legend_text:
        legend_text = _check_citations(legend_text, "surface.legend", cite_idx, diagnostics)

    norm_steps: list[dict[str, Any]] = []
    raw_steps = surf.get("steps") or []
    if raw_steps and not isinstance(raw_steps, list):
        fail("ERR_GRAMMAR_SCHEMA_INVALID", "surface.steps", "`surface.steps` must be a list.", "Provide a list of step objects.")
    elif isinstance(raw_steps, list):
        for s_idx, st in enumerate(raw_steps):
            if not isinstance(st, dict):
                fail("ERR_GRAMMAR_SCHEMA_INVALID", f"surface.steps[{s_idx}]", "Each step must be an object.", "Use `{step_id, title, summary, figures}`.")
                continue
            sfids = [str(f) for f in (st.get("figures") or [])]
            for sf in sfids:
                if sf not in figs:
                    fail(
                        "ERR_GRAMMAR_BINDING_NOT_FOUND",
                        f"surface.steps[{s_idx}].figures",
                        f"Unknown figure {sf!r} in narrative step.",
                        f"Available figures: {sorted(figs.keys())}.",
                    )
            summary = _check_citations(str(st.get("summary") or ""), f"surface.steps[{s_idx}].summary", cite_idx, diagnostics)
            focus_hyp = st.get("focus_hypothesis")
            if focus_hyp:
                focus_hyp = _resolve_citation("hypothesis", str(focus_hyp), f"surface.steps[{s_idx}].focus_hypothesis",
                                              cite_idx, diagnostics)
            norm_steps.append(
                {
                    "step_id": str(st.get("step_id") or f"step_{s_idx + 1}"),
                    "title": str(st.get("title") or f"步骤 {s_idx + 1}"),
                    "summary": summary,
                    "figures": sfids or ([primary_fid] if primary_fid else []),
                    "view_id": st.get("view_id"),
                    "highlight_entities": [str(e) for e in (st.get("highlight_entities") or [])],
                    "focus_hypothesis": focus_hyp,
                }
            )

    # Gate 2 & 3: Selections validation (table/field bindings + scale validity)
    raw_sels = raw_spec.get("selections") or {}
    if not isinstance(raw_sels, dict):
        fail("ERR_GRAMMAR_SCHEMA_INVALID", "selections", "`selections` must be an object map.", "Use `{sel_name: {trigger, bind, ...}}`.")
        raw_sels = {}

    norm_sels: dict[str, dict[str, Any]] = {}
    persistent_controls = 0

    for sel_id, sel in raw_sels.items():
        if not isinstance(sel, dict):
            fail("ERR_GRAMMAR_SCHEMA_INVALID", f"selections.{sel_id}", "Selection entry must be an object.", "Provide `{trigger, bind}`.")
            continue
        trig = str(sel.get("trigger") or "").strip()
        if trig not in VALID_TRIGGERS:
            fail(
                "ERR_GRAMMAR_SCHEMA_INVALID",
                f"selections.{sel_id}.trigger",
                f"Unknown selection trigger {trig!r}.",
                f"Use one of {sorted(VALID_TRIGGERS)}.",
            )
            continue

        if trig in ("cutoff_gate", "entity_filter"):
            persistent_controls += 1

        bind = sel.get("bind") if isinstance(sel.get("bind"), dict) else {}
        norm_bind: dict[str, Any] = {}
        if trig == "cutoff_gate":
            bfid = str(bind.get("figure") or primary_fid or "")
            if bfid not in figs:
                fail(
                    "ERR_GRAMMAR_BINDING_NOT_FOUND",
                    f"selections.{sel_id}.bind.figure",
                    f"Figure {bfid!r} not found in space.",
                    f"Choose one of {sorted(figs.keys())}.",
                )
                continue
            fc = figs[bfid]
            btid = str(bind.get("table") or fc.get("primary_table") or "")
            bfld = str(bind.get("field") or "").strip()
            bop = str(bind.get("op") or "gte").strip()
            if bop not in VALID_OPS:
                fail(
                    "ERR_GRAMMAR_SCHEMA_INVALID",
                    f"selections.{sel_id}.bind.op",
                    f"Unknown cutoff operator {bop!r}.",
                    f"Use one of {sorted(VALID_OPS)}.",
                )
            if is_internal_table(btid) or is_internal_col(bfld):
                fail(
                    "ERR_GRAMMAR_SCALE_MISMATCH",
                    f"selections.{sel_id}.bind",
                    f"Cutoff gate cannot bind to internal rendering table/column ({btid}.{bfld}).",
                    "Bind `cutoff_gate` to a continuous business column in a raw/matrix/annotation table.",
                )
            elif btid not in (fc.get("business_tables") or {}):
                fail(
                    "ERR_GRAMMAR_BINDING_NOT_FOUND",
                    f"selections.{sel_id}.bind.table",
                    f"Table {btid!r} not found in figure {bfid!r}.",
                    f"Available business tables: {sorted((fc.get('business_tables') or {}).keys())}.",
                )
            else:
                tinfo = fc["business_tables"][btid]
                if bfld in (tinfo.get("numeric_fields") or {}):
                    cmeta = tinfo["numeric_fields"][bfld]
                    real_min, real_max = cmeta["min"], cmeta["max"]
                    dom = sel.get("domain")
                    if isinstance(dom, list) and len(dom) == 2:
                        d0, d1 = parse_float(dom[0]), parse_float(dom[1])
                        if d0 is None or d1 is None or d0 >= d1:
                            fail(
                                "ERR_GRAMMAR_SCALE_MISMATCH",
                                f"selections.{sel_id}.domain",
                                f"Invalid cutoff domain {dom!r}.",
                                f"Use ascending numeric range within data bounds [{real_min}, {real_max}].",
                            )
                        elif bop in ("abs_gte", "abs_lte"):
                            abs_max = max(abs(real_min), abs(real_max))
                            if d0 > abs_max or d1 < 0:
                                fail(
                                    "ERR_GRAMMAR_SCALE_MISMATCH",
                                    f"selections.{sel_id}.domain",
                                    f"Cutoff domain {dom} lies outside observed |{bfld}| range [0, {abs_max}].",
                                    f"Set domain inside [0, {abs_max}].",
                                )
                        elif d1 < real_min or d0 > real_max:
                            fail(
                                "ERR_GRAMMAR_SCALE_MISMATCH",
                                f"selections.{sel_id}.domain",
                                f"Cutoff domain {dom} does not overlap observed {bfld} range [{real_min}, {real_max}].",
                                f"Set domain overlapping [{real_min}, {real_max}].",
                            )
                    else:
                        dom = [0.0, round(max(abs(real_min), abs(real_max)), 4)] if bop in ("abs_gte", "abs_lte") else [real_min, real_max]
                    init_val = parse_float(sel.get("init"))
                    if init_val is None:
                        if "init" in sel and sel["init"] is not None:
                            fail("ERR_GRAMMAR_SCALE_MISMATCH", f"selections.{sel_id}.init",
                                 "Invalid cutoff value.", "Use one finite number.")
                        init_val = round(abs(cmeta["median"]), 4) if bop in ("abs_gte", "abs_lte") else cmeta["median"]
                    scope = str(sel.get("scope") or "display_subset").strip()
                    if scope != "display_subset":
                        fail(
                            "ERR_GRAMMAR_PROJECTION_FORBIDDEN",
                            f"selections.{sel_id}.scope",
                            f"Interactive cutoff_gate scope must be 'display_subset', got {scope!r} (browser cannot claim upstream statistical re-estimation).",
                            "Set `scope: 'display_subset'`.",
                        )
                    norm_bind = {
                        "figure": bfid,
                        "table": btid,
                        "field": bfld,
                        "op": bop,
                        "data_min": real_min,
                        "data_max": real_max,
                        "axis_binding": (fc.get("axis_bindings") or {}).get(bfld),
                    }
                    norm_sels[sel_id] = {
                        "trigger": trig,
                        "label": str(sel.get("label") or f"{bfld} 阈值筛选"),
                        "bind": norm_bind,
                        "init": init_val,
                        "domain": dom,
                        "step": parse_float(sel.get("step")),
                        "scope": "display_subset",
                    }
                elif bfld in (tinfo.get("categorical_fields") or {}):
                    fail(
                        "ERR_GRAMMAR_SCALE_MISMATCH",
                        f"selections.{sel_id}.bind.field",
                        f"Field {bfld!r} in {bfid}.{btid} is categorical, not continuous numeric; cannot bind `cutoff_gate`.",
                        f"Choose a numeric column from {sorted((tinfo.get('numeric_fields') or {}).keys())}, or use `trigger: 'entity_filter'`.",
                    )
                else:
                    fail(
                        "ERR_GRAMMAR_BINDING_NOT_FOUND",
                        f"selections.{sel_id}.bind.field",
                        f"Field {bfld!r} does not exist in {bfid}.{btid}.",
                        f"Available numeric fields: {sorted((tinfo.get('numeric_fields') or {}).keys())}.",
                    )
        else:
            norm_sels[sel_id] = dict(sel)

    # Gate 4, 5, 6, 7: Validate mounted views
    raw_views = raw_spec.get("views")
    if raw_views is None:
        raw_views = raw_spec.get("mounts") or []
    if not isinstance(raw_views, list):
        fail("ERR_GRAMMAR_SCHEMA_INVALID", "views", "`views` must be a list of mount declarations.", "Provide a list of mount objects.")
        raw_views = []

    norm_views: list[dict[str, Any]] = []
    in_coord_default_cnt = 0
    context_rail_default_cnt = 0
    marginal_counts: dict[tuple[str, str], int] = {}

    # Aggregate space-level epistemic counts for Gate 6
    total_refuted = sum(fc.get("n_refuted_hypotheses", 0) for fc in figs.values())
    total_epistemic = sum(1 for fc in figs.values() if fc.get("has_epistemic_work"))

    for v_idx, v in enumerate(raw_views):
        loc = f"views[{v_idx}]"
        if not isinstance(v, dict):
            fail("ERR_GRAMMAR_SCHEMA_INVALID", loc, "Each view entry must be an object.", "Provide `{zone, mark, ...}`.")
            continue

        zone = str(v.get("zone") or "").strip().lower()
        mark = str(v.get("mark") or v.get("component") or "").strip()
        if zone not in VALID_ZONES:
            fail("ERR_GRAMMAR_SCHEMA_INVALID", f"{loc}.zone", f"Unknown layout zone {zone!r}.", f"Use one of {sorted(VALID_ZONES)}.")
            continue
        if mark not in MARK_REGISTRY:
            fail(
                "ERR_GRAMMAR_SCHEMA_INVALID",
                f"{loc}.mark",
                f"Unknown scientific primitive mark {mark!r}.",
                f"Use one of {sorted(MARK_REGISTRY.keys())}.",
            )
            continue

        mspec = MARK_REGISTRY[mark]
        if zone not in mspec["allowed_zones"]:
            fail(
                "ERR_GRAMMAR_SCHEMA_INVALID",
                f"{loc}.zone",
                f"Primitive {mark!r} cannot mount into zone {zone!r}; allowed zones: {sorted(mspec['allowed_zones'])}.",
                f"Change `zone` to one of {sorted(mspec['allowed_zones'])}.",
            )

        # Projection guard (Gate 5: never delete/hide marks!)
        proj = str(v.get("projection") or "dim_unmatched").strip().lower()
        if proj in FORBIDDEN_PROJECTIONS or proj not in VALID_PROJECTIONS:
            fail(
                "ERR_GRAMMAR_PROJECTION_FORBIDDEN",
                f"{loc}.projection",
                f"Forbidden or unknown projection {proj!r}; scientific figures prohibit mark deletion or coordinate mutation.",
                f"Use context-preserving projection from {sorted(VALID_PROJECTIONS)} (recommended: 'dim_unmatched').",
            )

        # Resolve target figure
        vfid = str(v.get("figure") or primary_fid or "")
        if vfid and vfid not in figs:
            fail(
                "ERR_GRAMMAR_BINDING_NOT_FOUND",
                f"{loc}.figure",
                f"Figure {vfid!r} not found in space.",
                f"Available figures: {sorted(figs.keys())}.",
            )
            continue
        fc = figs.get(vfid) if vfid else None

        # Capability precondition check (Gate 4)
        req_cap = mspec.get("requires_capability")
        if req_cap == "has_multi_figure":
            if not caps.get("has_multi_figure"):
                fail(
                    "ERR_GRAMMAR_CAPABILITY_MISSING",
                    loc,
                    f"{mark} requires a multi-figure space (>=2 figures), found {caps.get('n_figures', 0)}.",
                    "Mount `EntityMetroStrip` only on multi-figure project spaces.",
                )
        elif req_cap == "has_epistemic_work":
            if total_epistemic == 0:
                fail(
                    "ERR_GRAMMAR_CAPABILITY_MISSING",
                    loc,
                    f"{mark} requires hypotheses or evidence in `.gloss.work`, none found.",
                    "Add verified hypotheses/evidence first or omit `EpistemicBalanceTree`.",
                )
        elif req_cap and fc is not None:
            if not fc.get(req_cap):
                fail(
                    "ERR_GRAMMAR_CAPABILITY_MISSING",
                    loc,
                    f"Figure {vfid!r} lacks required capability `{req_cap}` for {mark}.",
                    f"Inspect `glt grammar inspect` and mount only primitives supported by figure {vfid!r}.",
                )

        # Selection reference check
        from_sel = v.get("from") or v.get("input")
        if mspec.get("requires_selection"):
            if not from_sel or str(from_sel) not in norm_sels:
                fail(
                    "ERR_GRAMMAR_BINDING_NOT_FOUND",
                    f"{loc}.from",
                    f"{mark} requires a valid `from` selection ID (got {from_sel!r}).",
                    f"Define a `cutoff_gate` in `selections` and reference its ID.",
                )

        # Field binding checks for GroupContrastCard / QuantileDistBar / MarginalSpark
        vtable = str(v.get("table") or (fc.get("primary_table") if fc else "") or "")
        vfields: list[str] = []
        if v.get("field"):
            vfields.append(str(v["field"]))
        if isinstance(v.get("fields"), list):
            vfields.extend(str(f) for f in v["fields"] if f)

        if vfields and fc is not None:
            if is_internal_table(vtable):
                fail(
                    "ERR_GRAMMAR_SCALE_MISMATCH",
                    f"{loc}.table",
                    f"Cannot bind {mark} to internal rendering table {vtable!r}.",
                    f"Use a business table from {sorted((fc.get('business_tables') or {}).keys())}.",
                )
            elif vtable not in (fc.get("business_tables") or {}):
                fail(
                    "ERR_GRAMMAR_BINDING_NOT_FOUND",
                    f"{loc}.table",
                    f"Table {vtable!r} not found in figure {vfid!r}.",
                    f"Available tables: {sorted((fc.get('business_tables') or {}).keys())}.",
                )
            else:
                tinfo = fc["business_tables"][vtable]
                for fld in vfields:
                    if is_internal_col(fld):
                        fail(
                            "ERR_GRAMMAR_SCALE_MISMATCH",
                            f"{loc}.fields",
                            f"Cannot bind {mark} to internal geometry column {fld!r}.",
                            "Bind to real biological/business columns only.",
                        )
                    elif fld not in (tinfo.get("numeric_fields") or {}) and fld not in (tinfo.get("categorical_fields") or {}):
                        fail(
                            "ERR_GRAMMAR_BINDING_NOT_FOUND",
                            f"{loc}.fields",
                            f"Field {fld!r} not found in {vfid}.{vtable}.",
                            f"Valid numeric: {sorted((tinfo.get('numeric_fields') or {}).keys())}; categorical: {sorted((tinfo.get('categorical_fields') or {}).keys())}.",
                        )
                    elif mspec.get("requires_numeric_binding") and fld not in (tinfo.get("numeric_fields") or {}):
                        fail(
                            "ERR_GRAMMAR_SCALE_MISMATCH",
                            f"{loc}.fields",
                            f"{mark} requires a continuous numeric field; {fld!r} is categorical.",
                            f"Pick a numeric field from {sorted((tinfo.get('numeric_fields') or {}).keys())}.",
                        )

        # Gate 6: Anti-cherry-picking check on EpistemicBalanceTree
        if mark == "EpistemicBalanceTree":
            inc_ref = v.get("include_refuted", True)
            filt_st = v.get("filter_status")
            hiding_refuted = (inc_ref is False) or (
                isinstance(filt_st, list) and "refutes" not in [str(x).lower() for x in filt_st]
            )
            if hiding_refuted and total_refuted > 0:
                fail(
                    "ERR_GRAMMAR_EPISTEMIC_IMBALANCE",
                    loc,
                    f"Refused to hide {total_refuted} falsified (`refutes`) hypothesis branch(es) in EpistemicBalanceTree.",
                    "Set `include_refuted: true` and do not strip `refutes` from `filter_status` (scientific epistemic hygiene).",
                )
            elif hiding_refuted:
                warn(
                    "ERR_GRAMMAR_EPISTEMIC_IMBALANCE",
                    loc,
                    "EpistemicBalanceTree should always keep `include_refuted: true` so negative branches remain visible.",
                    "Set `include_refuted: true`.",
                )

        # CustomSandbox explicit escape hatch check
        if mark == "CustomSandbox" and not v.get("escape_hatch"):
            fail(
                "ERR_GRAMMAR_SCHEMA_INVALID",
                loc,
                "`CustomSandbox` requires explicit `escape_hatch: true` and an `artifact_id`.",
                "Prefer standard scientific primitives first, or set `escape_hatch: true` with `artifact_id`.",
            )

        # Slot order normalization
        slot_order = str(v.get("slot_order") or mspec["default_slot_order"]).strip().lower()
        if slot_order not in VALID_SLOT_ORDERS:
            fail(
                "ERR_GRAMMAR_SCHEMA_INVALID",
                f"{loc}.slot_order",
                f"Unknown slot_order {slot_order!r}.",
                f"Use canonical scientific reading order: {sorted(VALID_SLOT_ORDERS)}.",
            )
            slot_order = mspec["default_slot_order"]

        when = str(v.get("when") or "always").strip().lower()
        is_default_visible = when in ("always", "", "default")

        # Budget accounting (Gate 7)
        if zone == "in_coord" and is_default_visible:
            in_coord_default_cnt += 1
        elif zone == "context_rail" and is_default_visible:
            context_rail_default_cnt += 1
        elif zone == "axis_marginal":
            ax = str(v.get("axis") or "x").strip().lower()
            if ax not in ("x", "y"):
                fail("ERR_GRAMMAR_SCHEMA_INVALID", f"{loc}.axis", f"Marginal axis must be 'x' or 'y', got {ax!r}.", "Set `axis` to 'x' or 'y'.")
            key = (vfid or "_all", ax)
            marginal_counts[key] = marginal_counts.get(key, 0) + 1

        norm_views.append(
            {
                "id": str(v.get("id") or f"v{v_idx + 1}_{mark.lower()}"),
                "zone": zone,
                "mark": mark,
                "figure": vfid or None,
                "table": vtable or None,
                "fields": vfields,
                "from": str(from_sel) if from_sel else None,
                "axis": str(v.get("axis") or "x").lower() if zone == "axis_marginal" else None,
                "slot_order": slot_order,
                "purpose": str(v.get("purpose") or mspec["default_purpose"]),
                "when": when,
                "projection": proj if proj in VALID_PROJECTIONS else "dim_unmatched",
                "title": v.get("title"),
                "include_refuted": True if mark == "EpistemicBalanceTree" else v.get("include_refuted"),
                "min_group_n": int(v.get("min_group_n") or mspec.get("min_group_n") or 3) if mark == "GroupContrastCard" else None,
                "artifact_id": v.get("artifact_id"),
                "escape_hatch": bool(v.get("escape_hatch")) if mark == "CustomSandbox" else None,
            }
        )

    # Gate 7: Enforce hard layout cognitive budgets
    if in_coord_default_cnt > BUDGET_LIMITS["max_in_coord_default"]:
        fail(
            "ERR_GRAMMAR_BUDGET_EXCEEDED",
            "views[zone=in_coord]",
            f"Too many always-on in-coordinate overlays ({in_coord_default_cnt} > {BUDGET_LIMITS['max_in_coord_default']}).",
            "Keep at most 2 always-on in_coord overlays, or set secondary layers to `when: 'has_selection'`.",
        )
    if context_rail_default_cnt > BUDGET_LIMITS["max_context_rail_default"]:
        fail(
            "ERR_GRAMMAR_BUDGET_EXCEEDED",
            "views[zone=context_rail]",
            f"Too many always-expanded Context-Rail cards ({context_rail_default_cnt} > {BUDGET_LIMITS['max_context_rail_default']}).",
            "Set secondary cards (e.g. GroupContrastCard) to `when: 'has_selection'` to keep the initial view clean.",
        )
    if persistent_controls > BUDGET_LIMITS["max_persistent_controls"]:
        fail(
            "ERR_GRAMMAR_BUDGET_EXCEEDED",
            "selections",
            f"Too many persistent filter/cutoff controls ({persistent_controls} > {BUDGET_LIMITS['max_persistent_controls']}).",
            "Limit persistent controls to <= 2 to prevent BI-dashboard clutter.",
        )
    for (mfid, maxis), mcnt in marginal_counts.items():
        if mcnt > BUDGET_LIMITS["max_marginal_per_axis"]:
            fail(
                "ERR_GRAMMAR_BUDGET_EXCEEDED",
                f"views[zone=axis_marginal,figure={mfid},axis={maxis}]",
                f"At most 1 axis-marginal track per figure axis (found {mcnt} on {mfid}.{maxis}).",
                "Keep only 1 marginal track per axis to protect Figure Sovereignty (>=65% stage area).",
            )

    # Canonical sort of context_rail views: truth -> contrast -> epistemic -> discourse
    norm_views.sort(key=lambda item: (0 if item["zone"] != "context_rail" else 1, SLOT_ORDER_RANK.get(item["slot_order"], 9)))

    raw_overview = surf.get("overview_flow") if isinstance(surf.get("overview_flow"), list) else []
    norm_overview: list[dict[str, Any]] = []
    for o_idx, ov in enumerate(raw_overview):
        if not isinstance(ov, dict):
            continue
        ofid = str(ov.get("figure_id") or "").strip()
        if ofid and figs and ofid not in figs:
            fail(
                "ERR_GRAMMAR_BINDING_NOT_FOUND",
                f"surface.overview_flow[{o_idx}].figure_id",
                f"Overview flow node references unknown figure '{ofid}'.",
                f"Use one of {sorted(figs.keys())}.",
            )
            continue
        norm_overview.append(
            {
                "figure_id": ofid or None,
                "stage_label": str(ov.get("stage_label") or f"阶段 {o_idx + 1}"),
                "title": str(ov.get("title") or ofid or f"图 {o_idx + 1}"),
                "summary": str(ov.get("summary") or ""),
            }
        )

    unchecked = any(d["error_code"] == "UNVERIFIED_NUMERIC_PROSE" for d in diagnostics)
    fail_diags = [d for d in diagnostics if d["severity"] == "FAIL"]
    warn_diags = [d for d in diagnostics if d["severity"] == "WARN"]
    ok = len(fail_diags) == 0
    gate_status = "FAIL" if fail_diags else ("WARN" if warn_diags else "PASS")

    normalized_spec = {
        "grammar": GRAMMAR_VERSION,
        "title": str(raw_spec.get("title") or ""),
        "auto_composed": bool(raw_spec.get("auto_composed", False)),
        "surface": {
            "type": surf_type if surf_type in VALID_SURFACES else "workbench",
            "layout": layout_expr,
            "layout_ast": layout_ast,
            "workspace_layout": ws_layout_expr,
            "workspace_layout_ast": ws_layout_ast,
            "legend": legend_text,
            "steps": norm_steps,
            "overview_flow": norm_overview,
        },
        "selections": norm_sels,
        "views": norm_views,
    }
    if guides and ok:
        normalized_spec["record_guides"] = {
            rid: {key: guide[key] for key in ("source", "title", "summary", "objects") if key in guide}
            for rid, guide in guides.items()
        }

    return {
        "ok": ok,
        "gate_status": gate_status,
        "error_code": fail_diags[0]["error_code"] if fail_diags else None,
        "summary": (
            f"Living grammar spec passed all 6 gates ({len(norm_views)} views, surface='{surf_type}')."
            if ok and not warn_diags else f"Grammar accepted with {len(warn_diags)} warning(s). See diagnostics." if ok
            else f"Living grammar spec failed {len(fail_diags)} gate check(s): {fail_diags[0]['message']}"
        ),
        "diagnostics": diagnostics,
        "budget_usage": {
            "in_coord_default": in_coord_default_cnt,
            "in_coord_limit": BUDGET_LIMITS["max_in_coord_default"],
            "context_rail_default": context_rail_default_cnt,
            "context_rail_limit": BUDGET_LIMITS["max_context_rail_default"],
            "persistent_controls": persistent_controls,
            "persistent_controls_limit": BUDGET_LIMITS["max_persistent_controls"],
        },
        "numeric_prose": {"status": "NOT_RUN", "unbound_numbers": unchecked},
        "normalized_spec": normalized_spec if ok else None,
        "retry_guidance": fail_diags[0].get("retry_guidance") if fail_diags else None,
    }


def _default_plate_layout(fig_ids: list[str]) -> str | None:
    """Build a balanced patchwork layout string for 2..6 figures without over-crowding."""
    if len(fig_ids) < 2:
        return None
    picked = fig_ids[:6]
    if len(picked) == 2:
        return f"{picked[0]} | {picked[1]}"
    if len(picked) == 3:
        return f"({picked[0]} | {picked[1]}) / {picked[2]}"
    if len(picked) == 4:
        return f"({picked[0]} | {picked[1]}) / ({picked[2]} | {picked[3]})"
    if len(picked) == 5:
        return f"({picked[0]} | {picked[1]} | {picked[2]}) / ({picked[3]} | {picked[4]})"
    return f"({picked[0]} | {picked[1]} | {picked[2]}) / ({picked[3]} | {picked[4]} | {picked[5]})"


def auto_compose_workspace_layout(caps: dict[str, Any]) -> str | None:
    """Emit a capability-driven composable Split+Tabs workspace layout expression (Rho-style, non-template)."""
    figs = caps.get("figures") or {}
    fig_ids = list(figs.keys())
    primary = caps.get("primary_figure_id") or (fig_ids[0] if fig_ids else None)
    if not primary:
        return None
    pfc = figs.get(primary) or {}
    right_tabs: list[str] = ["inspector"]
    if pfc.get("primary_table"):
        right_tabs.append(f"table:{primary}.{pfc['primary_table']}")
    else:
        right_tabs.append(f"table:{primary}")
    if any(fc.get("has_epistemic_work") for fc in figs.values()):
        right_tabs.append("epistemic")
    if len(fig_ids) >= 2:
        right_tabs.append("graph")
    right_tabs.append("comments")
    right_tabs.append(f"source:{primary}")
    right_group = "[" + ", ".join(right_tabs) + "]"

    if len(fig_ids) >= 2 and pfc.get("has_trees"):
        return f"figure:{primary}@0.64 | {right_group}@0.36"
    if len(fig_ids) == 2:
        return f"(figure:{fig_ids[0]} | figure:{fig_ids[1]})@0.70 / [inspector, table:{primary}, graph, epistemic]@0.30"
    if len(fig_ids) >= 3:
        return f"figure:{primary}@0.64 | {right_group}@0.36"
    return f"figure:{primary}@0.66 | {right_group}@0.34"


def auto_compose_living_spec(
    target_or_bundle: GlossBundle | str | Path,
    *,
    surface: str = "auto",
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Zero-LLM deterministic auto-composer: emits a budget-compliant `gloss-living/v1` AST from `.gloss` capabilities."""
    caps = detect_capabilities(target_or_bundle, work_dir=work_dir, include_entity_tokens=False)
    figs: dict[str, dict[str, Any]] = caps.get("figures") or {}
    fig_ids = list(figs.keys())
    primary_fid = caps.get("primary_figure_id")

    eff_surface = "workbench" if surface == "auto" else str(surface).strip().lower()
    if eff_surface not in VALID_SURFACES:
        eff_surface = "workbench"

    views: list[dict[str, Any]] = []
    in_coord_used = 0
    rail_default_used = 0

    # Primary figure structural capabilities -> in_coord overlays (budget <= 2)
    pfc = figs.get(primary_fid) if primary_fid else None
    if pfc:
        if pfc.get("has_trees") and in_coord_used < BUDGET_LIMITS["max_in_coord_default"]:
            views.append(
                {
                    "zone": "in_coord",
                    "figure": primary_fid,
                    "mark": "CladeHotspots",
                    "purpose": "stratify",
                    "projection": "dim_unmatched",
                }
            )
            in_coord_used += 1
        if pfc.get("has_matrix_2d") and in_coord_used < BUDGET_LIMITS["max_in_coord_default"]:
            views.append(
                {
                    "zone": "in_coord",
                    "figure": primary_fid,
                    "mark": "MatrixCrosshair",
                    "purpose": "navigate",
                    "projection": "highlight",
                }
            )
            in_coord_used += 1
        if pfc.get("has_omitted") and in_coord_used < BUDGET_LIMITS["max_in_coord_default"]:
            views.append(
                {
                    "zone": "in_coord",
                    "figure": primary_fid,
                    "mark": "OmittedGhosts",
                    "purpose": "audit",
                    "projection": "annotate",
                }
            )
            in_coord_used += 1

        # Context-Rail cards (respect <= 3 default expanded budget; put GroupContrastCard on has_selection)
        if pfc.get("has_funnel_or_omitted") and rail_default_used < BUDGET_LIMITS["max_context_rail_default"]:
            views.append(
                {
                    "zone": "context_rail",
                    "figure": primary_fid,
                    "slot_order": "contrast",
                    "mark": "FunnelStepBar",
                    "when": "always",
                    "purpose": "audit",
                }
            )
            rail_default_used += 1

        if pfc.get("has_matrix_2d"):
            views.append(
                {
                    "zone": "context_rail",
                    "figure": primary_fid,
                    "slot_order": "contrast",
                    "mark": "ParallelProfileCard",
                    "when": "has_selection",
                    "purpose": "contrast",
                }
            )
        if pfc.get("has_discrete_groups") and 3 <= int(pfc.get("discrete_group_count") or 0) <= 8:
            views.append(
                {
                    "zone": "drawer",
                    "figure": primary_fid,
                    "slot_order": "contrast",
                    "mark": "UnentangleGrid",
                    "when": "has_selection",
                    "purpose": "stratify",
                }
            )

        num_cands = pfc.get("numeric_candidates") or []
        if num_cands:
            top_tbl = num_cands[0]["table_id"]
            top_fields = [c["field"] for c in num_cands if c["table_id"] == top_tbl][:3]
            views.append(
                {
                    "zone": "context_rail",
                    "figure": primary_fid,
                    "table": top_tbl,
                    "fields": top_fields,
                    "slot_order": "contrast",
                    "mark": "GroupContrastCard",
                    "when": "has_selection",
                    "min_group_n": 3,
                    "purpose": "contrast",
                }
            )

    # Space-wide Epistemic Balance Tree (always includes refuted branches!)
    if any(fc.get("has_epistemic_work") for fc in figs.values()) and rail_default_used < BUDGET_LIMITS["max_context_rail_default"]:
        views.append(
            {
                "zone": "context_rail",
                "figure": primary_fid,
                "slot_order": "epistemic",
                "mark": "EpistemicBalanceTree",
                "when": "always",
                "include_refuted": True,
                "purpose": "provenance",
            }
        )
        rail_default_used += 1

    # Cross-figure Entity Metro Strip when >= 2 figures exist
    if caps.get("has_multi_figure") and rail_default_used < BUDGET_LIMITS["max_context_rail_default"]:
        views.append(
            {
                "zone": "context_rail",
                "slot_order": "discourse",
                "mark": "EntityMetroStrip",
                "when": "has_selection",
                "purpose": "navigate",
            }
        )

    overview_flow: list[dict[str, Any]] = []
    if len(fig_ids) >= 2:
        for idx_f, fid_o in enumerate(fig_ids[:6]):
            fc_o = figs.get(fid_o) or {}
            low_id = fid_o.lower()
            if any(k in low_id for k in ("qc", "pca", "umap", "batch", "funnel")):
                st_lbl = "质控与队列"
            elif fc_o.get("has_matrix_2d") or "heat" in low_id or "onco" in low_id or "pathway" in low_id:
                st_lbl = "分子与特征谱"
            elif fc_o.get("has_trees") or "tree" in low_id or "phylo" in low_id:
                st_lbl = "演化与聚类"
            elif any(k in low_id for k in ("km", "surv", "valid", "strat", "split", "_v2")):
                st_lbl = "分层验证"
            else:
                st_lbl = f"核心发现 {idx_f + 1}"
            overview_flow.append(
                {
                    "figure_id": fid_o,
                    "stage_label": st_lbl,
                    "title": fid_o,
                    "summary": f"引擎: {fc_o.get('engine') or 'figure'}",
                }
            )

    ws_layout = auto_compose_workspace_layout(caps)
    default_layout = ws_layout if eff_surface == "workspace" else _default_plate_layout(fig_ids)

    spec = {
        "grammar": GRAMMAR_VERSION,
        "title": f"{primary_fid or 'Gloss'} 智能交互视图",
        "auto_composed": True,
        "surface": {
            "type": eff_surface,
            "layout": default_layout,
            "workspace_layout": ws_layout,
            "legend": "",
            "steps": [],
            "overview_flow": overview_flow,
        },
        "selections": {},
        "views": views,
    }
    validated = validate_living_spec(target_or_bundle, spec, work_dir=work_dir)
    return {
        "ok": validated["ok"],
        "gate_status": validated["gate_status"],
        "spec": validated.get("normalized_spec") or spec,
        "capabilities": caps,
        "budget_usage": validated.get("budget_usage"),
        "diagnostics": validated.get("diagnostics") or [],
    }


def load_active_living_spec(
    bundle_or_path: GlossBundle | str | Path,
    *,
    project_dir: str | Path | None = None,
    work_dir: str | Path | None = None,
    surface_override: str | None = None,
) -> dict[str, Any]:
    """Resolve the active validated `gloss-living/v1` spec (explicit persisted artifact first, else auto-composed)."""
    from .artifacts import list_artifacts

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    pdir = Path(project_dir).resolve() if project_dir else b.stem_path().parent

    # 1. Look for explicit persisted `living_spec` artifact (project space first when multi-figure, else figure space)
    candidates: list[tuple[Path | GlossBundle, dict[str, Any]]] = []
    if pdir.is_dir() and (pdir / ".gloss-space" / "artifacts" / "manifest.json").is_file():
        pa = list_artifacts(pdir, kind=LIVING_SPEC_KIND, include_content=True)
        for art in reversed(pa.get("artifacts") or []):
            candidates.append((pdir, art))

    fa = list_artifacts(b, kind=LIVING_SPEC_KIND, include_content=True, work_dir=work_dir)
    for art in reversed(fa.get("artifacts") or []):
        candidates.append((b, art))

    rejected: list[str] = []
    for target, art in candidates:
        content = art.get("content")
        if not content:
            continue
        val = validate_living_spec(target, content, work_dir=work_dir if target is b else None)
        if val["ok"] and val.get("normalized_spec"):
            spec = dict(val["normalized_spec"])
            spec["artifact_id"] = art.get("artifact_id")
            spec["auto_composed"] = False
            if surface_override and surface_override in VALID_SURFACES:
                spec["surface"] = dict(spec.get("surface") or {}, type=surface_override)
            return {
                "source": "artifact",
                "artifact_id": art.get("artifact_id"),
                "spec": spec,
                "validation": {
                    "gate_status": "WARN" if rejected else val["gate_status"],
                    "rejected_specs": rejected,
                    "budget_usage": val["budget_usage"],
                },
            }

        rejected.append(val.get("error_code") or "ERR_GRAMMAR_SCHEMA_INVALID")

    # 2. Fallback: deterministic zero-LLM cold-start auto-composer
    compose_target: GlossBundle | Path = pdir if (pdir.is_dir() and len(list(pdir.glob("*.gloss"))) >= 2) else b
    composed = auto_compose_living_spec(
        compose_target,
        surface=surface_override or "auto",
        work_dir=work_dir if compose_target is b else None,
    )
    # Honor the explicitly exported primary figure ID inside workspace_layout when multi-figure project auto-composes
    if compose_target is not b and composed.get("spec") and isinstance(composed.get("capabilities"), dict):
        caps_copy = dict(composed["capabilities"])
        b_fid = b.stem_path().stem
        if b_fid in (caps_copy.get("figures") or {}):
            caps_copy["primary_figure_id"] = b_fid
            composed["spec"]["surface"]["workspace_layout"] = auto_compose_workspace_layout(caps_copy)
            if composed["spec"]["surface"].get("type") == "workspace":
                composed["spec"]["surface"]["layout"] = composed["spec"]["surface"]["workspace_layout"]
    return {
        "source": "auto_composed",
        "artifact_id": None,
        "spec": composed["spec"],
        "validation": {
            "gate_status": "WARN" if rejected else composed["gate_status"],
            "rejected_specs": rejected,
            "budget_usage": composed.get("budget_usage"),
        },
    }
