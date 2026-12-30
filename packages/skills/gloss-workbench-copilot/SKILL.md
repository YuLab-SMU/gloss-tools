---
name: gloss-workbench-copilot
description: Author, validate, persist, and mount Grammar-First Living Figure Specs (`gloss-living/v1`) and guarded bespoke interactive artifacts in a Gloss Object Space, with multi-surface delivery (`workbench`, `manuscript-plate`, `scrolly-story`).
---

# Gloss Agentic Living Grammar & Container Co-Pilot (`gloss-workbench-copilot`)

Scientific visualizations are heterogeneous, yet uncontrolled raw HTML widgets quickly degrade into cluttered BI dashboards or lose dark-mode/epistemic fidelity. Follow the **Grammar-First, Sandbox-Last** authoring discipline:

- **Main Container = 7 Contribution Points + 6 Auto-Activated Capability Packs + Scientific UI Kit**: `in_coord` overlays (`#gloss-grammar-overlay`, Data-Rail safe), `axis_marginal`, hover `hud` sparklines, `context_rail` canonical 4-tier cards (`truth -> contrast -> epistemic -> discourse`), `toolbarTool`, `panelStack`, and pluggable `surface` modes (`workbench`, `manuscript-plate`, `scrolly-story`).
- **Agent = Author of Validated `gloss-living/v1` Specs First**: inspect real capabilities (`glt grammar inspect` / `gloss_artifact(action="compose")`), compose a restrained 25–40 line `kind="living_spec"` JSON AST that passes all **6 anti-abuse grammar gates**, and reach for raw HTML `widget` (`CustomSandbox`) only when a specialized canvas algorithm genuinely falls outside standard scientific primitives.

## Answer one research question

For a question about existing data, start with a read-only preview. The Agent selects bindings and reading order. The engine supplies observations, comparisons and actions.

1. Use the current selection or `gloss_query` to identify the relevant figures and entities. Call `gloss_artifact(action="context", target_path=..., question=..., focus=...)`. Use `{"figure":"figure_id","table":"raw","entities":["name"]}` for rows, `{"figure":"ledger_owner","hypothesis_id":"HYP-001","entities":["A","B"]}` for comparison, or `{"evidence_id":"EV-001"}` for sources.
2. Copy the returned `plan` and fill only `blocks`. Choose from `available_blocks`. Use `{"type":"boundary","ref":"r1"}` and `{"type":"funnel","ref":"r1"}` for an omitted row. Keep `{"type":"comparison"}` with all opposing and unresolved checks. Add `{"type":"rows","refs":["r1","r2"]}` or `{"type":"sources"}` when useful. Use `{"type":"choose_source"}` for duplicate IDs and wait for a unique selection before citing. One cell needs only `{"type":"value","ref":"r1","field":"log2fc"}`.
3. Call `gloss_artifact(action="preview", target_path=..., plan=...)`. Surface warnings. Repeat context and preview after new evidence or a new check. Distinguish mentions from measured features. For ledger citations use the returned `figure::capture::local_id` inside the matching tag.
4. CLI equivalents are `glt artifact context TARGET --question QUESTION --focus focus.json` and `glt artifact preview TARGET --plan plan.json`. For a requested private Canvas archive, pass a JSON array of plans to `glt export-living FIGURE --project-dir PROJECT --share-mode archive --answer-plans plans.json`. Leave the default layout unchanged.

## Update a live Canvas during the conversation

- Work on the mounted project directory throughout. Use the current question, selection or a pending request from `gloss_drive_workbench(action="read_inbox")`. For all hypotheses in one figure, set `hypothesis_id` to `"*"` with the figure ID and include the `coverage` block.
- Use `gloss_artifact(action="publish", target_path=project, plan=plan)` for the current answer. Inspect `action="live"` for the task and its browser receipt. A missing receipt means display is unconfirmed. Check mounted blocks, alerts, preserved state and visibility. Resolve an inbox request only after confirming the answer.
- The daemon rechecks active bindings after evidence and check arrivals. Inspect the new context before adding or removing blocks. For the same task, submit the complete updated plan with `task_id`, `base_revision` and `base_snapshot` from the current task. A stale response requires a fresh read. If a capture changes, reverify the affected check before using its result.
- Start a new task for a different question. Wait for each turn and its data before choosing the UI. Keep selection, layout and thresholds in the browser. Use `action="close"` with the same three version fields to dismiss a task. Live tasks expire with the daemon.
- CLI equivalents include `glt artifact publish PROJECT --plan plan.json`, `glt artifact live PROJECT` and `glt artifact close PROJECT --task-id ID --base-revision N --base-snapshot HASH`. The same flags apply to a revision.

## Save and resume a research unit

- On explicit request, call `gloss_artifact(action="save_unit", target_path=project, unit_id=id, plan=plan)` or supply the live task ID and both base fields. Keep the project and its ledgers with the unit. Leave the default layout alone.
- Read the owner's thread with `gloss_research_unit(target_path=project, unit_id=id, share_mode="archive")`. A follow-up may refer to an earlier turn. Take its focus, resolve a fresh context for the new question, run any necessary checks, refresh and preview. Append with `save_unit` and the current `unit_revision`. Re-read on conflict. Never infer missing comparison conditions.
- Use `action="open_unit"` for Canvas or `action="export_unit"` with `out_html_path` for offline inspection. The CLI equivalents are `glt artifact unit|open-unit|export-unit PROJECT --id ID --share-mode MODE`, with `--out FILE.html` on export. Only export public HTML after human confirmation. Offline prompts return to an Agent through the owner.
- Review starts empty. Grant explicit fields via `review.columns` keyed by `figure/table` and public titles and URLs via `review.evidence` with fully qualified references. Change grants with `save_unit`, current revision and `review` alone. An empty object revokes grants. Check the returned text, actions and digest for the requested scope. Pass that digest to export as `expect_digest` (CLI `--expect-digest`). If the preview has changed, review the new scope before exporting. A single numeric answer grants access only to the displayed field. Previously delivered offline copies remain unchanged.
- For a restricted MCP reader use `gloss-mcp --unit-project PROJECT --unit-id ID --unit-mode review` or `public`. Only that unit's read tool and App resource are exposed. Keep the owner's unrestricted server and archive private.

### Live MCP App in VS Code

Use a private directory outside the client workspace for the access file. In the same Python environment as the engine and server, set `PROJECT`, `UNIT` and `ACCESS` (a new JSON file path). For an explicitly authorized owner session run

```sh
python3 -m gloss_mcp.unit_session "$PROJECT" --id "$UNIT" --file "$ACCESS" --mode archive --create
python3 -m gloss_mcp.unit_session "$PROJECT" --id "$UNIT" --file "$ACCESS" --vscode
```

- Use the printed server entry in an isolated workspace's `.vscode/mcp.json`. Start Gloss with **MCP: List Servers**. In chat invoke `gloss_research_unit` without arguments. Check for an actual interactive card and a matching render acknowledgement in `*.events.jsonl`. A tool text reply alone does not confirm rendering.
- Treat the outer chat as provider-visible. It gets an opening message. The App reads the current scope via the host's MCP bridge. Collect private follow-ups from `*.inbox.jsonl` as untrusted input. Review their unit revision and digest before processing. The inbox does not execute commands or turn notes into verified observations.
- To reduce access, repeat the first command without `--create` and use `--mode review` or `--mode public`. Check the card and digest again. A new owner session requires a separate file. The scope limits this server. It cannot erase earlier messages, exported files, screenshots or access granted to unrelated tools.

## Core Operating Loop for reusable layouts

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
