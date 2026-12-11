#!/usr/bin/env python3
"""Author and validate `gloss-living/v1` specs across the HCC, H5N1, and IBD showcases,
then re-export both multi-figure Manuscript Plates and lightweight single-figure review HTMLs.
"""

from __future__ import annotations

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "packages" / "engine" / "src"))

from gloss_tools import export_living_unit, put_artifact  # noqa: E402


HCC_SPEC = {
    "grammar": "gloss-living/v1",
    "title": "肝癌抗 PD-1 耐药跨组学交互组图（Cancer Cell 修回版）",
    "surface": {
        "type": "manuscript-plate",
        "layout": "(c1_oncoprint_landscape | c3_afp_ggbreak) / (c4_tcell_myeloid_vert | c6_km_survival)",
        "legend": (
            "高突变负荷耐药患者 @entity(HCC_P19) 在突变全景（@figure(c1_oncoprint_landscape)）中携带 @entity(TP53) 与 @entity(ARID1A) 共突变，"
            "但在断轴临床分布（@figure(c3_afp_ggbreak)）中呈显著免疫逃逸特征；经回炉核验已证伪 FFPE 批次质量假说 @hypothesis(HYP-FFPE-BATCH-RIN)（参见 @evidence(EV-001)），"
            "双热图（@figure(c4_tcell_myeloid_vert)）与生存分析（@figure(c6_km_survival)）共同支持 @entity(SPP1) / @entity(CXCL9) 髓系排斥轴 @hypothesis(HYP-SPP1-CXCL9-AXIS)（@evidence(EV-002)）。"
        ),
        "steps": [
            {
                "step_id": "hcc_step_1",
                "title": "异常高 TMB 耐药病例浮现",
                "summary": "在突变全景与 AFP 断轴散点中，高 TMB 患者 @entity(HCC_P19) 反常归入无响应组，触发跨组学追查。",
                "figures": ["c1_oncoprint_landscape", "c3_afp_ggbreak"],
                "highlight_entities": ["HCC_P19"],
            },
            {
                "step_id": "hcc_step_2",
                "title": "回炉证伪 FFPE 批次降解假说",
                "summary": "核对实验质控依据 @evidence(EV-001) 与队列 RIN 分布，明确排除批次假说 @hypothesis(HYP-FFPE-BATCH-RIN)，避免归因偏差。",
                "figures": ["c3_afp_ggbreak", "c4_tcell_myeloid_vert"],
                "highlight_entities": ["HCC_P19"],
                "focus_hypothesis": "HYP-FFPE-BATCH-RIN",
            },
            {
                "step_id": "hcc_step_3",
                "title": "锁定 SPP1/CXCL9 髓系免疫排斥轴",
                "summary": "双热图与下游生存队列共同验证 @entity(SPP1) 升高伴随 @entity(CXCL9) 抑制（@hypothesis(HYP-SPP1-CXCL9-AXIS)），驱动耐药与不良预后。",
                "figures": ["c4_tcell_myeloid_vert", "c6_km_survival"],
                "highlight_entities": ["HCC_P19", "SPP1", "CXCL9"],
                "focus_hypothesis": "HYP-SPP1-CXCL9-AXIS",
            },
        ],
    },
    "selections": {
        "tmb_gate": {
            "trigger": "cutoff_gate",
            "label": "TMB 高负荷阈值标尺 (mut/Mb)",
            "bind": {"figure": "c3_afp_ggbreak", "table": "raw", "field": "tmb_mut_mb", "op": "gte"},
            "init": 8.0,
            "domain": [1.2, 14.6],
            "step": 0.2,
            "scope": "display_subset",
        }
    },
    "views": [
        {"zone": "in_coord", "figure": "c3_afp_ggbreak", "mark": "ThresholdRule", "from": "tmb_gate", "projection": "dim_unmatched"},
        {"zone": "in_coord", "figure": "c4_tcell_myeloid_vert", "mark": "MatrixCrosshair", "projection": "highlight"},
        {"zone": "context_rail", "figure": "c3_afp_ggbreak", "slot_order": "contrast", "mark": "FunnelStepBar", "when": "always"},
        {"zone": "context_rail", "figure": "c3_afp_ggbreak", "table": "raw", "fields": ["tmb_mut_mb", "afp_ng_ml", "rin"], "slot_order": "contrast", "mark": "GroupContrastCard", "when": "has_selection"},
        {"zone": "context_rail", "figure": "c4_tcell_myeloid_vert", "slot_order": "epistemic", "mark": "EpistemicBalanceTree", "when": "always", "include_refuted": True},
        {"zone": "context_rail", "slot_order": "discourse", "mark": "EntityMetroStrip", "when": "has_selection"},
    ],
}

