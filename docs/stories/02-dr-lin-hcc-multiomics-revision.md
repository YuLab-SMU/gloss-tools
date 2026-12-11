# 十四天顶刊大修夜战：当 4 位审稿人同时拷问 18 张肿瘤多组学图，我不再打开 Illustrator

### —— 一名肿瘤计算生物学博四学生的 *Cancer Cell* 一审修回第一视角实录

> 周一早上七点半打开邮箱，*Cancer Cell* 编辑部的 *Major Revision* 决定信躺在第 1 行。  
> 四位审稿人没有否定我们的核心发现——在 48 例肝细胞癌（HCC）抗 PD-1 免疫治疗队列里，为什么肿瘤突变负荷高达 `14.6 mut/Mb`（全队列前 5%）的患者 **`HCC_P19`** 却遭遇彻底的原发耐药——但他们对全篇横跨 8 套 R 绘图包的 **18 张主附图** 开出了限期两周交付的 6 道硬考题：改双栏色盲、在光栅大图上标出异常病例、逐图审计丢点与人数、解释湿实验批次疑虑、打通跨组学证据链，甚至要在截止前把临床刚随访完的 **8 例新验证患者** 全部补进去重出全套图。  
>   
> 换作一年前，这十四天意味着通宵重跑脚本和十几个崩溃的 Illustrator 文件。但这一次，我全程没打开过一次 AI 矢量修图软件——靠着「**左窗指挥 AI Agent 排雷破案 + 右窗在 Gloss 对象空间里锁真值、审代码、跨版重放**」，提前半天交出了我博士生涯最踏实的一份修回包。

---

## 一、多组学大修真正让人崩溃的，从来不是「再算一遍」

我叫林默（实验室师弟师妹平时都喊我林博士），肿瘤计算博四。做临床多组学的人都懂，一篇大文章写到修回阶段，手里的 18 张图早就成了**八国联军**：我自己写的 `ComplexHeatmap` 分块热图、`oncoPrint` 突变瀑布图、`Seurat` 单细胞图、`circlize` 细胞通讯弦图、`ggh4x` 嵌套箱线图、`ggbreak` 断轴图、`enrichplot` 富集网络、`survminer` 生存曲线，外加湿实验陈师姐发来的 `pheatmap` 和 `cowplot` 拼图。

以前一旦进到大修，四道断链立刻把人逼到墙角：

1. **改版极易引发隐形失真**：把全套图改成期刊双栏 + 色盲友好时，普通改色脚本很容易改了 `oncoPrint` 右侧图例却漏掉中间上百个复合突变块，或者批量调字号时把生存曲线上的删失符号 `+` 和热图显著性 `*` 一起放大挪歪；
2. **高密光栅图与弦图成了「寻址盲区」**：240 个基因的热图为了防 PDF 卡死开了 `use_raster = TRUE`，主体压成了一张单幅 PNG 位图——审稿人想看异常患者 `HCC_P19` 在哪，普通工具连个格子都点不中；
3. **跨包统计账本对不上**：生存曲线底表有 47 行时间点，正文却写纳入 48 例患者；断轴图随手写死的 `ylim` 悄悄把极值病人截出了画布外，静态图上一声不吭；
4. **临床补样本等于排版清零**：第 12 天医院刚追回 8 例新验证患者（`48 → 56` 例），一重跑聚类，热图列顺序全变，前十天手工调好的标注框和排版瞬间报废。

所以收到审稿信当天上午，我做的第一件事不是改图，而是把全部 R 图表（包括用 `gloss({ chordDiagram(...) })` 包住的 Base 弦图和陈师姐的 `pheatmap`）统一封装进 **Gloss 对象空间**。

![图 1 · 从「8 套绘图包各自手修」到「左窗指挥 Agent ⇄ 右窗 Gloss 跨组学活证据网」](assets/hcc/fig00_hcc_paradigm.png)

