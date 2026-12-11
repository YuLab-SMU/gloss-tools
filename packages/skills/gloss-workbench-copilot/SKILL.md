---
name: gloss-workbench-copilot
description: Author, validate, persist, and mount Grammar-First Living Figure Specs (`gloss-living/v1`) and guarded bespoke interactive artifacts in a Gloss Object Space, with multi-surface delivery (`workbench`, `manuscript-plate`, `scrolly-story`).
---

# Gloss Agentic Living Grammar & Container Co-Pilot (`gloss-workbench-copilot`)

Scientific visualizations are heterogeneous, yet uncontrolled raw HTML widgets quickly degrade into cluttered BI dashboards or lose dark-mode/epistemic fidelity. Follow the **Grammar-First, Sandbox-Last** authoring discipline:

- **Main Container = 7 Contribution Points + 6 Auto-Activated Capability Packs + Scientific UI Kit**: `in_coord` overlays (`#gloss-grammar-overlay`, Data-Rail safe), `axis_marginal`, hover `hud` sparklines, `context_rail` canonical 4-tier cards (`truth -> contrast -> epistemic -> discourse`), `toolbarTool`, `panelStack`, and pluggable `surface` modes (`workbench`, `manuscript-plate`, `scrolly-story`).
- **Agent = Author of Validated `gloss-living/v1` Specs First**: inspect real capabilities (`glt grammar inspect` / `gloss_artifact(action="compose")`), compose a restrained 25–40 line `kind="living_spec"` JSON AST that passes all **6 anti-abuse grammar gates**, and reach for raw HTML `widget` (`CustomSandbox`) only when a specialized canvas algorithm genuinely falls outside standard scientific primitives.

## Core Operating Loop

### 1. Inspect Space, Capabilities & Spatial Comments
- Survey the object space and real capabilities (never hallucinate column names, tree topologies, or entity IDs!):
  - MCP: `gloss_artifact(action="space", target_path=<bundle_or_project>)` + `gloss_artifact(action="compose", target_path=<target>)`
  - CLI: `glt space <target>` + `glt grammar inspect <target>`
- Read open spatial comments via `gloss_comments(action="list", target_path=<target>, status="open")` (`glt comment list <target> --status open`).

### 2. Author & Gate-Validate a `gloss-living/v1` Spec (Preferred!)
Persist a declarative `kind="living_spec"` artifact (`slot="headless"`). Both `gloss_artifact(action="put")` and `glt artifact put` automatically enforce all **6 anti-abuse gates** before writing:
1. **Schema & Layout Algebra**: valid `gloss-living/v1`, patchwork layout `(figA | figB) / figC`;
2. **Real Data Bindings**: every `figure`, `table`, `field` exists in real `.gloss` business tables;
3. **Scale Validity**: `cutoff_gate` / `ThresholdRule` only binds to continuous numeric business columns (never categorical or `built_layer*` internal geom columns), with `scope: "display_subset"`;
4. **Capability Match**: `CladeHotspots` requires `has_trees`, `MatrixCrosshair` requires `has_matrix_2d`, `FunnelStepBar` requires `has_funnel_or_omitted`;
5. **Context-Preserving Projection**: only `dim_unmatched` / `highlight` / `annotate` (never delete or move locked data marks!);
6. **Epistemic Integrity & Budgets**: `EpistemicBalanceTree` must keep `include_refuted: true` (never hide falsified branches); every `@entity(...)`, `@evidence(...)`, `@hypothesis(...)`, `@figure(...)` in `surface.legend` / `steps` must resolve to real data; cognitive budgets enforced (`<= 2` `in_coord` layers, `<= 3` default `context_rail` cards, `<= 2` persistent controls).

Example MCP call:
```json
{
  "action": "put",
  "target_path": "path/to/project_dir",
  "artifact_id": "cohort-living-plate",
  "kind": "living_spec",
  "slot": "headless",
  "title": "Interactive Manuscript Plate & Discovery Story",
  "content": "{\"grammar\":\"gloss-living/v1\",\"title\":\"...\",\"surface\":{\"type\":\"manuscript-plate\",\"layout\":\"(fig1 | fig2) / fig3\",\"legend\":\"Key outlier @entity(P19) ... refuted batch @hypothesis(H_batch).\",\"steps\":[...]},\"selections\":{...},\"views\":[...]}"
}
```
CLI validation & persistence:
```bash
glt grammar validate <target> ./living_spec.json
glt artifact put <target> --id cohort-living-plate --kind living_spec --slot headless --file ./living_spec.json
```

### 3. Escape Hatch: Guarded Custom Sandboxed Widgets (`kind="widget"`)
Use raw `text/html` sandboxed widgets only for genuinely custom interactive algorithms outside the 10 standard primitives:
- Inherit container CSS tokens (`var(--bg)`, `var(--bg-subtle)`, `var(--border)`, `var(--text)`, `var(--accent)`, `var(--green)`, `var(--rose)`, `var(--amber)`) — never hardcode light-only hex colors!
- Use `window.gloss` (`onUpdate`, `selectEntities`, `hoverEntity`, `focusFigure`, `setView`, `queryTable`, `saveArtifact`) with zero external CDN dependencies.

### 4. Export Multi-Surface Living Research Unit (`.gloss.html`)
- Export via `gloss_open_canvas(bundle_path=..., project_dir=..., surface="manuscript-plate")` or `glt export-living <bundle> --project-dir <dir> --surface manuscript-plate`.
- Reply to and resolve spatial comments with `gloss_comments(action="reply", ..., linked_artifacts=[...], resolve=True)`.
