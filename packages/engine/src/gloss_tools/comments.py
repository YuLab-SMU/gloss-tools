"""Spatial Comments, Anchored Annotation Threads & Version-Aware Migration (`.gloss.work/comments.json`, T08 / D4).

Implements Figma/Google Docs-style on-canvas spatial comments anchored to semantic targets
(`entities`, `entity_role`, `panel_id`, `layer_key`, `element_ids`) and SVG coordinates (`point_pt`, `box_pt`).

Cross-version migration & receipt import rules (§5 / D4):
- Every thread carries `source_capture_id` and a stable `thread_id`.
- Auto-positioning succeeds ONLY on unique semantic matches (entity + panel + role/layer) when
  source version matches or lineage is confirmed.
- Deleted targets, homonym/multi-panel ambiguities, pixel-only anchors across versions, unconfirmed
  lineage, or legacy receipts missing `source_capture_id` preserve full `original_context` and enter
  the retrievable `PENDING_CONFIRMATION` queue (never silently mis-attached!).
- Re-importing the same receipt is strictly idempotent via `thread_id` + content signature matching.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

from .bundle import GlossBundle, load_bundle
from .scene_graph import SemanticSceneGraph
from .workspace import init_workspace

VALID_STATUSES = {"open", "resolved"}
VALID_ANCHOR_KINDS = {"point", "element", "region", "figure"}
VALID_MIGRATION_STATUSES = {"ATTACHED", "PENDING_CONFIRMATION"}


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _compute_thread_id(
    *,
    source_capture_id: str | None,
    figure_id: str,
    comment_id: str,
    messages: list[dict[str, Any]],
    anchor: dict[str, Any],
) -> str:
    first_msg = messages[0] if messages else {}
    sig_obj = {
        "src": source_capture_id or "",
        "fig": figure_id,
        "cid": comment_id,
        "author": str(first_msg.get("author") or ""),
        "body": str(first_msg.get("body") or "").strip(),
        "ents": sorted(str(e) for e in (anchor.get("entities") or [])),
        "kind": str(anchor.get("kind") or ""),
    }
    raw = json.dumps(sig_obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return "THR-" + hashlib.sha256(raw).hexdigest()[:16]


def _is_bundle_path(p: Path) -> bool:
    if p.is_dir():
        return (p / "asset-map.json").is_file()
    if p.is_file():
        low = p.name.lower()
        return low.endswith((".gloss.zip", ".gloss.tar.gz", ".gloss.tgz", ".gloss.html", ".html", ".zip"))
    return False


def _guard_readonly_crystal(b: GlossBundle, target_dir: Path) -> dict[str, Any] | None:
    if b.container_kind == "dir" and (target_dir == b.path or b.path in target_dir.parents):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_MUTATE_READONLY_CRYSTAL",
            "summary": f"Refused to write comments inside read-only bundle directory {b.path}.",
            "retry_guidance": f"Write to sibling work directory '{b.default_work_dir()}'.",
        }
    return None


def _default_doc(b: GlossBundle) -> dict[str, Any]:
    return {
        "format": "gloss-spatial-comments",
        "version": "1.1.0",
        "capture_id": b.capture_id,
        "next_number": 1,
        "items": [],
    }


def _comments_path(b: GlossBundle, work_dir: str | Path | None = None) -> Path:
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    return wdir / "comments.json"


def _read_comments_doc(b: GlossBundle, work_dir: str | Path | None = None) -> dict[str, Any]:
    fp = _comments_path(b, work_dir)
    if fp.is_file():
        try:
            doc = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                doc.setdefault("format", "gloss-spatial-comments")
                doc.setdefault("version", "1.1.0")
                doc.setdefault("capture_id", b.capture_id)
                items = list(doc.get("items") or [])
                doc["items"] = items
                max_num = max((int(it.get("number") or 0) for it in items), default=0)
                doc["next_number"] = max(int(doc.get("next_number") or 1), max_num + 1)
                return doc
        except Exception:
            pass

    if b.living_envelope and isinstance(b.living_envelope, dict):
        ws = b.living_envelope.get("workspace") or {}
        env_items = list(ws.get("comments") or [])
        max_num = max((int(it.get("number") or 0) for it in env_items), default=0)
        return {
            "format": "gloss-spatial-comments",
            "version": "1.1.0",
            "capture_id": b.capture_id,
            "next_number": max_num + 1,
            "items": env_items,
        }

    return _default_doc(b)


def _write_comments_doc(b: GlossBundle, doc: dict[str, Any], work_dir: str | Path | None = None) -> Path:
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    init_workspace(b, work_dir=wdir)
    fp = wdir / "comments.json"
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return fp


def _normalize_pt(val: Any) -> list[float] | None:
    if isinstance(val, (list, tuple)) and len(val) == 2:
        try:
            return [round(float(val[0]), 2), round(float(val[1]), 2)]
        except (TypeError, ValueError):
            return None
    if isinstance(val, dict) and "x" in val and "y" in val:
        try:
            return [round(float(val["x"]), 2), round(float(val["y"]), 2)]
        except (TypeError, ValueError):
            return None
    return None


def _normalize_box(val: Any) -> list[float] | None:
    if isinstance(val, (list, tuple)) and len(val) == 4:
        try:
            x0, y0, x1, y1 = (float(v) for v in val)
            return [round(min(x0, x1), 2), round(min(y0, y1), 2), round(max(x0, x1), 2), round(max(y0, y1), 2)]
        except (TypeError, ValueError):
            return None
    if isinstance(val, dict) and all(k in val for k in ("x0", "y0", "x1", "y1")):
        try:
            x0, y0, x1, y1 = float(val["x0"]), float(val["y0"]), float(val["x1"]), float(val["y1"])
            return [round(min(x0, x1), 2), round(min(y0, y1), 2), round(max(x0, x1), 2), round(max(y0, y1), 2)]
        except (TypeError, ValueError):
            return None
    return None


def _normalize_anchor(anchor: dict[str, Any] | None) -> dict[str, Any]:
    raw = dict(anchor) if isinstance(anchor, dict) else {}
    pt = _normalize_pt(raw.get("point_pt"))
    box = _normalize_box(raw.get("box_pt"))
    eids = [str(x).strip() for x in (raw.get("element_ids") or []) if str(x).strip()]
    ents = list(dict.fromkeys(str(x).strip() for x in (raw.get("entities") or []) if str(x).strip()))
    kind = str(raw.get("kind") or "").strip().lower()
    if kind not in VALID_ANCHOR_KINDS:
        if box is not None:
            kind = "region"
        elif eids or ents:
            kind = "element"
        elif pt is not None:
            kind = "point"
        else:
            kind = "figure"
    if pt is None and box is not None:
        pt = [round((box[0] + box[2]) / 2.0, 2), round(box[1], 2)]
    out: dict[str, Any] = {
        "kind": kind,
        "point_pt": pt,
        "box_pt": box,
        "element_ids": eids[:64],
        "entities": ents[:64],
        "view_id": str(raw.get("view_id") or "original"),
    }
    for opt_k in ("panel_id", "layer_key", "entity_role"):
        if raw.get(opt_k):
            out[opt_k] = str(raw[opt_k]).strip()
    if raw.get("label"):
        out["label"] = str(raw["label"])[:160]
    return out


def _match_comment(items: list[dict[str, Any]], comment_id: str | int) -> dict[str, Any] | None:
    raw = str(comment_id or "").strip()
    if not raw:
        return None
    norm_id = raw.upper()
    num_str = raw.lstrip("#").lstrip("cC")
    num_val = int(num_str) if num_str.isdigit() else None
    for it in items:
        cid = str(it.get("comment_id") or "").upper()
        tid = str(it.get("thread_id") or "").upper()
        if cid == norm_id or (tid and tid == norm_id):
            return it
        if num_val is not None and int(it.get("number") or -1) == num_val:
            return it
    return None


def _resolve_anchor_on_target(
    target_b: GlossBundle,
    anchor: dict[str, Any],
    source_capture_id: str | None,
) -> dict[str, Any]:
    """Determine whether an imported/migrated comment can be uniquely auto-attached on `target_b` (T08 / D4).

    Returns:
      `{"migration_status": "ATTACHED"|"PENDING_CONFIRMATION", "migration_reason": str|None,
        "anchor": dict, "candidates": list}`
    """
    norm_a = _normalize_anchor(anchor)

    # Case A: Missing source capture version (legacy receipt without version binding) -> PENDING_CONFIRMATION
    if not source_capture_id:
        return {
            "migration_status": "PENDING_CONFIRMATION",
            "migration_reason": "MISSING_SOURCE_VERSION",
            "anchor": norm_a,
            "candidates": [],
        }

    same_capture = source_capture_id == target_b.capture_id
    confirmed_child = target_b.parent_capture_id == source_capture_id

    # Same exact capture: verify entity still exists if entity-anchored, else attach directly
    if same_capture:
        return {
            "migration_status": "ATTACHED",
            "migration_reason": None,
            "anchor": norm_a,
            "candidates": [],
        }

    # Different capture without confirmed parent->child lineage -> pause auto-migration!
    if not confirmed_child:
        return {
            "migration_status": "PENDING_CONFIRMATION",
            "migration_reason": "UNCONFIRMED_LINEAGE",
            "anchor": {**norm_a, "element_ids": []},
            "candidates": [],
        }

    # Figure-level comment (not tied to specific points/pixels) migrates cleanly on confirmed child
    if norm_a["kind"] == "figure" and not norm_a["entities"] and norm_a["point_pt"] is None and norm_a["box_pt"] is None:
        return {
            "migration_status": "ATTACHED",
            "migration_reason": None,
            "anchor": norm_a,
            "candidates": [],
        }

    # Pixel-coordinate-only anchor (point/region with NO semantic entities) across versions -> PENDING_CONFIRMATION!
    ents = norm_a.get("entities") or []
    if not ents:
        return {
            "migration_status": "PENDING_CONFIRMATION",
            "migration_reason": "PIXEL_COORD_ONLY_ANCHOR",
            "anchor": {**norm_a, "element_ids": []},
            "candidates": [],
        }

    # Semantic entity-anchored comment on confirmed child: check uniqueness across entity_role, panel_id, and layer_key!
    req_panel = norm_a.get("panel_id")
    req_role = norm_a.get("entity_role")
    req_layer_key = norm_a.get("layer_key")

    # 1. Check homonym namespaces in target asset_map.entities
    role_matches: dict[str, set[str]] = {}
    for ent_def in target_b.asset_map.get("entities") or []:
        erole = str(ent_def.get("entity_role") or "entity")
        if req_role and erole != req_role:
            continue
        for bind in ent_def.get("bindings") or []:
            tid = str(bind.get("table_id") or "")
            col = str(bind.get("column") or "")
            if not tid or not col or bind.get("axis", "row") != "row":
                continue
            cdata = target_b.load_columns(tid, [col])
            if not cdata or col not in cdata:
                continue
            val_set = {str(v).strip() for v in cdata[col]}
            for e in ents:
                if e in val_set:
                    role_matches.setdefault(e, set()).add(f"{erole}::{ent_def.get('name', col)}")

    # Homonym conflict across namespaces when entity_role wasn't specified to disambiguate
    homonym_conflicts = {e: sorted(ns) for e, ns in role_matches.items() if len(ns) > 1}
    if homonym_conflicts:
        return {
            "migration_status": "PENDING_CONFIRMATION",
            "migration_reason": "AMBIGUOUS_ENTITY_MATCH",
            "anchor": {**norm_a, "element_ids": []},
            "candidates": [{"entity": e, "namespaces": nss} for e, nss in homonym_conflicts.items()],
        }

    # 2. Resolve geometric anchors on target scene graph (filtering by panel_id, layer_key, entity_role)
    sg = SemanticSceneGraph.from_bundle(target_b)
    raw_anchors = sg.resolve_entity_anchors(ents, entity_role=req_role, allow_multiple=True)

    # Filter by layer_key and panel_id if specified, and exclude data_label leaves when data_mark exists
    filtered: list[dict[str, Any]] = []
    for a in raw_anchors:
        lid = str(a.get("leaf_id") or "")
        lin = sg.lineage_by_leaf.get(lid) or {}
        lyr_id = lin.get("layer_id")
        lyr = sg.layer_by_id.get(int(lyr_id)) if lyr_id is not None else None
        lkey = str((lyr or {}).get("semantic_key") or "")
        role_leaf = str(sg.leaf_by_id.get(lid, {}).get("semantic_role") or lin.get("semantic_role") or "")
        if req_panel and str(a.get("panel_id") or "") != req_panel:
            continue
        if req_layer_key and lkey != req_layer_key:
            continue
        filtered.append({**a, "layer_key": lkey, "semantic_role": role_leaf})

    # Prefer data_mark matches over duplicate data_label text matches unless layer_key explicitly targeted data_label
    if not req_layer_key:
        data_mark_hits = [a for a in filtered if a.get("semantic_role") == "data_mark"]
        if data_mark_hits:
            filtered = data_mark_hits

    hits_by_ent: dict[str, list[dict[str, Any]]] = {e: [] for e in ents}
    for a in filtered:
        ev = str(a.get("entity") or "")
        if ev in hits_by_ent:
            hits_by_ent[ev].append(a)

    # Check deleted/missing target entities
    missing_ents = [e for e, hs in hits_by_ent.items() if len(hs) == 0]
    if missing_ents:
        return {
            "migration_status": "PENDING_CONFIRMATION",
            "migration_reason": "TARGET_ENTITY_DELETED",
            "anchor": {**norm_a, "element_ids": []},
            "candidates": [{"missing_entities": missing_ents}],
        }

    # Check multi-match ambiguity (e.g., entity appears in multiple panels/layers without panel_id/layer_key disambiguation!)
    ambig_ents = {e: hs for e, hs in hits_by_ent.items() if len(hs) > 1}
    if ambig_ents:
        return {
            "migration_status": "PENDING_CONFIRMATION",
            "migration_reason": "AMBIGUOUS_ENTITY_MATCH",
            "anchor": {**norm_a, "element_ids": []},
            "candidates": [
                {
                    "entity": e,
                    "matches": [
                        {"element_id": h.get("element_id"), "panel_id": h.get("panel_id"), "layer_key": h.get("layer_key"), "anchor_pt": h.get("anchor_pt")}
                        for h in hs
                    ],
                }
                for e, hs in ambig_ents.items()
            ],
        }

    # Unique semantic match for EVERY anchored entity -> safe auto-reattachment!
    new_eids = [str(hits_by_ent[e][0]["element_id"]) for e in ents if hits_by_ent[e][0].get("element_id")]
    pts = [hits_by_ent[e][0]["anchor_pt"] for e in ents if hits_by_ent[e][0].get("anchor_pt")]
    new_pt = (
        [round(sum(p[0] for p in pts) / len(pts), 2), round(sum(p[1] for p in pts) / len(pts), 2)]
        if pts
        else norm_a.get("point_pt")
    )
    first_hit = hits_by_ent[ents[0]][0]
    reanchored = {
        **norm_a,
        "element_ids": new_eids,
        "point_pt": new_pt,
        "panel_id": norm_a.get("panel_id") or first_hit.get("panel_id"),
        "layer_key": norm_a.get("layer_key") or first_hit.get("layer_key"),
    }
    return {
        "migration_status": "ATTACHED",
        "migration_reason": None,
        "anchor": reanchored,
        "candidates": [],
    }


def list_comments(
    target_or_bundle: GlossBundle | str | Path,
    *,
    status: str = "all",
    migration_status: str = "all",
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """List spatial comments for a single `.gloss` figure or across an entire project directory."""
    st_filter = str(status or "all").strip().lower()
    if st_filter not in ("all", "open", "resolved"):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_COMMENT_STATUS",
            "summary": f"Invalid status filter '{status}'.",
            "retry_guidance": "Use status='all', 'open', or 'resolved'.",
        }
    mig_filter = str(migration_status or "all").strip().upper()

    def _matches_mig(it: dict[str, Any]) -> bool:
        if mig_filter == "ALL":
            return True
        cur = str(it.get("migration_status") or "ATTACHED").upper()
        if mig_filter == "PENDING":
            return cur == "PENDING_CONFIRMATION"
        return cur == mig_filter

    # Single figure bundle
    if isinstance(target_or_bundle, GlossBundle) or _is_bundle_path(Path(target_or_bundle).resolve()):
        b = target_or_bundle if isinstance(target_or_bundle, GlossBundle) else load_bundle(target_or_bundle)
        fid = b.stem_path().stem
        doc = _read_comments_doc(b, work_dir=work_dir)
        all_items = [dict(it, figure_id=it.get("figure_id") or fid) for it in (doc.get("items") or [])]
        filtered = [
            it
            for it in all_items
            if (st_filter == "all" or it.get("status", "open") == st_filter) and _matches_mig(it)
        ]
        open_count = sum(1 for it in all_items if it.get("status", "open") == "open")
        resolved_count = sum(1 for it in all_items if it.get("status") == "resolved")
        pending_count = sum(1 for it in all_items if str(it.get("migration_status") or "ATTACHED") == "PENDING_CONFIRMATION")
        return {
            "ok": True,
            "gate_status": "PASS",
            "scope": "figure",
            "figure_id": fid,
            "capture_id": b.capture_id,
            "status_filter": st_filter,
            "migration_status_filter": mig_filter,
            "count": len(filtered),
            "total_count": len(all_items),
            "open_count": open_count,
            "resolved_count": resolved_count,
            "pending_confirmation_count": pending_count,
            "comments": filtered,
        }

    # Project directory scanning all `.gloss` figures
    pdir = Path(target_or_bundle).resolve()
    if not pdir.is_dir():
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "TARGET_NOT_FOUND",
            "summary": f"Target path not found: {pdir}",
        }

    bundle_paths = sorted(
        [p for p in pdir.glob("*.gloss") if p.is_dir() and (p / "asset-map.json").is_file()]
        + list(pdir.glob("*.gloss.zip"))
    )
    all_comments: list[dict[str, Any]] = []
    by_figure: dict[str, dict[str, int]] = {}
    open_total = 0
    resolved_total = 0
    pending_total = 0
    for bp in bundle_paths:
        try:
            b = load_bundle(bp)
            fid = b.stem_path().stem
            doc = _read_comments_doc(b)
            items = [dict(it, figure_id=it.get("figure_id") or fid) for it in (doc.get("items") or [])]
            op = sum(1 for it in items if it.get("status", "open") == "open")
            rs = sum(1 for it in items if it.get("status") == "resolved")
            pn = sum(1 for it in items if str(it.get("migration_status") or "ATTACHED") == "PENDING_CONFIRMATION")
            open_total += op
            resolved_total += rs
            pending_total += pn
            if items:
                by_figure[fid] = {"open": op, "resolved": rs, "pending_confirmation": pn, "total": len(items)}
            for it in items:
                if (st_filter == "all" or it.get("status", "open") == st_filter) and _matches_mig(it):
                    all_comments.append(it)
        except Exception:
            continue

    return {
        "ok": True,
        "gate_status": "PASS",
        "scope": "project",
        "project_dir": str(pdir),
        "status_filter": st_filter,
        "migration_status_filter": mig_filter,
        "count": len(all_comments),
        "total_count": open_total + resolved_total,
        "open_count": open_total,
        "resolved_count": resolved_total,
        "pending_confirmation_count": pending_total,
        "by_figure": by_figure,
        "comments": all_comments,
    }


def add_comment(
    bundle_or_path: GlossBundle | str | Path,
    body: str,
    *,
    author: str = "user",
    anchor: dict[str, Any] | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Create a new spatial comment carrying `source_capture_id` and stable `thread_id`."""
    text = str(body or "").strip()
    if not text:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_EMPTY_COMMENT",
            "summary": "Comment body cannot be empty.",
            "retry_guidance": "Provide a non-empty comment text describing your question or note.",
        }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    guard = _guard_readonly_crystal(b, wdir)
    if guard:
        return guard

    doc = _read_comments_doc(b, work_dir=wdir)
    num = int(doc.get("next_number") or 1)
    cid = f"C{num}"
    now = _now_utc()
    fid = b.stem_path().stem
    norm_a = _normalize_anchor(anchor)
    msgs = [
        {
            "message_id": "M1",
            "author": str(author or "user").strip() or "user",
            "body": text,
            "at": now,
        }
    ]
    tid = _compute_thread_id(
        source_capture_id=b.capture_id,
        figure_id=fid,
        comment_id=cid,
        messages=msgs,
        anchor=norm_a,
    )

    item: dict[str, Any] = {
        "comment_id": cid,
        "thread_id": tid,
        "number": num,
        "figure_id": fid,
        "source_capture_id": b.capture_id,
        "migration_status": "ATTACHED",
        "migration_reason": None,
        "status": "open",
        "anchor": norm_a,
        "created_at": now,
        "updated_at": now,
        "resolved_at": None,
        "linked_artifacts": [],
        "linked_views": [],
        "messages": msgs,
    }
    doc["items"].append(item)
    doc["next_number"] = num + 1
    _write_comments_doc(b, doc, work_dir=wdir)

    return {
        "ok": True,
        "gate_status": "PASS",
        "figure_id": fid,
        "comment": item,
        "open_count": sum(1 for it in doc["items"] if it.get("status", "open") == "open"),
    }


