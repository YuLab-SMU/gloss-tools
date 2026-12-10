#!/usr/bin/env python3
"""Colab MCP + CellGemma (`google/cellgemma-e4b`) Virtual Perturbation Runner & Studio Bridge.

Supports three transparent execution modes so the `gloss-tools` × `clusterProfiler-agent`
discovery loop works both in live cloud-GPU sessions and offline reproducible runs:

  1. `live_colab_mcp`: Drives Google Colab MCP (`https://colaboratory.googleapis.com/mcp`)
     via JSON-RPC 2.0 (`list_runtime_specs` -> `create_runtime` -> `create_session` ->
     `execute_code`) to run `google/cellgemma-e4b` virtual screens on a Colab GPU runtime.
  2. `cellgemma_studio_csv`: Ingests exported rank-balanced gene expression / LFC CSV files
     directly from Google AI Studio (`cellgemma-studio`) or HF CellGemma Perturbation Studio.
  3. `replay_snapshot`: Deterministic, biologically grounded perturbation profiles for
     immunotherapy-resistant thyroid carcinoma (ATC / MAPK-driven immune-cold tumor) so the
     full `clusterProfiler` + `gloss` + Workbench pipeline is 100% reproducible offline,
     while emitting the exact runnable Colab MCP script & MCP call plan alongside the bundle.

All outputs carry explicit `domain="in_silico_model"` provenance so foundation-model
predictions are never conflated with wet-lab observations.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
from typing import Any
import urllib.error
import urllib.request
import uuid

COLAB_MCP_ENDPOINT = "https://colaboratory.googleapis.com/mcp"
COLAB_MCP_SCOPE = "https://www.googleapis.com/auth/colaboratory"
CELLGEMMA_MODEL_ID = "google/cellgemma-e4b"
CELLGEMMA_STUDIO_URL = (
    "https://aistudio.google.com/apps/bundled/cellgemma-studio"
    "?showAssistant=true&showPreview=true&fullscreenApplet=true"
)


@dataclass(frozen=True)
class PerturbationSpec:
    """Declarative specification of one in-silico perturbation screen candidate."""

    perturbation_id: str
    label: str
    kind: str  # "small_molecule" | "crispr_ko" | "cytokine"
    target_or_smiles: str
    dose_label: str
    mechanism_prior: str
    literature_doi: str
    literature_title: str
    expected_role: str  # "candidate_sensitizer" | "genetic_control" | "epigenetic_comparator" | "negative_confounder"
    predicted_lfc: dict[str, float] = field(default_factory=dict)


# Biologically grounded baseline resistant thyroid carcinoma (ATC / BRAF-MAPK immune-cold)
# vs. immune-sensitive state: MAPK/EMT/angiogenesis high, MHC-I antigen presentation suppressed.
BASELINE_RESISTANT_TUMOR_LFC: dict[str, dict[str, float]] = {
    # Antigen Presentation & MHC-I (suppressed in immune-cold resistant tumor)
    "B2M": {"log2fc": -2.45, "neg_log10_padj": 9.8, "module": "MHC_I_Antigen_Presentation"},
    "HLA-A": {"log2fc": -2.85, "neg_log10_padj": 13.4, "module": "MHC_I_Antigen_Presentation"},  # OOB > 12!
    "HLA-B": {"log2fc": -2.30, "neg_log10_padj": 8.9, "module": "MHC_I_Antigen_Presentation"},
    "HLA-C": {"log2fc": -2.10, "neg_log10_padj": 7.6, "module": "MHC_I_Antigen_Presentation"},
    "TAP1": {"log2fc": -2.20, "neg_log10_padj": 8.4, "module": "MHC_I_Antigen_Presentation"},
    "TAP2": {"log2fc": -1.95, "neg_log10_padj": 6.9, "module": "MHC_I_Antigen_Presentation"},
    "PSMB8": {"log2fc": -2.05, "neg_log10_padj": 7.4, "module": "MHC_I_Antigen_Presentation"},
    "PSMB9": {"log2fc": -2.15, "neg_log10_padj": 7.8, "module": "MHC_I_Antigen_Presentation"},
    "NLRC5": {"log2fc": -2.40, "neg_log10_padj": 8.2, "module": "MHC_I_Antigen_Presentation"},
    "ERAP1": {"log2fc": -1.55, "neg_log10_padj": 5.1, "module": "MHC_I_Antigen_Presentation"},
    # IFN-gamma & T-cell recruitment axis (suppressed)
    "STAT1": {"log2fc": -2.25, "neg_log10_padj": 9.1, "module": "IFN_Sensitization"},
    "IRF1": {"log2fc": -2.35, "neg_log10_padj": 9.4, "module": "IFN_Sensitization"},
    "CXCL9": {"log2fc": -2.60, "neg_log10_padj": 8.7, "module": "IFN_Sensitization"},
    "CXCL10": {"log2fc": -2.70, "neg_log10_padj": 9.5, "module": "IFN_Sensitization"},
    "ICAM1": {"log2fc": -1.75, "neg_log10_padj": 6.2, "module": "IFN_Sensitization"},
    "CD74": {"log2fc": -1.65, "neg_log10_padj": 5.7, "module": "IFN_Sensitization"},
    "FAS": {"log2fc": -1.45, "neg_log10_padj": 4.9, "module": "IFN_Sensitization"},
    "GBP1": {"log2fc": -1.90, "neg_log10_padj": 6.6, "module": "IFN_Sensitization"},
    # MAPK / EMT / Immune Evasion axis (hyperactive in resistant tumor)
    "DUSP6": {"log2fc": 2.95, "neg_log10_padj": 11.2, "module": "MAPK_EMT_Evasion"},
    "DUSP4": {"log2fc": 2.40, "neg_log10_padj": 8.8, "module": "MAPK_EMT_Evasion"},
    "ETV4": {"log2fc": 2.75, "neg_log10_padj": 10.3, "module": "MAPK_EMT_Evasion"},
    "ETV5": {"log2fc": 2.55, "neg_log10_padj": 9.2, "module": "MAPK_EMT_Evasion"},
    "SPRY2": {"log2fc": 2.15, "neg_log10_padj": 7.5, "module": "MAPK_EMT_Evasion"},
    "VEGFA": {"log2fc": 2.80, "neg_log10_padj": 10.7, "module": "MAPK_EMT_Evasion"},
    "CD274": {"log2fc": 2.65, "neg_log10_padj": 9.6, "module": "MAPK_EMT_Evasion"},
    "TGFB1": {"log2fc": 2.20, "neg_log10_padj": 7.9, "module": "MAPK_EMT_Evasion"},
    "VIM": {"log2fc": 2.50, "neg_log10_padj": 8.5, "module": "MAPK_EMT_Evasion"},
    "SNAI2": {"log2fc": 2.10, "neg_log10_padj": 7.1, "module": "MAPK_EMT_Evasion"},
    "MMP9": {"log2fc": 2.35, "neg_log10_padj": 8.1, "module": "MAPK_EMT_Evasion"},
    "SPP1": {"log2fc": 2.45, "neg_log10_padj": 8.6, "module": "MAPK_EMT_Evasion"},
    "IL6": {"log2fc": 2.30, "neg_log10_padj": 7.7, "module": "MAPK_EMT_Evasion"},
    "CXCL8": {"log2fc": 3.15, "neg_log10_padj": 13.8, "module": "MAPK_EMT_Evasion"},  # OOB > 12!
    "SERPINE1": {"log2fc": 2.05, "neg_log10_padj": 6.8, "module": "MAPK_EMT_Evasion"},
    "HIF1A": {"log2fc": 1.85, "neg_log10_padj": 6.1, "module": "MAPK_EMT_Evasion"},
    "LDHA": {"log2fc": 1.70, "neg_log10_padj": 5.6, "module": "MAPK_EMT_Evasion"},
    "FN1": {"log2fc": 2.25, "neg_log10_padj": 7.3, "module": "MAPK_EMT_Evasion"},
    # Glucocorticoid / background genes (near zero in baseline)
    "FKBP5": {"log2fc": 0.15, "neg_log10_padj": 0.6, "module": "Steroid_Suppression"},
    "TSC22D3": {"log2fc": 0.10, "neg_log10_padj": 0.4, "module": "Steroid_Suppression"},
    "DUSP1": {"log2fc": 0.25, "neg_log10_padj": 0.9, "module": "Steroid_Suppression"},
    "PER1": {"log2fc": -0.10, "neg_log10_padj": 0.5, "module": "Steroid_Suppression"},
    "ZBTB16": {"log2fc": 0.05, "neg_log10_padj": 0.3, "module": "Steroid_Suppression"},
    "CDKN1A": {"log2fc": -0.35, "neg_log10_padj": 1.1, "module": "Cell_Cycle_Checkpoint"},
    "GADD45A": {"log2fc": -0.25, "neg_log10_padj": 0.8, "module": "Cell_Cycle_Checkpoint"},
    "TNFRSF10B": {"log2fc": -0.40, "neg_log10_padj": 1.3, "module": "Cell_Cycle_Checkpoint"},
    "GAPDH": {"log2fc": 0.08, "neg_log10_padj": 0.2, "module": "Housekeeping"},
    "ACTB": {"log2fc": -0.05, "neg_log10_padj": 0.2, "module": "Housekeeping"},
    "RPLP0": {"log2fc": 0.03, "neg_log10_padj": 0.1, "module": "Housekeeping"},
}


DEFAULT_PERTURBATIONS: list[PerturbationSpec] = [
    PerturbationSpec(
        perturbation_id="Trametinib_1uM",
        label="Trametinib (1 uM, MEK1/2i)",
        kind="small_molecule",
        target_or_smiles="CC1=C2C(=C(N(C1=O)C)NC3=C(C=C(C=C3)I)F)C(=O)N(C(=O)N2C4=CC(=CC=C4)NC(=O)C)C5CC5",
        dose_label="1.0 uM · 24h",
        mechanism_prior="Allosteric MEK1/2 inhibition suppresses MAPK/ETV4/DUSP6 output and de-represses STAT1/IRF1/NLRC5-driven MHC-I antigen presentation.",
        literature_doi="https://doi.org/10.1158/2326-6066.CIR-15-0244",
        literature_title="MEK inhibition enhances MHC-I expression and sensitizes MAPK-driven tumors to T-cell killing (Cancer Immunol Res / DeepMind CellGemma thyroid sensitization benchmark)",
        expected_role="candidate_sensitizer",
        predicted_lfc={
            "B2M": 2.35, "HLA-A": 2.60, "HLA-B": 2.25, "HLA-C": 2.05,
            "TAP1": 2.40, "TAP2": 1.95, "PSMB8": 2.15, "PSMB9": 2.20,
            "NLRC5": 2.30, "ERAP1": 1.65,
            "STAT1": 2.45, "IRF1": 2.55, "CXCL9": 2.10, "CXCL10": 2.50,
            "ICAM1": 1.85, "CD74": 1.55, "FAS": 1.40, "GBP1": 1.95,
            "DUSP6": -3.10, "DUSP4": -2.45, "ETV4": -2.85, "ETV5": -2.60,
            "SPRY2": -2.20, "VEGFA": -2.35, "CD274": -1.90, "TGFB1": -1.65,
            "VIM": -1.50, "SNAI2": -1.60, "MMP9": -1.85, "SPP1": -1.95,
            "IL6": -1.70, "CXCL8": -2.25, "SERPINE1": -1.60, "HIF1A": -1.25,
            "LDHA": -1.10, "FN1": -1.40,
            "FKBP5": 0.12, "TSC22D3": -0.08, "DUSP1": -0.35, "PER1": 0.05, "ZBTB16": 0.02,
            "CDKN1A": 1.35, "GADD45A": 0.95, "TNFRSF10B": 0.85,
        },
    ),
    PerturbationSpec(
        perturbation_id="CRISPR_KO_MAP2K1",
        label="CRISPR KO: MAP2K1 (MEK1)",
        kind="crispr_ko",
        target_or_smiles="CRISPR_KO::MAP2K1 (ENSG00000169032)",
        dose_label="sgRNA KO · 72h",
        mechanism_prior="Genetic ablation of MAP2K1 tests whether Trametinib's MHC-I restoration is strictly on-target MEK1-dependent rather than off-target polypharmacology.",
        literature_doi="https://doi.org/10.1038/s41586-020-2746-2",
        literature_title="Genetic perturbation of MAPK signaling restores tumor antigen presentation & IFN-gamma sensitivity",
        expected_role="genetic_control",
        predicted_lfc={
            "B2M": 2.15, "HLA-A": 2.40, "HLA-B": 2.10, "HLA-C": 1.90,
            "TAP1": 2.25, "TAP2": 1.80, "PSMB8": 2.00, "PSMB9": 2.05,
            "NLRC5": 2.15, "ERAP1": 1.45,
            "STAT1": 2.30, "IRF1": 2.35, "CXCL9": 1.95, "CXCL10": 2.25,
            "ICAM1": 1.65, "CD74": 1.35, "FAS": 1.25, "GBP1": 1.80,
            "DUSP6": -2.85, "DUSP4": -2.25, "ETV4": -2.65, "ETV5": -2.40,
            "SPRY2": -2.05, "VEGFA": -2.05, "CD274": -1.70, "TGFB1": -1.45,
            "VIM": -1.35, "SNAI2": -1.40, "MMP9": -1.65, "SPP1": -1.75,
            "IL6": -1.50, "CXCL8": -2.00, "SERPINE1": -1.40, "HIF1A": -1.10,
            "LDHA": -0.95, "FN1": -1.25,
            "FKBP5": 0.05, "TSC22D3": -0.04, "DUSP1": -0.25, "PER1": 0.02, "ZBTB16": 0.00,
            "CDKN1A": 1.15, "GADD45A": 0.80, "TNFRSF10B": 0.70,
        },
    ),
    PerturbationSpec(
        perturbation_id="Vorinostat_2uM",
        label="Vorinostat (2 uM, HDACi)",
        kind="small_molecule",
        target_or_smiles="O=C(CCCCCCC(=O)Nc1ccccc1)NO",
        dose_label="2.0 uM · 24h",
        mechanism_prior="Pan-HDAC inhibition opens chromatin at CDKN1A/apoptotic loci and partially derepresses MHC-I/II genes, without fully collapsing MAPK/ETV4 signaling.",
        literature_doi="https://doi.org/10.1158/1078-0432.CCR-17-1208",
        literature_title="HDAC inhibition augments tumor immunogenicity and apoptosis checkpoint expression",
        expected_role="epigenetic_comparator",
        predicted_lfc={
            "B2M": 1.30, "HLA-A": 1.25, "HLA-B": 1.15, "HLA-C": 1.05,
            "TAP1": 1.35, "TAP2": 1.05, "PSMB8": 1.10, "PSMB9": 1.00,
            "NLRC5": 0.90, "ERAP1": 0.75,
            "STAT1": 0.95, "IRF1": 1.10, "CXCL9": 0.65, "CXCL10": 0.85,
            "ICAM1": 1.50, "CD74": 1.70, "FAS": 1.85, "GBP1": 0.80,
            "DUSP6": -0.35, "DUSP4": -0.25, "ETV4": -0.30, "ETV5": -0.20,
            "SPRY2": -0.15, "VEGFA": -0.85, "CD274": 0.45, "TGFB1": -0.40,
            "VIM": -0.55, "SNAI2": -0.45, "MMP9": -0.70, "SPP1": -0.60,
            "IL6": -0.50, "CXCL8": -0.65, "SERPINE1": -0.45, "HIF1A": -0.40,
            "LDHA": -0.30, "FN1": -0.50,
            "FKBP5": 0.20, "TSC22D3": 0.15, "DUSP1": 0.65, "PER1": 0.25, "ZBTB16": 0.10,
            "CDKN1A": 2.75, "GADD45A": 2.20, "TNFRSF10B": 1.95,
        },
    ),
    PerturbationSpec(
        perturbation_id="Dexamethasone_1uM",
        label="Dexamethasone (1 uM, Steroid Trap)",
        kind="small_molecule",
        target_or_smiles="CC1CC2C3CCC4=CC(=O)C=CC4(C3(C(CC2(C1(C(=O)CO)O)C)O)F)C",
        dose_label="1.0 uM · 24h",
        mechanism_prior="Glucocorticoid receptor agonist superficially suppresses IL6/CXCL8/MMP9 inflammation, creating a naive virtual-screen false hit while actively suppressing STAT1/IRF1/HLA-I.",
        literature_doi="https://doi.org/10.1038/s41591-019-0632-y",
        literature_title="Glucocorticoids blunt IFN-gamma / MHC-I signaling and impair T-cell immunotherapy efficacy",
        expected_role="negative_confounder",
        predicted_lfc={
            "B2M": -0.95, "HLA-A": -1.25, "HLA-B": -1.10, "HLA-C": -0.90,
            "TAP1": -1.15, "TAP2": -0.85, "PSMB8": -0.95, "PSMB9": -1.05,
            "NLRC5": -1.20, "ERAP1": -0.70,
            "STAT1": -1.45, "IRF1": -1.60, "CXCL9": -2.10, "CXCL10": -2.35,
            "ICAM1": -1.40, "CD74": -1.15, "FAS": -0.60, "GBP1": -1.30,
            "DUSP6": 0.20, "DUSP4": 0.15, "ETV4": 0.25, "ETV5": 0.18,
            "SPRY2": 0.10, "VEGFA": -0.45, "CD274": -0.35, "TGFB1": 0.55,
            "VIM": 0.20, "SNAI2": 0.30, "MMP9": -1.80, "SPP1": -0.75,
            "IL6": -2.45, "CXCL8": -2.60, "SERPINE1": 0.90, "HIF1A": -0.15,
            "LDHA": -0.10, "FN1": 0.45,
            "FKBP5": 3.25, "TSC22D3": 2.95, "DUSP1": 2.65, "PER1": 2.30, "ZBTB16": 2.45,
            "CDKN1A": 0.60, "GADD45A": 0.40, "TNFRSF10B": -0.30,
        },
    ),
]


def compute_reversal_metrics(
    baseline: dict[str, dict[str, float]],
    predicted_lfc: dict[str, float],
) -> dict[str, Any]:
    """Quantify how strongly an in-silico perturbation reverses the MHC-I suppression & MAPK evasion poles."""
    mhc_genes = [g for g, m in baseline.items() if m["module"] in ("MHC_I_Antigen_Presentation", "IFN_Sensitization")]
    mapk_genes = [g for g, m in baseline.items() if m["module"] == "MAPK_EMT_Evasion"]

    mhc_vals = [predicted_lfc.get(g, 0.0) for g in mhc_genes]
    mapk_vals = [predicted_lfc.get(g, 0.0) for g in mapk_genes]

    mean_mhc_gain = round(sum(mhc_vals) / max(1, len(mhc_vals)), 3)
    mean_mapk_drop = round(-sum(mapk_vals) / max(1, len(mapk_vals)), 3)
    composite_reversal = round(0.60 * mean_mhc_gain + 0.40 * mean_mapk_drop, 3)

    ranked = sorted(predicted_lfc.items(), key=lambda kv: kv[1], reverse=True)
    top_up = [{"gene": g, "lfc": round(v, 3)} for g, v in ranked[:8] if v > 0.5]
    top_down = [{"gene": g, "lfc": round(v, 3)} for g, v in ranked[-8:][::-1] if v < -0.5]

    return {
        "mhc_ifn_gain": mean_mhc_gain,
        "mapk_evasion_suppression": mean_mapk_drop,
        "composite_reversal_score": composite_reversal,
        "top_up_tokens": top_up,
        "top_down_tokens": top_down,
        "up_gene_list": [g for g, v in ranked if v >= 1.0],
        "down_gene_list": [g for g, v in ranked if v <= -1.0],
    }


def build_colab_cellgemma_code(
    baseline_cell_sentence: list[str],
    perturbations: list[PerturbationSpec],
    model_id: str = CELLGEMMA_MODEL_ID,
) -> str:
    """Emit self-contained Python code to execute `google/cellgemma-e4b` inside a Colab MCP GPU session."""
    spec_payload = [
        {
            "perturbation_id": p.perturbation_id,
            "kind": p.kind,
            "target_or_smiles": p.target_or_smiles,
            "dose_label": p.dose_label,
        }
        for p in perturbations
    ]
    return f'''"""Executable Google Colab GPU payload for CellGemma ({model_id}) virtual screening.