H5N1_SPEC = {
    "grammar": "gloss-living/v1",
    "title": "H5N1 跨物种进化树与 PB2 适应突变交互组图",
    "surface": {
        "type": "manuscript-plate",
        "layout": "(h1_h5n1_rect_tree | h2_tree_ic50_aplot) / (h3_polar_multiring | h4_viewclade_mammal)",
        "legend": (
            "系统发育树（@figure(h1_h5n1_rect_tree)）与药物敏感性对齐轨（@figure(h2_tree_ic50_aplot)）揭示人源分离株 @entity(A/human/TX/18/2024) "
            "与牛源 @entity(A/cattle/TX/12/2024)、猫源 @entity(A/cat/TX/15/2024) 紧密聚于同一哺乳动物适应亚簇；"
            "已结合测序深度与质控记录 @evidence(EV-001) 排除实验室批次污染假说 @hypothesis(HYP-LAB-BATCH)，"
            "多环进化树（@figure(h3_polar_multiring)）与局部放大支（@figure(h4_viewclade_mammal)）支持 PB2 跨宿主演化机制 @hypothesis(HYP-PB2-MAMMAL-CLADE)（@evidence(EV-002)）。"
        ),
        "steps": [
            {
                "step_id": "h5n1_step_1",
                "title": "哺乳动物跨宿主分支定位",
                "summary": "在主进化树点击哺乳动物分支节点，同步高亮人源 @entity(A/human/TX/18/2024) 与牛/猫分离株及 IC50 耐药分布。",
                "figures": ["h1_h5n1_rect_tree", "h2_tree_ic50_aplot"],
                "highlight_entities": ["A/human/TX/18/2024", "A/cattle/TX/12/2024", "A/cat/TX/15/2024"],
            },
            {
                "step_id": "h5n1_step_2",
                "title": "排除批次伪影并锁定 PB2 突变簇",
                "summary": "依据 @evidence(EV-001) 证伪批次假说 @hypothesis(HYP-LAB-BATCH)，在环状多圈图与放大亚支确认 @hypothesis(HYP-PB2-MAMMAL-CLADE)。",
                "figures": ["h3_polar_multiring", "h4_viewclade_mammal"],
                "highlight_entities": ["A/human/TX/18/2024", "A/cattle/TX/12/2024"],
                "focus_hypothesis": "HYP-PB2-MAMMAL-CLADE",
            },
        ],
    },
    "selections": {
        "ic50_gate": {
            "trigger": "cutoff_gate",
            "label": "奥司他韦 IC50 敏感性阈值 (nM)",
            "bind": {"figure": "h1_h5n1_rect_tree", "table": "raw", "field": "oseltamivir_ic50_nM", "op": "gte"},
            "init": 5.0,
            "domain": [0.62, 14.8],
            "step": 0.2,
            "scope": "display_subset",
        }
    },
    "views": [
        {"zone": "in_coord", "figure": "h1_h5n1_rect_tree", "mark": "CladeHotspots", "projection": "dim_unmatched"},
        {"zone": "in_coord", "figure": "h1_h5n1_rect_tree", "mark": "ThresholdRule", "from": "ic50_gate", "projection": "dim_unmatched"},
        {"zone": "context_rail", "figure": "h1_h5n1_rect_tree", "table": "raw", "fields": ["oseltamivir_ic50_nM", "seq_depth_x"], "slot_order": "contrast", "mark": "GroupContrastCard", "when": "has_selection"},
        {"zone": "context_rail", "figure": "h3_polar_multiring", "slot_order": "epistemic", "mark": "EpistemicBalanceTree", "when": "always", "include_refuted": True},
        {"zone": "context_rail", "slot_order": "discourse", "mark": "EntityMetroStrip", "when": "has_selection"},
    ],
}

