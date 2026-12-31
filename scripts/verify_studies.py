"""Check the Pages case studies, Canvas point bindings and actual offline downloads."""
import argparse
import csv
import functools
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
from urllib.parse import urljoin

from playwright.sync_api import expect, sync_playwright

from build_pages import build_pages
from verify_pages_examples import Handler


# Figure, selected ID, comparison ID, raw field, selected value, comparison value,
# selected point index, raw rows, distinct entries, rows per entry.
CASES = [
    ("dose", "GO:0007059", "GO:0000070", "434/18860", "14.92×", "25.80×", 0, 267, 267, 1),
    ("flower", "NewGene_2916", "maker-LG06-augustus-gene-30.24", "52.59632", "−4.23303", "+2.812607", 8, 32, 16, 2),
    ("poplar", "GO:0097305", "GO:0042631", "DR SINEs", "7 / 7", "3 / 7", 35, 224, 32, 7),
]


def inspect(browser, base, tmp, width):
    mobile = width == 390
    page = browser.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce",
                            has_touch=mobile, is_mobile=mobile, color_scheme="light")
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(base)
    cards = page.locator(".study-grid .example")
    expect(cards).to_have_count(3)
    for i, (key, *_) in enumerate(CASES):
        card = cards.nth(i)
        expect(card).to_have_attribute("href", "./studies.html#" + key)
        card.locator("img").evaluate("e => { e.loading = 'eager'; return e.decode() }")
    cards.first.click()
    for name, first, second, raw, a, b, point, count, unique, size in CASES:
        page.locator(f'.studies a[href="#{name}"]').click()
        entry = page.locator("#entry")
        expect(entry).to_have_value(first)
        expect(page.locator("#entry option")).to_have_count(unique)
        expect(page.locator("#readout")).to_contain_text(a)
        expect(page.locator("#overlay circle")).to_have_count(size)
        expect(page.locator("#compare")).to_contain_text(b)
        page.locator("#compare").click()
        expect(entry).to_have_value(second)
        expect(page.locator("#readout")).to_contain_text(b)
        page.locator("#next").click()
        page.locator("#prev").click()
        expect(entry).to_have_value(second)
        # A real pointer or touch at the source SVG coordinates must restore the first record.
        marks = page.request.get(urljoin(base, f"studies/{name}.json")).json()["marks"]
        assert len(marks) == count
        xy = page.locator("#overlay").evaluate("""(svg, p) => ({
            x: p[0] * svg.clientWidth / svg.viewBox.baseVal.width,
            y: p[1] * svg.clientHeight / svg.viewBox.baseVal.height
        })""", marks[point])
        if mobile:
            page.locator("#overlay").tap(position=xy)
            page.locator("#zoom").tap()
            assert page.locator("#viewport").evaluate("e => e.scrollWidth > e.clientWidth")
            page.locator("#zoom").tap()
        else:
            page.locator("#overlay").click(position=xy)
        expect(entry).to_have_value(first)
        page.locator("#btn-lang-toggle").click()
        page.locator("#btn-theme-toggle").click()
        expect(page.locator("html")).to_have_attribute("lang", "en")
        expect(page.locator("#readout")).to_contain_text(a)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#btn-lang-toggle").click()
        page.locator("#btn-theme-toggle").click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if mobile:
            continue
        with page.expect_popup() as popup:
            page.locator("#canvas").click()
        canvas = popup.value
        canvas.on("pageerror", lambda exc: errors.append(str(exc)))
        circles = canvas.locator("circle[data-gloss-role=data_mark]")
        expect(circles).to_have_count(count)
        circles.nth(point).click()
        canvas.get_by_text("查看原始字段", exact=True).first.click()
        expect(canvas.locator("body")).to_contain_text(first)
        expect(canvas.locator("body")).to_contain_text(raw)
        canvas.close()
        for link in ("csv", "svg", "review"):
            with page.expect_download() as download:
                page.locator("#" + link).click()
            path = tmp / download.value.suggested_filename
            download.value.save_as(path)
            if link == "csv":
                with path.open(encoding="utf-8", newline="") as file:
                    rows = list(csv.DictReader(file))
                assert len(rows) == count and raw in rows[point].values()
            if link == "svg":
                assert "<svg " in path.read_text(encoding="utf-8")
            if link == "review":
                review = browser.new_page()
                review.context.set_offline(True)
                review.goto(path.as_uri())
                expect(review.locator("tbody tr:visible")).to_have_count(size * 2)
                review.locator("input[type=search]").fill(first)
                expect(review.locator("tbody tr:visible")).to_have_count(size)
                expect(review.locator("body")).to_contain_text(raw)
                review.close()
    assert not errors, errors
    page.close()
    print(width, "clusterProfiler studies passed", flush=True)


def verify(base, tmp):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in (1440, 390):
            inspect(browser, base, tmp, width)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Verify an existing deployment instead of a temporary local build")
    args = parser.parse_args()
    with TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        if args.url:
            verify(args.url.rstrip("/") + "/", tmp)
        else:
            build_pages(tmp / "site", rebuild_canvas=False)
            handler = functools.partial(Handler, directory=str(tmp / "site"))
            with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
                threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    verify(f"http://127.0.0.1:{server.server_port}/", tmp)
                finally:
                    server.shutdown()
