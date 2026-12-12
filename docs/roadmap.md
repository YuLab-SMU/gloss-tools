# `gloss-tools` 分阶段演进路线图与产品地图（Roadmap）

**近期目标**　让作者重跑一张图后，知道论文里哪些原句需要改、证据在哪里、已有批注与排版还能沿用多少。M3 的建议排期见[升级方案](upgrade-plan.md)，任务依赖和验证方法见[实施与验收手册](upgrade-acceptance.md)。

M0–M2 记录各阶段交付时的状态。历史体积、工具与 Skills 数量仅代表当时版本。M3 以可复现实验和修回任务的完成情况为准。

---

## 全景产品地图（Four Product Surfaces）

```mermaid
flowchart LR
  Core["Gloss 对象空间确定性内核\n(packages/engine)"]

  Core --> S1["1. Agent 生态技术载体\nglt 统一 CLI · gloss-mcp (stdio/HTTP)\n便携 SKILL.md · SessionStart Hook"]
  Core --> S2["2. 极简五大原语主容器\n本地实时共创台 (glt open + SSE)\nMCP App (ui://gloss/canvas) · 本地拖入台"]
  Core --> S3["3. 自包含活研究单元\n离线可交互 <fig>.gloss.html\n完整封存Gloss 对象 + 视图 + 证据 + 持久化 artifacts"]
  Core --> S4["4. 审计与评测\n统计对账 · 视图保真回执\n确定性回归 · 模型对照计划"]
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

## Milestone 3 · 可信审计与论文修回（核心工程已落地，待人工试点与外部模型实测）

现有 [showcase](../showcase/)、[evals](../evals/run_evals.py) 与 [benchmark_ablation.py](../evals/benchmark_ablation.py) 提供案例、确定性回归与五组对照评测底座。以下工作按依赖推进并附实测验收记录：

- [x] **T01–T03** 修复分组实绘数，统一审计、导出与评测状态。
  - **验收记录**：新增无 R 固定真值夹具与 CI（`.github/workflows/ci.yml`）；`resolve_count_scope` 统一分组实绘数口径（`fig2_store_promo.gloss` Promo=`24`、`v2`=`28` 均 `VERIFIED`）；统一五槽结构化回执与 `written` 分离（故意错声明导出返回 `FAIL` 且内嵌审计同为 `FAIL`）；无插件通用反馈保留 `WARN`，跨版收敛对持续越界实体（`S25`、`S26`）返回 `STALLED`；`evals/run_evals.py --r-free`（5/5）与完整版（12/12）均 `PASS`。
- [x] **T04–T05** 明确单图边界，提供内容预览、审阅包和完整归档。
  - **验收记录**：单图导出实测 `figures=1, indexed=0, graph=None`，压缩/未压缩导出与 Canvas 纯净模板二次导出均通过金丝雀零泄露校验；实现 `archive`/`review`/`public` 模式、`preview_share_package` 预览、导出后解包校验与 `archive` 源包 SHA-256 完整性校验；派生审阅包禁止被当作完整源包重新审计或升级为归档。
- [x] **T06–T07** 交付 Figure Diff，逐句区分新增冲突、原有问题和核验缺口。
  - **验收记录**：实现 `diff_figures` 只读引擎、`glt diff` CLI、`gloss_diff` MCP 工具（18 个门控工具）及更新后的 `gloss-audit-report` Skill；支持行序无关实体/数值对齐、等量替换与漏斗核查、Markdown/纯文本原句锚点指纹及 `MUST_UPDATE`/`PREEXISTING_ISSUE`/`STILL_HOLDS`/`NEEDS_REVIEW` 四类分级与覆盖缺口披露，默认零写入且重复运行结果一致。
- [x] **T08–T09** 验证排版重放、批注继承、离线回传与公开分享。
  - **验收记录**：`preview_replay_view`/`replay_view` 禁止静默沿用旧版 `authorized_gates` 并记录最大偏移与阈值；`migrate_comments`/`confirm_comment_migration` 实现源版本绑定、唯一语义键自动挂接、待确认队列（删除目标/多面板同名/缺版本/纯像素坐标/未确认谱系）及 `thread_id` 幂等去重；Canvas 升级为主图优先默认折叠、离线版本对比、待确认批注人工挂接与人类二次确认公开导出（Bun 32/32 单测通过）。
- [ ] **T10–T11** 验证调查建议，完成人工修回试点和五组模型对照预实验。
  - **已完成（工程与确定性底座）**：`workspace.py` 严格区分预约定反证（`refutes`）与弱证据（`insufficient_evidence`），新增 `propose_investigation_plan`（`glt work plan` / `gloss_work_ledger(action="propose_plan")`）输出同纳入条件对照组与单一可区分后续验证图建议，通过 S47–S50 三分支与独立新项目测试；`evals/benchmark_ablation.py` 完成 A–E 五组防泄露评测包构建、随机独立会话排程、结果评分器与人工试点节时门控计算器（`--self-test` 5/5 通过；全仓 Python 71/71 通过）。
  - **待完成（外部实测）**：真实研究者跨组人工修回试点计时与 1024/1440 px 离线浏览器走查记录，以及冻结外部模型版本的 A–E 五组对照实验实跑数据。

原定的图谱入口合并与跨领域微件生成专项评测保留为后续候选。先用试点记录判断它们能否降低修回成本。

---

## Milestone 4：双轨 Web App 工作台、零摩擦流水线与跨语言 `.gloss` 协议生态（推进中）

- [x] **双轨架构升级（本地引擎承载 Web App + 瘦身单文件交付）**：详见 [webapp-architecture-plan.md](webapp-architecture-plan.md)——已完成前端多文件分包（首屏 gzip `178.9 KB`，`1.06 MB` AG Grid / `dense-scatter` / `layout-engine` / `driver` 按需懒加载）、`GlossDataAdapter` + `serve.py` 流式 API（`GET /api/bootstrap` + HTTP `Range` 二进制读取 + `< 1 KB` 分域增量 SSE + `Origin`/Token 本地安全锁）、单实例守护进程 `daemon.py`（`glt open` / `glt server status|stop` / MCP `gloss_open_canvas` + `gloss_export_living`）、零上传在线 PWA（`GlossBrowserFS` 本地目录直挂与 `⌘S` 回写 `.gloss.work/` + `.gloss.zip` + Web Crypto `SHA-256`）及按图能力裁剪单文件导出（单图空壳 `1.88 MB → 442 KB`）
- [x] **Rust/WASM 确定性微内核与双栈契约同构**：详见 [rust-wasm-microkernel-plan.md](rust-wasm-microkernel-plan.md)——已落地 `schemas/v1.4/` 七套契约 Schema、Canvas `tsc --noEmit --checkJs` 静态类型门控、`packages/core-rs/` 五 Crate 工作区（`gloss-core` / `gloss-ffi` / `gloss-wasm` / `gloss-py` / `gloss-cli` + `include/gloss_core.h`）与 Python `_core_bridge.py` 差分回退（实测：`cargo test` 10/10、`GLOSS_ENGINE_BACKEND=rust` 与 `python` 双后端 pytest 均 80/80、`evals/parity_harness.py --require-rust` 全绿、`evals/run_evals.py --r-free` 5/5 全绿、Canvas `tsc` 0 错 + Bun 38/38 含实机 `gloss_core.wasm` 校验、单图 `canvas-lite.html` 维持 `426.8 KB` 零 WASM 开销）
- [ ] **无感融入日常科研流水线**：与上游 `gloss` 协同提供 Quarto / R Markdown / Nextflow / RStudio / Positron 自动伴随捕获与对象空间集成
- [ ] **跨语言协议编译器生态**：推动 Python 绘图栈（`matplotlib` / `seaborn` / `plotnine` / `scanpy`）输出兼容 Schema `1.2+` 的 `.gloss/` Gloss 对象，零改造复用全套引擎、主容器与 Agent 生态载体
- [ ] **与上游数据湖仓和长期工作记录互联**：打通与 LaminDB / AnnData 血缘哈希及长期共享工作记录体系的标准对象接口
