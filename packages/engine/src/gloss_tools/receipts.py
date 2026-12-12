"""Unified Structured Check & Delivery Receipt Helpers (T03 / §3.2).

Shared by `audit.py`, `feedback.py`, `living_unit.py`, `cli.py`, and `gloss_mcp/server.py`
so every surface separates file persistence (`written`) from verification checks (`checks`)
and derives `gate_status` and `ok` from the exact same severity hierarchy.
"""

from __future__ import annotations

from typing import Any

SEVERITY_ORDER = {"PASS": 0, "NOT_RUN": 0, "WARN": 1, "FAIL": 2}


def make_check(
    status: str,
    summary: str,
    *,
    evidence: list[str] | None = None,
    remediation: str | None = None,
    required: bool = False,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    st = str(status).upper()
    if st not in ("PASS", "WARN", "FAIL", "NOT_RUN"):
        st = "FAIL"
    out: dict[str, Any] = {
        "status": st,
        "summary": summary,
        "required": bool(required),
        "evidence": list(evidence or []),
    }
    if remediation:
        out["remediation"] = remediation
    if details is not None:
        out["details"] = details
    return out


def aggregate_checks(
    checks: dict[str, dict[str, Any]],
    *,
    required_keys: tuple[str, ...] = (),
) -> tuple[bool, str]:
    """Compute `(ok, gate_status)` from structured check dictionary.

    Rules (§3.2):
    - Any `FAIL` check -> `(False, "FAIL")`.
    - Any required check with status `NOT_RUN` -> `(False, "FAIL")` (blocks delivery).
    - Else any `WARN` check -> `(True, "WARN")`.
    - Else -> `(True, "PASS")`.
    """
    req_set = set(required_keys)
    has_fail = False
    has_warn = False

    for key, chk in checks.items():
        if not isinstance(chk, dict):
            continue
        st = str(chk.get("status") or "NOT_RUN").upper()
        is_req = key in req_set or bool(chk.get("required"))
        if st == "FAIL":
            has_fail = True
        elif st == "NOT_RUN" and is_req:
            has_fail = True
        elif st == "WARN":
            has_warn = True

    if has_fail:
        return False, "FAIL"
    if has_warn:
        return True, "WARN"
    return True, "PASS"


def build_audit_checks(
    integrity: dict[str, Any],
    findings: list[dict[str, Any]],
    claim_list: list[dict[str, Any]],
    claim_results: list[dict[str, Any]],
    *,
    view_check: dict[str, Any] | None = None,
    share_check: dict[str, Any] | None = None,
    require_claims: bool = False,
) -> dict[str, dict[str, Any]]:
    """Build standard 5-slot `checks` dict shared by audit, feedback, and export receipts."""
    # 1. Source bundle cryptographic integrity
    if integrity.get("valid"):
        chk_integrity = make_check(
            "PASS",
            f"Manifest SHA-256 valid ({integrity.get('checked_files', 0)} files verified).",
            evidence=["manifest.json"],
            required=True,
        )
    else:
        mism = integrity.get("mismatches") or []
        chk_integrity = make_check(
            "FAIL",
            f"Manifest integrity failed ({len(mism)} mismatch(es)).",
            evidence=[str(m.get("path") or "manifest.json") for m in mism[:10]],
            remediation="Re-export the immutable .gloss bundle from source; never edit files inside .gloss/ in place.",
            required=True,
            details={"mismatches": mism},
        )

    # 2. Data completeness (Gate B: funnel, OOB/NA drops, viewport clips, omissions)
    gate_b_findings = [f for f in findings if str(f.get("gate") or "").startswith("GateB")]
    b_fail = [f for f in gate_b_findings if f.get("severity") == "FAIL"]
    b_warn = [f for f in gate_b_findings if f.get("severity") == "WARN"]
    if b_fail:
        chk_data = make_check(
            "FAIL",
            f"{len(b_fail)} blocking data-completeness issue(s): {', '.join(str(f.get('code')) for f in b_fail[:5])}.",
            evidence=[str(f.get("code")) for f in b_fail],
            remediation=str(b_fail[0].get("remediation") or "Inspect dropped/omitted observations."),
        )
    elif b_warn:
        chk_data = make_check(
            "WARN",
            f"{len(b_warn)} data-completeness warning(s): {', '.join(str(f.get('code')) for f in b_warn[:5])}.",
            evidence=[str(f.get("code")) for f in b_warn],
            remediation=str(b_warn[0].get("remediation") or "Disclose excluded or dropped rows in caption/methods."),
        )
    else:
        chk_data = make_check("PASS", "No silent drops, viewport clips, or omissions detected.", evidence=["asset-map.json"])

    # 3. Quantitative & methodological claims (NEVER claim PASS when no claims were evaluated!)
    if not claim_list:
        chk_claims = make_check(
            "NOT_RUN",
            "未检查图注 (no claims provided).",
            remediation="Supply structured claims (`--claims`) to verify manuscript numbers and captions.",
            required=require_claims,
        )
    else:
        n_tot = len(claim_results)
        mismatches = [c for c in claim_results if c.get("status") == "MISMATCH"]
        warns = [c for c in claim_results if c.get("status") in ("ROUNDING_DRIFT", "UNVERIFIABLE_FROM_BUNDLE")]
        verified = [c for c in claim_results if c.get("status") == "VERIFIED"]
        if mismatches:
            chk_claims = make_check(
                "FAIL",
                f"{len(mismatches)}/{n_tot} claim(s) mismatched against bundle data.",
                evidence=[f"{c.get('id')}: expected={c.get('expected')} observed={c.get('observed')}" for c in mismatches[:10]],
                remediation=str(mismatches[0].get("remediation") or "Reconcile manuscript claims against bundle values."),
                details={"verified": len(verified), "mismatched": len(mismatches), "warn": len(warns), "total": n_tot},
            )
        elif warns:
            chk_claims = make_check(
                "WARN",
                f"{len(warns)}/{n_tot} claim(s) unverifiable or had rounding drift ({len(verified)}/{n_tot} verified).",
                evidence=[f"{c.get('id')}: {c.get('status')}" for c in warns[:10]],
                remediation="Verify rounding precision or attach missing data/layer scope for unverifiable claims.",
                details={"verified": len(verified), "mismatched": 0, "warn": len(warns), "total": n_tot},
            )
        else:
            chk_claims = make_check(
                "PASS",
                f"All {n_tot}/{n_tot} claim(s) verified against bundle data.",
                evidence=[str(c.get("id")) for c in verified[:10]],
                details={"verified": len(verified), "mismatched": 0, "warn": 0, "total": n_tot},
            )

    # 4. View fidelity (defaults to NOT_RUN when no derived views are checked)
    chk_view = view_check or make_check("NOT_RUN", "No derived views evaluated in this operation.")

    # 5. Share scope (defaults to NOT_RUN for non-export operations)
    chk_share = share_check or make_check("NOT_RUN", "Not a share/export operation.")

    return {
        "bundle_integrity": chk_integrity,
        "data_completeness": chk_data,
        "claims": chk_claims,
        "view_fidelity": chk_view,
        "share_scope": chk_share,
    }


def evaluate_views_check(views_payload: dict[str, Any]) -> dict[str, Any]:
    """Evaluate fidelity receipts for all embedded derived views in `.gloss.view`."""
    if not views_payload:
        return make_check("NOT_RUN", "No derived views embedded.")

    failed: list[str] = []
    missing_receipt: list[str] = []
    passed: list[str] = []

    for vid, vdoc in sorted(views_payload.items()):
        rec = (vdoc or {}).get("receipt")
        if not isinstance(rec, dict):
            missing_receipt.append(vid)
            continue
        if rec.get("ok") is False or rec.get("gate_status") == "FAIL":
            failed.append(vid)
        else:
            passed.append(vid)

    if failed:
        return make_check(
            "FAIL",
            f"{len(failed)}/{len(views_payload)} embedded view(s) failed mathematical fidelity verification: {', '.join(failed)}.",
            evidence=failed,
            remediation="Re-compile or remove distorted derived view(s) before exporting.",
            required=True,
            details={"failed_views": failed, "passed_views": passed, "missing_receipt_views": missing_receipt},
        )
    if missing_receipt:
        return make_check(
            "WARN",
            f"{len(missing_receipt)} embedded view(s) lack a fidelity receipt: {', '.join(missing_receipt)}.",
            evidence=missing_receipt,
            remediation="Run `glt view verify` to generate signed fidelity receipts for every derived view.",
            details={"failed_views": [], "passed_views": passed, "missing_receipt_views": missing_receipt},
        )
    return make_check(
        "PASS",
        f"All {len(passed)}/{len(views_payload)} embedded view(s) passed fidelity verification.",
        evidence=passed,
        details={"failed_views": [], "passed_views": passed, "missing_receipt_views": []},
    )
