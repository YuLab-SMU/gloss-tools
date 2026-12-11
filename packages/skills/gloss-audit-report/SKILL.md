---
name: gloss-audit-report
description: Pre-submission 4-Gate integrity/funnel/OOB/claim reconciliation, Gate E Points-of-View perceptual & visual honesty audit, lineage diffing, and self-contained .gloss.html Living Research Unit export preserving all compiled views, epistemic ledgers, and persisted process artifacts.
---

# Pre-Submission Audit & Living Report Protocol (`gloss-audit-report`)

Ensure manuscript prose, figure legends, sample sizes, statistical interval descriptions, and perceptual encodings strictly match compiled `.gloss/` crystals before submission or handoff.

## Workflow

1. **Inventory the Project Space**:
   - MCP: `gloss_artifact(action="space", target_path=<project_dir>)` and `gloss_graph_read(project_dir=...)`
   - CLI: `glt space <project_dir>` and `glt graph read <project_dir> --tree`
2. **Extract Structured Claims from Prose / Captions**:
   Translate quantitative or methodological statements into structured claim objects:
   - Sample sizes: `{"id": "c_n", "statement": "...", "table": "raw", "op": "n_rendered", "expected": 48}`
   - Summary stats: `op` in `"mean"`, `"median"`, `"sd"`, `"se"`, `"iqr"`, `"fold_change"` with `where` filters
   - Interval convention: `{"id": "c_err", "statement": "Error bars show SD", "op": "errorbar_kind", "expected": "sd"}`
   - Use `gloss_query(bundle_path=..., kind="table", ...)` (`glt query <bundle> --kind table`) to inspect exact table/column names before writing claims.
3. **Run 4-Gate + Gate E Perceptual Audit (`gloss_audit(..., include_perceptual=True)` / `glt audit --perceptual --fail-on-warn`)**:
   - **Gate A (Integrity)**: Verifies `manifest.json` SHA-256 digests and flags undeclared/tampered files.
   - **Gate B (Sample Funnel & Silent Row Drops)**: Surfaces pre-plot `data_funnel` exclusions, in-layer `NA`/`OOB` drops, and `omitted.json` disclosures.
   - **Gate C (Claim Reconciliation)**: Reports `MISMATCH` (`FAIL`), `ROUNDING_DRIFT` (`WARN`), or `UNVERIFIABLE_FROM_BUNDLE` (`WARN`) with exact bundle values.
   - **Gate D (Lineage Diff)**: Pass `parent_bundle` (`--parent <v1.gloss>`) or run `glt diff-lineage <v1> <v2>` to audit entity and parameter deltas.
   - **Gate E (Perceptual & Visual Honesty — `WARN` / `ADVISORY` only, never false `FAIL`)**: Flags colorblind palette collisions, uncentered/rainbow continuous color scales, truncated bar baselines, dynamite bar plots hiding bimodal/small-n distributions, `n < 5` boxplots, opaque scatter overplotting, and heatmap range compression, with actionable `recommended_view_ops`.
4. **Persist Audit Report & Export Self-Contained Living Research Unit (`.gloss.html`)**:
   - Optionally save the structured audit report / reviewer response into the Gloss Object Space via `gloss_artifact(action="put", kind="report", ...)` (`glt artifact put`).
   - Run `gloss_open_canvas(bundle_path=..., project_dir=...)` or `glt export-living <bundle> --project-dir <dir>` to produce a single offline `.gloss.html` file bundling the immutable crystal, compiled views, epistemic evidence/hypotheses/rulings, **and all persisted process artifacts**.
