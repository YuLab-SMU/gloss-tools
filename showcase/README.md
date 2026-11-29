# `showcase` — 零门槛标杆案例：《56 家精品咖啡店的半价促销悬案》

为了让任何背景的读者在 **10 秒内直观听懂 `gloss` 与 `gloss-tools` 到底解决什么问题**，`showcase/run_showcase.py` 采用零专业术语的连锁门店日常经营复盘故事，端到端演示两大核心闭环：

## 故事背景（一句话讲明白）

公司共 **56 家精品咖啡店**（`S01..S56`），本月对半数门店做了“半价拿铁促销（`Promo`）”，其余为日常组（`Regular`）。绝大部分促销店好评率大涨 `+17% ~ +28%`，唯独右下角 **4 家花钱最多的门店（`S47 ~ S50`）好评率反而暴跌 `-36% ~ -49%`**！

## 闭环一：从“看死图猜原因”到“跨图穿透破案”（`gloss` + `.gloss.work`）

1. **防暗箱丢数（`data_funnel` + `OOB X-Ray`）**：总表 56 家店，绘前筛掉 6 家开业未满 30 天新店（剩 50 家）；而画图脚本写死 `ylim(-55, +45)`，悄悄把两家好评暴涨 `+54.5%`、`+51.8%` 的冠军门店（`S25`、`S26`）截出画布外弄丢了——在工作台点开 `OOB X-Ray (2)`，两家消失的冠军店立刻在面板顶边现形。
2. **防拍脑袋甩锅（`Ledger` 强制真数据回验）**：周例会备忘录怀疑“周二早班 **Hub_B 配送仓冷链车晚点** 坑了这 4 家店”，工具回查底层表当场**证伪（`REFUTES`）**：这 4 家差评店分散在 A/B/C 三个不同仓库，且同由 Hub_B 供货的其余十余家促销店好评全部大涨。
3. **跨图双屏抓真凶（`Linked Split` + 派生验证子图）**：并排打开《门店日常运营 8 项指标热图》（`fig3_ops_heatmap.gloss`），框选 `S47 ~ S50` 后，热图立刻同步亮起两行大红指标——**早高峰等单超时（`Wait_Mins`）与咖啡师排班缺口（`Staff_Shortage`）**！实锤“半价爆单但没加派人手，等杯咖啡半小时引发集中差评”（`SUPPORTS`），并一键派生分层验证图 `fig2b_wait_split.gloss`。

## 闭环二：一源多态安全改版、跨月重放与汇报稿纠错（`.gloss.view` + `Caption`）

1. **改样式绝不改歪数据**：不重跑 R 代码，一键输出 `nature-single`、`colorblind-safe`、`slide-spotlight` 等多套视图（拉开重叠标签、同步重配图例与散点颜色），拉动 `Curtain Diff` 卷帘验证 48 个数据点仿射残差 `0.000 pt`；次月新增 8 家门店生成 `fig2_store_promo_v2.gloss` 后，一键无损重放全套排版。
2. **汇报文案自动纠错**：自动揪出汇报草稿中“`n = 50` 家全部展示（实绘 48 家）”与“`均值 ± SD`（实绘 `SE`）”两处常见乌龙并支持原位一键修补。

```bash
python3 showcase/run_showcase.py
PYTHONPATH=packages/engine/src python3 -m gloss_tools.cli open showcase/output
```

---

## 进阶高分生信标杆：《Nature Medicine 2024 人脑边界与胶质瘤髓系谱系（`ggtree` + `clusterProfiler`）》

`showcase/run_natmed_case.py` 基于 *Nature Medicine* 2024（Sankowski et al., CNS interface & glioblastoma myeloid ontogeny）真实生物学脉络，构建了跨 **5 张异构 R 生信核心晶核** 的深度联动案例：

1. **`nm1_myeloid_lineage_ggtree.gloss`（`ggtree` 谱系发育树）**：11 个驻留边界巨噬细胞（CAM）、小胶质细胞与 GBM 肿瘤相关髓系亚群的系统发育拓扑，支持祖先分支（MRCA #19）点选与髌骨距离计算。
2. **`nm2_comparecluster_gobp.gloss`（`clusterProfiler::compareCluster` 富集点图）**：四类髓系程序的 GO-BP 富集对比，揭示胎脑与 GBM 共享同名通路 `GO:0001666 (response to hypoxia)` 但底层效应基因截然不同（Jaccard 仅 `5.9%`）。
3. **`nm3_gbm_cnetplot.gloss`（`enrichplot::cnetplot` 通路—基因二分网络）**：解包 `VEGFA`、`NRP1`、`ADM`、`TGFB1`、`HMOX1` 等桥接缺氧感应与病理促血管新生的多效枢纽基因（自动聚合 `shadowtext` 白边描边副本防错位）。
4. **`nm4_go_semantic_treeplot.gloss`（`GOSemSim::treeplot` 语义聚类树）**：GO 术语语义相似度层次聚类与簇级标签概括。
5. **`nm5_spatial_citeseq_heatmap.gloss`（`ComplexHeatmap` 19×11 空间与蛋白矩阵）**：回炉证伪“胎脑良性缺氧重演假说”（`REFUTES`），实证 `GBM_Hypoxic_CAM` 与 `Necrotic_MoTAM` 爆发式共激活铁稳态 `FTL` 与促血管轴 `NRP1/VEGFA`（`SUPPORTS`），并诚实标记缺失的 `H3K18la` 表观模态（`UNMEASURED`）。

```bash
PYTHONPATH=packages/engine/src python3 showcase/run_natmed_case.py
PYTHONPATH=packages/engine/src python3 -m gloss_tools.cli open showcase/output_natmed/nm2_comparecluster_gobp.gloss
```
