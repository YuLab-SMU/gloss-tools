"""Spatial Comments & Anchored Annotation Threads (`.gloss.work/comments.json`).

Implements Figma/Google Docs-style on-canvas spatial comments anchored to exact SVG
coordinates (`point_pt`), marquee regions (`box_pt`), or specific elements/entities
(`element_ids`, `entities`). Users place comments directly on figures in the Gloss
Main Container and ask their Agent (in their main chat window) to read, reply to,
and resolve them via CLI (`glt comment`) or MCP (`gloss_comments`).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from .bundle import GlossBundle, load_bundle
from .workspace import init_workspace

VALID_STATUSES = {"open", "resolved"}
VALID_ANCHOR_KINDS = {"point", "element", "region", "figure"}


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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
        "version": "1.0.0",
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
                doc.setdefault("version", "1.0.0")
                doc.setdefault("capture_id", b.capture_id)
                items = list(doc.get("items") or [])
                doc["items"] = items
                max_num = max((int(it.get("number") or 0) for it in items), default=0)
                doc["next_number"] = max(int(doc.get("next_number") or 1), max_num + 1)
                return doc
        except Exception:
            pass

    # Offline `.gloss.html` read fallback
    if b.living_envelope and isinstance(b.living_envelope, dict):
        ws = b.living_envelope.get("workspace") or {}
        env_items = list(ws.get("comments") or [])
        max_num = max((int(it.get("number") or 0) for it in env_items), default=0)
        return {
            "format": "gloss-spatial-comments",
            "version": "1.0.0",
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
        if cid == norm_id:
            return it
        if num_val is not None and int(it.get("number") or -1) == num_val:
            return it
    return None


def list_comments(
    target_or_bundle: GlossBundle | str | Path,
    *,
    status: str = "all",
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

    # Single figure bundle
    if isinstance(target_or_bundle, GlossBundle) or _is_bundle_path(Path(target_or_bundle).resolve()):
        b = target_or_bundle if isinstance(target_or_bundle, GlossBundle) else load_bundle(target_or_bundle)
        fid = b.stem_path().stem
        doc = _read_comments_doc(b, work_dir=work_dir)
        all_items = [dict(it, figure_id=it.get("figure_id") or fid) for it in (doc.get("items") or [])]
        filtered = [it for it in all_items if st_filter == "all" or it.get("status", "open") == st_filter]
        open_count = sum(1 for it in all_items if it.get("status", "open") == "open")
        resolved_count = sum(1 for it in all_items if it.get("status") == "resolved")
        return {
            "ok": True,
            "gate_status": "PASS",
            "scope": "figure",
            "figure_id": fid,
            "capture_id": b.capture_id,
            "status_filter": st_filter,
            "count": len(filtered),
            "total_count": len(all_items),
            "open_count": open_count,
            "resolved_count": resolved_count,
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
    for bp in bundle_paths:
        try:
            b = load_bundle(bp)
            fid = b.stem_path().stem
            doc = _read_comments_doc(b)
            items = [dict(it, figure_id=it.get("figure_id") or fid) for it in (doc.get("items") or [])]
            op = sum(1 for it in items if it.get("status", "open") == "open")
            rs = sum(1 for it in items if it.get("status") == "resolved")
            open_total += op
            resolved_total += rs
            if items:
                by_figure[fid] = {"open": op, "resolved": rs, "total": len(items)}
            for it in items:
                if st_filter == "all" or it.get("status", "open") == st_filter:
                    all_comments.append(it)
        except Exception:
            continue

    return {
        "ok": True,
        "gate_status": "PASS",
        "scope": "project",
        "project_dir": str(pdir),
        "status_filter": st_filter,
        "count": len(all_comments),
        "total_count": open_total + resolved_total,
        "open_count": open_total,
        "resolved_count": resolved_total,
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
    """Create a new spatial comment anchored to a point, region, element(s), or figure."""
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

    item: dict[str, Any] = {
        "comment_id": cid,
        "number": num,
        "figure_id": fid,
        "status": "open",
        "anchor": _normalize_anchor(anchor),
        "created_at": now,
        "updated_at": now,
        "resolved_at": None,
        "linked_artifacts": [],
        "linked_views": [],
        "messages": [
            {
                "message_id": "M1",
                "author": str(author or "user").strip() or "user",
                "body": text,
                "at": now,
            }
        ],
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
    """Idempotently merge a lightweight `.gloss-comments.json` review receipt into `.gloss.work/comments.json`."""
    if isinstance(review_payload_or_path, dict):
        payload = review_payload_or_path
    else:
        rp = Path(review_payload_or_path).resolve()
        payload = json.loads(rp.read_text(encoding="utf-8"))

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
        existing_by_id = {str(it.get("comment_id")): it for it in doc["items"]}
        changed = False

        for inc in incoming_items:
            cid = str(inc.get("comment_id") or "").strip()
            if cid and cid in existing_by_id:
                ex = existing_by_id[cid]
                ex_msg_bodies = {(str(m.get("author") or ""), str(m.get("body") or "").strip()) for m in (ex.get("messages") or [])}
                new_msgs = 0
                for m in inc.get("messages") or []:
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
            else:
                num = int(doc.get("next_number") or (len(doc["items"]) + 1))
                new_cid = cid if (cid and cid not in existing_by_id) else f"C{num}"
                msgs = list(inc.get("messages") or [])
                if not msgs and inc.get("body"):
                    msgs = [{"message_id": "M1", "author": str(inc.get("author") or "reviewer"), "body": str(inc.get("body")), "at": _now_utc()}]
                if not msgs:
                    continue
                item = {
                    "comment_id": new_cid,
                    "number": num,
                    "figure_id": b_t.stem_path().stem,
                    "status": str(inc.get("status") or "open") if str(inc.get("status") or "open") in VALID_STATUSES else "open",
                    "created_at": str(inc.get("created_at") or _now_utc()),
                    "updated_at": str(inc.get("updated_at") or _now_utc()),
                    "resolved_at": inc.get("resolved_at"),
                    "anchor": _normalize_anchor(inc.get("anchor")),
                    "messages": msgs,
                    "linked_artifacts": list(inc.get("linked_artifacts") or []),
                    "linked_views": list(inc.get("linked_views") or []),
                }
                doc["items"].append(item)
                existing_by_id[new_cid] = item
                doc["next_number"] = max(num + 1, int(doc.get("next_number") or 1))
                added_threads += 1
                changed = True

        if changed:
            _write_comments_doc(b_t, doc, work_dir=eff_wdir)
            touched_figures.append(b_t.stem_path().stem)

    return {
        "ok": True,
        "gate_status": "PASS",
        "added_threads": added_threads,
        "updated_threads": updated_threads,
        "touched_figures": touched_figures,
    }
