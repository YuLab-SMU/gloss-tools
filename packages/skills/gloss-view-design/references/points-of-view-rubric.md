# *Points of View* Visual Critique & Redesign Rubric

Operationalized from the *Nature Methods: Points of View* series (Bang Wong, Martin Krzywinski, Nils Gehlenborg, Alberto Cairo et al.) for constraint-safe `.gloss.view` compilation.

---

## 1. Objective & Audience First (*The design process*, *Storytelling*, *The overview figure*)

Before writing `operations[]`, classify the target outlet and match visual density accordingly:

| Target Outlet | Primary Goal | Recommended Base Profile + Key PoV Adjustments |
| :--- | :--- | :--- |
| **Main Manuscript (Single / Double Column)** | Instant decoding of one focal claim at print scale (89 / 183 mm) | `nature-single` / `nature-double` / `pov-minimal`: white background, L-axes, subtle/hidden minor grids, Okabe-Ito or 1-accent + gray, direct group labels |
| **Talk / Group Meeting Slide** | 5-second comprehension from the back of the room | `slide-spotlight`: enlarged typography & marks, desaturated neutral-gray background context, high-contrast focal callouts |
| **Supplementary / Reviewer Detail** | Complete sample identifiability & outlier transparency | `supplement-annotated`: Okabe-Ito palette, rail-aligned outlier entity callouts, optional `add_inset_zoom` on dense clusters |
| **Grayscale / Print-Safe Copy** | Unambiguous decoding without hue | `grayscale-print`: perceptual luminance ramp + `encode_dual_channel` (`dasharray` + `hollow_marks`) |

---

## 2. Salience-to-Relevance Alignment (*Salience*, *Salience to relevance*, *Simplify to clarify*)

Enforce strict visual ink hierarchy — **Data Marks > Focal Callouts > Axes & Labels > Gridlines & Frames**:
- **Eliminate non-data ink first**: Strip gray panel backgrounds (`#EBEBEB` → `#FFFFFF`), hide minor gridlines (`minor_grid: "hide"`), remove redundant top/right box spines (`frame_mode: "l_axes"`), and soften black axis chrome to calm slate (`#334155`).
- **Desaturate context instead of deleting data**: Use `spotlight_entities` / `spotlight_groups` with `background_mode: "desaturate"` so non-focal groups drop to neutral cool gray while preserving the full statistical denominator (`n_total`).
- **One focal accent beats six competing hues**: If the story is *"Group A diverges from controls"*, highlight Group A in one saturated colorblind-safe hue and render background controls in neutral gray.

---

## 3. Color & Encoding Discipline (*Color coding*, *Color blindness*, *Avoiding color*, *Mapping quantitative data to color*)

Check `glt audit --perceptual` findings and apply exact fixes:

| Finding Code | Root Perceptual Flaw | Safe Remediation |
| :--- | :--- | :--- |
| `PERCEPTUAL_CVD_COLLISION` | Red/green or low-ΔE categorical pair collapses under Deuteranopia / Protanopia | `remap_palette` → `okabe-ito` (discrete) + verify `min_cvd_delta_e >= 18` |
| `PERCEPTUAL_GRAYSCALE_COLLAPSE` | Equal-luminance categories merge in B&W print | `encode_dual_channel` (`dasharray`, `hollow_marks`) |
| `PERCEPTUAL_DIVERGING_ASYMMETRY` | Signed data (`log2FC`, z-score) uses unidirectional or off-zero color scale | `remap_palette` → `puor-safe` (zero-centered diverging) |
| `PERCEPTUAL_NON_MONOTONIC_RAMP` | Rainbow/jet luminance reversals invent false visual boundaries | `remap_palette` → `viridis`, `cividis`, or `magma` |
| `PERCEPTUAL_COLOR_OVERLOAD` | `> 7` discrete hues overload working memory | Spotlight top 2–3 focal groups + gray context, or use Canvas `Unentangle` small multiples |

---

## 4. Idiom & Statistical Visual Honesty (*Bar charts and box plots*, *Plotting symbols*, *Heat maps*)

Never treat clean styling as a cover-up for a misleading chart idiom — surface upstream fixes loudly:
- **Dynamite plots (`PERCEPTUAL_DYNAMITE_DISTRIBUTION_LOSS`) & Small-n Boxplots (`PERCEPTUAL_SMALL_N_BOXPLOT`)**: Bars with error bars hide bimodality, skewness, and sample size; boxplots are degenerate for `n < 5`. Report raw quantiles from `.gloss/tables/` and recommend box/violin + raw points in upstream script.
- **Truncated zero baselines (`PERCEPTUAL_TRUNCATED_BAR_BASELINE`)**: Bar/area lengths visually encode ratios from zero; never hide a truncated baseline. Recommend restoring `0` or switching to a dot/interval plot.
- **Opaque scatter overplotting (`PERCEPTUAL_OPAQUE_OVERPLOTTING`)**: Solid filled circles conceal cluster density. Switch to hollow open rings (`encode_dual_channel` with `channels: ["hollow_marks"]`) or pair with `add_inset_zoom`.
- **Heatmap range compression (`PERCEPTUAL_HEATMAP_RANGE_CRUSH`)**: Color encodes global pattern poorly when 95% of cells sit in <20% of the scale. Recommend quantile capping (disclosed in legend) and pair with `ParallelProfileCard` in Living Canvas for quantitative row/sample comparison.

---

## 5. Layout, Gestalt & Typography (*Gestalt principles*, *Negative space*, *Typography*, *Labels and callouts*, *Arrows*)

- **Proximity over eye ping-pong**: For `2..5` curves or clearly separated clusters, run `direct_label_groups` (`align_rail: true`) to place color-matched labels right beside the data instead of forcing readers to bounce to a distant legend.
- **Rail-aligned callouts & quiet leaders**: Prefer `avoid_label_collisions` with `mode: "rail"` so labels line up along crisp vertical/horizontal margins with thin (`0.6 pt`), non-crossing leader lines rather than chaotic radial starbursts.
- **Biological typography**: Enforce clean sans-serif hierarchy (6–8.5 pt print, 14–18 pt slides), `tabular_nums: true` for vertically aligned tick/table digits, and `italicize_entities_by_role: ["gene_symbol", "species"]` for proper biological italics without changing underlying text truth.
- **Negative space**: Preserve generous margins and uncluttered panels; verify zero clipping and zero text collisions via `glt view check-visual`.
