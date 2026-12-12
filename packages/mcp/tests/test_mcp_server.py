"""Tests for `gloss_mcp` JSON-RPC 2.0 server, 15 annotated tools, prompts, resources, and binary-safe stdio."""

from __future__ import annotations

import io
import json
from pathlib import Path
import shutil
from urllib.parse import quote

import pytest

from gloss_mcp import (
    CANVAS_RESOURCE_URI,
    PROMPTS_MANIFEST,
    RESOURCE_TEMPLATES,
    TOOLS_MANIFEST,
    call_mcp_tool,
    handle_jsonrpc_request,
    run_stdio_server,
    to_openai_strict_schema,
)

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def showcase_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    prebaked = REPO_ROOT / "showcase" / "output"
    out = tmp_path_factory.mktemp("mcp_showcase_fixture")
    if (prebaked / "fig2_store_promo.gloss" / "asset-map.json").is_file():
        for child in prebaked.iterdir():
            dst = out / child.name
            if child.is_dir():
                shutil.copytree(child, dst)
            else:
                shutil.copy2(child, dst)
        return out

    import sys

    sys.path.insert(0, str(REPO_ROOT / "showcase"))
    from run_showcase import run_showcase

    run_showcase(out)
    return out


def test_jsonrpc_initialize_tools_prompts_and_resources() -> None:
    init_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "gloss-mcp"
    assert "prompts" in init_resp["result"]["capabilities"]

    assert handle_jsonrpc_request({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    list_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert list_resp is not None
    tools = list_resp["result"]["tools"]
    tool_names = {t["name"] for t in tools}
    assert len(TOOLS_MANIFEST) == 20
    assert tool_names == {
        "gloss_capture",
        "gloss_inspect",
        "gloss_query",
        "gloss_artifact",
        "gloss_audit",
        "gloss_diff",
        "gloss_compile_view",
        "gloss_replay_view",
        "gloss_verify_view",
        "gloss_focus_probe",
        "gloss_project_graph",
        "gloss_graph_read",
        "gloss_work_ledger",
        "gloss_open_canvas",
        "gloss_export_living",
        "gloss_accrete_context",
        "gloss_drive_workbench",
        "gloss_mount_ui",
        "gloss_comments",
        "gloss_feedback_loop",
    }

    # Every tool must declare title and MCP annotations; read-only tools must declare readOnlyHint=True
    for t in tools:
        assert t.get("title"), f"Missing title on {t['name']}"
        assert isinstance(t.get("annotations"), dict), f"Missing annotations on {t['name']}"
        strict = to_openai_strict_schema(t)
        assert strict["additionalProperties"] is False
    for ro_name in ("gloss_inspect", "gloss_query", "gloss_audit", "gloss_diff", "gloss_verify_view", "gloss_graph_read"):
        t = next(x for x in tools if x["name"] == ro_name)
        assert t["annotations"]["readOnlyHint"] is True

    # Prompts
    p_list = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 3, "method": "prompts/list"})
    assert p_list is not None
    prompt_names = {p["name"] for p in p_list["result"]["prompts"]}
    assert len(PROMPTS_MANIFEST) == 5
    assert "gloss_plot_with_gloss" in prompt_names
    assert "gloss_author_artifact" in prompt_names

    p_plot = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 30,
            "method": "prompts/get",
            "params": {
                "name": "gloss_plot_with_gloss",
                "arguments": {"goal": "Draw a volcano plot", "data_or_script": "deg.csv"},
            },
        }
    )
    assert p_plot is not None
    assert "gloss_capture" in p_plot["result"]["messages"][0]["content"]["text"]

    p_get = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "prompts/get",
            "params": {
                "name": "gloss_author_artifact",
                "arguments": {"target_path": "fig2.gloss", "goal": "Build a store outlier lens"},
            },
        }
    )
    assert p_get is not None
    msg_txt = p_get["result"]["messages"][0]["content"]["text"]
    assert "gloss_artifact" in msg_txt
    assert "fig2.gloss" in msg_txt

    # Resources & Templates
    res_list = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 5, "method": "resources/list"})
    assert res_list is not None
    uris = [r["uri"] for r in res_list["result"]["resources"]]
    assert uris[0] == CANVAS_RESOURCE_URI
    assert "gloss://skill/gloss" in uris
    assert "gloss://skill/gloss-workbench-copilot" in uris

    tmpl_list = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 6, "method": "resources/templates/list"})
    assert tmpl_list is not None
    assert len(tmpl_list["result"]["resourceTemplates"]) == len(RESOURCE_TEMPLATES)

    res_read = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "id": 7, "method": "resources/read", "params": {"uri": CANVAS_RESOURCE_URI}}
    )
    assert res_read is not None
    html_text = res_read["result"]["contents"][0]["text"]
    assert "gloss-crystal-payload" in html_text
    assert res_read["result"]["contents"][0]["mimeType"] == "text/html;profile=mcp-app"

    sk_read = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "id": 8, "method": "resources/read", "params": {"uri": "gloss://skill/gloss"}}
    )
    assert sk_read is not None
    assert "Gloss Object Space Protocol" in sk_read["result"]["contents"][0]["text"]


