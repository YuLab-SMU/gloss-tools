"""M1 & M2 verification tests: capability-shaken slim `.gloss.html`, modular Web App server,
streaming `/api/bootstrap`, HTTP `Range` binary streaming, engine RPCs, Delta SSE, and localhost CSRF/Host guardrails.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
import shutil
import threading
import time
import urllib.error
import urllib.request

import pytest

from gloss_tools.comments import add_comment
from gloss_tools.living_unit import export_living_unit, load_canvas_template
from gloss_tools.serve import create_workbench_server, load_webapp_dir

REPO_ROOT = Path(__file__).resolve().parents[3]
PROMO_BUNDLE = REPO_ROOT / "showcase" / "output" / "fig2_store_promo.gloss"
PROMO_DIR = REPO_ROOT / "showcase" / "output"


def _http_req(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: dict | None = None,
) -> tuple[int, dict[str, str], bytes]:
    raw_body = json.dumps(body).encode("utf-8") if body is not None else None
    req_hdrs = dict(headers or {})
    if raw_body is not None and "Content-Type" not in req_hdrs:
        req_hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=raw_body, headers=req_hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers.items()), err.read()


def test_m1_capability_shaken_templates_and_slim_export(tmp_path: Path) -> None:
    lite_tmpl = load_canvas_template("lite")
    full_tmpl = load_canvas_template("full")
    assert len(lite_tmpl) < 500_000, f"Expected lite template < 500 KB, got {len(lite_tmpl)}"
    assert len(full_tmpl) > 1_200_000
    assert len(lite_tmpl) < len(full_tmpl) * 0.35

    webapp_dir = load_webapp_dir()
    assert webapp_dir is not None and (webapp_dir / "index.html").is_file()
    manifest = json.loads((webapp_dir / "manifest.json").read_text(encoding="utf-8"))
    assert "assets/chunks/vendor-ag-grid.js" in manifest["files"]
    assert "assets/chunks/dense-scatter.js" in manifest["files"]
    assert "assets/chunks/layout-engine.js" in manifest["files"]
    assert manifest["files"]["assets/vendor-core.js"]["bytes"] < 60_000

    if not PROMO_BUNDLE.exists():
        pytest.skip("Promo showcase fixture not present")

    out_slim = tmp_path / "promo_review_slim.gloss.html"
    out_full = tmp_path / "promo_review_full.gloss.html"
    r_slim = export_living_unit(PROMO_BUNDLE, out_html_path=out_slim, share_mode="review", include_project_crystals=False)
    r_full = export_living_unit(PROMO_BUNDLE, out_html_path=out_full, share_mode="review", include_project_crystals=False, full_grid=True)

    assert r_slim["written"] is True and r_slim["unpack_verified"] is True
    assert r_slim["template_profile"] in ("lite", "lite-accel")
    assert r_full["template_profile"] == "full"
    assert r_slim["bytes"] < r_full["bytes"] * 0.50


def test_m2_streaming_webapp_server_security_range_and_delta_sse(tmp_path: Path) -> None:
    if not PROMO_DIR.exists():
        pytest.skip("Promo showcase directory not present")

    # Copy promo project into tmp_path so comment mutation tests never touch tracked repo files
    proj_copy = tmp_path / "proj_promo"
    shutil.copytree(PROMO_DIR, proj_copy)
    bp = proj_copy / "fig2_store_promo.gloss"

    server, ctx = create_workbench_server(bp, host="127.0.0.1", port=0)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{ctx['port']}"
        tok = ctx["session_token"]
        auth = {"X-Gloss-Token": tok}

        # 1. Health check works without token
        st, _, raw = _http_req(f"{base}/api/health")
        assert st == 200
        health = json.loads(raw)
        assert health["ok"] is True and health["webapp_mode"] is True

        # 2. GET / serves lightweight multi-file index (< 25 KB!) with injected local boot config
        st, _, raw = _http_req(f"{base}/")
        assert st == 200
        html = raw.decode("utf-8")
        assert len(raw) < 30_000, f"Expected lightweight multi-file GET / < 30 KB, got {len(raw)}"
        assert "__GLOSS_LOCAL_ENGINE__" in html
        assert tok in html

        # 3. Static asset serving with ETag + Gzip
        st, hdrs, raw_gz = _http_req(f"{base}/assets/vendor-core.js", headers={"Accept-Encoding": "gzip"})
        assert st == 200
        assert hdrs.get("Content-Encoding") == "gzip"
        assert "ETag" in hdrs
        assert len(gzip.decompress(raw_gz)) > 5_000
        st304, _, _ = _http_req(f"{base}/assets/vendor-core.js", headers={"If-None-Match": hdrs["ETag"]})
        assert st304 == 304

        # 4. Security guards: reject missing token, wrong token, and external Origin (anti-CSRF)
        st_no_tok, _, b_no_tok = _http_req(f"{base}/api/bootstrap")
        assert st_no_tok == 403 and json.loads(b_no_tok)["error_code"] == "ERR_INVALID_SESSION_TOKEN"

        st_evil, _, b_evil = _http_req(
            f"{base}/api/bootstrap",
            headers={"X-Gloss-Token": tok, "Origin": "https://evil.example.com"},
        )
        assert st_evil == 403 and json.loads(b_evil)["error_code"] == "ERR_FORBIDDEN_ORIGIN"

        # 5. Lightweight bootstrap vs full /api/state
        st_boot, _, raw_boot = _http_req(f"{base}/api/bootstrap", headers=auth)
        st_full, _, raw_full = _http_req(f"{base}/api/state", headers=auth)
        assert st_boot == 200 and st_full == 200
        boot = json.loads(raw_boot)
        assert boot["streaming"] is True
        assert boot["primary_figure_id"] == "fig2_store_promo"
        assert len(raw_boot) < len(raw_full), "Expected streaming bootstrap smaller than full state envelope"
        # Sibling crystals should start unloaded (`scene_loaded: False`)
        unloaded_sibs = [
            fid for fid, rec in boot["project_crystals"].items()
            if fid != boot["primary_figure_id"] and rec.get("scene_loaded") is False
        ]
        assert len(unloaded_sibs) >= 1

        # 6. On-demand scene fetch for sibling figure
        sib_id = unloaded_sibs[0]
        st_sc, _, raw_sc = _http_req(f"{base}/api/figures/{sib_id}/scene", headers=auth)
        assert st_sc == 200
        sc_doc = json.loads(raw_sc)
        assert sc_doc["ok"] is True and "scene/scene.svg" in sc_doc["crystal"]["bundle_files"]

        # 7. HTTP Range binary streaming (206 Partial Content)
        st_rng, rng_hdrs, rng_bytes = _http_req(
            f"{base}/api/figures/fig2_store_promo/files/asset-map.json",
            headers={**auth, "Range": "bytes=0-31"},
        )
        assert st_rng == 206
        assert len(rng_bytes) == 32
        assert rng_hdrs.get("Content-Range", "").startswith("bytes 0-31/")

        # 8. Engine RPCs: share-preview & download verified slim export
        st_prev, _, raw_prev = _http_req(
            f"{base}/api/share-preview",
            method="POST",
            headers=auth,
            body={"figure_id": "fig2_store_promo", "share_mode": "review", "single_figure": True},
        )
        assert st_prev == 200
        assert json.loads(raw_prev)["share_mode"] == "review"

        st_exp, exp_hdrs, exp_html = _http_req(
            f"{base}/api/export-living",
            method="POST",
            headers=auth,
            body={"figure_id": "fig2_store_promo", "share_mode": "review", "single_figure": True, "download": True},
        )
        assert st_exp == 200
        assert exp_hdrs.get("X-Gloss-Template-Profile") in ("lite", "lite-accel")
        assert len(exp_html) < 1_000_000

        # 9. Delta SSE pushes compact < 1 KB `delta_update` on comment mutation
        sse_events: list[tuple[str, str]] = []

        def _read_sse() -> None:
            req = urllib.request.Request(f"{base}/api/events?ws={boot['ws_id']}&token={tok}")
            with urllib.request.urlopen(req, timeout=8) as resp:
                cur_ev = ""
                for raw_line in resp:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if line.startswith("event:"):
                        cur_ev = line.split(":", 1)[1].strip()
                    elif line.startswith("data:"):
                        sse_events.append((cur_ev, line.split(":", 1)[1].strip()))
                        break

        sse_t = threading.Thread(target=_read_sse, daemon=True)
        sse_t.start()
        time.sleep(0.25)
        add_comment(bp, body="M2 delta SSE test comment", author="tester")
        sse_t.join(timeout=5)
        assert len(sse_events) == 1
        ev_name, ev_data = sse_events[0]
        assert ev_name == "delta_update"
        assert len(ev_data) < 1024, f"Delta SSE event should be < 1 KB, got {len(ev_data)} B"
        parsed_ev = json.loads(ev_data)
        assert "fig2_store_promo" in parsed_ev["changed_figures"]
        assert "comments" in parsed_ev["domains"]
    finally:
        server.shutdown()
        server.server_close()
