---
name: gloss-view-design
description: Constraint-safe intelligent publication styling, collision solving, synchronized scale palette remapping, non-destructive emphasis, and cross-version view replay for .gloss figures.
---

# Intelligent View Design Protocol (`gloss-view-design`)

Compile multiple zero-distortion presentation variants ("One Crystal, Multi-View") into `<figure>.gloss.view/` without touching R plotting code or mutating `<figure>.gloss/`.

## Core Rules

1. **Use Semantic Compiler Operations, Never Raw Coordinate Edits**: Never manually edit `<circle>`, `<rect>`, or `<path>` coordinates in `scene.svg`. Always compile through `gloss_compile_view` (`glt view compile <bundle> ...`), which runs `verify_view` automatically and rejects any geometry drift (`max_affine_residual_pt > 0.05 pt`) or desynchronized legend swatch.
2. **Built-In Theme Profiles**:
   - `nature-single` (89 mm single-column, 7pt/6pt Arial/Helvetica hierarchy, auto label collision solver)
   - `nature-double` (183 mm double-column)
   - `science-col` (90 mm Science column)
   - `colorblind-safe` (synchronized Okabe-Ito remapping across data marks and `ir.guides` swatches)
   - `slide-spotlight` (group-meeting / keynote enlarged typography and marks)
   - `grayscale-print` (perceptual print grayscale)
   - `supplement-annotated` (Okabe-Ito + automatic statistical outlier entity callouts)
3. **Composable Semantic Operations (`operations[]`)**:
   - `set_canvas_physical_size` (`width_mm` or `width_in`)
   - `set_typography` (`font_family`, `font_size_scale`, `target_physical_pt`, `rotation`)
   - `remap_palette` (`palette`: `"okabe-ito"`, `"nature-npg"`, `"science-aaas"`, `"lancet"`, `"grayscale"`, or explicit `mapping` dict; updates both data marks and legend keys via `color_token` / `fill_token`)
   - `avoid_label_collisions` / `translate_label` (repositions `data_label` text and updates/creates `<line data-gloss-leader="true">` back to `target_anchor_pt`)
   - `spotlight_entities`, `annotate_entities`, `annotate_outliers`, `add_inset_zoom`, `dock_legend`
4. **Gated Operations Require Human Approval**: Never pass `authorize_gates` (`axis_domain_clip`, `subset_visibility`, `label_text_override`) without explicit user confirmation. Prefer `add_inset_zoom` or `spotlight_entities` instead of clipping axes or hiding points.
5. **Cross-Version View Replay**: When upstream data updates to `<figure>_v2.gloss/`, replay existing specs via `gloss_replay_view` (`glt view replay <spec.json> --on <v2.gloss>`).
