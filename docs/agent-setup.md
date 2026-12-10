# `gloss-tools` — Agent Automated Setup & Onboarding Guide

> **Intended reader**: AI Agents (Claude Code, Codex, Cursor, Antigravity, Gemini CLI, OpenCode, or any shell/MCP-capable coding & research agent).  
> **Goal**: Install `gloss-tools` (`glt` CLI + `gloss-mcp` server), wire MCP and portable `SKILL.md` packs into the user's current Agent workbench, and verify everything cleanly with `glt doctor`.

---

## 0. Core Rules for the Agent

1. **Zero external Python dependencies**: `gloss-tools` and `gloss-mcp` run on pure Python `>= 3.11` standard library (no R runtime required).
2. **Never overwrite user config destructively**: Use `glt mcp config --write <path>` which safely merges `gloss-mcp` into existing `mcpServers` without removing other servers.
3. **Never mutate read-only `.gloss/` source objects**: All Agent-authored artifacts, widgets, views, and epistemic records live outside `<fig>.gloss/` (in `.gloss.work/artifacts/`, `.gloss.view/`, or `.gloss-space/artifacts/`).
4. **Confirm scope if ambiguous**: Default to **project-local** installation unless the user asks for global (`--scope user`).

---

## Step 1: Check Python & Locate / Clone Repository

Run a quick preflight check:

```bash
python3 --version   # Must be >= 3.11
```

- If you are **already inside** a local `gloss-tools` checkout (contains `pyproject.toml` and `packages/engine`), stay in this directory.
- Otherwise, clone the repository into a clean local directory (e.g. `~/gloss-tools` or a path preferred by the user):

```bash
git clone https://github.com/YuLab-SMU/gloss-tools.git
cd gloss-tools
```

---

## Step 2: Install `glt` CLI & `gloss-mcp` Server

Install both the engine CLI (`glt` / `gloss-tools`) and MCP server (`gloss-mcp`) in one command from the repository root:

```bash
pip install -e .
# Or with uv:
# uv pip install -e .
```

If the environment restricts global `pip install`, you can run directly from source without installation by prefixing commands with:

```bash
export PYTHONPATH="$PWD/packages/engine/src:$PWD/packages/mcp/src"
# Invoke CLI: python3 -m gloss_tools ...
# Invoke MCP: python3 -m gloss_mcp
```

Verify the CLI is responsive:

```bash
glt --version
```

---

## Step 3: Configure MCP Server (`gloss-mcp`) for the Active Host

Detect which Agent host you are running inside and generate/merge the exact MCP configuration:

| Host Workbench | Recommended Command |
| :--- | :--- |
| **Claude Code** (project `.mcp.json`) | `glt mcp config --client claude-code --write .mcp.json` |
| **Cursor** (project `.cursor/mcp.json`) | `glt mcp config --client cursor --write .cursor/mcp.json` |
| **Antigravity** (show config to add) | `glt mcp config --client antigravity --raw` |
| **Codex CLI** (`~/.codex/config.toml`) | `glt mcp config --client codex --write ~/.codex/config.toml` |
| **Generic MCP Host (stdio)** | `glt mcp config --client generic --raw` |
| **Streamable HTTP Transport** | `glt mcp serve --transport http --host 127.0.0.1 --port 8766` |

> **Tip**: If the user prefers not to touch user-global files automatically, print the output of `--raw` and ask for confirmation before passing `--write` to a path outside the workspace.

---

## Step 4: Install Portable `SKILL.md` Packs

Install the 6 bundled skills (`gloss`, `gloss-workbench-copilot`, `gloss-investigate`, `gloss-view-design`, `gloss-audit-report`, `gloss-perturbation-discovery`) into the matching skills directory:

```bash
# Universal / Antigravity standard (.agents/skills)
glt skills install --target agents --scope project

# Claude Code (.claude/skills)
glt skills install --target claude-code --scope project

# Cursor (.cursor/skills)
glt skills install --target cursor --scope project

# Codex (~/.codex/skills or project .codex/skills)
glt skills install --target codex --scope project
```

*(Pass `--scope user` if the user wants skills available across all projects, or `--mode symlink` to stay live-linked to the source checkout.)*

> **MCP-only hosts**: Even without installing local skill files, `gloss-mcp` exposes every skill directly as an MCP Resource at `gloss://skill/<name>` (e.g. `gloss://skill/gloss`, `gloss://skill/gloss-workbench-copilot`).

---

## Step 5 (Optional): Configure `SessionStart` Context Hook

If the host supports `SessionStart` hooks (e.g. Claude Code), you can emit a zero-noise situational hook that stays completely silent in non-gloss directories and injects a compact `<gloss_space_context>` digest whenever `.gloss` figure objects exist:

```bash
glt hook config --client claude-code --raw
```

---

## Step 6: Run Self-Diagnostics & Report Ready

Run `glt doctor` (optionally passing the user's current workspace path):

```bash
glt doctor .
```

Confirm `"ok": true` and `"gate_status": "PASS"` across `python`, `gloss_tools`, `gloss_mcp`, `canvas_container`, and `skills`.

Report back to the user with:
1. Installation path & `glt --version`
2. Configured MCP client entry (remind them to reload/restart the MCP client if required by the host)
3. Installed skills location & count
4. If `.gloss` bundles already exist in the workspace, run `glt --format compact space .` and summarize the discovered figure objects!

---

## Quick Agent Operating Reference (After Setup)

Never dump raw `scene.svg` or full CSV tables into context. Use the progressive Gloss Object Space loop:

```bash
# 1. Perceive a figure or project Gloss Object Space
glt --format compact space <bundle_or_dir>
glt --format compact inspect <fig.gloss>

# 2. Bounded read-only query over tables / embedded scripts / semantic scene
glt query <fig.gloss> --kind table --table raw --limit 25
glt query <fig.gloss> --kind source
glt query <fig.gloss> --kind scene --section scales

# 3. Run 4-Gate integrity, data funnel, silent NA/OOB drop & claim audit
glt audit <fig.gloss> --fail-on-warn

# 4. Author & persist bespoke interactive widgets / lenses / layouts (zero rigid templates!)
#    HTML widgets automatically receive `window.gloss` (and `window.glossUI`) SDK inside the Main Container.
glt artifact put <fig.gloss> --id my-custom-lens --kind widget --slot dock \
  --title "Custom Cohort Lens" --file ./lens.html
glt artifact list <fig.gloss>

# 5. Compile zero-distortion publication views (Fidelity Gate verified)
glt view compile <fig.gloss> --profile nature-double

# 6. Launch live interactive Main Container (SSE hot-sync) or export offline Living Research Unit
glt open <bundle_or_dir>
glt export-living <fig.gloss> --project-dir <dir>
```
