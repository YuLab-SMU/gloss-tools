# 模块 02：语义场景图与约束式智能呈现引擎规范（`.gloss.view`）

- **所属代码包**：`packages/engine`（核心子模块：`scene_graph.py`、`view_compiler.py`、`layout_solver.py`、`fidelity_gate.py`）与 `packages/canvas`（交互排版视图）
- **关联资产**：`<fig>.gloss/`（只读输入） → `<fig>.gloss.view/`（声明式规范、渲染产物与保真回执）

---

## 1. 模块定位：把硬事实锚点变成可智能操控的语义图形对象

传统科研绘图中，“代码生成”与“出版美化”之间隔着一道深渊：改 R 代码难以精细处理文字碰撞、多面板疏密和局部视觉强调；导出普通 SVG 用矢量软件手改或让大模型硬改 XML 字符串，又极易拖偏数据坐标、漏改图例色块或破坏坐标刻度。

本模块的核心使命是落地**“硬事实保持稳定，视觉表达自由灵动”**的三层图形架构：
1. **理解图的语义结构**：不把图形当作无意义的 `<path>` 和 `<text>` 集合，而是解析为带身份、带拓扑关系、带编辑契约的**语义场景图（Semantic Scene Graph）**；
2. **自动化与人机共创双轮驱动**：既支持通过声明式主题和 Agent 语义指令一键完成期刊换装、避让排版与重点标注，也支持人类在画布上**受约束直接拖拽（Constrained Direct Manipulation）**；
3. **一次美化，跨版本无损重放（View Replay）**：将所有排版与美化保存为面向语义选择器的声明式规则（`.gloss.view/specs/*.json`）。当上游补充样本或修正上游处理重跑出新版 `.gloss/` 时，无需重进 Illustrator 手修，一键即可将全套出版级排版重放到新Gloss 对象上；
4. **数学级防走样守恒验证**：每次输出前强制运行独立保真门控（Fidelity Gate），签发可复核的 `receipt.json`。

---

## 2. 语义场景图（Semantic Scene Graph）模型

引擎加载 `.gloss/scene/scene.svg`（含叶子级 `data-gloss-leaf="L..."` 与原语级 `data-gloss-el="E..."`）、`scene/{leaves,texts,elements}.json` 与 `asset-map.json` 后，在内存中构建有向多关系场景图 $G = (V, E, C)$：

### 2.1 核心场景节点类型（$V$）

| 节点角色（`role`） | 关键属性与几何锚点 | 绑定的底层事实 |
| :--- | :--- | :--- |
| **`panel`** | 面板视口边界（`bbox_pt`）、内边距、背景与网格线组、纵横比锁（`aspect_lock`） | X/Y 比例尺定义、坐标变换（线性/`log10`/极坐标等）、裁剪策略 |
| **`data_mark` / `data_group`** | 稳定图元 ID、几何原语（散点、箱体五数结构、误差棒上下端、拟合曲线路径、热图瓦片、聚类树枝） | 精确落图数据行、实体键（`entity_id`）、语义视觉令牌（`color_token`、`fill_token`、`shape_token`） |
| **`axis` / `tick` / `tick_label`** | 轴线几何、刻度线锚点、刻度文本值及字号度量 | 比例尺刻度真值数组（`breaks` & `labels`），依附面板边（`attached_to`） |
| **`text_block`** | 逻辑文本块 ID（`text_block_id`）、原始多行文本、实测宽高（`measured_width_pt` / `height_pt`）、旋转角 | 角色子类型（主标题、副标题、轴标题、分面条标签、数据点标注、统计 p 值注释） |
| **`leader_line`** | 起点（连接 `text_block` 边缘）与终点锚点（`target_anchor_pt`：精确锁定目标数据点或空间特征） | 标注与被标注图元/实体的显式归属关系 |
| **`guide_legend` / `colorbar`** | 图例容器位置、排列方向（横向/纵向/多列）、图例项符号与标签对 | 绑定的 `scale_id` 及分组语义字典 |
| **`semantic_overlay`** | 派生层新增的非破坏性视觉标注（高亮圈选框、离群点标签、趋势交叉线、局部放大视窗 `inset_zoom`） | 引用的目标 `entity_id[]`、数据区间或统计阈值 |

### 2.2 关键拓扑关系边（$E$）
- **`bound_to_scale(node, scale_id, level)`**：将主图数据点、拟合线、分面背景与图例色块绑定到同一语义令牌；修改令牌色值时全图原子级同步；
- **`anchored_to(label_or_line, target_mark_or_coord)`**：当标签为避让碰撞而平移时，引线终点死锁在目标图元的真实中心不变，起点自动吸附至新文本框边缘；
- **`attached_to(peripheral_node, panel_id, side)`**：当面板尺寸或间距重排时，坐标轴、刻度、分面标题与侧边注释热图（如 `ComplexHeatmap` 行列注释条）严格保持对齐跟随。

---

## 3. 安全编辑契约（Safe Edit Contract）全矩阵

依据 `asset-map.json -> scene.role_contracts`，所有呈现操作严格受三类权限约束：

