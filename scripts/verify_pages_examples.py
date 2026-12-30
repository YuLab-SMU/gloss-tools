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
from tempfile import TemporaryDirectory
import threading

from playwright.sync_api import Browser, expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FORK = '[data-gk-tree-node="P1_tree::21"] .gk-tree-node-hit'
TIPS = ["S09", "S10", "S11", "S12"]
NOTE = "请核对 S09 的采样地点。"


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def guides(browser: Browser, base: str, site: Path, width: int) -> None:
    """Check both entry points, links, chapter history and small-screen controls."""
    index = json.loads((site / "docs-data/index.json").read_text())
    chapters = [d for d in index["docs"] if d["group_zh"] == "用户教程"]
    assert len(chapters) == 11 and chapters[-1]["slug"] == "guide-research-units"
    review = (site / "demos/stores-review.html").read_text()
    assert "S48" in review and "-44.2" in review
    assert all(secret not in review for secret in ("milk_freshness", "promo_budget_k", "周例会", "S47 到 S50"))
    page = browser.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce")
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base) else route.abort())
    page.goto(base)
    cards = page.locator(".example-grid .example")
    expect(cards).to_have_count(4)
    tree_card = page.locator('.example[href="./examples.html#ring-notes"]')
    expect(tree_card).to_be_visible()
    tree_card.locator("img").evaluate("img => { img.loading = 'eager'; return img.decode() }")
    expect(tree_card.locator("img")).to_have_attribute("src", "./docs-assets/docs/guide/assets/ring-export.png")
    assert all(url.startswith(base + "examples.html#") for url in cards.evaluate_all("a => a.map(x => x.href)"))
    cards.first.click()
    expect(page.locator("#question")).to_contain_text("DUSP6")
    expect(page.locator("#status")).to_be_hidden()
    expect(page.frame_locator("#stage iframe").locator("body")).to_be_visible()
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
        if chapter["slug"] == "guide-research-units":
            link = page.locator("a.try-example")
            expect(link).to_have_attribute("href", "./demos/stores-review.html")
            link.click()
            expect(page.locator("tbody tr:visible")).to_have_count(4)
            page.get_by_role("searchbox").fill("s48")
            expect(page.locator("tbody tr:visible")).to_have_count(1)
            expect(page.locator("tbody tr:visible")).to_contain_text("-44.2")
            page.go_back()
            expect(page.locator("#docs-content h1")).to_be_visible()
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
    expect(page.locator("#docs-meta")).to_contain_text(f"{len(chapters)-1} / {len(chapters)}")
    if width < 760:
        expect(page.locator("#docs-sidebar")).to_be_hidden()
        page.click("#toggle-docs")
    page.fill("#docs-search", "火山图上的一个点")
    page.locator('#docs-nav [href="#doc=guide-what-is-gloss"]').click()
    expect(page.locator("#docs-meta")).to_contain_text(f"1 / {len(chapters)}")
    if width < 760:
        expect(page.locator("#docs-sidebar")).to_be_hidden()
    page.locator("a.try-example").click()
    expect(page.locator("#question")).to_contain_text("DUSP6")
    expect(page.locator("#status")).to_be_hidden()
    expect(page.frame_locator("#stage iframe").locator("body")).to_be_visible()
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

    launch("tree-notes")

    def pick(selector):
        el = frame.locator(selector)
        if narrow:
            el.tap()
        else:
            el.click()

    pick('[data-gk-tree-node="P1_tree::22"] .gk-tree-node-hit')
    pick("[data-tree-highlight]")
    expect(counter).to_have_text("1 / 5")
    pick("[data-tree-remove]")
    pick(FORK)
    expect(counter).to_have_text("2 / 5")
    expect(guide.locator(".read-fact code")).to_have_text(TIPS)
    pick("[data-tree-highlight]")
    expect(counter).to_have_text("3 / 5")
    guide.locator("[data-tree-label]").fill("支系 A")
    pick("[data-tree-apply]")
    expect(counter).to_have_text("4 / 5")
    pick('svg text:text-is("S08")')
    expect(counter).to_have_text("4 / 5")
    pick('svg text:text-is("S09")')
    expect(counter).to_have_text("5 / 5")
    guide.locator("[data-tree-label]").fill("核对地点")
    pick("[data-tree-apply]")
    expect(counter).to_contain_text("已标注")
    expect(page.locator("#advance")).to_have_attribute("href", "./docs.html#doc=guide-tree-notes")
    pick('[data-read="back"]')
    expect(guide.locator("[data-tree-jump]")).to_have_count(2)
    pick('[data-tree-jump="P1_tree::21"]')
    expect(guide.locator("[data-tree-label]")).to_have_value("支系 A")

    launch("ring-notes")
    pick('[data-gk-tree-node="P1_tree::26"] .gk-tree-node-hit')
    expect(counter).to_have_text("2 / 5")
    pick("[data-tree-highlight]")
    expect(counter).to_have_text("3 / 5")
    guide.locator("[data-tree-label]").fill("支系 A")
    pick("[data-tree-apply]")
    expect(counter).to_have_text("4 / 5")
    if narrow:
        pick('svg text:text-is("S02")')
        pick('[data-tree-track$="ring:3"]')
    else:
        pick('[data-gloss-el="E0131"]')
    expect(counter).to_have_text("5 / 5")
    guide.locator("[data-tree-label]").fill("记录 10 次")
    pick("[data-tree-apply]")
    expect(counter).to_contain_text("已标注")
    assert not errors, errors
    page.close()


