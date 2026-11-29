"""Local Interactive Workbench Server (`glt open`) with Real-Time SSE Agent-to-Canvas Bridge."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import time
from typing import Any
import webbrowser

from .audit import audit_bundle
from .bundle import load_bundle
from .living_unit import build_crystal_envelope, load_canvas_template
from .project_graph import build_project_index
from .view_compiler import compile_view
from .workspace import (
    accrete_context,
    add_evidence,
    drive_workbench,
    init_workspace,
    mount_ai_ui,
    read_agent_inbox,
    record_decision,
    submit_agent_inbox,
    upsert_hypothesis,
)


def _resolve_target_bundles(target: Path) -> tuple[Path, Path]:
    """Return `(primary_bundle_path, project_dir)` from either a `.gloss` path or a directory of figures."""
    p = target.resolve()
    if p.is_file() or (p.is_dir() and (p / "asset-map.json").is_file()):
        b = load_bundle(p)
        return b.path, b.stem_path().parent
    if p.is_dir():
        idx = build_project_index(p, write_index=True)
        figs = idx.get("figures") or []
        if not figs:
            raise FileNotFoundError(f"No .gloss bundles found inside directory: {p}")
        preferred = next(
            (
                f
                for f in figs
                if any(tok in str(f.get("figure_id", "")) for tok in ("nm2_", "promo", "fig2_"))
            ),
            figs[0],
        )
        first_bp = p / str(preferred["bundle_path"])
        return first_bp, p
    raise FileNotFoundError(f"Target path not found: {p}")


def _discover_showcase_projects(active_project_dir: Path) -> list[dict[str, Any]]:
    """Discover sibling showcase project directories so the Workbench UI can switch cases in 1 click."""
    active_resolved = active_project_dir.resolve()
    parent = active_resolved.parent
    candidates: list[Path] = []
    for preferred_name in ("output_natmed", "output"):
        cand = parent / preferred_name
        if cand.is_dir() and list(cand.glob("*.gloss")):
            candidates.append(cand.resolve())
    if active_resolved not in candidates and list(active_resolved.glob("*.gloss")):
        candidates.insert(0, active_resolved)

    labels = {
        "output_natmed": "Nat Med 2024 · ggtree + clusterProfiler",
        "output": "连锁咖啡促销复盘 · 4-Engine 基准",
    }
    out: list[dict[str, Any]] = []
    for cdir in candidates:
        n_figs = len(list(cdir.glob("*.gloss")))
        out.append(
            {
                "id": cdir.name,
                "label": labels.get(cdir.name, f"{cdir.name} ({n_figs} crystals)"),
                "path": str(cdir),
                "n_figures": n_figs,
                "active": cdir == active_resolved,
            }
        )
    return out


def _project_sidecar_fingerprint(project_dir: Path) -> float:
    """Fast mtime scan across `.gloss.work/`, `.gloss.view/`, and `.gloss-project.json` to detect Agent CLI/MCP writes."""
    latest = 0.0
    idx = project_dir / ".gloss-project.json"
    if idx.is_file():
        latest = max(latest, idx.stat().st_mtime)
    for sub in project_dir.glob("*.gloss.*"):
        if sub.is_dir():
            for fp in sub.rglob("*.json"):
                try:
                    latest = max(latest, fp.stat().st_mtime)
                except OSError:
                    pass
    return latest


def serve_workbench(
    target_path: str | Path,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> None:
    """Start localhost workbench with SSE live push so external Agent MCP / CLI actions animate the canvas in real time."""
    primary_bp, project_dir = _resolve_target_bundles(Path(target_path))
    srv_state: dict[str, Path] = {"primary_bp": primary_bp, "project_dir": project_dir}

    def _hydrate_env() -> dict[str, Any]:
        env = build_crystal_envelope(
            srv_state["primary_bp"],
            project_dir=srv_state["project_dir"],
            include_project_crystals=True,
        )
        env["live_server"] = True
        env["active_project_id"] = srv_state["project_dir"].name
        env["available_projects"] = _discover_showcase_projects(srv_state["project_dir"])
        return env

    def _bundle_for_fig(fig_id: str | None) -> Path:
        if not fig_id:
            return srv_state["primary_bp"]
        cand = srv_state["project_dir"] / f"{fig_id}.gloss"
        if cand.exists():
            return cand
        return srv_state["primary_bp"]

    class WorkbenchHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, data: dict[str, Any]) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/", "/index.html"):
                env = _hydrate_env()
                safe_json = json.dumps(env, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
                tmpl = load_canvas_template()
                marker = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'
                html_doc = tmpl.replace(
                    marker, f'<script id="gloss-crystal-payload" type="application/gloss+json">{safe_json}</script>', 1
                )
                raw = html_doc.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if self.path == "/api/state":
                self._send_json(200, _hydrate_env())
                return

            if self.path == "/api/projects":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "active_project_id": srv_state["project_dir"].name,
                        "projects": _discover_showcase_projects(srv_state["project_dir"]),
                    },
                )
                return

            if self.path == "/api/inbox":
                self._send_json(200, read_agent_inbox(srv_state["primary_bp"], only_pending=False))
                return

            if self.path == "/api/events":
                # Server-Sent Events (SSE) stream pushing external Agent MCP / CLI mutations to the browser in <400ms
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                last_dir = srv_state["project_dir"]
                last_fp = _project_sidecar_fingerprint(last_dir)
                try:
                    self.wfile.write(b": connected\n\n")
                    self.wfile.flush()
                    while True:
                        time.sleep(0.4)
                        cur_dir = srv_state["project_dir"]
                        cur_fp = _project_sidecar_fingerprint(cur_dir)
                        if cur_dir != last_dir or cur_fp > last_fp:
                            last_dir = cur_dir
                            last_fp = cur_fp
                            env = _hydrate_env()
                            payload = json.dumps(env, separators=(",", ":"), ensure_ascii=False)
                            msg = f"event: crystal_update\ndata: {payload}\n\n".encode("utf-8")
                            self.wfile.write(msg)
                            self.wfile.flush()
                        else:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return

            self._send_json(404, {"ok": False, "error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}

            if self.path == "/api/switch-project":
                req_id = str(body.get("project_id") or "").strip()
                projects = _discover_showcase_projects(srv_state["project_dir"])
                matched = next((p for p in projects if p["id"] == req_id), None)
                if not matched:
                    self._send_json(400, {"ok": False, "error": f"Unknown project_id: {req_id}"})
                    return
                new_bp, new_dir = _resolve_target_bundles(Path(matched["path"]))
                srv_state["primary_bp"] = new_bp
                srv_state["project_dir"] = new_dir
                self._send_json(200, _hydrate_env())
                return

            bp = _bundle_for_fig(body.get("figure_id"))

            if self.path == "/api/compile-view":
                res = compile_view(
                    bp,
                    view_id=body.get("view_id"),
                    profile=body.get("profile"),
                    operations=body.get("operations"),
                )
                if res.get("ok") and res.get("output_svg"):
                    res["svg"] = Path(res["output_svg"]).read_text(encoding="utf-8")
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if self.path == "/api/accrete":
                res = accrete_context(
                    bp,
                    kind=str(body.get("kind") or "canvas_facet"),
                    title=str(body.get("title") or ""),
                    summary=str(body.get("summary") or ""),
                    source_uri=str(body.get("source_uri") or "local://workbench"),
                    stage=int(body.get("stage", 2)),
                    epistemic_tag=str(body.get("epistemic_tag") or "context"),
                    entity_id=body.get("entity_id"),
                    attributes=body.get("attributes"),
                    anchors=body.get("anchors"),
                    dock_side=str(body.get("dock_side") or "auto"),
                    added_by=str(body.get("added_by") or "agent"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if self.path == "/api/drive":
                res = drive_workbench(bp, command=body.get("command") or body, agent_name=str(body.get("agent") or "gloss-agent"))
                self._send_json(200, res)
                return

            if self.path == "/api/ai-ui":
                res = mount_ai_ui(
                    bp,
                    views=body.get("views"),
                    controls=body.get("controls"),
                    layout=body.get("layout"),
                    replace=bool(body.get("replace", False)),
                    added_by=str(body.get("added_by") or "workbench-aiui"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if self.path == "/api/inbox":
                res = submit_agent_inbox(
                    bp,
                    prompt=str(body.get("prompt") or ""),
                    entities=body.get("entities"),
                    box_pt=body.get("box_pt"),
                    figure_id=body.get("figure_id"),
                )
                self._send_json(200, res)
                return

            if self.path == "/api/evidence":
                res = add_evidence(
                    bp,
                    domain=str(body.get("domain") or "local_field"),
                    title=str(body.get("title") or "Untitled note"),
                    claim_summary=str(body.get("claim_summary") or ""),
                    source_uri=str(body.get("source_uri") or "local://workbench-note"),
                    anchors=body.get("anchors") or {},
                    category=str(body.get("category") or "note"),
                    added_by=str(body.get("added_by") or "researcher"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if self.path == "/api/hypothesis":
                res = upsert_hypothesis(
                    bp,
                    statement=str(body.get("statement") or ""),
                    focus_id=body.get("focus_id"),
                    supporting_evidence_ids=body.get("supporting_evidence_ids"),
                    reverification_checks=body.get("reverification_checks"),
                    check_spec=body.get("check_spec"),
                    hypothesis_id=body.get("hypothesis_id"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if self.path == "/api/decide":
                res = record_decision(
                    bp,
                    target_id=str(body.get("target_id") or ""),
                    disposition=str(body.get("disposition") or "parked"),
                    rationale=str(body.get("rationale") or "Committed in Gloss Workbench"),
                    reviewer=str(body.get("reviewer") or "researcher"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if self.path == "/api/audit-claims":
                claims = body.get("claims") or []
                caption_text = body.get("caption_text")
                b = load_bundle(bp)
                init_res = init_workspace(b)
                wdir = Path(init_res["work_dir"])
                (wdir / "claims.json").write_text(
                    json.dumps({"caption_text": caption_text, "claims": claims}, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                aud = audit_bundle(b, claims=claims)
                self._send_json(200, {"ok": True, "claim_results": aud.get("claim_results") or [], "gate_status": aud["gate_status"]})
                return

            self._send_json(404, {"ok": False, "error": "Unknown endpoint"})

    server = ThreadingHTTPServer((host, port), WorkbenchHandler)
    actual_port = server.server_address[1]
    url = f"http://{host}:{actual_port}/"
    print(json.dumps({"ok": True, "url": url, "primary_bundle": str(primary_bp), "project_dir": str(project_dir)}), flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
