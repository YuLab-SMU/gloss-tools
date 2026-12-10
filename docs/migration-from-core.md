# 从上游 `gloss` R 内核平滑承接与能力升维指南

目前上游 R 核心包仓库（[`gloss`](https://github.com/YuLab-SMU/gloss)）中保留了一批早期验证原型期编写的包外 Python 脚本与初始 `SKILL.md` 文件（已通过 `.Rbuildignore` 排除在 R 包构建之外）。

随着 `gloss-tools` 确立了更宽广的**“视觉锚点认知网络 + 语义场景智能呈现引擎 + 双模交互画布与活研究单元”**架构，这批资产并非简单原样搬家，而是按**“完整承接底层校验能力 → 全面升维为语义引擎与认知图谱模块 → 清理上游冗余副本”**的路径平滑演进。

---

## 1. 源资产承接与架构升维映射表

| 上游 `gloss` 原型路径 | `gloss-tools` 目标模块位置 | 对应设计规范 | 核心能力升维要点 |
| :--- | :--- | :--- | :--- |
| `skills/gloss-audit/scripts/audit_bundle.py` | `packages/engine/src/gloss_tools/audit.py` & `inspect.py` & `lineage.py` | [模块 01](modules/01-engine-and-audit.md) | 升级为统一 `GlossBundle` 加载器（支持归档免解压）、`<4 KB` 渐进感知、Schema v1.2 `ir.data_funnel` 全链路漏斗对账、`parent_capture_id` 演化比对与标准 `GateReport`。 |
| `skills/gloss-svg-refine/scripts/apply_visual_patch.py` | `packages/engine/src/gloss_tools/scene_graph.py` & `view_compiler.py` & `layout_solver.py` | [模块 02](modules/02-semantic-view-engine.md) | **重大升维**：从“给死 SVG 打局部 CSS/属性补丁”升级为构建内存**语义场景图**，新增多障碍文字碰撞避让补引线求解、`scale_id` 原子同步换色、多面板自适应重构、意图驱动重点标注/局部放大，以及跨数据重跑的**视图无损重放（`view replay`）**。 |
| `skills/gloss-svg-refine/scripts/verify_svg_fidelity.py` | `packages/engine/src/gloss_tools/fidelity_gate.py` | [模块 02](modules/02-semantic-view-engine.md) | 从硬编码规则升级为读取 `scene.role_contracts`（`locked`/`editable`/`gated`）与面板**仿射变换不变性数学检验**（容差 `< 10^-3 pt`），签发可独立复核的 `receipt.json`。 |
| `skills/gloss/scripts/focus_bridge.py` | `packages/engine/src/gloss_tools/focus.py` & `project_graph.py` | [模块 03](modules/03-cognition-and-graph.md) | 升级为双向外部寻址探针 `FocusProbe`（支持矢量图元、热图聚类分支与十万点光栅层空间拾取，直出组内偏离、协变量共变与漏画同伴），并新增 `.gloss-project.json` 跨图共享实体网络与图表演化谱系。 |
| `skills/gloss/scripts/workspace_state.py` | `packages/engine/src/gloss_tools/workspace.py` & `reverify.py` | [模块 03](modules/03-cognition-and-graph.md) | 升级为严守四层认识论卫生的 `.gloss.work/` 管理器：强制外部证据携带来源 URI 与图元/实体锚点，强制候选假说绑定回炉硬数据核查结果（`supports` / `refutes` / `unmeasured`，完整保留阴性排除分支）。 |
| *(全新构建)* | `packages/mcp/` | [模块 04](modules/04-agent-interfaces.md) | 封装 9 个高层语义门控 MCP 工具（内置 `retry_guidance` 自动收敛协议）及 `ui://gloss/canvas` 交互式 MCP App 挂载接口。 |
| `skills/gloss*/SKILL.md`（原 4 个脚本型 Skill） | `packages/skills/{gloss,gloss-investigate,gloss-view-design,gloss-audit-report}/SKILL.md` | [模块 04](modules/04-agent-interfaces.md) | 重组为面向“三轨智能分流、四步语义锚点跨源破案、语义级一核多态出版排版、投稿排雷与活报告编织”的高层科学工作流协议。 |
| *(全新构建)* | `packages/canvas/` | [模块 05](modules/05-canvas-and-living-unit.md) | 构建零后端纯静态**探索汇流 + 人机共创受约束直接拖拽排版**双模画布，以及自包含 `<fig>.gloss.html` **活研究单元**导出器。 |
| `skills/tests/test_workflows.py` | `packages/engine/tests/` + `showcase/` + `evals/` | [模块 06](modules/06-showcase-and-evals.md) | 扩充跨引擎（`ggplot2`、`patchwork`、`ComplexHeatmap`、`base`、`grid`）端到端回归测试，并沉淀双旗舰标杆案例与公开对照评测套件。 |

---

## 2. 无缝切换三步执行纪律

1. **Step 1 — 独立建制与能力升维**：在 `gloss-tools` 内按上述六大模块完成全新架构实现与单测覆盖，期间不破坏上游 `gloss` R 仓库任何既有文件与测试状态。
2. **Step 2 — 真实夹具交叉验收**：调用本地 `gloss >= 0.2.0` 生成覆盖五大 R 绘图体系及超密光栅图层的 Schema `v1.2` 标准夹具，验证审计、视图编译/重放、跨图探针与保真门控 100% 通过。
3. **Step 3 — 上游 R 内核纯净收敛**：将上游 `gloss` 仓库内的旧版 `skills/` 脚本归档移除，替换为指向 `gloss-tools` 的轻量互链说明，确保上游 `gloss` 永远保持极窄、极硬、零多余依赖的 CRAN 编译器内核形态。