> [!NOTE]
> 本文为第一视角修回实录，**文中全部 6 幅双视窗实景图的右侧（视窗 B）均由本地真实 R `ComplexHeatmap` + `pheatmap` + `circlize` + `survminer` + `ggbreak` + `gloss` 编译，并在 `gloss-tools` 实机浏览器实拍捕获**。  
> **正文保持纯粹的人类第一视角叙事**；**审稿对账数据收在表格与高亮卡**；**幕后 R 代码与 `glt` 命令统一折入每章末尾折叠区**。

---

## 修回一（Day 1 · 回应审稿人 #1）· 全套跨包大图转双栏色盲：OncoPrint 突变块与图例 100% 原子联动

第一天上午，我先啃审稿人 #1 的排版硬要求：**全套主附图统一转为 *Cancer Cell* 双栏（`174 mm`）与色盲友好配色**。

我拿最容易翻车的 **Figure 1A WES 驱动突变瀑布图（`c1_oncoprint_landscape.gloss`）** 开刀。这张 `oncoPrint` 里叠了 `Missense`、`Truncating`、`Splice` 三种不同高度与宽度的复合突变矩形，顶上还挂着 48 例患者的 TMB 柱状图和临床疗效分条。如果只改了图例而漏掉主体矩形，Gloss 的保真门禁会立刻抛出 `orphaned_guide_recolor` 红灯拦截。

我在左窗对 Agent 下令：「按双栏色盲安全规范编译 `cc_double_cb` 视图，过数学保真校验，顺便在右窗帮我锁定高 TMB 耐药患者 **`HCC_P19`**。」

几秒钟后右窗刷新——全图上百个复合突变色块、顶部疗效条与右侧图例色块**分毫不差地同步切成了蓝橙色盲友好色**，顶栏稳稳亮着绿灯 **`数据锁定 · Δ=0.000pt`**。更关键的是，当我点中左起第 5 列被黑框高亮的 **`HCC_P19`**（顶部 TMB 柱冲到全队列最高的 `14.6 mut/Mb`）时，视线顺着这一列往下扫：`TP53`、`TERT`、`ARID1A` 确实有突变，**但最底下两行抗原呈递核心基因 `B2M` 和 `JAK1` 干干净净、完全没有失活突变！**

这一眼就帮我排除了肿瘤免疫最常见的第一种耐药解释——**`HCC_P19` 不是因为丢了 MHC-I 抗原呈递才耐药的，真正的凶手藏在肿瘤微环境里。**

![图 2 · 修回一双视窗实景：OncoPrint 全部复合突变块与图例原子同步切换双栏色盲配色（Δ = 0.000 pt），选中 HCC_P19 当场确认 B2M 与 JAK1 完好](assets/hcc/scene01_oncoprint_double_cb.png)

> [!IMPORTANT]
> **跨 8 大 R 生态改版零翻车的四道底层保险**
> - **`oncoPrint` 多层网格桥接**：每个叠加突变块与图例共享 `oncoPrint_1_main_fill::*` 令牌，严禁「图例改色、主体未动」；
> - **热图仿射拟合排除文字**：改字号绝不会诱发虚假面板缩放，上千个热图格子坐标残差严格 `0.000 pt`；
> - **数据符号免受排版误伤**：`survminer` 生存曲线上的 19 枚删失 `+` 号与热图显著性 `*` 号归属 `data_mark`，改全局字体字号时自动跳过；
> - **实心抖动点通道纯化**：`ggh4x` 嵌套分面箱线图叠 `geom_jitter(shape = 19)` 时不绑伪填充令牌，彻底告别换色冲突。

<details>
<summary>⚙ 幕后记录 · 修回一 OncoPrint 捕获与双栏色盲保真编译（技术读者按需展开）</summary>

```r
# R 端捕获 ComplexHeatmap::oncoPrint（含顶部 TMB anno_barplot 与临床疗效注释轨）
ht_onco <- oncoPrint(onco_mat, alter_fun = alter_fun, col = mut_cols, top_annotation = ha_onco)
gl_asset_bundle(gloss(ht_onco, sources = "fig1_oncoprint.R", width = 9.6, height = 5.4),
                path = "c1_oncoprint_landscape.gloss")
```

