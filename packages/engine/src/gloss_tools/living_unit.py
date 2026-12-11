"""Self-Contained Living Research Unit (`.gloss.html`) & Multi-Figure Crystal Deck Exporter (Module 05)."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
from typing import Any

from .artifacts import export_artifacts_bundle
from .audit import audit_bundle
from .bundle import GlossBundle, load_bundle, parse_float
from .living_grammar import detect_figure_capabilities, load_active_living_spec
from .perceptual_gate import audit_perceptual
from .project_graph import build_project_index, lookup_project_entities
from .semantic_graph import build_semantic_graph, export_compact_canvas_graph
from .workspace import read_workspace

TEXT_EXTENSIONS = {".json", ".svg", ".csv", ".md", ".txt", ".r", ".rmd", ".qmd", ".py", ".yaml", ".yml"}


def load_canvas_template() -> str:
    """Locate the zero-backend `packages/canvas/index.html` template."""
    candidates = [
        Path(__file__).resolve().parent / "_assets" / "canvas.html",
        Path(__file__).resolve().parents[3] / "canvas" / "index.html",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand.read_text(encoding="utf-8")
    raise FileNotFoundError("Could not locate packages/canvas/index.html template.")


SLIM_SKIP_FILES = {"assets/preview.png", "assets/original.png", "assets/original.svg"}
LAZY_CHUNK_BYTE_THRESHOLD = 350_000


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
        suf = Path(rel).suffix.lower()
        is_large_data = (
            lazy_chunks_out is not None
            and len(raw) >= LAZY_CHUNK_BYTE_THRESHOLD
            and (
                rel.startswith("tables/")
                or rel.startswith("scene/polygons/")
                or rel == "scene/elements.json"
            )
        )
        if is_large_data:
            gz_b64 = base64.b64encode(gzip.compress(raw, compresslevel=6)).decode("ascii")
            lazy_chunks_out.append(
                {
                    "crystal": figure_id,
                    "rel": rel,
                    "bytes": len(raw),
                    "gz_b64": gz_b64,
                }
            )
            stub: dict[str, Any] = {"lazy_chunk": True, "bytes": len(raw)}
            if suf == ".csv":
                preview_lines = raw.decode("utf-8", errors="replace").splitlines()[:201]
                stub["preview_text"] = "\n".join(preview_lines) + "\n"
                stub["preview_rows"] = max(0, len(preview_lines) - 1)
            bundle_files[rel] = stub
            continue
        if suf in TEXT_EXTENSIONS:
            try:
                bundle_files[rel] = {"text": raw.decode("utf-8")}
                continue
            except UnicodeDecodeError:
                pass
        bundle_files[rel] = {"base64": base64.b64encode(raw).decode("ascii")}
    return bundle_files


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


def _build_deduplicated_drop_xray(b: GlossBundle) -> dict[str, Any]:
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
                    "row_preview": {k: v for k, v in list(rdict.items())[:8] if k != "_row_id" and v not in ("", None)},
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


def _build_single_figure_entry(
    b: GlossBundle,
    figure_id: str,
    view_dir: str | Path | None = None,
    work_dir: str | Path | None = None,
    claims: list[dict[str, Any]] | None = None,
    *,
    slim_files: bool = False,
    lazy_chunks_out: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    eff_claims = claims
    if eff_claims is None and (wdir / "claims.json").is_file():
        raw_c = json.loads((wdir / "claims.json").read_text(encoding="utf-8"))
        eff_claims = raw_c if isinstance(raw_c, list) else list(raw_c.get("claims") or [])

    ws = read_workspace(b, work_dir=wdir)
    aud = audit_bundle(b, claims=eff_claims)
    xray = _build_deduplicated_drop_xray(b)
    arts = export_artifacts_bundle(b, work_dir=wdir)
    caps = detect_figure_capabilities(b, work_dir=wdir)
    compact_caps = {
        "has_trees": caps["has_trees"],
        "n_trees": caps["n_trees"],
        "has_matrix_2d": caps["has_matrix_2d"],
        "has_built_col_id": caps["has_built_col_id"],
        "matrix_tables": caps["matrix_tables"],
        "has_discrete_groups": caps.get("has_discrete_groups", False),
        "discrete_group_count": caps.get("discrete_group_count", 0),
        "discrete_group_scale_id": caps.get("discrete_group_scale_id"),
        "discrete_group_levels": caps.get("discrete_group_levels") or [],
        "has_data_funnel": caps["has_data_funnel"],
        "has_omitted": caps["has_omitted"],
        "has_funnel_or_omitted": caps["has_funnel_or_omitted"],
        "n_dropped_rows": caps["n_dropped_rows"],
        "has_rasters_meta": caps["has_rasters_meta"],
        "has_epistemic_work": caps["has_epistemic_work"],
        "primary_table": caps["primary_table"],
        "numeric_candidates": caps["numeric_candidates"][:8],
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

    return {
        "figure_id": figure_id,
        "title": title_txt,
        "capture_id": b.capture_id,
        "parent_capture_id": b.parent_capture_id,
        "schema_version": b.schema_version,
        "engine": (b.asset_map.get("page") or {}).get("engine"),
        "bundle_files": _serialize_bundle_files(
            b,
            slim=slim_files,
            figure_id=figure_id,
            lazy_chunks_out=lazy_chunks_out,
        ),
        "views": _collect_views(b, view_dir=view_dir),
        "artifacts": arts,
        "workspace": {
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
            "canvas_edits": ws.get("canvas_edits"),
            "latest_feedback": ws.get("latest_feedback"),
            "convergence": ws.get("convergence"),
        },
        "drop_xray": xray,
        "capabilities": compact_caps,
        "perceptual_audit": compact_perc,
        "audit_summary": {
            "gate_status": aud["gate_status"],
            "manifest_valid": aud["manifest_integrity"]["valid"],
            "checked_files": aud["manifest_integrity"]["checked_files"],
            "claim_results": aud.get("claim_results") or [],
            "findings": aud.get("findings") or [],
        },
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
) -> dict[str, Any]:
    """Assemble the four-layer living crystal payload plus optional multi-figure project deck."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    primary_fig_id = b.stem_path().stem
    primary_entry = _build_single_figure_entry(
        b,
        figure_id=primary_fig_id,
        view_dir=view_dir,
        work_dir=work_dir,
        claims=claims,
        lazy_chunks_out=lazy_chunks_out,
    )

    pdir = Path(project_dir).resolve() if project_dir else b.stem_path().parent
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

    idx_doc: dict[str, Any] | None = None
    if (pdir / ".gloss-project.json").is_file():
        idx_doc = json.loads((pdir / ".gloss-project.json").read_text(encoding="utf-8"))
    elif project_dir is not None and pdir.is_dir():
        idx_doc = build_project_index(pdir, write_index=False)

    if idx_doc is not None:
        sample_ents: list[str] = []
        for fp in primary_entry["workspace"].get("focus") or []:
            for einfo in (fp.get("entities") or {}).values():
                sample_ents.extend(einfo.get("values") or [])
        for ent in b.asset_map.get("entities") or []:
            sample_ents.extend(str(v) for v in (ent.get("sample_values") or [])[:25])
        # Also include all primary subject entities up to 80 so cross-figure linking is 100% complete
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
        if dedup_ents:
            lkp = lookup_project_entities(pdir, dedup_ents, include_work=False)
            project_slice = {
                "trajectories": lkp.get("trajectories") or {},
                "lineage_edges": idx_doc.get("lineage_edges") or [],
                "figures": idx_doc.get("figures") or [],
            }

        if include_project_crystals:
            for fig_rec in (idx_doc.get("figures") or [])[:max_project_figures]:
                fid = str(fig_rec.get("figure_id") or "")
                rel_bp = fig_rec.get("bundle_path")
                if not fid or fid in project_crystals or not rel_bp:
                    continue
                sib_path = pdir / str(rel_bp)
                if sib_path.exists():
                    try:
                        sib_b = load_bundle(sib_path)
                        project_crystals[fid] = _build_single_figure_entry(
                            sib_b,
                            figure_id=fid,
                            slim_files=True,
                            lazy_chunks_out=lazy_chunks_out,
                        )
                    except Exception:
                        continue

    semantic_graph_compact: dict[str, Any] | None = None
    if pdir.is_dir():
        try:
            sem_g = build_semantic_graph(pdir, write_cache=True, refresh=False)
            semantic_graph_compact = export_compact_canvas_graph(sem_g)
        except Exception:
            semantic_graph_compact = None

    project_artifacts: dict[str, Any] = {"format": "gloss-object-artifacts", "version": "1.0.0", "count": 0, "items": [], "contents": {}}
    if include_project_crystals and pdir.is_dir() and (pdir / ".gloss-space" / "artifacts" / "manifest.json").is_file():
        try:
            project_artifacts = export_artifacts_bundle(pdir)
        except Exception:
            pass

    living_grammar = load_active_living_spec(
        b,
        project_dir=pdir if include_project_crystals else None,
        work_dir=work_dir,
        surface_override=surface,
    )
    if not include_project_crystals and living_grammar.get("spec"):
        # Ensure single-figure export never references missing sibling figures in layout
        sp_surf = dict((living_grammar["spec"].get("surface") or {}))
        if sp_surf.get("type") == "manuscript-plate" and not surface:
            sp_surf["type"] = "workbench"
        sp_surf["layout"] = primary_fig_id
        sp_surf["layout_ast"] = {"op": "leaf", "figure": primary_fig_id}
        living_grammar["spec"]["surface"] = sp_surf

    return {
        "format": "gloss-living-crystal",
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "primary_figure_id": primary_fig_id,
        "capture_id": b.capture_id,
        "schema_version": b.schema_version,
        # Root-level primary crystal fields preserve 100% round-trip compatibility with GlossBundle(html_path)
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


AUTO_COMPRESS_THRESHOLD_BYTES = 4_200_000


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
) -> dict[str, Any]:
    """Export a self-contained `.gloss.html` Living Research Unit computable by `GlossBundle` and viewable offline."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    out_p = Path(out_html_path).resolve() if out_html_path else Path(f"{b.stem_path()}.html")

    # Guardrail: never overwrite anything inside the read-only `.gloss/` directory!
    if b.container_kind == "dir" and (out_p == b.path or b.path in out_p.parents):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_MUTATE_READONLY_CRYSTAL",
            "summary": f"Refused to write Living Research Unit inside read-only bundle directory {b.path}.",
            "retry_guidance": f"Write to sibling path '{b.stem_path()}.html' outside '{b.path}'.",
        }

    # Persist claims into `.gloss.work/claims.json` when provided so subsequent reloads retain claim audit cards
    if claims is not None:
        wdir_save = Path(work_dir).resolve() if work_dir else b.default_work_dir()
        wdir_save.mkdir(parents=True, exist_ok=True)
        (wdir_save / "claims.json").write_text(json.dumps({"claims": claims}, indent=2) + "\n", encoding="utf-8")

    lazy_chunks: list[dict[str, Any]] = []
    envelope = build_crystal_envelope(
        b,
        view_dir=view_dir,
        work_dir=work_dir,
        project_dir=project_dir,
        claims=claims,
        include_project_crystals=include_project_crystals,
        surface=surface,
        lazy_chunks_out=lazy_chunks,
    )
    raw_json = json.dumps(envelope, separators=(",", ":"))
    tmpl = load_canvas_template()
    marker = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'
    if marker not in tmpl:
        raise ValueError("Canvas HTML template is missing #gloss-crystal-payload placeholder.")

    raw_bytes = raw_json.encode("utf-8")
    use_gz = (len(raw_bytes) >= AUTO_COMPRESS_THRESHOLD_BYTES) if compress == "auto" else bool(compress)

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
    out_p.write_text(html_doc, encoding="utf-8")

    return {
        "ok": True,
        "gate_status": "PASS",
        "capture_id": b.capture_id,
        "output_html": str(out_p),
        "bytes": out_p.stat().st_size,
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
