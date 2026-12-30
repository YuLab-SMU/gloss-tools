"""Gloss Object Space Artifact Store (`.gloss.work/artifacts/` & `.gloss-space/artifacts/`).

Persists Agent-authored and human-refined process artifacts (bespoke interactive widgets,
custom lenses, layout specs, analysis scripts, views, notes, datasets) alongside immutable
`.gloss/` figure crystals while keeping the source crystal strictly read-only.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from .bundle import GlossBundle, load_bundle

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")

DEFAULT_MIME_BY_KIND: dict[str, str] = {
    "widget": "text/html",
    "lens": "text/html",
    "view": "image/svg+xml",
    "layout": "application/json",
    "script": "text/x-python",
    "note": "text/markdown",
    "report": "text/markdown",
    "data": "application/json",
    "spec": "application/json",
    "living_spec": "application/vnd.gloss.living+json",
    "style": "text/css",
}

DEFAULT_EXT_BY_MIME: dict[str, str] = {
    "text/html": ".html",
    "image/svg+xml": ".svg",
    "application/json": ".json",
    "application/vnd.gloss.living+json": ".json",
    "text/markdown": ".md",
    "text/x-python": ".py",
    "text/javascript": ".js",
    "application/javascript": ".js",
    "text/css": ".css",
    "text/csv": ".csv",
    "text/plain": ".txt",
}

TEXT_MIME_PREFIXES = ("text/", "application/json", "application/javascript", "image/svg+xml")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _validate_artifact_id(artifact_id: str) -> str | None:
    aid = str(artifact_id or "").strip()
    if not aid or not SAFE_ID_RE.match(aid) or ".." in aid:
        return None
    return aid


def _infer_mime(kind: str, filename: str | None) -> str:
    if filename:
        suf = Path(filename).suffix.lower()
        for mime, ext in DEFAULT_EXT_BY_MIME.items():
            if suf == ext:
                return mime
    return DEFAULT_MIME_BY_KIND.get(kind.lower(), "text/plain")


def _safe_filename(artifact_id: str, mime_type: str, requested_filename: str | None = None) -> str:
    if requested_filename:
        base = Path(requested_filename).name
        if base and base not in (".", "..") and "/" not in base and "\\" not in base:
            return base
    ext = DEFAULT_EXT_BY_MIME.get(mime_type, ".txt")
    if artifact_id.lower().endswith(ext):
        return artifact_id
    return f"{artifact_id}{ext}"


def _is_bundle_path(p: Path) -> bool:
    if p.is_dir():
        return (p / "asset-map.json").is_file()
    if p.is_file():
        low = p.name.lower()
        return low.endswith((".gloss.zip", ".gloss.tar.gz", ".gloss.tgz", ".gloss.html", ".html", ".zip"))
    return False


def _resolve_space_target(
    target_or_bundle: GlossBundle | str | Path,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Resolve a single figure `.gloss` bundle or a multi-figure project directory into an artifact space."""
    if isinstance(target_or_bundle, GlossBundle):
        b = target_or_bundle
        wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
        return {
            "scope": "figure",
            "bundle": b,
            "space_root": wdir,
            "artifacts_dir": wdir / "artifacts",
            "source_capture_id": b.capture_id,
            "source_manifest_sha256": b.manifest_sha256(),
            "figure_id": b.stem_path().stem,
        }

    p = Path(target_or_bundle).resolve()
    if _is_bundle_path(p):
        b = load_bundle(p)
        wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
        return {
            "scope": "figure",
            "bundle": b,
            "space_root": wdir,
            "artifacts_dir": wdir / "artifacts",
            "source_capture_id": b.capture_id,
            "source_manifest_sha256": b.manifest_sha256(),
            "figure_id": b.stem_path().stem,
        }

    if p.is_dir():
        sdir = Path(work_dir).resolve() if work_dir else (p / ".gloss-space")
        return {
            "scope": "project",
            "bundle": None,
            "project_dir": p,
            "space_root": sdir,
            "artifacts_dir": sdir / "artifacts",
            "source_capture_id": None,
            "source_manifest_sha256": None,
            "figure_id": None,
        }

    raise FileNotFoundError(f"Gloss object space target not found: {p}")


