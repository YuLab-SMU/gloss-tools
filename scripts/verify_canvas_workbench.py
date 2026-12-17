"""Exercise the built web app and its portable exports with Python Playwright.

Run from the repository root after `python3 packages/canvas/build.py`. Uses only
the built-in synthetic project and temporary downloads. No local engine needed.
"""
import json
import re
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import Page, expect, sync_playwright


CANVAS = Path(__file__).resolve().parents[1] / "packages" / "canvas"


class StaticAssets(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def web_app():
    handler = partial(StaticAssets, directory=str(CANVAS / "dist" / "webapp"))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()
            thread.join()


def download(page: Page, selector: str, folder: Path):
    with page.expect_download() as result:
        page.click(selector)
    path = folder / result.value.suggested_filename
    result.value.save_as(path)
    assert path.stat().st_size
    return path


def exercise_workbench(page: Page):
    expect(page.locator("#btn-trust-modal")).to_be_hidden()
    page.click("#btn-sample")
    expect(page.locator("#btn-trust-modal")).to_contain_text("模拟数据")
    guide = page.locator("#reading-guide")
    expect(guide).to_be_visible()
    expect(page.locator("#stage-pill")).to_be_hidden()
    expect(page.locator("#object-strip-wrap")).to_be_hidden()
    expect(guide).to_contain_text("横轴表示 X")
    guide.get_by_role("button", name="S088").click()
    expect(guide.locator("h2")).to_have_text("S088")
    expect(guide.locator("dl").first.locator("dt")).to_have_text(["X", "Y"])
    expect(page.locator("#canvas-action-pill")).to_be_hidden()
    page.click('[data-read="ask"]')
    expect(guide).to_contain_text("离线")
    page.fill("#read-question", "这个样本属于哪一组？")
    page.press("#read-question", "Escape")
    page.click('[data-read="ask"]')
    expect(page.locator("#read-question")).to_have_value("这个样本属于哪一组？")
    page.click('[data-read="back"]')
    page.keyboard.press("Escape")
    page.fill("#read-search", "s180")
    page.press("#read-search", "Enter")
    expect(guide.locator("h2")).to_have_text("S180")
    page.click('[data-step="1"]')
    expect(guide).to_contain_text("纵轴表示 Z")
    assert not page.evaluate("glossContainer.getState().selectedEntities")
    page.click('[data-step="-1"]')
    expect(guide).to_contain_text("上次查看")
    page.click("#btn-reader-mode")
    expect(guide).to_be_hidden()
    expect(page.locator("#object-strip .obj-pick")).to_have_count(2)
    page.click('[data-pin-fig="sample_xz"]')
    expect(page.locator(".crystal-board")).to_have_count(2)
    mark = page.locator('[data-board-fig="sample_xz"] [data-gloss-el="S180"]')
    mark.click()
    expect(page.locator("#lbl-figure-name")).to_contain_text("X 与 Z")
    assert "S180" in page.evaluate("glossContainer.getState().selectedEntities")
    page.click('[data-cap-act="0"]')
    dock = page.locator("#dock-scroll")
    expect(dock.locator("h2")).to_have_text("S180")
    expect(dock.locator(".wb-values dt")).to_have_text(["X", "Z"])
    expect(dock.locator(".wb-fields dl")).to_be_hidden()
    expect(dock.locator("[data-inspect-subbar], .gk-card")).to_have_count(0)
    dock.locator(".wb-fields summary").click()
    expect(dock.locator(".wb-fields dl")).to_contain_text("sample")
    dock.locator('[data-bench="table"]').click()
    expect(page.locator("#btn-table-selected")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#drawer-body .gdg-count")).to_have_text("1 条")
    page.click("#btn-table-selected")
    expect(page.locator("#drawer-body .gdg-count")).to_have_text("180 条")
    page.click("#btn-drawer-close")
    page.click('[data-dock-tab="analysis"]')
    dock.locator('[data-bench="table"]').click()
    expect(dock.locator("#tbl-results-host")).to_be_visible()
    dock.locator(".wb-return").click()
    expect(dock.locator(".wb-analysis")).to_be_visible()
    page.click('[data-dock-tab="comments"]')
    expect(dock.locator('[data-bench="comment"]')).to_be_visible()
    expect(dock.locator("[data-cf]")).to_have_count(0)
    page.click('[data-dock-tab="diff"]')
    expect(dock.locator(".wb-match")).to_have_attribute("aria-pressed", "true")
    dock.locator('[data-bench="revision"]').click()
    expect(dock.locator("#sel-diff-old")).to_be_visible()
    dock.locator(".wb-return").click()
    page.click('[data-dock-tab="inspect"]')
    expect(dock.locator("h2")).to_have_text("S180")
    page.click("#btn-reader-mode")
    expect(page.locator(".crystal-board")).to_have_count(1)
    page.click("#btn-reader-mode")
    expect(page.locator(".crystal-board")).to_have_count(2)
    expect(dock.locator("h2")).to_have_text("S180")
    page.click("#btn-dock-close")
    page.click("#rail-foot button")
    page.keyboard.press("d")
    page.fill("#drawer-body .gdg-search", "S125")
    page.locator("#drawer-body").get_by_text("S125", exact=True).first.click()
    page.wait_for_function('glossContainer.getState().selectedEntities.includes("S125")')
    page.keyboard.press("f")
    expect(page.locator("#drawer-slot")).to_be_hidden()
    page.keyboard.press("Escape")
    expect(page.locator("#drawer-slot")).to_be_visible()
    page.click("#btn-drawer-close")
    page.click("#btn-stage-inspect")
    expect(dock.locator("h2")).to_have_text("S125")
    expect(dock.locator(".wb-values dt")).to_have_text(["X", "Z"])
    page.click("#btn-dock-close")
    page.click("#btn-zoom-in")
    page.click("#btn-tool-pan")
    box = mark.bounding_box()
    page.mouse.move(box["x"], box["y"])
    page.mouse.down()
    page.mouse.move(box["x"] + 40, box["y"] + 15, steps=6)
    page.mouse.up()
    expect(mark).to_be_visible()
    page.wait_for_function("""x => document.querySelector('[data-gloss-el="S180"]')
        .getBoundingClientRect().x > x + 30""", arg=box["x"])
    page.click("#btn-zoom-fit")
    page.click("#btn-tool-brush")
    svg = page.locator(".crystal-board svg:has([data-gloss-el])").first
    box = svg.bounding_box()
    page.mouse.move(box["x"] + box["width"] * .12, box["y"] + box["height"] * .25)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * .49, box["y"] + box["height"] * .8, steps=8)
    page.mouse.up()
    assert page.evaluate("glossContainer.getState().brushedCount") > 5
    page.click('[data-cap-act="1"]')
    expect(page.locator("#gloss-table-modal-bd")).to_be_visible()
    page.keyboard.press("Escape")
    mark.click()
    page.click("#btn-cap-comment")
    page.fill("#inp-cp-body", "Check this sample")
    page.click("#btn-cp-save")
    expect(page.locator("#offline-review-bar")).to_be_visible()
    page.click("#btn-ui-mode")
    expect(page.locator("#dock-pane")).to_be_visible()
    title = page.locator('.crystal-board [data-gloss-el="title"]')
    original = title.text_content()
    # This is a synthetic DOM fixture. Its embedded source remains immutable.
    page.click("#btn-st-verify")
    expect(page.locator(".st-receipt-box")).to_contain_text("已检查 180 个图元")
    expect(page.locator(".st-receipt-box")).to_contain_text("几何核验通过")
    # Browsers serialize hex paint as rgb() when setting inline styles.
    # An unchanged color must match the source token in the exported SVG.
    assert page.evaluate("""() => {
        const svg = new DOMParser().parseFromString(glossContainer.getCleanSvg(), "image/svg+xml")
        const point = svg.querySelector('[data-gloss-el="S180"]')
        return point.getAttribute("style").toUpperCase().includes(point.getAttribute("fill").toUpperCase())
    }""")
    old_x = mark.get_attribute("cx")
    mark.evaluate("(el, x) => el.setAttribute('cx', x)", float(old_x) + 26)
    page.click("#btn-st-verify")
    expect(page.locator(".st-receipt-box.fail")).to_contain_text("26.0000 pt")
    mark.evaluate("(el, x) => el.setAttribute('cx', x)", old_x)
    title.dblclick()
    page.fill("#inline-editor-input", "Comparison XZ")
    page.click("#inline-editor-ok")
    expect(title).to_have_text("Comparison XZ")
    expect(page.locator(".st-receipt-box")).to_have_count(0)
    page.click("#btn-undo")
    expect(title).to_have_text(original)
    page.click("#btn-redo")
    expect(title).to_have_text("Comparison XZ")
    page.click("#btn-ui-mode")
    page.keyboard.press("Control+k")
    expect(page.locator("#cmd-input")).to_be_focused()
    page.keyboard.press("Escape")


def exercise_leaders(page: Page):
    """Exercise both ends of the binding without modifying the source payload."""
    page.click("#btn-ui-mode")
    leader = page.locator('.crystal-board [data-gloss-el="leader-S162"]')
    label = page.locator('.crystal-board [data-gloss-el="label-S162"]')
    hit = page.locator('[data-leader-hit="label-S162"]')
    mark = page.locator('.crystal-board [data-gloss-el="S162"]')

    def endpoints():
        return leader.evaluate("n => ['x1', 'y1', 'x2', 'y2'].map(k => Number(n.getAttribute(k)))")

    def drag(target, dx, dy):
        box = target.bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + dx, y + dy, steps=5)
        page.mouse.up()

    expect(hit).to_have_count(1)
    original = endpoints()
    xy = [mark.get_attribute(k) for k in ("cx", "cy")]
    drag(label, -16, -56)
    moved = endpoints()
    assert moved[:2] == original[:2] and moved[3] < original[3] - 10
    hit.click()
    expect(page.locator("#leader-picker")).to_have_value("label-S162")
    expect(page.locator("#chk-st-ldr")).to_have_count(0)
    drag(hit, 12, -23)
    assert endpoints()[:2] == original[:2] and endpoints()[3] < moved[3]
    assert [mark.get_attribute(k) for k in ("cx", "cy")] == xy
    page.click('[data-leader-dash="dash"]')
    page.fill("#leader-width", "1.5")
    page.fill("#leader-gap", "3")
    page.click("#leader-match")
    page.click("#leader-sync")
    other = page.locator('.crystal-board [data-gloss-el="leader-S088"]')
    assert other.evaluate("n => parseFloat(n.style.strokeWidth)") == 1.5
    page.click("#btn-undo")
    assert other.evaluate("n => parseFloat(n.style.strokeWidth)") == 0.9
    page.click("#leader-reset")
    assert leader.evaluate("n => parseFloat(n.style.strokeWidth)") == 0.9
    page.click("#btn-undo")
    assert leader.evaluate("n => parseFloat(n.style.strokeWidth)") == 1.5
    assert page.evaluate("""() => {
        const svg = new DOMParser().parseFromString(glossContainer.getCleanSvg(), "image/svg+xml")
        const line = svg.querySelector('[data-gloss-el="leader-S162"]')
        return !svg.querySelector("[data-leader-hit], #gloss-ui-overlay, #gloss-label-leaders")
            && parseFloat(line.style.strokeWidth) === 1.5 && line.style.strokeDasharray.includes("4")
    }""")
    page.keyboard.press("Delete")
    expect(label).to_be_visible()
    page.click("#btn-st-verify")
    expect(page.locator(".st-receipt-box")).to_contain_text("几何核验通过")
    leader.evaluate("n => n.setAttribute('x1', Number(n.getAttribute('x1')) + 6)")
    page.click("#btn-st-verify")
    expect(page.locator(".st-receipt-box.fail")).to_contain_text("引线锚点偏移 · 6.0000 pt")
    leader.evaluate("(n,x) => n.setAttribute('x1', x)", original[0])
    page.select_option("#leader-picker", "label-S088")
    page.click('[data-label-part="text"]')
    expect(page.locator("#ta-st-txt")).to_have_value("S088")
    page.keyboard.press("Escape")
    page.click("#btn-ui-mode")


