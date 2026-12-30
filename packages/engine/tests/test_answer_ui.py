"""Scope and execution regressions. No generated showcase data required."""
import json

from gloss_tools import add_evidence, build_semantic_graph, upsert_hypothesis, validate_living_spec
from gloss_tools.semantic_graph import read_semantic_graph
from test_living_grammar import _make_rich_bundle


def test_local_ledger_identifiers(tmp_path):
    for name in ("A", "B"):
        figure = _make_rich_bundle(tmp_path, name)
        add_evidence(figure, "local_field", name, name, "local://note", {"entity_ids": ["SPP1"]}, evidence_id="EV-001")
        upsert_hypothesis(figure, name, supporting_evidence_ids=["EV-001"], hypothesis_id="HYP-001")
    g = build_semantic_graph(tmp_path, write_cache=False)
    edges = [e for e in g["edges"] if e["rel"] == "supports_hypothesis"]
    assert len(edges) == 2
    for e in edges:
        assert g["nodes"][e["source"]]["figure_id"] == g["nodes"][e["target"]]["figure_id"]
    for kind, key in [("evidence", "EV-001"), ("hypothesis", "HYP-001")]:
        for args in [dict(node_id=key), dict(mode="bridge", source_id="A", target_id=key)]:
            failure = read_semantic_graph(g, **args)
            assert failure["gate_status"] == "FAIL" and len(failure["candidates"]) == 2
        spec = {"grammar": "gloss-living/v1", "surface": {"legend": f"@{kind}({key})"}}
        result = validate_living_spec(tmp_path, spec)
        assert result["error_code"] == "AMBIGUOUS_RECORD"
        for ref in result["diagnostics"][0]["candidates"]:
            assert read_semantic_graph(g, node_id=ref)["ok"]
            spec["surface"]["legend"] = f"@{kind}({ref})"
            assert validate_living_spec(tmp_path, spec)["gate_status"] == "PASS"
        spec["surface"]["legend"] = f"@{kind}(A::old::{key})"
        assert not validate_living_spec(tmp_path, spec)["ok"]


def test_numeric_prose_and_cutoff_contract(tmp_path):
    figure = _make_rich_bundle(tmp_path)
    spec = {"grammar": "gloss-living/v1", "surface": {"legend": "@entity(SPP1) 的纵轴值为 999。"}}
    result = validate_living_spec(figure, spec)
    assert result["gate_status"] == "WARN" and result["numeric_prose"]["status"] == "NOT_RUN"
    spec["surface"]["legend"] = "@entity(SPP1)"
    for op in ("eq", "gte", "gt", "lte", "lt", "abs_gte", "abs_lte", "between", "in", "bad"):
        spec["selections"] = {"gate": {"trigger": "cutoff_gate", "bind": {"table": "raw", "field": "log2fc", "op": op}}}
        result = validate_living_spec(figure, spec)
        assert result["ok"] == (op not in {"in", "between", "bad"})