def tree_markup(browser: Browser, base: str, capture: bool) -> None:
    """Use the standalone figure and its real downloads for chapter 10."""
    assets = ROOT / "docs/guide/assets"
    page = browser.new_page(viewport={"width": 1480, "height": 850},
                            device_scale_factor=1.5, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(base + "demos/tree-notes.gloss.html")
    node = page.locator(FORK)

    def shot(name):
        if capture:
            page.mouse.move(4, 220)
            expect(page.locator("#toast-msg.show")).to_have_count(0)
            page.wait_for_timeout(200)
            page.screenshot(path=assets / f"tree-{name}.png")

    def download(selector, dest):
        page.click("#btn-export-open")
        with page.expect_download() as dl:
            page.click(selector)
        dl.value.save_as(dest)

    band = page.locator('[data-tree-band="P1_tree::21"]')
    clade = page.locator('[data-tree-ink="P1_tree::21"]')
    arrow = page.locator('[data-tree-ink="P1_tree::tip:9"]')
    field = page.locator("#reading-guide [data-tree-label]")
    guide = page.locator("#reading-guide")
    node.click()
    expect(guide.locator(".read-fact code")).to_have_text(TIPS)
    shot("clade")
    page.click("[data-tree-highlight]")
    expect(band).to_be_visible()
    field.fill("支系 A")
    field.press("Enter")
    expect(clade.locator("text")).to_have_text("支系 A")
    shot("label")

    page.locator('svg text:text-is("S09")').click()
    expect(guide.locator("h2")).to_have_text("S09")
    field.fill("核对地点")
    page.click("[data-tree-apply]")
    expect(arrow.locator("text")).to_have_text("核对地点")
    shot("arrow")

    # The same fork can carry a separate, private review thread.
    clade.locator("text").click()
    page.click('[data-read="comment"]')
    page.fill("#inp-cp-body", NOTE)
    shot("note")
    page.click("#btn-cp-save")
    pin = page.locator("[data-comment-pin] circle").first
    point = [node.get_attribute(k) for k in ("cx", "cy")]
    assert [pin.get_attribute(k) for k in ("cx", "cy")] == point
    with TemporaryDirectory() as temp:
        receipt, figure = Path(temp) / "notes.json", Path(temp) / "marked.svg"
        archive = Path(temp) / "marked.gloss.html"
        download("#exp-review-json", receipt)
        note, = json.loads(receipt.read_text())["figures"]["tree-notes"]
        assert note["messages"][0]["body"] == NOTE
        assert note["anchor"]["kind"] == "point"
        assert note["anchor"]["point_pt"] == list(map(float, point))
        assert note["anchor"]["entities"] == TIPS
        page.click('[data-read="back"]')
        page.click('[data-comment-pin]')
        expect(guide.locator(".read-fact code")).to_have_text(TIPS)
        expect(page.locator(".comment-msg-body")).to_have_text(NOTE)
        page.click("#btn-cp-close")

        arrow.locator("text").click()
        expect(field).to_have_value("核对地点")
        # Download with a tip selected, including the real editable archive.
        download("#exp-svg", figure)
        download("#exp-living", archive)
        assert NOTE not in figure.read_text()
        page.goto(figure.as_uri())
        expect(band).to_be_visible()
        expect(clade.locator("text")).to_have_text("支系 A")
        # Horizontal SVG lines have zero CSS box height. Check their actual
        # stroke, length and marker reference instead of box visibility.
        assert arrow.locator("line[marker-end]").evaluate("""line =>
            line.getTotalLength() > 0 && getComputedStyle(line).stroke !== 'none' &&
            !!document.querySelector(line.getAttribute('marker-end').slice(4,-1))""")
        expect(arrow.locator("text")).to_have_text("核对地点")
        expect(page.locator("[data-comment-pin], .gk-tree-node")).to_have_count(0)
        assert band.evaluate("""b => {
            const texts = Array.from(document.querySelectorAll('text'));
            const box = b.getBBox();
            const x = box.x + box.width;
            const line = document.querySelector('[data-tree-kind="arrow"] line');
            const names = texts.filter(t => /^S[0-9]+$/.test(t.textContent));
            const target = names.find(t => t.textContent === 'S09').getBBox();
            return names.length === 12 && names.every(t => {
              const r = t.getBBox();
              return ((r.x >= box.x && r.x + r.width <= x && r.y >= box.y &&
                r.y + r.height <= box.y + box.height) === (Number(t.textContent.slice(1)) >= 9));
            }) && line.x2.baseVal.value > target.x + target.width &&
              Math.abs(line.y2.baseVal.value - target.y - target.height/2) < 2 &&
              (b.compareDocumentPosition(document.querySelector('circle[data-gloss-el]')) & 4) !== 0;
        }""")
        if capture:
            page.locator("svg").screenshot(path=assets / "tree-export.png")

        page.goto(archive.as_uri())
        expect(band).to_be_visible()
        expect(arrow.locator("text")).to_have_text("核对地点")
        clade.locator("text").click()
        expect(field).to_have_value("支系 A")
        page.click('[data-tree-color="#8741A5"]')
        expect(clade.locator("text")).to_have_attribute("fill", "#8741A5")
        page.click("[data-tree-highlight]")
        expect(band).to_have_count(0)
        expect(clade.locator("text")).to_have_text("支系 A")
        page.keyboard.press("Control+z")
        expect(band).to_be_visible()
        page.click('[data-read="inspect"]')
        dock = page.locator('#dock-pane .tree-tools')
        dock.locator("input").fill("支系 B")
        dock.locator("[data-tree-apply]").click()
        expect(clade.locator("text")).to_have_text("支系 B")
        expect(band).to_have_count(1)
        dock.locator("[data-tree-remove]").click()
        expect(band).to_have_count(0)
        expect(clade).to_have_count(0)
        expect(arrow.locator("text")).to_be_visible()
        expect(page.locator("[data-comment-pin]")).to_have_count(1)
    assert not errors, errors
    page.close()
    print("Tree annotations, comment receipt, exported SVG and editable HTML passed", flush=True)


def ring_markup(browser: Browser, base: str, capture: bool) -> None:
    """Check selection, drag, cancellation and real exported multi-track artwork."""
    assets = ROOT / "docs/guide/assets"
    page = browser.new_page(viewport={"width": 1400, "height": 920},
                            device_scale_factor=1.5, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(5000)
    page.goto(base + "demos/ring-notes.gloss.html")
    fork = page.locator('[data-gk-tree-node="P1_tree::26"] .gk-tree-node-hit')
    field = page.locator("#reading-guide [data-tree-label]")
    band = page.locator('path[data-tree-band="P1_tree::26"]')
    clade = page.locator('[data-tree-ink="P1_tree::26"]')
    label = clade.locator("text")
    arrow = page.locator('[data-tree-ink="P1_tree::tip:2::ring:3"]')
    leader = arrow.locator('polyline[marker-end]')

    def shot(name):
        if capture:
            page.mouse.move(5, 200)
            expect(page.locator("#toast-msg.show")).to_have_count(0)
            page.wait_for_timeout(200)
            page.screenshot(path=assets / f"ring-{name}.png")

    def drag(el, dx, dy, cancel=False):
        # Leaving the fork replaces the hover overlay. Read the current
        # handle in one DOM operation after its replacement is mounted.
        page.mouse.move(4, 220)
        expect(el).to_be_visible()
        box = el.evaluate("el => el.getBoundingClientRect().toJSON()")
        x, y = box["x"] + box["width"]/2, box["y"] + box["height"]/2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + dx, y + dy, steps=8)
        if cancel:
            page.keyboard.press("Escape")
        page.mouse.up()

    def download(selector, dest):
        page.click("#btn-export-open")
        with page.expect_download() as dl:
            page.click(selector)
        dl.value.save_as(dest)

    fork.hover()
    expect(page.locator('[data-tree-ui="P1_tree::26"] path')).to_be_visible()
    expect(band).to_have_count(0)
    fork.click()
    expect(page.locator("#reading-guide .read-fact code")).to_have_text(TIPS)
    drag(page.locator('[data-tree-grip="scope"]'), 26, -26)
    expect(clade).to_have_attribute("data-tree-level-ink", "2")
    page.keyboard.press("Control+z")
    expect(band).to_have_count(0)
    page.click("[data-tree-highlight]")
    field.fill("支系 A")
    field.press("Enter")
    expect(label).to_have_text("支系 A")
    original = band.get_attribute("d")
    shot("clade")
    scope = page.locator('[data-tree-grip="scope"]')
    drag(scope, 26, -26)
    expect(clade).to_have_attribute("data-tree-level-ink", "2")
    assert band.get_attribute("d") != original
    page.keyboard.press("Control+z")
    expect(band).to_have_attribute("d", original)
    page.keyboard.press("Control+Shift+z")
    expect(clade).to_have_attribute("data-tree-level-ink", "2")
    page.select_option("[data-tree-level]", "3")
    old_x = label.get_attribute("x")
    drag(label, -55, -18, cancel=True)
    expect(label).to_have_attribute("x", old_x)
    drag(label, -55, -18)
    assert float(label.get_attribute("x")) < float(old_x) - 20
    page.click("[data-tree-auto]")
    expect(label).to_have_attribute("x", old_x)
    drag(label, -55, -18)
    manual_x = label.get_attribute("x")

    page.locator('[data-gloss-el="E0131"]').click()
    expect(page.locator("#reading-guide h2")).to_have_text("S02")
    expect(page.locator(".tree-tracks b")).to_have_text(["S02", "Hill", "Wet", "10"])
    page.click('[data-tree-track$="ring:2"]')
    expect(page.locator(".tree-paint")).to_contain_text("第 2 圈")
    drag(page.locator('[data-tree-grip="position"]'), 32, -15)
    second = page.locator('[data-tree-ink="P1_tree::tip:2::ring:2"]')
    expect(second.locator("polyline[marker-end]")).to_be_visible()
    expect(arrow).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(second).to_have_count(0)
    page.click('[data-tree-track$="ring:3"]')
    field.fill("记录 10 次")
    page.click("[data-tree-apply]")
    expect(leader).to_be_visible()
    shot("track")
    endpoint = leader.get_attribute("points").split()[-1]
    drag(arrow.locator("text"), 45, 16)
    assert leader.get_attribute("points").split()[-1] == endpoint
    expect(page.locator("[data-tree-auto]")).to_be_visible()
    assert float(leader.get_attribute("points").split()[0].split(",")[0]) > 455
    with TemporaryDirectory() as temp:
        figure, archive = Path(temp)/"ring.svg", Path(temp)/"ring.gloss.html"
        spec, png = Path(temp)/"view.json", Path(temp)/"ring.png"
        download("#exp-view-spec", spec)
        ops = json.loads(spec.read_text())["operations"]
        assert len(ops) == 2 and all(o["polar"]["manual"] for o in ops)
        download("#exp-svg", figure)
        download("#exp-png", png)
        assert png.read_bytes().startswith(b"\x89PNG")
        download("#exp-living", archive)
        page.goto(figure.as_uri())
        expect(page.locator("[data-tree-ui],[data-tree-guide],[data-tree-grip],.gk-tree-node")).to_have_count(0)
        expect(band).to_have_attribute("d", original)
        expect(label).to_have_attribute("x", manual_x)
        expect(arrow.locator("text")).to_have_text("记录 10 次")
        assert band.evaluate("""b => {
            const pts = Array.from(document.querySelectorAll('circle[data-gloss-el]'));
            const rings = Array.from(document.querySelectorAll('polygon[data-gloss-el]'));
            const inside = pt => b.isPointInFill(new DOMPoint(pt.x,pt.y));
            return pts.length === 16 && pts.every((pt, i) =>
              inside({x:pt.cx.baseVal.value,y:pt.cy.baseVal.value}) === (i>=8 && i<12)) &&
              rings.length===48 && rings.every((r,i) => {
                const box=r.getBBox();
                return (b.compareDocumentPosition(r)&4) &&
                    inside({x:box.x+box.width/2,y:box.y+box.height/2}) === (i%16>=8 && i%16<12);
              });
        }""")
        if capture:
            page.locator("svg").screenshot(path=assets / "ring-export.png")
        page.goto(archive.as_uri())
        expect(label).to_have_attribute("x", manual_x)
        expect(band).to_have_attribute("d", original)
        arrow.locator("text").click()
        expect(field).to_have_value("记录 10 次")
        page.click("[data-tree-remove]")
        expect(arrow).to_have_count(0)
        label.click()
        page.click('[data-read="inspect"]')
        page.locator("#dock-pane [data-tree-level]").select_option("0")
        expect(clade).to_have_attribute("data-tree-level-ink", "0")
        expect(label).to_have_attribute("x", manual_x)
    assert not errors, errors
    page.close()
    print("Circular tree guides, drags, three tracks and real exports passed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT / "dist/pages")
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--capture-tree", action="store_true", help="Only refresh chapter 10 screenshots")
    parser.add_argument("--capture-rings", action="store_true", help="Only refresh circular tree screenshots")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(args.site))) as http:
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                base = f"http://127.0.0.1:{http.server_port}/"
                if not args.capture_tree:
                    ring_markup(browser, base, args.capture or args.capture_rings)
                if args.capture_rings:
                    browser.close()
                    return
                tree_markup(browser, base, args.capture or args.capture_tree)
                if args.capture_tree:
                    browser.close()
                    return
                exercise(browser, base, 1440, args.capture)
                exercise(browser, base, 390, False)
                for width in (1440, 390):
                    guides(browser, base, args.site, width)
                browser.close()
        finally:
            http.shutdown()


if __name__ == "__main__":
    main()
