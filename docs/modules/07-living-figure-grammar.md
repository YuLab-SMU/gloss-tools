# 模块 07：活图布局、生成与交互语法（`gloss-living/v1`）与微内核插件规范

- **所属代码包**：`packages/engine`（`living_grammar.py` 编译门控与冷启动自动编排） + `packages/canvas`（`ui-kit.js`、`plugin-host.js`、`capability-packs.js`、`surfaces.js`）
- **关联资产**：只读消费 `<fig>.gloss/`、`<fig>.gloss.view/`、`<fig>.gloss.work/` 与 `.gloss-project.json`；语法规范持久化为 `artifacts/` 下 `kind="living_spec"`（`mime_type="application/vnd.gloss.living+json"`）

---

## 1. 设计总纲：为什么需要“编译后活图语法”？

上游 R `gloss` 捕获的是**编译期静态图形语法**（Data → Stat → Scale → Geom → Coord → Panel → Role Contract）。如果下游画布仅开放无约束的自由组件或裸 HTML `<iframe>` 插槽，极易陷入两种极端：
- **冷启动单薄**：没有 Agent 预先手写 HTML 微件时，`.gloss/` 内部丰富的 `ir.trees`、热图双轴 `built_col_id`、`ir.data_funnel`、四层认识论账本与跨图语义网处于隐身状态；
- **组件滥用与仪表盘噪声**：Agent 或插件无节制堆砌滑块、火花线、伪显著性对比条，甚至在交互中隐去离群点或隐藏已被证伪的假说分支。

因此，本模块确立**三位一体活图语法（Gloss Living Figure Grammar, `gloss-living/v1`）**：
1. **生成语法（Generation Grammar）**：用数据类型、坐标尺度、样本量与认识论门控决定“什么原语允许实例化、什么情况强制降级或拒载”；
2. **布局语法（Layout Grammar）**：确立主图空间主权、四级坐标耦合挂载域、固定科学心智序与硬性认知预算，杜绝同屏堆砌；
3. **交互语法（Interaction Grammar）**：规范 `Trigger → Operator → Projection → Commit` 四元管道与 `L0 → L3` 渐进节律，严格守住**“只退暗、不删点（Context-Preserving Dimming）”**的统计保真底线。

---

## 2. 生成语法：标准科学原语与六重编译门控

### 2.1 标准受控原语注册表（12 类标准原语 + 1 个受限沙箱逃生舱）

| 原语 (`mark`) | 准入挂载域 (`zone`) | 必填绑定与协议前置条件 | 反滥用降级/拦截规则 |
| :--- | :--- | :--- | :--- |
| `ThresholdRule` | `in_coord` + `context_rail` | 绑定业务表 `continuous` 连续列（`from` 指向 `cutoff_gate` 选区） | 绑分类列或内部几何列直接 `FAIL`；强制标注 `仅高亮入图子集（未重跑上游统计）` |
| `CladeHotspots` | `in_coord` + `context_rail` | 目标图 `capabilities.has_trees == true`（含 `ir.trees` 节点与 `merge_pt`） | 无树拓扑调用直接 `FAIL: ERR_GRAMMAR_CAPABILITY_MISSING` |
| `MatrixCrosshair` | `in_coord` + `axis_marginal` | 目标图 `capabilities.has_matrix_2d == true`（含 `built_col_id`） | 非双轴矩阵调用直接 `FAIL: ERR_GRAMMAR_CAPABILITY_MISSING` |
| `ParallelProfileCard` | `context_rail` / `drawer` | 目标图 `capabilities.has_matrix_2d == true` + `when: "has_selection"` | 以二维位置编码折线叠加选中热图条目 vs 全队列中位/IQR 灰带，弥补色块难以精确比值的短板 |
| `UnentangleGrid` | `drawer` / `context_rail` | 目标图 `capabilities.has_discrete_groups == true`（2–8 离散色标分组） | 按需展开同轴锁定小多图，单组彩色高亮 + 其余组留灰影分母，零删点解开重叠纠缠 |
| `MarginalSpark` | `axis_marginal` | 绑定目标图 `axis ∈ {"x", "y"}` 与有效数值/汇总字段 | 边缘轨厚度锁死 $\le 15\%$ 主图面板尺寸，自动对齐 `clip_bbox_pt` |
| `OmittedGhosts` | `in_coord` | 存在 `drop_xray` 越界裁剪行 | 仅绘制空心边界幽灵标记，不污染源数据实心图元层 |
| `QuantileDistBar` | `hud` / `context_rail` | 绑定业务定量列（有效行数 $N \ge 5$） | 自动标注全队列分位位置与中位参考线 |
| `GroupContrastCard` | `context_rail` | `when: "has_selection"` + 业务表定量/分类列 | **样本量门控**：选中样本数 $n < 3$ 时自动退化为个体分位卡，严禁伪组间均值条 |
| `FunnelStepBar` | `context_rail` | `capabilities.has_data_funnel` 或 `capabilities.has_omitted` | 只读消费编译器真值漏斗，严禁自由填写硬编码数字 |
| `EpistemicBalanceTree` | `context_rail` | 工作区存在 `hypotheses` 或 `evidence` | **反挑樱桃门控**：强制并列展示 `supports`、`refutes`（已排除）、`unmeasured`，尝试隐藏负结果直接 `FAIL` |
| `EntityMetroStrip` | `context_rail` / `macro_surface` | 多图空间（`n_figures >= 2`） | 交互式展示焦点实体跨图轨迹并支持一键并排钉选 |
| `CustomSandbox` | `context_rail` / `drawer` | 显式声明 `escape_hatch: true` 且绑定 `artifact_id` | 走 `sandbox="allow-scripts"` 隔离，同样计入全局布局预算 |