def test_question_preview_read_only_and_scoped(tmp_path, capsys):
    from gloss_mcp.server import call_mcp_tool
    from gloss_tools.answers import answer_context, preview_answer
    from gloss_tools.cli import main
    from gloss_tools.living_unit import export_living_unit

    figure = _make_rich_bundle(tmp_path)
    before = list(tmp_path.rglob("*"))
    focus = {"figure": figure.stem, "entities": ["SPP1"], "table": "raw"}
    question = "How large was the change?"
    ctx = answer_context(tmp_path, question, focus)
    assert ctx["rows"]["r1"]["row"] == "5"
    assert ctx["available_blocks"] == ["rows", "value"]
    plan = dict(ctx["plan"], blocks=[{"type": "value", "ref": "r1", "field": "log2fc"}])
    answer = preview_answer(tmp_path, plan)
    assert answer["mode"] == "text"
    assert answer["blocks"][0]["audit"]["matched_row_ids"] == [5]
    assert answer["blocks"][0]["value"] == 2.85
    for invalid in [{"type": "value", "ref": "r1", "field": "log2fc", "value": 999},
                    {"type": "boundary", "ref": "r1"}, {"type": "rows", "refs": ["r99"]},
                    {"type": "html", "code": "unused"}, {"type": "value", "ref": "r1", "field": "gene"}]:
        assert not preview_answer(tmp_path, dict(plan, blocks=[invalid]))["ok"]
    assert not preview_answer(tmp_path, dict(plan, focus={**focus, "entities": ["ACTB"]}))["ok"]
    assert main(["artifact", "context", str(tmp_path), "--question", question, "--focus", json.dumps(focus)]) == 0
    assert json.loads(capsys.readouterr().out) == ctx
    assert main(["artifact", "preview", str(tmp_path), "--plan", json.dumps(plan)]) == 0
    assert json.loads(capsys.readouterr().out) == answer
    args = {"action": "preview", "target_path": str(tmp_path), "plan": plan}
    assert call_mcp_tool("gloss_artifact", args)["structuredContent"] == answer
    assert before == list(tmp_path.rglob("*"))

    for mode in ("review", "public"):
        out = tmp_path / (mode + ".html")
        export = export_living_unit(figure, out, share_mode=mode, allow_public=True, answer_plans=[plan])
        assert export["error_code"] == "ANSWER_SCOPE" and not out.exists()
    result = export_living_unit(figure, tmp_path / "private.html", share_mode="archive",
                                include_project_crystals=False, answer_plans=[plan])
    assert result["ok"] and result["embedded_answers"] == [plan["snapshot"]]


def test_ingestion_and_hypothesis_scope(tmp_path):
    from gloss_tools.answers import answer_context, preview_answer
    from gloss_tools import load_bundle

    a = _make_rich_bundle(tmp_path, "one")
    b = _make_rich_bundle(tmp_path, "two")
    cap = load_bundle(b).capture_id
    current = {"check_id": "C1", "bound_capture_id": cap, "target_scope": "two.gloss:raw",
               "query_summary": "Compare 'log2fc' in focus ['SPP1'] (n=1) vs reference peers (n=4), expecting higher",
               "verdict": "supports"}
    stale = {**current, "check_id": "C2", "compared_feature": "padj", "bound_capture_id": "old", "verdict": "refutes"}
    missing = {"check_id": "C3", "target_scope": "two.gloss:raw", "verdict": "unmeasured"}
    upsert_hypothesis(a, "log2fc and padj", hypothesis_id="h", reverification_checks=[current, stale, missing])
    focus = {"figure": "one", "hypothesis_id": "h", "entities": ["padj", "log2fc"]}
    ctx = answer_context(tmp_path, "Which feature?", focus)
    assert [e["checked_by"] for e in ctx["hypothesis"]["entities"]] == [[], ["C1"]]
    plan = dict(ctx["plan"], blocks=[{"type": "comparison"}])
    reply = preview_answer(tmp_path, plan)
    assert reply["gate_status"] == "WARN"
    assert [c["status"] for c in reply["blocks"][0]["hypothesis"]["checks"]] == ["current", "stale", "unbound"]
    add_evidence(a, "local_field", "Unrelated", "Other", "local://x", {"entity_ids": ["SPP1"]})
    assert preview_answer(tmp_path, plan) == reply
    add_evidence(a, "local_field", "Note", "Only mentioned", "local://y", {"entity_ids": ["padj"]})
    assert preview_answer(tmp_path, plan)["error_code"] == "STALE_SNAPSHOT"
    after = answer_context(tmp_path, "Which feature?", focus)
    assert after["hypothesis"] == ctx["hypothesis"] and len(after["sources"]) == 1
    assert not preview_answer(tmp_path, dict(after["plan"], blocks=[{"type": "sources"}]))["ok"]
    upsert_hypothesis(a, "log2fc and padj", hypothesis_id="h", reverification_checks=[
        current, stale, missing, {**stale, "check_id": "C4", "bound_capture_id": cap}])
    refreshed = answer_context(tmp_path, "Which feature?", focus)
    assert refreshed["hypothesis"]["entities"][0]["checked_by"] == ["C4"]


