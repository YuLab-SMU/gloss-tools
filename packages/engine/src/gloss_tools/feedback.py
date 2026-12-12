"""Closed-Loop Scientific Feedback Packet Compiler & Cross-Generation Convergence Engine."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from .audit import audit_bundle
from .bundle import GlossBundle, load_bundle
from .comments import list_comments
from .lineage import diff_lineage
from .plugins import get_plugin_registry
from .receipts import aggregate_checks, make_check
from .workspace import init_workspace, read_workspace


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


# Generic audit finding codes tracked across versions for convergence (excludes deliberate upstream funnel disclosures)
_TRACKED_CONVERGENCE_AUDIT_CODES = {
    "ERR_MANIFEST_TAMPERED",
    "SILENT_OOB_DROP",
    "SILENT_NA_DROP",
    "VIEWPORT_CLIP_WARNING",
    "BUNDLE_OMITTED_ASSETS",
    "CLAIM_MISMATCH",
}


def _extract_entities_from_audit_finding(fd: dict[str, Any]) -> list[str]:
    ents: list[str] = []
    detail = fd.get("detail") if isinstance(fd.get("detail"), dict) else {}
    for bucket_key in ("dropped_entities", "clipped_entities"):
        bucket = detail.get(bucket_key)
        if isinstance(bucket, dict):
            for vals in bucket.values():
                if isinstance(vals, list):
                    ents.extend(str(v) for v in vals if str(v).strip())
    if fd.get("excluded_entities_sample") and isinstance(fd["excluded_entities_sample"], list):
        ents.extend(str(v) for v in fd["excluded_entities_sample"] if str(v).strip())
    return sorted(set(ents))


def _normalize_generic_audit_findings(audit_res: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert raw `audit_bundle()['findings']` WARN/FAIL entries into structured feedback findings."""
    out: list[dict[str, Any]] = []
    idx = 0
    for af in audit_res.get("findings") or []:
        sev = str(af.get("severity") or "INFO").upper()
        if sev not in ("WARN", "FAIL"):
            continue
        idx += 1
        code = str(af.get("code") or "AUDIT_FINDING")
        detail = af.get("detail") if isinstance(af.get("detail"), dict) else {}
        ents = _extract_entities_from_audit_finding(af)
        layer_key = detail.get("semantic_key") or detail.get("geom") or detail.get("layer_id")

        if code == "ERR_MANIFEST_TAMPERED":
            summary = f"Source bundle SHA-256 integrity check failed ({len(af.get('mismatches') or [])} mismatch(es))."
            action_code = "REGENERATE_CLEAN_BUNDLE"
        elif code == "SILENT_OOB_DROP":
            n_oob = int(detail.get("n_dropped_oob") or 0)
            summary = (
                f"Layer '{layer_key or 'data'}' dropped {n_oob} out-of-bounds observation(s)"
                + (f": {', '.join(ents[:8])}" if ents else ".")
            )
            action_code = "RESOLVE_OR_DISCLOSE_OOB_DROPS"
        elif code == "SILENT_NA_DROP":
            n_na = int(detail.get("n_dropped_na") or 0)
            summary = (
                f"Layer '{layer_key or 'data'}' dropped {n_na} missing/NA observation(s)"
                + (f": {', '.join(ents[:8])}" if ents else ".")
            )
            action_code = "DISCLOSE_OR_IMPUTE_NA_DROPS"
        elif code == "PRE_PLOT_FUNNEL_EXCLUSION":
            n_ex = int(af.get("n_excluded") or 0)
            summary = f"Pre-plot data funnel excluded {n_ex} upstream observation(s) before plotting."
            action_code = "DISCLOSE_PRE_PLOT_FUNNEL"
        elif code == "VIEWPORT_CLIP_WARNING":
            n_cl = int(detail.get("n_clipped_viewport") or 0)
            summary = f"Viewport zoom clipped {n_cl} observation(s) outside visible frame."
            action_code = "DISCLOSE_VIEWPORT_CLIP"
        elif code == "BUNDLE_OMITTED_ASSETS":
            summary = f"Bundle declares {len(af.get('omitted') or [])} omitted asset/table section(s)."
            action_code = "REVIEW_OMITTED_ASSETS"
        else:
            summary = str(af.get("remediation") or f"{code} ({sev})")
            action_code = "AUDIT_REMEDIATION_REQUIRED"

        observed_metrics = {
            k: v
            for k, v in (detail.items() if detail else af.items())
            if k not in ("code", "severity", "gate", "remediation")
        }
        out.append(
            {
                "finding_id": f"F-CORE-{idx:02d}",
                "plugin_id": "core",
                "code": code,
                "severity": sev,
                "gate": af.get("gate"),
                "layer_id": detail.get("layer_id"),
                "layer_key": detail.get("semantic_key"),
                "geom": detail.get("geom"),
                "summary": summary,
                "affected_entities": ents,
                "n_affected": len(ents) if ents else int(detail.get("n_dropped_oob") or detail.get("n_dropped_na") or af.get("n_excluded") or 0),
                "observed_metrics": observed_metrics,
                "remediation": af.get("remediation"),
                "recommended_refinement": {
                    "action_code": action_code,
                    "suggested_methods": [str(af.get("remediation") or "Inspect audit finding and reconcile data/caption.")],
                },
            }
        )
    return out


