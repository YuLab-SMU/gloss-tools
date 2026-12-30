"""Research units use real compiled rows and scoped ledger entries, never user-supplied facts."""
import json
from pathlib import Path

import pytest

from gloss_mcp import server
from gloss_tools import add_evidence
from gloss_tools.answers import answer_context
from gloss_tools.cli import main
from gloss_tools.research_units import MARKER, export_unit, project_unit, save_unit, unit_html
from test_living_grammar import _make_rich_bundle


def _plan(root, question, gene="SPP1"):
    ctx = answer_context(root, question, {"figure": "one", "entities": [gene], "table": "raw"})
    assert ctx["ok"]
    blocks = [{"type": "rows", "refs": ["r1"]}]
    if ctx["sources"]:
        blocks.append({"type": "sources"})
    return dict(ctx["plan"], blocks=blocks)


@pytest.fixture()
def unit(tmp_path):
    bundle = _make_rich_bundle(tmp_path, "one")
    for i, domain in enumerate(("local_field", "public_world"), 1):
        add_evidence(bundle, domain, "Article" if i == 2 else "Private title", "hidden note",
                     f"https://example.org/{i}", {"entity_ids": ["SPP1"]}, evidence_id=f"EV-{i}")
    plan = _plan(tmp_path, "secret </script><script>bad()</script>")
    sources = answer_context(tmp_path, plan["question"], plan["focus"])["sources"]
    policy = {"columns": {"one/raw": ["gene"]},
              "evidence": [s["ref"] for s in sources if s["domain"] == "public_world"]}
    saved = save_unit(tmp_path, "case", plan=plan, review=policy)
    assert saved["ok"] and saved["revision"] == 1
    return tmp_path, bundle, plan, policy, Path(saved["file"])


def test_reload_append_and_explicit_revoke(unit, capsys):
    root, bundle, plan, policy, path = unit
    first = project_unit(root, "case", "archive")["turns"][0]
    assert first["plan"] == plan and "hidden note" in first["blocks"][1]["sources"][0]["summary"]
    assert save_unit(root, "case", plan=plan, unit_revision=1)["error_code"] == "DUPLICATE_TURN"
    later = _plan(root, "Another row?", "GAPDH")
    assert save_unit(root, "case", plan=later)["error_code"] == "STALE_UNIT_REVISION"
    assert save_unit(root, "case", plan=later, unit_revision=1)["revision"] == 2
    add_evidence(bundle, "public_world", "New material", "not granted", "https://example.org/3",
                 {"entity_ids": ["SPP1", "GAPDH"]}, evidence_id="EV-3")
    archive = project_unit(root, "case", "archive")
    assert archive["turns"][0] == first and "New material" not in archive["text"]  # rows only for this turn
    assert archive["turns"][1]["snapshot"] != later["snapshot"]
    review = project_unit(root, "case")
    assert "GAPDH" not in str(review) and "EV-3" not in str(review)
    assert main(["artifact", "save-unit", str(root), "--id", "case", "--unit-revision", "2", "--review", "{}"]) == 0
    capsys.readouterr()
    assert len(json.loads(path.read_text())["turns"]) == 2
    assert project_unit(root, "case")["actions"] == []
    assert main(["artifact", "unit", str(root), "--id", "case", "--share-mode", "archive"]) == 0
    assert json.loads(capsys.readouterr().out)["revision"] == 3


def test_continue_exact_live_answer_preserves_late_sources_in_history(unit):
    root, bundle, _, _, _ = unit
    old = project_unit(root, "case", "archive")["turns"][-1]["snapshot"]
    add_evidence(bundle, "public_world", "Late record", "new observation", "https://example.org/3",
                 {"entity_ids": ["SPP1"]}, evidence_id="EV-3")
    displayed = project_unit(root, "case", "archive")["turns"][-1]
    later = _plan(root, "Another row?", "GAPDH")
    assert save_unit(root, "case", plan=later, unit_revision=1, base_snapshot=old)["error_code"] == "STALE_SNAPSHOT"
    assert save_unit(root, "case", plan=later, unit_revision=1, base_snapshot=displayed["snapshot"])["ok"]
    assert project_unit(root, "case", "archive")["turns"][0] == displayed
    assert "Late record" not in project_unit(root, "case", "review")["text"]