def test_mcp_gated_tool_calls_query_and_artifacts(showcase_dir: Path, tmp_path: Path) -> None:
    fig2 = str(showcase_dir / "fig2_store_promo.gloss")

    r_ins = call_mcp_tool("gloss_inspect", {"bundle_path": fig2})
    assert r_ins["isError"] is False
    assert r_ins["structuredContent"]["ok"] is True

    # Progressive query: tables, filter, sort, source, scene, files
    r_tbl_ls = call_mcp_tool("gloss_query", {"bundle_path": fig2, "kind": "table"})
    assert r_tbl_ls["isError"] is False
    tids = [t["table_id"] for t in r_tbl_ls["structuredContent"]["tables"]]
    assert "raw" in tids

    r_tbl = call_mcp_tool(
        "gloss_query",
        {
            "bundle_path": fig2,
            "kind": "table",
            "table_id": "raw",
            "where": {"store_id": ["S47", "S48"]},
            "sort_by": "promo_budget_k",
            "descending": True,
            "limit": 10,
        },
    )
    assert r_tbl["isError"] is False
    assert r_tbl["structuredContent"]["matched_rows"] == 2

    r_sc = call_mcp_tool("gloss_query", {"bundle_path": fig2, "kind": "scene", "section": "summary"})
    assert r_sc["isError"] is False
    assert r_sc["structuredContent"]["n_elements"] > 0

    r_files = call_mcp_tool("gloss_query", {"bundle_path": fig2, "kind": "files", "prefix": "tables/"})
    assert r_files["isError"] is False
    assert r_files["structuredContent"]["total_files"] >= 1

    # Persisted Gloss Object Space artifacts via MCP tool + dynamic MCP resource URI
    r_put = call_mcp_tool(
        "gloss_artifact",
        {
            "action": "put",
            "target_path": fig2,
            "artifact_id": "mcp-store-lens",
            "kind": "widget",
            "slot": "dock",
            "title": "门店异常镜头",
            "summary": "Custom interactive breakdown for S47/S48.",
            "anchors": {"entity_ids": ["S47", "S48"]},
            "tags": ["lens", "custom"],
            "content": "<div id='lens'>门店异常分析</div>",
        },
    )
    assert r_put["isError"] is False
    assert r_put["structuredContent"]["artifact"]["revision"] == 1

    r_sp = call_mcp_tool("gloss_artifact", {"action": "space", "target_path": fig2})
    assert r_sp["isError"] is False
    assert any(a["artifact_id"] == "mcp-store-lens" for a in r_sp["structuredContent"]["artifacts"])

    # gloss_capture fails loudly when missing both script_path and r_code
    r_cap_bad = call_mcp_tool("gloss_capture", {"out_path": str(tmp_path / "missing_in.gloss")})
    assert r_cap_bad["isError"] is True
    assert r_cap_bad["structuredContent"]["error_code"] == "ERR_MISSING_R_INPUT"

    # gloss_drive_workbench(action="read_selection") returns clean selection state
    from gloss_tools import save_live_selection

    save_live_selection(fig2, entities=["S47", "S48"], brushed_count=2)
    r_sel = call_mcp_tool("gloss_drive_workbench", {"action": "read_selection", "bundle_path": fig2})
    assert r_sel["isError"] is False
    assert r_sel["structuredContent"]["active"] is True
    assert r_sel["structuredContent"]["selection"]["entities"] == ["S47", "S48"]
    save_live_selection(fig2, cleared=True)

    art_uri = f"gloss://artifact/{quote(fig2, safe='')}/mcp-store-lens"
    r_art_res = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "id": 9, "method": "resources/read", "params": {"uri": art_uri}}
    )
    assert r_art_res is not None
    assert "门店异常分析" in r_art_res["result"]["contents"][0]["text"]

    space_uri = f"gloss://space/{quote(fig2, safe='')}"
    r_sp_res = handle_jsonrpc_request(
        {"jsonrpc": "2.0", "id": 10, "method": "resources/read", "params": {"uri": space_uri}}
    )
    assert r_sp_res is not None
    sp_doc = json.loads(r_sp_res["result"]["contents"][0]["text"])
    assert sp_doc["scope"] == "figure"

    r_fail = call_mcp_tool(
        "gloss_compile_view",
        {"bundle_path": fig2, "operations": [{"op": "hide_subset", "entities": ["S47"]}]},
    )
    assert r_fail["isError"] is True
    assert "retry_guidance" in r_fail["structuredContent"]

    # Spatial Comments CRUD via MCP `gloss_comments`
    r_c_add = call_mcp_tool(
        "gloss_comments",
        {
            "action": "add",
            "target_path": fig2,
            "body": "这个点的异常原因是什么？",
            "author": "user",
            "anchor": {"kind": "element", "point_pt": [200, 150], "entities": ["S47"]},
        },
    )
    assert r_c_add["isError"] is False
    cid = r_c_add["structuredContent"]["comment"]["comment_id"]

    r_c_ls = call_mcp_tool("gloss_comments", {"action": "list", "target_path": str(showcase_dir), "status": "open"})
    assert r_c_ls["isError"] is False
    assert r_c_ls["structuredContent"]["open_count"] >= 1

    r_c_rep = call_mcp_tool(
        "gloss_comments",
        {
            "action": "reply",
            "target_path": fig2,
            "comment_id": cid,
            "body": "已查核并生成交互微件。",
            "resolve": True,
            "linked_artifacts": ["mcp-store-lens"],
        },
    )
    assert r_c_rep["isError"] is False
    assert r_c_rep["structuredContent"]["comment"]["status"] == "resolved"

    r_c_del = call_mcp_tool("gloss_comments", {"action": "delete", "target_path": fig2, "comment_id": cid})
    assert r_c_del["isError"] is False

    out_html = tmp_path / "mcp_canvas.gloss.html"
    r_canv = call_mcp_tool(
        "gloss_open_canvas",
        {"bundle_path": fig2, "out_html_path": str(out_html), "project_dir": str(showcase_dir)},
    )
    # showcase fig2.work/claims.json contains intentional claim mismatches -> MCP flags isError=True while preserving diagnostic HTML!
    assert r_canv["isError"] is True
    assert r_canv["structuredContent"]["written"] is True
    assert r_canv["structuredContent"]["gate_status"] == "FAIL"
    assert r_canv["structuredContent"]["checks"]["claims"]["status"] == "FAIL"
    assert r_canv["_meta"]["ui"]["resourceUri"] == CANVAS_RESOURCE_URI
    assert "mcp-store-lens" in r_canv["structuredContent"]["embedded_artifacts"]
    assert out_html.is_file()

    # Exporting with clean claims=[] succeeds with isError=False
    out_html_clean = tmp_path / "mcp_canvas_clean.gloss.html"
    r_canv_ok = call_mcp_tool(
        "gloss_open_canvas",
        {"bundle_path": fig2, "out_html_path": str(out_html_clean), "project_dir": str(showcase_dir), "claims": []},
    )
    assert r_canv_ok["isError"] is False
    assert r_canv_ok["structuredContent"]["written"] is True
    assert r_canv_ok["structuredContent"]["checks"]["claims"]["status"] == "NOT_RUN"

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
            "controls": [{"control_id": "C-TEST", "type": "custom_cohort_chips", "label": "Filter Campaign", "column": "campaign"}],
            "views": [{"view_id": "V-TEST", "type": "custom_lens", "title": "Custom Mini View", "html": "<div id='x'></div>", "js": "window.gloss.onUpdate(function(){});"}],
        },
    )
    assert r_ui["isError"] is False
    assert r_ui["structuredContent"]["proxied_to"] == "artifacts"
    assert "V-TEST" in r_ui["structuredContent"]["mounted_views"]

    # Verify single source of truth: mounted widget is directly readable via gloss_artifact (no dual-write!)
    r_vget = call_mcp_tool("gloss_artifact", {"action": "get", "target_path": fig2, "artifact_id": "V-TEST"})
    assert r_vget["isError"] is False
    assert "window.gloss.onUpdate" in r_vget["structuredContent"]["content"]

    r_ui_bad = call_mcp_tool(
        "gloss_mount_ui",
        {"bundle_path": fig2, "views": [{"type": "reactive_html", "title": ""}]},
    )
    assert r_ui_bad["isError"] is True
    assert r_ui_bad["structuredContent"]["error_code"] == "MISSING_AI_UI_VIEW_TITLE"

    # Cleanup artifact
    r_del = call_mcp_tool("gloss_artifact", {"action": "delete", "target_path": fig2, "artifact_id": "mcp-store-lens"})
    assert r_del["isError"] is False


