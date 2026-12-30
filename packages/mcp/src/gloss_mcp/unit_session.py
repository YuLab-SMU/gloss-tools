"""Single-unit sessions for a real MCP Apps client. Only the owner CLI can change access."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from typing import Any

from gloss_tools.research_units import MODES, project_unit

OPEN = "gloss_research_unit"
READ = "gloss_unit_sync"
SUBMIT = "gloss_unit_inbox"
_ID = re.compile(r"[A-Za-z0-9-]{1,64}")
_DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
APP_ONLY = {"ui": {"visibility": ["app"]}}
DENIED = {"isError": True, "content": [{"type": "text", "text": "Unit access unavailable."}]}


def _schema(**kwargs: Any) -> dict:
    return {"type": "object", "properties": kwargs, "additionalProperties": False}


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class UnitSession:
    """One project and unit per process. All frames consult the owner-controlled policy on every read."""

    def __init__(self, project, uid, path):
        self.project = Path(project).resolve()
        self.uid = uid
        self.path = Path(path).absolute()
        if self.path.is_symlink() or self.path.suffix != ".json" or any(
                a.name.endswith((".gloss", ".gloss.zip")) for a in self.path.resolve().parents):
            raise ValueError("Use an independent session file outside the crystal.")
        self.ceiling = "archive"
        self.last_ack = {}
        self._last_position = {}

    def policy(self):
        if self.path.is_symlink():
            raise ValueError("Policy file replaced.")
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        if (raw.get("project") != str(self.project) or raw.get("unit") != self.uid
                or raw.get("mode") not in MODES or raw.get("format") != "gloss-app-access/v1"):
            raise ValueError("Unexpected session scope.")
        mode = raw["mode"]
        if MODES.index(mode) < MODES.index(self.ceiling):
            raise ValueError("Start a separate session to increase access.")
        self.ceiling = mode
        return mode

    def grant(self, mode, *, create=False):
        if mode not in MODES:
            raise ValueError("Unknown scope.")
        with self.path.with_suffix(".lock").open("a") as lock:
            if os.name == "posix":
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX)
            if not create and MODES.index(mode) < MODES.index(self.policy()):
                raise ValueError("Access can only be narrowed.")
            return self._grant(mode, create)

    def _grant(self, mode, create):
        view = project_unit(self.project, self.uid, mode)
        if not view["ok"]:
            raise ValueError("Could not resolve the requested research unit.")
        policy = {"format": "gloss-app-access/v1", "project": str(self.project), "unit": self.uid, "mode": mode}
        with NamedTemporaryFile(mode="w", dir=self.path.parent, encoding="utf-8", delete=False) as f:
            json.dump(policy, f)
        try:
            if create:
                os.link(f.name, self.path)
            else:
                os.replace(f.name, self.path)
        finally:
            Path(f.name).unlink(missing_ok=True)
        self.log("scope", mode=mode)
        return {"mode": mode, "digest": view["digest"]}

    def vscode_config(self):
        """Emit a workspace configuration, without editing the user's MCP settings."""
        self.policy()
        paths = [Path(__file__).resolve().parents[1], Path(sys.modules[project_unit.__module__].__file__).resolve().parents[1]]
        return {"servers": {"Gloss": {
            "type": "stdio", "command": sys.executable,
            "args": ["-m", "gloss_mcp", "--unit-project", str(self.project), "--unit-id", self.uid,
                     "--unit-access-file", str(self.path)],
            "env": {"PYTHONPATH": os.pathsep.join(dict.fromkeys(map(str, paths))), "PYTHONDONTWRITEBYTECODE": "1"},
        }}}

    def log(self, event, **fields):
        self._record("events", {"event": event, "pid": os.getpid(), **fields})

    def _record(self, suffix, record):
        dst = self.path.with_suffix(f".{suffix}.jsonl")
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(dst, flags, 0o600), "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": _timestamp(), **record}, ensure_ascii=False) + "\n")

    @staticmethod
    def _valid_position(value):
        # Turn, panel and the indices of open details in that rendering. Never store draft text.
        return (isinstance(value, list) and 2 <= len(value) <= 66
                and all(type(i) is int and 0 <= i < 4096 for i in value))

    def _resume(self, digest):
        """Recover an owner bookmark from recent receipts for this session and exact projection."""
        path = self.path.with_suffix(".events.jsonl")
        if path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as f:
            f.seek(max(0, f.seek(0, os.SEEK_END) - 65536))
            records = f.read().splitlines()
        for line in reversed(records):
            try:
                row = json.loads(line)
            except ValueError:  # partial first line or a concurrent append
                continue
            if row.get("event") == "scope":
                break
            if row.get("event") == "bookmark":
                position = row.get("position")
                if row.get("digest") == digest and self._valid_position(position):
                    return position
                break
        return None

    def tools(self, base):
        readonly = base["annotations"]
        bookmark = {"type": "array", "maxItems": 66, "items": {"type": "integer", "minimum": 0, "maximum": 4095}}
        return [
            {**base, "title": "打开研究单元", "description": "Open the assigned interactive research unit in chat. "
             "No arguments. Display the App once. The user works inside it.", "inputSchema": _schema()},
            {"name": READ, "description": "Refresh this App's authorized view.", "annotations": readonly,
             "_meta": APP_ONLY, "inputSchema": _schema(instance={"type": "string"}, seen={"type": "string"},
                                                      patch={"type": "string"}, bookmark=bookmark)},
            {"name": SUBMIT, "description": "Queue a user-written question or new material for the current unit.",
             "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False,
                             "idempotentHint": False}, "_meta": APP_ONLY,
             "inputSchema": {**_schema(prompt={"type": "string", "maxLength": 2400}, seen={"type": "string"}),
                             "required": ["prompt", "seen"]}},
        ]

    def call(self, name, args):
        try:
            mode = self.policy()
            if not isinstance(args, dict):
                return DENIED
            if name == OPEN and not args:
                self.log("open", mode=mode)
                # Nothing confidential is stored in chat history or the HTML resource. A restored
                # card must hydrate from a fresh read under the current scope.
                payload = {"format": "gloss-app-launch/v1", "ok": True}
                return {"content": [{"type": "text", "text": "已打开交互研究单元，请在应用内查看当前授权内容。"}],
                        "structuredContent": payload, "isError": False}
            if name not in (READ, SUBMIT):
                return DENIED
            view = project_unit(self.project, self.uid, mode)
            if not view["ok"] or mode != self.policy():
                return DENIED
            seen = args.get("seen", "")
            if not isinstance(seen, str) or (seen and not _DIGEST.fullmatch(seen)):
                return DENIED
            if name == SUBMIT:
                prompt = args.get("prompt")
                if (set(args) != {"seen", "prompt"} or "follow_up" not in view["actions"] or seen != view["digest"]
                        or not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 2400):
                    return DENIED
                self._record("inbox", {"prompt": prompt.strip(), "revision": view["revision"], "digest": seen})
                self.log("queued", mode=mode)
                result = {"ok": True, "queued": True}
            else:
                instance = args.get("instance", "")
                patch = args.get("patch", "")
                position = args.get("bookmark", [])
                if (set(args) - {"instance", "seen", "patch", "bookmark"} or not _ID.fullmatch(instance)
                        or (position != [] and not self._valid_position(position))
                        or patch not in ("", "mounted", "sources", "turn", "refresh", "scope")):
                    return DENIED
                if seen == view["digest"]:
                    if mode == "archive" and position and (seen, position) != self._last_position.get(instance):
                        self.log("bookmark", instance=instance, digest=seen, position=position)
                        if len(self._last_position) >= 128:
                            self._last_position.clear()
                        self._last_position[instance] = (seen, position)
                    if len(self.last_ack) > 128:
                        self.last_ack.clear()
                    if self.last_ack.get(instance) != seen:
                        self.last_ack[instance] = seen
                        self.log("render-ack", mode=mode, instance=instance, patch=patch, digest=seen)
                    result = {"ok": True, "unchanged": True, "digest": seen}
                else:
                    self.log("view", mode=mode, instance=instance, digest=view["digest"])
                    resume = (self._resume(view["digest"]) if mode == "archive" and not seen
                              and "bookmark" in args else None)
                    result = {"format": "gloss-app-resume/v1", "view": view, "bookmark": resume} if resume else view
            return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, separators=(",", ":"))}],
                    "structuredContent": result, "isError": False}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return DENIED


def main():
    parser = argparse.ArgumentParser(description="Create or narrow a local MCP App session.")
    parser.add_argument("project")
    parser.add_argument("--id", required=True)
    parser.add_argument("--file", required=True)
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--mode", choices=MODES, help="Current or more restrictive scope.")
    operation.add_argument("--vscode", action="store_true", help="Print a VS Code .vscode/mcp.json for an existing session.")
    parser.add_argument("--create", action="store_true", help="Exclusively create a new access file.")
    args = parser.parse_args()
    if args.create and not args.mode:
        parser.error("Choose an initial mode when creating a new session.")
    try:
        session = UnitSession(args.project, args.id, args.file)
        if args.vscode:
            print(json.dumps(session.vscode_config(), indent=2))
        else:
            print(json.dumps(session.grant(args.mode, create=args.create)))
    except (ValueError, OSError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
