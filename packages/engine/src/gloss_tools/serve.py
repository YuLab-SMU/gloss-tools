"""Local Multi-File Interactive Web App Server (`glt open`) with Streaming API, HTTP Range, Delta SSE & Localhost Security."""

from __future__ import annotations

from datetime import datetime, timezone
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
import webbrowser

from .artifacts import delete_artifact, export_artifacts_bundle, get_artifact, inspect_space, list_artifacts, put_artifact
from .audit import audit_bundle
from .bundle import load_bundle
from .comments import add_comment, delete_comment, import_comments, list_comments, reply_comment, set_comment_status
from .figure_diff import diff_figures
from .fidelity_gate import verify_view
from .live_answers import LiveAnswers
from .living_grammar import load_active_living_spec
from .living_unit import (
    _build_single_figure_entry,
    build_crystal_envelope,
    export_living_unit,
    load_canvas_template,
    preview_share_package,
)
from .perceptual_gate import audit_perceptual
from .project_graph import build_project_index
from .query import query_bundle
from .research_units import project_unit, unit_html
from .semantic_graph import build_semantic_graph, export_compact_canvas_graph, read_semantic_graph
from .view_compiler import compile_view, promote_canvas_edits
from .workspace import (
    accrete_context,
    add_evidence,
    drive_workbench,
    init_workspace,
    mount_ai_ui,
    read_agent_inbox,
    read_workspace,
    record_decision,
    save_canvas_edits,
    save_live_selection,
    submit_agent_inbox,
    upsert_hypothesis,
)

REMOTE_TABLE_STREAM_THRESHOLD_BYTES = 100_000
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}
_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")

_MIME_EXTRA = {
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".wasm": "application/wasm",
    ".csv": "text/csv; charset=utf-8",
    ".gz": "application/gzip",
    ".bin": "application/octet-stream",
}


def load_webapp_dir() -> Path | None:
    """Locate the modular multi-file `_webapp/` static directory shipped with `gloss-tools`."""
    pkg_dir = Path(__file__).resolve().parent
    candidates = [
        pkg_dir / "_webapp",
        pkg_dir.parents[2] / "canvas" / "dist" / "webapp",
    ]
    for cand in candidates:
        if (cand / "index.html").is_file():
            return cand
    return None