def exercise_workspace(page: Page):
    page.click("#btn-surface-picker")
    page.click('button[data-pick-surf="workspace"]')
    expect(page.locator(".ws-group")).to_have_count(2)
    algebra = "glossContainer.getLayoutAlgebra()"
    before = page.evaluate(algebra)
    page.locator(".ws-divider").first.press("ArrowRight")
    adjusted = page.evaluate(algebra)
    assert adjusted != before
    page.click("#btn-ws-recipes")
    page.click("#btn-ws-save")
    page.click("#btn-ws-recipes")
    page.click('[data-ws-recipe="compare"]')
    expect(page.locator(".ws-group")).to_have_count(3)
    page.click("#btn-ws-undo")
    assert page.evaluate(algebra) == adjusted
    page.keyboard.press("Control+Shift+z")
    expect(page.locator(".ws-group")).to_have_count(3)
    page.click("#btn-ws-recipes")
    page.click("#btn-ws-restore")
    assert page.evaluate(algebra) == adjusted
    page.set_viewport_size({"width": 390, "height": 820})
    expect(page.locator(".ws-group")).to_have_count(1)
    page.locator("[data-ws-group-pick]").last.click()
    expect(page.locator(".ws-group .ws-tab.active")).to_contain_text("检视")
    page.set_viewport_size({"width": 1360, "height": 848})
    expect(page.locator(".ws-group")).to_have_count(2)
    assert page.evaluate(algebra) == adjusted
    page.click("#btn-figure-picker")
    page.click('[data-pick-fig="sample_xy"]')
    expect(page.locator('[data-ws-fig="sample_xy"]')).to_be_visible()
    page.click('button[data-surface="workbench"]')
    expect(page.locator('[data-board-fig="sample_xy"]')).to_be_visible()


