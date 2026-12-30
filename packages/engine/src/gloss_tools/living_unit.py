"""Self-Contained Living Research Unit (`.gloss.html`), Single-Figure Isolation & Share Modes (T04 / Module 05)."""

from __future__ import annotations

import base64
import csv
from datetime import datetime, timezone
import gzip
import io
import json
import os
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET

from .artifacts import export_artifacts_bundle
from .audit import audit_bundle, verify_manifest_integrity
from .bundle import (
    ATTR_RE,
    CRYSTAL_SCRIPT_RE,
    LAZY_CHUNK_SCRIPT_RE,
    GlossBundle,
    load_bundle,
    parse_float,
    sha256_bytes,
)
from .living_grammar import CITATION_RE, detect_figure_capabilities, load_active_living_spec
from .perceptual_gate import audit_perceptual
from .project_graph import build_project_index, lookup_project_entities
from .receipts import aggregate_checks, evaluate_views_check, make_check
from .semantic_graph import build_semantic_graph, export_compact_canvas_graph
from .workspace import read_workspace

TEXT_EXTENSIONS = {".json", ".svg", ".csv", ".md", ".txt", ".r", ".rmd", ".qmd", ".py", ".yaml", ".yml"}
VALID_SHARE_MODES = ("archive", "review", "public")

SLIM_SKIP_FILES = {"assets/preview.png", "assets/original.png", "assets/original.svg"}
LAZY_CHUNK_BYTE_THRESHOLD = 350_000
AUTO_COMPRESS_THRESHOLD_BYTES = 4_200_000


VALID_TEMPLATE_PROFILES = ("lite", "lite-accel", "multi", "full")


