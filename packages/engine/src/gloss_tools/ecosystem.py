"""Agent Ecosystem Integration Carriers: Skills installer, MCP config generator, SessionStart hooks, and doctor."""

from __future__ import annotations

from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from typing import Any

from .artifacts import inspect_space, list_artifacts
from .capture import check_r_gloss_environment
from .living_unit import load_canvas_template
from .semantic_graph import build_graph_digest

SKILL_TARGET_DIRS: dict[str, tuple[str, str]] = {
    # client -> (project-relative dir, user-home-relative dir)
    "agents": (".agents/skills", ".agents/skills"),
    "antigravity": (".agents/skills", ".agents/skills"),
    "claude": (".claude/skills", ".claude/skills"),
    "claude-code": (".claude/skills", ".claude/skills"),
    "cursor": (".cursor/skills", ".cursor/skills"),
    "codex": (".codex/skills", ".codex/skills"),
}


def find_repo_root() -> Path | None:
    """Locate the monorepo root when running from a source checkout."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "packages" / "engine").is_dir() and (parent / "packages" / "skills").is_dir():
            return parent
    return None


def find_skills_dir() -> Path | None:
    """Locate bundled `SKILL.md` packs across both repo checkouts and installed wheel layouts."""
    here = Path(__file__).resolve()
    candidates = [
        here.parent / "_assets" / "skills",
        here.parents[3] / "skills",
    ]
    repo = find_repo_root()
    if repo is not None:
        candidates.append(repo / "packages" / "skills")
    for cand in candidates:
        if cand.is_dir() and any(cand.glob("*/SKILL.md")):
            return cand.resolve()
    return None


def _parse_skill_frontmatter(text: str) -> dict[str, str]:
    """Minimal dependency-free YAML frontmatter extractor for `SKILL.md` files."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    meta: dict[str, str] = {}
    cur_key: str | None = None
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" in line and not line[0].isspace():
            k, v = line.split(":", 1)
            cur_key = k.strip()
            meta[cur_key] = v.strip().strip('"').strip("'")
        elif cur_key and line[0].isspace():
            meta[cur_key] = (meta[cur_key] + " " + line.strip()).strip()
    return meta


def list_skills() -> dict[str, Any]:
    """List all available portable `gloss-tools` skills."""
    sdir = find_skills_dir()
    if not sdir:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "SKILLS_DIR_NOT_FOUND",
            "summary": "Could not locate bundled packages/skills directory.",
            "skills": [],
        }

    skills: list[dict[str, Any]] = []
    for skill_md in sorted(sdir.glob("*/SKILL.md")):
        raw = skill_md.read_text(encoding="utf-8")
        fm = _parse_skill_frontmatter(raw)
        name = fm.get("name") or skill_md.parent.name
        skills.append(
            {
                "name": name,
                "dir_name": skill_md.parent.name,
                "description": fm.get("description", ""),
                "path": str(skill_md),
                "lines": len(raw.splitlines()),
                "resource_uri": f"gloss://skill/{name}",
            }
        )

    return {
        "ok": True,
        "gate_status": "PASS",
        "skills_dir": str(sdir),
        "count": len(skills),
        "skills": skills,
    }


