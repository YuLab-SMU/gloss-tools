---
name: gloss-view-design
description: Constraint-safe intelligent publication styling, Points-of-View perceptual critique & simplification, collision solving, synchronized scale palette & dual-channel remapping, direct group labeling, Fidelity Gate verification, and cross-version view replay for .gloss figures.
---

# Intelligent View Design & Points-of-Review Protocol (`gloss-view-design`)

Compile zero-distortion presentation variants ("One Crystal, Multi-View") into `<figure>.gloss.view/` without mutating `<figure>.gloss/` or rewriting upstream plotting scripts.

For detailed visual critique rules distilled from *Nature Methods: Points of View*, read `references/points-of-view-rubric.md` (`glt skills show gloss-view-design --ref references/points-of-view-rubric.md` or MCP resource `gloss://skill/gloss-view-design/references/points-of-view-rubric.md`).

## Standard 4-Step "Points of Review" Loop

1. **Diagnose Scene Grammar & Perceptual Friction First**:
   - MCP: `gloss_inspect(bundle_path=...)`, `gloss_audit(bundle_path=..., include_perceptual=True)`, and `gloss_query(bundle_path=..., kind="scene", section="summary|scales|texts|contracts")`
   - CLI: `glt inspect <bundle>` and `glt audit <bundle> --perceptual`
   - Review `perceptual_audit.findings` (`WARN` / `ADVISORY`) and `recommended_view_ops[]`. Surface upstream idiom warnings (truncated bar baseline, bimodal dynamite bar, `n < 5` boxplot) explicitly rather than masking them.
2. **Compose Minimal Semantic Operations (`operations[]`) — Never Edit Raw Data Coordinates**:
   - **Base Profiles** (`glt view profiles`): `nature-single`, `nature-double`, `science-col`, `pov-minimal`, `colorblind-safe`, `slide-spotlight`, `grayscale-print`, `supplement-annotated`.
   - **Visual Hierarchy & Chrome**: `style_chrome` (`panel_bg_fill: "#FFFFFF"`, `frame_mode: "l_axes"`, `minor_grid: "hide"`, `axis_color: "#334155"`, `axis_stroke_width`, `grid_opacity`).
   - **Color, Accessibility & Dual Channel**: `remap_palette` (`okabe-ito`, `viridis`, `cividis`, `puor-safe`, `grayscale`, or explicit `mapping` dict — atomically syncs marks + legends); `encode_dual_channel` (`channels: ["dasharray", "hollow_marks"]`).
   - **Salience & Direct Labeling**: `spotlight_entities` (`background_mode: "desaturate"` via SVG filter preserves exact color tokens); `direct_label_groups` (`align_rail: true`); `annotate_entities`, `annotate_outliers`, `add_inset_zoom`, `dock_legend`, `resize_points`.
   - **Typography & Collision Solving**: `set_canvas_physical_size`, `set_typography` (`target_physical_pt`, `tabular_nums: true`, `italicize_entities_by_role`), `wrap_text`, `avoid_label_collisions` (`mode: "rail" | "radial"`), `translate_label`.
3. **Compile & Dual-Verify (Mathematical Fidelity + Perceptual Gain)**:
   - Compile via `gloss_compile_view` (`glt view compile <bundle> ...`), which runs `verify_view` automatically and rejects geometry drift (`max_affine_residual_pt > 0.05 pt`) or desynchronized legend swatches.
   - Verify perceptual improvement against the compiled SVG via `glt audit <bundle> --perceptual --derived-svg <derived.svg>` and optional Chromium rendering checks via `glt view check-visual <derived.svg>`.
   - Respect gated operations: never pass `authorize_gates` (`axis_domain_clip`, `subset_visibility`, `label_text_override`) without explicit user confirmation.
4. **Present Before/After Comparison & Persist Replayable Specs**:
   - In Canvas (`glt open` / `.gloss.html`), guide users to compare original vs. compiled view with the built-in Curtain Diff (`⇆ 对比原图`).
   - When upstream data updates to `<figure>_v2.gloss/`, replay saved specs via `gloss_replay_view` (`glt view replay <spec.json> --on <v2.gloss>`).
