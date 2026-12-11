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
from .plugins import get_plugin_registry

VALID_DOMAINS = {"local_field", "public_world", "in_silico_model"}
VALID_VERDICTS = {"pending_check", "supports", "refutes", "unmeasured"}
VALID_DISPOSITIONS = {"accepted", "ruled_out", "parked", "spawn_verification"}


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
        "comments.json": {
            "format": "gloss-spatial-comments",
            "version": "1.0.0",
            "capture_id": b.capture_id,
            "next_number": 1,
            "items": [],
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
            "comments": [],
            "canvas_edits": None,
            "artifacts": [],
        }

    ws_meta = _read_json_or(wdir / "workspace.json", {})
    focus_doc = _read_json_or(wdir / "focus.json", {"probes": []})
    ev_doc = _read_json_or(wdir / "evidence.json", {"items": []})
    hyp_doc = _read_json_or(wdir / "hypotheses.json", {"items": []})
    dec_doc = _read_json_or(wdir / "decisions.json", {"items": []})
    acc_doc = _read_json_or(wdir / "accretions.json", {"facets": [], "entity_dossiers": {}, "timeline": []})
    live_doc = _read_json_or(wdir / "workbench_live.json", {"seq": 0, "last_command": None, "agent_feed": []})
    inbox_doc = _read_json_or(wdir / "agent_inbox.json", {"requests": []})
    comments_doc = _read_json_or(wdir / "comments.json", {"items": []})
    canvas_edits_doc = _read_json_or(wdir / "canvas_edits.json", {}) if (wdir / "canvas_edits.json").is_file() else {}
    artifacts_doc = _read_json_or(wdir / "artifacts" / "manifest.json", {"items": []})
    legacy_ai_ui = _read_json_or(wdir / "ai_ui.json", {}) if (wdir / "ai_ui.json").is_file() else {}
    latest_fb = _read_json_or(wdir / "latest_feedback.json", {}) if (wdir / "latest_feedback.json").is_file() else None
    conv_doc = _read_json_or(wdir / "convergence.json", {}) if (wdir / "convergence.json").is_file() else None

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
        "workbench_live": live_doc,
        "agent_inbox": inbox_doc.get("requests") or [],
        "comments": comments_doc.get("items") or [],
        "canvas_edits": canvas_edits_doc.get("edit_doc") if isinstance(canvas_edits_doc, dict) else None,
        "artifacts": artifacts_doc.get("items") or [],
        "latest_feedback": latest_fb,
        "convergence": conv_doc,
        # Legacy read-only projection kept only if an untouched pre-vNext ai_ui.json exists on disk
        "ai_ui": {
            "layout": legacy_ai_ui.get("layout") or {},
            "controls": legacy_ai_ui.get("controls") or [],
            "views": legacy_ai_ui.get("views") or [],
            "updated_at": legacy_ai_ui.get("updated_at"),
        },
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
    metadata: dict[str, Any] | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Record provenance-tagged external evidence (`local_field`, `public_world`, or `in_silico_model`) anchored to entities/marks."""
    if domain not in VALID_DOMAINS:
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_EVIDENCE_DOMAIN",
            "summary": f"domain must be one of {sorted(VALID_DOMAINS)}, got {domain!r}.",
            "retry_guidance": (
                "Use 'local_field' for lab notes/clinical metadata/git, 'public_world' for literature/databases, "
                "or 'in_silico_model' for foundation-model simulations (e.g. CellGemma)."
            ),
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
    if metadata:
        entry["metadata"] = dict(metadata)
    items = [it for it in items if it.get("evidence_id") != ev_id] + [entry]
    doc["items"] = items
    _write_json(ev_path, doc)

    return {"ok": True, "gate_status": "PASS", "evidence": entry, "work_dir": str(wdir)}


def _execute_deterministic_check(primary_bundle: GlossBundle, check_spec: dict[str, Any]) -> dict[str, Any]:
    """Run a deterministic data reverification query against current or cross-figure `.gloss` tables."""
    target_path = check_spec.get("target_bundle")
    tb = load_bundle(target_path) if target_path else primary_bundle

    # Delegate first to registered backend domain plugins for specialized scientific verification operators
    plugin_check = get_plugin_registry().dispatch_hypothesis_check(tb, check_spec)
    if plugin_check is not None:
        return plugin_check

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


def _normalize_mount_slot(raw_slot: str | None) -> str:
    s = str(raw_slot or "dock").strip().lower()
    if s == "bottom":
        return "drawer"
    if s in ("right", "side"):
        return "dock"
    return s or "dock"


def _compose_widget_html(view_spec: dict[str, Any]) -> str:
    if isinstance(view_spec.get("content"), str) and view_spec["content"].strip():
        return view_spec["content"]
    parts: list[str] = []
    if view_spec.get("css"):
        parts.append(f"<style>\n{view_spec['css']}\n</style>")
    if view_spec.get("html"):
        parts.append(str(view_spec["html"]))
    if view_spec.get("js"):
        parts.append(f"<script>\n{view_spec['js']}\n</script>")
    return "\n".join(parts)


def mount_ai_ui(
    bundle_or_path: GlossBundle | str | Path,
    views: list[dict[str, Any]] | None = None,
    controls: list[dict[str, Any]] | None = None,
    layout: dict[str, Any] | None = None,
    replace: bool = False,
    added_by: str = "agent:ai-ui",
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Mount bespoke reactive widgets/controls by proxying directly into the unified `.gloss.work/artifacts/` store."""
    from .artifacts import delete_artifact, list_artifacts, put_artifact

    for idx, v in enumerate(views or []):
        if not isinstance(v, dict):
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "INVALID_WIDGET_SPEC",
                "summary": f"views[{idx}] must be a JSON object.",
                "retry_guidance": "Pass an object with at least 'title' and 'content' (or 'html'/'js').",
            }
        if not str(v.get("title") or "").strip():
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "MISSING_AI_UI_VIEW_TITLE",
                "summary": f"views[{idx}] requires a non-empty 'title'.",
                "retry_guidance": "Provide a concise widget title such as 'Cohort Stratified Lens' or 'Outlier Inspector'.",
            }
        vtype = str(v.get("type") or "reactive_html").strip()
        if vtype == "reactive_html" and not (v.get("content") or v.get("html") or v.get("js")):
            return {
                "ok": False,
                "gate_status": "FAIL",
                "error_code": "EMPTY_REACTIVE_HTML_WIDGET",
                "summary": f"views[{idx}] must provide 'content', 'html', and/or 'js'.",
                "retry_guidance": "Include self-contained HTML/SVG/JS using window.gloss (or window.glossUI).",
            }

    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    init_res = init_workspace(b, work_dir=work_dir)
    wdir = Path(init_res["work_dir"])
    ts = _now_utc()

    if replace:
        existing = list_artifacts(b, tag="mounted-ui", work_dir=wdir).get("artifacts") or []
        for art in existing:
            delete_artifact(b, str(art["artifact_id"]), work_dir=wdir)
        legacy_file = wdir / "ai_ui.json"
        if legacy_file.is_file():
            legacy_file.unlink()

    mounted_view_ids: list[str] = []
    for i, v in enumerate(views or []):
        vid = str(v.get("view_id") or v.get("artifact_id") or f"widget-{i + 1:02d}")
        vtype = str(v.get("type") or "reactive_html").strip()
        slot = _normalize_mount_slot(v.get("slot") or "dock")
        has_markup = bool(v.get("content") or v.get("html") or v.get("js"))
        tags = ["mounted-ui", "widget"]
        if vtype and vtype not in tags:
            tags.append(vtype)

        if has_markup:
            content_val: str | dict[str, Any] = _compose_widget_html(v)
            mime = "text/html"
        else:
            content_val = {**v, "view_id": vid, "slot": slot}
            mime = "application/json"

        put_res = put_artifact(
            b,
            artifact_id=vid,
            content=content_val,
            kind=str(v.get("kind") or "widget"),
            title=str(v.get("title") or vid),
            summary=str(v.get("summary") or v.get("subtitle") or f"Mounted interactive widget ({vtype})"),
            mime_type=mime,
            slot=slot,
            anchors=v.get("anchors"),
            tags=tags,
            metadata={"widget_type": vtype, "source": "mount_ai_ui"},
            author=str(v.get("added_by") or added_by),
            work_dir=wdir,
        )
        if not put_res.get("ok"):
            return put_res
        mounted_view_ids.append(vid)

    mounted_ctrl_ids: list[str] = []
    for i, ctrl in enumerate(controls or []):
        if not isinstance(ctrl, dict):
            continue
        cid = str(ctrl.get("control_id") or ctrl.get("artifact_id") or f"control-{i + 1:02d}")
        ctype = str(ctrl.get("type") or "custom_control").strip()
        put_res = put_artifact(
            b,
            artifact_id=cid,
            content={**ctrl, "control_id": cid},
            kind="control",
            title=str(ctrl.get("label") or ctrl.get("title") or cid),
            summary=f"Interactive control ({ctype})",
            mime_type="application/json",
            slot="dock",
            tags=["mounted-ui", "control", ctype],
            metadata={"control_type": ctype, "source": "mount_ai_ui"},
            author=str(ctrl.get("added_by") or added_by),
            work_dir=wdir,
        )
        if not put_res.get("ok"):
            return put_res
        mounted_ctrl_ids.append(cid)

    if layout:
        put_artifact(
            b,
            artifact_id="mounted-ui-layout",
            content=dict(layout),
            kind="layout",
            title="Container Slot Layout",
            summary="Slot visibility and active widget preferences.",
            mime_type="application/json",
            slot="headless",
            tags=["mounted-ui", "layout"],
            author=added_by,
            work_dir=wdir,
        )

    all_mounted = list_artifacts(b, tag="mounted-ui", work_dir=wdir).get("artifacts") or []
    total_views = sum(1 for a in all_mounted if a.get("kind") != "control" and a.get("kind") != "layout")
    total_controls = sum(1 for a in all_mounted if a.get("kind") == "control")

    # Record live telemetry so open Container sessions auto-refresh over SSE
    live_path = wdir / "workbench_live.json"
    live_doc = _read_json_or(live_path, {"format": "gloss-workbench-live", "capture_id": b.capture_id, "seq": 0, "agent_feed": []})
    seq = int(live_doc.get("seq") or 0) + 1
    feed = list(live_doc.get("agent_feed") or [])
    summary_parts = []
    if mounted_view_ids:
        summary_parts.append(f"{len(mounted_view_ids)} widgets ({', '.join(mounted_view_ids)})")
    if mounted_ctrl_ids:
        summary_parts.append(f"{len(mounted_ctrl_ids)} controls ({', '.join(mounted_ctrl_ids)})")
    msg = "Mounted artifacts in object space: " + (" + ".join(summary_parts) if summary_parts else "layout updated")
    feed.append({"seq": seq, "agent": added_by, "tool": "gloss_mount_ui", "message": msg, "at": ts})
    live_doc["seq"] = seq
    live_doc["agent_feed"] = feed[-50:]
    _write_json(live_path, live_doc)

    return {
        "ok": True,
        "gate_status": "PASS",
        "proxied_to": "artifacts",
        "mounted_views": mounted_view_ids,
        "mounted_controls": mounted_ctrl_ids,
        "total_views": total_views,
        "total_controls": total_controls,
        "layout": dict(layout or {}),
        "work_dir": str(wdir),
    }


