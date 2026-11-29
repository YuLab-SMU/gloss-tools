# 模块 04：Agent 协同接口规范（MCP Server、MCP Apps 与 Skills 协议族）

- **所属代码包**：`packages/mcp` 与 `packages/skills`
- **目标宿主**：Claude Science、Claude Code、Codex、Cursor、Antigravity、Biomni 及任何兼容 Model Context Protocol 的科研智能体系统

---

## 1. 模块定位：赋予通用 Agent“图形寻址力、安全表达力与交互画布”

通用大模型和主流 AI 工作台擅长跨源信息检索、代码编写与多步推理，但在处理科学图表时存在三大天然盲区：
1. **视觉无地址**：看扁平 PNG 只能靠像素猜测数值与样本身份；
2. **修图无约束**：直接读写原始 SVG 极易写坏 XML 或篡改真实数据坐标；
3. **交互无空间**：纯文本聊天框无法让研究者“顺手圈出异常点”或“直观拖拽微调一个标签”。

本模块严格遵循**“不重造聊天平台，只输出标准高层语义原语与嵌入式画布”**策略，将 `packages/engine` 的确定性能力封装为三层协同接口：
- **标准 MCP 工具面（9 个高层门控工具）**：以紧凑 JSON 交互，内置 `PASS / WARN / FAIL` 自动反馈循环；
- **交互式 MCP App 视图资源（`ui://gloss/canvas`）**：在支持 MCP Apps 的现代工作台侧栏直接唤起 [模块 05 画布](05-canvas-and-living-unit.md)，实现“人点选/拖拽 ↔ Agent 检索/求解”同屏联动；
- **便携式 `SKILL.md` 协议族（4 套工作流技能）**：指导 Agent 按科学方法论有序调用工具，杜绝盲目试探与未经验证的泛化结论。

---

## 2. 标准 MCP 工具矩阵（9 个正交语义原语）

所有工具严禁向模型上下文倾倒大体积原始 CSV 或整份 SVG 源码，统一消费语义参数并返回高信噪比结构化诊断：

| 分组 | MCP 工具名 | 核心输入参数 | 核心行为与门控保证 |
| :--- | :--- | :--- | :--- |
| **感知与可信护栏** | `gloss_inspect` | `bundle_path` | 毫秒级返回 `< 4 KB` 全局摘要：面板与比例尺、图层统计口径、语义色板字典、可连接实体键、`role_contracts` 摘要及静默丢行红黄灯预警。 |
| | `gloss_audit` | `bundle_path`, `claims?`, `compare_parent?` | 执行 SHA-256 哈希核验、全链路样本漏斗与静默丢行（`NA`/`oob`）排查、图注定量声明逐条对账及父子晶核演化比对；发现冲突高声返回 `WARN/FAIL`。 |
| **语义智能呈现** | `gloss_compile_view` | `bundle_path`, `view_id`, `profile?`, `operations?`, `authorize_gates?` | 基于语义场景图执行主题换装、自动文字避让补引线、令牌全局换色、多面板重构与智能标注，并**强制过保真门控**；触碰 `locked` 或未授权 `gated` 属性时直接拦截写入并返回精确冲突项。 |
| | `gloss_replay_view` | `spec_path`, `target_bundle_path`, `out_dir?` | 将旧版晶核上打磨好的 `.gloss.view` 声明式排版规范无损重放到重跑更新后的新版 `.gloss` 晶核上，自动重新求解布局并签发新保真回执。 |
| | `gloss_verify_view` | `bundle_path`, `candidate_svg_path` | 对任意外部生成或手工调整的 SVG 独立运行仿射不变性、刻度真值与语义颜色守恒核验，签发或驳回 `receipt.json`。 |
| **结晶核认知与图谱** | `gloss_focus_probe` | `bundle_path`, `selector` (`box` / `mark_ids` / `branch` / `entities`) | 双向寻址解码：将视觉焦点译为含实体 ID、组内偏离度、协变量共变与漏画同伴的 `FocusProbe`；或将目标实体反投为图面坐标与高亮视图。 |
| | `gloss_project_graph` | `project_dir`, `query_entities?`, `refresh?` | 增量更新并检索 `.gloss-project.json`：瞬间穿透目标实体在全课题所有 `.gloss` 图中的落点、数值、过滤状态及晶核繁衍演化树。 |
| | `gloss_work_ledger` | `bundle_path`, `action` (`read` / `add_evidence` / `upsert_hypothesis` / `record_decision`), `payload` | 按四层认识论卫生读写 `.gloss.work/`：拦截无来源 URI 或无实体锚点的证据，拦截缺少回炉硬数据核查（`reverification_checks`）的定性结论。 |
| **空间画布协同** | `gloss_open_canvas` | `bundle_path`, `mode` (`investigate` / `style`), `focus_id?`, `view_id?` | 在支持 MCP Apps 的工作台中直接挂载交互式探索与受约束排版画布（在纯 CLI 宿主中生成本地零后端静态预览入口或导出 `.gloss.html`）。 |

