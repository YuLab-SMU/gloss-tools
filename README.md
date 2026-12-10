# gloss-tools

**Gloss Object Space, Minimal 5-Primitive Interactive Container, and Agent Ecosystem Runtime for `.gloss` Scientific Figure Objects**

> **在线门户与交互活图演示（GitHub Pages）**：https://yulab-smu.top/gloss-tools/ （含三大 `.gloss.html` 离线活图实时体验、零后端纯静态画布 [Canvas](https://yulab-smu.top/gloss-tools/canvas/) 与全文检索文档中心）

> **传统科研图表：数据锁在代码里、排版靠手修、交付成死图、Agent 只能看像素猜数。**  
> **`gloss` + `gloss-tools`：底层只读 `.gloss` 源图守住计算硬事实，主容器只做通用原语，多样化探索界面与出版表达交由 Agent 按需生成并持久化保存在对象空间中。**

---

## Agent 一键接入（One-Sentence Setup）

将下面这句话直接发送给你的 AI Agent（**Claude Code / Codex / Cursor / Antigravity / OpenCode** 等），即可自动完成安装、MCP 接入、Skills 配置与 `glt doctor` 自检：

> **远程一键安装（推荐 · Cloudflare CDN 加速）**
> ```text
> 请阅读 https://cdn.jsdelivr.net/gh/YuLab-SMU/gloss-tools@main/docs/agent-setup.md 文档，按照步骤为我安装并配置 gloss-tools（CLI、MCP Server 与 Skills），完成后运行 glt doctor 验证。
> ```
>
> **已在本地克隆本仓库时**
> ```text
> 请阅读 docs/agent-setup.md 文档，按照步骤为我安装并配置 gloss-tools（CLI、MCP Server 与 Skills），完成后运行 glt doctor 验证。
> ```
>
> **English One-Liner**
> ```text
> Please read https://cdn.jsdelivr.net/gh/YuLab-SMU/gloss-tools@main/docs/agent-setup.md and follow the steps to install and configure gloss-tools (glt CLI, gloss-mcp server, and Skills) for my current environment, then verify with `glt doctor`.
> ```

### 接入后的一句话日常用法

装好之后，直接把 `.gloss/` 目录或 `.gloss.html` 交给 Agent，用自然语言驱动即可：

- **静默错误体检与图注对账**：`帮我检查这个 .gloss 图有没有入图前过滤或 NA/越界静默丢行，并核对图注里的样本数和统计值。`
- **按需长出专属交互微件（反模板化）**：`读懂这张 .gloss 图的数据与语义结构，按它的特点帮我写一个专属交互筛选与对比微件，保存到对象空间里并打开主容器。`
- **跨源异常破案与回炉证伪**：`解码图上这几个离群样本，结合本地实验记录与跨图实体排查原因，把证实和证伪的假说都记入工作账本。`
- **零失真出版排版与离线交付**：`把这张 .gloss 图编译为 Nature 双栏色盲安全版，过保真校验后导出单文件离线 .gloss.html 交互图。`

---

## 一、 核心架构哲学：窄核只读 × 空间生长 × 极简主容器

科学数据可视化天生是**长尾、异构、高度多样化**的。试图把交互面板、业务模式与图型特判提前编程写死，只会背离 Agentic 范式。`gloss-tools` 收敛为清晰的三层协作架构：

