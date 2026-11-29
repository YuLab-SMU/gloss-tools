"""gloss_mcp: Standard MCP Server & MCP App UI Host Adapter for gloss-tools."""

from __future__ import annotations

from .server import CANVAS_RESOURCE_URI, TOOLS_MANIFEST, call_mcp_tool, handle_jsonrpc_request, main

__all__ = [
    "CANVAS_RESOURCE_URI",
    "TOOLS_MANIFEST",
    "call_mcp_tool",
    "handle_jsonrpc_request",
    "main",
]
