#!/usr/bin/env python3
"""Reproducible Everyday Showcase for gloss-tools: The 56-Coffee-Shop Promo Mystery.

Story in one sentence (zero domain jargon):
  56 specialty coffee shops ran a monthly review; most shops running a Half-Price Latte Promo
  saw customer ratings jump +18%..+30%, EXCEPT 4 high-budget shops (`S47..S50`) whose ratings
  crashed -36%..-49%! Meanwhile 6 newly opened shops were filtered pre-plot and 2 hyper-performing
  champion shops (`S25, S26` at +54.5%, +51.8%) were silently clipped off the top of the chart by `ylim`.

Demonstrates both Hero Loops end-to-end:
  1. Hero Loop 1 — Crystallization Investigation & Mandatory Data Reverification:
     - Indexes cross-figure entity graph (`.gloss-project.json`) across 5 store figures
     - Decodes bottom-right promo-crash region -> `S47, S48, S49, S50`
     - Attaches `local_field` operations Slack/memo note & `public_world` retail benchmark report
     - Deterministically REFUTES the rumored `Hub_B` milk-truck delay confounder (`HYP-HUB-B`),
       SUPPORTS peak-hour `Wait_Mins` / `Staff_Shortage` overload in `fig3_ops_heatmap.gloss` (`HYP-WAIT-OVERLOAD`),
       and honestly flags `app_crash_rate` as `unmeasured` (`HYP-APP-CRASH`)
     - Commits human rulings & spawns stratified verification crystal `fig2b_wait_split.gloss`
  2. Hero Loop 2 — One-Crystal-Multi-View Styling, Replay, Caption Audit & Living Unit:
     - Compiles `nature-single`, `colorblind-safe`, `slide-spotlight`, and `supplement-annotated`
       views with mathematical fidelity receipts (`max_affine_residual_pt == 0.0`)
     - Replays `nature-single` onto next-month cohort `fig2_store_promo_v2.gloss` (+8 stores)
     - Audits report caption claims catching `n=50 vs 48` OOB drop & `SD vs SE` error-bar bug
     - Exports self-contained `fig2_store_promo.gloss.html` Living Research Unit and round-trip verifies SHA-256.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))

from gloss_tools import (  # noqa: E402
    GlossBundle,
    accrete_context,
    add_evidence,
    audit_bundle,
    build_project_index,
    compile_view,
    drive_workbench,
    export_living_unit,
    focus_decode,
    inspect_bundle,
    lookup_project_entities,
    mount_ai_ui,
    record_decision,
    replay_view,
    upsert_hypothesis,
)

GLOSS_R_REPO = Path(os.environ.get("GLOSS_R_PATH", REPO_ROOT.parent / "gloss"))
WORK_OUT = REPO_ROOT / "showcase" / "output"


R_GENERATOR_SCRIPT = r"""
args <- commandArgs(trailingOnly = TRUE)
out_dir <- args[[1]]
gloss_repo <- args[[2]]

suppressPackageStartupMessages({
  if (dir.exists(gloss_repo) && requireNamespace("pkgload", quietly = TRUE)) {
    pkgload::load_all(gloss_repo, quiet = TRUE)
  } else {
    library(gloss)
  }
  library(ggplot2)
  library(patchwork)
  library(ComplexHeatmap)
  library(grid)
})

set.seed(20261127)
dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
src_dir <- file.path(out_dir, "context", "r_scripts")
dir.create(src_dir, recursive = TRUE, showWarnings = FALSE)

# 1. All 56 coffee shops: 6 opened < 30 days ago -> 50 established shops in monthly review
store_ids_all <- sprintf("S%02d", 1:56)
stores_all <- data.frame(
  store_id = store_ids_all,
  campaign = c(rep("Regular", 24), rep("Promo", 26), rep("Promo", 6)),
  supply_hub = sample(c("Hub_A", "Hub_B", "Hub_C"), 56, replace = TRUE, prob = c(0.35, 0.40, 0.25)),
  open_days = c(sample(45:320, 50, replace = TRUE), c(9, 14, 18, 21, 12, 25)),
  stringsAsFactors = FALSE
)
# 4 Promo crasher shops (S47..S50) span ALL THREE hubs (NOT concentrated in Hub_B!)
stores_all$supply_hub[47:50] <- c("Hub_A", "Hub_B", "Hub_B", "Hub_C")
# Put 12 normal happy Promo shops in Hub_B so Hub_B milk-delay rumor is deterministically refuted
stores_all$supply_hub[27:38] <- "Hub_B"

stores_eval <- subset(stores_all, open_days >= 30)
n <- nrow(stores_eval) # 50

stores_eval$delivery_delay_min <- round(rnorm(n, mean = ifelse(stores_eval$supply_hub == "Hub_B", 6.5, 4.0), sd = 2.0), 1)
stores_eval$milk_freshness <- round(runif(n, 88, 99), 1)
stores_eval$promo_budget_k <- round(runif(n, 12, 48), 1)

# Rating change (%):
# - Regular shops (S01..S24): steady around -1.5% (tight range [-7.5, +4.5] so zero false outliers)
# - Promo happy shops (S27..S46): strong gain +17%..+28%
# - Promo champion shops (S25, S26): +54.5% & +51.8% -> silently dropped OOB by ylim(-55, 45)!
# - Promo crasher shops (S47..S50): -38.4%, -44.2%, -35.9%, -48.6% despite highest promo spend!
rating <- numeric(n)
rating[1:24] <- round(seq(-6.5, 4.2, length.out = 24)[sample(24)], 2)
rating[27:46] <- round(seq(16.8, 27.6, length.out = 20)[sample(20)], 2)
rating[25:26] <- c(54.5, 51.8) # Clipped off top by scale_y_continuous(limits = c(-55, 45))
rating[47:50] <- c(-38.4, -44.2, -35.9, -48.6)
stores_eval$promo_budget_k[47:50] <- c(46.5, 50.2, 44.8, 53.4)
stores_eval$rating_change_pct <- rating
stores_eval$outlier_label <- ifelse(stores_eval$store_id %in% c("S47", "S48", "S49", "S50"), stores_eval$store_id, "")

