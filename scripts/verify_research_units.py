"""Run the research-unit round trip, responsive layout and recovery checks on fresh synthetic data."""
from __future__ import annotations

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
paths = [str(ROOT / path) for path in ("packages/engine/src", "packages/mcp/src", "packages/canvas/tests", "showcase")]
sys.path[:0] = paths

from gloss_tools import export_unit, project_unit, save_unit  # noqa: E402
from gloss_tools.daemon import stop_daemon  # noqa: E402
from run_research_unit import build  # noqa: E402
from verify_research_unit import verify  # noqa: E402


def check_readers(project: Path) -> None:
    review = project / "stores-review.html"
    archive = project / "internal.html"
    assert export_unit(project, "stores", archive, share_mode="archive")["ok"]
    for private in ("milk_freshness", "promo_budget_k", "S47 到 S50", "周例会"):
        assert private not in review.read_text()
        assert private in archive.read_text()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in (390, 600, 1440):
            page = browser.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce")
            page.context.set_offline(True)
            page.set_default_timeout(2500)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            for file in (review, archive):
                page.goto(file.as_uri())
                assert page.locator("table").count() == 1, "repeat headings prevent comparing rows"
                rows = page.locator("tbody tr:visible")
                expect(rows).to_have_count(4)
                search = page.get_by_role("searchbox")
                search.focus()
                page.keyboard.type("s48")
                expect(rows).to_have_count(1)
                expect(rows.first).to_contain_text("-44.2")
                if file == archive:
                    page.get_by_role("button", name="来源", exact=False).first.click()
                    page.get_by_role("button", name="原表", exact=False).first.click()
                    expect(search).to_have_value("s48")
                search.fill("no such row")
                expect(rows).to_have_count(0)
                expect(page.get_by_role("status").filter(has_text="没有匹配")).to_be_visible()
                search.press("Escape")
                expect(search).to_be_focused()
                expect(rows).to_have_count(4)
                search.fill("hub_b")
                expect(rows).to_have_count(2)
                page.get_by_role("button", name="清除筛选").click()
                expect(search).to_be_focused()
                expect(rows).to_have_count(4)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if width == 390:
                    assert page.locator("table").evaluate("t => t.scrollWidth <= innerWidth")
            assert not errors, errors
            page.close()

        original = review.read_bytes()
        assert save_unit(project, "stores", review={}, unit_revision=1)["ok"]
        assert not project_unit(project, "stores")["turns"]
        assert review.read_bytes() == original
        empty = project / "empty.html"
        assert export_unit(project, "stores", empty)["ok"]
        page = browser.new_page()
        page.goto(empty.as_uri())
        expect(page.get_by_text("尚未授权", exact=False)).to_be_visible()
        expect(page.get_by_role("searchbox")).to_have_count(0)
        browser.close()


def main() -> None:
    with TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        os.environ["GLOSS_DAEMON_STATE_FILE"] = str(folder / "daemon.json")
        os.environ["PYTHONPATH"] = os.pathsep.join(paths[:2])
        project = folder / "demo"
        assert build(project)["verified"]
        try:
            print(verify(project, "stores", None, folder))
            check_readers(project)
        finally:
            stop_daemon()
    print("Research units passed across CLI, MCP, App test host, Canvas and offline HTML.")


if __name__ == "__main__":
    main()
