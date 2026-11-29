"""Four-Tier Epistemic Hygiene Sidecar (`.gloss.work/`) & Deterministic Data Reverification (Module 03)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
from typing import Any

from .bundle import GlossBundle, load_bundle, parse_float, quantile_r7

VALID_DOMAINS = {"local_field", "public_world"}
VALID_VERDICTS = {"pending_check", "supports", "refutes", "unmeasured"}
VALID_DISPOSITIONS = {"accepted", "ruled_out", "parked", "spawn_verification"}
VALID_AI_UI_VIEW_TYPES = {
    "dossier_deck",
    "facet_stream",
    "parallel_metrics",
    "cluster_explorer",
    "matrix_lens",
    "reactive_html",
}
VALID_AI_UI_CONTROL_TYPES = {
    "entity_filter_chips",
    "metric_threshold_slider",
    "cluster_cut_slider",
    "quick_spotlight_buttons",
    "style_preset_chips",
}


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json_or(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return dict(default)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def init_workspace(bundle_or_path: GlossBundle | str | Path, work_dir: str | Path | None = None) -> dict[str, Any]:
    """Initialize or verify a `<fig>.gloss.work/` epistemic workspace bound to source crystal hashes."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    wdir.mkdir(parents=True, exist_ok=True)

    m_sha = b.manifest_sha256()
    ws_path = wdir / "workspace.json"
    if ws_path.is_file():
        ws_meta = json.loads(ws_path.read_text(encoding="utf-8"))
        if ws_meta.get("source_capture_id") and ws_meta.get("source_capture_id") != b.capture_id:
            ws_meta["lineage_warning"] = (
                f"Workspace originally initialized for {ws_meta.get('source_capture_id')}, "
                f"now opened against {b.capture_id}."
            )
    else:
        ws_meta = {
            "format": "gloss-workspace",
            "schema_version": b.schema_version,
            "source_bundle": str(b.path),
            "source_capture_id": b.capture_id,
            "source_manifest_sha256": m_sha,
            "created_at": _now_utc(),
        }
        _write_json(ws_path, ws_meta)

    defaults = {
        "focus.json": {"format": "gloss-focus-ledger", "capture_id": b.capture_id, "active_focus_id": None, "probes": []},
        "evidence.json": {"format": "gloss-evidence-ledger", "capture_id": b.capture_id, "items": []},
        "hypotheses.json": {"format": "gloss-hypotheses-ledger", "capture_id": b.capture_id, "items": []},
        "decisions.json": {"format": "gloss-decisions-ledger", "capture_id": b.capture_id, "items": []},
        "accretions.json": {
            "format": "gloss-crystal-accretions",
            "capture_id": b.capture_id,
            "facets": [],
            "entity_dossiers": {},
            "timeline": [],
        },
        "workbench_live.json": {
            "format": "gloss-workbench-live",
            "capture_id": b.capture_id,
            "seq": 0,
            "last_command": None,
            "agent_feed": [],
        },
        "agent_inbox.json": {
            "format": "gloss-agent-inbox",
            "capture_id": b.capture_id,
            "requests": [],
        },
        "ai_ui.json": {
            "format": "gloss-ai-ui-spec",
            "capture_id": b.capture_id,
            "layout": {"bottom_dock_open": True, "active_bottom_view": None},
            "controls": [],
            "views": [],
            "updated_at": None,
        },
    }
    for fname, tmpl in defaults.items():
        fp = wdir / fname
        if not fp.is_file():
            _write_json(fp, tmpl)

    return {"ok": True, "gate_status": "PASS", "work_dir": str(wdir), **ws_meta}


