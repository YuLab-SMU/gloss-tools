"""Optional integration test. Run on an existing unit with Playwright and the engine/MCP on PYTHONPATH.

python packages/canvas/tests/verify_research_unit.py PROJECT UNIT_ID --chrome /path/to/chrome
Uses a local test host for the App protocol. Never generates questions, modifies the unit or publishes a file.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import sync_playwright

from gloss_tools.research_units import export_unit, open_unit, project_unit, unit_html

TOOL = "gloss_research_unit"
RESOURCE = "ui://gloss/research-unit"
HOST = """<!doctype html><meta charset=utf-8>
<style>body{margin:0}iframe{display:block;border:none;width:100vw;height:100vh}</style>
<iframe sandbox="allow-scripts" title="Research unit"></iframe><script>
const frame = document.querySelector("iframe");
window.send = data => frame.contentWindow.postMessage({jsonrpc:"2.0", ...data}, "*");
addEventListener("message", ev => {
  const m = ev.data;
  if (ev.source !== frame.contentWindow || m.jsonrpc !== "2.0") return;
  if (m.method === "ui/initialize") {
    send({id:m.id, result:{protocolVersion:"2026-01-26", hostContext:{},
      hostInfo:{name:"gloss-local-test",version:"1"}, hostCapabilities:{message:{}}}});
  } else if (m.method === "ui/notifications/initialized") {
    window.ready = true;
  } else if (m.method === "ui/message") {
    window.lastPrompt = m.params.content[0].text;
    send({id:m.id, result:{}});
  }
});
</script>"""


@contextmanager
def stdio(*args):
    with subprocess.Popen([sys.executable, "-m", "gloss_mcp", *args], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as process:
        seq = 0

        def rpc(method, **params):
            nonlocal seq
            seq += 1
            req = dict(jsonrpc="2.0", id=seq, method=method, params=params)
            print(json.dumps(req), file=process.stdin, flush=True)
            res = json.loads(process.stdout.readline())
            assert res["id"] == seq
            return res

        assert "result" in rpc("initialize", protocolVersion="2025-03-26", capabilities={},
                               clientInfo={"name": "unit-test", "version": "1"})
        print(json.dumps(dict(jsonrpc="2.0", method="notifications/initialized")), file=process.stdin, flush=True)
        yield rpc


def from_mcp(project, uid, mode):
    owner = mode == "archive"
    args = [] if owner else ["--unit-project", project, "--unit-id", uid, "--unit-mode", mode]
    with stdio(*args) as rpc:
        tools = rpc("tools/list")["result"]["tools"]
        [tool] = [t for t in tools if t["name"] == TOOL]
        assert tool["_meta"]["ui"]["resourceUri"] == RESOURCE
        if not owner:
            assert len(tools) == 1 and tool["inputSchema"]["properties"] == {}
            assert [r["uri"] for r in rpc("resources/list")["result"]["resources"]] == [RESOURCE]
            assert not rpc("prompts/list")["result"]["prompts"]
            assert not rpc("resources/templates/list")["result"]["resourceTemplates"]
            assert "error" in rpc("tools/call", name="gloss_artifact", arguments={"action": "list"})
            assert "error" in rpc("tools/call", name=TOOL, arguments={"share_mode": "archive"})
            assert "error" in rpc("resources/read", uri="ui://gloss/canvas")
        [resource] = rpc("resources/read", uri=RESOURCE)["result"]["contents"]
        assert resource["mimeType"] == "text/html;profile=mcp-app"
        kwargs = dict(target_path=str(project), unit_id=uid, share_mode=mode) if owner else {}
        result = rpc("tools/call", name=TOOL, arguments=kwargs)["result"]
        view = result["structuredContent"]
        assert view["ok"] and result["content"][0]["text"] == view["text"]
        assert view == project_unit(project, uid, mode)
        cmd = [sys.executable, "-m", "gloss_tools", "artifact", "unit", project, "--id", uid, "--share-mode", mode]
        assert view == json.loads(subprocess.check_output(cmd))
        return result, resource["text"]


def inspect(frame, view):
    root = frame.locator('#unit[data-digest="' + view["digest"] + '"]')
    root.wait_for(timeout=6000)
    assert root.get_attribute("data-mode") == view["share_mode"]
    assert root.locator("textarea").count() == int("follow_up" in view["actions"])
    assert root.evaluate("(n) => n.scrollWidth <= n.clientWidth + 1")
    if not view["turns"]:
        assert root.locator("section,textarea,button,table,a,.gu-metric,h1").count() == 0
    for index, turn in enumerate(view["turns"]):
        if len(view["turns"]) > 1:
            root.locator(".gu-actions button").nth(index).click()
        assert root.locator("h1").text_content() == turn["question"]
        if turn["summary"] and turn["summary"] != " · ".join(b["type"] for b in turn["blocks"]):
            assert turn["summary"] in root.text_content()
        cards = root.locator(".gu-metric")
        for i in range(cards.count()):
            card = cards.nth(i)
            [fact] = [f for f in turn["facts"] if f["id"] == card.get_attribute("data-check")]
            assert card.get_attribute("data-verdict") == fact["verdict"]
            if "difference" in fact:
                assert float(card.locator("strong").text_content()) == fact["difference"]
                for k in ("focus", "reference"):
                    assert str(fact[k]).removesuffix(".0") in card.text_content()
        for j, block in enumerate(turn["blocks"]):
            if len(turn["blocks"]) > 1:
                root.locator(".gu-tabs button").nth(j).click()
            section = root.locator("section[data-answer-block]:visible")
            assert section.get_attribute("data-answer-block") == block["type"]
            text = section.text_content()
            for source in block.get("sources", []):
                for key in ("title", "uri", "summary", "ref"):
                    assert not source.get(key) or source[key] in text
            for row in block.get("rows", []):
                assert row["table"] in text
                for k, v in row["cells"].items():
                    assert k in text and (v is None or str(v) in text)
            for h in block.get("reports", []) or ([block["hypothesis"]] if "hypothesis" in block else []):
                for check in h["checks"]:
                    assert check["id"] in text
        if len(turn["blocks"]) > 1:
            root.locator(".gu-tabs button").first.click()
    if view["share_mode"] != "archive":
        assert not root.locator("[data-source],.gu-follow,.gu-actions button,.ga-receipt,.gu-metric").count()
    return root


def verify(project, uid, chrome, folder):
    logs = {}
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome)
        app = browser.new_page(viewport={"width": 504, "height": 940})
        app.route("http://localhost/app-test", lambda route: route.fulfill(content_type="text/html", body=HOST))
        app.goto("http://localhost/app-test")
        canvas = browser.new_page(viewport={"width": 1376, "height": 940})
        offline = browser.new_page(viewport={"width": 1040, "height": 900})
        for page in (app, canvas, offline):
            page.set_default_timeout(5000)
            page.on("pageerror", lambda e: errors.append(str(e)))
        offline.context.set_offline(True)
        template = None
        for mode in ("archive", "review", "public"):
            result, html = from_mcp(project, uid, mode)
            view = result["structuredContent"]
            owner = mode == "archive"
            if template is None:
                template = html
                app.evaluate("html => frame.srcdoc = html", html)
                app.wait_for_function("() => window.ready")
            assert template == html
            app.evaluate("r => send({method:'ui/notifications/tool-result',params:r})", result)
            app_root = inspect(app.frames[1], view)
            if owner:
                app_root.locator("header button").click()
                app_root.locator("textarea").fill("test draft")
                app_root.locator(".gu-primary").click()
                app.wait_for_function("() => window.lastPrompt?.endsWith('test draft')")
                assert uid in app.evaluate("window.lastPrompt")
            else:
                assert "test draft" not in app_root.inner_html()

            opened = open_unit(project, uid, mode)
            assert opened["digest"] == view["digest"]
            response = canvas.goto(opened["url"])
            assert response.ok
            if owner:
                canvas.frame_locator("#gu-canvas iframe").locator("#unit[data-digest]").wait_for()
                surface = canvas.locator("#gu-canvas iframe").element_handle().content_frame()
            else:
                assert "__GLOSS_LOCAL_ENGINE__" not in response.text()
                assert canvas.request.get(opened["url"] + "?share_mode=archive").status == 404
                origin = opened["url"].rsplit("/", 1)[0]
                assert canvas.request.get(origin + "/api/bootstrap").status == 404
                assert canvas.request.get(origin + "/").status == 404
                surface = canvas.main_frame
            inspect(surface, view)
            assert json.loads(surface.locator("#unit-payload").text_content()) == view
            path = folder / (mode + ".html")
            if mode == "public":
                assert export_unit(project, uid, path, share_mode=mode)["error_code"] == "PUBLIC_CONFIRMATION_REQUIRED"
                path.write_text(unit_html(view), encoding="utf-8")  # local preview only
            else:
                assert export_unit(project, uid, path, share_mode=mode)["digest"] == view["digest"]
            offline.goto(path.as_uri())
            offline_root = inspect(offline.main_frame, view)
            assert json.loads(offline.locator("#unit-payload").text_content()) == view
            if owner:
                offline_root.locator("header button").click()
                offline_root.locator("textarea").fill("test draft")
                offline_root.locator(".gu-primary").click()
                assert uid in offline_root.locator("pre:visible").inner_text()
            logs[mode] = {"digest": view["digest"], "actions": view["actions"], "turns": len(view["turns"]),
                          "surfaces": ["MCP text + CLI", "MCP App (local test host)", "Canvas",
                                       "offline HTML preview" if mode == "public" else "offline HTML"]}
        app.evaluate("() => send({method:'ui/resource-teardown',id:50,params:{}})")
        app.frames[1].locator("#unit:not([data-digest])").wait_for()
        browser.close()
        assert not errors, errors
    return logs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("unit_id")
    parser.add_argument("--chrome")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(verify(args.project.resolve(), args.unit_id, args.chrome, Path(temp)), indent=2))