def test_choose_source_and_single_figure_isolation(tmp_path):
    from gloss_tools.answers import answer_context, preview_answer
    from gloss_tools.living_unit import export_living_unit

    a = _make_rich_bundle(tmp_path, "one")
    b = _make_rich_bundle(tmp_path, "two")
    for f in (a, b):
        add_evidence(f, "local_field", f.name, "x", "local://note", {"entity_ids": ["SPP1"]}, evidence_id="EV-001")
    result = answer_context(tmp_path, "Source?", {"evidence_id": "EV-001"})
    assert result["available_blocks"] == ["choose_source"]
    assert not preview_answer(tmp_path, dict(result["plan"], blocks=[{"type": "sources"}]))["ok"]
    answer = preview_answer(tmp_path, dict(result["plan"], blocks=[{"type": "choose_source"}]))
    sources = answer["blocks"][0]["sources"]
    assert len(sources) == 2
    one = answer_context(tmp_path, "Source?", {"evidence_id": sources[1]["ref"]})
    assert one["sources"] == [sources[1]]
    out = tmp_path / "one.html"
    result = export_living_unit(a, out, include_project_crystals=False, share_mode="archive",
                                answer_plans=[dict(one["plan"], blocks=[{"type": "sources"}])])
    assert not result["ok"] and not out.exists()



def test_omission_requires_row_layer_and_explicit_scale_limits():
    from types import SimpleNamespace
    from gloss_tools.answers import _omissions

    layer = {"layer_id": 5, "raw_table": "raw", "aes": {"y": "score"},
             "row_accounting": {"dropped_raw_row_ids": [342], "n_raw": 387, "n_built": 385, "n_dropped_oob": 2}}
    scale = {"aesthetic": "y", "scale_id": "S", "limits": [0, 12], "trans": "identity", "domain": [0, 12.6]}
    ir = {"layers": [layer], "scales": [scale], "data_funnel": {"n_upstream": 390, "n_plot_input": 387}}
    bundle = SimpleNamespace(asset_map={"ir": ir}, exists=lambda _: True,
                             read_json=lambda _: [{"semantic_role": "plot_title", "text": "n = 389 Genes"}])
    row = {"_row_id": "342", "score": "13.4"}
    drop, = _omissions(bundle, "raw", row)
    assert drop["n_upstream"] == 390 and drop["unreconciled_title_n"] == 389
    assert drop["bounds"] == [{"axis": "y", "field": "score", "value": 13.4, "limits": [0, 12], "scale": "S"}]
    assert not _omissions(bundle, "other", row)
    assert not _omissions(bundle, "raw", dict(row, _row_id="359"))
    scale["trans"] = "log10"
    assert not _omissions(bundle, "raw", row)[0]["bounds"]
    scale.pop("trans")
    scale.pop("limits")
    assert not _omissions(bundle, "raw", row)[0]["bounds"]


def test_normalized_references_do_not_leak_into_derived_text(tmp_path):
    from gloss_tools import put_artifact
    from gloss_tools.living_unit import build_crystal_envelope

    a = _make_rich_bundle(tmp_path, "one")
    add_evidence(a, "local_field", "Internal", "Internal", "local://note", {"entity_ids": ["SPP1"]}, evidence_id="EV-001")
    spec = {"grammar": "gloss-living/v1", "surface": {"legend": "Internal statement @evidence(EV-001)"}}
    assert put_artifact(a, artifact_id="test", kind="living_spec", content=spec)["ok"]
    archive = build_crystal_envelope(a, include_project_crystals=False)
    assert "@evidence(one::" in archive["living_grammar"]["spec"]["surface"]["legend"]
    for mode in ("review", "public"):
        derived = build_crystal_envelope(a, share_mode=mode, include_project_crystals=False)
        assert not derived["living_grammar"]["spec"]["surface"]["legend"]
