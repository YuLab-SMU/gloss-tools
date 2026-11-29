# gloss-tools

**The Semantic Presentation Engine, Investigation Canvas, and Open-World Cognitive Grounding Layer for `.gloss` Scientific Figure Objects**

> **传统科研绘图：代码负责正确，人工负责好看，交付瞬间推理断联。**  
> **`gloss` + `gloss-tools`：让事实保持硬，让表达保持活，让外部世界的知识精准挂靠在数据之上。**

---

## 一、 核心命题：核必须极窄极硬，出口必须极宽极活

一张科学图表从来不只是论文末尾的一幅静态插图——它是**一整串计算事实的视觉显影**，更是人类直觉与 Agent 探索进入开放世界认知网络的**最佳入口（结晶核，Crystallization Nucleus）**。

整个 `gloss` 生态采用严格的**“窄核 × 宽出口”**双层解耦架构：

| 层次 | 仓库 | 核心职责 | 设计铁律 |
| :--- | :--- | :--- | :--- |
| **事实与场景晶核** | [`gloss`](https://github.com/YuLab-SMU/gloss)（上游编译器，首发 R 内核） | 在成图瞬间一次执行，将画面、图元身份、数据映射、统计账本、入图漏斗、三级编辑契约与代码来源封存为开放的 `<fig>.gloss/`（Schema `1.2.0+`） | **极窄、极硬、只读锁定、零猜测**——如实封存计算事实与语义场景，不掺杂任何模型推断 |
| **智能表达与认知出口** | **`gloss-tools`（本仓库）** | 脱离源语言会话运行，消费开放 `.gloss/` 协议，提供**语义场景智能呈现引擎、跨源探索与受约束排版画布、跨图实体证据网、主流 Agent 接口（MCP / Skills）及“活研究单元”交付能力** | **极宽、极活、受契约保护、高声失败**——自由改变视觉表达与生长外部认知，绝不偷偷篡改底层证据 |

> **跨语言协议视野**：虽然 R 包 `gloss` 是 `.gloss/` 开放协议的第一个黄金编译器，但 `gloss-tools` 完全独立于 R 运行。未来任何科学绘图栈（如 Python `matplotlib` / `seaborn` / `scanpy`）只要输出符合同构契约的 `.gloss/` 晶核，即可零成本复用本仓库的全套智能排版引擎、探索画布与认知网络。

---

## 二、 三大核心价值支柱

### 1. 开放世界认知网络的“结晶核”（Crystallization Grounding）
普通图片有视觉张力（一眼看出“右上角四个样本不对劲”），但没有数据地址；十万行原始大表有地址，但看不出哪里值得追问；Agent 能翻遍文献与实验记录，但缺乏硬锚点时只是一杯凝结不出来的“过饱和溶液”。
- **视觉直觉秒变寻址探针**：将图面框选瞬间解码为精确实体 ID、原始表行、组内统计偏离度与过滤边界条件；
- **内外信息对撞与回炉验真**：驱动 Agent 向内翻实验现场（ELN 记录、临床随访、质控单、Git 历史）、向外查公共知识（文献、通路库、靶点库），并**强制拉回硬数据中逐条证伪筛查**，最后将验证成立的洞见挂回图元、繁衍出下一张验证图（新晶核）。

### 2. 安全编辑契约下的“语义级智能呈现引擎”（Intelligent Semantic Presentation）
终结“改 R 代码调不好复杂排版 vs 拖进 Illustrator 手改容易破坏数据关系”的长期割裂。
- **三层图形结构**：打通 **硬事实层（Canonical Facts）→ 语义场景层（Semantic Scene Graph）→ 智能呈现层（`.gloss.view`）**；
- **表达自由，证据锁死**：支持自动文字换行与引线碰撞避让、按语义色板令牌（`scale_id`）全图与图例原子同步换色、多面板自适应重排、期刊/汇报/色盲友好主题切换、离群点与趋势交叉智能标注，以及前端画布上的**人机受约束直接拖拽**；
- **可验证且可跨版本重放**：每次渲染均经 `role_contracts`（`locked` / `editable` / `gated`）检验并签发零失真回执；即使上游更新数据重跑了新版 `.gloss/`，全套出版级排版规则也可一键无损重放。

### 3. 可追问的“活研究单元”与过程可信护栏（Living Research Unit & Trust Guardrails）
- **交付形态升维**：无论是论文互动补充材料、组会汇报、合作交付还是课题交接，交付的不再是一张死 PNG，而是自带**硬事实账本 + 多场景视图 + 图元级文献/现场证据链 + 已排除假说记录 + 人类科学裁决**的活知识晶体；
- **全程高声失败（Fail Loudly）护栏**：底层内置 SHA-256 完整性校验、入图前筛选漏斗（`data_funnel`）与图内静默丢行（`row_accounting`）排查、图注统计口径对账，从根源拦截“退出码为 0 的静默失真”与看图编数幻觉。

---

## 三、 四元开放资产契约

所有模块严格遵守**“源核只读、表达分离、认知正交、跨图互联”**的文件边界：

```text
project-root/
├── .gloss-project.json      # [自动索引] 跨图共享实体穿透网（病人/样本/基因/批次）与晶核繁衍谱系树
├── fig1_response.gloss/     # [只读晶核] 硬事实账本 + 语义场景图 + 原始/编号矢量图（SHA-256 锁定）
├── fig1_response.gloss.view/# [智能呈现] 声明式排版/主题规范、多形态出版输出与契约级零失真回执
└── fig1_response.gloss.work/# [旁侧认知] 选区探针(focus)、带出处外部证据(evidence)、回炉验真假说(hypotheses)、人类裁决(decisions)
```

---

## 四、 仓库结构与文档导航

```text
gloss-tools/
├── README.md                              # 仓库总览与核心定位
├── AGENTS.md                              # 工程协作红线与模块所有权规范
├── docs/                                  # 完整产品与工程架构文档中心
│   ├── README.md                          # 文档导航地图与核心术语表
│   ├── product-vision.md                  # 顶层愿景：结晶核、智能呈现与活研究单元
│   ├── architecture.md                    # 总体系统架构：三层图形模型、四元契约与数据流
│   ├── roadmap.md                         # 分阶段演进路线图（M0–M4）
│   ├── migration-from-core.md             # 从上游 gloss 仓库承接与升级指南
│   └── modules/                           # 六大核心模块深度设计规范
│       ├── 01-engine-and-audit.md         # 模块 1：核心运行时、协议加载与过程审计护栏
│       ├── 02-semantic-view-engine.md     # 模块 2：语义场景图、智能呈现编译器与视图重放
│       ├── 03-cognition-and-graph.md      # 模块 3：结晶核探针、四层认知挂靠与跨图证据网
│       ├── 04-agent-interfaces.md         # 模块 4：MCP 语义工具面、MCP Apps 与 Skills 协议族
│       ├── 05-canvas-and-living-unit.md   # 模块 5：探索与受约束排版画布及“活研究单元”交付
│       └── 06-showcase-and-evals.md       # 模块 6：双主线标杆闭环案例与公开实证评测基准
├── packages/
│   ├── engine/                            # 纯 Python 确定性核心引擎与统一 CLI（gloss-tools / glt）
│   ├── mcp/                               # 标准 MCP Server 与交互式 MCP App 宿主适配层
│   ├── skills/                            # 便携式 SKILL.md 协议包（面向主流科研与编码工作台）
│   └── canvas/                            # 零后端静态 Web 画布（探索汇流 + 受约束排版 + 活单元导出）
├── showcase/                              # 可一键复现的多图科研发现与智能出版标杆案例
└── evals/                                 # 公开受控评测基准（认知归因、零失真排版、静默错误与口径对账）
```

👉 **推荐阅读起点**：先读 [docs/product-vision.md](docs/product-vision.md) 把握战略全貌，再通过 [docs/README.md](docs/README.md) 按模块查阅工程设计规范。
