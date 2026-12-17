"""Exercise the real static Pages demos and optionally refresh the guide screenshots.

Build the site first with --preserve-demos-from pointing at the deployed Pages
tree, or with --with-demos. Only a local, temporary HTTP server is used.
"""
from __future__ import annotations

import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading

from playwright.sync_api import Browser, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def guides(browser: Browser, base: str, site: Path, width: int) -> None:
    """Check both entry points, links, chapter history and small-screen controls."""
    index = json.loads((site / "docs-data/index.json").read_text())
    chapters = [d for d in index["docs"] if d["group_zh"] == "用户教程"]
    assert len(chapters) == 9
    page = browser.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce")
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
    page.goto(base)
    cards = page.locator(".example-grid .example")
    expect(cards).to_have_count(4)
    assert all(url.startswith(base + "examples.html#") for url in cards.evaluate_all("a => a.map(x => x.href)"))
    cards.first.click()
    expect(page.locator("#question")).to_contain_text("DUSP6")
    expect(page.locator("#guide")).to_have_attribute("target", "_blank")
    expect(page.locator("#guide")).to_have_attribute("href", "./docs.html#doc=" + chapters[0]["slug"])
    page.goto(base + "docs.html")
    for i, chapter in enumerate(chapters):
        expect(page.locator("#docs-meta")).to_contain_text(f"{i+1} / {len(chapters)}")
        expect(page.locator("#docs-nav [aria-current]")).to_have_attribute("href", "#doc=" + chapter["slug"])
        expect(page.locator("#docs-content h1")).to_be_visible()
        expect(page.locator(".try-example")).to_be_visible()
        page.evaluate("""async () => {
          for (const img of document.querySelectorAll('#docs-content img')) {
            img.loading = 'eager';
            await img.decode();
          }
        }""")
        if i == 0:
            page.locator(".zoom-shot").first.click()
            expect(page.locator("#doc-image img")).to_be_visible()
            page.keyboard.press("Escape")
            expect(page.locator("#doc-image")).to_be_hidden()
        if chapter["slug"] == "guide-faq-prompts":
            expect(page.locator(".prompt-line")).to_have_count(20)
            page.locator(".guide-more summary").first.click()
            expect(page.locator(".prompt-line button").first).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if i + 1 < len(chapters):
            page.locator("#docs-pager a").last.click()
    page.go_back()
    expect(page.locator("#docs-meta")).to_contain_text("8 / 9")
    if width < 760:
        expect(page.locator("#docs-sidebar")).to_be_hidden()
        page.click("#toggle-docs")
    page.fill("#docs-search", "火山图上的一个点")
    page.locator('#docs-nav [href="#doc=guide-what-is-gloss"]').click()
    expect(page.locator("#docs-meta")).to_contain_text("1 / 9")
    if width < 760:
        expect(page.locator("#docs-sidebar")).to_be_hidden()
    page.locator("a.try-example").click()
    expect(page.locator("#question")).to_contain_text("DUSP6")
    assert not errors, errors
    page.close()
    print(width, "guide navigation, links and screenshots passed", flush=True)