### 2.2 六重编译期门控错误码（`validate_living_spec`）

| 错误码 | 级别 | 触发条件 | 恢复指引 (`retry_guidance`) |
| :--- | :---: | :--- | :--- |
| `ERR_GRAMMAR_SCHEMA_INVALID` | `FAIL` | 非 `gloss-living/v1`、未知 `zone`、`mark`、`surface.type` 或语法格式错误 | 对照合法枚举修正 AST 字段 |
| `ERR_GRAMMAR_BINDING_NOT_FOUND` | `FAIL` | 引用的 `figure`、`table` 或 `field` 在真实 `.gloss` 表中不存在 | 先调用 `glt grammar inspect` / `gloss_query` 获取真实表列名 |
| `ERR_GRAMMAR_SCALE_MISMATCH` | `FAIL` | 在分类列、文本列或 `built_layer*` 内部几何列上挂载连续阈值滑块/参考线 | 改绑主业务表中的连续数值列 |
| `ERR_GRAMMAR_CAPABILITY_MISSING` | `FAIL` | 无 `ir.trees` 却挂载 `CladeHotspots`，或无 `built_col_id` 却挂载 `MatrixCrosshair` | 仅挂载 `detect_capabilities()` 返回为 `true` 的对应原语 |
| `ERR_GRAMMAR_PROJECTION_FORBIDDEN` | `FAIL` | `projection` 试图执行删点/隐藏/移位（仅允许 `highlight` / `dim_unmatched` / `annotate`） | 将 `projection` 改为 `dim_unmatched` 保留总体背景分母 |
| `ERR_GRAMMAR_EPISTEMIC_IMBALANCE` | `FAIL` | 试图隐藏已证伪 `refutes` 分支，或活体图注中 `@entity(...)` / `@evidence(...)` / `@hypothesis(...)` 悬空不存在 | 设置 `include_refuted: true` 并核对真实实体与证据 ID |
| `ERR_GRAMMAR_BUDGET_EXCEEDED` | `FAIL` / `WARN` | 超过布局配额（常驻 `context_rail` 卡片 $>3$、常驻控制器 $>2$、`in_coord` 叠加层 $>2$） | 合并冗余卡片或将次级卡片改为 `when: "has_selection"` 按需展开 |

---

## 3. 布局语法：四级挂载域、心智序与硬性认知预算

1. **主图主权铁律**：工作台态主舞台有效面积 $\ge 65\%$；期刊组图态与审阅态 $\ge 78\%$。
2. **四级空间挂载域**：
   - `in_coord`：与数据坐标系 `(x, y)` 1:1 绑定的独立 SVG 叠加层 `<g id="gloss-grammar-overlay">`，默认激活上限 **$\le 2$ 层**；
   - `axis_marginal`：与主面板 X/Y 轴对齐的紧凑边缘微图轨（厚度 $\le 15\%$），每轴上限 **1 轨**；
   - `context_rail`：右侧上下文渐进检视轨，按固定科学阅读序排序：**`truth`（硬数据真值）→ `contrast`（分布与对比）→ `epistemic`（证据与证伪）→ `discourse`（审阅批注）**；首屏默认展开卡片 **$\le 3$ 张**；
   - `macro_surface`：顶层壳层与多图拼版代数。
