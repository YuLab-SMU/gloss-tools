#!/usr/bin/env python3
"""Dual-track bundler for `packages/canvas/src/*`.

Builds three synchronized output families in one command:
1. Full standalone single-file `packages/canvas/index.html` (100% backward compatible with all tests & `--full-grid`).
2. Capability-shaken single-file templates (`dist/templates/canvas-{lite,lite-accel,multi,full}.html`,
   synced into `packages/engine/src/gloss_tools/_assets/templates/` for wheel packaging) so single-figure
   `review`/`public` `.gloss.html` exports drop the 1+ MB AG Grid & unused heavy modules automatically.
3. Multi-file modular Web App (`dist/webapp/`, synced into `packages/engine/src/gloss_tools/_webapp/`)
   serving a lean initial core + on-demand lazy chunks (`ag-grid`, `driver`, `dense-scatter`, `layout-engine`)
   for `glt open` local engine hosting and zero-upload GitHub Pages PWA hosting.
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import json
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

CANVAS_DIR = Path(__file__).resolve().parent
SRC_DIR = CANVAS_DIR / "src"
DIST_DIR = CANVAS_DIR / "dist"
TEMPLATES_DIR = DIST_DIR / "templates"
WEBAPP_DIR = DIST_DIR / "webapp"

ENGINE_PKG_DIR = CANVAS_DIR.parent / "engine" / "src" / "gloss_tools"
ENGINE_ASSETS_TEMPLATES_DIR = ENGINE_PKG_DIR / "_assets" / "templates"
ENGINE_WEBAPP_DIR = ENGINE_PKG_DIR / "_webapp"

VENDOR_FULL_BUNDLE = DIST_DIR / "vendor.bundle.js"
VENDOR_CORE_BUNDLE = DIST_DIR / "vendor-core.bundle.js"
VENDOR_AG_GRID_BUNDLE = DIST_DIR / "vendor-ag-grid.bundle.js"
VENDOR_DRIVER_BUNDLE = DIST_DIR / "vendor-driver.bundle.js"
DRIVER_CSS_BUNDLE = DIST_DIR / "driver.bundle.css"
OUT_HTML = CANVAS_DIR / "index.html"

CSS_CORE_ORDER = [
    "tokens.css",
    "layout.css",
    "ui-kit.css",
    "trust.css",
    "motion.css",
    "ux-polish.css",
]

CSS_ORDER = [
    "tokens.css",
    "layout.css",
    "ui-kit.css",
    "trust.css",
    "capability-packs.css",
    "surfaces.css",
    "workspace.css",
    "ag-grid.css",
    "motion.css",
    "ux-polish.css",
    "answers.css",
    "editor-studio.css",
    "reader.css",
    "workbench.css",
    "members.css",
    "research.css",
    "relations.css",
]

JS_CORE_ORDER = [
    "chunk-loader.js",
    "data-adapter.js",
    "icons.js",
    "motion.js",
    "kernel.js",
    "humanizer.js",
    "references.js",
    "trust.js",
    "data-grid.js",
    "plugin-host.js",
    "leaders.js",
    "stage.js",
    "runtime.js",
    "drawer.js",
    "shell.js",
]

JS_LITE_ACCEL_ORDER = [
    "chunk-loader.js",
    "wasm-bridge.js",
    "data-adapter.js",
    "icons.js",
    "motion.js",
    "kernel.js",
    "dense-scatter.js",
    "humanizer.js",
    "references.js",
    "trust.js",
    "data-grid.js",
    "ui-kit.js",
    "plugin-host.js",
    "tree-radial.js",
    "tree-index.js",
    "tree-annotations.js",
    "capability-packs.js",
    "leaders.js",
    "stage.js",
    "runtime.js",
    "drawer.js",
    "reader-data.js",
    "reader-record.js",
    "reader.js",
    "inspector.js",
    "members.js",
    "research.js",
    "shell.js",
]

# Multi-file Web App initial app.js excludes standalone lazy chunks (`dense-scatter.js`, `layout-engine.js`)
# and heavy vendors (`vendor-ag-grid.js`, `vendor-driver.js`).
JS_WEBAPP_CORE_ORDER = [
    "chunk-loader.js",
    "wasm-bridge.js",
    "data-adapter.js",
    "browser-fs.js",
    "icons.js",
    "motion.js",
    "kernel.js",
    "humanizer.js",
    "references.js",
    "trust.js",
    "data-grid.js",
    "onboarding.js",
    "ui-kit.js",
    "plugin-host.js",
    "tree-radial.js",
    "tree-index.js",
    "tree-annotations.js",
    "capability-packs.js",
    "surfaces.js",
    "leaders.js",
    "stage.js",
    "leader-editor.js",
    "editor-studio.js",
    "runtime.js",
    "drawer.js",
    "workspace-shell.js",
    "workbench.js",
    "relations.js",
    "reader-data.js",
    "reader-record.js",
    "reader.js",
    "inspector.js",
    "members.js",
    "research.js",
    "answers.js",
    "live-answers.js",
    "unit-canvas.js",
    "shell.js",
]

JS_ORDER = [
    "chunk-loader.js",
    "wasm-bridge.js",
    "data-adapter.js",
    "browser-fs.js",
    "icons.js",
    "motion.js",
    "kernel.js",
    "dense-scatter.js",
    "humanizer.js",
    "references.js",
    "trust.js",
    "data-grid.js",
    "onboarding.js",
    "layout-engine.js",
    "ui-kit.js",
    "plugin-host.js",
    "tree-radial.js",
    "tree-index.js",
    "tree-annotations.js",
    "capability-packs.js",
    "surfaces.js",
    "leaders.js",
    "stage.js",
    "leader-editor.js",
    "editor-studio.js",
    "runtime.js",
    "drawer.js",
    "workspace-shell.js",
    "workbench.js",
    "relations.js",
    "reader-data.js",
    "reader-record.js",
    "reader.js",
    "inspector.js",
    "members.js",
    "research.js",
    "answers.js",
    "shell.js",
]

PAYLOAD_MARKER = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'


def _sha8(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:10]


def _build_vendor_bundle(entry_name: str, out_path: Path) -> str:
    bun = shutil.which("bun")
    vendor_entry = SRC_DIR / entry_name
    has_nm = (CANVAS_DIR / "node_modules").is_dir()
    if bun and has_nm and vendor_entry.is_file():
        need_build = (
            not out_path.is_file()
            or vendor_entry.stat().st_mtime > out_path.stat().st_mtime
        )
        if need_build:
            DIST_DIR.mkdir(parents=True, exist_ok=True)
            res = subprocess.run(
                [
                    bun,
                    "build",
                    str(vendor_entry),
                    "--outfile",
                    str(out_path),
                    "--target=browser",
                    "--format=iife",
                    "--minify",
                ],
                cwd=str(CANVAS_DIR),
                capture_output=True,
                text=True,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Bun vendor build failed ({entry_name}):\n{res.stderr}")
    if out_path.is_file():
        return out_path.read_text(encoding="utf-8").strip()
    return ""


def _ensure_vendor_bundle() -> str:
    return _build_vendor_bundle("vendor-entry.js", VENDOR_FULL_BUNDLE)


def _ensure_vendor_core() -> str:
    return _build_vendor_bundle("vendor-core-entry.js", VENDOR_CORE_BUNDLE)


def _ensure_vendor_ag_grid() -> str:
    return _build_vendor_bundle("vendor-ag-grid-entry.js", VENDOR_AG_GRID_BUNDLE)


def _ensure_vendor_driver() -> str:
    return _build_vendor_bundle("vendor-driver-entry.js", VENDOR_DRIVER_BUNDLE)


def _minify_with_bun(content: str, ext: str, *, mangle_identifiers: bool = False) -> str:
    """Run Bun minification. `mangle_identifiers=False` preserves internal identifiers for test compatibility."""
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
            ]
            if mangle_identifiers:
                cmd.append("--minify")
            else:
                cmd.extend(["--minify-whitespace", "--minify-syntax"])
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


def _concat_css(css_files: list[str], *, include_driver_css: bool = False) -> str:
    css_chunks = []
    if include_driver_css:
        driver_css = _ensure_driver_css()
        if driver_css:
            css_chunks.append("/* === driver.bundle.css === */\n" + driver_css)
    for name in css_files:
        css_chunks.append(f"/* === {name} === */\n" + (SRC_DIR / name).read_text(encoding="utf-8").strip())
    return "\n\n".join(css_chunks)


def _concat_iife_js(js_files: list[str]) -> str:
    operators = json.loads((ENGINE_PKG_DIR / "_assets" / "cutoff-operators.json").read_text(encoding="utf-8"))
    js_parts = [f"var GLOSS_CUTOFF_OPERATORS = {json.dumps(operators)};"]
    for name in js_files:
        p = SRC_DIR / name
        if not p.is_file():
            continue
        body = p.read_text(encoding="utf-8").strip()
        js_parts.append(f"  /* === {name} === */\n{body}")
    return '(function () {\n  "use strict";\n\n' + "\n\n".join(js_parts) + "\n})();"


def _assemble_single_file(
    template: str,
    *,
    css_files: list[str],
    js_files: list[str],
    vendor_js: str,
    include_driver_css: bool = False,
    minify: bool = True,
    mangle_identifiers: bool = False,
) -> str:
    css_raw = _concat_css(css_files, include_driver_css=include_driver_css)
    css_bundle = _minify_with_bun(css_raw, ".css") if minify else css_raw
    app_js = _concat_iife_js(js_files)
    if minify:
        app_js = _minify_with_bun(app_js, ".js", mangle_identifiers=mangle_identifiers)
    js_bundle = (vendor_js + "\n" + app_js) if vendor_js else app_js
    if "</script" in js_bundle.lower():
        js_bundle = js_bundle.replace("</script", "<\\/script").replace("</SCRIPT", "<\\/SCRIPT")
    html = template.replace("/*__GLOSS_CSS__*/", css_bundle, 1)
    html = html.replace("/*__GLOSS_JS__*/", js_bundle, 1)
    if PAYLOAD_MARKER not in html:
        raise RuntimeError(f"Built canvas HTML is missing required marker: {PAYLOAD_MARKER}")
    if "/*__GLOSS_CSS__*/" in html or "/*__GLOSS_JS__*/" in html:
        raise RuntimeError("Template placeholders were not fully substituted.")
    return html


def build_single_file_templates(*, write: bool = True, minify: bool = True) -> dict[str, str]:
    """Build capability-shaken single-file HTML templates (`lite`, `lite-accel`, `multi`, `full`)."""
    template = (SRC_DIR / "template.html").read_text(encoding="utf-8")
    if minify:
        # Strip template-only comments and indentation before injecting scripts or payloads.
        template = re.sub(r"<!--.*?-->", "", template, flags=re.S)
        template = "\n".join(line.strip() for line in template.splitlines() if line.strip())
    vendor_full = _ensure_vendor_bundle()
    vendor_core = _ensure_vendor_core()

    # Editable packages can verify geometry without a server. The review-only
    # lite variants stay small. Instantiation is deferred until the first check.
    wasm = DIST_DIR / "wasm" / "gloss_core.wasm"
    verifier = ""
    if wasm.is_file():
        payload = base64.b64encode(gzip.compress(wasm.read_bytes(), mtime=0)).decode("ascii")
        verifier = f'window.__GLOSS_WASM_INLINE_B64__="{payload}";\n'

    full_html = _assemble_single_file(
        template,
        css_files=CSS_ORDER,
        js_files=JS_ORDER,
        vendor_js=verifier + vendor_full,
        include_driver_css=True,
        minify=minify,
        mangle_identifiers=False,
    )
    lite_html = _assemble_single_file(
        template,
        css_files=CSS_CORE_ORDER,
        js_files=JS_CORE_ORDER,
        vendor_js=vendor_core,
        include_driver_css=False,
        minify=minify,
        mangle_identifiers=True,
    )
    lite_accel_html = _assemble_single_file(
        template,
        css_files=[*CSS_CORE_ORDER, "capability-packs.css", "reader.css", "workbench.css", "members.css", "research.css"],
        js_files=JS_LITE_ACCEL_ORDER,
        vendor_js=vendor_core,
        include_driver_css=False,
        minify=minify,
        mangle_identifiers=True,
    )
    multi_html = _assemble_single_file(
        template,
        css_files=CSS_ORDER,
        js_files=JS_ORDER,
        vendor_js=verifier + vendor_core,
        include_driver_css=False,
        minify=minify,
        mangle_identifiers=True,
    )

    variants = {
        "lite": lite_html,
        "lite-accel": lite_accel_html,
        "multi": multi_html,
        "full": full_html,
    }
    if write:
        OUT_HTML.write_text(full_html, encoding="utf-8")
        out_dirs = [TEMPLATES_DIR]
        if ENGINE_PKG_DIR.is_dir():
            out_dirs.append(ENGINE_ASSETS_TEMPLATES_DIR)
        unit = (SRC_DIR / "unit-template.html").read_text(encoding="utf-8")
        styles = (SRC_DIR / "answers.css").read_text(encoding="utf-8").replace(":is(#answer-dialog,#live-answers)", ".gu-root")
        styles += (SRC_DIR / "unit.css").read_text(encoding="utf-8")
        script = 'var state={figureOrder:[], crystals:{}};\n' + (SRC_DIR / "answers.js").read_text(encoding="utf-8")
        script += "\n" + (SRC_DIR / "unit.js").read_text(encoding="utf-8")
        unit = unit.replace("/*UNIT_CSS*/", styles).replace("/*UNIT_JS*/", script)
        for out_dir in out_dirs:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "research-unit.html").write_text(unit, encoding="utf-8")
            for name, html_str in variants.items():
                (out_dir / f"canvas-{name}.html").write_text(html_str, encoding="utf-8")
    return variants


def build_webapp_bundle(*, write: bool = True, minify: bool = True) -> dict[str, object]:
    """Build multi-file modular Web App (`dist/webapp/` & `packages/engine/src/gloss_tools/_webapp/`)."""
    template = (SRC_DIR / "template.html").read_text(encoding="utf-8")

    vendor_core = _ensure_vendor_core()
    vendor_ag_grid = _ensure_vendor_ag_grid()
    vendor_driver = _ensure_vendor_driver()
    driver_css_raw = _ensure_driver_css()
    driver_css = _minify_with_bun(driver_css_raw, ".css") if (minify and driver_css_raw) else driver_css_raw

    core_css_raw = _concat_css([*CSS_ORDER, "live-answers.css", "unit-canvas.css"], include_driver_css=False)
    core_css = _minify_with_bun(core_css_raw, ".css") if minify else core_css_raw

    app_js_raw = _concat_iife_js(JS_WEBAPP_CORE_ORDER)
    app_js = _minify_with_bun(app_js_raw, ".js", mangle_identifiers=True) if minify else app_js_raw

    dense_chunk_raw = (
        '(function(){"use strict";\n'
        + (SRC_DIR / "dense-scatter.js").read_text(encoding="utf-8").strip()
        + "\nwindow.GlossDenseScatter=GlossDenseScatter;\n})();"
    )
    dense_chunk_js = _minify_with_bun(dense_chunk_raw, ".js", mangle_identifiers=True) if minify else dense_chunk_raw

    layout_chunk_raw = (
        '(function(){"use strict";\n'
        + (SRC_DIR / "layout-engine.js").read_text(encoding="utf-8").strip()
        + "\nwindow.GlossLayout=GlossLayout;\nwindow.GlossGraphLayout=GlossGraphLayout;\n})();"
    )
    layout_chunk_js = _minify_with_bun(layout_chunk_raw, ".js", mangle_identifiers=True) if minify else layout_chunk_raw

    files_map: dict[str, bytes] = {
        "assets/core.css": core_css.encode("utf-8"),
        "assets/vendor-core.js": vendor_core.encode("utf-8"),
        "assets/app.js": app_js.encode("utf-8"),
        "assets/chunks/vendor-ag-grid.js": vendor_ag_grid.encode("utf-8"),
        "assets/chunks/vendor-driver.js": vendor_driver.encode("utf-8"),
        "assets/chunks/driver.css": driver_css.encode("utf-8"),
        "assets/chunks/dense-scatter.js": dense_chunk_js.encode("utf-8"),
        "assets/chunks/layout-engine.js": layout_chunk_js.encode("utf-8"),
    }

    # Include optional worker-compute.js / sw.js / pwa manifest when present in src/
    for extra_src, extra_dst in (
        ("worker-compute.js", "assets/worker-compute.js"),
        ("sw.js", "sw.js"),
        ("manifest.webmanifest", "manifest.webmanifest"),
    ):
        ep = SRC_DIR / extra_src
        if ep.is_file():
            raw_e = ep.read_text(encoding="utf-8")
            if extra_src.endswith(".js") and minify:
                raw_e = _minify_with_bun(raw_e, ".js", mangle_identifiers=False)
            files_map[extra_dst] = raw_e.encode("utf-8")

    # Include optional gloss_core.wasm (lazy-loaded by worker-compute.js / GlossWasmCore; 0 B first-paint overhead)
    wasm_src = DIST_DIR / "wasm" / "gloss_core.wasm"
    if wasm_src.is_file():
        files_map["assets/wasm/gloss_core.wasm"] = wasm_src.read_bytes()

    hashes = {rel: _sha8(raw) for rel, raw in files_map.items()}
    build_hash = _sha8("".join(f"{k}:{v}" for k, v in sorted(hashes.items())).encode("utf-8"))

    chunks_cfg: dict[str, dict[str, str]] = {}
    if files_map["assets/chunks/vendor-ag-grid.js"]:
        chunks_cfg["ag-grid"] = {"js": f"assets/chunks/vendor-ag-grid.js?v={hashes['assets/chunks/vendor-ag-grid.js']}"}
    if files_map["assets/chunks/vendor-driver.js"]:
        chunks_cfg["driver"] = {
            "js": f"assets/chunks/vendor-driver.js?v={hashes['assets/chunks/vendor-driver.js']}",
            "css": f"assets/chunks/driver.css?v={hashes['assets/chunks/driver.css']}",
        }
    chunks_cfg["dense-scatter"] = {"js": f"assets/chunks/dense-scatter.js?v={hashes['assets/chunks/dense-scatter.js']}"}
    chunks_cfg["layout-engine"] = {"js": f"assets/chunks/layout-engine.js?v={hashes['assets/chunks/layout-engine.js']}"}

    webapp_cfg = {
        "mode": "webapp",
        "version": build_hash,
        "chunks": chunks_cfg,
        "workerUrl": (
            f"assets/worker-compute.js?v={hashes['assets/worker-compute.js']}"
            if "assets/worker-compute.js" in hashes
            else None
        ),
        "wasmUrl": (
            f"assets/wasm/gloss_core.wasm?v={hashes['assets/wasm/gloss_core.wasm']}"
            if "assets/wasm/gloss_core.wasm" in hashes
            else None
        ),
    }

    css_tag = f'<link rel="icon" href="data:," /><link rel="stylesheet" href="assets/core.css?v={hashes["assets/core.css"]}" />'
    if "manifest.webmanifest" in hashes:
        css_tag = f'<link rel="manifest" href="manifest.webmanifest?v={hashes["manifest.webmanifest"]}" />\n{css_tag}'

    cfg_json = json.dumps(webapp_cfg, separators=(",", ":"))
    js_tags = (
        f'<script>window.__GLOSS_WEBAPP_CONFIG__=Object.assign({cfg_json},window.__GLOSS_WEBAPP_CONFIG__||{{}});</script>\n'
        f'<!--__GLOSS_WEBAPP_BOOT__-->\n'
        f'<script src="assets/vendor-core.js?v={hashes["assets/vendor-core.js"]}"></script>\n'
        f'<script src="assets/app.js?v={hashes["assets/app.js"]}"></script>'
    )

    webapp_html = template.replace("<style>\n/*__GLOSS_CSS__*/\n</style>", css_tag, 1)
    webapp_html = webapp_html.replace("<script>\n/*__GLOSS_JS__*/\n</script>", js_tags, 1)
    if "/*__GLOSS_CSS__*/" in webapp_html or "/*__GLOSS_JS__*/" in webapp_html:
        raise RuntimeError("WebApp HTML template placeholders were not fully substituted.")

    files_map["index.html"] = webapp_html.encode("utf-8")
    hashes["index.html"] = _sha8(files_map["index.html"])

    manifest_doc = {
        "format": "gloss-webapp-manifest",
        "version": build_hash,
        "initial_bytes": (
            len(files_map["index.html"])
            + len(files_map["assets/core.css"])
            + len(files_map["assets/vendor-core.js"])
            + len(files_map["assets/app.js"])
        ),
        "files": {
            rel: {"bytes": len(raw), "sha8": hashes[rel]}
            for rel, raw in sorted(files_map.items())
        },
        "chunks": chunks_cfg,
    }
    files_map["manifest.json"] = (json.dumps(manifest_doc, indent=2) + "\n").encode("utf-8")

    if write:
        out_dirs = [WEBAPP_DIR]
        if ENGINE_PKG_DIR.is_dir():
            out_dirs.append(ENGINE_WEBAPP_DIR)
        for out_dir in out_dirs:
            if out_dir.exists():
                shutil.rmtree(out_dir)
            for rel, raw in files_map.items():
                dst = out_dir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(raw)
    return manifest_doc


def build_canvas(write: bool = True, *, minify: bool = True) -> str:
    variants = build_single_file_templates(write=write, minify=minify)
    build_webapp_bundle(write=write, minify=minify)
    return variants["full"]


def main() -> int:
    variants = build_single_file_templates(write=True, minify=True)
    wa_manifest = build_webapp_bundle(write=True, minify=True)
    print(
        f"Built single-file templates: "
        + ", ".join(f"{k}={len(v.encode('utf-8')):,} B" for k, v in variants.items())
    )
    print(
        f"Built modular Web App -> {WEBAPP_DIR} & {ENGINE_WEBAPP_DIR} "
        f"(initial={wa_manifest['initial_bytes']:,} B, "
        f"ag-grid chunk={wa_manifest['files']['assets/chunks/vendor-ag-grid.js']['bytes']:,} B)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
