"""Read-only, bounded scientific answer planning. The agent chooses references and
blocks. Only the engine supplies observations, receipt scope and actions.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from .audit import evaluate_claims, verify_manifest_integrity
from .bundle import GlossBundle, load_bundle, parse_float
from .focus import focus_locate
from .living_grammar import is_internal_table, validate_living_spec
from .query import query_bundle
from .references import check_feature, check_scope, record_ref, workspace_capture
from .workspace import read_workspace

Doc = dict[str, Any]
MAX_ROWS = 16
MAX_SOURCES = 12
MAX_CHECKS = 12
MAX_BLOCKS = 5


def _fail(code: str, message: str, hint: str = "Refresh context and use only its available references.", **extra: Any) -> Doc:
    return {"ok": False, "gate_status": "FAIL", "error_code": code, "summary": message, "retry_guidance": hint, **extra}


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _bundles(target: str | Path) -> dict[str, GlossBundle]:
    p = Path(target).resolve()
    paths = [p] if p.is_file() or (p / "asset-map.json").is_file() else sorted(
        [f for f in p.glob("*.gloss") if f.is_dir()] + list(p.glob("*.gloss.zip"))
    )
    if not 1 <= len(paths) <= 32:
        raise ValueError("Choose one crystal or a project with 1–32 figures.")
    figures = {}
    for path in paths:
        if path != p and not path.resolve().is_relative_to(p):
            raise ValueError("Figure outside selected project.")
        b = load_bundle(path)
        fid = b.stem_path().stem
        if b.is_derived_package or b.derived_manifest or not b.capture_id or fid in figures:
            raise ValueError("Expected distinct, versioned source crystals.")
        figures[fid] = b
    return figures


def _omissions(b: GlossBundle, tid: str, row: Doc) -> list[Doc]:
    ir = b.asset_map.get("ir") or {}
    funnel = ir.get("data_funnel") or {}
    drops = []
    for layer in ir.get("layers") or []:
        acc = layer.get("row_accounting") or {}
        if layer.get("raw_table") != tid or str(row["_row_id"]) not in {str(i) for i in acc.get("dropped_raw_row_ids") or []}:
            continue
        item = {"layer": layer["layer_id"], "geom": layer.get("geom"),
                **{k: acc.get(k) for k in ("n_raw", "n_built", "n_dropped_oob", "n_dropped_na")}, "bounds": []}
        if funnel.get("n_plot_input") == acc.get("n_raw") and acc.get("n_raw") is not None:
            item.update({k: funnel.get(k) for k in ("n_upstream", "n_plot_input", "n_upstream_excluded")})
        for axis in ("x", "y"):
            field = (layer.get("aes") or {}).get(axis)
            if not isinstance(field, str):
                continue
            value = parse_float(row.get(field))
            scales = [s for s in ir.get("scales") or [] if s.get("aesthetic") == axis]
            if value is None or len(scales) != 1 or scales[0].get("trans") not in (None, "identity"):
                continue
            lim = scales[0].get("limits")
            if not isinstance(lim, list) or len(lim) != 2:
                continue
            lo, hi = map(parse_float, lim)
            if lo is not None and hi is not None and lo < hi and not lo <= value <= hi:
                item["bounds"].append({"axis": axis, "field": field, "value": value, "limits": [lo, hi],
                                       "scale": scales[0].get("scale_id")})
        # A title's n can count something other than rows. Preserve both scopes.
        if b.exists("scene/texts.json"):
            titles = [t.get("text", "") for t in b.read_json("scene/texts.json") if t.get("semantic_role") == "plot_title"]
            match = re.search(r"\bn\s*=\s*(\d+)\b(?![,.]\d)", " ".join(titles), flags=re.I)
            if match and int(match[1]) not in (item.get("n_upstream"), item["n_raw"], item["n_built"]):
                item["unreconciled_title_n"] = int(match[1])
        drops.append(item)
    return drops


def _rows(b: GlossBundle, entities: list[str], table: str | None) -> list[Doc]:
    """Look up declared identities, including exact members of delimited sets."""
    if not entities:
        return []
    fid = b.stem_path().stem
    bindings = dict.fromkeys((bind.get("table_id"), bind.get("column"))
                             for ent in b.asset_map.get("entities") or [] for bind in ent.get("bindings") or [])
    found: dict[tuple[str, str], Doc] = {}
    for tid, col in bindings:
        if not col or not tid or (table and tid != table) or is_internal_table(tid):
            continue
        delim = b.member_delimiters.get((tid, col))
        if delim:
            data = b.load_table(tid)
            records = data[1] if data else []
        else:
            page = query_bundle(b, table_id=tid, where={col: entities}, limit=MAX_ROWS + 1)
            records = page.get("rows") or []
        for row in records:
            value = str(row.get(col) or "")
            tokens = {t.strip() for t in delim.split(value)} if delim else {value}
            hits = [name for name in entities if name in tokens]
            if not hits or not row.get("_row_id"):
                continue
            key = (tid, str(row["_row_id"]))
            if key not in found:
                if len(found) >= MAX_ROWS:
                    raise ValueError("Too many matching rows. Narrow the table, figure or entities.")
                cells = {k: v for k, v in row.items() if k != "_row_id" and len(str(v)) <= 256}
                if len(cells) > 24:
                    cells = dict(list(cells.items())[:24])
                found[key] = {"figure": fid, "capture": b.capture_id, "table": tid, "row": key[1],
                              "cells": cells, "columns_omitted": len(row) - 1 - len(cells),
                              "entities": hits, "drops": _omissions(b, tid, row)}
            else:
                found[key]["entities"] = list(dict.fromkeys(found[key]["entities"] + hits))
    return list(found.values())


def _receipt(check: Doc, figures: dict[str, GlossBundle]) -> Doc:
    fid, table = check_scope(check)
    target = figures.get(fid)
    feature = check_feature(check)
    cap = check.get("bound_capture_id")
    data = target.load_table(table) if target and table in target.table_schemas and not is_internal_table(table) else None
    bound = bool(data and cap and cap == target.capture_id)
    valid_feature = bool(bound and feature and (feature in data[0] or any(r.get("row_label") == feature for r in data[1])))
    status = "current" if valid_feature else ("stale" if target and cap and cap != target.capture_id else "unbound")
    return {"id": check.get("check_id"), "figure": fid, "table": table, "capture": cap, "status": status,
            "feature": feature, "method": check.get("method"), "verdict": check.get("verdict"),
            "query": str(check.get("query_summary") or "")[:400],
            **{k: check.get(k) for k in ("n_focus", "n_rest", "focus_median", "rest_median",
                                          "support_criterion", "refutation_criterion")},
            "observed": str(check.get("observed_result") or "")[:400],
            "counterexamples": [json.dumps(v, ensure_ascii=False)[:300] for v in (check.get("counterexamples") or [])[:4]],
            "n_counterexamples": len(check.get("counterexamples") or [])}


def _context(figures: dict[str, GlossBundle], question: str, focus: Doc) -> Doc:
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 500:
        return _fail("QUESTION_REQUIRED", "Supply a question of 1–500 characters.")
    if not isinstance(focus, dict) or set(focus) - {"figure", "table", "entities", "hypothesis_id", "evidence_id"}:
        return _fail("INVALID_FOCUS", "Use figure, table, entities, hypothesis_id or evidence_id.")
    names = focus.get("entities", [])
    if not isinstance(names, list) or len(names) > 6 or any(not isinstance(n, str) or not n.strip() or len(n) > 120 for n in names):
        return _fail("INVALID_FOCUS", "Use up to six exact entity names.")
    if any(not isinstance(v, str) or not v or len(v) > 512 for k, v in focus.items() if k != "entities"):
        return _fail("INVALID_FOCUS", "Use nonempty string identifiers.")
    owner, table = focus.get("figure"), focus.get("table")
    hid, eid = focus.get("hypothesis_id"), focus.get("evidence_id")
    if (owner and owner not in figures) or (hid and eid) or (not names and not hid and not eid):
        return _fail("INVALID_FOCUS", "Select entities or one ledger record.", figures=list(figures))
    if (eid and (table or names)) or (hid and table):
        return _fail("INVALID_FOCUS", "Select one evidence ID, or a hypothesis and optional entities, or rows.")
    coverage = hid == "*"
    if coverage and not owner:
        return _fail("INVALID_FOCUS", "Select a figure for ledger coverage.")
    selection = {owner: figures[owner]} if owner else figures
    sources, hypotheses, rows, probes = [], [], [], {}
    for fid, b in selection.items():
        ws = read_workspace(b)
        cap = workspace_capture(ws, b.capture_id)
        if cap != b.capture_id and (hid or eid or ws.get("evidence")):
            return _fail("STALE_LEDGER", f"Reconcile ledger and crystal versions for {fid}.")
        for h in ws.get("hypotheses") or []:
            ref = record_ref(fid, cap, h["hypothesis_id"])
            if coverage or hid in (ref, h["hypothesis_id"]):
                hypotheses.append((fid, ref, h))
        for ev in ws.get("evidence") or []:
            ref = record_ref(fid, cap, ev["evidence_id"])
            anchored = set((ev.get("anchors") or {}).get("entity_ids") or [])
            if eid and eid not in (ref, ev["evidence_id"]):
                continue
            if not eid and not anchored.intersection(names):
                continue
            sources.append({"ref": ref, "figure": fid, "capture": cap, "id": ev["evidence_id"],
                            "retrieved_at": ev.get("retrieved_at"), "domain": ev.get("domain"), "title": str(ev.get("title") or "")[:160],
                            "uri": str(ev.get("source_uri") or "")[:400],
                            "entities": [name for name in names if name in anchored],
                            "summary": str(ev.get("claim_summary") or "")[:320]})
    if hid and (not hypotheses or (not coverage and len(hypotheses) != 1)):
        return _fail("AMBIGUOUS_RECORD" if hypotheses else "NOT_FOUND", "Select exactly one hypothesis by figure.",
                     candidates=[ref for _, ref, _ in hypotheses])
    if eid and not sources:
        return _fail("NOT_FOUND", "No matching evidence.")
    reports, targets, total_checks = [], {}, 0
    if len(hypotheses) > MAX_CHECKS:
        return _fail("BUDGET_EXCEEDED", "Select one hypothesis.")
    for fid, ref, h in hypotheses:
        sources = [e for e in sources if e["figure"] == fid]
        checks = [_receipt(c, figures) for c in h.get("reverification_checks") or []]
        text = str(h.get("statement") or "")
        total_checks += len(checks)
        if total_checks > MAX_CHECKS or len(text) > 1600:
            return _fail("BUDGET_EXCEEDED", "Inspect the full hypothesis ledger before summarizing.")
        hypothesis = {"ref": ref, "figure": fid, "statement": text, "checks": checks, "entities": []}
        for name in names:
            mentioned = bool(re.search(r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])", text))
            matched = [c["id"] for c in checks if c["status"] == "current" and c["feature"] == name
                       and c["id"] and c["verdict"] in ("supports", "refutes", "insufficient_evidence")]
            hypothesis["entities"].append({"name": name, "mentioned": mentioned, "checked_by": matched})
        reports.append(hypothesis)
        targets.update(dict.fromkeys((c["figure"], c["table"]) for c in checks if c["status"] == "current"))
    hypothesis = reports[0] if reports and not coverage else None
    if reports:
        for target, tid in targets:
            rows.extend(_rows(figures[target], names, tid))
    elif not eid:
        for fid, b in selection.items():
            matches = _rows(b, names, table)
            if matches:
                probes[fid] = focus_locate(b, entities=names).get("unrendered_entities") or {}
                rows.extend(matches)
        if not rows and not sources:
            return _fail("NOT_FOUND", "No declared row or anchored source matches. Check table and entity IDs.")
    if not eid:
        sources.sort(key=lambda s: str(s["retrieved_at"] or ""), reverse=True)
    if len(rows) > MAX_ROWS or len(sources) > MAX_SOURCES:
        return _fail("BUDGET_EXCEEDED", "Narrow the figure or entities before requesting a preview.")
    deps = {x["figure"] for x in sources + rows}
    for report in reports:
        deps.add(report["figure"])
        deps.update(c["figure"] for c in report["checks"] if c["figure"] in figures)
    captures = {}
    for fid in sorted(deps):
        b = figures[fid]
        if not verify_manifest_integrity(b)["valid"]:
            return _fail("INVALID_MANIFEST", f"Source integrity check failed for {fid}.")
        captures[fid] = b.capture_id
    allowed = []
    if rows:
        allowed.extend(["rows", "value"])
    if any(row["drops"] for row in rows):
        allowed.append("funnel")
    if any(drop["bounds"] for row in rows for drop in row["drops"]):
        allowed.append("boundary")
    if reports:
        allowed.append("coverage" if coverage else "comparison")
    if sources:
        allowed.append("choose_source" if eid and len(sources) > 1 else "sources")
    ctx = {"question": question, "focus": focus, "captures": captures, "probes": probes,
           "rows": {f"r{i}": r for i, r in enumerate(rows, 1)}, "hypothesis": hypothesis,
           "sources": sources, "available_blocks": allowed}
    if coverage:
        ctx["coverage"] = reports
    if len(json.dumps(ctx, ensure_ascii=False).encode()) > 48_000:
        return _fail("BUDGET_EXCEEDED", "Narrow the query or inspect individual records.")
    snapshot = _digest(ctx)
    return {"ok": True, "gate_status": "PASS", "snapshot": snapshot, **ctx,
            "plan": {"question": question, "focus": focus, "snapshot": snapshot, "blocks": []},
            "instructions": "Fill plan.blocks in reading order. Use {type,ref} for boundary/funnel, {type,refs} for rows, "
                            "{type:'value',ref,field} alone for one number, {type} for comparison/sources/choose_source. "
                            "Include comparison for a hypothesis or coverage for hypothesis_id=*. Refresh context after ingestion."}


def answer_context(target: str | Path, question: str, focus: Doc) -> Doc:
    try:
        return _context(_bundles(target), question, focus)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        return _fail("INVALID_CONTEXT", str(exc))


def _compile(figures: dict[str, GlossBundle], ctx: Doc, blocks: list[Doc]) -> Doc:
    rows, hypothesis = ctx["rows"], ctx["hypothesis"]
    compiled, mounts, warnings = [], [], []
    seen = set()
    for spec in blocks:
        if not isinstance(spec, dict) or spec.get("type") not in ctx["available_blocks"]:
            return _fail("UNAVAILABLE_BLOCK", "Block requires a matching, scoped capability.")
        kind = spec["type"]
        extra = {"value": {"ref", "field"}, "rows": {"refs"}, "boundary": {"ref"}, "funnel": {"ref"}}
        if set(spec) != {"type"} | extra.get(kind, set()) or kind in seen:
            return _fail("INVALID_BLOCK", f"Use the declared fields once per block type ({kind}).")
        seen.add(kind)
        block: Doc = {"id": kind, "type": kind}
        if "ref" in spec:
            row = rows.get(spec["ref"])
            if not row:
                return _fail("INVALID_REFERENCE", "Unknown row reference.")
            fid = row["figure"]
            block["row"] = row
        if kind == "value":
            field = spec["field"]
            value = parse_float(row["cells"].get(field))
            if len(blocks) != 1 or value is None:
                return _fail("INVALID_VALUE", "Use one numeric observation in a text-only plan.")
            claim = {"table": row["table"], "where": {"_row_id": row["row"]}, "op": "max",
                     "column": field, "expected": value}
            audit = evaluate_claims(figures[fid], [claim])[0]
            if audit["status"] != "VERIFIED" or [str(i) for i in audit["matched_row_ids"]] != [row["row"]]:
                return _fail("VALUE_NOT_VERIFIED", "Could not uniquely verify this table cell.")
            block.update(field=field, value=value, audit=audit)
            block["text"] = f"{', '.join(row['entities'])} · {field} = {row['cells'][field]}  ({fid} / {row['table']} #{row['row']})"
        elif kind in ("boundary", "funnel"):
            if not row["drops"] or (kind == "boundary" and not any(d["bounds"] for d in row["drops"])):
                return _fail("INVALID_REFERENCE", "The selected row has no matching drop or explicit limit.")
            if kind == "funnel" and any(d.get("unreconciled_title_n") is not None for d in row["drops"]):
                warnings.append("TITLE_COUNT_SCOPE_UNRESOLVED")
            if kind == "boundary":
                mounts.append({"figure": fid, "mark": "OmittedGhosts", "zone": "in_coord", "projection": "annotate"})
            else:
                mounts.append({"figure": fid, "mark": "FunnelStepBar", "zone": "context_rail"})
        elif kind == "rows":
            refs = spec["refs"]
            if not isinstance(refs, list) or not refs or len(set(refs)) != len(refs) or any(r not in rows for r in refs):
                return _fail("INVALID_REFERENCE", "Select distinct rows from this snapshot.")
            block["rows"] = [rows[r] for r in refs]
        elif kind in ("comparison", "coverage"):
            reports = ctx.get("coverage") or [hypothesis]
            if kind == "coverage":
                block["reports"] = reports
            else:
                block["hypothesis"] = hypothesis
            if any(c["status"] != "current" for report in reports for c in report["checks"]):
                warnings.append("STALE_OR_UNBOUND_RECEIPT")
            mounts.append({"figure": reports[0]["figure"], "mark": "EpistemicBalanceTree",
                           "zone": "context_rail", "include_refuted": True})
        else:
            block["sources"] = ctx["sources"]
        compiled.append(block)
    if ctx.get("coverage") and "coverage" not in seen:
        return _fail("MISSING_COVERAGE", "Show all hypotheses, including unmeasured and refuted branches.")
    if hypothesis and "comparison" not in seen:
        return _fail("MISSING_COMPARISON", "Keep all receipts when answering a hypothesis question.")
    spec = {"grammar": "gloss-living/v1", "surface": {"type": "workbench"}, "views": mounts}
    if mounts:
        # Validate each contributing bundle, never write or replace the persistent living spec.
        for fid in {m["figure"] for m in mounts}:
            result = validate_living_spec(figures[fid], {**spec, "views": [m for m in mounts if m["figure"] == fid]})
            if not result["ok"]:
                return _fail("GRAMMAR_REJECTED", result["summary"], diagnostics=result["diagnostics"])
            warnings.extend(d["error_code"] for d in result["diagnostics"])
    summary = compiled[0].get("text", "")
    if hypothesis:
        checked = [v["name"] for v in hypothesis["entities"] if v["checked_by"]]
        missing = [v["name"] for v in hypothesis["entities"] if not v["checked_by"]]
        parts = []
        if checked:
            parts.append("本假说已有针对 " + "、".join(checked) + " 的比较记录")
        if missing:
            parts.append("未找到针对 " + "、".join(missing) + " 的有效比较记录")
        if parts:
            summary = "，".join(parts) + "。"
    elif ctx.get("coverage"):
        features = list(dict.fromkeys(c["feature"] for h in ctx["coverage"] for c in h["checks"]
                                      if c["status"] == "current" and c["verdict"] in
                                      ("supports", "refutes", "insufficient_evidence")))
        summary = f"共 {len(ctx['coverage'])} 条假说，当前有比较记录的对象为 " + ("、".join(features) or "无") + "。"
    elif "choose_source" in seen:
        summary = f"项目中有 {len(ctx['sources'])} 条同号记录，请选择引用来源。"
    elif "boundary" in seen:
        row = next(b["row"] for b in compiled if b["type"] == "boundary")
        summary = " ".join(f"{'、'.join(row['entities'])} 的 {v['field']} = {v['value']:g}，超出显示范围 "
                           f"[{v['limits'][0]:g}, {v['limits'][1]:g}]。" for d in row["drops"] for v in d["bounds"])
    elif "rows" in seen:
        selected = next(b["rows"] for b in compiled if b["type"] == "rows")
        summary = "、".join(f"{r['figure']} / {r['table']} #{r['row']}" for r in selected)
    return {"ok": True, "gate_status": "WARN" if warnings else "PASS", "warnings": warnings,
            "format": "gloss-answer/v1", "question": ctx["question"], "snapshot": ctx["snapshot"],
            "captures": ctx["captures"], "mode": "text" if "value" in seen else "interactive",
            "blocks": compiled, "spec": spec, "summary": summary or " · ".join(b["type"] for b in compiled)}


def preview_answer(target: str | Path, plan: Doc) -> Doc:
    """Re-read dependencies. No saved artifacts, focus writes, graph caches or agent-provided values."""
    if not isinstance(plan, dict) or set(plan) != {"question", "focus", "snapshot", "blocks"}:
        return _fail("INVALID_PLAN", "Use the plan returned by context.")
    if not isinstance(plan["blocks"], list) or not 1 <= len(plan["blocks"]) <= MAX_BLOCKS:
        return _fail("INVALID_PLAN", f"Choose 1–{MAX_BLOCKS} blocks.")
    try:
        figures = _bundles(target)
        ctx = _context(figures, plan["question"], plan["focus"])
        if not ctx["ok"]:
            return ctx
        if ctx["snapshot"] != plan["snapshot"]:
            return _fail("STALE_SNAPSHOT", "Answer dependencies changed. Request a new context.")
        return _compile(figures, ctx, plan["blocks"])
    except (ValueError, OSError, KeyError, TypeError) as exc:
        return _fail("INVALID_PLAN", str(exc))
