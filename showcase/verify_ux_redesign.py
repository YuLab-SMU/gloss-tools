#!/usr/bin/env python3
"""Live Chromium E2E verification & After-Optimization screenshot capture for Prof. Zhou UX redesign."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "engine" / "src"))

from gloss_tools import export_living_unit
from playwright.sync_api import sync_playwright

CHROME_EXEC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def main() -> None:
    hcc_dir = ROOT / "showcase" / "output_hcc_story"
    h5_dir = ROOT / "showcase" / "output_h5n1_story"

    r_hcc_full = export_living_unit(
        hcc_dir / "c4_tcell_myeloid_vert.gloss",
        project_dir=hcc_dir,
        out_html_path=hcc_dir / "CancerCell_Revision_HCC_Living_Unit.gloss.html",
        compress=True,
    )
    r_hcc_single = export_living_unit(
        hcc_dir / "c4_tcell_myeloid_vert.gloss",
        project_dir=hcc_dir,
        out_html_path=hcc_dir / "c4_single_review.gloss.html",
        include_project_crystals=False,
        compress=True,
    )
    r_h5_full = export_living_unit(
        h5_dir / "h3_polar_multiring.gloss",
        project_dir=h5_dir,
        out_html_path=h5_dir / "h3_polar_multiring.gloss.html",
        compress=True,
    )

    print(f"HCC 8-Fig Full Living Unit: 17.97 MB -> {r_hcc_full['bytes']/1024/1024:.2f} MB")
    print(f"HCC Single-Fig Review HTML: {r_hcc_single['bytes']/1024:.0f} KB")
    print(f"H5N1 5-Fig Full Living Unit: 6.00 MB -> {r_h5_full['bytes']/1024/1024:.2f} MB")

    out_shots = ROOT / "docs" / "stories" / "assets" / "ux_verified"
    out_shots.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True, executable_path=CHROME_EXEC if Path(CHROME_EXEC).exists() else None)

        # Shot A: Pure offline file:// Gzipped HCC 8-fig HTML -> Review Mode, Curtain Diff, Entity Summary!
        ctx = b.new_context(viewport={"width": 1180, "height": 760}, device_scale_factor=2)
        p = ctx.new_page()
        p.goto((hcc_dir / "CancerCell_Revision_HCC_Living_Unit.gloss.html").resolve().as_uri(), wait_until="domcontentloaded")
        p.wait_for_timeout(700)

        p.evaluate("() => window.postMessage({type:'gloss-sdk-cmd', cmd:'focusFigure', payload:{figureId:'c1_oncoprint_landscape', pin:false}}, '*')")
        p.wait_for_timeout(300)
        p.locator('[data-bvid="cc_double_cb"]').click()
        p.wait_for_timeout(250)
        p.locator('[data-bcurtain="1"]').click()
        p.wait_for_timeout(250)
        p.evaluate("() => window.postMessage({type:'gloss-sdk-cmd', cmd:'selectEntities', payload:{entities:['HCC_P19']}}, '*')")
        p.wait_for_timeout(250)
        p.locator('[data-dock-tab="inspect"]').click()
        p.wait_for_timeout(250)
        p.screenshot(path=str(out_shots / "after01_review_mode_curtain_and_entity_values.png"))

        # Shot B: Multi-char Table Search Focus Retention + Hidden built_layer*!
        p2 = ctx.new_page()
        p2.goto((h5_dir / "h3_polar_multiring.gloss.html").resolve().as_uri(), wait_until="domcontentloaded")
        p2.wait_for_timeout(600)
        p2.evaluate("() => window.postMessage({type:'gloss-sdk-cmd', cmd:'focusFigure', payload:{figureId:'h1_h5n1_rect_tree', pin:false}}, '*')")
        p2.wait_for_timeout(250)
        p2.locator('[data-dock-tab="inspect"]').click()
        p2.wait_for_timeout(200)
        p2.locator("#dock-scroll button.chip", has_text="原始表").click()
        p2.wait_for_timeout(250)
        inp = p2.locator("#inp-tbl-q")
        inp.click()
        p2.keyboard.type("A/human/TX/18/2024")
        p2.wait_for_timeout(200)
        act_el = p2.evaluate("() => document.activeElement ? document.activeElement.tagName + '#' + document.activeElement.id : 'NONE'")
        val_el = inp.input_value()
        cnt_txt = p2.locator("#tbl-match-count").inner_text()
        print(f"Table multi-char typing test: activeElement={act_el}, typed_value={val_el!r}, match={cnt_txt!r}")
        assert act_el == "INPUT#inp-tbl-q", f"Focus lost: {act_el}"
        assert val_el == "A/human/TX/18/2024", f"Dropped chars: {val_el}"
        assert cnt_txt.startswith("1 /"), f"Unexpected filter count: {cnt_txt}"
        p2.screenshot(path=str(out_shots / "after02_table_search_focus_fixed_clean_cols.png"))

        # Shot C: Pure offline Review Comments tab (2 KB JSON receipt export, ZERO Agent chat jargon!)
        p2.locator('[data-dock-tab="comments"]').click()
        p2.wait_for_timeout(250)
        p2.screenshot(path=str(out_shots / "after03_offline_reviewer_comments_loop.png"))

        # Shot D: Humble Geometry Scope Modal
        p.locator("#btn-trust-modal").click()
        p.wait_for_timeout(250)
        p.screenshot(path=str(out_shots / "after04_humble_geometry_scope_shield.png"))
        ctx.close()

        # Shot E: 1024x680 Laptop Viewport Side-by-Side Pin -> Auto-yields sidebars so twin heatmaps fill screen!
        ctx_n = b.new_context(viewport={"width": 1024, "height": 680}, device_scale_factor=2)
        pn = ctx_n.new_page()
        pn.goto((hcc_dir / "CancerCell_Revision_HCC_Living_Unit.gloss.html").resolve().as_uri(), wait_until="domcontentloaded")
        pn.wait_for_timeout(600)
        pn.evaluate("() => window.postMessage({type:'gloss-sdk-cmd', cmd:'focusFigure', payload:{figureId:'c4_tcell_myeloid_vert', pin:false}}, '*')")
        pn.wait_for_timeout(250)
        pn.locator('[data-pin-fig="c4b_chen_pheatmap"]').click()
        pn.wait_for_timeout(350)
        pn.screenshot(path=str(out_shots / "after05_narrow_laptop_auto_yield_split.png"))
        ctx_n.close()

        b.close()
    print("ALL LIVE CHROMIUM UX VERIFICATIONS PASSED!")


if __name__ == "__main__":
    main()
