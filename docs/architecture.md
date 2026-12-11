# `gloss-tools` 总体系统架构与开放协议契约

本文件定义 `gloss-tools` 的全局四层架构、**Gloss 对象空间（Gloss Object Space）**开放资产契约、三层图形表达模型、四层认识论卫生边界以及主容器五大底层原语。各子系统的详细算法与接口规范见 [`docs/modules/`](modules/)。

> **核心范式原则**：科学数据可视化天生是长尾、异构且随科学问题动态演化的。`gloss-tools` 拒绝把 UI 面板、图型分支与交互流程提前模板化写死，而是聚焦打造 **“只读源图对象 + 可生长的 Gloss 对象空间 + 极简五大原语主容器 + Agent 生态技术载体”**——底层守住确定性物理护栏，上层所有多样化交互微件、定制镜头与分析胶水交由 Agent 按需生成、迭代并持久化保存在对象空间中。

---

## 1. 全局四层解耦系统架构图

```mermaid
flowchart TB
  subgraph L0["L0 · 上游图形协议编译层（外部独立仓库）"]
    RGloss["R gloss 核心包\nggplot2 · patchwork · ComplexHeatmap · ggtree · base"]
    FuturePy["未来多语言编译器\nPython matplotlib · seaborn · scanpy · plotnine"]
  end

  subgraph L1["L1 · Gloss 对象空间与确定性内核 (packages/engine)"]
    Crystal["只读源图对象 <fig>.gloss/ (Schema v1.2+)\nmanifest.json SHA-256 · 数据表 · 语义场景 · 编辑契约 · 源码"]
    Kernel["确定性守门与渐进查询内核\nbundle · inspect · query · focus · audit · view_compiler · fidelity_gate"]
    DotView["<fig>.gloss.view/\n声明式视图规范 · 零失真输出 · 仿射保真回执"]
    DotWork["<fig>.gloss.work/ & .gloss-space/\n四层认识论账本 + 统一开放过程产物层 artifacts/\n(widget · lens · layout · view · script · note · data)"]
    DotProj[".gloss-project.json\n跨图共享实体索引与图表谱系"]
  end

  subgraph L2["L2 · 极简主容器与五大 UX/UI 底层原语 (packages/canvas)"]
    P1["1. 空间舞台与四大插槽外壳\n缩放平移 · 多对象自由并排 · dock/drawer/overlay/stage"]
    P2["2. 图元寻址与跨板联动总线\n点选 · 框选 · 跨图实体共振高亮 · ⌘K 检索"]
    P3["3. 受约束直接操纵引擎\n自由文本拖拽/原位改字 · 锚定引线 · Data-Rail 锁死 · Undo/Redo"]
    P4["4. window.gloss SDK 与沙箱宿主\n零模板限制安全挂载 artifacts/ 微件 · 离线表查询与产物写回"]
    P5["5. 极简信任与产物检视器\nSHA-256/漏斗/保真绿灯 · 原始表与源码 · 产物开关与导出"]
  end

  subgraph L3["L3 · Agent 生态技术载体与动态生长层"]
    CLI["统一 CLI (glt)\nspace · query · artifact · mcp · skills · hook · doctor"]
    MCP["标准 MCP Server (packages/mcp)\n15 Annotated Tools · Prompts · Resources · stdio/HTTP"]
    Skills["便携 SKILL.md (packages/skills) + SessionStart Hook\n一键接入 Claude Code · Codex · Cursor · Antigravity"]
    Bespoke["Agent 按需生成并持久维护的多样化零碎\n定制交互微件 · 领域镜头 · 异形拼版 · 验证脚本与报告"]
  end

  Living["自包含交付态 <fig>.gloss.html (Living Research Unit)\n单文件离线打包：只读源图 + 主容器内核 + 视图 + 认知账本 + 全部持久化 artifacts"]

  RGloss & FuturePy --> Crystal
  Crystal --> Kernel
  Kernel <--> DotView & DotWork & DotProj
  Crystal & DotView & DotWork <--> P1 & P2 & P3 & P4 & P5
  Kernel <--> CLI & MCP & Skills
  CLI & MCP & Skills <--> Bespoke
  Bespoke -->|"持久化写入 & 增量维护"| DotWork
  DotWork -->|"热挂载 / 离线内嵌"| P4
  L1 & L2 --> Living
```

