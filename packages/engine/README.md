# `packages/engine` — Core Runtime, Semantic View Compiler & Cognitive Graph Engine

纯 Python 确定性核心引擎与统一命令行工具（`gloss-tools` / 简写 `glt`），零活体 R 会话依赖，直接消费开放 `<fig>.gloss/`（Schema `1.2.0+`）晶核资产包，向上统一支撑 CLI、`packages/mcp` 与静态构建管线。

## 核心子模块与职责

1. **协议加载与可信度审计护栏**（规范见 [`docs/modules/01-engine-and-audit.md`](../../docs/modules/01-engine-and-audit.md)）
   - `bundle.py` / `inspect.py`：只读零侵入目录/归档加载器，`< 4 KB` 毫秒级渐进全局感知摘要；
   - `audit.py` / `lineage.py`：`manifest.json` SHA-256 哈希锁核验、`data_funnel` + `row_accounting` + `omitted.json` 全链路样本损耗排查、图注定量声明对账与 `parent_capture_id` 演化差异审计。
2. **语义场景图与约束式智能呈现编译器**（规范见 [`docs/modules/02-semantic-view-engine.md`](../../docs/modules/02-semantic-view-engine.md)）
   - `scene_graph.py`：构建带角色、拓扑边（`bound_to_scale`、`anchored_to`、`attached_to`）与三级编辑契约（`locked` / `editable` / `gated`）的内存语义场景图；
   - `view_compiler.py` / `layout_solver.py`：出版/汇报/无障碍主题适配、长文本折行与多障碍碰撞避让补引线求解、语义令牌全图+图例原子同步换色、多面板响应式重构、意图驱动重点标注/局部放大，以及跨数据重跑的**视图重放（View Replay）**；
   - `fidelity_gate.py`：独立面板仿射不变性与刻度真值守恒数学校验器，签发 `receipt.json`。
3. **结晶核探针、认知工作态与跨图实体网**（规范见 [`docs/modules/03-cognition-and-graph.md`](../../docs/modules/03-cognition-and-graph.md)）
   - `focus.py`：图面视觉区域/聚类分支/光栅层 ↔ 底层实体 ID、组内统计偏离与漏画同伴的双向寻址探针（`FocusProbe`）；
   - `workspace.py` / `reverify.py`：严守四层认识论卫生的 `<fig>.gloss.work/` 管理（强制外部证据锚定与候选假说回炉硬数据 `supports / refutes / unmeasured` 证伪核验）；
   - `project_graph.py`：构建并检索 `.gloss-project.json` 跨图共享实体穿透网与晶核繁衍谱系树。

## 统一 CLI 命令树预览（`glt`）

```text
glt
├── inspect       # 毫秒级渐进感知晶核结构、语义色板与静默隐患预警
├── audit         # 哈希完整性、样本损耗漏斗与图注定量声明门控核验
├── diff-lineage  # 比对前后两代晶核的样本增删与过滤/统计参数变更
├── view
│   ├── compile   # 编译声明式主题/智能排版/语义标注并生成数学保真回执
│   ├── replay    # 将既有 .gloss.view 排版规范无损重放到新版数据晶核上
│   └── verify    # 独立校验任意派生 SVG 是否满足契约级几何与真值守恒
├── focus
│   ├── decode    # 视觉选区/分支 → 结构化外部寻址探针 FocusProbe
│   └── locate    # 实体 ID 列表 → 图面坐标定位、漏画诊断与高亮叠加层
├── work
│   ├── add-evidence   # 挂载带来源 URI 与实体锚点的本地现场/外部文献证据
│   ├── add-hypothesis # 提交附回炉硬数据验真记录的候选机制（含证伪排除项）
│   └── decide         # 记录人类科学裁决、审阅签核或下游验证图派生指针
├── project
│   ├── index     # 扫描课题目录构建/刷新跨图实体网与晶核演化树
│   └── lookup    # 穿透查询目标实体在全课题所有图表中的轨迹与挂靠认知
└── export-living # 打包晶核、多态视图与认知证据链为自包含 .gloss.html 活研究单元
```
