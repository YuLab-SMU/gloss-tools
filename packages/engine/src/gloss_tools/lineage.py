"""Lineage diff engine across parent and child .gloss crystals (Module 01 Gate D)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .bundle import GlossBundle, load_bundle


def _collect_entity_values(b: GlossBundle) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for ent in b.asset_map.get("entities") or []:
        key = f"{ent.get('entity_role', 'entity')}::{ent.get('name', '')}"
        vals: set[str] = set()
        for bind in ent.get("bindings") or []:
            tid = bind.get("table_id")
            axis = bind.get("axis", "row")
            col = bind.get("column")
            if not tid:
                continue
            if axis == "row" and col:
                loaded = b.load_table(tid)
                if loaded:
                    _, rows = loaded
                    for r in rows:
                        v = (r.get(col) or "").strip()
                        if v and v != "NA":
                            vals.add(v)
            elif axis == "col":
                vals.update(b.matrix_colnames(tid))
        if not vals and ent.get("sample_values"):
            vals.update(str(v) for v in ent["sample_values"])
        out[key] = vals
    return out


def diff_lineage(
    parent_bundle: GlossBundle | str | Path,
    child_bundle: GlossBundle | str | Path,
) -> dict[str, Any]:
    """Audit structural, sample-entity, filter, and statistical parameter changes between two captures."""
    p = parent_bundle if isinstance(parent_bundle, GlossBundle) else load_bundle(parent_bundle)
    c = child_bundle if isinstance(child_bundle, GlossBundle) else load_bundle(child_bundle)

    linked = c.parent_capture_id == p.capture_id

    p_ents = _collect_entity_values(p)
    c_ents = _collect_entity_values(c)

    entity_diffs: list[dict[str, Any]] = []
    undisclosed_removals = False
    c_funnel = (c.asset_map.get("ir") or {}).get("data_funnel")

    for ekey in sorted(set(p_ents.keys()) | set(c_ents.keys())):
        p_set = p_ents.get(ekey, set())
        c_set = c_ents.get(ekey, set())
        added = sorted(c_set - p_set)
        removed = sorted(p_set - c_set)
        if removed and not c_funnel:
            undisclosed_removals = True
        entity_diffs.append(
            {
                "entity_key": ekey,
                "parent_n": len(p_set),
                "child_n": len(c_set),
                "retained_n": len(p_set & c_set),
                "added_n": len(added),
                "removed_n": len(removed),
                "added_sample": added[:20],
                "removed_sample": removed[:20],
            }
        )

    p_layers = {
        str(l.get("semantic_key") or f"L{l.get('layer_id')}"): l
        for l in ((p.asset_map.get("ir") or {}).get("layers") or [])
    }
    c_layers = {
        str(l.get("semantic_key") or f"L{l.get('layer_id')}"): l
        for l in ((c.asset_map.get("ir") or {}).get("layers") or [])
    }

    added_layers = sorted(set(c_layers.keys()) - set(p_layers.keys()))
    removed_layers = sorted(set(p_layers.keys()) - set(c_layers.keys()))
    param_changes: list[dict[str, Any]] = []
    for sk in sorted(set(p_layers.keys()) & set(c_layers.keys())):
        pl, cl = p_layers[sk], c_layers[sk]
        if (pl.get("params") or {}) != (cl.get("params") or {}):
            param_changes.append(
                {
                    "semantic_key": sk,
                    "parent_params": pl.get("params") or {},
                    "child_params": cl.get("params") or {},
                }
            )

    findings: list[dict[str, Any]] = []
    if c.parent_capture_id and not linked:
        findings.append(
            {
                "code": "PARENT_ID_MISMATCH",
                "severity": "WARN",
                "message": f"Child records parent_capture_id={c.parent_capture_id}, which differs from supplied parent {p.capture_id}.",
            }
        )
    if undisclosed_removals:
        findings.append(
            {
                "code": "UNDISCLOSED_ENTITY_REMOVAL",
                "severity": "WARN",
                "message": "Entities present in parent capture were removed in child capture without an explicit data_funnel disclosure.",
            }
        )

    gate_status = "WARN" if findings else "PASS"
    return {
        "ok": True,
        "gate_status": gate_status,
        "parent_capture_id": p.capture_id,
        "child_capture_id": c.capture_id,
        "explicit_parent_link": linked,
        "entity_diffs": entity_diffs,
        "layer_diffs": {
            "added_semantic_keys": added_layers,
            "removed_semantic_keys": removed_layers,
            "param_changes": param_changes,
        },
        "parent_funnel": (p.asset_map.get("ir") or {}).get("data_funnel"),
        "child_funnel": c_funnel,
        "findings": findings,
    }