def exercise_exports(page: Page, folder: Path):
    page.click("#btn-export-open")
    expect(page.locator("#btn-export-public")).to_be_disabled()
    page.check("#chk-confirm-public-review")
    public = download(page, "#btn-export-public", folder)
    page.click("#btn-export-open")
    review = download(page, "#exp-single-html", folder)
    page.click("#btn-export-open")
    archive = download(page, "#exp-living", folder)
    page.click('[data-obj-fig="sample_xz"]')
    page.click("#btn-export-open")
    other = download(page, "#exp-single-html", folder)
    page.set_input_files("#inp-review-import", [review, other])
    expect(page.locator(".crystal-board")).to_have_count(2)
    assert page.evaluate('Boolean(glossContainer.buildShareEnvelope("archive").error)')
    page.set_input_files("#inp-review-import", [review, public])
    expect(page.locator("#toast-msg")).to_contain_text("图表标识重复")
    expect(page.locator(".crystal-board")).to_have_count(2)
    page.context.set_offline(True)
    for doc in (archive, review, public):
        page.goto(doc.as_uri())
        expect(page.locator(".crystal-board").first).to_be_visible()
        expect(page.locator('script[src], link[rel="stylesheet"]')).to_have_count(0)
        state = page.evaluate("glossContainer.getState()")
        assert len(state["figures"]) == (2 if doc == archive else 1)
        if doc == archive:
            page.click("#btn-ui-mode")
            page.click("#btn-st-verify")
            expect(page.locator(".st-receipt-box")).to_contain_text("几何核验通过")
            page.click("#btn-ui-mode")
            expect(page.locator("#reading-guide")).to_be_visible()
            page.click("#btn-reader-mode")
            assert len(state["tables"]["raw"]) == 180
            page.click('[data-obj-fig="sample_xz"]')
            assert len(page.evaluate("glossContainer.getState().comments")) == 1
            expect(page.locator('.crystal-board [data-gloss-el="title"]')).to_have_text("Comparison XZ")
            restored = page.locator('.crystal-board [data-gloss-el="leader-S162"]')
            assert restored.evaluate("n => parseFloat(n.style.strokeWidth)") == 1.5
        else:
            page.click("#btn-export-open")
            expect(page.locator("#exp-living")).to_be_disabled()
            if doc == public:
                assert not state["tables"] and not state["comments"]
                expect(page.locator("#exp-single-html")).to_have_count(0)
    page.goto((CANVAS / "index.html").as_uri())
    page.set_input_files("#inp-review-import", archive)
    page.click("#btn-reader-mode")
    expect(page.locator("#object-strip .obj-pick")).to_have_count(2)


