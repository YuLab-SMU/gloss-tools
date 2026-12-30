# `gloss-tools` 文档架构与导航中心

本目录收录 `gloss-tools` 的完整战略设计、协议契约与工程模块规范。整套文档围绕一个核心判断展开：

> **`.gloss` 不只是图表的归档终点，而是开放世界科学认知网络的“硬事实语义锚点”与“可智能操控的语义图形底座”。**  
> 上游编译器负责把核做得**极窄、极硬、零猜测**；`gloss-tools` 负责把出口做得**极宽、极活、可验证、可持续生长**。

---

## 一、 文档全景图

```mermaid
flowchart TD
  Vision["product-vision.md\n战略愿景：语义锚点 · 智能呈现 · 活研究单元"] --> Arch["architecture.md\n总体架构：三层图形结构 · 四元资产契约 · 四层认识论卫生"]
  Arch --> M1["modules/01-engine-and-audit.md\n核心底座与可信度审计护栏"]
  Arch --> M2["modules/02-semantic-view-engine.md\n语义场景图与约束式智能呈现引擎"]
  Arch --> M3["modules/03-cognition-and-graph.md\n视觉焦点探针、认知挂靠与跨图证据网"]
  M1 & M2 & M3 --> M4["modules/04-agent-interfaces.md\nMCP 语义工具面、MCP Apps 与 Skills 协议族"]
  M1 & M2 & M3 --> M5["modules/05-canvas-and-living-unit.md\n探索与受约束排版画布及活研究单元"]
  M4 & M5 --> M6["modules/06-showcase-and-evals.md\n双主线标杆案例与公开实证基准"]
  M6 --> Roadmap["roadmap.md & migration-from-core.md\n分阶段落地路线图与内核平滑迁移"]
```

---

## 二、 分层阅读指南

### 0. 用户教程