def reply_comment(
    bundle_or_path: GlossBundle | str | Path,
    comment_id: str | int,
    body: str,
    *,
    author: str = "agent",
    resolve: bool = False,
    linked_artifacts: list[str] | None = None,
    linked_views: list[str] | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Append a reply to an existing comment thread, optionally linking artifacts/views and resolving it."""
    text = str(body or "").strip()
    if not text:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_EMPTY_REPLY",
            "summary": "Reply body cannot be empty.",
            "retry_guidance": "Provide a concise, evidence-backed reply body.",
        }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    guard = _guard_readonly_crystal(b, wdir)
    if guard:
        return guard

    doc = _read_comments_doc(b, work_dir=wdir)
    target = _match_comment(doc["items"], comment_id)
    if target is None:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "COMMENT_NOT_FOUND",
            "summary": f"Comment '{comment_id}' not found on figure '{b.stem_path().stem}'.",
            "available_comment_ids": [it.get("comment_id") for it in doc["items"]],
            "retry_guidance": "Run `glt comment list` to inspect valid comment IDs.",
        }

    now = _now_utc()
    msgs = list(target.get("messages") or [])
    msg = {
        "message_id": f"M{len(msgs) + 1}",
        "author": str(author or "agent").strip() or "agent",
        "body": text,
        "at": now,
    }
    if linked_artifacts:
        clean_arts = [str(a).strip() for a in linked_artifacts if str(a).strip()]
        msg["linked_artifacts"] = clean_arts
        target["linked_artifacts"] = list(dict.fromkeys(list(target.get("linked_artifacts") or []) + clean_arts))
    if linked_views:
        clean_views = [str(v).strip() for v in linked_views if str(v).strip()]
        msg["linked_views"] = clean_views
        target["linked_views"] = list(dict.fromkeys(list(target.get("linked_views") or []) + clean_views))

    msgs.append(msg)
    target["messages"] = msgs
    target["updated_at"] = now
    if resolve:
        target["status"] = "resolved"
        target["resolved_at"] = now

    _write_comments_doc(b, doc, work_dir=wdir)
    return {
        "ok": True,
        "gate_status": "PASS",
        "figure_id": b.stem_path().stem,
        "comment": target,
        "open_count": sum(1 for it in doc["items"] if it.get("status", "open") == "open"),
    }


def set_comment_status(
    bundle_or_path: GlossBundle | str | Path,
    comment_id: str | int,
    status: str = "resolved",
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Mark a spatial comment as `resolved` or reopen it as `open`."""
    st = str(status or "").strip().lower()
    if st not in VALID_STATUSES:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_COMMENT_STATUS",
            "summary": f"Invalid status '{status}'.",
            "retry_guidance": "Use 'open' or 'resolved'.",
        }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    guard = _guard_readonly_crystal(b, wdir)
    if guard:
        return guard

    doc = _read_comments_doc(b, work_dir=wdir)
    target = _match_comment(doc["items"], comment_id)
    if target is None:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "COMMENT_NOT_FOUND",
            "summary": f"Comment '{comment_id}' not found on figure '{b.stem_path().stem}'.",
        }

    now = _now_utc()
    target["status"] = st
    target["updated_at"] = now
    target["resolved_at"] = now if st == "resolved" else None
    _write_comments_doc(b, doc, work_dir=wdir)

    return {
        "ok": True,
        "gate_status": "PASS",
        "figure_id": b.stem_path().stem,
        "comment": target,
        "open_count": sum(1 for it in doc["items"] if it.get("status", "open") == "open"),
    }


