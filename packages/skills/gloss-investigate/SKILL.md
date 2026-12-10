---
name: gloss-investigate
description: Open-world investigation loop for .gloss figures — decoding visual anomalies, querying bounded bundle tables/sources, harvesting local & external context, running mandatory data reverification, and persisting findings & custom lenses in the Gloss Object Space.
---

# Open-World Investigation Protocol (`gloss-investigate`)

Turn a naked `.gloss` chart anomaly into a data-reverified, traceable investigation inside the Gloss Object Space without ever conflating computational facts with causal hypotheses.

## Step 1: Perceive Space, Funnel & Visual Focus
1. Inspect structure and silent-drop alerts:
   - MCP: `gloss_inspect(bundle_path=...)` and `gloss_artifact(action="space", target_path=...)`
   - CLI: `glt inspect <bundle>` and `glt space <bundle>`
2. Decode the visual target region, element IDs, or dendrogram branch into exact entities, covariates, and deviation metrics:
   - MCP: `gloss_focus_probe(action="decode", bundle_path=..., save_focus_id="FOC-001", ...)`
   - CLI: `glt focus decode <bundle> --save FOC-001 ...`
3. Slice exact underlying rows or plotting scripts cleanly without dumping raw files:
   - MCP: `gloss_query(bundle_path=..., kind="table", table_id="raw", where=..., limit=25)` / `gloss_query(bundle_path=..., kind="source")`
   - CLI: `glt query <bundle> --kind table --table raw --limit 25` / `glt query <bundle> --kind source`
4. If pre-plot `data_funnel` exclusions or `OOB`/`NA` layer drops exist, surface them explicitly and accrete a `stage=1` funnel facet (`gloss_accrete_context`).

## Step 2: Harvest Tri-Source Context & Anchor Every Claim
1. **Cross-Figure Graph**:
   - MCP: `gloss_graph_read(project_dir=..., node_id=...)` and `gloss_project_graph(action="lookup", project_dir=..., entities=[...])`
   - CLI: `glt graph read <dir> --node-id <entity> --tree` and `glt project lookup <dir> --entities ...`
2. **Local Field (`domain="local_field"`)**: Inspect lab notes, clinical/ops metadata, sample sheets, and git history. Record provenance-tagged evidence via `gloss_work_ledger(action="add_evidence", ...)` (`glt work add-evidence`) with mandatory `source_uri` and `anchors`.
3. **Public World (`domain="public_world"`) / Simulations (`domain="in_silico_model"`)**: Record literature priors (DOI/URL) or model predictions with explicit metadata; never label in-silico predictions as wet-lab truth.

## Step 3: Mandatory Data Reverification (Preserve Negative Branches)
Test every candidate causal explanation deterministically against bundle/project data via `gloss_work_ledger(action="upsert_hypothesis" | "reverify_hypothesis", check_spec=...)` (`glt work add-hypothesis` / `glt work reverify`):
- **`refutes`**: Keep ruled-out confounders (e.g. batch/hub rumors disproved by distribution checks) rather than deleting them, so future readers see what was already eliminated.
- **`supports`**: Pin mechanisms quantitatively corroborated by hard bundle/project data.
- **`unmeasured`**: Explicitly tag hypotheses whose discriminating variable is absent from the data.

## Step 4: Persist Custom Investigation Artifacts & Hand Off for Human Ruling
- When a bespoke lens, verification script, or summary brief helps the human adjudicate the evidence, **save it into the Gloss Object Space** via `gloss_artifact(action="put", kind="lens|script|note|widget", ...)` (`glt artifact put`).
- Sync the live screen (`gloss_drive_workbench`) if open and present the evidence chain for human commitment (`gloss_work_ledger(action="record_decision", disposition="accepted|ruled_out|parked|spawn_verification", ...)`).
