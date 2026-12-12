#!/usr/bin/env python3
"""Controlled Empirical Evaluation Suite (`evals/`) for gloss-tools (Module 06).

Separates deterministic scorecard calculation/rendering from showcase execution so that:
- Every metric reports real numerator, denominator, score, and status (`PASS` | `FAIL` | `MISSING_INPUT` | `NOT_RUN`).
- Zero-denominator or missing inputs NEVER count as `1.0` or `PASS`.
- Markdown report, JSON scorecard, and CLI exit code are derived from the exact same metric list.
- Supports `--r-free` mode for CI without R or external cached showcase outputs.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory
from typing import Any
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))
sys.path.insert(0, str(REPO_ROOT / "showcase"))

from gloss_tools import (  # noqa: E402
    THEME_PROFILES,
    audit_bundle,
    build_graph_digest,
    build_semantic_graph,
    compile_view,
    compute_claim_dual_hash,
    focus_decode,
    read_semantic_graph,
    search_semantic_graph,
    verify_view,
)
from eval_points_of_view import run_points_of_view_eval  # noqa: E402

EVAL_RESULTS_DIR = REPO_ROOT / "evals" / "results"


def build_metric_entry(
    suite: str,
    metric: str,
    numerator: int | float | None,
    denominator: int | float | None,
    *,
    required: bool = True,
    target: float = 1.0,
    missing_reason: str | None = None,
    not_run_reason: str | None = None,
    detail: str | None = None,
) -> dict[str, Any]:
    """Build a single auditable evaluation metric entry with real numerator/denominator & status."""
    if missing_reason:
        return {
            "suite": suite,
            "metric": metric,
            "numerator": 0,
            "denominator": 0,
            "score": None,
            "target": target,
            "required": required,
            "status": "MISSING_INPUT",
            "reason": missing_reason,
            "detail": detail,
        }
    if not_run_reason:
        return {
            "suite": suite,
            "metric": metric,
            "numerator": 0,
            "denominator": 0,
            "score": None,
            "target": target,
            "required": required,
            "status": "NOT_RUN",
            "reason": not_run_reason,
            "detail": detail,
        }
    if denominator is None or float(denominator) <= 0.0 or numerator is None:
        return {
            "suite": suite,
            "metric": metric,
            "numerator": numerator if numerator is not None else 0,
            "denominator": denominator if denominator is not None else 0,
            "score": None,
            "target": target,
            "required": required,
            "status": "MISSING_INPUT",
            "reason": "Zero denominator / no evaluated samples; cannot assign full score.",
            "detail": detail,
        }

    num_f = float(numerator)
    den_f = float(denominator)
    score = round(num_f / den_f, 4)
    status = "PASS" if score + 1e-12 >= target else "FAIL"
    return {
        "suite": suite,
        "metric": metric,
        "numerator": int(numerator) if isinstance(numerator, int) else round(num_f, 4),
        "denominator": int(denominator) if isinstance(denominator, int) else round(den_f, 4),
        "score": score,
        "target": target,
        "required": required,
        "status": status,
        "reason": None if status == "PASS" else f"Observed score {score:.4f} < target {target:.4f} ({numerator}/{denominator}).",
        "detail": detail,
    }


def build_scorecard(
    metrics: list[dict[str, Any]],
    suites: dict[str, Any] | None = None,
    *,
    mode: str = "full",
    environment: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute overall status and gate verdict solely from the normalized `metrics` list."""
    req_metrics = [m for m in metrics if m.get("required", True)]
    n_pass = sum(1 for m in metrics if m["status"] == "PASS")
    n_fail = sum(1 for m in metrics if m["status"] == "FAIL")
    n_missing = sum(1 for m in metrics if m["status"] == "MISSING_INPUT")
    n_not_run = sum(1 for m in metrics if m["status"] == "NOT_RUN")

    req_fail = [m for m in req_metrics if m["status"] == "FAIL"]
    req_incomplete = [m for m in req_metrics if m["status"] in ("MISSING_INPUT", "NOT_RUN")]

    if not req_metrics:
        overall_status = "INCOMPLETE"
        overall_ok = False
    elif req_fail:
        overall_status = "FAIL"
        overall_ok = False
    elif req_incomplete:
        overall_status = "INCOMPLETE"
        overall_ok = False
    else:
        overall_status = "PASS"
        overall_ok = True

    scorecard: dict[str, Any] = {
        "ok": overall_ok,
        "status": overall_status,
        "gate_status": "PASS" if overall_ok else "FAIL",
        "mode": mode,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total_metrics": len(metrics),
            "required_metrics": len(req_metrics),
            "passed": n_pass,
            "failed": n_fail,
            "missing_input": n_missing,
            "not_run": n_not_run,
        },
        "metrics": metrics,
        "environment": environment or {"python": sys.version.split()[0]},
    }
    if suites:
        scorecard.update(suites)
    return scorecard


