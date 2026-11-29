# `gloss-tools` 文档架构与导航中心

本目录收录 `gloss-tools` 的完整战略设计、协议契约与工程模块规范。整套文档围绕一个核心判断展开：

> **`.gloss` 不只是图表的归档终点，而是开放世界科学认知网络的“硬事实结晶核”与“可智能操控的语义图形底座”。**  
> 上游编译器负责把核做得**极窄、极硬、零猜测**；`gloss-tools` 负责把出口做得**极宽、极活、可验证、可持续生长**。

---

## 一、 文档全景图

```mermaid
flowchart TD
  Vision["product-vision.md\n战略愿景：结晶核 · 智能呈现 · 活研究单元"] --> Arch["architecture.md\n总体架构：三层图形结构 · 四元资产契约 · 四层认识论卫生"]
  Arch --> M1["modules/01-engine-and-audit.md\n核心底座与可信度审计护栏"]
  Arch --> M2["modules/02-semantic-view-engine.md\n语义场景图与约束式智能呈现引擎"]
  Arch --> M3["modules/03-cognition-and-graph.md\n结晶核探针、认知挂靠与跨图证据网"]
  M1 & M2 & M3 --> M4["modules/04-agent-interfaces.md\nMCP 语义工具面、MCP Apps 与 Skills 协议族"]
  M1 & M2 & M3 --> M5["modules/05-canvas-and-living-unit.md\n探索与受约束排版画布及活研究单元"]
  M4 & M5 --> M6["modules/06-showcase-and-evals.md\n双主线标杆案例与公开实证基准"]
  M6 --> Roadmap["roadmap.md & migration-from-core.md\n分阶段落地路线图与内核平滑迁移"]
```

---

## 二、 分层阅读指南

### 1. 顶层战略与总体架构
- **[产品愿景与战略定位 (`product-vision.md`)](product-vision.md)**  
  回答“为什么不做封闭修图器或事后安检卡”：提出三层定位（技术/产品/战略）、“人 · 图（晶核）· Agent · 外部母液”四步认知飞轮、“事实硬 × 表达活”智能呈现范式、三大产品出口以及严格的边界纪律。
- **[总体系统架构与开放协议契约 (`architecture.md`)](architecture.md)**  
  定义系统全局数据流、四元文件契约（`.gloss/`、`.gloss.view/`、`.gloss.work/`、`.gloss-project.json`）、三层图形模型（硬事实层 → 语义场景层 → 智能呈现层）、四层认识论卫生模型及跨语言编译器接口边界。

### 2. 六大核心模块规范（`docs/modules/`）
1. **[模块 01：核心运行时、协议加载与可信度审计护栏 (`modules/01-engine-and-audit.md`)](modules/01-engine-and-audit.md)**  
   Schema `1.2.0+` 资产包解析器、SHA-256 哈希锁验证、入图漏斗（`data_funnel`）与图内静默丢行（`row_accounting`）检测、定量图注对账及演化谱系完整性核查。
2. **[模块 02：语义场景图与约束式智能呈现引擎 (`modules/02-semantic-view-engine.md`)](modules/02-semantic-view-engine.md)**  
   将静态结果升维为可编程语义场景：三级安全编辑契约（`locked` / `editable` / `gated`）、自动文字换行与引线碰撞避让、语义令牌全局同步换色、多面板自适应重构、智能标注强调、跨数据重跑的**视图重放（View Replay）**以及数学保真回执。
3. **[模块 03：结晶核探针、认知挂靠与跨图证据网 (`modules/03-cognition-and-graph.md`)](modules/03-cognition-and-graph.md)**  
   视觉选区双向寻址探针（`Focus Probe`）、三源信息汇流（账本内真相 + 本地实验/临床现场 + 公共文献库）、强制回炉硬数据证伪机制（保留阴性与排除分支）、人类科学裁决及 `.gloss-project.json` 跨图共享实体网络与晶核繁衍树。