def _index_generic_audit_issues(audit_res: dict[str, Any]) -> dict[tuple[str, str, str], dict[str, Any]]:
    """Index tracked generic audit issues by `(code, layer_identity, entity_or_scope)` for cross-version tracking."""
    indexed: dict[tuple[str, str, str], dict[str, Any]] = {}
    for af in audit_res.get("findings") or []:
        sev = str(af.get("severity") or "INFO").upper()
        code = str(af.get("code") or "")
        if sev not in ("WARN", "FAIL") or code not in _TRACKED_CONVERGENCE_AUDIT_CODES:
            continue
        detail = af.get("detail") if isinstance(af.get("detail"), dict) else {}
        layer_ident = str(detail.get("semantic_key") or detail.get("geom") or detail.get("layer_id") or "_bundle")
        ents = _extract_entities_from_audit_finding(af)
        if ents:
            for ent in ents:
                key = (code, layer_ident, ent)
                indexed[key] = {
                    "code": code,
                    "severity": sev,
                    "layer_key": detail.get("semantic_key"),
                    "layer_id": detail.get("layer_id"),
                    "geom": detail.get("geom"),
                    "entity": ent,
                }
        else:
            key = (code, layer_ident, "_layer")
            indexed[key] = {
                "code": code,
                "severity": sev,
                "layer_key": detail.get("semantic_key"),
                "layer_id": detail.get("layer_id"),
                "geom": detail.get("geom"),
                "entity": None,
            }
    return indexed


