# `gloss-tools` 分阶段演进路线图与产品地图（Roadmap）

> **演进总纲**：坚持 **“核窄而硬、空间开放、主容器极简、载体原生融入 Agent 生态”**——先打穿确定性审计、语义保真呈现与认识论回炉验真闭环，再收敛为 **Gloss 对象空间 + 五大核心原语主容器 + 全栈 Agent 生态载体（CLI / MCP / Skills / Hooks）**，最终迈向跨语言科学图形开放生态。

---

## 全景产品地图（Four Product Surfaces）

```mermaid
flowchart LR
  Core["Gloss 对象空间确定性内核\n(packages/engine)"]

  Core --> S1["1. Agent 生态技术载体\nglt 统一 CLI · gloss-mcp (stdio/HTTP)\n6 套便携 SKILL.md · SessionStart Hook"]
  Core --> S2["2. 极简五大原语主容器\n本地实时共创台 (glt open + SSE)\nMCP App (ui://gloss/canvas) · 本地拖入台"]
  Core --> S3["3. 自包含活研究单元\n离线可交互 <fig>.gloss.html\n完整封存Gloss 对象 + 视图 + 证据 + 持久化 artifacts"]
  Core --> S4["4. 可信度护栏与实证评测\n4-Gate 统计对账 · Fidelity Gate 保真回执\nevals/ 四维公开受控基准"]
```

---

## Milestone 0：协议契约与模块化架构确立（已完成）

- [x] 确立“窄核 × 宽出口”、“事实硬 × 表达活”与四层认识论卫生顶层愿景（[product-vision.md](product-vision.md)）
- [x] 定义六大模块工程规范（[`docs/modules/01..06`](modules/)）与上游内核 Schema `v1.3` 协同契约（[kernel-contract-v1.3.md](kernel-contract-v1.3.md)）
- [x] 建立零外部依赖 Python 引擎（`packages/engine`）、MCP 服务端（`packages/mcp`）、静态前端（`packages/canvas`）与自动化测试管线

---

## Milestone 1：确定性核心底座、语义呈现引擎与认知探针（已完成）

- [x] **模块 01（加载与四门控审计）**：只读 `GlossBundle`（支持目录、`.zip`、`.tar.gz`、`.gloss.html`）、`<4 KB` `inspect_bundle`、SHA-256 防篡改、`data_funnel` + `row_accounting` 静默丢行排查、定量图注对账与父子谱系差异比对
- [x] **模块 02（语义场景与智能呈现）**：`SemanticSceneGraph`、三级编辑契约（`locked`/`editable`/`gated`）、出版主题 Profile、文字避让引线、语义色板与图例同步、跨版 `view replay` 及面板仿射不变性校验（`fidelity_gate`）
- [x] **模块 03（视觉焦点探针与跨图证据网）**：双向 `FocusProbe`（含热图双轴与聚类树）、四层认识论账本（强制 `source_uri` / 锚点 / 回炉数据证伪 `supports|refutes|unmeasured`）、`.gloss-project.json` 与多层次语义图谱

---

## Milestone 2：范式收敛 — Gloss 对象空间、全栈 Agent 生态载体与五大原语主容器（已完成）

针对前期前端模板化膨胀与双轨状态割裂完成全面架构纠偏：

- [x] **Gloss 对象空间统一产物层与受控渐进查询**：
  - 落地 `artifacts.py`（支持单图 `.gloss.work/artifacts/` 与项目 `.gloss-space/artifacts/`，无组件类型枚举限制，绑定源核哈希防过期）；
  - 将 `mount_ai_ui` 直接合并代理到 `artifacts/`，一步消除 `ai_ui.json` 双写（保留对存量旧目录的只读自动提升）；
  - 落地 `query.py`，支持跨目录/归档/`.gloss.html` 的有界表过滤排序、源码行切片与场景节点查询。
- [x] **全栈 Agent 生态技术载体完善**：
  - **CLI（`glt`）**：新增 `space`、`query`、`artifact`、`mcp serve|config`、`skills list|show|install`、`hook session-start|config`、`doctor` 及 `--format compact`；根目录 `pyproject.toml` 支持一键 `pip install -e .`；
  - **MCP（`gloss-mcp`）**：15 个带标准 `annotations` 的门控工具 + 4 个 MCP Prompts + 动态 Resource Templates（`gloss://skill/{name}`、`gloss://space/{target}`、`gloss://artifact/{target}/{id}`）+ 二进制安全 `stdio`（修复 UTF-8 字节计数）+ 零依赖 Streamable HTTP；
  - **Skills（`packages/skills/`）**：重构 6 套便携 `SKILL.md` 为 MCP + CLI 双载体对等与反模板 Agentic 产物编撰协议。
- [x] **主容器（`packages/canvas`）彻底去模板化瘦身重构**：
  - 将原 ~7,770 行双模式硬编码工作台收敛为 **~3,570 行（单文件 ~162 KB，压缩 54%）五大底层原语主容器**；
  - 移除固定模式切换、组版模板与图型启发式；原生挂载 `dock` / `drawer` / `overlay` / `stage` 四大产物槽，上线完整 **`window.gloss` 运行时 SDK**（离线 `queryTable`、`saveArtifact`、`askAgent` 与双向选区联动，向下兼容 `window.glossUI`）。

---

## Milestone 3：后端瘦身收口、反模板标杆验证与公开基准（进行中）

- [x] 落地 3 套多引擎科研与商业标杆案例（`showcase/`）与 4 维公开受控实证评测（`evals/run_evals.py`）
- [ ] **MCP 工具面与图谱模块进一步收敛**：评估合并 `project_graph` 与 `semantic_graph` 的重复入口，把特定领域启发式下放至可选扩展或 Skill
- [ ] **“零模板 Agent 生长”跨领域双标杆评测**：使用两类截然不同的异构可视化（如多组学图 vs 临床/商业队列图），端到端验证同一极简主容器靠 Agent 动态生成并持久维护专属微件、打包离线 `.gloss.html` 的完整闭环

---

## Milestone 4：零摩擦流水线与跨语言 `.gloss` 协议生态（规划中）

- [ ] **无感融入日常科研流水线**：与上游 `gloss` 协同提供 Quarto / R Markdown / Nextflow / RStudio / Positron 自动伴随捕获与对象空间集成
- [ ] **跨语言协议编译器生态**：推动 Python 绘图栈（`matplotlib` / `seaborn` / `plotnine` / `scanpy`）输出兼容 Schema `1.2+` 的 `.gloss/` Gloss 对象，零改造复用全套引擎、主容器与 Agent 生态载体
- [ ] **与上游数据湖仓和长期工作记录互联**：打通与 LaminDB / AnnData 血缘哈希及长期共享工作记录体系的标准对象接口
