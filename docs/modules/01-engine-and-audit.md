# 模块 01：核心运行时、协议加载与可信度审计护栏规范

- **所属代码包**：`packages/engine`（核心子模块：`bundle.py`、`inspect.py`、`audit.py`、`perceptual_gate.py`、`lineage.py`）
- **关联资产**：`<fig>.gloss/`（只读输入）、`.gloss-project.json`（谱系输入）

---

## 1. 模块定位：不是“终点安检手续”，而是全系统的“可信度地基”

在 `gloss-tools` 的新架构中，可信度审计不再被窄化为产品的唯一叙事，而是下沉为支撑**开放世界认知探索**与**智能呈现渲染**的底层刚性基石：

1. **保障“硬事实锚点”本身绝对诚实**：在 Agent 把实验记录和外部文献挂靠到某张图之前，必须先确认该 `.gloss/` Gloss 对象未被篡改，且清楚知道有多少样本在成图前被过滤、多少点因缺失值或坐标轴裁剪未出现在画面上；
2. **用渐进感知保护上下文窗口**：科学图表常包含数万个散点或上千行热图矩阵，运行时必须先向 Agent 和前端提供 `< 4 KB` 的高信息密度结构化全貌，按需精确定位局部数据，杜绝向上下文倾倒数兆字节的原始 SVG/CSV；
3. **高声失败（Fail Loudly）阻断静默失真**：把“退出码为 0 的静默丢行”、统计口径混淆（SD vs SE vs 95% CI）与跨版本隐蔽删点转化为结构化门控信号（`PASS` / `WARN` / `FAIL`）。

---

## 2. 开放 `.gloss/` Gloss 对象加载器（Bundle Loader）

### 2.1 输入形态与零侵入只读契约
加载器统一抽象 `GlossBundle` 只读视图，透明支持三种物理存储形态，且在任何情况下**绝不向 `.gloss/` 内部写入、修改或创建临时文件**：
- **标准目录形态**：`<name>.gloss/`
- **打包归档形态**：`<name>.gloss.zip` 或 `<name>.gloss.tar.gz`（内存流式索引读取，免落地解压）
- **自包含离线交互图内嵌载荷**：从导出的 `.gloss.html` 文件中提取内嵌的只读 Gloss 对象快照

### 2.2 标准资产结构映射（Schema `1.2.0` / `1.3.0`）

物理目录严格对齐上游 `gloss` 编译器输出的开放包布局：

| Gloss 对象内相对路径 | 必需性 | 核心承载内容 |
| :--- | :---: | :--- |
| `manifest.json` | 必需 | 包版本（`package_version`）、协议版本（`schema_version`）、捕获唯一 ID（`capture_id`）、父Gloss 对象指针（`parent_capture_id`）及全包文件字节数与 SHA-256 清单 |
| `asset-map.json` | 必需 | 页面几何、场景摘要与角色契约（`scene.role_contracts`、`scene.layout_tracks`、`scene.label_links`、`scene.rasters_meta`）、引擎中间表示（`ir.panels`、`ir.layers` 含 `semantic_key`/`row_accounting`、`ir.scales` 含 `scale_id`/`semantic_key`、`ir.guides`、`ir.orders`、`ir.trees`、`ir.data_funnel`）、跨图实体声明（`entities`）及结构血缘（`lineage`） |
| `omitted.json` | 必需 | 当部分表、列、行、多页图或源文件按选择规则省略落盘时，中性记录被省略项、原始规模与原因 |
| `assets/original.svg` | 必需 | 图形设备一次执行直接输出的原始未改动矢量字节流（不可变对照底片） |
| `assets/preview.png` | 可选/默认含 | 由冻结显示列表零重跑渲染出的像素对齐概览 PNG |
| `scene/scene.svg` | 必需 | 与 `original.svg` 几何严格对齐的工作矢量图，注入稳定叶子 `<g id="L..." data-gloss-leaf="L...">` 及原语级 `data-gloss-el="E..."` 寻址属性 |
| `scene/leaves.json` | 必需 | 叶子分组 grob 路径、槽位、`z_index`、裁剪框 `clip_bbox_pt`、所属 `subplot` 及周边依附关系 `attached_to` |
| `scene/texts.json` | 必需 | 轻量文本索引，含合并后的逻辑文本块 `text_block_id`、`block_text`、基线锚点 `anchor_pt`、实测字宽 `measured_width_pt` 与数据标签目标锚点 `target_anchor_pt` |
| `scene/elements.json` | 可选/默认含 | 图元级包围盒、样式属性、语义令牌（`color_token`/`fill_token`）、复合部件角色（`part_role`）及行列数据绑定（`built_row_id` / `built_col_id` / `group_id`） |
| `scene/rasters/*.png` | 按需 | 超密非文本图层（如 `>= dense` 散点）的透明背景 PNG 光栅切片，配 `scene.rasters_meta` 支持包外重绘换色 |
| `tables/schema.json` | 必需（有表时） | 各表列类型、`entity_role`、`stat_role`、因子水平顺序与时区精确定义 |
| `tables/groups_*.json` | 按需 | 统计聚合图层或 `N:1` 图层的 `_group_key -> raw _row_id` 反向映射索引 |
| `tables/*.csv`（或 `.parquet`） | 必需（有表时） | 含显式 1-based `_row_id` 的输入表（`raw*` / `anno_*`）与引擎计算后落图表（`built_layer*`） |
| `sources/` | 必需 | 快照代码（`sources/code/*`）、方法文档（`sources/docs/*`）及运行时会话与 Git 元数据（`sources/session.json`） |