def test_stdio_binary_utf8_content_length_and_ndjson_recovery() -> None:
    # Multibyte CJK JSON body framed with byte-accurate Content-Length + NDJSON ping + malformed JSON recovery
    cjk_req = {
        "jsonrpc": "2.0",
        "id": 101,
        "method": "prompts/get",
        "params": {
            "name": "gloss_author_artifact",
            "arguments": {"target_path": "图1.gloss", "goal": "构建中文交互分析微件"},
        },
    }
    cjk_bytes = json.dumps(cjk_req, ensure_ascii=False).encode("utf-8")
    frame = f"Content-Length: {len(cjk_bytes)}\r\n\r\n".encode("ascii") + cjk_bytes
    ndjson_ping = json.dumps({"jsonrpc": "2.0", "id": 102, "method": "ping"}).encode("utf-8") + b"\n"
    broken_line = b"{not valid json\n"

    inp = io.BytesIO(frame + ndjson_ping + broken_line)
    out = io.BytesIO()
    assert run_stdio_server(in_stream=inp, out_stream=out) == 0

    raw_out = out.getvalue()
    # First message is Content-Length framed
    assert raw_out.startswith(b"Content-Length:")
    hdr_end = raw_out.index(b"\r\n\r\n")
    clen = int(raw_out[:hdr_end].split(b":", 1)[1].strip())
    first_body = raw_out[hdr_end + 4 : hdr_end + 4 + clen]
    resp1 = json.loads(first_body.decode("utf-8"))
    assert resp1["id"] == 101
    assert "构建中文交互分析微件" in resp1["result"]["messages"][0]["content"]["text"]

    # Remaining output has 2 NDJSON lines (ping + parse error -32700)
    tail_lines = [ln for ln in raw_out[hdr_end + 4 + clen :].splitlines() if ln.strip()]
    assert len(tail_lines) == 2
    resp2 = json.loads(tail_lines[0].decode("utf-8"))
    resp3 = json.loads(tail_lines[1].decode("utf-8"))
    assert resp2["id"] == 102
    assert resp3["error"]["code"] == -32700

    # Batch JSON-RPC over NDJSON
    batch = [
        {"jsonrpc": "2.0", "id": 201, "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 202, "method": "prompts/list"},
    ]
    binp = io.BytesIO((json.dumps(batch) + "\n").encode("utf-8"))
    bout = io.BytesIO()
    assert run_stdio_server(in_stream=binp, out_stream=bout) == 0
    bresp = json.loads(bout.getvalue().decode("utf-8").strip())
    assert isinstance(bresp, list) and len(bresp) == 2
    assert {r["id"] for r in bresp} == {201, 202}