# Figure 1: Cold-Chain Delivery Delay vs Milk Freshness QC across Supply Hubs
p1 <- ggplot(stores_eval, aes(x = delivery_delay_min, y = milk_freshness, colour = supply_hub)) +
  geom_point(size = 2.5) +
  labs(
    title = "Supply Hub QC: Delivery Delay vs Milk Freshness Score",
    x = "Morning Truck Delay (mins)",
    y = "Milk Freshness QC Score"
  ) +
  theme_bw(base_size = 10)

code_f1 <- file.path(src_dir, "fig1_ggplot_qc.R")
writeLines(c(
  "p1 <- ggplot(stores_eval, aes(x = delivery_delay_min, y = milk_freshness, colour = supply_hub)) +",
  "  geom_point(size = 2.5) + theme_bw(base_size = 10)",
  "cap1 <- gloss(p1, entities = c(subject = 'store_id'), upstream = list(data = stores_all, note = 'open_days >= 30'))"
), code_f1)
cap1 <- gloss(
  p1,
  sources = list(code = code_f1),
  width = 6.5, height = 4.5,
  entities = c(subject = "store_id"),
  upstream = list(data = stores_all, note = "open_days >= 30"),
  preview = FALSE
)
gl_asset_bundle(cap1, path = file.path(out_dir, "fig1_delivery_qc.gloss"), overwrite = TRUE)

# Figure 2 (Hero): Promo Spend vs Customer Rating Change + Mean/SE Errorbars + OOB y-limits
p2 <- ggplot(stores_eval, aes(x = promo_budget_k, y = rating_change_pct, colour = campaign)) +
  geom_hline(yintercept = 0, linetype = "dashed", colour = "#666666") +
  geom_point(size = 2.5) +
  geom_text(aes(label = outlier_label), nudge_y = 3.0, size = 2.9, show.legend = FALSE) +
  stat_summary(aes(group = campaign), fun.data = mean_se, geom = "errorbar", width = 1.6) +
  scale_y_continuous(limits = c(-55, 45)) +
  labs(
    title = "Half-Price Coffee Promo: Budget Spend vs Customer Rating Change",
    x = "Monthly Promo Spend ($k)",
    y = "Customer Rating Change (%)"
  ) +
  theme_bw(base_size = 10)

code_f2 <- file.path(src_dir, "fig2_ggplot_promo.R")
writeLines(c(
  "p2 <- ggplot(stores_eval, aes(x = promo_budget_k, y = rating_change_pct, colour = campaign)) +",
  "  geom_hline(yintercept = 0, linetype = 'dashed') + geom_point(size = 2.5) +",
  "  geom_text(aes(label = outlier_label), nudge_y = 3.0) +",
  "  stat_summary(aes(group = campaign), fun.data = mean_se, geom = 'errorbar', width = 1.6) +",
  "  scale_y_continuous(limits = c(-55, 45)) # silently drops S25 (+54.5) & S26 (+51.8)"
), code_f2)
cap2 <- gloss(
  p2,
  sources = list(code = code_f2),
  width = 7.0, height = 4.8,
  entities = c(subject = "store_id"),
  upstream = list(data = stores_all, note = "open_days >= 30"),
  preview = FALSE
)
gl_asset_bundle(cap2, path = file.path(out_dir, "fig2_store_promo.gloss"), overwrite = TRUE)

# Figure 3: Store Operations Heatmap (8 everyday store metrics x 50 shops)
metrics <- c(
  "Wait_Mins", "Staff_Shortage", "Order_Surge", "Cup_Stockout",
  "Machine_Issue", "Bean_Score", "Rider_Delay", "Clean_Score"
)
mat <- matrix(round(rnorm(length(metrics) * n, 0, 0.70), 3), nrow = length(metrics), ncol = n,
              dimnames = list(metrics, stores_eval$store_id))
# S47..S50 suffered severe peak-hour queue overload & barista shortage during the half-price rush!
mat[c("Wait_Mins", "Staff_Shortage", "Order_Surge"), c("S47", "S48", "S49", "S50")] <- round(
  matrix(runif(12, 2.65, 3.45), nrow = 3), 3
)

ht <- Heatmap(
  mat,
  name = "ops_z",
  column_title = "Store Daily Operations Z-Score (50 Shops)",
  row_title = "Store Metrics",
  show_column_names = FALSE
)
code_f3 <- file.path(src_dir, "fig3_complex_heatmap.R")
writeLines(c(
  "ht <- ComplexHeatmap::Heatmap(mat, name = 'ops_z',",
  "  column_title = 'Store Daily Operations Z-Score (50 Shops)',",
  "  row_title = 'Store Metrics', show_column_names = FALSE)",
  "cap3 <- gloss(ht, entities = c(feature = 'metric_name', subject = 'store_id'))"
), code_f3)
cap3 <- gloss(
  ht,
  sources = list(code = code_f3),
  width = 7.5, height = 4.8,
  entities = c(feature = "metric_name", subject = "store_id"),
  preview = FALSE
)
gl_asset_bundle(cap3, path = file.path(out_dir, "fig3_ops_heatmap.gloss"), overwrite = TRUE)

# Figure 2 v2: Next-Month Expansion (+8 shops S57..S64) for View Replay & Lineage Diff
extra <- data.frame(
  store_id = sprintf("S%02d", 57:64),
  campaign = rep(c("Regular", "Promo"), each = 4),
  supply_hub = rep(c("Hub_A", "Hub_C"), 4),
  open_days = sample(60:180, 8),
  delivery_delay_min = round(runif(8, 2, 7), 1),
  milk_freshness = round(runif(8, 90, 98), 1),
  promo_budget_k = round(runif(8, 16, 42), 1),
  rating_change_pct = c(-2.1, 1.4, -0.8, 2.3, 21.5, 24.8, 19.2, 23.1),
  outlier_label = "",
  stringsAsFactors = FALSE
)
stores_v2 <- rbind(stores_eval, extra)
p2_v2 <- ggplot(stores_v2, aes(x = promo_budget_k, y = rating_change_pct, colour = campaign)) +
  geom_hline(yintercept = 0, linetype = "dashed", colour = "#666666") +
  geom_point(size = 2.5) +
  geom_text(aes(label = outlier_label), nudge_y = 3.0, size = 2.9, show.legend = FALSE) +
  stat_summary(aes(group = campaign), fun.data = mean_se, geom = "errorbar", width = 1.6) +
  scale_y_continuous(limits = c(-55, 45)) +
  labs(
    title = "Half-Price Coffee Promo: Budget Spend vs Rating Change (Month 2 Rollout)",
    x = "Monthly Promo Spend ($k)",
    y = "Customer Rating Change (%)"
  ) +
  theme_bw(base_size = 10)