def exercise(browser: Browser, base: str, width: int, capture: bool) -> None:
    narrow = width < 760
    page = browser.new_page(viewport={"width": width, "height": 844 if narrow else 900},
                            has_touch=narrow, is_mobile=narrow, reduced_motion="reduce")
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
    frame = page.frame_locator("#stage iframe")
    counter = page.locator("#counter")

    def launch(key):
        page.goto(base + "examples.html#" + key)
        expect(page.locator("#status")).to_be_hidden()
        expect(frame.locator("body")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(width, key, flush=True)

    def shot(name, selector=None):
        if capture:
            page.mouse.move(0, 0)
            page.wait_for_timeout(250)
            target = frame.locator(selector) if selector else page.locator("#stage iframe")
            target.screenshot(path=ROOT / "docs" / "guide" / "assets" / (name + ".png"))

    def done():
        expect(page.locator("#advance")).to_be_visible()
        expect(counter).to_contain_text("已找到")

    launch("cellgemma-perturbation")
    guide = frame.locator("#reading-guide")
    expect(guide).to_be_visible()
    guide.locator(".read-example").filter(has_text="B2M").click()
    expect(counter).to_have_text("1 / 2")
    guide.locator('[data-read="back"]').click()
    guide.locator("#read-search").fill("DUSP6")
    guide.locator("#read-results button").first.click()
    expect(counter).to_have_text("2 / 2")
    expect(guide).to_contain_text("7.73")
    shot("reading-point")
    page.click("#btn-theme-toggle")
    expect(guide.locator("h2")).to_have_text("DUSP6")
    page.click("#btn-theme-toggle")
    page.click("#btn-lang-toggle")
    expect(guide.locator("h2")).to_have_text("DUSP6")
    page.click("#btn-lang-toggle")
    guide.locator("summary").first.click()
    done()
    if not narrow:
        frame.locator("#btn-reader-mode").click()
        guide.get_by_text("在数据表中查看").click()
        expect(frame.locator("body")).to_contain_text("查看全部")
        shot("workbench-row")
    page.click("#retry")
    expect(frame.locator(".read-example").first).to_be_visible()
    expect(counter).to_have_text("1 / 2")

    launch("limits")
    frame.locator("#btn-trust-modal").click()
    expect(counter).to_have_text("2 / 2")
    frame.get_by_role("button", name="HLA-A", exact=True).first.click()
    expect(frame.locator("#trust-position")).to_contain_text("13.4")
    done()
    shot("check-limits", "#modal-dialog")

    page.click("#advance")
    print(width, "members", flush=True)
    expect(page.locator("#question")).to_contain_text("B2M")
    expect(frame.locator("[data-member]:not([data-member=''])")).to_have_count(9)
    frame.locator('[data-member="B2M"]').click()
    expect(counter).to_have_text("2 / 3")
    frame.locator('[data-read="graph"]').click()
    expect(counter).to_have_text("3 / 3")
    frame.locator("[data-rel-member=ICAM1]").click()
    expect(counter).to_have_text("1 / 3")
    frame.locator("[data-rel-member=B2M]").click()
    expect(counter).to_have_text("3 / 3")
    frame.locator('[data-rl-node="3"]' if narrow else '[data-rl-fig="3"]').click()
    expect(frame.locator(".rl-page dd")).to_have_count(6)
    done()
    shot("trace-b2m")
    frame.locator("[data-rel-member=ICAM1]").click()
    expect(frame.locator(".rl-detail-title")).to_have_text("ICAM1")

    launch("evidence")
    frame.locator(".wb-research .rs-row.supports").first.click()
    expect(counter).to_have_text("2 / 2")
    frame.locator(".wb-research summary").filter(has_text="核验过程").first.click()
    done()
    shot("research-check")

    launch("leader")
    frame.locator("#btn-ui-mode").click()
    expect(counter).to_have_text("2 / 2")
    frame.locator("#leader-picker").select_option(label="ETV4")
    done()
    expect(frame.locator(".leader-card")).to_be_visible()
    shot("edit-leader")

    launch("review")
    if capture:
        page.set_viewport_size({"width": width, "height": 1270})
    frame.locator("#btn-export-open").click()
    expect(counter).to_have_text("2 / 2")
    frame.locator("#share-preview-box summary").click()
    done()
    preview = frame.locator("#share-preview-box")
    expect(preview).to_contain_text("已移除")
    expect(preview).to_contain_text("raw(8列)")
    preview.scroll_into_view_if_needed()
    shot("review-scope", "#modal-dialog")
    if capture:
        page.set_viewport_size({"width": width, "height": 900})

    for project, name, field in [("ibd-multiomics", "UC_019", "Batch_2"),
                                 ("hcc-oncoprint", "HCC_P19", "TMB=14.60")]:
        launch(project)
        frame.locator(f'.gk-ref-chip.entity[data-ref-id="{name}"]').first.click()
        expect(frame.locator("#plate-focus-bar")).to_contain_text(name)
        expect(frame.locator("#plate-focus-bar")).to_contain_text(field)
        done()
        if name == "HCC_P19":
            shot("plate-sample")
    launch("h5n1-phylogeny")
    guide.locator(".read-example").first.click()
    done()
    assert not errors, errors
    page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT / "dist/pages")
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(args.site))) as http:
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                base = f"http://127.0.0.1:{http.server_port}/"
                exercise(browser, base, 1440, args.capture)
                exercise(browser, base, 390, False)
                for width in (1440, 390):
                    guides(browser, base, args.site, width)
                browser.close()
        finally:
            http.shutdown()


if __name__ == "__main__":
    main()
