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
from gloss_tools.serve import create_workbench_server  # noqa: E402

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


def capture_studio_media() -> dict[str, Any]:
    """Capture real high-DPI screenshots and animated GIF of Publication Studio (P0/P1/P3) and Plate Composer (P2)."""
    import threading

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated: dict[str, Any] = {}

    with tempfile.TemporaryDirectory(prefix="gloss_studio_media_") as td:
        td_p = Path(td)
        sc_copy = td_p / "showcase_copy"
        shutil.copytree(REPO_ROOT / "showcase" / "output", sc_copy)

        # Remove stale pre-baked views/edits on the temp copy so studio edits start crisp from original
        w_edits = sc_copy / "fig2_store_promo.gloss.work" / "canvas_edits.json"
        if w_edits.exists():
            w_edits.unlink()

        srv, ctx = create_workbench_server(sc_copy / "fig2_store_promo.gloss", port=0)
        ws = ctx["workspaces"][ctx["active_ws_id"]]
        base_url = f"http://127.0.0.1:{ctx['port']}/?ws={ws['ws_id']}&fig={ws['primary_figure_id']}&token={ctx['session_token']}"
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                c = browser.new_context(viewport={"width": 1280, "height": 780}, device_scale_factor=1.5)
                page = c.new_page()

                def snap(name: str) -> Path:
                    fp = td_p / f"{name}.png"
                    page.screenshot(path=str(fp))
                    return fp

                def _svg_panel_rect() -> dict[str, float]:
                    return page.evaluate("""() => {
                        const svg = document.querySelector('#board-deck svg');
                        if (!svg) return { x: 200, y: 120, w: 500, h: 360 };
                        const sr = svg.getBoundingClientRect();
                        return { x: sr.left, y: sr.top, w: sr.width, h: sr.height };
                    }""")

                # =====================================================================
                # ASSET 8: 08-studio-editing-workflow.gif
                # Review -> Edit Studio -> Nature Double + Okabe-Ito -> Bracket -> Inset Zoom -> Promote & Δ=0pt PASS
                # =====================================================================
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_selector("#board-deck svg", timeout=15000)
                page.wait_for_timeout(650)
                _dismiss_coach(page)
                page.evaluate(_CURSOR_INJECT_JS)
                _prepare_clean_workbench(page, dock_open=True, dock_tab="inspect", close_drawer=True)

                # Start in clean Review mode so viewers clearly see toggling into Edit Studio
                is_edit_now = page.evaluate("() => document.body.getAttribute('data-ui-mode') === 'edit'")
                if is_edit_now:
                    page.click("#btn-ui-mode")
                    page.wait_for_timeout(320)

                frames_8: list[tuple[Path, int]] = []
                _hide_cursor(page)
                frames_8.append((snap("s8_00"), 1100))

                # 1. Click topbar mode button to enter Publication Studio ("编辑排版")
                mx, my = _center_of(page, "#btn-ui-mode")
                _move_cursor(page, mx - 50, my + 24)
                frames_8.append((snap("s8_01"), 220))
                _move_cursor(page, mx, my, pressing=True)
                frames_8.append((snap("s8_02"), 220))
                page.click("#btn-ui-mode")
                page.wait_for_timeout(380)
                _move_cursor(page, mx, my, pressing=False)
                frames_8.append((snap("s8_03"), 1100))

                # 2. Apply Nature Double-Column preset + Okabe-Ito colorblind-safe palette
                px, py = _center_of(page, '[data-st-preset="nature-double"]')
                _move_cursor(page, px, py, pressing=True)
                frames_8.append((snap("s8_04"), 240))
                page.click('[data-st-preset="nature-double"]')
                page.wait_for_timeout(340)
                _move_cursor(page, px, py, pressing=False)
                frames_8.append((snap("s8_05"), 850))

                pal_loc = page.locator('[data-st-pal="okabe-ito"]').first
                pal_loc.scroll_into_view_if_needed()
                page.wait_for_timeout(150)
                cx_p, cy_p = _center_of(page, '[data-st-pal="okabe-ito"]')
                _move_cursor(page, cx_p, cy_p, pressing=True)
                frames_8.append((snap("s8_06"), 240))
                page.click('[data-st-pal="okabe-ito"]')
                page.wait_for_timeout(380)
                _move_cursor(page, cx_p, cy_p, pressing=False)
                frames_8.append((snap("s8_07"), 1000))

                # 3. Draw a real significance bracket using bottom toolbar (S)
                bx, by = _center_of(page, '[data-st-tool="bracket"]')
                _move_cursor(page, bx, by, pressing=True)
                frames_8.append((snap("s8_08"), 220))
                page.click('[data-st-tool="bracket"]')
                page.wait_for_timeout(200)
                sr = _svg_panel_rect()
                br_x1 = sr["x"] + sr["w"] * 0.24
                br_x2 = sr["x"] + sr["w"] * 0.56
                br_y = sr["y"] + sr["h"] * 0.21
                _move_cursor(page, br_x1, br_y, pressing=True)
                page.mouse.move(br_x1, br_y)
                page.mouse.down()
                frames_8.append((snap("s8_09"), 200))
                page.mouse.move((br_x1 + br_x2) / 2, br_y, steps=4)
                _move_cursor(page, (br_x1 + br_x2) / 2, br_y, pressing=True)
                frames_8.append((snap("s8_10"), 180))
                page.mouse.move(br_x2, br_y, steps=4)
                _move_cursor(page, br_x2, br_y, pressing=True)
                frames_8.append((snap("s8_11"), 200))
                page.mouse.up()
                page.wait_for_timeout(320)
                _move_cursor(page, br_x2, br_y, pressing=False)
                # Click "*P* < 0.001" quick chip on right inspector
                if page.locator('[data-br-lbl="*P* < 0.001"]').count() > 0:
                    page.click('[data-br-lbl="*P* < 0.001"]')
                    page.wait_for_timeout(260)
                frames_8.append((snap("s8_12"), 1000))

                # 4. Draw a live vector Inset Zoom (Z) on dense scatter cluster
                zx, zy = _center_of(page, '[data-st-tool="inset"]')
                _move_cursor(page, zx, zy, pressing=True)
                frames_8.append((snap("s8_13"), 220))
                page.click('[data-st-tool="inset"]')
                page.wait_for_timeout(200)
                iz_x1 = sr["x"] + sr["w"] * 0.28
                iz_y1 = sr["y"] + sr["h"] * 0.42
                iz_x2 = sr["x"] + sr["w"] * 0.43
                iz_y2 = sr["y"] + sr["h"] * 0.58
                page.mouse.move(iz_x1, iz_y1)
                page.mouse.down()
                _move_cursor(page, iz_x1, iz_y1, pressing=True)
                frames_8.append((snap("s8_14"), 200))
                page.mouse.move(iz_x2, iz_y2, steps=6)
                _move_cursor(page, iz_x2, iz_y2, pressing=True)
                frames_8.append((snap("s8_15"), 220))
                page.mouse.up()
                page.wait_for_timeout(420)
                _move_cursor(page, iz_x2, iz_y2, pressing=False)
                frames_8.append((snap("s8_16"), 1200))

                # 5. Scroll right dock to bottom & click "固化为可重放视图 (.gloss.view)"
                prom_btn = page.locator("#btn-st-promote")
                prom_btn.scroll_into_view_if_needed()
                page.wait_for_timeout(240)
                prx, pry = _center_of(page, "#btn-st-promote")
                _move_cursor(page, prx, pry, pressing=True)
                frames_8.append((snap("s8_17"), 260))
                page.click("#btn-st-promote")
                page.wait_for_timeout(1200)
                # Ensure receipt box is scrolled into view
                if page.locator(".st-receipt-box").count() > 0:
                    page.locator(".st-receipt-box").first.scroll_into_view_if_needed()
                    page.wait_for_timeout(260)
                _hide_cursor(page)
                frames_8.append((snap("s8_18"), 2200))

                out_gif_8 = OUT_DIR / "08-studio-editing-workflow.gif"
                _encode_gif(frames_8, out_gif_8, width=960)
                generated[out_gif_8.name] = out_gif_8.stat().st_size

                # =====================================================================
                # ASSET 9: 09-studio-annotations-rich-text.png
                # Crisp full-view showcase via genuine `.gloss.work/canvas_edits.json` hydration + live Studio UI:
                # rich title (*R*^2^), rotated ticks, Okabe-Ito, L-axes, significance bracket,
                # highlight box, curved callout arrow, free text & live vector Inset Zoom!
                # =====================================================================
                am_data = json.loads((sc_copy / "fig2_store_promo.gloss" / "asset-map.json").read_text(encoding="utf-8"))
                els_data = json.loads((sc_copy / "fig2_store_promo.gloss" / "scene" / "elements.json").read_text(encoding="utf-8"))
                txts_data = json.loads((sc_copy / "fig2_store_promo.gloss" / "scene" / "texts.json").read_text(encoding="utf-8"))
                leaves_data = json.loads((sc_copy / "fig2_store_promo.gloss" / "scene" / "leaves.json").read_text(encoding="utf-8"))
                leaf_role = {str(lf.get("leaf_id")): lf.get("semantic_role") for lf in leaves_data}
                panels = (am_data.get("ir") or {}).get("panels") or []
                pbb = (panels[0] or {}).get("bbox_pt") if panels else [55.0, 36.0, 390.0, 230.0]
                px0, py0, px1, py1 = [float(v) for v in pbb]
                pw, ph = px1 - px0, py1 - py0

                title_rec = next((t for t in txts_data if t.get("semantic_role") == "plot_title"), None)
                pts = [e for e in els_data if e.get("tag") == "circle" and leaf_role.get(str(e.get("leaf_id"))) == "data_mark"]
                pts.sort(key=lambda e: float(e.get("bbox_x0") or 0) + float(e.get("bbox_y0") or 0), reverse=True)
                if pts:
                    best = pts[0]
                    out_x = (float(best["bbox_x0"]) + float(best["bbox_x1"])) / 2.0
                    out_y = (float(best["bbox_y0"]) + float(best["bbox_y1"])) / 2.0
                else:
                    out_x, out_y = px0 + pw * 0.84, py0 + ph * 0.78

                rich_doc = {
                    "schema_version": "1.3.0",
                    "activeViewId": "__original__",
                    "physicalSize": {"preset": "nature-double", "width_mm": 183, "height_mm": 112},
                    "paletteOverrides": {"preset": "okabe-ito", "scales": {}},
                    "chrome": {
                        "panelBg": "#FFFFFF",
                        "frameMode": "l_axes",
                        "minorGrid": "hide",
                        "majorGrid": None,
                        "gridOpacity": 0.16,
                        "axisStrokeWidth": 0.75,
                        "axisColor": "#1E293B",
                    },
                    "globalTypography": {
                        "fontFamily": "Arial, Helvetica, sans-serif",
                        "tabularNums": True,
                        "roleStyles": {
                            "plot_title": {"fontSize": 13.0, "fontWeight": "700", "fill": "#0F172A"},
                            "axis_title": {"fontSize": 10.0, "fontWeight": "600", "fill": "#1E293B"},
                            "axis_tick": {"fontSize": 8.5, "rotation": -25, "fill": "#334155"},
                            "guide_label": {"fontSize": 8.8, "fill": "#1E293B"},
                        },
                    },
                    "marks": {"pointScale": 1.08, "opacity": 0.88, "strokeWidth": None, "hollowMarks": False, "dualDash": False, "spotlightGroups": []},
                    "legend": {"dx": 0, "dy": 0, "hidden": False, "directLabels": False},
                    "textOffsets": {},
                    "textOverrides": ({title_rec["element_id"]: "**Store Promo vs. Rating Lift** (*R*^2^ = 0.84, *n* = 50)"} if title_rec else {}),
                    "textStyles": {},
                    "brackets": [{
                        "id": "br_demo_1",
                        "x1": round(px0 + pw * 0.14, 1),
                        "x2": round(px0 + pw * 0.52, 1),
                        "y": round(py0 + ph * 0.15, 1),
                        "tipH1": 7,
                        "tipH2": 7,
                        "label": "*P* = 1.2 × 10^-4^ (***)",
                        "color": "#0F172A",
                        "strokeWidth": 1.0,
                        "fontSize": 9.0,
                        "style": "square",
                        "dashed": False,
                    }],
                    "shapes": [{
                        "id": "sh_demo_1",
                        "kind": "rect",
                        "x": round(out_x - 24, 1),
                        "y": round(out_y - 18, 1),
                        "w": 48,
                        "h": 36,
                        "stroke": "#D55E00",
                        "fill": "#D55E00",
                        "fillOpacity": 0.10,
                        "strokeWidth": 1.2,
                        "dashed": True,
                        "label": "Low-lift cluster",
                    }],
                    "callouts": [{
                        "id": "co_demo_1",
                        "anchorX": round(out_x, 1),
                        "anchorY": round(out_y, 1),
                        "labelX": round(out_x - 108, 1),
                        "labelY": round(out_y - 38, 1),
                        "text": "Outlier **S50** (*z* = -2.8)",
                        "color": "#B91C1C",
                        "fontSize": 8.6,
                        "lineStyle": "curved",
                        "arrowHead": "arrow",
                    }],
                    "freeTexts": [{
                        "id": "ft_demo_1",
                        "x": round(px0 + pw * 0.04, 1),
                        "y": round(py0 + ph * 0.86, 1),
                        "text": "Linear fit: *y* = 0.42*x* + 3.1\nData rail locked (Δ = 0.000 pt)",
                        "fontSize": 8.0,
                        "fill": "#1E293B",
                        "bgFill": "#FFFFFF",
                        "bgOpacity": 0.92,
                        "borderColor": "#CBD5E1",
                    }],
                    # Exact 1.9x isotropic inset box matching srcBox aspect ratio (zero distortion!)
                    "insets": [{
                        "id": "in_demo_1",
                        "panelId": "P1",
                        "srcBox": [round(px0 + pw * 0.22, 1), round(py0 + ph * 0.37, 1), round(px0 + pw * 0.41, 1), round(py0 + ph * 0.56, 1)],
                        "dstBox": [
                            round(px0 + pw * 0.61, 1),
                            round(py0 + ph * 0.06, 1),
                            round(px0 + pw * 0.61 + (pw * 0.19) * 1.9, 1),
                            round(py0 + ph * 0.06 + (ph * 0.19) * 1.9, 1),
                        ],
                        "borderColor": "#0072B2",
                        "showConnectors": True,
                    }],
                }
                w_edits.parent.mkdir(parents=True, exist_ok=True)
                w_edits.write_text(json.dumps(rich_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

                page.set_viewport_size({"width": 1280, "height": 780})
                page.goto(base_url, wait_until="domcontentloaded")
                page.wait_for_selector("#board-deck svg", timeout=15000)
                page.wait_for_timeout(650)
                _dismiss_coach(page)
                _prepare_clean_workbench(page, dock_open=True, dock_tab="studio", close_drawer=True)
                if page.evaluate("() => document.body.getAttribute('data-ui-mode') !== 'edit'"):
                    page.click("#btn-ui-mode")
                    page.wait_for_timeout(320)
                # Click our significance bracket so its live handles + right inspector card are highlighted
                if page.locator('[data-studio-bracket="br_demo_1"]').count() > 0:
                    page.locator('[data-studio-bracket="br_demo_1"]').first.click()
                    page.wait_for_timeout(320)
                page.evaluate("() => { const db = document.getElementById('dock-body'); if (db) db.scrollTop = 0; }")
                page.wait_for_timeout(200)
                out_png_9 = OUT_DIR / "09-studio-annotations-rich-text.png"
                _save_crisp_png(snap("s9_annotations"), out_png_9, max_width=1280)
                generated[out_png_9.name] = out_png_9.stat().st_size

                # =====================================================================
                # ASSET 10: 10-plate-composer-multi-panel.png
                # Multi-panel Figure Plate Composer (P2) via genuine UI clicks: Nature 183mm, unified 7pt, A/B/C/D!
                # =====================================================================
                page.set_viewport_size({"width": 1320, "height": 840})
                page.evaluate("() => window.glossContainer.setSurface('manuscript-plate')")
                page.wait_for_selector(".plate-panel svg", timeout=15000)
                page.wait_for_timeout(1600)
                if page.locator("#btn-plate-edit-toggle").count() > 0:
                    page.click("#btn-plate-edit-toggle")
                    page.wait_for_timeout(500)
                # Remove panels beyond 4 (bounded loop) so the 2x2 A/B/C/D journal plate fits generously with zero vertical clipping
                for _ in range(4):
                    if page.locator('[data-pe="rm"]').count() <= 4:
                        break
                    rm_btn = page.locator('[data-pe="rm"]').last
                    rm_btn.scroll_into_view_if_needed()
                    rm_btn.click()
                    page.wait_for_timeout(200)
                if page.locator("#sel-pl-preset").count() > 0:
                    page.select_option("#sel-pl-preset", "nature-double")
                    page.wait_for_timeout(280)
                if page.locator("#sel-pl-unify").count() > 0:
                    page.select_option("#sel-pl-unify", "7")
                    page.wait_for_timeout(280)
                if page.locator('[data-pe="w+"]').count() > 0:
                    page.locator('[data-pe="w+"]').first.click()
                    page.wait_for_timeout(420)
                out_png_10 = OUT_DIR / "10-plate-composer-multi-panel.png"
                _save_crisp_png(snap("s10_plate"), out_png_10, max_width=1280)
                generated[out_png_10.name] = out_png_10.stat().st_size

                # =====================================================================
                # ASSET 11: 11-studio-verify-and-export.png
                # Back to Workbench Studio: Promote -> PASS Δ=0.0000 pt receipt + Export Modal (PDF / 600 DPI / Plate SVG / spec)
                # =====================================================================
                page.set_viewport_size({"width": 1280, "height": 780})
                page.evaluate("() => window.glossContainer.setSurface('workbench')")
                page.wait_for_timeout(520)
                if page.locator("#btn-st-promote").count() > 0:
                    page.locator("#btn-st-promote").scroll_into_view_if_needed()
                    page.wait_for_timeout(150)
                    page.click("#btn-st-promote")
                    page.wait_for_timeout(1100)
                if page.locator(".st-receipt-box").count() > 0:
                    page.locator(".st-receipt-box").first.scroll_into_view_if_needed()
                    page.wait_for_timeout(200)
                # Open Export modal to show all 4 publication delivery options alongside live verified canvas
                page.click("#btn-export-open")
                page.wait_for_timeout(360)
                # Scroll modal slightly so studio publication export cards are clearly framed
                page.evaluate("""() => {
                    const slot = document.getElementById('exp-studio-slot');
                    if (slot) slot.scrollIntoView({ block: 'center' });
                }""")
                page.wait_for_timeout(200)
                out_png_11 = OUT_DIR / "11-studio-verify-and-export.png"
                _save_crisp_png(snap("s11_export"), out_png_11, max_width=1280)
                generated[out_png_11.name] = out_png_11.stat().st_size

                browser.close()
        finally:
            srv.shutdown()
            srv.server_close()

    return generated


if __name__ == "__main__":
    if "--studio-only" in sys.argv:
        res = capture_studio_media()
    else:
        res = capture_all()
        res.update(capture_studio_media())
    print(json.dumps({k: f"{v / 1024:.1f} KB" for k, v in res.items()}, indent=2, ensure_ascii=False))