cap2_v2 <- gloss(p2_v2, width = 7.0, height = 4.8, entities = c(subject = "store_id"), parent = cap2, preview = FALSE)
gl_asset_bundle(cap2_v2, path = file.path(out_dir, "fig2_store_promo_v2.gloss"), overwrite = TRUE)

# Spawned Child Figure 2b: Promo Effect Split by Peak-Hour Wait Time (from Figure 3)
stores_eval$queue_status <- ifelse(as.numeric(mat["Wait_Mins", stores_eval$store_id]) > 1.5, "Wait > 25m (Understaffed)", "Wait <= 10m (Normal)")
p2b <- ggplot(stores_eval, aes(x = campaign, y = rating_change_pct, colour = queue_status)) +
  geom_hline(yintercept = 0, linetype = "dashed", colour = "#666666") +
  geom_point(position = position_jitter(width = 0.12, seed = 42), size = 2.5) +
  labs(
    title = "Promo Rating Change Split by Morning Peak Wait Time",
    x = "Store Campaign Group",
    y = "Customer Rating Change (%)"
  ) +
  theme_bw(base_size = 10)

cap2b <- gloss(p2b, width = 6.2, height = 4.5, entities = c(subject = "store_id"), parent = cap2, preview = FALSE)
gl_asset_bundle(cap2b, path = file.path(out_dir, "fig2b_wait_split.gloss"), overwrite = TRUE)

# Figure 4 (`patchwork` Engine): Multi-Subplot Composite (P1 Surge Scatter + P2 Supply-Hub Boxplot & Points, Collected Legend)
stores_eval$wait_z <- as.numeric(mat["Wait_Mins", stores_eval$store_id])
pw_left <- ggplot(stores_eval, aes(x = promo_budget_k, y = wait_z, colour = supply_hub)) +
  geom_point(size = 2.3) +
  labs(title = "A: Promo Spend vs Wait Z", x = "Promo Spend ($k)", y = "Peak Wait Z-Score") +
  theme_bw(base_size = 9.5)
pw_right <- ggplot(stores_eval, aes(x = supply_hub, y = rating_change_pct, colour = supply_hub)) +
  geom_boxplot(outlier.shape = NA, alpha = 0.2, width = 0.52) +
  geom_point(position = position_jitter(width = 0.12, seed = 7), size = 2.1) +
  labs(title = "B: Rating by Supply Hub", x = "Supply Hub", y = "Rating Change (%)") +
  theme_bw(base_size = 9.5)
p4_pw <- (pw_left | pw_right) + plot_layout(guides = "collect")

code_f4 <- file.path(src_dir, "fig4_patchwork_multi.R")
writeLines(c(
  "p4_pw <- (pw_left | pw_right) + patchwork::plot_layout(guides = 'collect')",
  "cap4 <- gloss(p4_pw, entities = c(subject = 'store_id')) # Unified cross-subplot entities & p1/p2 namespaces"
), code_f4)
cap4 <- gloss(
  p4_pw,
  sources = list(code = code_f4),
  width = 8.2, height = 4.3,
  entities = c(subject = "store_id"),
  preview = FALSE
)
gl_asset_bundle(cap4, path = file.path(out_dir, "fig4_patchwork_composite.gloss"), overwrite = TRUE)

# Figure 5 (`base` Engine): Base R Graphics Multi-Panel Display-List Capture (`par(mfrow = c(1, 2))`)
code_f5 <- file.path(src_dir, "fig5_base_graphics.R")
writeLines(c(
  "cap5 <- gloss(function() {",
  "  graphics::par(mfrow = c(1, 2), mar = c(4.2, 4.0, 2.6, 1.0))",
  "  graphics::plot(stores_eval$wait_z, stores_eval$rating_change_pct, pch = 19, col = '#0284c7',",
  "                 main = 'Base R: Wait Z vs Rating', xlab = 'Peak Wait Z', ylab = 'Rating Change (%)')",
  "  graphics::hist(stores_eval$promo_budget_k, breaks = 8, col = '#bae6fd', border = '#0369a1',",
  "                 main = 'Base R: Promo Budget Hist', xlab = 'Budget ($k)')",
  "})"
), code_f5)
cap5 <- gloss(
  function() {
    graphics::par(mfrow = c(1, 2), mar = c(4.2, 4.0, 2.6, 1.0))
    graphics::plot(
      stores_eval$wait_z, stores_eval$rating_change_pct,
      pch = 19, col = "#0284c7",
      main = "Base R: Wait Z vs Rating", xlab = "Peak Wait Z", ylab = "Rating Change (%)"
    )
    graphics::hist(
      stores_eval$promo_budget_k, breaks = 8, col = "#bae6fd", border = "#0369a1",
      main = "Base R: Promo Budget Hist", xlab = "Budget ($k)"
    )
  },
  sources = list(code = code_f5),
  width = 7.6, height = 4.1,
  preview = FALSE
)
gl_asset_bundle(cap5, path = file.path(out_dir, "fig5_base_graphics.gloss"), overwrite = TRUE)