def test_scopes_are_positive_grants_and_html_round_trips(unit):
    root, bundle, plan, policy, path = unit
    review = project_unit(root, "case")
    assert review["actions"] == ["inspect"]
    assert review["turns"][0]["blocks"] == [
        {"type": "shared_rows", "rows": [{"table": "one/raw", "cells": {"gene": "SPP1"}}]},
        {"type": "references", "sources": [{"title": "Article", "uri": "https://example.org/2"}]}]
    public = project_unit(root, "case", "public")
    assert not public["turns"] and not public["actions"]
    assert "SPP1" not in unit_html(public) and "Article" not in unit_html(public)
    assert not export_unit(root, "case", root / "public.html", share_mode="public")["ok"]
    assert not (root / "public.html").exists()
    for mode in ("archive", "review", "public"):
        view = project_unit(root, "case", mode)
        dst = root / f"{mode}.html"
        exported = export_unit(root, "case", dst, share_mode=mode, allow_public=True)
        assert exported["verified"] and exported["digest"] == view["digest"]
        raw = dst.read_text()
        assert json.loads(raw.split(MARKER, 1)[1].split("</script>", 1)[0]) == view
        assert "</script><script>bad()" not in raw
        if mode != "archive":
            for secret in ("secret", "Private title", "hidden note", "EV-1", "EV-2", "log2fc", "2.85", "example.org/1"):
                assert secret not in raw
    assert not export_unit(root, "case", bundle / "test.html")["ok"]
    assert not (bundle / "test.html").exists()


def test_invalid_inputs_and_missing_dependencies_fail_closed(unit):
    root, bundle, plan, policy, path = unit
    original = path.read_bytes()
    for invalid in ({"columns": {"one/raw": ["invented"]}}, {"evidence": ["EV-2"]},
                    {"evidence": [policy["evidence"][0].replace("EV-2", "EV-1")]}, {"html": "unsafe"}):
        assert save_unit(root, "case", review=invalid, unit_revision=1)["error_code"] == "INVALID_REVIEW_GRANT"
    assert not save_unit(root, "../case", plan=plan)["ok"]
    assert not save_unit(bundle, "case", plan=plan)["ok"]
    assert not save_unit(root, "case", plan={**plan, "answer": "injected"}, unit_revision=1)["ok"]
    assert not project_unit(root, "case", "unknown")["ok"]
    assert path.read_bytes() == original
    add_evidence(bundle, "local_field", "late", "late", "local://late", {"entity_ids": ["SPP1"]})
    view = project_unit(root, "case", "archive")
    assert "late" in view["text"] and "late" not in project_unit(root, "case")["text"]
    assert not save_unit(root, "case", plan=plan, unit_revision=1)["ok"]
    path.write_bytes(original + b" ")
    assert not project_unit(root, "case", "archive")["ok"]
    path.write_bytes(original)
    bundle.rename(root / "unmounted")
    for mode in ("review", "archive"):
        result = project_unit(root, "case", mode)
        assert not result["ok"] and "SPP1" not in str(result)


def test_mcp_reader_cannot_escape_scope(unit, monkeypatch):
    root, *_ = unit

    def rpc(method, **params):
        return server.handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})

    name = "gloss_research_unit"
    uri = server.UNIT_RESOURCE_URI
    owner = rpc("tools/call", name=name, arguments=dict(target_path=str(root), unit_id="case", share_mode="archive"))
    assert "secret" in owner["result"]["content"][0]["text"]
    for mode in ("review", "public"):
        monkeypatch.setattr(server, "_UNIT_SCOPE", (str(root), "case", mode))
        [tool] = rpc("tools/list")["result"]["tools"]
        assert tool["name"] == name and not tool["inputSchema"]["properties"]
        assert tool["_meta"]["ui"]["resourceUri"] == uri
        assert not rpc("prompts/list")["result"]["prompts"]
        assert not rpc("resources/templates/list")["result"]["resourceTemplates"]
        [resource] = rpc("resources/read", uri=uri)["result"]["contents"]
        assert resource["mimeType"] == "text/html;profile=mcp-app" and "SPP1" not in resource["text"]
        result = rpc("tools/call", name=name, arguments={})["result"]
        assert result["structuredContent"] == project_unit(root, "case", mode)
        assert result["content"][0]["text"] == result["structuredContent"]["text"]
        assert "secret" not in str(result)
        for method, args in [("tools/call", dict(name="gloss_artifact")),
                             ("tools/call", dict(name=name, arguments={"share_mode": "archive"})),
                             ("tools/call", dict(name=name, arguments={"unit_id": "other"})),
                             ("resources/read", dict(uri=server.CANVAS_RESOURCE_URI)),
                             ("prompts/get", dict(name="gloss_author_artifact"))]:
            assert "error" in rpc(method, **args)
        assert server.call_mcp_tool("gloss_query", {})["isError"]