def load_canvas_template(profile: str = "full") -> str:
    """Locate a built pure-static Canvas HTML template (`lite` | `lite-accel` | `multi` | `full`)."""
    prof = profile if profile in VALID_TEMPLATE_PROFILES else "full"
    pkg_dir = Path(__file__).resolve().parent
    repo_canvas = pkg_dir.parents[2] / "canvas"
    candidates = [
        pkg_dir / "_assets" / "templates" / f"canvas-{prof}.html",
        repo_canvas / "dist" / "templates" / f"canvas-{prof}.html",
        pkg_dir / "_assets" / "canvas.html",
        repo_canvas / "index.html",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand.read_text(encoding="utf-8")
    raise FileNotFoundError(f"Could not locate canvas template for profile '{prof}'.")


def select_canvas_template_profile(
    envelope: dict[str, Any],
    *,
    share_mode: str = "archive",
    include_project_crystals: bool = True,
    surface: str | None = None,
    full_grid: bool = False,
) -> str:
    """Choose the leanest capability-matched single-file template without sacrificing required figure features."""
    if full_grid:
        return "full"
    pcs = envelope.get("project_crystals") or {}
    n_figs = len(pcs) if pcs else 1
    caps = envelope.get("capabilities") or {}
    lg_surf = (((envelope.get("living_grammar") or {}).get("spec") or {}).get("surface") or {}).get("type")
    eff_surf = surface or lg_surf

    # Detect large tables (>5,000 rows) only when exporting a full archive
    if share_mode == "archive":
        bf = envelope.get("bundle_files") or {}
        for rel, entry in bf.items():
            if rel.startswith("tables/") and rel.endswith(".csv") and isinstance(entry, dict):
                if entry.get("lazy_chunk") and int(entry.get("bytes") or 0) > 600_000:
                    return "full"

    if envelope.get("answers") or n_figs > 1 or (include_project_crystals and envelope.get("semantic_graph") is not None):
        return "multi"
    if eff_surf and eff_surf not in ("workbench",):
        return "multi"

    # Single figure: decide between ultra-lite and lite-accel (dense scatter / trees / 2D matrix / grouped facets)
    workspace = envelope.get("workspace") or {}
    needs_accel = bool(
        workspace.get("hypotheses")
        or workspace.get("evidence")
        or caps.get("has_trees")
        or caps.get("has_matrix_2d")
        or caps.get("has_rasters_meta")
        or caps.get("has_discrete_groups")
        or caps.get("has_member_sets")
    )
    if not needs_accel:
        el_entry = (envelope.get("bundle_files") or {}).get("scene/elements.json")
        if isinstance(el_entry, dict):
            if el_entry.get("lazy_chunk") or len(str(el_entry.get("text") or "")) > 240_000:
                needs_accel = True
    return "lite-accel" if needs_accel else "lite"


def _serialize_raw_entry(
    rel: str,
    raw: bytes,
    *,
    figure_id: str = "",
    lazy_chunks_out: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    suf = Path(rel).suffix.lower()
    is_large_data = (
        lazy_chunks_out is not None
        and len(raw) >= LAZY_CHUNK_BYTE_THRESHOLD
        and (rel.startswith("tables/") or rel.startswith("scene/polygons/") or rel == "scene/elements.json")
    )
    if is_large_data:
        gz_b64 = base64.b64encode(gzip.compress(raw, compresslevel=6)).decode("ascii")
        lazy_chunks_out.append({"crystal": figure_id, "rel": rel, "bytes": len(raw), "gz_b64": gz_b64})
        stub: dict[str, Any] = {"lazy_chunk": True, "bytes": len(raw)}
        if suf == ".csv":
            preview_lines = raw.decode("utf-8", errors="replace").splitlines()[:201]
            stub["preview_text"] = "\n".join(preview_lines) + "\n"
            stub["preview_rows"] = max(0, len(preview_lines) - 1)
        return stub
    if suf in TEXT_EXTENSIONS:
        try:
            return {"text": raw.decode("utf-8")}
        except UnicodeDecodeError:
            pass
    return {"base64": base64.b64encode(raw).decode("ascii")}


def _serialize_bundle_files(
    b: GlossBundle,
    *,
    slim: bool = False,
    figure_id: str = "",
    lazy_chunks_out: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    bundle_files: dict[str, dict[str, Any]] = {}
    for rel in b.list_files():
        if slim and rel in SLIM_SKIP_FILES:
            continue
        raw = b.read_bytes(rel)
        bundle_files[rel] = _serialize_raw_entry(rel, raw, figure_id=figure_id, lazy_chunks_out=lazy_chunks_out)
    return bundle_files


def _default_review_columns_for_table(b: GlossBundle, tid: str) -> list[str]:
    """Allowlist ONLY plot-mapped aesthetic columns, declared entity columns, and internal join keys."""
    avail = b.table_columns(tid)
    if not avail:
        return []
    allowed: set[str] = {"_row_id", "_raw_row_id", "_group_key", "PANEL", "group", "x", "y", "xmin", "xmax", "ymin", "ymax", "colour", "fill", "shape", "size", "alpha", "label"}
    am = b.asset_map
    ir = am.get("ir") or {}
    for lyr in ir.get("layers") or []:
        if lyr.get("raw_table") == tid or lyr.get("built_table") == tid:
            for col_v in (lyr.get("aes") or {}).values():
                if isinstance(col_v, str) and col_v.strip():
                    allowed.add(col_v.strip())
    for ent in am.get("entities") or []:
        for bind in ent.get("bindings") or []:
            if bind.get("table_id") == tid and bind.get("column"):
                allowed.add(str(bind["column"]))
    return [c for c in avail if c in allowed]


def _project_csv_bytes(raw_bytes: bytes, keep_cols: list[str]) -> tuple[bytes, list[str]]:
    text = raw_bytes.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    orig_cols = list(reader.fieldnames or [])
    final_cols = [c for c in orig_cols if c in set(keep_cols)]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=final_cols, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in reader:
        writer.writerow({c: row.get(c, "") for c in final_cols})
    return buf.getvalue().encode("utf-8"), final_cols


def _sanitize_asset_map_for_derived(am: dict[str, Any], *, mode: str) -> dict[str, Any]:
    """Deep-copy and strip source paths/private metadata from asset-map.json for derived review/public packs."""
    doc = json.loads(json.dumps(am))
    doc.pop("sources", None)
    if isinstance(doc.get("page"), dict):
        doc["page"].pop("source_file", None)
        doc["page"].pop("working_dir", None)
    if mode == "public":
        # Public mode strips raw entity sample values and data table paths
        doc["entities"] = []
        doc["tables"] = []
        doc["lineage"] = [
            {
                k: v
                for k, v in lin.items()
                if k in ("leaf_id", "panel_id", "layer_id", "semantic_role", "edit_policy", "layout_slot")
            }
            for lin in (doc.get("lineage") or [])
        ]
        if isinstance(doc.get("ir"), dict):
            doc["ir"].pop("data_funnel", None)
            doc["ir"].pop("entity_bridges", None)
            for lyr in doc["ir"].get("layers") or []:
                lyr.pop("raw_table", None)
                lyr.pop("built_table", None)
                if isinstance(lyr.get("row_accounting"), dict):
                    lyr["row_accounting"].pop("dropped_raw_row_ids", None)
                    lyr["row_accounting"].pop("clipped_raw_row_ids", None)
    return doc


def _extract_visible_labels(b: GlossBundle, limit: int = 30) -> list[str]:
    """Extract sample visible SVG/scene text labels for human PII/label review in share preview."""
    labels: list[str] = []
    seen: set[str] = set()
    for tx in b.texts:
        val = str(tx.get("block_text") or tx.get("text") or "").strip()
        if val and val not in seen:
            seen.add(val)
            labels.append(val)
            if len(labels) >= limit:
                return labels
    if b.exists("scene/scene.svg"):
        try:
            root = ET.fromstring(b.read_text("scene/scene.svg"))
            for el in root.iter():
                if el.tag.endswith("text"):
                    val = "".join(el.itertext()).strip()
                    if val and val not in seen:
                        seen.add(val)
                        labels.append(val)
                        if len(labels) >= limit:
                            return labels
        except Exception:
            pass
    return labels


def _collect_views(b: GlossBundle, view_dir: str | Path | None = None) -> dict[str, Any]:
    vdir = Path(view_dir).resolve() if view_dir else b.default_view_dir()
    views_payload: dict[str, Any] = {}
    if (vdir / "outputs").is_dir():
        for svg_p in sorted((vdir / "outputs").glob("*.svg")):
            vid = svg_p.stem
            rec_p = vdir / "receipts" / f"{vid}.receipt.json"
            spec_p = vdir / "specs" / f"{vid}.json"
            views_payload[vid] = {
                "view_id": vid,
                "svg": svg_p.read_text(encoding="utf-8"),
                "receipt": json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.is_file() else None,
                "spec": json.loads(spec_p.read_text(encoding="utf-8")) if spec_p.is_file() else None,
            }
    return views_payload


def _build_deduplicated_drop_xray(b: GlossBundle, *, allowed_preview_cols: set[str] | None = None) -> dict[str, Any]:
    """Deduplicate silent row drops across layers (e.g. GeomPoint + GeomText sharing `raw`) and extract ghost coordinates."""
    am = b.asset_map
    ir = am.get("ir") or {}
    funnel = ir.get("data_funnel")
    panels = ir.get("panels") or []
    p1 = panels[0] if panels else {}

    by_table_row: dict[tuple[str, int], dict[str, Any]] = {}
    for lyr in ir.get("layers") or []:
        r_acc = lyr.get("row_accounting") or {}
        rtid = str(lyr.get("raw_table") or "")
        drids = [int(x) for x in (r_acc.get("dropped_raw_row_ids") or [])]
        if not rtid or not drids:
            continue
        loaded = b.load_table(rtid)
        rows_by_id = (
            {int(r["_row_id"]): r for r in loaded[1] if r.get("_row_id", "").isdigit()}
            if loaded
            else {}
        )
        aes = lyr.get("aes") or {}
        x_col = aes.get("x")
        y_col = aes.get("y")
        reason = "oob" if int(r_acc.get("n_dropped_oob") or 0) > 0 else "na"

        for rid in drids:
            key = (rtid, rid)
            ent_map = b.resolve_entities_for_rows({rtid: {rid}})
            ent_label = next((v["values"][0] for v in ent_map.values() if v.get("values")), f"Row #{rid}")
            rdict = rows_by_id.get(rid, {})
            xv = parse_float(rdict.get(x_col)) if x_col else None
            yv = parse_float(rdict.get(y_col)) if y_col else None
            row_prev = {
                k: v
                for k, v in list(rdict.items())[:8]
                if k != "_row_id"
                and v not in ("", None)
                and (allowed_preview_cols is None or k in allowed_preview_cols)
            }

            existing = by_table_row.get(key)
            if existing is None:
                by_table_row[key] = {
                    "table_id": rtid,
                    "raw_row_id": rid,
                    "entity": ent_label,
                    "reason": reason,
                    "layers": [lyr.get("layer_id")],
                    "geoms": [lyr.get("geom")],
                    "x_col": x_col,
                    "y_col": y_col,
                    "x_val": xv,
                    "y_val": yv,
                    "panel_id": p1.get("panel_id", "P1"),
                    "row_preview": row_prev,
                }
            else:
                if lyr.get("layer_id") not in existing["layers"]:
                    existing["layers"].append(lyr.get("layer_id"))
                if lyr.get("geom") not in existing["geoms"]:
                    existing["geoms"].append(lyr.get("geom"))
                if existing["x_val"] is None and xv is not None:
                    existing["x_val"] = xv
                    existing["x_col"] = x_col
                if existing["y_val"] is None and yv is not None:
                    existing["y_val"] = yv
                    existing["y_col"] = y_col

    unique_drops = list(by_table_row.values())
    return {
        "n_upstream": funnel.get("n_upstream") if funnel else None,
        "n_plot_input": funnel.get("n_plot_input") if funnel else None,
        "n_upstream_excluded": int(funnel.get("n_upstream_excluded") or 0) if funnel else 0,
        "excluded_entities_sample": (funnel.get("excluded_entities_sample") or [])[:20] if funnel else [],
        "filter_hint": funnel.get("filter_hint") if funnel else None,
        "n_unique_layer_drops": len(unique_drops),
        "dropped_records": unique_drops,
    }


def _build_review_bundle_files(
    b: GlossBundle,
    *,
    figure_id: str,
    allowed_tables: list[str] | None = None,
    allowed_columns: dict[str, list[str]] | list[str] | None = None,
    lazy_chunks_out: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, dict[str, Any]], dict[str, list[str]], list[str]]:
    """Allowlist-from-empty file serializer for external `review` packages (§3.3 / T04)."""
    out: dict[str, dict[str, Any]] = {}
    included_cols: dict[str, list[str]] = {}
    omitted_notes: list[str] = ["sources/**", "manifest.json"]

    # 1. Sanitized asset-map.json
    san_am = _sanitize_asset_map_for_derived(b.asset_map, mode="review")
    out["asset-map.json"] = {"text": json.dumps(san_am, indent=2, ensure_ascii=False)}

    # 2. Scene geometry & element bindings (allowlisted scene files only)
    for rel in ("scene/scene.svg", "scene/leaves.json", "scene/elements.json", "scene/texts.json"):
        if b.exists(rel):
            out[rel] = _serialize_raw_entry(rel, b.read_bytes(rel), figure_id=figure_id, lazy_chunks_out=lazy_chunks_out)
    for poly_id in b.list_polygon_files():
        rel = f"scene/polygons/{poly_id}.json"
        if b.exists(rel):
            out[rel] = _serialize_raw_entry(rel, b.read_bytes(rel), figure_id=figure_id, lazy_chunks_out=lazy_chunks_out)

    # 3. Allowlisted tables with allowlisted columns ONLY
    avail_tables = b.list_tables()
    target_tables = [t for t in avail_tables if (allowed_tables is None or t in set(allowed_tables))]
    schema_tables_san: dict[str, Any] = {}
    for tid in target_tables:
        if isinstance(allowed_columns, dict):
            req_cols = allowed_columns.get(tid)
            keep_cols = list(req_cols) if req_cols is not None else _default_review_columns_for_table(b, tid)
        elif isinstance(allowed_columns, list):
            keep_cols = list(dict.fromkeys(["_row_id", *allowed_columns]))
        else:
            keep_cols = _default_review_columns_for_table(b, tid)

        csv_rel = f"tables/{tid}.csv"
        cgz_rel = f"tables/{tid}.csv.gz"
        raw_csv_bytes: bytes | None = None
        if b.exists(csv_rel):
            raw_csv_bytes = b.read_bytes(csv_rel)
        elif b.exists(cgz_rel):
            raw_csv_bytes = gzip.decompress(b.read_bytes(cgz_rel))

        if raw_csv_bytes is not None:
            proj_bytes, actual_cols = _project_csv_bytes(raw_csv_bytes, keep_cols)
            out[csv_rel] = _serialize_raw_entry(csv_rel, proj_bytes, figure_id=figure_id, lazy_chunks_out=lazy_chunks_out)
            included_cols[tid] = actual_cols
            orig_cols = b.table_columns(tid)
            dropped_cols = [c for c in orig_cols if c not in set(actual_cols)]
            if dropped_cols:
                omitted_notes.append(f"tables/{tid}.csv:{len(dropped_cols)}_redacted_columns")
            orig_sch = dict(b.table_schemas.get(tid) or {"role": "raw", "path": csv_rel})
            orig_sch["columns"] = [c for c in (orig_sch.get("columns") or []) if c.get("name") in set(actual_cols)]
            schema_tables_san[tid] = orig_sch

        grp_rel = f"tables/groups_{tid}.json"
        if b.exists(grp_rel):
            out[grp_rel] = _serialize_raw_entry(grp_rel, b.read_bytes(grp_rel), figure_id=figure_id, lazy_chunks_out=lazy_chunks_out)

    out["tables/schema.json"] = {"text": json.dumps({"tables": schema_tables_san}, indent=2, ensure_ascii=False)}

    # 4. Omissions disclosure
    om_list = list(b.omitted) + [
        {"kind": "derived_redaction", "id": "review_share_policy", "reason": "Redacted for external review share_mode", "omitted_items": omitted_notes}
    ]
    out["omitted.json"] = {"text": json.dumps({"omitted": om_list}, indent=2, ensure_ascii=False)}
    return out, included_cols, omitted_notes


def _build_public_bundle_files(b: GlossBundle) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Strictest allowlist-from-empty file serializer for `public` showcase packages (§3.3 / T04)."""
    out: dict[str, dict[str, Any]] = {}
    omitted_notes = ["sources/**", "tables/**", "manifest.json", "scene/elements.json", "workspace/**", "artifacts/**"]
    san_am = _sanitize_asset_map_for_derived(b.asset_map, mode="public")
    out["asset-map.json"] = {"text": json.dumps(san_am, indent=2, ensure_ascii=False)}
    for rel in ("scene/scene.svg", "scene/texts.json"):
        if b.exists(rel):
            out[rel] = {"text": b.read_text(rel)}
    out["omitted.json"] = {
        "text": json.dumps(
            {
                "omitted": [
                    {
                        "kind": "derived_redaction",
                        "id": "public_share_policy",
                        "reason": "Public showcase export contains confirmed figure scene and approved summary values only.",
                        "omitted_items": omitted_notes,
                    }
                ]
            },
            indent=2,
            ensure_ascii=False,
        )
    }
    return out, omitted_notes


def _build_single_figure_entry(
    b: GlossBundle,
    figure_id: str,
    view_dir: str | Path | None = None,
    work_dir: str | Path | None = None,
    claims: list[dict[str, Any]] | None = None,
    *,
    slim_files: bool = False,
    lazy_chunks_out: list[dict[str, Any]] | None = None,
    share_mode: str = "archive",
    allowed_tables: list[str] | None = None,
    allowed_columns: dict[str, list[str]] | list[str] | None = None,
    allowed_evidence_ids: list[str] | None = None,
    allowed_comment_ids: list[str] | None = None,
    allowed_artifact_ids: list[str] | None = None,
    include_evidence: bool = False,
    include_comments: bool = False,
    public_summary_values: dict[str, Any] | None = None,
    full_grid: bool = False,
) -> dict[str, Any]:
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    eff_claims = claims
    if eff_claims is None and (wdir / "claims.json").is_file():
        raw_c = json.loads((wdir / "claims.json").read_text(encoding="utf-8"))
        eff_claims = raw_c if isinstance(raw_c, list) else list(raw_c.get("claims") or [])

    ws = read_workspace(b, work_dir=wdir)
    aud = audit_bundle(b, claims=eff_claims)
    views_full = _collect_views(b, view_dir=view_dir)
    caps = detect_figure_capabilities(b, work_dir=wdir)
    compact_caps = {
        "has_trees": caps["has_trees"],
        "n_trees": caps["n_trees"],
        "has_matrix_2d": caps["has_matrix_2d"],
        "has_built_col_id": caps["has_built_col_id"],
        "matrix_tables": caps["matrix_tables"],
        "has_discrete_groups": caps.get("has_discrete_groups", False),
        "has_member_sets": caps["has_member_sets"],
        "discrete_group_count": caps.get("discrete_group_count", 0),
        "discrete_group_scale_id": caps.get("discrete_group_scale_id"),
        "discrete_group_levels": caps.get("discrete_group_levels") or [],
        "has_data_funnel": caps["has_data_funnel"],
        "has_omitted": caps["has_omitted"],
        "has_funnel_or_omitted": caps["has_funnel_or_omitted"],
        "n_dropped_rows": caps["n_dropped_rows"],
        "has_rasters_meta": caps["has_rasters_meta"],
        "has_epistemic_work": caps["has_epistemic_work"] if share_mode == "archive" else False,
        "primary_table": caps["primary_table"] if share_mode != "public" else None,
        "numeric_candidates": caps["numeric_candidates"][:8] if share_mode != "public" else [],
        "axis_bindings": caps["axis_bindings"],
        "panels": caps["panels"],
        "recommended_packs": caps["recommended_packs"],
    }

    title_txt = figure_id
    for tx in b.texts:
        if tx.get("semantic_role") == "plot_title" and (tx.get("block_text") or tx.get("text")):
            title_txt = str(tx.get("block_text") or tx.get("text"))
            break

    perc = audit_perceptual(b)
    compact_perc = {
        "perceptual_status": perc["perceptual_status"],
        "score": perc["score"],
        "counts": perc["counts"],
        "metrics": perc["metrics"],
        "findings": [
            {
                "code": f["code"],
                "severity": f["severity"],
                "pov_reference": f.get("pov_reference"),
                "remediation": f.get("remediation"),
            }
            for f in (perc.get("findings") or [])[:6]
        ],
        "recommended_view_ops": (perc.get("recommended_view_ops") or [])[:4],
    }

    if share_mode == "review":
        bundle_files, inc_cols, _om_notes = _build_review_bundle_files(
            b,
            figure_id=figure_id,
            allowed_tables=allowed_tables,
            allowed_columns=allowed_columns,
            lazy_chunks_out=lazy_chunks_out,
        )
        all_allowed_cols = {c for cl in inc_cols.values() for c in cl}
        xray = _build_deduplicated_drop_xray(b, allowed_preview_cols=all_allowed_cols)
        # Filter workspace strictly by allowlist (start from empty!)
        all_ev = ws.get("evidence") or []
        if allowed_evidence_ids is not None:
            ev_set = set(allowed_evidence_ids)
            sel_ev = [e for e in all_ev if e.get("evidence_id") in ev_set]
        elif include_evidence:
            sel_ev = list(all_ev)
        else:
            sel_ev = []

        all_cm = ws.get("comments") or []
        if allowed_comment_ids is not None:
            cm_set = set(allowed_comment_ids)
            sel_cm = [c for c in all_cm if c.get("comment_id") in cm_set]
        elif include_comments:
            sel_cm = list(all_cm)
        else:
            sel_cm = []

        # Executable artifacts excluded by default in review unless explicitly allowlisted
        raw_arts = export_artifacts_bundle(b, work_dir=wdir)
        if allowed_artifact_ids:
            aid_set = set(allowed_artifact_ids)
            arts = {
                "format": "gloss-object-artifacts",
                "version": "1.0.0",
                "count": 0,
                "items": [a for a in (raw_arts.get("items") or []) if a.get("artifact_id") in aid_set],
                "contents": {k: v for k, v in (raw_arts.get("contents") or {}).items() if k in aid_set},
            }
            arts["count"] = len(arts["items"])
        else:
            arts = {"format": "gloss-object-artifacts", "version": "1.0.0", "count": 0, "items": [], "contents": {}}

        workspace_out: dict[str, Any] = {
            "active_focus_id": None,
            "focus": [],
            "evidence": sel_ev,
            "hypotheses": [],
            "decisions": [],
            "accretions": {"facets": [], "entity_dossiers": {}, "timeline": []},
            "ai_ui": {"layout": {"bottom_dock_open": False, "active_bottom_view": None}, "controls": [], "views": []},
            "workbench_live": {"seq": 0, "last_command": None, "agent_feed": []},
            "agent_inbox": [],
            "comments": sel_cm,
            "revisions": [],
            "canvas_edits": None,
            "latest_feedback": None,
            "convergence": None,
        }
        # Only verified views
        views_out = {vid: v for vid, v in views_full.items() if isinstance(v.get("receipt"), dict) and v["receipt"].get("ok") is not False}
    elif share_mode == "public":
        bundle_files, _om_notes = _build_public_bundle_files(b)
        xray = {
            "n_upstream": None,
            "n_plot_input": None,
            "n_upstream_excluded": 0,
            "excluded_entities_sample": [],
            "filter_hint": None,
            "n_unique_layer_drops": 0,
            "dropped_records": [],
        }
        arts = {"format": "gloss-object-artifacts", "version": "1.0.0", "count": 0, "items": [], "contents": {}}
        workspace_out = {
            "active_focus_id": None,
            "focus": [],
            "evidence": [],
            "hypotheses": [],
            "decisions": [],
            "accretions": {"facets": [], "entity_dossiers": {}, "timeline": []},
            "ai_ui": {"layout": {"bottom_dock_open": False, "active_bottom_view": None}, "controls": [], "views": []},
            "workbench_live": {"seq": 0, "last_command": None, "agent_feed": []},
            "agent_inbox": [],
            "comments": [],
            "revisions": [],
            "canvas_edits": None,
            "latest_feedback": None,
            "convergence": None,
        }
        views_out = {
            vid: {"view_id": vid, "svg": v["svg"], "receipt": {"ok": True, "gate_status": "PASS"}}
            for vid, v in views_full.items()
            if isinstance(v.get("receipt"), dict) and v["receipt"].get("ok") is not False
        }
    else:
        # Full archive (or legacy default)
        bundle_files = _serialize_bundle_files(
            b,
            slim=slim_files,
            figure_id=figure_id,
            lazy_chunks_out=lazy_chunks_out,
        )
        xray = _build_deduplicated_drop_xray(b)
        arts = export_artifacts_bundle(b, work_dir=wdir)
        views_out = views_full
        raw_revs = ws.get("revisions") or []
        compact_revs = [
            {
                "revision_id": r.get("revision_id"),
                "generated_at": r.get("generated_at"),
                "old_figure_id": r.get("old_figure_id"),
                "new_figure_id": r.get("new_figure_id"),
                "old_capture_id": r.get("old_capture_id"),
                "new_capture_id": r.get("new_capture_id"),
                "lineage_status": r.get("lineage_status"),
                "auto_migration_allowed": r.get("auto_migration_allowed"),
                "has_substantive_data_change": r.get("has_substantive_data_change"),
                "manuscript_checked": r.get("manuscript_checked"),
                "summary_counts": r.get("summary_counts") or {},
                "revision_items": r.get("revision_items") or [],
                "coverage_gaps": r.get("coverage_gaps") or {},
                "checks": r.get("checks") or {},
            }
            for r in raw_revs
            if isinstance(r, dict)
        ]
        workspace_out = {
            "source_capture_id": (ws.get("workspace") or {}).get("source_capture_id"),
            "active_focus_id": ws.get("active_focus_id"),
            "focus": ws.get("focus") or [],
            "evidence": ws.get("evidence") or [],
            "hypotheses": ws.get("hypotheses") or [],
            "decisions": ws.get("decisions") or [],
            "accretions": ws.get("accretions") or {"facets": [], "entity_dossiers": {}, "timeline": []},
            "ai_ui": ws.get("ai_ui") or {"layout": {"bottom_dock_open": True, "active_bottom_view": None}, "controls": [], "views": []},
            "workbench_live": ws.get("workbench_live") or {"seq": 0, "last_command": None, "agent_feed": []},
            "agent_inbox": ws.get("agent_inbox") or [],
            "comments": ws.get("comments") or [],
            "revisions": compact_revs,
            "canvas_edits": ws.get("canvas_edits"),
            "latest_feedback": ws.get("latest_feedback"),
            "convergence": ws.get("convergence"),
        }

    audit_summary_out: dict[str, Any] = {
        "ok": aud["ok"],
        "gate_status": aud["gate_status"],
        "checks": aud.get("checks") or {},
        "manifest_valid": aud["manifest_integrity"]["valid"],
        "checked_files": aud["manifest_integrity"]["checked_files"],
        "claim_results": aud.get("claim_results") or [] if share_mode != "public" else [],
        "findings": aud.get("findings") or [] if share_mode != "public" else [],
    }

    entry: dict[str, Any] = {
        "figure_id": figure_id,
        "title": title_txt,
        "capture_id": b.capture_id,
        "parent_capture_id": b.parent_capture_id,
        "schema_version": b.schema_version,
        "engine": (b.asset_map.get("page") or {}).get("engine"),
        "bundle_files": bundle_files,
        "views": views_out,
        "artifacts": arts,
        "workspace": workspace_out,
        "drop_xray": xray,
        "capabilities": compact_caps,
        "perceptual_audit": compact_perc,
        "audit_summary": audit_summary_out,
    }
    if share_mode == "public" and public_summary_values is not None:
        entry["public_summary_values"] = public_summary_values
    return entry


def _sanitize_living_grammar_single_figure(living_grammar: dict[str, Any], primary_fig_id: str) -> dict[str, Any]:
    """Ensure single-figure export NEVER leaks sibling figure IDs in layout, workspace_layout, overview_flow, or views."""
    lg = json.loads(json.dumps(living_grammar))
    sp = lg.get("spec")
    if isinstance(sp, dict):
        # Guides contain verbatim workspace text and can refer to sibling records.
        sp.pop("record_guides", None)
        sp_surf = dict(sp.get("surface") or {})
        if sp_surf.get("type") == "figure-graph":
            sp_surf["type"] = "workbench"
        sp_surf["layout"] = primary_fig_id
        sp_surf["layout_ast"] = {"op": "leaf", "figure": primary_fig_id}
        if "workspace_layout" in sp_surf:
            sp_surf["workspace_layout"] = f"figure:{primary_fig_id}@0.70 / [inspector, table:{primary_fig_id}]@0.30"
        if "workspace_layout_ast" in sp_surf:
            sp_surf["workspace_layout_ast"] = {
                "op": "col",
                "children": [
                    {"op": "view", "component": "figure", "props": {"figure": primary_fig_id}, "figure": primary_fig_id, "weight": 0.7},
                    {
                        "op": "tabs",
                        "children": [
                            {"op": "view", "component": "inspector", "props": {}},
                            {"op": "view", "component": "table", "props": {"figure": primary_fig_id}, "figure": primary_fig_id},
                        ],
                        "weight": 0.3,
                    },
                ],
            }
        if isinstance(sp_surf.get("overview_flow"), list):
            sp_surf["overview_flow"] = [
                step for step in sp_surf["overview_flow"] if step.get("figure_id") == primary_fig_id
            ]
        sp["surface"] = sp_surf
        if isinstance(sp.get("views"), list):
            sp["views"] = [v for v in sp["views"] if not v.get("figure") or v.get("figure") == primary_fig_id]
        if isinstance(sp.get("chapters"), list):
            sp["chapters"] = [ch for ch in sp["chapters"] if not ch.get("figure") or ch.get("figure") == primary_fig_id]
    # Also prune any sibling figure names from living_grammar metadata/capabilities
    if isinstance(lg.get("figures"), list):
        lg["figures"] = [f for f in lg["figures"] if f == primary_fig_id]
    if isinstance(lg.get("capabilities"), dict):
        lg["capabilities"].pop("sibling_figures", None)
        if isinstance(lg["capabilities"].get("figures"), list):
            lg["capabilities"]["figures"] = [
                f for f in lg["capabilities"]["figures"]
                if (isinstance(f, str) and f == primary_fig_id) or (isinstance(f, dict) and f.get("figure_id") == primary_fig_id)
            ]
    return lg


def _extract_table_columns_from_bundle_files(
    bundle_files: dict[str, Any],
    lazy_chunks_map: dict[tuple[str, str], bytes],
    figure_id: str,
) -> dict[str, list[str]]:
    cols_by_table: dict[str, list[str]] = {}
    for rel, entry in sorted(bundle_files.items()):
        if not (rel.startswith("tables/") and rel.endswith(".csv")):
            continue
        tid = rel[len("tables/") : -len(".csv")]
        raw_txt: str | None = None
        if isinstance(entry, dict) and entry.get("lazy_chunk"):
            raw_b = lazy_chunks_map.get((figure_id, rel))
            if raw_b is not None:
                raw_txt = raw_b.decode("utf-8", errors="replace")
            elif isinstance(entry.get("preview_text"), str):
                raw_txt = entry["preview_text"]
        elif isinstance(entry, dict) and isinstance(entry.get("text"), str):
            raw_txt = entry["text"]
        elif isinstance(entry, dict) and isinstance(entry.get("base64"), str):
            raw_txt = base64.b64decode(entry["base64"]).decode("utf-8", errors="replace")
        if raw_txt is not None:
            first_line = raw_txt.splitlines()[0] if raw_txt.splitlines() else ""
            hdr = next(csv.reader(io.StringIO(first_line)), [])
            cols_by_table[tid] = hdr
    return cols_by_table


def _compute_manifest_from_envelope(
    envelope: dict[str, Any],
    lazy_chunks_map: dict[tuple[str, str], bytes],
    *,
    visible_labels: list[str] | None = None,
) -> dict[str, Any]:
    """Deterministically compute exact included figures, files, columns, comments, evidence, artifacts & size."""
    primary_fid = str(envelope.get("primary_figure_id") or "")
    pcs = envelope.get("project_crystals") or {}
    included_figures = sorted(pcs.keys()) if pcs else ([primary_fid] if primary_fid else [])

    included_files: dict[str, list[str]] = {}
    included_columns: dict[str, dict[str, list[str]]] = {}
    included_comments: dict[str, list[str]] = {}
    included_evidence: dict[str, list[str]] = {}
    included_artifacts: dict[str, list[str]] = {}

    for fid in included_figures:
        rec = pcs.get(fid) or {}
        src_obj = envelope if (fid == primary_fid or rec.get("$ref_primary")) else rec
        bf = src_obj.get("bundle_files") or {}
        included_files[fid] = sorted(bf.keys())
        included_columns[fid] = _extract_table_columns_from_bundle_files(bf, lazy_chunks_map, fid)
        ws = src_obj.get("workspace") or {}
        included_comments[fid] = sorted(str(c.get("comment_id") or "") for c in (ws.get("comments") or []) if c.get("comment_id"))
        included_evidence[fid] = sorted(str(e.get("evidence_id") or "") for e in (ws.get("evidence") or []) if e.get("evidence_id"))
        arts = (src_obj.get("artifacts") or {}).get("items") or []
        included_artifacts[fid] = sorted(str(a.get("artifact_id") or "") for a in arts if a.get("artifact_id"))

    proj_arts = sorted(
        str(a.get("artifact_id") or "")
        for a in ((envelope.get("project_artifacts") or {}).get("items") or [])
        if a.get("artifact_id")
    )
    lazy_crystals = sorted({cid for cid, _ in lazy_chunks_map.keys()})
    ps_figs = sorted(str(f.get("figure_id") or "") for f in ((envelope.get("project_slice") or {}).get("figures") or []) if f.get("figure_id"))
    sem_graph_figs = sorted(
        str(k)
        for k in (((envelope.get("semantic_graph") or {}).get("nodes") or {}).keys())
        if str(k).startswith("fig:")
    )

    est_bytes = len(json.dumps(envelope, separators=(",", ":")).encode("utf-8")) + sum(len(v) for v in lazy_chunks_map.values())

    return {
        "share_mode": str(envelope.get("share_mode") or "archive"),
        "derived_package": bool(envelope.get("derived_package", False)),
        "scope": "single_figure" if len(included_figures) <= 1 and not ps_figs and envelope.get("semantic_graph") is None else "multi_figure",
        "primary_figure_id": primary_fid,
        "included_figures": included_figures,
        "included_files": included_files,
        "included_columns": included_columns,
        "included_comments": included_comments,
        "included_evidence": included_evidence,
        "included_artifacts": included_artifacts,
        "project_artifacts": proj_arts,
        "project_slice_figures": ps_figs,
        "semantic_graph_figures": sem_graph_figs,
        "lazy_chunk_crystals": lazy_crystals,
        "visible_labels_sample": visible_labels or [],
        "excluded_categories": list(((envelope.get("derived_manifest") or {}).get("omitted_categories")) or []),
        "estimated_payload_bytes": est_bytes,
    }


def _unpack_living_html(html_path: Path) -> tuple[dict[str, Any], dict[tuple[str, str], bytes], str]:
    """Read back an exported `.gloss.html`, decompressing main payload and every lazy chunk."""
    html_text = html_path.read_text(encoding="utf-8")
    m = CRYSTAL_SCRIPT_RE.search(html_text)
    if not m:
        raise ValueError(f"Exported HTML missing #gloss-crystal-payload: {html_path}")
    attrs = f"{m.group(1)} {m.group(2)}".lower()
    raw_body = m.group(3).strip()
    if "gzip" in attrs or (raw_body and not raw_body.startswith("{")):
        payload = json.loads(gzip.decompress(base64.b64decode(raw_body)).decode("utf-8"))
    else:
        payload = json.loads(raw_body)

    lazy_map: dict[tuple[str, str], bytes] = {}
    for cm in LAZY_CHUNK_SCRIPT_RE.finditer(html_text):
        cattrs = dict(ATTR_RE.findall(cm.group(1)))
        c_fig = cattrs.get("data-crystal", "")
        c_rel = cattrs.get("data-file", "").lstrip("/")
        if c_rel:
            lazy_map[(c_fig, c_rel)] = gzip.decompress(base64.b64decode(cm.group(2).strip()))
    return payload, lazy_map, html_text


def _verify_embedded_crystal_manifest(
    fig_id: str,
    bundle_files: dict[str, Any],
    lazy_map: dict[tuple[str, str], bytes],
) -> list[dict[str, Any]]:
    """Byte-hash verify an embedded crystal's `manifest.json` inside an archive HTML (A6)."""
    mf_entry = bundle_files.get("manifest.json")
    if not isinstance(mf_entry, dict) or "text" not in mf_entry:
        return [{"figure_id": fig_id, "path": "manifest.json", "reason": "missing_manifest"}]
    mf = json.loads(mf_entry["text"])
    mismatches: list[dict[str, Any]] = []
    for entry in mf.get("files") or []:
        rel = str(entry.get("path") or "")
        fent = bundle_files.get(rel)
        if fent is None:
            mismatches.append({"figure_id": fig_id, "path": rel, "reason": "missing_file_in_archive"})
            continue
        if isinstance(fent, dict) and fent.get("lazy_chunk"):
            raw = lazy_map.get((fig_id, rel))
            if raw is None:
                mismatches.append({"figure_id": fig_id, "path": rel, "reason": "missing_lazy_chunk"})
                continue
        elif isinstance(fent, dict) and "base64" in fent:
            raw = base64.b64decode(fent["base64"])
        elif isinstance(fent, dict) and "text" in fent:
            raw = str(fent["text"]).encode("utf-8")
        else:
            mismatches.append({"figure_id": fig_id, "path": rel, "reason": "unreadable_entry"})
            continue
        actual_sha = sha256_bytes(raw)
        if entry.get("sha256") and actual_sha != entry["sha256"]:
            mismatches.append(
                {"figure_id": fig_id, "path": rel, "reason": "sha256_mismatch", "expected": entry["sha256"], "actual": actual_sha}
            )
        elif entry.get("bytes") is not None and len(raw) != int(entry["bytes"]):
            mismatches.append(
                {"figure_id": fig_id, "path": rel, "reason": "byte_length_mismatch", "expected": int(entry["bytes"]), "actual": len(raw)}
            )
    return mismatches


def verify_exported_living_unit(
    html_path: str | Path,
    expected_preview: dict[str, Any] | None = None,
    *,
    single_figure: bool = False,
    share_mode: str = "archive",
    verify_archive_hashes: bool = False,
) -> dict[str, Any]:
    """Re-open an exported `.gloss.html`, unpack all blocks/chunks, and verify share boundary invariants (A5, A6)."""
    p = Path(html_path).resolve()
    violations: list[dict[str, Any]] = []
    try:
        unpacked_env, lazy_map, _html_txt = _unpack_living_html(p)
    except Exception as exc:
        return {
            "ok": False,
            "violations": [{"kind": "unpack_error", "detail": str(exc)}],
            "actual_manifest": None,
        }

    actual = _compute_manifest_from_envelope(unpacked_env, lazy_map)
    primary_fid = actual["primary_figure_id"]

    # 1. Preview vs actual parity check
    if expected_preview is not None:
        compare_keys = (
            "share_mode",
            "derived_package",
            "included_figures",
            "included_files",
            "included_columns",
            "included_comments",
            "included_evidence",
            "included_artifacts",
            "project_artifacts",
            "project_slice_figures",
            "semantic_graph_figures",
            "lazy_chunk_crystals",
        )
        for k in compare_keys:
            if actual.get(k) != expected_preview.get(k):
                violations.append(
                    {
                        "kind": "preview_actual_mismatch",
                        "field": k,
                        "expected": expected_preview.get(k),
                        "actual": actual.get(k),
                    }
                )

    # 2. Single-figure strict isolation check
    if single_figure:
        if actual["included_figures"] != [primary_fid]:
            violations.append({"kind": "single_figure_sibling_crystals", "actual": actual["included_figures"]})
        if actual["project_slice_figures"]:
            violations.append({"kind": "single_figure_project_index_leak", "actual": actual["project_slice_figures"]})
        if actual["semantic_graph_figures"] or unpacked_env.get("semantic_graph") is not None:
            violations.append({"kind": "single_figure_semantic_graph_leak", "actual": actual["semantic_graph_figures"]})
        if actual["project_artifacts"]:
            violations.append({"kind": "single_figure_project_artifacts_leak", "actual": actual["project_artifacts"]})
        bad_lazy = [c for c in actual["lazy_chunk_crystals"] if c and c != primary_fid]
        if bad_lazy:
            violations.append({"kind": "single_figure_sibling_lazy_chunks", "actual": bad_lazy})

    # 3. Mode-specific boundary checks
    if share_mode == "review":
        if not unpacked_env.get("derived_package"):
            violations.append({"kind": "review_missing_derived_flag"})
        for fid, flist in actual["included_files"].items():
            bad_src = [f for f in flist if f.startswith("sources/") or f == "manifest.json"]
            if bad_src:
                violations.append({"kind": "review_forbidden_files", "figure_id": fid, "files": bad_src})
        ws = unpacked_env.get("workspace") or {}
        if ws.get("agent_inbox") or (ws.get("accretions") or {}).get("facets") or (ws.get("accretions") or {}).get("entity_dossiers"):
            violations.append({"kind": "review_private_workspace_leak"})
    elif share_mode == "public":
        if not unpacked_env.get("derived_package"):
            violations.append({"kind": "public_missing_derived_flag"})
        for fid, flist in actual["included_files"].items():
            bad_pub = [f for f in flist if f.startswith("sources/") or f.startswith("tables/") or f == "manifest.json"]
            if bad_pub:
                violations.append({"kind": "public_forbidden_files", "figure_id": fid, "files": bad_pub})
        ws = unpacked_env.get("workspace") or {}
        for k_ws in ("evidence", "hypotheses", "decisions", "comments", "agent_inbox", "focus"):
            if ws.get(k_ws):
                violations.append({"kind": "public_workspace_leak", "field": k_ws})
        if actual["included_artifacts"].get(primary_fid) or actual["project_artifacts"]:
            violations.append({"kind": "public_artifacts_leak"})

    # 4. Complete archive byte-hash verification across EVERY selected figure (A6)
    if verify_archive_hashes and share_mode == "archive":
        pcs = unpacked_env.get("project_crystals") or {}
        for fid in actual["included_figures"]:
            rec = pcs.get(fid) or {}
            bf = unpacked_env.get("bundle_files") if (fid == primary_fid or rec.get("$ref_primary")) else rec.get("bundle_files")
            mm = _verify_embedded_crystal_manifest(fid, bf or {}, lazy_map)
            if mm:
                violations.append({"kind": "archive_manifest_hash_mismatch", "figure_id": fid, "mismatches": mm})

    return {
        "ok": len(violations) == 0,
        "violations": violations,
        "actual_manifest": actual,
    }


def build_crystal_envelope(
    bundle_or_path: GlossBundle | str | Path,
    view_dir: str | Path | None = None,
    work_dir: str | Path | None = None,
    project_dir: str | Path | None = None,
    claims: list[dict[str, Any]] | None = None,
    include_project_crystals: bool = True,
    max_project_figures: int = 10,
    surface: str | None = None,
    lazy_chunks_out: list[dict[str, Any]] | None = None,
    *,
    share_mode: str | None = None,
    allowed_tables: list[str] | None = None,
    allowed_columns: dict[str, list[str]] | list[str] | None = None,
    allowed_evidence_ids: list[str] | None = None,
    allowed_comment_ids: list[str] | None = None,
    allowed_artifact_ids: list[str] | None = None,
    include_evidence: bool = False,
    include_comments: bool = False,
    public_summary_values: dict[str, Any] | None = None,
    archive_issues_out: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Assemble living crystal payload with strict single-figure isolation and share mode controls."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    eff_mode = share_mode or "archive"
    is_explicit_archive = share_mode == "archive"
    is_derived = eff_mode in ("review", "public")

    primary_fig_id = b.stem_path().stem
    primary_entry = _build_single_figure_entry(
        b,
        figure_id=primary_fig_id,
        view_dir=view_dir,
        work_dir=work_dir,
        claims=claims,
        slim_files=False,
        lazy_chunks_out=lazy_chunks_out,
        share_mode=eff_mode,
        allowed_tables=allowed_tables,
        allowed_columns=allowed_columns,
        allowed_evidence_ids=allowed_evidence_ids,
        allowed_comment_ids=allowed_comment_ids,
        allowed_artifact_ids=allowed_artifact_ids,
        include_evidence=include_evidence,
        include_comments=include_comments,
        public_summary_values=public_summary_values,
    )

    project_slice: dict[str, Any] = {"trajectories": {}, "lineage_edges": [], "figures": []}
    project_crystals: dict[str, Any] = {
        primary_fig_id: {
            "$ref_primary": True,
            "figure_id": primary_fig_id,
            "title": primary_entry["title"],
            "engine": primary_entry["engine"],
            "parent_capture_id": primary_entry["parent_capture_id"],
        }
    }
    semantic_graph_compact: dict[str, Any] | None = None
    project_artifacts: dict[str, Any] = {"format": "gloss-object-artifacts", "version": "1.0.0", "count": 0, "items": [], "contents": {}}

    # Strict single-figure isolation (T04 / A5): when `include_project_crystals=False`, NEVER scan sibling figures, project index, semantic graph, or project artifacts!
    if include_project_crystals:
        pdir = Path(project_dir).resolve() if project_dir else b.stem_path().parent
        idx_doc: dict[str, Any] | None = None
        if (pdir / ".gloss-project.json").is_file():
            idx_doc = json.loads((pdir / ".gloss-project.json").read_text(encoding="utf-8"))
        elif project_dir is not None and pdir.is_dir():
            idx_doc = build_project_index(pdir, write_index=False)

        if idx_doc is not None:
            all_fig_recs = list(idx_doc.get("figures") or [])
            if is_explicit_archive and len(all_fig_recs) > max_project_figures:
                if archive_issues_out is not None:
                    archive_issues_out.append(
                        {
                            "code": "ARCHIVE_EXCEEDS_MAX_FIGURES",
                            "total_figures": len(all_fig_recs),
                            "max_project_figures": max_project_figures,
                            "omitted_figures": [f.get("figure_id") for f in all_fig_recs[max_project_figures:]],
                        }
                    )

            selected_figs: list[dict[str, Any]] = []
            for fig_rec in all_fig_recs[:max_project_figures]:
                fid = str(fig_rec.get("figure_id") or "")
                rel_bp = fig_rec.get("bundle_path")
                if not fid:
                    continue
                if fid == primary_fig_id:
                    selected_figs.append(fig_rec)
                    continue
                if not rel_bp:
                    if is_explicit_archive and archive_issues_out is not None:
                        archive_issues_out.append({"code": "ARCHIVE_MISSING_BUNDLE_PATH", "figure_id": fid})
                    continue
                sib_path = pdir / str(rel_bp)
                if not sib_path.exists():
                    if is_explicit_archive and archive_issues_out is not None:
                        archive_issues_out.append({"code": "ARCHIVE_MISSING_FIGURE", "figure_id": fid, "path": str(sib_path)})
                    continue
                try:
                    sib_b = load_bundle(sib_path)
                    if is_explicit_archive:
                        sib_int = verify_manifest_integrity(sib_b)
                        if not sib_int["valid"] and archive_issues_out is not None:
                            archive_issues_out.append(
                                {"code": "ARCHIVE_SIBLING_INTEGRITY_FAIL", "figure_id": fid, "mismatches": sib_int["mismatches"]}
                            )
                    project_crystals[fid] = _build_single_figure_entry(
                        sib_b,
                        figure_id=fid,
                        # Explicit archive preserves 100% of manifest files (NO slimming!); legacy default keeps slim_files=True
                        slim_files=(not is_explicit_archive) and (eff_mode == "archive"),
                        lazy_chunks_out=lazy_chunks_out,
                        share_mode=eff_mode,
                        allowed_tables=allowed_tables,
                        allowed_columns=allowed_columns,
                        allowed_evidence_ids=allowed_evidence_ids,
                        allowed_comment_ids=allowed_comment_ids,
                        allowed_artifact_ids=allowed_artifact_ids,
                        include_evidence=include_evidence,
                        include_comments=include_comments,
                    )
                    selected_figs.append(fig_rec)
                except Exception as exc:
                    if is_explicit_archive and archive_issues_out is not None:
                        archive_issues_out.append({"code": "ARCHIVE_SIBLING_READ_ERROR", "figure_id": fid, "error": str(exc)})
                    continue

            if eff_mode != "public":
                sample_ents: list[str] = []
                for fp in primary_entry["workspace"].get("focus") or []:
                    for einfo in (fp.get("entities") or {}).values():
                        sample_ents.extend(einfo.get("values") or [])
                for ent in b.asset_map.get("entities") or []:
                    sample_ents.extend(str(v) for v in (ent.get("sample_values") or [])[:25])
                for ent in b.asset_map.get("entities") or []:
                    for bind in ent.get("bindings") or []:
                        if bind.get("axis", "row") == "row" and bind.get("table_id") and bind.get("column"):
                            loaded = b.load_table(str(bind["table_id"]))
                            if loaded:
                                for r in loaded[1][:80]:
                                    v = (r.get(str(bind["column"])) or "").strip()
                                    if v and v != "NA":
                                        sample_ents.append(v)
                dedup_ents = list(dict.fromkeys(sample_ents))[:80]
                if dedup_ents and eff_mode == "archive":
                    lkp = lookup_project_entities(pdir, dedup_ents, include_work=False)
                    project_slice = {
                        "trajectories": lkp.get("trajectories") or {},
                        "lineage_edges": idx_doc.get("lineage_edges") or [],
                        "figures": selected_figs,
                    }
                else:
                    project_slice = {
                        "trajectories": {},
                        "lineage_edges": [
                            e
                            for e in (idx_doc.get("lineage_edges") or [])
                            if e.get("parent") in project_crystals and e.get("child") in project_crystals
                        ],
                        "figures": selected_figs,
                    }

        if eff_mode == "archive" and pdir.is_dir():
            try:
                sem_g = build_semantic_graph(pdir, write_cache=True, refresh=False)
                semantic_graph_compact = export_compact_canvas_graph(sem_g)
            except Exception:
                semantic_graph_compact = None
            if (pdir / ".gloss-space" / "artifacts" / "manifest.json").is_file():
                try:
                    project_artifacts = export_artifacts_bundle(pdir)
                except Exception:
                    pass

    pdir_lg = (Path(project_dir).resolve() if project_dir else b.stem_path().parent) if include_project_crystals else None
    living_grammar = load_active_living_spec(
        b,
        project_dir=pdir_lg,
        work_dir=work_dir if eff_mode == "archive" else None,
        surface_override=surface,
    )
    if not include_project_crystals:
        living_grammar = _sanitize_living_grammar_single_figure(living_grammar, primary_fig_id)
    elif is_derived:
        (living_grammar.get("spec") or {}).pop("record_guides", None)

    # A normalized citation carries its originating figure and capture. Drop
    # dependent copy when the cited record is outside the exported scope.
    if is_derived or not include_project_crystals:
        surf = (living_grammar.get("spec") or {}).get("surface") or {}

        def visible(text: str) -> bool:
            for m in CITATION_RE.finditer(text):
                if m[1] in ("evidence", "hypothesis") and (is_derived or not m[2].startswith(primary_fig_id + "::")):
                    return False
                if m[1] == "figure" and m[2] not in project_crystals:
                    return False
            return True

        if not visible(surf.get("legend") or ""):
            surf["legend"] = ""
        surf["steps"] = [
            step for step in surf.get("steps") or []
            if visible(step.get("summary") or "") and all(fid in project_crystals for fid in step.get("figures") or [])
            and (not step.get("focus_hypothesis") or visible(f"@hypothesis({step['focus_hypothesis']})"))
        ]

    fmt_name = (
        "gloss-derived-review"
        if eff_mode == "review"
        else ("gloss-derived-public" if eff_mode == "public" else "gloss-living-crystal")
    )

    envelope: dict[str, Any] = {
        "format": fmt_name,
        "share_mode": eff_mode,
        "derived_package": is_derived,
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "primary_figure_id": primary_fig_id,
        "capture_id": b.capture_id,
        "schema_version": b.schema_version,
        "bundle_files": primary_entry["bundle_files"],
        "views": primary_entry["views"],
        "artifacts": primary_entry["artifacts"],
        "project_artifacts": project_artifacts,
        "workspace": primary_entry["workspace"],
        "drop_xray": primary_entry["drop_xray"],
        "capabilities": primary_entry["capabilities"],
        "perceptual_audit": primary_entry["perceptual_audit"],
        "living_grammar": living_grammar,
        "audit_summary": primary_entry["audit_summary"],
        "project_slice": project_slice,
        "project_crystals": project_crystals,
        "semantic_graph": semantic_graph_compact,
    }
    if eff_mode == "public" and primary_entry.get("public_summary_values") is not None:
        envelope["public_summary_values"] = primary_entry["public_summary_values"]

    if is_derived:
        omitted_cats = (
            ["sources", "manifest_sha256", "raw_unmapped_columns", "agent_inbox", "private_workspace", "executable_artifacts"]
            if eff_mode == "review"
            else ["sources", "tables", "manifest_sha256", "elements", "workspace", "artifacts", "project_graph"]
        )
        if not include_project_crystals:
            omitted_cats.append("sibling_figures")
        derived_sig = sha256_bytes(json.dumps(envelope["bundle_files"], sort_keys=True).encode("utf-8"))
        envelope["derived_manifest"] = {
            "derived_id": f"sha256:{derived_sig}",
            "source_capture_id": b.capture_id,
            "share_mode": eff_mode,
            "can_reaudit_as_full_bundle": False,
            "omitted_categories": omitted_cats,
            "unverifiable_checks": (
                ["manifest_integrity", "source_script_reproducibility", "unmapped_column_claims"]
                if eff_mode == "review"
                else ["manifest_integrity", "raw_data_claims", "row_level_inspection", "source_script_reproducibility"]
            ),
            "capabilities_allowed": (
                ["offline_inspect_approved_fields", "export_comment_receipt"]
                if eff_mode == "review"
                else ["offline_read_figure", "view_approved_summaries"]
            ),
        }
    return envelope


def preview_share_package(
    bundle_or_path: GlossBundle | str | Path,
    **kwargs: Any,
) -> dict[str, Any]:
    """Return a zero-write preview of exactly what would be included and excluded in an export."""
    return export_living_unit(bundle_or_path, preview_only=True, **kwargs)


def export_living_unit(
    bundle_or_path: GlossBundle | str | Path,
    out_html_path: str | Path | None = None,
    view_dir: str | Path | None = None,
    work_dir: str | Path | None = None,
    project_dir: str | Path | None = None,
    claims: list[dict[str, Any]] | None = None,
    include_project_crystals: bool = True,
    compress: bool | str = "auto",
    surface: str | None = None,
    block_on_claim_fail: bool = False,
    *,
    share_mode: str | None = None,
    preview_only: bool = False,
    allow_public: bool = False,
    max_project_figures: int = 10,
    allowed_tables: list[str] | None = None,
    allowed_columns: dict[str, list[str]] | list[str] | None = None,
    allowed_evidence_ids: list[str] | None = None,
    allowed_comment_ids: list[str] | None = None,
    allowed_artifact_ids: list[str] | None = None,
    include_evidence: bool = False,
    include_comments: bool = False,
    public_summary_values: dict[str, Any] | None = None,
    full_grid: bool = False,
    answer_plans: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Export a self-contained `.gloss.html` with strict single-figure isolation, share modes, preview & unpack verification."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    out_p = Path(out_html_path).resolve() if out_html_path else Path(f"{b.stem_path()}.html")

    # Validate share_mode
    if share_mode is not None and share_mode not in VALID_SHARE_MODES:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "error_code": "ERR_UNSUPPORTED_SHARE_MODE",
            "summary": f"Unsupported share_mode '{share_mode}'. Must be one of {VALID_SHARE_MODES}.",
        }
    eff_mode = share_mode or "archive"

    # Guardrail: Prevent re-upgrading a derived review/public package into a full archive!
    if b.is_derived_package and eff_mode == "archive":
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "blocked": True,
            "error_code": "ERR_CANNOT_UPGRADE_DERIVED_TO_ARCHIVE",
            "summary": f"Source is a derived '{b.share_mode}' package; refusing to export as a full 'archive'.",
        }

    # Guardrail (§3.3 / §5): Public share requires explicit confirmation (`allow_public=True`)!
    if eff_mode == "public" and not allow_public:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "blocked": True,
            "error_code": "ERR_PUBLIC_SHARE_NOT_CONFIRMED",
            "summary": "Public showcase export requires explicit confirmation (`allow_public=True` / `--allow-public`) after human review of visible figure labels and images.",
            "retry_guidance": "Run with `--preview --share-mode public --allow-public` first to inspect visible labels, then export with `--allow-public`.",
        }

    # Guardrail: never overwrite anything inside the read-only `.gloss/` directory!
    if not preview_only and b.container_kind == "dir" and (out_p == b.path or b.path in out_p.parents):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "error_code": "ERR_MUTATE_READONLY_CRYSTAL",
            "summary": f"Refused to write Living Research Unit inside read-only bundle directory {b.path}.",
            "retry_guidance": f"Write to sibling path '{b.stem_path()}.html' outside '{b.path}'.",
        }

    if answer_plans is not None and (eff_mode != "archive" or work_dir is not None or
                                     not isinstance(answer_plans, list) or not 1 <= len(answer_plans) <= 12):
        return {"ok": False, "gate_status": "FAIL", "written": False, "error_code": "ANSWER_SCOPE",
                "summary": "Use 1–12 answer plans only in private archives with the default source ledger.",
                "retry_guidance": "Remove answer_plans for review, public or alternate workspace exports."}

    # Persist claims into `.gloss.work/claims.json` when explicitly provided (not on preview_only!)
    if claims is not None and not preview_only:
        wdir_save = Path(work_dir).resolve() if work_dir else b.default_work_dir()
        wdir_save.mkdir(parents=True, exist_ok=True)
        (wdir_save / "claims.json").write_text(json.dumps({"claims": claims}, indent=2) + "\n", encoding="utf-8")

    lazy_chunks: list[dict[str, Any]] = []
    archive_issues: list[dict[str, Any]] = []
    envelope = build_crystal_envelope(
        b,
        view_dir=view_dir,
        work_dir=work_dir,
        project_dir=project_dir,
        claims=claims,
        include_project_crystals=include_project_crystals,
        max_project_figures=max_project_figures,
        surface=surface,
        lazy_chunks_out=lazy_chunks,
        share_mode=share_mode,
        allowed_tables=allowed_tables,
        allowed_columns=allowed_columns,
        allowed_evidence_ids=allowed_evidence_ids,
        allowed_comment_ids=allowed_comment_ids,
        allowed_artifact_ids=allowed_artifact_ids,
        include_evidence=include_evidence,
        include_comments=include_comments,
        public_summary_values=public_summary_values,
        archive_issues_out=archive_issues,
    )

    if answer_plans:
        from .answers import preview_answer

        scope = (project_dir or b.stem_path().parent) if include_project_crystals else b.path
        included = {k: v.get("capture_id") for k, v in envelope["project_crystals"].items()}
        included[envelope["primary_figure_id"]] = b.capture_id
        envelope["answers"] = []
        for plan in answer_plans:
            answer = preview_answer(scope, plan)
            if not answer["ok"]:
                return {**answer, "written": False}
            if any(included.get(k) != v for k, v in answer["captures"].items()):
                return {"ok": False, "gate_status": "FAIL", "written": False, "error_code": "ANSWER_SCOPE",
                        "summary": "Answer depends on a figure or version outside this archive.",
                        "retry_guidance": "Include the matching project or request a narrower context."}
            envelope["answers"].append(answer)

    lazy_raw_map = {
        (str(c["crystal"]), str(c["rel"])): gzip.decompress(base64.b64decode(c["gz_b64"]))
        for c in lazy_chunks
    }
    share_preview = _compute_manifest_from_envelope(
        envelope,
        lazy_raw_map,
        visible_labels=_extract_visible_labels(b),
    )

    # Assemble unified 5-slot structured checks (§3.2 / §3.3 / T03 / T04)
    aud_sum = envelope["audit_summary"]
    checks: dict[str, dict[str, Any]] = dict(aud_sum.get("checks") or {})
    checks["view_fidelity"] = evaluate_views_check(envelope.get("views") or {})
    if envelope.get("answers"):
        warnings = sorted({code for a in envelope["answers"] for code in a["warnings"]})
        checks["answers"] = make_check(
            "WARN" if warnings else "PASS",
            f"Recompiled {len(envelope['answers'])} scoped answer(s).",
            evidence=[a["snapshot"] for a in envelope["answers"]],
            details={"warnings": warnings},
            remediation="Review count scope or stale receipts before relying on these answers." if warnings else None,
        )
    if archive_issues:
        checks["share_scope"] = make_check(
            "FAIL",
            f"Archive completeness check failed ({len(archive_issues)} issue(s)); refusing to mark as complete archive.",
            evidence=[str(x.get("code")) for x in archive_issues],
            remediation="Fix missing/corrupted sibling figures or increase `max_project_figures` before exporting an archive.",
            required=True,
            details={"archive_issues": archive_issues},
        )
    else:
        checks["share_scope"] = make_check(
            "PASS",
            f"mode={eff_mode}, scope={'single_figure' if not include_project_crystals else 'multi_figure'} ({len(share_preview['included_figures'])} figure(s)).",
            evidence=share_preview["included_figures"],
            required=True,
            details={"share_mode": eff_mode, "derived_package": share_preview["derived_package"]},
        )

    overall_ok, gate_status = aggregate_checks(checks, required_keys=("bundle_integrity", "share_scope"))

    # Preview-only mode returns full share_preview without touching disk
    if preview_only:
        res_prev: dict[str, Any] = {
            "ok": overall_ok,
            "gate_status": gate_status,
            "written": False,
            "preview_only": True,
            "share_mode": eff_mode,
            "derived_package": share_preview["derived_package"],
            "share_preview": share_preview,
            "checks": checks,
            "capture_id": b.capture_id,
        }
        if share_mode is None:
            res_prev["share_policy_notice"] = "No explicit share_mode specified; defaulting to internal archive semantics. Pass share_mode='archive'|'review'|'public' explicitly."
        return res_prev

    # Hard blockers that MUST prevent writing and preserve any previous valid output file
    block_reasons: list[str] = []
    if checks["bundle_integrity"]["status"] == "FAIL":
        block_reasons.append("ERR_MANIFEST_TAMPERED")
    if checks["view_fidelity"]["status"] == "FAIL":
        block_reasons.append("ERR_VIEW_FIDELITY_FAILED")
    if checks["share_scope"]["status"] == "FAIL":
        block_reasons.append("ERR_ARCHIVE_INCOMPLETE" if archive_issues else "ERR_SHARE_SCOPE_VIOLATION")
    if block_on_claim_fail and checks["claims"]["status"] == "FAIL":
        block_reasons.append("ERR_CLAIM_MISMATCH")

    if block_reasons:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "written": False,
            "blocked": True,
            "error_code": block_reasons[0],
            "block_reasons": block_reasons,
            "summary": f"Export blocked by {', '.join(block_reasons)}; previous output file (if any) preserved untouched.",
            "capture_id": b.capture_id,
            "output_html": str(out_p),
            "share_mode": eff_mode,
            "share_preview": share_preview,
            "checks": checks,
            "audit_summary": aud_sum,
        }

    # Embed unified delivery receipt directly into HTML envelope
    envelope["audit_summary"]["checks"] = checks
    envelope["audit_summary"]["gate_status"] = gate_status
    envelope["audit_summary"]["ok"] = overall_ok
    envelope["delivery_receipt"] = {
        "ok": overall_ok,
        "gate_status": gate_status,
        "diagnostic_only": bool(not overall_ok),
        "share_mode": eff_mode,
        "derived_package": share_preview["derived_package"],
        "checks": checks,
        "share_preview": share_preview,
    }

    raw_json = json.dumps(envelope, separators=(",", ":"))
    template_profile = select_canvas_template_profile(
        envelope,
        share_mode=eff_mode,
        include_project_crystals=include_project_crystals,
        surface=surface,
        full_grid=full_grid,
    )
    tmpl = load_canvas_template(profile=template_profile)
    marker = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'
    if marker not in tmpl:
        raise ValueError("Canvas HTML template is missing #gloss-crystal-payload placeholder.")

    raw_bytes = raw_json.encode("utf-8")
    # Review packages can contain several small tables and a research ledger
    # that together exceed the per-file lazy threshold. Compress their envelope
    # as a whole without dropping fields or changing the explicit CLI overrides.
    threshold = AUTO_COMPRESS_THRESHOLD_BYTES
    if eff_mode == "review" and template_profile in ("lite", "lite-accel"):
        threshold = LAZY_CHUNK_BYTE_THRESHOLD
    use_gz = (len(raw_bytes) >= threshold) if compress == "auto" else bool(compress)

    if use_gz:
        gz_b64 = base64.b64encode(gzip.compress(raw_bytes, compresslevel=6)).decode("ascii")
        injected = f'<script id="gloss-crystal-payload" type="application/gloss+gzip-base64">{gz_b64}</script>'
    else:
        safe_json = raw_json.replace("</", "<\\/")
        injected = f'<script id="gloss-crystal-payload" type="application/gloss+json">{safe_json}</script>'

    if lazy_chunks:
        chunk_tags = "\n".join(
            f'<script type="application/x-gloss-gzip" data-crystal="{c["crystal"]}" data-file="{c["rel"]}">{c["gz_b64"]}</script>'
            for c in lazy_chunks
        )
        injected = injected + "\n" + chunk_tags

    html_doc = tmpl.replace(marker, injected, 1)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_p = out_p.parent / f".{out_p.name}.tmp.{os.getpid()}"
    try:
        tmp_p.write_text(html_doc, encoding="utf-8")
        # Mandatory post-export unpack verification BEFORE replacing out_p (§3.3 / T04 / A5 / A6)!
        ver = verify_exported_living_unit(
            tmp_p,
            expected_preview=share_preview,
            single_figure=not include_project_crystals,
            share_mode=eff_mode,
            verify_archive_hashes=(share_mode == "archive"),
        )
        if not ver["ok"]:
            tmp_p.unlink(missing_ok=True)
            checks["share_scope"] = make_check(
                "FAIL",
                f"Post-export unpack verification failed with {len(ver['violations'])} boundary violation(s).",
                evidence=[str(v.get("kind")) for v in ver["violations"]],
                remediation="Inspect share boundary violations; previous valid output file preserved.",
                required=True,
                details={"violations": ver["violations"]},
            )
            return {
                "ok": False,
                "gate_status": "FAIL",
                "written": False,
                "blocked": True,
                "error_code": "ERR_SHARE_BOUNDARY_MISMATCH",
                "summary": "Exported file failed post-export unpack verification against share preview.",
                "violations": ver["violations"],
                "checks": checks,
                "share_preview": share_preview,
                "output_html": str(out_p),
            }
        os.replace(tmp_p, out_p)
    except Exception:
        if tmp_p.exists():
            tmp_p.unlink(missing_ok=True)
        raise

    receipt_out: dict[str, Any] = {
        "ok": overall_ok,
        "gate_status": gate_status,
        "written": True,
        "diagnostic_only": bool(not overall_ok),
        "share_mode": eff_mode,
        "derived_package": share_preview["derived_package"],
        "share_preview": share_preview,
        "unpack_verified": True,
        "checks": checks,
        "capture_id": b.capture_id,
        "output_html": str(out_p),
        "bytes": out_p.stat().st_size,
        "template_profile": template_profile,
        "embedded_answers": [a["snapshot"] for a in envelope.get("answers", [])],
        "embedded_bundle_files": len(envelope["bundle_files"]),
        "lazy_chunk_files": [f"{c['crystal']}:{c['rel']}" for c in lazy_chunks],
        "embedded_views": sorted(envelope["views"].keys()),
        "embedded_artifacts": [a["artifact_id"] for a in (envelope.get("artifacts") or {}).get("items") or []],
        "embedded_project_figures": sorted(envelope["project_crystals"].keys()),
        "embedded_hypotheses": len(envelope["workspace"]["hypotheses"]),
        "embedded_evidence": len(envelope["workspace"]["evidence"]),
        "embedded_comments": len(envelope["workspace"].get("comments") or []),
        "living_spec_source": (envelope.get("living_grammar") or {}).get("source"),
        "default_surface": (((envelope.get("living_grammar") or {}).get("spec") or {}).get("surface") or {}).get("type"),
    }
    if share_mode is None:
        receipt_out["share_policy_notice"] = "No explicit share_mode specified; defaulting to internal archive semantics. Pass share_mode='archive'|'review'|'public' explicitly."
    return receipt_out
