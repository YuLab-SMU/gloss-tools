"""Versioned question threads. All readers consume the same permission-filtered projection."""
from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from .answers import Doc, _bundles, _compile, _context, _digest, _fail, preview_answer
from .artifacts import _sha256_text, _validate_artifact_id, get_artifact, _put_artifact
from .live_answers import _bindings, _diagnostics

FORMAT = "gloss-research-unit/v1"
VIEW = "gloss-unit-view/v1"
MODES = ("archive", "review", "public")
MAX_TURNS = 12
TEMPLATE = Path(__file__).parent / "_assets" / "templates" / "research-unit.html"
MARKER = '<script id="unit-payload" type="application/json">'
END = "</script>"


def _error(code: str) -> Doc:
    # Restricted consumers must never receive paths, record IDs or derived error messages.
    return _fail(code, "研究单元不可用或依赖已变化。", "请在原项目中检查版本与权限，再重新核验。")


def _project(target, uid) -> Path:
    root = Path(target).resolve()
    if (not root.is_dir() or any(a.name.endswith((".gloss", ".gloss.zip")) for a in (root, *root.parents))
            or not isinstance(uid, str) or not uid or _validate_artifact_id(uid) != uid):
        raise ValueError("Invalid project or identifier")
    store = root / ".gloss-space" / "artifacts"
    for path in (store.parent, store, store / "files", store / "manifest.json", store / ".unit.lock", store / "files" / (uid + ".json")):
        if path.is_symlink():
            raise ValueError("Invalid artifact store")
    return root


def _load(root: Path, uid: str) -> Doc | None:
    r = get_artifact(root, uid)
    if r.get("error_code") == "ARTIFACT_NOT_FOUND":
        return None
    meta = r.get("artifact", {})
    if (not r.get("ok") or meta.get("kind") != "research_unit" or meta.get("file") != f"files/{uid}.json"
            or _sha256_text(r["content"]) != meta.get("content_sha256")):
        raise ValueError("Corrupt or unrelated artifact")
    doc = json.loads(r["content"])
    if (doc["format"] != FORMAT or doc["unit_id"] != uid or doc["revision"] != meta["revision"]
            or not 1 <= len(doc["turns"]) <= MAX_TURNS):
        raise ValueError("Invalid unit metadata")
    return doc


def _shareable_rows(block: Doc) -> list[Doc]:
    """A numeric answer authorizes consideration of one measured cell, never its neighbors."""
    if block["type"] == "value":
        row, field = block["row"], block["field"]
        return [{**row, "cells": {field: row["cells"][field]}}]
    return block.get("rows", [])


def _grants(turns: list[Doc], policy: Doc) -> Doc:
    """Pin review grants to scoped, immutable content. Never resolve an unqualified local ID."""
    if not isinstance(policy, dict) or set(policy) - {"columns", "evidence"}:
        raise ValueError("Unexpected policy")
    fields, sources, rows = {}, {}, []
    for turn in turns:
        for b in turn["answer"]["blocks"]:
            for row in _shareable_rows(b):
                fields.setdefault(row["figure"] + "/" + row["table"], set()).update(row["cells"])
                rows.append(_digest(row))
            for s in b.get("sources", []):
                url = urlsplit(s["uri"])
                if s["domain"] == "public_world" and url.scheme == "https" and url.hostname and not url.username:
                    sources[s["ref"]] = _digest(s)
    columns, refs = policy.get("columns", {}), policy.get("evidence", [])
    if not isinstance(columns, dict) or not isinstance(refs, list) or any(r not in sources for r in refs):
        raise ValueError("Invalid evidence grant")
    for key, names in columns.items():
        if key not in fields or not isinstance(names, list) or not set(names).issubset(fields[key]):
            raise ValueError("Invalid column grant")
    return {"columns": columns, "rows": sorted(set(rows)), "evidence": {r: sources[r] for r in refs}}