def test_preview_is_an_isolated_reader_and_revocation_invalidates_its_url(unit):
    import threading
    from urllib.error import HTTPError
    from urllib.request import urlopen

    from gloss_tools.daemon import _http_json
    from gloss_tools.serve import create_workbench_server

    root, *_ = unit
    owner, state = create_workbench_server(root, port=0)
    worker = threading.Thread(target=owner.serve_forever, daemon=True)
    worker.start()
    try:
        address = f"http://127.0.0.1:{state['port']}"
        token = state["session_token"]
        ws = state["active_ws_id"]
        route = f"{address}/api/unit?unit=case&ws={ws}"
        assert _http_json(route)[0] == 403
        assert _http_json(route, token=token)[1] == project_unit(root, "case", "review")
        assert _http_json(route + "&share_mode=archive&share_mode=review", token=token)[0] == 400
        assert _http_json(address + "/?unit=&share_mode=archive&ws=" + ws)[0] == 404
        preview = f"{address}/api/unit/preview"
        body = {"unit_id": "case", "ws_id": ws, "digest": project_unit(root, "case")["digest"], "share_mode": "review"}
        assert _http_json(preview, method="POST", token=token, body={**body, "share_mode": "archive"})[0] == 400
        status, info = _http_json(preview, method="POST", token=token, body=body)
        assert status == 200
        link = info["url"]
        origin = link.rsplit("/", 1)[0]
        assert origin != address
        with urlopen(link, timeout=3) as response:
            data = response.read().decode()
        assert "SPP1" in data and "secret" not in data and token not in data
        for url in (origin + "/", origin + "/api/bootstrap", link + "?share_mode=archive"):
            with pytest.raises(HTTPError) as error:
                urlopen(url, timeout=3)
            assert error.value.code == 404
        assert save_unit(root, "case", review={}, unit_revision=1)["ok"]
        with pytest.raises(HTTPError) as error:
            urlopen(link, timeout=3)
        assert error.value.code == 410
    finally:
        owner.shutdown()
        owner.server_close()
        worker.join(timeout=3)


def test_live_unit_policy_is_persistent_and_monotone(unit, tmp_path):
    from gloss_mcp.unit_session import UnitSession

    root, *_, policy, artifact = unit
    access = tmp_path / "session.json"
    session = UnitSession(root, "case", access)
    before = artifact.read_bytes()
    assert session.grant("review", create=True)["digest"] == project_unit(root, "case")["digest"]
    config = session.vscode_config()["servers"]["Gloss"]
    assert config["type"] == "stdio" and config["args"][-1] == str(access)
    assert "secret" not in str(config)
    with pytest.raises(ValueError):
        UnitSession(root, "other", access).policy()
    with pytest.raises(FileExistsError):
        session.grant("archive", create=True)
    with pytest.raises(ValueError):
        session.grant("archive")
    with pytest.raises(ValueError):
        UnitSession(root, "case", root / "one.gloss" / "bad.json")
    assert session.grant("public")["mode"] == "public"
    assert UnitSession(root, "case", access).policy() == "public"
    with pytest.raises(ValueError):
        UnitSession(root, "case", access).grant("review")
    assert artifact.read_bytes() == before


def test_session_rejects_bad_read_and_private_inbox_arguments(unit):
    from gloss_mcp.unit_session import DENIED, OPEN, READ, SUBMIT, UnitSession

    root, *_ = unit
    path = root / "session.json"
    session = UnitSession(root, "case", path)
    session.grant("review", create=True)
    assert session.call(OPEN, {"share_mode": "archive"}) == DENIED
    assert session.call(READ, {"instance": "viewer", "mode": "archive"}) == DENIED
    assert session.call(READ, {"instance": "../other"}) == DENIED
    assert session.call(SUBMIT, {"seen": project_unit(root, "case")["digest"], "prompt": "unauthorized"}) == DENIED
    assert not path.with_suffix(".inbox.jsonl").exists()
    assert session.call("gloss_artifact", {"action": "get"}) == DENIED
    path.unlink()
    assert session.call(OPEN, {}) == DENIED
    assert session.call(READ, {"instance": "viewer"}) == DENIED