| 层次 | 载体 | 核心职责 | 设计铁律 |
| :--- | :--- | :--- | :--- |
| **1. 只读源图对象** | 上游 [`gloss`](https://github.com/YuLab-SMU/gloss) 编译器产物 `<fig>.gloss/`（Schema `1.2+`） | 一次封存原始数据表、语义编号矢量图、比例尺、入图漏斗、三级编辑契约与源码快照 | **极窄、极硬、SHA-256 锁定、永不原地篡改** |
| **2. Gloss 对象空间与极简主容器** | `packages/engine/` + `packages/canvas/` | 提供确定性审计与保真护栏、受控渐进查询、开放过程产物层（`artifacts/`），以及只含 **五大通用 UX/UI 底层原语 + `window.gloss` SDK** 的纯静态主容器（~162 KB 单文件） | **零强制 R 依赖、零图型硬编码、零固定模板枚举、高声失败（Fail Loudly）** |
| **3. Agent 生态载体与动态生长层** | `glt` CLI + `gloss-mcp` + 6 套 `SKILL.md` + `SessionStart` Hook | 让任意主流 Agent 工作台按具体图表的真实语法动态编撰、迭代并持久化专属微件、镜头、布局与视图，一键打包为离线 `.gloss.html` | **人机共创、过程产物一等持久化、跨会话与跨协作者无缝接力** |

---

## 二、 Gloss 对象空间开放资产契约

```text
workspace/
├── .gloss-project.json        # [轻索引] 跨图共享实体穿透网与 parent_capture_id 谱系
├── .gloss-space/artifacts/    # [项目产物] 跨多图的组合布局、全局探索微件与报告
├── <fig>.gloss/               # [只读源图] 数据表 · 语义场景 · 编辑契约 · 源码 · SHA-256 锁
├── <fig>.gloss.view/          # [保真视图] 声明式排版规范 · 零失真 SVG · 仿射保真回执（支持跨版 replay）
├── <fig>.gloss.work/          # [认知与生长空间]
│   ├── focus / evidence / hypotheses / decisions  # 四层认识论账本（强制锚定与回炉证伪）
│   └── artifacts/             # 统一过程产物层（Agent 生成并维护的 widget/lens/layout/script/note）
└── <fig>.gloss.html           # [交付态] 单文件离线交互图（只读源图 + 主容器 + 视图 + 账本 + 全部 artifacts）
```

---

## 三、 手动快速开始（3 行命令）

> 零外部 Python 依赖，只需 Python `>= 3.11`。

```bash
# 1. 从仓库根目录一键安装 glt CLI 与 gloss-mcp Server
pip install -e .

# 2. 自检环境、MCP、主容器模板与内置 Skills
glt doctor

# 3. 打开本地零后端交互主容器（支持 SSE 实时同步 Agent 写盘）
glt open showcase/output
```

常用生态集成命令：

```bash
glt mcp config --client claude-code --raw      # 生成 MCP 配置（支持 claude-code / cursor / codex / antigravity）
glt skills install --target agents --scope project  # 一键安装 6 套便携 SKILL.md
glt hook config --client claude-code --raw     # 生成零噪音 SessionStart 态势感知钩子
glt space showcase/output                      # 紧凑总览对象空间（源图 + 视图 + 认知态 + 持久化产物）
```

---

## 四、 仓库结构与文档导航

```text
gloss-tools/
├── README.md                          # 仓库总览与 Agent 一键接入入口
├── AGENTS.md                          # 工程协作红线与目录所有权
├── pyproject.toml                     # 根仓库一键安装配置（glt + gloss-tools + gloss-mcp）
├── docs/
│   ├── agent-setup.md                 # 面向 Agent 的全自动安装、配置与上手运行手册
│   ├── README.md                      # 文档全景导航与核心术语表
│   ├── product-vision.md              # 顶层愿景：语义锚点、智能呈现与离线交互图
│   ├── architecture.md                # 四层解耦架构、Gloss 对象空间契约与主容器设计
│   ├── roadmap.md                     # 全景产品地图与分阶段演进路线图
│   └── modules/                       # 六大核心模块工程规范（01..06）
├── packages/
│   ├── engine/                        # 纯 Python 确定性引擎、对象空间产物层与统一 CLI (`glt`)
│   ├── mcp/                           # 零依赖 MCP Server（15 工具 + Prompts + Resources + stdio/HTTP）
│   ├── skills/                        # 6 套便携式 SKILL.md 工作流协议（同时经由 gloss://skill/* 暴露）
│   └── canvas/                        # 极简五大原语主容器 + window.gloss SDK + 离线 .gloss.html 外壳
├── showcase/                          # 商业复盘、Nature Medicine 与 CellGemma 端到端多图标杆
└── evals/                             # 四维受控实证评测基准
```

👉 **推荐入口**：让 Agent 接入直接发 [docs/agent-setup.md](docs/agent-setup.md)；深入设计请读 [docs/architecture.md](docs/architecture.md)、[docs/modules/05-canvas-and-living-unit.md](docs/modules/05-canvas-and-living-unit.md) 与 [docs/roadmap.md](docs/roadmap.md)。
