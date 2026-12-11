# 上游 `gloss` 内核协同升级契约（Schema `1.4.0`）

本文件定义面向**多轮科研计算闭环（Agent ⇄ 计算 ⇄ `.gloss` ⇄ 反馈 ⇄ 重算）**与**高通量单细胞/空间/系统发育多模态场景**的 Schema `1.3.0 → 1.4.0` 纯增量开放契约。

所有扩展严格遵守既有五项内核铁律：**上游公开导出函数不变、单次绘制零重跑、只提取编译现场硬事实（不做主观生物学推断）、100% 向后兼容 Schema `1.2/1.3`、零强制外部依赖**。

---

## 1. 升级项总览（U6 – U9）

| 编号 | 升级模块 | 新增/增强开放契约字段与侧车路径 | 解决的核心工程短板 |
| :--- | :--- | :--- | :--- |
| **U6** | **空间多边形与网格紧凑几何侧车** | `scene/polygons/<leaf_id>.json`（量化顶点环 + `bbox_pt` + `built_row_id` + `raw_row_id` + 可选 `tissue_centroid`） | 解决 `GeomSf` / `GeomPolygon` / `GeomTile`（如 Visium HD 细胞分割多边形）将 `sfc` 列表列丢入 `omitted.json` 或撑爆 CSV 的问题，并使超密光栅化多边形层支持 `< 20 ms` 精确框选反查。 |
| **U7** | **组织病理底图配准与跨分辨率实体桥** | `scene.spatial_backdrops[]`（H&E 切片贴图矩形与微米仿射矩阵）；`ir.entity_bridges[]`（指向 `tables/bridge_<id>.csv\|.parquet`） | 打通 Visium HD 第 2→3 轮从 `8 μm` 网格切换为 `segmented` 细胞多边形时的跨代物理视野联动与实体桥接。 |
| **U8** | **`ir.trees` 系统发育统计语义扩展** | `ir.trees[]` 增量字段：`tree_kind`、`is_rooted`、`mrsd`、`clock_model`、`nodes[].support`、`nodes[].ancestral_probs`、`cophylo_links` | 使 `gloss-plugin-phylogeny` 可确定性诊断未定根、弱支持分支、单点污染 vs 整支时钟平移（`CLADE_CLOCK_SHIFT`）、非单系性状（HGT/趋同）与 ASR 节点高熵。 |
| **U9** | **高通量实体分级与零依赖紧凑稀疏特征侧车** | `entities[].granularity ∈ {"macro","micro"}`；`tables/sparse_<id>.json` + `tables/sparse_<id>.bin`（按基因列 `zlib` 压缩 CSC 二进制块） | 防止 5 万单细胞 barcode / 8 万空间 bin 撑爆 `.gloss-project.json`；使 Perturb-seq 与 Visium HD 可随晶核以 `~1–3 MB` 体积无损携带 200+ 靶基因/谱系 Marker 表达向量。 |

---

## 2. 侧车数据结构规范

### 2.1 `scene/polygons/<leaf_id>.json`（U6）
```json
{
  "format": "gloss-polygons-v1",
  "leaf_id": "L003",
  "panel_id": "P1",
  "table_id": "raw",
  "coord_unit": "pt",
  "polygons": [
    {
      "poly_id": "cell_0001",
      "built_row_id": 1,
      "raw_row_id": 1,
      "bbox_pt": [124.2, 88.5, 131.8, 95.4],
      "ring_pt": [[124.2, 91.0], [127.5, 88.5], [131.8, 92.1], [128.0, 95.4]],
      "tissue_centroid": [3421.5, 1890.2]
    }
  ]
}
```

### 2.2 `scene.spatial_backdrops[]` 与 `ir.entity_bridges[]`（U7）
```json
"spatial_backdrops": [
  {
    "backdrop_id": "he_roi_1",
    "panel_id": "P1",
    "path": "scene/rasters/he_roi_1.png",
    "bbox_pt": [48.0, 32.0, 468.0, 452.0],
    "tissue_domain_x": [2400.0, 3000.0],
    "tissue_domain_y": [1600.0, 2200.0],
    "unit": "um"
  }
],
"entity_bridges": [
  {
    "bridge_id": "bin8um_to_cell",
    "source_role": "spatial_bin",
    "target_role": "cell_polygon",
    "table_id": "bridge_bin8um_to_cell",
    "source_col": "bin_id",
    "target_col": "cell_id",
    "overlap_col": "overlap_frac"
  }
]
```

### 2.3 零依赖 CSC 稀疏特征侧车 `tables/sparse_<id>.{json,bin}`（U9）
- `tables/sparse_<id>.json` 记录 `format = "gloss-sparse-csc-v1"`、`n_obs`、`genes[]` 与 `col_index[gene] = [byte_offset, compressed_bytes, nnz]`；
- `tables/sparse_<id>.bin` 按列依次拼接 `zlib.compress(<uint32 nnz> + <uint32[nnz] row_idx> + <float32[nnz] values>)`；
- 任何 Python 标准库环境（无需 `scipy` / `pyarrow`）均可在 `< 2 ms` 内按偏移单列解压读取任意靶基因向量。