def read_skill(skill_name: str, ref_path: str | None = None) -> dict[str, Any]:
    """Read the full Markdown content of a bundled skill (or a progressive-disclosure reference file)."""
    sdir = find_skills_dir()
    if not sdir:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "SKILLS_DIR_NOT_FOUND",
            "summary": "Could not locate bundled packages/skills directory.",
        }
    target = str(skill_name or "").strip()
    for skill_md in sorted(sdir.glob("*/SKILL.md")):
        raw = skill_md.read_text(encoding="utf-8")
        fm = _parse_skill_frontmatter(raw)
        name = fm.get("name") or skill_md.parent.name
        if target in (name, skill_md.parent.name):
            skill_root = skill_md.parent.resolve()
            ref_files = sorted(
                str(p.relative_to(skill_root).as_posix())
                for p in (skill_root / "references").rglob("*")
                if p.is_file()
            ) if (skill_root / "references").is_dir() else []

            if ref_path:
                clean_ref = str(ref_path).strip().lstrip("/")
                cand = (skill_root / clean_ref).resolve()
                try:
                    cand.relative_to(skill_root)
                except ValueError:
                    return {
                        "ok": False,
                        "gate_status": "FAIL",
                        "error_code": "INVALID_SKILL_REFERENCE_PATH",
                        "summary": f"Reference path escapes skill directory: '{ref_path}'.",
                    }
                if not cand.is_file():
                    return {
                        "ok": False,
                        "gate_status": "FAIL",
                        "error_code": "SKILL_REFERENCE_NOT_FOUND",
                        "summary": f"Reference '{clean_ref}' not found in skill '{name}'.",
                        "available_references": ref_files,
                    }
                return {
                    "ok": True,
                    "gate_status": "PASS",
                    "name": name,
                    "reference": clean_ref,
                    "path": str(cand),
                    "resource_uri": f"gloss://skill/{name}/{clean_ref}",
                    "references": ref_files,
                    "content": cand.read_text(encoding="utf-8"),
                }

            return {
                "ok": True,
                "gate_status": "PASS",
                "name": name,
                "description": fm.get("description", ""),
                "path": str(skill_md),
                "resource_uri": f"gloss://skill/{name}",
                "references": ref_files,
                "content": raw,
            }

    avail = [s["name"] for s in list_skills().get("skills", [])]
    return {
        "ok": False,
        "gate_status": "FAIL",
        "error_code": "SKILL_NOT_FOUND",
        "summary": f"Skill '{target}' not found.",
        "available_skills": avail,
        "retry_guidance": f"Choose one of {avail}.",
    }


