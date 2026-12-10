"""Progressive, bounded read-only query interface over `.gloss` crystals (dir / zip / tar / html)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .bundle import GlossBundle, load_bundle, parse_float, quantile_r7

MAX_QUERY_LIMIT = 200


def _match_where(row: dict[str, Any], where: dict[str, Any]) -> bool:
    for col, cond in where.items():
        raw_val = row.get(col)
        sval = "" if raw_val is None else str(raw_val)
        if isinstance(cond, dict):
            num_val = parse_float(raw_val)
            for op, target in cond.items():
                if op in ("gt", "gte", "lt", "lte"):
                    tnum = parse_float(target)
                    if num_val is None or tnum is None:
                        return False
                    if op == "gt" and not (num_val > tnum):
                        return False
                    if op == "gte" and not (num_val >= tnum):
                        return False
                    if op == "lt" and not (num_val < tnum):
                        return False
                    if op == "lte" and not (num_val <= tnum):
                        return False
                elif op == "eq":
                    if sval != str(target):
                        return False
                elif op == "ne":
                    if sval == str(target):
                        return False
                elif op == "in":
                    allowed = {str(x) for x in (target or [])}
                    if sval not in allowed:
                        return False
                elif op == "contains":
                    if str(target).lower() not in sval.lower():
                        return False
                else:
                    return False
        elif isinstance(cond, list):
            if sval not in {str(x) for x in cond}:
                return False
        else:
            if sval != str(cond):
                return False
    return True


def _query_files(b: GlossBundle, prefix: str | None = None, limit: int = 100) -> dict[str, Any]:
    eff_limit = max(1, min(int(limit), MAX_QUERY_LIMIT))
    files = b.list_files()
    if prefix:
        norm = prefix.lstrip("/")
        files = [f for f in files if f.startswith(norm)]
    out = [{"path": rel, "bytes": len(b.read_bytes(rel))} for rel in files[:eff_limit]]
    return {
        "ok": True,
        "gate_status": "PASS",
        "kind": "files",
        "capture_id": b.capture_id,
        "container_kind": b.container_kind,
        "total_files": len(files),
        "truncated": len(files) > eff_limit,
        "files": out,
    }


def _query_table(
    b: GlossBundle,
    *,
    table_id: str | None = None,
    columns: list[str] | None = None,
    where: dict[str, Any] | None = None,
    search: str | None = None,
    sort_by: str | None = None,
    descending: bool = False,
    offset: int = 0,
    limit: int = 25,
) -> dict[str, Any]:
    available_tables = sorted(
        {
            Path(rel).stem
            for rel in b.list_files()
            if rel.startswith("tables/") and (rel.endswith(".csv") or rel.endswith(".parquet"))
        }
    )
    if not table_id:
        summaries: list[dict[str, Any]] = []
        for tid in available_tables:
            loaded = b.load_table(tid)
            if loaded:
                cols, rows = loaded
                summaries.append(
                    {
                        "table_id": tid,
                        "n_rows": len(rows),
                        "n_columns": len(cols),
                        "columns": cols[:40],
                    }
                )
        return {
            "ok": True,
            "gate_status": "PASS",
            "kind": "table",
            "capture_id": b.capture_id,
            "tables": summaries,
        }

    loaded = b.load_table(table_id)
    if not loaded:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "TABLE_NOT_FOUND",
            "summary": f"Table '{table_id}' not found in bundle {b.path}.",
            "available_tables": available_tables,
            "retry_guidance": f"Choose one of {available_tables} or call query(kind='table') without table_id to list tables.",
        }

    all_cols, all_rows = loaded
    filtered = all_rows
    if where:
        filtered = [r for r in filtered if _match_where(r, where)]
    if search:
        q = str(search).strip().lower()
        if q:
            filtered = [r for r in filtered if any(q in str(v or "").lower() for v in r.values())]

    if sort_by:
        if sort_by not in all_cols:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_COLUMN",
                "summary": f"sort_by column '{sort_by}' not found in table '{table_id}'.",
                "available_columns": all_cols,
                "retry_guidance": "Pick a valid column from available_columns.",
            }

        def _sort_key(row: dict[str, str]) -> tuple[int, float, str]:
            nv = parse_float(row.get(sort_by))
            if nv is not None:
                return (0, nv, "")
            return (1, 0.0, str(row.get(sort_by) or ""))

        filtered = sorted(filtered, key=_sort_key, reverse=descending)

    eff_offset = max(0, int(offset))
    eff_limit = max(1, min(int(limit), MAX_QUERY_LIMIT))
    page_rows = filtered[eff_offset : eff_offset + eff_limit]

    sel_cols = [c for c in columns if c in all_cols] if columns else all_cols
    projected = [{c: r.get(c, "") for c in sel_cols} for r in page_rows]

    # Compact numeric summary on selected columns (capped to 8 numeric columns)
    numeric_summary: dict[str, dict[str, float | int]] = {}
    for col in sel_cols:
        if col == "_row_id" or len(numeric_summary) >= 8:
            continue
        nums = [v for v in (parse_float(r.get(col)) for r in filtered) if v is not None]
        if nums and len(nums) >= max(1, int(0.5 * len(filtered))):
            snums = sorted(nums)
            numeric_summary[col] = {
                "n": len(snums),
                "min": round(snums[0], 6),
                "median": round(quantile_r7(snums, 0.5), 6),
                "max": round(snums[-1], 6),
            }

    return {
        "ok": True,
        "gate_status": "PASS",
        "kind": "table",
        "capture_id": b.capture_id,
        "table_id": table_id,
        "columns": sel_cols,
        "all_columns": all_cols,
        "total_rows": len(all_rows),
        "matched_rows": len(filtered),
        "offset": eff_offset,
        "limit": eff_limit,
        "truncated": (eff_offset + eff_limit) < len(filtered),
        "numeric_summary": numeric_summary,
        "rows": projected,
    }


def _query_source(
    b: GlossBundle,
    *,
    path: str | None = None,
    start_line: int = 1,
    limit: int = 160,
) -> dict[str, Any]:
    source_files = [rel for rel in b.list_files() if rel.startswith("sources/")]
    if not path:
        return {
            "ok": True,
            "gate_status": "PASS",
            "kind": "source",
            "capture_id": b.capture_id,
            "files": [{"path": rel, "bytes": len(b.read_bytes(rel))} for rel in source_files],
        }

    rel = path.lstrip("/")
    if not b.exists(rel):
        # Allow short name lookup inside sources/code/
        alt = f"sources/code/{rel}"
        if b.exists(alt):
            rel = alt
        else:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "SOURCE_FILE_NOT_FOUND",
                "summary": f"Source file '{path}' not found in bundle {b.path}.",
                "available_sources": source_files,
                "retry_guidance": f"Choose one of {source_files}.",
            }

    lines = b.read_text(rel).splitlines()
    s_idx = max(1, int(start_line))
    eff_limit = max(1, min(int(limit), MAX_QUERY_LIMIT))
    sliced = lines[s_idx - 1 : s_idx - 1 + eff_limit]
    return {
        "ok": True,
        "gate_status": "PASS",
        "kind": "source",
        "capture_id": b.capture_id,
        "path": rel,
        "total_lines": len(lines),
        "start_line": s_idx,
        "end_line": s_idx + len(sliced) - 1 if sliced else s_idx,
        "truncated": (s_idx - 1 + eff_limit) < len(lines),
        "content": "\n".join(f"{s_idx + i}: {ln}" for i, ln in enumerate(sliced)),
    }


def _query_scene(
    b: GlossBundle,
    *,
    section: str = "summary",
    role: str | None = None,
    panel_id: str | None = None,
    search: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    am = b.asset_map
    ir = am.get("ir") or {}
    scene = am.get("scene") or {}
    eff_limit = max(1, min(int(limit), MAX_QUERY_LIMIT))
    q = str(search or "").strip().lower()

    if section == "summary":
        roles: dict[str, int] = {}
        for lf in b.leaves:
            r = str(lf.get("semantic_role") or "unknown")
            roles[r] = roles.get(r, 0) + 1
        return {
            "ok": True,
            "gate_status": "PASS",
            "kind": "scene",
            "section": "summary",
            "capture_id": b.capture_id,
            "n_elements": len(b.elements),
            "n_texts": len(b.texts),
            "n_leaves": len(b.leaves),
            "leaf_roles": roles,
            "n_panels": len(ir.get("panels") or []),
            "n_scales": len(ir.get("scales") or []),
            "n_guides": len(ir.get("guides") or []),
            "n_trees": len(ir.get("trees") or []),
            "role_contracts": scene.get("role_contracts") or {},
        }

    if section == "texts":
        items = list(b.texts)
        if role:
            items = [t for t in items if str(t.get("semantic_role") or "") == role]
        if q:
            items = [t for t in items if q in str(t.get("block_text") or t.get("text") or "").lower()]
        return {
            "ok": True,
            "gate_status": "PASS",
            "kind": "scene",
            "section": "texts",
            "total": len(items),
            "truncated": len(items) > eff_limit,
            "items": items[:eff_limit],
        }

    if section == "elements":
        leaf_roles = {str(lf.get("leaf_id") or ""): str(lf.get("semantic_role") or "") for lf in b.leaves}
        items = []
        for el in b.elements:
            erole = str(el.get("semantic_role") or leaf_roles.get(str(el.get("leaf_id") or ""), ""))
            if role and erole != role:
                continue
            if panel_id and str(el.get("panel_id") or "") != panel_id:
                continue
            if q and q not in json_compact(el).lower():
                continue
            items.append({**el, "semantic_role": erole})
        return {
            "ok": True,
            "gate_status": "PASS",
            "kind": "scene",
            "section": "elements",
            "total": len(items),
            "truncated": len(items) > eff_limit,
            "items": items[:eff_limit],
        }

    section_map = {
        "panels": ir.get("panels") or [],
        "scales": ir.get("scales") or [],
        "guides": ir.get("guides") or [],
        "trees": ir.get("trees") or [],
        "contracts": scene.get("role_contracts") or {},
    }
    if section not in section_map:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_SCENE_SECTION",
            "summary": f"Unknown scene section {section!r}.",
            "retry_guidance": "Choose section from: summary, texts, elements, panels, scales, guides, trees, contracts.",
        }

    data = section_map[section]
    if isinstance(data, list):
        return {
            "ok": True,
            "gate_status": "PASS",
            "kind": "scene",
            "section": section,
            "total": len(data),
            "truncated": len(data) > eff_limit,
            "items": data[:eff_limit],
        }
    return {
        "ok": True,
        "gate_status": "PASS",
        "kind": "scene",
        "section": section,
        "data": data,
    }


def json_compact(obj: Any) -> str:
    import json

    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def query_bundle(
    bundle_or_path: GlossBundle | str | Path,
    *,
    kind: str = "table",
    table_id: str | None = None,
    columns: list[str] | None = None,
    where: dict[str, Any] | None = None,
    search: str | None = None,
    sort_by: str | None = None,
    descending: bool = False,
    offset: int = 0,
    limit: int = 25,
    path: str | None = None,
    start_line: int = 1,
    section: str = "summary",
    role: str | None = None,
    panel_id: str | None = None,
    prefix: str | None = None,
) -> dict[str, Any]:
    """Progressive read-only query over `.gloss` tables, embedded sources, semantic scene, or internal files."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    k = str(kind or "table").strip().lower()
    if k == "files":
        return _query_files(b, prefix=prefix, limit=limit)
    if k == "table":
        return _query_table(
            b,
            table_id=table_id,
            columns=columns,
            where=where,
            search=search,
            sort_by=sort_by,
            descending=descending,
            offset=offset,
            limit=limit,
        )
    if k == "source":
        return _query_source(b, path=path, start_line=start_line, limit=limit)
    if k == "scene":
        return _query_scene(b, section=section, role=role, panel_id=panel_id, search=search, limit=limit)

    return {
        "ok": False,
        "gate_status": "FAIL",
        "error_code": "INVALID_QUERY_KIND",
        "summary": f"Unknown query kind {kind!r}.",
        "retry_guidance": "Use kind in {'table', 'source', 'scene', 'files'}.",
    }
