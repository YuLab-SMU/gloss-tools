# 上游 `gloss` 内核协同升级契约（Schema `1.3.0`）

本文件记录上游 R 编译内核（`/Users/xiayh/Projects/gloss`）与本仓库（`gloss-tools`）之间的 Schema `1.2.0 → 1.3.0` 协同增量规范。

所有升级均严格遵守上游 `gloss` 的五项内核铁律：**公开导出函数严格保持 8 个不变、单次绘制零重跑、只提取编译现场事实、纯增量向后兼容、CRAN `R CMD check` 零告警**。

---

## 1. 升级项总览

| 编号 | 升级模块 | 新增/增强的开放契约字段 | 解决的下游 `gloss-tools` 核心痛点 |
| :--- | :--- | :--- | :--- |
| **U1** | **原语级 SVG DOM 直接寻址** | `scene/scene.svg` 内所有非定义区图形原语注入 `data-gloss-el="E0001"` | 消除多步排版（文字折行、补引线、插放大框）改变 DOM 节点顺序导致的 `ordinal` 错位；支持前端画布鼠标事件 `O(1)` 命中 `elements.json`。 |
| **U2** | **热图双轴单元格绑定与聚类树拓扑** | `scene/elements.json` 新增 `built_col_id`；`asset-map.json -> ir.trees` 新增行列聚类子树拓扑与分支顶点 `merge_pt`；`gl_query(box=...)` 支持热图列实体精确收敛 | 支持框选热图局部异常块时同时精确返回基因（行）与受试者（列）子集；支持画布点击任意聚类树枝直接提取整个耐药/通路亚簇。 |
| **U3** | **跨版本稳定语义层键与复合部件细化** | `ir.layers[].semantic_key`、`ir.scales[].semantic_key`；细化 `GeomErrorbar` 的 `errorbar_cap` / `errorbar_stem` `part_role`；修复 `ggplot2 4.0+` `coord_fixed` 与 `PositionNudge` 兼容提取 | 保证上游脚本增删辅助参考层后，`glt view replay` 仍能按语义签名 100% 锁定目标图层与标度；保障单双栏非等比缩放时误差棒与标签锚点零畸变。 |
| **U4** | **超密光栅切片包外重绘规格** | `asset-map.json -> scene.rasters_meta`（记录 `leaf_id`、`panel_id`、`table_id`、`dpi`、`width_px`/`height_px`、`viewBox_pt`、`clip_bbox_pt`、默认点半径与透明度） | 使 `gloss-tools` 无需回调 R 会话即可在 Python 或前端 WebGL 中读取 `tables/built_layer*` 按色盲安全色板秒级重渲染十万点光栅层。 |
| **U5** | **零摩擦 `knitr`/Quarto 伴随打包与运行时漏斗观测** | 注册 `S3method(knitr::knit_print, gloss_capture)`（支持 `gloss.bundle_dir` 选项自动旁侧落盘 `.gloss/`）；`upstream = NULL` 时支持从调用环境零重跑观测管道/子集上游表生成 `provenance_mode = "runtime_observed"` 的 `ir.data_funnel` | 消灭日常分析报告的“第 0 步配置摩擦”，避免用户漏传 `upstream` 导致入图前过滤样本盲区。 |

---

## 2. 新增字段 Schema 详述

### 2.1 `scene/scene.svg` 原语锚点（U1）
```xml
<g id="L004" data-gloss-leaf="L004" data-grob-name="geom_point.points.42">
  <circle cx="184.20" cy="96.50" r="3.55" data-gloss-el="E0012" style="..." />
</g>
```
- `data-gloss-el` 与 `scene/elements.json`、`scene/texts.json`、`ir.guides` 及 `scene.label_links` 中的 `element_id` 严格一一对应；`assets/original.svg` 保持零修改。

### 2.2 `ir.trees` 聚类树结构与 `built_col_id`（U2）
```json
"trees": [
  {
    "tree_id": "expr_col_slice1",
    "heatmap": "expr",
    "axis": "col",
    "slice": 1,
    "leaf_id": "L008",
    "n_leaves": 4,
    "root_node_id": "N1",
    "nodes": [
      {
        "node_id": "N1",
        "height": 4.82,
        "n_members": 4,
        "member_indices": [1, 3, 2, 4],
        "member_labels": ["P001", "P003", "P002", "P004"],
        "children": ["N2", "N3"],
        "merge_pt": [142.6, 18.4]
      }
    ]
  }
]
```

### 2.3 图层与标度稳定签名 `semantic_key`（U3）
- `ir.layers[].semantic_key`：`"[p<subplot>::]<geom>::<stat>[::<sorted_aes_pairs>][#<dup>]"`（例如 `"GeomPoint::StatIdentity::colour=arm,x=wt,y=mpg"`）；
- `ir.scales[].semantic_key`：`"[p<subplot>::]<aesthetic>::<field_or_type>[#<dup>]"`（例如 `"colour::arm"`）。

### 2.4 `scene.rasters_meta` 超密层规格（U4）
```json
"rasters_meta": [
  {
    "leaf_id": "L004",
    "path": "scene/rasters/L004.png",
    "dpi": 144,
    "width_px": 1008,
    "height_px": 720,
    "viewBox_pt": [0, 0, 504, 360],
    "panel_id": "P1",
    "clip_bbox_pt": [42.5, 23.2, 498.5, 328.0],
    "layer_id": 1,
    "table_id": "built_layer1",
    "geom": "GeomPoint",
    "default_size_mm": 1.5,
    "default_alpha": 0.8
  }
]
```