def read_workspace(bundle_or_path: GlossBundle | str | Path, work_dir: str | Path | None = None) -> dict[str, Any]:
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    if not wdir.is_dir():
        return {
            "ok": True,
            "gate_status": "PASS",
            "initialized": False,
            "work_dir": str(wdir),
            "focus": [],
            "evidence": [],
            "hypotheses": [],
            "decisions": [],
        }

    ws_meta = _read_json_or(wdir / "workspace.json", {})
    focus_doc = _read_json_or(wdir / "focus.json", {"probes": []})
    ev_doc = _read_json_or(wdir / "evidence.json", {"items": []})
    hyp_doc = _read_json_or(wdir / "hypotheses.json", {"items": []})
    dec_doc = _read_json_or(wdir / "decisions.json", {"items": []})
    acc_doc = _read_json_or(wdir / "accretions.json", {"facets": [], "entity_dossiers": {}, "timeline": []})
    live_doc = _read_json_or(wdir / "workbench_live.json", {"seq": 0, "last_command": None, "agent_feed": []})
    inbox_doc = _read_json_or(wdir / "agent_inbox.json", {"requests": []})
    ai_ui_doc = _read_json_or(
        wdir / "ai_ui.json",
        {"layout": {"bottom_dock_open": True, "active_bottom_view": None}, "controls": [], "views": []},
    )

    hyps = hyp_doc.get("items") or []
    by_verdict = dict(Counter(h.get("reverification_status", "pending_check") for h in hyps))

    return {
        "ok": True,
        "gate_status": "PASS",
        "initialized": True,
        "work_dir": str(wdir),
        "workspace": ws_meta,
        "active_focus_id": focus_doc.get("active_focus_id"),
        "focus": focus_doc.get("probes") or [],
        "evidence": ev_doc.get("items") or [],
        "hypotheses": hyps,
        "hypotheses_by_status": by_verdict,
        "decisions": dec_doc.get("items") or [],
        "accretions": {
            "facets": acc_doc.get("facets") or [],
            "entity_dossiers": acc_doc.get("entity_dossiers") or {},
            "timeline": acc_doc.get("timeline") or [],
        },
        "ai_ui": {
            "layout": ai_ui_doc.get("layout") or {"bottom_dock_open": True, "active_bottom_view": None},
            "controls": ai_ui_doc.get("controls") or [],
            "views": ai_ui_doc.get("views") or [],
            "updated_at": ai_ui_doc.get("updated_at"),
        },
        "workbench_live": live_doc,
        "agent_inbox": inbox_doc.get("requests") or [],
    }


