---
name: gloss
description: Default scientific figure protocol for R plotting, interactive inspection, outlier investigation, publication styling, and manuscript verification. ALWAYS use this skill whenever the user asks to plot, visualize, refine, style, audit, or investigate scientific data/figures in R (ggplot2, patchwork, ComplexHeatmap, ggtree, base R) — EVEN in a fresh workspace with no `.gloss/` files yet and even when the user never mentions the word "gloss" — as well as when a workspace contains `.gloss/`, `.gloss.zip`, `.gloss.html`, or `.gloss-project.json`.
---

# Gloss Object Space Protocol (`gloss`)

Use `gloss` **invisibly and by default** whenever you create, update, inspect, style, investigate, or verify scientific figures with R. The user should only ever have to speak plain scientific language ("draw a volcano plot", "check these outliers", "format for Nature double-column", "verify my figure caption") — never require them to write R, run `glt`, or remember `.gloss` terminology.

For a research question about an existing figure, follow `gloss-workbench-copilot`. Use `gloss_artifact(action="context", target_path=..., question=..., focus=...)` to resolve exact rows and ledger records. Fill the returned plan with the smallest useful set of blocks and call `action="preview"`. Return one verified value as text. Refresh the context after ingestion. Cite only uniquely scoped records and keep new evidence separate from new data checks. For a live Canvas, use the mounted project directory and `action="publish"` on the current plan. Confirm the browser receipt with `action="live"`. Revise an answer using its `task_id`, `base_revision` and `base_snapshot`. Choose a new plan when the next question arrives. Save a layout only when requested.

For a reusable investigation, save the verified plan with `gloss_artifact(action="save_unit", target_path=project, unit_id=id, plan=plan)`. Resume via `gloss_research_unit` with the same project and ID. For a new question, refresh context and append a previewed plan with the current `unit_revision`. Use archive only for the owner. In review or public, use only the returned text, records and actions. See `gloss-workbench-copilot` for restricted readers and offline export.

## 0. Default R Figure Creation & Capture (Even When No `.gloss` Exists Yet)

Whenever the user asks you to generate or update a scientific figure in R (`ggplot2`, `patchwork`, `ComplexHeatmap`, `ggtree`, base R, etc.):

1. **Capture via Gloss instead of writing only a flat PNG/PDF**:
   - **MCP**: Call `gloss_capture(out_path="figures/<name>.gloss", script_path="..." | r_code="...", entities={...}, parent=..., export_html=False)`.
   - **CLI**: Run `glt capture --out figures/<name>.gloss --script path/to/plot.R` (or `--code "..."`).
   - **Direct R (inside a larger pipeline)**: Wrap the plot object with `cap <- gloss::gloss(p, sources = list(code = "plot.R"), entities = ...)` and `gloss::gl_asset_bundle(cap, path = "figures/<name>.gloss", overwrite = TRUE)`.
   - If the user also requested a static `.pdf`/`.png` for their manuscript folder, emit that alongside the `.gloss/` bundle — never instead of it.
   - If `gloss_capture` reports `ERR_R_GLOSS_NOT_INSTALLED`, run `Rscript -e 'remotes::install_github("YuLab-SMU/gloss")'` (with user approval if needed) and retry.
2. **Surface Automatic Silent-Drop Alerts in Plain Scientific Language**:
   - `gloss_capture` automatically runs a 4-Gate audit (`alerts_summary`).
   - If any rows were silently omitted (`NA`, `ylim`/`xlim` out-of-bounds, or pre-plot exclusions), report them immediately in plain research terms (e.g., *"9 of 32 samples fell outside the y-axis range and were silently omitted, including X, Y, Z — should I adjust the limits or cap them?"*).
   - **Never expose internal jargon** ("Gloss Object Space", "Epistemic Ledger", "Data-Rail", "Fidelity Gate") to the user unless they explicitly ask about internals.
3. **Deliver an Interactive View by Default**:
   - Launch or reuse the local single-instance Gloss Web App (`glt open <dir_or_bundle>` or `gloss_open_canvas`) so the user can inspect raw values, brush outlier groups, or drop spatial comments directly on the figure with fast streaming and zero disk clutter (`glt server status|stop` manages the background daemon).
   - Export a slim capability-shaken standalone `.gloss.html` (`gloss_export_living` / `glt export-living`) when the user wants to send a clickable figure to a PI, collaborator, or reviewer.