cat(jsonlite::toJSON(list(
  cap1 = cap1$capture_id,
  cap2 = cap2$capture_id,
  cap3 = cap3$capture_id,
  cap4 = cap4$capture_id,
  cap5 = cap5$capture_id,
  cap2_v2 = cap2_v2$capture_id,
  cap2b = cap2b$capture_id
), auto_unbox = TRUE))
"""


def run_showcase(out_dir: Path = WORK_OUT) -> dict:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx_dir = out_dir / "context"
    ctx_dir.mkdir(parents=True, exist_ok=True)

    ops_notes_path = ctx_dir / "ops_weekly_memo.md"
    ops_notes_path.write_text(
        "# 连锁门店周例会纪要 (Operations Weekly Memo)\n"
        "- **Hub_A / Hub_C 配送仓**：早班冷链正常准点。\n"
        "- **Hub_B 异常备忘**：周二早高峰 Hub_B 一辆冷藏车晚点约 15 分钟，群里有人怀疑那 4 家评分暴跌的促销店是不是被 Hub_B 鲜奶配送坑了。\n"
        "- **新店口径说明**：S51..S56 开业未满 30 天（`open_days < 30`），未纳入本月度复盘主图。\n",
        encoding="utf-8",
    )

    r_script_file = ctx_dir / "generate_crystals.R"
    r_script_file.write_text(R_GENERATOR_SCRIPT, encoding="utf-8")
    proc = subprocess.run(
        ["Rscript", str(r_script_file), str(out_dir), str(GLOSS_R_REPO)],
        check=True,
        capture_output=True,
        text=True,
    )
    cap_ids = json.loads(proc.stdout.strip().splitlines()[-1])

    fig1 = out_dir / "fig1_delivery_qc.gloss"
    fig2 = out_dir / "fig2_store_promo.gloss"
    fig3 = out_dir / "fig3_ops_heatmap.gloss"
    fig2_v2 = out_dir / "fig2_store_promo_v2.gloss"
    fig2b = out_dir / "fig2b_wait_split.gloss"

    # -------------------------------------------------------------------------
    # HERO LOOP 1: Everyday Mystery Investigation & Mandatory Data Reverification
    # -------------------------------------------------------------------------
    build_project_index(out_dir)
    ins2 = inspect_bundle(fig2)

    # Bottom-right quadrant of panel P1: high promo_budget_k (right) & crashed rating_change_pct < -30% (bottom in SVG y)
    pan_p1 = ins2["panels"][0]
    pbb = pan_p1["bbox_pt"]
    probe_box = [
        pbb[0] + 0.55 * (pbb[2] - pbb[0]),
        pbb[1] + 0.70 * (pbb[3] - pbb[1]),
        pbb[2],
        pbb[3],
    ]
    probe = focus_decode(
        fig2,
        box=probe_box,
        note="4家高补贴却差评暴跌门店 (S47..S50)",
        save_focus_id="FOC-CRASH-SHOPS",
    )
    outlier_stores = probe["entities"]["store_id"]["values"]
    assert outlier_stores == ["S47", "S48", "S49", "S50"], f"Unexpected stores: {outlier_stores}"

    traj = lookup_project_entities(out_dir, outlier_stores)

    ev_memo = add_evidence(
        fig2,
        domain="local_field",
        category="ops_memo",
        title="周例会群聊记录：怀疑 Hub_B 冷链车晚点拖累好评",
        claim_summary="周二早班 Hub_B 冷藏车晚到 15 分钟，运营群怀疑 S47..S50 差评是 Hub_B 供货问题。",
        source_uri=f"file://{ops_notes_path}#L3",
        anchors={"focus_id": "FOC-CRASH-SHOPS", "entity_ids": outlier_stores},
    )
    ev_report = add_evidence(
        fig2,
        domain="public_world",
        category="industry_report",
        title="连锁餐饮促销复盘基准：爆单期出杯等待超 20 分钟会触发差评反噬",
        claim_summary="当大促带来成倍客流却未同步增配咖啡师排班时，高峰等待超过 20 分钟会导致评分断崖下跌。",
        source_uri="https://retail-bench.example.org/coffee-queue-threshold-2026",
        anchors={"focus_id": "FOC-CRASH-SHOPS", "entity_ids": outlier_stores},
    )

    # Hypothesis 1 (False Rumor / Confounder Trap): Hub_B milk truck delay -> Deterministically REFUTED!
    h1 = upsert_hypothesis(
        fig2,
        hypothesis_id="HYP-HUB-B",
        focus_id="FOC-CRASH-SHOPS",
        statement="假说1（群聊甩锅）：S47..S50 好评暴跌是因为 Hub_B 配送仓冷链晚点导致",
        supporting_evidence_ids=[ev_memo["evidence"]["evidence_id"]],
        check_spec={
            "check_id": "CHK-HUB-B",
            "method": "batch_confounder_check",
            "table_id": "raw",
            "confounder_column": "supply_hub",
            "suspected_value": "Hub_B",
            "outcome_column": "rating_change_pct",
            "focus_entities": outlier_stores,
        },
    )
    assert h1["hypothesis"]["reverification_status"] == "refutes"

    # Hypothesis 2 (True Culprit in Fig 3 Heatmap): Peak Wait_Mins & Staff_Shortage -> Deterministically SUPPORTED!
    h2 = upsert_hypothesis(
        fig2,
        hypothesis_id="HYP-WAIT-OVERLOAD",
        focus_id="FOC-CRASH-SHOPS",
        statement="假说2（跨图真凶）：半价大促打爆单量但未加派人手，早高峰等单超 25 分钟（图3 Wait_Mins）引发差评",
        supporting_evidence_ids=[ev_report["evidence"]["evidence_id"]],
        check_spec={
            "check_id": "CHK-WAIT-FIG3",
            "target_bundle": str(fig3),
            "feature_row": "Wait_Mins",
            "focus_entities": outlier_stores,
            "expect_direction": "higher",
            "min_abs_z": 2.0,
        },
    )
    assert h2["hypothesis"]["reverification_status"] == "supports"

    # Hypothesis 3 (Unmeasured Variable): Mini-program app crash -> Honestly marked UNMEASURED!
    h3 = upsert_hypothesis(
        fig2,
        hypothesis_id="HYP-APP-CRASH",
        focus_id="FOC-CRASH-SHOPS",
        statement="假说3（待补采）：怀疑点单小程序闪退率升高导致差评",
        check_spec={
            "check_id": "CHK-APP",
            "table_id": "raw",
            "metric_column": "app_crash_rate",
            "focus_entities": outlier_stores,
        },
    )
    assert h3["hypothesis"]["reverification_status"] == "unmeasured"

    record_decision(
        fig2,
        target_id="HYP-HUB-B",
        disposition="ruled_out",
        rationale="4家差评店分散在 A/B/C 三仓，且同由 Hub_B 供货的其余十余家促销店好评均大涨，排除冷链背锅。",
        reviewer="ops_lead",
    )
    record_decision(
        fig2,
        target_id="HYP-WAIT-OVERLOAD",
        disposition="spawn_verification",
        rationale="图3 热图证实这4家店早高峰等单与缺人指标全红，已派生按等单时长分层的验证图 fig2b。",
        reviewer="ops_lead",
        spawned_capture_ids=[cap_ids["cap2b"]],
    )

    # -------------------------------------------------------------------------
    # AGENT CRYSTAL ACCRETION (Lv.1 -> Lv.5): Enriching the Bare Seed with Context!
    # -------------------------------------------------------------------------
    # Stage 1: Code & Funnel Self-Inspection Facet tethered to top OOB border
    accrete_context(
        fig2,
        kind="canvas_facet",
        facet_id="FAC-LV1-FUNNEL",
        stage=1,
        epistemic_tag="funnel",
        title="Lv.1 漏斗溯源 · 找回 2 家越界冠军店",
        summary="总表 56 家 -> 绘前剔除 6 家新店；脚本 ylim(-55,45) 悄悄裁掉了 S25(+54.5%) 与 S26(+51.8%)",
        source_uri=f"file://{r_script_file}#L92",
        anchors={"target_region": "top_oob", "entity_ids": ["S25", "S26"]},
        dock_side="top-left",
        added_by="agent:gloss-inspect",
    )

    # Stage 2: Rich Per-Store Dossiers harvested by Agent from CRM & Shift DB
    store_profiles = {
        "S47": ("国贸 CBD 写字楼一店", "42 座 · 早高峰 410 单/小时 · 仅排 2 名咖啡师 · 物业限电无法加机", {"商圈类型": "超甲级写字楼", "早班人手": "2人 (缺口2人)", "平均等杯": "29.5 分钟"}),
        "S48": ("金融街地铁口大店", "38 座 · 半价券核销率 84% · 吧台积压超 65 杯", {"商圈类型": "地铁枢纽+办公", "早班人手": "2人 (缺口2人)", "平均等杯": "31.2 分钟"}),
        "S49": ("科技园研发大厦店", "50 座 · 9:00 集中拼单潮 · 取餐台拥堵引发集中退单", {"商圈类型": "科技园区", "早班人手": "3人 (缺口2人)", "平均等杯": "27.8 分钟"}),
        "S50": ("陆家嘴环球中心店", "46 座 · 补贴投入最高($53.4k) · 一星差评 88% 提及『等太久迟到』", {"商圈类型": "核心CBD", "早班人手": "2人 (缺口3人)", "平均等杯": "33.0 分钟"}),
        "S25": ("大学城东门快取店 (被裁冠军)", "无堂食快取窗 · 92% 提前预点单 · 到店即取零排队", {"商圈类型": "高校快取", "早班人手": "3人 (充足)", "平均等杯": "3.2 分钟"}),
        "S26": ("社区花园街边店 (被裁冠军)", "客流平缓分散在全天 · 熟客复购率第一", {"商圈类型": "社区店", "早班人手": "2人 (充足)", "平均等杯": "4.5 分钟"}),
    }
    for sid, (stitle, ssum, sattrs) in store_profiles.items():
        accrete_context(
            fig2,
            kind="entity_dossier",
            stage=2,
            epistemic_tag="context",
            entity_id=sid,
            title=stitle,
            summary=ssum,
            attributes=sattrs,
            source_uri="local://crm/store_profiles_2026Q4.csv",
            added_by="agent:context-harvester",
        )

    accrete_context(
        fig2,
        kind="canvas_facet",
        facet_id="FAC-LV2-DOSSIER",
        stage=2,
        epistemic_tag="context",
        title="Lv.2 门店档案挂载 · 全部为 CBD 写字楼早高峰大店",
        summary="Agent 已挂载 CRM 与排班表：S47..S50 均为写字楼集中打卡店，悬停散点可查看四层门店全息卡",
        source_uri="local://crm/store_profiles_2026Q4.csv",
        anchors={"entity_ids": outlier_stores},
        dock_side="bottom-left",
        added_by="agent:context-harvester",
    )

    # Stage 3: Refuted Rumor Shield Facet
    accrete_context(
        fig2,
        kind="canvas_facet",
        facet_id="FAC-LV3-REFUTE",
        stage=3,
        epistemic_tag="refutes",
        title="Lv.3 已证伪甩锅 · 排除 Hub_B 冷链晚点",
        summary="周会怀疑 B 仓鲜奶晚到，Agent 回验底层表证伪：4店跨 A/B/C 三仓，其余 12 家 B 仓促销店均大涨",
        source_uri=f"file://{ops_notes_path}#L3",
        anchors={"entity_ids": outlier_stores},
        dock_side="left-mid",
        added_by="agent:gloss-investigate",
    )

    # Stage 4: Cross-Figure Verified Culprit Facet
    accrete_context(
        fig2,
        kind="canvas_facet",
        facet_id="FAC-LV4-SUPPORT",
        stage=4,
        epistemic_tag="supports",
        title="Lv.4 跨图实锤真凶 · 半价爆单缺人 (等杯>28分钟)",
        summary="穿透图3运营热图实锤：Wait_Mins(z=+3.70) 与 Staff_Shortage 爆表 -> 点击联动查看派生图 fig2b",
        source_uri="gloss://fig3_ops_heatmap/matrix_ops_z#Wait_Mins",
        anchors={"entity_ids": outlier_stores, "linked_figure": "fig2b_wait_split"},
        dock_side="bottom-mid",
        added_by="agent:gloss-investigate",
    )

    # Stage 5: Publication & Caption Audit Facet
    accrete_context(
        fig2,
        kind="canvas_facet",
        facet_id="FAC-LV5-AUDIT",
        stage=5,
        epistemic_tag="view",
        title="Lv.5 出版定稿 · 4套保真视图 + 2处文案勘误",
        summary="已生成色盲安全/单栏汇报版 (数据点残差 0.000pt)，并拦截图注『n=50 vs 48』『SD vs SE』两处笔误",
        source_uri="gloss://fig2_store_promo.view/receipts",
        anchors={"target_region": "legend"},
        dock_side="top-right",
        added_by="agent:gloss-audit-report",
    )

    # Record multi-step Agent MCP operating log so Workbench shows full Agent telemetry
    for step_msg, tool_h in [
        ("读取 fig2_store_promo 晶核摘要：捕获 6 家绘前过滤新店 + 2 家纵轴越界冠军店 (S25, S26)", "gloss_inspect"),
        ("解码右下角异常区 FOC-CRASH-SHOPS -> 锁定门店 S47, S48, S49, S50", "gloss_focus_probe"),
        ("从 CRM 门店表与排班库提取 6 家重点门店画像并依附至晶核 (Lv.2)", "gloss_accrete_context"),
        ("回验周例会『Hub_B 冷链晚点』假说 -> 跨 3 仓分布，自动证伪 (REFUTES, Lv.3)", "gloss_work_ledger"),
        ("穿透 fig3_ops_heatmap 核查 Wait_Mins & Staff_Shortage -> 实锤爆单缺人 (SUPPORTS, Lv.4)", "gloss_project_graph"),
        ("编译 4 套零失真出版视图并完成汇报图注对账 (Lv.5)", "gloss_compile_view"),
    ]:
        drive_workbench(
            fig2,
            command={"growth_stage": 5, "selected_entities": outlier_stores, "tool_hint": tool_h, "message": step_msg},
            agent_name="claude-sonnet · gloss-mcp",
        )

    # -------------------------------------------------------------------------
    # GENERATIVE AI-UI MOUNTING (`gloss_mount_ui`): Bespoke Views & Controls per Figure!
    # -------------------------------------------------------------------------
    # Pre-extract Wait_Mins & Staff_Shortage map from fig3 so fig2's AI-UI widget can cross-plot queue vs rating
    b3_tmp = GlossBundle(fig3)
    _, m3_rows = b3_tmp.load_table("matrix_ops_z") or ([], [])
    wait_by_store = next((r for r in m3_rows if r.get("row_label") == "Wait_Mins"), {})
    staff_by_store = next((r for r in m3_rows if r.get("row_label") == "Staff_Shortage"), {})
    wait_json = json.dumps({k: float(v) for k, v in wait_by_store.items() if k.startswith("S")})
    staff_json = json.dumps({k: float(v) for k, v in staff_by_store.items() if k.startswith("S")})

    mount_ai_ui(
        fig2,
        controls=[
            {
                "control_id": "CTRL-PROMO-COHORTS",
                "type": "quick_spotlight_buttons",
                "label": "快速定位重点门店群 (Cohort Quick-Select)",
                "items": [
                    {"label": "4家高补贴差评店 (S47..S50)", "entities": ["S47", "S48", "S49", "S50"]},
                    {"label": "2家被裁冠军店 (S25, S26)", "entities": ["S25", "S26"]},
                ],
            },
            {
                "control_id": "CTRL-SUPPLY-HUB",
                "type": "entity_filter_chips",
                "label": "按冷链配送仓透视 (检验 Hub_B 甩锅假说)",
                "column": "supply_hub",
            },
        ],
        views=[
            {
                "view_id": "VIEW-QUEUE-ATTRIBUTION",
                "type": "reactive_html",
                "slot": "bottom",
                "title": "AI-UI · 等杯时长 vs 评分归因图",
                "html": (
                    "<div style='display:grid;grid-template-columns:1.15fr 1fr;gap:10px;align-items:center;height:152px;'>"
                    "  <div id='q-plot' style='min-width:0;height:148px;'></div>"
                    "  <div id='q-card' style='min-width:0;padding:8px 10px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);height:144px;overflow:auto;'></div>"
                    "</div>"
                ),
                "js": (
                    f"var WAIT={wait_json}, STAFF={staff_json};\n"
                    "glossUI.onUpdate(function(st){\n"
                    "  var raw=(st.tables&&st.tables.raw)||[];\n"
                    "  var sel={}; (st.selectedEntities||[]).forEach(function(e){sel[e]=true;});\n"
                    "  var foc=st.hoveredEntity||(st.selectedEntities&&st.selectedEntities[0])||'S48';\n"
                    "  var w=360,h=142,px0=38,px1=346,py0=14,py1=120;\n"
                    "  var circles=raw.map(function(r){\n"
                    "    var sid=r.store_id, wz=WAIT[sid]||0, ry=parseFloat(r.rating_change_pct)||0;\n"
                    "    var cx=px0+((wz+2.2)/6.0)*(px1-px0), cy=py1-((ry+55)/115)*(py1-py0);\n"
                    "    var isHot=(st.hoveredEntity===sid), isSel=Boolean(sel[sid]);\n"
                    "    var col=r.campaign==='Promo'?(wz>2?'#dc2626':'#0284c7'):'#94a3b8';\n"
                    "    var rad=isHot?6.2:(isSel?4.8:3.1), op=(Object.keys(sel).length&&!isSel&&!isHot)?0.25:0.92;\n"
                    "    return '<circle data-sid=\"'+sid+'\" cx=\"'+cx.toFixed(1)+'\" cy=\"'+cy.toFixed(1)+'\" r=\"'+rad+'\" fill=\"'+col+'\" fill-opacity=\"'+op+'\" stroke=\"'+(isHot?'#0f172a':'none')+'\" stroke-width=\"1.5\" style=\"cursor:pointer;\"/>';\n"
                    "  }).join('');\n"
                    "  document.getElementById('q-plot').innerHTML='<svg viewBox=\"0 0 '+w+' '+h+'\" style=\"width:100%;height:100%;\">'+\n"
                    "    '<line x1=\"'+px0+'\" y1=\"'+py1+'\" x2=\"'+px1+'\" y2=\"'+py1+'\" stroke=\"var(--border)\"/>'+\n"
                    "    '<line x1=\"'+(px0+(4.2/6.0)*(px1-px0)).toFixed(1)+'\" y1=\"'+py0+'\" x2=\"'+(px0+(4.2/6.0)*(px1-px0)).toFixed(1)+'\" y2=\"'+py1+'\" stroke=\"#dc2626\" stroke-dasharray=\"3,2\" stroke-width=\"0.9\"/>'+\n"
                    "    '<text x=\"190\" y=\"137\" text-anchor=\"middle\" font-size=\"9.5\" fill=\"var(--muted)\">图3 早高峰等单 Z-Score (Wait_Mins) → 红线右侧为排队崩溃区</text>'+\n"
                    "    circles+'</svg>';\n"
                    "  document.querySelectorAll('[data-sid]').forEach(function(c){\n"
                    "    var s=c.getAttribute('data-sid');\n"
                    "    c.onmouseenter=function(){glossUI.hoverEntity(s);};\n"
                    "    c.onmouseleave=function(){glossUI.hoverEntity(null);};\n"
                    "    c.onclick=function(){glossUI.selectEntities([s]);};\n"
                    "  });\n"
                    "  var row=raw.filter(function(r){return r.store_id===foc;})[0]||{};\n"
                    "  var dos=((st.dossiers||{})[foc]||[])[0];\n"
                    "  document.getElementById('q-card').innerHTML='<div style=\"display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;\"><strong>'+foc+(dos?' · '+dos.title:'')+'</strong><span style=\"font-size:10px;color:var(--accent);\">双向联动中</span></div>'+\n"
                    "    '<div style=\"font-size:11px;line-height:1.45;color:var(--muted);\">补贴投入: <b>$'+(row.promo_budget_k||'—')+'k</b> · 评分变化: <b>'+(row.rating_change_pct||'—')+'%</b><br/>配送仓: <b>'+(row.supply_hub||'—')+'</b> · 早高峰等单Z: <b style=\"color:'+((WAIT[foc]||0)>2?'var(--red)':'var(--text)')+'\">'+(WAIT[foc]!==undefined?WAIT[foc].toFixed(2):'—')+'σ</b> · 缺人Z: <b>'+(STAFF[foc]!==undefined?STAFF[foc].toFixed(2):'—')+'σ</b></div>'+\n"
                    "    (dos?'<div style=\"margin-top:5px;padding-top:4px;border-top:1px dashed var(--border);font-size:10.5px;\">'+dos.summary+'</div>':'');\n"
                    "});"
                ),
            },
            {
                "view_id": "VIEW-PROMO-DOSSIERS",
                "type": "dossier_deck",
                "slot": "bottom",
                "title": "门店全息档案卡 (Dossiers)",
            },
            {
                "view_id": "VIEW-PROMO-FACETS",
                "type": "facet_stream",
                "slot": "bottom",
                "title": "晶核五层背景流 (Context)",
            },
        ],
        layout={"bottom_dock_open": True, "active_bottom_view": "VIEW-QUEUE-ATTRIBUTION"},
        replace=True,
    )

    mount_ai_ui(
        fig3,
        controls=[
            {
                "control_id": "CTRL-HM-CLADE-CUT",
                "type": "cluster_cut_slider",
                "axis": "col",
                "default": 5.0,
                "label": "门店树状图切片高度 (Column Clade Slicer)",
            },
            {
                "control_id": "CTRL-WAIT-THRESH",
                "type": "metric_threshold_slider",
                "feature_row": "Wait_Mins",
                "min": -1.5,
                "max": 3.3,
                "step": 0.2,
                "default": 2.0,
                "direction": "above",
                "label": "按早高峰等单阈值筛店 (Wait_Mins ≥ θ)",
            },
        ],
        views=[
            {
                "view_id": "VIEW-HM-FINGERPRINT",
                "type": "reactive_html",
                "slot": "bottom",
                "title": "AI-UI · 8维运营瓶颈指纹条",
                "html": "<div id='hm-fp'></div>",
                "js": (
                    "glossUI.onUpdate(function(st){\n"
                    "  var m=(st.tables&&st.tables.matrix_ops_z)||[];\n"
                    "  var targets=st.hoveredEntity?[st.hoveredEntity]:(st.selectedEntities&&st.selectedEntities.length?st.selectedEntities:['S47','S48','S49','S50']);\n"
                    "  var label=st.hoveredEntity?('悬停门店 '+st.hoveredEntity):('当前选中门店群 ('+targets.length+'家: '+targets.slice(0,4).join(', ')+')');\n"
                    "  var bars=m.map(function(r){\n"
                    "    var vals=targets.map(function(t){return parseFloat(r[t]);}).filter(isFinite);\n"
                    "    var mn=vals.length?vals.reduce(function(a,b){return a+b;},0)/vals.length:0;\n"
                    "    var pct=Math.min(50,Math.abs(mn)/3.6*50), left=mn>=0?50:(50-pct);\n"
                    "    var col=mn>=2?'var(--red)':(mn<=-1.5?'var(--accent)':'#64748b');\n"
                    "    var activeRow=(st.hoveredFeature===r.row_label||st.selectedFeature===r.row_label);\n"
                    "    return '<div data-rf=\"'+r.row_label+'\" style=\"min-width:0;padding:5px 8px;border-radius:5px;border:1px solid '+(activeRow?'var(--accent)':'var(--border)')+';background:var(--subtle);cursor:pointer;\">'+\n"
                    "      '<div style=\"display:flex;justify-content:space-between;align-items:center;gap:6px;font-size:11px;margin-bottom:4px;\"><b style=\"overflow:hidden;text-overflow:ellipsis;white-space:nowrap;\">'+r.row_label+'</b><span style=\"font-family:monospace;color:'+col+';font-weight:700;flex-shrink:0;\">'+(mn>=0?'+':'')+mn.toFixed(2)+'σ</span></div>'+\n"
                    "      '<div style=\"position:relative;height:7px;background:var(--border);border-radius:99px;overflow:hidden;\"><div style=\"position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--muted);\"></div><div style=\"position:absolute;left:'+left.toFixed(1)+'%;width:'+pct.toFixed(1)+'%;top:0;bottom:0;background:'+col+';border-radius:99px;\"></div></div></div>';\n"
                    "  }).join('');\n"
                    "  document.getElementById('hm-fp').innerHTML='<div style=\"font-size:11px;font-weight:600;margin-bottom:6px;\">'+label+' — 点击任意指标行可在热图中高亮整行</div><div style=\"display:grid;grid-template-columns:repeat(auto-fill,minmax(175px,1fr));gap:6px;\">'+bars+'</div>';\n"
                    "  document.querySelectorAll('[data-rf]').forEach(function(el){\n"
                    "    var f=el.getAttribute('data-rf');\n"
                    "    el.onmouseenter=function(){glossUI.hoverEntity(st.hoveredEntity,f);};\n"
                    "    el.onmouseleave=function(){glossUI.hoverEntity(null,null);};\n"
                    "    el.onclick=function(){glossUI.spotlightFeature(f);};\n"
                    "  });\n"
                    "});"
                ),
            },
            {
                "view_id": "VIEW-HM-CLUSTERS",
                "type": "cluster_explorer",
                "slot": "bottom",
                "title": "树状图聚类切片器 (Clade Slicer)",
            },
        ],
        layout={"bottom_dock_open": True, "active_bottom_view": "VIEW-HM-FINGERPRINT"},
        replace=True,
    )

    mount_ai_ui(
        fig1,
        controls=[
            {
                "control_id": "CTRL-QC-HUB",
                "type": "entity_filter_chips",
                "label": "按冷链供货仓分组高亮",
                "column": "supply_hub",
            },
            {
                "control_id": "CTRL-QC-DELAY",
                "type": "metric_threshold_slider",
                "column": "delivery_delay_min",
                "min": 0.0,
                "max": 10.0,
                "step": 0.5,
                "default": 7.0,
                "direction": "above",
                "label": "筛选早班冷链晚点门店 (Delay ≥ θ min)",
            },
        ],
        replace=True,
    )

    build_project_index(out_dir)

    # -------------------------------------------------------------------------
    # HERO LOOP 2: One-Crystal-Multi-View Styling, Replay, Audit & Living Unit
    # -------------------------------------------------------------------------
    v_nat = compile_view(fig2, view_id="nature-single", profile="nature-single")
    v_cb = compile_view(fig2, view_id="colorblind-safe", profile="colorblind-safe")
    v_slide = compile_view(
        fig2,
        view_id="slide-spotlight",
        profile="slide-spotlight",
        operations=[
            {"op": "remap_palette", "palette": "okabe-ito"},
            {"op": "spotlight_entities", "entities": outlier_stores},
            {"op": "add_inset_zoom", "panel_id": "P1", "data_box": [43.0, -52.0, 55.0, -32.0], "dock": "top-right"},
        ],
    )
    v_supp = compile_view(fig2, view_id="supplement-annotated", profile="supplement-annotated")
    assert all(v["ok"] for v in (v_nat, v_cb, v_slide, v_supp))

    v_replayed = replay_view(v_nat["spec_path"], target_bundle=fig2_v2)
    assert v_replayed["ok"] is True

    draft_claims = [
        {
            "id": "claim_rendered_n",
            "statement": "主图展示了全部 n = 50 家开业满30天门店的数据",
            "table": "raw",
            "op": "n_rendered",
            "expected": 50,
            "tol": 0,
        },
        {
            "id": "claim_errorbar_sd",
            "statement": "图中误差棒代表各组均值 +/- 标准差 (mean +/- SD)",
            "op": "errorbar_kind",
            "expected": "sd",
        },
        {
            "id": "claim_regular_n",
            "statement": "日常无补贴对照组共 Regular n = 24 家门店",
            "table": "raw",
            "where": {"campaign": "Regular"},
            "op": "nrow",
            "expected": 24,
            "tol": 0,
        },
    ]
    audit_rep = audit_bundle(fig2, claims=draft_claims)
    audit_v2 = audit_bundle(fig2_v2, parent_bundle=fig2)

    living_res = export_living_unit(fig2, project_dir=out_dir, claims=draft_claims)
    living_bundle = GlossBundle(living_res["output_html"])
    living_audit = audit_bundle(living_bundle)
    assert living_audit["manifest_integrity"]["valid"] is True

    summary = {
        "ok": True,
        "output_dir": str(out_dir),
        "figures_compiled": [fig1.name, fig2.name, fig3.name, fig2_v2.name, fig2b.name],
        "hero_loop_1": {
            "decoded_outliers": outlier_stores,
            "cross_figure_hits_per_outlier": {k: len(traj["trajectories"][k]) for k in outlier_stores},
            "hypotheses": {
                "HYP-HUB-B": h1["hypothesis"]["reverification_status"],
                "HYP-WAIT-OVERLOAD": h2["hypothesis"]["reverification_status"],
                "HYP-APP-CRASH": h3["hypothesis"]["reverification_status"],
            },
            "spawned_verification_capture": cap_ids["cap2b"],
        },
        "hero_loop_2": {
            "compiled_views": [v_nat["view_id"], v_cb["view_id"], v_slide["view_id"], v_supp["view_id"]],
            "max_affine_residual_pt": max(
                v_nat["max_affine_residual_pt"],
                v_cb["max_affine_residual_pt"],
                v_slide["max_affine_residual_pt"],
                v_supp["max_affine_residual_pt"],
            ),
            "replayed_on_v2": v_replayed["ok"],
            "caption_audit_statuses": {c["id"]: c["status"] for c in audit_rep["claim_results"]},
            "v2_lineage_added_subjects": next(
                d["added_n"] for d in audit_v2["lineage_diff"]["entity_diffs"] if d["entity_key"] == "subject::store_id"
            ),
            "living_unit_html": living_res["output_html"],
            "living_unit_roundtrip_sha256_valid": living_audit["manifest_integrity"]["valid"],
        },
    }
    (out_dir / "showcase_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    result = run_showcase()
    print(json.dumps(result, indent=2, ensure_ascii=False))