从[在线练习](https://yulab-smu.top/gloss-tools/examples.html)开始，按手里的问题选择一篇。每个练习都可以直接在浏览器操作。

| 用户教程 | 动手练习 |
| --- | --- |
| [01 · 读懂火山图上的一个点](guide/01-what-is-gloss.md) | [读 DUSP6](https://yulab-smu.top/gloss-tools/examples.html#cellgemma-perturbation) |
| [02 · 打开文件与首次出图](guide/02-quickstart-5min.md) | [打开自己的图](https://yulab-smu.top/gloss-tools/canvas/) |
| [03 · 查找未画出的点](guide/03-plotting-and-auditing.md) | [找 HLA-A](https://yulab-smu.top/gloss-tools/examples.html#limits) |
| [04 · 查原始行、假说与证据](guide/04-point-and-investigate.md) | [核对假说](https://yulab-smu.top/gloss-tools/examples.html#evidence) |
| [05 · 对比图表与修订](guide/05-publication-and-revision.md) | [核对 HCC_P19](https://yulab-smu.top/gloss-tools/examples.html#hcc-oncoprint) |
| [06 · 分享与收回批注](guide/06-reviewer-and-sharing.md) | [预览分享范围](https://yulab-smu.top/gloss-tools/examples.html#review) |
| [07 · 常见问题与提问示例](guide/07-faq-and-prompts.md) | 20 条中英提问示例 |
| [08 · 编辑引线与多图拼版](guide/08-publication-studio-editing.md) | [选中引线](https://yulab-smu.top/gloss-tools/examples.html#leader) |
| [09 · 从气泡追踪到热图](canvas-reading.md) | [追踪 B2M](https://yulab-smu.top/gloss-tools/examples.html#members) |
| [10 · 给树上的一支加标记](guide/10-tree-notes.md) | [矩形树上给分支起名](https://yulab-smu.top/gloss-tools/examples.html#tree-notes) · [多圈树上拖动扇形、标注外圈](https://yulab-smu.top/gloss-tools/examples.html#ring-notes) |
| [11 · 把一行数据交给合作者核对](guide/11-research-units.md) | [查 S48 的配送延误与评分变化](https://yulab-smu.top/gloss-tools/demos/stores-review.html) |

### 1. 顶层战略、接入指南与总体架构
- **[Agent 一键接入与自动化配置手册 (`agent-setup.md`)](agent-setup.md)**  
  面向 AI Agent 的端到端安装、MCP 配置、Skills 安装、`SessionStart` Hook 与 `glt doctor` 自检执行手册，支持“一句话发给 Agent 完成接入”。
- **[产品愿景与战略定位 (`product-vision.md`)](product-vision.md)**  
  回答“为什么不做封闭修图器或事后安检卡”：提出三层定位（技术/产品/战略）、“人 · 图（Gloss 对象）· Agent · 外部母液”四步认知飞轮、“事实硬 × 表达活”智能呈现范式、三大产品出口以及严格的边界纪律。
- **[总体系统架构与开放协议契约 (`architecture.md`)](architecture.md)**  
  定义系统全局数据流、四元文件契约（`.gloss/`、`.gloss.view/`、`.gloss.work/`、`.gloss-project.json`）、三层图形模型（硬事实层 → 语义场景层 → 智能呈现层）、四层认识论卫生模型及跨语言编译器接口边界。
- **[场景叙事驱动的产品实跑打磨法 (`methodology.md`)](methodology.md)**  
  长期研发与产品验收规范：确立「四类角色矩阵（含反面红队）→ 剧情冲突定义需求 → 真实数据与代码全栈实跑 → 实机截屏逐像素 Visual QA → 回归单测固化 → 脱敏自然剧本终验」六步闭环与三轨叙事交付标准。

### 2. 六大核心模块规范（`docs/modules/`）
1. **[模块 01：核心运行时、渐进查询与可信度审计护栏 (`modules/01-engine-and-audit.md`)](modules/01-engine-and-audit.md)**  
   Schema `1.2.0+` 多容器只读解析器、受控渐进查询（`query`）、SHA-256 哈希锁验证、入图漏斗（`data_funnel`）与静默丢行（`row_accounting`）检测、定量图注对账及谱系核查。
2. **[模块 02：语义场景图与约束式智能呈现引擎 (`modules/02-semantic-view-engine.md`)](modules/02-semantic-view-engine.md)**  
   将静态结果升维为可编程语义场景：三级安全编辑契约（`locked` / `editable` / `gated`）、自动文字换行与引线碰撞避让、语义令牌全局同步换色、多面板自适应重构、跨数据重跑的**视图重放（View Replay）**以及数学保真回执。
3. **[模块 03：视觉焦点探针、四层认识论账本、过程产物层与跨图网 (`modules/03-cognition-and-graph.md`)](modules/03-cognition-and-graph.md)**  
   视觉选区双向寻址探针（`Focus Probe`）、三源证据锚定、强制回炉硬数据证伪机制（保留 `refutes`/`unmeasured`）、人类裁决、开放式过程产物存储层（`artifacts/`）及 `.gloss-project.json` 跨图共享实体网络。
4. **[模块 04：Agent 生态技术载体：CLI、MCP Server、Prompts/Resources、Skills 与 Hooks (`modules/04-agent-interfaces.md`)](modules/04-agent-interfaces.md)**  
   面向主流科研与编码工作台的统一 `glt` CLI、15 个带 `annotations` 的门控 MCP 工具（stdio/HTTP 双传输 + Prompts + Resource Templates）、6 套便携式 `SKILL.md` 与 `SessionStart` 确定性态势钩子。
5. **[模块 05：五大底层原语主容器、`window.gloss` SDK 与“活研究单元” (`modules/05-canvas-and-living-unit.md`)](modules/05-canvas-and-living-unit.md)**  
   零后端纯静态极简主容器（空间舞台、图元寻址联动、受契约保护的直接操纵、`window.gloss` 沙箱微件宿主、信任与产物检视），拒绝写死业务模板，原生挂载持久化 `artifacts/` 并一键导出自包含 `.gloss.html` 离线交互图（.gloss.html）。
6. **[模块 06：双主线标杆案例与公开实证评测基准 (`modules/06-showcase-and-evals.md`)](modules/06-showcase-and-evals.md)**  
   定义“离群样本跨图溯源破案”与“一核多态安全出版排版”两大端到端标杆闭环，以及量化验证系统价值的四大受控实证评测任务。
7. **[模块 07：活图布局、生成与交互语法（`gloss-living/v1`）与微内核插件规范 (`modules/07-living-figure-grammar.md`)](modules/07-living-figure-grammar.md)**  
   定义面向编译后科学图表的形式化生成门控、空间主权与认知预算布局语法、保分母渐进交互语法、6 大按协议能力自动点亮插件包与多态交付壳层（`workbench` / `manuscript-plate` / `scrolly-story`）。

### 3. 真实科研场景故事与人–Agent–Gloss 交互实录
- **[科研场景故事总览 (`stories/README.md`)](stories/README.md)**：双线人物总览、四方交互记法图例与 `gloss` 五大核心作用对照。
- **[故事一：林澈的 H5N1 进化树破案、顶刊改版与跨年重放实录 (`stories/01-lin-che-h5n1-phylogeny.md`)](stories/01-lin-che-h5n1-phylogeny.md)**：7 幕 *Nature Communications* 进化流行病学实录，完整记录人–Agent–Canvas–`gloss` 会话与工具交互。
- **[故事二：林博士的 *Cancer Cell* 十四天一审修回夜战实录 (`stories/02-dr-lin-hcc-multiomics-revision.md`)](stories/02-dr-lin-hcc-multiomics-revision.md)**：6 项跨 8 大 R 绘图生态的肿瘤多组学修回实录，覆盖 18 图跨角色证据网、开放世界回炉证伪与离线 `.gloss.html` 交付。
- **[故事三：周明远教授的 30 分钟红队批评实录 (`stories/03-prof-zhou-gloss-redteam-critique.md`)](stories/03-prof-zhou-gloss-redteam-critique.md)**：以批评立场的博导/顶刊审稿人第一视角实机体检 `gloss`，实锤曝光黑话文案、三级隐藏菜单、搜索框失焦 Bug、窄屏邮票挤压、离线审阅断链与绿盾牌幻觉，并附 P0–P2 重构清单。
- **[用户体验、审阅闭环与诚实护栏系统优化方案 (`ux-redesign-plan.md`)](ux-redesign-plan.md)**：针对故事三红队体检暴露问题的七大工程根治方案、跨层代码改造清单与 Chromium 实机前后对比验收报告（离线包 `17.97 MB → 2.40 MB` / 单图 `711 KB`、连续键入保焦点、一等卷帘对比与 `2 KB` 批注回执闭环）。

### 4. 工程执行与迁移计划
- [科研图表修回升级方案](upgrade-plan.md)说明如何用新旧两版图定位过期的论文原句，以及审计、分享与离线审阅的交付顺序。
- **[双轨 Web App 架构方案 (`webapp-architecture-plan.md`)](webapp-architecture-plan.md)**：本地引擎 Web App（`127.0.0.1`）+ 零上传在线 PWA + 瘦身单文件 `.gloss.html` 三层渐进运行态设计。
- **[Rust/WASM 确定性微内核长期架构方案 (`rust-wasm-microkernel-plan.md`)](rust-wasm-microkernel-plan.md)**：将 SVG 场景/仿射、R-Tree 空间索引、CSC 稀疏列、数学保真/感知双门控与布局视图编译下沉至 `packages/core-rs/`，一核编译 Native / WASM / C-ABI 四端同构。
- [实施与验收手册](upgrade-acceptance.md)列出 T01–T11 工作包、可复制的基线实验、发布检查和回退条件。
- **[分阶段演进路线图 (`roadmap.md`)](roadmap.md)**：M0–M4 里程碑划分、最小完整闭环（MVP）定义与可量化验收标准。
- **[版本与工程变更记录 (`../CHANGELOG.md`)](../CHANGELOG.md)**：核心引擎、四模态科学矢量工作台、双向语义图例图谱与双标杆案例的阶段性实现记录。
- **[从上游 `gloss` 内核平滑迁移指南 (`migration-from-core.md`)](migration-from-core.md)**：既有原型脚本与测试资产向新架构模块的承接与能力升维路径。
- **[上游 `gloss` 内核协同升级契约 (`kernel-contract-v1.3.md`)](kernel-contract-v1.3.md)**：Schema `1.2.0 → 1.3.0` 原语级 SVG 寻址、热图双轴/聚类树拓扑、稳定语义键、超密光栅重绘规格与零摩擦 `knitr` 伴随打包规范。
- **[上游 `gloss` 闭环多模态增量契约 (`kernel-contract-v1.4.md`)](kernel-contract-v1.4.md)**：Schema `1.3.0 → 1.4.0` 空间多边形侧车（U6）、病理底图与跨分辨率桥（U7）、`ir.trees` 进化统计语义（U8）与微观实体分级/紧凑 CSC 稀疏特征侧车（U9）。

---

## 三、 核心术语速查表

| 术语 | 英文对照 | 精确定义 |
| :--- | :--- | :--- |
| **只读源图对象（Gloss Object）** | Crystallization Nucleus | `<fig>.gloss/` 资产包：将视觉张力、精确图元地址、数据实体、计算账本与代码来源焊接在一起的只读硬事实对象，使松散的外部世界信息得以精准吸附并验真。 |
| **生成事实 vs 科学解释** | Generation Fact vs. Scientific Explanation | `.gloss/` 只保证“图元由哪些数据、代码与统计口径计算生成”（生成事实）；因果机制（科学解释）必须作为外部证据与假说挂靠在 `.gloss.work/` 中并接受回炉数据检验。 |
| **语义场景层** | Semantic Scene Layer | 介于底层硬事实与最终像素/SVG 之间的结构化中间层：记录图元角色、面板拓扑、文字块尺寸、引线依附目标、语义色板令牌与三级编辑契约。 |
| **安全编辑契约** | Safe Edit Contract | 规定场景内哪些属性默认锁死（`locked`：数据坐标、刻度真值、样本映射）、哪些自由可调（`editable`：字体、间距、语义配色、避让位置）、哪些需显式授权披露（`gated`：裁剪范围、隐藏子集）。 |
| **外部寻址探针** | Focus Probe | 将人类在画布上的视觉指认（框选区域/分支/曲线段）翻译成的结构化查询包（含实体 ID、行号、组内偏离度、入图过滤上下文），供 Agent 跨源检索。 |
| **回炉验真** | Data Reverification | Agent 从实验记录或文献获得候选假说后，必须回到当前 `.gloss/` 或跨图 `.gloss-project.json` 原始数据中运行确定性核查，标记 `supports`、`refutes` 或 `unmeasured`。 |
| **活研究单元** | Living Research Unit | 融合了 `.gloss`（只读硬事实）、`.gloss.view`（多形态视图）、`.gloss.work`（挂靠证据链与裁决）以及 `artifacts/`（全部 Agent 生成并持久化的交互微件与过程产物）的自包含离线 `.gloss.html` 交付物。 |
| **Gloss 对象空间** | Gloss Object Space | 围绕一颗或多颗只读 `.gloss/` Gloss 对象生长出的统一持久化空间：底层由 SHA-256 锁死事实，旁侧通过 `artifacts/`（单图 `.gloss.work/artifacts/` 或项目 `.gloss-space/artifacts/`）持续沉淀并维护 Agent 与人在协作中生成的一切交互微件、镜头、脚本与布局。 |
| **`window.gloss` SDK** | Container Runtime SDK | 主容器向沙箱微件注入的标准双向通信桥（向下兼容 `window.glossUI`），提供选区订阅、跨板高亮、离线有界表查询（`queryTable`）、意图派发（`askAgent`）与产物回写（`saveArtifact`）。 |
