#!/usr/bin/env python3
"""Zero-dependency static site builder for the `gloss-tools` GitHub Pages portal.

Assembles a self-contained static site into `dist/pages` (or `--out <dir>`):
  - Copies pure-static portal files from `site/`
  - Bundles/copies the zero-backend 5-primitive Canvas container to `canvas/index.html`
  - Pre-compiles `docs/` Markdown specs + `CHANGELOG.md` into searchable JSON/HTML under `docs-data/`
  - Introspects live MCP tools, prompts, resources, Skills, and `evals/results/scorecard.json` into `data/`
  - Optionally exports freshly built `.gloss.html` Living Research Unit demos + crisp SVG previews (`--with-demos`)
  - Optionally preserves pre-built `demos/` and `assets/previews/` from an existing `gh-pages` checkout (`--preserve-demos-from`)
"""

from __future__ import annotations

import argparse
import base64
import gzip
import html as html_lib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
ENGINE_SRC = REPO_ROOT / "packages" / "engine" / "src"
MCP_SRC = REPO_ROOT / "packages" / "mcp" / "src"
CANVAS_DIR = REPO_ROOT / "packages" / "canvas"
SITE_SRC = REPO_ROOT / "site"
REPO_GITHUB_URL = "https://github.com/YuLab-SMU/gloss-tools"