def _check_readonly_crystal_guard(ctx: dict[str, Any]) -> dict[str, Any] | None:
    b: GlossBundle | None = ctx.get("bundle")
    adir: Path = ctx["artifacts_dir"]
    if b is not None and b.container_kind == "dir":
        if adir == b.path or b.path in adir.parents:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "ERR_MUTATE_READONLY_CRYSTAL",
                "summary": f"Refused to write artifacts inside read-only crystal directory {b.path}.",
                "retry_guidance": f"Use default sibling work_dir '{b.default_work_dir()}' outside '{b.path}'.",
            }
    return None


def _read_manifest(adir: Path, ctx: dict[str, Any]) -> dict[str, Any]:
    mp = adir / "manifest.json"
    if mp.is_file():
        return json.loads(mp.read_text(encoding="utf-8"))
    # Offline fallback: read embedded artifacts from a `.gloss.html` living unit
    b: GlossBundle | None = ctx.get("bundle")
    if b is not None and b.living_envelope and isinstance(b.living_envelope.get("artifacts"), dict):
        return dict(b.living_envelope["artifacts"])
    return {
        "format": "gloss-object-artifacts",
        "version": "1.0.0",
        "scope": ctx["scope"],
        "figure_id": ctx.get("figure_id"),
        "source_capture_id": ctx.get("source_capture_id"),
        "source_manifest_sha256": ctx.get("source_manifest_sha256"),
        "items": [],
    }


