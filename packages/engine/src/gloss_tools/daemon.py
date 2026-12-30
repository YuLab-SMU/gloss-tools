"""Single-instance local Web App daemon lifecycle & multi-workspace mounting (`~/.gloss/webapp-daemon.json`)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time
from typing import Any
import urllib.error
import urllib.request
import webbrowser

from .serve import create_workbench_server

DEFAULT_DAEMON_HOST = "127.0.0.1"
DEFAULT_DAEMON_PORT = 8765
DEFAULT_IDLE_TIMEOUT_SECONDS = 7200.0


def default_state_file() -> Path:
    env_p = os.environ.get("GLOSS_DAEMON_STATE_FILE", "").strip()
    if env_p:
        return Path(env_p).expanduser().resolve()
    return (Path.home() / ".gloss" / "webapp-daemon.json").resolve()


def _read_state_file(sf: Path) -> dict[str, Any] | None:
    if not sf.is_file():
        return None
    try:
        data = json.loads(sf.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _write_state_file(sf: Path, payload: dict[str, Any]) -> None:
    sf.parent.mkdir(parents=True, exist_ok=True)
    tmp = sf.parent / f".{sf.name}.tmp.{os.getpid()}"
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, sf)


def _http_json(
    url: str,
    *,
    method: str = "GET",
    token: str | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 1.5,
) -> tuple[int, dict[str, Any]]:
    raw = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs: dict[str, str] = {}
    if raw is not None:
        hdrs["Content-Type"] = "application/json"
    if token:
        hdrs["X-Gloss-Token"] = token
    req = urllib.request.Request(url, data=raw, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        try:
            return err.code, json.loads(err.read().decode("utf-8"))
        except Exception:
            return err.code, {"ok": False, "error": str(err)}
    except Exception as exc:
        return 0, {"ok": False, "error": str(exc)}


def _is_port_free(host: str, port: int) -> bool:
    if port <= 0:
        return True
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def _pick_available_port(host: str, preferred_port: int) -> int:
    if preferred_port > 0 and _is_port_free(host, preferred_port):
        return preferred_port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def daemon_status(*, state_file: str | Path | None = None) -> dict[str, Any]:
    """Check whether the local single-instance Gloss Web App daemon is running and healthy."""
    sf = Path(state_file).resolve() if state_file else default_state_file()
    info = _read_state_file(sf)
    if not info:
        return {"ok": True, "running": False, "state_file": str(sf)}

    host = str(info.get("host") or DEFAULT_DAEMON_HOST)
    port = int(info.get("port") or 0)
    if port <= 0:
        sf.unlink(missing_ok=True)
        return {"ok": True, "running": False, "state_file": str(sf)}

    st, health = _http_json(f"http://{host}:{port}/api/health", timeout=0.8)
    if st == 200 and health.get("ok") and health.get("service") == "gloss-webapp":
        return {
            "ok": True,
            "running": True,
            "pid": health.get("pid", info.get("pid")),
            "host": host,
            "port": port,
            "url": f"http://{host}:{port}/",
            "active_ws_id": health.get("active_ws_id"),
            "workspaces_count": health.get("workspaces_count", 0),
            "active_sse_clients": health.get("active_sse_clients", 0),
            "idle_seconds": health.get("idle_seconds", 0.0),
            "webapp_mode": health.get("webapp_mode", False),
            "started_at": info.get("started_at"),
            "state_file": str(sf),
        }

    # Stale state file cleanup
    sf.unlink(missing_ok=True)
    return {"ok": True, "running": False, "cleaned_stale_state": True, "state_file": str(sf)}


def stop_daemon(*, state_file: str | Path | None = None) -> dict[str, Any]:
    """Gracefully stop the running local Gloss Web App daemon (if any) and clean its state file."""
    sf = Path(state_file).resolve() if state_file else default_state_file()
    info = _read_state_file(sf)
    if not info:
        return {"ok": True, "stopped": False, "was_running": False, "state_file": str(sf)}

    host = str(info.get("host") or DEFAULT_DAEMON_HOST)
    port = int(info.get("port") or 0)
    token = str(info.get("token") or "")
    pid = int(info.get("pid") or 0)

    was_running = False
    if port > 0:
        st, _ = _http_json(f"http://{host}:{port}/api/shutdown", method="POST", token=token, body={}, timeout=1.0)
        if st == 200:
            was_running = True

    deadline = time.time() + 2.5
    while time.time() < deadline and port > 0:
        st_h, _ = _http_json(f"http://{host}:{port}/api/health", timeout=0.25)
        if st_h != 200:
            break
        time.sleep(0.08)

    if pid > 0 and pid != os.getpid():
        try:
            os.kill(pid, 0)
            os.kill(pid, signal.SIGTERM)
            was_running = True
        except OSError:
            pass

    sf.unlink(missing_ok=True)
    return {"ok": True, "stopped": True, "was_running": was_running, "pid": pid, "state_file": str(sf)}


def _mount_on_daemon(
    host: str,
    port: int,
    token: str,
    target_path: str | Path,
    *,
    surface: str | None = None,
    label: str | None = None,
) -> tuple[int, dict[str, Any]]:
    payload: dict[str, Any] = {"target_path": str(Path(target_path).resolve())}
    if surface:
        payload["surface"] = surface
    if label:
        payload["label"] = label
    return _http_json(f"http://{host}:{port}/api/workspaces/mount", method="POST", token=token, body=payload, timeout=3.0)


def ensure_webapp_daemon(
    target_path: str | Path,
    *,
    host: str = DEFAULT_DAEMON_HOST,
    port: int = DEFAULT_DAEMON_PORT,
    surface: str | None = None,
    label: str | None = None,
    open_browser: bool = False,
    idle_timeout_seconds: float = DEFAULT_IDLE_TIMEOUT_SECONDS,
    state_file: str | Path | None = None,
) -> dict[str, Any]:
    """Ensure the single-instance local Gloss Web App daemon is running, mount `target_path`, and return its URL."""
    resolved_target = Path(target_path).resolve()
    if not resolved_target.exists():
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_TARGET_NOT_FOUND",
            "summary": f"Target path not found: {resolved_target}",
        }

    sf = Path(state_file).resolve() if state_file else default_state_file()

    # 1. Fast path: reuse existing live daemon (< 30 ms, zero port conflict!)
    existing = _read_state_file(sf)
    if existing:
        ex_host = str(existing.get("host") or DEFAULT_DAEMON_HOST)
        ex_port = int(existing.get("port") or 0)
        ex_tok = str(existing.get("token") or "")
        if ex_port > 0 and ex_tok:
            st_h, health = _http_json(f"http://{ex_host}:{ex_port}/api/health", timeout=0.6)
            if st_h == 200 and health.get("ok") and health.get("service") == "gloss-webapp":
                st_m, mounted = _mount_on_daemon(ex_host, ex_port, ex_tok, resolved_target, surface=surface, label=label)
                if st_m == 200 and mounted.get("ok"):
                    url = str(mounted["url"])
                    if open_browser:
                        webbrowser.open(url)
                    return {
                        "ok": True,
                        "gate_status": "PASS",
                        "mode": "webapp",
                        "reused_daemon": True,
                        "pid": health.get("pid", existing.get("pid")),
                        "host": ex_host,
                        "port": ex_port,
                        "ws_id": mounted["ws_id"],
                        "primary_figure_id": mounted["primary_figure_id"],
                        "primary_bundle": mounted["primary_bundle"],
                        "project_dir": mounted["project_dir"],
                        "url": url,
                        "workspaces": mounted.get("workspaces") or [],
                        "state_file": str(sf),
                    }

    # 2. Spawn detached single-instance daemon on an available localhost port
    chosen_port = _pick_available_port(host, port)
    token = secrets.token_urlsafe(24)

    env = os.environ.copy()
    engine_src = str(Path(__file__).resolve().parents[1])
    prev_pp = env.get("PYTHONPATH", "")
    if engine_src not in prev_pp.split(os.pathsep):
        env["PYTHONPATH"] = f"{engine_src}{os.pathsep}{prev_pp}" if prev_pp else engine_src
    env["GLOSS_DAEMON_TOKEN"] = token

    cmd = [
        sys.executable,
        "-m",
        "gloss_tools.daemon",
        "--serve-daemon",
        "--host",
        host,
        "--port",
        str(chosen_port),
        "--state-file",
        str(sf),
        "--idle-timeout",
        str(idle_timeout_seconds),
    ]
    proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env=env,
        close_fds=True,
    )

    # Wait for daemon /api/health readiness
    deadline = time.time() + 6.0
    ready_health: dict[str, Any] | None = None
    while time.time() < deadline:
        st_h, health = _http_json(f"http://{host}:{chosen_port}/api/health", timeout=0.3)
        if st_h == 200 and health.get("ok") and health.get("service") == "gloss-webapp":
            ready_health = health
            break
        if proc.poll() is not None:
            break
        time.sleep(0.05)

    if not ready_health:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_DAEMON_START_FAILED",
            "summary": f"Gloss local Web App daemon failed to become healthy on http://{host}:{chosen_port}/",
        }

    st_m, mounted = _mount_on_daemon(host, chosen_port, token, resolved_target, surface=surface, label=label)
    if st_m != 200 or not mounted.get("ok"):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_WORKSPACE_MOUNT_FAILED",
            "summary": str(mounted.get("error") or f"Failed to mount workspace: {resolved_target}"),
        }

    url = str(mounted["url"])
    if open_browser:
        webbrowser.open(url)

    return {
        "ok": True,
        "gate_status": "PASS",
        "mode": "webapp",
        "reused_daemon": False,
        "pid": ready_health.get("pid", proc.pid),
        "host": host,
        "port": chosen_port,
        "ws_id": mounted["ws_id"],
        "primary_figure_id": mounted["primary_figure_id"],
        "primary_bundle": mounted["primary_bundle"],
        "project_dir": mounted["project_dir"],
        "url": url,
        "workspaces": mounted.get("workspaces") or [],
        "state_file": str(sf),
    }


def _run_daemon_process(host: str, port: int, state_file: Path, idle_timeout: float) -> int:
    token = os.environ.get("GLOSS_DAEMON_TOKEN") or secrets.token_urlsafe(24)
    server, ctx = create_workbench_server(
        None,
        host=host,
        port=port,
        session_token=token,
        require_auth=True,
        idle_timeout_seconds=idle_timeout if idle_timeout > 0 else None,
    )
    actual_port = int(ctx["port"])
    state_payload = {
        "pid": os.getpid(),
        "host": host,
        "port": actual_port,
        "token": token,
        "started_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "idle_timeout_seconds": idle_timeout,
    }
    _write_state_file(state_file, state_payload)

    def _handle_sig(_signum: int, _frame: Any) -> None:
        try:
            server.shutdown()
        except Exception:
            pass

    signal.signal(signal.SIGTERM, _handle_sig)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        cur = _read_state_file(state_file)
        if cur and cur.get("pid") == os.getpid():
            state_file.unlink(missing_ok=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gloss local Web App daemon entrypoint")
    ap.add_argument("--serve-daemon", action="store_true")
    ap.add_argument("--host", default=DEFAULT_DAEMON_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_DAEMON_PORT)
    ap.add_argument("--state-file", default=str(default_state_file()))
    ap.add_argument("--idle-timeout", type=float, default=DEFAULT_IDLE_TIMEOUT_SECONDS)
    args = ap.parse_args(argv)
    if args.serve_daemon:
        return _run_daemon_process(args.host, args.port, Path(args.state_file).resolve(), args.idle_timeout)
    print(json.dumps(daemon_status(state_file=args.state_file), indent=2))
    return 0


def live_answer_command(target: str | Path, action: str, *, plan: dict | None = None,
                        task_id: str | None = None, base_revision: int | None = None,
                        base_snapshot: str | None = None) -> dict[str, Any]:
    """Publish to the explicitly mounted local project, never the daemon's active fallback."""
    from .answers import _fail
    from .serve import _ws_id_for_dir

    root = Path(target).resolve()
    if root.is_file() or (root / "asset-map.json").is_file():
        root = root.parent
    info = _read_state_file(default_state_file())
    hint = "Open the project with glt open and use its directory for both context and publish."
    if (not info or not all(info.get(k) for k in ("host", "port", "token"))
            or action not in ("publish", "live", "close")):
        return _fail("LIVE_CANVAS_REQUIRED", "No local live Canvas available.", hint)
    ws_id = _ws_id_for_dir(root)
    data = {"action": action, "ws_id": ws_id, "plan": plan, "task_id": task_id,
            "base_revision": base_revision, "base_snapshot": base_snapshot}
    url = f"http://{info['host']}:{int(info['port'])}/api/answers"
    status, result = _http_json(url, method="POST", token=info["token"], body=data, timeout=12)
    if status != 200:
        return _fail(result.get("error_code", "LIVE_CANVAS_REQUIRED"),
                     result.get("summary", "Cannot reach a compatible Canvas daemon."), hint)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
