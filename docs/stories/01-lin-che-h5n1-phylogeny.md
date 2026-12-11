# 一株跨物种病毒的七场硬仗：我是如何靠「左窗 Agent + 右窗 Gloss」把 16 张 H5N1 进化树送上顶刊的

### —— 一名病原基因组博三学生的第一视角溯源、改版与跨年重放手记

> 赶投 *Nature Communications* 的前两周，我手里攥着课题组 16 张高致病性禽流感 H5N1（Clade 2.3.4.4b）的系统发育与多环注释图——追踪这株病毒怎么从欧亚与北美野鸟一路跳进欧洲食肉动物、美国奶牛，最终在德州牧场工人身上测出奥司他韦敏感性骤降。  
>   
> 读完余光创老师团队发在 *iMeta* 的那篇论文（*ggtree: A serialized data object for visualization of a phylogenetic tree and annotation data*）那天深夜，我盯着桌面上十几个 `Fig3_fan_v9_final_AI修.pdf` 突然醒过味来：**进化树在 R 里明明是带着拓扑、支长、祖先节点和表型表的活对象，可一旦 `ggsave()` 成扁平图片，整棵树瞬间「失忆」，连 AI 都只能对着像素猜数。**  
> 这就是我把全套进化树装进 **Gloss 对象空间**——**左窗用大白话指挥 AI Agent 算与查，右窗在 Gloss 画布里亲手点枝条、插图钉、锁色阶、跨年重放**——一路打赢投稿七场硬仗的真实记录。

---

## 一、画进化树早就不难了，真正让人掉头发的是出图之后的四堵墙

我叫林澈，病原基因组与进化流行病学博三。到了 2026 年，让 AI Agent 替我写一段 `ggtree` + `ggtreeExtra` 代码画出一棵漂亮的多环扇形进化树，顶多只要三分钟。可越临近正式投稿，我越发现真正让人后背发凉的险情全发生在「图画出来之后」：

1. **组会当场被问住，死图点不出数**：导师拿激光笔往密集的树枝上一指，问某株人源毒株的奥司他韦 IC50 是多少、跟哪头奶牛聚在一支——我只能当着二十个人的面最小化 PPT、切回 RStudio 翻 CSV 表，再回 PDF 里眯着眼睛一行行找标签；
2. **多环进化树改色盲配色，险些酿成学术事故**：一棵多环树用 `ggnewscale` 叠了三套离散和连续色阶，外圈还有一圈固定天蓝色的测序深度柱。师兄图省事让大模型写脚本直接替换 SVG 颜色，结果**主图色块变了、右侧图例没变，连那圈代表测序深度的常量蓝柱都被染花了**——这种图要是投出去，直接就是数据造假嫌疑；
3. **局部放大或折叠支系，漏写一句图注就踩诚信红线**：为了看清哺乳动物溢出支，我们常用 `collapse()` 折起野鸟大支、用 `viewClade()` 局部放大。静态图上没有任何提示，写图注时极易忘掉视口外还藏着一半毒株，更怕手滑把包含 23 个内部祖先节点的 47 行总表错写成样本量 `n = 47`；
4. **返修补测新毒株，整棵树编号洗牌、排版推倒重来**：哨点医院刚补来 4 株 2025 年新测序毒株，重跑建树后 R 内部的整数 `node` 编号全部漂移，之前在矢量软件里精调半天的单栏字号、极坐标避让和支系高亮瞬间全部作废。

这一次，我彻底换了工作流：**左窗保持自然语言和 AI Agent 对话，右窗把所有 `ggtree` 产出一次封装进只读 `.gloss` 对象空间**。底层数据表、Newick 拓扑、色阶令牌和 R 源码被 SHA-256 死死锁住，而看数、批注、顶刊改版与跨年重放全在右窗透明完成。

![图 1 · 从「导出即失忆的扁平死进化树」到「左窗指挥 Agent ⇄ 右窗 Gloss 活进化树对象空间」](assets/h5n1/fig00_h5n1_paradigm.png)