def add_evidence(
    bundle_or_path: GlossBundle | str | Path,
    domain: str,
    title: str,
    claim_summary: str,
    source_uri: str,
    anchors: dict[str, Any],
    category: str = "note",
    added_by: str = "agent",
    evidence_id: str | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Record provenance-tagged external evidence (`local_field` or `public_world`) anchored to entities/marks."""
    if domain not in VALID_DOMAINS:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_EVIDENCE_DOMAIN",
            "summary": f"domain must be one of {sorted(VALID_DOMAINS)}, got {domain!r}.",
            "retry_guidance": "Use 'local_field' for lab notes/clinical metadata/git or 'public_world' for literature/databases.",
        }
    if not str(source_uri).strip():
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_MISSING_SOURCE_URI",
            "summary": "External evidence requires a non-empty source_uri (file path, git commit, DOI, PMID, or URL).",
            "retry_guidance": "Provide exact provenance URI in source_uri.",
        }
    has_anchor = bool(
        anchors
        and any(anchors.get(k) for k in ("focus_id", "entity_ids", "element_ids", "panel_id", "tree_node_id"))
    )
    if not has_anchor:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_UNANCHORED_EVIDENCE",
            "summary": "External evidence cannot float unanchored; anchors must bind focus_id, entity_ids, element_ids, or panel_id.",
            "retry_guidance": "Include anchors={'focus_id': '...', 'entity_ids': [...]} linking this evidence to the crystal.",
        }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])

    ev_path = wdir / "evidence.json"
    doc = _read_json_or(ev_path, {"format": "gloss-evidence-ledger", "capture_id": b.capture_id, "items": []})
    items: list[dict[str, Any]] = list(doc.get("items") or [])

    ev_id = evidence_id or f"EV-{len(items) + 1:03d}"
    entry = {
        "evidence_id": ev_id,
        "domain": domain,
        "category": category,
        "title": title,
        "claim_summary": claim_summary,
        "source_uri": str(source_uri).strip(),
        "retrieved_at": _now_utc(),
        "added_by": added_by,
        "anchors": anchors,
    }
    items = [it for it in items if it.get("evidence_id") != ev_id] + [entry]
    doc["items"] = items
    _write_json(ev_path, doc)

    return {"ok": True, "gate_status": "PASS", "evidence": entry, "work_dir": str(wdir)}


def _execute_deterministic_check(primary_bundle: GlossBundle, check_spec: dict[str, Any]) -> dict[str, Any]:
    """Run a deterministic data reverification query against current or cross-figure `.gloss` tables."""
    target_path = check_spec.get("target_bundle")
    tb = load_bundle(target_path) if target_path else primary_bundle

    method = str(check_spec.get("method") or "compare_groups")
    focus_ents = [str(x).strip() for x in (check_spec.get("focus_entities") or []) if str(x).strip()]
    ent_col = check_spec.get("entity_column")
    tid = str(check_spec.get("table_id") or "")

    # Auto-pick primary raw/matrix table if omitted
    if not tid:
        t_list = tb.asset_map.get("tables") or []
        tid = str(t_list[0]["table_id"]) if t_list else "raw"

    loaded = tb.load_table(tid)
    if not loaded:
        return {
            "check_id": check_spec.get("check_id", "CHK-1"),
            "target_scope": str(tb.path.name),
            "method": method,
            "verdict": "unmeasured",
            "observed_result": f"Target table '{tid}' not available in bundle '{tb.path.name}'.",
            "verified_at": _now_utc(),
        }

    cols, rows = loaded

    # Case A: Confounder / batch co-segregation check (`batch_confounder_check`)
    if method == "batch_confounder_check":
        conf_col = str(check_spec.get("confounder_column") or "")
        suspected_val = str(check_spec.get("suspected_value") or "")
        resp_col = str(check_spec.get("outcome_column") or "")
        if conf_col not in cols:
            return {
                "check_id": check_spec.get("check_id", "CHK-1"),
                "target_scope": f"{tb.path.name}:{tid}",
                "method": method,
                "verdict": "unmeasured",
                "observed_result": f"Confounder column '{conf_col}' is unmeasured in {tb.path.name}:{tid}.",
                "verified_at": _now_utc(),
            }
        # Resolve entity column if omitted
        if not ent_col:
            for e in tb.asset_map.get("entities") or []:
                for bind in e.get("bindings") or []:
                    if bind.get("table_id") == tid and bind.get("column") in cols:
                        ent_col = bind["column"]
                        break
                if ent_col:
                    break
        focus_rows = [r for r in rows if ent_col and (r.get(ent_col) or "").strip() in set(focus_ents)]
        if not focus_rows:
            return {
                "check_id": check_spec.get("check_id", "CHK-1"),
                "target_scope": f"{tb.path.name}:{tid}",
                "method": method,
                "verdict": "unmeasured",
                "observed_result": "Focus entities not present in target table.",
                "verified_at": _now_utc(),
            }
        batches_in_focus = Counter((r.get(conf_col) or "").strip() for r in focus_rows)
        susp_count = batches_in_focus.get(suspected_val, 0) if suspected_val else batches_in_focus.most_common(1)[0][1]
        frac = susp_count / len(focus_rows)

        peer_note = ""
        if suspected_val and resp_col in cols:
            non_focus_in_batch = [
                parse_float(r.get(resp_col))
                for r in rows
                if (r.get(conf_col) or "").strip() == suspected_val
                and (not ent_col or (r.get(ent_col) or "").strip() not in set(focus_ents))
            ]
            nf_vals = [v for v in non_focus_in_batch if v is not None]
            if nf_vals:
                peer_note = f"; {len(nf_vals)} non-outlier peers in {conf_col}={suspected_val} have median {resp_col}={round(quantile_r7(sorted(nf_vals), 0.5), 3)}"

        verdict = "supports" if frac >= 0.75 else "refutes"
        return {
            "check_id": check_spec.get("check_id", "CHK-1"),
            "target_scope": f"{tb.path.name}:{tid}",
            "method": method,
            "query_summary": f"Test whether {focus_ents} co-segregate with {conf_col}={suspected_val or '<single_batch>'}",
            "observed_result": f"Focus distribution across {conf_col}: {dict(batches_in_focus)} (match fraction={frac:.2f}{peer_note})",
            "verdict": verdict,
            "verified_at": _now_utc(),
        }

    # Case B: Heatmap matrix feature row comparison (`feature_row` across `focus_entities` columns vs rest)
    feature_row = check_spec.get("feature_row")
    if feature_row and "row_label" in cols:
        hit_r = next((r for r in rows if (r.get("row_label") or "").strip() == str(feature_row)), None)
        if hit_r is None:
            return {
                "check_id": check_spec.get("check_id", "CHK-1"),
                "target_scope": f"{tb.path.name}:{tid}",
                "method": "matrix_feature_compare",
                "verdict": "unmeasured",
                "observed_result": f"Feature '{feature_row}' not measured in matrix '{tid}'.",
                "verified_at": _now_utc(),
            }
        sample_cols = [c for c in cols if c not in ("_row_id", "row_label")]
        ref_ents = set(str(x) for x in (check_spec.get("reference_entities") or []))
        f_vals = [parse_float(hit_r.get(c)) for c in sample_cols if c in set(focus_ents)]
        r_vals = [
            parse_float(hit_r.get(c))
            for c in sample_cols
            if (c in ref_ents if ref_ents else c not in set(focus_ents))
        ]
        fv = [v for v in f_vals if v is not None]
        rv = [v for v in r_vals if v is not None]
    else:
        # Standard tabular `metric_column` comparison
        mcol = str(check_spec.get("metric_column") or "")
        if mcol not in cols:
            return {
                "check_id": check_spec.get("check_id", "CHK-1"),
                "target_scope": f"{tb.path.name}:{tid}",
                "method": method,
                "verdict": "unmeasured",
                "observed_result": f"Metric '{mcol}' is not measured in {tb.path.name}:{tid}.",
                "verified_at": _now_utc(),
            }
        if not ent_col:
            for e in tb.asset_map.get("entities") or []:
                for bind in e.get("bindings") or []:
                    if bind.get("table_id") == tid and bind.get("column") in cols:
                        ent_col = bind["column"]
                        break
                if ent_col:
                    break
        where_ref = check_spec.get("reference_where") or {}
        f_set = set(focus_ents)
        fv = [
            v
            for r in rows
            if ent_col and (r.get(ent_col) or "").strip() in f_set
            for v in [parse_float(r.get(mcol))]
            if v is not None
        ]
        rv = [
            v
            for r in rows
            if (not ent_col or (r.get(ent_col) or "").strip() not in f_set)
            and all(str(r.get(k, "")) == str(val) for k, val in where_ref.items())
            for v in [parse_float(r.get(mcol))]
            if v is not None
        ]
        feature_row = mcol

    if not fv or not rv:
        return {
            "check_id": check_spec.get("check_id", "CHK-1"),
            "target_scope": f"{tb.path.name}:{tid}",
            "method": method,
            "verdict": "unmeasured",
            "observed_result": "Insufficient non-missing observations in focus or reference group.",
            "verified_at": _now_utc(),
        }

    f_med = quantile_r7(sorted(fv), 0.5)
    r_med = quantile_r7(sorted(rv), 0.5)
    f_mean = statistics.fmean(fv)
    r_mean = statistics.fmean(rv)
    r_sd = statistics.stdev(rv) if len(rv) >= 2 else 0.0
    z_diff = (f_mean - r_mean) / r_sd if r_sd > 0 else 0.0
    diff_med = f_med - r_med
    fc = (f_med / r_med) if abs(r_med) > 1e-6 else None

    expect_dir = str(check_spec.get("expect_direction") or "higher").lower()
    min_z = float(check_spec.get("min_abs_z", 1.2))

    if expect_dir in ("higher", "up", "positive"):
        passed = (diff_med > 0) and (z_diff >= min_z or (fc is not None and fc >= float(check_spec.get("min_fold_change", 1.5))))
    elif expect_dir in ("lower", "down", "negative"):
        passed = (diff_med < 0) and (-z_diff >= min_z or (fc is not None and fc <= float(check_spec.get("max_fold_change", 0.67))))
    else:
        passed = abs(z_diff) >= min_z

    verdict = "supports" if passed else "refutes"
    fc_str = f", fold_change={fc:.2f}x" if fc is not None else ""
    return {
        "check_id": check_spec.get("check_id", "CHK-1"),
        "target_scope": f"{tb.path.name}:{tid}",
        "method": method,
        "query_summary": f"Compare '{feature_row}' in focus {focus_ents} (n={len(fv)}) vs reference peers (n={len(rv)}), expecting {expect_dir}",
        "observed_result": f"Focus median={f_med:.3f} (mean={f_mean:.3f}) vs reference median={r_med:.3f} (mean={r_mean:.3f}, z_diff={z_diff:.2f}{fc_str})",
        "verdict": verdict,
        "verified_at": _now_utc(),
    }


def upsert_hypothesis(
    bundle_or_path: GlossBundle | str | Path,
    statement: str,
    focus_id: str | None = None,
    supporting_evidence_ids: list[str] | None = None,
    reverification_checks: list[dict[str, Any]] | None = None,
    check_spec: dict[str, Any] | None = None,
    hypothesis_id: str | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Create or update a candidate hypothesis, optionally executing a deterministic data reverification check."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])

    hyp_path = wdir / "hypotheses.json"
    doc = _read_json_or(hyp_path, {"format": "gloss-hypotheses-ledger", "capture_id": b.capture_id, "items": []})
    items: list[dict[str, Any]] = list(doc.get("items") or [])

    hid = hypothesis_id or f"HYP-{len(items) + 1:03d}"
    existing = next((it for it in items if it.get("hypothesis_id") == hid), None)

    checks: list[dict[str, Any]] = list(
        reverification_checks if reverification_checks is not None else (existing.get("reverification_checks") or [] if existing else [])
    )
    if check_spec is not None:
        chk_res = _execute_deterministic_check(b, check_spec)
        checks.append(chk_res)

    if not checks:
        status = "pending_check"
    else:
        verdicts = [c.get("verdict") for c in checks]
        if "refutes" in verdicts:
            status = "refutes"
        elif all(v == "supports" for v in verdicts):
            status = "supports"
        elif "supports" in verdicts:
            status = "supports"
        else:
            status = "unmeasured"

    entry = {
        "hypothesis_id": hid,
        "focus_id": focus_id or (existing.get("focus_id") if existing else None),
        "statement": statement,
        "supporting_evidence_ids": list(supporting_evidence_ids or (existing.get("supporting_evidence_ids") if existing else []) or []),
        "reverification_status": status,
        "reverification_checks": checks,
        "updated_at": _now_utc(),
    }
    items = [it for it in items if it.get("hypothesis_id") != hid] + [entry]
    doc["items"] = items
    _write_json(hyp_path, doc)

    gate_status = "WARN" if status in ("pending_check", "unmeasured") else "PASS"
    return {"ok": True, "gate_status": gate_status, "hypothesis": entry, "work_dir": str(wdir)}


def reverify_hypothesis(
    bundle_or_path: GlossBundle | str | Path,
    hypothesis_id: str,
    check_spec: dict[str, Any],
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])
    hyp_path = wdir / "hypotheses.json"
    doc = _read_json_or(hyp_path, {"items": []})
    existing = next((it for it in (doc.get("items") or []) if it.get("hypothesis_id") == hypothesis_id), None)
    if existing is None:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "UNKNOWN_HYPOTHESIS_ID",
            "summary": f"Hypothesis '{hypothesis_id}' not found in {hyp_path}.",
            "retry_guidance": "Read workspace ledger first to inspect valid hypothesis_ids.",
        }
    return upsert_hypothesis(
        b,
        statement=existing["statement"],
        focus_id=existing.get("focus_id"),
        supporting_evidence_ids=existing.get("supporting_evidence_ids"),
        reverification_checks=existing.get("reverification_checks"),
        check_spec=check_spec,
        hypothesis_id=hypothesis_id,
        work_dir=wdir,
    )


def record_decision(
    bundle_or_path: GlossBundle | str | Path,
    target_id: str,
    disposition: str,
    rationale: str,
    reviewer: str = "human_expert",
    decision_type: str = "hypothesis_ruling",
    spawned_capture_ids: list[str] | None = None,
    decision_id: str | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Record a substantive human commitment (`accepted`, `ruled_out`, `parked`, `spawn_verification`)."""
    if disposition not in VALID_DISPOSITIONS:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_DISPOSITION",
            "summary": f"disposition must be one of {sorted(VALID_DISPOSITIONS)}, got {disposition!r}.",
            "retry_guidance": f"Choose one of {sorted(VALID_DISPOSITIONS)}.",
        }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])

    # Epistemic gate: block accepting an unverified `pending_check` hypothesis!
    if decision_type == "hypothesis_ruling" and disposition == "accepted":
        hyp_doc = _read_json_or(wdir / "hypotheses.json", {"items": []})
        target_hyp = next((h for h in (hyp_doc.get("items") or []) if h.get("hypothesis_id") == target_id), None)
        if target_hyp and target_hyp.get("reverification_status") == "pending_check":
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "ERR_UNVERIFIED_HYPOTHESIS",
                "summary": f"Cannot mark hypothesis '{target_id}' as 'accepted' while reverification_status is 'pending_check'.",
                "retry_guidance": "Run reverify_hypothesis against bundle/project data first, or set disposition='parked'.",
            }

    dec_path = wdir / "decisions.json"
    doc = _read_json_or(dec_path, {"format": "gloss-decisions-ledger", "capture_id": b.capture_id, "items": []})
    items: list[dict[str, Any]] = list(doc.get("items") or [])

    did = decision_id or f"DEC-{len(items) + 1:03d}"
    entry = {
        "decision_id": did,
        "decision_type": decision_type,
        "target_id": target_id,
        "disposition": disposition,
        "rationale": rationale,
        "reviewer": reviewer,
        "spawned_capture_ids": list(spawned_capture_ids or []),
        "decided_at": _now_utc(),
    }
    items = [it for it in items if it.get("decision_id") != did] + [entry]
    doc["items"] = items
    _write_json(dec_path, doc)

    return {"ok": True, "gate_status": "PASS", "decision": entry, "work_dir": str(wdir)}


