---
name: gloss-investigate
description: Open-world crystallization investigation loop for .gloss figures — decoding visual anomalies, harvesting local & external context, running mandatory data reverification, and accreting findings onto the crystal.
---

# Crystallization Investigation Protocol (`gloss-investigate`)

Turn a naked `.gloss` chart anomaly into a richly contextualized, data-reverified **Living Crystal** (`Lv.0 -> Lv.5`).

## Step 1: Decode Visual Focus & Funnel (`Lv.1`)

1. Run `gloss_inspect` (`glt inspect <bundle>`) to check panels, entities, dendrogram `trees`, and silent-drop `alerts`.
2. Decode target visual regions via `gloss_focus_probe(action="decode", save_focus_id="FOC-001", ...)` (`glt focus decode <bundle> --save FOC-001 ...`).
3. If pre-plot exclusions or `OOB`/`NA` drops exist, accrete a `stage=1` funnel facet onto the crystal via `gloss_accrete_context(kind="canvas_facet", stage=1, epistemic_tag="funnel", ...)`.

## Step 2: Harvest Tri-Source Context & Accrete Entity Dossiers (`Lv.2`)

1. **Cross-Figure Graph**: Query `gloss_project_graph(action="lookup", ...)` across all sibling `.gloss` figures.
2. **Local Field (`domain="local_field"`)**: Read local scripts, operational/lab memos, sample sheets, and git history. Record via `gloss_work_ledger(action="add_evidence", ...)` AND attach rich per-entity background profiles via `gloss_accrete_context(kind="entity_dossier", stage=2, entity_id=..., attributes=..., source_uri=...)`.
3. **Public World (`domain="public_world"`)**: Query literature/benchmarks with explicit DOI/URL `source_uri`.

## Step 3: Mandatory Data Reverification & Facet Crystallization (`Lv.3 – Lv.4`)

Test every candidate explanation deterministically via `gloss_work_ledger(action="upsert_hypothesis", check_spec=...)`:
- **Preserve Refuted Confounders (`Lv.3`, `epistemic_tag="refutes"`)**: Test rumored batch/hub/technical confounders (`method="batch_confounder_check"`). When refuted, **keep the `refutes` record AND accrete a `stage=3` shield facet** on the figure so viewers immediately see which false explanations were ruled out!
- **Pin Supported Mechanisms (`Lv.4`, `epistemic_tag="supports"`)**: Verify causal/cross-figure features (`feature_row` / `metric_column`) and accrete a `stage=4` root-cause facet tethered to the cluster.
- **Honest Unmeasured Tagging**: Never fabricate support for unmeasured variables (`unmeasured`).

## Step 4: Sync Live Workbench & Human Ruling

Push your converged view to the user's open screen via `gloss_drive_workbench(action="drive", command={...})` so the researcher can inspect the accreted crystal facets and commit a decision (`accepted`, `ruled_out`, `parked`, `spawn_verification`).
