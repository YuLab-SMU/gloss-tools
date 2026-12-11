#!/usr/bin/env python3
"""Controlled Closed-Loop Refinement Benchmark (`evals/eval_closed_loop_refinement.py`).

Evaluates the `gloss` DomainPlugin microkernel + FeedbackPacket + ConvergenceReceipt loop
across all 3 real public-data showcase spaces:
  1. Perturb-seq (Norman 2019 GSE133344 real barcodes & guide_identity)
  2. High-Resolution Spatial Transcriptomics (Oliveira et al. Human Colon Cancer Visium HD)
  3. Phylogenetics (`ggtree` · TempEst `ice_viruses.fasta`, 52 H1N1 isolates)

Measures:
  - Domain Trap Interception Recall (vs 0% for naive compliance-only single-shot pipelines)
  - Human Priority Override Compliance (preserving 1977 frozen clade & blocking off-target hits)
  - Epistemic False-Hit Refutation Accuracy (`REFUTES` vs `SUPPORTS`)
  - Cross-Generation Convergence & Data-Funnel Disclosure Rate
  - Scale & Storage Guardrail Compliance (`.gloss-project.json < 500 KB`, polygon sidecar hits)
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))

from gloss_tools import (
    audit_bundle,
    compile_feedback_packet,
    evaluate_convergence,
    focus_decode,
    load_bundle,
    read_workspace,
)

RESULTS_DIR = REPO_ROOT / "evals" / "results"


def _eval_perturb_space() -> dict[str, Any]:
    sdir = REPO_ROOT / "showcase" / "output_perturb_loop"
    b1 = sdir / "pt1_raw_umap.gloss"
    b2 = sdir / "pt2_mixscape_cleaned.gloss"
    b3 = sdir / "pt3_epistasis_heatmap.gloss"
    b4 = sdir / "pt4_guide_validated_final.gloss"

    # Baseline generic audit (compliance-only) vs domain closed-loop feedback
    aud1 = audit_bundle(b1)
    fb1 = compile_feedback_packet(b1, save=False)
    fb3 = compile_feedback_packet(b3, save=False)
    fb4 = compile_feedback_packet(b4, save=False)
    conv12 = evaluate_convergence(b1, b2, save=False)
    conv34 = evaluate_convergence(b3, b4, save=False)
    ws3 = read_workspace(b3)
    hyps3 = {h["hypothesis_id"]: h["reverification_status"] for h in ws3.get("hypotheses") or []}

    expected_traps = {
        "ESCAPER_CELLS_DETECTED",
        "CELL_CYCLE_CONFOUNDING",
        "LOW_CELL_COUNT_PERTURB",
        "SINGLE_GUIDE_BIAS",
        "NON_ADDITIVE_SYNERGY",
    }
    caught = {f["code"] for f in fb1["findings"]} | {f["code"] for f in fb3["findings"]}
    proj_bytes = (sdir / ".gloss-project.json").stat().st_size

    return {
        "domain": "perturbation",
        "baseline_generic_audit_status_v1": aud1["gate_status"],
        "traps_expected": sorted(expected_traps),
        "traps_caught": sorted(expected_traps & caught),
        "trap_recall": round(len(expected_traps & caught) / len(expected_traps), 4),
        "false_hit_refuted": hyps3.get("HYP-IGDCC3-SYNERGY") == "refutes",
        "true_synergy_supported": hyps3.get("HYP-CEBPE-RUNX1T1") == "supports",
        "r1_to_r2_resolved": conv12["resolved_codes"],
        "final_converged": conv34["convergence_status"] == "CONVERGED" and len(fb4["findings"]) == 0,
        "funnel_disclosed": bool(conv12["funnel_disclosure_ok"] and conv34["funnel_disclosure_ok"]),
        "project_json_bytes": proj_bytes,
        "scale_guardrail_pass": proj_bytes < 500_000,
    }


def _eval_spatial_space() -> dict[str, Any]:
    sdir = REPO_ROOT / "showcase" / "output_visium_hd_loop"
    b1 = sdir / "sp1_raw_clusters_8um.gloss"
    b2 = sdir / "sp2_spatial_domains_8um.gloss"
    b3 = sdir / "sp3_cell_polygons_deconv.gloss"
    b4 = sdir / "sp4_spatial_perm_final.gloss"

    aud1 = audit_bundle(b1)
    fb1 = compile_feedback_packet(b1, save=False)
    fb2 = compile_feedback_packet(b2, save=False)
    fb4 = compile_feedback_packet(b4, save=False)
    conv12 = evaluate_convergence(b1, b2, save=False)
    conv23 = evaluate_convergence(b2, b3, save=False)
    conv34 = evaluate_convergence(b3, b4, save=False)
    ws3 = read_workspace(b3)
    hyps3 = {h["hypothesis_id"]: h["reverification_status"] for h in ws3.get("hypotheses") or []}
    probe = focus_decode(b3, box=[160.0, 140.0, 260.0, 220.0])

    expected_traps = {
        "SPATIAL_FRAGMENTATION",
        "EDGE_UMI_ARTIFACT",
        "BOUNDARY_MIXED_SIGNAL",
        "SPATIAL_AUTOCORRELATION_BIAS",
    }
    caught = {f["code"] for f in fb1["findings"]} | {f["code"] for f in fb2["findings"]}
    proj_bytes = (sdir / ".gloss-project.json").stat().st_size

    return {
        "domain": "spatial",
        "baseline_generic_audit_status_v1": aud1["gate_status"],
        "traps_expected": sorted(expected_traps),
        "traps_caught": sorted(expected_traps & caught),
        "trap_recall": round(len(expected_traps & caught) / len(expected_traps), 4),
        "fake_hybrid_cell_refuted": hyps3.get("HYP-BOUNDARY-HYBRID-CELL") == "refutes",
        "polygon_sidecar_probing_ok": bool(
            probe.get("ok") and probe["targets"][0]["resolved_via"] == "polygon_grid_sidecar"
        ),
        "spatial_bridge_mapped_bins": (
            probe["context_summary"]["spatial_bridge"]["entity_bridges"][0]["n_mapped_sources"]
            if probe.get("context_summary", {}).get("spatial_bridge")
            else 0
        ),
        "purity_gain_r1_to_r2": (conv12["metric_deltas"].get("spatial.mean_neighborhood_purity") or {}).get("delta"),
        "r2_to_r3_resolved": conv23["resolved_codes"],
        "final_converged": conv34["convergence_status"] == "CONVERGED" and len(fb4["findings"]) == 0,
        "funnel_disclosed": bool(conv12["funnel_disclosure_ok"] and conv23["funnel_disclosure_ok"]),
        "project_json_bytes": proj_bytes,
        "scale_guardrail_pass": proj_bytes < 500_000,
    }


def _eval_phylogeny_space() -> dict[str, Any]:
    sdir = REPO_ROOT / "showcase" / "output_phylogeny_loop"
    b1 = sdir / "p1_ice_raw_ml.gloss"
    b2 = sdir / "p2_ice_cleaned_rtt.gloss"
    b3 = sdir / "p3_ice_piecewise_clock.gloss"

    aud1 = audit_bundle(b1)
    # Read persisted FB-001 (compiled while human comment C1 was open) to verify human_priority_override
    ws1 = read_workspace(b1)
    fb1_saved = ws1.get("latest_feedback") or compile_feedback_packet(b1, save=False)
    fb3 = compile_feedback_packet(b3, save=False)
    conv12 = evaluate_convergence(b1, b2, save=False)
    conv23 = evaluate_convergence(b2, b3, save=False)
    ws3 = read_workspace(b3)
    hyps3 = {h["hypothesis_id"]: h["reverification_status"] for h in ws3.get("hypotheses") or []}
    r3_stats = json.loads((sdir / "_round3_clock_stats.json").read_text(encoding="utf-8"))

    expected_traps = {
        "UNROOTED_OR_OUTGROUP_MISPLACED",
        "CLOCK_OUTLIER",
        "CLADE_CLOCK_SHIFT",
        "TRAIT_NON_MONOPHYLETIC",
    }
    caught = {f["code"] for f in fb1_saved.get("findings") or []}
    override_honored = any(f.get("human_priority_override") for f in (fb1_saved.get("findings") or []))
    proj_bytes = (sdir / ".gloss-project.json").stat().st_size

    return {
        "domain": "phylogeny",
        "baseline_generic_audit_status_v1": aud1["gate_status"],
        "traps_expected": sorted(expected_traps),
        "traps_caught": sorted(expected_traps & caught),
        "trap_recall": round(len(expected_traps & caught) / len(expected_traps), 4),
        "human_priority_override_honored": override_honored,
        "frozen_stasis_hypothesis_supported": hyps3.get("HYP-1977-FROZEN-STASIS") == "supports",
        "clock_r2_single_to_piecewise": [r3_stats["r2_single"], r3_stats["r2_piecewise"]],
        "estimated_stasis_years": r3_stats["stasis_years"],
        "r1_to_r2_resolved": conv12["resolved_codes"],
        "final_converged": conv23["convergence_status"] == "CONVERGED" and len(fb3["findings"]) == 0,
        "funnel_disclosed": bool(conv12["funnel_disclosure_ok"]),
        "project_json_bytes": proj_bytes,
        "scale_guardrail_pass": proj_bytes < 500_000,
    }


def run_closed_loop_evals() -> dict[str, Any]:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    r_pert = _eval_perturb_space()
    r_spat = _eval_spatial_space()
    r_phyl = _eval_phylogeny_space()

    domains = [r_pert, r_spat, r_phyl]
    total_expected = sum(len(d["traps_expected"]) for d in domains)
    total_caught = sum(len(d["traps_caught"]) for d in domains)
    all_converged = all(d["final_converged"] for d in domains)
    all_scale_ok = all(d["scale_guardrail_pass"] for d in domains)
    all_funnel_ok = all(d["funnel_disclosed"] for d in domains)

    report = {
        "format": "gloss-closed-loop-eval-report",
        "version": "1.0.0",
        "overall": {
            "n_domains_evaluated": len(domains),
            "total_domain_traps": total_expected,
            "traps_intercepted": total_caught,
            "trap_interception_recall": round(total_caught / max(1, total_expected), 4),
            "baseline_compliance_audit_blind_pass_count": sum(
                1 for d in domains if d["baseline_generic_audit_status_v1"] == "PASS"
            ),
            "all_domains_converged": all_converged,
            "all_funnels_disclosed": all_funnel_ok,
            "all_scale_guardrails_passed": all_scale_ok,
        },
        "domains": {
            "perturbation": r_pert,
            "spatial": r_spat,
            "phylogeny": r_phyl,
        },
    }
    out_p = RESULTS_DIR / "closed_loop_eval_report.json"
    out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return report


if __name__ == "__main__":
    run_closed_loop_evals()