def save_canvas_edits(
    bundle_or_path: GlossBundle | str | Path,
    edit_doc: dict[str, Any],
    *,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Persist contract-safe canvas direct-manipulation edits into `<fig>.gloss.work/canvas_edits.json`."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    if b.container_kind == "dir" and (wdir == b.path or b.path in wdir.parents):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "ERR_MUTATE_READONLY_CRYSTAL",
            "summary": f"Refused to write canvas edits inside read-only bundle directory {b.path}.",
            "retry_guidance": f"Write to sibling work directory '{b.default_work_dir()}'.",
        }
    if not isinstance(edit_doc, dict):
        return {
            "ok": False,
            "gate_status": "FAIL",
            "error_code": "INVALID_EDIT_DOC",
            "summary": "edit_doc must be a JSON object.",
        }

    init_workspace(b, work_dir=wdir)
    clean_doc = {
        "activeViewId": str(edit_doc.get("activeViewId") or "__original__"),
        "textOffsets": dict(edit_doc.get("textOffsets") or {}),
        "textOverrides": dict(edit_doc.get("textOverrides") or {}),
        "textStyles": dict(edit_doc.get("textStyles") or {}),
        "translations": dict(edit_doc.get("translations") or {}),
        "translationActive": bool(edit_doc.get("translationActive", False)),
        "callouts": list(edit_doc.get("callouts") or []),
    }
    payload = {
        "format": "gloss-canvas-edits",
        "version": "1.0.0",
        "capture_id": b.capture_id,
        "updated_at": _now_utc(),
        "edit_doc": clean_doc,
    }
    out_p = wdir / "canvas_edits.json"
    _write_json(out_p, payload)
    return {
        "ok": True,
        "gate_status": "PASS",
        "figure_id": b.stem_path().stem,
        "path": str(out_p),
        "updated_at": payload["updated_at"],
    }