def _write_manifest(adir: Path, doc: dict[str, Any]) -> None:
    adir.mkdir(parents=True, exist_ok=True)
    (adir / "manifest.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _compute_staleness(entry: dict[str, Any], ctx: dict[str, Any]) -> bool:
    cur_sha = ctx.get("source_manifest_sha256")
    art_sha = entry.get("source_manifest_sha256")
    return bool(cur_sha and art_sha and cur_sha != art_sha)


def put_artifact(
    target_or_bundle: GlossBundle | str | Path,
    artifact_id: str,
    content: str | dict[str, Any] | list[Any],
    *,
    kind: str = "widget",
    title: str | None = None,
    summary: str = "",
    mime_type: str | None = None,
    filename: str | None = None,
    slot: str = "dock",
    anchors: dict[str, Any] | None = None,
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    author: str = "agent",
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Create or update a generic artifact. Only save_unit validates research threads."""
    return _put_artifact(
        target_or_bundle, artifact_id, content, kind=kind, title=title, summary=summary,
        mime_type=mime_type, filename=filename, slot=slot, anchors=anchors, tags=tags,
        metadata=metadata, author=author, work_dir=work_dir,
    )


def _put_artifact(
    target_or_bundle: GlossBundle | str | Path,
    artifact_id: str,
    content: str | dict[str, Any] | list[Any],
    *,
    kind: str,
    title: str | None = None,
    summary: str = "",
    mime_type: str | None = None,
    filename: str | None = None,
    slot: str = "dock",
    anchors: dict[str, Any] | None = None,
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    author: str = "agent",
    work_dir: str | Path | None = None,
    validated_unit: bool = False,
) -> dict[str, Any]:
    aid = _validate_artifact_id(artifact_id)
    if not aid:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_ARTIFACT_ID",
            "summary": f"Invalid artifact_id {artifact_id!r}.",
            "retry_guidance": "Use 1-96 alphanumeric characters with '.', '-', or '_' (no path separators or '..').",
        }

    eff_kind = str(kind or "widget").strip() or "widget"
    if isinstance(content, (dict, list)):
        text_content = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
        eff_mime = mime_type or (DEFAULT_MIME_BY_KIND.get(eff_kind.lower()) if eff_kind.lower() == "living_spec" else "application/json")
    else:
        text_content = str(content)
        eff_mime = mime_type or _infer_mime(eff_kind, filename)

    ctx = _resolve_space_target(target_or_bundle, work_dir=work_dir)
    guard_err = _check_readonly_crystal_guard(ctx)
    if guard_err:
        return guard_err

    # Grammar Gate enforcement for `living_spec` artifacts (Module 07 — Fail Loudly on anti-abuse violations!)
    grammar_validation: dict[str, Any] | None = None
    if eff_kind.lower() == "living_spec" or eff_mime == "application/vnd.gloss.living+json":
        from .living_grammar import LIVING_SPEC_MIME, validate_living_spec

        eff_mime = LIVING_SPEC_MIME
        gval = validate_living_spec(target_or_bundle, text_content, work_dir=work_dir)
        if not gval["ok"]:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": gval.get("error_code") or "ERR_GRAMMAR_SCHEMA_INVALID",
                "summary": gval.get("summary") or "Living grammar validation failed.",
                "diagnostics": gval.get("diagnostics") or [],
                "budget_usage": gval.get("budget_usage"),
                "retry_guidance": gval.get("retry_guidance") or "Fix grammar diagnostics and retry put_artifact.",
            }
        grammar_validation = {
            "gate_status": gval["gate_status"],
            "budget_usage": gval.get("budget_usage"),
            "diagnostics": gval.get("diagnostics") or [],
        }
        if gval.get("normalized_spec"):
            text_content = json.dumps(gval["normalized_spec"], indent=2, ensure_ascii=False) + "\n"

    adir: Path = ctx["artifacts_dir"]
    fdir = adir / "files"
    fdir.mkdir(parents=True, exist_ok=True)

    doc = _read_manifest(adir, ctx)
    items = list(doc.get("items") or [])
    existing = next((x for x in items if x.get("artifact_id") == aid), None)

    fname = _safe_filename(aid, eff_mime, requested_filename=filename or (Path(existing["file"]).name if existing and existing.get("file") else None))
    rel_file = f"files/{fname}"
    abs_file = adir / rel_file
    if not validated_unit and (eff_kind.lower() == "research_unit" or
                               (existing and existing["kind"] == "research_unit")):
        return {"ok": False, "gate_status": "FAIL", "error_code": "RESERVED_RESEARCH_UNIT",
                "summary": "Research units require a validated plan and an exact revision.",
                "retry_guidance": "Use artifact save-unit with the current unit revision."}
    if any(item.get("artifact_id") != aid and str(item.get("file")).casefold() == rel_file.casefold()
           for item in items) or abs_file.is_symlink():
        return {"ok": False, "gate_status": "FAIL", "error_code": "ARTIFACT_FILE_CONFLICT",
                "summary": "This artifact filename is already in use.",
                "retry_guidance": "Choose a distinct filename."}
    abs_file.write_text(text_content, encoding="utf-8")

    ts = _now_utc()
    rev = int(existing.get("revision", 0)) + 1 if existing else 1
    entry: dict[str, Any] = {
        "artifact_id": aid,
        "kind": eff_kind,
        "title": str(title or (existing.get("title") if existing else "") or aid),
        "summary": str(summary if summary else (existing.get("summary") if existing else "")),
        "mime_type": eff_mime,
        "slot": str(slot or (existing.get("slot") if existing else "dock")),
        "file": rel_file,
        "bytes": len(text_content.encode("utf-8")),
        "content_sha256": _sha256_text(text_content),
        "revision": rev,
        "anchors": anchors if anchors is not None else (existing.get("anchors") if existing else {}),
        "tags": sorted(set(str(t) for t in (tags if tags is not None else (existing.get("tags") if existing else [])))),
        "metadata": metadata if metadata is not None else (existing.get("metadata") if existing else {}),
        "source_capture_id": ctx.get("source_capture_id"),
        "source_manifest_sha256": ctx.get("source_manifest_sha256"),
        "created_by": existing.get("created_by", author) if existing else author,
        "updated_by": author,
        "created_at": existing.get("created_at", ts) if existing else ts,
        "updated_at": ts,
    }

    doc["scope"] = ctx["scope"]
    doc["figure_id"] = ctx.get("figure_id")
    doc["source_capture_id"] = ctx.get("source_capture_id")
    doc["source_manifest_sha256"] = ctx.get("source_manifest_sha256")
    doc["updated_at"] = ts
    doc["items"] = [x for x in items if x.get("artifact_id") != aid] + [entry]
    _write_manifest(adir, doc)

    res_out: dict[str, Any] = {
        "ok": True,
        "gate_status": grammar_validation["gate_status"] if grammar_validation else "PASS",
        "scope": ctx["scope"],
        "artifacts_dir": str(adir),
        "file_path": str(abs_file),
        "artifact": entry,
    }
    if grammar_validation is not None:
        res_out["grammar_validation"] = grammar_validation
    return res_out


def _lift_legacy_ai_ui_artifacts(ctx: dict[str, Any], existing_ids: set[str]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Read-only compatibility lift for pre-vNext `.gloss.work/ai_ui.json` files without mutating disk."""
    if ctx.get("scope") != "figure":
        return [], {}
    space_root: Path = ctx["space_root"]
    legacy_path = space_root / "ai_ui.json"
    if not legacy_path.is_file():
        return [], {}
    try:
        legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
    except Exception:
        return [], {}

    lifted_meta: list[dict[str, Any]] = []
    lifted_contents: dict[str, str] = {}
    for i, v in enumerate(legacy.get("views") or []):
        if not isinstance(v, dict):
            continue
        vid = str(v.get("view_id") or f"legacy-widget-{i + 1:02d}")
        if vid in existing_ids:
            continue
        vtype = str(v.get("type") or "reactive_html")
        raw_slot = str(v.get("slot") or "dock").lower()
        slot = "drawer" if raw_slot == "bottom" else ("dock" if raw_slot in ("right", "side") else raw_slot)
        has_markup = bool(v.get("content") or v.get("html") or v.get("js"))
        if has_markup:
            parts: list[str] = []
            if v.get("css"):
                parts.append(f"<style>\n{v['css']}\n</style>")
            if v.get("html"):
                parts.append(str(v["html"]))
            if v.get("js"):
                parts.append(f"<script>\n{v['js']}\n</script>")
            text_c = str(v["content"]) if isinstance(v.get("content"), str) and v["content"].strip() else "\n".join(parts)
            mime = "text/html"
        else:
            text_c = json.dumps(v, indent=2, ensure_ascii=False)
            mime = "application/json"
        lifted_contents[vid] = text_c
        lifted_meta.append(
            {
                "artifact_id": vid,
                "kind": "widget",
                "title": str(v.get("title") or vid),
                "summary": str(v.get("summary") or f"Legacy AI-UI view ({vtype})"),
                "mime_type": mime,
                "slot": slot,
                "file": None,
                "bytes": len(text_c.encode("utf-8")),
                "content_sha256": _sha256_text(text_c),
                "revision": 1,
                "anchors": v.get("anchors") or {},
                "tags": ["mounted-ui", "widget", "legacy-lifted"],
                "metadata": {"widget_type": vtype, "legacy_source": "ai_ui.json"},
                "source_capture_id": ctx.get("source_capture_id"),
                "source_manifest_sha256": ctx.get("source_manifest_sha256"),
                "created_by": str(v.get("added_by") or "legacy:ai-ui"),
                "updated_by": str(v.get("added_by") or "legacy:ai-ui"),
                "created_at": str(v.get("updated_at") or legacy.get("updated_at") or ""),
                "updated_at": str(v.get("updated_at") or legacy.get("updated_at") or ""),
                "stale": False,
            }
        )
    return lifted_meta, lifted_contents


def list_artifacts(
    target_or_bundle: GlossBundle | str | Path,
    *,
    kind: str | None = None,
    slot: str | None = None,
    tag: str | None = None,
    include_content: bool = False,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """List persisted process artifacts in a figure or project Gloss Object Space."""
    ctx = _resolve_space_target(target_or_bundle, work_dir=work_dir)
    adir: Path = ctx["artifacts_dir"]
    doc = _read_manifest(adir, ctx)
    embedded_contents: dict[str, str] = {}
    b: GlossBundle | None = ctx.get("bundle")
    if b is not None and b.living_envelope and isinstance(b.living_envelope.get("artifacts"), dict):
        embedded_contents = dict(b.living_envelope["artifacts"].get("contents") or {})

    raw_items = list(doc.get("items") or [])
    existing_ids = {str(x.get("artifact_id") or "") for x in raw_items}
    legacy_meta, legacy_contents = _lift_legacy_ai_ui_artifacts(ctx, existing_ids)
    all_items = raw_items + legacy_meta

    out: list[dict[str, Any]] = []
    for raw in all_items:
        if kind and str(raw.get("kind", "")).lower() != kind.lower():
            continue
        if slot and str(raw.get("slot", "")).lower() != slot.lower():
            continue
        if tag and tag not in (raw.get("tags") or []):
            continue
        item = dict(raw)
        item["stale"] = _compute_staleness(item, ctx)
        if include_content:
            aid = str(item.get("artifact_id") or "")
            rel = str(item.get("file") or "")
            fp = adir / rel if rel else None
            if fp and fp.is_file():
                item["content"] = fp.read_text(encoding="utf-8")
            elif aid in embedded_contents:
                item["content"] = embedded_contents[aid]
            elif aid in legacy_contents:
                item["content"] = legacy_contents[aid]
        out.append(item)

    return {
        "ok": True,
        "gate_status": "PASS",
        "scope": ctx["scope"],
        "artifacts_dir": str(adir),
        "count": len(out),
        "artifacts": out,
    }


def get_artifact(
    target_or_bundle: GlossBundle | str | Path,
    artifact_id: str,
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Read a single persisted artifact's metadata and full source content for inspection or iterative editing."""
    ctx = _resolve_space_target(target_or_bundle, work_dir=work_dir)
    adir: Path = ctx["artifacts_dir"]
    doc = _read_manifest(adir, ctx)
    found = next((x for x in (doc.get("items") or []) if x.get("artifact_id") == artifact_id), None)
    if not found:
        available = [x.get("artifact_id") for x in (doc.get("items") or [])]
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ARTIFACT_NOT_FOUND",
            "summary": f"Artifact '{artifact_id}' not found in {adir}.",
            "available_artifact_ids": available,
            "retry_guidance": "Call list_artifacts first to inspect available artifact IDs or create it via put_artifact.",
        }

    item = dict(found)
    item["stale"] = _compute_staleness(item, ctx)
    rel = str(item.get("file") or "")
    fp = adir / rel if rel else None
    content: str | None = None
    if fp and fp.is_file():
        content = fp.read_text(encoding="utf-8")
    else:
        b: GlossBundle | None = ctx.get("bundle")
        if b is not None and b.living_envelope and isinstance(b.living_envelope.get("artifacts"), dict):
            content = (b.living_envelope["artifacts"].get("contents") or {}).get(artifact_id)

    if content is None:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ARTIFACT_CONTENT_MISSING",
            "summary": f"Artifact '{artifact_id}' manifest entry exists, but file '{rel}' is missing.",
            "retry_guidance": "Re-author the artifact via put_artifact or delete the broken entry.",
        }

    return {
        "ok": True,
        "gate_status": "WARN" if item["stale"] else "PASS",
        "scope": ctx["scope"],
        "artifacts_dir": str(adir),
        "file_path": str(fp) if fp else None,
        "artifact": item,
        "content": content,
    }


def delete_artifact(
    target_or_bundle: GlossBundle | str | Path,
    artifact_id: str,
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Delete a persisted artifact from the Gloss Object Space."""
    ctx = _resolve_space_target(target_or_bundle, work_dir=work_dir)
    guard_err = _check_readonly_crystal_guard(ctx)
    if guard_err:
        return guard_err

    adir: Path = ctx["artifacts_dir"]
    doc = _read_manifest(adir, ctx)
    items = list(doc.get("items") or [])
    found = next((x for x in items if x.get("artifact_id") == artifact_id), None)
    if not found:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ARTIFACT_NOT_FOUND",
            "summary": f"Artifact '{artifact_id}' not found in {adir}.",
            "retry_guidance": "Call list_artifacts to inspect existing artifact IDs.",
        }

    rel = str(found.get("file") or "")
    if rel:
        fp = adir / rel
        if fp.is_file():
            fp.unlink()

    doc["items"] = [x for x in items if x.get("artifact_id") != artifact_id]
    doc["updated_at"] = _now_utc()
    _write_manifest(adir, doc)

    return {
        "ok": True,
        "gate_status": "PASS",
        "scope": ctx["scope"],
        "deleted_artifact_id": artifact_id,
        "remaining_count": len(doc["items"]),
    }


def export_artifacts_bundle(
    bundle_or_path: GlossBundle | str | Path,
    *,
    work_dir: str | Path | None = None,
    max_file_bytes: int = 512_000,
) -> dict[str, Any]:
    """Package persisted artifacts (manifest + UTF-8 text contents) for Living Research Unit `.gloss.html` export."""
    res = list_artifacts(bundle_or_path, include_content=True, work_dir=work_dir)
    items_meta: list[dict[str, Any]] = []
    contents: dict[str, str] = {}
    for art in res.get("artifacts") or []:
        c = art.pop("content", None)
        aid = str(art.get("artifact_id") or "")
        if isinstance(c, str) and len(c.encode("utf-8")) <= max_file_bytes:
            contents[aid] = c
        items_meta.append(art)
    return {
        "format": "gloss-object-artifacts",
        "version": "1.0.0",
        "count": len(items_meta),
        "items": items_meta,
        "contents": contents,
    }


def inspect_space(
    target_or_bundle: GlossBundle | str | Path,
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Return a compact progressive overview of a figure or project Gloss Object Space."""
    from .inspect import inspect_bundle
    from .living_grammar import detect_capabilities, detect_figure_capabilities
    from .workspace import read_workspace

    ctx = _resolve_space_target(target_or_bundle, work_dir=work_dir)

    if ctx["scope"] == "figure":
        b: GlossBundle = ctx["bundle"]
        ins = inspect_bundle(b)
        ws = read_workspace(b, work_dir=work_dir)
        arts = list_artifacts(b, work_dir=work_dir)
        vdir = b.default_view_dir()
        views = sorted(p.stem for p in (vdir / "outputs").glob("*.svg")) if (vdir / "outputs").is_dir() else []
        pending_inbox = [r for r in (ws.get("agent_inbox") or []) if r.get("status") == "pending"]
        comments = ws.get("comments") or []
        open_comments = [c for c in comments if c.get("status", "open") == "open"]
        return {
            "ok": True,
            "gate_status": ins.get("gate_status", "PASS"),
            "scope": "figure",
            "figure_id": ctx["figure_id"],
            "crystal": {
                "path": str(b.path),
                "container_kind": b.container_kind,
                "capture_id": b.capture_id,
                "parent_capture_id": b.parent_capture_id,
                "schema_version": b.schema_version,
                "manifest_sha256": b.manifest_sha256(),
                "engine": (ins.get("page") or {}).get("engine"),
                "n_layers": len(ins.get("layers") or []),
                "n_panels": len(ins.get("panels") or []),
                "entities": [e.get("name") or e.get("entity_role") for e in (ins.get("entities") or [])],
                "alerts": ins.get("alerts") or [],
            },
            "views": views,
            "work": {
                "initialized": bool(ws.get("initialized")),
                "work_dir": ws.get("work_dir"),
                "n_focus": len(ws.get("focus") or []),
                "n_evidence": len(ws.get("evidence") or []),
                "n_hypotheses": len(ws.get("hypotheses") or []),
                "hypotheses_by_status": ws.get("hypotheses_by_status") or {},
                "n_decisions": len(ws.get("decisions") or []),
                "open_comments": len(open_comments),
                "total_comments": len(comments),
                "pending_inbox": len(pending_inbox),
            },
            "artifacts": [
                {
                    "artifact_id": a["artifact_id"],
                    "kind": a["kind"],
                    "slot": a["slot"],
                    "title": a["title"],
                    "mime_type": a["mime_type"],
                    "revision": a["revision"],
                    "stale": a["stale"],
                    "bytes": a["bytes"],
                }
                for a in (arts.get("artifacts") or [])
            ],
            "capabilities": {
                k: v
                for k, v in detect_figure_capabilities(b, work_dir=work_dir).items()
                if k in ("has_trees", "has_matrix_2d", "has_funnel_or_omitted", "has_rasters_meta", "has_epistemic_work", "primary_table", "recommended_packs")
            },
        }

    # Project-level Gloss Object Space overview
    pdir: Path = ctx["project_dir"]
    proj_arts = list_artifacts(pdir, work_dir=work_dir)
    figures: list[dict[str, Any]] = []
    bundle_paths = sorted(
        [p for p in pdir.glob("*.gloss") if p.is_dir() and (p / "asset-map.json").is_file()]
        + list(pdir.glob("*.gloss.zip"))
    )
    total_pending_inbox = 0
    total_open_comments = 0
    total_alerts = 0
    for bp in bundle_paths:
        try:
            b = load_bundle(bp)
            ins = inspect_bundle(b)
            ws = read_workspace(b)
            fa = list_artifacts(b)
            vdir = b.default_view_dir()
            vnames = sorted(p.stem for p in (vdir / "outputs").glob("*.svg")) if (vdir / "outputs").is_dir() else []
            pend = sum(1 for r in (ws.get("agent_inbox") or []) if r.get("status") == "pending")
            open_c = sum(1 for c in (ws.get("comments") or []) if c.get("status", "open") == "open")
            total_pending_inbox += pend
            total_open_comments += open_c
            total_alerts += len(ins.get("alerts") or [])
            figures.append(
                {
                    "figure_id": b.stem_path().stem,
                    "bundle_path": bp.name,
                    "capture_id": b.capture_id,
                    "engine": (ins.get("page") or {}).get("engine"),
                    "n_alerts": len(ins.get("alerts") or []),
                    "views": vnames,
                    "n_hypotheses": len(ws.get("hypotheses") or []),
                    "n_artifacts": fa["count"],
                    "open_comments": open_c,
                    "pending_inbox": pend,
                }
            )
        except Exception:
            continue

    return {
        "ok": True,
        "gate_status": "WARN" if total_alerts > 0 else "PASS",
        "scope": "project",
        "project_dir": str(pdir),
        "n_figures": len(figures),
        "total_alerts": total_alerts,
        "total_open_comments": total_open_comments,
        "total_pending_inbox": total_pending_inbox,
        "figures": figures,
        "project_artifacts": [
            {
                "artifact_id": a["artifact_id"],
                "kind": a["kind"],
                "slot": a["slot"],
                "title": a["title"],
                "revision": a["revision"],
                "bytes": a["bytes"],
            }
            for a in (proj_arts.get("artifacts") or [])
        ],
        "recommended_packs": detect_capabilities(pdir).get("recommended_packs") or [],
    }