| 契约等级 | 覆盖的图形属性与结构 | 编译器与画布行为 |
| :--- | :--- | :--- |
| **`locked`<br/>（默认绝对锁死）** | • 数据标记在面板数据坐标系下的相对几何位置（含散点、箱线图分位数线、误差棒端点、曲线轨迹、热图矩阵格位）<br/>• 坐标轴刻度数值文本与刻度线相对比例间距<br/>• 聚类树拓扑结构与叶节点排列顺序<br/>• 图元 ID 与底层样本/实体 ID 的映射关系 | **硬性不变量**。画布上禁止自由拖偏数据点；任何试图篡改此类属性的补丁或外部 SVG 均被 `fidelity_gate` 100% 拦截并返回 `FAIL`。 |
| **`editable`<br/>（默认安全开放）** | • 全局或分角色字体族、字号层级、字重、斜体（如基因名自动斜体）<br/>• 基于 `scale_id` / `color_token` 的调色板与线型/透明度映射<br/>• 数据点视觉半径、描边线宽、网格线显隐与淡化<br/>• 逻辑文本块自动折行、旋转、防遮挡平移及引线自动生成/重连<br/>• 图例位置（顶/底/右/内嵌空白区）、多列重排与间距<br/>• 面板间距、画布总尺寸（在满足 `aspect_lock` 前提下线性缩放面板视口）<br/>• 新增非遮蔽性的 `semantic_overlay`（高亮圈、样本标签、显著性标记、局部放大附图） | **智能求解与自由交互区**。Agent 和用户可自由组合调整，编译器自动处理级联同步与碰撞约束。 |
| **`gated`<br/>（需显式授权与披露）** | • 收缩坐标轴可视域从而隐藏部分极端离群点<br/>• 显式折叠/隐藏某个实验对照组或次要图层<br/>• 切换语义分组的颜色合并映射（如将三个亚型合并为同一灰色背景组） | **受控门禁**。普通美化模式下直接拒绝；仅当调用方显式传入 `authorize_gates: [...]` 及书面科学理由时放行，且强制在输出图角标/图注建议及 `receipt.json` 中写入高亮披露记录。 |

---

## 4. 五大智能呈现与自动化能力

### 4.1 自动文字排版与几何碰撞求解器（Text & Collision Solver）
- **精确字体度量**：切换字体或字号后，重新计算所有 `text_block` 的真实包围盒，自动处理超长轴标题、分面标签与通路名称的自然语义折行；
- **多障碍碰撞避让**：将所有 `data_mark` 密集簇、坐标轴线、图例框视为高权重障碍场，采用确定性候选位评分与排斥松弛算法摆布数据标签，彻底消除文字互叠、文字压点与文字出界；
- **智能引线补全**：当数据标签距其锚点 `target_anchor_pt` 超过阈值距离时，自动补画清晰、不穿过其他文字框的引线。

### 4.2 语义色板、去噪墨水层级与无障碍双编码同步器（Semantic Token & Hierarchy Remapper）
- 支持按语义令牌一键替换全图配色，确保**主图、多面板同组对象、误差带、标注文字与图例色块**零遗漏同步；
- 内置经过 WCAG 对比度与色觉缺陷模拟验证的科学色板库（`okabe-ito`、`nature-npg`、`science-aaas`、`lancet`、`viridis`、`cividis`、`magma`、`puor-safe`），并支持 **`encode_dual_channel`**（线型 `dasharray` + 密集散点空心圆环 `hollow_marks` 与图例原子同步）；
- 强化 **`style_chrome`**（清除灰底 `#FFFFFF`、`frame_mode: "l_axes"` L 型坐标轴、隐藏次级网格、柔化轴色 `#334155`）与 **`spotlight_entities` / `spotlight_groups`**（通过 `<defs><filter id="gloss-pov-desat">` 对非焦点图元去饱和而不污染色标令牌，配合 z-order 提权实现 *Salience to relevance*）；
- 新增 **`direct_label_groups`**（将色标同步的分组标签直接沿面板边轨排布并自动避让连线，消除图面与图例间来回扫视）及 **`set_typography`** 的 `tabular_nums` 等宽数字、生物实体自动斜体与 `avoid_label_collisions(mode="rail")` 轨对齐排版。

### 4.3 多面板响应式布局重构（Multi-Panel Layout Reflow）
- 针对目标版面宽度（如从 12 英寸宽屏幻灯片转为 89 mm 期刊单栏或 183 mm 双栏），自动重算多面板网格行列（如 `1×4` 转为 `2×2`）、对齐共享坐标轴标题、合并重复图例并收紧留白；
- 对面板内部所有数据几何元素施加**严格的保比例尺仿射变换（Affine Transform）**，保证每个数据点在新坐标轴刻度下的相对位置分毫不差，并严格尊重空间组学/PCA 图的 `aspect_lock`。

