"""Identity of records in a figure's versioned investigation ledger."""
from __future__ import annotations

import re
from typing import Any


def workspace_capture(ws: dict[str, Any], current: str) -> str:
    return str((ws.get("workspace") or {}).get("source_capture_id") or ws.get("source_capture_id") or current)


def record_ref(figure: str, capture: str, local_id: str) -> str:
    """Kind is supplied by the node type or the citation tag."""
    return f"{figure}::{capture}::{local_id}"


def check_scope(check: dict[str, Any]) -> tuple[str, str]:
    match = re.fullmatch(r"([^/\\]+)\.gloss(?:\.zip)?:(.+)", str(check.get("target_scope") or "").replace("\\", "/").split("/")[-1])
    return match.groups() if match else ("", "")


def check_feature(check: dict[str, Any]) -> str | None:
    if check.get("compared_feature"):
        return str(check["compared_feature"])
    legacy = re.fullmatch(r"Compare '([^'\r\n]+)' in focus \[.*\] \(n=\d+\) vs reference peers \(n=\d+\), expecting \w+",
                          str(check.get("query_summary") or ""))
    return legacy[1] if legacy else None
