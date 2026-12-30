"""Live answer commands, version transitions, and real localhost transport."""
import json
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from gloss_mcp.server import call_mcp_tool
from gloss_tools import add_evidence, load_bundle, upsert_hypothesis
from gloss_tools.answers import answer_context, preview_answer
from gloss_tools.cli import main
from gloss_tools.live_answers import LiveAnswers
from gloss_tools.serve import create_workbench_server
from test_closed_loop_plugins import _make_minimal_bundle
from test_living_grammar import _make_rich_bundle


def _base(t):
    return dict(task_id=t["task_id"], base_revision=t["revision"], base_snapshot=t["snapshot"])


def _plan(root):
    ctx = answer_context(root, "Where?", {"figure": "one", "entities": ["SPP1"], "table": "raw"})
    return dict(ctx["plan"], blocks=[{"type": "rows", "refs": ["r1"]}])


def test_project_tasks_have_exact_bases_and_close_without_writes(tmp_path):
    _make_rich_bundle(tmp_path, "one")
    files = {f: f.stat().st_mtime_ns for f in tmp_path.rglob("*")}
    a = LiveAnswers(tmp_path, "a")
    plan = _plan(tmp_path)
    assert a.updates(None) is None
    first = a.command(dict(action="publish", plan=plan))
    assert first["revision"] == 1 and first["kind"] == "mount"
    assert a.updates(None)["sync"]
    assert not a.command(dict(action="close", **{**_base(first), "base_snapshot": "wrong"}))["ok"]
    assert a.updates(1) is None
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda _: a.command(dict(action="publish", plan=plan, **_base(first))), range(2)))
    patch, = [r for r in replies if r["ok"]]
    assert patch["kind"] == "patch" and patch["revision"] == 2 and patch["changed"] == []
    assert a.updates(1)["events"][0]["blocks"] == []
    assert LiveAnswers(tmp_path, "b").command(dict(action="close", **_base(patch)))["error_code"] == "TASK_GONE"
    ack = dict(action="receipt", **_base(patch), kept=["rows"], changed=[], mounted=[], alerts=[],
               rendered=True, preserved=True, visible=True)
    assert not a.command(ack)["ok"]
    assert a.command({**ack, "mounted": ["rows"]})["ok"]
    assert a.command({**ack, "mounted": ["rows"], "client": "other", "visible": False})["ok"]
    current = a.command({"action": "live"})["tasks"][0]
    assert current["receipt"]["gate_status"] == "PASS"
    assert [r["visible"] for r in current["receipts"]] == [True, False]
    assert a.command(dict(action="close", **_base(patch)))["removed"] == ["rows"]
    assert a.updates(None)["events"] == []
    assert a.command(dict(action="publish", plan=plan, **_base(patch)))["error_code"] == "TASK_GONE"
    assert {f: f.stat().st_mtime_ns for f in tmp_path.rglob("*")} == files