### 4.4 一核多态主题系统（Publication & Scenario Profiles）
无需重跑上游分析代码，同一颗 `<fig>.gloss` Gloss 对象可瞬间编译出面向不同场景的专业视图：
- **`nature-single` / `nature-double` / `science-col` / `pov-minimal`**：严格遵循目标期刊物理毫米尺寸、Arial/Helvetica 6–8.5 pt 字号层级、等宽数字、去灰底隐次级网格与高紧凑排版；其中 `pov-minimal` 集成了 *Nature Methods: Points of View* 推荐的 L 型坐标轴、Okabe-Ito 色板、直接分组标注与轨对齐避让；
- **`slide-spotlight`（组会/学术报告版）**：放大字号至 14–18 pt、加粗主趋势、自动压暗非焦点分组（降低饱和度/透明度），将观众视线聚焦于核心发现；
- **`supplement-annotated`（补充材料详注版）**：自动为所有统计偏离超阈值的离群样本挂上实体 ID 标签与精确数值注释；
- **`web-explorable`（响应式交互版）**：保留富语义元数据钩子，供网页报告与 `canvas` 无损加载。

### 4.5 意图驱动的智能标注与局部放大（Semantic Emphasis & Inset Zoom）
支持通过语义选择器直接添加高信息量图形语言，例如：
- *“圈出给药组中未响应的 4 个样本（`S047..S050`），标出样本编号并避开主趋势线”*；
- *“在左下角低浓度密集区生成 `3×` 局部放大插图（Inset Zoom），停靠在面板右上方空白处并绘制虚线视窗连接框”*。

---

## 5. 声明式视图规范、跨版本重放与保真回执

### 5.1 `<fig>.gloss.view/` 目录结构与语义选择器规范
```text
fig1_response.gloss.view/
├── specs/
│   ├── nature-double.json       # 声明式视图规范（基于语义选择器，而非脆弱像素下标）
│   └── slide-spotlight.json
├── outputs/
│   ├── nature-double.svg        # 编译产出的出版级矢量图
│   ├── nature-double.pdf        # 印刷级 PDF（可选导出）
│   └── slide-spotlight.svg
└── receipts/
    ├── nature-double.receipt.json  # 独立数学保真校验回执
    └── slide-spotlight.receipt.json
```

**关键设计——基于语义选择器的跨版本视图重放（View Replay）**：  
`specs/<view_id>.json` 中的所有修改均绑定在稳定语义键上（如 `{"target_entities": ["S047", "S048"], "op": "annotate_entities"}`、图层稳定签名 `ir.layers[].semantic_key` 或标度语义键 `ir.scales[].semantic_key`），而不是写死脆弱的图层位置序号或“第 37 个 `<circle>` 坐标平移 `(12, -8)`”。同时，针对超密光栅图层（`scene/rasters/*.png`），引擎可直接读取 `scene.rasters_meta` 与 `tables/built_layer*` 在包外按新色板秒级重新光栅化切片。  
因此，当研究者新增了一批样本、重跑 R 代码生成了新一代 `fig1_response_v2.gloss/` 后，只需执行：
```bash
glt view replay fig1_response.gloss.view/specs/nature-double.json --on fig1_response_v2.gloss
```
编译器即可在新数据Gloss 对象上自动重新定位对应分组与目标样本、重新求解无碰撞排版，秒级产出风格完全一致的新版出版图！

### 5.2 独立数学保真门控（`fidelity_gate`）
无论是本引擎编译出的 SVG，还是外部工具/Agent 修改后的派生 SVG，`verify_view` 均独立对照源 `.gloss/` 执行五项硬核检验：
1. **数据标记集合双射检验**：数据图元数量与 ID 集合 100% 守恒（无遗漏、无伪造点）；
2. **面板仿射不变性检验（Affine Invariance Check）**：利用面板四角的坐标轴刻度锚点拟合面板从原图到新图的精确线性变换矩阵 $M_{\text{panel}}$，检验面板内**每一个**数据图元的新几何中心 $p'$ 是否满足 $\| p' - M_{\text{panel}} \cdot p \|_\infty < 10^{-3}\text{ pt}$；
3. **刻度真值与统计语义守恒**：所有坐标轴刻度数字文本、负号、指数（如 $10^{-4}$）及图例分组文本与源账本完全一致；
4. **语义色彩一致性**：同一 `color_token` 下的主图图元与对应图例项色值严格一致，且不同分组未发生未授权撞色合并；
5. **文本无越界与严重遮挡检验**：校验最终视口内无文本被画布边缘截断、无数据标签完全盖死目标数据点。

检验通过后签发包含源对象哈希、派生输出哈希、仿射最大残差（`max_affine_residual_pt`）与已授权门控列表的 `receipt.json`。

---

## 6. CLI 子命令接口（`glt view`）

```bash
# 使用预设主题或声明式规范文件安全编译派生视图（自动运行保真门控并生成回执）
glt view compile <fig>.gloss --profile nature-double [--spec custom_ops.json] [--out-dir <fig>.gloss.view]

# 将既有视图排版规范无损重放到更新后的新版Gloss 对象上
glt view replay <old_fig>.gloss.view/specs/nature-double.json --on <new_fig>.gloss

# 对任意外部或手动微调后的 SVG 独立执行契约级零失真数学核验
glt view verify <fig>.gloss <candidate_derived.svg> [--receipt out.receipt.json]
```