---

## 3. 门控反馈重试协议（Gated Retry Protocol）

实证研究表明，为科学 Agent 引入确定性门控反馈重试可将复杂长程任务可靠性提升约 10 个百分点。`packages/mcp` 所有工具统一返回以下标准信封：

```json
{
  "ok": false,
  "gate_status": "FAIL",
  "tool": "gloss_compile_view",
  "error_code": "CONTRACT_GATED_AXIS_CLIP",
  "summary": "Requested y-axis range [0, 8] clips 2 rendered data marks (P047, P050) without explicit gate authorization.",
  "violations": [
    {
      "node_id": "panel_1.scale_y",
      "contract_tier": "gated",
      "affected_entities": ["P047", "P050"],
      "detail": "2 points at y=9.4, 11.2 would become out-of-bounds."
    }
  ],
  "retry_guidance": "Prefer adding an inset zoom overlay via op='add_inset_zoom' to preserve all points; or ask the human user for explicit approval before passing authorize_gates=['axis_range_clip']."
}
```

### 门控行为三原则
1. **PASS**：操作完全满足数据守恒与认识论卫生，返回精简结果引用与回执路径；
2. **WARN**：操作已完成，但存在必须向人类显式汇报的方法学注意事项（如源图自身存在 `NA` 丢行、图注存在轻微四舍五入漂移、或某假说关键变量 `unmeasured`）；
3. **FAIL**：操作被硬性阻断，目标文件保持原子未修改状态，同时通过 `retry_guidance` 给出精确、可执行的参数修正路径，让 Agent 在 1–2 轮内自动收敛而无需盲猜。

---

## 4. 便携式 `SKILL.md` 协议族设计（`packages/skills`）

为了在同时具备本地文件/终端搜索能力（翻查实验记录本、Git 历史、本地临床表）与联网文献检索能力的 Agent 中最大化释放“结晶核”威力，维护 4 个分层协作的标准 Skill：

### 4.1 `gloss` —— 核心路由与渐进感知总协议
- **触发条件**：工作区出现 `*.gloss/`、`*.gloss.zip`、`.gloss-project.json` 或用户要求分析、核查、美化科学图表。
- **核心纪律**：
  1. 永远先调 `gloss_inspect` 获取全貌，绝不直接 `cat` 原始 SVG 或大表；
  2. **三轨智能分流**：
     - 纯视觉排版、期刊换装、重点标注 → 路由至 `gloss-view-design`（写 `.gloss.view/`，零重跑 R 代码）；
     - 异常样本溯源、跨图关联、结合实验记录与文献解释原因 → 路由至 `gloss-investigate`（写 `.gloss.work/`，执行四步飞轮）；
     - 需要更改统计模型、新增分层检验或修正错误过滤逻辑 → 编写/修改上游分析脚本生成新一代 `.gloss/` 子晶核（绑定 `parent_capture_id`），并按需调用 `gloss_replay_view` 继承既有排版。

### 4.2 `gloss-investigate` —— 结晶核开放世界破案协议
严格编排讨论稿确立的四步科学认知飞轮：
1. **解码探针**：根据用户视觉指认或自动离群扫描调用 `gloss_focus_probe`，提取精确 `entity_ids`、偏离倍数与漏画同伴；
2. **内外双线检索**：拿着探针实体向内检索工作区实验记录、临床元数据与代码演化历史，向外检索文献、通路与药物靶点库，调用 `gloss_work_ledger(add_evidence)` 逐条锚定入库；
3. **强制回炉硬数据证伪**：针对每条候选机制，必须查询当前晶核表或通过 `gloss_project_graph` 穿透课题其余图表完成定量检验，如实登记 `supports`、`refutes`（保留阴性排除项！）或 `unmeasured`；
4. **呈交人类裁决**：汇总清晰的三源证据链与唤起画布入口，等待人类研究者确认或触发下一张验证图生成。

### 4.3 `gloss-view-design` —— 语义级智能呈现与多态出版协议
指导 Agent 将用户模糊的审美与排版诉求（如“改成适合 *Nature* 双栏的色盲安全图，把四个耐药样本标出来且不要压线”）精准编译为声明式操作序列：
- 优先组合主题 Profile、语义色板重映射、自动文字避让与非破坏性 `semantic_overlay`；
- 遇到 `fidelity_gate` 报警时依据 `retry_guidance` 自适应修正布局间距或改用引线/局部放大附图；
- 支持一键批量派生“期刊主图版 + 补充材料详注版 + 组会汇报聚光灯版”。

### 4.4 `gloss-audit-report` —— 投稿排雷与“活研究报告”编织协议
- 面向论文终稿审查、审稿人回复与多图项目总结：自动遍历全项目 `.gloss/` 与论文文稿/图注，批量运行 `gloss_audit` 输出零遗漏统计对账单；
- 汇总 `.gloss-project.json` 与各图 `.gloss.work/` 中已获人类确认的证据链及已排除混杂项，生成可嵌入 `.gloss.html` 活知识晶体的可追溯研究报告。