```bash
# 编译双栏 + Okabe-Ito 色盲安全视图并自动通过 Fidelity Gate 校验
glt view compile c1_oncoprint_landscape.gloss --id cc_double_cb --profile nature-double \
  --ops '[{"op":"remap_palette","palette":"okabe-ito"}]'
```

</details>

---

## 修回二（Day 3 · 回应审稿人 #2）· 哪怕 240 基因热图压成了一张位图，也能解析反算坐标点亮 `HCC_P19`

第三天下午，我专门处理审稿人 #2 的抱怨：*“作者在正文中反复强调 `HCC_P19` 存在 `SPP1` 与 `CXCL9` 极性反转，但在 Figure 1B 的 240 基因表达大图里，读者根本找不到这名患者和这两个基因在哪。”*

这张图最棘手的地方在于：240 行 × 48 列足足有 **11,520 个单元格**，为了避免投稿 PDF 体积爆炸，作图时开了 `use_raster = TRUE`——也就是说，SVG 里根本没有一万多个小矩形，**热图主体只是一张压扁的 PNG 位图 `<image>`**！

我抱着试试看的心态在左窗对 Agent 说：「在 `c2_bulk240_raster_heatmap.gloss` 这张光栅热图上，帮我同时定位并高亮 **`HCC_P19`、`SPP1` 和 `CXCL9`**。」

一秒钟后右窗弹出的画面让我直接拍案叫绝：虽然底层是整张位图，但 Gloss 读取了编译时封存的行列聚类顺序（`ir.orders`）和分块面板物理边界，**用数学公式直接反算出了第 19 列患者带与第 14 行（`SPP1`）、第 182 行（`CXCL9`）在画布上的精确物理坐标**！两条醒目的橙色横带与最右侧的橙色竖框在位图上精准交汇出两枚靶心圆环：
- 上方交点 **`SPP1`**：深红高表达（**`Z = +3.42`**，响应组基线 `-0.75`）；
- 下方交点 **`CXCL9`**：深蓝低表达（**`Z = -1.86`**，响应组基线 `+1.10`）。

不用重画矢量格子，也不用去 Photoshop 里拿尺子量像素画框，审稿人 #2 要的视觉铁证一步到位。

![图 3 · 修回二双视窗实景：在单张 PNG 位图承载的 240 基因光栅热图上，解析反算行列坐标精准框出 HCC_P19 与 SPP1 / CXCL9 极性翻转交点](assets/hcc/scene02_raster240_spotlight.png)

<details>
<summary>⚙ 幕后记录 · 修回二光栅热图解析坐标寻址机制（技术读者按需展开）</summary>

```bash
# 针对 rasterized_heatmap_body，引擎自动按 ir.orders 行列切片索引与面板 bbox_pt 反算精确物理坐标框
glt focus locate c2_bulk240_raster_heatmap.gloss --entities HCC_P19,SPP1,CXCL9
glt view compile c2_bulk240_raster_heatmap.gloss --id reviewer2_spotlight \
  --ops '[{"op":"spotlight_entities","entities":["HCC_P19","SPP1","CXCL9"]}]'
```

</details>

---

## 修回三（Day 5 · 回应审稿人 #3）· 统计审稿人的魔鬼核查：顶栏黄灯抓出越界丢点，生存曲线核准 `cohort_n = 48`

第五天晚上九点，轮到素以严苛著称的统计审稿人 #3。他提了两个让我手心冒汗的问题：
1. *“Figure 6A 生存分析导出的汇总表有 47 行，为什么正文和图注坚称入组患者是 `n = 48`？”*
2. *“Figure 2D 基线血清 AFP 断轴散点图是否存在坐标截断遗漏的极端患者？”*

我把两张图一起钉上右窗舞台，让左窗 Agent 跑最严的四门控审计（`glt audit`）。结果**一证清白、一抓真雷**：

