---
name: gloss
description: Entrypoint router and progressive perception protocol for .gloss scientific figure objects and Gloss Object Spaces. Use when a workspace contains .gloss/, .gloss.zip, .gloss.html, or .gloss-project.json, or when inspecting, querying, auditing, styling, investigating, or authoring bespoke interactive artifacts for scientific figures.
---

# Gloss Object Space Protocol (`gloss`)

Treat every `<figure>.gloss/` directory, `.gloss.zip` / `.gloss.tar.gz` archive, or `.gloss.html` portable interactive figure as an **immutable Source Figure Object** inside a **living Gloss Object Space**:

1. **Read-Only Source Object (`<figure>.gloss/`)**: Never mutate files inside `.gloss/`. Computational facts, tables, scales, `role_contracts`, and SHA-256 digests remain locked.
2. **Main Container Primitives, Not Rigid Templates**: Scientific visualizations are wildly diverse. Rely on the Gloss container for universal primitives (spatial stage, element addressing/selection, contract guards, runtime SDK), and **author, iterate, and persist bespoke pieces** (interactive widgets, lenses, layouts, scripts, notes, derived views) directly inside the object space via `gloss_artifact` (`glt artifact`).
3. **Dual-Carrier Parity (MCP + CLI)**: Every workflow works identically through `gloss-mcp` tools or the `glt` CLI (`--format compact` saves tokens in shell loops).

## Mandatory First Steps (Progressive Perception)

Never dump raw `scene.svg` or full `tables/*.csv` into context first. Follow the progressive ladder:

1. **Perceive the Object Space**:
   - MCP: `gloss_artifact(action="space", target_path=<bundle_or_dir>)` + `gloss_inspect(bundle_path=...)`
   - CLI: `glt --format compact space <bundle_or_dir>` and `glt --format compact inspect <bundle>`
   - Multi-figure project: `gloss_graph_read(project_dir=...)` / `glt graph read <dir> --tree`
2. **Query Bounded Slices (Tables, Sources, Scene)**:
   - MCP: `gloss_query(bundle_path=..., kind="table|source|scene|files", ...)`
   - CLI: `glt query <bundle> --kind table --table raw --limit 25`
3. **Check Existing Persisted Artifacts & Spatial Comments**:
   - Inspect existing artifacts (`gloss_artifact(action="list")` / `glt artifact list`) so you **maintain and iterate** prior work instead of rewriting from scratch.
   - Check human spatial comments left directly on figures (`gloss_comments(action="list", target_path=<dir_or_bundle>, status="open")` / `glt comment list <dir_or_bundle> --status open`). Reply inside the thread (`gloss_comments(action="reply", ..., resolve=True)`) with grounded evidence and any linked artifacts or views!
4. **Respect Gate Verdicts**:
   - When any tool returns `gate_status == "FAIL"`, read `retry_guidance` and adjust rather than bypassing constraints.

## Skill Router

1. **Bespoke Interactive Widgets, Lenses & Container Co-Piloting** -> [`../gloss-workbench-copilot/SKILL.md`](../gloss-workbench-copilot/SKILL.md)
   - Author, persist, iterate, and hot-mount figure-tailored interactive artifacts (`gloss_artifact` + `gloss_mount_ui` + `gloss_drive_workbench`).
2. **Open-World Anomaly / Outlier / Cross-Figure Investigation** -> [`../gloss-investigate/SKILL.md`](../gloss-investigate/SKILL.md)
   - Focus probes, bounded data queries, tri-source evidence, mandatory data reverification (`supports` / `refutes` / `unmeasured`), and human rulings.
3. **Zero-Distortion Publication Styling & View Replay** -> [`../gloss-view-design/SKILL.md`](../gloss-view-design/SKILL.md)
   - Semantic view compilation, synchronized palettes, collision solving, Fidelity Gate receipts, and cross-version `view replay`.
4. **Pre-Submission Claim Audit & Living Unit Export** -> [`../gloss-audit-report/SKILL.md`](../gloss-audit-report/SKILL.md)
   - 4-Gate integrity/funnel/OOB/claim reconciliation and self-contained `.gloss.html` Living Research Unit export (preserving all persisted artifacts).
5. **Virtual Perturbation & Multi-MCP Mechanism Discovery** -> [`../gloss-perturbation-discovery/SKILL.md`](../gloss-perturbation-discovery/SKILL.md)
   - Composing `gloss-mcp` with enrichment, GPU perturbation, and literature MCP servers.