---

## 2. Gloss 对象空间开放资产契约

生态内一切读写操作严格遵守 **“源核只读锁定、呈现声明可重放、认知分层可追溯、过程产物开放持久化”** 四大铁律：

| 资产路径 | 可变性 | 写入主体 | 核心职责与内部组成 | 详细规范 |
| :--- | :---: | :--- | :--- | :--- |
| **`<fig>.gloss/`** | **只读不可变** | 上游协议编译器（如 R `gloss`） | 封存底图与语义编号矢量图（`scene/scene.svg`）、场景节点（`scene/{leaves,texts,elements}.json`）、数据表（`tables/*.csv\|.parquet`）、入图漏斗（`ir.data_funnel`）、丢行账本（`row_accounting`）、跨图实体（`entities`）、安全编辑契约（`scene.role_contracts`）、源码快照（`sources/`）及 `manifest.json` SHA-256 锁定。**绝不原地篡改。** | [模块 01](modules/01-engine-and-audit.md) |
| **`<fig>.gloss.view/`** | **可再生 / 多视图并存** | `engine.view` | 存储声明式呈现规范（`specs/<view_id>.json`）、零失真输出图形（`outputs/<view_id>.svg`）以及独立仿射保真校验回执（`receipts/<view_id>.receipt.json`），支持上游数据更新后一键无损 `view replay`。 | [模块 02](modules/02-semantic-view-engine.md) |
| **`<fig>.gloss.work/`** | **持续演进（追加可溯）** | `engine.work` + `artifacts` + Agent + 主容器 | 承载单图对象空间内的认知与动态生长产物：<br/>• 四层认识论账本：`workspace.json`、`focus.json`、`evidence.json`、`hypotheses.json`、`decisions.json`、`agent_inbox.json`；<br/>• **统一开放过程产物层 `artifacts/`**：`manifest.json` + `files/*`，保存 Agent 与人协作生成的定制交互微件（`widget`）、镜头（`lens`）、布局（`layout`）、脚本（`script`）、笔记（`note`）与派生数据（`data`），绑定源核哈希并自动检测过期（旧 `mount_ai_ui` 已直接代理至此层，消除双写）。 | [模块 03](modules/03-cognition-and-graph.md)、[模块 05](modules/05-canvas-and-living-unit.md) |
| **`.gloss-space/artifacts/` & `.gloss-project.json`** | **项目级生长与轻索引** | `engine.artifacts` + `engine.project` | 承载跨多图课题空间的项目级持久化产物（如多图叙事画板、跨队列全局探索微件），以及 `.gloss-project.json` 跨图共享实体穿透网与 `parent_capture_id` 谱系树。 | [模块 03](modules/03-cognition-and-graph.md) |

---

## 3. 两大核心架构模型

### 3.1 图形表达的三层解耦模型（事实硬 × 表达活）

1. **硬事实层（Canonical Fact Layer — `.gloss/`）**：数据映射、实体身份、统计变换、坐标比例尺与过滤漏斗，编辑过程中绝对锁死；
2. **语义场景层（Semantic Scene Layer — `asset-map.json` + `scene_graph.py`）**：将底层图元提升为带身份、拓扑边（`bound_to_scale` / `anchored_to` / `attached_to`）与三级安全编辑契约（`locked` / `editable` / `gated`）的场景节点；
3. **智能呈现与活图语法层（Presentation, Living Grammar & Artifact Layer — `.gloss.view/` + `gloss-living/v1` + `artifacts/`）**：声明式编译零失真出版变体，并通过受六重反滥用门控保护的 `gloss-living/v1` 布局/生成/交互语法按 `.gloss` 协议能力自动点亮领域插件包与多态交付壳层（工作台 / 期刊组图版 / 叙事步进版），同时保留沙箱逃生舱供 Agent 自由扩展。详情见 [模块 07](modules/07-living-figure-grammar.md)。

