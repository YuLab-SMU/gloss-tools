"""gloss_mcp: Standard MCP Server & MCP App UI Host Adapter for gloss-tools."""

from __future__ import annotations

from typing import Any

__all__ = [
    "CANVAS_RESOURCE_URI",
    "UNIT_RESOURCE_URI",
    "PROMPTS_MANIFEST",
    "RESOURCE_TEMPLATES",
    "TOOLS_MANIFEST",
    "call_mcp_tool",
    "create_http_server",
    "dispatch_jsonrpc_payload",
    "handle_jsonrpc_request",
    "main",
    "run_stdio_server",
    "to_openai_strict_schema",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from . import server

        return getattr(server, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
