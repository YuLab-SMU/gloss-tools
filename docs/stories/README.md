# `gloss` × `gloss-tools` 第一视角双视窗科研故事与实机实跑档案

本目录收录三篇以一线科研人员**第一视角**撰写的端到端实测故事——两篇从研究生视角展示正面闭环，**一篇从批评立场的博导/审稿人视角对 `gloss` 当前 UI、UX、交互、用词与离线审阅闭环进行不留情面的红队实机挑刺**。全部配图均由本地真实 R + [`gloss`](https://github.com/YuLab-SMU/gloss) 与 `gloss-tools` 主容器浏览器**实机截屏**合成。

每篇故事严格采用**三轨信息分层**（对标林小满学习与组会系列体例）：
1. **主轨（人类第一视角正文）**：零 JSON 代码墙干扰，还原「**左窗用自然语言指挥 AI Agent + 右窗在 Gloss 画布里亲手点图、框选插图钉、并排对照、审校源码与零失真导出**」的真实心流；
2. **中轨（核心定量对账表与高亮事实卡）**：浓缩科研真值、审稿排雷对照与贴在工位上的验收清单；
3. **底轨（`⚙ 幕后记录` 折叠区 / Word 灰底技术卡片）**：完整保留后台真实执行的 R 代码、`glt` / MCP 调用命令与保真门禁机制，供技术读者随时复现。

---

## 一、最新原创全景综合实录（单一自包含文件）与分篇故事一览

- **★ 最新功能主线综合实录（人 ⇄ AI Agent ⇄ Gloss 七大核心功能与四态交付 · 11 幅 `1900px` 宽屏双视窗高清图）**：
  - **单一自包含精排 Word 文件（`.docx`，`9.99 MB`）**：[ibd_anti_tnf_gloss_story.docx](../../showcase/output_ibd_story/ibd_anti_tnf_gloss_story.docx)
  - **对应 Markdown 原稿**：[ibd-anti-tnf-gloss-story.md](ibd-anti-tnf-gloss-story.md)
  - **可复现的真实 R+Gloss 对象空间与离线活图**：`showcase/output_ibd_story/`（7 晶核含四态交互活图 `1.12 MB`，单图审阅版 `713.3 KB`，离线批注回执 `1.6 KB`）

| 维度 | 故事一：**林澈（正面 · 进化树）** | 故事二：**林博士（正面 · 肿瘤大修）** | 故事三：**周明远教授（反面红队 · 博导批评）** |
|---|---|---|---|
| **Markdown 原稿（含 7 幅高清图）** | [01-lin-che-h5n1-phylogeny.md](01-lin-che-h5n1-phylogeny.md) | [02-dr-lin-hcc-multiomics-revision.md](02-dr-lin-hcc-multiomics-revision.md) | [03-prof-zhou-gloss-redteam-critique.md](03-prof-zhou-gloss-redteam-critique.md) |
| **精排 A4 Word 文档（`.docx`）** | [01-lin-che-h5n1-phylogeny.docx](01-lin-che-h5n1-phylogeny.docx) | [02-dr-lin-hcc-multiomics-revision.docx](02-dr-lin-hcc-multiomics-revision.docx) | [03-prof-zhou-gloss-redteam-critique.docx](03-prof-zhou-gloss-redteam-critique.docx) |
| **核心立场与人物** | 病原基因组博三，赶投 *Nature Communications*；24→28 株 H5N1 进化树破案与重放 | 肿瘤计算博四，十四天完成 *Cancer Cell* 一审大修；48→56 例肝癌多组学修回 | **53 岁肿瘤免疫博导、顶刊审稿人**；30 分钟实机毒舌挑刺，直击 `gloss` 真实 UI/UX、用词黑话、前端失焦 Bug、窄屏挤压、离线批注死胡同与绿盾牌幻觉，并开出 P0–P2 重构清单 |
| **内嵌实拍高清配图** | `assets/h5n1/fig00` + `scene01..06.png` | `assets/hcc/fig00` + `scene01..06.png` | `assets/prof_zhou/fig00` + `scene01..06.png`（含实机红框取证） |

---

## 二、两篇故事如何闭环印证 `gloss` × `gloss-tools` 的五大核心作用

> **核心架构法则**：**核必须窄、硬、稳定、零猜测（只读 `.gloss/`）；出口必须宽、活、可连接、可演化（`.gloss.view/` + `.gloss.work/` + `.gloss-project.json` + `.gloss.html`）。**

| 核心作用 | 在林澈 H5N1 进化树故事里的实景画面 | 在林博士 *Cancer Cell* 大修故事里的实景画面 |
|---|---|---|
| **1. 视觉对象可寻址（硬事实锚点）** | 组会现场点中 `parse=TRUE` 斜体毒株 `A/human/TX/18/2024` 直接摊开 `14.8 nM` 真值（图 2）；`aplot` 耐药柱拖框插图钉 `#1` 穿透回进化支（图 3） | 在 `use_raster=TRUE` 单张位图承载的 240 基因热图上，解析反算坐标精准框出 `HCC_P19` 与 `SPP1/CXCL9` 交点（图 3）；双热图与 `pheatmap` 点击零串表（图 5） |
| **2. 零失真智能排版（Fidelity Gate）** | `ggnewscale` 多环树编译色盲安全单栏版：三套色阶与图例同步更新，外圈 `#3B82F6` 常量深度柱零误伤，`Δ = 0.000 pt`（图 4） | `oncoPrint` 全图转双栏色盲友好：复合突变块与图例 100% 原子联动，死保 `survminer` 生存曲线上的 19 枚删失 `+` 号（图 2、图 4） |
| **3. 内生学术诚信护栏（Fail Loudly）** | `viewClade` 局部放大在右窗顶栏自动亮起黄灯披露视口外隐藏的 12/24 株野鸟；样本量审计自动隔离 23 个内部节点核准 `n = 24`（图 5） | 顶栏黄灯 + 可信度弹窗当场抓出 `ylim` 硬上限静默吞掉的极值患者 `HCC_P44`；生存汇总表自动按起始风险人数核准 `cohort_n = 48`（图 4） |
| **4. 跨图证据网与开放世界回炉验真** | WHO 斜杠毒株名原子保护防误连；回炉三家参考实验室原表当场证伪「德州批次偏移假说（`REFUTES`）」并挂载批次核验微件（图 6） | 原生捕获 `circlize` 弦图与陈师姐 `pheatmap`；回炉病理 RIN 台账证伪蜡块降解（`REFUTES`），挂载 `HCC_P19` 跨 7 图证据穿透微件并标明未测空间边界（`UNMEASURED`）（图 5、图 6） |
| **5. 跨版本无损重放与「活图表」交付** | 2025 补入 4 株加州新毒株（24→28 株）整数节点全漂移，凭 MRCA 支系锁一键重放并导出 `6.33 MB` 离线 `.gloss.html`（图 7） | 截止前 48 小时补入 8 例新验证患者（48→56 例）列序洗牌，秒级重放聚光灯并导出单文件离线 `.gloss.html` 随修回信提交审稿人（图 7） |

---

## 三、一键本地复现实跑画布与重导出 Word

```bash
# 1. 重新编译两套真实 R + Gloss 对象空间
python3 showcase/run_h5n1_story_case.py
python3 showcase/run_hcc_story_case.py

# 2. 在本地浏览器中亲自交互体验故事右窗的真实画布
PYTHONPATH=packages/engine/src python3 -m gloss_tools.cli open showcase/output_h5n1_story
PYTHONPATH=packages/engine/src python3 -m gloss_tools.cli open showcase/output_hcc_story

# 3. 自动实拍双视窗配图并导出精排 A4 Word (.docx)
python3 showcase/render_story_visuals.py
python3 showcase/export_stories_docx.py
```
