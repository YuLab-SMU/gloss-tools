# `gloss-tools` 总体系统架构与开放协议契约

本文件定义 `gloss-tools` 的全局分层架构、四元资产契约、三层图形模型、四层认识论卫生边界以及各子包的模块协同关系。各子系统的内部算法、数据结构与接口细节见 [`docs/modules/`](modules/) 下的六个专项规范。

---

## 1. 全局系统架构图

```mermaid
flowchart TB
  subgraph Compilers["上游协议编译器层（独立于本仓库）"]
    RGloss["gloss (R 核心包)\nggplot2 · patchwork · ComplexHeatmap · base · grid"]
    FuturePy["未来多语言编译器\nPython matplotlib · seaborn · scanpy 等"]
  end

  Crystal["<figure>.gloss/ 开放晶核包 (Schema v1.2+)\n只读不可变 · manifest.json SHA-256 锁定\n硬事实账本 + 语义场景图 + 原始/编号矢量图"]

  RGloss & FuturePy --> Crystal

  subgraph CoreEngine["packages/engine（纯 Python 确定性核心引擎 & 统一 CLI: glt）"]
    ModAudit["01. 协议加载与可信审计护栏\n完整性 · 入图漏斗 · 静默丢行 · 图注对账"]
    ModView["02. 语义场景与智能呈现编译器\n排版避让求解 · 语义换色 · 主题适配 · 契约保真 · 跨版重放"]
    ModCog["03. 结晶核探针与跨图认知引擎\n双向寻址探针 · 四层工作态 · 回炉验真 · 跨图实体网"]
  end

  Crystal --> ModAudit & ModView & ModCog

  subgraph Sidecars["旁侧派生与认知资产（与只读晶核严格解耦）"]
    DotView["<figure>.gloss.view/\n声明式视图规范 · 多形态输出 · 保真回执"]
    DotWork["<figure>.gloss.work/\n选区探针 · 外部证据 · 验真假说 · 人类裁决"]
    DotProj[".gloss-project.json\n跨图共享实体索引 · 晶核繁衍演化树"]
  end

  ModView <--> DotView
  ModCog <--> DotWork & DotProj

  subgraph Surfaces["对外产品与生态接口层"]
    MCP["packages/mcp\n标准 MCP Server + 交互式 MCP App 桥接"]
    Skills["packages/skills\n4 套便携式 SKILL.md 工作流协议"]
    Canvas["packages/canvas\n零后端静态 Web 探索与受约束排版画布"]
    Living["Living Research Unit (.gloss.html / bundle)\n自包含可追问活研究单元导出包"]
  end

  CoreEngine --> MCP & Skills & Canvas
  DotView & DotWork & Crystal --> Canvas
  Canvas --> Living

  subgraph Consumers["主流消费端与协作角色"]
    Workbenches["AI 科研与编码工作台\nClaude Science · Claude Code · Codex · Biomni · Antigravity"]
    Researchers["人类研究者 / 审稿人 / 合作方"]
    Reports["Quarto / HTML 报告 · 论文互动附件 · Shared Working Record"]
  end

  MCP & Skills --> Workbenches
  Canvas <--> Workbenches
  Canvas <--> Researchers
  Living --> Reports & Researchers
```

---

## 2. 不可违背的四元开放资产契约

生态内一切读写操作严格遵循**“源核只读锁定、呈现声明可重放、认知分层可追溯、跨图实体轻索引”**原则：

| 资产路径 | 可变性 | 写入主体 | 核心职责与内部组成 | 详细规范 |
| :--- | :---: | :--- | :--- | :--- |
| **`<fig>.gloss/`** | **只读不可变** | 上游协议编译器（如 R `gloss`） | 封存原始底图（`assets/original.svg`）、带叶子 `<g data-gloss-leaf>` 与原语 `data-gloss-el` 寻址锚点的工作底图（`scene/scene.svg`）、同尺寸预览图（`assets/preview.png`）、场景明细（`scene/{leaves,texts,elements}.json` 与 `scene/rasters/*.png`）、带 `_row_id` 的两级数据表与分组索引（`tables/*.csv\|.parquet`、`tables/schema.json`、`tables/groups_*.json`）、入图漏斗（`ir.data_funnel`）、丢行账本（`row_accounting`）、聚类树拓扑（`ir.trees`）、跨图实体（`entities`）、安全编辑契约（`scene.role_contracts`）、来源会话快照（`sources/`）及 `manifest.json` 全量 SHA-256 摘要。 | [模块 01](modules/01-engine-and-audit.md) |
| **`<fig>.gloss.view/`** | **可再生 / 多视图并存** | `engine.view` + `canvas` 排版器 | 存储声明式呈现规范（`specs/<view_id>.json`）、编译产出的多用途图形（`outputs/<view_id>.svg` / `.pdf` / `.png`）以及契约级防走样数学验证回执（`receipts/<view_id>.json`）。同一晶核可同时挂接期刊单栏版、双栏版、色盲友好版、汇报高亮版与详注版，且支持在源核重跑升级后一键重放。 | [模块 02](modules/02-semantic-view-engine.md) |
| **`<fig>.gloss.work/`** | **持续演进（追加可溯）** | `engine.work` + `canvas` + Agent | 承载围绕晶核生长的旁侧认知工作态：`workspace.json`（绑定源核哈希与版本）、`focus.json`（视觉焦点与结构化外部寻址探针）、`evidence.json`（带出处与时间戳的实验记录/临床备注/外部文献）、`hypotheses.json`（含回炉数据验真状态与排除理由）、`decisions.json`（人类科学裁决与下游验证图指针）。 | [模块 03](modules/03-cognition-and-graph.md) |
| **`.gloss-project.json`** | **增量刷新索引** | `engine.project` 索引器 | 扫描课题目录内所有 `.gloss/` 与 `.gloss.work/`，构建 `entity_role + entity_id -> 跨图落点/表行/偏离特征` 的秒级穿透索引，以及基于 `parent_capture_id` 和假说派生关系的**晶核繁衍有向图**。 | [模块 03](modules/03-cognition-and-graph.md) |

