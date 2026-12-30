"""Ephemeral, project-scoped answer tasks. The daemon owns revisions and compiles every block."""
from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from .answers import Doc, _bundles, _compile, _context, _fail, preview_answer


def _versions(root: Path) -> tuple:
    """Watch inputs, not canvas edits, focus, comments, or generated outputs."""
    files = list(root.glob("*.gloss.zip"))
    for folder in root.glob("*.gloss"):
        files.extend(f for f in folder.rglob("*") if f.is_file())
    for folder in root.glob("*.gloss.work"):
        files.extend(folder / name for name in ("workspace.json", "evidence.json", "hypotheses.json"))
    stamps = []
    for f in sorted(files):
        try:
            s = f.stat()
            stamps.append((f, s.st_mtime_ns, s.st_size, s.st_ino))
        except OSError:
            continue
    return tuple(stamps)


def _bindings(blocks: Iterable[Doc]) -> list:
    return [(r["figure"], r["capture"], r["table"], r["row"]) for block in blocks
            for r in ([block["row"]] if "row" in block else block.get("rows", []))]


def _diagnostics(answer: Doc) -> list[str]:
    warnings = list(answer["warnings"])
    for block in answer["blocks"]:
        reports = block.get("reports", []) or ([block["hypothesis"]] if "hypothesis" in block else [])
        for h in reports:
            for c in h["checks"]:
                if c["verdict"] in ("refutes", "unmeasured", "insufficient_evidence"):
                    warnings.append(c["verdict"].upper())
                if c["n_counterexamples"]:
                    warnings.append("COUNTEREXAMPLES")
        for r in ([block["row"]] if "row" in block else block.get("rows", [])):
            if r["drops"]:
                warnings.append("DROPPED_ROWS")
            if any(d.get("unreconciled_title_n") is not None for d in r["drops"]):
                warnings.append("TITLE_COUNT_SCOPE_UNRESOLVED")
    return list(dict.fromkeys(warnings))