def _current(root: Path, unit: Doc) -> list[Doc]:
    """Recompile references against current ledgers, rejecting row drift and capture replacement."""
    bundles = _bundles(root)
    turns = []
    for index, saved in enumerate(unit["turns"]):
        plan, old = saved["plan"], saved["answer"]
        if any(fid not in bundles or bundles[fid].capture_id != cap for fid, cap in old["captures"].items()):
            raise ValueError("Capture changed")
        ctx = _context(bundles, plan["question"], plan["focus"])
        if not ctx["ok"]:
            raise ValueError("Dependency missing")
        answer = _compile(bundles, ctx, plan["blocks"])
        if not answer["ok"] or _bindings(old["blocks"]) != _bindings(answer["blocks"]):
            raise ValueError("Binding changed")
        # Previous turns are a dated record, not mutable presentations of the newest turn.
        # Never bring back removed or edited citations, superseded checks or renamed rows.
        if index < len(unit["turns"]) - 1:
            for block, fresh in zip(old["blocks"], answer["blocks"], strict=True):
                if not all(s in fresh.get("sources", []) for s in block.get("sources", [])):
                    raise ValueError("Source changed")
                for key in ("hypothesis", "reports"):
                    if key not in block:
                        continue
                    reports = [block[key]] if key == "hypothesis" else block[key]
                    available = [fresh[key]] if key == "hypothesis" else fresh[key]
                    for h in reports:
                        match = next((r for r in available if r["ref"] == h["ref"]), None)
                        if not match or match["statement"] != h["statement"] or any(
                                c not in match["checks"] for c in h["checks"]):
                            raise ValueError("Receipt changed")
            turns.append(saved)
        else:
            turns.append({**saved, "plan": ctx["plan"] | {"blocks": plan["blocks"]}, "answer": answer})
    return turns


def save_unit(target, unit_id: str, *, plan: Doc | None = None, unit_revision: int = 0,
              review: Doc | None = None, task_id: str | None = None,
              base_revision: int | None = None, base_snapshot: str | None = None) -> Doc:
    """Explicit saves only. Append an engine-verified plan, never client-provided HTML or facts."""
    try:
        root = _project(target, unit_id)
        if task_id is not None:
            from .daemon import live_answer_command

            live = live_answer_command(root, "live")
            task = next((t for t in live.get("tasks", []) if t["task_id"] == task_id), None)
            if (not task or plan is not None or task["revision"] != base_revision
                    or task["snapshot"] != base_snapshot or task["kind"] == "invalidate"):
                return _error("STALE_TASK")
            plan = task["plan"]
        policy_only = plan is None and review is not None and unit_revision != 0
        if not policy_only:
            result = preview_answer(root, plan)
            if not result["ok"]:
                return result
        # Coordinate saves from separate CLI/MCP processes, without changing any crystal.
        folder = root / ".gloss-space" / "artifacts"
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / ".unit.lock").open("a") as lock:
            if os.name == "posix":
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX)
            unit = _load(root, unit_id)
            if not unit and (folder / "files" / (unit_id + ".json")).exists():
                return _error("UNIT_NAME_CONFLICT")
            if type(unit_revision) is not int or unit_revision != (unit["revision"] if unit else 0):
                return _error("STALE_UNIT_REVISION")
            turns = list(unit["turns"]) if unit else []
            if not policy_only:
                # An explicit continuation of a displayed answer can include evidence
                # that arrived after its original save. Freeze only that exact view.
                if task_id is None and base_snapshot is not None:
                    previous = _current(root, unit)[-1] if unit else None
                    if previous is None or previous["answer"]["snapshot"] != base_snapshot:
                        return _error("STALE_SNAPSHOT")
                    turns[-1] = previous
                if any(t["plan"] == plan for t in turns):
                    return _error("DUPLICATE_TURN")
                if len(turns) >= MAX_TURNS:
                    return _error("UNIT_FULL")
                turns.append({"plan": plan, "answer": result})
            grants = unit["review"] if unit else {"columns": {}, "evidence": {}}
            if review is not None:
                try:
                    grants = _grants(turns, review)
                except (ValueError, TypeError, KeyError):
                    return _error("INVALID_REVIEW_GRANT")
            doc = {"format": FORMAT, "unit_id": unit_id, "revision": unit_revision + 1,
                   "turns": turns, "review": grants}
            # Validate the entire thread before committing, including historical dependencies.
            current = _current(root, doc)[-1]
            if not policy_only and current["plan"] != plan:
                return _error("STALE_SNAPSHOT")
            result = current["answer"]
            item = _put_artifact(root, unit_id, doc, kind="research_unit", validated_unit=True, slot="headless",
                                title="研究单元 · " + unit_id, filename=unit_id + ".json",
                                tags=["research-unit"], metadata={"format": FORMAT})
            if not item["ok"] or _load(root, unit_id) != doc:
                return _error("UNIT_WRITE_FAILED")
            return {"ok": True, "gate_status": result["gate_status"], "unit_id": unit_id,
                    "revision": doc["revision"], "snapshot": result["snapshot"],
                    "file": item["file_path"], "warnings": _diagnostics(result)}
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError):
        return _error("UNIT_SAVE_FAILED")