- **右图（`survminer` KM 生存曲线）——替我洗清冤枉**：Gloss 自动识别出底表包含 `time / n.risk / n.event / surv` 列，属于**生存曲线时间点汇总表（`survival_curve_summary`）**，47 行只是发生死亡或删失的时间节点数；系统自动提取 `t = 0` 起始时刻两组的初始风险人数相加（`22 + 26 = 48`），给出 **`cohort_n = 48 VERIFIED`** 的铁证，连带图上 19 枚删失 `+` 号也完好无损；
- **左图（`ggbreak` 断轴 AFP 图）——真抓出一颗大雷**！右窗顶栏当场亮起黄色 **`丢行提示 · 1 项`**！我点开盾牌一看，跨视口并集算法虽然帮我排除了上下两段断轴视口内全部正常散点的误报，却实打实抓出：**当初为了让图面紧凑随手加了一句 `limits = c(0, 650)`，把血清 AFP 高达 `710.0 ng/mL` 的耐药患者 `HCC_P44` 静默截断弄丢了！**

我后背一阵发凉——幸好是在自己电脑上被 Gloss 的黄灯先拦了下来。我立刻放宽上限重出晶核，并在修回信里主动交代了全部 48 例极值核查结果。

![图 4 · 修回三双视窗实景：左图顶栏黄灯与可信度弹窗当场抓出 ylim 硬上限静默吞掉的极值患者，右图 KM 生存曲线自动核准 cohort_n = 48](assets/hcc/scene03_ggbreak_km_audit.png)

| 审稿人高频质疑的图表类型 | 传统人工核查的盲区 | Gloss 四门控审计的精准裁决 |
|---|---|---|
| **`survminer` KM 生存曲线** | 汇总表时间点行数（47 行）与受试者人数（48 人）不一致 | 自动识别 `survival_curve_summary`，按起始风险人数核准 **`cohort_n = 48`（VERIFIED）** |
| **`ggbreak` 断轴 + 硬 `limits` 图** | 正常分段点易被误报裁切，而真正超界或掉进断口的点却无提示 | 取跨视口可见并集实现**正常点零误报**，同时高声揪出真实越界丢点 **`SILENT_OOB_DROP`** |
| **`enrichplot::cnetplot` 网络图** | 通路层只画 5 个节点、基因层画 40 个，易被误判丢了 40 行 | 精确求值函数型 `layer$data` 归入有意子集过滤，且自动配对 `shadowtext` 16× 白边零重影 |
| **`cowplot` / `ggarrange` 预拼图** | 整张图被包成单个黑盒图层，改字号易报错 | 诚实提示 `PRE_COMPOSED_GROB_WRAPPER` 并自动解包子面板与图例，保障双栏排版 `PASS` |

<details>
<summary>⚙ 幕后记录 · 修回三生存队列基数审计与越界丢行排查命令（技术读者按需展开）</summary>

```bash
# 1. 生存汇总表自动核算 t = min(time) 各层 sum(n.risk) = 48 -> VERIFIED
glt audit c6_km_survival.gloss --claim '{"id":"c_km_48","table":"raw","op":"nrow","expected":48}'

# 2. 检出 scale_y_continuous(limits = c(0, 650)) 导致的真实 OOB 丢行 (HCC_P44, AFP = 710.0)
glt audit c3_afp_ggbreak.gloss --fail-on-warn
```

</details>

---

## 修回四（Day 7 · 湿实验合作现场）· 一行不改接管陈师姐的 `pheatmap`，一枚图钉 `#1` 追查蜡块批次疑云

第七天下午，负责流式与免疫组化的湿实验合作者**陈师姐**抱着笔记本过来找我，一脸紧张：「林博，审稿人让补免疫浸润热图色盲版，可我只会写 `pheatmap`，你千万别把我的脚本改成 `ComplexHeatmap`，不然下礼拜补数据我一行都不会改了！」

我笑着把她的 `pheatmap` 对象原封不动包了一层 `gloss(ph_obj)`——**一行代码没改，她的矩阵、行列聚类树和临床注释条全被原生解构进了右窗画布，3 秒切好色盲安全版**。