def test_ledger_changes_only_rebind_affected_blocks(tmp_path):
    a = _make_rich_bundle(tmp_path, "one")
    b = _make_rich_bundle(tmp_path, "two")
    cap = load_bundle(b).capture_id
    c = {"check_id": "C1", "compared_feature": "log2fc", "bound_capture_id": cap,
         "target_scope": "two.gloss:raw", "verdict": "refutes"}
    upsert_hypothesis(a, "log2fc and padj", hypothesis_id="H1", reverification_checks=[c])
    upsert_hypothesis(a, "Unknown", hypothesis_id="H2", reverification_checks=[{"check_id": "C2", "verdict": "unmeasured"}])
    add_evidence(a, "local_field", "A", "note", "local://a", {"entity_ids": ["SPP1"]})
    focus = {"figure": "one", "hypothesis_id": "*", "entities": ["SPP1", "log2fc", "padj"]}
    ctx = answer_context(tmp_path, "What was tested?", focus)
    assert len(ctx["coverage"]) == 2
    plan = dict(ctx["plan"], blocks=[{"type": "rows", "refs": ["r1"]}, {"type": "sources"}])
    assert preview_answer(tmp_path, plan)["error_code"] == "MISSING_COVERAGE"
    plan["blocks"].insert(0, {"type": "coverage"})
    live = LiveAnswers(tmp_path, "ws")
    task = live.command(dict(action="publish", plan=plan))
    assert "REFUTES" in task["warnings"] and "UNMEASURED" in task["warnings"]
    add_evidence(a, "local_field", "B", "unrelated", "local://b", {"entity_ids": ["OTHER"]})
    assert live.updates(1) is None
    add_evidence(a, "local_field", "C", "mentions only", "local://c", {"entity_ids": ["padj"]})
    event, = live.updates(1)["events"]
    assert event["kind"] == "rebase" and event["base_snapshot"] == task["snapshot"] != event["snapshot"]
    assert event["changed"] == ["sources"] and len(event["blocks"]) == 1
    assert live.command(dict(action="publish", plan=plan, **_base(task)))["error_code"] == "STALE_TASK"
    assert live.command(dict(action="publish", plan=plan, **_base(event)))["error_code"] == "STALE_SNAPSHOT"
    upsert_hypothesis(a, "log2fc and padj", hypothesis_id="H1", reverification_checks=[
        c, {**c, "check_id": "C3", "compared_feature": "padj", "verdict": "supports"}])
    event, = live.updates(2)["events"]
    assert event["changed"] == ["coverage"] and event["revision"] == 3 and "padj" in event["summary"]
    assert sorted(len(h["checks"]) for h in event["blocks"][0]["reports"]) == [1, 2]
    assert live.updates(3) is None
    # Replace the upstream bundle with a separately compiled fixture. Neither crystal is edited.
    b.rename(tmp_path / "previous")
    _make_minimal_bundle(b, capture_id="next", raw_cols=["log2fc"], raw_rows=[[10]])
    expired, = live.updates(3)["events"]
    assert expired["kind"] == "invalidate" and expired["warnings"] == ["CAPTURE_CHANGED"]
    assert expired["blocks"] == [] and expired["removed"] == event["order"]
    assert live.updates(None)["events"][0]["blocks"] == []
    assert "stale" in [r["kind"] for r in live.command({"action": "live"})["history"]]


def test_daemon_transport_and_workspace_binding(tmp_path, monkeypatch, capsys):
    fig = _make_rich_bundle(tmp_path, "one")
    server, info = create_workbench_server(fig, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    sf = tmp_path / "test-state.json"
    sf.write_text(json.dumps({"host": "127.0.0.1", "port": info["port"], "token": info["session_token"]}))
    monkeypatch.setenv("GLOSS_DAEMON_STATE_FILE", str(sf))
    try:
        args = dict(action="publish", plan=_plan(tmp_path), target_path=str(tmp_path))
        r = call_mcp_tool("gloss_artifact", args)["structuredContent"]
        assert r["kind"] == "mount"
        assert main(["artifact", "live", str(tmp_path)]) == 0
        assert json.loads(capsys.readouterr().out)["tasks"][0]["task_id"] == r["task_id"]
        url = f"http://127.0.0.1:{info['port']}/api/events?ws={info['active_ws_id']}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"X-Gloss-Token": info["session_token"]}), timeout=3) as s:
            assert s.readline().strip() == b": connected"
            assert not s.readline().strip()
            assert s.readline().strip() == b"event: answer_update"
            batch = json.loads(s.readline().split(b": ", 1)[1])
            assert batch["sync"] and batch["events"][0]["order"] == ["rows"]
        args["target_path"] = str(tmp_path / "different")
        assert call_mcp_tool("gloss_artifact", args)["structuredContent"]["error_code"] == "WORKSPACE_NOT_MOUNTED"
        assert main(["artifact", "close", str(tmp_path), "--task-id", r["task_id"],
                     "--base-revision", "1", "--base-snapshot", r["snapshot"]]) == 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
