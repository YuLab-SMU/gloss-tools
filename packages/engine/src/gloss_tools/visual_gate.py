"""Optional Browser Perceptual Visual Gate for `.gloss.view` compiled SVGs (`glt view check-visual`).

Lazily imports `playwright` so `gloss-tools` stays zero-dependency for standard pure-Python workflows.
Measures true Chromium rendered glyph bounding boxes: viewport clipping, unrotated text-on-text
collisions, minimum legible text pixel height, and emits a 2x HiDPI PNG preview for multimodal VLM review.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def check_svg_visual(
    svg_path: str | Path,
    out_dir: str | Path | None = None,
    min_text_px: float = 5.0,
) -> dict[str, Any]:
    """Render an SVG in headless Chromium and audit real visual typography & clipping."""
    src = Path(svg_path).resolve()
    if not src.is_file():
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "SVG_NOT_FOUND",
            "summary": f"SVG file not found: {src}",
        }

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {
            "ok": False,
            "gate_status": "WARN",
            "error_code": "PLAYWRIGHT_NOT_INSTALLED",
            "summary": "Optional dependency `playwright` is not installed for browser visual verification.",
            "retry_guidance": "Install playwright (`pip install playwright && playwright install chromium`) to enable `glt view check-visual`.",
        }

    dest = Path(out_dir).resolve() if out_dir else src.parent
    dest.mkdir(parents=True, exist_ok=True)
    png_out = dest / f"{src.stem}.perceptual.png"

    svg_text = src.read_text(encoding="utf-8")
    html_wrap = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"/>'
        "<style>html,body{margin:0;padding:12px;background:#ffffff;display:inline-block;}"
        "svg{display:block;max-width:none;}</style></head><body>"
        + svg_text
        + "</body></html>"
    )

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1400, "height": 960}, device_scale_factor=2)
        page.set_content(html_wrap, wait_until="load")
        page.wait_for_timeout(120)
        page.locator("svg").first.screenshot(path=str(png_out))

        metrics = page.evaluate(
            r"""() => {
          const svg = document.querySelector('svg');
          if (!svg) return { ok: false, error: 'no_svg' };
          const sr = svg.getBoundingClientRect();
          const parseRgb = (cssCol) => {
            const m = String(cssCol || '').match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)/i);
            if (!m) return null;
            return [Number(m[1]) / 255, Number(m[2]) / 255, Number(m[3]) / 255];
          };
          const relLum = (rgb) => {
            if (!rgb) return null;
            const lin = rgb.map((c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)));
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
          };
          const contrastRatio = (c1, c2) => {
            const l1 = relLum(c1), l2 = relLum(c2);
            if (l1 === null || l2 === null) return null;
            const hi = Math.max(l1, l2), lo = Math.min(l1, l2);
            return (hi + 0.05) / (lo + 0.05);
          };

          const texts = Array.from(svg.querySelectorAll('text'))
            .map((t) => {
              const r = t.getBoundingClientRect();
              const cs = window.getComputedStyle(t);
              const fill = (cs.fill || '').replace(/\s+/g, '').toLowerCase();
              const isWhiteHalo = fill === 'rgb(255,255,255)' || fill === '#fff' || fill === '#ffffff';
              const isRotated = /rotate\(/i.test(t.getAttribute('transform') || '');
              const op = Number(cs.opacity || '1');
              return {
                text: (t.textContent || '').trim(),
                left: r.left, top: r.top, right: r.right, bottom: r.bottom,
                w: r.width, h: r.height,
                rgb: parseRgb(cs.fill),
                opacity: op,
                isRotated,
                isWhiteHalo,
              };
            })
            .filter((t) => t.text.length > 0 && t.w > 0.5 && t.h > 0.5 && !t.isWhiteHalo && t.opacity > 0.05);

          const lowContrastTexts = [];
          for (const t of texts) {
            const cr = contrastRatio(t.rgb, [1, 1, 1]);
            if (cr !== null && cr < 2.8) {
              lowContrastTexts.push([t.text.slice(0, 32), Number(cr.toFixed(2))]);
            }
          }

          const circles = Array.from(svg.querySelectorAll('circle'))
            .map((c) => {
              const r = c.getBoundingClientRect();
              return { cx: 0.5 * (r.left + r.right), cy: 0.5 * (r.top + r.bottom), w: r.width, h: r.height };
            })
            .filter((c) => c.w > 1.0 && c.h > 1.0);
          let textOverMarkCount = 0;
          for (const t of texts) {
            if (t.isRotated) continue;
            for (const c of circles) {
              if (c.cx >= t.left + 1 && c.cx <= t.right - 1 && c.cy >= t.top + 1 && c.cy <= t.bottom - 1) {
                textOverMarkCount += 1;
                break;
              }
            }
          }

          const clipped = [];
          for (const t of texts) {
            if (t.left < sr.left - 3 || t.right > sr.right + 3 || t.top < sr.top - 3 || t.bottom > sr.bottom + 3) {
              clipped.push(t.text.slice(0, 48));
            }
          }

          // Check real text-on-text collisions (skip axis-aligned bounding-box false positives between rotated ticks)
          const collisions = [];
          for (let i = 0; i < texts.length; i++) {
            for (let j = i + 1; j < texts.length; j++) {
              const a = texts[i], b = texts[j];
              if (a.isRotated && b.isRotated) continue;
              const ix = Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left));
              const iy = Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
              const minArea = Math.max(1, Math.min(a.w * a.h, b.w * b.h));
              if ((ix * iy) / minArea > 0.25 && ix > 3 && iy > 3) {
                collisions.push([a.text.slice(0, 32), b.text.slice(0, 32), Number(((ix * iy) / minArea).toFixed(2))]);
              }
            }
          }

          const imgs = Array.from(svg.querySelectorAll('image'));
          const brokenImages = imgs.filter((im) => !im.getAttribute('href') && !im.getAttribute('xlink:href')).length;
          const sizes = texts.map((t) => t.h).sort((a, b) => a - b);
          return {
            ok: true,
            svgWidthPx: Math.round(sr.width),
            svgHeightPx: Math.round(sr.height),
            nTexts: texts.length,
            nImages: imgs.length,
            brokenImages,
            minTextHeightPx: sizes.length ? Number(sizes[0].toFixed(1)) : null,
            medianTextHeightPx: sizes.length ? Number(sizes[Math.floor(sizes.length / 2)].toFixed(1)) : null,
            clippedCount: clipped.length,
            clippedSamples: clipped.slice(0, 8),
            textCollisionCount: collisions.length,
            textCollisionSamples: collisions.slice(0, 8),
            lowContrastTextCount: lowContrastTexts.length,
            lowContrastSamples: lowContrastTexts.slice(0, 6),
            textOverMarkCount,
          };
        }"""
        )
        browser.close()

    gate = "PASS"
    issues: list[str] = []
    if metrics.get("brokenImages", 0) > 0:
        gate = "FAIL"
        issues.append(f"{metrics['brokenImages']} <image> colorbar/raster elements missing valid href/xlink:href")
    if metrics.get("textCollisionCount", 0) > 0:
        gate = "FAIL"
        issues.append(f"{metrics['textCollisionCount']} unrotated text-on-text collisions detected")
    if metrics.get("clippedCount", 0) > 0:
        if gate == "PASS":
            gate = "WARN"
        issues.append(f"{metrics['clippedCount']} text elements extend past SVG viewport bounds")
    if metrics.get("minTextHeightPx") is not None and float(metrics["minTextHeightPx"]) < min_text_px:
        if gate == "PASS":
            gate = "WARN"
        issues.append(f"minTextHeightPx={metrics['minTextHeightPx']}px < {min_text_px}px")
    if metrics.get("lowContrastTextCount", 0) > 0:
        if gate == "PASS":
            gate = "WARN"
        issues.append(f"{metrics['lowContrastTextCount']} text labels have low WCAG contrast (< 2.8:1 against white)")
    if metrics.get("textOverMarkCount", 0) > 0:
        if gate == "PASS":
            gate = "WARN"
        issues.append(f"{metrics['textOverMarkCount']} unrotated text labels directly occlude data mark centers")

    return {
        "ok": gate != "FAIL",
        "gate_status": gate,
        "svg_path": str(src),
        "preview_png": str(png_out),
        "issues": issues,
        "metrics": metrics,
    }