def _review(turns: list[Doc], grants: Doc) -> list[Doc]:
    # Reconstruct from positive grants. Never redact a serialized private answer by substring.
    sources, rows = {}, {}
    for t in turns:
        for b in t["answer"]["blocks"]:
            for s in b.get("sources", []):
                if grants["evidence"].get(s["ref"]) == _digest(s):
                    sources[s["uri"]] = {"title": s["title"], "uri": s["uri"]}
            for row in _shareable_rows(b):
                if _digest(row) not in grants.get("rows", []):
                    continue
                key = row["figure"] + "/" + row["table"]
                cols = grants["columns"].get(key) or []
                cells = {k: row["cells"][k] for k in cols if k in row["cells"]}
                if cells:
                    shared = rows.setdefault((key, row["row"]), {"table": key, "cells": {}})
                    shared["cells"].update(cells)
    blocks = []
    if rows:
        blocks.append({"type": "shared_rows", "rows": list(rows.values())})
    if sources:
        blocks.append({"type": "references", "sources": list(sources.values())})
    return blocks


def _facts(a: Doc) -> list[Doc]:
    out = []
    for block in a["blocks"]:
        reports = block.get("reports") or ([block["hypothesis"]] if "hypothesis" in block else [])
        for h in reports:
            for c in h["checks"]:
                fact = {k: c[k] for k in ("id", "status", "feature", "verdict", "n_focus", "n_rest")}
                fact["hypothesis_ref"] = h["ref"]
                if c["status"] == "current" and c["focus_median"] is not None and c["rest_median"] is not None:
                    fact.update(focus=c["focus_median"], reference=c["rest_median"],
                                difference=round(c["focus_median"] - c["rest_median"], 8))
                out.append(fact)
    return out


def _summary(answer: Doc, focus: Doc) -> str:
    """Describe signs of comparable recorded differences, never infer biological replication."""
    lines = []
    for block in answer["blocks"]:
        h = block.get("hypothesis")
        if not h:
            continue
        groups = {}
        for c in h["checks"]:
            if (c["status"] != "current" or c["feature"] not in focus.get("entities", [])
                    or c["focus_median"] is None or c["rest_median"] is None):
                continue
            key = (c["figure"], c["capture"], c["table"], c["method"], c["feature"])
            groups.setdefault(key, []).append(round(c["focus_median"] - c["rest_median"], 8))
        for key, diffs in groups.items():
            if len(diffs) < 2:
                continue
            direction = ("均为正" if min(diffs) > 0 else "均为负" if max(diffs) < 0
                         else "均为零" if not any(diffs) else "方向不完全一致")
            values = "、".join(f"{d:+}" for d in diffs)
            lines.append(f"{key[-1]} 的 {len(diffs)} 次核验中，目标组与对照组的中位数差{direction}（{values}）。")
    if lines:
        return " ".join(lines) + "同一张表的多次比较不能证明独立复现。"
    return answer["summary"]