def exercise_trust_report(page: Page, folder: Path):
    page.goto((CANVAS / "index.html").as_uri())
    page.click("#btn-sample")
    env = page.evaluate('glossContainer.buildShareEnvelope("archive")')
    env["example"] = False
    asset_map = env["bundle_files"]["asset-map.json"]
    chart = json.loads(asset_map["text"])
    chart["ir"]["panels"][0].update(x_domain=[0, 100], y_domain=[0, 100])
    chart["ir"]["layers"][0]["row_accounting"] = {
        "n_raw": 181, "n_built": 180, "n_dropped_na": 0, "n_dropped_oob": 1,
    }
    asset_map["text"] = json.dumps(chart)
    env["audit_summary"] = {
        "gate_status": "WARN",
        "checks": {"data_completeness": {"status": "WARN"}, "claims": {"status": "NOT_RUN"}},
        "findings": [{"code": "SILENT_NA_DROP", "severity": "WARN", "detail": {"geom": "GeomRect"}}],
    }
    env["drop_xray"] = {
        "n_upstream": 185, "n_plot_input": 181, "n_upstream_excluded": 4,
        "n_unique_layer_drops": 2, "dropped_records": [
            {"reason": "na", "geoms": ["GeomRect"]},
            {"reason": "oob", "entity": "S181", "geoms": ["GeomPoint"], "x_val": 0, "y_val": 120},
        ],
    }
    doc = folder / "audit.html"
    template = (CANVAS / "index.html").read_text()
    doc.write_text(re.sub(r'(<script id="gloss-crystal-payload"[^>]*>)</script>',
                          lambda m: m[1] + json.dumps(env).replace("<", r"\u003c") + "</script>", template, count=1))
    page.goto(doc.as_uri())
    button = page.locator("#btn-trust-modal")
    expect(button).to_contain_text("1 个点越界")
    button.click()
    modal = page.get_by_role("dialog")
    expect(modal.locator(".trust-counts dd")).to_have_text(["185", "181", "180"])
    assert "SILENT_NA_DROP" not in modal.inner_text()
    modal.get_by_role("button", name="S181").click()
    expect(modal.locator("#trust-position")).to_contain_text("横轴 0")
    modal.locator('[data-trust="checks"] > summary').click()
    expect(modal).to_contain_text("矩形图层")
    expect(modal.locator(".trust-checks dd")).to_have_text(["需留意", "未检查"])
    modal.locator('[data-trust="source"] > summary').click()
    expect(modal.locator(".trust-checks")).to_be_hidden()
    modal.get_by_text("查看核验原文").click()
    expect(modal.locator("pre")).to_contain_text("SILENT_NA_DROP")
    page.keyboard.press("Escape")
    expect(button).to_be_focused()
    button.click()
    page.click("#btn-modal-xray")
    expect(page.locator("#gloss-ui-overlay .oob-marker")).to_have_text("S181")
    page.click("#btn-clear-xray")
    expect(page.locator(".oob-marker")).to_have_count(0)


