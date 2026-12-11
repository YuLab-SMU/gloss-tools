"""Cross-Figure Shared Entity Knowledge Graph & Crystal Lineage DAG (`.gloss-project.json`, Module 03)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from .bundle import (
    MICRO_CARDINALITY_THRESHOLD,
    MICRO_ENTITY_ROLES,
    GlossBundle,
    load_bundle,
)
from .workspace import read_workspace


def _discover_bundle_paths(project_dir: Path) -> list[Path]:
    found: list[Path] = []
    seen_stems: set[Path] = set()
    for p in sorted(project_dir.rglob("*.gloss")):
        if p.is_dir() and (p / "asset-map.json").is_file():
            found.append(p)
            seen_stems.add(p.resolve())
    for p in sorted(project_dir.rglob("*.gloss.zip")):
        if p.is_file():
            stem = p.parent / (p.name[: -len(".zip")])
            if stem.resolve() not in seen_stems:
                found.append(p)
    return found


def build_project_index(project_dir: str | Path, write_index: bool = True) -> dict[str, Any]:
    """Scan a research project directory, indexing shared entities (`domain_sha256`) and crystal lineage."""
    pdir = Path(project_dir).resolve()
    if not pdir.is_dir():
        raise NotADirectoryError(f"Project directory does not exist: {pdir}")

    bpaths = _discover_bundle_paths(pdir)
    figures: list[dict[str, Any]] = []
    entity_index: dict[str, dict[str, list[dict[str, Any]]]] = {}
    micro_unit_pools: list[dict[str, Any]] = []
    domain_groups: dict[str, list[dict[str, str]]] = {}
    lineage_edges: list[dict[str, Any]] = []

    for bp in bpaths:
        b = load_bundle(bp)
        am = b.asset_map
        ir = am.get("ir") or {}
        rel_p = bp.relative_to(pdir).as_posix()
        fig_id = bp.name[: -len(".gloss.zip")] if bp.name.endswith(".gloss.zip") else bp.stem

        # Collect views & workspace state
        vdir = b.default_view_dir()
        views_avail = sorted(p.stem for p in (vdir / "outputs").glob("*.svg")) if (vdir / "outputs").is_dir() else []
        ws = read_workspace(b)

        figures.append(
            {
                "figure_id": fig_id,
                "bundle_path": rel_p,
                "capture_id": b.capture_id,
                "parent_capture_id": b.parent_capture_id,
                "schema_version": b.schema_version,
                "engine": (am.get("page") or {}).get("engine"),
                "n_panels": (am.get("scene") or {}).get("n_panels", 0),
                "views": views_avail,
                "n_evidence": len(ws.get("evidence") or []),
                "n_hypotheses": len(ws.get("hypotheses") or []),
                "n_decisions": len(ws.get("decisions") or []),
            }
        )

        if b.parent_capture_id:
            lineage_edges.append(
                {
                    "from_capture_id": b.parent_capture_id,
                    "to_capture_id": b.capture_id,
                    "to_figure_id": fig_id,
                    "relation": "parent_capture_id",
                }
            )
        for dec in ws.get("decisions") or []:
            for sp_id in dec.get("spawned_capture_ids") or []:
                lineage_edges.append(
                    {
                        "from_capture_id": b.capture_id,
                        "from_figure_id": fig_id,
                        "to_capture_id": sp_id,
                        "decision_id": dec.get("decision_id"),
                        "relation": "spawned_verification",
                    }
                )

        # Pre-compute excluded/dropped entity sets for status tagging
        funnel_excl = set((ir.get("data_funnel") or {}).get("excluded_entities_sample") or [])
        dropped_rids_by_tid: dict[str, set[int]] = {}
        for lyr in ir.get("layers") or []:
            r_acc = lyr.get("row_accounting") or {}
            dr = [int(x) for x in (r_acc.get("dropped_raw_row_ids") or [])]
            if dr and lyr.get("raw_table"):
                dropped_rids_by_tid.setdefault(str(lyr["raw_table"]), set()).update(dr)

        for ent in am.get("entities") or []:
            role = str(ent.get("entity_role") or "entity")
            ename = str(ent.get("name") or role)
            d_sha = ent.get("domain_sha256")
            if d_sha:
                domain_groups.setdefault(str(d_sha), []).append(
                    {"figure_id": fig_id, "entity_role": role, "name": ename}
                )

            role_bucket = entity_index.setdefault(role, {})
            is_declared_micro = (
                str(ent.get("granularity") or "").lower() == "micro"
                or role.lower() in MICRO_ENTITY_ROLES
                or ename.lower() in MICRO_ENTITY_ROLES
            )
            for bind in ent.get("bindings") or []:
                tid = bind.get("table_id")
                axis = bind.get("axis", "row")
                col = bind.get("column")
                if not tid:
                    continue
                if axis == "row" and col:
                    col_data = b.load_columns(tid, [col])
                    if not col_data or col not in col_data:
                        continue
                    col_vals = [str(v or "").strip() for v in col_data[col]]
                    uniq_non_empty = {v for v in col_vals if v and v != "NA"}
                    if (
                        is_declared_micro
                        or str(col).lower() in MICRO_ENTITY_ROLES
                        or len(uniq_non_empty) > MICRO_CARDINALITY_THRESHOLD
                    ):
                        micro_unit_pools.append(
                            {
                                "figure_id": fig_id,
                                "bundle_path": rel_p,
                                "capture_id": b.capture_id,
                                "entity_role": role,
                                "name": ename,
                                "table_id": tid,
                                "column": col,
                                "n_rows": len(col_vals),
                                "n_unique": len(uniq_non_empty),
                                "domain_sha256": d_sha,
                                "sample_values": sorted(uniq_non_empty)[:10],
                            }
                        )
                        continue
                    loaded = b.load_table(tid)
                    if not loaded:
                        continue
                    cols, rows = loaded
                    preview_cols = [c for c in cols if c not in ("_row_id", col)][:4]
                    if len(rows) > 300:
                        # High-row table (e.g., 50k cells across 20 perturbations): aggregate per entity value
                        # so `.gloss-project.json` stays compact (<100 KB) instead of duplicating 50k row dicts!
                        agg_by_val: dict[str, dict[str, Any]] = {}
                        for r in rows:
                            val = (r.get(col) or "").strip()
                            if not val or val == "NA":
                                continue
                            rid = int(r["_row_id"]) if r.get("_row_id", "").isdigit() else None
                            is_dropped = rid is not None and rid in dropped_rids_by_tid.get(tid, set())
                            st = agg_by_val.get(val)
                            if st is None:
                                st = {
                                    "n_rows": 0,
                                    "n_dropped": 0,
                                    "sample_row_ids": [],
                                    "sample_metrics": {pc: r.get(pc) for pc in preview_cols if r.get(pc) not in (None, "")},
                                }
                                agg_by_val[val] = st
                            st["n_rows"] += 1
                            if is_dropped:
                                st["n_dropped"] += 1
                            if rid is not None and len(st["sample_row_ids"]) < 5:
                                st["sample_row_ids"].append(rid)
                        for val, st in agg_by_val.items():
                            role_bucket.setdefault(val, []).append(
                                {
                                    "figure_id": fig_id,
                                    "bundle_path": rel_p,
                                    "capture_id": b.capture_id,
                                    "table_id": tid,
                                    "axis": "row",
                                    "column": col,
                                    "n_rows": st["n_rows"],
                                    "n_dropped": st["n_dropped"],
                                    "sample_row_ids": st["sample_row_ids"],
                                    "status": "dropped_in_layer" if st["n_dropped"] == st["n_rows"] else "rendered",
                                    "metrics": st["sample_metrics"],
                                }
                            )
                    else:
                        for r in rows:
                            val = (r.get(col) or "").strip()
                            if not val or val == "NA":
                                continue
                            rid = int(r["_row_id"]) if r.get("_row_id", "").isdigit() else None
                            is_dropped = rid is not None and rid in dropped_rids_by_tid.get(tid, set())
                            role_bucket.setdefault(val, []).append(
                                {
                                    "figure_id": fig_id,
                                    "bundle_path": rel_p,
                                    "capture_id": b.capture_id,
                                    "table_id": tid,
                                    "axis": "row",
                                    "column": col,
                                    "row_id": rid,
                                    "status": "dropped_in_layer" if is_dropped else "rendered",
                                    "metrics": {pc: r.get(pc) for pc in preview_cols if r.get(pc) not in (None, "")},
                                }
                            )
                elif axis == "col":
                    loaded = b.load_table(tid)
                    mcols = b.matrix_colnames(tid)
                    # Summarize top/mean expression or first 3 row labels for quick cross-figure context
                    row_preview: dict[str, dict[str, str]] = {}
                    if loaded and "row_label" in loaded[0]:
                        for mr in loaded[1][:8]:
                            rl = (mr.get("row_label") or "").strip()
                            if rl:
                                row_preview[rl] = mr
                    for ci, cname in enumerate(mcols, start=1):
                        sample_feats = {rl: mr.get(cname) for rl, mr in row_preview.items() if mr.get(cname) not in (None, "")}
                        role_bucket.setdefault(cname, []).append(
                            {
                                "figure_id": fig_id,
                                "bundle_path": rel_p,
                                "capture_id": b.capture_id,
                                "table_id": tid,
                                "axis": "col",
                                "col_index": ci,
                                "status": "rendered",
                                "feature_preview": sample_feats,
                            }
                        )

            # Also record pre-plot funnel excluded entities so cross-figure lookup catches them!
            if funnel_excl and (ir.get("data_funnel") or {}).get("entity_role") in (None, role):
                for ex_v in funnel_excl:
                    role_bucket.setdefault(str(ex_v), []).append(
                        {
                            "figure_id": fig_id,
                            "bundle_path": rel_p,
                            "capture_id": b.capture_id,
                            "status": "excluded_pre_plot_funnel",
                            "filter_hint": (ir.get("data_funnel") or {}).get("filter_hint"),
                        }
                    )

    # Build v2.0 four-layer Semantic Graph & attach compact summary (backwards-compatible with v1.3.0 readers)
    from .semantic_graph import build_semantic_graph, export_compact_canvas_graph

    sem_graph = build_semantic_graph(pdir, write_cache=write_index, refresh=True)

    index_doc = {
        "format": "gloss-project-index",
        "schema_version": "2.0.0",
        "project_dir": str(pdir),
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_figures": len(figures),
        "figures": figures,
        "shared_domains": {k: v for k, v in domain_groups.items() if len(v) > 1},
        "lineage_edges": lineage_edges,
        "entity_index": entity_index,
        "micro_unit_pools": micro_unit_pools,
        "semantic_graph": export_compact_canvas_graph(sem_graph),
    }

    idx_path = pdir / ".gloss-project.json"
    if write_index:
        idx_path.write_text(json.dumps(index_doc, indent=2) + "\n", encoding="utf-8")

    return {"ok": True, "gate_status": "PASS", "index_path": str(idx_path), **index_doc}


def lookup_project_entities(
    project_dir: str | Path,
    entity_values: list[str],
    entity_role: str | None = None,
    include_work: bool = True,
    refresh: bool = False,
) -> dict[str, Any]:
    """Query cross-figure trajectories, feature values, drop statuses, and `.gloss.work` cognition for entities."""
    pdir = Path(project_dir).resolve()
    idx_path = pdir / ".gloss-project.json"
    if refresh or not idx_path.is_file():
        idx_doc = build_project_index(pdir, write_index=True)
    else:
        idx_doc = json.loads(idx_path.read_text(encoding="utf-8"))

    e_index: dict[str, dict[str, list[dict[str, Any]]]] = idx_doc.get("entity_index") or {}
    wanted = [str(v).strip() for v in entity_values if str(v).strip()]

    trajectories: dict[str, list[dict[str, Any]]] = {}
    touched_bundles: set[str] = set()

    roles_to_scan = [entity_role] if (entity_role and entity_role in e_index) else sorted(e_index.keys())
    for val in wanted:
        hits: list[dict[str, Any]] = []
        for r in roles_to_scan:
            for rec in e_index.get(r, {}).get(val, []):
                hits.append({"entity_role": r, **rec})
                if rec.get("bundle_path"):
                    touched_bundles.add(str(rec["bundle_path"]))
        trajectories[val] = hits

    work_annotations: dict[str, Any] = {}
    if include_work:
        wanted_set = set(wanted)
        for rel_bp in sorted(touched_bundles):
            full_bp = pdir / rel_bp
            if not full_bp.exists():
                continue
            ws = read_workspace(full_bp)
            if not ws.get("initialized"):
                continue
            rel_ev = [
                ev
                for ev in (ws.get("evidence") or [])
                if wanted_set.intersection(set(str(x) for x in ((ev.get("anchors") or {}).get("entity_ids") or [])))
            ]
            if rel_ev or ws.get("hypotheses") or ws.get("decisions"):
                work_annotations[rel_bp] = {
                    "anchored_evidence": rel_ev,
                    "hypotheses": ws.get("hypotheses") or [],
                    "decisions": ws.get("decisions") or [],
                }

    missing = [v for v, h in trajectories.items() if not h]
    return {
        "ok": True,
        "gate_status": "WARN" if missing else "PASS",
        "project_dir": str(pdir),
        "n_figures_indexed": idx_doc.get("n_figures", 0),
        "lineage_edges": idx_doc.get("lineage_edges") or [],
        "trajectories": trajectories,
        "missing_entities": missing,
        "work_annotations": work_annotations,
    }
