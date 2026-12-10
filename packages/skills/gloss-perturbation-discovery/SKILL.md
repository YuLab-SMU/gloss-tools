---
name: gloss-perturbation-discovery
description: Cross-platform open-world discovery loop composing gloss-mcp (.gloss object space + persisted interactive artifacts), enrichment/mechanism adjudication MCP servers (e.g. clusterProfiler), elastic GPU compute MCP (e.g. colab-mcp + CellGemma), and literature retrieval.
---

# Open-World Perturbation & Mechanism Discovery Protocol (`gloss-perturbation-discovery`)

Compose standard MCP servers around a `.gloss` crystal to turn a visual anomaly into an **in-silico perturbation screen -> statistical & wet-lab adjudication -> descendant crystal -> persisted interactive lens** closed loop.

## Composable MCP Servers

Compose modular endpoints rather than building a monolith:
1. **`gloss-mcp`**: Immutable `.gloss/` inspection & bounded `gloss_query`, focus probing, four-tier epistemic ledger (`local_field`, `public_world`, `in_silico_model`), first-class persisted artifacts (`gloss_artifact`), and live container control (`gloss_mount_ui` / `gloss_drive_workbench`).
2. **Enrichment & Mechanism Server** (e.g. `clusterProfiler` MCP): Deterministic ORA/GSEA/`compareCluster`, network enrichment, and multi-gate mechanism adjudication against public knockdown/perturbation databases (e.g. GPSAdb).
3. **Elastic Compute / Foundation Model Server** (e.g. `colab-mcp` running `google/cellgemma-e4b`, or local GPU / exported simulation CSVs): Virtual drug/CRISPR perturbation screens.
4. **Literature / Target Retrieval**: PubMed / bioRxiv / ChEMBL / OpenTargets for candidate SMILES, target priors, and clinical context.

---

## Five-Stage Closed Loop

### Stage 1: Visual Anomaly Decoding (`gloss-mcp`)
1. Run `gloss_inspect`, `gloss_audit`, and `gloss_query` on the parent observation `.gloss` crystal. Surface any `data_funnel` ID drops or `OOB` clipped genes (`stage=1` funnel facet).
2. Check human brush questions via `gloss_drive_workbench(action="read_inbox")` and decode the target region via `gloss_focus_probe(action="decode", save_focus_id="FOC-001")`.

### Stage 2: Literature Prior & Candidate Perturbation Nomination
1. Retrieve candidate small molecules (exact SMILES + concentration), CRISPR knockouts, or cytokines from literature/databases.
2. Always include at least one **genetic on-target control** AND one **plausible confounder / negative trap** so downstream adjudication tests against false positives.
3. Record literature priors via `gloss_work_ledger(action="add_evidence", domain="public_world", ...)`.

### Stage 3: In-Silico Virtual Perturbation
1. Run the virtual perturbation model on the baseline cell state + candidate SMILES/CRISPR list.
2. **Strict Epistemic Hygiene**: Record every model prediction via `gloss_work_ledger(action="add_evidence", domain="in_silico_model", category="cellgemma_simulation", metadata={"model_id": "...", "perturbation_spec": ..., "compute_backend": "..."})`. **Never label an in-silico prediction as wet-lab truth.**

### Stage 4: Enrichment & Multi-Gate Mechanism Adjudication
1. Run deterministic enrichment (`compareCluster`, `enrichGO` / `gseaGO`) across Baseline vs. Candidate Perturbations, recording unmapped IDs explicitly in `data_funnel`.
2. Cross-check against real knockdown/perturbation datasets when available, then test every hypothesis deterministically via `gloss_work_ledger(action="upsert_hypothesis", check_spec=...)`:
   - **`REFUTES`**: Preserve ruled-out virtual false hits.
   - **`SUPPORTS`**: Pin drug + genetic KO convergences corroborated by empirical data.
   - **`UNMEASURED`**: Tag unmeasured functional readouts honestly.

### Stage 5: Descendant Crystal & Persisted Perturbation Studio Artifact
1. Compile descendant `.gloss` crystals (`compareCluster` dotplot, hub network, perturbation heatmap) linked via `parent_capture_id`.
2. Author a bespoke **Perturbation Studio Lens** (HTML/SVG/JS bound to `window.glossUI`), **persist it in the Gloss Object Space** via `gloss_artifact(action="put", artifact_id="perturbation-studio-lens", kind="widget", slot="dock", ...)` so it survives across sessions and `.gloss.html` exports, and optionally hot-mount it live via `gloss_mount_ui`.
3. Compile zero-distortion publication views (`gloss_compile_view`) and export the self-contained `.gloss.html` Living Research Unit (`gloss_open_canvas` / `glt export-living`).