def _text(view: Doc) -> str:
    lines = [view["notice"]]
    for index, turn in enumerate(view["turns"]):
        if len(view["turns"]) > 1:
            lines.append(f"第 {index + 1} 问" + (" · 历史快照" if index < len(view["turns"]) - 1 else " · 当前"))
        lines.append(turn["question"])
        lines.append(turn["summary"])
        for fact in turn["facts"]:
            verdict = {"supports": "支持", "refutes": "反驳", "unmeasured": "未测量",
                       "insufficient_evidence": "证据不足"}.get(fact["verdict"], "待核验")
            if fact["status"] != "current" and fact["verdict"] != "unmeasured":
                verdict = "待复核"
            label = f"{fact['feature'] or fact['id']} · {verdict} · {fact['hypothesis_ref']} / {fact['id']}"
            if "difference" in fact:
                label += (f" · 中位数 {fact['focus']}（n={fact['n_focus']}）对 {fact['reference']}（n={fact['n_rest']}），"
                          f"差 {fact['difference']:+}")
            lines.append(label)
        for b in turn["blocks"]:
            for h in b.get("reports") or ([b["hypothesis"]] if "hypothesis" in b else []):
                for c in h["checks"]:
                    parts = [c["id"], c["query"], c["support_criterion"], c["refutation_criterion"]]
                    lines.append(" · ".join(str(v) for v in parts if v))
                    if c["n_counterexamples"]:
                        lines.append(f"反例 {c['n_counterexamples']} 条")
                        lines.extend(c["counterexamples"])
            for s in b.get("sources", []):
                lines.append(" · ".join(str(s.get(k) or "") for k in ("ref", "title", "summary", "uri") if s.get(k)))
            for row in ([b["row"]] if "row" in b else b.get("rows", [])):
                origin = f"{row['figure']}/{row['table']} #{row['row']}" if "figure" in row else row["table"]
                lines.append(origin + " · " + "，".join(f"{k}={v}" for k, v in row["cells"].items()))
        lines.extend(f"{fid} · {cap}" for fid, cap in turn.get("captures", {}).items())
        lines.extend(turn["warnings"])
    return "\n".join(filter(None, lines))


def project_unit(target, unit_id: str, share_mode: str = "review") -> Doc:
    """Single source of truth for conversation, MCP App, Canvas and offline HTML."""
    if share_mode not in MODES:
        return _error("INVALID_SHARE_MODE")
    try:
        root = _project(target, unit_id)
        unit = _load(root, unit_id)
        if not unit:
            return _error("UNIT_NOT_FOUND")
        view = {"format": VIEW, "share_mode": share_mode, "turns": [], "actions": [],
                "notice": "公开范围未授权展示原始数据、调查结论或引用。"}
        if share_mode == "archive":
            view.update(unit_id=unit_id, revision=unit["revision"], actions=["inspect", "follow_up"],
                        notice="项目内部 · 仅适用各回执记录的条件。关联材料与数据核验分开列出。")
            for t in _current(root, unit):
                a = t["answer"]
                view["turns"].append({k: a[k] for k in ("question", "blocks", "captures", "snapshot")} |
                                     {"summary": _summary(a, t["plan"]["focus"]), "facts": _facts(a),
                                      "warnings": _diagnostics(a), "plan": t["plan"]})
        elif share_mode == "review":
            blocks = _review(_current(root, unit), unit["review"])
            view.update(notice=("此处仅展示已授权的字段和文献，原问题与内部结论已隐藏。" if blocks else
                                "尚未授权可供审阅的字段或文献。请联系项目负责人确认分享范围。"),
                        actions=["inspect"] if blocks else [])
            if blocks:
                view["turns"].append({"question": "获准审阅的记录", "summary": "", "facts": [],
                                      "blocks": blocks, "warnings": []})
        view["text"] = _text(view)
        return {"ok": True, "gate_status": "WARN" if any(t["warnings"] for t in view["turns"]) else "PASS",
                "digest": _digest(view), **view}
    except (ValueError, OSError, KeyError, TypeError, AttributeError, IndexError):
        return _error("STALE_UNIT")