3. **多图拼版代数（`surface.layout`）**：
   - 使用 `|` 表示同行水平并排，`/` 表示换行垂直堆叠，支持括号分组，例如 `(fig1 | fig2) / fig3`；
   - 期刊组图壳层（`manuscript-plate`）自动为每个面板渲染 `A, B, C...` 出版编号并保持原始宽高比无损适配。

---

## 4. 交互语法：渐进四阶节律与保分母投影

| 阶梯 | 触发条件 (`Trigger`) | 允许算子 (`Operator`) | 投影边界 (`Projection`) | 禁止越界红线 |
| :--- | :--- | :--- | :--- | :--- |
| **L0 · 静观** | 载入图表 / 切换壳层 | 校验指纹、漏斗摘要、版本胶囊 | 主图保持 100% 纯净无遮挡 | 禁止首屏弹窗或自动铺满浮层 |
| **L1 · 掠过** | 悬停图元、树枝、图注胶囊 (`<16ms`) | `LookupRow` + `QuantileRank` + `CrossFigureEcho` | 轻量悬浮 HUD（含分位火花线）与跨图微光共振 | 禁止触发任何侧栏重排或高度跳动 |
| **L2 · 求证** | 点选、框选、点击树枝、拨动阈值线 | `SubsetContrast`、`CladeAggregate`、`DimUnmatched` | 按序展开 `contrast` / `epistemic` 卡片，图面执行 `dim_unmatched` | 严禁删点或挪动 `locked` 数据坐标 |
| **L3 · 沉淀** | 写批注、改 `editable` 文字、导出回执 | `GuardEdit`、`CreateComment`、`SaveSpec` | 写入 `.gloss.view` / `.gloss.work` 或下载 `~2 KB` 批注回执 | 严禁触碰只读 `.gloss/` 目录 |

---

## 5. `gloss-living/v1` AST 示例与多态交付壳层

```json
{
  "grammar": "gloss-living/v1",
  "title": "肝癌抗 PD-1 耐药跨组学组图",
  "surface": {
    "type": "manuscript-plate",
    "layout": "(fig1_oncoprint | fig2_expr_heatmap) / fig3_km_survival",
    "legend": "患者 @entity(HCC_P19) 表现为高 TMB 但对免疫治疗无响应，跨组学热图揭示 @entity(SPP1) 巨噬细胞轴显著上调，并已回炉排除批次假说 @hypothesis(H_batch)。",
    "steps": [
      {
        "step_id": "step1",
        "title": "异常耐药病例定位",
        "summary": "在临床队列与热图中同步锁定 HCC_P19。",
        "figures": ["fig1_oncoprint", "fig2_expr_heatmap"],
        "highlight_entities": ["HCC_P19"]
      }
    ]
  },
  "selections": {
    "tmb_gate": {
      "trigger": "cutoff_gate",
      "bind": { "figure": "fig1_oncoprint", "table": "raw", "field": "tmb", "op": "gte" },
      "init": 10.0,
      "scope": "display_subset"
    }
  },
  "views": [
    { "zone": "in_coord", "figure": "fig1_oncoprint", "mark": "ThresholdRule", "from": "tmb_gate", "projection": "dim_unmatched" },
    { "zone": "context_rail", "slot_order": "contrast", "when": "has_selection", "mark": "GroupContrastCard", "figure": "fig1_oncoprint", "table": "raw", "fields": ["tmb"] },
    { "zone": "context_rail", "slot_order": "epistemic", "mark": "EpistemicBalanceTree", "include_refuted": true }
  ]
}
```

### 四种可热切换交付壳层（`Surface Plugins`）
1. **`workbench`（审阅与排版工作台）**：默认单图工作台，完整支持审阅/编辑双态、卷帘对比、矢量微调与离线批注回执；
2. **`manuscript-plate`（期刊交互组图版）**：面向论文附件与导师审阅，采用白底出版级 `A / B / C` 多面板网格 + 活体联动图注；
3. **`scrolly-story`（叙事步进 / 组会汇报版）**：顶部提供 Step 0 **研究逻辑总览流（`surface.overview_flow`）**快速建立全课题心智地图，左侧结构化科学追问步进卡，右侧实时联动切换子图组合、衍生视图与聚光高亮；
4. **`figure-graph`（跨图语义关系图）**：直接可视化 `semantic_graph` 的跨图拓扑（`derived_from` 版本演化、`expands_to` 宏微展开、`shares_domain` 实体共享、`variable_bridges` 相关性与 `sign_flip_alerts` 符号反转警报、以及 `claim_ledger` 双哈希假说过时预警），支持输入实体追踪跨图轨迹及点击任意边/告警一键进入双图并排核验。