> [!NOTE]
> 本文以第一视角科研手记呈现，但**文中全部 6 幅双视窗实景图的右侧（视窗 B）均由本地真实 R `ape` + `ggtree` + `ggtreeExtra` + `ggnewscale` + `aplot` + `gloss` 编译，并在 `gloss-tools` 实机浏览器中实拍捕获**。  
> **正文保持纯粹的人类第一视角叙事**；**核心定量证据收在对照表与提示卡**；**Agent 幕后执行的 R 代码与 `glt` 命令统一折叠在每幕末尾**，供技术读者按需展开复现。

---

## 第一幕 · 组会激光笔落下的三秒钟：点一下斜体毒株名，底层真值与源码全摊开

周五上午大组会，大屏正投着我的第一张主图——**24 株 H5N1（Clade 2.3.4.4b）跨物种溢出矩形进化树**，为了符合微生物期刊体例，全部毒株标签都开了 `parse = TRUE` 斜体渲染。

刚讲到第三句，导师周老师突然抬手，激光笔红点停在树中上部的红色叶节点上：「林澈，先别翻页。德州牧场工人结膜拭子分离出的那株 `A/human/TX/18/2024`，测出来的奥司他韦 IC50 到底是多少？比咱们这批野鸟基线高了多少倍？」

我没切 PPT，也没碰 RStudio，直接在副屏的左窗敲了一句大白话让 Agent 定位这株毒株，顺手在右窗的 **Gloss 画布** 上点了一下那行斜体标签。

不到两秒，大屏右窗的主图自动压暗了其余 23 条树枝，唯独把 **`A/human/TX/18/2024`** 极其醒目地点亮；右侧「检视」栏瞬间把这株病毒在原始表里的全部家底摊得清清楚楚：**`host = Human`、`oseltamivir_ic50_nM = 14.8`、`pb2_627 = K (Mammal)`、`na_275 = Y (H275Y)`、`collection_date = 2024-03-28`**。左窗的 Agent 同步报出组内对照：全树 16 株野鸟的 IC50 中位数只有 `0.72 nM`，这株人源株足足翻了 **20.6 倍**！

周老师满意地点点头：「数据很硬。接着看耐药分布。」我心里长舒一口气——哪怕标签套了复杂的斜体公式，Gloss 照样能把视觉图元分毫不差地连回原始表第 18 行。

![图 2 · 第一幕双视窗实景：左窗组会现场呼叫定位，右窗 Gloss 在斜体进化树上精准点亮 A/human/TX/18/2024 并摊开 IC50 真值与内嵌源码](assets/h5n1/scene01_group_meeting_locate.png)

> [!IMPORTANT]
> **第一幕核实的硬事实（直接来自只读 `.gloss` 原始表）**
> - **靶标毒株 `A/human/TX/18/2024`**：`IC50 = 14.80 nM`（16 株野鸟基线中位数 `0.72 nM`，偏离 **20.6×**），紧邻美国奶牛分支，同时携带哺乳动物适应突变 **`PB2-E627K`** 与经典神经氨酸酶耐药位点 **`NA-H275Y`**。
> - **斜体与树枝寻址零断连**：即便启用 `geom_tiplab(parse = TRUE)` 斜体语法与 `StatTree` 图层变换，每个叶点、树枝与文字依然保留精确行血缘，顶栏全程显示 **`数据锁定 · Δ=0.0pt`**。

<details>
<summary>⚙ 幕后记录 · 第一幕 R 端捕获与 Agent 执行命令（技术读者按需展开）</summary>

```r
# R 端单次绘制零重跑封装为只读 .gloss 对象（Plotmath AST 自动剥离配准斜体标签）
p1 <- ggtree(tr_v1, size = 0.65, color = "#334155") %<+% meta_v1 +
  geom_tippoint(aes(color = host), size = 2.8) +
  geom_tiplab(aes(label = italic_lbl), parse = TRUE, size = 3.0, offset = 0.0007) +
  geom_treescale(x = 0.001, y = 2.2, width = 0.005, fontsize = 3.0) +
  scale_color_manual(values = host_cols, name = "Host Species")

gl_asset_bundle(gloss(p1, sources = "fig1_h5n1_rect_tree.R", width = 8.4, height = 5.8),
                path = "h1_h5n1_rect_tree.gloss")
```

