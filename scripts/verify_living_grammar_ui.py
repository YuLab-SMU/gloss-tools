#!/usr/bin/env python3
"""Headless Chromium E2E verification for Living Figure Grammar (`gloss-living/v1`),
6 Capability Packs, and 3 Pluggable Surfaces across HCC, H5N1, and IBD `.gloss.html` exports.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
SHOT_DIR = Path(os.environ.get("GLOSS_SHOT_DIR", str(REPO_ROOT / "tmp_shots"))).resolve()
SHOT_DIR.mkdir(parents=True, exist_ok=True)


def run_qa() -> int:
    hcc_html = (REPO_ROOT / "showcase" / "output_hcc_story" / "CancerCell_Revision_HCC_Living_Unit.gloss.html").resolve()
    h5n1_html = (REPO_ROOT / "showcase" / "output_h5n1_story" / "h3_polar_multiring.gloss.html").resolve()
    ibd_html = (REPO_ROOT / "showcase" / "output_ibd_story" / "IBD_AntiTNF_MultiOmics_Living_Unit.gloss.html").resolve()

    errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda err: errors.append(f"PAGEERROR: {err}"))
        page.on("console", lambda msg: errors.append(f"CONSOLE_ERR: {msg.text}") if msg.type == "error" else None)

        # 1. HCC Multi-omics: Manuscript Plate -> Living Legend Spotlight -> Scrolly Story -> Workbench
        page.goto(f"file://{hcc_html}", wait_until="domcontentloaded")
        page.wait_for_selector(".plate-paper", timeout=15000)
        n_panels = page.locator(".plate-panel").count()
        n_ref_chips = page.locator(".gk-ref-chip").count()
        assert n_panels == 4, f"Expected 4 HCC plate panels (A-D), got {n_panels}"
        assert n_ref_chips >= 6, f"Expected >=6 living legend reference chips, got {n_ref_chips}"
        assert page.locator(".gk-epi-node.refutes").count() >= 1, "Refuted hypothesis branch must be visibly preserved!"
        assert page.locator(".gk-epi-node.supports").count() >= 1, "Supported hypothesis branch must be rendered!"
        page.screenshot(path=str(SHOT_DIR / "01_hcc_manuscript_plate.png"), full_page=False)

        # Click @entity(HCC_P19) in Living Legend -> verifies spotlight + focus bar
        page.locator('.gk-ref-chip.entity[data-ref-id="HCC_P19"]').first.click()
        page.wait_for_timeout(250)
        fb_vis = page.locator("#plate-focus-bar").is_visible()
        assert fb_vis, "Living legend click must reveal focus readout bar"
        page.screenshot(path=str(SHOT_DIR / "02_hcc_plate_legend_spotlight.png"), full_page=False)

        # Switch to Scrolly Story surface and advance Step 1 -> Step 2 -> Step 3
        page.locator('[data-surface="scrolly-story"]').click()
        page.wait_for_selector(".story-wrap", timeout=5000)
        assert page.locator(".story-step").count() == 3, "Expected 3 HCC story steps"
        page.locator("#btn-st-next").click()
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOT_DIR / "03_hcc_scrolly_story_step2.png"), full_page=False)

        # Switch to Workbench surface -> verify Context-Rail cards + EntityMetroStrip + Cutoff slider
        page.locator('[data-surface="workbench"]').click()
        page.wait_for_selector("#board-deck .crystal-board", timeout=5000)
        page.wait_for_timeout(340)
        assert page.locator('[data-gk-mark="EpistemicBalanceTree"]').count() >= 1, "Workbench must render EpistemicBalanceTree"
        assert page.locator('[data-gk-mark="EntityMetroStrip"]').count() >= 1, "Workbench must render EntityMetroStrip when entity selected"
        page.screenshot(path=str(SHOT_DIR / "04_hcc_workbench_context_rail.png"), full_page=False)

        # Verify modern frontend toolchain (motion + floating-ui) loaded offline + sliding thumb present
        has_vendor = page.evaluate("() => Boolean(window.__glossVendor && window.__glossVendor.animate && window.__glossVendor.computePosition)")
        assert has_vendor, "Expected tree-shaken motion + @floating-ui/dom vendor in offline .gloss.html"
        assert page.locator("#surface-switch .sliding-thumb").count() == 1, "Expected shared sliding thumb inside #surface-switch"

        # Switch to Figure-Graph surface on HCC -> verify 8 figure nodes, edges, Sign-Flip alerts, and live node dragging
        page.locator('[data-surface="figure-graph"]').click()
        page.wait_for_selector(".fgraph-board", timeout=5000)
        assert page.locator(".fgraph-node").count() == 8, "Expected 8 HCC nodes in figure-graph"
        assert page.locator(".fgraph-edge-pill").count() >= 6, "Expected >=6 cross-figure relation edges in HCC graph"
        if not page.locator('[data-fg-flips-card="1"]').count():
            page.click('[data-rel="alerts"], #btn-rg-alerts-flip')
        assert page.locator('[data-fg-flips-card="1"]').count() == 1, "HCC graph must surface Sign-Flip alerts card"

        # Test #11 Drag Lift + Ghost Placeholder + Live Edge Re-routing on first figure-graph node
        page.wait_for_timeout(350)
        first_node = page.locator(".fgraph-node").first
        nb = first_node.bounding_box()
        assert nb is not None
        page.mouse.move(nb["x"] + 40, nb["y"] + 12)
        page.mouse.down()
        page.mouse.move(nb["x"] + 76, nb["y"] + 34, steps=6)
        assert page.locator(".drag-ghost-slot").count() == 1, "Dragging graph node must show dashed ghost anchor slot!"
        page.mouse.up()
        page.wait_for_timeout(150)
        nb2 = first_node.bounding_box()
        assert nb2 is not None and nb2["x"] > nb["x"] + 15, "Dragged graph node must retain updated coordinates!"
        page.screenshot(path=str(SHOT_DIR / "07_hcc_figure_graph.png"), full_page=False)

        # Click first sign-flip alert row -> must jump directly to Workbench side-by-side 2-figure compare!
        page.locator("[data-fg-flip-idx]").first.click()
        page.wait_for_selector("#board-deck .crystal-board", timeout=5000)
        assert page.locator("#board-deck .crystal-board").count() == 2, "Clicking sign-flip alert must pin both conflicting figures side-by-side!"

        # 2. H5N1 Phylogeny: Manuscript Plate + Offline Comment Receipt Bar + Figure-Graph Stale Hypotheses + Workbench Clade Click
        page.goto(f"file://{h5n1_html}", wait_until="domcontentloaded")
        page.wait_for_selector(".plate-paper", timeout=15000)
        assert page.locator(".plate-panel").count() == 4, "Expected 4 H5N1 plate panels"
        assert page.locator('[data-gk-cut-range="ic50_gate"]').count() == 1, "Expected IC50 CutoffGate slider in Plate"

        # Test offline comment creation directly inside Manuscript Plate -> must show prominent #offline-review-bar!
        page.locator('.plate-panel[data-plate-fig="h1_h5n1_rect_tree"] [data-gloss-role="data_mark"]').first.click(force=True)
        page.wait_for_selector("#btn-cap-comment", timeout=4000)
        page.locator("#btn-cap-comment").click()
        page.wait_for_selector("#inp-cp-body", timeout=4000)
        page.locator("#inp-cp-body").fill("请核对这株哺乳动物分离株的测序覆盖深度")
        page.locator("#btn-cp-save").click()
        page.wait_for_timeout(250)
        assert page.locator("#offline-review-bar").is_visible(), "Offline comment bar must appear immediately in Plate mode!"
        page.screenshot(path=str(SHOT_DIR / "08_h5n1_plate_offline_comment_bar.png"), full_page=False)

        # Switch to Figure-Graph on H5N1 -> verify 5 nodes, v2 lineage edge, and Stale Hypothesis warning!
        page.locator('[data-surface="figure-graph"]').click()
        page.wait_for_selector(".fgraph-board", timeout=5000)
        assert page.locator(".fgraph-node").count() == 5, "Expected 5 H5N1 nodes in figure-graph"
        if not page.locator('[data-fg-stale-card="1"]').count():
            page.click('[data-rel="alerts"], #btn-rg-alerts-stale')
        assert page.locator('[data-fg-stale-card="1"]').count() == 1, "H5N1 graph must surface dual-hash Stale Hypotheses warning!"
        page.screenshot(path=str(SHOT_DIR / "09_h5n1_figure_graph_stale.png"), full_page=False)

        # Switch to Workbench and focus h1_h5n1_rect_tree to test pack-dendro-clade!
        page.locator('[data-surface="workbench"]').click()
        page.wait_for_selector("#board-deck .crystal-board", timeout=5000)
        page.locator('[data-obj-fig="h1_h5n1_rect_tree"]').click()
        page.wait_for_timeout(300)
        tree_dots = page.locator("#gloss-grammar-overlay [data-gk-tree-node]")
        n_dots = tree_dots.count()
        assert n_dots >= 5, f"Expected >=5 interactive dendrogram branch hotspots, got {n_dots}"

        # Click a clade hotspot -> verify CladeHotspots composition bar + GroupContrastCard!
        tree_dots.nth(2).click(force=True)
        page.wait_for_timeout(300)
        assert page.locator('[data-gk-mark="CladeHotspots"]').count() == 1, "Clicking tree node must mount CladeHotspots composition card"
        assert page.locator('[data-gk-mark="GroupContrastCard"], [data-gk-mark="QuantilePin"]').count() >= 1, "Clade selection must mount GroupContrastCard or QuantilePin"
        page.screenshot(path=str(SHOT_DIR / "05_h5n1_workbench_clade_click.png"), full_page=False)

        # 3. IBD Multi-omics: Manuscript Plate in Dark Theme + Figure-Graph expands_to edges
        page.goto(f"file://{ibd_html}", wait_until="domcontentloaded")
        page.wait_for_selector(".plate-paper", timeout=15000)
        assert page.locator(".plate-panel").count() == 4, "Expected 4 IBD plate panels"
        page.locator('[data-surface="figure-graph"]').click()
        page.wait_for_selector(".fgraph-board", timeout=5000)
        assert page.locator(".fgraph-node").count() == 7, "Expected 7 IBD nodes in figure-graph"
        assert page.locator(".fgraph-edge-pill.expands_to").count() >= 2, "IBD graph must show macro->micro expands_to edges!"
        page.screenshot(path=str(SHOT_DIR / "10_ibd_figure_graph_expands.png"), full_page=False)
        page.locator('[data-surface="manuscript-plate"]').click()
        page.wait_for_selector(".plate-paper", timeout=5000)
        page.locator("#btn-theme").click()
        page.wait_for_timeout(200)
        page.screenshot(path=str(SHOT_DIR / "06_ibd_plate_dark_theme.png"), full_page=False)

        browser.close()

    assert not errors, f"Browser console/page errors detected:\n" + "\n".join(errors)
    print(f"ALL CHROMIUM E2E ASSERTIONS PASSED (0 console/page errors)! Screenshots saved to {SHOT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_qa())