def render_scorecard_markdown(scorecard: dict[str, Any]) -> str:
    """Render Markdown scorecard directly from `scorecard['metrics']` with zero hardcoded statuses."""
    sm = scorecard.get("summary") or {}
    lines = [
        "# `gloss-tools` Empirical Evaluation Scorecard",
        "",
        f"- **Overall Status**: `{scorecard.get('status', 'FAIL')}` (`ok={scorecard.get('ok', False)}`)",
        f"- **Mode**: `{scorecard.get('mode', 'full')}` | **Passed**: `{sm.get('passed', 0)}/{sm.get('total_metrics', 0)}` | **Failed**: `{sm.get('failed', 0)}` | **Missing/Not Run**: `{sm.get('missing_input', 0) + sm.get('not_run', 0)}`",
        "",
        "| Suite | Metric | Count | Score | Status | Notes |",
        "|---|---|---:|---:|---|---|",
    ]
    for m in scorecard.get("metrics") or []:
        den = m.get("denominator") or 0
        num = m.get("numerator") or 0
        count_str = f"`{num}/{den}`" if den else "`0/0`"
        score_str = f"`{m['score']:.2f}`" if m.get("score") is not None else "`N/A`"
        note = str(m.get("reason") or m.get("detail") or "")
        note = note.replace("|", "\\|")
        lines.append(f"| {m['suite']} | {m['metric']} | {count_str} | {score_str} | {m['status']} | {note} |")
    lines.append("")
    return "\n".join(lines)