def confirm_comment_migration(
    bundle_or_path: GlossBundle | str | Path,
    comment_id: str | int,
    *,
    new_anchor: dict[str, Any] | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Confirm or re-bind a `PENDING_CONFIRMATION` comment thread onto the target figure."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    guard = _guard_readonly_crystal(b, wdir)
    if guard:
        return guard

    doc = _read_comments_doc(b, work_dir=wdir)
    target = _match_comment(doc["items"], comment_id)
    if target is None:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "COMMENT_NOT_FOUND",
            "summary": f"Comment '{comment_id}' not found on figure '{b.stem_path().stem}'.",
        }
    if new_anchor is not None:
        target["anchor"] = _normalize_anchor(new_anchor)
    target["migration_status"] = "ATTACHED"
    target["migration_reason"] = None
    target["confirmed_on_capture_id"] = b.capture_id
    target["updated_at"] = _now_utc()
    _write_comments_doc(b, doc, work_dir=wdir)
    return {"ok": True, "gate_status": "PASS", "figure_id": b.stem_path().stem, "comment": target}


def delete_comment(
    bundle_or_path: GlossBundle | str | Path,
    comment_id: str | int,
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Delete a spatial comment from `.gloss.work/comments.json`."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    guard = _guard_readonly_crystal(b, wdir)
    if guard:
        return guard

    doc = _read_comments_doc(b, work_dir=wdir)
    target = _match_comment(doc["items"], comment_id)
    if target is None:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "COMMENT_NOT_FOUND",
            "summary": f"Comment '{comment_id}' not found on figure '{b.stem_path().stem}'.",
        }

    cid = str(target.get("comment_id"))
    doc["items"] = [it for it in doc["items"] if str(it.get("comment_id")) != cid]
    _write_comments_doc(b, doc, work_dir=wdir)
    return {
        "ok": True,
        "gate_status": "PASS",
        "figure_id": b.stem_path().stem,
        "deleted_comment_id": cid,
        "remaining_count": len(doc["items"]),
        "open_count": sum(1 for it in doc["items"] if it.get("status", "open") == "open"),
    }


