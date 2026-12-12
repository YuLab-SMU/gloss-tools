# `gloss-tools` — Agent Automated Setup & Onboarding Guide

> **Intended reader**: AI Agents (Claude Code, Codex, Cursor, Antigravity, Gemini CLI, OpenCode, or any shell/MCP-capable coding & research agent).  
> **Goal**: Make `gloss` work **naturally and invisibly** whenever the user asks you to plot, refine, investigate, or audit scientific figures in R — installing `glt` CLI, `gloss-mcp`, R `gloss` (when R is available), portable `SKILL.md` packs, standing default-plotting rules, and live Canvas pointer hooks, then verifying with `glt doctor`.

---

## 0. Core Rules for the Agent

1. **Zero external Python dependencies**: `gloss-tools` and `gloss-mcp` run on pure Python `>= 3.11` standard library.
2. **Never overwrite user config destructively**: Use `glt mcp config --write <path>` (merges safely) and `glt rules --write <path>` (idempotent append).
3. **Never mutate read-only `.gloss/` source objects**: All Agent-authored artifacts, views, selections, and comments live outside `<fig>.gloss/` (in `.gloss.work/`, `.gloss.view/`, or `.gloss-space/`).
4. **Confirm scope if ambiguous**: Default to **project-local** installation unless the user asks for global (`--scope user`).
5. **Keep jargon invisible to the user**: Once installed, the user should just speak plain scientific requests (*"draw a volcano plot"*, *"check the outliers I selected"*, *"style for Nature double-column"*, *"verify my figure caption"*). Never force them to type `.gloss` commands or learn internal terms.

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

If the environment restricts global `pip install`, run directly from source by setting:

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

## Step 2b: Check & Install Upstream R `gloss` Compiler (So Agent R Plotting Works Automatically)

Check whether `Rscript` and the upstream R `gloss` package are installed:

```bash
Rscript -e 'cat("gloss_ok=", requireNamespace("gloss", quietly = TRUE), "\n")'
```

- If `Rscript` is present and `gloss_ok= FALSE`, install the upstream R compiler package so `gloss_capture` / `glt capture` works out of the box whenever the user asks you to plot in R:

```bash
Rscript -e 'if (!requireNamespace("remotes", quietly = TRUE)) install.packages("remotes", repos = "https://cloud.r-project.org"); remotes::install_github("YuLab-SMU/gloss")'
```

- If R is not installed on the machine yet, skip this step and inform the user that reading/auditing/viewing existing `.gloss` figures still works in pure Python.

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

Install the bundled skills (`gloss`, `gloss-workbench-copilot`, `gloss-investigate`, `gloss-view-design`, `gloss-audit-report`, `gloss-perturbation-discovery`, plus domain loop packs) into the matching skills directory:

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

> **MCP-only hosts**: Even without installing local skill files, `gloss-mcp` exposes every skill directly as an MCP Resource at `gloss://skill/<name>` (e.g. `gloss://skill/gloss`).

---

## Step 5: Wire Default R-Plotting Rule & Live Canvas Pointer Hooks

So the user **never has to remind you to use `gloss`** (even in a brand-new folder with zero `.gloss/` files) and can simply **click/brush points in the browser and ask about them in chat**:

1. **Install the Standing Default Plotting Rule** (idempotent — safe to run on an existing `CLAUDE.md` / `AGENTS.md` / Cursor rule):

```bash
# Claude Code
glt rules --client claude-code --write CLAUDE.md

# Cursor (alwaysApply rule)
glt rules --client cursor --write .cursor/rules/gloss-figures.mdc

# Generic / Antigravity / Codex
glt rules --client generic --write AGENTS.md
```

2. **Configure `SessionStart` + `UserPromptSubmit` Hooks** (Claude Code & hook-capable hosts):
   - `SessionStart`: stays completely silent in non-gloss directories; injects compact figure context when `.gloss` objects exist.
   - `UserPromptSubmit`: stays completely silent unless the user just selected/brushed points, queued a question, or left an open pin comment in the live Canvas — in which case it injects the exact entity IDs & comment text into the next turn so the user can simply say *"check the points I just selected"* without screenshots!

```bash
glt hook config --client claude-code --raw
```

---

## Step 6: Run Self-Diagnostics & Report Ready (In Plain Language!)

Run `glt doctor` (passing the user's current workspace path):

```bash
glt doctor .
```

Confirm `"ok": true` across `python`, `gloss_tools`, `gloss_mcp`, `canvas_container`, and `skills`, and check `checks.r_gloss.ok` so you know whether live R figure capture (`gloss_capture`) is ready.

Report back to the user concisely in **plain research language** (avoid internal engineering jargon):
1. Confirm everything is installed and ready (mention whether R live plotting capture is ready or if R `gloss` still needs installation).
2. Remind them to reload MCP if their host requires it.
3. Tell them how to start using it **immediately with zero special syntax**:
   - *"以后您不需要提 gloss，直接像平时一样让我读数据画图（例如‘用 counts.csv 画一张火山图’），我会自动在后台打开可点击查数的交互图，并自动帮您检查有没有被静默丢掉的样本。您在图上框选任意离群点或插钉留言后，直接回对话框说‘帮我查一下刚选的点’就行。"*
4. If `.gloss` bundles already exist in the workspace, run `glt --format compact space .` and summarize the discovered figures!

---

## Quick Agent Operating Reference (After Setup)

Never dump raw `scene.svg` or full CSV tables into context. Use the closed Agent-native loop:

```bash
# 1. Capture ANY R plotting script or snippet into an audited .gloss bundle (default instead of bare ggsave!)
glt capture --out figures/fig1_volcano.gloss --script scripts/fig1_volcano.R
# Or inline R code + standalone HTML export:
glt capture --out figures/fig1.gloss --code 'library(ggplot2); ggplot(mtcars, aes(wt, mpg)) + geom_point()' --export-html

# 2. Launch live interactive Canvas (SSE hot-sync + automatic selection/comment handoff back to Agent)
glt open figures/

# 3. Read what the user just pointed at or commented on in the Canvas
glt hook user-prompt figures/ --raw
glt comment list figures/ --status open

# 4. Perceive & query bounded slices without blowing up context
glt --format compact space figures/
glt query figures/fig1_volcano.gloss --kind table --table raw --limit 25

# 5. Compile zero-distortion publication views (Fidelity Gate verified) & diff revised figures against manuscript
glt view compile figures/fig1_volcano.gloss --profile nature-double
glt diff figures/fig1_v1.gloss figures/fig1_v2.gloss --manuscript manuscript.md

# 6. Export a self-contained offline .gloss.html when sharing with PI / collaborators / reviewers
glt export-living figures/fig1_volcano.gloss --project-dir figures/ --share-mode review
```
