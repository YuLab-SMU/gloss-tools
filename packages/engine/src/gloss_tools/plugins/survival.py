"""Survival domain plugin: cohort n.risk scoping & tail-censoring diagnostics."""

from __future__ import annotations

from typing import Any

from ..bundle import GlossBundle, parse_float
from .base import DomainPlugin, make_finding


class SurvivalPlugin(DomainPlugin):
    plugin_id = "survival"
    display_name = "Clinical Survival Analysis"
    version = "1.0.0"
    skill_name = "gloss-audit-report"
    description = "Handles Kaplan-Meier cohort_n initial n.risk scoping and heavy tail-censoring checks."

    def detect(self, bundle: GlossBundle) -> dict[str, Any] | None:
        for tid in bundle.list_tables():
            cols = bundle.table_columns(tid)
            if {"time", "n.risk", "n.event", "surv"}.issubset(set(cols)):
                return {"table_id": tid, "columns": cols}
        return None

    def compute_metrics(self, bundle: GlossBundle, match: dict[str, Any] | None = None) -> dict[str, Any]:
        m = match or self.detect(bundle)
        if not m:
            return {}
        tid = m["table_id"]
        cols_data = bundle.load_columns(tid, ["time", "n.risk", "n.event", "n.censor", "strata"])
        if not cols_data:
            return {}
        times = [parse_float(v) for v in cols_data.get("time", [])]
        nrisks = [parse_float(v) for v in cols_data.get("n.risk", [])]
        nevents = [parse_float(v) for v in cols_data.get("n.event", [])]
        ncensors = [parse_float(v) for v in cols_data.get("n.censor", [])]
        strata = cols_data.get("strata") or ["_all"] * len(times)

        by_stratum: dict[str, tuple[float, float]] = {}
        total_events = 0.0
        total_censors = 0.0
        for i in range(len(times)):
            tv, nr = times[i], nrisks[i]
            if tv is None or nr is None:
                continue
            sk = str(strata[i] or "_all")
            if sk not in by_stratum or tv < by_stratum[sk][0]:
                by_stratum[sk] = (tv, nr)
            if i < len(nevents) and nevents[i] is not None:
                total_events += nevents[i]
            if i < len(ncensors) and ncensors[i] is not None:
                total_censors += ncensors[i]

        cohort_n = int(sum(v[1] for v in by_stratum.values())) if by_stratum else 0
        censor_rate = (total_censors / cohort_n) if cohort_n > 0 else 0.0
        return {
            "cohort_n": cohort_n,
            "n_strata": len(by_stratum),
            "total_events": int(total_events),
            "censoring_fraction": round(censor_rate, 4),
        }

    def diagnose(
        self,
        bundle: GlossBundle,
        workspace: dict[str, Any] | None = None,
        match: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        m = match or self.detect(bundle)
        if not m:
            return []
        metrics = self.compute_metrics(bundle, m)
        findings: list[dict[str, Any]] = []
        if metrics.get("censoring_fraction", 0.0) >= 0.70 and metrics.get("cohort_n", 0) >= 10:
            findings.append(
                make_finding(
                    plugin_id=self.plugin_id,
                    code="HIGH_TAIL_CENSORING",
                    severity="WARN",
                    summary=(
                        f"Heavy censoring detected ({metrics['censoring_fraction']:.1%} of cohort_n={metrics['cohort_n']} censored); "
                        "late Kaplan-Meier tails may have wide confidence intervals."
                    ),
                    observed_metrics=metrics,
                    action_code="ADD_RISK_TABLE_AND_RMST",
                    suggested_methods=[
                        "Report restricted mean survival time (RMST) alongside median survival",
                        "Display number-at-risk table and annotate censoring marks explicitly",
                    ],
                )
            )
        return findings

    def evaluate_claim_hook(
        self,
        bundle: GlossBundle,
        table_id: str,
        cols: list[str],
        rows: list[dict[str, str]],
        claim: dict[str, Any],
    ) -> dict[str, Any] | None:
        op = str(claim.get("op") or "nrow").lower()
        where = claim.get("where") or {}
        if not ({"time", "n.risk", "n.event", "surv"}.issubset(set(cols))):
            return None
        if op not in ("nrow", "count", "n_rendered", "rendered_count", "cohort_n"):
            return None
        if where or str(claim.get("scope") or "").lower() == "timepoints":
            return None

        stratum_col = "strata" if "strata" in cols else None
        by_stratum: dict[str, tuple[float, float]] = {}
        for r in rows:
            tv = parse_float(r.get("time"))
            nr_v = parse_float(r.get("n.risk"))
            if tv is None or nr_v is None:
                continue
            sk = str(r.get(stratum_col) or "_all") if stratum_col else "_all"
            if sk not in by_stratum or tv < by_stratum[sk][0]:
                by_stratum[sk] = (tv, nr_v)
        if not by_stratum:
            return None
        observed = float(sum(v[1] for v in by_stratum.values()))
        return {
            "mode": "override_observed",
            "observed": observed,
            "note": (
                f"Evaluated survival cohort_n={int(observed)} from initial n.risk across "
                f"{len(by_stratum)} strata (table contains {len(rows)} KM timepoint rows)."
            ),
        }