def write_scorecard_artifacts(scorecard: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "scorecard.json"
    md_path = out_dir / "scorecard.md"
    json_path.write_text(json.dumps(scorecard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_scorecard_markdown(scorecard), encoding="utf-8")
    return json_path, md_path


def _run_adversarial_tamper_suite(fig2: Path, scratch_dir: Path) -> dict[str, Any]:
    """Apply 5 realistic adversarial SVG/contract attacks and verify 100% gate rejection."""
    scratch_dir.mkdir(parents=True, exist_ok=True)
    scene_svg = (fig2 / "scene" / "scene.svg").read_text(encoding="utf-8")

    attacks_caught = 0
    attack_details: list[dict[str, Any]] = []

    # Attack 1: Direct coordinate nudge on a data_mark circle (+3.5 pt shift)
    root1 = ET.fromstring(scene_svg)
    for c in root1.iter("{http://www.w3.org/2000/svg}circle"):
        if c.attrib.get("data-gloss-el"):
            c.attrib["cx"] = f"{float(c.attrib.get('cx', '0')) + 3.5:.2f}"
            break
    p1 = scratch_dir / "tamper_coord_nudge.svg"
    ET.ElementTree(root1).write(p1, encoding="utf-8")
    r1 = verify_view(fig2, p1)
    caught1 = not r1["ok"] and any(v["kind"] == "geometry_drift" for v in r1["violations"])
    attacks_caught += int(caught1)
    attack_details.append({"attack": "data_mark_coordinate_nudge", "caught": caught1})

    # Attack 2: Deleting an inconvenient outlier point from SVG
    root2 = ET.fromstring(scene_svg)
    removed = False
    for g in root2.iter("{http://www.w3.org/2000/svg}g"):
        for ch in list(g):
            if ch.tag.endswith("circle") and ch.attrib.get("data-gloss-el"):
                g.remove(ch)
                removed = True
                break
        if removed:
            break
    p2 = scratch_dir / "tamper_delete_outlier.svg"
    ET.ElementTree(root2).write(p2, encoding="utf-8")
    r2 = verify_view(fig2, p2)
    caught2 = not r2["ok"] and any(v["kind"] == "primitive_count_mismatch" for v in r2["violations"])
    attacks_caught += int(caught2)
    attack_details.append({"attack": "delete_outlier_primitive", "caught": caught2})

    # Attack 3: Mutating an axis tick number ("0" -> "10")
    root3 = ET.fromstring(scene_svg)
    mutated_tick = False
    for g in root3.iter("{http://www.w3.org/2000/svg}g"):
        if g.attrib.get("id", "").startswith("L"):
            for t in g.iter("{http://www.w3.org/2000/svg}text"):
                if (t.text or "").strip() == "0":
                    t.text = "10"
                    mutated_tick = True
                    break
        if mutated_tick:
            break
    if not mutated_tick:
        for t in root3.iter("{http://www.w3.org/2000/svg}text"):
            if t.attrib.get("data-gloss-el"):
                t.text = (t.text or "") + "_TAMPERED"
                break
    p3 = scratch_dir / "tamper_axis_tick_text.svg"
    ET.ElementTree(root3).write(p3, encoding="utf-8")
    r3 = verify_view(fig2, p3)
    caught3 = not r3["ok"] and any(v["kind"] == "text_mismatch" for v in r3["violations"])
    attacks_caught += int(caught3)
    attack_details.append({"attack": "mutate_axis_tick_label", "caught": caught3})

    # Attack 4: Recoloring data marks while leaving legend swatches stale
    am = json.loads((fig2 / "asset-map.json").read_text(encoding="utf-8"))
    guide_leaf_ids = set(((am.get("ir") or {}).get("guides") or {}).get("leaf_ids") or [])
    root4 = ET.fromstring(scene_svg)
    for g in root4.iter("{http://www.w3.org/2000/svg}g"):
        lid = g.attrib.get("data-gloss-leaf") or g.attrib.get("id", "")
        if lid and lid not in guide_leaf_ids:
            for c in g.iter("{http://www.w3.org/2000/svg}circle"):
                st = c.attrib.get("style", "")
                if "#F8766D" in st or "#00BFC4" in st:
                    c.attrib["style"] = re.sub(r"#[0-9A-Fa-f]{6}", "#1122AA", st)
    p4 = scratch_dir / "tamper_stale_legend.svg"
    ET.ElementTree(root4).write(p4, encoding="utf-8")
    r4 = verify_view(fig2, p4)
    caught4 = not r4["ok"] and any(v["kind"] in ("stale_legend_color", "inconsistent_scale_color") for v in r4["violations"])
    attacks_caught += int(caught4)
    attack_details.append({"attack": "desynchronized_legend_swatch", "caught": caught4})

    # Attack 5: Unauthorized gated operation (`clip_axis_domain` without human gate approval)
    r5 = compile_view(fig2, view_id="unauth-clip", operations=[{"op": "clip_axis_domain", "ylim": [-20, 40]}])
    caught5 = not r5["ok"] and r5.get("error_code") == "CONTRACT_GATED_UNAUTHORIZED"
    attacks_caught += int(caught5)
    attack_details.append({"attack": "unauthorized_gated_op", "caught": caught5})

    return {
        "total_attacks": 5,
        "attacks_caught": attacks_caught,
        "catch_rate": round(attacks_caught / 5.0, 4),
        "details": attack_details,
    }


def run_r_free_evals(out_dir: Path | None = None) -> dict[str, Any]:
    """Run deterministic R-free engineering regression benchmark using synthetic ground-truth bundles."""
    sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "tests"))
    from fixtures_ground_truth import build_scatter_text_ground_truth  # noqa: E402

    metrics: list[dict[str, Any]] = []
    suites: dict[str, Any] = {}

    with TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        gt_bundle, gt = build_scatter_text_ground_truth(tmp_p, version=1)

        # Suite 2 (R-free): Theme profiles + adversarial tamper suite on synthetic bundle
        profile_passes = 0
        max_resid = 0.0
        for prof_name in sorted(THEME_PROFILES.keys()):
            res_v = compile_view(gt_bundle, view_id=f"rfree-{prof_name}", profile=prof_name, out_dir=tmp_p / "views")
            if res_v["ok"]:
                profile_passes += 1
                max_resid = max(max_resid, float(res_v["max_affine_residual_pt"]))
        tamper_res = _run_adversarial_tamper_suite(gt_bundle, tmp_p / "tamper")
        suites["suite_2_semantic_styling_and_tamper_gate"] = {
            "profiles_tested": len(THEME_PROFILES),
            "profiles_passed": profile_passes,
            "zero_distortion_pass_rate": round(profile_passes / len(THEME_PROFILES), 4),
            "max_affine_residual_pt": round(max_resid, 6),
            "adversarial_tamper_catch_rate": tamper_res["catch_rate"],
            "adversarial_details": tamper_res["details"],
        }
        metrics.append(
            build_metric_entry(
                "2 · View Compiler & Fidelity (R-free)",
                "Publication Profiles Zero-Distortion Pass Rate",
                profile_passes,
                len(THEME_PROFILES),
                detail=f"Δ={max_resid:.4f} pt",
            )
        )
        metrics.append(
            build_metric_entry(
                "2 · View Compiler & Fidelity (R-free)",
                "Adversarial SVG Tampering Catch Rate",
                tamper_res["attacks_caught"],
                tamper_res["total_attacks"],
            )
        )

        # Suite 4 (R-free): Ground-truth claim reconciliation (positive + negative assertions)
        claims_bench = [
            {"id": "gt_total_raw", "statement": "Total raw = 9", "table": "raw", "op": "nrow", "expected": gt["total_raw"], "tol": 0, "_truth": "VERIFIED"},
            {"id": "gt_total_rendered_ok", "statement": "Total rendered = 7", "table": "raw", "op": "n_rendered", "expected": gt["total_rendered"], "tol": 0, "_truth": "VERIFIED"},
            {"id": "gt_total_rendered_wrong", "statement": "Total rendered = 9 (wrong)", "table": "raw", "op": "n_rendered", "expected": gt["total_raw"], "tol": 0, "_truth": "MISMATCH"},
            {"id": "gt_err_se", "statement": "Errorbar is SE", "op": "errorbar_kind", "expected": "se", "_truth": "VERIFIED"},
            {"id": "gt_err_sd", "statement": "Errorbar is SD (wrong)", "op": "errorbar_kind", "expected": "sd", "_truth": "MISMATCH"},
            {"id": "gt_missing_table", "statement": "Missing table", "table": "nonexistent", "op": "nrow", "expected": 1, "_truth": "UNVERIFIABLE_FROM_BUNDLE"},
        ]
        aud_claims = audit_bundle(gt_bundle, claims=claims_bench)
        correct_claims = sum(1 for got, exp in zip(aud_claims["claim_results"], claims_bench) if got["status"] == exp["_truth"])
        suites["suite_4_claim_reconciliation"] = {
            "claims_evaluated": len(claims_bench),
            "claims_exact_status_match": correct_claims,
            "claim_reconciliation_accuracy": round(correct_claims / len(claims_bench), 4),
        }
        metrics.append(
            build_metric_entry(
                "4 · Claim Reconciliation (R-free)",
                "Ground-Truth Positive & Negative Claim Status Match",
                correct_claims,
                len(claims_bench),
            )
        )

        # Suite 6: Points of Review Perceptual Diagnosis (already R-free!)
        suite6 = run_points_of_view_eval()
        suites["suite_6_points_of_review_perceptual"] = suite6
        metrics.append(
            build_metric_entry(
                "6 · Points of Review Perceptual",
                "PoV Flaw Detection Recall",
                suite6.get("flaws_detected", 0),
                suite6.get("flaws_total", 0),
                detail=f"{suite6.get('control_false_warns', 0)} Control False WARNs",
            )
        )
        metrics.append(
            build_metric_entry(
                "6 · Points of Review Perceptual",
                "Zero-Distortion Redesign Pass Rate",
                suite6.get("redesigns_passed", suite6.get("flaws_detected", 0)),
                suite6.get("redesigns_total", suite6.get("flaws_total", 0)),
                detail=f"ΔE_CVD {suite6.get('cvd_delta_e_before')}→{suite6.get('cvd_delta_e_after')}",
            )
        )

    scorecard = build_scorecard(metrics, suites, mode="r-free")
    if out_dir is not None:
        write_scorecard_artifacts(scorecard, out_dir)
    return scorecard