for p in (str(ENGINE_SRC), str(MCP_SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


DOC_CATALOG: list[dict[str, str]] = [
    {
        "slug": "guide-what-is-gloss",
        "path": "docs/guide/01-what-is-gloss.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "01 · 3 分钟认识 Gloss",
        "title_en": "01 · What is Gloss (3-Min Intro)",
    },
    {
        "slug": "guide-quickstart",
        "path": "docs/guide/02-quickstart-5min.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "02 · 5 分钟上手：一句话接入 AI",
        "title_en": "02 · 5-Minute Quickstart",
    },
    {
        "slug": "guide-plotting-audit",
        "path": "docs/guide/03-plotting-and-auditing.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "03 · 日常画图与自动排雷",
        "title_en": "03 · Everyday Plotting & Silent-Drop Audit",
    },
    {
        "slug": "guide-point-investigate",
        "path": "docs/guide/04-point-and-investigate.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "04 · 圈选破案与交互探索",
        "title_en": "04 · Point-to-Ask Investigation",
    },
    {
        "slug": "guide-publication-revision",
        "path": "docs/guide/05-publication-and-revision.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "05 · 投稿改版与审稿修回",
        "title_en": "05 · Publication Styling & Revision Diff",
    },
    {
        "slug": "guide-reviewer-sharing",
        "path": "docs/guide/06-reviewer-and-sharing.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "06 · 导师/审稿人免装指南与安全分享",
        "title_en": "06 · Reviewer Guide & Safe Sharing",
    },
    {
        "slug": "guide-faq-prompts",
        "path": "docs/guide/07-faq-and-prompts.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "07 · 常见问题与人话指令速查",
        "title_en": "07 · FAQ & Everyday Prompt Cheat Sheet",
    },
    {
        "slug": "guide-publication-studio",
        "path": "docs/guide/08-publication-studio-editing.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "08 · 告别 Illustrator：出版级画布精修与多图拼版",
        "title_en": "08 · Publication Studio & Multi-Panel Plate Composer",
    },
    {
        "slug": "guide-canvas-reading",
        "path": "docs/canvas-reading.md",
        "group_zh": "用户教程",
        "group_en": "User Guide",
        "title_zh": "09 · 读图、集合成员与跨图追踪",
        "title_en": "09 · Reading Figures and Tracing Members Across Charts",
    },
    {
        "slug": "agent-setup",
        "path": "docs/agent-setup.md",
        "group_zh": "接入与实战案例",
        "group_en": "Setup & Stories",
        "title_zh": "Agent 自动接入执行手册",
        "title_en": "Agent Automated Setup Manual",
    },
    {
        "slug": "story-h5n1-phylogeny",
        "path": "docs/stories/01-lin-che-h5n1-phylogeny.md",
        "group_zh": "接入与实战案例",
        "group_en": "Setup & Stories",
        "title_zh": "实战一 · H5N1 进化树破案与跨年重放",
        "title_en": "Story 01 · H5N1 Phylogeny Investigation",
    },
    {
        "slug": "story-hcc-revision",
        "path": "docs/stories/02-dr-lin-hcc-multiomics-revision.md",
        "group_zh": "接入与实战案例",
        "group_en": "Setup & Stories",
        "title_zh": "实战二 · Cancer Cell 十四天修回夜战",
        "title_en": "Story 02 · Cancer Cell Multi-Omics Revision",
    },
    {
        "slug": "story-prof-zhou-redteam",
        "path": "docs/stories/03-prof-zhou-gloss-redteam-critique.md",
        "group_zh": "接入与实战案例",
        "group_en": "Setup & Stories",
        "title_zh": "实战三 · 博导审稿人 30 分钟红队实测",
        "title_en": "Story 03 · Advisor Red-Team Critique",
    },
    {
        "slug": "docs-overview",
        "path": "docs/README.md",
        "group_zh": "架构设计与开发参考",
        "group_en": "Architecture & Specs",
        "title_zh": "文档全景导航与核心术语表",
        "title_en": "Documentation Map & Glossary",
    },
    {
        "slug": "product-vision",
        "path": "docs/product-vision.md",
        "group_zh": "愿景与架构",
        "group_en": "Vision & Architecture",
        "title_zh": "产品愿景与战略定位",
        "title_en": "Product Vision & Positioning",
    },
    {
        "slug": "architecture",
        "path": "docs/architecture.md",
        "group_zh": "愿景与架构",
        "group_en": "Vision & Architecture",
        "title_zh": "总体系统架构与开放协议契约",
        "title_en": "System Architecture & Open Contract",
    },
    {
        "slug": "roadmap",
        "path": "docs/roadmap.md",
        "group_zh": "愿景与架构",
        "group_en": "Vision & Architecture",
        "title_zh": "全景产品地图与分阶段演进路线图",
        "title_en": "Roadmap & Milestones",
    },
    {
        "slug": "upgrade-plan",
        "path": "docs/upgrade-plan.md",
        "group_zh": "愿景与架构",
        "group_en": "Vision & Architecture",
        "title_zh": "科研图表修回升级方案",
        "title_en": "Figure Revision Upgrade Plan",
    },
    {
        "slug": "upgrade-acceptance",
        "path": "docs/upgrade-acceptance.md",
        "group_zh": "愿景与架构",
        "group_en": "Vision & Architecture",
        "title_zh": "实施与验收手册",
        "title_en": "Implementation and Acceptance Guide",
    },
    {
        "slug": "kernel-contract-v1.3",
        "path": "docs/kernel-contract-v1.3.md",
        "group_zh": "愿景与架构",
        "group_en": "Vision & Architecture",
        "title_zh": "上游 gloss 内核协同升级契约 v1.3",
        "title_en": "Upstream Kernel Contract v1.3",
    },
    {
        "slug": "migration-from-core",
        "path": "docs/migration-from-core.md",
        "group_zh": "愿景与架构",
        "group_en": "Vision & Architecture",
        "title_zh": "从上游内核平滑迁移指南",
        "title_en": "Migration Guide from Core",
    },
    {
        "slug": "01-engine-and-audit",
        "path": "docs/modules/01-engine-and-audit.md",
        "group_zh": "六大核心模块规范",
        "group_en": "Core Module Specs",
        "title_zh": "01 · 核心引擎、渐进查询与可信度审计护栏",
        "title_en": "01 · Engine, Progressive Query & Audit",
    },
    {
        "slug": "02-semantic-view-engine",
        "path": "docs/modules/02-semantic-view-engine.md",
        "group_zh": "六大核心模块规范",
        "group_en": "Core Module Specs",
        "title_zh": "02 · 语义场景图与约束式智能呈现引擎",
        "title_en": "02 · Semantic View Engine & Replay",
    },
    {
        "slug": "03-cognition-and-graph",
        "path": "docs/modules/03-cognition-and-graph.md",
        "group_zh": "六大核心模块规范",
        "group_en": "Core Module Specs",
        "title_zh": "03 · 焦点探针、认识论账本与跨图语义网",
        "title_en": "03 · Cognition Ledger & Semantic Graph",
    },
    {
        "slug": "04-agent-interfaces",
        "path": "docs/modules/04-agent-interfaces.md",
        "group_zh": "六大核心模块规范",
        "group_en": "Core Module Specs",
        "title_zh": "04 · CLI、MCP Server、Skills 与 Hooks",
        "title_en": "04 · Agent Interfaces (CLI/MCP/Skills)",
    },
    {
        "slug": "05-canvas-and-living-unit",
        "path": "docs/modules/05-canvas-and-living-unit.md",
        "group_zh": "六大核心模块规范",
        "group_en": "Core Module Specs",
        "title_zh": "05 · 五大底层原语主容器与离线活研究单元",
        "title_en": "05 · 5-Primitive Canvas & Living Unit",
    },
    {
        "slug": "06-showcase-and-evals",
        "path": "docs/modules/06-showcase-and-evals.md",
        "group_zh": "六大核心模块规范",
        "group_en": "Core Module Specs",
        "title_zh": "06 · 双主线标杆案例与受控实证评测基准",
        "title_en": "06 · Showcases & Empirical Evals",
    },
    {
        "slug": "changelog",
        "path": "CHANGELOG.md",
        "group_zh": "版本记录",
        "group_en": "Releases",
        "title_zh": "版本与工程变更记录 (Changelog)",
        "title_en": "Changelog",
    },
]

DEMO_SPECS: list[dict[str, Any]] = [
    {
        "id": "ibd-multiomics",
        "bundle": "showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss",
        "project_dir": "showcase/output_ibd_story",
        "preview_svg": "showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss/scene/scene.svg",
        "out_file": "demos/ibd-multiomics.gloss.html",
        "surface": "manuscript-plate",
        "badge_zh": "多组学活图组版 · 7 图联动",
        "badge_en": "Multi-Omics Living Plate · 7 Figures",
        "title_zh": "溃疡性结肠炎抗 TNF 耐药多组学活图",
        "title_en": "IBD Anti-TNF Resistance Multi-Omics Atlas",
        "engines": ["ComplexHeatmap", "clusterProfiler", "ggtree", "survminer", "Plate Composer"],
        "summary_zh": "一套覆盖 7 张异构 R 科研图的活体多组学案例：多轨临床热图、GSEA 紧连接前导基因曲线、28 株梭菌进化树、枢纽网络与 52 周生存曲线同屏联动；支持点击活体图注 @entity(UC_019) 跨图聚光、拖动阈值标尺、证伪冬季批次假说，并一键进入 v0.5 出版精修与多图拼版。",
        "summary_en": "Seven heterogeneous R figures fused into one living multi-omics plate: multi-track clinical heatmap, GSEA leading-edge curve, 28-strain Clostridiales phylogeny, hub network, and 52-week survival. Click live legend pills, drag cutoff sliders, inspect refuted batch hypotheses, and open Publication Studio & Plate Composer.",
        "highlights_zh": [
            "开箱体验 2×2 交互组图版（组图版 / 叙事版 / 工作台 / 自由画布 / 关系图）",
            "点选活体图注 @entity(UC_019) 瞬间跨 7 图穿透患者、基因与菌株",
            "内含 v0.5 编辑排版工坊、多图拼版器与 36→46 例无损视图重放",
        ],
        "highlights_en": [
            "Opens into a live 2×2 Manuscript Plate with all 5 v0.5 surfaces",
            "Click @entity(UC_019) pills to spotlight patients, genes, and strains across 7 figures",
            "Includes Publication Studio, Plate Composer, and zero-distortion 36→46 cohort replay",
        ],
    },
    {
        "id": "h5n1-phylogeny",
        "bundle": "showcase/output_h5n1_story/h3_polar_multiring.gloss",
        "project_dir": "showcase/output_h5n1_story",
        "preview_svg": "showcase/output_h5n1_story/h3_polar_multiring.gloss/scene/scene.svg",
        "out_file": "demos/h5n1-phylogeny.gloss.html",
        "surface": "workbench",
        "badge_zh": "进化树与多环注释 · 5 图联动",
        "badge_en": "Polar Multi-Ring Phylogeny · 5 Figures",
        "title_zh": "H5N1 跨物种进化树与奥司他韦耐药破案",
        "title_en": "H5N1 Cross-Species Phylogeny & IC50 Atlas",
        "engines": ["ggtree", "ggtreeExtra", "aplot", "ggplot2", "Publication Studio"],
        "summary_zh": "围绕 24→28 株 H5N1 进化树构建的流行病学交互案例：在极坐标三环图与对齐 IC50 条形图间直接点击任意分支节点聚光哺乳动物跨宿主簇，拖动奥司他韦 IC50 阈值标尺，回炉证伪实验室批次假说（REFUTES），并体验 v0.5 矢量排版精修。",
        "summary_en": "Interactive genomic epidemiology across 5 phylogenetic crystals: click internal clades on the polar multi-ring tree or aligned aplot IC50 bars to spotlight the mammalian spillover cluster, drag the live IC50 cutoff slider, refute lab batch artifacts, and refine typography in Publication Studio.",
        "highlights_zh": [
            "极坐标三环进化树（宿主 × PB2-627 × IC50 × 测序深度）直点分支整支聚光",
            "回炉证伪实验室批次伪影（REFUTES）并实锤 PB2-E627K 哺乳动物适应支",
            "支持 v1→v2 新增 2025 毒株后的 MRCA 视图无损重放与出版精修",
        ],
        "highlights_en": [
            "Click any clade on the polar multi-ring phylogeny (Host × PB2-627 × IC50 × Depth)",
            "Deterministically refutes lab batch artifact & supports PB2-E627K mammalian clade",
            "Zero-distortion MRCA view replay onto 2025 surveillance expansion + Publication Studio",
        ],
    },
    {
        "id": "cellgemma-perturbation",
        "bundle": "showcase/output_cellgemma/cg1_resistant_volcano.gloss",
        "project_dir": "showcase/output_cellgemma",
        "preview_svg": "showcase/output_cellgemma/cg1_resistant_volcano.gloss/scene/scene.svg",
        "out_file": "demos/cellgemma-perturbation.gloss.html",
        "surface": "workbench",
        "badge_zh": "越界点透视 + Agent 定制微件 · 4 图",
        "badge_en": "OOB X-Ray + AI Custom Widget · 4 Figures",
        "title_zh": "CellGemma 耐药肿瘤虚拟药筛与越界点透视",
        "title_en": "CellGemma Virtual Perturbation Studio & OOB X-Ray",
        "engines": ["ggplot2", "clusterProfiler 4.21", "ComplexHeatmap", "window.gloss SDK"],
        "summary_zh": "389 基因耐药甲状腺癌火山图 + 嵌入式 Agent 微件实战：点击底部「越界点」一键透视被 ylim(0,12) 静默裁切的 HLA-A 与 CXCL8，在内置 Perturbation Studio 微件中切换药物双向联动主图与逆转热图，自动证伪地塞米松伪命中并实锤曲美替尼重开 MHC-I 通路。",
        "summary_en": "A 389-gene resistant thyroid carcinoma volcano paired with an embedded Agent-authored Perturbation Studio widget: click OOB X-Ray to reveal silently clipped HLA-A and CXCL8, switch virtual perturbations live via window.gloss SDK, refute the Dexamethasone trap, and confirm Trametinib MHC-I rescue.",
        "highlights_zh": [
            "点击「越界点」OOB X-Ray 透视被 ylim 静默裁切的极值基因 HLA-A / CXCL8",
            "内置 Agent 生成的 Perturbation Studio 沙箱微件与主图双向实时高亮",
            "四源对撞证伪地塞米松伪命中（REFUTES）vs 实锤曲美替尼 + CRISPR MAP2K1",
        ],
        "highlights_en": [
            "OOB X-Ray uncovers silently clipped extreme genes HLA-A & CXCL8 above ylim(0,12)",
            "Embedded Agent-authored Perturbation Studio widget drives the SVG canvas bidirectionally",
            "Refutes Dexamethasone trap vs confirms Trametinib + CRISPR MAP2K1 + wet-lab MEK KD",
        ],
    },
    {
        "id": "hcc-oncoprint",
        "bundle": "showcase/output_hcc_story/c1_oncoprint_landscape.gloss",
        "project_dir": "showcase/output_hcc_story",
        "preview_svg": "showcase/output_hcc_story/c1_oncoprint_landscape.gloss/scene/scene.svg",
        "out_file": "demos/hcc-oncoprint.gloss.html",
        "surface": "manuscript-plate",
        "badge_zh": "期刊修回全景 · OncoPrint + 弦图 · 8 图",
        "badge_en": "Oncology Revision · OncoPrint + Chord · 8 Figures",
        "title_zh": "肝癌抗 PD-1 免疫耐药修回多组学全景",
        "title_en": "HCC Anti-PD-1 Resistance OncoPrint & CellChat Atlas",
        "engines": ["ComplexHeatmap", "circlize", "ggbreak", "survminer", "Plate Composer"],
        "summary_zh": "完整再现 Cancer Cell 十四天修回战：整合 48 例 OncoPrint 突变全景、单细胞 CellChat 环形通讯弦图、240 基因光栅热图、AFP 断轴散点与生存曲线；追踪高 TMB 耐药异常病例 HCC_P19，证伪 FFPE 批次降解并锁定 Macro_SPP1→CD8_Tex 免疫排斥轴。",
        "summary_en": "A complete Cancer Cell revision workspace uniting a 48-patient OncoPrint, CellChat circular ligand-receptor chord diagram, 240-gene raster heatmap, broken-axis AFP scatter, and Kaplan-Meier survival. Traces high-TMB non-responder HCC_P19 to the Macro_SPP1→CD8_Tex exclusion axis.",
        "highlights_zh": [
            "OncoPrint 突变全景 + CellChat 环形弦图 + 堆叠热图 + 生存曲线 2×2 活体组图",
            "断轴 ggbreak 审计精准捕获落入截断区间的患者 HCC_P37",
            "完整保留 FFPE 批次证伪链与 n=48→56 扩展队列无损视图重放",
        ],
        "highlights_en": [
            "2×2 living plate uniting OncoPrint, CellChat chord diagram, dual heatmap, and KM curve",
            "Broken-axis ggbreak audit catches hidden patient HCC_P37 inside the cut gap",
            "Preserves refuted FFPE batch hypothesis and zero-distortion n=48→56 cohort replay",
        ],
    },
]


def _slugify(text: str) -> str:
    clean = re.sub(r"<[^>]+>", "", text)
    clean = re.sub(r"[`*_~\[\]()]", "", clean).strip().lower()
    clean = re.sub(r"[^\w\u4e00-\u9fff\-\s]", "", clean)
    clean = re.sub(r"\s+", "-", clean).strip("-")
    return clean or "section"


def _build_link_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for item in DOC_CATALOG:
        rel = item["path"]
        lookup[rel] = item["slug"]
        lookup[Path(rel).name] = item["slug"]
        if rel.startswith("docs/"):
            lookup[rel[len("docs/"):]] = item["slug"]
    return lookup


LINK_LOOKUP = _build_link_lookup()


def _resolve_md_href(href: str, source_path: str) -> tuple[str, bool]:
    """Rewrite internal docs `.md` links to `docs.html#doc=<slug>` and repo files to GitHub URLs."""
    h = href.strip()
    if not h or h.startswith(("http://", "https://", "mailto:", "#")):
        return h, h.startswith(("http://", "https://"))

    anchor = ""
    base = h
    if "#" in h:
        base, anchor = h.split("#", 1)

    src_dir = Path(source_path).parent
    resolved = (src_dir / base).as_posix()
    # Normalize `..` segments safely without hitting filesystem
    parts: list[str] = []
    for seg in resolved.split("/"):
        if seg in ("", "."):
            continue
        if seg == ".." and parts:
            parts.pop()
        elif seg != "..":
            parts.append(seg)
    norm = "/".join(parts)

    if norm in LINK_LOOKUP:
        slug = LINK_LOOKUP[norm]
        return f"docs.html#doc={slug}", False
    if base in LINK_LOOKUP:
        slug = LINK_LOOKUP[base]
        return f"docs.html#doc={slug}", False

    # Fallback to GitHub blob/tree link for repository paths (e.g., `packages/engine/...`)
    if norm:
        target_path = REPO_ROOT / norm
        kind = "tree" if target_path.is_dir() else "blob"
        suffix = f"#{anchor}" if anchor else ""
        return f"{REPO_GITHUB_URL}/{kind}/main/{norm}{suffix}", True
    return h, False


_REFERENCED_DOC_ASSETS: set[str] = set()


def _resolve_md_img_src(src: str, source_path: str) -> str:
    """Resolve local Markdown image paths into `./docs-assets/<repo-rel>` and register them for copying."""
    s = src.strip()
    if not s or s.startswith(("http://", "https://", "data:")):
        return s
    src_dir = Path(source_path).parent
    resolved = (src_dir / s).as_posix()
    parts: list[str] = []
    for seg in resolved.split("/"):
        if seg in ("", "."):
            continue
        if seg == ".." and parts:
            parts.pop()
        elif seg != "..":
            parts.append(seg)
    norm = "/".join(parts)
    if norm and (REPO_ROOT / norm).is_file():
        _REFERENCED_DOC_ASSETS.add(norm)
        return f"./docs-assets/{norm}"
    return s


def _render_inline(text: str, source_path: str) -> str:
    """Render inline Markdown (code spans, images, bold, italic, links, safe <br>)."""
    placeholders: dict[str, str] = {}

    def stash(html_snippet: str) -> str:
        key = f"\x00INL{len(placeholders)}\x00"
        placeholders[key] = html_snippet
        return key

    # Preserve explicit <br> / <br/> in markdown tables
    text = re.sub(r"<br\s*/?>", lambda _: stash("<br />"), text, flags=re.IGNORECASE)

    # Inline code spans first so content inside backticks is untouched
    def repl_code(m: re.Match[str]) -> str:
        return stash(f"<code>{html_lib.escape(m.group(1))}</code>")

    text = re.sub(r"`([^`]+)`", repl_code, text)

    # Images ![alt](src) BEFORE links so leading `!` is never left behind
    def repl_img(m: re.Match[str]) -> str:
        alt_txt = html_lib.escape(m.group(1).strip(), quote=True)
        resolved_src = html_lib.escape(_resolve_md_img_src(m.group(2), source_path), quote=True)
        return stash(f'<img class="doc-inline-img" src="{resolved_src}" alt="{alt_txt}" loading="lazy" />')

    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", repl_img, text)

    # Links [label](url)
    def repl_link(m: re.Match[str]) -> str:
        raw_label = m.group(1)
        raw_href = m.group(2)
        resolved_href, external = _resolve_md_href(raw_href, source_path)
        label_html = _render_inline_no_links(raw_label, placeholders)
        attrs = ' target="_blank" rel="noopener noreferrer"' if external else ""
        return stash(f'<a href="{html_lib.escape(resolved_href, quote=True)}"{attrs}>{label_html}</a>')

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)

    out = _render_inline_no_links(text, placeholders)
    for k, v in placeholders.items():
        out = out.replace(k, v)
    return out


def _render_inline_no_links(text: str, placeholders: dict[str, str]) -> str:
    escaped = html_lib.escape(text)
    # Restore already-stashed tokens (whose NUL markers survive html.escape)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    for k, v in placeholders.items():
        escaped = escaped.replace(k, v)
    return escaped


def _split_table_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", s)]


def _is_table_sep(line: str) -> bool:
    s = line.strip()
    if "|" not in s:
        return False
    cells = _split_table_row(s)
    return bool(cells) and all(bool(re.match(r"^:?-{2,}:?$", c.replace(" ", ""))) for c in cells)


def _table_aligns(line: str) -> list[str]:
    aligns: list[str] = []
    for c in _split_table_row(line):
        c2 = c.replace(" ", "")
        if c2.startswith(":") and c2.endswith(":"):
            aligns.append("center")
        elif c2.endswith(":"):
            aligns.append("right")
        else:
            aligns.append("left")
    return aligns


def render_markdown(md_text: str, source_path: str) -> tuple[str, list[dict[str, Any]], str]:
    """Convert GFM-subset Markdown into clean semantic HTML + TOC + plain text."""
    lines = md_text.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    toc: list[dict[str, Any]] = []
    seen_ids: dict[str, int] = {}
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block
        fence_m = re.match(r"^(`{3,}|~{3,})\s*([\w.+\-]*)\s*$", stripped)
        if fence_m:
            fence_char = fence_m.group(1)[0]
            fence_len = len(fence_m.group(1))
            lang = fence_m.group(2).strip().lower()
            i += 1
            code_lines: list[str] = []
            while i < n:
                if re.match(rf"^{re.escape(fence_char)}{{{fence_len},}}\s*$", lines[i].strip()):
                    i += 1
                    break
                code_lines.append(lines[i])
                i += 1
            code_str = "\n".join(code_lines)
            if lang == "mermaid":
                out.append(
                    '<div class="doc-mermaid-wrap">'
                    f'<pre class="mermaid">{html_lib.escape(code_str)}</pre>'
                    "</div>"
                )
            else:
                lang_label = html_lib.escape(lang or "text")
                out.append(
                    '<div class="doc-code-wrap">'
                    f'<div class="doc-code-bar"><span>{lang_label}</span>'
                    '<button class="doc-copy-btn" type="button" data-copy-code>Copy</button></div>'
                    f'<pre><code class="lang-{lang_label}">{html_lib.escape(code_str)}</code></pre>'
                    "</div>"
                )
            continue

        # Horizontal rule
        if re.match(r"^(\*\s*\*\s*\*|-\s*-\s*-|_\s*_\s_)\s*$", stripped):
            out.append("<hr />")
            i += 1
            continue

        # Headings
        h_m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if h_m:
            level = len(h_m.group(1))
            raw_heading = h_m.group(2).strip()
            base_id = _slugify(raw_heading)
            cnt = seen_ids.get(base_id, 0)
            seen_ids[base_id] = cnt + 1
            hid = base_id if cnt == 0 else f"{base_id}-{cnt + 1}"
            heading_html = _render_inline(raw_heading, source_path)
            plain_heading = html_lib.unescape(re.sub(r"<[^>]+>", "", heading_html))
            if level in (2, 3):
                toc.append({"level": level, "text": plain_heading, "id": hid})
            out.append(f'<h{level} id="{html_lib.escape(hid, quote=True)}">{heading_html}</h{level}>')
            i += 1
            continue

        # Blockquote (including GitHub alerts)
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            first_alert = re.match(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*$", bq_lines[0].strip(), re.I) if bq_lines else None
            alert_cls = ""
            if first_alert:
                kind = first_alert.group(1).lower()
                alert_cls = f' class="doc-alert doc-alert-{kind}"'
                bq_lines = bq_lines[1:]
            inner_html, _, _ = render_markdown("\n".join(bq_lines), source_path)
            out.append(f"<blockquote{alert_cls}>{inner_html}</blockquote>")
            continue

        # GFM Table
        if "|" in line and i + 1 < n and _is_table_sep(lines[i + 1]):
            headers = _split_table_row(line)
            aligns = _table_aligns(lines[i + 1])
            i += 2
            rows: list[list[str]] = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append(_split_table_row(lines[i]))
                i += 1
            thead_cells = "".join(
                f'<th style="text-align:{aligns[idx] if idx < len(aligns) else "left"}">'
                f"{_render_inline(cell, source_path)}</th>"
                for idx, cell in enumerate(headers)
            )
            tbody_rows = []
            for r in rows:
                tds = "".join(
                    f'<td style="text-align:{aligns[idx] if idx < len(aligns) else "left"}">'
                    f"{_render_inline(r[idx] if idx < len(r) else '', source_path)}</td>"
                    for idx in range(len(headers))
                )
                tbody_rows.append(f"<tr>{tds}</tr>")
            out.append(
                '<div class="doc-table-wrap"><table>'
                f"<thead><tr>{thead_cells}</tr></thead>"
                f"<tbody>{''.join(tbody_rows)}</tbody>"
                "</table></div>"
            )
            continue

        # Lists (ordered & unordered)
        ul_m = re.match(r"^(\s*)[-*+]\s+(.*)$", line)
        ol_m = re.match(r"^(\s*)\d+[.)]\s+(.*)$", line)
        if ul_m or ol_m:
            is_ordered = bool(ol_m)
            tag = "ol" if is_ordered else "ul"
            items: list[str] = []
            while i < n:
                cur = lines[i]
                if not cur.strip():
                    # Allow single blank line between list items if next line continues list
                    if i + 1 < n and (
                        (is_ordered and re.match(r"^\s*\d+[.)]\s+", lines[i + 1]))
                        or (not is_ordered and re.match(r"^\s*[-*+]\s+", lines[i + 1]))
                    ):
                        i += 1
                        continue
                    break
                m_item = re.match(r"^(\s*)\d+[.)]\s+(.*)$", cur) if is_ordered else re.match(r"^(\s*)[-*+]\s+(.*)$", cur)
                if m_item:
                    item_parts = [m_item.group(2).strip()]
                    i += 1
                    while i < n and lines[i].strip():
                        if re.match(r"^\s*(\d+[.)]|[-*+])\s+", lines[i]):
                            break
                        if re.match(r"^\s*(#{1,6}\s|```|~~~|>)", lines[i]):
                            break
                        if lines[i].startswith("  ") or lines[i].startswith("\t"):
                            item_parts.append(lines[i].strip())
                            i += 1
                        else:
                            break
                    items.append(" ".join(item_parts))
                else:
                    break
            li_html = "".join(f"<li>{_render_inline(it, source_path)}</li>" for it in items)
            out.append(f"<{tag}>{li_html}</{tag}>")
            continue

        # Standalone block image `![caption](src)` -> clean semantic <figure>
        img_block_m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if img_block_m:
            alt_raw = img_block_m.group(1).strip()
            resolved_src = html_lib.escape(_resolve_md_img_src(img_block_m.group(2), source_path), quote=True)
            alt_esc = html_lib.escape(alt_raw, quote=True)
            cap_html = f"<figcaption>{html_lib.escape(alt_raw)}</figcaption>" if alt_raw else ""
            out.append(
                f'<figure class="doc-figure">'
                f'<img src="{resolved_src}" alt="{alt_esc}" loading="lazy" />'
                f"{cap_html}</figure>"
            )
            i += 1
            continue

        # Paragraph
        para_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i]
            ns = nxt.strip()
            if not ns:
                break
            if (
                re.match(r"^(#{1,6})\s+", ns)
                or re.match(r"^(`{3,}|~{3,})", ns)
                or ns.startswith(">")
                or re.match(r"^(\s*)([-*+]|\d+[.)])\s+", nxt)
                or re.match(r"^(\*\s*\*\s*\*|-\s*-\s*-|_\s*_\s_)\s*$", ns)
                or ("|" in nxt and i + 1 < n and _is_table_sep(lines[i + 1]))
            ):
                break
            para_lines.append(ns)
            i += 1
        para_html = _render_inline(" ".join(para_lines), source_path)
        out.append(f"<p>{para_html}</p>")

    html_str = "\n".join(out)
    plain = re.sub(r"<[^>]+>", " ", html_str)
    plain = html_lib.unescape(re.sub(r"\s+", " ", plain)).strip()
    return html_str, toc, plain


def _sanitize_public_value(obj: Any, repo_root_str: str) -> Any:
    """Recursively strip local developer absolute paths from non-hashed workspace metadata."""
    if isinstance(obj, dict):
        return {k: _sanitize_public_value(v, repo_root_str) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_public_value(v, repo_root_str) for v in obj]
    if isinstance(obj, str):
        s = obj.replace(f"file://{repo_root_str}/", "")
        s = s.replace(f"{repo_root_str}/", "")
        s = s.replace(repo_root_str, "gloss-tools")
        return s
    return obj


def _read_project_version() -> str:
    pyproj = REPO_ROOT / "pyproject.toml"
    if pyproj.is_file():
        m = re.search(r'^version\s*=\s*"([^"]+)"', pyproj.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip()
    return "0.7.0"


_PAYLOAD_SCRIPT_RE = re.compile(
    r'<script\s+id="gloss-crystal-payload"\s+type="[^"]+">.*?</script>',
    re.S,
)
_LAZY_CHUNK_RE = re.compile(
    r'<script\s+type="application/x-gloss-gzip"\s+[^>]*>.*?</script>',
    re.S,
)


def _rewrap_preserved_demo_html(src_html: Path, dst_html: Path, latest_tmpl: str) -> int:
    """Upgrade a preserved `.gloss.html` demo to the latest Canvas template without touching its hashed payload."""
    marker = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'
    if marker not in latest_tmpl:
        raise RuntimeError("Latest Canvas template missing #gloss-crystal-payload marker")
    raw_old = src_html.read_text(encoding="utf-8")
    m_payload = _PAYLOAD_SCRIPT_RE.search(raw_old)
    if not m_payload:
        dst_html.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_html, dst_html)
        return dst_html.stat().st_size

    injected_parts = [m_payload.group(0)]
    for m_chunk in _LAZY_CHUNK_RE.finditer(raw_old):
        injected_parts.append(m_chunk.group(0))
    injected = "\n".join(injected_parts)
    upgraded = latest_tmpl.replace(marker, injected, 1)
    dst_html.parent.mkdir(parents=True, exist_ok=True)
    dst_html.write_text(upgraded, encoding="utf-8")
    return dst_html.stat().st_size


def _export_public_demo(spec: dict[str, Any], out_dir: Path) -> dict[str, Any] | None:
    """Freshly export a Living Research Unit `.gloss.html` using the latest full v0.5+ Canvas template."""
    from gloss_tools.audit import audit_bundle
    from gloss_tools.bundle import load_bundle
    from gloss_tools.living_unit import build_crystal_envelope, load_canvas_template
    from gloss_tools.receipts import aggregate_checks, evaluate_views_check, make_check

    bundle_path = REPO_ROOT / spec["bundle"]
    project_dir = REPO_ROOT / spec["project_dir"]
    if not bundle_path.exists():
        return None

    b = load_bundle(bundle_path)
    lazy_chunks: list[dict[str, Any]] = []
    envelope = build_crystal_envelope(
        b,
        project_dir=project_dir,
        include_project_crystals=True,
        surface=spec.get("surface"),
        lazy_chunks_out=lazy_chunks,
    )

    repo_root_str = str(REPO_ROOT.resolve())
    # Sanitize ONLY mutable workspace/project metadata; NEVER touch SHA-256-locked `bundle_files`!
    for key in ("workspace", "project_slice", "artifacts", "project_artifacts"):
        if key in envelope:
            envelope[key] = _sanitize_public_value(envelope[key], repo_root_str)
    if isinstance(envelope.get("project_crystals"), dict):
        for fid, fc in envelope["project_crystals"].items():
            if isinstance(fc, dict):
                for subk in ("workspace", "artifacts"):
                    if subk in fc:
                        fc[subk] = _sanitize_public_value(fc[subk], repo_root_str)

    # Attach unified v0.5 delivery receipt so the Trust Modal and checks render cleanly
    aud_sum = envelope.get("audit_summary") or {}
    checks: dict[str, dict[str, Any]] = dict(aud_sum.get("checks") or {})
    checks["view_fidelity"] = evaluate_views_check(envelope.get("views") or {})
    checks["share_scope"] = make_check(
        "PASS",
        f"mode=archive, scope=multi_figure ({len(envelope.get('project_crystals') or {})} figure(s)).",
        evidence=sorted((envelope.get("project_crystals") or {}).keys()),
        required=True,
        details={"share_mode": "archive", "derived_package": False},
    )
    overall_ok, gate_status = aggregate_checks(checks, required_keys=("bundle_integrity", "share_scope"))
    envelope["audit_summary"]["checks"] = checks
    envelope["audit_summary"]["gate_status"] = gate_status
    envelope["audit_summary"]["ok"] = overall_ok
    envelope["delivery_receipt"] = {
        "ok": overall_ok,
        "gate_status": gate_status,
        "diagnostic_only": bool(not overall_ok),
        "share_mode": "archive",
        "derived_package": False,
        "checks": checks,
    }

    raw_bytes = json.dumps(envelope, separators=(",", ":")).encode("utf-8")
    gz_b64 = base64.b64encode(gzip.compress(raw_bytes, compresslevel=6)).decode("ascii")
    tmpl = load_canvas_template(profile="full")
    marker = '<script id="gloss-crystal-payload" type="application/gloss+json"></script>'
    injected = f'<script id="gloss-crystal-payload" type="application/gloss+gzip-base64">{gz_b64}</script>'
    if lazy_chunks:
        chunk_tags = "\n".join(
            f'<script type="application/x-gloss-gzip" data-crystal="{c["crystal"]}" data-file="{c["rel"]}">{c["gz_b64"]}</script>'
            for c in lazy_chunks
        )
        injected = injected + "\n" + chunk_tags
    if marker not in tmpl:
        raise RuntimeError("Canvas template missing #gloss-crystal-payload marker")

    out_html = out_dir / spec["out_file"]
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(tmpl.replace(marker, injected, 1), encoding="utf-8")

    # Round-trip cryptographic integrity verification of exported HTML
    reloaded = load_bundle(out_html)
    audit = audit_bundle(reloaded)
    hash_gate = next((g for g in (audit.get("gates") or []) if g.get("gate") == "integrity"), None)
    if hash_gate and hash_gate.get("status") == "FAIL":
        raise RuntimeError(f"Exported demo {out_html} failed SHA-256 integrity gate!")

    # Copy crisp vector preview SVG
    preview_rel = f"assets/previews/{spec['id']}.svg"
    preview_src = REPO_ROOT / spec["preview_svg"]
    if preview_src.is_file():
        dst_svg = out_dir / preview_rel
        dst_svg.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(preview_src, dst_svg)
    else:
        preview_rel = ""

    # Count project-wide views, evidence, hypotheses, artifacts across all crystals in the deck
    pcs = envelope.get("project_crystals") or {}
    total_views = sum(len((fc.get("views") or {})) for fc in pcs.values()) or len(envelope.get("views") or {})
    total_ev = sum(len(((fc.get("workspace") or {}).get("evidence") or [])) for fc in pcs.values()) or len((envelope.get("workspace") or {}).get("evidence") or [])
    total_hyp = len({
        h.get("hypothesis_id")
        for fc in pcs.values()
        for h in ((fc.get("workspace") or {}).get("hypotheses") or [])
        if isinstance(h, dict) and h.get("hypothesis_id")
    }) or len((envelope.get("workspace") or {}).get("hypotheses") or [])
    total_art = len(((envelope.get("artifacts") or {}).get("items")) or []) + len(((envelope.get("project_artifacts") or {}).get("items")) or [])

    return {
        "id": spec["id"],
        "url": spec["out_file"],
        "preview_svg": preview_rel,
        "surface": spec.get("surface") or "workbench",
        "canvas_version": _read_project_version(),
        "badge_zh": spec["badge_zh"],
        "badge_en": spec["badge_en"],
        "title_zh": spec["title_zh"],
        "title_en": spec["title_en"],
        "engines": spec["engines"],
        "summary_zh": spec["summary_zh"],
        "summary_en": spec["summary_en"],
        "highlights_zh": spec["highlights_zh"],
        "highlights_en": spec["highlights_en"],
        "stats": {
            "figures": len(pcs) or 1,
            "views": total_views,
            "evidence": total_ev,
            "hypotheses": total_hyp,
            "artifacts": total_art,
            "bytes": out_html.stat().st_size,
            "sha256_verified": True,
        },
    }


def _collect_ecosystem_data() -> dict[str, Any]:
    from gloss_mcp.server import PROMPTS_MANIFEST, RESOURCE_TEMPLATES, TOOLS_MANIFEST

    skills: list[dict[str, str]] = []
    skills_dir = REPO_ROOT / "packages" / "skills"
    for sk_md in sorted(skills_dir.glob("*/SKILL.md")):
        raw = sk_md.read_text(encoding="utf-8")
        name = sk_md.parent.name
        desc = ""
        m = re.match(r"^---\s*\n(.*?)\n---", raw, re.S)
        if m:
            for line in m.group(1).splitlines():
                if line.startswith("name:"):
                    name = line.split(":", 1)[1].strip().strip('"').strip("'")
                elif line.startswith("description:"):
                    desc = line.split(":", 1)[1].strip().strip('"').strip("'")
        skills.append(
            {
                "name": name,
                "resource_uri": f"gloss://skill/{name}",
                "description": desc,
                "source_url": f"{REPO_GITHUB_URL}/blob/main/packages/skills/{sk_md.parent.name}/SKILL.md",
            }
        )

    tools = []
    for t in TOOLS_MANIFEST:
        ann = t.get("annotations") or {}
        tools.append(
            {
                "name": t["name"],
                "description": t.get("description", ""),
                "read_only": bool(ann.get("readOnlyHint")),
                "idempotent": bool(ann.get("idempotentHint")),
            }
        )

    prompts = [{"name": p["name"], "description": p.get("description", "")} for p in PROMPTS_MANIFEST]
    resources = [
        {"uriTemplate": r["uriTemplate"], "name": r.get("name", ""), "description": r.get("description", "")}
        for r in RESOURCE_TEMPLATES
    ]

    canvas_bytes = (CANVAS_DIR / "index.html").stat().st_size if (CANVAS_DIR / "index.html").is_file() else 0
    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "version": _read_project_version(),
        "schema_version": "1.3.0",
        "python_requires": ">=3.11",
        "external_python_deps": 0,
        "canvas_bytes": canvas_bytes,
        "tools_count": len(tools),
        "prompts_count": len(prompts),
        "resources_count": len(resources),
        "skills_count": len(skills),
        "tools": tools,
        "prompts": prompts,
        "resources": resources,
        "skills": skills,
    }