### 2.3 渐进式全局感知（`inspect_bundle`）

作为所有 Agent 工作流与前端加载的第一步入口，`inspect_bundle` 在毫秒级时间内提炼紧凑摘要：
- **基础身份與谱系**：`capture_id`、`schema_version`、源引擎（如 `ggplot2` / `patchwork` / `ComplexHeatmap`）、是否有上游 `parent_capture_id`；
- **面板与坐标系拓扑**：每个面板（Panel）的标题、X/Y 映射变量、比例尺类型（线性 / `log10` / 翻转 / 离散排序）与定义域范围；
- **图层与统计口径清单**：每层几何类型、样本总行数 vs 实际落图数、统计变换函数及精确参数（例如 `stat_summary: mean_sdl(mult=1)` 或 `geom_smooth: method=loess, level=0.95`）；
- **视觉语义字典**：所有 `scale_id` 对应的离散分组色值映射、形状映射或连续渐变范围；
- **实体寻址能力**：该图暴露了哪些跨图可连接实体角色（如 `patient_id`、`gene_symbol`、`batch_id`）；
- **编辑契约与即时体检灯**：摘要列出可安全调整的维度，并置顶高亮任何非零丢行或省略预警。

---

## 3. 四重确定性可信度审计管线（Audit Pipeline）

```mermaid
flowchart LR
  Input["<fig>.gloss/ +\n可选图注/正文声明 +\n可选父Gloss 对象"] --> G1["Gate A: 密码学完整性\nSHA-256 & Schema 校验"]
  G1 --> G2["Gate B: 全链路样本漏斗\ndata_funnel + row_accounting + omitted"]
  G2 --> G3["Gate C: 定量声明对账\nn值 · 均值/中位数 · 误差口径 · 显著性"]
  G3 --> G4["Gate D: 演化谱系核查\nparent_capture_id 删点与阈值漂移"]
  G4 --> Out["结构化 GateReport\nPASS | WARN | FAIL + 修复指引"]
```

### 3.1 Gate A — 密码学完整性与协议合规核验
- 逐一计算包内所有文件的 SHA-256 并与 `manifest.json` 比对；任何字节篡改、文件缺失或未登记混入文件直接判定 `FAIL`（错误码 `ERR_MANIFEST_TAMPERED`）。
- 校验 `schema_version` 兼容性（要求主版本为 `1`，次版本 `>= 2`；遇到旧版 `1.0/1.1` 包时明确降级提示哪些语义场景字段缺失，绝不静默假装支持）。

### 3.2 Gate B — 全链路样本损耗与静默丢行审计
把科研图表中最隐蔽的“样本蒸发”拆解为三段透明对账单：
1. **入图前筛选漏斗（`ir.data_funnel`）**：还原数据进入绘图函数前经历的子集过滤步骤（如 `filter(qc_pass == TRUE, age >= 18)`），报告初始样本数 `n_raw` → 入图输入数 `n_input` 及每步剔除数量；
2. **图内静默丢弃（`ir.layers[].row_accounting`）**：精确区分并列出：
   - 因缺失值被静默剔除的行（`dropped_na_rows` 及其对应实体 ID）；
   - 因设置 `xlim` / `ylim`（如 `scale_y_continuous(limits = ...)` 而非 `coord_cartesian`）导致**越界硬裁剪并改变统计量**的样本（`dropped_oob_rows`，高危等级 `WARN` 或在对账冲突时升为 `FAIL`）；
   - 超密点位触发局部光栅化压平状态（`rasterized: true`），提示下游使用空间坐标索引而非 SVG 单节点遍历；
3. **打包省略披露（`omitted.json`）**：若存在未随包内联的超宽原始列，明确告知调用方不可基于缺失列做“未观测”之外的武断推论。

### 3.3 Gate C — 结构化定量声明与图注对账（Claim Reconciliation）
接收来自论文图注草稿、汇报讲稿或 Agent 总结的结构化声明数组 `claims[]`（或辅助解析定量断言），逐条与Gloss 对象账本对撞，输出严格的四态判定：