---

## 3. 两大核心架构模型

### 3.1 图形表达的三层解耦模型（让事实硬，让表达活）

为了终结“改代码难排版、手改 SVG 毁事实”的矛盾，`gloss-tools` 将每张图表在逻辑上严格拆解为三层：

1. **第一层：硬事实层（Canonical Fact Layer — 位于 `.gloss/`）**  
   回答**“这张图到底表达了什么计算事实？”**——包含输入数据映射、实体身份、分组与聚类顺序、统计变换结果、坐标比例尺与变换函数（如 `log10`）、过滤/裁剪记录以及代码环境。**此层在呈现编辑中绝对不可篡改。**
2. **第二层：语义场景层（Semantic Scene Layer — 位于 `.gloss/asset-map.json` 并在内存中构建为场景图）**  
   回答**“画面由哪些语义角色组成，彼此有何拓扑与约束关系？”**——将底层几何图元提升为带身份的场景节点（数据标记、面板、坐标轴、刻度标签、逻辑文本块 `text_block_id`、引线锚点 `target_anchor_pt`、图例与语义色板令牌 `scale_id`/`color_token`、依附拓扑 `attached_to` 与纵横比锁 `aspect_lock`），并为每类角色绑定三级**安全编辑契约（`locked` / `editable` / `gated`）**。
3. **第三层：智能呈现层（Intelligent Presentation Layer — 位于 `.gloss.view/`）**  
   回答**“如何把同一份事实针对当前媒介表达得最清晰、最美观？”**——通过声明式操作算子、约束布局求解器与前端受约束直接操纵，执行自动换行、碰撞避让补引线、全局语义换色、多面板重排、期刊/汇报主题适配与重点标注，最后经独立保真校验器（Fidelity Gate）核验通过后产出目标图形。

### 3.2 开放世界认知的四层认识论卫生模型（让外部信息挂得准，验得真）

为了防止大模型将泛化联想包装成既定事实，系统在数据结构层面强制隔离四类认识论对象：

```mermaid
flowchart LR
  L1["第 1 层：硬计算上下文 (.gloss/)\n生成事实：图元 ↔ 表行 ↔ 实体 ↔ 统计口径 ↔ 漏斗\n[编译器锁定，零猜测]"]
  L2["第 2 层：带出处外部证据 (evidence.json)\n私有现场（ELN/临床表/Git）+ 公共世界（文献/通路库）\n[强制携带来源 URI、时间戳与锚定图元/实体]"]
  L3["第 3 层：回炉验真假说 (hypotheses.json)\n候选因果解释 + 硬数据核查脚本/查询结果\n[强制标注 supports / refutes / unmeasured，保留阴性排除项]"]
  L4["第 4 层：人类科学承诺 (decisions.json)\n研究者判断（采纳 / 驳回 / 搁置 / 触发重算验证）\n[驱动生成下一颗验证图晶核]"]

  L1 -->|"解码寻址探针"| L2
  L2 -->|"形成候选机制"| L3
  L3 <-->|"回到硬数据对撞证伪"| L1
  L3 -->|"提交证据链"| L4
  L4 -.->|"繁衍下一代 .gloss"| L1
```

---

## 4. 代码包与模块职责矩阵

| 目录路径 | 技术栈与依赖纪律 | 对应模块规范 | 核心对外产物 |
| :--- | :--- | :--- | :--- |
| **`packages/engine/`** | Python `>=3.11`，标准库优先 + 极简确定性科学/XML 依赖，零 R 运行时依赖 | [模块 01](modules/01-engine-and-audit.md)、[模块 02](modules/02-semantic-view-engine.md)、[模块 03](modules/03-cognition-and-graph.md) | Python SDK `gloss_tools` 与统一命令行 `gloss-tools`（简写 `glt`） |
| **`packages/mcp/`** | 标准 MCP Python SDK（stdio / Streamable HTTP）+ MCP Apps UI 资源声明 | [模块 04](modules/04-agent-interfaces.md) | 高层门控 MCP 工具集（带结构化 `gate_status` 与重试引导）及工作台内嵌画布唤起器 |
| **`packages/skills/`** | 标准 Markdown + YAML Frontmatter（跨宿主兼容） | [模块 04](modules/04-agent-interfaces.md) | `gloss`、`gloss-investigate`、`gloss-view-design`、`gloss-audit-report` 四大可移植协议包 |
| **`packages/canvas/`** | 现代轻量纯静态 Web 前端（TypeScript + 零后端单文件可打包构建） | [模块 05](modules/05-canvas-and-living-unit.md) | 独立浏览器拖入式画布、MCP App 视图、Quarto/HTML 嵌入组件及自包含 `.gloss.html` 活研究单元导出器 |
| **`showcase/`** | 真实科研多图 `.gloss/` 夹具 + 自动化复现脚本 | [模块 06](modules/06-showcase-and-evals.md) | “离群样本跨源破案闭环”与“一核多态安全出版闭环”完整演示资产 |
| **`evals/`** | 可复现评测运行器 + 标准评分器（Grader） | [模块 06](modules/06-showcase-and-evals.md) | “扁平 PNG / 裸 SVG” vs “`gloss-tools` 晶核管道”四维量化实证报告 |
