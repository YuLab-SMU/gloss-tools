# `gloss-tools` 分阶段演进路线图（Roadmap）

> **演进总纲**：遵循讨论稿确立的落地节奏——不求一口气铺开庞杂大平台，而是**先打穿最小但完整的“双核心价值闭环”（结晶核探针回炉验真闭环 + 语义场景智能呈现与重放闭环），紧接着装上零后端双模交互画布与活研究单元导出，最后向零摩擦流水线与跨语言图形协议生态扩展。**

---

## Milestone 0：架构升维与模块化契约冻结（当前已完成）

- [x] 建立独立仓库 `gloss-tools`，完成从“窄化审稿插件”向**“结晶核认知锚点 + 语义智能呈现引擎 + 活研究单元”**的战略升维（[product-vision.md](product-vision.md)）
- [x] 确立三层图形解耦模型、四元文件契约与四层认识论卫生架构（[architecture.md](architecture.md)）
- [x] 完成六大核心子系统工程规范拆解（[`docs/modules/01..06`](modules/)）与内核承接清单（[migration-from-core.md](migration-from-core.md)）
- [ ] 初始化 Python 工程骨架（`packages/engine`、`packages/mcp`）与前端静态工程骨架（`packages/canvas`）及自动化测试管线

---

## Milestone 1：确定性核心底座 + 语义呈现引擎 + 结晶核认知工具面（双闭环引擎打通）

**核心目标**：让主流 AI 工作台（Claude Science / Claude Code / Codex / Antigravity）装上 `gloss-tools` 后，能够立即对任意 Schema `v1.2+` `.gloss/` 晶核完成**跨源破案回炉验真**与**零失真出版级智能换装**。

- [ ] **落地 [模块 01：核心运行时与可信审计护栏](modules/01-engine-and-audit.md)**：
  - 实现只读零侵入 `GlossBundle` 加载器（支持目录与压缩归档）与 `< 4 KB` `inspect_bundle` 渐进感知；
  - 实现 SHA-256 完整性、全链路样本漏斗（`data_funnel` + `row_accounting` + `omitted`）、图注定量对账与 `parent_capture_id` 谱系比对。
- [ ] **落地 [模块 02：语义场景与智能呈现引擎](modules/02-semantic-view-engine.md)**：
  - 构建内存语义场景图（`SemanticSceneGraph`），完整消费 `scene.role_contracts`、`scale_id`/`color_token`、`text_block_id`/`target_anchor_pt` 与 `attached_to`/`aspect_lock`；
  - 实现期刊/汇报/色盲安全主题系统、自动文字折行与碰撞避让补引线求解器、多面板自适应缩放重构、意图驱动高亮标注及**跨版本视图重放（`view replay`）**；
  - 实现基于面板仿射不变性的数学保真校验器（`fidelity_gate`）与 `receipt.json` 签发。
- [ ] **落地 [模块 03：结晶核探针与跨图证据网](modules/03-cognition-and-graph.md)**：
  - 实现双向 `FocusProbe`（支持矢量图元、热图树分支及光栅层逆比例尺空间拾取，直出组内偏离、协变量共变与漏画同伴）；
  - 实现严守四层认识论卫生的 `.gloss.work/` 账本（强制外部证据锚定与候选假说回炉硬数据 `supports / refutes / unmeasured` 校验）及 `.gloss-project.json` 跨图实体穿透索引。
- [ ] **落地 [模块 04：MCP Server 与便携式 Skills](modules/04-agent-interfaces.md)**：
  - 发布暴露 9 个高层语义门控工具的标准 MCP 服务端与 4 套重构版 `SKILL.md`（`gloss`、`gloss-investigate`、`gloss-view-design`、`gloss-audit-report`）。
- **里程碑验收标准**：
  1. 给定一张真实复杂科研图 `.gloss/`，零手改 R/XML 即可一键派生 4 套出版/汇报视图，仿射几何残差 100% `< 10^-3 pt`，人为注入任意数据点微偏或刻度篡改 100% 被硬拦截；
  2. 更新上游数据生成 `v2.gloss/` 后，一条命令完成全套定制排版无损重放；
  3. 框选离群点可自动穿透跨图实体并完成批次伪假说证伪与真实机制回炉核验。

---

## Milestone 2：双模交互画布（`packages/canvas`）与“活研究单元”交付（人机空间闭环）

**核心目标**：补齐通用 Agent 最缺的视觉空间操作界面，让“探索圈选汇流”与“人机共创受约束直接拖拽排版”触手可及，并打通全新交付物形态。

- [ ] **落地 [模块 05：Investigation & Constrained Styling Canvas](modules/05-canvas-and-living-unit.md)**：
  - **模式 A（探索汇流台）**：支持画布自由框选/聚类树点选 ↔ 右侧三源信息汇流（账本真相 + 本地现场 + 外部文献与已证实/已排除徽章）+ 跨图实体穿梭条 + 人类科学裁决记录；
  - **模式 B（受约束智能排版台）**：支持物理锁死数据坐标前提下的标签弹性引线拖拽、语义令牌点击联动换色、图例停靠与实时保真绿灯监控，所有微调与 Agent 操作统一写入同一份声明式 `.gloss.view` 规范；
  - 支持零后端浏览器本地拖入、作为 **MCP App**（`ui://gloss/canvas`）挂载进主流 AI 工作台侧栏，以及嵌入 Quarto/HTML 报告。
- [ ] **实现自包含“活研究单元”（`.gloss.html`）一键导出**：支持离线双击交互阅读，同时保留完整机器可读载荷供后续 Agent 无损接力。

---

## Milestone 3：旗舰多图科研案例集与公开实证基准（行业影响力破圈）

**核心目标**：用硬核可复现的科研故事与量化评测建立学术与工业界标杆信任（对应 [模块 06](modules/06-showcase-and-evals.md)）。

- [ ] **发布 `showcase/` 双旗舰闭环**：完整上线“转化医学离群样本跨图破案与验证图繁衍”及“一核多态安全出版与跨版重放”交互演示（同步接入在线静态体验页）。
- [ ] **发布 `evals/` 四维公开基准报告**：完成“扁平 PNG + 前沿多模态模型” vs “裸文件无门控” vs “`gloss-tools` 晶核门控管道”在异常归因准确率、伪假说排除率、排版零失真率与静默丢行召回率上的系统性对比评测。

---

## Milestone 4：零摩擦日常流水线与跨语言 `.gloss` 协议生态（规模化扩展）

**核心目标**：消灭研究者日常使用的“第 0 步摩擦”，并将 `.gloss` 从 R 首发推向跨语言科学图形通用标准。

- [ ] **无感融入主流分析管线**：联合上游 `gloss` 提供 Quarto / R Markdown / Nextflow / RStudio / Positron 自动捕获与一键嵌入活研究单元插件；补充可选的活体会话高速桥接模式（面向百万级单细胞超密探索）。
- [ ] **跨语言协议编译器生态**：推动并验证 Python 科学绘图栈（`matplotlib` / `seaborn` / `plotnine` / `scanpy`）产出兼容 Schema `1.2+` 的 `.gloss/` 晶核，直接无缝接入本仓库的全套智能呈现引擎与探索画布。
- [ ] **上游数据湖与长期工作记录深度互联**：打通与 LaminDB / AnnData 血缘哈希及 `Shared Working Record`（如 `Rho`）长期科研协作空间的双向标准接口。