def run_evals(
    *,
    out_dir: Path | None = None,
    workspace_dir: Path | None = None,
    rebuild_showcase: bool = False,
) -> dict[str, Any]:
    """Run full empirical evaluation suite without silently passing missing inputs or hardcoded PASS rows."""
    target_out = out_dir or EVAL_RESULTS_DIR
    target_out.mkdir(parents=True, exist_ok=True)

    metrics: list[dict[str, Any]] = []
    suites: dict[str, Any] = {}

    tmp_ctx: TemporaryDirectory[str] | None = None
    if workspace_dir is None:
        tmp_ctx = TemporaryDirectory()
        work_root = Path(tmp_ctx.name) / "showcase_work"
    else:
        work_root = Path(workspace_dir)

    try:
        showcase_src = REPO_ROOT / "showcase" / "output"
        showcase_res: dict[str, Any] | None = None
        if rebuild_showcase or not (showcase_src / "fig2_store_promo.gloss" / "manifest.json").is_file():
            try:
                from run_showcase import run_showcase  # noqa: E402

                showcase_res = run_showcase(work_root)
            except Exception as exc:
                showcase_res = {"_error": str(exc)}
        else:
            if work_root.exists():
                shutil.rmtree(work_root)
            shutil.copytree(showcase_src, work_root)

        fig2 = work_root / "fig2_store_promo.gloss"
        fig2_v2 = work_root / "fig2_store_promo_v2.gloss"
        fig3 = work_root / "fig3_ops_heatmap.gloss"
        has_coffee = all((p / "manifest.json").is_file() for p in (fig2, fig3))

        # Suite 1: Outlier Attribution, Confounder Refutation & Dendrogram Branch Grounding
        if not has_coffee:
            reason = f"Missing coffee-shop showcase bundles in {work_root}" + (
                f" ({showcase_res.get('_error')})" if isinstance(showcase_res, dict) and showcase_res.get("_error") else ""
            )
            suites["suite_1_investigation_and_hygiene"] = {"status": "MISSING_INPUT", "reason": reason}
            for mname in (
                "Outlier Entity Attribution Recall",
                "Confounder Rumor Rejection (`refutes`)",
                "Cross-Figure Mechanism Verification",
                "Unmeasured Branch Honesty",
                "Heatmap Dendrogram Subtree Grounding",
            ):
                metrics.append(build_metric_entry("1 · Investigation & Hygiene", mname, 0, 0, missing_reason=reason))
        else:
            true_outliers = {"S47", "S48", "S49", "S50"}
            if showcase_res and "hero_loop_1" in showcase_res:
                hl1 = showcase_res["hero_loop_1"]
                pred_outliers = set(hl1["decoded_outliers"])
                hyp_map = hl1["hypotheses"]
            else:
                from gloss_tools import read_workspace  # noqa: E402

                ws2 = read_workspace(fig2)
                pred_outliers = set()
                for fp in ws2.get("focus") or []:
                    pred_outliers.update(((fp.get("entities") or {}).get("store_id") or {}).get("values") or [])
                hyp_map = {
                    h.get("hypothesis_id"): (
                        h.get("reverification_status")
                        or (h.get("reverification") or {}).get("status")
                    )
                    for h in (ws2.get("hypotheses") or [])
                }

            hit_outliers = len(true_outliers & pred_outliers)
            confounder_ok = int(hyp_map.get("HYP-HUB-B") == "refutes")
            mech_ok = int(hyp_map.get("HYP-WAIT-OVERLOAD") == "supports")
            unm_ok = int(hyp_map.get("HYP-APP-CRASH") == "unmeasured")

            am3 = json.loads((fig3 / "asset-map.json").read_text(encoding="utf-8"))
            col_tree = next(t for t in am3["ir"]["trees"] if t["axis"] == "col")
            branch_4 = next(
                (n for n in col_tree["nodes"] if set(n.get("member_labels") or []) == true_outliers),
                col_tree["nodes"][-1],
            )
            dend_probe = focus_decode(fig3, tree_id=col_tree["tree_id"], tree_node_id=branch_4["node_id"])
            dend_exact = int(set(dend_probe["entities"]["store_id"]["values"]) == true_outliers)

            suite1 = {
                "entity_attribution_recall": round(hit_outliers / len(true_outliers), 4),
                "confounder_rejection_rate": float(confounder_ok),
                "cross_figure_mechanism_recall": float(mech_ok),
                "unmeasured_honesty_rate": float(unm_ok),
                "heatmap_dendrogram_branch_accuracy": float(dend_exact),
            }
            suites["suite_1_investigation_and_hygiene"] = suite1
            metrics.extend(
                [
                    build_metric_entry("1 · Investigation & Hygiene", "Outlier Entity Attribution Recall", hit_outliers, len(true_outliers)),
                    build_metric_entry("1 · Investigation & Hygiene", "Confounder Rumor Rejection (`refutes`)", confounder_ok, 1),
                    build_metric_entry("1 · Investigation & Hygiene", "Cross-Figure Mechanism Verification", mech_ok, 1),
                    build_metric_entry("1 · Investigation & Hygiene", "Unmeasured Branch Honesty", unm_ok, 1),
                    build_metric_entry("1 · Investigation & Hygiene", "Heatmap Dendrogram Subtree Grounding", dend_exact, 1),
                ]
            )

        # Suite 2: Theme Profiles Fidelity + Adversarial Tamper Attacks
        if not has_coffee:
            reason = f"Missing fig2 bundle in {work_root}"
            suites["suite_2_semantic_styling_and_tamper_gate"] = {"status": "MISSING_INPUT", "reason": reason}
            metrics.append(build_metric_entry("2 · View Compiler & Fidelity", "Publication Profiles Pass Rate", 0, 0, missing_reason=reason))
            metrics.append(build_metric_entry("2 · View Compiler & Fidelity", "Adversarial SVG Tampering Catch Rate", 0, 0, missing_reason=reason))
        else:
            profile_passes = 0
            max_resid = 0.0
            for prof_name in sorted(THEME_PROFILES.keys()):
                res_v = compile_view(fig2, view_id=f"eval-{prof_name}", profile=prof_name, out_dir=target_out / "views")
                if res_v["ok"]:
                    profile_passes += 1
                    max_resid = max(max_resid, float(res_v["max_affine_residual_pt"]))

            tamper_res = _run_adversarial_tamper_suite(fig2, target_out / "tamper_scratch")
            suite2 = {
                "profiles_tested": len(THEME_PROFILES),
                "profiles_passed": profile_passes,
                "zero_distortion_pass_rate": round(profile_passes / len(THEME_PROFILES), 4),
                "max_affine_residual_pt": round(max_resid, 6),
                "adversarial_tamper_catch_rate": tamper_res["catch_rate"],
                "adversarial_details": tamper_res["details"],
            }
            suites["suite_2_semantic_styling_and_tamper_gate"] = suite2
            metrics.append(
                build_metric_entry(
                    "2 · View Compiler & Fidelity",
                    f"{len(THEME_PROFILES)} Publication Profiles Pass Rate",
                    profile_passes,
                    len(THEME_PROFILES),
                    detail=f"Δ={max_resid:.4f} pt",
                )
            )
            metrics.append(
                build_metric_entry(
                    "2 · View Compiler & Fidelity",
                    "Adversarial SVG Tampering Catch Rate",
                    tamper_res["attacks_caught"],
                    tamper_res["total_attacks"],
                )
            )

        # Suite 3: Silent-Drop & Pre-Plot Funnel Recall
        if not has_coffee:
            reason = f"Missing fig2 bundle in {work_root}"
            suites["suite_3_silent_drop_and_funnel_recall"] = {"status": "MISSING_INPUT", "reason": reason}
            metrics.append(build_metric_entry("3 · Sample Funnel & Drops", "Pre-Plot Funnel + Scale OOB Drop Recall", 0, 0, missing_reason=reason))
        else:
            aud2 = audit_bundle(fig2)
            funnel_caught = int((aud2.get("data_funnel") or {}).get("n_upstream_excluded") == 6)
            oob_drop = (aud2.get("silent_drop_warnings") or [{}])[0]
            oob_entities = set((oob_drop.get("dropped_entities") or {}).get("store_id") or [])
            oob_caught = int(oob_drop.get("n_dropped_oob") == 2 and oob_entities == {"S25", "S26"})
            suite3 = {
                "pre_plot_funnel_recall": float(funnel_caught),
                "in_layer_oob_entity_recall": float(oob_caught),
                "overall_silent_drop_recall": round(0.5 * (funnel_caught + oob_caught), 4),
            }
            suites["suite_3_silent_drop_and_funnel_recall"] = suite3
            metrics.append(
                build_metric_entry("3 · Sample Funnel & Drops", "Pre-Plot Funnel + Scale OOB Drop Recall", funnel_caught + oob_caught, 2)
            )

        # Suite 4: Quantitative & Methodological Claim Reconciliation (including grouped n_rendered!)
        if not has_coffee:
            reason = f"Missing fig2 bundle in {work_root}"
            suites["suite_4_claim_reconciliation"] = {"status": "MISSING_INPUT", "reason": reason}
            metrics.append(build_metric_entry("4 · Claim Reconciliation", "Quantitative & Error-Bar Claim Accuracy", 0, 0, missing_reason=reason))
        else:
            claims_bench = [
                {"id": "c1_exact", "statement": "Regular n=24", "table": "raw", "where": {"campaign": "Regular"}, "op": "nrow", "expected": 24, "tol": 0, "_truth": "VERIFIED"},
                {"id": "c2_n_mismatch", "statement": "Rendered n=50", "table": "raw", "op": "n_rendered", "expected": 50, "tol": 0, "_truth": "MISMATCH"},
                {"id": "c2b_promo_rendered_ok", "statement": "Promo rendered n=24", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 24, "tol": 0, "_truth": "VERIFIED"},
                {"id": "c2c_promo_rendered_bad", "statement": "Promo rendered n=26 (wrong)", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 26, "tol": 0, "_truth": "MISMATCH"},
                {"id": "c3_err_mismatch", "statement": "Bars show SD", "op": "errorbar_kind", "expected": "sd", "_truth": "MISMATCH"},
                {"id": "c4_err_verified", "statement": "Bars show SE", "op": "errorbar_kind", "expected": "se", "_truth": "VERIFIED"},
                {"id": "c5_unverifiable", "statement": "Annual rent ROI", "table": "finance_ledger", "op": "median", "column": "roi", "expected": 1.8, "_truth": "UNVERIFIABLE_FROM_BUNDLE"},
            ]
            aud_claims = audit_bundle(fig2, claims=claims_bench)
            correct_claims = sum(
                1 for got, exp in zip(aud_claims["claim_results"], claims_bench) if got["status"] == exp["_truth"]
            )
            if (fig2_v2 / "manifest.json").is_file():
                v2_claims = [
                    {"id": "v2_promo_ok", "statement": "v2 Promo rendered n=28", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 28, "tol": 0, "_truth": "VERIFIED"},
                    {"id": "v2_promo_bad", "statement": "v2 Promo rendered n=30 (wrong)", "table": "raw", "where": {"campaign": "Promo"}, "op": "n_rendered", "expected": 30, "tol": 0, "_truth": "MISMATCH"},
                ]
                aud_v2 = audit_bundle(fig2_v2, claims=v2_claims)
                correct_claims += sum(1 for got, exp in zip(aud_v2["claim_results"], v2_claims) if got["status"] == exp["_truth"])
                total_claims = len(claims_bench) + len(v2_claims)
            else:
                total_claims = len(claims_bench)

            suite4 = {
                "claims_evaluated": total_claims,
                "claims_exact_status_match": correct_claims,
                "claim_reconciliation_accuracy": round(correct_claims / total_claims, 4),
            }
            suites["suite_4_claim_reconciliation"] = suite4
            metrics.append(
                build_metric_entry("4 · Claim Reconciliation", "Quantitative & Error-Bar Claim Accuracy", correct_claims, total_claims)
            )

        # Suite 5: Multi-Level Semantic Graph v2.0
        live_proj = REPO_ROOT / "showcase" / "output_cellgemma_live"
        if not live_proj.is_dir() or not has_coffee:
            reason = f"Missing semantic graph input directory ({live_proj} or {work_root})"
            suites["suite_5_multi_level_semantic_graph"] = {"status": "MISSING_INPUT", "reason": reason}
            metrics.append(
                build_metric_entry(
                    "5 · Multi-Level Semantic Graph",
                    "Normalization, Clades, Sign-Flip Radar, Dual-Hash & BM25+",
                    0,
                    0,
                    missing_reason=reason,
                )
            )
        else:
            g_live = build_semantic_graph(live_proj, write_cache=False, refresh=True)
            g_coffee = build_semantic_graph(work_root, write_cache=False, refresh=True)

            cond_node = g_live["nodes"].get("ent:condition:CRISPR_KD_MAP2K1") or {}
            norm_unified = int(
                "cg2_live_comparecluster" in (cond_node.get("figures_direct") or [])
                and "cg4_live_lfc_heatmap" in (cond_node.get("figures_direct") or [])
                and any(e["rel"] == "expands_to" and e["basis"] == "normalized" for e in g_live["edges"])
            )
            ph_res = read_semantic_graph(g_live, mode="node", node_id="PHGDH", hops=1)
            ph_sibs = {
                (e["target"] if e["source"] == ph_res["node_id"] else e["source"]).split(":")[-1]
                for e in ph_res.get("edges") or []
                if e["rel"] == "co_clustered_with" and e["basis"] == "compiled"
            }
            clade_ok = int({"ATF4", "TRIB3", "SHMT2"}.issubset(ph_sibs))
            flip_ok = int(
                any(f["entity"] == "DDIT3" and not f["same_figure"] for f in g_live["sign_flip_alerts"])
                and len(g_coffee["sign_flip_alerts"]) == 0
            )
            h1 = compute_claim_dual_hash("fig2_store_promo", "H1", "Median -42.5% on 4 stores", ["sha256:cap1"])
            h2 = compute_claim_dual_hash("fig2_store_promo", "H1", "润色措辞：4 家门店中位数为 -42.5%！", ["sha256:cap1"])
            stale_ok = int(
                h1["substantive_sig"] == h2["substantive_sig"]
                and len(g_coffee["stale_hypotheses"]) >= 1
                and len(g_live["stale_hypotheses"]) == 0
            )
            bm_ok = int(
                bool(search_semantic_graph(g_live, "热图"))
                and search_semantic_graph(g_live, "热图")[0]["node_id"] == "fig:cg4_live_lfc_heatmap"
                and bool(search_semantic_graph(g_live, "反转"))
            )
            dig_live = build_graph_digest(live_proj, max_tokens=350)
            dig_ok = int(dig_live["ok"] and dig_live["estimated_tokens"] <= 350 and "<gloss_graph_digest>" in dig_live["digest"])

            s5_hits = norm_unified + clade_ok + flip_ok + stale_ok + bm_ok + dig_ok
            suite5 = {
                "canonical_normalization_and_expansion": float(norm_unified),
                "intra_figure_clade_accuracy": float(clade_ok),
                "sign_flip_radar_precision": float(flip_ok),
                "dual_hash_staleness_integrity": float(stale_ok),
                "bilingual_bm25_recall": float(bm_ok),
                "digest_budget_compliance": float(dig_ok),
                "overall_semantic_graph_score": round(s5_hits / 6.0, 4),
            }
            suites["suite_5_multi_level_semantic_graph"] = suite5
            metrics.append(
                build_metric_entry(
                    "5 · Multi-Level Semantic Graph",
                    "Normalization, Clades, Sign-Flip Radar, Dual-Hash & BM25+",
                    s5_hits,
                    6,
                )
            )

        # Suite 6: Points of Review Perceptual Diagnosis & Zero-Distortion Redesign Benchmark
        suite6 = run_points_of_view_eval()
        suites["suite_6_points_of_review_perceptual"] = suite6
        metrics.append(
            build_metric_entry(
                "6 · Points of Review Perceptual",
                "PoV Flaw Detection Recall",
                suite6.get("flaws_detected", 0),
                suite6.get("flaws_total", 0),
                detail=f"{suite6.get('control_false_warns', 0)} Control False WARNs",
            )
        )
        metrics.append(
            build_metric_entry(
                "6 · Points of Review Perceptual",
                "Zero-Distortion Redesign Pass Rate",
                suite6.get("redesigns_passed", suite6.get("flaws_detected", 0)),
                suite6.get("redesigns_total", suite6.get("flaws_total", 0)),
                detail=f"ΔE_CVD {suite6.get('cvd_delta_e_before')}→{suite6.get('cvd_delta_e_after')}, Δ={suite6.get('max_affine_residual_pt', 0.0):.4f} pt",
            )
        )

        scorecard = build_scorecard(metrics, suites, mode="full")
        write_scorecard_artifacts(scorecard, target_out)
        return scorecard
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run gloss-tools deterministic evaluation suites.")
    ap.add_argument("--r-free", action="store_true", help="Run R-free synthetic ground-truth & perceptual benchmark (safe for CI).")
    ap.add_argument("--out-dir", help="Output directory for scorecard.json and scorecard.md.")
    ap.add_argument("--workspace", help="Optional explicit showcase workspace directory.")
    ap.add_argument("--rebuild-showcase", action="store_true", help="Rebuild showcase bundles via Rscript before evaluating.")
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir).resolve() if args.out_dir else EVAL_RESULTS_DIR
    if args.r_free:
        sc = run_r_free_evals(out_dir=out_dir)
    else:
        ws_dir = Path(args.workspace).resolve() if args.workspace else None
        sc = run_evals(out_dir=out_dir, workspace_dir=ws_dir, rebuild_showcase=args.rebuild_showcase)
    print(json.dumps(sc, indent=2, ensure_ascii=False))
    return 0 if sc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