- **Agent 执行链路**：`glt focus locate h1_h5n1_rect_tree.gloss --entities A/human/TX/18/2024` 定位树节点 `#18`；`glt query h1_h5n1_rect_tree.gloss --kind table --table raw` 计算野鸟基线倍数；`glt view compile` 派生非破坏聚光灯视图。

</details>

---

## 第二幕 · 树与表型三联拼图（`aplot`）：拖个虚线框插枚图钉 `#1`，跨三面板穿透破案

下午回到工位，我按导师的建议把进化树、奥司他韦 IC50 水平柱状图和 `PB2_627 / NA_275` 突变热图用 `aplot` 对齐拼成了 **三联复合图**。

看着中间面板最顶上那三根冲过 `10 nM` 红色警戒线的长柱子，我既懒得去核对行顺序，也不想在聊天框里费劲比划「中间那栏最上面三根柱子」。我直接在右窗 Gloss 画布上按住鼠标**拖出一个虚线框套住这三根长柱，顺手插下 图钉 `#1`**：「这三根超过 10 nM 的柱子对应哪几株？它们在左图进化树里聚在同一支吗，右图突变位点有什么共性？」

切回左窗喊了一声 Agent，不到半分钟，右窗的橙色图钉 `#1` 自动翻绿变成 **`✓`**，右栏「批注」卡片里直接跳出了跨三面板对账单：

| 框选命中的高耐药毒株 | 宿主与采样地 | 中面板 `IC50 (nM)` | 左面板系统发育位置 | 右面板关键氨基酸组合 |
|---|---|---|---|---|
| **`A/human/TX/18/2024`** | 人类 · 美国德州 | **`14.80 nM`** | 美国奶牛—人单系溢出亚支 | **`PB2-627K` + `NA-275Y`** |
| **`A/cattle/TX/12/2024`** | 奶牛 · 美国德州 | **`12.90 nM`** | 美国奶牛—人单系溢出亚支 | **`PB2-627K`** + `NA-275H` |
| **`A/cattle/KS/14/2024`** | 奶牛 · 美国堪萨斯 | **`11.40 nM`** | 美国奶牛—人单系溢出亚支 | **`PB2-627K`** + `NA-275H` |

这一下把整篇论文第一部分的逻辑链条彻底钉死了：**跨物种进入奶牛支系时已普遍伴随 `PB2-E627K` 适应与约 10 倍的基础敏感性下降，而在感染人类宿主后叠加 `NA-H275Y`，把耐药峰值推到了 `14.8 nM`！**