def test_session_bookmarks_only_restore_the_exact_owner_view(unit, tmp_path):
    from gloss_mcp.unit_session import DENIED, READ, UnitSession

    root, *_ = unit
    path = tmp_path / "reader.json"
    session = UnitSession(root, "case", path)
    digest = session.grant("archive", create=True)["digest"]
    data = {"instance": "a", "seen": digest, "bookmark": [0, 1, 2]}
    for bad in ([-1, 2], [True, 0], [0, "private"], [1], [0] * 67, {}, None):
        assert session.call(READ, dict(data, bookmark=bad)) == DENIED
    for _ in range(2):
        assert session.call(READ, data)["structuredContent"]["unchanged"]
    log = path.with_suffix(".events.jsonl").read_text()
    assert log.count('"event": "bookmark"') == 1 and "private" not in log
    read = {"instance": "b", "bookmark": []}
    restored = UnitSession(root, "case", path).call(READ, read)["structuredContent"]
    assert restored["view"] == project_unit(root, "case", "archive")
    assert restored["bookmark"] == data["bookmark"]
    assert not session._resume("sha256:" + "0" * 64)
    for mode in ("review", "public"):
        session.grant(mode)
        result = UnitSession(root, "case", path).call(READ, read)["structuredContent"]
        assert result == project_unit(root, "case", mode)
        assert not session._resume(digest)


def test_export_is_bound_to_the_reviewed_projection(unit, capsys):
    root, *_ = unit
    view = project_unit(root, "case")
    target = root / "review.html"
    request = {"action": "export_unit", "target_path": str(root), "unit_id": "case",
               "out_html_path": str(target), "expect_digest": view["digest"]}
    assert save_unit(root, "case", review={}, unit_revision=1)["ok"]
    result = server.call_mcp_tool("gloss_artifact", request)
    assert result["isError"], "a changed review must not be written under an earlier approval"
    assert not target.exists()
    args = ["artifact", "export-unit", str(root), "--id", "case", "--out", str(target), "--expect-digest"]
    assert main(args + [view["digest"]]) == 1
    assert json.loads(capsys.readouterr().out)["error_code"] == "STALE_UNIT_VIEW"
    assert not target.exists()
    new = project_unit(root, "case")
    assert main(args + [new["digest"]]) == 0
    assert json.loads(capsys.readouterr().out)["digest"] == new["digest"]
    assert 'SPP1' not in target.read_text()


def test_numeric_answer_grants_only_the_displayed_cell(unit):
    root, _, plan, *_ = unit
    value = dict(plan, blocks=[{"type": "value", "ref": "r1", "field": "log2fc"}])
    policy = {"columns": {"one/raw": ["log2fc"]}}
    assert save_unit(root, "numeric", plan=value, review=policy)["ok"], "value grant rejected"
    view = project_unit(root, "numeric")
    assert view["turns"][0]["blocks"][0]["rows"] == [{"table": "one/raw", "cells": {"log2fc": "2.85"}}]
    assert "secret" not in str(view) and "SPP1" not in str(view)
    assert not save_unit(root, "numeric", unit_revision=1, review={"columns": {"one/raw": ["gene"]}})["ok"]


def test_generic_artifacts_cannot_replace_unit_or_shadow_its_file(unit):
    from gloss_tools import put_artifact

    root, _, _, _, path = unit
    before = path.read_bytes()
    for name, kwargs in [("case", {}), ("copy", {"kind": "research_unit"}), ("shadow", {"filename": "case.json"})]:
        result = put_artifact(root, name, {"anything": True}, **kwargs)
        assert not result["ok"], "research unit storage must be reserved for validated saves"
        assert path.read_bytes() == before


def test_json_output_cannot_target_a_source_crystal(unit, capsys):
    root, bundle, plan, *_ = unit
    path = bundle / "answer.json"
    code = main(["artifact", "preview", str(root), "--plan", json.dumps(plan), "--out", str(path)])
    assert code == 1, "a read-only preview must refuse output inside the source"
    assert not path.exists()
    assert json.loads(capsys.readouterr().out)["error_code"] == "ERR_MUTATE_READONLY_CRYSTAL"