def unit_html(view: Doc | None = None, *, canvas: bool = False) -> str:
    """No project secrets or fallback snapshots in the MCP resource."""
    template = TEMPLATE.read_text(encoding="utf-8")
    if view is None:
        return template
    transport = "canvas" if canvas else "offline"
    template = template.replace('<body data-transport="app">', f'<body data-transport="{transport}">', 1)
    raw = json.dumps(view, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    safe = raw.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return template.replace(MARKER + END, MARKER + safe + END, 1)


def export_unit(target, unit_id: str, path, *, share_mode: str = "review", allow_public: bool = False,
                expect_digest: str | None = None) -> Doc:
    if share_mode == "public" and allow_public is not True:
        return _error("PUBLIC_CONFIRMATION_REQUIRED")
    view = project_unit(target, unit_id, share_mode)
    if not view["ok"]:
        return view
    if expect_digest is not None and view["digest"] != expect_digest:
        return _fail("STALE_UNIT_VIEW", "审阅范围或内容已变化，未写入文件。",
                     "请重新预览同一范围，再使用返回的 digest 导出。")
    try:
        dst = Path(path).resolve()
        if dst.suffix != ".html" or any(a.name.endswith((".gloss", ".gloss.work", ".gloss.view"))
                                       or a.name == ".gloss-space" for a in dst.parents):
            return _error("INVALID_UNIT_DESTINATION")
        dst.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf-8", dir=dst.parent, delete=False) as tmp:
            tmp.write(unit_html(view))
        staged = Path(tmp.name)
        try:
            actual = staged.read_text(encoding="utf-8").split(MARKER, 1)[1].split(END, 1)[0]
            if json.loads(actual) != view:
                return _error("EXPORT_MISMATCH")
            os.replace(staged, dst)
        finally:
            staged.unlink(missing_ok=True)
        return {"ok": True, "gate_status": view["gate_status"], "digest": view["digest"],
                "share_mode": share_mode, "html": str(dst), "verified": True}
    except (ValueError, OSError, TypeError, IndexError):
        return _error("UNIT_EXPORT_FAILED")


def open_unit(target, unit_id: str, share_mode: str = "review", *, open_browser: bool = False) -> Doc:
    """Mount the original project. A stable unit ID survives ephemeral task/server IDs."""
    from .daemon import default_state_file, ensure_webapp_daemon, _http_json, _read_state_file
    import webbrowser

    view = project_unit(target, unit_id, share_mode)
    if not view["ok"]:
        return view
    sf = default_state_file()
    running = _read_state_file(sf)
    if running and running.get("host") and running.get("port"):
        # Do not kill a workbench (and its unsaved tasks) started with a pre-unit engine.
        status, health = _http_json(f"http://{running['host']}:{running['port']}/api/health")
        if status == 200 and not health.get("research_units"):
            sf = sf.with_name("webapp-units.json")
    result = ensure_webapp_daemon(target, state_file=sf, surface="workspace")
    if not result.get("ok"):
        return _error("CANVAS_UNAVAILABLE")
    if share_mode == "archive":
        url = result["url"] + f"&unit={unit_id}&share_mode=archive"
    else:
        credentials = _read_state_file(sf) or {}
        status, preview = _http_json(f"http://{result['host']}:{result['port']}/api/unit/preview",
                                     method="POST", token=credentials.get("token"), timeout=10,
                                     body={"ws_id": result["ws_id"], "unit_id": unit_id,
                                           "share_mode": share_mode, "digest": view["digest"]})
        if status != 200 or not preview.get("ok"):
            return _error("UNIT_PREVIEW_UNAVAILABLE")
        url = preview["url"]
    if open_browser:
        webbrowser.open(url)
    return {"ok": True, "gate_status": view["gate_status"], "share_mode": share_mode,
            "digest": view["digest"], "url": url}