![图 3 · 第二幕双视窗实景：在 aplot 三联拼图的耐药长柱上拖框落下批注图钉 #1，Agent 自动分治三面板并翻绿回复跨面板进化与突变共性](assets/h5n1/scene02_aplot_region_pin.png)

<details>
<summary>⚙ 幕后记录 · 第二幕 aplot 复合容器自动分治与空间批注（技术读者按需展开）</summary>

```r
# aplot 虽挂有 class = c("aplot", "ggplot")，gloss 内核自动识破复合容器并提取左/中/右三面板全部子表
p2_comp <- p_ic50 %>% aplot::insert_left(p_tr_base, width = 1.65) %>% aplot::insert_right(p_mut, width = 0.48)
gl_asset_bundle(gloss(p2_comp, sources = "fig2_tree_ic50_aplot.R", width = 9.2, height = 5.8),
                path = "h2_tree_ic50_aplot.gloss")
```

- **Gloss 联动**：虚线框选区与图钉 `#1` 写入 `.gloss.work/comments.json`（只读 `.gloss/` 零改动）；Agent 调用 `glt comment list --status open` 与 `glt focus decode --box 355,38,495,128` 穿透 `p1_raw / p2_raw / p3_raw`，经 `glt comment reply --resolve` 热刷新画布。

</details>

---

## 第三 & 四幕 · 险些翻车的色盲单栏改版：Fidelity Gate 死守图例双射，外圈常量蓝柱一像素不许变

周六深夜十点半，轮到全篇最难啃的颜值担当——**Figure 3 极坐标扇形多环进化树（`h3_polar_multiring.gloss`）**。这张图用 `ggtreeExtra::geom_fruit()` 加 `ggnewscale` 叠了整整四层视觉信息：
1. **树叶圆点**：宿主四分类离散颜色；
2. **内环色块**：`PB2-627` 突变离散填充色（由 `ggnewscale` 开启第二套 `fill` 标度）；
3. **中环色块**：`IC50 (nM)` 连续渐变填充色（第三套 `fill` 标度）；
4. **外圈柱状图**：测序覆盖深度，没有绑定任何色标，写死了**固定天蓝色 `#3B82F6`**。

*Nature Communications* 投稿指南明确要求所有主图必须改成 **色盲友好配色（`colorblind-safe`）并适配单栏宽度**。上个月同门师兄就是栽在这类图上：他让普通 AI 写了个 SVG 替换脚本改色，结果中环数据换成了色盲色，右侧连续色带图例却忘了换，外圈那 24 根代表测序深度的天蓝柱子也被通配符误染成了黄绿色——直到二审被审稿人抓出「图例与图面颜色完全对不上」，险些撤稿重投。

为了验证 Gloss 到底能不能守住这条红线，我特意先把一份模拟手改坏的错误 SVG 丢给左窗 Agent 试探门禁。**不到一秒，Gloss 的数学保真门禁（Fidelity Gate）当场亮红灯报错 `FAIL`！** 清清楚楚拦下两条致命违规：`guide_data_color_desync`（数据变色而图例未同步）和 `unmapped_mark_recolored`（未绑定色标的常量蓝柱被非法改色）。

确认护栏真能「咬人」后，我才放心地让 Agent 用语义视图编译器正式生成 **`natcomm_single_cb`** 视图。右窗一切换过去，我盯着屏幕看了足足半分钟——**太干净了**：
- **三套色阶各归其位、图例 100% 联动**：树叶宿主点与内环 `PB2-627` 自动错位轮转 `Okabe-Ito` 色盲安全色板（绝不撞色），中环 `IC50` 色块与右侧连续 `colorbar` 图例同步切为 `Cividis`；
- **外圈常量天蓝柱与比例尺纹丝未动**：24 根 `#3B82F6` 测序深度柱因为没有标度令牌，被严格保护、零触碰；比例尺与环刻度处于 `geometry_locked` 锁定态，绝不会被避让算法挪歪；
- **极坐标标签沿射线平滑推开**：密集处的毒株标签严格沿着各自极角射线向外微推避让，原本的放射旋转角保留得严丝合缝，顶栏稳稳亮着绿灯 **`数据锁定 · Δ=0.0pt`**。

![图 4 · 第三与第四幕双视窗实景：多环 ggnewscale 极坐标树一键编译为色盲安全单栏视图，三套色阶与图例原子同步、外圈常量天蓝深度柱零误伤](assets/h5n1/scene03_ggnewscale_cb_safe.png)

> [!TIP]
> **为什么再也不敢进 Illustrator 或用普通脚本硬改多环进化树？**
> - 普通 SVG 不知道哪个矩形属于哪套 `ggnewscale`，也不知道哪根柱子是「无标度常量色」；
> - **Gloss 把每个图元绑定到精确的色阶令牌（如 `S4_fill_ggnewscale_2::K (Mammal)`）**，换色时主图与图例原子联动，且任何坐标漂移或图例脱节都会被 Fidelity Gate 当场阻断。

<details>
<summary>⚙ 幕后记录 · 第三与第四幕多色阶令牌编译与数学保真门禁（技术读者按需展开）</summary>

```bash
# 1. 独立验证手改错误 SVG -> 当场触发 guide_data_color_desync 与 unmapped_mark_recolored 阻断
glt view verify h3_polar_multiring.gloss tmp_bad_manual.svg

# 2. 按通道族令牌安全编译色盲单栏视图 + 极坐标射线 OBB 碰撞避让 + MRCA 支系聚光灯
glt view compile h3_polar_multiring.gloss --id natcomm_single_cb --profile colorblind-safe
```

- **保真回执**：写入 `h3_polar_multiring.gloss.view/natcomm_single_cb/`，原核 `.gloss/` SHA-256 哈希零变化，全部数据图元仿射残差 `max_affine_residual_pt = 0.000 pt`。

</details>

---

## 第五幕 · `viewClade` 局部放大触发顶栏黄灯：投稿前替我挡住一次「隐匿半数毒株」的大雷

周日下午，我用 `ggtree::viewClade()` 把北美野鸟与哺乳动物溢出支局部放大，做成了正文附图 **Figure 4（`h4_viewclade_mammal.gloss`）**。

图刚在右窗加载出来，我一眼就看到顶栏的绿色盾牌变成了醒目的**黄色提醒胶囊：`丢行提示 · 12 项`**！我心头一紧，点开盾牌弹出「数据可信度与展示说明」卡片——上面明明白白写着 **`VIEWPORT_CLIP_WARNING`**：全树共有 24 株病毒，但 `viewClade()` 生成的视口裁切框把另外 **12 株欧亚与太平洋迁徙路线野鸟株**完全裁到了画布外面！

我惊出一身冷汗：刚才写 Figure 4 图注草稿时，我顺手复制了主图那句 *“Phylogenetic relationships of Clade 2.3.4.4b isolates (n = 24)”*——要是没这盏黄灯提醒，审稿人一数图上只有 12 个叶节点，轻则质疑图文严重不符，重则怀疑我们选择性隐匿阴性对照毒株！

我立刻把图注改成 *“Zoomed clade view showing 12 North American & mammal-associated isolates out of the full 24-isolate phylogeny”*，又顺口让左窗 Agent 帮我把全套进化树的三笔容易混淆的「样本账」一次性算清：

| 进化树常见操作 | 静态死图上的风险 | Gloss 自动算清的透明账本 |
|---|---|---|
| **全树样本量对账（`n = 24`）** | 进化树底表含 23 个内部祖先节点（共 47 行），普通统计极易误报成 `n = 47` | 自动按 `isTip == TRUE` 隔离终端叶节点与内部祖先节点，精准核准 **`n = 24`（VERIFIED）** |
| **`collapse()` 折叠无关大支系** | 17 株野鸟被折进一个灰色三角形，容易被丢点检测误判为缺失报错 | 识别为有意的结构折叠（`n_collapsed = 17` · `INFO`），不报假警，且点三角形可查全部成员 |
| **`viewClade()` 局部视口放大** | 视口框外 12 株毒株无声消失，极易漏写图注说明 | 顶栏亮黄灯 **`VIEWPORT_CLIP_WARNING`**，督促在图注如实披露展示范围 |

![图 5 · 第五幕双视窗实景：viewClade 局部放大图在右窗顶栏自动亮起黄色提示，点开盾牌清楚披露 12/24 株野鸟落在视口框外](assets/h5n1/scene04_viewclade_clip_alert.png)

<details>
<summary>⚙ 幕后记录 · 第五幕视口裁切审计与叶节点样本量核验（技术读者按需展开）</summary>

```bash
# Gate B 自动检测完全落在 <clipPath> 视口框外的叶节点，Gate C 仅针对终端叶节点核对正文声明
glt audit h4_viewclade_mammal.gloss
glt audit h1_h5n1_rect_tree.gloss --claim '{"id":"c_tips","table":"raw","op":"nrow","expected":24}'
```

</details>

---

## 第六幕 · 跨洋发给合作者的离线画布：WHO 斜杠毒株名零碎裂，回炉原表当场证伪「德州批次假象」

周一早上，我把多环进化树打成单个离线网页发给了美国德州的兽医流行病学合作者 **Dr. Morales**。她电脑上没装 R 也没配任何环境，直接用浏览器双击打开就能点查每一株病毒：
- 点中 **`A/human/TX/18/2024`** 时，因为画布专门做了**病原体斜杠命名保护**，这串带四个 `/` 的 WHO 标准毒株名被当作完整原子实体精确高亮（绝不会被误拆成 `A`、`TX`、`2024` 把全图染花）；
- 看完数据后，Dr. Morales 直接在哺乳动物支系旁插下一枚 **图钉 `#1`** 传回给我，提了一个直击命门的质疑：**「高 IC50 的奶牛和人源株都集中在 2024 春季暴发期，会不会只是德州兽医实验室单批次药敏检测（`TX_VetLab_B3`）系统性偏高，而不是哺乳动物支系真正的进化信号？」**

我让左窗 Agent 读取她的图钉 `#1`，调出本地三家参考实验室的药敏质控台账和 2024 *Nature* 奶牛 H5N1 溢出文献，直接回到硬数据里跑确定性证伪核验。两分钟后，图钉 `#1` 翻绿解决，右窗「微件」栏里还自动长出了一块 **「哺乳动物支系 vs 实验室批次核验卡」**：

1. **证伪「德州单批次偏移假说」（`HYP-LAB-BATCH` → `REFUTES`）**：哺乳动物适应支系的 8 株毒株横跨 **德州（3 株）、USDA Ames 国家参考实验室（3 株）与欧洲参考实验室（2 株）** 三家独立机构，全部测出 `6.2 ~ 14.8 nM` 的敏感性下降；更重要的是，**德州实验室同一批次 `TX_VetLab_B3` 同步测定的 4 株野鸟对照株，IC50 全在 `0.74 ~ 0.84 nM` 基线内**！批次假象被彻底推翻，并作为阴性排除证据永久保存在账本里；
2. **证实「`PB2-E627K` 单系群协同富集」（`HYP-PB2-MAMMAL-CLADE` → `SUPPORTS`）**：该单系支系 IC50 中位数高出野鸟基线 **12.4 倍**；
3. **诚实标出未测边界（`HYP-AIRBORNE-FERRET` → `UNMEASURED`）**：关于该支系是否已具备雪貂呼吸道飞沫传播能力，当前数据集未做动物攻毒实验，系统诚实打上 `UNMEASURED` 标签，提醒我在论文 Discussion 里严谨界定局限性。

![图 6 · 第六幕双视窗实景：回炉三家实验室底层质控数据当场证伪「德州批次偏移假说（REFUTES）」，右栏自动挂载批次对照与聚光灯互动微件](assets/h5n1/scene05_morales_batch_refute.png)

<details>
<summary>⚙ 幕后记录 · 第六幕三结局回炉证伪账本与定制交互微件持久化（技术读者按需展开）</summary>

```bash
# 1. 确定性回炉核查批次共分离 -> match fraction = 0.38, 同批野鸟中位数 0.80 nM -> REFUTES
glt work add-hypothesis h3_polar_multiring.gloss --id HYP-LAB-BATCH \
  --statement "高 IC50 是德州实验室 TX_VetLab_B3 单批次检测偏移" \
  --check '{"method":"batch_confounder_check","table_id":"raw","entity_column":"label","confounder_column":"assay_lab_batch","suspected_value":"TX_VetLab_B3","outcome_column":"oseltamivir_ic50_nM"}'

# 2. 持久化零外部依赖的批次核验微件至对象空间，并回复解决合作者批注 #1
glt artifact put h3_polar_multiring.gloss --id mammal-clade-ic50-comparator --kind widget --slot dock --file comparator.html
glt comment reply h3_polar_multiring.gloss --id C1 --resolve --link-artifact mammal-clade-ic50-comparator
```

</details>

---

## 第七幕 · 2025 年补来 4 株加州新毒株、节点号全变了：凭 MRCA 支系锁一键重放，交出 6.33 MB 活档案

就在准备按下投稿按钮的前三天，监测哨点紧急传回了 **4 株 2025 年 1 月新分离的加州奶牛、牧场猫与人源毒株**（`A/cattle/CA/02/2025`、`A/human/CA/01/2025` 等）。总样本从 **24 株扩充到了 28 株**。

重跑建树生成 `h5_polar_multiring_v2.gloss` 的那一刻，以往最让我头皮发麻的事情发生了：因为树里插进了 4 片新叶子，**R 内部给所有祖先分支分配的整数 `node` 编号全部洗牌漂移**！换作以前，我在 Illustrator 里调好的所有色板、字号、极坐标标签避让和哺乳动物支系高亮全得推倒重做一整晚。

但在 Gloss 里，我只对左窗的 Agent 说了一句话：**「把 `v1` 调好的 `natcomm_single_cb` 视图规范，直接重放到 28 株的新树 `v2` 上，再把两代树并排钉上舞台让我核对。」**

三秒钟后，右窗舞台左右并排展开了 **24 株旧树（左）与 28 株新树（右）**，底部还滑出了串联全课题 5 张图的**全域拓扑图谱抽屉**：
- 虽然整数节点号全变了，但 Gloss 记的不是脆弱的数字行号，而是 **`A/human/TX/18/2024` 与 `A/mink/ES/04/2023` 的最近公共祖先（MRCA 拓扑锚点）**——它在新树里自动重新锁定了扩展为 12 株的哺乳动物适应支系，把 4 株 2025 加州新毒株稳稳收进聚光灯下！
- 全套三色阶色盲配色、外圈常量天蓝柱保护与极坐标防重叠排版一次性 **`PASS`（`Δ = 0.000 pt`）**。

最后，我点下右上角「导出」，把 5 张进化树晶核、Newick 拓扑、色盲单栏视图、证伪与证实的假说账本、Dr. Morales 的问答批注和批次核验微件，一键打包成了一个 **6.33 MB 的单文件离线交互活图 `h3_polar_multiring.gloss.html`**，随 *Nature Communications* 投稿系统作为交互式补充材料一并提交。

![图 7 · 第七幕双视窗实景：24 株旧树 v1 与 2025 扩充 28 株新树 v2 并排钉上舞台，凭 MRCA 支系锁无损重放全部色盲排版与聚光灯，底部展开 5 图全域拓扑抽屉](assets/h5n1/scene06_v2_mrca_replay_living.png)

### 我贴在工位上的「AI + Gloss 进化树科研防翻车清单」

| 进化树高频痛点 | 我给左窗 Agent 的一句话指令 | 我在右窗 Gloss 画布里怎么一眼验收 |
|---|---|---|
| **组会/审稿追问单株毒株家底** | 「定位这株斜体毒株，算它相对野鸟基线的倍数」 | 主图聚光灯点亮目标树枝，右栏「检视」直接核对原始表行与内嵌 R 源码 |
| **树 + 表型拼图（`aplot` / `facet_plot`）** | 「我在耐药长柱上拖框插了图钉 `#1`，查它们在左图的支系共性」 | 看橙色图钉 `#1` 自动翻绿 `✓`，跨三面板同步高亮同一批毒株 |
| **多环 `ggnewscale` 改顶刊色盲单栏版** | 「按通道族令牌编译色盲安全单栏版，锁死比例尺和外圈常量柱」 | 顶栏绿灯 **`数据锁定 · Δ=0.0pt`**，核对多套图例同步且无标度常量柱未变色 |
| **`collapse` 折叠与 `viewClade` 局部放大** | 「跑全量审计，区分折叠支系与视口外裁切，核对正文 `n = 24`」 | 盯紧顶栏**黄色裁切提示**补齐图注说明，确认样本数仅统计 `isTip == TRUE` |
| **合作者怀疑采样/实验室批次假象** | 「读取合作者图钉，回炉三中心质控表做批次共分离证伪并挂微件」 | 右栏微件直接查看三实验室对照表，阴性排除分支以 `REFUTES` 永久留档 |
| **补测新毒株导致整棵树节点号漂移** | 「用 MRCA 支系锚点把 v1 视图规范重放到 28 株新树 v2 上并导出离线活图」 | **v1 ∥ v2 双图并排舞台**一眼确认新株入支与配色复现，双击 `.gloss.html` 离线复核 |

<details>
<summary>⚙ 幕后记录 · 第七幕跨版本 MRCA 抗漂移重放与单文件离线打包（技术读者按需展开）</summary>

```bash
# 1. 即使 24 -> 28 株重跑建树导致内部整数 node 全漂移，仍凭 mrca_entities 自动重解析目标支系
glt view replay h3_polar_multiring.gloss.view/natcomm_single_cb/spec.json \
  --on h5_polar_multiring_v2.gloss --id natcomm_single_cb_v2

# 2. 打包携带全部源图、视图、证伪账本、批注与定制微件的零后台离线活图 (6.33 MB)
glt export-living h3_polar_multiring.gloss --project-dir showcase/output_h5n1_story \
  -o showcase/output_h5n1_story/h3_polar_multiring.gloss.html
```

</details>