4. **[模块 04：Agent 协同接口：MCP Server、MCP Apps 与 Skills (`modules/04-agent-interfaces.md`)](modules/04-agent-interfaces.md)**  
   面向主流科研与编码工作台的高层语义 MCP 工具集、结构化 `gate_status` 自动反馈重试协议、工作台内嵌交互画布（MCP Apps）协议及 4 个模块化 `SKILL.md` 工作流设计。
5. **[模块 05：交互式探索与受约束排版画布及“活研究单元” (`modules/05-canvas-and-living-unit.md`)](modules/05-canvas-and-living-unit.md)**  
   零后端静态 Web 画布的双模设计（**探索汇流模式** + **人机共创受约束直接拖拽排版模式**），以及面向论文补充材料、Quarto 汇报、课题交接与共享工作记录（Shared Working Record）的自包含**活知识晶体（Living Research Unit）**导出规范。
6. **[模块 06：双主线标杆案例与公开实证评测基准 (`modules/06-showcase-and-evals.md`)](modules/06-showcase-and-evals.md)**  
   定义“离群样本跨图溯源破案”与“一核多态安全出版排版”两大端到端标杆闭环，以及量化验证系统价值的四大受控实证评测任务。

### 3. 工程执行与迁移计划
- **[分阶段演进路线图 (`roadmap.md`)](roadmap.md)**：M0–M4 里程碑划分、最小完整闭环（MVP）定义与可量化验收标准。
- **[版本与工程变更记录 (`../CHANGELOG.md`)](../CHANGELOG.md)**：核心引擎、四模态科学矢量工作台、双向语义图例图谱与双标杆案例的阶段性实现记录。
- **[从上游 `gloss` 内核平滑迁移指南 (`migration-from-core.md`)](migration-from-core.md)**：既有原型脚本与测试资产向新架构模块的承接与能力升维路径。
- **[上游 `gloss` 内核协同升级契约 (`kernel-contract-v1.3.md`)](kernel-contract-v1.3.md)**：Schema `1.2.0 → 1.3.0` 原语级 SVG 寻址、热图双轴/聚类树拓扑、稳定语义键、超密光栅重绘规格与零摩擦 `knitr` 伴随打包规范。

---

## 三、 核心术语速查表

| 术语 | 英文对照 | 精确定义 |
| :--- | :--- | :--- |
| **结晶核（晶核）** | Crystallization Nucleus | `<fig>.gloss/` 资产包：将视觉张力、精确图元地址、数据实体、计算账本与代码来源焊接在一起的只读硬事实对象，使松散的外部世界信息得以精准吸附并验真。 |
| **生成事实 vs 科学解释** | Generation Fact vs. Scientific Explanation | `.gloss/` 只保证“图元由哪些数据、代码与统计口径计算生成”（生成事实）；因果机制（科学解释）必须作为外部证据与假说挂靠在 `.gloss.work/` 中并接受回炉数据检验。 |
| **语义场景层** | Semantic Scene Layer | 介于底层硬事实与最终像素/SVG 之间的结构化中间层：记录图元角色、面板拓扑、文字块尺寸、引线依附目标、语义色板令牌与三级编辑契约。 |
| **安全编辑契约** | Safe Edit Contract | 规定场景内哪些属性默认锁死（`locked`：数据坐标、刻度真值、样本映射）、哪些自由可调（`editable`：字体、间距、语义配色、避让位置）、哪些需显式授权披露（`gated`：裁剪范围、隐藏子集）。 |
| **外部寻址探针** | Focus Probe | 将人类在画布上的视觉指认（框选区域/分支/曲线段）翻译成的结构化查询包（含实体 ID、行号、组内偏离度、入图过滤上下文），供 Agent 跨源检索。 |
| **回炉验真** | Data Reverification | Agent 从实验记录或文献获得候选假说后，必须回到当前 `.gloss/` 或跨图 `.gloss-project.json` 原始数据中运行确定性核查，标记 `supports`、`refutes` 或 `unmeasured`。 |
| **活研究单元** | Living Research Unit | 融合了 `.gloss`（硬事实）、`.gloss.view`（多形态视图）与 `.gloss.work`（挂靠证据链、已排除混杂项与人类判断）的可交互、可追问交付物，取代传统的静态死图片。 |
