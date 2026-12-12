"""M3 verification tests: single-instance local Web App daemon, multi-workspace dynamic mounting,
hot discovery of newly dropped `.gloss` bundles, CLI `glt open`/`glt server`, and MCP `gloss_open_canvas` / `gloss_export_living`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import threading
import time
import urllib.request

import pytest

from gloss_mcp.server import call_mcp_tool
from gloss_tools.cli import main as cli_main
from gloss_tools.daemon import daemon_status, ensure_webapp_daemon, stop_daemon

REPO_ROOT = Path(__file__).resolve().parents[3]
PROMO_BUNDLE = REPO_ROOT / "showcase" / "output" / "fig2_store_promo.gloss"


def test_m3_single_instance_daemon_multi_workspace_and_mcp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    if not PROMO_BUNDLE.exists():
        pytest.skip("Promo showcase bundle not present")

    # Create two isolated project directories
    proj1 = tmp_path / "proj_alpha"
    proj2 = tmp_path / "proj_beta"
    proj1.mkdir()
    proj2.mkdir()
    b1 = proj1 / "fig_a.gloss"
    b2 = proj2 / "fig_b.gloss"
    shutil.copytree(PROMO_BUNDLE, b1)
    shutil.copytree(PROMO_BUNDLE, b2)

    state_file = tmp_path / "daemon_state.json"
    monkeypatch.setenv("GLOSS_DAEMON_STATE_FILE", str(state_file))

    try:
        # 1. Initially stopped
        st0 = daemon_status(state_file=state_file)
        assert st0["running"] is False

        # 2. First mount spawns detached single-instance daemon on free localhost port
        r1 = ensure_webapp_daemon(b1, host="127.0.0.1", port=0, open_browser=False, state_file=state_file)
        assert r1["ok"] is True
        assert r1["mode"] == "webapp"
        assert r1["reused_daemon"] is False
        assert r1["primary_figure_id"] == "fig_a"
        assert state_file.is_file()
        pid1 = r1["pid"]
        port1 = r1["port"]

        # 3. Second mount on DIFFERENT project reuses exact same daemon PID & port with zero port conflict!
        t0 = time.perf_counter()
        r2 = ensure_webapp_daemon(b2, host="127.0.0.1", port=0, open_browser=False, state_file=state_file)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert r2["ok"] is True
        assert r2["reused_daemon"] is True
        assert r2["pid"] == pid1
        assert r2["port"] == port1
        assert r2["primary_figure_id"] == "fig_b"
        assert len(r2["workspaces"]) == 2
        assert elapsed_ms < 1500.0

        # 4. Hot discovery: dropping a new `.gloss` figure into proj1 emits `figures_added` over SSE!
        sf_data = json.loads(state_file.read_text(encoding="utf-8"))
        tok = sf_data["token"]
        sse_events: list[dict] = []

        def _watch_sse() -> None:
            req = urllib.request.Request(f"http://127.0.0.1:{port1}/api/events?ws={r1['ws_id']}&token={tok}")
            with urllib.request.urlopen(req, timeout=8) as resp:
                for raw_line in resp:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if line.startswith("data:"):
                        sse_events.append(json.loads(line.split(":", 1)[1].strip()))
                        break

        wt = threading.Thread(target=_watch_sse, daemon=True)
        wt.start()
        time.sleep(0.25)
        shutil.copytree(PROMO_BUNDLE, proj1 / "fig_new_r_drop.gloss")
        wt.join(timeout=5)
        assert len(sse_events) == 1
        assert "fig_new_r_drop" in sse_events[0]["figures_added"]
        assert sse_events[0]["project_changed"] is True

        # 5. MCP `gloss_open_canvas` default auto mode reuses daemon WITHOUT writing any .gloss.html clutter!
        before_htmls = list(proj1.glob("*.html"))
        mcp_open = call_mcp_tool("gloss_open_canvas", {"bundle_path": str(b1)})
        assert mcp_open["isError"] is False
        sc = mcp_open["structuredContent"]
        assert sc["mode"] == "webapp"
        assert sc["reused_daemon"] is True
        assert sc["pid"] == pid1
        assert list(proj1.glob("*.html")) == before_htmls

        # 6. Dedicated MCP `gloss_export_living` exports verified slim single-file `.gloss.html`
        exp_path = tmp_path / "advisor_review.gloss.html"
        mcp_exp = call_mcp_tool(
            "gloss_export_living",
            {"bundle_path": str(b1), "out_html_path": str(exp_path), "share_mode": "review", "single_figure": True, "claims": []},
        )
        assert mcp_exp["isError"] is False
        assert mcp_exp["structuredContent"]["written"] is True
        assert mcp_exp["structuredContent"]["template_profile"] in ("lite", "lite-accel")
        assert exp_path.is_file() and exp_path.stat().st_size < 1_000_000

        # 7. CLI `glt server status` & `glt server stop`
        rc_st = cli_main(["server", "status"])
        assert rc_st == 0
        st_out = json.loads(capsys.readouterr().out)
        assert st_out["running"] is True and st_out["pid"] == pid1

        rc_sp = cli_main(["server", "stop"])
        assert rc_sp == 0
        sp_out = json.loads(capsys.readouterr().out)
        assert sp_out["stopped"] is True
        assert daemon_status(state_file=state_file)["running"] is False
    finally:
        stop_daemon(state_file=state_file)
        assert not state_file.exists()
