---
name: gloss-view-design
description: Constraint-safe intelligent publication styling, collision solving, synchronized scale palette remapping, non-destructive emphasis, Fidelity Gate verification, and cross-version view replay for .gloss figures.
---

# Intelligent View Design Protocol (`gloss-view-design`)

Compile zero-distortion presentation variants ("One Crystal, Multi-View") into `<figure>.gloss.view/` without mutating `<figure>.gloss/` or rewriting upstream plotting scripts.

## Core Rules

1. **Inspect Scene Grammar & Contracts First**:
   - MCP: `gloss_inspect(bundle_path=...)` and `gloss_query(bundle_path=..., kind="scene", section="summary|scales|texts|contracts")`
   - CLI: `glt inspect <bundle>` and `glt query <bundle> --kind scene --section scales`
2. **Use Semantic Compiler Operations, Never Raw Data Coordinate Edits**:
   - Compile via `gloss_compile_view` (`glt view compile <bundle> ...`), which runs `verify_view` automatically and rejects geometry drift (`max_affine_residual_pt > 0.05 pt`) or desynchronized legend swatches.
   - Check any custom/derived SVG independently via `gloss_verify_view` (`glt view verify <bundle> <derived.svg>`) and optional Chromium visual checks (`glt view check-visual <derived.svg>`).
3. **Starting Theme Profiles** (composable base profiles, not rigid limits):
   - `nature-single`, `nature-double`, `science-col`, `colorblind-safe`, `slide-spotlight`, `grayscale-print`, `supplement-annotated` (`glt view profiles`).
4. **Composable Semantic Operations (`operations[]`)**:
   - `set_canvas_physical_size` (`width_mm` or `width_in`)
   - `set_typography` (`font_family`, `font_size_scale`, `target_physical_pt`, `rotation`)
   - `remap_palette` (`palette` or explicit `mapping` dict; atomically updates data marks + legend keys)
   - `avoid_label_collisions` / `translate_label` (repositions `data_label` text with anchored `<line data-gloss-leader="true">`)
   - `spotlight_entities`, `annotate_entities`, `annotate_outliers`, `add_inset_zoom`, `dock_legend`, `resize_points`
5. **Respect Gated Operations**:
   - Never pass `authorize_gates` (`axis_domain_clip`, `subset_visibility`, `label_text_override`) without explicit user confirmation. Prefer `add_inset_zoom` or `spotlight_entities`.
6. **Persist Custom Publication Artifacts & Cross-Version Replay**:
   - For multi-figure publication plates or bespoke styling scripts/notes, persist them in the object space via `gloss_artifact(action="put", kind="layout|view|note", ...)` (`glt artifact put`).
   - When upstream data updates to `<figure>_v2.gloss/`, replay existing specs via `gloss_replay_view` (`glt view replay <spec.json> --on <v2.gloss>`).
