---
name: gloss-audit-report
description: Pre-submission quantitative claim reconciliation, full-chain sample funnel auditing, lineage diffing, and self-contained .gloss.html Living Research Unit synthesis.
---

# Pre-Submission Audit & Living Report Protocol (`gloss-audit-report`)

Ensure manuscript prose, captions, sample sizes, and statistical interval descriptions strictly match compiled `.gloss/` figure crystals before submission or sharing.

## Workflow

1. **Extract Structured Claims from Prose/Captions**:
   Translate every quantitative or methodological statement in the figure legend or Results section into structured claim objects:
   - Sample sizes: `{"id": "c_n", "statement": "...", "table": "raw", "op": "n_rendered", "expected": 48}`
   - Group summary stats: `op` in `"mean"`, `"median"`, `"sd"`, `"se"`, `"iqr"`, `"fold_change"` with `where` filters
   - Interval convention: `{"id": "c_err", "statement": "Error bars show SD", "op": "errorbar_kind", "expected": "sd"}`
2. **Run 4-Gate Audit (`gloss_audit` / `glt audit`)**:
   - **Gate A (Integrity)**: Confirms SHA-256 digests in `manifest.json` and zero undeclared files.
   - **Gate B (Sample Funnel & Row Drops)**: Surfaces pre-plot `data_funnel` exclusions (`n_upstream -> n_plot_input`), in-layer `NA` / `OOB` drops (`row_accounting` + dropped entity IDs), and `omitted.json` disclosures.
   - **Gate C (Claim Reconciliation)**: Flags `MISMATCH` (`FAIL`), `ROUNDING_DRIFT` (`WARN`), or `UNVERIFIABLE_FROM_BUNDLE` (`WARN`) with exact bundle values and remediation text.
   - **Gate D (Lineage Diff)**: When `--parent <v1.gloss>` is supplied, reports added/removed entities and changed statistical parameters.
3. **Export Self-Contained Living Research Unit (`.gloss.html`)**:
   Run `glt export-living <bundle> --project-dir <dir>` (or `gloss_open_canvas`) to bundle the verified crystal, compiled `.gloss.view` variants, `.gloss.work` evidence/ruled-out confounders/accepted hypotheses, and cross-figure trajectories into a single offline HTML file that collaborators and reviewers can inspect directly in any browser.