def compile_feedback_packet(
    bundle_or_path: GlossBundle | str | Path,
    *,
    include_comments: bool = True,
    save: bool = True,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Compile a machine-actionable RefinementFeedbackPacket from audit + domain plugins + human spatial comments."""
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    ws = read_workspace(b, work_dir=wdir)

    reg = get_plugin_registry()
    matched_plugins = reg.detect_plugins(b)

    # 1. Generic 4-Gate compliance audit findings directly from `audit_res['findings']` (A8 / §3.2)
    audit_res = audit_bundle(b)
    generic_findings = _normalize_generic_audit_findings(audit_res)

    # 2. Domain plugin diagnostics + metric snapshots
    plugin_findings: list[dict[str, Any]] = []
    plugin_metrics: dict[str, dict[str, Any]] = {}
    activated_ids: list[str] = []
    recommended_skills: list[str] = []

    seq = 1
    for pl, match_ctx in matched_plugins:
        activated_ids.append(pl.plugin_id)
        if pl.skill_name and pl.skill_name not in recommended_skills:
            recommended_skills.append(pl.skill_name)
        plugin_metrics[pl.plugin_id] = pl.compute_metrics(b, match_ctx)
        for fd in pl.diagnose(b, ws, match_ctx):
            item = dict(fd)
            item["finding_id"] = f"F-{pl.plugin_id[:4].upper()}-{seq:02d}"
            seq += 1
            plugin_findings.append(item)

    # 3. Human spatial comments / canvas pins (open directives override default automated deletion!)
    human_directives: list[dict[str, Any]] = []
    if include_comments:
        comm_res = list_comments(b, status="open", work_dir=wdir)
        for c in comm_res.get("comments") or []:
            msgs = c.get("messages") or []
            body = str(c.get("body") or "").strip()
            if not body and msgs:
                body = "\n".join(str(m.get("body") or "").strip() for m in msgs if str(m.get("body") or "").strip())
            author = str(c.get("author") or (msgs[0].get("author") if msgs else "") or "user").strip()
            anchor = c.get("anchor") or {}
            is_override = any(
                kw in body.lower()
                for kw in (
                    "保留",
                    "别删",
                    "不要删",
                    "不可删",
                    "勿删",
                    "keep",
                    "do not drop",
                    "don't drop",
                    "preserve",
                    "override",
                    "重点核查",
                    "不要直接",
                )
            )
            human_directives.append(
                {
                    "comment_id": c.get("comment_id"),
                    "number": c.get("number"),
                    "author": author,
                    "instruction": body,
                    "anchor_box_pt": anchor.get("box_pt"),
                    "anchor_point_pt": anchor.get("point_pt"),
                    "resolved_entities": anchor.get("entities") or [],
                    "priority": "override" if is_override else "directive",
                    "created_at": c.get("created_at"),
                }
            )

    override_ents = {
        str(e).strip()
        for hd in human_directives
        if hd.get("priority") == "override"
        for e in (hd.get("resolved_entities") or [])
    }
    override_texts = [hd["instruction"] for hd in human_directives if hd.get("priority") == "override"]

    all_findings = generic_findings + plugin_findings
    for fd in all_findings:
        aff = {str(e).strip() for e in (fd.get("affected_entities") or [])}
        if override_ents and (aff & override_ents):
            fd["human_priority_override"] = True
            fd["human_override_notes"] = override_texts
        elif fd.get("code") == "CLADE_CLOCK_SHIFT" and override_texts:
            fd["human_priority_override"] = True
            fd["human_override_notes"] = override_texts

    # Determine overall loop action and unified gate status
    has_fail = any(f.get("severity") == "FAIL" for f in all_findings) or (audit_res.get("gate_status") == "FAIL")
    has_warn = any(f.get("severity") == "WARN" for f in all_findings) or bool(human_directives) or (audit_res.get("gate_status") == "WARN")
    has_info = any(f.get("severity") == "INFO" for f in all_findings)
    if has_fail or has_warn:
        loop_action = "RECOMPUTE_REQUIRED"
    elif has_info:
        loop_action = "DEEPEN_MODEL_RECOMMENDED"
    else:
        loop_action = "CONVERGED_READY"

    checks = dict(audit_res.get("checks") or {})
    if plugin_findings or human_directives:
        p_fail = any(f.get("severity") == "FAIL" for f in plugin_findings)
        p_warn = any(f.get("severity") == "WARN" for f in plugin_findings) or bool(human_directives)
        checks["domain_feedback"] = make_check(
            "FAIL" if p_fail else ("WARN" if p_warn else "PASS"),
            f"{len(plugin_findings)} plugin finding(s), {len(human_directives)} open human directive(s).",
            evidence=[str(f.get("code")) for f in plugin_findings[:10]],
        )
    overall_ok, gate_status = aggregate_checks(checks)
    if has_fail:
        overall_ok = False
        gate_status = "FAIL"
    elif has_warn and gate_status == "PASS":
        gate_status = "WARN"

    fb_dir = wdir / "feedback_packets"
    existing_pkts = sorted(fb_dir.glob("FB-*.json")) if fb_dir.is_dir() else []
    packet_id = f"FB-{len(existing_pkts) + 1:03d}"

    packet: dict[str, Any] = {
        "ok": overall_ok,
        "gate_status": gate_status,
        "written": False,
        "checks": checks,
        "format": "gloss-refinement-feedback",
        "version": "1.1.0",
        "packet_id": packet_id,
        "created_at": _now_utc(),
        "source_bundle": str(b.path),
        "source_capture_id": b.capture_id,
        "parent_capture_id": b.parent_capture_id,
        "base_audit_gate_status": audit_res.get("gate_status"),
        "activated_plugins": activated_ids,
        "recommended_skills": recommended_skills,
        "overall_loop_action": loop_action,
        "n_findings": len(all_findings),
        "n_generic_findings": len(generic_findings),
        "n_plugin_findings": len(plugin_findings),
        "n_human_directives": len(human_directives),
        "metrics_snapshot": plugin_metrics,
        "human_directives": human_directives,
        "findings": all_findings,
    }

    if save:
        init_workspace(b, work_dir=wdir)
        out_path = fb_dir / f"{packet_id}.json"
        packet["written"] = True
        packet["saved_path"] = str(out_path)
        _write_json(out_path, packet)
        _write_json(wdir / "latest_feedback.json", packet)

    return packet


def list_feedback_packets(
    bundle_or_path: GlossBundle | str | Path,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    fb_dir = wdir / "feedback_packets"
    items: list[dict[str, Any]] = []
    if fb_dir.is_dir():
        for p in sorted(fb_dir.glob("FB-*.json")):
            doc = _read_json(p)
            if doc:
                items.append(
                    {
                        "packet_id": doc.get("packet_id"),
                        "created_at": doc.get("created_at"),
                        "gate_status": doc.get("gate_status"),
                        "overall_loop_action": doc.get("overall_loop_action"),
                        "n_findings": doc.get("n_findings"),
                        "n_human_directives": doc.get("n_human_directives"),
                        "activated_plugins": doc.get("activated_plugins"),
                        "path": str(p),
                    }
                )
    return {"ok": True, "gate_status": "PASS", "written": False, "source_capture_id": b.capture_id, "packets": items}


def read_convergence_receipt(
    bundle_or_path: GlossBundle | str | Path,
    work_dir: str | Path | None = None,
) -> dict[str, Any] | None:
    b = bundle_or_path if isinstance(bundle_or_path, GlossBundle) else load_bundle(bundle_or_path)
    wdir = Path(work_dir).resolve() if work_dir else b.default_work_dir()
    return _read_json(wdir / "convergence.json")


def evaluate_convergence(
    parent_bundle_or_path: GlossBundle | str | Path,
    child_bundle_or_path: GlossBundle | str | Path,
    *,
    feedback_id: str | None = None,
    save: bool = True,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Compare parent v(k-1) and child v(k) crystals across generic audit findings, lineage, data_funnel, and plugins."""
    p = parent_bundle_or_path if isinstance(parent_bundle_or_path, GlossBundle) else load_bundle(parent_bundle_or_path)
    c = child_bundle_or_path if isinstance(child_bundle_or_path, GlossBundle) else load_bundle(child_bundle_or_path)

    p_audit = audit_bundle(p)
    c_audit = audit_bundle(c)
    lin = diff_lineage(p, c)
    reg = get_plugin_registry()

    # 1. Generic audit issue diff (works even when NO domain plugins are active! - A8 / §3.2)
    p_issues = _index_generic_audit_issues(p_audit)
    c_issues = _index_generic_audit_issues(c_audit)

    p_keys = set(p_issues.keys())
    c_keys = set(c_issues.keys())
    gen_resolved = [p_issues[k] for k in sorted(p_keys - c_keys)]
    gen_remaining = [c_issues[k] for k in sorted(p_keys & c_keys)]
    gen_new = [c_issues[k] for k in sorted(c_keys - p_keys)]

    gen_resolved_codes = sorted({x["code"] for x in gen_resolved})
    gen_remaining_codes = sorted({x["code"] for x in gen_remaining})
    gen_new_codes = sorted({x["code"] for x in gen_new})

    # 2. Domain plugin diffs
    p_active = {pl.plugin_id: pl for pl, _ in reg.detect_plugins(p)}
    c_active = {pl.plugin_id: pl for pl, _ in reg.detect_plugins(c)}
    union_ids = sorted(set(p_active.keys()) | set(c_active.keys()))

    plugin_diffs: list[dict[str, Any]] = []
    all_resolved: list[str] = list(gen_resolved_codes)
    all_remaining: list[str] = list(gen_remaining_codes)
    all_new: list[str] = list(gen_new_codes)
    metric_deltas_merged: dict[str, dict[str, Any]] = {}

    for pid in union_ids:
        pl = c_active.get(pid) or p_active[pid]
        pd = pl.diff_generations(p, c)
        plugin_diffs.append(pd)
        all_resolved.extend(pd.get("resolved_codes") or [])
        all_remaining.extend(pd.get("remaining_codes") or [])
        all_new.extend(pd.get("new_codes") or [])
        for mk, mv in (pd.get("metric_deltas") or {}).items():
            metric_deltas_merged[f"{pid}.{mk}"] = mv

    # Load referenced parent FeedbackPacket if available
    p_wdir = p.default_work_dir()
    parent_packet: dict[str, Any] | None = None
    if feedback_id:
        parent_packet = _read_json(p_wdir / "feedback_packets" / f"{feedback_id}.json")
    if parent_packet is None:
        parent_packet = _read_json(p_wdir / "latest_feedback.json")

    # Classify overall transition state
    funnel_ok = not any(f.get("code") == "UNDISCLOSED_ENTITY_REMOVAL" for f in (lin.get("findings") or []))
    integrity_ok = bool((p_audit.get("manifest_integrity") or {}).get("valid", True)) and bool(
        (c_audit.get("manifest_integrity") or {}).get("valid", True)
    )
    has_child_fail = c_audit.get("gate_status") == "FAIL" or not integrity_ok

    if has_child_fail:
        convergence_status = "AUDIT_FAILURE"
        gate_status = "FAIL"
        overall_ok = False
    elif not funnel_ok:
        convergence_status = "DISCLOSURE_VIOLATION"
        gate_status = "WARN"
        overall_ok = True
    elif not all_remaining and not all_new:
        convergence_status = "CONVERGED"
        gate_status = "PASS"
        overall_ok = True
    elif all_resolved and all_new:
        convergence_status = "PROGRESSED_NEW_TENSION"
        gate_status = "WARN" if gen_new or gen_remaining else "PASS"
        overall_ok = True
    elif all_resolved and all_remaining:
        convergence_status = "IMPROVED"
        gate_status = "WARN" if gen_remaining else "PASS"
        overall_ok = True
    elif all_resolved:
        convergence_status = "IMPROVED"
        gate_status = "PASS"
        overall_ok = True
    elif all_new and not all_remaining:
        convergence_status = "REGRESSED"
        gate_status = "WARN"
        overall_ok = True
    else:
        convergence_status = "STALLED"
        gate_status = "WARN"
        overall_ok = True

    checks = dict(c_audit.get("checks") or {})
    checks["convergence"] = make_check(
        gate_status,
        (
            f"Convergence={convergence_status}: resolved={len(set(all_resolved))}, "
            f"remaining={len(set(all_remaining))}, new={len(set(all_new))}."
        ),
        evidence=sorted(set(all_remaining + all_new))[:10],
        remediation=(
            "Resolve remaining or newly introduced audit/domain issues before claiming convergence."
            if (all_remaining or all_new or not funnel_ok)
            else None
        ),
    )

    receipt: dict[str, Any] = {
        "ok": overall_ok,
        "gate_status": gate_status,
        "written": False,
        "checks": checks,
        "format": "gloss-convergence-receipt",
        "version": "1.1.0",
        "evaluated_at": _now_utc(),
        "parent_bundle": str(p.path),
        "child_bundle": str(c.path),
        "parent_capture_id": p.capture_id,
        "child_capture_id": c.capture_id,
        "explicit_parent_link": bool(lin.get("explicit_parent_link")),
        "source_feedback_packet_id": (parent_packet or {}).get("packet_id") or feedback_id,
        "convergence_status": convergence_status,
        "funnel_disclosure_ok": funnel_ok,
        "resolved_codes": sorted(set(all_resolved)),
        "remaining_codes": sorted(set(all_remaining)),
        "new_codes": sorted(set(all_new)),
        "generic_audit_diff": {
            "parent_gate_status": p_audit.get("gate_status"),
            "child_gate_status": c_audit.get("gate_status"),
            "resolved_issues": gen_resolved,
            "remaining_issues": gen_remaining,
            "new_issues": gen_new,
            "unresolved_entities": sorted({str(x["entity"]) for x in (gen_remaining + gen_new) if x.get("entity")}),
        },
        "metric_deltas": metric_deltas_merged,
        "plugin_diffs": plugin_diffs,
        "lineage_summary": {
            "entity_diffs": lin.get("entity_diffs") or [],
            "child_funnel": lin.get("child_funnel"),
            "findings": lin.get("findings") or [],
        },
    }

    if save:
        c_wdir = Path(work_dir).resolve() if work_dir else c.default_work_dir()
        init_workspace(c, work_dir=c_wdir)
        out_path = c_wdir / "convergence.json"
        receipt["written"] = True
        receipt["saved_path"] = str(out_path)
        _write_json(out_path, receipt)

    return receipt