接着我把我的 **`T_cell %v% Myeloid` 垂直堆叠双热图** 和她的 **`pheatmap`** 并排钉在同一个舞台上请她核对。陈师姐先点下方 `Myeloid` 矩阵里的 `SPP1 × HCC_P19` 深红格，再点顶部的临床注释条——画布严格按每个图层的血缘表独立路由，丝毫不会串到上方的 `T_cell` 表去。

突然，陈师姐盯着顶部注释条里的青色块「咦」了一声，直接在图上 `HCC_P19` 的位置插下一枚 **图钉 `#1`**：
> 「林博你看！`HCC_P19` 是 `Batch_2` 那批福尔马林蜡块（FFPE）！我记得当时病理科提 RNA 时念叨过第二批有几个蜡块存放久了，会不会是 FFPE 批次降解导致 `CXCL9` 没测出来、显得 `SPP1` 假性偏高？」

![图 5 · 修回四双视窗实景：垂直堆叠双热图与陈师姐原版 pheatmap 并排联动，右栏图钉 #1 当场回炉病理质控台账证伪 Batch_2 降解疑虑](assets/hcc/scene04_dual_heatmap_pheatmap.png)

我心里一凛：这正是湿实验专家最宝贵的现场直觉！我立刻让左窗 Agent 顺着陈师姐的图钉 `#1`，调出病理科 48 例全队列的 `ffpe_rin_qc.csv` 质控单回炉核查。一分钟后，图钉 `#1` 翻绿变成 **`✓`**：
- **`HCC_P19` 的 RNA 完整性指数 `RIN = 7.8`**，比全队列中位数（`7.6`）还要好；
- 同属 `Batch_2` 的其余同行患者里，**绝大多数获得了抗 PD-1 临床缓解且 `CXCL9` 正常高表达**！

「FFPE 批次降解假说」被硬数据当场证伪（`REFUTES`），陈师姐看完翻绿的批注卡片彻底放了心：「这下审稿人再问蜡块质量，咱们有硬账本顶着了！」

<details>
<summary>⚙ 幕后记录 · 修回四原生接管 pheatmap 与多矩阵血缘路由（技术读者按需展开）</summary>

```r
# 零代码重写：直接捕获 pheatmap 返回的 S3 对象（自动提取 $gtable 矩阵、注释轨与 $tree_row/$tree_col 聚类树）
ph_obj <- pheatmap::pheatmap(imm_mat, annotation_col = anno_ph, silent = TRUE)
gl_asset_bundle(gloss(ph_obj, sources = "figS2_chen_pheatmap.R", width = 8.4, height = 5.4),
                path = "c4b_chen_pheatmap.gloss")
```

</details>

---

## 修回五（Day 9 · 跨图证据网合拢）· `circlize` 弦图 + `HCC_P19` 跨 7 图证据穿透卡，正反假说全留痕

第九天晚上，所有单点拼图都齐了，我要给四位审稿人交出最核心的机制闭环：**为什么 `HCC_P19` 明明有极高的肿瘤突变负荷，却对 PD-1 抗体毫无反应？**

我让左窗 Agent 把全项目图表织成**全域语义证据网**（自动剥离生存曲线里的 `response=` 前缀，把不同 R 包里的患者、基因与细胞亚群跨角色归一，并限流 GSEA 上万个背景排序基因防刷屏），同时在右栏为我合成了一块 **「`HCC_P19` 跨 7 图证据穿透卡」**，底下同步拉开全域图谱抽屉。

看着右窗舞台中央由 `gloss({ chordDiagram(...) })` 原生捕获的单细胞通讯弦图（粗大的红色弦从 **`Macro_SPP1`** 直指耗竭态 **`CD8_Tex`**）与右侧穿透卡上的三行裁决，整篇论文的证据链严丝合缝地合拢了：

| 候选机制假说 | 跨图回炉核验依据 | 账本裁决状态 | 在修回稿中的处理 |
|---|---|---|---|
| **假说 A：`Batch_2` 蜡块 RNA 降解导致假阴性** | 查双热图注释与病理 RIN 台账：`HCC_P19 RIN = 7.8`，同批多数患者缓解 | **`REFUTES`（已证伪）** | 保留阴性排除记录写入 Response Letter，彻底打消技术伪影顾虑 |
| **假说 B：`B2M / JAK1` 突变导致抗原呈递丢失** | 查 `oncoPrint` 瀑布图：`HCC_P19` 虽高 TMB，但 `B2M` 与 `JAK1` 均无突变 | **`REFUTES`（已证伪）** | 排除肿瘤细胞内源性 MHC-I 丢失机制 |
| **假说 C：`Macro_SPP1` 扩增翻转 `SPP1/CXCL9` 极性排斥效应 T 细胞** | 贯通 240 基因光栅热图（`SPP1 +3.42 / CXCL9 -1.86`）、单细胞（`Macro_SPP1 34.2%`）与 `circlize` 弦图 | **`SUPPORTS`（硬数据支持）** | 确立为全文核心耐药机制，联动 7 图聚光灯展示 |
| **假说 D：`Macro_SPP1` 在肿瘤巢边缘 `<20 μm` 形成物理接触屏障** | 当前队列仅有 bulk 与解离单细胞测序，缺乏空间原位坐标 | **`UNMEASURED`（未测量）** | 严谨写入 Discussion 局限性段落，绝不看图过度吹嘘因果 |

![图 6 · 修回五双视窗实景：主舞台展示原生捕获的 circlize 细胞通讯弦图，右栏挂载 HCC_P19 跨 7 图证据穿透微件，底部展开全域语义证据网](assets/hcc/scene05_evidence_graph_lens.png)

<details>
<summary>⚙ 幕后记录 · 修回五 Base/circlize 表达式块捕获与跨图穿透微件挂载（技术读者按需展开）</summary>

```r
# 无需改写函数：gloss({ ... }) 原生拦截 Base / circlize 图形设备并提取扇区文本实体锚点
cap_c5 <- gloss({
  circlize::chordDiagram(comm_mat, grid.col = cell_cols, transparency = 0.25, directional = 1)
}, sources = "fig4c_cellchat_chord.R", width = 7.2, height = 5.8)
gl_asset_bundle(cap_c5, path = "c5_cellchat_chord.gloss")
```

```bash
# 构建跨角色归一语义图谱并挂载项目级穿透卡与底部抽屉
glt graph read showcase/output_hcc_story --node-id HCC_P19
glt artifact put showcase/output_hcc_story --id hcc-p19-cross-figure-lens --kind widget --slot dock --file lens.html
```

</details>

---

## 修回六（Day 12–14 · 回应审稿人 #4）· 截止前 48 小时补入 8 例新患者（`48 → 56` 例）：秒级重放，交出单文件活图修回包

第十二天深夜十一点，临床合作团队终于传回了最后 **8 例独立验证患者（`HCC_V01 ~ HCC_V08`）** 的测序与疗效随访结果——全队列从 **48 例正式扩充至 56 例**，其中新入组的 **`HCC_V06`** 再次复现了「高 TMB（`13.9 mut/Mb`）+ 高 `SPP1`（`+2.98`）+ 低 `CXCL9`（`-1.52`）+ 原发耐药」的典型表型！

距离修回截止只剩不到 48 小时。因为多了 8 列样本，240 基因光栅热图重新聚类后，**`HCC_P19` 在热图里的列位置彻底变了**。

要是以前手工在 Illustrator 里画框，我现在已经在通宵重对齐 18 张图了。但在 Gloss 里，我只用新数据跑出只读的 `v2` 晶核（`v1` 原封不动保留血缘），然后在左窗敲下一行指令：**「把 `v1` 验证通过的聚光灯和双栏色盲规范，一键重放到 56 例的 `v2` 晶核上，最后打包一份离线 `.gloss.html` 活图修回包！」**

不到十秒钟，56 例扩充版光栅热图在右窗稳稳亮起——重放引擎自动按实体名在新聚类序里重新找准了 `HCC_P19` 的新列位，连同 `SPP1 / CXCL9` 极性交点精准复现，保真门禁再次一次性 **`PASS`（`Δ = 0.000 pt`）**！

第十四天下午，我在右窗点开右上角黑色的 **「导出」** 按钮，选择 **「导出离线交互图 (`.gloss.html`)」**——生成了一份自包含的单文件交互式证据包，连同 *Point-by-Point Response* 一起上传到了 *Cancer Cell* 系统。四位审稿人在自己电脑上不用装 R、不用配 Python、甚至不用联网，双击浏览器就能点查 56 例患者每一格的底层真值、查看陈师姐那条被证伪的 FFPE 批次记录，亲眼核验每一处排版坐标零失真。

![图 7 · 修回六双视窗实景：第 12 天扩充至 56 例患者的 v2 光栅热图自动重锚定聚光灯，弹出导出面板一键打包单文件离线 .gloss.html 交付审稿人](assets/hcc/scene06_v2_56patients_living.png)

### 我贴在工位上的「多组学顶刊修回 × Gloss 验收清单」

| 审稿人高频拷问 | 我给左窗 Agent 的精准指令 | 我在右窗 Gloss 画布里怎么一眼验收 |
|---|---|---|
| **跨多套 R 包统一改期刊双栏 + 色盲** | 「按双栏色盲规范批量编译视图，严查图例与数据块同步」 | 顶栏绿灯 **`数据锁定 · Δ=0.000pt`**，确认 `oncoPrint` 突变块同步且 KM 删失 `+` 未变形 |
| **在 `use_raster` 位图热图/弦图找异常病人** | 「解析反算 `HCC_P19` 与 `SPP1/CXCL9` 在光栅热图上的坐标并点亮」 | 单张位图热图上精准浮现行列橙色靶框，右栏列出跨图共享足迹 |
| **统计审稿人核查样本量与坐标截断** | 「跑四门控审计，核对生存队列人数并排查 `ylim`/断轴静默丢点」 | 盯紧顶栏**黄色丢行提示**排雷越界点，确认生存表按 `cohort_n` 核验 `VERIFIED` |
| **湿实验合作者不愿重写 `pheatmap` 脚本** | 「原样封装师姐的 `pheatmap`，读取她在双热图上插的批次质疑图钉」 | 双热图点击零串表，橙色图钉 `#1` 经病理 RIN 台账回炉证伪后自动翻绿 `✓` |
| **多模态散图串不成严谨因果链** | 「建跨角色归一语义图谱，把证实、证伪与未测假说都挂进穿透微件」 | 右栏微件同屏呈现 `SUPPORTS / REFUTES / UNMEASURED`，杜绝过度吹嘘未测空间距离 |
| **截止前夕补入新验证队列（`48 → 56` 例）** | 「把 `v1` 视图规范一键重放到 56 例 `v2` 晶核，导出单文件离线活图」 | 列顺序洗牌后聚光灯自动重定位，双击 `.gloss.html` 断网即可全链路交互复核 |

<details>
<summary>⚙ 幕后记录 · 修回六 56 例扩充队列无损重放与离线活图打包（技术读者按需展开）</summary>

```bash
# 1. 即使 48 -> 56 例重跑聚类导致列顺序洗牌，仍按实体键解析重定位光栅热图聚光灯
glt view replay c2_bulk240_raster_heatmap.gloss.view/reviewer2_spotlight/spec.json \
  --on c2_bulk240_raster_heatmap_v2.gloss --id reviewer2_spotlight_v2

# 2. 一键打包携带只读晶核、色盲视图、证伪账本、批注与穿透微件的单文件离线活图
glt export-living c4_tcell_myeloid_vert.gloss --project-dir showcase/output_hcc_story \
  -o showcase/output_hcc_story/CancerCell_Revision_HCC_Living_Unit.gloss.html
```

</details>
