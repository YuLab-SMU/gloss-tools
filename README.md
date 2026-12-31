# gloss-tools

**让你的 AI Agent 天生会画“可点击、不丢点、改不歪、能指着聊”的科研图表**

**[用户教程](https://yulab-smu.top/gloss-tools/docs.html) · [研究案例](https://yulab-smu.top/gloss-tools/studies.html) · [在线交互练习](https://yulab-smu.top/gloss-tools/examples.html) · [打开自己的图](https://yulab-smu.top/gloss-tools/canvas/)**

**[v0.8.0 下载](https://github.com/YuLab-SMU/gloss-tools/releases/tag/v0.8.0)** · 保存追问和原始行，按字段生成可离线搜索的审阅件。[试着核对 S48](https://yulab-smu.top/gloss-tools/demos/stores-review.html) · [查看授权和导出步骤](docs/guide/11-research-units.md)

第一次使用可以先[点开火山图查 DUSP6](https://yulab-smu.top/gloss-tools/examples.html#cellgemma-perturbation)，也可以[在多圈树上标出一支和一根柱条](https://yulab-smu.top/gloss-tools/examples.html#ring-notes)。所有练习都能在浏览器中完成，无需安装。

> **你不需要手写 R，也不需要背任何 `.gloss` 命令。**  
> 装好后，照常对你的 AI Agent（Claude Code / Cursor / Codex / Antigravity）说最朴素的科研人话——它调 R 画图时会自动走 `gloss`，帮你拦截被静默裁切的数据点、打开可点图查数的活图表，并直接读懂你在图上圈出的离群点与批注。

---

## 一、 一句话给你的 AI Agent 装好（One-Sentence Setup）

把下面这句话直接发给你的 AI Agent，它会自动完成 Python 运行时、上游 R `gloss` 编译包、MCP 工具、Skills、**默认出图规则**与**画布选区联动钩子**的全部配置，并运行 `glt doctor` 自检：

> **远程一键安装（推荐 · Cloudflare CDN 加速）**
> ```text
> 请阅读 https://cdn.jsdelivr.net/gh/YuLab-SMU/gloss-tools@main/docs/agent-setup.md 文档，按照步骤为我安装并配置 gloss-tools（含 R gloss、MCP Server、Skills、默认出图规则与选区钩子），完成后运行 glt doctor 验证。
> ```
>
> **已在本地克隆本仓库时**
> ```text
> 请阅读 docs/agent-setup.md 文档，按照步骤为我安装并配置 gloss-tools（含 R gloss、MCP Server、Skills、默认出图规则与选区钩子），完成后运行 glt doctor 验证。
> ```
>
> **English One-Liner**
> ```text
> Please read https://cdn.jsdelivr.net/gh/YuLab-SMU/gloss-tools@main/docs/agent-setup.md and follow the steps to install and configure gloss-tools (R gloss, glt CLI, gloss-mcp server, Skills, default plotting rules, and live selection hooks) for my current environment, then verify with `glt doctor`.
> ```

---

## 二、 装完怎么用？你照常说人话就行（完全不用提 `gloss`）

| 你直接对 Agent 说的人话 | 没装 gloss 的普通 Agent | 装了 gloss 后 Agent 在后台自动做的事 |
| :--- | :--- | :--- |
| **“用 `deg.csv` 帮我画张差异火山图”** | 调 R 吐一张死 PNG，越界基因被悄悄丢掉也不知道 | 自动经 `gloss_capture` 出图并弹出可点图查数的交互画布，同时主动提醒：*“有 12 个极显著基因因 `padj=0` 越界未画出，要封顶显示吗？”* |
| **（在浏览器图上框选几个点或点「问 AI」）“查查这几个样本为什么偏离”** | 让你截图画红圈，看像素猜样本名 | 钩子自动带入你刚选中的精确样本 ID、原表数值与批注，结合本地实验记录与跨图证据逐条核实 |
| **“别重跑分析，直接把图改成 Nature 双栏色盲安全版，把重叠文字拉开”** | 改写 R 脚本重画，常顺手破坏别的样式或轴范围 | 直接在语义视图层完成换色与引线避让，并做几何校验确保所有数据点坐标 `0.000 pt` 零偏移 |
| **“我更新数据重跑了图 2，帮我核对正文和图注哪些数字过期了”** | 肉眼读图凑数字，极易漏改样本量或误差棒口径 | 自动对比新旧两版底层数据账本（`gloss_diff`），逐句标出 `manuscript.md` 里必须修改的数字与结论 |
| **“把这组图打包发给导师审阅”** | 发几十兆 PDF / 文件夹，导师看不见原始数也没法锚点批注 | 导出单文件离线 `.gloss.html`，导师双击浏览器即可点图查数、卷帘对比版本并插钉导回审改意见 |

## 用户教程

[在线阅读](https://yulab-smu.top/gloss-tools/docs.html) · [从气泡图追踪 B2M 到热图](https://yulab-smu.top/gloss-tools/examples.html#members)

[![在关系图里选中 B2M，查看它在火山图、网络图和热图中的位置](docs/guide/assets/trace-b2m.png)](https://yulab-smu.top/gloss-tools/examples.html#members)

| 用户教程 | 动手练习 |
| --- | --- |
| [01 · 读懂火山图上的一个点](docs/guide/01-what-is-gloss.md) | [读 DUSP6](https://yulab-smu.top/gloss-tools/examples.html#cellgemma-perturbation) |
| [02 · 打开文件与首次出图](docs/guide/02-quickstart-5min.md) | [打开自己的图](https://yulab-smu.top/gloss-tools/canvas/) |
| [03 · 查找未画出的点](docs/guide/03-plotting-and-auditing.md) | [找 HLA-A](https://yulab-smu.top/gloss-tools/examples.html#limits) |
| [04 · 查原始行、假说与证据](docs/guide/04-point-and-investigate.md) | [核对假说](https://yulab-smu.top/gloss-tools/examples.html#evidence) |
| [05 · 对比图表与修订](docs/guide/05-publication-and-revision.md) | [核对 HCC_P19](https://yulab-smu.top/gloss-tools/examples.html#hcc-oncoprint) |
| [06 · 分享与收回批注](docs/guide/06-reviewer-and-sharing.md) | [预览分享范围](https://yulab-smu.top/gloss-tools/examples.html#review) |
| [07 · 常见问题与提问示例](docs/guide/07-faq-and-prompts.md) | 20 条中英提问示例 |
| [08 · 编辑引线与多图拼版](docs/guide/08-publication-studio-editing.md) | [选中引线](https://yulab-smu.top/gloss-tools/examples.html#leader) |
| [09 · 从气泡追踪到热图](docs/canvas-reading.md) | [追踪 B2M](https://yulab-smu.top/gloss-tools/examples.html#members) |
| [10 · 给树上的一支加标记](docs/guide/10-tree-notes.md) | [矩形树上给分支起名](https://yulab-smu.top/gloss-tools/examples.html#tree-notes) · [多圈树上拖动扇形、标注外圈](https://yulab-smu.top/gloss-tools/examples.html#ring-notes) |
| [11 · 把一行数据交给合作者核对](docs/guide/11-research-units.md) | [查 S48 的配送延误与评分变化](https://yulab-smu.top/gloss-tools/demos/stores-review.html) |

---

## 三、 核心架构哲学：窄核只读 × 空间生长 × 极简主容器

给开发者与架构师的底层契约说明：科学可视化天生是**长尾、异构、高度多样化**的。`gloss-tools` 收敛为清晰的三层协作架构：

| 层次 | 载体 | 核心职责 | 设计铁律 |
| :--- | :--- | :--- | :--- |
| **1. 只读源图对象** | 上游 [`gloss`](https://github.com/YuLab-SMU/gloss) 编译器产物 `<fig>.gloss/`（Schema `1.2+`） | 一次封存原始数据表、语义编号矢量图、比例尺、入图漏斗、三级编辑契约与源码快照 | **极窄、极硬、SHA-256 锁定、永不原地篡改** |
| **2. Gloss 对象空间与极简主容器** | `packages/engine/` + `packages/canvas/` | 提供 R 一键捕获桥（`gloss_capture`）、确定性审计与保真护栏、受控渐进查询、开放过程产物层（`artifacts/`），以及含 `window.gloss` SDK 的纯静态画布 | **零强制外部 Python 依赖、高声失败（Fail Loudly）、选区/批注实时回传 Agent** |
| **3. Agent 生态载体与动态生长层** | `glt` CLI + `gloss-mcp` (21 工具) + 便携 `SKILL.md` + `SessionStart` / `UserPromptSubmit` Hooks + 默认出图 Rule | 让任意主流 Agent 工作台在用户说科研人话时自动捕获、体检、共创微件与排版，并一键打包为离线 `.gloss.html` | **对用户隐形无负担、过程产物一等持久化、跨会话与跨协作者无缝接力** |

---

## 四、 Gloss 对象空间开放资产契约

```text
workspace/
├── .gloss-project.json        # [轻索引] 跨图共享实体穿透网与 parent_capture_id 谱系
├── .gloss-space/artifacts/    # [项目产物] 跨多图的组合布局、全局探索微件与报告
├── <fig>.gloss/               # [只读源图] 数据表 · 语义场景 · 编辑契约 · 源码 · SHA-256 锁
├── <fig>.gloss.view/          # [保真视图] 声明式排版规范 · 零失真 SVG · 仿射保真回执（支持跨版 replay）
├── <fig>.gloss.work/          # [认知与生长空间]
│   ├── focus / live_selection / comments / agent_inbox  # 实时画布选区、空间批注与 Agent 收件箱
│   ├── evidence / hypotheses / decisions                # 四层认识论账本（强制锚定与回炉证伪）
│   └── artifacts/                                       # Agent 按需生成并维护的交互微件/镜头/布局
└── <fig>.gloss.html           # [交付态] 单文件离线交互图（只读源图 + 画布 + 视图 + 账本 + 全部 artifacts）
```

---

## 五、 手动快速开始（开发者 / CLI）

> 零外部 Python 依赖，只需 Python `>= 3.11`（实时 R 出图捕获需本地 R + `YuLab-SMU/gloss`）。

```bash
# 1. 从仓库根目录一键安装 glt CLI 与 gloss-mcp Server
pip install -e .

# 2. 自检 Python、MCP、画布模板、Skills 与上游 R gloss 环境
glt doctor

# 3. 捕获任意 R 脚本为带自动静默丢点体检的 .gloss 图，并打开实时交互画布
glt capture --out figures/fig1.gloss --script scripts/fig1.R
glt open figures/
```

常用生态集成命令：

```bash
glt mcp config --client claude-code --write .mcp.json      # 无损写入 MCP 配置（claude-code / cursor / codex / antigravity）
glt skills install --target agents --scope project          # 一键安装全部便携 SKILL.md
glt rules --client claude-code --write CLAUDE.md            # 写入常驻默认出图规则（让 Agent 逢 R 画图默认用 gloss）
glt hook config --client claude-code --raw                  # 生成 SessionStart + UserPromptSubmit（画布选区自动回传）钩子
glt space showcase/output                                   # 紧凑总览对象空间（源图 + 视图 + 认知态 + 持久化产物）
```

---

## 六、 仓库结构与文档导航

```text
gloss-tools/
├── README.md                          # 仓库总览与 Agent 一键接入入口
├── AGENTS.md                          # 工程协作红线与目录所有权
├── pyproject.toml                     # 根仓库一键安装配置（glt + gloss-tools + gloss-mcp）
├── docs/
│   ├── guide/                         # 用户教程 01–08 和 10，第 09 篇见 canvas-reading.md
│   ├── agent-setup.md                 # 面向 Agent 的全自动安装、R 捕获配置与上手手册
│   ├── README.md                      # 文档全景导航与核心术语表
│   ├── product-vision.md              # 顶层愿景：语义锚点、智能呈现与离线交互图
│   ├── architecture.md                # 四层解耦架构、Gloss 对象空间契约与主容器设计
│   ├── roadmap.md                     # 全景产品地图与分阶段演进路线图
│   └── modules/                       # 核心模块工程规范（01..07）
├── packages/
│   ├── engine/                        # 纯 Python 确定性引擎、R 捕获桥、对象空间与统一 CLI (`glt`)
│   ├── mcp/                           # 零依赖 MCP Server（21 工具 + 5 Prompts + Resources + stdio/HTTP）
│   ├── skills/                        # 便携式 SKILL.md 工作流协议（同时经由 gloss://skill/* 暴露）
│   └── canvas/                        # 极简交互画布 + 选区问 AI 联动 + 离线 .gloss.html 外壳
├── showcase/                          # 商业复盘、Nature Medicine、CellGemma 与多领域闭环标杆
└── evals/                             # 受控实证评测基准与消融套件
```

👉 **推荐入口**：让 Agent 接入直接发 [docs/agent-setup.md](docs/agent-setup.md)；深入设计请读 [docs/architecture.md](docs/architecture.md)、[docs/modules/05-canvas-and-living-unit.md](docs/modules/05-canvas-and-living-unit.md) 与 [docs/roadmap.md](docs/roadmap.md)。
