#!/usr/bin/env python3
"""Dual-Engine Visual Verification Harness for `gloss-tools` Canvas & `.gloss.view` SVGs.

Combines:
  1) Deterministic Chromium DOM geometry, typography legibility, occlusion & state-orthogonality gates
  2) 6-Shot Interactive Storyboard HiDPI screenshots + 2x3 Contact Sheet for multimodal Agent self-critique
  3) Standalone SVG Perceptual Gate (`--verify-svg`) measuring true browser glyph collisions & viewport clipping
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from typing import Any

from PIL import Image, ImageDraw
from playwright.sync_api import Page, sync_playwright


DEFAULT_HTML = (
    Path(__file__).resolve().parents[1]
    / "showcase"
    / "output_cellgemma_live"
    / "cg2_live_comparecluster.gloss.html"
)


@dataclass
class CheckResult:
    id: str
    status: str  # PASS | WARN | FAIL
    summary: str
    details: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "summary": self.summary,
            "details": self.details,
        }


def _collect_dom_metrics(page: Page) -> dict[str, Any]:
    """Run deterministic screen-space geometry & visual hygiene measurements inside Chromium."""
    return page.evaluate(
        r"""() => {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const isVisible = (el) => {
        if (!el) return false;
        const st = window.getComputedStyle(el);
        if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) < 0.02) return false;
        const r = el.getBoundingClientRect();
        return r.width > 1 && r.height > 1;
      };

      const svgs = Array.from(document.querySelectorAll('svg'))
        .filter((s) => !s.classList.contains('ico') && !s.classList.contains('ego-svg') && isVisible(s))
        .filter((s) => {
          const r = s.getBoundingClientRect();
          return r.width >= 140 && r.height >= 100;
        });

      const boardMetrics = svgs.map((svg, idx) => {
        const r = svg.getBoundingClientRect();
        const texts = Array.from(svg.querySelectorAll('text')).filter(isVisible);
        const textHeights = texts
          .map((t) => t.getBoundingClientRect().height)
          .filter((h) => h > 0.5 && h < 80)
          .sort((a, b) => a - b);
        const medianTextPx = textHeights.length
          ? textHeights[Math.floor(textHeights.length / 2)]
          : null;
        const p25TextPx = textHeights.length
          ? textHeights[Math.floor(textHeights.length * 0.25)]
          : null;

        const dataMarks = Array.from(svg.querySelectorAll('[data-gloss-el]')).filter((n) => {
          const tag = n.tagName.toLowerCase();
          return tag === 'circle' || tag === 'rect' || tag === 'path' || tag === 'polygon';
        });
        const dimmedMarks = dataMarks.filter((n) => {
          const op = parseFloat(window.getComputedStyle(n).opacity || '1');
          return op < 0.5;
        });

        const eph = svg.querySelector('#gloss-ephemeral-ui');
        const ephRects = eph
          ? Array.from(eph.querySelectorAll('rect, text')).map((n) => {
              const b = n.getBoundingClientRect();
              return { tag: n.tagName.toLowerCase(), x: b.x, y: b.y, w: b.width, h: b.height };
            })
          : [];
        const ephTextBoxes = eph ? eph.querySelectorAll('text').length : 0;

        // Pairwise overlap among ephemeral label boxes
        let ephOverlaps = 0;
        for (let i = 0; i < ephRects.length; i++) {
          for (let j = i + 1; j < ephRects.length; j++) {
            const a = ephRects[i], b = ephRects[j];
            if (a.tag === 'text' || b.tag === 'text') continue;
            if (a.w < 4 || a.h < 4 || b.w < 4 || b.h < 4) continue;
            const ix = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
            const iy = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
            if (ix * iy > 16) ephOverlaps++;
          }
        }

        // Check SVG text clipped outside SVG bounds & text proportion distortion
        let clippedSvgTexts = 0;
        let squishedTexts = 0;
        let minAspectRatio = 1.0;
        let maxOrigFsRatio = 1.0;
        for (const t of texts) {
          const tr = t.getBoundingClientRect();
          if (tr.right > r.right + 4 || tr.left < r.left - 4 || tr.bottom > r.bottom + 4 || tr.top < r.top - 4) {
            clippedSvgTexts++;
          }
          if (t.hasAttribute('lengthAdjust') || t.hasAttribute('textLength')) {
            squishedTexts++;
          }
          const origFs = parseFloat(t.getAttribute('data-orig-fs') || '0');
          const compFs = parseFloat(window.getComputedStyle(t).fontSize || '0');
          if (origFs > 0 && compFs > 0) {
            maxOrigFsRatio = Math.max(maxOrigFsRatio, compFs / origFs);
          }
          const isRot = /rotate\(/i.test(t.getAttribute('transform') || '');
          if (!isRot && (t.textContent || '').trim().length >= 6 && typeof t.getComputedTextLength === 'function') {
            try {
              const natLen = t.getComputedTextLength();
              const bb = t.getBBox();
              if (natLen > 12 && bb.width > 1) {
                const ar = bb.width / natLen;
                if (ar < minAspectRatio) minAspectRatio = ar;
              }
            } catch (e) {}
          }
        }

        return {
          idx,
          width: Math.round(r.width),
          height: Math.round(r.height),
          areaRatioViewport: Number(((r.width * r.height) / (vw * vh)).toFixed(3)),
          rect: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)],
          nTexts: texts.length,
          medianTextPx: medianTextPx ? Number(medianTextPx.toFixed(1)) : null,
          p25TextPx: p25TextPx ? Number(p25TextPx.toFixed(1)) : null,
          nDataMarks: dataMarks.length,
          nDimmedMarks: dimmedMarks.length,
          ephTextBoxes,
          ephOverlaps,
          clippedSvgTexts,
          squishedTexts,
          minAspectRatio: Number(minAspectRatio.toFixed(3)),
          maxOrigFsRatio: Number(maxOrigFsRatio.toFixed(3)),
        };
      });

      // Stage container area ratio
      const stageEl = document.querySelector('#stage-mount, .canvas-stage, main .stage-area');
      const stageRect = stageEl ? stageEl.getBoundingClientRect() : null;
      const totalChartArea = boardMetrics.reduce((acc, b) => acc + b.width * b.height, 0);
      const stageArea = stageRect ? Math.max(1, stageRect.width * stageRect.height) : vw * vh;

      // Visible floating HUD / tooltip boxes
      const floatSelectors = ['#float-tip', '.hover-hud', '.canvas-toolbar', '#telemetry-strip', '.zoom-hud'];
      const floatingBoxes = [];
      for (const sel of floatSelectors) {
        document.querySelectorAll(sel).forEach((el) => {
          if (isVisible(el)) {
            const r = el.getBoundingClientRect();
            floatingBoxes.push({
              selector: sel,
              text: (el.innerText || '').trim().slice(0, 80),
              rect: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)],
            });
          }
        });
      }

      // Check duplicate disagreeing zoom percentage indicators
      const zoomMatches = [];
      document.querySelectorAll('button, span, div').forEach((el) => {
        if (!isVisible(el) || el.children.length > 0) return;
        const txt = (el.textContent || '').trim();
        if (/^\d{2,3}%$/.test(txt)) {
          const r = el.getBoundingClientRect();
          // Ignore figure SVG percentages or font-size slider values inside inspector
          if (!el.closest('svg') && !el.closest('.inspector-slider-val') && !el.closest('[data-non-zoom-pct]')) {
            zoomMatches.push({ text: txt, id: el.id || '', cls: el.className || '', y: Math.round(r.top) });
          }
        }
      });

      // Visible chrome zone count (rails, sidebars, toolbars, footers, topbars)
      const chromeSelectors = [
        'header.topbar', 'nav.left-rail', 'aside.left-studio', 'nav.plugin-rail',
        'aside.plugin-host-pane', 'aside.inspector-pane', 'footer.statusbar',
        '#telemetry-strip', '#canvas-toolbar', '.zoom-hud',
      ];
      const visibleChrome = [];
      for (const sel of chromeSelectors) {
        const el = document.querySelector(sel);
        if (el && isVisible(el)) {
          const r = el.getBoundingClientRect();
          visibleChrome.push({ selector: sel, w: Math.round(r.width), h: Math.round(r.height) });
        }
      }

      // Scan visible UI text outside SVG for leaked demo tokens or raw markdown backticks
      const uiRootText = Array.from(document.querySelectorAll('header, aside, .inspector-pane, .plugin-host-pane'))
        .filter(isVisible)
        .map((n) => n.innerText || '')
        .join('\n');
      const hasRawBackticks = /`[^`\n]{1,40}`/.test(uiRootText);
      const leakedCoffeeTokens = ['Wait_Mins', 'Hub_B', 'S47..S50'].filter((tok) => uiRootText.includes(tok));

      // Check unintentional horizontal overflow in header/buttons/cards
      const overflowNodes = [];
      document.querySelectorAll('header button, .inspector-pane .card, .plugin-host-pane .card, .ev-card, .hyp-card').forEach((el) => {
        if (!isVisible(el)) return;
        const st = window.getComputedStyle(el);
        if (st.overflowX === 'auto' || st.overflowX === 'scroll') return;
        if (el.scrollWidth > el.clientWidth + 6) {
          overflowNodes.push({
            cls: el.className || el.tagName,
            scrollW: Math.round(el.scrollWidth),
            clientW: Math.round(el.clientWidth),
            text: (el.innerText || '').trim().slice(0, 48),
          });
        }
      });

      // Check topbar clipping past viewport right edge
      const clippedHeaderBtns = [];
      document.querySelectorAll('header button, header a').forEach((el) => {
        if (!isVisible(el)) return;
        const r = el.getBoundingClientRect();
        if (r.right > vw + 2) {
          clippedHeaderBtns.push({ text: (el.innerText || '').trim(), right: Math.round(r.right), vw });
        }
      });

      // Payload identity
      let primaryFigId = '';
      try {
        const pEl = document.getElementById('gloss-crystal-payload');
        if (pEl && pEl.textContent) {
          primaryFigId = JSON.parse(pEl.textContent).primary_figure_id || '';
        }
      } catch (e) {}

      return {
        viewport: { vw, vh },
        primaryFigId,
        boardCount: boardMetrics.length,
        boards: boardMetrics,
        chartToStageRatio: Number((totalChartArea / stageArea).toFixed(3)),
        chartToViewportRatio: Number((totalChartArea / (vw * vh)).toFixed(3)),
        visibleChromeCount: visibleChrome.length,
        visibleChrome,
        floatingBoxes,
        zoomMatches,
        hasRawBackticks,
        leakedCoffeeTokens,
        overflowNodesCount: overflowNodes.length,
        overflowNodes: overflowNodes.slice(0, 6),
        clippedHeaderBtns,
      };
    }"""
    )


def _check_hover_occlusion(page: Page, target_rect: dict[str, float]) -> dict[str, Any]:
    """Check whether any visible tooltip/floating HUD overlaps the hovered mark bounding box."""
    return page.evaluate(
        """(tr) => {
      const sels = ['#float-tip', '.hover-hud', '.tooltip'];
      const hits = [];
      for (const s of sels) {
        document.querySelectorAll(s).forEach((el) => {
          const st = window.getComputedStyle(el);
          if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) < 0.05) return;
          const r = el.getBoundingClientRect();
          if (r.width < 2 || r.height < 2) return;
          const ix = Math.max(0, Math.min(r.right, tr.right) - Math.max(r.left, tr.left));
          const iy = Math.max(0, Math.min(r.bottom, tr.bottom) - Math.max(r.top, tr.top));
          hits.push({
            selector: s,
            hudRect: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)],
            overlapArea: Math.round(ix * iy),
            text: (el.innerText || '').trim().slice(0, 80),
          });
        });
      }
      return { targetRect: tr, huds: hits, occluded: hits.some((h) => h.overlapArea > 0) };
    }""",
        target_rect,
    )


def _find_interactive_mark(page: Page) -> dict[str, float] | None:
    """Locate a prominent, visible genuine data mark inside the first large SVG."""
    return page.evaluate(
        """() => {
      const svgs = Array.from(document.querySelectorAll('svg'))
        .filter((s) => !s.classList.contains('ico') && !s.classList.contains('ego-svg') && s.getBoundingClientRect().width >= 180);
      if (!svgs.length) return null;
      const svg = svgs[0];
      // Prefer elements explicitly tagged as data_mark (v2), else circles inside SVG (avoiding legend background rects)
      let nodes = Array.from(svg.querySelectorAll('[data-gloss-role="data_mark"]'));
      if (!nodes.length) {
        nodes = Array.from(svg.querySelectorAll('circle[data-gloss-el]'));
      }
      if (!nodes.length) {
        nodes = Array.from(svg.querySelectorAll('rect[data-gloss-el]'));
      }
      const cands = nodes
        .map((el) => {
          const r = el.getBoundingClientRect();
          return {
            elId: el.getAttribute('data-gloss-el'),
            role: el.getAttribute('data-gloss-role') || '',
            tag: el.tagName.toLowerCase(),
            cx: r.left + r.width / 2,
            cy: r.top + r.height / 2,
            left: r.left, top: r.top, right: r.right, bottom: r.bottom,
            w: r.width, h: r.height, area: r.width * r.height,
          };
        })
        .filter((c) => c.w >= 4 && c.h >= 4 && c.w < 140 && c.h < 140 && c.cx > 40 && c.cy > 60);
      if (!cands.length) return null;
      cands.sort((a, b) => b.area - a.area);
      return cands[0];
    }"""
    )


def _build_contact_sheet(shots: list[tuple[str, Path]], out_path: Path) -> None:
    """Compose a labeled 2x3 contact sheet PNG from captured storyboard frames."""
    valid = [(lbl, p) for lbl, p in shots if p.is_file()]
    if not valid:
        return
    cols, rows = 3, 2
    tile_w, tile_h = 640, 400
    hdr_h = 30
    pad = 16
    sheet_w = cols * tile_w + (cols + 1) * pad
    sheet_h = rows * (tile_h + hdr_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (241, 245, 249))
    draw = ImageDraw.Draw(sheet)

    for idx, (label, img_p) in enumerate(valid[: cols * rows]):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (tile_w + pad)
        y0 = pad + r * (tile_h + hdr_h + pad)
        draw.rectangle([x0 - 1, y0 - 1, x0 + tile_w + 1, y0 + hdr_h + tile_h + 1], outline=(203, 213, 225), fill=(255, 255, 255))
        draw.rectangle([x0, y0, x0 + tile_w, y0 + hdr_h], fill=(15, 23, 42))
        draw.text((x0 + 10, y0 + 8), label, fill=(248, 250, 252))
        im = Image.open(img_p).convert("RGB")
        im.thumbnail((tile_w, tile_h), Image.Resampling.LANCZOS)
        ox = x0 + (tile_w - im.width) // 2
        oy = y0 + hdr_h + (tile_h - im.height) // 2
        sheet.paste(im, (ox, oy))

    sheet.save(out_path)


def verify_svg_perceptual(svg_path: Path, out_dir: Path) -> dict[str, Any]:
    """Standalone Browser Perceptual Gate for `.gloss.view` compiled SVG figures."""
    out_dir.mkdir(parents=True, exist_ok=True)
    svg_text = svg_path.read_text(encoding="utf-8")
    html_wrap = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"/>'
        '<style>html,body{margin:0;padding:12px;background:#ffffff;display:inline-block;}'
        'svg{display:block;max-width:none;}</style></head><body>'
        + svg_text
        + "</body></html>"
    )
    png_out = out_dir / f"{svg_path.stem}.perceptual.png"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
        page.set_content(html_wrap, wait_until="load")
        page.wait_for_timeout(120)
        svg_loc = page.locator("svg").first
        svg_loc.screenshot(path=str(png_out))

        metrics = page.evaluate(
            r"""() => {
          const svg = document.querySelector('svg');
          if (!svg) return { ok: false, error: 'no_svg' };
          const sr = svg.getBoundingClientRect();
          const texts = Array.from(svg.querySelectorAll('text'))
            .map((t) => {
              const r = t.getBoundingClientRect();
              const cs = window.getComputedStyle(t);
              const fill = (cs.fill || '').replace(/\s+/g, '').toLowerCase();
              const isWhiteHalo = fill === 'rgb(255,255,255)' || fill === '#fff' || fill === '#ffffff';
              const isRotated = /rotate\(/i.test(t.getAttribute('transform') || '');
              return {
                text: (t.textContent || '').trim(),
                left: r.left, top: r.top, right: r.right, bottom: r.bottom,
                w: r.width, h: r.height,
                isRotated,
                isWhiteHalo,
                fontSize: parseFloat(cs.fontSize || '0'),
              };
            })
            .filter((t) => t.text.length > 0 && t.w > 0.5 && t.h > 0.5 && !t.isWhiteHalo);

          const clipped = [];
          for (const t of texts) {
            if (t.left < sr.left - 3 || t.right > sr.right + 3 || t.top < sr.top - 3 || t.bottom > sr.bottom + 3) {
              clipped.push(t.text.slice(0, 40));
            }
          }

          const collisions = [];
          for (let i = 0; i < texts.length; i++) {
            for (let j = i + 1; j < texts.length; j++) {
              const a = texts[i], b = texts[j];
              if (a.isRotated && b.isRotated) continue;
              const ix = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
              const iy = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
              const minArea = Math.max(1, Math.min(a.w * a.h, b.w * b.h));
              if ((ix * iy) / minArea > 0.25 && ix > 3 && iy > 3) {
                collisions.push([a.text.slice(0, 28), b.text.slice(0, 28), Number(((ix * iy) / minArea).toFixed(2))]);
              }
            }
          }

          const sizes = texts.map((t) => t.h).sort((a, b) => a - b);
          return {
            ok: true,
            svgWidthPx: Math.round(sr.width),
            svgHeightPx: Math.round(sr.height),
            nTexts: texts.length,
            minTextHeightPx: sizes.length ? Number(sizes[0].toFixed(1)) : null,
            medianTextHeightPx: sizes.length ? Number(sizes[Math.floor(sizes.length / 2)].toFixed(1)) : null,
            clippedCount: clipped.length,
            clippedSamples: clipped.slice(0, 8),
            textCollisionCount: collisions.length,
            textCollisionSamples: collisions.slice(0, 8),
          };
        }"""
        )
        browser.close()

    gate = "PASS"
    if metrics.get("clippedCount", 0) > 0:
        gate = "FAIL"
    elif metrics.get("textCollisionCount", 0) > 2:
        gate = "WARN"

    return {
        "svg_path": str(svg_path),
        "preview_png": str(png_out),
        "gate_status": gate,
        "metrics": metrics,
    }


def run_canvas_audit(html_path: Path, out_dir: Path, strict_v2: bool = True) -> dict[str, Any]:
    """Run the 6-Shot Interactive Storyboard & Hard Geometry Gate against a Canvas HTML file."""
    out_dir.mkdir(parents=True, exist_ok=True)
    uri = html_path.resolve().as_uri()

    console_errors: list[str] = []
    page_errors: list[str] = []
    shots: list[tuple[str, Path]] = []
    shot_metrics: dict[str, Any] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        page = context.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )

        # SHOT 1: Cold Open (1440x900)
        page.goto(uri, wait_until="load")
        page.wait_for_timeout(450)
        s1 = out_dir / "01_cold_open.png"
        page.screenshot(path=str(s1))
        shots.append(("1. Cold Open (1440x900)", s1))
        shot_metrics["01_cold_open"] = _collect_dom_metrics(page)

        # SHOT 2: Visual-First Click directly on a genuine data mark on the figure
        mark = _find_interactive_mark(page)
        if mark:
            page.mouse.click(mark["cx"], mark["cy"])
            page.wait_for_timeout(320)
        s2 = out_dir / "02_plot_click.png"
        page.screenshot(path=str(s2))
        shots.append(("2. Plot Mark Click -> Truth & Footprints", s2))
        shot_metrics["02_plot_click"] = _collect_dom_metrics(page)
        shot_metrics["02_plot_click"]["clickedMark"] = mark
        shot_metrics["02_plot_click"]["focusBannerVisible"] = page.evaluate(
            """() => {
              const heading = document.querySelector('#reading-guide h2');
              if (heading?.offsetWidth) {
                const state = window.glossContainer.getState();
                return state.selectedEntities.includes(heading.textContent.trim());
              }
              return Boolean(document.querySelector('.focus-banner')?.offsetWidth);
            }"""
        )
        shot_metrics["02_plot_click"]["footprintRows"] = page.evaluate(
            "() => document.querySelectorAll('.fp-row, #reading-guide dl dt').length"
        )

        # SHOT 3: Hover on a genuine mark + verify visible HUD & zero occlusion
        hover_occ = {"occluded": False, "huds": []}
        if mark:
            page.mouse.move(mark["cx"], mark["cy"])
            page.wait_for_timeout(240)
            hover_occ = _check_hover_occlusion(page, mark)
        s3 = out_dir / "03_plot_hover.png"
        page.screenshot(path=str(s3))
        shots.append(("3. Mark Hover Affordance", s3))
        shot_metrics["03_plot_hover"] = _collect_dom_metrics(page)
        shot_metrics["03_plot_hover"]["hoverOcclusion"] = hover_occ

        # Move mouse away before next shot
        page.mouse.move(8, 8)
        page.wait_for_timeout(120)

        # SHOT 4: Cross-Figure Split Compare WITH active hypothesis entity focus + Filmstrip & Focus+Context check
        modern = page.locator("#btn-reader-mode").is_visible()
        pin = None
        if modern:
            page.click("#btn-reader-mode")
            other = page.locator('[data-pin-fig]:visible').first
            if other.count():
                pin = other.get_attribute("data-pin-fig")
                other.click()
                page.locator(".crystal-board").nth(1).wait_for()
        split_triggered = "workbench_pin" if pin else page.evaluate(
            """() => {
          const locHyp = document.querySelector('[data-locate-hyp]');
          if (locHyp) { locHyp.click(); return 'v2_locate_hyp_split'; }
          const v2Split = document.querySelector('[data-action="open-split"]');
          if (v2Split) { v2Split.click(); return 'v2_open_split'; }
          const legLink = document.querySelector('button[data-pmode="link"]');
          if (legLink) { legLink.click(); return 'legacy_link_mode'; }
          return 'none';
        }"""
        )
        page.wait_for_timeout(380)

        s4 = out_dir / "04_cross_figure_split.png"
        page.screenshot(path=str(s4))
        shots.append(("4. Synchronized 1+1 Split + Filmstrip", s4))
        shot_metrics["04_cross_figure_split"] = _collect_dom_metrics(page)
        shot_metrics["04_cross_figure_split"]["trigger"] = split_triggered

        # SHOT 4b/10: Semantic Graph v2.0 Ego-Graph & 1-Hop Neighborhood Ripple Check
        graph_ui_check = {
            "hasGraphTab": False,
            "egoNodes": 0,
            "egoEdges": 0,
            "radarRows": 0,
            "smartLinkPresent": False,
            "rippleTested": False,
            "rippleActive": False,
        }
        has_gtab = page.evaluate(
            """() => {
          const b = document.querySelector('[data-etab="graph"]');
          if (!b) return false;
          b.click();
          return true;
        }"""
        )
        if has_gtab:
            page.wait_for_timeout(280)
            graph_ui_check.update(
                page.evaluate(
                    """() => ({
                  hasGraphTab: true,
                  egoNodes: document.querySelectorAll('.ego-svg .ego-node-box').length,
                  egoEdges: document.querySelectorAll('.ego-svg path').length,
                  radarRows: document.querySelectorAll('.radar-row').length,
                  smartLinkPresent: Boolean(document.querySelector('[data-smart-link]')),
                })"""
                )
            )
            page.screenshot(path=str(out_dir / "10_semantic_graph_ego.png"))
            # Test 1-hop neighborhood ripple toggle if available on current selection
            has_rip = page.evaluate(
                """() => {
              const r = document.querySelector('[data-action="toggle-neighborhood"]');
              if (!r) return false;
              r.click();
              return true;
            }"""
            )
            if has_rip:
                page.wait_for_timeout(240)
                graph_ui_check["rippleTested"] = True
                graph_ui_check["rippleActive"] = page.evaluate(
                    "() => Boolean(document.querySelector('[data-action=\"toggle-neighborhood\"].active'))"
                )
                page.screenshot(path=str(out_dir / "11_neighborhood_ripple.png"))
                page.evaluate("() => { const r = document.querySelector('[data-action=\"toggle-neighborhood\"]'); if (r) r.click(); }")
                page.wait_for_timeout(120)
            # Return to verdicts tab before proceeding
            page.evaluate("() => { const b = document.querySelector('[data-etab=\"verdicts\"], [data-dock-tab=\"inspect\"]'); if (b) b.click(); }")
            page.wait_for_timeout(180)
        shot_metrics["graph_ui_check"] = graph_ui_check

        # Check Explore Filmstrip & Focus+Context (主+辅) + Overview (全览)
        multi_explore = {
            "filmstripVisible": False,
            "filmCardCount": 0,
            "filmHitBadges": 0,
            "focusBoardCount": 0,
            "gridBoardCount": 0,
        }
        multi_explore.update(
            page.evaluate(
                """() => {
              const bar = document.getElementById('filmstrip-bar');
              const vis = Boolean(bar && window.getComputedStyle(bar).display !== 'none');
              return {
                filmstripVisible: vis,
                filmCardCount: bar ? bar.querySelectorAll('.film-card').length : 0,
                filmHitBadges: bar ? bar.querySelectorAll('.film-hit').length : 0,
              };
            }"""
            )
        )
        has_focus_btn = page.evaluate(
            """() => {
          const b = document.querySelector('[data-elayout="focus"]');
          if (!b) return false;
          b.click();
          return true;
        }"""
        )
        if has_focus_btn:
            page.wait_for_timeout(340)
            s4b = out_dir / "04b_explore_focus.png"
            page.screenshot(path=str(s4b))
            m_focus = _collect_dom_metrics(page)
            multi_explore["focusBoardCount"] = m_focus["boardCount"]
            multi_explore["focusScreenshot"] = str(s4b)

        has_grid_btn = page.evaluate(
            """() => {
          const b = document.querySelector('[data-elayout="grid"]');
          if (!b) return false;
          b.click();
          return true;
        }"""
        )
        if has_grid_btn:
            page.wait_for_timeout(340)
            s4c = out_dir / "04c_explore_grid.png"
            page.screenshot(path=str(s4c))
            m_grid = _collect_dom_metrics(page)
            multi_explore["gridBoardCount"] = m_grid["boardCount"]
            multi_explore["gridScreenshot"] = str(s4c)

        shot_metrics["multi_explore"] = multi_explore

        # SHOT 5: Switch to Style / Publication Mode (Multi-Panel Plate on multi-figure projects!)
        if modern:
            if pin:
                page.locator("[data-pin-fig]").evaluate_all(
                    "(nodes,id) => nodes.find(n=>n.dataset.pinFig===id).click()", pin)
                page.locator(".crystal-board").nth(1).wait_for(state="detached")
            page.click("#btn-ui-mode")
            page.locator('body[data-ui-mode="edit"]').wait_for()
        style_triggered = "workbench_edit" if modern else page.evaluate(
            """() => {
          const v2Style = document.querySelector('button[data-mode="style"]');
          if (v2Style) { v2Style.click(); return 'v2_style'; }
          const legRefine = document.querySelector('button[data-pmode="refine"]');
          if (legRefine) { legRefine.click(); return 'legacy_refine'; }
          return 'none';
        }"""
        )
        page.wait_for_timeout(420)

        plate_check = {
            "isPlateMode": False,
            "panelCount": 0,
            "panelLetters": [],
            "plateDimmedMarks": 0,
            "plateColorblindPanelsChanged": 0,
            "compositeSvgValid": False,
            "compositeSvgPath": "",
        }
        is_plate = page.evaluate("() => Boolean(document.querySelector('.journal-plate'))")
        if is_plate:
            plate_info = page.evaluate(
                """() => {
              const letters = Array.from(document.querySelectorAll('.journal-plate .panel-letter')).map((e) => (e.textContent || '').trim());
              const panels = document.querySelectorAll('.journal-plate .plate-panel').length;
              return { panelCount: panels, panelLetters: letters };
            }"""
            )
            m_plate = _collect_dom_metrics(page)
            plate_check["isPlateMode"] = True
            plate_check["panelCount"] = plate_info["panelCount"]
            plate_check["panelLetters"] = plate_info["panelLetters"]
            plate_check["plateDimmedMarks"] = sum(b["nDimmedMarks"] for b in m_plate["boards"])

            s5_plate = out_dir / "05_style_multi_plate.png"
            page.screenshot(path=str(s5_plate))
            shots.append(("5. Multi-Panel Journal Plate (A/B/C/D)", s5_plate))
            shot_metrics["05_style_plate"] = m_plate

            # Test Plate-Wide Unified Colorblind Sync across multiple panels!
            before_panel_fills = page.evaluate(
                """() => Array.from(document.querySelectorAll('.plate-panel')).map((p) =>
                  Array.from(p.querySelectorAll('[data-gloss-role="data_mark"]')).map((n) => {
                    const cs = window.getComputedStyle(n);
                    return cs.fill + '|' + cs.stroke;
                  })
                )"""
            )
            page.evaluate("() => { const b = document.getElementById('btn-plate-colorblind'); if (b) b.click(); }")
            page.wait_for_timeout(320)
            after_panel_fills = page.evaluate(
                """() => Array.from(document.querySelectorAll('.plate-panel')).map((p) =>
                  Array.from(p.querySelectorAll('[data-gloss-role="data_mark"]')).map((n) => {
                    const cs = window.getComputedStyle(n);
                    return cs.fill + '|' + cs.stroke;
                  })
                )"""
            )
            changed_panels = sum(
                1 for b_arr, a_arr in zip(before_panel_fills, after_panel_fills) if b_arr != a_arr
            )
            plate_check["plateColorblindPanelsChanged"] = changed_panels
            s5_cb = out_dir / "05b_style_plate_colorblind.png"
            page.screenshot(path=str(s5_cb))
            plate_check["plateColorblindScreenshot"] = str(s5_cb)

            # Export actual composite multi-panel SVG and verify structure!
            comp_svg = page.evaluate("() => typeof window.__glossExportCompositeSvg === 'function' ? window.__glossExportCompositeSvg() : ''")
            if comp_svg and "<svg" in comp_svg and "mm\"" in comp_svg:
                comp_path = out_dir / "exported_composite_plate.svg"
                comp_path.write_text(comp_svg, encoding="utf-8")
                plate_check["compositeSvgPath"] = str(comp_path)
                nested_count = len(re.findall(r"<svg\s+x=", comp_svg))
                has_letters = all(f">{ltr}</text>" in comp_svg for ltr in plate_info["panelLetters"][:2])
                plate_check["compositeSvgValid"] = nested_count >= 2 and has_letters
                plate_check["compositeNestedSvgs"] = nested_count

            # Restore plate before entering single-panel refinement
            page.evaluate("() => { const b = document.getElementById('btn-plate-reset'); if (b) b.click(); }")
            page.wait_for_timeout(200)

            # Drill into Single-Panel Refinement Scope
            page.evaluate("() => { const b = document.querySelector('[data-style-scope=\"single\"]'); if (b) b.click(); }")
            page.wait_for_timeout(320)

        shot_metrics["plate_check"] = plate_check

        # Single-Panel Style Refinement checks (select a text element, palette, callout, curtain, undo, Cmd+K)
        page.evaluate(
            """() => {
          const svg = Array.from(document.querySelectorAll('svg'))
            .find((s) => !s.classList.contains('ico') && s.getBoundingClientRect().width >= 180);
          if (!svg) return;
          const t = Array.from(svg.querySelectorAll('text[data-gloss-el]')).find((n) => (n.textContent || '').trim().length > 10);
          if (t) {
            const r = t.getBoundingClientRect();
            t.dispatchEvent(new MouseEvent('click', { bubbles: true, clientX: r.left + 8, clientY: r.top + 4 }));
          }
        }"""
        )
        page.wait_for_timeout(240)
        s5 = out_dir / "05_style_single.png"
        page.screenshot(path=str(s5))
        if not is_plate:
            shots.append(("5. Publication Style Mode", s5))
        shot_metrics["05_style_mode"] = _collect_dom_metrics(page)
        shot_metrics["05_style_mode"]["trigger"] = style_triggered
        shot_metrics["05_style_mode"]["selectedTextInput"] = page.evaluate(
            "() => Boolean(document.getElementById('style-text-inp'))"
        )

        # Verify Curtain Compare centering + REAL Palette Color Diff + Undo + Callout + Cmd+K
        curtain_check = {"tested": False, "centered": True, "centerOffsetPx": 0}
        pro_check = {"tested": False, "paletteChangedMarks": 0, "undoRestored": False, "calloutCreated": False, "cmdItems": 0, "syntaxHighlightLines": 0}
        if style_triggered == "v2_style":
            pro_check["tested"] = True
            # 1. Measure real computed fill colors of data marks BEFORE palette switch
            before_fills = page.evaluate(
                """() => Array.from(document.querySelectorAll('.sheet-svg-wrap > svg [data-gloss-role="data_mark"]'))
                .slice(0, 30).map((n) => window.getComputedStyle(n).fill)"""
            )
            # Click colorblind-safe preset (or continuous cividis ramp)
            page.evaluate(
                """() => {
              const cb = document.querySelector('[data-preset-id="colorblind-safe"]') || document.querySelector('[data-ramp-id="cividis"]');
              if (cb) cb.click();
            }"""
            )
            page.wait_for_timeout(280)
            after_fills = page.evaluate(
                """() => Array.from(document.querySelectorAll('.sheet-svg-wrap > svg [data-gloss-role="data_mark"]'))
                .slice(0, 30).map((n) => window.getComputedStyle(n).fill)"""
            )
            changed = sum(1 for a, b in zip(before_fills, after_fills) if a != b)
            pro_check["paletteChangedMarks"] = changed

            # 2. Test Locked-Anchor Callout Pinning on a genuine mark
            if mark:
                page.evaluate("() => { const b = document.querySelector('[data-sheet-action=\"toggle-callout\"]'); if (b) b.click(); }")
                page.wait_for_timeout(120)
                m_style = _find_interactive_mark(page)
                if m_style:
                    page.mouse.click(m_style["cx"], m_style["cy"])
                    page.wait_for_timeout(220)
            n_callouts = page.evaluate("() => document.querySelectorAll('#gloss-user-callouts line').length")
            pro_check["calloutCreated"] = n_callouts > 0

            # Capture showcase screenshot of Cividis/Colorblind + Callout + Curtain!
            has_curt = page.evaluate("() => { const b = document.getElementById('btn-toggle-curtain'); if (!b) return false; b.click(); return true; }")
            if has_curt:
                page.wait_for_timeout(240)
                curtain_check = page.evaluate(
                    """() => {
                  const svg = Array.from(document.querySelectorAll('.sheet-svg-wrap > svg'))[0];
                  const curt = document.querySelector('.curtain-overlay');
                  const hdl = document.querySelector('.curtain-handle');
                  if (!svg || !curt || !hdl) return { tested: true, centered: false, centerOffsetPx: 999 };
                  const sr = svg.getBoundingClientRect();
                  const cr = curt.getBoundingClientRect();
                  const hr = hdl.getBoundingClientRect();
                  const dx = Math.abs((sr.left + sr.width / 2) - (cr.left + cr.width / 2));
                  const hRatio = (hr.left - cr.left) / Math.max(1, cr.width);
                  return {
                    tested: true,
                    centered: dx <= 16 && Math.abs(sr.width - cr.width) <= 8 && hRatio > 0.35 && hRatio < 0.65,
                    centerOffsetPx: Math.round(dx),
                    handleRatio: Number(hRatio.toFixed(2)),
                  };
                }"""
                )
                page.screenshot(path=str(out_dir / "08_style_curtain_cividis.png"))
                page.evaluate("() => { const b = document.getElementById('btn-toggle-curtain'); if (b) b.click(); }")
                page.wait_for_timeout(120)

            # 3. Test Undo restores original state cleanly (undo callout + undo palette)
            page.evaluate(
                """() => {
              const u1 = document.querySelector('[data-sheet-action="undo"]');
              if (u1 && !u1.disabled) u1.click();
            }"""
            )
            page.wait_for_timeout(140)
            page.evaluate(
                """() => {
              const u2 = document.querySelector('[data-sheet-action="undo"]');
              if (u2 && !u2.disabled) u2.click();
            }"""
            )
            page.wait_for_timeout(180)
            restored_fills = page.evaluate(
                """() => Array.from(document.querySelectorAll('.sheet-svg-wrap > svg [data-gloss-role="data_mark"]'))
                .slice(0, 30).map((n) => window.getComputedStyle(n).fill)"""
            )
            pro_check["undoRestored"] = (restored_fills == before_fills)

            # 4. Test Cmd+K Universal Search Palette
            page.evaluate("() => { const b = document.getElementById('btn-cmd-palette'); if (b) b.click(); }")
            page.wait_for_timeout(180)
            pro_check["cmdItems"] = page.evaluate("() => document.querySelectorAll('#cmd-results .cmd-item').length")
            page.screenshot(path=str(out_dir / "09_cmd_palette.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)

        shot_metrics["curtain_check"] = curtain_check
        shot_metrics["pro_check"] = pro_check

        # Verify AI Widget tab renders cleanly with non-empty iframe content (if present)
        ai_widget_info = {"present": False, "renderedChars": 0}
        if modern:
            page.click("#btn-ui-mode")
            page.locator('body[data-ui-mode="review"]').wait_for()
        # Switch back to single Explore layout before compact pane shot
        page.evaluate(
            """() => {
          const v2Exp = document.querySelector('button[data-mode="explore"]');
          if (v2Exp) v2Exp.click();
          const s1 = document.querySelector('[data-elayout="single"]');
          if (s1) s1.click();
        }"""
        )
        page.wait_for_timeout(240)
        has_widget_tab = page.evaluate(
            """() => {
          const btn = document.querySelector('[data-etab="widget"], [data-dock-tab="artifacts"]');
          if (!btn) return false;
          btn.click();
          return true;
        }"""
        )
        if has_widget_tab:
            page.wait_for_timeout(450)
            s_ai = out_dir / "07_ai_widget.png"
            page.screenshot(path=str(s_ai))
            iframe_chars = 0
            for fr in page.frames:
                if fr != page.main_frame:
                    try:
                        txt_len = fr.evaluate("() => (document.body && document.body.innerText || '').trim().length")
                        iframe_chars = max(iframe_chars, int(txt_len or 0))
                    except Exception:
                        pass
            ai_widget_info = {"present": True, "renderedChars": iframe_chars, "screenshot": str(s_ai)}
            # Return to verdicts tab before compact pane shot
            page.evaluate("() => { const b = document.querySelector('[data-etab=\"verdicts\"], [data-dock-tab=\"inspect\"]'); if (b) b.click(); }")
            page.wait_for_timeout(180)
        shot_metrics["ai_widget"] = ai_widget_info

        # SHOT 6: Compact MCP Side-Pane / Small Laptop Viewport (1024x768) back in Explore mode
        page.set_viewport_size({"width": 1024, "height": 768})
        page.wait_for_timeout(360)
        s6 = out_dir / "06_compact_pane.png"
        page.screenshot(path=str(s6))
        shots.append(("6. Compact Pane (1024x768)", s6))
        shot_metrics["06_compact_pane"] = _collect_dom_metrics(page)

        browser.close()

    contact_sheet = out_dir / "contact_sheet.png"
    _build_contact_sheet(shots, contact_sheet)

    # Evaluate Hard Geometry & State Invariants
    checks: list[CheckResult] = []
    m1 = shot_metrics["01_cold_open"]
    m2 = shot_metrics["02_plot_click"]
    m3 = shot_metrics["03_plot_hover"]
    m4 = shot_metrics["04_cross_figure_split"]
    m5 = shot_metrics["05_style_mode"]
    m6 = shot_metrics["06_compact_pane"]

    # 1. Runtime errors
    err_total = len(console_errors) + len(page_errors)
    checks.append(
        CheckResult(
            id="runtime_errors",
            status="PASS" if err_total == 0 else "FAIL",
            summary=f"{err_total} console/page errors across 6 shots",
            details={"console_errors": console_errors, "page_errors": page_errors},
        )
    )

    # 2. Chrome simplicity & Figure prominence on Cold Open
    c_count = m1["visibleChromeCount"]
    stage_ratio = m1["chartToStageRatio"]
    vp_ratio = m1["chartToViewportRatio"]
    prom_ok = c_count <= 3 and stage_ratio >= 0.45 and vp_ratio >= 0.28
    checks.append(
        CheckResult(
            id="chrome_and_figure_prominence",
            status="PASS" if prom_ok else "FAIL",
            summary=f"chrome_zones={c_count} (<=3), chart/stage={stage_ratio:.1%} (>=45%), chart/viewport={vp_ratio:.1%} (>=28%)",
            details={
                "visibleChrome": m1["visibleChrome"],
                "chartToStageRatio": stage_ratio,
                "chartToViewportRatio": vp_ratio,
            },
        )
    )

    # 3. Real Screen Typography Legibility (true 1:1 R proportions: single view >= 9.0px, side-by-side 1+1 >= 7.0px)
    single_meds = [
        b["medianTextPx"]
        for m in [m1, m5]
        for b in m["boards"]
        if b["medianTextPx"] is not None
    ]
    split_meds = [b["medianTextPx"] for b in m4["boards"] if b["medianTextPx"] is not None]
    min_single_px = min(single_meds) if single_meds else 0.0
    min_split_px = min(split_meds) if split_meds else 999.0
    leg_details: dict[str, Any] = {
        "cold_open": {"boardCount": m1["boardCount"], "medianTextPx": [b["medianTextPx"] for b in m1["boards"]]},
        "split_compare": {"boardCount": m4["boardCount"], "medianTextPx": split_meds},
        "style_mode": {"boardCount": m5["boardCount"], "medianTextPx": [b["medianTextPx"] for b in m5["boards"]]},
    }
    leg_ok = min_single_px >= 9.0 and min_split_px >= 7.0 and m4["boardCount"] <= 2
    checks.append(
        CheckResult(
            id="screen_typography_legibility",
            status="PASS" if leg_ok else "FAIL",
            summary=f"single_min={min_single_px:.1f}px (>=9.0px), split_min={min_split_px:.1f}px (>=7.0px), compare_boards={m4['boardCount']} (<=2)",
            details=leg_details,
        )
    )

    # 4. Hover zero occlusion + Zero ephemeral SVG text boxes / overlaps
    hover_occ_flag = bool(m3.get("hoverOcclusion", {}).get("occluded"))
    eph_boxes = sum(b["ephTextBoxes"] for m in [m1, m2, m3, m4, m5] for b in m["boards"])
    eph_ov = sum(b["ephOverlaps"] for m in [m1, m2, m3, m4, m5] for b in m["boards"])
    occ_ok = (not hover_occ_flag) and eph_boxes == 0 and eph_ov == 0
    checks.append(
        CheckResult(
            id="zero_occlusion_and_svg_pollution",
            status="PASS" if occ_ok else "FAIL",
            summary=f"hover_occluded={hover_occ_flag}, svg_overlay_textboxes={eph_boxes}, overlay_collisions={eph_ov}",
            details={"hoverOcclusion": m3.get("hoverOcclusion")},
        )
    )

    # 5. Style Mode strict orthogonality (zero leftover dimming in both Plate & Single modes; single scope == 1 board)
    s5_boards = m5["boardCount"]
    s5_dimmed = sum(b["nDimmedMarks"] for b in m5["boards"])
    plc = shot_metrics.get("plate_check") or {}
    plate_dim = int(plc.get("plateDimmedMarks") or 0)
    ortho_ok = s5_boards == 1 and s5_dimmed == 0 and plate_dim == 0
    checks.append(
        CheckResult(
            id="style_mode_orthogonality",
            status="PASS" if ortho_ok else "FAIL",
            summary=f"single_style_boards={s5_boards} (==1), single_dimmed={s5_dimmed} (==0), plate_dimmed={plate_dim} (==0)",
            details={"boards": m5["boards"], "plate_check": plc},
        )
    )

    # 6. Hygiene: zero leaked demo strings, zero raw backticks, no conflicting duplicate zoom badges
    all_metrics = [m1, m2, m3, m4, m5, m6]
    is_coffee = "store_promo" in str(m1.get("primaryFigId", ""))
    leaked = [] if is_coffee else sorted({t for m in all_metrics for t in m["leakedCoffeeTokens"]})
    raw_bt = any(m["hasRawBackticks"] for m in all_metrics)
    dup_zoom = []
    for k, m in shot_metrics.items():
        if not isinstance(m, dict) or "zoomMatches" not in m:
            continue
        vals = sorted({z["text"] for z in m["zoomMatches"]})
        if len(vals) > 1:
            dup_zoom.append({k: vals})
    hygiene_ok = len(leaked) == 0 and (not raw_bt) and len(dup_zoom) == 0
    checks.append(
        CheckResult(
            id="copy_and_indicator_hygiene",
            status="PASS" if hygiene_ok else "FAIL",
            summary=f"leaked_demo={leaked}, raw_backticks={raw_bt}, conflicting_zooms={dup_zoom}",
            details={"leaked": leaked, "raw_backticks": raw_bt, "conflicting_zooms": dup_zoom},
        )
    )

    # 7. Layout overflow & responsive compact viewport check
    clipped_hdr = sum(len(m["clippedHeaderBtns"]) for m in all_metrics)
    overflow_cards = sum(m["overflowNodesCount"] for m in all_metrics)
    layout_ok = clipped_hdr == 0 and overflow_cards == 0 and m6["boardCount"] >= 1
    checks.append(
        CheckResult(
            id="responsive_layout_no_clipping",
            status="PASS" if layout_ok else "FAIL",
            summary=f"clipped_header_btns={clipped_hdr}, overflow_cards={overflow_cards}, compact_boards={m6['boardCount']}",
            details={
                "compact_clipped_hdr": m6["clippedHeaderBtns"],
                "sample_overflows": [n for m in all_metrics for n in m["overflowNodes"]][:6],
            },
        )
    )

    # 8. Real Interactive Responsiveness (click mark -> focus banner, hover -> HUD, widget & curtain geometry)
    click_ok = bool(m2.get("focusBannerVisible"))
    hover_hud_ok = len((m3.get("hoverOcclusion") or {}).get("huds") or []) > 0
    ai_info = shot_metrics.get("ai_widget") or {}
    ai_ok = (not ai_info.get("present")) or (int(ai_info.get("renderedChars") or 0) > 20)
    curt_info = shot_metrics.get("curtain_check") or {}
    curt_ok = (not curt_info.get("tested")) or bool(curt_info.get("centered"))
    inter_ok = click_ok and hover_hud_ok and ai_ok and curt_ok
    checks.append(
        CheckResult(
            id="interactive_affordance_and_widgets",
            status="PASS" if inter_ok else "FAIL",
            summary=f"click_focus={click_ok}, footprints={m2.get('footprintRows', 0)}, hover_hud={hover_hud_ok}, ai_widget_chars={ai_info.get('renderedChars', 0)}, curtain_centered={curt_ok}",
            details={"ai_widget": ai_info, "curtain_check": curt_info, "clickedMark": m2.get("clickedMark")},
        )
    )

    # 9. Pro Studio Depth (REAL palette color change, Undo restore, Locked Callout, Cmd+K search)
    pc = shot_metrics.get("pro_check") or {}
    if pc.get("tested"):
        pro_ok = (
            int(pc.get("paletteChangedMarks") or 0) > 0
            and bool(pc.get("undoRestored"))
            and bool(pc.get("calloutCreated"))
            and int(pc.get("cmdItems") or 0) >= 5
        )
        checks.append(
            CheckResult(
                id="pro_studio_workflows",
                status="PASS" if pro_ok else "FAIL",
                summary=f"palette_changed_marks={pc.get('paletteChangedMarks')}, undo_restored={pc.get('undoRestored')}, callout={pc.get('calloutCreated')}, cmd_k_items={pc.get('cmdItems')}",
                details=pc,
            )
        )

    # 10. SVG Text Proportion Integrity (Zero svglite spacingAndGlyphs squishing, natural aspect >= 0.90, exact R font-size)
    squished = sum(b.get("squishedTexts", 0) for b in m1["boards"] + m5["boards"])
    min_ar = min([b.get("minAspectRatio", 1.0) for b in m1["boards"] + m5["boards"]] or [1.0])
    max_fs_r = max([b.get("maxOrigFsRatio", 1.0) for b in m1["boards"] + m5["boards"]] or [1.0])
    prop_ok = squished == 0 and min_ar >= 0.90 and max_fs_r <= 1.05
    checks.append(
        CheckResult(
            id="svg_text_proportion_integrity",
            status="PASS" if prop_ok else "FAIL",
            summary=f"squished_texts={squished} (==0), min_text_aspect={min_ar:.3f} (>=0.90), max_fs_drift={max_fs_r:.3f} (<=1.05)",
            details={"cold_open_boards": m1["boards"], "style_boards": m5["boards"]},
        )
    )

    # 11. Multi-Figure Explore Filmstrip/Focus & Multi-Panel Journal Plate Composer + Composite Export
    me = shot_metrics.get("multi_explore") or {}
    if plc.get("isPlateMode") or me.get("filmCardCount", 0) >= 2:
        multi_ok = (
            bool(me.get("filmstripVisible"))
            and int(me.get("filmCardCount") or 0) >= 2
            and int(me.get("focusBoardCount") or 0) >= 2
            and bool(plc.get("isPlateMode"))
            and int(plc.get("panelCount") or 0) >= 2
            and int(plc.get("plateColorblindPanelsChanged") or 0) >= 2
            and bool(plc.get("compositeSvgValid"))
        )
        checks.append(
            CheckResult(
                id="multi_figure_explore_and_plate_composer",
                status="PASS" if multi_ok else "FAIL",
                summary=(
                    f"filmstrip_cards={me.get('filmCardCount')}, focus_boards={me.get('focusBoardCount')}, "
                    f"plate_panels={plc.get('panelCount')} ({'/'.join(plc.get('panelLetters') or [])}), "
                    f"plate_cb_panels={plc.get('plateColorblindPanelsChanged')}, composite_svg_ok={plc.get('compositeSvgValid')}"
                ),
                details={"multi_explore": me, "plate_check": plc},
            )
        )

    # 12. Semantic Graph v2.0 Ego-Graph, Variable Radar, Smart Link & 1-Hop Ripple
    gu = shot_metrics.get("graph_ui_check") or {}
    if gu.get("hasGraphTab"):
        graph_ok = (
            int(gu.get("egoNodes") or 0) >= 2
            and int(gu.get("egoEdges") or 0) >= 2
            and bool(gu.get("smartLinkPresent"))
            and ((not gu.get("rippleTested")) or bool(gu.get("rippleActive")))
        )
        checks.append(
            CheckResult(
                id="semantic_graph_ego_and_ripple",
                status="PASS" if graph_ok else "FAIL",
                summary=(
                    f"ego_nodes={gu.get('egoNodes')}, ego_edges={gu.get('egoEdges')}, "
                    f"radar_rows={gu.get('radarRows')}, smart_link={gu.get('smartLinkPresent')}, "
                    f"ripple_active={gu.get('rippleActive')}"
                ),
                details=gu,
            )
        )

    n_fail = sum(1 for c in checks if c.status == "FAIL")
    report = {
        "html_path": str(html_path),
        "gate_status": "PASS" if n_fail == 0 else "FAIL",
        "passed": len(checks) - n_fail,
        "failed": n_fail,
        "total_checks": len(checks),
        "checks": [c.to_dict() for c in checks],
        "contact_sheet": str(contact_sheet),
        "shots": {lbl: str(p) for lbl, p in shots},
        "shot_metrics": shot_metrics,
    }
    (out_dir / "audit_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Playwright Visual Verification Harness for gloss-tools")
    parser.add_argument("--html", type=Path, default=DEFAULT_HTML, help="Path to .gloss.html or canvas HTML")
    parser.add_argument("--verify-svg", type=Path, default=None, help="Run standalone SVG perceptual check")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("/tmp/gloss_visual_audit"),
        help="Output directory for PNG storyboard and audit_report.json",
    )
    args = parser.parse_args()

    if args.verify_svg is not None:
        res = verify_svg_perceptual(args.verify_svg, args.out_dir)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["gate_status"] != "FAIL" else 1

    res = run_canvas_audit(args.html, args.out_dir)
    print(f"=== Gloss Visual Audit: {res['gate_status']} ({res['passed']}/{res['total_checks']} passed) ===")
    for chk in res["checks"]:
        print(f"  [{chk['status']}] {chk['id']}: {chk['summary']}")
    print(f"  Contact sheet: {res['contact_sheet']}")
    print(f"  JSON report:   {args.out_dir / 'audit_report.json'}")
    return 0 if res["gate_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
