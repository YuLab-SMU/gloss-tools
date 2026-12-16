"""Exercise the built web app and its portable exports with Python Playwright.

Run from the repository root after `python3 packages/canvas/build.py`. Uses only
the built-in synthetic project and temporary downloads. No local engine needed.
"""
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
    expect(page.locator("#object-strip .obj-pick")).to_have_count(2)
    page.click('[data-pin-fig="sample_xz"]')
    expect(page.locator(".crystal-board")).to_have_count(2)
    mark = page.locator('[data-board-fig="sample_xz"] [data-gloss-el="S180"]')
    mark.click()
    expect(page.locator("#lbl-figure-name")).to_contain_text("X 与 Z")
    assert "S180" in page.evaluate("glossContainer.getState().selectedEntities")
    page.click('[data-cap-act="0"]')
    expect(page.locator("#dock-scroll")).to_contain_text("S180")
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
    page.click('button[data-surface="workspace"]')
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
    expect(page.locator("#object-strip .obj-pick")).to_have_count(2)


def exercise_phone(page: Page, url: str):
    page.goto(url)
    page.tap("#btn-sample")
    mark = page.locator('[data-gloss-el="S180"]')
    mark.tap()
    page.tap('[data-cap-act="0"]')
    expect(page.locator("#dock-scroll")).to_contain_text("S180")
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