def exercise_members(page: Page, folder: Path):
    """Two distinct marks with an identical label and identical member list."""
    page.goto((CANVAS / "index.html").as_uri())
    page.click("#btn-sample")
    env = page.evaluate('glossContainer.buildShareEnvelope("archive")')
    files = env["bundle_files"]
    asset = json.loads(files["asset-map.json"]["text"])
    asset["entities"].extend([
        {"name": "geneID", "entity_role": "feature",
         "bindings": [{"table_id": "raw", "column": "geneID", "delimiter": "/"}]},
        {"name": "Description", "bindings": [{"table_id": "raw", "column": "Description"}]},
    ])
    files["asset-map.json"]["text"] = json.dumps(asset)
    rows = files["tables/raw.csv"]["text"].splitlines()
    rows[0] += ",Description,geneID"
    for i in range(1, len(rows)):
        if i == 162:
            rows[i] += ",Large," + "/".join(f"M{j:03d}" for j in range(28))
        else:
            rows[i] += ",Set,S088/S180/Outside" if i in (88, 180) else ",,"
    files["tables/raw.csv"]["text"] = "\n".join(rows)
    env["project_crystals"]["sample_xz"]["drop_xray"] = {
        "dropped_records": [{"reason": "oob", "entity": "Outside", "x_col": "X", "x_val": 201}]
    }
    doc = folder / "members.html"
    template = (CANVAS / "index.html").read_text()
    doc.write_text(re.sub(r'(<script id="gloss-crystal-payload"[^>]*>)</script>',
                          lambda m: m[1] + json.dumps(env).replace("<", r"\u003c") + "</script>", template, count=1))
    page.goto(doc.as_uri() + "?surface=workbench")
    dock = page.locator("#reading-guide")
    src = page.locator('[data-board-fig="sample_xy"]')
    point = src.locator('[data-gloss-el="S180"]')
    point.hover()
    expect(page.locator("#hover-hud")).to_contain_text("3 个基因")
    expect(src.locator("[data-hl-stroked]")).to_have_count(1)
    point.click()
    page.get_by_role("button", name="查看 3 个基因").click()
    expect(dock.locator(".member-grid button")).to_have_text(["S088", "S180", "Outside"])
    expect(dock.locator(".member-result")).to_contain_text("2 / 3")
    dock.locator('[data-cross="pin"]').click()
    target = page.locator('[data-board-fig="sample_xz"]')
    expect(target.locator("[data-hl-stroked]")).to_have_count(2)
    dock.locator('[data-member="Outside"]').click()
    expect(dock).to_contain_text("越界未画出")
    expect(target.locator("[data-hl-stroked]")).to_have_count(0)
    dock.locator('[data-member="S088"]').click()
    expect(target.locator("[data-hl-stroked]")).to_have_attribute("data-gloss-el", "S088")
    assert page.evaluate("glossContainer.getState().selectedMark.elementId") == "S180"
    dock.locator('[data-cross="go"]').click()
    expect(dock.locator("h2")).to_have_text("S088")
    dock.locator(".read-back").click()
    expect(dock.locator('[data-member="S088"]')).to_have_attribute("aria-pressed", "true")
    expect(src.locator("[data-hl-stroked]")).to_have_attribute("data-gloss-el", "S180")
    expect(target.locator("[data-hl-stroked]")).to_have_count(1)
    page.keyboard.press("Escape")
    expect(dock.locator("[data-set]")).to_be_visible()
    expect(target.locator("[data-hl-stroked]")).to_have_count(0)
    page.click("#btn-reader-mode")
    dock.locator("[data-set]").click()
    expect(dock.locator("[data-member='S180']")).to_be_visible()
    dock.locator(".read-back").click()
    dock.locator(".read-back").click()
    page.fill("#read-search", "S088")
    page.press("#read-search", "Enter")
    expect(dock.locator("[data-mark]")).to_have_count(2)
    dock.locator(".read-back").click()
    page.fill("#read-search", "Large")
    page.press("#read-search", "Enter")
    dock.locator("[data-set]").click()
    expect(dock.locator(".member-grid button")).to_have_count(12)
    page.click('[data-members-page="1"]')
    expect(dock.locator(".member-grid button").first).to_have_text("M012")
    page.fill("#member-search", "m027")
    page.press("#member-search", "Enter")
    expect(dock.locator('[data-member="M027"]')).to_have_attribute("aria-pressed", "true")
    expect(dock.locator(".member-result")).to_contain_text("未匹配")

    # A graph can be explored from a portable project without a precomputed
    # topology. Keep the exact source row even with repeated set labels.
    dock.locator('[data-read="graph"]').click()
    graph = page.locator(".rl-root")
    expect(graph.locator(".rl-member[aria-pressed=true]")).to_have_text("M027")
    expect(graph.locator(".rg-node")).to_have_count(2)
    expect(graph.locator('[data-rel="objects"], [data-rel="figures"]')).to_have_count(0)
    board = graph.locator(".rg-board").element_handle()
    graph.locator('[data-rel="search"]').click()
    graph.locator(".rl-page input").fill("S088")
    graph.locator(".rl-page input").press("Enter")
    expect(graph.locator(".rl-single")).to_have_text("S088")
    expect(graph.locator(".rl-origin")).to_contain_text("2 个集合")
    graph.locator('[data-rel="reverse"]').click()
    graph.locator("[data-rel-set]").last.click()
    expect(graph.locator(".rl-origin")).to_contain_text("180")
    graph.locator('[data-rel-member="Outside"]').click()
    expect(graph.locator('[data-rl-fig="1"]')).to_contain_text("越界未画出")
    graph.locator('[data-rl-fig="1"]').click()
    expect(graph.locator(".rl-page")).to_contain_text("越界未画出")
    graph.locator('[data-rel-member="S088"]').click()
    expect(graph.locator(".rl-detail-title")).to_have_text("S088")
    expect(graph.locator('.rg-node [data-rl-match]')).to_have_count(2)
    assert board.evaluate("el => el.isConnected")
    graph.locator('[data-rel="open"]').click()
    expect(dock.locator("h2")).to_have_text("S088")
    dock.locator('[data-read="graph"]').click()
    graph.locator(".rl-back").click()
    expect(graph.locator(".rl-member[aria-pressed=true]")).to_have_text("S088")
    graph.locator('[data-rel="origin"]').click()
    expect(src.locator("[data-hl-stroked]")).to_have_attribute("data-gloss-el", "S180")

    # Edge samples are not the full intersection. Follow a missing sample
    # from its bound row and keep the filter on return from comparison.
    env["semantic_graph"] = {"figure_relations": [
        {"source": "sample_xy", "target": "sample_xz", "rel": "expands_to",
         "meta": {"n_expanded": 2, "sample_entities": ["S180"]}},
    ]}
    linked = folder / "linked.html"
    linked.write_text(re.sub(r'(<script id="gloss-crystal-payload"[^>]*>)</script>',
                             lambda m: m[1] + json.dumps(env).replace("<", r"\u003c") + "</script>", template, count=1))
    page.goto(linked.as_uri() + "?surface=figure-graph&fig=sample_xy&members=S180")
    graph.locator(".rg-edge-pill").click()
    graph.locator(".rl-page input").fill("S088")
    graph.locator('[data-rel-name="S088"]').click()
    expect(graph.locator(".rl-member[aria-pressed=true]")).to_have_text("S088")
    expect(graph.locator(".rl-origin")).to_contain_text("180")
    graph.locator("#btn-fg-pair").click()
    expect(page.locator(".crystal-board")).to_have_count(2)
    page.click("#btn-return-graph")
    expect(graph.locator(".rl-page input")).to_have_value("S088")
    expect(graph.locator(".rg-edge-pill")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Escape")
    expect(graph.locator(".rl-drawer")).to_be_hidden()
    expect(graph.locator(".rl-member[aria-pressed=true]")).to_have_text("S088")


def exercise_related_records(page: Page, folder: Path):
    page.goto((CANVAS / "index.html").as_uri())
    page.click("#btn-sample")
    env = page.evaluate('glossContainer.buildShareEnvelope("archive")')
    statement = "比较 S088 和 S180 在 Y 轴上的位置。"
    env["living_grammar"] = {"spec": {
        "grammar": "gloss-living/v1", "surface": {"type": "workbench"},
        "record_guides": {"h": {"source": statement, "title": "哪一个点更高？",
                                  "objects": [["样本", ["S088", "S180"]], ["变量", ["Y"]]]}},
    }}
    env["workspace"].update({
        "evidence": [
            {"evidence_id": f"ref-{i}", "title": f"样本来源 {i}", "anchors": {"entity_ids": ["S088"]},
             "created_at": "2025-10-01", "domain": "local_field"} for i in (1, 2)
        ],
        "accretions": {"entity_dossiers": {"S088": [{"added_by": "agent", "title": "初步分析"}]}},
        "hypotheses": [{"hypothesis_id": "h", "statement": statement, "supporting_evidence_ids": ["ref-1"],
                        "reverification_status": "refutes", "reverification_checks": [{
                            "disclosure": "核验详情", "target_scope": "sample_xy.gloss:raw", "compared_feature": "Y",
                            "query_summary": "Compare values for S088 and S180",
                            "verdict": "refutes", "focus_median": 0, "rest_median": -1}]}],
        "decisions": [{"disposition": "ruled_out", "target_id": "h",
                       "rationale": "查看 S088/S120/S180 在 sample_xy.gloss:raw 中的值。"}],
    })
    env["project_crystals"]["sample_xz"]["workspace"] = {
        "evidence": [{"evidence_id": "ref-1", "title": "另一张图中的同号记录",
                      "anchors": {"entity_ids": ["S180"]}}],
    }
    doc = folder / "records.html"
    template = (CANVAS / "index.html").read_text()
    doc.write_text(re.sub(r'(<script id="gloss-crystal-payload"[^>]*>)</script>',
                          lambda m: m[1] + json.dumps(env).replace("<", r"\u003c") + "</script>", template, count=1))
    page.goto(doc.as_uri())
    guide = page.locator("#reading-guide")
    page.fill("#read-search", "S088")
    page.press("#read-search", "Enter")
    guide.get_by_role("button", name="相关记录 · 5").click()
    expect(guide.locator(".read-group")).to_have_count(3)
    expect(guide).not_to_contain_text("样本来源")
    guide.get_by_role("button", name=re.compile("研究依据")).click()
    expect(guide.locator(".read-entry")).to_have_count(1)
    expect(guide).to_contain_text("样本来源 1")
    assert "2025-10-01" not in guide.inner_text()
    guide.get_by_text("来源与记录信息").click()
    assert "2025-10-01" in guide.inner_text()
    guide.get_by_role("button", name="下一条").click()
    expect(guide).to_contain_text("样本来源 2")
    assert "2025-10-01" not in guide.inner_text()
    page.keyboard.press("Escape")
    guide.get_by_role("button", name=re.compile("假说与决定")).click()
    expect(guide).to_contain_text("数据反驳")
    expect(guide.locator("h3")).to_have_text("哪一个点更高？")
    assert "核验详情" not in guide.inner_text() and "sample_xy.gloss" not in guide.inner_text()
    guide.get_by_role("button", name="S180").click()
    expect(guide.locator(".read-preview")).to_contain_text("S180")
    assert page.evaluate("glossContainer.getState().selectedEntities") == ["S088"]
    page.keyboard.press("Escape")
    expect(guide.locator(".read-preview")).to_have_count(0)
    guide.locator('[data-record="checks"] summary').click()
    expect(guide.locator(".read-medians dd")).to_have_text(["中位数", "0", "-1"])
    guide.get_by_text("原文与来源").click()
    expect(guide.locator(".read-verbatim")).to_have_text(statement)
    assert "sample_xy.gloss" in guide.inner_text() and "核验详情" not in guide.inner_text()
    assert "Compare values" not in guide.inner_text()
    guide.get_by_text("核验原文").click()
    expect(guide.locator('[data-record="query"] code')).to_have_text("Compare values for S088 and S180")
    guide.get_by_role("button", name="下一条").click()
    expect(guide).to_contain_text("已排除")
    guide.get_by_role("button", name="S088 等 3 项").click()
    expect(guide.locator(".read-list")).to_contain_text("S120")
    guide.get_by_role("button", name="图 1 的数据表").click()
    expect(guide.locator(".read-preview code")).to_have_text(["sample_xy.gloss", "raw"])
    guide.locator("[data-close-preview]").click()
    # Retain the specific record, draft and selection while changing modes.
    page.click("#btn-reader-mode")
    expect(page.locator("#dock-scroll .read-entry")).to_have_count(1)
    expect(guide).to_contain_text("已排除")
    page.keyboard.press("Escape")
    expect(guide.locator(".read-group")).to_have_count(3)
    page.keyboard.press("Escape")
    expect(guide.locator("h2")).to_have_text("S088")
    guide.locator('[data-read="ask"]').click()
    page.fill("#read-question", "这行数据如何核实？")
    page.click('[data-dock-tab="analysis"]')
    page.click('[data-dock-tab="inspect"]')
    expect(page.locator("#read-question")).to_have_value("这行数据如何核实？")
    page.press("#read-question", "Escape")
    page.click("#btn-reader-mode")
    expect(page.locator("#dock-pane")).to_be_hidden()
    expect(guide.locator("h2")).to_have_text("S088")
    assert page.evaluate("glossContainer.getState().selectedEntities") == ["S088"]

    page.click("#btn-reader-mode")
    page.click('[data-dock-tab="analysis"]')
    page.click(".wb-research > summary")
    card = page.locator(".wb-research .research")
    expect(card.locator(".rs-tabs")).to_contain_text("证据 2")
    expect(card.locator(".rs-list")).to_contain_text("哪一个点更高？")
    assert "ref-1" not in card.inner_text() and "核验详情" not in card.inner_text()
    card.locator(".refutes").click()
    card.locator('[data-record="checks"] > summary').click()
    expect(card.locator(".read-medians dd")).to_have_text(["中位数", "0", "-1"])
    card.locator(".rs-links > summary").click()
    expect(card.locator(".rs-links .rs-row")).to_have_count(1)
    card.locator(".rs-links .rs-row").click()
    expect(card.locator(".read-entry")).to_contain_text("样本来源 1")
    card.locator("[data-rs-back]").click()
    expect(card.locator(".rs-decisions")).to_contain_text("研究决定")
    card.locator("[data-rs-back]").click()
    card.locator("[data-rs-scope]").click()
    card.locator("[data-rs-tab=evidence]").click()
    expect(card.locator(".rs-row")).to_have_count(3)
    expect(card.locator(".rs-list")).to_contain_text("另一张图中的同号记录")


def exercise_phone(page: Page, url: str):
    page.goto(url)
    page.tap("#btn-sample")
    mark = page.locator('[data-gloss-el="S180"]')
    mark.tap()
    expect(page.locator("#reading-guide h2")).to_have_text("S180")
    expect(page.locator("#dock-pane")).to_be_hidden()
    assert page.evaluate("""() => document.querySelector('.crystal-board').getBoundingClientRect().bottom
        <= document.querySelector('#reading-guide').getBoundingClientRect().top""")
    page.tap('[data-read="back"]')
    page.tap("#btn-reader-mode")
    mark.tap()
    page.tap('[data-cap-act="0"]')
    expect(page.locator("#dock-scroll")).to_contain_text("S180")
    expect(page.locator("#dock-scroll .wb-values dt")).to_have_text(["X", "Y"])
    page.wait_for_function("""() => document.querySelector('.crystal-board').getBoundingClientRect().bottom
        <= document.querySelector('#dock-pane').getBoundingClientRect().top""")
    page.tap("#btn-stage-table")
    expect(page.locator("#dock-pane")).to_be_hidden()
    expect(page.locator(".gdg-row-card").first).to_contain_text("S180")
    page.tap("#btn-drawer-close")
    page.tap("#btn-rail")
    page.tap('[data-obj-fig="sample_xz"]')
    expect(page.locator("#object-strip-wrap")).to_be_hidden()
    expect(page.locator("#lbl-figure-name")).to_contain_text("X 与 Z")
    page.tap("#btn-ui-mode")
    page.select_option("#leader-picker", "label-S162")
    hit = page.locator('[data-leader-hit="label-S162"]')
    label = page.locator('.crystal-board [data-gloss-el="label-S162"]')
    # Wait for the mobile dock to settle and the stroke to receive hits
    # before capturing viewport coordinates for the raw touch events.
    hit.tap(trial=True)
    box = hit.bounding_box()
    session = page.context.new_cdp_session(page)
    for step in range(8):
        session.send("Input.dispatchTouchEvent", {
            "type": "touchMove" if step else "touchStart",
            "touchPoints": [{"x": box["x"] + box["width"] / 2 - step * 2,
                             "y": box["y"] + box["height"] / 2 - step * 4}],
        })
    session.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    # A committed drag replaces the temporary preview transform, even when
    # the picking stroke is recreated under the finger.
    expect(label).to_have_attribute("transform", re.compile(r"^translate\([^)]+\)$"))
    page.tap("#btn-undo")
    assert not label.get_attribute("transform")
    page.tap("#btn-ui-mode")
    page.tap("#btn-surface-picker")
    page.tap('[data-pick-surf="workspace"]')
    expect(page.locator(".ws-group")).to_have_count(1)
    page.locator("[data-ws-group-pick]").last.tap()
    expect(page.locator(".ws-group .ws-tab.active")).to_contain_text("检视")
    assert page.evaluate("""() => ['header', '.ws-grammar-bar'].every(sel => {
        const el = document.querySelector(sel)
        return el.scrollWidth <= el.clientWidth + 1
    })""")


def main():
    with web_app() as url, TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 848}, reduced_motion="reduce")
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        try:
            page.goto(url)
            exercise_workbench(page)
            exercise_leaders(page)
            exercise_workspace(page)
            exercise_exports(page, Path(tmp))
            exercise_trust_report(page, Path(tmp))
            exercise_related_records(page, Path(tmp))
            exercise_members(page, Path(tmp))
            page = browser.new_page(viewport={"width": 375, "height": 812}, is_mobile=True,
                                    has_touch=True, reduced_motion="reduce")
            page.set_default_timeout(5000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            exercise_phone(page, url)
            assert not errors, errors
        except Exception:
            print("Browser errors", errors, page.evaluate("glossContainer.getState().selectedEntities"))
            print(page.locator("body").inner_text()[:500])
            raise
        finally:
            browser.close()
    print("Canvas workbench, workspace and offline exports passed.")


if __name__ == "__main__":
    main()