def accrete_context(
    bundle_or_path: GlossBundle | str | Path,
    kind: str,
    title: str,
    summary: str,
    source_uri: str,
    stage: int = 2,
    epistemic_tag: str = "context",
    entity_id: str | None = None,
    attributes: dict[str, Any] | None = None,
    anchors: dict[str, Any] | None = None,
    dock_side: str = "auto",
    added_by: str = "agent",
    facet_id: str | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Accrete a spatial `canvas_facet` or `entity_dossier` layer onto the `.gloss` crystal seed."""
    if kind not in ("canvas_facet", "entity_dossier"):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_ACCRETION_KIND",
            "summary": f"kind must be 'canvas_facet' or 'entity_dossier', got {kind!r}.",
            "retry_guidance": "Use 'canvas_facet' for visual crystal callout cards on the figure or 'entity_dossier' for per-entity background profiles.",
        }
    if not str(source_uri).strip():
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_MISSING_SOURCE_URI",
            "summary": "Accreted context requires a non-empty provenance source_uri.",
            "retry_guidance": "Supply exact script, table, memo, or literature URI in source_uri.",
        }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])

    acc_path = wdir / "accretions.json"
    doc = _read_json_or(
        acc_path,
        {"format": "gloss-crystal-accretions", "capture_id": b.capture_id, "facets": [], "entity_dossiers": {}, "timeline": []},
    )
    facets: list[dict[str, Any]] = list(doc.get("facets") or [])
    dossiers: dict[str, list[dict[str, Any]]] = dict(doc.get("entity_dossiers") or {})
    timeline: list[dict[str, Any]] = list(doc.get("timeline") or [])
    ts = _now_utc()

    if kind == "entity_dossier":
        if not entity_id:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "MISSING_ENTITY_ID",
                "summary": "entity_dossier requires entity_id (e.g. 'S47').",
            }
        rec = {
            "dossier_id": facet_id or f"DOS-{entity_id}-{len(dossiers.get(entity_id, [])) + 1}",
            "entity_id": entity_id,
            "stage": int(stage),
            "epistemic_tag": epistemic_tag,
            "title": title,
            "summary": summary,
            "attributes": attributes or {},
            "source_uri": str(source_uri).strip(),
            "added_by": added_by,
            "created_at": ts,
        }
        cur_list = [x for x in (dossiers.get(entity_id) or []) if x.get("title") != title] + [rec]
        dossiers[entity_id] = cur_list
        doc["entity_dossiers"] = dossiers
        result_item = rec
    else:
        fid = facet_id or f"FAC-{len(facets) + 1:03d}"
        rec = {
            "facet_id": fid,
            "stage": int(stage),
            "epistemic_tag": epistemic_tag,  # "funnel" | "context" | "refutes" | "supports" | "view"
            "title": title,
            "summary": summary,
            "source_uri": str(source_uri).strip(),
            "anchors": anchors or {},
            "dock_side": dock_side,
            "added_by": added_by,
            "created_at": ts,
        }
        facets = [x for x in facets if x.get("facet_id") != fid] + [rec]
        doc["facets"] = facets
        result_item = rec

    timeline.append(
        {
            "seq": len(timeline) + 1,
            "stage": int(stage),
            "kind": kind,
            "title": title,
            "epistemic_tag": epistemic_tag,
            "added_by": added_by,
            "source_uri": str(source_uri).strip(),
            "at": ts,
        }
    )
    doc["timeline"] = timeline[-80:]
    _write_json(acc_path, doc)

    return {"ok": True, "gate_status": "PASS", "accretion": result_item, "work_dir": str(wdir)}


def drive_workbench(
    bundle_or_path: GlossBundle | str | Path,
    command: dict[str, Any],
    agent_name: str = "gloss-agent",
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Push a live visual navigation/spotlight/stage command from an Agent to any open Gloss Workbench."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])

    live_path = wdir / "workbench_live.json"
    doc = _read_json_or(live_path, {"format": "gloss-workbench-live", "capture_id": b.capture_id, "seq": 0, "agent_feed": []})
    seq = int(doc.get("seq") or 0) + 1
    ts = _now_utc()

    cmd_record = {
        "seq": seq,
        "agent": agent_name,
        "at": ts,
        **command,
    }
    feed = list(doc.get("agent_feed") or [])
    feed.append(
        {
            "seq": seq,
            "agent": agent_name,
            "tool": command.get("tool_hint") or "gloss_drive_workbench",
            "message": command.get("message") or f"Updated workbench ({command.get('action', 'sync')})",
            "at": ts,
        }
    )
    doc["seq"] = seq
    doc["last_command"] = cmd_record
    doc["agent_feed"] = feed[-50:]
    _write_json(live_path, doc)

    return {"ok": True, "gate_status": "PASS", "seq": seq, "command": cmd_record, "work_dir": str(wdir)}


def submit_agent_inbox(
    bundle_or_path: GlossBundle | str | Path,
    prompt: str,
    entities: list[str] | None = None,
    box_pt: list[float] | None = None,
    figure_id: str | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Queue a human visual selection + investigation/styling request on the Workbench for an Agent to pick up."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])

    inbox_path = wdir / "agent_inbox.json"
    doc = _read_json_or(inbox_path, {"format": "gloss-agent-inbox", "capture_id": b.capture_id, "requests": []})
    reqs = list(doc.get("requests") or [])
    rid = f"REQ-{len(reqs) + 1:03d}"
    entry = {
        "request_id": rid,
        "status": "pending",
        "figure_id": figure_id or b.stem_path().stem,
        "capture_id": b.capture_id,
        "prompt": prompt,
        "entities": list(entities or []),
        "box_pt": box_pt,
        "created_at": _now_utc(),
    }
    reqs.append(entry)
    doc["requests"] = reqs
    _write_json(inbox_path, doc)
    return {"ok": True, "gate_status": "PASS", "request": entry, "work_dir": str(wdir)}


def read_agent_inbox(
    bundle_or_path: GlossBundle | str | Path,
    only_pending: bool = True,
    resolve_request_id: str | None = None,
    resolution_note: str | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Read (and optionally mark resolved) human visual requests queued from the Workbench UI."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    inbox_path = wdir / "agent_inbox.json"
    if not inbox_path.is_file():
        return {"ok": True, "gate_status": "PASS", "requests": []}

    doc = _read_json_or(inbox_path, {"requests": []})
    reqs = list(doc.get("requests") or [])
    if resolve_request_id:
        for r in reqs:
            if r.get("request_id") == resolve_request_id:
                r["status"] = "resolved"
                r["resolution_note"] = resolution_note or "Resolved by Agent"
                r["resolved_at"] = _now_utc()
        doc["requests"] = reqs
        _write_json(inbox_path, doc)

    filtered = [r for r in reqs if not only_pending or r.get("status") == "pending"]
    return {"ok": True, "gate_status": "PASS", "requests": filtered, "total_count": len(reqs)}


def mount_ai_ui(
    bundle_or_path: GlossBundle | str | Path,
    views: list[dict[str, Any]] | None = None,
    controls: list[dict[str, Any]] | None = None,
    layout: dict[str, Any] | None = None,
    replace: bool = False,
    added_by: str = "agent:ai-ui",
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Mount generative AI-UI reactive companion view components & figure-tailored controls into `.gloss.work/ai_ui.json`."""
    for idx, v in enumerate(views or []):
        vtype = str(v.get("type") or "").strip()
        if vtype not in VALID_AI_UI_VIEW_TYPES:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "INVALID_AI_UI_VIEW_TYPE",
                "summary": f"views[{idx}].type={vtype!r} is not in {sorted(VALID_AI_UI_VIEW_TYPES)}.",
                "retry_guidance": (
                    "Use 'dossier_deck', 'facet_stream', 'parallel_metrics', 'cluster_explorer', "
                    "'matrix_lens', or 'reactive_html' (with html/css/js using window.glossUI)."
                ),
            }
        if not str(v.get("title") or "").strip():
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "MISSING_AI_UI_VIEW_TITLE",
                "summary": f"views[{idx}] requires a non-empty 'title'.",
                "retry_guidance": "Provide a concise view title such as '门店多维瓶颈雷达' or '热图聚类切片器'.",
            }
        if vtype == "reactive_html" and not (v.get("html") or v.get("js")):
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "EMPTY_REACTIVE_HTML_WIDGET",
                "summary": f"views[{idx}] of type 'reactive_html' must provide 'html' and/or 'js'.",
                "retry_guidance": "Include compact HTML/SVG/Canvas markup in 'html' and reactive logic in 'js' via window.glossUI.",
            }

    for idx, ctrl in enumerate(controls or []):
        ctype = str(ctrl.get("type") or "").strip()
        if ctype not in VALID_AI_UI_CONTROL_TYPES:
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "INVALID_AI_UI_CONTROL_TYPE",
                "summary": f"controls[{idx}].type={ctype!r} is not in {sorted(VALID_AI_UI_CONTROL_TYPES)}.",
                "retry_guidance": f"Choose one of {sorted(VALID_AI_UI_CONTROL_TYPES)}.",
            }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])

    ui_path = wdir / "ai_ui.json"
    doc = _read_json_or(
        ui_path,
        {
            "format": "gloss-ai-ui-spec",
            "capture_id": b.capture_id,
            "layout": {"bottom_dock_open": True, "active_bottom_view": None},
            "controls": [],
            "views": [],
        },
    )
    ts = _now_utc()

    cur_views: list[dict[str, Any]] = [] if replace else list(doc.get("views") or [])
    cur_ctrls: list[dict[str, Any]] = [] if replace else list(doc.get("controls") or [])

    mounted_view_ids: list[str] = []
    for i, v in enumerate(views or []):
        vid = str(v.get("view_id") or f"AIUI-V{len(cur_views) + i + 1:02d}")
        entry = {
            **v,
            "view_id": vid,
            "slot": str(v.get("slot") or "bottom"),
            "added_by": str(v.get("added_by") or added_by),
            "updated_at": ts,
        }
        cur_views = [x for x in cur_views if x.get("view_id") != vid] + [entry]
        mounted_view_ids.append(vid)

    mounted_ctrl_ids: list[str] = []
    for i, ctrl in enumerate(controls or []):
        cid = str(ctrl.get("control_id") or f"AIUI-C{len(cur_ctrls) + i + 1:02d}")
        entry = {
            **ctrl,
            "control_id": cid,
            "added_by": str(ctrl.get("added_by") or added_by),
            "updated_at": ts,
        }
        cur_ctrls = [x for x in cur_ctrls if x.get("control_id") != cid] + [entry]
        mounted_ctrl_ids.append(cid)

    merged_layout = dict(doc.get("layout") or {"bottom_dock_open": True, "active_bottom_view": None})
    if layout:
        merged_layout.update(layout)
    if mounted_view_ids and not merged_layout.get("active_bottom_view"):
        bottom_ids = [v["view_id"] for v in cur_views if v.get("slot", "bottom") == "bottom"]
        if bottom_ids:
            merged_layout["active_bottom_view"] = bottom_ids[0]

    doc["layout"] = merged_layout
    doc["views"] = cur_views
    doc["controls"] = cur_ctrls
    doc["updated_at"] = ts
    _write_json(ui_path, doc)

    # Record live telemetry so open Workbench sessions auto-refresh AI-UI over SSE
    live_path = wdir / "workbench_live.json"
    live_doc = _read_json_or(live_path, {"format": "gloss-workbench-live", "capture_id": b.capture_id, "seq": 0, "agent_feed": []})
    seq = int(live_doc.get("seq") or 0) + 1
    feed = list(live_doc.get("agent_feed") or [])
    summary_parts = []
    if mounted_view_ids:
        summary_parts.append(f"{len(mounted_view_ids)} 个响应式伴生视图 ({', '.join(mounted_view_ids)})")
    if mounted_ctrl_ids:
        summary_parts.append(f"{len(mounted_ctrl_ids)} 组动态专属控件 ({', '.join(mounted_ctrl_ids)})")
    msg = "AI-UI 已自动生成并挂载：" + (" + ".join(summary_parts) if summary_parts else "布局已更新")
    feed.append(
        {
            "seq": seq,
            "agent": added_by,
            "tool": "gloss_mount_ui",
            "message": msg,
            "at": ts,
        }
    )
    live_doc["seq"] = seq
    live_doc["agent_feed"] = feed[-50:]
    _write_json(live_path, live_doc)

    return {
        "ok": True,
        "gate_status": "PASS",
        "mounted_views": mounted_view_ids,
        "mounted_controls": mounted_ctrl_ids,
        "total_views": len(cur_views),
        "total_controls": len(cur_ctrls),
        "layout": merged_layout,
        "work_dir": str(wdir),
    }