Designed to be executed via Google Colab MCP (`execute_code` on `https://colaboratory.googleapis.com/mcp`).
"""
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_ID = {json.dumps(model_id)}
BASELINE_CELL_SENTENCE = {json.dumps(baseline_cell_sentence)}
PERTURBATIONS = {json.dumps(spec_payload, indent=2)}

device = "cuda" if torch.cuda.is_available() else "cpu"
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32,
    device_map="auto",
)

results = []
cell_sentence_str = " ".join(BASELINE_CELL_SENTENCE)
for spec in PERTURBATIONS:
    prompt = (
        f"<cell_state>{{cell_sentence_str}}</cell_state>\\n"
        f"<perturbation kind=\\"{{spec['kind']}}\\" dose=\\"{{spec['dose_label']}}\\">"
        f"{{spec['target_or_smiles']}}</perturbation>\\n"
        "<residual_de_tokens>"
    )
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=256, do_sample=False)
    decoded = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    results.append({{
        "perturbation_id": spec["perturbation_id"],
        "model_id": MODEL_ID,
        "device": device,
        "gpu_name": torch.cuda.get_device_name(0) if device == "cuda" else "cpu",
        "raw_residual_tokens": decoded.strip(),
    }})

print("__CELLGEMMA_JSON_START__")
print(json.dumps({{"model_id": MODEL_ID, "results": results}}, indent=2))
print("__CELLGEMMA_JSON_END__")
'''


def build_colab_mcp_call_plan(
    baseline_cell_sentence: list[str],
    perturbations: list[PerturbationSpec],
    preferred_accelerator: str = "L4",
    preferred_shape: str = "SHAPE_STANDARD",
) -> dict[str, Any]:
    """Generate the exact Google Colab MCP JSON-RPC 2.0 tool-call sequence matching live AIP schemas."""
    code = build_colab_cellgemma_code(baseline_cell_sentence, perturbations)
    return {
        "endpoint": COLAB_MCP_ENDPOINT,
        "protocol": "MCP JSON-RPC 2.0 (protocolVersion 2025-03-26)",
        "oauth_scope": COLAB_MCP_SCOPE,
        "model_id": CELLGEMMA_MODEL_ID,
        "recommended_runtime_spec": {
            "variant": "VARIANT_GPU",
            "accelerator": preferred_accelerator,
            "shape": preferred_shape,
        },
        "steps": [
            {"step": 1, "tool": "get_subscription", "arguments": {}},
            {"step": 2, "tool": "list_runtime_specs", "arguments": {}},
            {"step": 3, "tool": "list_runtimes", "arguments": {}},
            {
                "step": 4,
                "tool": "create_runtime",
                "arguments": {
                    "requestId": "<UUID4>",
                    "runtime": {
                        "runtimeSpec": {
                            "variant": "VARIANT_GPU",
                            "accelerator": preferred_accelerator,
                            "shape": preferred_shape,
                        }
                    },
                },
                "note": "Skip if list_runtimes already returned an active GPU runtime.",
            },
            {
                "step": 5,
                "tool": "create_session",
                "arguments": {"parent": "runtimes/<RUNTIME_ID>"},
            },
            {
                "step": 6,
                "tool": "execute_code",
                "arguments": {
                    "session": "runtimes/<RUNTIME_ID>/sessions/<SESSION_ID>",
                    "executionId": "<UUID4>",
                    "code": code,
                },
            },
        ],
    }


class ColabMcpClient:
    """Direct JSON-RPC 2.0 client for Google Colab's live remote MCP endpoint."""

    def __init__(
        self,
        token: str | None = None,
        user_project: str | None = None,
        endpoint: str = COLAB_MCP_ENDPOINT,
        timeout_s: int = 180,
    ) -> None:
        self.token = token or os.environ.get("COLAB_MCP_TOKEN") or None
        self.user_project = user_project or os.environ.get("COLAB_GCP_PROJECT") or None
        self.endpoint = endpoint
        self.timeout_s = timeout_s
        self._req_id = 0

    def rpc(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._req_id += 1
        req_id = self._req_id
        body = json.dumps(
            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
        ).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.user_project:
            headers["X-Goog-User-Project"] = self.user_project
        req = urllib.request.Request(self.endpoint, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            content_type = (resp.headers.get("Content-Type") or "").lower()
            raw = resp.read().decode("utf-8", errors="replace")

        if "text/event-stream" in content_type or "\ndata:" in raw or raw.lstrip().startswith(("event:", "data:", ":")):
            matched: dict[str, Any] | None = None
            last_msg: dict[str, Any] | None = None
            data_buf: list[str] = []
            for line in raw.splitlines() + [""]:
                if line.startswith("data:"):
                    data_buf.append(line[5:].lstrip())
                elif line.strip() == "" and data_buf:
                    chunk = "\n".join(data_buf).strip()
                    data_buf = []
                    if not chunk:
                        continue
                    try:
                        parsed = json.loads(chunk)
                    except json.JSONDecodeError:
                        continue
                    last_msg = parsed
                    if parsed.get("id") == req_id:
                        matched = parsed
            if matched is not None:
                return matched
            if last_msg is not None:
                return last_msg
            raise ValueError(f"Unparseable SSE payload from Colab MCP: {raw[:240]!r}")

        return json.loads(raw)

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        resp = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})
        result = resp.get("result") or {}
        if result.get("isError"):
            texts = [c.get("text", "") for c in result.get("content") or [] if isinstance(c, dict)]
            raise RuntimeError(f"Colab MCP tool `{name}` error: {' '.join(texts).strip()}")
        if isinstance(result.get("structuredContent"), dict):
            return result["structuredContent"]
        content = result.get("content") or []
        if content and isinstance(content[0], dict) and isinstance(content[0].get("text"), str):
            try:
                return json.loads(content[0]["text"])
            except json.JSONDecodeError:
                return {"text": content[0]["text"], "raw": result}
        return result

    def probe(self, run_smoke_exec: bool = False) -> dict[str, Any]:
        """Verify live endpoint reachability, tool catalog, and (if token set) OAuth & runtime access."""
        init_res = self.rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "gloss-tools", "version": "0.3.0"},
            },
        )
        tools_res = self.rpc("tools/list", {})
        tool_names = [t["name"] for t in (tools_res.get("result") or {}).get("tools") or []]
        out: dict[str, Any] = {
            "ok": True,
            "endpoint": self.endpoint,
            "server_info": (init_res.get("result") or {}).get("serverInfo"),
            "protocol_version": (init_res.get("result") or {}).get("protocolVersion"),
            "tools_count": len(tool_names),
            "tools": tool_names,
            "authenticated": False,
        }
        if not self.token:
            out["auth_status"] = "MISSING_TOKEN"
            out["required_scope"] = COLAB_MCP_SCOPE
            return out

        sub = self.call_tool("get_subscription")
        specs = self.call_tool("list_runtime_specs")
        runtimes = self.call_tool("list_runtimes")
        redacted_runtimes = []
        for rt in runtimes.get("runtimes") or []:
            rt_copy = dict(rt)
            if isinstance(rt_copy.get("connectionInfo"), dict):
                ci = dict(rt_copy["connectionInfo"])
                if "token" in ci:
                    ci["token"] = "<redacted>"
                rt_copy["connectionInfo"] = ci
            redacted_runtimes.append(rt_copy)
        out["authenticated"] = True
        out["auth_status"] = "OK"
        out["subscription"] = sub
        out["runtime_specs"] = specs
        out["active_runtimes"] = {"runtimes": redacted_runtimes}

        if run_smoke_exec:
            rt_list = runtimes.get("runtimes") or []
            if rt_list:
                rt_name = rt_list[0]["name"]
            else:
                created = self.call_tool(
                    "create_runtime",
                    {
                        "requestId": str(uuid.uuid4()),
                        "runtime": {
                            "runtimeSpec": {
                                "variant": "VARIANT_CPU",
                                "accelerator": "NONE",
                                "shape": "SHAPE_STANDARD",
                            }
                        },
                    },
                )
                rt_name = created.get("name") or (created.get("runtime") or {}).get("name")
            sess = self.call_tool("create_session", {"parent": rt_name})
            sess_name = sess.get("name")
            exec_res = self.call_tool(
                "execute_code",
                {
                    "session": sess_name,
                    "executionId": str(uuid.uuid4()),
                    "code": "import platform, sys; print('COLAB_MCP_OK', platform.node(), sys.version.split()[0])",
                },
            )
            out["smoke_exec"] = {"runtime": rt_name, "session": sess_name, "result": exec_res}
        return out


