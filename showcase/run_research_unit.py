"""Make an offline, reproducible question and a separate field-limited review using synthetic data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages/engine/src"))

from gloss_tools import answer_context, export_unit, project_unit, save_unit  # noqa: E402


def build(project: Path) -> dict:
    # Never replace an existing project or touch the original example bundles.
    project.mkdir(parents=True, exist_ok=False)
    with ZipFile(ROOT / "packages/testdata/coffee.zip") as archive:
        archive.extractall(project)
    figure = "fig2_store_promo"
    focus = {"figure": figure, "entities": ["S47", "S48", "S49", "S50"], "table": "raw"}
    ctx = answer_context(project, "S47 到 S50 的评分变化与配送延误各是多少？", focus)
    if not ctx["ok"]:
        raise ValueError(ctx)
    plan = dict(ctx["plan"], blocks=[{"type": "rows", "refs": list(ctx["rows"])}, {"type": "sources"}])
    review = {"columns": {f"{figure}/raw": ["store_id", "supply_hub", "delivery_delay_min", "rating_change_pct"]}}
    saved = save_unit(project, "stores", plan=plan, review=review)
    if not saved["ok"]:
        raise ValueError(saved)
    view = project_unit(project, "stores", "review")
    if not view["ok"]:
        raise ValueError(view)
    return export_unit(project, "stores", project / "stores-review.html", expect_digest=view["digest"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="A new directory for the example")
    args = parser.parse_args()
    try:
        result = build(args.project.resolve())
    except (ValueError, OSError) as e:
        parser.error(str(e))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["ok"] else 1)
