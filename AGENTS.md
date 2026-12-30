# Repository Guidelines (`gloss-tools`)

`gloss-tools` is the **Semantic Presentation Engine, Investigation Canvas, and Open-World Cognitive Grounding Layer** for开放 `.gloss/` scientific figure objects (Schema `1.2.0+`, first compiled by the [`gloss`](https://github.com/YuLab-SMU/gloss) R package).

Its mission is captured in one architectural maxim: **Keep the Core Narrow and Hard; Make the Outlets Wide and Alive** — keeping computational facts immutable while unlocking constraint-safe intelligent styling, cross-source agentic investigation, cross-figure entity graphs, and living research deliverables.

Canonical specifications live in [`docs/README.md`](docs/README.md), [`docs/product-vision.md`](docs/product-vision.md), [`docs/architecture.md`](docs/architecture.md), and the module specs under [`docs/modules/`](docs/modules/).

## Core Principles

1. **Read-Only Source Crystal, Clean Four-Part Separation**: Any `<figure>.gloss/` directory or archive is an immutable compiler artifact locked by `manifest.json` SHA-256 digests. Never mutate `<figure>.gloss/` in place. All presentation specs, rendered variants, and fidelity receipts live in `<figure>.gloss.view/`; all investigation probes, external evidence, reverified hypotheses, and human commitments live in `<figure>.gloss.work/`; cross-figure entity graphs and lineage live in `.gloss-project.json`.
2. **Hard Facts vs. Fluid Expression (Safe Edit Contract)**: Separate the **Canonical Fact Layer**, **Semantic Scene Layer**, and **Intelligent Presentation Layer**. Styling, layout reflow, label collision avoidance, semantic palette remapping, and emphasis annotations may freely evolve — whether driven by an Agent or human direct manipulation on the canvas — provided every `locked` and unauthorized `gated` constraint in `scene.role_contracts` passes post-render mathematical verification.
3. **Epistemic Hygiene & Mandatory Data Reverification**: Never conflate computational generation facts with scientific causal truth. Strictly partition compiled bundle facts (`.gloss/`), provenance-tagged external evidence (`evidence.json` from lab notes, clinical records, literature), data-reverified hypotheses (`hypotheses.json` carrying explicit `supports` / `refutes` / `unmeasured` check results against bundle/project data, preserving negative and ruled-out branches), and human commitments (`decisions.json`).
4. **Fail Loudly, Gate High-Level Semantic Actions**: Never silently degrade with exit code 0. Surface silent row drops (`data_funnel`, `row_accounting`, `omitted.json`), contract violations, scale mismatches, and unverifiable prose claims as structured `PASS` / `WARN` / `FAIL` gate diagnostics with actionable retry hints. Expose high-level semantic operations to Agents rather than dumping raw multi-megabyte SVG/CSV files into context.
5. **Complement Mainstream Workbenches, Never Rebuild a Monolithic Platform**: Do not build a standalone LLM chat platform, ELN, LIMS, or literature database. Instead, ship standard CLI/MCP servers, interactive MCP Apps, portable `SKILL.md` packs, and a zero-backend static **Investigation & Styling Canvas** that supplies the visual-spatial interface and living figure artifacts mainstream AI workbenches lack.
6. **Minimal Dependencies & Cross-Ecosystem Protocol Portability**: Keep `packages/engine/` and `packages/mcp/` lightweight in clean Python; keep `packages/canvas/` a pure static web application (operable offline, via local drag-and-drop, embedded in Quarto/HTML, or mounted as an MCP App) with zero mandatory live R backend, ready for future non-R `.gloss/` compilers.

## Directory Ownership

- `docs/`: Product vision, system architecture, roadmap, migration guide, and per-module engineering specifications (`docs/modules/01..06`).
- `packages/engine/`: Deterministic Python library & unified CLI (`gloss-tools` / `glt`) implementing bundle inspection, trust/audit guardrails, semantic view compilation & replay, focus probes, cross-figure entity indexing, and four-tier workspace state.
- `packages/mcp/`: Thin standard MCP server & MCP App host adapter delegating to `packages/engine/` with structured gated diagnostics.
- `packages/skills/`: Portable `SKILL.md` workflow protocols for scientific investigation, intelligent publication styling, pre-submission auditing, and traceable cross-figure reporting.
- `packages/canvas/`: Pure static web **Investigation & Constrained Styling Canvas** plus self-contained **Living Research Unit** exporter (superseding narrow static review cards).
- `showcase/`: End-to-end reproducible hero workflows (open-world outlier investigation loop + one-crystal-multi-view intelligent publication loop).
- `evals/`: Controlled benchmark suite measuring outlier attribution accuracy, zero-distortion intelligent styling, silent-drop recall, and quantitative claim reconciliation.

## Release workflow

Read [LESSONS.md](LESSONS.md), [product decisions](docs/product-decisions.md) and the [subsystem index](docs/subsystems/README.md) before changing behavior. Follow [verification and release checks](docs/code-standards.md). The [v0.8 plan](docs/upgrade-v0.8.md) covers the research-unit workflow.