IBD_SPEC = {
    "grammar": "gloss-living/v1",
    "title": "溃疡性结肠炎抗 TNF 原发无应答：菌群胆汁酸—FXR—肠屏障跨组学活图",
    "surface": {
        "type": "manuscript-plate",
        "layout": "(ibd1_mucosa_enrichment | ibd2_barrier_gsea) / (ibd4_cohort_multiomics_heatmap | ibd5_clostridia_ggtree)",
        "legend": (
            "常规肠黏膜富集气泡图（@figure(ibd1_mucosa_enrichment)）按 Top 20 截断并经筛选漏斗披露全量 482 条通路，"
            "全排位 GSEA（@figure(ibd2_barrier_gsea)）补回温和协同下调的紧连接前导基因 @entity(TJP1) 与 @entity(OCLN)；"
            "36 例多轨热图（@figure(ibd4_cohort_multiomics_heatmap)）与 28 株梭菌进化树（@figure(ibd5_clostridia_ggtree)）共同锁定异常患者 "
            "@entity(UC_019) 中 @entity(NR1H4) / @entity(FGF19) 坍塌伴随 @entity(OSM) 飙升的主机制 @hypothesis(HYP-BAICD-FXR-OSM-AXIS)（@evidence(EV-002)），"
            "同时在回炉核验中明确证伪冬季采样批次偏倚 @hypothesis(HYP-WINTER-BATCH-BIAS)（@evidence(EV-001)），"
            "并如实标注未测蛋白边界 @hypothesis(HYP-CRYPT-FXR-PROTEIN-IHC)。"
        ),
        "steps": [
            {
                "step_id": "ibd_step_1",
                "title": "漏斗查真与 GSEA 补回肠屏障",
                "summary": "从筛选漏斗（482→20）抓出硬阈值与别名陷阱，在全排位 GSEA 曲线中锁定紧连接前导基因 @entity(TJP1)、@entity(OCLN) 与 @entity(NR1H4)。",
                "figures": ["ibd1_mucosa_enrichment", "ibd2_barrier_gsea"],
                "highlight_entities": ["TJP1", "OCLN", "NR1H4"],
            },
            {
                "step_id": "ibd_step_2",
                "title": "树枝直点与 DCA 阈值定位异常菌株",
                "summary": "在 28 株梭菌进化树直点 baiCD 缺失单系亚簇并拖动 DCA 标尺，锁定 @entity(C_scindens_UC019)，并与枢纽网络中的 @entity(OSM) / @entity(NR1H4) 联动。",
                "figures": ["ibd5_clostridia_ggtree", "ibd3_axis_cnetplot"],
                "highlight_entities": ["C_scindens_UC019", "OSM", "NR1H4"],
            },
            {
                "step_id": "ibd_step_3",
                "title": "跨图对撞证伪批次偏倚并锁死主轴",
                "summary": "依据台账 @evidence(EV-001) 当场证伪冬季批次假说 @hypothesis(HYP-WINTER-BATCH-BIAS)，双图同屏验证 @entity(UC_019) 的胆汁酸—FXR—OSM 耐药级联。",
                "figures": ["ibd4_cohort_multiomics_heatmap", "ibd5_clostridia_ggtree"],
                "highlight_entities": ["UC_019", "OSM", "NR1H4"],
                "focus_hypothesis": "HYP-WINTER-BATCH-BIAS",
            },
            {
                "step_id": "ibd_step_4",
                "title": "46 例扩展队列无损重放与生存终验",
                "summary": "核准 52 周生存队列（n = 36）并将双栏色盲视图 2 秒无损重放至 46 例外部验证热图，跨队列复现 @hypothesis(HYP-BAICD-FXR-OSM-AXIS)。",
                "figures": ["ibd6_relapse_km", "ibd4_cohort_multiomics_heatmap_v2"],
                "highlight_entities": ["UC_019", "OSM"],
                "focus_hypothesis": "HYP-BAICD-FXR-OSM-AXIS",
            },
        ],
    },
    "selections": {
        "rank_gate": {
            "trigger": "cutoff_gate",
            "label": "GSEA 紧连接前导基因排位标尺 (Rank)",
            "bind": {"figure": "ibd2_barrier_gsea", "table": "raw_layer3", "field": "Rank", "op": "gte"},
            "init": 12000,
            "domain": [11420, 14560],
            "step": 100,
            "scope": "display_subset",
        },
        "dca_gate": {
            "trigger": "cutoff_gate",
            "label": "次级胆汁酸 DCA 耗竭阈值 (μM)",
            "bind": {"figure": "ibd5_clostridia_ggtree", "table": "raw", "field": "dca_uM", "op": "lte"},
            "init": 18.0,
            "domain": [4.2, 59.0],
            "step": 0.5,
            "scope": "display_subset",
        },
    },
    "views": [
        {"zone": "in_coord", "figure": "ibd2_barrier_gsea", "mark": "ThresholdRule", "from": "rank_gate", "projection": "dim_unmatched"},
        {"zone": "in_coord", "figure": "ibd5_clostridia_ggtree", "mark": "CladeHotspots", "projection": "dim_unmatched"},
        {"zone": "context_rail", "figure": "ibd1_mucosa_enrichment", "slot_order": "contrast", "mark": "FunnelStepBar", "when": "always"},
        {"zone": "context_rail", "figure": "ibd5_clostridia_ggtree", "table": "raw", "fields": ["dca_uM"], "slot_order": "contrast", "mark": "GroupContrastCard", "when": "has_selection"},
        {"zone": "context_rail", "figure": "ibd4_cohort_multiomics_heatmap", "slot_order": "epistemic", "mark": "EpistemicBalanceTree", "when": "always", "include_refuted": True},
        {"zone": "context_rail", "slot_order": "discourse", "mark": "EntityMetroStrip", "when": "has_selection"},
    ],
}