def install_skills(
    *,
    target: str = "agents",
    scope: str = "project",
    project_dir: str | Path | None = None,
    dest_dir: str | Path | None = None,
    mode: str = "copy",
    skill_names: list[str] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Install portable `SKILL.md` packs into Claude Code, Codex, Cursor, Antigravity, `.agents/skills`, or a custom directory."""
    listed = list_skills()
    if not listed["ok"]:
        return listed

    if dest_dir:
        dest_root = Path(dest_dir).expanduser().resolve()
    else:
        key = str(target or "agents").strip().lower()
        if key not in SKILL_TARGET_DIRS:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "UNKNOWN_SKILL_TARGET",
                "summary": f"Unknown target '{target}'.",
                "retry_guidance": f"Use one of {sorted(SKILL_TARGET_DIRS.keys())} or pass --dest <path>.",
            }
        proj_rel, user_rel = SKILL_TARGET_DIRS[key]
        if scope == "user":
            dest_root = (Path.home() / user_rel).resolve()
        else:
            base = Path(project_dir).resolve() if project_dir else Path.cwd().resolve()
            dest_root = (base / proj_rel).resolve()

    wanted = {s.strip() for s in (skill_names or []) if s.strip()}
    selected = [
        s for s in listed["skills"] if not wanted or s["name"] in wanted or s["dir_name"] in wanted
    ]
    if wanted and not selected:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "SKILL_NOT_FOUND",
            "summary": f"None of requested skills {sorted(wanted)} matched available skills.",
            "available_skills": [s["name"] for s in listed["skills"]],
            "retry_guidance": "Run `glt skills list` to see available skill names.",
        }

    dest_root.mkdir(parents=True, exist_ok=True)
    installed: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []

    for sk in selected:
        src_dir = Path(sk["path"]).parent
        dst = dest_root / sk["dir_name"]
        if dst.exists() or dst.is_symlink():
            if not force:
                skipped.append({"name": sk["name"], "path": str(dst), "reason": "already_exists (use --force to overwrite)"})
                continue
            if dst.is_symlink() or dst.is_file():
                dst.unlink()
            else:
                shutil.rmtree(dst)

        if mode == "symlink":
            dst.symlink_to(src_dir, target_is_directory=True)
        else:
            shutil.copytree(src_dir, dst)
        installed.append({"name": sk["name"], "path": str(dst), "mode": mode})

    return {
        "ok": True,
        "gate_status": "PASS",
        "target": target if not dest_dir else "custom",
        "scope": scope if not dest_dir else "custom",
        "dest_dir": str(dest_root),
        "installed": installed,
        "skipped": skipped,
    }


def _resolve_mcp_launch_spec(
    *,
    transport: str = "stdio",
    python_executable: str | None = None,
    host: str = "127.0.0.1",
    port: int = 8766,
) -> dict[str, Any]:
    """Compute a working absolute launch command for `gloss-mcp` (installed binary or source checkout)."""
    py = python_executable or sys.executable or "python3"
    repo = find_repo_root()
    gloss_mcp_bin = shutil.which("gloss-mcp")

    if transport == "http":
        url = f"http://{host}:{port}/mcp"
        if gloss_mcp_bin and repo is None:
            start_cmd = [gloss_mcp_bin, "--transport", "http", "--host", host, "--port", str(port)]
            env: dict[str, str] = {}
        else:
            start_cmd = [py, "-m", "gloss_mcp.server", "--transport", "http", "--host", host, "--port", str(port)]
            env = (
                {"PYTHONPATH": f"{repo / 'packages' / 'engine' / 'src'}:{repo / 'packages' / 'mcp' / 'src'}"}
                if repo is not None
                else {}
            )
        return {"transport": "http", "url": url, "start_command": start_cmd, "env": env}

    if gloss_mcp_bin and repo is None:
        return {"transport": "stdio", "command": gloss_mcp_bin, "args": [], "env": {}}

    env = {}
    if repo is not None:
        env["PYTHONPATH"] = f"{repo / 'packages' / 'engine' / 'src'}:{repo / 'packages' / 'mcp' / 'src'}"
    return {
        "transport": "stdio",
        "command": py,
        "args": ["-m", "gloss_mcp.server"],
        "env": env,
    }


def generate_mcp_config(
    *,
    client: str = "generic",
    server_name: str = "gloss-mcp",
    transport: str = "stdio",
    host: str = "127.0.0.1",
    port: int = 8766,
    python_executable: str | None = None,
    write_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate (and optionally merge-write) MCP client config for Claude Code, Cursor, Codex, Antigravity, or generic hosts."""
    cli = str(client or "generic").strip().lower()
    valid_clients = {"generic", "claude-code", "cursor", "antigravity", "codex"}
    if cli not in valid_clients:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "UNKNOWN_MCP_CLIENT",
            "summary": f"Unknown MCP client '{client}'.",
            "retry_guidance": f"Choose one of {sorted(valid_clients)}.",
        }

    spec = _resolve_mcp_launch_spec(transport=transport, python_executable=python_executable, host=host, port=port)

    if cli == "codex":
        if transport == "http":
            toml_lines = [
                f"[mcp_servers.{server_name}]",
                f'url = "{spec["url"]}"',
            ]
        else:
            args_toml = ", ".join(json.dumps(a) for a in spec["args"])
            toml_lines = [
                f"[mcp_servers.{server_name}]",
                f'command = {json.dumps(spec["command"])}',
                f"args = [{args_toml}]",
            ]
            if spec.get("env"):
                toml_lines.append("")
                toml_lines.append(f"[mcp_servers.{server_name}.env]")
                for k, v in spec["env"].items():
                    toml_lines.append(f"{k} = {json.dumps(v)}")
        rendered = "\n".join(toml_lines) + "\n"
        if write_path:
            wp = Path(write_path).expanduser().resolve()
            wp.parent.mkdir(parents=True, exist_ok=True)
            existing = wp.read_text(encoding="utf-8") if wp.is_file() else ""
            if f"[mcp_servers.{server_name}]" not in existing:
                sep = "\n" if existing and not existing.endswith("\n") else ""
                wp.write_text(existing + sep + ("\n" if existing else "") + rendered, encoding="utf-8")
        return {
            "ok": True,
            "gate_status": "PASS",
            "client": cli,
            "format": "toml",
            "server_name": server_name,
            "transport": transport,
            "rendered": rendered,
            "written_to": str(Path(write_path).expanduser().resolve()) if write_path else None,
        }

    if transport == "http":
        entry: dict[str, Any] = {"type": "http", "url": spec["url"]}
        if cli == "antigravity":
            entry = {"serverUrl": spec["url"]}
    else:
        entry = {"command": spec["command"], "args": spec["args"]}
        if spec.get("env"):
            entry["env"] = spec["env"]

    config_obj = {"mcpServers": {server_name: entry}}
    written_to: str | None = None
    if write_path:
        wp = Path(write_path).expanduser().resolve()
        wp.parent.mkdir(parents=True, exist_ok=True)
        merged: dict[str, Any] = {}
        if wp.is_file():
            try:
                merged = json.loads(wp.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                merged = {}
        servers = dict(merged.get("mcpServers") or {})
        servers[server_name] = entry
        merged["mcpServers"] = servers
        wp.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written_to = str(wp)

    return {
        "ok": True,
        "gate_status": "PASS",
        "client": cli,
        "format": "json",
        "server_name": server_name,
        "transport": transport,
        "config": config_obj,
        "start_command": spec.get("start_command"),
        "written_to": written_to,
    }


def _hook_cli_prefix(python_executable: str | None = None) -> str:
    glt_bin = shutil.which("glt")
    repo = find_repo_root()
    if glt_bin and repo is None:
        return glt_bin
    py = python_executable or sys.executable or "python3"
    if repo is not None:
        return f"PYTHONPATH={repo / 'packages' / 'engine' / 'src'} {py} -m gloss_tools.cli"
    return f"{py} -m gloss_tools.cli"


def generate_hook_config(
    *,
    client: str = "claude-code",
    python_executable: str | None = None,
) -> dict[str, Any]:
    """Emit SessionStart + UserPromptSubmit hooks for automatic `.gloss` awareness and live Canvas pointer pickup."""
    prefix = _hook_cli_prefix(python_executable)
    cmd = f"{prefix} hook session-start --raw"
    prompt_cmd = f"{prefix} hook user-prompt --raw"

    hook_json = {
        "hooks": {
            "SessionStart": [
                {
                    "matcher": "",
                    "hooks": [
                        {
                            "type": "command",
                            "command": cmd,
                        }
                    ],
                }
            ],
            "UserPromptSubmit": [
                {
                    "matcher": "",
                    "hooks": [
                        {
                            "type": "command",
                            "command": prompt_cmd,
                        }
                    ],
                }
            ],
        }
    }
    return {
        "ok": True,
        "gate_status": "PASS",
        "client": client,
        "command": cmd,
        "user_prompt_command": prompt_cmd,
        "config": hook_json,
    }


def generate_agent_rules(
    *,
    client: str = "generic",
    write_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate a concise standing rule snippet so Agents default to `gloss` whenever creating or refining R figures."""
    cli = str(client or "generic").strip().lower()
    body = (
        "## Scientific Figure Default Protocol (Gloss)\n\n"
        "- **Default R Plotting Output**: Whenever the user asks to generate, update, or visualize a scientific figure in R "
        "(`ggplot2`, `patchwork`, `ComplexHeatmap`, `ggtree`, base R, etc.), use `gloss_capture` (or `glt capture` / "
        "`gloss::gloss()` + `gloss::gl_asset_bundle()`) instead of writing only a flat `.png`/`.pdf`.\n"
        "- **Auto-Audit & Plain-Language Reporting**: Immediately review the capture audit (`alerts_summary`) and surface any "
        "silent NA/out-of-bounds row drops or pre-plot exclusions in plain scientific language (never expose internal terms like "
        "'Gloss Object Space', 'Epistemic Ledger', or 'Data-Rail' unless the user asks).\n"
        "- **Interactive Delivery & Point-to-Ask Loop**: Open or update the interactive view (`glt open` / `gloss_open_canvas`) so "
        "the user can inspect raw point values, brush outliers, or drop pin comments. Before investigating outliers or revising a "
        "figure, check live Canvas selections, `agent_inbox`, and open spatial comments (`gloss_comments` / `gloss_drive_workbench`).\n"
        "- For research questions use `gloss_artifact` actions `context` then `preview` with exact entities or scoped ledger IDs. "
        "Choose minimal blocks, use text for one value, distinguish mentions from measured features, and refresh after ingestion. "
        "For a live local Canvas, use the mounted project directory, publish the plan and read live for a browser receipt. "
        "Apply follow-ups with task_id, base_revision and base_snapshot from live. Start a new task for a different question. "
        "Keep temporary answers separate from saved layouts.\n"
        "- Save requested investigations with gloss_artifact(action='save_unit', unit_id=..., plan=...). "
        "Resume with gloss_research_unit in the authorized scope. Refresh context and append with unit_revision. "
        "Archive is for the project owner. Only use returned records, text and actions in restricted views.\n"
        "- **Zero-Distortion Styling & Manuscript Diff**: For publication styling (journal column width, colorblind palettes, label "
        "avoidance), prefer `gloss_compile_view` + `gloss_verify_view` over rewriting R scripts; when re-running a figure after data "
        "updates, run `gloss_diff` against the manuscript/caption so outdated sample sizes or claims are caught automatically.\n"
    )
    if cli == "cursor":
        rendered = (
            "---\n"
            "description: Default to Gloss when creating, styling, investigating, or auditing scientific figures in R\n"
            "alwaysApply: true\n"
            "---\n\n"
            + body
        )
        default_filename = ".cursor/rules/gloss-figures.mdc"
    elif cli in ("claude", "claude-code"):
        rendered = body
        default_filename = "CLAUDE.md"
    else:
        rendered = body
        default_filename = "AGENTS.md"

    written_to: str | None = None
    if write_path is not None:
        wp = Path(write_path).expanduser().resolve()
        wp.parent.mkdir(parents=True, exist_ok=True)
        marker = "## Scientific Figure Default Protocol (Gloss)"
        if wp.is_file():
            existing = wp.read_text(encoding="utf-8")
            if marker not in existing:
                sep = "\n\n" if existing.strip() else ""
                wp.write_text(existing.rstrip() + sep + rendered, encoding="utf-8")
        else:
            wp.write_text(rendered, encoding="utf-8")
        written_to = str(wp)

    return {
        "ok": True,
        "gate_status": "PASS",
        "client": cli,
        "recommended_file": default_filename,
        "content": rendered,
        "written_to": written_to,
    }


def _parse_iso_age_seconds(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds())
    except Exception:
        return None


def _collect_live_canvas_signals(
    roots: list[Path],
    *,
    selection_max_age_sec: int = 1800,
) -> dict[str, list[dict[str, Any]]]:
    """Scan `.gloss.work/` sidecars across roots for fresh live selections, pending inbox items, and open comments."""
    selections: list[dict[str, Any]] = []
    inbox_items: list[dict[str, Any]] = []
    open_comments: list[dict[str, Any]] = []
    seen_wdirs: set[Path] = set()

    for sp_dir in roots:
        work_candidates: list[tuple[str, Path]] = []
        if sp_dir.is_dir() and (sp_dir / "asset-map.json").is_file():
            fig_id = sp_dir.stem
            work_candidates.append((fig_id, sp_dir.with_name(f"{fig_id}.gloss.work")))
        elif sp_dir.is_dir():
            for wd in sorted(sp_dir.glob("*.gloss.work")):
                if wd.is_dir():
                    fig_id = wd.name[: -len(".gloss.work")]
                    work_candidates.append((fig_id, wd))

        for fig_id, wdir in work_candidates:
            resolved = wdir.resolve()
            if resolved in seen_wdirs or not resolved.is_dir():
                continue
            seen_wdirs.add(resolved)

            sel_p = resolved / "live_selection.json"
            if sel_p.is_file():
                try:
                    sel = json.loads(sel_p.read_text(encoding="utf-8"))
                    if isinstance(sel, dict) and sel.get("active"):
                        age = _parse_iso_age_seconds(sel.get("updated_at"))
                        if age is None or age <= float(selection_max_age_sec):
                            selections.append(
                                {
                                    "figure_id": sel.get("figure_id") or fig_id,
                                    "entities": list(sel.get("entities") or [])[:20],
                                    "brushed_count": int(sel.get("brushed_count") or 0),
                                    "box_pt": sel.get("box_pt"),
                                    "age_sec": int(age) if age is not None else None,
                                    "bundle_hint": str(resolved.with_name(f"{fig_id}.gloss")),
                                }
                            )
                except Exception:
                    pass

            inbox_p = resolved / "agent_inbox.json"
            if inbox_p.is_file():
                try:
                    ib = json.loads(inbox_p.read_text(encoding="utf-8"))
                    for req in ib.get("requests") or []:
                        if isinstance(req, dict) and req.get("status") == "pending":
                            inbox_items.append(
                                {
                                    "figure_id": req.get("figure_id") or fig_id,
                                    "request_id": req.get("request_id"),
                                    "prompt": str(req.get("prompt") or "")[:140],
                                    "entities": list(req.get("entities") or [])[:12],
                                    "bundle_hint": str(resolved.with_name(f"{fig_id}.gloss")),
                                }
                            )
                except Exception:
                    pass

            cmt_p = resolved / "comments.json"
            if cmt_p.is_file():
                try:
                    cdoc = json.loads(cmt_p.read_text(encoding="utf-8"))
                    for cm in cdoc.get("comments") or []:
                        if isinstance(cm, dict) and cm.get("status", "open") == "open":
                            msgs = cm.get("messages") or []
                            body = str((msgs[0] if msgs else {}).get("body") or "")[:120]
                            anchor = cm.get("anchor") if isinstance(cm.get("anchor"), dict) else {}
                            open_comments.append(
                                {
                                    "figure_id": fig_id,
                                    "comment_id": cm.get("comment_id"),
                                    "number": cm.get("number"),
                                    "body": body,
                                    "entities": list(anchor.get("entities") or [])[:8],
                                    "bundle_hint": str(resolved.with_name(f"{fig_id}.gloss")),
                                }
                            )
                except Exception:
                    pass

    return {
        "selections": selections,
        "inbox": inbox_items,
        "open_comments": open_comments,
    }


def run_user_prompt_hook(
    project_dir: str | Path = ".",
    *,
    max_tokens: int = 320,
    selection_max_age_sec: int = 1800,
) -> dict[str, Any]:
    """Emit `<gloss_canvas_context>` ONLY when live Canvas selections, inbox items, or open comments await the Agent."""
    root = Path(project_dir).resolve()
    if not root.exists():
        return {"ok": True, "gate_status": "PASS", "found": False, "digest": ""}

    roots = [root] if (root.is_dir() and (root / "asset-map.json").is_file()) else _discover_gloss_roots(root)
    if not roots:
        return {"ok": True, "gate_status": "PASS", "found": False, "digest": ""}

    sig = _collect_live_canvas_signals(roots, selection_max_age_sec=selection_max_age_sec)
    if not sig["selections"] and not sig["inbox"] and not sig["open_comments"]:
        return {"ok": True, "gate_status": "PASS", "found": False, "digest": ""}

    lines: list[str] = ["<gloss_canvas_context>"]
    for sel in sig["selections"][:3]:
        ent_str = ", ".join(sel["entities"][:10]) or "(mark/region)"
        age_part = f", {sel['age_sec']}s ago" if sel["age_sec"] is not None else ""
        brush_part = f", brushed={sel['brushed_count']}" if sel["brushed_count"] > 1 else ""
        lines.append(
            f"active_selection [{sel['figure_id']}]: entities=[{ent_str}]{brush_part}{age_part} (bundle={sel['bundle_hint']})"
        )
    for req in sig["inbox"][:4]:
        ent_part = f" entities=[{', '.join(req['entities'][:8])}]" if req["entities"] else ""
        lines.append(
            f"pending_inbox [{req['figure_id']} {req['request_id']}]: {req['prompt']}{ent_part}"
        )
    for cm in sig["open_comments"][:4]:
        ent_part = f" entities=[{', '.join(cm['entities'][:6])}]" if cm["entities"] else ""
        lines.append(
            f"open_comment [{cm['figure_id']} #{cm['number']} {cm['comment_id']}]: {cm['body']}{ent_part}"
        )
    lines.append(
        "hint: The user is pointing at these figure items in Gloss Canvas. Resolve them directly via gloss_query / gloss_focus_probe / gloss_comments / gloss_drive_workbench(action='read_inbox'|'resolve_inbox') without asking for screenshots."
    )
    lines.append("</gloss_canvas_context>")
    text = "\n".join(lines)
    max_chars = max(320, int(max_tokens) * 4)
    if len(text) > max_chars:
        text = text[: max_chars - 25].rstrip() + "\n</gloss_canvas_context>"

    return {
        "ok": True,
        "gate_status": "PASS",
        "found": True,
        "counts": {
            "selections": len(sig["selections"]),
            "inbox": len(sig["inbox"]),
            "open_comments": len(sig["open_comments"]),
        },
        "digest": text,
    }


def _discover_gloss_roots(project_dir: Path) -> list[Path]:
    """Find directories containing `.gloss` bundles (root itself or immediate subdirectories)."""
    if not project_dir.is_dir():
        return []
    if (project_dir / "asset-map.json").is_file():
        return [project_dir]
    if any(project_dir.glob("*.gloss")) or any(project_dir.glob("*.gloss.zip")):
        return [project_dir]
    roots: list[Path] = []
    for child in sorted(project_dir.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if any(child.glob("*.gloss")) or any(child.glob("*.gloss.zip")):
            roots.append(child)
    return roots[:4]


def run_session_start_hook(
    project_dir: str | Path = ".",
    *,
    max_tokens: int = 380,
) -> dict[str, Any]:
    """Emit a compact `<gloss_space_context>` situational digest when `.gloss` crystals exist; silent otherwise."""
    root = Path(project_dir).resolve()
    if not root.exists():
        return {"ok": True, "gate_status": "PASS", "found": False, "digest": ""}

    # Single bundle target
    if root.is_file() or (root.is_dir() and (root / "asset-map.json").is_file()):
        from .comments import list_comments

        sp = inspect_space(root)
        c = sp["crystal"]
        art_ids = [a["artifact_id"] for a in sp.get("artifacts") or []]
        open_c_res = list_comments(root, status="open")
        open_c_items = open_c_res.get("comments") or []
        lines = [
            f"<gloss_space_context scope=\"figure\" figure=\"{sp['figure_id']}\">",
            f"crystal: capture_id={c['capture_id']} engine={c['engine']} layers={c['n_layers']} alerts={len(c['alerts'])}",
            f"views: {', '.join(sp['views']) or 'none'}",
            f"work: evidence={sp['work']['n_evidence']} hypotheses={sp['work']['n_hypotheses']} open_comments={sp['work'].get('open_comments', 0)}",
            f"artifacts({len(art_ids)}): {', '.join(art_ids[:10]) or 'none'}",
        ]
        for cm in open_c_items[:4]:
            first_msg = (cm.get("messages") or [{}])[0].get("body", "")[:72]
            lines.append(f"  open_comment #{cm.get('number')} ({cm.get('comment_id')}): {first_msg}")
        lines.append("hint: Use gloss_comments / gloss_inspect / gloss_query / gloss_artifact (or glt comment / glt space) instead of dumping raw SVG/CSV.")
        lines.append("</gloss_space_context>")
        return {"ok": True, "gate_status": "PASS", "found": True, "digest": "\n".join(lines)}

    roots = _discover_gloss_roots(root)
    if not roots:
        return {"ok": True, "gate_status": "PASS", "found": False, "digest": ""}

    blocks: list[str] = [f'<gloss_space_context root="{root.name}" spaces="{len(roots)}">']
    for sp_dir in roots:
        sp = inspect_space(sp_dir)
        proj_arts = [a["artifact_id"] for a in sp.get("project_artifacts") or []]
        fig_arts = sum(int(f.get("n_artifacts") or 0) for f in sp.get("figures") or [])
        rel = "." if sp_dir == root else sp_dir.relative_to(root).as_posix()
        blocks.append(
            f"space[{rel}]: figures={sp['n_figures']} alerts={sp['total_alerts']} "
            f"open_comments={sp.get('total_open_comments', 0)} artifacts={fig_arts + len(proj_arts)}"
        )
        for f in (sp.get("figures") or [])[:6]:
            oc = f.get("open_comments", 0)
            oc_part = f", open_comments={oc}" if oc else ""
            blocks.append(
                f"  - {f['figure_id']} ({f['engine']}, alerts={f['n_alerts']}, views={len(f['views'])}, artifacts={f['n_artifacts']}{oc_part})"
            )
        if sp.get("total_open_comments", 0) > 0:
            from .comments import list_comments

            oc_res = list_comments(sp_dir, status="open")
            for cm in (oc_res.get("comments") or [])[:4]:
                first_msg = (cm.get("messages") or [{}])[0].get("body", "")[:68]
                blocks.append(f"  open_comment [{cm.get('figure_id')} #{cm.get('number')}]: {first_msg}")
        if proj_arts:
            blocks.append(f"  project_artifacts: {', '.join(proj_arts[:8])}")
        # Include compact semantic graph digest for primary space if budget permits
        if len(roots) == 1:
            try:
                dig = build_graph_digest(sp_dir, max_tokens=max(120, max_tokens - 140))
                if dig.get("digest"):
                    blocks.append(dig["digest"])
            except Exception:
                pass

    blocks.append("hint: Start with `gloss_comments` / `gloss_inspect` / `gloss_query` / `gloss_artifact` (or `glt comment list` / `glt space`).")
    blocks.append("</gloss_space_context>")
    text = "\n".join(blocks)
    # Soft character cap (~4 chars/token)
    max_chars = max(400, int(max_tokens) * 4)
    if len(text) > max_chars:
        text = text[: max_chars - 24].rstrip() + "\n</gloss_space_context>"

    return {
        "ok": True,
        "gate_status": "PASS",
        "found": True,
        "spaces": [str(r) for r in roots],
        "digest": text,
    }


def run_doctor(project_dir: str | Path | None = None) -> dict[str, Any]:
    """Run self-diagnostics across Python runtime, engine, MCP server, canvas container, skills, and workspace crystals."""
    from . import __version__
    from ._core_bridge import backend_info

    checks: dict[str, Any] = {}
    warnings: list[str] = []

    py_ok = sys.version_info >= (3, 11)
    checks["python"] = {
        "ok": py_ok,
        "version": sys.version.split()[0],
        "executable": sys.executable,
    }
    checks["core_kernel"] = backend_info()
    if not py_ok:
        warnings.append("Python >= 3.11 is required.")

    checks["gloss_tools"] = {"ok": True, "version": __version__, "repo_root": str(find_repo_root() or "")}

    mcp_spec = importlib.util.find_spec("gloss_mcp")
    mcp_ok = mcp_spec is not None
    if not mcp_ok:
        repo = find_repo_root()
        if repo and (repo / "packages" / "mcp" / "src" / "gloss_mcp" / "server.py").is_file():
            mcp_ok = True
            checks["gloss_mcp"] = {
                "ok": True,
                "mode": "repo_source",
                "path": str(repo / "packages" / "mcp" / "src" / "gloss_mcp" / "server.py"),
            }
        else:
            checks["gloss_mcp"] = {"ok": False, "hint": "Install `packages/mcp` or set PYTHONPATH=packages/mcp/src."}
            warnings.append("gloss_mcp package is not importable in current environment.")
    else:
        checks["gloss_mcp"] = {"ok": True, "mode": "installed", "origin": str(mcp_spec.origin or "")}

    try:
        tmpl = load_canvas_template()
        checks["canvas_container"] = {"ok": True, "bytes": len(tmpl.encode("utf-8"))}
    except Exception as exc:
        checks["canvas_container"] = {"ok": False, "error": str(exc)}
        warnings.append(f"Canvas template unavailable: {exc}")

    sk = list_skills()
    checks["skills"] = {
        "ok": sk["ok"],
        "count": sk.get("count", 0),
        "names": [s["name"] for s in sk.get("skills", [])],
        "skills_dir": sk.get("skills_dir"),
    }
    if not sk["ok"]:
        warnings.append("Bundled skills directory not found.")

    checks["optional_capabilities"] = {
        "pyarrow_parquet": importlib.util.find_spec("pyarrow") is not None,
        "playwright_visual_gate": importlib.util.find_spec("playwright") is not None,
        "glt_on_path": shutil.which("glt") is not None,
        "gloss_mcp_on_path": shutil.which("gloss-mcp") is not None,
    }
    r_env = check_r_gloss_environment()
    checks["r_gloss"] = r_env

    if project_dir:
        pdir = Path(project_dir).resolve()
        roots = _discover_gloss_roots(pdir) if pdir.is_dir() else ([pdir] if pdir.exists() else [])
        checks["workspace"] = {
            "path": str(pdir),
            "gloss_spaces_found": [str(r) for r in roots],
            "count": len(roots),
        }

    recommendations: list[str] = []
    if not r_env.get("ok"):
        recommendations.append(
            str(r_env.get("hint") or f"Install upstream R package `gloss` via: {r_env.get('install_command', '')}")
        )

    ok = all(checks[k]["ok"] for k in ("python", "gloss_tools", "gloss_mcp", "canvas_container", "skills"))
    return {
        "ok": ok,
        "gate_status": "PASS" if (ok and not warnings) else ("WARN" if ok else "FAIL"),
        "warnings": warnings,
        "recommendations": recommendations,
        "checks": checks,
    }
