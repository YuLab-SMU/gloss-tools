---
name: gloss-workbench-copilot
description: Primary Agent protocol for operating Gloss Workbench, dynamically generating figure-specific AI-UI companion views and controls (`gloss_mount_ui`), accreting multi-source context onto .gloss figure crystals, and driving the live visual stage.
---

# Gloss Workbench Co-Pilot, Generative AI-UI & Crystal Accretion Protocol (`gloss-workbench-copilot`)

In `gloss-tools`, **the Agent is both the primary context gatherer AND the generative AI-UI author**.
Every `.gloss/` bundle is an **immutable Crystal Seed (`Lv.0`)**, and **Gloss Studio** follows a strict architectural separation inspired by mature graphic & visual analytics editors:

1. **Macro Studio Skeleton is Fixed; Micro Controls & Companion Views are AI-Generated (`AI-UI`)**:
   - **Never paste HTML info cards onto the center graphic artboard.** Keep the center stage a pure, unobstructed graphic sheet.
   - Figures vary wildly (`ggplot` scatter/errorbar, survival curves, `ComplexHeatmap` matrices + dendrograms, multi-panel patchworks). Beyond automatic IR-driven controls, call **`gloss_mount_ui`** (`glt work mount-ui`) to dynamically generate and hot-mount **independent, element-reactive Companion View Components** and **domain-specific controls** tailored to the current figure!

## Core Operating Loop

### 1. Inspect Grammar & Check Human Inbox (`gloss_inspect` + `gloss_drive_workbench`)
- Inspect the crystal's layers, scales, entities, trees, and silent drops via `gloss_inspect`.
- Check `<figure>.gloss.work/agent_inbox.json` via `gloss_drive_workbench(action="read_inbox", bundle_path=...)` (`glt work inbox <bundle>`) for any visual brush selections or custom AI-UI requests from the user.

### 2. Accrete Multi-Source Context (`gloss_accrete_context`)
Harvest provenance-tagged context from scripts, metadata tables, lab/ops memos, CRM profiles, sibling figures, or literature and attach it to `.gloss.work/accretions.json`:
- `kind="entity_dossier"` (`stage=2`, `entity_id="..."`, `attributes={...}`, `source_uri="..."`): Rich entity profiles rendered inside reactive Dossier Views whenever the user hovers, clicks, or brushes those graphic marks.
- `kind="canvas_facet"` (`stage=1..5`, `epistemic_tag="funnel" | "context" | "refutes" | "supports" | "view"`, `anchors={"entity_ids": [...]}`): Structured epistemic context cards rendered inside the Companion Facet Stream View — bidirectionally spotlighting their anchored graphic elements on hover/click without cluttering the figure sheet.

### 3. Synthesize & Mount Figure-Tailored Reactive AI-UI (`gloss_mount_ui` / `glt work mount-ui`)
Call `gloss_mount_ui` to mount bespoke Companion Views (`slot="bottom"` or `"right"`) and Controls into `<figure>.gloss.work/ai_ui.json`. Every component automatically subscribes to canvas graphic events (`hover`, `select`, `brush`, `clusterCut`):

- **Structured High-Speed Companion Views**:
  - `dossier_deck`: Element-reactive entity profile cards synced two-ways with canvas marks.
  - `facet_stream`: Element-reactive accreted knowledge stream (`Lv.1..Lv.5`).
  - `parallel_metrics`: Multi-metric Z-score / percentile profile bars comparing hovered/brushed marks against cohort peers across in-bundle & sibling-figure variables.
  - `cluster_explorer`: Interactive dendrogram cut-height slicer & clade cards for figures with `ir.trees`.
  - `matrix_lens`: Schema-adaptive 1D/2D data lens with two-way row/cell <-> SVG mark highlighting.
- **Open-Ended Sandboxed Generative Widgets (`type="reactive_html"`)**:
  Author custom HTML + CSS + SVG/Canvas JS tailored to any scientific or business chart! Inside `js`, use the injected `window.glossUI` reactive bridge:
  - `glossUI.onUpdate(function (state) { ... })`: Fires `<16ms` whenever `state.hoveredEntity`, `state.selectedEntities`, `state.hoveredFeature`, `state.tables`, `state.trajectories`, or `state.theme` changes!
  - `glossUI.selectEntities(["S47", "S48"])`: Spotlights entities across the pure graphic artboard and linked split views.
  - `glossUI.hoverEntity("S48")` / `glossUI.spotlightFeature("Wait_Mins")`: Triggers transient cross-highlighting on the SVG figure.
- **Figure-Tailored Dynamic Controls (`controls`)**:
  - `quick_spotlight_buttons`: Domain cohort pills (`items: [{"label": "...", "entities": [...]}]`).
  - `metric_threshold_slider`: Live numeric filter/spotlight slider (`table_id`, `column` or `feature_row`, `min`, `max`, `step`, `direction`).
  - `entity_filter_chips`: Categorical group/batch filter chips (`column`: e.g. `"supply_hub"` or `"campaign"`).
  - `cluster_cut_slider`: Dendrogram cut-height controller (`axis`: `"col"` or `"row"`).

```json
{
  "bundle_path": "showcase/output/fig2_store_promo.gloss",
  "controls": [
    {
      "control_id": "CTRL-HUB-FILTER",
      "type": "entity_filter_chips",
      "label": "按冷链配送仓透视 (验证甩锅假说)",
      "column": "supply_hub"
    }
  ],
  "views": [
    {
      "view_id": "VIEW-QUEUE-SCATTER",
      "type": "reactive_html",
      "slot": "bottom",
      "title": "AI-UI · 补贴投入 vs 早高峰等单双维归因图",
      "html": "<div id='root'></div>",
      "js": "glossUI.onUpdate(function(st){ /* render interactive SVG linked to st.selectedEntities & st.hoveredEntity */ });"
    }
  ]
}
```

### 4. Choreograph the Live Screen (`gloss_drive_workbench`)
When `glt open` is running, SSE streams updates in `<400ms`. Use `gloss_drive_workbench(action="drive", command={...})` to spotlight entities, switch `active_bottom_view`, open `Linked Split`, and resolve completed `agent_inbox` items.