| 判定状态 | 触发条件 | 门控影响与返回信息 |
| :--- | :--- | :--- |
| **`VERIFIED`** | 声明的样本量、中心趋势指标、离散度/置信区间口径、比较方向及数值均在舍入容差内完全吻合 | `PASS`，附精确账本字段路径与原始双精度真值 |
| **`ROUNDING_DRIFT`** | 口径正确，但文本书写数值存在轻微四舍五入偏差（如真值 `0.046` 写为 `0.04`） | `WARN`，给出精确数值与建议标准写法 |
| **`MISMATCH`** | 样本量不符（如宣称 `n=100` 实绘 `n=95`）、统计口径张冠李戴（代码算 SE 图注写 SD）、方向相反或数值显著错误 | **`FAIL`**，高亮冲突双方、被静默丢弃的 5 个样本 ID 及修正文本建议 |
| **`UNVERIFIABLE_FROM_BUNDLE`** | 声明涉及Gloss 对象未记录的外部检验或未随包打包的外部协变量 | `WARN`，明确标记需外部脚本或上游证据补充，严禁模型冒充“已核实” |

### 3.4 Gate D — Gloss 对象演化谱系审计（Lineage Diff）
当Gloss 对象携带 `parent_capture_id`（或在项目索引中存在前序版本）时，`diff_lineage` 自动比对两代Gloss 对象：
- 样本实体集合的增删差集（识别是否存在未说明原因剔除离群点的“挑结果”行为）；
- 过滤条件、坐标变换函数与统计模型参数的变更摘要；
- 为正当的“假说驱动分层重算”（如从全队列图派生耐药亚群验证图）生成可追溯的演化凭证。

### 3.5 Gate E（可选）— *Points of View* 感知与视觉诚实度体检（`perceptual_gate.py`）
通过 `glt audit <fig>.gloss --perceptual`（或 `gloss_audit(..., include_perceptual=True)`）按需开启，仅输出 `WARN` / `ADVISORY` 级视觉诊断与可执行 `recommended_view_ops[]`（严守分级纪律，绝不触发硬篡改 `FAIL`）：
- **色觉与色标数学审计**：基于 Machado (2009) 线性 RGB 投影矩阵与 CIEDE2000 检出红绿色盲分组坍缩（`PERCEPTUAL_CVD_COLLISION`）、灰阶明度坍缩、分类色数过载（`>7`）、连续彩虹非单调亮度及正负有符号数据的发散色标偏心（`PERCEPTUAL_DIVERGING_ASYMMETRY`）；
- **语法 × 原始数据视觉诚实度**：检出柱状图非零截断基线（`PERCEPTUAL_TRUNCATED_BAR_BASELINE`）、柱+误差棒掩盖双峰/偏态/小样本原始分布（`PERCEPTUAL_DYNAMITE_DISTRIBUTION_LOSS`）、`n < 5` 退化箱线图、实心散点重度遮挡（扫描线重叠率）及热图离群值压缩 动态范围（`PERCEPTUAL_HEATMAP_RANGE_CRUSH`）；
- **改前/改后对比评估**：支持 `--derived-svg <derived.svg>` 直接对照派生视图验证色盲色差提升、空心降噪与直接标注生效。

---

## 4. 标准返回结构与 CLI 契约

### 4.1 统一门控诊断结构（`GateReport`）
```json
{
  "bundle_id": "fig2_drug_response_20261127",
  "schema_version": "1.2.0",
  "gate_status": "FAIL",
  "summary": "Manifest intact, but 3 OOB rows silently dropped in layer 1 conflict with caption claim n=60.",
  "funnel_accounting": {
    "n_upstream": 64,
    "n_plot_input": 60,
    "n_rendered": 57,
    "dropped_na_entities": ["P012"],
    "dropped_oob_entities": ["P047", "P051"]
  },
  "findings": [
    {
      "code": "CLAIM_SAMPLE_SIZE_MISMATCH",
      "severity": "FAIL",
      "target": "claim[0]",
      "expected_by_claim": 60,
      "actual_in_bundle": 57,
      "evidence_ref": "asset-map.json#/ir/layers/0/row_accounting",
      "remediation": "Update caption to report n=57 rendered (1 NA, 2 out-of-bounds excluded) or switch scale limits to coord_cartesian in upstream script."
    }
  ]
}
```

### 4.2 CLI 子命令接口（`glt`）
```bash
# 毫秒级渐进感知摘要（支持 JSON 或终端可读卡片）
glt inspect <fig>.gloss [--format json|pretty]

# 执行完整性、静默丢行漏斗、图注声明与可选 Gate E 感知诚实度全量门控审计（FAIL 时返回非零退出码）
glt audit <fig>.gloss [--claims claims.json] [--perceptual] [--derived-svg derived.svg] [--strict] [--out report.json]

# 对比前后两代Gloss 对象的样本、过滤规则与统计参数演化差异
glt diff-lineage <parent>.gloss <child>.gloss [--format json|pretty]
```
