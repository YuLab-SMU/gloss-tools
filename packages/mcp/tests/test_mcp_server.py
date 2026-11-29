"""Tests for `gloss_mcp` JSON-RPC 2.0 server, 9 gated semantic tools, and MCP App UI resource."""

from __future__ import annotations

from pathlib import Path

import pytest

from gloss_mcp import CANVAS_RESOURCE_URI, TOOLS_MANIFEST, call_mcp_tool, handle_jsonrpc_request

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def showcase_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    import sys

    sys.path.insert(0, str(REPO_ROOT / "showcase"))
    from run_showcase import run_showcase

    out = tmp_path_factory.mktemp("mcp_showcase_fixture")
    run_showcase(out)
    return out


def test_jsonrpc_initialize_tools_and_canvas_resource() -> None:
    init_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "gloss-mcp"

    assert handle_jsonrpc_request({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    list_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert list_resp is not None
    tool_names = {t["name"] for t in list_resp["result"]["tools"]}
    assert len(TOOLS_MANIFEST) == 12
    assert tool_names == {
        "gloss_inspect",
        "gloss_audit",
        "gloss_compile_view",
        "gloss_replay_view",
        "gloss_verify_view",
        "gloss_focus_probe",
        "gloss_project_graph",
        "gloss_work_ledger",
        "gloss_open_canvas",
        "gloss_accrete_context",
        "gloss_drive_workbench",
        "gloss_mount_ui",
    }

    res_list = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 3, "method": "resources/list"})
    assert res_list is not None
    assert res_list["result"]["resources"][0]["uri"] == CANVAS_RESOURCE_URI

    res_read = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": {"uri": CANVAS_RESOURCE_URI}}
    )
    assert res_read is not None
    html_text = res_read["result"]["contents"][0]["text"]
    assert "gloss-crystal-payload" in html_text
    assert res_read["result"]["contents"][0]["mimeType"] == "text/html;profile=mcp-app"


def test_mcp_gated_tool_calls(showcase_dir: Path, tmp_path: Path) -> None:
    fig2 = str(showcase_dir / "fig2_store_promo.gloss")

    r_ins = call_mcp_tool("gloss_inspect", {"bundle_path": fig2})
    assert r_ins["isError"] is False
    assert r_ins["structuredContent"]["ok"] is True

    r_fail = call_mcp_tool(
        "gloss_compile_view",
        {"bundle_path": fig2, "operations": [{"op": "hide_subset", "entities": ["S47"]}]},
    )
    assert r_fail["isError"] is True
    assert "retry_guidance" in r_fail["structuredContent"]

    out_html = tmp_path / "mcp_canvas.gloss.html"
    r_canv = call_mcp_tool(
        "gloss_open_canvas",
        {"bundle_path": fig2, "out_html_path": str(out_html), "project_dir": str(showcase_dir)},
    )
    assert r_canv["isError"] is False
    assert r_canv["_meta"]["ui"]["resourceUri"] == CANVAS_RESOURCE_URI
    assert out_html.is_file()

    # Test Agent context accretion & live workbench driving via MCP
    r_acc = call_mcp_tool(
        "gloss_accrete_context",
        {
            "bundle_path": fig2,
            "kind": "entity_dossier",
            "stage": 2,
            "entity_id": "S47",
            "title": "CBD 旗舰店早高峰档案",
            "summary": "早班仅2名咖啡师，单量激增280%",
            "source_uri": "local://pos-shift-db",
        },
    )
    assert r_acc["isError"] is False

    r_drv = call_mcp_tool(
        "gloss_drive_workbench",
        {
            "action": "drive",
            "bundle_path": fig2,
            "command": {"selected_entities": ["S47", "S48"], "growth_stage": 4, "message": "MCP live spotlight"},
        },
    )
    assert r_drv["isError"] is False
    assert r_drv["structuredContent"]["seq"] >= 1

    r_ui = call_mcp_tool(
        "gloss_mount_ui",
        {
            "bundle_path": fig2,
            "controls": [{"control_id": "C-TEST", "type": "entity_filter_chips", "label": "Filter Campaign", "column": "campaign"}],
            "views": [{"view_id": "V-TEST", "type": "reactive_html", "title": "Custom Mini View", "html": "<div id='x'></div>", "js": "glossUI.onUpdate(function(){});"}],
        },
    )
    assert r_ui["isError"] is False
    assert "V-TEST" in r_ui["structuredContent"]["mounted_views"]

    r_ui_bad = call_mcp_tool(
        "gloss_mount_ui",
        {"bundle_path": fig2, "views": [{"type": "nonexistent_widget", "title": "Bad"}]},
    )
    assert r_ui_bad["isError"] is True
    assert r_ui_bad["structuredContent"]["error_code"] == "INVALID_AI_UI_VIEW_TYPE"
