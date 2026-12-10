"""Tests for progressive-disclosure `gloss_graph_read` MCP tool, strict-schema compliance, and CLI digest."""

from __future__ import annotations

import json
from pathlib import Path

from gloss_mcp.server import TOOLS_MANIFEST, handle_jsonrpc_request, to_openai_strict_schema

REPO_ROOT = Path(__file__).resolve().parents[3]
LIVE_PROJ = REPO_ROOT / "showcase" / "output_cellgemma_live"


def test_gloss_graph_read_schema_cross_vendor_strict():
    tool = next((t for t in TOOLS_MANIFEST if t["name"] == "gloss_graph_read"), None)
    assert tool is not None
    assert tool["annotations"]["readOnlyHint"] is True
    assert tool["annotations"]["destructiveHint"] is False

    schema = tool["inputSchema"]
    props = schema["properties"]
    assert len(props) <= 8
    assert schema["additionalProperties"] is False
    schema_txt = json.dumps(schema)
    assert "oneOf" not in schema_txt
    assert "$ref" not in schema_txt
    assert "anyOf" not in schema_txt

    strict = to_openai_strict_schema(tool)
    assert strict["additionalProperties"] is False
    assert set(strict["required"]) == set(props.keys())
    assert strict["properties"]["mode"]["type"] == ["string", "null"]


def test_gloss_graph_read_four_modes_and_compact_budget():
    # 1. Overview (empty optional fields & OpenAI strict nulls normalized cleanly)
    r_ov = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "gloss_graph_read",
                "arguments": {
                    "project_dir": str(LIVE_PROJ),
                    "mode": None,
                    "node_id": "",
                    "source_id": None,
                    "target_id": None,
                    "query": "",
                    "hops": None,
                },
            },
        }
    )
    assert r_ov is not None
    res_ov = r_ov["result"]
    assert res_ov["isError"] is False
    tree_txt = res_ov["content"][0]["text"]
    assert "[Gloss Semantic Graph" in tree_txt
    assert len(tree_txt.encode("utf-8")) < 6144
    sc = res_ov["structuredContent"]
    assert sc["mode"] == "overview"
    assert len(sc["figures"]) == 4
    assert len(sc["resource_links"]) == 4

    # 2. Node expansion (PHGDH)
    r_nd = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "gloss_graph_read",
                "arguments": {"project_dir": str(LIVE_PROJ), "node_id": "PHGDH", "hops": 1},
            },
        }
    )
    sc_nd = r_nd["result"]["structuredContent"]
    assert sc_nd["mode"] == "node"
    assert sc_nd["node_id"] == "ent:feature:PHGDH"
    assert len(sc_nd["edges"]) >= 6

    # 3. Cross-figure bridge (cg1 <-> cg4)
    r_br = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "gloss_graph_read",
                "arguments": {
                    "project_dir": str(LIVE_PROJ),
                    "source_id": "cg1_live_residual_scatter",
                    "target_id": "cg4_live_lfc_heatmap",
                },
            },
        }
    )
    sc_br = r_br["result"]["structuredContent"]
    assert sc_br["mode"] == "bridge"
    assert len(sc_br["variable_bridges"]) >= 1

    # 4. Bilingual search ("热图")
    r_sr = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "gloss_graph_read",
                "arguments": {"project_dir": str(LIVE_PROJ), "query": "热图"},
            },
        }
    )
    sc_sr = r_sr["result"]["structuredContent"]
    assert sc_sr["mode"] == "search"
    assert sc_sr["hits"][0]["node_id"] == "fig:cg4_live_lfc_heatmap"