class LiveAnswers:
    """One writer lock per mounted workspace. Never persist plans as workspace defaults."""

    def __init__(self, root: Path, ws_id: str):
        self.root, self.ws_id = root, ws_id
        self.lock = RLock()
        self.tasks: dict[str, Doc] = {}
        self.events: deque[Doc] = deque(maxlen=32)
        self.history: deque[Doc] = deque(maxlen=32)
        self.seq = 0
        self.stamp: tuple = ()

    def _record(self, kind: str, task_id: str, **fields) -> Doc:
        info = {"kind": kind, "task_id": task_id, "at": datetime.now(timezone.utc).isoformat(), **fields}
        self.history.append(info)
        return info

    def _commit(self, task_id: str, plan: Doc, answer: Doc, kind: str) -> Doc:
        old = self.tasks.get(task_id, {})
        base = old.get("meta", {})
        previous = old.get("blocks", {})
        blocks = {b["id"]: b for b in answer["blocks"]}
        changed = [k for k, b in blocks.items() if previous.get(k) != b]
        removed = [k for k in previous if k not in blocks]
        self.seq += 1
        meta = self._record(kind, task_id, revision=base.get("revision", 0) + 1,
                            snapshot=answer["snapshot"], base_revision=base.get("revision", 0),
                            base_snapshot=base.get("snapshot"), changed=changed, removed=removed)
        meta = {**meta, "question": plan["question"], "captures": answer["captures"],
                "summary": answer["summary"], "warnings": _diagnostics(answer), "order": list(blocks)}
        self.events.append({"seq": self.seq, **meta, "blocks": [blocks[k] for k in changed]})
        if kind == "close":
            del self.tasks[task_id]
        else:
            self.tasks[task_id] = {"plan": plan, "meta": meta, "blocks": blocks, "receipts": {}}
        return {"ok": True, "gate_status": "WARN" if meta["warnings"] else "PASS", **meta}

    def _refresh(self) -> None:
        if not self.tasks:
            return
        stamp = _versions(self.root)
        if stamp == self.stamp:
            return
        self.stamp = stamp
        figures = None
        for tid, task in list(self.tasks.items()):
            plan, old = task["plan"], task["meta"]
            if old["kind"] == "invalidate":
                continue  # a new agent plan must explicitly rebind a changed crystal
            try:
                if figures is None:
                    figures = _bundles(self.root)
                ctx = _context(figures, plan["question"], plan["focus"])
                if ctx.get("snapshot") == old["snapshot"]:
                    continue
                if any(fid not in figures or figures[fid].capture_id != cap for fid, cap in old["captures"].items()):
                    result = _fail("CAPTURE_CHANGED", "Source figure changed.")
                elif not ctx["ok"]:
                    result = ctx
                else:
                    result = _compile(figures, ctx, plan["blocks"])
                    if result["ok"] and _bindings(result["blocks"]) != _bindings(task["blocks"].values()):
                        result = _fail("ROW_BINDING_CHANGED", "Row binding changed.")
            except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError):
                result = _fail("DEPENDENCY_UNAVAILABLE", "Cannot read the current dependencies.")
            if not result["ok"]:
                self._commit(tid, plan, {**old, "blocks": [], "warnings": [result["error_code"]],
                             "summary": "来源或绑定已变化，旧回答已撤下。请重新取上下文并核验。"}, "invalidate")
            else:
                self._commit(tid, {**plan, "snapshot": ctx["snapshot"]}, result, "rebase")

    def updates(self, after: int | None) -> Doc | None:
        with self.lock:
            self._refresh()
            if after == self.seq or (after is None and not self.seq):
                return None
            sync = after is None or after < self.events[0]["seq"] - 1 or after > self.seq
            if sync:
                events = [{**t["meta"], "blocks": list(t["blocks"].values())} for t in self.tasks.values()]
            else:
                events = [e for e in self.events if e["seq"] > after]
            return {"ws_id": self.ws_id, "seq": self.seq, "sync": sync, "events": events}

    def command(self, data: Doc) -> Doc:
        with self.lock:
            self._refresh()
            action = data.get("action")
            if action == "live":
                return {"ok": True, "ws_id": self.ws_id, "seq": self.seq, "history": list(self.history),
                        "tasks": [{**t["meta"], "plan": t["plan"], "receipt": next(reversed(t["receipts"].values()), None),
                                   "receipts": list(t["receipts"].values())}
                                  for t in self.tasks.values()]}
            if action == "sync":
                return self.updates(None) or {"ws_id": self.ws_id, "seq": 0, "sync": True, "events": []}
            if action not in ("publish", "close", "receipt"):
                return _fail("INVALID_ACTION", "Unknown live answer action.")
            tid = data.get("task_id")
            if tid is not None and (not isinstance(tid, str) or len(tid) != 32):
                return _fail("INVALID_TASK", "Use the task_id returned by publish.")
            task = self.tasks.get(tid)
            if tid is not None or action != "publish":
                if not task:
                    return _fail("TASK_GONE", "The task has closed or belongs to another workspace.")
                base = task["meta"]
                if (type(data.get("base_revision")) is not int or data["base_revision"] != base["revision"]
                        or data.get("base_snapshot") != base["snapshot"]):
                    self._record("stale", tid, revision=base["revision"], snapshot=base["snapshot"])
                    return _fail("STALE_TASK", "A newer revision exists.", "Read live and refresh context before retrying.")
                if action == "close":
                    return self._commit(tid, task["plan"], {**base, "blocks": [], "warnings": []}, "close")
                if action == "receipt":
                    return self._receipt(task, data)
            elif data.get("base_revision") is not None or data.get("base_snapshot") is not None:
                return _fail("INVALID_TASK", "Supply task_id with both base fields.")
            elif len(self.tasks) >= 8:
                return _fail("TASK_LIMIT", "Close a task before opening another.", "Read live, then close a task.")
            plan = data.get("plan")
            stamp = _versions(self.root)
            answer = preview_answer(self.root, plan)
            if not answer["ok"]:
                if answer["error_code"] == "STALE_SNAPSHOT":
                    self._record("stale", tid, snapshot=str(plan["snapshot"])[:80])
                return answer
            if not self.tasks:
                self.stamp = stamp
            kind = "mount" if not task else ("patch" if answer["snapshot"] == base["snapshot"] else "rebase")
            return self._commit(tid or uuid4().hex, plan, answer, kind)

    def _receipt(self, task: Doc, data: Doc) -> Doc:
        meta = task["meta"]
        keys = ("mounted", "changed", "kept", "alerts")
        for key in keys:
            ids = data.get(key)
            if not isinstance(ids, list) or len(ids) > 32 or any(not isinstance(i, str) or len(i) > 100 for i in ids):
                return _fail("INVALID_RECEIPT", "Report the mounted component and alert IDs.")
        client = data.get("client", "default")
        if not isinstance(client, str) or not 1 <= len(client) <= 64:
            return _fail("INVALID_RECEIPT", "Invalid browser session.")
        ok = (data["mounted"] == meta["order"] and data["alerts"] == meta["warnings"]
              and sorted(data["kept"] + data["changed"]) == sorted(meta["order"])
              and data.get("preserved") is True and data.get("rendered") is True)
        receipts = task["receipts"]
        receipts.pop(client, None)
        if len(receipts) >= 8:
            del receipts[next(iter(receipts))]
        render = self._record("render", meta["task_id"], revision=meta["revision"], client=client,
                              gate_status="PASS" if ok else "FAIL", visible=data.get("visible") is True)
        receipts[client] = {**render, **{k: data[k] for k in keys}, "preserved": data.get("preserved") is True}
        if not ok:
            return _fail("RENDER_MISMATCH", "The browser could not confirm the requested UI.", "Sync and inspect Canvas.")
        return {"ok": True, "gate_status": "PASS"}
