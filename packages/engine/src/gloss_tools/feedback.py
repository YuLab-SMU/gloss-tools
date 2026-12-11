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

    # 1. Generic 4-Gate compliance audit findings (only surface WARN/FAIL)
    audit_res = audit_bundle(b)
    generic_findings: list[dict[str, Any]] = []
    for gate_key in ("gate_a_integrity", "gate_b_completeness"):
        g = audit_res.get(gate_key) or {}
        if g.get("status") in ("WARN", "FAIL"):
            generic_findings.append(
                {
                    "finding_id": f"F-CORE-{gate_key.upper()}",
                    "plugin_id": "core",
                    "code": "INTEGRITY_FAILURE" if gate_key == "gate_a_integrity" else "DATA_DROP_OR_CLIP_WARNING",
                    "severity": g.get("status"),
                    "summary": str(g.get("summary") or f"{gate_key} returned {g.get('status')}"),
                    "affected_entities": [],
                    "n_affected": 0,
                    "observed_metrics": {k: v for k, v in g.items() if k not in ("status", "summary")},
                    "recommended_refinement": {
                        "action_code": "AUDIT_AND_DISCLOSE_DROPS",
                        "suggested_methods": ["Inspect omitted rows/viewport clips and disclose in caption or ir.data_funnel"],
                    },
                }
            )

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
            # Detect preservation / override intent in human note (CN + EN)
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

    # Mark findings overlapping with an override human directive so Agent respects human judgment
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

    # Determine overall loop action
    has_fail = any(f.get("severity") == "FAIL" for f in all_findings)
    has_warn = any(f.get("severity") == "WARN" for f in all_findings)
    has_info = any(f.get("severity") == "INFO" for f in all_findings)
    if has_fail or has_warn or human_directives:
        loop_action = "RECOMPUTE_REQUIRED"
    elif has_info:
        loop_action = "DEEPEN_MODEL_RECOMMENDED"
    else:
        loop_action = "CONVERGED_READY"

    fb_dir = wdir / "feedback_packets"
    existing_pkts = sorted(fb_dir.glob("FB-*.json")) if fb_dir.is_dir() else []
    packet_id = f"FB-{len(existing_pkts) + 1:03d}"

    packet: dict[str, Any] = {
        "ok": True,
        "gate_status": "FAIL" if has_fail else ("WARN" if (has_warn or human_directives) else "PASS"),
        "format": "gloss-refinement-feedback",
        "version": "1.0.0",
        "packet_id": packet_id,
        "created_at": _now_utc(),
        "source_bundle": str(b.path),
        "source_capture_id": b.capture_id,
        "parent_capture_id": b.parent_capture_id,
        "activated_plugins": activated_ids,
        "recommended_skills": recommended_skills,
        "overall_loop_action": loop_action,
        "n_findings": len(all_findings),
        "n_human_directives": len(human_directives),
        "metrics_snapshot": plugin_metrics,
        "human_directives": human_directives,
        "findings": all_findings,
    }

    if save:
        init_workspace(b, work_dir=wdir)
        out_path = fb_dir / f"{packet_id}.json"
        _write_json(out_path, packet)
        _write_json(wdir / "latest_feedback.json", packet)
        packet["saved_path"] = str(out_path)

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
                        "overall_loop_action": doc.get("overall_loop_action"),
                        "n_findings": doc.get("n_findings"),
                        "n_human_directives": doc.get("n_human_directives"),
                        "activated_plugins": doc.get("activated_plugins"),
                        "path": str(p),
                    }
                )
    return {"ok": True, "gate_status": "PASS", "source_capture_id": b.capture_id, "packets": items}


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
    """Compare parent v(k-1) and child v(k) crystals across lineage, data_funnel, and domain plugin convergence metrics."""
    p = parent_bundle_or_path if isinstance(parent_bundle_or_path, GlossBundle) else load_bundle(parent_bundle_or_path)
    c = child_bundle_or_path if isinstance(child_bundle_or_path, GlossBundle) else load_bundle(child_bundle_or_path)

    lin = diff_lineage(p, c)
    reg = get_plugin_registry()

    # Run diff_generations across every plugin active on either parent or child
    p_active = {pl.plugin_id: pl for pl, _ in reg.detect_plugins(p)}
    c_active = {pl.plugin_id: pl for pl, _ in reg.detect_plugins(c)}
    union_ids = sorted(set(p_active.keys()) | set(c_active.keys()))

    plugin_diffs: list[dict[str, Any]] = []
    all_resolved: list[str] = []
    all_remaining: list[str] = []
    all_new: list[str] = []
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
    if not funnel_ok:
        convergence_status = "DISCLOSURE_VIOLATION"
        gate_status = "WARN"
    elif not all_remaining and not all_new:
        convergence_status = "CONVERGED"
        gate_status = "PASS"
    elif all_resolved and all_new:
        convergence_status = "PROGRESSED_NEW_TENSION"
        gate_status = "PASS"
    elif all_resolved:
        convergence_status = "IMPROVED"
        gate_status = "PASS"
    else:
        convergence_status = "STALLED"
        gate_status = "WARN"

    receipt: dict[str, Any] = {
        "ok": True,
        "gate_status": gate_status,
        "format": "gloss-convergence-receipt",
        "version": "1.0.0",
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
        _write_json(out_path, receipt)
        receipt["saved_path"] = str(out_path)

    return receipt
