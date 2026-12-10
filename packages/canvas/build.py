#!/usr/bin/env python3
"""Zero-dependency bundler for `packages/canvas/src/*` -> standalone `packages/canvas/index.html`.

Builds the lean 5-Primitive Gloss Main Container + `window.gloss` Runtime SDK while preserving
100% pure-static, zero-backend offline capability and the `#gloss-crystal-payload` marker.
"""

from __future__ import annotations

from pathlib import Path

CANVAS_DIR = Path(__file__).resolve().parent
SRC_DIR = CANVAS_DIR / "src"
OUT_HTML = CANVAS_DIR / "index.html"

CSS_ORDER = [
    "tokens.css",
    "layout.css",
]

JS_ORDER = [
    "icons.js",
    "kernel.js",
    "stage.js",
    "runtime.js",
    "drawer.js",
    "shell.js",
]

PAYLOAD_MARKER = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'


def build_canvas(write: bool = True) -> str:
    template = (SRC_DIR / "template.html").read_text(encoding="utf-8")
    css_bundle = "\n\n".join(
        f"/* === {name} === */\n" + (SRC_DIR / name).read_text(encoding="utf-8").strip()
        for name in CSS_ORDER
    )
    js_parts = []
    for name in JS_ORDER:
        body = (SRC_DIR / name).read_text(encoding="utf-8").strip()
        js_parts.append(f"  /* === {name} === */\n{body}")
    js_bundle = '(function () {\n  "use strict";\n\n' + "\n\n".join(js_parts) + "\n})();"
    if "</script" in js_bundle.lower():
        raise RuntimeError("Unescaped '</script' found inside JS bundle; escape as '<\\/script' to avoid closing outer <script> tag.")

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
    print(f"Built {OUT_HTML} ({len(html):,} bytes, {lines:,} lines) from {len(CSS_ORDER)} CSS + {len(JS_ORDER)} JS modules.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
