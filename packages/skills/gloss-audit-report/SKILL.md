---
name: gloss-audit-report
description: Pre-submission 4-Gate integrity/funnel/OOB/claim reconciliation, Figure Diff manuscript revision checklists (`glt diff` / `gloss_diff`), Gate E Points-of-View perceptual & visual honesty audit, and boundary-verified Review/Archive/Public `.gloss.html` export.
---

# Pre-Submission Audit, Figure Diff & Living Report Protocol (`gloss-audit-report`)

Ensure manuscript prose, figure legends, sample sizes, statistical interval descriptions, and perceptual encodings strictly match compiled `.gloss/` crystals — and when a figure is re-run, generate an auditable sentence-by-sentence revision checklist before handoff.

## Workflow

1. **Inventory the Project Space**:
   - MCP: `gloss_artifact(action="space", target_path=<project_dir>)` and `gloss_graph_read(project_dir=...)`
   - CLI: `glt space <project_dir>` and `glt graph read <project_dir> --tree`
2. **Extract Structured Claims from Prose / Captions**:
   Translate quantitative or methodological statements into structured claim objects carrying explicit denominator scope (`table`, `layer_key`, `panel_id`, `where`, `op`) and optional manuscript `anchor`:
   - Rendered counts: `{"id": "fig2.promo.points", "statement": "促销组显示 24 家。", "anchor": {"file": "paper.md", "section": "图 2"}, "table": "raw", "layer_key": "GeomPoint::StatIdentity::...", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 24, "tol": 0}`
   - Distinct subjects (facets): `{"op": "distinct_entities", "scope": "rendered", "column": "store_id", ...}`
   - Summary stats: `op` in `"mean"`, `"median"`, `"sd"`, `"se"`, `"iqr"`, `"fold_change"` with `where` filters
   - Interval convention: `{"id": "c_err", "statement": "Error bars show SD", "op": "errorbar_kind", "layer_key": "...", "expected": "sd"}`
   - Causal/qualitative statements: bind with `"kind": "causal"` (never fabricate quantitative proof — surfaced honestly as `NEEDS_REVIEW`).
3. **Run Read-Only Figure Diff on Re-Runs (`gloss_diff` / `glt diff`)**:
   - CLI: `glt diff old.gloss new.gloss --claims claims.json --manuscript paper.md [--markdown] [--save]`
   - MCP: `gloss_diff(old_bundle=..., new_bundle=..., claims=[...], manuscript="paper.md")`
   - Default is strictly zero-write to stdout. Review the four revision categories:
     - `MUST_UPDATE`: held in old figure, invalidated in new figure under comparable scope (lists ALL matched locations in Abstract/Body/Legend).
     - `PREEXISTING_ISSUE`: already contradicted the old figure (prevents blaming the new rerun for an old error).
     - `STILL_HOLDS`: verified in both versions (preserves within-tolerance deltas).
     - `NEEDS_REVIEW`: scale/unit/scope changed, rounding drift, unverifiable data, causal statement, or changed manuscript anchor — never auto-replace.
   - Always disclose `coverage_gaps` (checked vs total claims and unbound quantitative/causal sentences in the manuscript).
4. **Run 4-Gate + Gate E Perceptual Audit (`gloss_audit` / `glt audit --perceptual --fail-on-warn`)**:
   - Inspect the unified 5-slot `checks` (`bundle_integrity`, `data_completeness`, `claims`, `view_fidelity`, `share_scope`). Note that when no claims are passed, `claims` is `NOT_RUN` (never `PASS`).
5. **Preview & Export Boundary-Verified Slim `.gloss.html` (`glt export-living` / `gloss_export_living`)**:
   - Always separate figure scope (`--single-figure`) from sharing policy (`--share-mode review|archive|public`).
   - Run `--preview` first to inspect exact included figures, files, columns, comments, evidence, and visible text labels.
   - Use `--share-mode review --single-figure` for external collaborators/reviewers (allowlist-only; strips source scripts, private notes, unmapped columns, agent inbox, and sibling figures).
   - Use `--share-mode archive` for internal byte-hash-verified archives.
   - Use `--share-mode public --allow-public` only after explicit human review of visible figure labels and images.