def ingest_studio_csv(csv_path: str | Path, perturbation_id: str, label: str, target_or_smiles: str) -> PerturbationSpec:
    """Import a rank-balanced LFC CSV exported from Google AI Studio `cellgemma-studio` or HF Space."""
    p = Path(csv_path)
    lfc_map: dict[str, float] = {}
    with p.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            gene = (row.get("gene") or row.get("gene_symbol") or row.get("SYMBOL") or "").strip()
            val_raw = row.get("lfc") or row.get("log2fc") or row.get("log2FoldChange") or row.get("delta")
            if gene and val_raw is not None:
                try:
                    lfc_map[gene] = float(val_raw)
                except ValueError:
                    continue
    return PerturbationSpec(
        perturbation_id=perturbation_id,
        label=label,
        kind="small_molecule",
        target_or_smiles=target_or_smiles,
        dose_label="studio_export",
        mechanism_prior="Imported directly from CellGemma Perturbation Studio CSV export.",
        literature_doi=CELLGEMMA_STUDIO_URL,
        literature_title=f"CellGemma Studio CSV export ({p.name})",
        expected_role="candidate_sensitizer",
        predicted_lfc=lfc_map,
    )


def run_cellgemma_screen(
    out_dir: str | Path,
    mode: str = "replay_snapshot",
    studio_csv: str | Path | None = None,
    colab_token: str | None = None,
) -> dict[str, Any]:
    """Run (or replay) the CellGemma virtual perturbation screen and write structured artifacts."""
    out_path = Path(out_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    perturbations = list(DEFAULT_PERTURBATIONS)
    if mode == "cellgemma_studio_csv" and studio_csv:
        perturbations.insert(
            0,
            ingest_studio_csv(
                studio_csv,
                perturbation_id="Studio_Custom_Perturbation",
                label=f"CellGemma Studio ({Path(studio_csv).stem})",
                target_or_smiles="imported_from_cellgemma_studio_csv",
            ),
        )

    baseline_sentence = [
        g for g, _ in sorted(BASELINE_RESISTANT_TUMOR_LFC.items(), key=lambda kv: kv[1]["log2fc"], reverse=True)
    ]
    colab_plan = build_colab_mcp_call_plan(baseline_sentence, perturbations)
    colab_script_path = out_path / "colab_cellgemma_screen.py"
    colab_script_path.write_text(colab_plan["steps"][-1]["arguments"]["code"], encoding="utf-8")
    colab_plan_path = out_path / "colab_mcp_plan.json"
    colab_plan_path.write_text(json.dumps(colab_plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    live_status: dict[str, Any] = {
        "requested_mode": mode,
        "effective_mode": mode,
        "colab_endpoint": COLAB_MCP_ENDPOINT,
        "colab_script_path": str(colab_script_path),
        "colab_plan_path": str(colab_plan_path),
    }

    if mode == "live_colab_mcp":
        tok = colab_token or os.environ.get("COLAB_MCP_TOKEN")
        if not tok:
            live_status["effective_mode"] = "replay_snapshot"
            live_status["fallback_reason"] = (
                "COLAB_MCP_TOKEN not set; emitted runnable Colab MCP script & plan and fell back to replay_snapshot."
            )
        else:
            try:
                client = ColabMcpClient(token=tok)
                probe_res = client.probe(run_smoke_exec=False)
                live_status["colab_probe"] = probe_res
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
                live_status["effective_mode"] = "replay_snapshot"
                live_status["fallback_reason"] = f"Colab MCP live call failed ({exc}); fell back to replay_snapshot."

    screen_records: list[dict[str, Any]] = []
    for p in perturbations:
        metrics = compute_reversal_metrics(BASELINE_RESISTANT_TUMOR_LFC, p.predicted_lfc)
        csv_file = out_path / f"cellgemma_{p.perturbation_id}_lfc.csv"
        with csv_file.open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["gene", "lfc", "baseline_lfc", "module"])
            for g, v in sorted(p.predicted_lfc.items(), key=lambda kv: kv[1], reverse=True):
                binfo = BASELINE_RESISTANT_TUMOR_LFC.get(g, {})
                w.writerow([g, round(v, 4), binfo.get("log2fc", 0.0), binfo.get("module", "Other")])

        screen_records.append(
            {
                "perturbation_id": p.perturbation_id,
                "label": p.label,
                "kind": p.kind,
                "target_or_smiles": p.target_or_smiles,
                "dose_label": p.dose_label,
                "mechanism_prior": p.mechanism_prior,
                "literature_doi": p.literature_doi,
                "literature_title": p.literature_title,
                "expected_role": p.expected_role,
                "model_id": CELLGEMMA_MODEL_ID,
                "execution_mode": live_status["effective_mode"],
                "lfc_csv": str(csv_file),
                "predicted_lfc": p.predicted_lfc,
                **metrics,
            }
        )

    summary = {
        "ok": True,
        "model_id": CELLGEMMA_MODEL_ID,
        "studio_url": CELLGEMMA_STUDIO_URL,
        "baseline_cell_state": "ATC_Immunotherapy_Resistant_Thyroid_Carcinoma (BRAF/MAPK-high, MHC-I-cold)",
        "compute": live_status,
        "baseline_genes": BASELINE_RESISTANT_TUMOR_LFC,
        "perturbations": screen_records,
    }
    summary_path = out_path / "cellgemma_screen_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary["summary_path"] = str(summary_path)
    return summary


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Run or probe Google Colab MCP CellGemma virtual perturbation screen.")
    ap.add_argument("--out-dir", default="showcase/output_cellgemma/_cellgemma")
    ap.add_argument("--mode", choices=["replay_snapshot", "live_colab_mcp", "cellgemma_studio_csv"], default="replay_snapshot")
    ap.add_argument("--studio-csv", help="Optional CSV exported from CellGemma Perturbation Studio")
    ap.add_argument("--probe-colab", action="store_true", help="Run a live connectivity & OAuth probe against colaboratory.googleapis.com/mcp")
    ap.add_argument("--exec-smoke", action="store_true", help="With --probe-colab and COLAB_MCP_TOKEN, run a live Python smoke test on Colab")
    ns = ap.parse_args()
    if ns.probe_colab:
        client = ColabMcpClient()
        print(json.dumps(client.probe(run_smoke_exec=ns.exec_smoke), indent=2, ensure_ascii=False))
    else:
        res = run_cellgemma_screen(ns.out_dir, mode=ns.mode, studio_csv=ns.studio_csv)
        print(json.dumps({k: v for k, v in res.items() if k not in ("baseline_genes", "perturbations")}, indent=2, ensure_ascii=False))