def build_pages(
    out_dir: Path,
    *,
    with_demos: bool = False,
    preserve_demos_from: Path | None = None,
    rebuild_canvas: bool = True,
) -> dict[str, Any]:
    out_dir = out_dir.resolve()
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ensure fresh Canvas & Web App bundles when Bun + node_modules are installed locally
    #    (In headless CI without node_modules, preserve committed prebuilt `index.html` & `_webapp/`.)
    if rebuild_canvas and (CANVAS_DIR / "build.py").is_file() and (CANVAS_DIR / "node_modules").is_dir():
        sys.path.insert(0, str(CANVAS_DIR))
        import build as canvas_build  # type: ignore

        canvas_build.build_canvas(write=True)

    # 2. Copy static portal source (`site/`)
    if not SITE_SRC.is_dir():
        raise FileNotFoundError(f"Portal source directory missing: {SITE_SRC}")
    shutil.copytree(SITE_SRC, out_dir, dirs_exist_ok=True)

    # 3. Copy standalone zero-backend Canvas container -> `canvas/index.html`
    canvas_dst = out_dir / "canvas" / "index.html"
    canvas_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CANVAS_DIR / "index.html", canvas_dst)

    # 3b. Copy modular zero-upload Web App (PWA) -> `app/`
    webapp_candidates = [
        CANVAS_DIR / "dist" / "webapp",
        ENGINE_SRC / "gloss_tools" / "_webapp",
    ]
    webapp_src = next((c for c in webapp_candidates if (c / "index.html").is_file()), None)
    if webapp_src is not None:
        app_dst = out_dir / "app"
        if app_dst.exists():
            shutil.rmtree(app_dst)
        shutil.copytree(webapp_src, app_dst)

    # 4. Compile docs/ Markdown specs -> `docs-data/` (plus referenced local images -> `docs-assets/`)
    _REFERENCED_DOC_ASSETS.clear()
    docs_out = out_dir / "docs-data"
    docs_out.mkdir(parents=True, exist_ok=True)
    doc_index: list[dict[str, Any]] = []
    for item in DOC_CATALOG:
        src = REPO_ROOT / item["path"]
        if not src.is_file():
            continue
        raw_md = src.read_text(encoding="utf-8")
        rendered_html, toc, plain = render_markdown(raw_md, item["path"])
        doc_payload = {
            **item,
            "github_url": f"{REPO_GITHUB_URL}/blob/main/{item['path']}",
            "raw_url": f"https://cdn.jsdelivr.net/gh/YuLab-SMU/gloss-tools@main/{item['path']}",
            "toc": toc,
            "html": rendered_html,
            "plain_text": plain,
        }
        (docs_out / f"{item['slug']}.json").write_text(
            json.dumps(doc_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        doc_index.append(
            {
                **item,
                "github_url": doc_payload["github_url"],
                "raw_url": doc_payload["raw_url"],
                "toc_count": len(toc),
                "excerpt": plain[:240],
                "search_text": plain[:6000],
            }
        )
    (docs_out / "index.json").write_text(
        json.dumps({"docs": doc_index}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    for rel_asset in sorted(_REFERENCED_DOC_ASSETS):
        src_asset = REPO_ROOT / rel_asset
        if src_asset.is_file():
            dst_asset = out_dir / "docs-assets" / rel_asset
            dst_asset.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_asset, dst_asset)

    # 5. Copy evaluation scorecard & introspected ecosystem metadata -> `data/`
    data_out = out_dir / "data"
    data_out.mkdir(parents=True, exist_ok=True)
    scorecard_src = REPO_ROOT / "evals" / "results" / "scorecard.json"
    if scorecard_src.is_file():
        shutil.copy2(scorecard_src, data_out / "scorecard.json")
    eco = _collect_ecosystem_data()
    (data_out / "ecosystem.json").write_text(
        json.dumps(eco, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # 6. Export live Living Research Unit demos or preserve from existing gh-pages checkout
    demos_meta: list[dict[str, Any]] = []
    if with_demos:
        for spec in DEMO_SPECS:
            meta = _export_public_demo(spec, out_dir)
            if meta is not None:
                demos_meta.append(meta)
    elif preserve_demos_from and preserve_demos_from.is_dir():
        from gloss_tools.living_unit import load_canvas_template

        prev_demos = preserve_demos_from / "demos"
        prev_previews = preserve_demos_from / "assets" / "previews"
        prev_meta = preserve_demos_from / "data" / "demos.json"
        latest_tmpl = load_canvas_template(profile="full")
        upgraded_sizes: dict[str, int] = {}
        if prev_demos.is_dir():
            for demo_file in sorted(prev_demos.glob("*.gloss.html")):
                dst_demo = out_dir / "demos" / demo_file.name
                upgraded_sizes[f"demos/{demo_file.name}"] = _rewrap_preserved_demo_html(
                    demo_file, dst_demo, latest_tmpl
                )
        if prev_previews.is_dir():
            shutil.copytree(prev_previews, out_dir / "assets" / "previews", dirs_exist_ok=True)
        if prev_meta.is_file():
            demos_meta = json.loads(prev_meta.read_text(encoding="utf-8")).get("demos") or []
            spec_by_id = {s["id"]: s for s in DEMO_SPECS}
            cur_ver = _read_project_version()
            for dm in demos_meta:
                dm["canvas_version"] = cur_ver
                sp = spec_by_id.get(dm.get("id", ""))
                if sp:
                    for k in ("badge_zh", "badge_en", "title_zh", "title_en", "engines", "summary_zh", "summary_en", "highlights_zh", "highlights_en", "surface"):
                        if k in sp:
                            dm[k] = sp[k]
                if isinstance(dm.get("stats"), dict) and dm.get("url") in upgraded_sizes:
                    dm["stats"]["bytes"] = upgraded_sizes[dm["url"]]

    # Always emit demo metadata so cards render cleanly even without local showcase exports
    if not demos_meta:
        for spec in DEMO_SPECS:
            demos_meta.append(
                {
                    "id": spec["id"],
                    "url": "",
                    "preview_svg": "",
                    "badge_zh": spec["badge_zh"],
                    "badge_en": spec["badge_en"],
                    "title_zh": spec["title_zh"],
                    "title_en": spec["title_en"],
                    "engines": spec["engines"],
                    "summary_zh": spec["summary_zh"],
                    "summary_en": spec["summary_en"],
                    "highlights_zh": spec["highlights_zh"],
                    "highlights_en": spec["highlights_en"],
                    "stats": None,
                }
            )
    (data_out / "demos.json").write_text(
        json.dumps({"demos": demos_meta}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # 7. Write `.nojekyll` marker for GitHub Pages
    (out_dir / ".nojekyll").write_text("", encoding="utf-8")

    return {
        "ok": True,
        "out_dir": str(out_dir),
        "docs_compiled": len(doc_index),
        "demos_exported": sum(1 for d in demos_meta if d.get("url")),
        "canvas_bytes": eco["canvas_bytes"],
        "mcp_tools": eco["tools_count"],
        "skills": eco["skills_count"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the gloss-tools GitHub Pages static site.")
    parser.add_argument("--out", default=str(REPO_ROOT / "dist" / "pages"), help="Output directory")
    parser.add_argument("--with-demos", action="store_true", help="Export fresh interactive .gloss.html demos from local showcase outputs")
    parser.add_argument("--preserve-demos-from", default="", help="Preserve demos/ and previews/ from an existing gh-pages directory")
    parser.add_argument("--no-rebuild-canvas", action="store_true", help="Skip re-running packages/canvas/build.py")
    args = parser.parse_args()

    res = build_pages(
        Path(args.out),
        with_demos=args.with_demos,
        preserve_demos_from=Path(args.preserve_demos_from) if args.preserve_demos_from else None,
        rebuild_canvas=not args.no_rebuild_canvas,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