def _convert_svg_to_pdf_bytes(svg_txt: str) -> bytes | None:
    """Convert SVG markup to vector PDF via locally installed rsvg-convert / inkscape / cairosvg if available."""
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        try:
            proc = subprocess.run(
                [rsvg, "-f", "pdf"],
                input=svg_txt.encode("utf-8"),
                capture_output=True,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.startswith(b"%PDF"):
                return proc.stdout
        except Exception:
            pass
    ink = shutil.which("inkscape")
    if ink:
        try:
            with tempfile.TemporaryDirectory() as td:
                in_svg = Path(td) / "fig.svg"
                out_pdf = Path(td) / "fig.pdf"
                in_svg.write_text(svg_txt, encoding="utf-8")
                proc = subprocess.run(
                    [ink, str(in_svg), "--export-type=pdf", f"--export-filename={out_pdf}"],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if proc.returncode == 0 and out_pdf.is_file():
                    raw = out_pdf.read_bytes()
                    if raw.startswith(b"%PDF"):
                        return raw
        except Exception:
            pass
    try:
        import cairosvg  # type: ignore

        raw = cairosvg.svg2pdf(bytestring=svg_txt.encode("utf-8"))
        if isinstance(raw, bytes) and raw.startswith(b"%PDF"):
            return raw
    except Exception:
        pass
    return None


def _guess_mime(path: Path) -> str:
    suf = path.suffix.lower()
    if suf in _MIME_EXTRA:
        return _MIME_EXTRA[suf]
    mt, _ = mimetypes.guess_type(str(path))
    return mt or "application/octet-stream"


def _ws_id_for_dir(pdir: Path) -> str:
    base = re.sub(r"[^a-zA-Z0-9_-]+", "_", pdir.name).strip("_") or "workspace"
    digest = hashlib.sha256(str(pdir.resolve()).encode("utf-8")).hexdigest()[:6]
    return f"{base}-{digest}"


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
                if any(tok in str(f.get("figure_id", "")) for tok in ("cg2_", "nm2_", "promo", "fig2_"))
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
    for preferred_name in ("output_cellgemma_live", "output_cellgemma", "output_natmed", "output"):
        cand = parent / preferred_name
        if cand.is_dir() and list(cand.glob("*.gloss")):
            candidates.append(cand.resolve())
    if active_resolved not in candidates and list(active_resolved.glob("*.gloss")):
        candidates.insert(0, active_resolved)

    labels = {
        "output_cellgemma_live": "Live Colab MCP · CellGemma E4B × clusterProfiler 实跑",
        "output_cellgemma": "CellGemma × clusterProfiler · 虚拟药筛与机制裁决",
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


def _snapshot_workspace_fingerprints(project_dir: Path) -> tuple[dict[str, tuple[int, int]], set[str]]:
    """Build fine-grained `(domain_key -> (max_mtime_ns, file_count_or_bytes))` plus current figure IDs."""
    fp: dict[str, tuple[int, int]] = {}
    figs: set[str] = set()

    def _bump(key: str, mtime_ns: int, sz: int) -> None:
        prev = fp.get(key)
        if prev is None:
            fp[key] = (mtime_ns, sz)
        else:
            fp[key] = (max(prev[0], mtime_ns), prev[1] + sz)

    if not project_dir.is_dir():
        return fp, figs

    idx = project_dir / ".gloss-project.json"
    if idx.is_file():
        try:
            st = idx.stat()
            _bump("project:index", st.st_mtime_ns, st.st_size)
        except OSError:
            pass

    for entry in project_dir.iterdir():
        name = entry.name
        try:
            if name.endswith(".gloss") and (entry.is_dir() or entry.is_file()):
                fid = entry.stem
                figs.add(fid)
                st = entry.stat()
                _bump(f"fig:{fid}:bundle", st.st_mtime_ns, st.st_size)
                am = entry / "asset-map.json"
                if am.is_file():
                    ast = am.stat()
                    _bump(f"fig:{fid}:bundle", ast.st_mtime_ns, ast.st_size)
            elif name.endswith(".gloss.work") and entry.is_dir():
                fid = name[: -len(".gloss.work")]
                for fpath in entry.rglob("*"):
                    if not fpath.is_file():
                        continue
                    rel = fpath.relative_to(entry).as_posix()
                    st = fpath.stat()
                    if rel == "comments.json":
                        _bump(f"fig:{fid}:comments", st.st_mtime_ns, st.st_size)
                    elif rel == "canvas_edits.json":
                        _bump(f"fig:{fid}:canvas_edits", st.st_mtime_ns, st.st_size)
                    elif rel.startswith("artifacts/"):
                        _bump(f"fig:{fid}:artifacts", st.st_mtime_ns, st.st_size)
                    else:
                        _bump(f"fig:{fid}:workspace", st.st_mtime_ns, st.st_size)
            elif name.endswith(".gloss.view") and entry.is_dir():
                fid = name[: -len(".gloss.view")]
                for fpath in entry.rglob("*"):
                    if not fpath.is_file():
                        continue
                    st = fpath.stat()
                    _bump(f"fig:{fid}:views", st.st_mtime_ns, st.st_size)
            elif name == ".gloss-space" and entry.is_dir():
                for fpath in entry.rglob("*"):
                    if not fpath.is_file():
                        continue
                    st = fpath.stat()
                    _bump("project:artifacts", st.st_mtime_ns, st.st_size)
        except OSError:
            continue

    return fp, figs


def _diff_workspace_fingerprints(
    old_fp: dict[str, tuple[int, int]],
    old_figs: set[str],
    new_fp: dict[str, tuple[int, int]],
    new_figs: set[str],
) -> dict[str, Any] | None:
    """Compute a compact `<500 B` delta event from two snapshots, or `None` if nothing changed."""
    added_figs = sorted(new_figs - old_figs)
    removed_figs = sorted(old_figs - new_figs)
    changed_keys = {k for k in (set(old_fp.keys()) | set(new_fp.keys())) if old_fp.get(k) != new_fp.get(k)}
    if not changed_keys and not added_figs and not removed_figs:
        return None

    changed_figures: set[str] = set(added_figs)
    domains: set[str] = set()
    project_changed = bool(added_figs or removed_figs)

    for k in changed_keys:
        if k.startswith("project:"):
            project_changed = True
            domains.add(k.split(":", 1)[1])
        elif k.startswith("fig:"):
            parts = k.split(":")
            if len(parts) >= 3:
                changed_figures.add(parts[1])
                domains.add(parts[2])

    return {
        "changed_figures": sorted(changed_figures),
        "domains": sorted(domains),
        "figures_added": added_figs,
        "figures_removed": removed_figs,
        "project_changed": project_changed,
    }


def _strip_large_tables_for_streaming(entry: dict[str, Any]) -> dict[str, Any]:
    """Replace >100 KB inline CSV tables with streaming stubs carrying a 200-row preview + `remote_stream: True`."""
    bf = entry.get("bundle_files") or {}
    out_bf: dict[str, Any] = {}
    for rel, rec in bf.items():
        if rel.startswith("tables/") and rel.endswith(".csv") and isinstance(rec, dict) and isinstance(rec.get("text"), str):
            raw_txt = rec["text"]
            raw_bytes = raw_txt.encode("utf-8")
            if len(raw_bytes) > REMOTE_TABLE_STREAM_THRESHOLD_BYTES:
                lines = raw_txt.splitlines()
                preview = "\n".join(lines[:201]) + ("\n" if lines else "")
                out_bf[rel] = {
                    "remote_stream": True,
                    "bytes": len(raw_bytes),
                    "total_rows_est": max(0, len(lines) - 1),
                    "preview_text": preview,
                    "text": preview,
                }
                continue
        if rel.startswith("tables/") and (rel.endswith(".bin") or rel.endswith(".csv.gz")):
            # Binary sidecars are fetched on demand via HTTP Range instead of Base64 JSON blobs
            out_bf[rel] = {"remote_stream": True, "binary": True}
            continue
        out_bf[rel] = rec
    entry["bundle_files"] = out_bf
    return entry


def _build_lightweight_figure_summary(bp: Path, fid: str) -> dict[str, Any]:
    """Build `< 4 KB` figure card metadata without serializing SVG, elements, or CSV rows."""
    b = load_bundle(bp)
    title_txt = fid
    for tx in b.texts:
        if tx.get("semantic_role") == "plot_title" and (tx.get("block_text") or tx.get("text")):
            title_txt = str(tx.get("block_text") or tx.get("text"))
            break
    vdir = b.default_view_dir()
    view_ids = sorted(p.stem for p in (vdir / "outputs").glob("*.svg")) if (vdir / "outputs").is_dir() else []
    ws = read_workspace(b)
    return {
        "figure_id": fid,
        "title": title_txt,
        "capture_id": b.capture_id,
        "parent_capture_id": b.parent_capture_id,
        "schema_version": b.schema_version,
        "engine": (b.asset_map.get("page") or {}).get("engine"),
        "views_list": view_ids,
        "tables_list": b.list_tables(),
        "open_comments": sum(1 for c in (ws.get("comments") or []) if c.get("status") != "resolved"),
        "total_comments": len(ws.get("comments") or []),
        "scene_loaded": False,
    }


def _build_streamed_figure_entry(bp: Path, fid: str) -> dict[str, Any]:
    """Build single-figure scene payload optimized for local streaming (no Base64 bloat for huge tables/sidecars)."""
    b = load_bundle(bp)
    entry = _build_single_figure_entry(b, figure_id=fid, slim_files=True, share_mode="archive")
    return _strip_large_tables_for_streaming(entry)


def _build_bootstrap_payload(
    primary_bp: Path,
    project_dir: Path,
    *,
    ws_id: str,
    requested_fig: str | None = None,
    mounted_workspaces: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Assemble lightweight `<120 KB` typical bootstrap payload: all figure summaries + ONLY the active figure's full scene."""
    idx_doc: dict[str, Any]
    idx_path = project_dir / ".gloss-project.json"
    if idx_path.is_file():
        idx_doc = json.loads(idx_path.read_text(encoding="utf-8"))
        # Detect newly dropped *.gloss bundles not yet indexed
        disk_stems = {p.stem for p in project_dir.glob("*.gloss") if (p.is_dir() or p.is_file())}
        idx_stems = {str(f.get("figure_id") or "") for f in (idx_doc.get("figures") or [])}
        if disk_stems and not disk_stems.issubset(idx_stems):
            idx_doc = build_project_index(project_dir, write_index=True)
    else:
        idx_doc = build_project_index(project_dir, write_index=True)

    fig_recs = list(idx_doc.get("figures") or [])
    primary_fid = requested_fig or primary_bp.stem
    if requested_fig:
        cand = project_dir / f"{requested_fig}.gloss"
        if cand.exists():
            primary_bp = cand
        else:
            primary_fid = primary_bp.stem

    primary_b = load_bundle(primary_bp)
    primary_entry = _build_streamed_figure_entry(primary_bp, primary_fid)

    project_crystals: dict[str, Any] = {
        primary_fid: {
            "$ref_primary": True,
            "figure_id": primary_fid,
            "title": primary_entry["title"],
            "engine": primary_entry["engine"],
            "parent_capture_id": primary_entry["parent_capture_id"],
            "scene_loaded": True,
        }
    }
    figure_summaries: list[dict[str, Any]] = []
    for frec in fig_recs:
        fid = str(frec.get("figure_id") or "")
        rel_bp = frec.get("bundle_path")
        if not fid or not rel_bp:
            continue
        bp = project_dir / str(rel_bp)
        if not bp.exists():
            continue
        if fid == primary_fid:
            figure_summaries.append(
                {
                    "figure_id": primary_fid,
                    "title": primary_entry["title"],
                    "capture_id": primary_entry["capture_id"],
                    "parent_capture_id": primary_entry["parent_capture_id"],
                    "schema_version": primary_entry["schema_version"],
                    "engine": primary_entry["engine"],
                    "views_list": sorted((primary_entry.get("views") or {}).keys()),
                    "tables_list": primary_b.list_tables(),
                    "scene_loaded": True,
                }
            )
            continue
        try:
            summ = _build_lightweight_figure_summary(bp, fid)
            figure_summaries.append(summ)
            project_crystals[fid] = summ
        except Exception:
            continue

    sem_graph_compact: dict[str, Any] | None = None
    try:
        sem_g = build_semantic_graph(project_dir, write_cache=True, refresh=False)
        sem_graph_compact = export_compact_canvas_graph(sem_g)
    except Exception:
        sem_graph_compact = None

    project_artifacts: dict[str, Any] = {"format": "gloss-object-artifacts", "version": "1.0.0", "count": 0, "items": [], "contents": {}}
    if (project_dir / ".gloss-space" / "artifacts" / "manifest.json").is_file():
        try:
            project_artifacts = export_artifacts_bundle(project_dir)
        except Exception:
            pass

    living_grammar = load_active_living_spec(primary_b, project_dir=project_dir)

    return {
        "format": "gloss-webapp-bootstrap",
        "streaming": True,
        "live_server": True,
        "ws_id": ws_id,
        "active_project_id": project_dir.name,
        "available_projects": _discover_showcase_projects(project_dir),
        "mounted_workspaces": mounted_workspaces or [],
        "share_mode": "archive",
        "derived_package": False,
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "primary_figure_id": primary_fid,
        "capture_id": primary_b.capture_id,
        "schema_version": primary_b.schema_version,
        "bundle_files": primary_entry["bundle_files"],
        "views": primary_entry["views"],
        "artifacts": primary_entry["artifacts"],
        "project_artifacts": project_artifacts,
        "workspace": primary_entry["workspace"],
        "drop_xray": primary_entry["drop_xray"],
        "capabilities": primary_entry["capabilities"],
        "perceptual_audit": primary_entry["perceptual_audit"],
        "living_grammar": living_grammar,
        "audit_summary": primary_entry["audit_summary"],
        "project_slice": {
            "trajectories": {},
            "lineage_edges": idx_doc.get("lineage_edges") or [],
            "figures": fig_recs,
        },
        # A different primary figure must not renumber a project's figures.
        "project_crystals": {s["figure_id"]: project_crystals[s["figure_id"]] for s in figure_summaries}
                            | project_crystals,
        "figure_summaries": figure_summaries,
        "semantic_graph": sem_graph_compact,
    }


def create_workbench_server(
    target_path: str | Path | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    session_token: str | None = None,
    require_auth: bool = True,
    idle_timeout_seconds: float | None = None,
) -> tuple[ThreadingHTTPServer, dict[str, Any]]:
    """Create a configured multi-workspace Gloss Web App HTTP server (without blocking)."""
    webapp_dir = load_webapp_dir()
    token = session_token or secrets.token_urlsafe(24)
    lock = threading.RLock()

    # A preview URL must never double as an owner Canvas URL. Serve only a pinned
    # projection on a separate loopback origin, with no bootstrap, API or query options.
    previews: dict[str, tuple[Path, str, str, str]] = {}
    preview_server: ThreadingHTTPServer | None = None

    class UnitPreviewHandler(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass  # Do not log capability URLs.

        def do_GET(self) -> None:  # noqa: N802
            with lock:
                grant = previews.get(self.path)
            if not grant or self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                self.send_error(404)
                return
            project, uid, mode, digest = grant
            view = project_unit(project, uid, mode)
            if not view.get("ok") or view["digest"] != digest:
                with lock:
                    previews.pop(self.path, None)
                self.send_error(410)
                return
            raw = unit_html(view).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    def preview_url(project: Path, uid: str, mode: str, digest: str) -> str:
        nonlocal preview_server
        with lock:
            if preview_server is None:
                preview_server = ThreadingHTTPServer(("127.0.0.1", 0), UnitPreviewHandler)
                threading.Thread(target=preview_server.serve_forever, daemon=True).start()
            key = "/" + secrets.token_urlsafe(24)
            previews[key] = project, uid, mode, digest
            return f"http://127.0.0.1:{preview_server.server_port}{key}"

    workspaces: dict[str, dict[str, Any]] = {}
    state_ctx: dict[str, Any] = {
        "active_ws_id": None,
        "session_token": token,
        "require_auth": require_auth,
        "host": host,
        "port": port,
        "started_at": time.time(),
        "last_activity": time.time(),
        "active_sse_clients": 0,
        "idle_timeout_seconds": idle_timeout_seconds,
        "workspaces": workspaces,
        "webapp_dir": str(webapp_dir) if webapp_dir else None,
        "sse_seq": 0,
    }

    def mount_workspace(tpath: str | Path, label: str | None = None) -> dict[str, Any]:
        primary_bp, project_dir = _resolve_target_bundles(Path(tpath))
        ws_id = _ws_id_for_dir(project_dir)
        with lock:
            rec = {
                "ws_id": ws_id,
                "label": label or project_dir.name,
                "project_dir": project_dir,
                "primary_bp": primary_bp,
                "primary_figure_id": primary_bp.stem,
                "answers": workspaces.get(ws_id, {}).get("answers") or LiveAnswers(project_dir, ws_id),
                "mounted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            workspaces[ws_id] = rec
            state_ctx["active_ws_id"] = ws_id
        return rec

    if target_path is not None:
        mount_workspace(target_path)

    def _public_ws_list() -> list[dict[str, Any]]:
        with lock:
            act = state_ctx["active_ws_id"]
            return [
                {
                    "ws_id": r["ws_id"],
                    "label": r["label"],
                    "project_dir": str(r["project_dir"]),
                    "primary_figure_id": r["primary_figure_id"],
                    "active": r["ws_id"] == act,
                }
                for r in workspaces.values()
            ]

    def _resolve_ws(ws_param: str | None = None) -> dict[str, Any] | None:
        with lock:
            if ws_param and ws_param in workspaces:
                return workspaces[ws_param]
            act = state_ctx["active_ws_id"]
            if act and act in workspaces:
                return workspaces[act]
            return next(iter(workspaces.values()), None)

    def _bundle_for_fig(ws: dict[str, Any], fig_id: str | None) -> Path:
        if not fig_id:
            return ws["primary_bp"]
        safe_id = Path(str(fig_id)).name
        pdir: Path = ws["project_dir"]
        for suffix in (".gloss", ".gloss.zip", ".gloss.tar.gz"):
            cand = pdir / f"{safe_id}{suffix}"
            if cand.exists():
                return cand
        return ws["primary_bp"]

    def _touch_activity() -> None:
        state_ctx["last_activity"] = time.time()

    class WorkbenchHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _parse_url(self) -> tuple[str, dict[str, list[str]]]:
            u = urlparse(self.path)
            return u.path, parse_qs(u.query, keep_blank_values=True)

        def _q1(self, qs: dict[str, list[str]], key: str) -> str | None:
            vals = qs.get(key)
            return vals[0] if vals else None

        def _check_security(self, qs: dict[str, list[str]], *, check_token: bool = True) -> bool:
            """Enforce Host, Origin (anti-CSRF / DNS rebinding), and session token guards."""
            # 1. Host header check
            host_hdr = (self.headers.get("Host") or "").strip()
            if host_hdr:
                h_only = host_hdr.split(":")[0].lower() if not host_hdr.startswith("[") else host_hdr.split("]")[0].lower() + "]"
                allowed_hosts = set(_LOOPBACK_HOSTS) | {host.lower()}
                if h_only not in allowed_hosts:
                    self._send_json(403, {"ok": False, "error_code": "ERR_FORBIDDEN_HOST", "summary": f"Forbidden Host header: {host_hdr}"})
                    return False

            # 2. Origin header check (blocks malicious external websites hitting 127.0.0.1!)
            origin_hdr = (self.headers.get("Origin") or "").strip()
            if origin_hdr and origin_hdr.lower() != "null":
                parsed_o = urlparse(origin_hdr)
                o_host = (parsed_o.hostname or "").lower()
                if o_host not in _LOOPBACK_HOSTS and o_host != host.lower():
                    self._send_json(
                        403,
                        {
                            "ok": False,
                            "error_code": "ERR_FORBIDDEN_ORIGIN",
                            "summary": f"Cross-origin request from '{origin_hdr}' blocked by Gloss localhost guardrail.",
                        },
                    )
                    return False

            # 3. Session token check on /api/* endpoints
            if check_token and state_ctx["require_auth"]:
                hdr_tok = (self.headers.get("X-Gloss-Token") or "").strip()
                q_tok = (self._q1(qs, "token") or "").strip()
                provided = hdr_tok or q_tok
                if not provided or not secrets.compare_digest(provided, token):
                    self._send_json(
                        403,
                        {
                            "ok": False,
                            "error_code": "ERR_INVALID_SESSION_TOKEN",
                            "summary": "Missing or invalid X-Gloss-Token for localhost API access.",
                        },
                    )
                    return False
            return True

        def _accepts_gzip(self) -> bool:
            return "gzip" in (self.headers.get("Accept-Encoding") or "").lower()

        def _send_bytes(
            self,
            status: int,
            raw: bytes,
            content_type: str,
            *,
            extra_headers: dict[str, str] | None = None,
            allow_gzip: bool = True,
        ) -> None:
            payload = raw
            use_gz = allow_gzip and len(raw) >= 1024 and self._accepts_gzip()
            if use_gz:
                payload = gzip.compress(raw, compresslevel=5)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("X-Content-Type-Options", "nosniff")
            if use_gz:
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Vary", "Accept-Encoding")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(payload)

        def _send_json(self, status: int, data: dict[str, Any]) -> None:
            raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self._send_bytes(status, raw, "application/json; charset=utf-8", extra_headers={"Cache-Control": "no-store"})

        def _serve_webapp_index(self, qs: dict[str, list[str]]) -> None:
            ws = _resolve_ws(self._q1(qs, "ws"))
            req_fig = self._q1(qs, "fig") or (ws["primary_figure_id"] if ws else "")
            ws_id = ws["ws_id"] if ws else ""

            uid = self._q1(qs, "unit")
            if "unit" in qs or "share_mode" in qs:
                mode = self._q1(qs, "share_mode") or "review"
                if not uid or not ws or self._q1(qs, "ws") != ws_id or any(
                        len(qs.get(k, [])) > 1 for k in ("unit", "share_mode", "ws")):
                    self._send_json(404, {"ok": False, "error_code": "WORKSPACE_NOT_MOUNTED"})
                    return
                if mode != "archive":
                    view = project_unit(ws["project_dir"], uid, mode)
                    if not view["ok"]:
                        self._send_json(404, view)
                        return
                    self._send_bytes(200, unit_html(view).encode(), "text/html; charset=utf-8",
                                     extra_headers={"Cache-Control": "no-store"})
                    return
            if webapp_dir is not None and (webapp_dir / "index.html").is_file():
                html_doc = (webapp_dir / "index.html").read_text(encoding="utf-8")
                boot_cfg = {
                    "mode": "local-engine",
                    "baseUrl": "",
                    "token": token,
                    "wsId": ws_id,
                    "defaultFig": req_fig,
                    "streaming": True,
                }
                boot_script = f"<script>window.__GLOSS_LOCAL_ENGINE__={json.dumps(boot_cfg, separators=(',', ':'))};</script>"
                html_doc = html_doc.replace("<!--__GLOSS_WEBAPP_BOOT__-->", boot_script, 1)
                self._send_bytes(
                    200,
                    html_doc.encode("utf-8"),
                    "text/html; charset=utf-8",
                    extra_headers={"Cache-Control": "no-store"},
                )
                return

            # Graceful fallback to single-file template if _webapp/ hasn't been built yet
            if ws is None:
                self._send_json(500, {"ok": False, "error": "No workspace mounted and _webapp/ missing."})
                return
            env = build_crystal_envelope(ws["primary_bp"], project_dir=ws["project_dir"], include_project_crystals=True)
            env["live_server"] = True
            safe_json = json.dumps(env, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
            tmpl = load_canvas_template("full")
            marker = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'
            html_doc = tmpl.replace(marker, f'<script id="gloss-crystal-payload" type="application/gloss+json">{safe_json}</script>', 1)
            self._send_bytes(200, html_doc.encode("utf-8"), "text/html; charset=utf-8", extra_headers={"Cache-Control": "no-store"})

        def _serve_static_asset(self, rel_path: str, qs: dict[str, list[str]]) -> None:
            if webapp_dir is None:
                self._send_json(404, {"ok": False, "error": "Web App static assets unavailable"})
                return
            clean_rel = unquote(rel_path).lstrip("/")
            if clean_rel.startswith("static/"):
                clean_rel = clean_rel[len("static/") :]
            target = (webapp_dir / clean_rel).resolve()
            try:
                if not target.is_relative_to(webapp_dir.resolve()) or not target.is_file():
                    self._send_json(404, {"ok": False, "error": "Asset not found"})
                    return
            except ValueError:
                self._send_json(404, {"ok": False, "error": "Asset not found"})
                return

            raw = target.read_bytes()
            etag = '"' + hashlib.sha256(raw).hexdigest()[:16] + '"'
            if self.headers.get("If-None-Match") == etag:
                self.send_response(304)
                self.send_header("ETag", etag)
                self.end_headers()
                return
            cc = "public, max-age=31536000, immutable" if self._q1(qs, "v") else "public, max-age=60"
            self._send_bytes(200, raw, _guess_mime(target), extra_headers={"ETag": etag, "Cache-Control": cc})

        def _serve_bundle_file_with_range(self, ws: dict[str, Any], fig_id: str, rel_path: str) -> None:
            bp = _bundle_for_fig(ws, fig_id)
            b = load_bundle(bp)
            clean_rel = unquote(rel_path).lstrip("/")
            if ".." in clean_rel.split("/") or not b.exists(clean_rel):
                self._send_json(404, {"ok": False, "error": f"Bundle file not found: {clean_rel}"})
                return
            raw = b.read_bytes(clean_rel)
            total = len(raw)
            mime = _guess_mime(Path(clean_rel))
            rng_hdr = (self.headers.get("Range") or "").strip()
            if rng_hdr:
                m = _RANGE_RE.match(rng_hdr)
                if not m:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{total}")
                    self.end_headers()
                    return
                s_str, e_str = m.group(1), m.group(2)
                if s_str == "" and e_str == "":
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{total}")
                    self.end_headers()
                    return
                if s_str == "":
                    suffix_len = int(e_str)
                    start = max(0, total - suffix_len)
                    end = total - 1
                else:
                    start = int(s_str)
                    end = int(e_str) if e_str else total - 1
                if start >= total or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{total}")
                    self.end_headers()
                    return
                end = min(end, total - 1)
                chunk = raw[start : end + 1]
                self._send_bytes(
                    206,
                    chunk,
                    mime,
                    allow_gzip=False,
                    extra_headers={
                        "Accept-Ranges": "bytes",
                        "Content-Range": f"bytes {start}-{end}/{total}",
                        "Cache-Control": "private, max-age=300",
                    },
                )
                return

            self._send_bytes(
                200,
                raw,
                mime,
                allow_gzip=(not clean_rel.endswith((".gz", ".png", ".bin"))),
                extra_headers={"Accept-Ranges": "bytes", "Cache-Control": "private, max-age=300"},
            )

        def do_GET(self) -> None:  # noqa: N802
            _touch_activity()
            path, qs = self._parse_url()

            if path == "/api/health":
                if not self._check_security(qs, check_token=False):
                    return
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "service": "gloss-webapp",
                        "research_units": True,
                        "pid": os.getpid(),
                        "host": host,
                        "port": state_ctx["port"],
                        "active_ws_id": state_ctx["active_ws_id"],
                        "workspaces_count": len(workspaces),
                        "active_sse_clients": state_ctx["active_sse_clients"],
                        "idle_seconds": round(time.time() - state_ctx["last_activity"], 1),
                        "webapp_mode": webapp_dir is not None,
                    },
                )
                return

            if path in ("/", "/index.html"):
                if not self._check_security(qs, check_token=False):
                    return
                self._serve_webapp_index(qs)
                return

            if path.startswith("/assets/") or path.startswith("/static/") or path in ("/sw.js", "/manifest.webmanifest"):
                if not self._check_security(qs, check_token=False):
                    return
                self._serve_static_asset(path, qs)
                return

            if not self._check_security(qs, check_token=True):
                return

            ws = _resolve_ws(self._q1(qs, "ws"))
            if path == "/api/workspaces":
                self._send_json(200, {"ok": True, "active_ws_id": state_ctx["active_ws_id"], "workspaces": _public_ws_list()})
                return

            if ws is None:
                self._send_json(400, {"ok": False, "error": "No workspace mounted. Mount via POST /api/workspaces/mount."})
                return

            if path == "/api/unit":
                if self._q1(qs, "ws") != ws["ws_id"]:
                    self._send_json(404, {"ok": False, "error_code": "WORKSPACE_NOT_MOUNTED"})
                    return
                mode = self._q1(qs, "share_mode") or "review"
                if any(len(qs.get(k, [])) > 1 for k in ("unit", "share_mode", "ws")):
                    self._send_json(400, {"ok": False, "error_code": "INVALID_UNIT_REQUEST"})
                    return
                view = project_unit(ws["project_dir"], self._q1(qs, "unit"), mode)
                if view["ok"] and self._q1(qs, "frame") == "1":
                    view = {"ok": True, "digest": view["digest"], "frame": unit_html(view, canvas=True)}
                self._send_json(200 if view["ok"] else 409, view)
                return

            if path == "/api/bootstrap":
                req_fig = self._q1(qs, "fig")
                boot = _build_bootstrap_payload(
                    ws["primary_bp"],
                    ws["project_dir"],
                    ws_id=ws["ws_id"],
                    requested_fig=req_fig,
                    mounted_workspaces=_public_ws_list(),
                )
                self._send_json(200, boot)
                return

            # On-demand figure streaming routes:
            # /api/figures/<fig_id>/scene
            # /api/figures/<fig_id>/workspace
            # /api/figures/<fig_id>/views/<view_id>
            # /api/figures/<fig_id>/files/<rel_path>
            if path.startswith("/api/figures/"):
                rest = path[len("/api/figures/") :]
                parts = rest.split("/", 2)
                if len(parts) >= 2:
                    fid = unquote(parts[0])
                    sub = parts[1]
                    tail = parts[2] if len(parts) == 3 else ""
                    bp = _bundle_for_fig(ws, fid)
                    if sub == "scene":
                        entry = _build_streamed_figure_entry(bp, fid)
                        self._send_json(200, {"ok": True, "figure_id": fid, "crystal": entry})
                        return
                    if sub == "workspace":
                        b = load_bundle(bp)
                        w = read_workspace(b)
                        arts = export_artifacts_bundle(b)
                        self._send_json(200, {"ok": True, "figure_id": fid, "workspace": w, "artifacts": arts})
                        return
                    if sub == "views" and tail:
                        vid = unquote(tail)
                        b = load_bundle(bp)
                        vdir = b.default_view_dir()
                        svg_p = vdir / "outputs" / f"{Path(vid).name}.svg"
                        if not svg_p.is_file():
                            self._send_json(404, {"ok": False, "error": f"View '{vid}' not found for '{fid}'"})
                            return
                        rec_p = vdir / "receipts" / f"{Path(vid).name}.receipt.json"
                        spec_p = vdir / "specs" / f"{Path(vid).name}.json"
                        self._send_json(
                            200,
                            {
                                "ok": True,
                                "figure_id": fid,
                                "view_id": vid,
                                "svg": svg_p.read_text(encoding="utf-8"),
                                "receipt": json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.is_file() else None,
                                "spec": json.loads(spec_p.read_text(encoding="utf-8")) if spec_p.is_file() else None,
                            },
                        )
                        return
                    if sub == "files" and tail:
                        self._serve_bundle_file_with_range(ws, fid, tail)
                        return

            if path == "/api/state":
                env = build_crystal_envelope(ws["primary_bp"], project_dir=ws["project_dir"], include_project_crystals=True)
                env["live_server"] = True
                env["ws_id"] = ws["ws_id"]
                self._send_json(200, env)
                return

            if path == "/api/projects":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "active_project_id": ws["project_dir"].name,
                        "projects": _discover_showcase_projects(ws["project_dir"]),
                        "workspaces": _public_ws_list(),
                    },
                )
                return

            if path == "/api/inbox":
                self._send_json(200, read_agent_inbox(ws["primary_bp"], only_pending=False))
                return

            if path == "/api/comments":
                self._send_json(200, list_comments(ws["project_dir"], status="all"))
                return

            if path == "/api/space":
                self._send_json(200, inspect_space(ws["project_dir"]))
                return

            if path == "/api/artifacts":
                self._send_json(200, list_artifacts(ws["primary_bp"], include_content=True))
                return

            if path == "/api/events":
                if self._q1(qs, "ws") and self._q1(qs, "ws") != ws["ws_id"]:
                    self._send_json(404, {"ok": False, "error_code": "WORKSPACE_NOT_MOUNTED"})
                    return
                # Fine-grained Delta SSE (<500 B events instead of re-sending multi-MB envelopes!)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                with lock:
                    state_ctx["active_sse_clients"] += 1
                ws_id = ws["ws_id"]
                answer_seq = None
                last_dir = ws["project_dir"]
                last_fp, last_figs = _snapshot_workspace_fingerprints(last_dir)
                try:
                    self.wfile.write(b": connected\n\n")
                    self.wfile.flush()
                    while True:
                        time.sleep(0.35)
                        cur_ws = _resolve_ws(ws_id)
                        if cur_ws is None or cur_ws["ws_id"] != ws_id:
                            break
                        changes = cur_ws["answers"].updates(answer_seq)
                        if changes:
                            payload = json.dumps(changes, separators=(",", ":"))
                            self.wfile.write(f"event: answer_update\ndata: {payload}\n\n".encode())
                            self.wfile.flush()
                        answer_seq = changes["seq"] if changes else (answer_seq or 0)
                        cur_dir = cur_ws["project_dir"]
                        cur_fp, cur_figs = _snapshot_workspace_fingerprints(cur_dir)
                        if cur_dir != last_dir:
                            last_dir = cur_dir
                            last_fp, last_figs = cur_fp, cur_figs
                            state_ctx["sse_seq"] += 1
                            delta = {
                                "seq": state_ctx["sse_seq"],
                                "ws_id": cur_ws["ws_id"],
                                "changed_figures": sorted(cur_figs),
                                "domains": ["project_switched"],
                                "figures_added": [],
                                "figures_removed": [],
                                "project_changed": True,
                            }
                            msg = f"event: delta_update\ndata: {json.dumps(delta, separators=(',', ':'))}\n\n".encode("utf-8")
                            self.wfile.write(msg)
                            self.wfile.flush()
                            continue
                        delta = _diff_workspace_fingerprints(last_fp, last_figs, cur_fp, cur_figs)
                        if delta is not None:
                            last_fp, last_figs = cur_fp, cur_figs
                            state_ctx["sse_seq"] += 1
                            delta["seq"] = state_ctx["sse_seq"]
                            delta["ws_id"] = cur_ws["ws_id"]
                            msg = f"event: delta_update\ndata: {json.dumps(delta, separators=(',', ':'))}\n\n".encode("utf-8")
                            self.wfile.write(msg)
                            self.wfile.flush()
                        else:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return
                finally:
                    with lock:
                        state_ctx["active_sse_clients"] = max(0, state_ctx["active_sse_clients"] - 1)
                return

            self._send_json(404, {"ok": False, "error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            _touch_activity()
            path, qs = self._parse_url()
            if not self._check_security(qs, check_token=True):
                return

            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}

            if path == "/api/workspaces/mount":
                tpath = str(body.get("target_path") or "").strip()
                if not tpath:
                    self._send_json(400, {"ok": False, "error": "target_path is required"})
                    return
                try:
                    rec = mount_workspace(tpath, label=body.get("label"))
                except Exception as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                    return
                fig_id = rec["primary_figure_id"]
                surf = str(body.get("surface") or "").strip()
                url = f"http://{host}:{state_ctx['port']}/?ws={rec['ws_id']}&fig={fig_id}"
                if surf:
                    url += f"&surface={surf}"
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "ws_id": rec["ws_id"],
                        "label": rec["label"],
                        "project_dir": str(rec["project_dir"]),
                        "primary_bundle": str(rec["primary_bp"]),
                        "primary_figure_id": fig_id,
                        "url": url,
                        "workspaces": _public_ws_list(),
                    },
                )
                return

            if path == "/api/answers" and (not isinstance(body, dict) or not isinstance(body.get("ws_id", ""), str)):
                self._send_json(400, {"ok": False, "error_code": "INVALID_REQUEST"})
                return
            ws = _resolve_ws(body.get("ws_id") or self._q1(qs, "ws"))
            if ws is None:
                self._send_json(400, {"ok": False, "error": "No workspace mounted"})
                return

            if path == "/api/unit/preview":
                mode, uid = body.get("share_mode"), body.get("unit_id")
                if body.get("ws_id") != ws["ws_id"] or mode not in ("review", "public"):
                    self._send_json(400, {"ok": False, "error_code": "INVALID_UNIT_REQUEST"})
                    return
                view = project_unit(ws["project_dir"], uid, mode)
                if not view["ok"] or view["digest"] != body.get("digest"):
                    self._send_json(409, {"ok": False, "error_code": "STALE_UNIT_VIEW"})
                    return
                self._send_json(200, {"ok": True, "url": preview_url(ws["project_dir"], uid, mode, view["digest"])})
                return

            if path == "/api/answers":
                requested = {v for v in (body.get("ws_id"), self._q1(qs, "ws")) if v}
                if requested != {ws["ws_id"]}:
                    self._send_json(404, {"ok": False, "error_code": "WORKSPACE_NOT_MOUNTED",
                                         "summary": "Open this project in the local Canvas before publishing."})
                    return
                self._send_json(200, ws["answers"].command(body))
                return

            if path == "/api/switch-project":
                req_id = str(body.get("project_id") or "").strip()
                if req_id in workspaces:
                    with lock:
                        state_ctx["active_ws_id"] = req_id
                    target_ws = workspaces[req_id]
                else:
                    projects = _discover_showcase_projects(ws["project_dir"])
                    matched = next((p for p in projects if p["id"] == req_id), None)
                    if not matched:
                        self._send_json(400, {"ok": False, "error": f"Unknown project_id: {req_id}"})
                        return
                    target_ws = mount_workspace(Path(matched["path"]), label=matched["label"])
                boot = _build_bootstrap_payload(
                    target_ws["primary_bp"],
                    target_ws["project_dir"],
                    ws_id=target_ws["ws_id"],
                    mounted_workspaces=_public_ws_list(),
                )
                self._send_json(200, boot)
                return

            bp = _bundle_for_fig(ws, body.get("figure_id"))

            if path == "/api/diff":
                old_fid = body.get("old_figure_id")
                new_fid = body.get("new_figure_id") or body.get("figure_id")
                old_bp = _bundle_for_fig(ws, old_fid) if old_fid else None
                new_bp = _bundle_for_fig(ws, new_fid)
                if old_bp is None or not old_bp.exists():
                    self._send_json(400, {"ok": False, "error": "old_figure_id is required and must exist in workspace"})
                    return
                ms_path = body.get("manuscript")
                if ms_path:
                    resolved_ms = (ws["project_dir"] / str(ms_path)).resolve() if not Path(str(ms_path)).is_absolute() else Path(str(ms_path)).resolve()
                    if not resolved_ms.is_relative_to(ws["project_dir"].resolve()):
                        self._send_json(403, {"ok": False, "error_code": "ERR_PATH_OUTSIDE_WORKSPACE", "summary": "Manuscript path must reside inside mounted workspace."})
                        return
                    ms_path = str(resolved_ms)
                res = diff_figures(
                    old_bp,
                    new_bp,
                    claims=body.get("claims"),
                    manuscript=ms_path,
                    save=bool(body.get("save", False)),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/perceptual-audit":
                res = audit_perceptual(bp)
                self._send_json(200, res)
                return

            if path == "/api/share-preview":
                res = preview_share_package(
                    bp,
                    project_dir=ws["project_dir"],
                    include_project_crystals=not bool(body.get("single_figure", True)),
                    share_mode=body.get("share_mode") or "review",
                    allow_public=bool(body.get("allow_public", False)),
                    allowed_tables=body.get("allowed_tables"),
                    allowed_columns=body.get("allowed_columns"),
                    include_comments=bool(body.get("include_comments", False)),
                    include_evidence=bool(body.get("include_evidence", False)),
                )
                self._send_json(200 if (res.get("ok") or res.get("preview_only")) else 400, res)
                return

            if path == "/api/export-living":
                download_mode = bool(body.get("download", False))
                out_path_raw = body.get("out_html_path")
                if download_mode:
                    with tempfile.TemporaryDirectory() as td:
                        tmp_out = Path(td) / f"{bp.stem}.gloss.html"
                        res = export_living_unit(
                            bp,
                            out_html_path=tmp_out,
                            project_dir=ws["project_dir"],
                            include_project_crystals=not bool(body.get("single_figure", True)),
                            share_mode=body.get("share_mode") or "review",
                            allow_public=bool(body.get("allow_public", False)),
                            allowed_tables=body.get("allowed_tables"),
                            allowed_columns=body.get("allowed_columns"),
                            include_comments=bool(body.get("include_comments", False)),
                            include_evidence=bool(body.get("include_evidence", False)),
                            full_grid=bool(body.get("full_grid", False)),
                        )
                        if not res.get("written") or not tmp_out.is_file():
                            self._send_json(400, res)
                            return
                        html_bytes = tmp_out.read_bytes()
                        fname = f"{bp.stem}.{res.get('share_mode', 'review')}.gloss.html"
                        self._send_bytes(
                            200,
                            html_bytes,
                            "text/html; charset=utf-8",
                            extra_headers={
                                "Content-Disposition": f'attachment; filename="{fname}"',
                                "X-Gloss-Template-Profile": str(res.get("template_profile") or ""),
                                "X-Gloss-Share-Mode": str(res.get("share_mode") or ""),
                            },
                        )
                        return
                # Disk write must stay inside workspace and outside read-only .gloss/
                out_target: Path | None = None
                if out_path_raw:
                    cand_out = Path(str(out_path_raw))
                    out_target = cand_out.resolve() if cand_out.is_absolute() else (ws["project_dir"] / cand_out).resolve()
                    if not out_target.is_relative_to(ws["project_dir"].resolve()):
                        self._send_json(403, {"ok": False, "error_code": "ERR_PATH_OUTSIDE_WORKSPACE", "summary": "Export output path must remain inside mounted workspace."})
                        return
                res = export_living_unit(
                    bp,
                    out_html_path=out_target,
                    project_dir=ws["project_dir"],
                    include_project_crystals=not bool(body.get("single_figure", True)),
                    share_mode=body.get("share_mode") or "review",
                    allow_public=bool(body.get("allow_public", False)),
                    allowed_tables=body.get("allowed_tables"),
                    allowed_columns=body.get("allowed_columns"),
                    include_comments=bool(body.get("include_comments", False)),
                    include_evidence=bool(body.get("include_evidence", False)),
                    full_grid=bool(body.get("full_grid", False)),
                )
                self._send_json(200 if res.get("written") else 400, res)
                return

            if path == "/api/compile-view":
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

            if path == "/api/promote-canvas-edits":
                vid_raw = re.sub(r"[^A-Za-z0-9._-]+", "-", str(body.get("view_id") or "studio-custom")).strip("-") or "studio-custom"
                if body.get("operations"):
                    res = compile_view(bp, view_id=vid_raw, operations=body.get("operations") or [])
                else:
                    res = promote_canvas_edits(bp, edit_doc=body.get("edit_doc"), view_id=vid_raw)
                if res.get("ok") and res.get("output_svg"):
                    res["svg"] = Path(res["output_svg"]).read_text(encoding="utf-8")
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/verify-canvas-svg":
                svg_txt = str(body.get("derived_svg") or "")
                if not svg_txt.strip():
                    self._send_json(400, {"ok": False, "error": "Missing derived_svg"})
                    return
                with tempfile.NamedTemporaryFile("w", suffix=".svg", encoding="utf-8", delete=False) as tf:
                    tf.write(svg_txt)
                    tmp_p = Path(tf.name)
                try:
                    res = verify_view(bp, tmp_p, allow_label_move=True)
                finally:
                    tmp_p.unlink(missing_ok=True)
                self._send_json(200, res)
                return

            if path == "/api/export-figure":
                svg_txt = str(body.get("svg") or "")
                fmt = str(body.get("format") or "pdf").lower()
                fname = re.sub(r"[^A-Za-z0-9._-]+", "_", str(body.get("filename") or f"figure.{fmt}"))
                if not svg_txt.strip():
                    self._send_json(400, {"ok": False, "error": "Missing svg"})
                    return
                if fmt == "pdf":
                    pdf_bytes = _convert_svg_to_pdf_bytes(svg_txt)
                    if pdf_bytes:
                        self.send_response(200)
                        self.send_header("Content-Type", "application/pdf")
                        self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                        self.send_header("Content-Length", str(len(pdf_bytes)))
                        self.end_headers()
                        self.wfile.write(pdf_bytes)
                        return
                self._send_json(200, {"ok": False, "fallback": "browser_print", "message": "No local SVG->PDF binary (rsvg-convert/inkscape/cairosvg) found."})
                return

            if path == "/api/accrete":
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

            if path == "/api/drive":
                res = drive_workbench(bp, command=body.get("command") or body, agent_name=str(body.get("agent") or "gloss-agent"))
                self._send_json(200, res)
                return

            if path == "/api/ai-ui":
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

            if path == "/api/inbox":
                res = submit_agent_inbox(
                    bp,
                    prompt=str(body.get("prompt") or ""),
                    entities=body.get("entities"),
                    box_pt=body.get("box_pt"),
                    figure_id=body.get("figure_id"),
                )
                self._send_json(200, res)
                return

            if path == "/api/selection":
                res = save_live_selection(
                    bp,
                    entities=body.get("entities"),
                    figure_id=body.get("figure_id"),
                    element_ids=body.get("element_ids"),
                    box_pt=body.get("box_pt"),
                    row_preview=body.get("row_preview"),
                    brushed_count=int(body.get("brushed_count") or 0),
                    cleared=bool(body.get("cleared", False)),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/canvas-edits":
                res = save_canvas_edits(bp, edit_doc=body.get("edit_doc") or {})
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/comments":
                act = str(body.get("action") or "add").strip().lower()
                if act == "list":
                    target_c: Path = ws["project_dir"] if body.get("scope") == "project" else bp
                    res = list_comments(target_c, status=str(body.get("status") or "all"))
                elif act == "add":
                    res = add_comment(
                        bp,
                        body=str(body.get("body") or ""),
                        author=str(body.get("author") or "user"),
                        anchor=body.get("anchor"),
                    )
                elif act == "reply":
                    res = reply_comment(
                        bp,
                        comment_id=str(body.get("comment_id") or ""),
                        body=str(body.get("body") or ""),
                        author=str(body.get("author") or "user"),
                        resolve=bool(body.get("resolve", False)),
                        linked_artifacts=body.get("linked_artifacts"),
                        linked_views=body.get("linked_views"),
                    )
                elif act == "resolve":
                    res = set_comment_status(bp, comment_id=str(body.get("comment_id") or ""), status="resolved")
                elif act == "reopen":
                    res = set_comment_status(bp, comment_id=str(body.get("comment_id") or ""), status="open")
                elif act == "delete":
                    res = delete_comment(bp, comment_id=str(body.get("comment_id") or ""))
                elif act == "import":
                    target_imp: Path = ws["project_dir"] if body.get("scope") == "project" else bp
                    res = import_comments(target_imp, body.get("receipt") or {})
                else:
                    res = {
                        "ok": False,
                        "gate_status": "FAIL",
                        "error_code": "UNKNOWN_COMMENT_ACTION",
                        "summary": f"Unknown comment action '{act}'.",
                    }
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/evidence":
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

            if path == "/api/hypothesis":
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

            if path == "/api/decide":
                res = record_decision(
                    bp,
                    target_id=str(body.get("target_id") or ""),
                    disposition=str(body.get("disposition") or "parked"),
                    rationale=str(body.get("rationale") or "Committed in Gloss Workbench"),
                    reviewer=str(body.get("reviewer") or "researcher"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/graph-read":
                res = read_semantic_graph(
                    ws["project_dir"],
                    mode=body.get("mode"),
                    node_id=body.get("node_id"),
                    source_id=body.get("source_id"),
                    target_id=body.get("target_id"),
                    query=body.get("query"),
                    hops=int(body.get("hops") or 1),
                    limit=int(body.get("limit") or 40),
                    refresh=bool(body.get("refresh", False)),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/audit-claims":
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

            if path == "/api/query":
                res = query_bundle(
                    bp,
                    kind=str(body.get("kind") or "table"),
                    table_id=body.get("table_id"),
                    columns=body.get("columns"),
                    where=body.get("where"),
                    search=body.get("search"),
                    sort_by=body.get("sort_by"),
                    descending=bool(body.get("descending", False)),
                    offset=int(body.get("offset") or 0),
                    limit=int(body.get("limit") or 25),
                    path=body.get("path"),
                    start_line=int(body.get("start_line") or 1),
                    section=str(body.get("section") or "summary"),
                    role=body.get("role"),
                    panel_id=body.get("panel_id"),
                    prefix=body.get("prefix"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/artifacts":
                act = str(body.get("action") or "list").strip().lower()
                scope_target: Path = ws["project_dir"] if body.get("scope") == "project" else bp
                if act == "put":
                    res = put_artifact(
                        scope_target,
                        artifact_id=str(body.get("artifact_id") or ""),
                        content=body.get("content", ""),
                        kind=str(body.get("kind") or "widget"),
                        title=body.get("title"),
                        summary=str(body.get("summary") or ""),
                        mime_type=body.get("mime_type"),
                        filename=body.get("filename"),
                        slot=str(body.get("slot") or "dock"),
                        anchors=body.get("anchors"),
                        tags=body.get("tags"),
                        metadata=body.get("metadata"),
                        author=str(body.get("author") or "agent"),
                    )
                elif act == "get":
                    res = get_artifact(scope_target, str(body.get("artifact_id") or ""))
                elif act == "delete":
                    res = delete_artifact(scope_target, str(body.get("artifact_id") or ""))
                else:
                    res = list_artifacts(
                        scope_target,
                        kind=body.get("kind"),
                        slot=body.get("slot"),
                        tag=body.get("tag"),
                        include_content=bool(body.get("include_content", False)),
                    )
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/shutdown":
                self._send_json(200, {"ok": True, "stopping": True})
                threading.Thread(target=server.shutdown, daemon=True).start()
                return

            self._send_json(404, {"ok": False, "error": "Unknown endpoint"})

    class _QuietThreadingHTTPServer(ThreadingHTTPServer):
        daemon_threads = True

        def server_close(self) -> None:
            if preview_server:
                preview_server.shutdown()
                preview_server.server_close()
            super().server_close()

        def handle_error(self, request: Any, client_address: Any) -> None:
            exc = sys.exc_info()[1]
            if isinstance(exc, (ConnectionResetError, BrokenPipeError, TimeoutError)):
                return
            super().handle_error(request, client_address)

    server = _QuietThreadingHTTPServer((host, port), WorkbenchHandler)
    actual_port = server.server_address[1]
    state_ctx["port"] = actual_port

    if idle_timeout_seconds and idle_timeout_seconds > 0:
        def _idle_watchdog() -> None:
            while True:
                time.sleep(min(30.0, max(2.0, idle_timeout_seconds / 6.0)))
                if state_ctx["active_sse_clients"] == 0 and (time.time() - state_ctx["last_activity"]) >= idle_timeout_seconds:
                    try:
                        server.shutdown()
                    except Exception:
                        pass
                    return
        threading.Thread(target=_idle_watchdog, daemon=True).start()

    return server, state_ctx


def serve_workbench(
    target_path: str | Path,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
    *,
    session_token: str | None = None,
    idle_timeout_seconds: float | None = None,
) -> None:
    """Start localhost multi-file Web App server with Streaming API, Range reads, and Delta SSE."""
    server, ctx = create_workbench_server(
        target_path,
        host=host,
        port=port,
        session_token=session_token,
        idle_timeout_seconds=idle_timeout_seconds,
    )
    ws = ctx["workspaces"][ctx["active_ws_id"]]
    url = f"http://{host}:{ctx['port']}/?ws={ws['ws_id']}&fig={ws['primary_figure_id']}"
    print(
        json.dumps(
            {
                "ok": True,
                "url": url,
                "ws_id": ws["ws_id"],
                "primary_bundle": str(ws["primary_bp"]),
                "project_dir": str(ws["project_dir"]),
                "webapp_mode": ctx["webapp_dir"] is not None,
            }
        ),
        flush=True,
    )
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