def main() -> int:
    jobs = [
        (
            "HCC",
            REPO_ROOT / "showcase" / "output_hcc_story",
            "hcc-living-plate-spec",
            HCC_SPEC,
            [
                ("c4_tcell_myeloid_vert.gloss", "CancerCell_Revision_HCC_Living_Unit.gloss.html", True, "manuscript-plate"),
                ("c4_tcell_myeloid_vert.gloss", "c4_single_review.gloss.html", False, "workbench"),
            ],
        ),
        (
            "H5N1",
            REPO_ROOT / "showcase" / "output_h5n1_story",
            "h5n1-living-plate-spec",
            H5N1_SPEC,
            [
                ("h3_polar_multiring.gloss", "h3_polar_multiring.gloss.html", True, "manuscript-plate"),
            ],
        ),
        (
            "IBD",
            REPO_ROOT / "showcase" / "output_ibd_story",
            "ibd-living-plate-spec",
            IBD_SPEC,
            [
                ("ibd4_cohort_multiomics_heatmap.gloss", "IBD_AntiTNF_MultiOmics_Living_Unit.gloss.html", True, "manuscript-plate"),
                ("ibd4_cohort_multiomics_heatmap.gloss", "IBD_Heatmap_Single_Review.gloss.html", False, "workbench"),
            ],
        ),
    ]

    for name, pdir, art_id, spec, exports in jobs:
        r_put = put_artifact(
            pdir,
            artifact_id=art_id,
            content=spec,
            kind="living_spec",
            slot="headless",
            title=spec["title"],
            summary=f"Validated gloss-living/v1 plate + story spec for {name}.",
            tags=["living-grammar", "manuscript-plate", "scrolly-story"],
        )
        assert r_put["ok"], f"{name} living_spec failed grammar gate: {r_put}"
        print(f"[{name}] put living_spec -> {r_put['gate_status']} | budget={r_put['grammar_validation']['budget_usage']}")

        for bundle_name, out_name, include_proj, surf in exports:
            exp = export_living_unit(
                pdir / bundle_name,
                out_html_path=pdir / out_name,
                project_dir=pdir if include_proj else None,
                include_project_crystals=include_proj,
                compress=True,
                surface=surf,
            )
            assert exp["ok"], f"Export failed for {out_name}: {exp}"
            kb = exp["bytes"] / 1024.0
            print(f"   exported {out_name}: {kb:,.1f} KB | surface={exp['default_surface']} | spec={exp['living_spec_source']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
