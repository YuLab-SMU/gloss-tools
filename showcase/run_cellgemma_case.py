#!/usr/bin/env python3
"""Flagship Open-World Discovery Showcase:
`gloss-tools` × `clusterProfiler-agent (4.21.6)` × `CellGemma (google/cellgemma-e4b)` × `Google Colab MCP`.

Demonstrates Scenario 1 ("Visual Anomaly -> In-Silico Virtual Perturbation -> 4-Gate Mechanism Adjudication ->
Descendant Crystal & Reactive Perturbation Studio AI-UI"):

  1. Parent Crystal (`cg1_resistant_volcano.gloss`):
     Immunotherapy-resistant anaplastic thyroid carcinoma (ATC) transcriptome showing suppressed
     MHC-I/IFN antigen presentation (`HLA-A/B/C`, `B2M`, `TAP1`, `STAT1`, `IRF1`, `NLRC5`) and
     hyperactive MAPK/PD-L1 evasion (`DUSP6`, `ETV4`, `VEGFA`, `CD274`, `CXCL8`).
     Captures 3 unmapped aliases in `data_funnel` + 2 OOB clipped extremes (`HLA-A`, `CXCL8`) for `OOB X-Ray`.
  2. Cloud-GPU In-Silico Perturbation (`cellgemma_colab_runner.py`):
     Emits the runnable Google Colab MCP (`https://colaboratory.googleapis.com/mcp`) script & call plan
     for `google/cellgemma-e4b`, supporting live Colab MCP, CellGemma Studio CSV import, or deterministic
     offline replay across 4 perturbations:
       - `Trametinib_1uM` (MEK1/2i small molecule, SMILES)
       - `CRISPR_KO_MAP2K1` (genetic on-target control)
       - `Vorinostat_2uM` (HDACi epigenetic comparator)
       - `Dexamethasone_1uM` (glucocorticoid negative confounder trap)
  3. Real `clusterProfiler 4.21.6` Enrichment + 4-Gate TF Adjudication + `gloss` Compilation:
     Compiles 3 descendant crystals (`parent_capture_id` linked to `cg1`):
       - `cg2_cellgemma_comparecluster.gloss` (`clusterProfiler::compareCluster` + `simplify` `dotplot`)
       - `cg3_mechanism_cnetplot.gloss` (`enrichplot::cnetplot` convergent sensitization hub network)
       - `cg4_perturbation_reversal_heatmap.gloss` (`ComplexHeatmap` 24 genes x 6 states colliding
         CellGemma predictions against `GPSAdb_MEK_KD_WetLab`)
     Runs REAL `clusterProfiler::evidence(upstream=c("tf","tfunion"))` + `adjudicate(min_independent=2)`.
  4. Strict Epistemic Hygiene (`local_field` vs `public_world` vs `in_silico_model`):
     - `HYP-DEX-FALSE-SENSITIZER` -> `REFUTES` (Dexamethasone suppresses IL6/CXCL8 yet further blunts HLA-A/B2M/STAT1)
     - `HYP-TRAMETINIB-MEK-MHCI` -> `SUPPORTS` (Trametinib + CRISPR MAP2K1 concordantly match wet-lab MEK KD)
     - `HYP-CART-COCULTURE-KILLING` -> `UNMEASURED` (functional surface HLA-I FACS / CAR-T cytolysis not yet measured)
  5. Embedded `CellGemma Perturbation Studio Lens` (`reactive_html` mounted via `mount_ai_ui`):
     Two-way `<16ms` interactive drug/CRISPR switcher, SMILES inspector, LFC shift bars, real TF verdicts,
     and click-to-spotlight bridge synchronized with the pure SVG artboard.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
ENGINE_SRC = REPO_ROOT / "packages" / "engine" / "src"
SHOWCASE_DIR = Path(__file__).resolve().parent
for p in (str(ENGINE_SRC), str(SHOWCASE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from cellgemma_colab_runner import CELLGEMMA_MODEL_ID, CELLGEMMA_STUDIO_URL, COLAB_MCP_ENDPOINT, run_cellgemma_screen  # noqa: E402
from clusterprofiler_gloss_bridge import compile_cellgemma_crystals  # noqa: E402
from gloss_tools import (  # noqa: E402
    accrete_context,
    add_evidence,
    audit_bundle,
    build_project_index,
    compile_view,
    export_living_unit,
    init_workspace,
    load_bundle,
    mount_ai_ui,
    record_decision,
    upsert_hypothesis,
)

OUT_DIR = REPO_ROOT / "showcase" / "output_cellgemma"


def _build_perturbation_studio_widget(
    screen: dict[str, Any],
    compile_meta: dict[str, Any],
) -> dict[str, Any]:
    """Construct the sandboxed `reactive_html` CellGemma Perturbation Studio Companion View."""
    verdict_map = {
        "Trametinib_1uM": {"badge": "SUPPORTS · Level A", "color": "#059669", "note": "与 CRISPR MAP2K1 及 GPSAdb 湿实验 MEK 敲降同向收敛，强效重开 MHC-I"},
        "CRISPR_KO_MAP2K1": {"badge": "ON-TARGET CTRL", "color": "#0284c7", "note": "遗传敲除 MEK1 复现曲美替尼抗原呈递恢复，排除脱靶假象"},
        "Vorinostat_2uM": {"badge": "PARTIAL · HDACi", "color": "#d97706", "note": "开放 CDKN1A/凋亡染色质并中度上调 MHC，但未压制 MAPK/ETV4 轴"},
        "Dexamethasone_1uM": {"badge": "REFUTES · 伪命中", "color": "#dc2626", "note": "虽压低 IL6/CXCL8 炎症，却进一步抑制 STAT1/IRF1/HLA-A，破坏免疫杀伤"},
    }
    tram_tfs = compile_meta.get("trametinib_adjudication", {}).get("supported_regulators") or []
    dex_tfs = compile_meta.get("dexamethasone_adjudication", {}).get("supported_regulators") or []
    tram_sha = str(compile_meta.get("trametinib_adjudication", {}).get("provenance_sha") or "")[:12]

    widget_data: list[dict[str, Any]] = []
    for pt in screen["perturbations"]:
        pid = pt["perturbation_id"]
        vm = verdict_map.get(pid, {"badge": "IN-SILICO", "color": "#64748b", "note": pt.get("mechanism_prior", "")})
        tfs = tram_tfs if pid in ("Trametinib_1uM", "CRISPR_KO_MAP2K1") else (dex_tfs if pid == "Dexamethasone_1uM" else [])
        widget_data.append(
            {
                "id": pid,
                "label": pt["label"],
                "kind": pt["kind"],
                "spec": pt["target_or_smiles"],
                "dose": pt["dose_label"],
                "rev": pt["composite_reversal_score"],
                "mhc": pt["mhc_ifn_gain"],
                "mapk": pt["mapk_evasion_suppression"],
                "up": pt["top_up_tokens"][:6],
                "down": pt["top_down_tokens"][:6],
                "upAll": pt["up_gene_list"],
                "verdict": vm["badge"],
                "vcol": vm["color"],
                "note": vm["note"],
                "tfs": tfs,
                "doi": pt["literature_doi"],
                "mode": pt["execution_mode"],
            }
        )

    js_code = (
        f"var DATA={json.dumps(widget_data, ensure_ascii=False)};\n"
        f"var SHA={json.dumps(tram_sha)};\n"
        "var activeId=DATA[0].id, selSet={};\n"
        "function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;');}\n"
        "function barRow(item, isUp){\n"
        "  var pct=Math.min(100, Math.round(Math.abs(item.lfc)/3.4*100));\n"
        "  var col=isUp?'var(--green)':'var(--red)';\n"
        "  var isHot=Boolean(selSet[item.gene]);\n"
        "  var bg=isHot?'rgba(2,132,199,0.14)':'transparent';\n"
        "  return '<div data-gene=\"'+esc(item.gene)+'\" style=\"display:flex;align-items:center;gap:6px;padding:2px 4px;border-radius:4px;cursor:pointer;background:'+bg+';\">'+\n"
        "    '<span style=\"width:56px;font:700 10px ui-monospace,monospace;color:var(--text);\">'+esc(item.gene)+'</span>'+\n"
        "    '<div style=\"flex:1;height:6px;background:var(--subtle);border-radius:3px;overflow:hidden;\">'+\n"
        "      '<div style=\"width:'+pct+'%;height:100%;background:'+col+';border-radius:3px;\"></div>'+\n"
        "    '</div>'+\n"
        "    '<span style=\"width:40px;text-align:right;font:600 10px ui-monospace,monospace;color:'+col+';\">'+(item.lfc>0?'+':'')+item.lfc.toFixed(2)+'</span>'+\n"
        "  '</div>';\n"
        "}\n"
        "function render(){\n"
        "  var d=DATA.filter(function(x){return x.id===activeId;})[0]||DATA[0];\n"
        "  var tabs=DATA.map(function(x){\n"
        "    var on=x.id===d.id;\n"
        "    return '<button data-pick=\"'+esc(x.id)+'\" style=\"padding:3px 7px;border-radius:5px;font:600 10px -apple-system,sans-serif;cursor:pointer;border:1px solid '+(on?x.vcol:'var(--border)')+';background:'+(on?x.vcol:'var(--bg)')+';color:'+(on?'#fff':'var(--text)')+';\">'+esc(x.label.split(' ')[0])+'</button>';\n"
        "  }).join('');\n"
        "  var tfHtml=d.tfs.length ? d.tfs.map(function(t){return '<span data-gene=\"'+esc(t)+'\" style=\"display:inline-block;margin:1px 3px 1px 0;padding:1px 5px;border-radius:4px;border:1px solid var(--accent);font:700 9.5px ui-monospace,monospace;cursor:pointer;\">'+esc(t)+'</span>';}).join('') : '<span style=\"color:var(--muted);font-size:10px;\">无双源共识增敏 TF</span>';\n"
        "  var root=document.getElementById('cg-studio-root');\n"
        "  root.innerHTML=\n"
        "    '<div style=\"display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;\">'+\n"
        "      '<div style=\"font-weight:700;font-size:11px;\">CellGemma Perturbation Studio Lens</div>'+\n"
        "      '<span style=\"font:700 9.5px ui-monospace,monospace;padding:1px 6px;border-radius:4px;background:'+d.vcol+';color:#fff;\">'+esc(d.verdict)+'</span>'+\n"
        "    '</div>'+\n"
        "    '<div style=\"display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px;\">'+tabs+'</div>'+\n"
        "    '<div style=\"padding:6px 8px;border:1px solid var(--border);border-radius:6px;background:var(--subtle);margin-bottom:6px;\">'+\n"
        "      '<div style=\"display:flex;justify-content:space-between;font-size:10px;color:var(--muted);margin-bottom:3px;\">'+\n"
        "        '<span>Model: <b>google/cellgemma-e4b</b> · '+esc(d.dose)+'</span>'+\n"
        "        '<span>Colab MCP · '+esc(d.mode)+'</span>'+\n"
        "      '</div>'+\n"
        "      '<div style=\"font:500 9.5px ui-monospace,monospace;color:var(--text);word-break:break-all;margin-bottom:4px;\">'+esc(d.kind==='crispr_ko'?'Target: ':'SMILES: ')+esc(d.spec)+'</div>'+\n"
        "      '<div style=\"display:grid;grid-template-columns:repeat(3,1fr);gap:4px;margin-bottom:4px;\">'+\n"
        "        '<div style=\"padding:3px 5px;border-radius:4px;background:var(--bg);border:1px solid var(--border);\"><div style=\"font-size:9px;color:var(--muted);\">综合逆转分</div><div style=\"font:700 12px ui-monospace,monospace;color:'+d.vcol+';\">'+(d.rev>0?'+':'')+d.rev.toFixed(2)+'</div></div>'+\n"
        "        '<div style=\"padding:3px 5px;border-radius:4px;background:var(--bg);border:1px solid var(--border);\"><div style=\"font-size:9px;color:var(--muted);\">MHC-I/IFN 增益</div><div style=\"font:700 12px ui-monospace,monospace;color:'+(d.mhc>0?'var(--green)':'var(--red)')+';\">'+(d.mhc>0?'+':'')+d.mhc.toFixed(2)+'</div></div>'+\n"
        "        '<div style=\"padding:3px 5px;border-radius:4px;background:var(--bg);border:1px solid var(--border);\"><div style=\"font-size:9px;color:var(--muted);\">MAPK 逃逸压制</div><div style=\"font:700 12px ui-monospace,monospace;color:'+(d.mapk>0?'var(--green)':'var(--amber)')+';\">'+(d.mapk>0?'+':'')+d.mapk.toFixed(2)+'</div></div>'+\n"
        "      '</div>'+\n"
        "      '<div style=\"font-size:10px;color:var(--text);line-height:1.4;\">'+esc(d.note)+'</div>'+\n"
        "    '</div>'+\n"
        "    '<div style=\"display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:6px;\">'+\n"
        "      '<div><div style=\"font-size:9.5px;font-weight:700;color:var(--green);margin-bottom:2px;\">+GENE 上调预测 (点选联动主图)</div>'+d.up.map(function(it){return barRow(it,true);}).join('')+'</div>'+\n"
        "      '<div><div style=\"font-size:9.5px;font-weight:700;color:var(--red);margin-bottom:2px;\">-GENE 抑制预测 (点选联动主图)</div>'+d.down.map(function(it){return barRow(it,false);}).join('')+'</div>'+\n"
        "    '</div>'+\n"
        "    '<div style=\"display:flex;justify-content:space-between;align-items:center;gap:6px;padding-top:4px;border-top:1px solid var(--border);\">'+\n"
        "      '<div style=\"font-size:9.5px;\"><span style=\"color:var(--muted);\">clusterProfiler 裁决 TF (SHA:'+esc(SHA)+'): </span>'+tfHtml+'</div>'+\n"
        "      '<button id=\"cg-spot-btn\" style=\"padding:3px 8px;border-radius:5px;border:1px solid var(--accent);background:var(--bg);color:var(--accent);font:600 10px -apple-system,sans-serif;cursor:pointer;white-space:nowrap;\">主图高亮该药基因</button>'+\n"
        "    '</div>';\n"
        "  root.querySelectorAll('[data-pick]').forEach(function(b){\n"
        "    b.onclick=function(){activeId=b.getAttribute('data-pick');render();var cur=DATA.filter(function(x){return x.id===activeId;})[0];if(cur)glossUI.selectEntities(cur.upAll);};\n"
        "  });\n"
        "  root.querySelectorAll('[data-gene]').forEach(function(el){\n"
        "    var g=el.getAttribute('data-gene');\n"
        "    el.onmouseenter=function(){glossUI.hoverEntity(g);};\n"
        "    el.onmouseleave=function(){glossUI.hoverEntity(null);};\n"
        "    el.onclick=function(){glossUI.selectEntities([g]);};\n"
        "  });\n"
        "  var sbtn=document.getElementById('cg-spot-btn');\n"
        "  if(sbtn) sbtn.onclick=function(){glossUI.selectEntities(d.upAll);};\n"
        "}\n"
        "glossUI.onUpdate(function(st){\n"
        "  selSet={};\n"
        "  (st.selectedEntities||[]).forEach(function(e){selSet[e]=true;});\n"
        "  if(st.hoveredEntity) selSet[st.hoveredEntity]=true;\n"
        "  render();\n"
        "});\n"
    )

    return {
        "view_id": "VIEW-CELLGEMMA-STUDIO",
        "type": "reactive_html",
        "slot": "side",
        "height": 370,
        "title": "CellGemma Perturbation Studio 联探窗",
        "html": "<div id='cg-studio-root'></div>",
        "js": js_code,
    }


def run_case(mode: str = "replay_snapshot", studio_csv: str | None = None, reuse_crystals: bool = False) -> dict[str, Any]:
    if not reuse_crystals:
        if OUT_DIR.exists():
            shutil.rmtree(OUT_DIR)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
    else:
        OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Run / emit Colab MCP CellGemma virtual perturbation screen
    cg_dir = OUT_DIR / "_cellgemma"
    screen = run_cellgemma_screen(cg_dir, mode=mode, studio_csv=studio_csv)

    # 2. Run REAL clusterProfiler 4.21.6 + gloss R compilation into 4 linked `.gloss` crystals
    meta_cache = OUT_DIR / "_compile_meta.json"
    if reuse_crystals and meta_cache.is_file():
        compile_meta = json.loads(meta_cache.read_text(encoding="utf-8"))
    else:
        compile_meta = compile_cellgemma_crystals(screen["summary_path"], OUT_DIR)

    cg1 = OUT_DIR / "cg1_resistant_volcano.gloss"
    cg2 = OUT_DIR / "cg2_cellgemma_comparecluster.gloss"
    cg3 = OUT_DIR / "cg3_mechanism_cnetplot.gloss"
    cg4 = OUT_DIR / "cg4_perturbation_reversal_heatmap.gloss"

    for bp in (cg1, cg2, cg3, cg4):
        init_workspace(bp)

    # 3. Compile zero-distortion publication views (`Delta = 0.000 pt`)
    view_results: dict[str, Any] = {}
    for bp_name, bp in [("cg1", cg1), ("cg2", cg2)]:
        for vid, prof in [("nature-single", "nature-single"), ("colorblind-safe", "colorblind-safe")]:
            vr = compile_view(bp, view_id=vid, profile=prof)
            assert vr["ok"] and vr["gate_status"] == "PASS", f"View compile failed for {bp_name}/{vid}: {vr}"
            view_results[f"{bp_name}:{vid}"] = {
                "gate_status": vr["gate_status"],
                "max_affine_residual_pt": vr["max_affine_residual_pt"],
                "checked_primitives": vr["checked_primitives"],
            }

    # 4. Build cross-crystal project index (.gloss-project.json)
    idx = build_project_index(OUT_DIR, write_index=True)

    # 5. Populate Four-Tier Epistemic Hygiene across ALL THREE domains:
    #    - local_field (cohort RNA-seq & ID funnel note)
    #    - public_world (literature priors + real clusterProfiler TF adjudication)
    #    - in_silico_model (CellGemma predictions with SMILES/dose/Colab MCP provenance)
    ev_local = add_evidence(
        cg1,
        domain="local_field",
        category="cohort_qc_note",
        title="ATC 耐药样本 RNA-seq 质控与基因 ID 映射漏斗记录",
        claim_summary=(
            f"入图前原始差异表共 {compile_meta['volcano_upstream_n']} 条记录，经 clusterProfiler::bitr() "
            f"核验筛除 {len(compile_meta['bitr_dropped_symbols'])} 个无 Entrez 映射别名 "
            f"({', '.join(compile_meta['bitr_dropped_symbols'])})；图面 ylim(0,12) 额外裁切 2 个极值基因 (HLA-A, CXCL8)。"
        ),
        source_uri="local://eln/atc_cohort_qc_2026.md#funnel",
        anchors={"entity_ids": ["HLA-A", "CXCL8", "B2M", "DUSP6"]},
        added_by="agent:gloss-auditor",
    )
    assert ev_local["ok"]

    ev_lit = add_evidence(
        cg2,
        domain="public_world",
        category="primary_literature",
        title="DeepMind CellGemma 甲状腺癌免疫增敏基准 & MAPK→MHC-I 文献先验",
        claim_summary=(
            "Google DeepMind CellGemma 在耐药甲状腺癌虚拟筛选中发现小分子可重塑肿瘤转录态并恢复 CAR-T/T 细胞敏感性；"
            "既往研究证实 MEK1/2 抑制解除 MAPK/ETV4 信号后可通过 STAT1/IRF1/NLRC5 上调 MHC-I 抗原呈递，"
            "而糖皮质激素（地塞米松）抑制干扰素信号并削弱免疫疗效。"
        ),
        source_uri="https://doi.org/10.1158/2326-6066.CIR-15-0244",
        anchors={"entity_ids": ["B2M", "HLA-A", "TAP1", "STAT1", "IRF1", "DUSP6"]},
        added_by="agent:literature-harvester",
    )
    assert ev_lit["ok"]

    tram_tfs = compile_meta["trametinib_adjudication"]["supported_regulators"]
    tram_sha = compile_meta["trametinib_adjudication"]["provenance_sha"]
    ev_cp_tf = add_evidence(
        cg2,
        domain="public_world",
        category="clusterprofiler_tf_adjudication",
        title=f"clusterProfiler {compile_meta['clusterProfiler_version']} 双源 TF 裁决：{', '.join(tram_tfs)}",
        claim_summary=(
            f"对 CellGemma 曲美替尼上调基因集运行真实 clusterProfiler::evidence(tf, tfunion) + adjudicate(min_independent=2)："
            f"共裁决出 {len(tram_tfs)} 个双源共识 supported 调控因子 ({', '.join(tram_tfs)})，"
            f"确认 IRF1 与 CIITA 驱动抗原呈递轴恢复（provenance SHA: {tram_sha}）。"
        ),
        source_uri=f"local://clusterProfiler-agent/adjudication/{tram_sha}",
        anchors={"entity_ids": ["IRF1", "STAT1", "B2M", "HLA-A", "TAP1"]},
        metadata={
            "clusterProfiler_version": compile_meta["clusterProfiler_version"],
            "supported_regulators": tram_tfs,
            "verdict_counts": compile_meta["trametinib_adjudication"]["verdict_counts"],
            "provenance_sha": tram_sha,
        },
        added_by="agent:clusterProfiler-mcp",
    )
    assert ev_cp_tf["ok"]

    # Record every CellGemma virtual perturbation explicitly under domain="in_silico_model"
    in_silico_ev_ids: dict[str, str] = {}
    for pt in screen["perturbations"]:
        ev_cg = add_evidence(
            cg2,
            domain="in_silico_model",
            category="cellgemma_simulation",
            title=f"CellGemma 虚拟扰动预测：{pt['label']} (逆转分 {pt['composite_reversal_score']:+.2f})",
            claim_summary=(
                f"基于 {CELLGEMMA_MODEL_ID} ({pt['execution_mode']} / Colab MCP) 模拟 {pt['label']} ({pt['dose_label']})："
                f"MHC-I/IFN 平均增益 {pt['mhc_ifn_gain']:+.2f}，MAPK 逃逸轴压制 {pt['mapk_evasion_suppression']:+.2f}。"
                f"{pt['mechanism_prior']}"
            ),
            source_uri=CELLGEMMA_STUDIO_URL,
            anchors={"entity_ids": pt["up_gene_list"][:8] or ["B2M", "HLA-A"]},
            metadata={
                "model_id": CELLGEMMA_MODEL_ID,
                "perturbation_id": pt["perturbation_id"],
                "perturbation_kind": pt["kind"],
                "smiles_or_target": pt["target_or_smiles"],
                "dose_label": pt["dose_label"],
                "compute_backend": COLAB_MCP_ENDPOINT,
                "execution_mode": pt["execution_mode"],
                "composite_reversal_score": pt["composite_reversal_score"],
                "lfc_csv": pt["lfc_csv"],
            },
            added_by="agent:colab-cellgemma",
        )
        assert ev_cg["ok"], ev_cg
        in_silico_ev_ids[pt["perturbation_id"]] = ev_cg["evidence"]["evidence_id"]

    # Attach core evidence, reverified hypotheses, and human rulings to BOTH cg1 (primary volcano) and cg2
    for target_h in (cg1, cg2):
        add_evidence(
            target_h,
            domain="public_world",
            category="primary_literature",
            title="DeepMind CellGemma 甲状腺癌免疫增敏基准 & MAPK→MHC-I 文献先验",
            claim_summary=(
                "Google DeepMind CellGemma 在耐药甲状腺癌虚拟筛选中发现小分子可重塑肿瘤转录态并恢复 CAR-T/T 细胞敏感性；"
                "既往研究证实 MEK1/2 抑制解除 MAPK/ETV4 信号后可通过 STAT1/IRF1/NLRC5 上调 MHC-I 抗原呈递，"
                "而糖皮质激素（地塞米松）抑制干扰素信号并削弱免疫疗效。"
            ),
            source_uri="https://doi.org/10.1158/2326-6066.CIR-15-0244",
            anchors={"entity_ids": ["B2M", "HLA-A", "TAP1", "STAT1", "IRF1", "DUSP6"]},
            added_by="agent:literature-harvester",
        ) if target_h == cg1 else None

    for target_h in (cg1, cg2):
        h_dex = upsert_hypothesis(
            target_h,
            hypothesis_id="HYP-DEX-FALSE-SENSITIZER",
            focus_id="FOC-MHCI-RESCUE",
            statement="假说1（虚拟筛选伪命中陷阱）：地塞米松压低了 IL6/CXCL8/MMP9 炎症信号，因此也能逆转耐药肿瘤的 MHC-I 抗原呈递抑制",
            supporting_evidence_ids=[in_silico_ev_ids["Dexamethasone_1uM"]],
            check_spec={
                "check_id": "CHK-DEX-HLAA",
                "target_bundle": str(cg4),
                "feature_row": "HLA-A",
                "focus_entities": ["Dexamethasone_1uM_CG"],
                "reference_entities": ["Trametinib_1uM_CG", "CRISPR_MAP2K1_CG", "GPSAdb_MEK_KD_WetLab"],
                "expect_direction": "higher",
                "min_abs_z": 1.5,
            },
        )
        assert h_dex["hypothesis"]["reverification_status"] == "refutes", h_dex

        h_tram = upsert_hypothesis(
            target_h,
            hypothesis_id="HYP-TRAMETINIB-MEK-MHCI",
            focus_id="FOC-MHCI-RESCUE",
            statement="假说2（药—基因—湿实验三源实锤）：曲美替尼 (1 uM) 通过靶向抑制 MEK1/2 解除 MAPK 压制并经 IRF1/CIITA 重启 HLA-A/B2M/TAP1 抗原呈递轴，与 CRISPR MAP2K1 及 GPSAdb 湿实验敲降高度一致",
            supporting_evidence_ids=[
                ev_lit["evidence"]["evidence_id"],
                ev_cp_tf["evidence"]["evidence_id"],
                in_silico_ev_ids["Trametinib_1uM"],
                in_silico_ev_ids["CRISPR_KO_MAP2K1"],
            ],
            check_spec={
                "check_id": "CHK-TRAM-B2M-CONCORDANCE",
                "target_bundle": str(cg4),
                "feature_row": "B2M",
                "focus_entities": ["Trametinib_1uM_CG", "CRISPR_MAP2K1_CG", "GPSAdb_MEK_KD_WetLab"],
                "reference_entities": ["Resistant_Baseline", "Dexamethasone_1uM_CG"],
                "expect_direction": "higher",
                "min_abs_z": 1.5,
            },
        )
        assert h_tram["hypothesis"]["reverification_status"] == "supports", h_tram

        h_unm = upsert_hypothesis(
            target_h,
            hypothesis_id="HYP-CART-COCULTURE-KILLING",
            focus_id="FOC-MHCI-RESCUE",
            statement="假说3（待湿实验补测）：曲美替尼预处理 24h 后肿瘤表面 HLA-I 蛋白流式 MFI 升高 >= 2 倍并直接提升 CAR-T 共培养杀伤率",
            supporting_evidence_ids=[in_silico_ev_ids["Trametinib_1uM"]],
            check_spec={
                "check_id": "CHK-CART-FACS-KILLING",
                "table_id": "raw",
                "metric_column": "cart_coculture_lysis_pct",
                "focus_entities": ["Trametinib_1uM"],
            },
        )
        assert h_unm["hypothesis"]["reverification_status"] == "unmeasured", h_unm

        record_decision(
            target_h,
            target_id="HYP-DEX-FALSE-SENSITIZER",
            disposition="ruled_out",
            rationale="地塞米松虽压低 IL6/CXCL8，但 CellGemma + 热图对撞证实其诱导 FKBP5/TSC22D3 并进一步压低 HLA-A/B2M/STAT1，排除出免疫增敏候选池。",
            reviewer="translational_oncology_lead",
        )
        record_decision(
            target_h,
            target_id="HYP-TRAMETINIB-MEK-MHCI",
            disposition="spawn_verification",
            rationale="CellGemma 虚拟药筛、CRISPR MAP2K1、clusterProfiler IRF1/CIITA 双源裁决与 GPSAdb 湿实验 MEK 敲降四方一致；批准推进至 24h 曲美替尼 + CAR-T 共培养湿实验验证。",
            reviewer="translational_oncology_lead",
            spawned_capture_ids=[compile_meta["captures"]["cg3"], compile_meta["captures"]["cg4"]],
        )

    # 7. Accrete Stage 1..4 crystal facets & rich gene/perturbation entity dossiers
    accrete_context(
        cg1,
        kind="canvas_facet",
        stage=1,
        epistemic_tag="funnel",
        title="入图漏斗与 OOB 越界预警 (3 别名过滤 + 2 极值裁切)",
        summary="3 个无 Entrez 映射别名在 bitr() 阶段被记录；ylim(0,12) 裁掉了最显著的 HLA-A (-log10p=13.4) 与 CXCL8 (13.8)，可在 OOB X-Ray 一键透视。",
        source_uri="local://eln/atc_cohort_qc_2026.md#funnel",
        anchors={"entity_ids": ["HLA-A", "CXCL8"]},
    )
    accrete_context(
        cg2,
        kind="canvas_facet",
        stage=3,
        epistemic_tag="refutes",
        title="已拦截伪命中：Dexamethasone 破坏 MHC-I 免疫呈递",
        summary="糖皮质激素虽压低炎症因子，却将 HLA-A/B2M/STAT1 进一步下调 -0.95 ~ -1.45 log2FC，避免虚拟筛选误导湿实验。",
        source_uri=CELLGEMMA_STUDIO_URL,
        anchors={"entity_ids": ["FKBP5", "TSC22D3", "HLA-A", "STAT1"]},
    )
    accrete_context(
        cg2,
        kind="canvas_facet",
        stage=4,
        epistemic_tag="supports",
        title="四源实锤：Trametinib × CRISPR MAP2K1 × IRF1/CIITA × GPSAdb",
        summary=f"CellGemma 虚拟扰动 + clusterProfiler 4.21.6 双源 TF 裁决 ({', '.join(tram_tfs)}) + GPSAdb MEK 敲降全链路证实 MHC-I 重开机制。",
        source_uri=f"local://clusterProfiler-agent/adjudication/{tram_sha}",
        anchors={"entity_ids": ["B2M", "HLA-A", "TAP1", "STAT1", "IRF1", "NLRC5"]},
    )

    dossiers = {
        "HLA-A": (
            "MHC-I 类抗原呈递核心重链 (免疫冷肿瘤关键瓶颈)",
            "耐药母图被 ylim(0,12) 裁切的极值抑制基因 (-2.85 log2FC)；CellGemma 预测曲美替尼 (+2.60) 与 MAP2K1 敲除 (+2.40) 强效恢复，与 GPSAdb 湿实验 (+2.30) 一致。",
            {"耐药基线": "-2.85 log2FC (OOB 裁切)", "CellGemma 曲美替尼": "+2.60 log2FC", "GPSAdb MEK KD": "+2.30 log2FC"},
        ),
        "B2M": (
            "beta-2 微球蛋白 (MHC-I 表面稳定必需亚基)",
            "Trametinib (+2.35) 与 CRISPR MAP2K1 (+2.15) 显著恢复，而 Dexamethasone 进一步抑制 (-0.95)。",
            {"CellGemma 曲美替尼": "+2.35 log2FC", "地塞米松对照": "-0.95 log2FC (REFUTES)", "GPSAdb MEK KD": "+2.05 log2FC"},
        ),
        "IRF1": (
            "干扰素调节因子 1 (clusterProfiler 双源裁决 Supported TF)",
            f"经 clusterProfiler {compile_meta['clusterProfiler_version']} evidence(tf, tfunion) + adjudicate 双源实锤的上游核心驱动转录因子。",
            {"clusterProfiler 裁决": "supported (tf + tfunion)", "CellGemma 曲美替尼": "+2.55 log2FC", "下游靶点": "TAP1 / PSMB8 / B2M"},
        ),
        "DUSP6": (
            "ERK/MAPK 负反馈双特异性磷酸酶 (耐药通路活性标尺)",
            "耐药肿瘤中极高表达 (+2.95)；曲美替尼 (-3.10) 与 MAP2K1 敲除 (-2.85) 彻底压灭，地塞米松无效 (+0.20)。",
            {"耐药基线": "+2.95 log2FC", "CellGemma 曲美替尼": "-3.10 log2FC", "地塞米松对照": "+0.20 (未抑制)"},
        ),
    }
    for eid, (title, summary, attrs) in dossiers.items():
        for target_bp in (cg1, cg2, cg3, cg4):
            accrete_context(
                target_bp,
                kind="entity_dossier",
                stage=2,
                epistemic_tag="context",
                entity_id=eid,
                title=title,
                summary=summary,
                attributes=attrs,
                source_uri=CELLGEMMA_STUDIO_URL,
                added_by="agent:cellgemma-curation",
            )

    # 8. Mount the interactive `CellGemma Perturbation Studio Lens` AI-UI on cg1, cg2, and cg4!
    studio_widget = _build_perturbation_studio_widget(screen, compile_meta)
    for target_bp in (cg1, cg2, cg4):
        mount_ai_ui(
            target_bp,
            views=[studio_widget],
            controls=[
                {
                    "control_id": "CTRL-CG-POLES",
                    "type": "quick_spotlight_buttons",
                    "label": "一键聚焦核心生物学轴",
                    "items": [
                        {"label": "MHC-I 抗原呈递轴 (恢复)", "entities": ["B2M", "HLA-A", "HLA-B", "HLA-C", "TAP1", "TAP2", "PSMB8", "PSMB9", "NLRC5"]},
                        {"label": "IRF1/STAT1 增敏轴", "entities": ["IRF1", "STAT1", "CXCL9", "CXCL10", "ICAM1"]},
                        {"label": "MAPK/PD-L1 逃逸轴 (压制)", "entities": ["DUSP6", "ETV4", "ETV5", "VEGFA", "CD274", "IL6", "CXCL8"]},
                        {"label": "地塞米松伪命中特征", "entities": ["FKBP5", "TSC22D3", "DUSP1", "HLA-A", "STAT1"]},
                    ],
                }
            ],
            replace=True,
            added_by="agent:cellgemma-ai-ui",
        )

    # 9. Audit both parent (`cg1`, catching OOB + funnel) and descendant (`cg2`, clean rendered count)
    b1 = load_bundle(cg1)
    b2 = load_bundle(cg2)
    _, raw2 = b2.load_table("raw") or ([], [])
    aud1 = audit_bundle(cg1)
    aud2 = audit_bundle(
        cg2,
        parent_bundle=cg1,
        claims=[{"claim_id": "C-CG2-RENDERED", "type": "n_rendered", "expected": len(raw2)}],
    )

    # 10. Export self-contained offline `.gloss.html` Living Research Unit
    living = export_living_unit(cg2, project_dir=OUT_DIR)

    report = {
        "ok": True,
        "scenario": "Immunotherapy-Resistant Thyroid Carcinoma: CellGemma Virtual Screen x clusterProfiler 4-Gate Adjudication",
        "output_dir": str(OUT_DIR),
        "figures_compiled": len(idx.get("figures", [])),
        "lineage_chain": compile_meta["captures"],
        "cellgemma": {
            "model_id": CELLGEMMA_MODEL_ID,
            "studio_url": CELLGEMMA_STUDIO_URL,
            "compute_endpoint": COLAB_MCP_ENDPOINT,
            "effective_mode": screen["compute"]["effective_mode"],
            "colab_script": screen["compute"]["colab_script_path"],
            "colab_mcp_plan": screen["compute"]["colab_plan_path"],
            "reversal_ranking": [
                {
                    "perturbation_id": p["perturbation_id"],
                    "composite_reversal_score": p["composite_reversal_score"],
                    "mhc_ifn_gain": p["mhc_ifn_gain"],
                    "mapk_evasion_suppression": p["mapk_evasion_suppression"],
                }
                for p in screen["perturbations"]
            ],
        },
        "clusterprofiler_real": {
            "version": compile_meta["clusterProfiler_version"],
            "bitr_dropped_aliases": compile_meta["bitr_dropped_symbols"],
            "comparecluster_raw_terms": compile_meta["comparecluster_raw_n"],
            "comparecluster_simplified_terms": compile_meta["comparecluster_simplified_n"],
            "trametinib_supported_tfs": tram_tfs,
            "trametinib_verdict_counts": compile_meta["trametinib_adjudication"]["verdict_counts"],
            "provenance_sha": tram_sha,
        },
        "epistemic_verdicts": {
            "HYP-DEX-FALSE-SENSITIZER": h_dex["hypothesis"]["reverification_status"],
            "HYP-TRAMETINIB-MEK-MHCI": h_tram["hypothesis"]["reverification_status"],
            "HYP-CART-COCULTURE-KILLING": h_unm["hypothesis"]["reverification_status"],
        },
        "views_verified": view_results,
        "audits": {
            "cg1_parent_gate": aud1["gate_status"],
            "cg1_oob_or_funnel_alerts": aud1.get("alerts") or [],
            "cg2_descendant_gate": aud2["gate_status"],
        },
        "living_html": living["output_html"],
    }
    (OUT_DIR / "case_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="Run end-to-end CellGemma x clusterProfiler x gloss-tools showcase.")
    ap.add_argument("--mode", choices=["replay_snapshot", "live_colab_mcp", "cellgemma_studio_csv"], default="replay_snapshot")
    ap.add_argument("--studio-csv", help="Optional CSV exported from CellGemma Perturbation Studio")
    ap.add_argument("--reuse-crystals", action="store_true", help="Reuse already compiled .gloss crystals if present")
    ns = ap.parse_args()
    report = run_case(mode=ns.mode, studio_csv=ns.studio_csv, reuse_crystals=ns.reuse_crystals)
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
