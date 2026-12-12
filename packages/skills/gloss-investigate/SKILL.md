---
name: gloss-investigate
description: Open-world investigation loop for .gloss figures — decoding visual anomalies, querying bounded bundle tables/sources, harvesting local & external context, running mandatory data reverification, and persisting findings & custom lenses in the Gloss Object Space.
---

# Open-World Investigation Protocol (`gloss-investigate`)

Turn a naked `.gloss` chart anomaly into a data-reverified, traceable investigation inside the Gloss Object Space without ever conflating computational facts with causal hypotheses.

## Step 1: Perceive Space, Funnel & Denominator-Grounded Visual Focus
1. Inspect structure and silent-drop alerts:
   - MCP: `gloss_inspect(bundle_path=...)` and `gloss_artifact(action="space", target_path=...)`
   - CLI: `glt inspect <bundle>` and `glt space <bundle>`
2. Decode the visual target region, element IDs, or dendrogram branch into exact entities, covariates, and **unified rendered/raw denominator** (`denominator_summary`):
   - MCP: `gloss_focus_probe(action="decode", bundle_path=..., save_focus_id="FOC-001", ...)`
   - CLI: `glt focus decode <bundle> --save FOC-001 ...`
3. Slice exact underlying rows or plotting scripts cleanly without dumping raw files:
   - MCP: `gloss_query(bundle_path=..., kind="table", table_id="raw", where=..., limit=25)` / `gloss_query(bundle_path=..., kind="source")`
   - CLI: `glt query <bundle> --kind table --table raw --limit 25` / `glt query <bundle> --kind source`
4. If pre-plot `data_funnel` exclusions or `OOB`/`NA` layer drops exist, surface them explicitly and exclude dropped entities from the rendered control denominator.

## Step 2: Harvest Tri-Source Context & Anchor Every Claim
1. **Cross-Figure Graph**:
   - MCP: `gloss_graph_read(project_dir=..., node_id=...)` and `gloss_project_graph(action="lookup", project_dir=..., entities=[...])`
   - CLI: `glt graph read <dir> --node-id <entity> --tree` and `glt project lookup <dir> --entities ...`
2. **Local Field (`domain="local_field"`)**: Inspect lab notes, clinical/ops metadata, sample sheets, and git history. Record provenance-tagged evidence via `gloss_work_ledger(action="add_evidence", ...)` (`glt work add-evidence`) with mandatory `source_uri` and `anchors`.
3. **Public World (`domain="public_world"`) / Simulations (`domain="in_silico_model"`)**: Record literature priors (DOI/URL) or model predictions with explicit metadata; never label in-silico predictions as wet-lab truth.

## Step 3: Mandatory Data Reverification & Falsification Hygiene
Test every candidate causal explanation deterministically against bundle/project data via `gloss_work_ledger(action="upsert_hypothesis" | "reverify_hypothesis", check_spec=...)` (`glt work add-hypothesis` / `glt work reverify`). Preserve all four epistemic outcomes honestly:
- **`supports`**: Observed effect meets the pre-agreed quantitative support threshold; record supporting observations and evidence IDs.
- **`refutes`**: Assigned **ONLY** when a pre-agreed refutation criterion is actually triggered (e.g., confounder co-segregation at or below `refute_max_fraction` with explicit non-matching focus/peer counterexamples, strong opposite-direction effect, or pre-agreed null equivalence bound). Keep ruled-out branches and counterexamples rather than deleting them.
- **`insufficient_evidence`**: When an observed signal is weak/borderline (fails to meet support threshold WITHOUT triggering the pre-agreed refutation criterion), **NEVER force it to `refutes`** — disclose it transparently as `insufficient_evidence`.
- **`unmeasured`**: Explicitly tag hypotheses whose discriminating variable or table is absent from the data and list the missing fields.

## Step 4: Matched Controls & One Discriminating Follow-Up Figure
Before proposing extra analyses, call the deterministic investigation planner (read-only by default):
- MCP: `gloss_work_ledger(action="propose_plan", bundle_path=..., focus_id="FOC-001")`
- CLI: `glt work plan <bundle> --focus-id FOC-001`

Verify that the plan specifies:
1. **Matched control group** built under the exact same inclusion criteria as the focus entities (and excluding dropped OOB/NA rows from the rendered denominator).
2. Per-explanation **supporting evidence**, **counterexamples**, **missing fields**, and **insufficient-evidence disclosures**.
3. **One single discriminating follow-up figure** specifying required data (including missing variables to collect), control comparison, and the explicit **decision matrix** (which observed outcomes confirm, refute, or leave each competing explanation inconclusive).
4. Once the researcher adopts the recommendation and captures the follow-up `.gloss` with `parent=<old_capture_id>`, feed it straight back into Figure Diff (`glt diff <old.gloss> <followup.gloss> --claims ...` / `gloss_diff`).

## Step 5: Persist Artifacts & Hand Off for Human Ruling
- When a bespoke lens, verification script, or summary brief helps the human adjudicate the evidence, save it into the Gloss Object Space via `gloss_artifact(action="put", kind="lens|script|note|widget", ...)` (`glt artifact put`).
- Present the verified evidence chain and follow-up recommendation for human commitment (`gloss_work_ledger(action="record_decision", disposition="accepted|ruled_out|parked|spawn_verification", ...)`).
