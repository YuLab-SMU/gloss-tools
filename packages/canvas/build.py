#!/usr/bin/env python3
"""Hybrid bundler for `packages/canvas/src/*` -> standalone pure-static `packages/canvas/index.html`.

When Bun + `packages/canvas/node_modules` are present, automatically bundles & tree-shakes
`motion/mini` + `@floating-ui/dom` (`dist/vendor.bundle.js`) and minifies CSS & JS whitespace/syntax
(preserving readable identifiers such as `updateTableResultsDom`). Falls back gracefully to pure-Python
concatenation when Node/Bun are absent, guaranteeing 100% offline zero-backend compatibility.
"""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

CANVAS_DIR = Path(__file__).resolve().parent
SRC_DIR = CANVAS_DIR / "src"
DIST_DIR = CANVAS_DIR / "dist"
VENDOR_BUNDLE = DIST_DIR / "vendor.bundle.js"
DRIVER_CSS_BUNDLE = DIST_DIR / "driver.bundle.css"
OUT_HTML = CANVAS_DIR / "index.html"

CSS_ORDER = [
    "tokens.css",
    "layout.css",
    "ui-kit.css",
    "workspace.css",
    "motion.css",
    "ux-polish.css",
]

JS_ORDER = [
    "icons.js",
    "motion.js",
    "kernel.js",
    "dense-scatter.js",
    "humanizer.js",
    "data-grid.js",
    "onboarding.js",
    "layout-engine.js",
    "ui-kit.js",
    "plugin-host.js",
    "capability-packs.js",
    "surfaces.js",
    "stage.js",
    "runtime.js",
    "drawer.js",
    "workspace-shell.js",
    "shell.js",
]

PAYLOAD_MARKER = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'


def _ensure_vendor_bundle() -> str:
    """Build or load the tree-shaken `motion` + `@floating-ui/dom` vendor IIFE when Bun is available."""
    bun = shutil.which("bun")
    vendor_entry = SRC_DIR / "vendor-entry.js"
    has_nm = (CANVAS_DIR / "node_modules").is_dir()
    if bun and has_nm and vendor_entry.is_file():
        need_build = (
            not VENDOR_BUNDLE.is_file()
            or vendor_entry.stat().st_mtime > VENDOR_BUNDLE.stat().st_mtime
        )
        if need_build:
            DIST_DIR.mkdir(parents=True, exist_ok=True)
            res = subprocess.run(
                [
                    bun,
                    "build",
                    str(vendor_entry),
                    "--outfile",
                    str(VENDOR_BUNDLE),
                    "--target=browser",
                    "--format=iife",
                    "--minify",
                ],
                cwd=str(CANVAS_DIR),
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Bun vendor build failed:\n{res.stderr}")
    if VENDOR_BUNDLE.is_file():
        return VENDOR_BUNDLE.read_text(encoding="utf-8").strip()
    return ""


def _minify_with_bun(content: str, ext: str) -> str:
    """Run safe whitespace + syntax minification via Bun (preserves function identifiers!)."""
    bun = shutil.which("bun")
    if not bun:
        return content
    try:
        with tempfile.TemporaryDirectory() as td:
            in_p = Path(td) / f"in{ext}"
            out_p = Path(td) / f"out{ext}"
            in_p.write_text(content, encoding="utf-8")
            cmd = [
                bun,
                "build",
                str(in_p),
                "--outfile",
                str(out_p),
                "--target=browser",
                "--minify-whitespace",
                "--minify-syntax",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode == 0 and out_p.is_file():
                minified = out_p.read_text(encoding="utf-8").strip()
                if minified:
                    if ext == ".js":
                        minified = minified.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")
                    return minified
    except Exception:
        pass
    return content


def _ensure_driver_css() -> str:
    """Copy or load offline driver.js CSS when installed in node_modules."""
    src_css = CANVAS_DIR / "node_modules" / "driver.js" / "dist" / "driver.css"
    if src_css.is_file():
        need_copy = (
            not DRIVER_CSS_BUNDLE.is_file()
            or src_css.stat().st_mtime > DRIVER_CSS_BUNDLE.stat().st_mtime
        )
        if need_copy:
            DIST_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_css, DRIVER_CSS_BUNDLE)
    if DRIVER_CSS_BUNDLE.is_file():
        return DRIVER_CSS_BUNDLE.read_text(encoding="utf-8").strip()
    return ""


def build_canvas(write: bool = True, *, minify: bool = True) -> str:
    template = (SRC_DIR / "template.html").read_text(encoding="utf-8")
    css_chunks = []
    driver_css = _ensure_driver_css()
    if driver_css:
        css_chunks.append("/* === driver.bundle.css === */\n" + driver_css)
    for name in CSS_ORDER:
        css_chunks.append(f"/* === {name} === */\n" + (SRC_DIR / name).read_text(encoding="utf-8").strip())
    css_raw = "\n\n".join(css_chunks)
    css_bundle = _minify_with_bun(css_raw, ".css") if minify else css_raw

    vendor_js = _ensure_vendor_bundle()
    js_parts = []
    for name in JS_ORDER:
        body = (SRC_DIR / name).read_text(encoding="utf-8").strip()
        js_parts.append(f"  /* === {name} === */\n{body}")
    app_js = '(function () {\n  "use strict";\n\n' + "\n\n".join(js_parts) + "\n})();"
    if minify:
        app_js = _minify_with_bun(app_js, ".js")

    js_bundle = (vendor_js + "\n" + app_js) if vendor_js else app_js
    if "</script" in js_bundle.lower():
        js_bundle = js_bundle.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")

    html = template.replace("/*__GLOSS_CSS__*/", css_bundle, 1)
    html = html.replace("/*__GLOSS_JS__*/", js_bundle, 1)

    if PAYLOAD_MARKER not in html:
        raise RuntimeError(f"Built canvas HTML is missing required marker: {PAYLOAD_MARKER}")
    if "/*__GLOSS_CSS__*/" in html or "/*__GLOSS_JS__*/" in html:
        raise RuntimeError("Template placeholders were not fully substituted.")

    if write:
        OUT_HTML.write_text(html, encoding="utf-8")
    return html


def main() -> int:
    html = build_canvas(write=True)
    lines = html.count("\n") + 1
    vendor_tag = "+ motion/floating-ui vendor" if VENDOR_BUNDLE.is_file() else "(pure-python mode)"
    print(
        f"Built {OUT_HTML} ({len(html):,} bytes, {lines:,} lines) "
        f"from {len(CSS_ORDER)} CSS + {len(JS_ORDER)} JS modules {vendor_tag}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