### 3.2 开放世界认知的四层认识论卫生模型

```mermaid
flowchart LR
  L1["第 1 层：硬计算上下文 (.gloss/)\n生成事实：图元 <-> 表行 <-> 实体 <-> 统计口径 <-> 漏斗\n[编译器锁定，零猜测]"]
  L2["第 2 层：带出处外部证据 (evidence.json)\n私有现场(local_field) · 公共文献(public_world) · 模型预测(in_silico_model)\n[强制携带 source_uri 与实体锚点]"]
  L3["第 3 层：回炉验真假说 (hypotheses.json)\n候选因果机制 + 硬数据确定性核查\n[强制标注 supports / refutes / unmeasured，保留排除分支]"]
  L4["第 4 层：人类科学承诺 (decisions.json)\n研究者裁决 (accepted / ruled_out / parked / spawn_verification)\n[驱动繁衍下一代 .gloss 对象]"]

  L1 -->|"FocusProbe + gloss_query"| L2
  L2 -->|"形成候选机制"| L3
  L3 <-->|"回炉硬数据证伪对撞"| L1
  L3 -->|"呈交证据链"| L4
  L4 -.->|"繁衍子代 .gloss"| L1
```

---

## 4. 代码包与产品载体矩阵

| 目录路径 | 技术栈与依赖纪律 | 对应模块规范 | 核心对外载体 |
| :--- | :--- | :--- | :--- |
| **`packages/engine/`** | 纯 Python `>=3.11`，零强制外部依赖、零活体 R 依赖 | [模块 01](modules/01-engine-and-audit.md)、[模块 02](modules/02-semantic-view-engine.md)、[模块 03](modules/03-cognition-and-graph.md)、[契约 v1.4](kernel-contract-v1.4.md) | `gloss_tools` SDK（含后端 `DomainPlugin` 微内核 `plugins/`、`feedback.py` 闭环反馈与跨代收敛、列式/稀疏 CSC 规模护栏）与统一命令行 `glt`（含 `plugins`、`feedback`、`space`、`query`、`artifact`、`mcp`、`skills`、`hook`、`doctor`） |
| **`packages/mcp/`** | 零外部依赖 JSON-RPC 2.0（二进制安全 `stdio` + Streamable HTTP） | [模块 04](modules/04-agent-interfaces.md) | `gloss-mcp`（17 个带 `annotations` 的门控工具，含闭环聚合工具 `gloss_feedback_loop` + 4 个 Prompts + 动态 Resource Templates + `ui://gloss/canvas`） |
| **`packages/skills/`** | 标准 Markdown + YAML Frontmatter（同时通过 `gloss://skill/{name}` 暴露） | [模块 04](modules/04-agent-interfaces.md) | 9 套便携 `SKILL.md` 协议包（含 `gloss-perturbation-loop`、`gloss-spatial-loop`、`gloss-phylogeny-loop` 三大闭环重算协议） |
| **`packages/canvas/`** | 零外部依赖纯静态构建（~3,570 行源码 -> ~162 KB 单文件 `index.html`） | [模块 05](modules/05-canvas-and-living-unit.md) | 五大底层原语主容器 + `window.gloss` 运行时 SDK + 离线 `.gloss.html` 活研究单元外壳 |
| **`showcase/` & `evals/`** | 可复现多图夹具与自动化评测器 | [模块 06](modules/06-showcase-and-evals.md) | 跨图破案、虚拟扰动裁决与一核多态安全出版标杆及四维评测报告 |
