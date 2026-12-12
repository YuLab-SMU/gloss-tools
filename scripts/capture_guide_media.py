#!/usr/bin/env python3
"""Capture real, high-DPI browser screenshots and smooth animated GIFs of `gloss-tools` for `docs/guide/`.

All captures run against freshly exported temporary copies (never mutating `showcase/output/`).
Uses Playwright Chromium for genuine live interactions and ffmpeg 2-pass palettegen for crisp, compact GIFs.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))

from gloss_tools import capture_r_figure, export_living_unit  # noqa: E402

OUT_DIR = REPO_ROOT / "docs" / "guide" / "assets"

_CURSOR_INJECT_JS = """
() => {
  if (document.getElementById('gloss-demo-cursor')) return;
  const c = document.createElement('div');
  c.id = 'gloss-demo-cursor';
  c.style.cssText = [
    'position:fixed', 'left:-40px', 'top:-40px', 'width:18px', 'height:18px',
    'border-radius:50%', 'background:rgba(37,99,235,0.22)', 'border:2.5px solid #2563eb',
    'box-shadow:0 2px 8px rgba(37,99,235,0.35)', 'pointer-events:none', 'z-index:999999',
    'transform:translate(-50%,-50%)', 'transition:transform 90ms ease, background 90ms ease'
  ].join(';');
  document.body.appendChild(c);
}
"""


def _move_cursor(page: Page, x: float, y: float, pressing: bool = False) -> None:
    page.evaluate(
        """([x, y, pressing]) => {
            const c = document.getElementById('gloss-demo-cursor');
            if (!c) return;
            c.style.left = x + 'px';
            c.style.top = y + 'px';
            c.style.transform = pressing ? 'translate(-50%,-50%) scale(0.82)' : 'translate(-50%,-50%) scale(1)';
            c.style.background = pressing ? 'rgba(37,99,235,0.45)' : 'rgba(37,99,235,0.22)';
        }""",
        [x, y, pressing],
    )


def _hide_cursor(page: Page) -> None:
    page.evaluate(
        "() => { const c = document.getElementById('gloss-demo-cursor'); if (c) { c.style.left='-60px'; c.style.top='-60px'; } }"
    )


def _prepare_clean_workbench(page: Page, *, dock_open: bool = True, dock_tab: str = "inspect", close_drawer: bool = True) -> None:
    """Close distracting bottom drawer and switch dock to the intended tab for crystal-clear demos."""
    page.evaluate(
        """([dockOpen, dockTab, closeDrawer]) => {
            if (closeDrawer) {
                const dr = document.getElementById('drawer-slot');
                const btnDr = document.getElementById('btn-toggle-drawer');
                if (dr && getComputedStyle(dr).display !== 'none' && btnDr) btnDr.click();
            }
            const dk = document.getElementById('dock-pane');
            const btnDk = document.getElementById('btn-toggle-dock');
            if (dk && btnDk) {
                const isCollapsed = dk.classList.contains('collapsed');
                if (dockOpen && isCollapsed) btnDk.click();
                else if (!dockOpen && !isCollapsed) btnDk.click();
            }
            if (dockOpen && dockTab) {
                const tabBtn = document.querySelector('#dock-tabs [data-dtab="' + dockTab + '"], #dock-tabs [data-tab="' + dockTab + '"], #dock-tabs button');
                if (tabBtn) tabBtn.click();
            }
        }""",
        [dock_open, dock_tab, close_drawer],
    )
    page.wait_for_timeout(220)


def _first_real_circle(page: Page, rightmost: bool = False) -> dict[str, float] | None:
    return page.evaluate(
        """(rightmost) => {
            const svg = document.querySelector('#board-deck svg');
            if (!svg) return null;
            const sr = svg.getBoundingClientRect();
            const maxPlotX = sr.left + sr.width * 0.76;
            const circles = Array.from(svg.querySelectorAll('circle[data-gloss-el]'))
                .filter(c => !c.closest('.gloss-xray-layer') && !c.classList.contains('gloss-xray-pt'))
                .map(c => c.getBoundingClientRect())
                .filter(r => r.width > 3 && r.x > sr.left + 20 && r.x < maxPlotX && r.y > sr.top + 15);
            if (!circles.length) return null;
            if (rightmost) circles.sort((a, b) => (b.x + b.y * 0.4) - (a.x + a.y * 0.4));
            else circles.sort((a, b) => a.x - b.x);
            const r = circles[0];
            return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
        }""",
        rightmost,
    )


def _dismiss_coach(page: Page) -> None:
    page.evaluate(
        """() => {
            try { localStorage.setItem('gloss_coach_seen_v1', '1'); } catch (e) {}
            document.querySelectorAll('#gloss-coach-beacon, [data-gloss-coach-beacon]').forEach(el => el.remove());
        }"""
    )


def _encode_gif(frames: list[tuple[Path, int]], out_gif: Path, width: int = 960) -> None:
    """Encode a list of `(png_path, duration_ms)` into a crisp, compact GIF via ffmpeg palettegen or Pillow fallback."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        with tempfile.TemporaryDirectory(prefix="gloss_gif_") as td:
            td_p = Path(td)
            concat_lines: list[str] = []
            for idx, (fp, dur_ms) in enumerate(frames):
                # Normalize frame dimensions via Pillow when viewport changes (e.g. adaptive resize GIF!)
                norm_p = td_p / f"f_{idx:04d}.png"
                im = Image.open(fp).convert("RGB")
                if idx == 0:
                    target_w = width
                    target_h = round(im.height * (target_w / im.width))
                    if target_h % 2 == 1:
                        target_h += 1
                    canvas_size = (target_w, target_h)
                # Fit into fixed GIF canvas (centered on clean neutral backdrop when viewport shrinks)
                im_ratio = im.width / im.height
                tw, th = canvas_size
                if abs(im.width / tw - im.height / th) < 0.02:
                    resized = im.resize((tw, th), Image.Resampling.LANCZOS)
                    resized.save(norm_p)
                else:
                    scale = min(tw / im.width, th / im.height)
                    nw, nh = max(1, round(im.width * scale)), max(1, round(im.height * scale))
                    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
                    bg = Image.new("RGB", (tw, th), (241, 245, 249))
                    bg.paste(resized, ((tw - nw) // 2, (th - nh) // 2))
                    bg.save(norm_p)
                concat_lines.append(f"file '{norm_p.as_posix()}'")
                concat_lines.append(f"duration {max(0.06, dur_ms / 1000.0):.3f}")
            # ffmpeg concat demuxer requires repeating the last frame file
            if frames:
                last_p = td_p / f"f_{len(frames) - 1:04d}.png"
                concat_lines.append(f"file '{last_p.as_posix()}'")
            list_file = td_p / "frames.txt"
            list_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
            palette = td_p / "palette.png"

            subprocess.run(
                [
                    ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-vf", "palettegen=max_colors=192:stats_mode=diff",
                    str(palette),
                ],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                [
                    ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-i", str(palette),
                    "-lavfi", "paletteuse=dither=sierra2_4a:diff_mode=rectangle",
                    "-loop", "0",
                    str(out_gif),
                ],
                check=True,
                capture_output=True,
            )
            return

    # Pure-Pillow fallback
    pil_frames: list[Image.Image] = []
    durs: list[int] = []
    for fp, dur_ms in frames:
        im = Image.open(fp).convert("RGB")
        h = round(im.height * (width / im.width))
        pil_frames.append(im.resize((width, h), Image.Resampling.LANCZOS))
        durs.append(dur_ms)
    pil_frames[0].save(
        out_gif,
        save_all=True,
        append_images=pil_frames[1:],
        duration=durs,
        loop=0,
        optimize=True,
    )


def _save_crisp_png(raw_png: Path, out_png: Path, max_width: int = 1280) -> None:
    im = Image.open(raw_png).convert("RGB")
    if im.width > max_width:
        nh = round(im.height * (max_width / im.width))
        im = im.resize((max_width, nh), Image.Resampling.LANCZOS)
    im.save(out_png, format="PNG", optimize=True)


def _center_of(page: Page, selector: str) -> tuple[float, float]:
    box = page.locator(selector).first.bounding_box()
    if not box:
        raise RuntimeError(f"Element not visible: {selector}")
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def capture_all() -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated: dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="gloss_guide_media_") as td:
        td_p = Path(td)

        # 1. Prepare isolated copy of showcase/output so we never touch repo fixtures
        sc_copy = td_p / "showcase_copy"
        shutil.copytree(REPO_ROOT / "showcase" / "output", sc_copy)
        promo_html = td_p / "promo_live.gloss.html"
        export_living_unit(
            sc_copy / "fig2_store_promo.gloss",
            out_html_path=promo_html,
            project_dir=sc_copy,
            share_mode="archive",
            claims=[],
        )

        # 2. Prepare genuine R mtcars quickstart figure (matches Guide 02 word-for-word!)
        mtcars_bundle = td_p / "mtcars_quickstart.gloss"
        mtcars_res = capture_r_figure(
            mtcars_bundle,
            r_code=(
                "library(ggplot2); "
                "p <- ggplot(mtcars, aes(wt, mpg, color = factor(cyl))) + "
                "geom_point(size = 3.2, alpha = 0.9) + "
                "scale_color_manual(name = '气缸数 (cyl)', values = c('4'='#0072B2','6'='#E69F00','8'='#D55E00')) + "
                "ylim(15, 30) + "
                "labs(title = '车重 (wt) 与油耗 (mpg) 关系（y 轴限 15–30）', x = '车重 (1000 lbs)', y = '油耗 (mpg)') + "
                "theme_minimal(base_size = 12); p"
            ),
            export_html=True,
        )
        assert mtcars_res["ok"] and mtcars_res["html_path"], mtcars_res
        mtcars_html = Path(mtcars_res["html_path"])

        # 3. Prepare H5N1 phylogeny tree HTML for multi-modal screenshot
        h5n1_dir = REPO_ROOT / "showcase" / "output_h5n1_story"
        h5n1_html = td_p / "h5n1_tree.gloss.html"
        h5n1_bundle = h5n1_dir / "h2_tree_ic50_aplot.gloss"
        if not h5n1_bundle.is_dir():
            h5n1_bundle = h5n1_dir / "h1_h5n1_rect_tree.gloss"
        export_living_unit(
            h5n1_bundle,
            out_html_path=h5n1_html,
            project_dir=h5n1_dir,
            include_project_crystals=False,
            share_mode="archive",
            claims=[],
        )

        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1200, "height": 720}, device_scale_factor=1.5)
            page = ctx.new_page()

            def snap(name: str) -> Path:
                fp = td_p / f"{name}.png"
                page.screenshot(path=str(fp))
                return fp

            # =====================================================================
            # ASSET 1: 01-silent-drop-xray.gif (Silent Drop X-Ray + Trust Modal + Point Inspect)
            # =====================================================================
            page.set_viewport_size({"width": 1200, "height": 720})
            page.goto(promo_html.as_uri(), wait_until="load")
            page.wait_for_timeout(450)
            _dismiss_coach(page)
            page.evaluate(_CURSOR_INJECT_JS)
            _prepare_clean_workbench(page, dock_open=True, dock_tab="inspect", close_drawer=True)

            frames_1: list[tuple[Path, int]] = []
            _hide_cursor(page)
            frames_1.append((snap("g1_00"), 1300))

            # Move cursor to X-Ray button & click it
            bx, by = _center_of(page, "#btn-tool-xray")
            _move_cursor(page, bx - 90, by - 45)
            frames_1.append((snap("g1_01"), 240))
            _move_cursor(page, bx, by, pressing=True)
            frames_1.append((snap("g1_02"), 240))
            page.click("#btn-tool-xray")
            page.wait_for_timeout(300)
            _move_cursor(page, bx, by, pressing=False)
            frames_1.append((snap("g1_03"), 1800))

            # Click topbar amber trust pill to show honest audit dialog
            tx, ty = _center_of(page, "#btn-trust-modal")
            _move_cursor(page, tx, ty + 36)
            frames_1.append((snap("g1_04"), 240))
            _move_cursor(page, tx, ty, pressing=True)
            frames_1.append((snap("g1_05"), 220))
            page.click("#btn-trust-modal")
            page.wait_for_timeout(300)
            _hide_cursor(page)
            frames_1.append((snap("g1_06"), 2100))

            # Close modal and click a real data mark to inspect raw values
            page.click("#btn-modal-close")
            page.wait_for_timeout(220)
            pt_info = _first_real_circle(page, rightmost=True)
            if pt_info:
                _move_cursor(page, pt_info["x"], pt_info["y"], pressing=True)
                frames_1.append((snap("g1_07"), 260))
                page.mouse.click(pt_info["x"], pt_info["y"])
                page.wait_for_timeout(320)
                _move_cursor(page, pt_info["x"] + 26, pt_info["y"] + 20, pressing=False)
                frames_1.append((snap("g1_08"), 1900))

            out_gif_1 = OUT_DIR / "01-silent-drop-xray.gif"
            _encode_gif(frames_1, out_gif_1, width=960)
            generated[out_gif_1.name] = out_gif_1.stat().st_size

            # =====================================================================
            # ASSET 2: 02-point-and-ask-ai.gif (Brush Outliers -> Inspect -> Click "问 AI")
            # =====================================================================
            page.goto(promo_html.as_uri(), wait_until="load")
            page.wait_for_timeout(450)
            _dismiss_coach(page)
            page.evaluate(_CURSOR_INJECT_JS)
            _prepare_clean_workbench(page, dock_open=True, dock_tab="inspect", close_drawer=True)

            frames_2: list[tuple[Path, int]] = []
            _hide_cursor(page)
            frames_2.append((snap("g2_00"), 1100))

            # Activate brush tool
            brx, bry = _center_of(page, "#btn-tool-brush")
            _move_cursor(page, brx, bry, pressing=True)
            frames_2.append((snap("g2_01"), 240))
            page.click("#btn-tool-brush")
            page.wait_for_timeout(180)
            _move_cursor(page, brx, bry, pressing=False)
            frames_2.append((snap("g2_02"), 320))

            # Locate the 4 bottom-right outlier circles (S47..S50: rightmost & lowest y)
            brush_box = page.evaluate("""() => {
                const circles = Array.from(document.querySelectorAll('#board-deck svg circle[data-gloss-el]'))
                    .filter(c => !c.closest('.gloss-xray-layer'))
                    .map(c => c.getBoundingClientRect())
                    .filter(r => r.width > 2 && r.x > 0);
                if (!circles.length) return null;
                circles.sort((a, b) => (b.x + b.y) - (a.x + a.y));
                const top = circles.slice(0, Math.min(4, circles.length));
                const x0 = Math.min(...top.map(r => r.x)) - 22;
                const y0 = Math.min(...top.map(r => r.y)) - 22;
                const x1 = Math.max(...top.map(r => r.right)) + 22;
                const y1 = Math.max(...top.map(r => r.bottom)) + 22;
                return { x0, y0, x1, y1 };
            }""")
            if brush_box:
                x0, y0, x1, y1 = brush_box["x0"], brush_box["y0"], brush_box["x1"], brush_box["y1"]
                _move_cursor(page, x0, y0, pressing=False)
                frames_2.append((snap("g2_03"), 240))
                page.mouse.move(x0, y0)
                page.mouse.down()
                for step in range(1, 7):
                    t = step / 6.0
                    cx = x0 + (x1 - x0) * t
                    cy = y0 + (y1 - y0) * t
                    page.mouse.move(cx, cy)
                    _move_cursor(page, cx, cy, pressing=True)
                    page.wait_for_timeout(40)
                    frames_2.append((snap(f"g2_drag_{step}"), 120))
                page.mouse.up()
                page.wait_for_timeout(350)
                _move_cursor(page, x1 + 14, y1 + 10, pressing=False)
                frames_2.append((snap("g2_04"), 1500))

                # Click "问 AI" button in right dock!
                if page.locator("#btn-ask-agent").count() > 0:
                    ax, ay = _center_of(page, "#btn-ask-agent")
                    _move_cursor(page, ax - 40, ay + 24, pressing=False)
                    frames_2.append((snap("g2_05"), 260))
                    _move_cursor(page, ax, ay, pressing=True)
                    frames_2.append((snap("g2_06"), 240))
                    page.click("#btn-ask-agent")
                    page.wait_for_timeout(320)
                    _move_cursor(page, ax, ay, pressing=False)
                    frames_2.append((snap("g2_07"), 2200))

            out_gif_2 = OUT_DIR / "02-point-and-ask-ai.gif"
            _encode_gif(frames_2, out_gif_2, width=960)
            generated[out_gif_2.name] = out_gif_2.stat().st_size

            # =====================================================================
            # ASSET 3: 03-curtain-diff-and-views.gif (Switch Journal View + Drag Curtain Slider)
            # =====================================================================
            page.goto(promo_html.as_uri(), wait_until="load")
            page.wait_for_timeout(450)
            _dismiss_coach(page)
            page.evaluate(_CURSOR_INJECT_JS)
            _prepare_clean_workbench(page, dock_open=False, close_drawer=True)

            frames_3: list[tuple[Path, int]] = []
            _hide_cursor(page)
            frames_3.append((snap("g3_00"), 1200))

            # Pick colorblind-safe or first non-original view pill
            view_btn = page.locator(".bv-chip[data-bvid='colorblind-safe']")
            if view_btn.count() == 0:
                view_btn = page.locator(".bv-chip:not([data-bvid='__original__'])").first
            if view_btn.count() > 0:
                vb = view_btn.bounding_box()
                if vb:
                    _move_cursor(page, vb["x"] + vb["width"] / 2, vb["y"] + vb["height"] / 2, pressing=True)
                    frames_3.append((snap("g3_01"), 280))
                view_btn.click()
                page.wait_for_timeout(320)
                _hide_cursor(page)
                frames_3.append((snap("g3_02"), 1300))

            # Toggle Curtain Diff (⇆ 对比原图) and smoothly sweep slider
            curt_btn = page.locator(".bv-chip[data-bcurtain='1']")
            if curt_btn.count() > 0:
                cb = curt_btn.bounding_box()
                if cb:
                    _move_cursor(page, cb["x"] + cb["width"] / 2, cb["y"] + cb["height"] / 2, pressing=True)
                    frames_3.append((snap("g3_03"), 280))
                curt_btn.click()
                page.wait_for_timeout(320)
                _hide_cursor(page)
                frames_3.append((snap("g3_04"), 900))

                # Sweep curtain slider smoothly across host width
                host_box = page.locator(".board-svg-host").first.bounding_box()
                div_box = page.locator(".curtain-divider").first.bounding_box()
                if host_box and div_box:
                    start_x = div_box["x"] + div_box["width"] / 2
                    mid_y = host_box["y"] + host_box["height"] / 2
                    page.mouse.move(start_x, mid_y)
                    page.mouse.down()
                    sweep_pcts = [0.50, 0.32, 0.16, 0.28, 0.48, 0.68, 0.84, 0.70, 0.50]
                    for idx, pct in enumerate(sweep_pcts):
                        tx = host_box["x"] + host_box["width"] * pct
                        page.mouse.move(tx, mid_y)
                        _move_cursor(page, tx, mid_y, pressing=True)
                        page.wait_for_timeout(50)
                        frames_3.append((snap(f"g3_curt_{idx}"), 220 if pct not in (0.16, 0.84) else 520))
                    page.mouse.up()
                    _hide_cursor(page)
                    frames_3.append((snap("g3_end"), 1200))

            out_gif_3 = OUT_DIR / "03-curtain-diff-and-views.gif"
            _encode_gif(frames_3, out_gif_3, width=960)
            generated[out_gif_3.name] = out_gif_3.stat().st_size

            # =====================================================================
            # ASSET 4: 04-adaptive-viewport-views.gif (Multi-View Switch + Adaptive Container Resize)
            # =====================================================================
            page.set_viewport_size({"width": 1200, "height": 720})
            page.goto(promo_html.as_uri(), wait_until="load")
            page.wait_for_timeout(450)
            _dismiss_coach(page)
            page.evaluate(_CURSOR_INJECT_JS)
            _prepare_clean_workbench(page, dock_open=False, close_drawer=True)
            _hide_cursor(page)

            frames_4: list[tuple[Path, int]] = []
            # 1. Workbench wide
            frames_4.append((snap("g4_00"), 1100))
            # 2. Switch to Manuscript Plate
            page.evaluate("() => window.glossContainer.setSurface('manuscript-plate')")
            page.wait_for_timeout(360)
            frames_4.append((snap("g4_01"), 1500))
            # 3. Switch to Relationship Graph (now full-width after fixing .rg-canvas-shell!)
            page.evaluate("() => window.glossContainer.setSurface('figure-graph')")
            page.wait_for_timeout(420)
            frames_4.append((snap("g4_02"), 1700))
            # 4. Back to Workbench and smoothly adapt from 1200px -> 700px (compact view dropdown!) -> 500px (micro!)
            page.evaluate("() => window.glossContainer.setSurface('workbench')")
            page.wait_for_timeout(320)
            for idx, (rw, rh, dur) in enumerate([
                (960, 720, 700),
                (700, 720, 1200),
                (500, 720, 1400),
                (1200, 720, 1000),
            ]):
                page.set_viewport_size({"width": rw, "height": rh})
                page.wait_for_timeout(260)
                frames_4.append((snap(f"g4_rz_{idx}"), dur))

            out_gif_4 = OUT_DIR / "04-adaptive-viewport-views.gif"
            _encode_gif(frames_4, out_gif_4, width=960)
            generated[out_gif_4.name] = out_gif_4.stat().st_size

            # =====================================================================
            # ASSET 5: 05-quickstart-mtcars-live.png (Exact Guide 02 mtcars capture + X-Ray + Point Data)
            # =====================================================================
            page.set_viewport_size({"width": 1240, "height": 740})
            page.goto(mtcars_html.as_uri(), wait_until="load")
            page.wait_for_timeout(450)
            _dismiss_coach(page)
            _prepare_clean_workbench(page, dock_open=True, dock_tab="inspect", close_drawer=True)
            if page.locator("#btn-tool-xray").is_visible():
                page.click("#btn-tool-xray")
                page.wait_for_timeout(250)
            mt_pt = _first_real_circle(page, rightmost=True)
            if mt_pt:
                page.mouse.click(mt_pt["x"], mt_pt["y"])
                page.wait_for_timeout(320)
            out_png_5 = OUT_DIR / "05-quickstart-mtcars-live.png"
            _save_crisp_png(snap("s5_mtcars"), out_png_5, max_width=1240)
            generated[out_png_5.name] = out_png_5.stat().st_size

            # =====================================================================
            # ASSET 6: 06-reviewer-comment-receipt.png (Offline Review Mode + Pin Comment + 2KB Receipt Bar)
            # =====================================================================
            page.set_viewport_size({"width": 1240, "height": 740})
            page.goto(promo_html.as_uri(), wait_until="load")
            page.wait_for_timeout(450)
            _dismiss_coach(page)
            _prepare_clean_workbench(page, dock_open=True, dock_tab="inspect", close_drawer=True)
            # Click an outlier point, click 批注, submit realistic advisor review comment -> lights up pin + amber receipt bar!
            pt_rev = _first_real_circle(page, rightmost=True)
            if pt_rev:
                page.mouse.click(pt_rev["x"], pt_rev["y"])
                page.wait_for_timeout(280)
                if page.locator("#btn-mark-cmt").count() > 0:
                    page.click("#btn-mark-cmt")
                    page.wait_for_timeout(260)
                    ta = page.locator("#comment-popover textarea")
                    if ta.count() > 0:
                        ta.fill("请核实这几家高投入低评分门店的原始配送记录，并在补充材料说明排除标准。")
                        submit_btn = page.locator("#comment-popover button.accent, #comment-popover button.ink").first
                        if submit_btn.count() > 0:
                            submit_btn.click()
                            page.wait_for_timeout(360)
            out_png_6 = OUT_DIR / "06-reviewer-comment-receipt.png"
            _save_crisp_png(snap("s6_reviewer"), out_png_6, max_width=1240)
            generated[out_png_6.name] = out_png_6.stat().st_size

            # =====================================================================
            # ASSET 7: 07-phylogeny-clade-inspect.png (Real ggtree H5N1 Phylogeny + Clade Spotlight)
            # =====================================================================
            page.set_viewport_size({"width": 1240, "height": 740})
            page.goto(h5n1_html.as_uri(), wait_until="load")
            page.wait_for_timeout(550)
            _dismiss_coach(page)
            page.evaluate("() => window.glossContainer.setSurface('workbench')")
            page.wait_for_timeout(350)
            _prepare_clean_workbench(page, dock_open=True, dock_tab="inspect", close_drawer=True)
            # Click an internal tree clade node circle to spotlight mammal clade & show contrast card!
            node_pt = page.evaluate("""() => {
                const nodes = Array.from(document.querySelectorAll('#board-deck svg [data-gloss-tree-node], #board-deck svg circle[data-gloss-el]'))
                    .map(el => ({ el, r: el.getBoundingClientRect() }))
                    .filter(item => item.r.width > 2 && item.r.x > 0);
                if (!nodes.length) return null;
                const pick = nodes[Math.floor(nodes.length * 0.55)];
                return { x: pick.r.x + pick.r.width / 2, y: pick.r.y + pick.r.height / 2 };
            }""")
            if node_pt:
                page.mouse.click(node_pt["x"], node_pt["y"])
                page.wait_for_timeout(380)
            out_png_7 = OUT_DIR / "07-phylogeny-clade-inspect.png"
            _save_crisp_png(snap("s7_phylogeny"), out_png_7, max_width=1240)
            generated[out_png_7.name] = out_png_7.stat().st_size

            browser.close()

    return generated


if __name__ == "__main__":
    res = capture_all()
    print(json.dumps({k: f"{v / 1024:.1f} KB" for k, v in res.items()}, indent=2, ensure_ascii=False))