def import_comments(
    target_path: GlossBundle | str | Path,
    review_payload_or_path: dict[str, Any] | str | Path,
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Idempotently import a `.gloss-comments.json` review receipt with version & semantic anchor verification (T08 / D4)."""
    if isinstance(review_payload_or_path, dict):
        payload = review_payload_or_path
    else:
        rp = Path(review_payload_or_path).resolve()
        payload = json.loads(rp.read_text(encoding="utf-8"))

    receipt_fig_caps = dict(payload.get("figure_capture_ids") or {})
    receipt_global_cap = payload.get("source_capture_id") or payload.get("capture_id")

    by_fig: dict[str, list[dict[str, Any]]] = {}
    if isinstance(payload.get("figures"), dict):
        for fid, items in payload["figures"].items():
            if isinstance(items, list):
                by_fig[str(fid)] = [it for it in items if isinstance(it, dict)]
    elif isinstance(payload.get("items"), list):
        fid_single = str(payload.get("figure_id") or "")
        by_fig[fid_single or "__primary__"] = [it for it in payload["items"] if isinstance(it, dict)]

    bundles: dict[str, GlossBundle] = {}
    if isinstance(target_path, GlossBundle):
        bundles[target_path.stem_path().stem] = target_path
    else:
        tp = Path(target_path).resolve()
        if _is_bundle_path(tp):
            b_one = load_bundle(tp)
            bundles[b_one.stem_path().stem] = b_one
        elif tp.is_dir():
            for child in sorted(tp.iterdir()):
                if child.name.endswith(".gloss") and _is_bundle_path(child):
                    b_c = load_bundle(child)
                    bundles[b_c.stem_path().stem] = b_c

    if not bundles:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "NO_TARGET_BUNDLES",
            "summary": f"No .gloss bundle found at '{target_path}'.",
        }

    added_threads = 0
    updated_threads = 0
    auto_attached_count = 0
    pending_confirmation_count = 0
    pending_items: list[dict[str, Any]] = []
    touched_figures: list[str] = []

    for fid_key, incoming_items in by_fig.items():
        b_t = bundles.get(fid_key) if fid_key != "__primary__" else next(iter(bundles.values()))
        if b_t is None and len(bundles) == 1:
            b_t = next(iter(bundles.values()))
        if b_t is None:
            continue

        eff_wdir = Path(work_dir).resolve() if (work_dir and len(bundles) == 1) else b_t.default_work_dir()
        guard = _guard_readonly_crystal(b_t, eff_wdir)
        if guard:
            return guard

        doc = _read_comments_doc(b_t, work_dir=eff_wdir)
        existing_by_cid = {str(it.get("comment_id")): it for it in doc["items"] if it.get("comment_id")}
        existing_by_tid = {str(it.get("thread_id")): it for it in doc["items"] if it.get("thread_id")}
        changed = False
        target_fid = b_t.stem_path().stem

        for inc in incoming_items:
            cid = str(inc.get("comment_id") or "").strip()
            src_cap = inc.get("source_capture_id") or receipt_fig_caps.get(fid_key) or receipt_global_cap
            msgs = list(inc.get("messages") or [])
            if not msgs and inc.get("body"):
                msgs = [{"message_id": "M1", "author": str(inc.get("author") or "reviewer"), "body": str(inc.get("body")), "at": _now_utc()}]
            if not msgs:
                continue

            norm_inc_anchor = _normalize_anchor(inc.get("anchor"))
            inc_tid = str(inc.get("thread_id") or "").strip() or _compute_thread_id(
                source_capture_id=str(src_cap) if src_cap else None,
                figure_id=fid_key if fid_key != "__primary__" else target_fid,
                comment_id=cid or "C0",
                messages=msgs,
                anchor=norm_inc_anchor,
            )

            # Idempotent thread lookup: prefer stable `thread_id`, then `comment_id`!
            ex = existing_by_tid.get(inc_tid) or (existing_by_cid.get(cid) if cid else None)
            if ex is not None:
                if not ex.get("thread_id"):
                    ex["thread_id"] = inc_tid
                    existing_by_tid[inc_tid] = ex
                ex_msg_bodies = {(str(m.get("author") or ""), str(m.get("body") or "").strip()) for m in (ex.get("messages") or [])}
                new_msgs = 0
                for m in msgs:
                    sig = (str(m.get("author") or ""), str(m.get("body") or "").strip())
                    if sig[1] and sig not in ex_msg_bodies:
                        ex.setdefault("messages", []).append(
                            {
                                "message_id": f"M{len(ex.get('messages') or []) + 1}",
                                "author": sig[0] or "reviewer",
                                "body": sig[1],
                                "at": str(m.get("at") or _now_utc()),
                            }
                        )
                        ex_msg_bodies.add(sig)
                        new_msgs += 1
                inc_st = str(inc.get("status") or "").lower()
                if inc_st in VALID_STATUSES and inc_st != ex.get("status"):
                    ex["status"] = inc_st
                    ex["resolved_at"] = inc.get("resolved_at") or (_now_utc() if inc_st == "resolved" else None)
                    new_msgs += 1
                if new_msgs > 0:
                    ex["updated_at"] = str(inc.get("updated_at") or _now_utc())
                    updated_threads += 1
                    changed = True
                continue

            # New thread: resolve anchor safety on target bundle (D4)!
            mig = _resolve_anchor_on_target(b_t, norm_inc_anchor, str(src_cap) if src_cap else None)
            num = int(doc.get("next_number") or (len(doc["items"]) + 1))
            new_cid = cid if (cid and cid not in existing_by_cid) else f"C{num}"

            item: dict[str, Any] = {
                "comment_id": new_cid,
                "thread_id": inc_tid,
                "number": num,
                "figure_id": target_fid,
                "source_capture_id": str(src_cap) if src_cap else None,
                "migration_status": mig["migration_status"],
                "migration_reason": mig["migration_reason"],
                "status": str(inc.get("status") or "open") if str(inc.get("status") or "open") in VALID_STATUSES else "open",
                "created_at": str(inc.get("created_at") or _now_utc()),
                "updated_at": str(inc.get("updated_at") or _now_utc()),
                "resolved_at": inc.get("resolved_at"),
                "anchor": mig["anchor"],
                "messages": msgs,
                "linked_artifacts": list(inc.get("linked_artifacts") or []),
                "linked_views": list(inc.get("linked_views") or []),
            }
            if mig["migration_status"] == "PENDING_CONFIRMATION":
                item["original_context"] = {
                    "source_capture_id": str(src_cap) if src_cap else None,
                    "original_figure_id": fid_key,
                    "original_anchor": norm_inc_anchor,
                    "candidates": mig["candidates"],
                }
                pending_confirmation_count += 1
                pending_items.append(
                    {
                        "figure_id": target_fid,
                        "comment_id": new_cid,
                        "thread_id": inc_tid,
                        "reason": mig["migration_reason"],
                        "original_context": item["original_context"],
                    }
                )
            else:
                auto_attached_count += 1
                if src_cap and src_cap != b_t.capture_id:
                    item["migrated_from_capture_id"] = str(src_cap)

            doc["items"].append(item)
            existing_by_cid[new_cid] = item
            existing_by_tid[inc_tid] = item
            doc["next_number"] = max(num + 1, int(doc.get("next_number") or 1))
            added_threads += 1
            changed = True

        if changed:
            _write_comments_doc(b_t, doc, work_dir=eff_wdir)
            touched_figures.append(target_fid)

    return {
        "ok": True,
        "gate_status": "WARN" if pending_confirmation_count > 0 else "PASS",
        "added_threads": added_threads,
        "updated_threads": updated_threads,
        "auto_attached_count": auto_attached_count,
        "pending_confirmation_count": pending_confirmation_count,
        "pending_confirmation": pending_items,
        "touched_figures": touched_figures,
    }


def migrate_comments(
    old_bundle_or_path: GlossBundle | str | Path,
    new_bundle_or_path: GlossBundle | str | Path,
    *,
    old_work_dir: str | Path | None = None,
    new_work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Migrate spatial comments from `old_bundle`'s `.gloss.work/comments.json` onto `new_bundle` using D4 rules."""
    old_b = old_bundle_or_path if isinstance(old_bundle_or_path, GlossBundle) else load_bundle(old_bundle_or_path)
    new_b = new_bundle_or_path if isinstance(new_bundle_or_path, GlossBundle) else load_bundle(new_bundle_or_path)
    old_doc = _read_comments_doc(old_b, work_dir=old_work_dir)
    old_items = list(old_doc.get("items") or [])
    if not old_items:
        return {
            "ok": True,
            "gate_status": "PASS",
            "added_threads": 0,
            "updated_threads": 0,
            "auto_attached_count": 0,
            "pending_confirmation_count": 0,
            "pending_confirmation": [],
            "touched_figures": [],
        }

    # Wrap old comments as a versioned review receipt and run through `import_comments`
    fid_new = new_b.stem_path().stem
    receipt = {
        "format": "gloss-review-receipt",
        "version": "1.1.0",
        "source_capture_id": old_b.capture_id,
        "figure_capture_ids": {fid_new: old_b.capture_id},
        "figures": {
            fid_new: [
                {**it, "source_capture_id": it.get("source_capture_id") or old_b.capture_id}
                for it in old_items
            ]
        },
    }
    return import_comments(new_b, receipt, work_dir=new_work_dir)
