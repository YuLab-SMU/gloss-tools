---
name: gloss-workbench-copilot
description: Author, iterate, persist, and hot-mount bespoke interactive artifacts (widgets, lenses, layouts, scripts, notes) in a Gloss Object Space, and co-pilot live Gloss container sessions without forcing diverse visualizations into rigid templates.
---

# Gloss Agentic Container Co-Pilot & Artifact Authoring Protocol (`gloss-workbench-copilot`)

Scientific visualizations vary enormously across domains (scRNA-seq UMAPs, spatial histology, phylogenetic trees, survival curves, perturbation networks, heatmaps, composite plates). **Do not squeeze diverse figures into fixed templates.** Instead:

- **Main Container = Universal Core Primitives**: spatial stage, element addressing & selection, spatial comments (`#1`, `#2` pins & region threads), contract-guarded editing (`Data-Rail`), theme CSS tokens, and the `window.gloss` (`window.glossUI`) runtime SDK.
- **Agent = Author & Maintainer of Bespoke Artifacts**: inspect the source object's real grammar, address open spatial comments, synthesize focused task-specific widgets/lenses/layouts/scripts, **persist them inside the Gloss Object Space**, and iteratively refine them across turns.

## Core Operating Loop

### 1. Inspect Space, Existing Artifacts & Spatial Comments
- Survey the object space first:
  - MCP: `gloss_artifact(action="space", target_path=<bundle_or_project>)`
  - CLI: `glt space <bundle_or_project>`
- Inspect grammar, tables, and scene contracts without dumping raw files:
  - MCP: `gloss_inspect(bundle_path=...)` + `gloss_query(bundle_path=..., kind="table")` + `gloss_query(bundle_path=..., kind="scene", section="summary")`
  - CLI: `glt inspect <bundle>` + `glt query <bundle> --kind table`
- Check if a relevant artifact already exists (`gloss_artifact(action="list")` / `gloss_artifact(action="get", artifact_id=...)`). **Prefer iterating an existing artifact (incrementing its revision) over duplicating.**
- Read open user spatial comments left on the canvas via `gloss_comments(action="list", target_path=<project_or_bundle>, status="open")` (`glt comment list <project_or_bundle> --status open`). After investigating or authoring an artifact/view, reply directly in the thread and link your outputs via `gloss_comments(action="reply", comment_id=..., body=..., linked_artifacts=[...], linked_views=[...], resolve=True)`.

### 2. Author & Persist Bespoke Artifacts (`gloss_artifact` / `glt artifact`)
Save any process output as a first-class persisted artifact bound to the crystal's `capture_id` and `manifest_sha256` (never mutating `.gloss/`):
- **Open `kind` examples**: `widget` (interactive HTML/SVG/JS panel), `lens` (custom analytical overlay/comparator), `layout` (JSON multi-figure arrangement), `script` (reverification/analysis script), `view` (derived SVG), `note` (structured Markdown findings), `data` (derived JSON/CSV summary).
- **Container `slot` hints**: `dock`, `stage`, `overlay`, `drawer`, or `headless`.
- **Dual-path persistence**:
  - MCP:
    ```json
    {
      "action": "put",
      "target_path": "path/to/fig.gloss",
      "artifact_id": "cohort-responder-lens",
      "kind": "widget",
      "slot": "dock",
      "title": "Responder Stratification Lens",
      "summary": "Interactive covariate breakdown synced with canvas hover/select.",
      "anchors": {"entity_ids": ["P047", "P048"]},
      "tags": ["interactive", "covariates"],
      "content": "<div id='root'></div><script>glossUI.onUpdate(function(st){ /* ... */ });</script>"
    }
    ```
  - CLI:
    ```bash
    glt artifact put path/to/fig.gloss --id cohort-responder-lens --kind widget --slot dock \
      --title "Responder Stratification Lens" --file ./lens.html
    ```
- **Project-level artifacts**: Pass a project directory as `target_path` to persist cross-figure artifacts (e.g., composite narrative layouts or project dashboards) into `<project>/.gloss-space/artifacts/`.

### 3. Designing Clean Container-Native Interactive Widgets
When authoring HTML/JS interactive widgets (for `gloss_artifact` and/or live mounting via `gloss_mount_ui` with `type="reactive_html"`):
- **Never obstruct the pure figure sheet** with glued HTML boxes unless explicitly building an opt-in overlay.
- **Inherit Container Design Tokens** so generated widgets visually belong to the container:
  `var(--bg)`, `var(--subtle)`, `var(--border)`, `var(--text)`, `var(--muted)`, `var(--accent)`, `var(--red)`, `var(--green)`, `var(--amber)`.
- **Bind Two-Way Reactivity via `window.gloss` (or `window.glossUI`)**:
  - `window.gloss.onStateChange(function (state) { ... })` / `glossUI.onUpdate(fn)`: reacts in `<16ms` to `state.hoveredEntity`, `state.selectedEntities`, `state.tables`, `state.dossiers`, `state.figureId`, `state.comments`.
  - `window.gloss.selectEntities(["E1", "E2"])` / `window.gloss.hoverEntity("E1")` / `window.gloss.focusFigure("fig_id", { pin: true })` / `window.gloss.setView("view_id")`: drives live cross-figure highlighting and side-by-side layout on the main graphic stage.
- **Keep Widgets Lean & Self-Contained**: zero external CDN dependencies so artifacts work offline inside exported `.gloss.html` files!

### 4. Live Mount, Choreograph & Package
- Persist your reactive widget directly into `artifacts/` with `gloss_artifact(action="put", kind="widget", slot="dock", ...)` (or `glt artifact put`); the live `glt open` container auto-detects and renders it over SSE in `<400ms`.
- Reply to and resolve the user's spatial comments with `gloss_comments(action="reply", ..., linked_artifacts=[...], resolve=True)`.
- Export a portable self-contained `.gloss.html` (which automatically embeds the immutable source figure, views, epistemic work, spatial comments, **and all persisted artifacts**) via `gloss_open_canvas` or `glt export-living <bundle> --project-dir <dir>`.