## Core Invariants

1. **Read-Only Source Object (`<figure>.gloss/`)**: Never mutate files inside `.gloss/`. Computational facts, tables, scales, `role_contracts`, and SHA-256 digests remain locked.
2. **Main Container Primitives, Not Rigid Templates**: Rely on the Gloss container for universal primitives (spatial stage, element addressing/selection, contract guards, runtime SDK), and **author, iterate, and persist bespoke pieces** (interactive widgets, lenses, layouts, notes, derived views) outside `.gloss/` via `gloss_artifact` (`glt artifact`).
3. **Dual-Carrier Parity (MCP + CLI)**: Every workflow works identically through `gloss-mcp` tools or the `glt` CLI (`--format compact` saves tokens in shell loops).

## Mandatory First Steps When Working With Existing Figures (Progressive Perception)

Never dump raw `scene.svg` or full `tables/*.csv` into context first. Follow the progressive ladder:

1. **Check Live User Pointers First (No Screenshots Needed!)**:
   - When the user says *"look at the points I selected"*, *"check these outliers"*, or *"fix what I commented on the figure"*, immediately check:
     - Live Canvas selection: `gloss_drive_workbench(action="read_selection", bundle_path=...)` or `glt hook user-prompt .`
     - Queued Canvas questions: `gloss_drive_workbench(action="read_inbox", bundle_path=...)`
     - Open spatial comments: `gloss_comments(action="list", target_path=<dir_or_bundle>, status="open")` / `glt comment list <dir_or_bundle> --status open`
   - After resolving a comment or inbox item, reply inside the thread (`gloss_comments(action="reply", ..., resolve=True)` / `gloss_drive_workbench(action="resolve_inbox", ...)`) so the user sees the grounded answer right on the figure.
2. **Perceive the Object Space**:
   - MCP: `gloss_artifact(action="space", target_path=<bundle_or_dir>)` + `gloss_inspect(bundle_path=...)`
   - CLI: `glt --format compact space <bundle_or_dir>` and `glt --format compact inspect <bundle>`
   - Multi-figure project: `gloss_graph_read(project_dir=...)` / `glt graph read <dir> --tree`
3. **Query Bounded Slices (Tables, Sources, Scene)**:
   - MCP: `gloss_query(bundle_path=..., kind="table|source|scene|files", ...)`
   - CLI: `glt query <bundle> --kind table --table raw --limit 25`
4. **Check Existing Persisted Artifacts**:
   - Inspect existing artifacts (`gloss_artifact(action="list")` / `glt artifact list`) so you **maintain and iterate** prior work instead of rewriting from scratch.
5. **Respect Gate Verdicts**:
   - When any tool returns `gate_status == "FAIL"`, read `retry_guidance` and adjust rather than bypassing constraints.

## Skill Router

1. **Bespoke Interactive Widgets, Lenses & Container Co-Piloting** -> [`../gloss-workbench-copilot/SKILL.md`](../gloss-workbench-copilot/SKILL.md)
   - Author, persist, iterate, and hot-mount figure-tailored interactive artifacts (`gloss_artifact` + `gloss_mount_ui` + `gloss_drive_workbench`).
2. **Open-World Anomaly / Outlier / Cross-Figure Investigation** -> [`../gloss-investigate/SKILL.md`](../gloss-investigate/SKILL.md)
   - Focus probes, bounded data queries, tri-source evidence, mandatory data reverification (`supports` / `refutes` / `unmeasured`), and human rulings.
3. **Zero-Distortion Publication Styling & View Replay** -> [`../gloss-view-design/SKILL.md`](../gloss-view-design/SKILL.md)
   - Semantic view compilation, synchronized palettes, collision solving, Fidelity Gate receipts, and cross-version `view replay`.
4. **Pre-Submission Claim Audit, Figure Diff & Living Unit Export** -> [`../gloss-audit-report/SKILL.md`](../gloss-audit-report/SKILL.md)
   - 4-Gate integrity/funnel/OOB/claim reconciliation, `gloss_diff` sentence-level manuscript revision checklists, and self-contained `.gloss.html` export.
5. **Virtual Perturbation & Multi-MCP Mechanism Discovery** -> [`../gloss-perturbation-discovery/SKILL.md`](../gloss-perturbation-discovery/SKILL.md)
   - Composing `gloss-mcp` with enrichment, GPU perturbation, and literature MCP servers.
