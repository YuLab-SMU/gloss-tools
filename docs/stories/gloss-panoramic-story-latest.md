# 当整间实验室用上最新版 Gloss：七大科研场景全景综合实录

> **从零代码研二新手、跨生态计算主力、AI 虚拟筛选到挑剔博导的高铁断网终审——一卷读透 `gloss` × `gloss-tools`（2026 最新版）全生命周期**  
> **文档说明**：本文整合梳理了仓库内全部 **7 篇场景推演故事**（含 `showcase/output_natmed/` 中的林小满组会前夜与七日学习手记、56 家咖啡店零门槛入门、CellGemma 虚拟药筛、林澈 H5N1 进化树、林博士 *Cancer Cell* 多组学大修，以及周明远教授红队毒舌体检与全面根治升级），全部 **8 幅配图均基于最新重构版 `gloss-tools` 画布与引擎实机实跑、逐像素校验捕获**。

---

## 序章：为什么把七个推演故事合为一卷？——Gloss 全景场景谱系总梳理

过去数月里，我们围绕「**核必须窄、硬、稳定、零猜测（只读 `.gloss/`）；出口必须宽、活、诚实、零门槛审阅（`.gloss.view/` + `.gloss.work/` + `.gloss-project.json` + `.gloss.html`）**」这一条核心架构法则，从 5 类截然不同的真实用户视角出发，先后实跑并沉淀了 **7 个端到端场景推演故事**。

它们不是彼此割裂的功能演示，而是精准对应科研生产链上的 **七个真实断裂带**：从「外行看懂 AI 画的图」，到「新手零代码真正学会生信」，到「AI 虚拟大模型与湿实验对撞证伪」，到「进化树与肿瘤多组学跨生态顶刊改版与跨年重放」，最后被「53 岁批评立场的博导/顶刊审稿人」用 30 分钟实机挑刺彻底打穿，倒逼出今天这套**离线包瘦身 85%+、默认审阅态清爽开箱、搜索零失焦、带全彩卷帘对比与 `~1.5 KB` 离线批注回执闭环的最新版 Gloss**。

![图 1 · 最新版 Gloss × Gloss-Tools 全景架构与七大场景推演总图](assets/panoramic/fig00_latest_gloss_panorama.png)

### 全仓库七大场景推演故事全景一览表

| 编号 | 原推演故事与人物 | 对应真实资产位置 | 核心科研/业务危机 | 沉淀到最新版 `gloss` 的核心能力 | 最新版离线包体积（实测） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **场景 1** | **《56 家精品咖啡店的半价促销悬案》**<br/>（零门槛通用经营复盘） | `showcase/output/`<br/>（7 颗晶核） | 半价促销 4 店暴跌、`ylim` 悄悄吞掉 2 家冠军店、例会拍脑袋甩锅冷链仓、汇报稿把 `n=48` 写成 `50` | 10 秒看懂 `OOB X-Ray` 防丢点、真数据证伪（`REFUTES`）、跨热图抓真凶、汇报文案定量对账 | 单图 / 全集均 `< 1 MB` |
| **场景 2** | **《当湿实验研究生不再「盲信」AI 的生信图》**<br/>（林小满 · 神经免疫研二 · 组会前夜 40 分钟） | `showcase/output_natmed/`<br/>`wetlab_student_gloss_story.docx` | 脑肿瘤图惊现 `female pregnancy`、胚胎与胶质瘤同亮缺氧通路险酿误读、256 层白边压垮 Illustrator | 图面插图钉直问、底表辟谣与 Jaccard 5.9% 证伪、非破坏性中文阅读译层、5 图语义图谱、30 秒白边零鬼影原位精修 | 5 图全集 **`5.06 MB → 820 KB`**（-83.8%），单图 **`601 KB`** |
| **场景 3** | **《AI 时代，我如何在 Gloss 里七天真正学懂 clusterProfiler》**<br/>（林小满 · 神经免疫研二 · 零代码学习者） | `showcase/output_natmed/`<br/>`lin_xiaoman_learning_clusterprofiler_diary.docx` | Agent 静默吞掉 `TREM2 / CD71 / CD304`、不设 `universe` 算出一堆脑本底、硬切阈值埋没 Seahorse 线粒体信号 | 顶栏筛选提示抓漏斗、双图并排秒懂参数效应、现场合成「ORA 滑块 × GSEA」互动教具（`NES=-3.53`）、零 RStudio 审校源码 | 单图 **`~600 KB`**，学习档案永久可复核 |
| **场景 4** | **《耐药甲状腺癌 CellGemma 虚拟药筛 × 四重机制裁决》**<br/>（转化医学 · 跨平台 AI 模型裂变） | `showcase/output_cellgemma/`<br/>（4 颗父子血缘晶核） | 虚拟药筛给地塞米松和曲美替尼都打高分，若轻信 AI 预测将把湿实验带进死胡同 | 打通 Colab MCP `google/cellgemma-e4b` 与真实 `clusterProfiler` + GPSAdb 湿实验对撞；严格隔离 `in_silico_model` 与实测证据 | 4 图全集 **`746 KB`**，单图 **`541 KB`** |
| **场景 5** | **《24→28 株 H5N1 进化树破案、顶刊改版与跨年重放》**<br/>（林澈 · 病原基因组博三 · *Nat Comm*） | `docs/stories/01-lin-che-h5n1-phylogeny.md`<br/>`showcase/output_h5n1_story/` | `parse=TRUE` 斜体难寻址、`ggnewscale` 换色漏图例、`viewClade` 隐形截掉半棵树、补新毒株节点编号全漂移 | `StatTree*` 血缘恢复、多色阶原子联动、`viewClade` 12/24 黄灯披露、剔除内部节点核准 `n=24`、凭 `clade_sha256` 跨年无损重放 | 5 图全集 **`6.00 MB → 896 KB`**（-85.1%），单图 **`583 KB`** |
| **场景 6** | **《*Cancer Cell* 十四天肝癌多组学修回夜战》**<br/>（林博士 · 肿瘤计算博四 · 一审大修） | `docs/stories/02-dr-lin-hcc-multiomics-revision.md`<br/>`showcase/output_hcc_story/` | 8 大 R 生态混战：`oncoPrint` 复合块、240 基因光栅图、KM 删失 `+` 号、合作者 `pheatmap`、截稿前扩充 8 例队列 | 132 块突变原子改色盲版、光栅图解析坐标聚光灯、死保 19 枚删失 `+` 与 `cohort_n=48`、跨 7 图证据网锁死 `HCC_P19`、48→56 秒级重放 | 8 图全集 **`17.97 MB → 2.34 MB`**（-87.0%），单图 **`628 KB`** |
| **场景 7** | **《周明远教授 30 分钟红队毒舌体检 → 最新版全面根治》**<br/>（53 岁肿瘤免疫博导 · 顶刊资深审稿人） | `docs/stories/03-prof-zhou-gloss-redteam-critique.md`<br/>`docs/ux-redesign-plan.md` | 18 MB 巨包发不出、搜索敲 1 字就失焦、`built_layer*` 裸奔、满屏架构黑话、窄屏双图变邮票、绿盾牌像伪科学背书 | **全面催生最新版**：离线默认**审阅模式**、一等版本胶囊 + **`⇆ 对比原图` 全彩卷帘**、表格零失焦净化、谦逊 **`绘图未篡改`** 边界声明、**`~1.5 KB` 离线批注回执导出 + `glt comment import`** | 2 条审阅批注回执仅 **`1.6 KB`**（无须重传网页） |

> [!IMPORTANT]
> **接下来这 72 小时**：我们不再按零散工具罗列功能，而是把上述七个故事里的**全部关键人物、真实科研冲突与最新版 Gloss 能力**，收束进周明远教授课题组一次真实的「组会前夜 + 顶刊大修 + 高铁断网终审」72 小时联合攻坚实录。正文保持零 JSON 干扰的现场叙事，技术复现命令统一收纳在每幕末尾的 **`⚙ 幕后记录`** 卡片中。

---

## 第一幕（Day 1 · 18:05）· 湿实验新手不再「盲信」AI：林小满抓漏斗、辟谣妊娠通路、挡住缺氧误读

周三傍晚 18:05，神经免疫研二学生**林小满**盯着刚让 AI Agent 跑完的 5 张 *Nature Medicine* 2024 脑巨噬细胞与胶质瘤富集图，手心直冒汗。

半个月前，她还是个只会养细胞、做流式，把差异基因表丢给 AI 吐出几张静态 PNG 就敢往组会 PPT 里贴的新手。但上回导师那句「**AI 画图只要三分钟，但你不能当吐啥信啥的外行**」，连同这七天里用 Gloss 逐一踩过的生信深坑，彻底改变了她的习惯——她早就摸清了实验室老手都容易栽跟头的四道隐形陷阱（就像教学入门案例《56 家咖啡店促销悬案》里，脚本写死 `ylim` 悄悄截掉两家冠军店、静态图却一声不吭一样）：

1. **漏斗静默丢基因**：测序表里混着人源全大写 `TREM2` 和流式蛋白俗称 `CD71`、`CD304`，静态 PNG 根本不会告诉你 R 在转换 ID 时把它们悄悄吞掉了；
2. **默认背景集制造假阳性**：测小鼠大脑皮层如果不设 `universe = cortex_universe`，算出来满屏都是「你测的是个脑子」的突触本底，把真正的小胶质病变埋得严严实实；
3. **一刀切硬阈值埋没温和通路**：上周 Seahorse 测到线粒体耗氧明显下降，按惯例切 `|log2FC| > 1` 跑 ORA 居然连条氧化磷酸化都没有——直到把阈值滑块往左拖到 `0.35`（或改跑不切阈值的 `gseGO`，`NES = -3.53`），45 个全员温和下调（`-0.32 ~ -0.68`）的呼吸链基因才成片现形；
4. **同名通路藏着完全相反的生物学真相**：此刻摊在她右窗的最新版 Gloss 画布里，主图（`nm2_comparecluster_gobp.gloss`）的顶栏正亮着一枚清晰的琥珀色 **`筛选提示 · 464→20`**，胶质瘤一列赫然躺着 **`female pregnancy`（女性妊娠）**，而胚胎小胶质和胶质瘤两列同时亮起了 **`response to hypoxia`（缺氧反应）**！

换作以前，她得在聊天框里费劲形容「最右边那一列倒数第四个蓝点」。现在，她在右窗图框顶栏顺手切到 **`色盲友好版`**，点中气泡与枢纽基因 `VEGFA`，插下空间图钉，切回左窗只发了一句大白话。两分钟后，AI 顺着只读原表核查完毕，替她挡住了明天组会上最致命的一次翻车：

> [!TIP]
> **本幕底表核查结论（来自不可篡改的 `.gloss/` 原始基因表）**
> - **辟谣 `female pregnancy`**：并非样本混入胎盘污染！命中的 6 个基因（`VEGFA`、`ADM`、`SPP1`、`TGFB1`、`MMP9`、`SLC2A1`）清一色是胶质瘤促血管生成核心基因；真实顶刊 *Cell Reports* 2024（PMC11808824）已证实胎盘巨噬细胞与胎脑小胶质同源卵黄囊，共享促血管与基质重塑程序。
> - **证伪「肿瘤重激活胚胎缺氧程序」（`HYP-SAME-HYPOXIA → REFUTES`）**：虽然两组都亮起同名通路 `GO:0001666`，右窗挂出的「同名缺氧通路基因拆解器」一眼摊开底牌——胚胎特异 10 基因走生理糖酵解与铁摄取（`TFRC/CD71`、`HK2`、`EGLN3`），胶质瘤 6 基因走病理促血管与免疫抑制（`VEGFA`、`ADM`、`TGFB1`、`ANGPTL4`），17 个基因仅重合 1 个 `SLC2A1`（**Jaccard 相似度仅 `5.9%`**）！
> - **看懂 `筛选提示 · 464→20`**：全量共有 464 条显著富集结果，图面按每组 Top 5 截断展示 20 条，非数据丢失，方法学写明截断口径即可。

![图 2 · 第一幕双视窗实景：林小满在最新版 Gloss 画布中切换一等「色盲友好版」胶囊、核查 464→20 筛选提示并通过右侧拆解微件一眼证伪缺氧同源假说（Jaccard 仅 5.9%）](assets/panoramic/fig01_act1_natmed_latest_funnel_and_hypoxia.png)

<details>
<summary>⚙ 幕后记录 · 第一幕执行的审计查询与认识论证伪（技术读者参考）</summary>

```bash
# 1. 核查数据漏斗与截断口径（只读源晶核零写入）
glt audit showcase/output_natmed/nm2_comparecluster_gobp.gloss
# 2. 按通路精准抽取不可篡改的原始富集基因行
glt query showcase/output_natmed/nm2_comparecluster_gobp.gloss --kind table --table raw --search "GO:0001666"
# 3. 将反面证伪分支结构化记入旁侧 .gloss.work/（防止团队后续再踩坑）
glt record-hypothesis showcase/output_natmed/nm2_comparecluster_gobp.gloss \
  --id HYP-SAME-HYPOXIA --status refutes --summary "Fetal vs GBM hypoxia Jaccard = 5.9% (only SLC2A1 shared)"
```

- **最新版画布升级**：旧版晦涩的 `Δ=0.000pt` 报警与深埋三级菜单的视图切换已彻底重构——顶栏直接展示平实中文 **`筛选提示 · 464→20`**，图框右上角直接置顶 **`原图 / 色盲友好版 / ⇆ 对比原图`** 一等胶囊，底部工具条配齐 **`批注 / 框选 / 标注`** 中文图文按钮。

</details>

---

## 第二幕（Day 1 · 18:28）· 审阅与编辑一分为二：双图联动 `VEGFA`、中文阅读译层与 30 秒零鬼影精修

理顺了单张富集图，林小满需要立刻敲定下周的湿实验验证靶点，并把师姐最头疼的基因-通路网络图（`nm3_gbm_cnetplot.gloss`）修整干净。

以前一提给 R 画的 `cnetplot` 修图，整个实验室都发怵——长通路名撞成一团，拖进 Adobe Illustrator 才发现 `geom_text_repel` 为了加白边，在每个字底下悄悄克隆了 16 层白色重影（16 个标签背后堆了 **256 层隐藏白字**，七日学习那张大图更是高达 **544 层**），鼠标一拖就是一坨白糊糊的鬼影，还生怕手抖把数据节点拖歪半毫米。

在**最新版 Gloss** 里，整件事拆成了极其清爽的「**看图查数**」与「**原位精修**」两段心流：

1. **双图并排跨模态互证**：小满在底部对象条给 `nm5_spatial_citeseq_heatmap` 点了一下 `+`，把基因-通路网络图与 19×11 空间蛋白热图并排钉在同一个舞台上，然后轻点共享枢纽基因 **`VEGFA`**。左图网络里 `VEGFA` 节点与多条血管生成连线瞬间高亮，右图空间热图整条 `VEGFA` 行同步亮起（胶质瘤坏死区 `+3.4`、缺氧区 `+2.8`，胚胎对照区 `-0.9`），右侧「数据检视」栏顺手列出跨图共享足迹与一键并排按钮；
2. **需要读懂英文长句？开非破坏性中文阅读译层**：点击阅读译层开关，全部英文 GO 长句与亚群名秒切利落中文，同时内核用正则锁死全部 `p.adjust`、`GeneRatio` 与基因数刻度，投稿前一键无损切回英文原版；
3. **需要精修文字排版？顶栏一键切入「编辑排版」模式**：不同于旧版一打开就把修图按钮糊满首屏，最新版平时默认安静看数，只有作者真正要调图时才展开排版面板——点一下 **`自动拉开重叠文字`**，256 层白边自动锁步隐身跟随、零鬼影；按住 `Shift` 多选核心基因批量设为加粗斜体标红并拉出牵引线，全程底层数据节点与连线坐标物理锁死（`Δ = 0.000 pt`），修改自动防抖写入 `.gloss.work/canvas_edits.json`；
4. **不写代码也能审 AI 代码**：交图前她还顺手点开右栏 **`绘图代码 (2)`** 核对了一遍 Agent 后台跑的 R 参数——`OrgDb`、`universe`、`pAdjustMethod = "BH"`、`simplify()` 逐行透明，零 RStudio 也能像审实验记录本一样做完 AI 验真。

![图 3 · 第二幕双视窗实景：林小满在最新版画布中将基因网络图（nm3）与空间蛋白热图（nm5）并排钉选联动 VEGFA，按需开启「编辑排版」零鬼影精修并直出跨图共享足迹](assets/panoramic/fig02_act2_natmed_edit_mode_cnetplot_and_vegfa.png)

<details>
<summary>⚙ 幕后记录 · 第二幕白边聚类锁步、双图并排与编辑持久化机制（技术读者参考）</summary>

- **256 / 544 层白边零鬼影**：`kernel.js` 启动时自动识别并聚类 `shadowtext` / `geom_text_repel(bg.colour = "white")` 产出的白色描边克隆层，拖拽、改字、改斜体/字号、一键避让与删除隐藏全程 1:1 锁步联动。
- **左边界反裁剪与纯净导出**：`prepareSafeSvgViewport()` 自动兼容 R `svglite` 负坐标标题防左缘裁切；导出矢量 SVG 或 300 DPI PNG 时，`getCleanActiveSvgString()` 自动剥离临时高亮压暗（`opacity: 0.18`）、选框与图钉，仅保留出版级排版与牵引线。
- **双态分离持久化**：全部文字位移与样式微调写入 `.gloss.work/canvas_edits.json`，对只读 `.gloss/` 执行写保护零修改；整套 5 图 *Nature Medicine* 离线活图在最新版 Gzip 压缩后从旧版 `5.06 MB` 降至 **`820 KB`**（单图仅 **`601 KB`**）。

</details>

---

## 第三幕（Day 2 · 10:15）· 跳出静态绘图：CellGemma 虚拟药筛 × 真实 `clusterProfiler` × GPSAdb 湿实验对撞

第二天上午，课题组的探索进入了更前沿的深水区——**当生物大模型和 AI Agent 开始直接参与“假设生成与虚拟药筛”，科研图表如何守住“不把模型幻想当实验事实”的底线？**

肿瘤计算博四的**林博士**正在攻关一类对免疫治疗冷耐药的实体瘤亚型：观测母晶核（`cg1_resistant_volcano.gloss`）显示抗原递呈核心基因 `HLA-A/B/C`、`B2M`、`TAP1`、`STAT1`、`IRF1` 全线沉默，而 `DUSP6`、`ETV4`、`VEGFA`、`CD274` 持续高表达（且顶栏忠实披露了 `bitr()` 转换时的 3 个无映射别名与 `ylim` 触发的极值基因 `HLA-A` 预警）。

他通过 Google Colab MCP 调用 GPU 上的单细胞扰动大模型 `google/cellgemma-e4b` 做了一轮虚拟药筛——模型对**地塞米松（Dexamethasone）**和**曲美替尼（Trametinib）**都给出了亮眼的逆转评分。如果只看一张聊天框里的打分表，很可能把两种药一起送去养细胞、白烧几周经费。

在最新版 Gloss 的对象空间里，林博士用「**父子血缘晶核 + 跨源回炉对撞**」把虚拟筛选放进了严苛的试金石：

| 候选干预策略 | 虚拟大模型预测（`domain = in_silico_model`） | 真实 `clusterProfiler` 通路 + 双源 TF 裁决 + GPSAdb 湿实验对撞 | 最新版「验证与讨论记录」最终裁决 |
| :--- | :--- | :--- | :--- |
| **地塞米松（Dexamethasone 1µM）** | 压低炎症相关基因，表面逆转得分高 | 转向糖皮质激素与 cAMP 通路，**无法恢复** `HLA-A/B/C` 与抗原递呈程序 | **`已证伪（REFUTES）`**（虚拟筛选伪命中，立即拦截） |
| **曲美替尼（Trametinib 1µM）+ `CRISPR MAP2K1`** | 预测强烈上调 `HLA-A (+2.60)`、`IRF1 (+2.55)`、`B2M (+2.35)`，压制 `DUSP6 (-3.10)` | 与真实 `compareCluster` 抗原递呈通路、双源 TF 裁决（`IRF1`、`CIITA` 共识驱动）及 GPSAdb 湿实验 MEK 敲低三方一致收敛 | **`已支持（SUPPORTS · Level A）`**（优先进入湿实验验证） |
| **流式表面 MHC-I 蛋白与 CAR-T 共培养杀伤** | 转录组层面无法直接观测 | 当前队列无蛋白流式与细胞杀伤实测表 | **`未测边界（UNMEASURED）`**（诚实标明，严禁越界外推） |

更直观的是，Agent 为这批晶核现场挂载的 **`CellGemma Perturbation Studio 联探窗`**（右栏）与左侧的纯矢量通路气泡图（`cg2_cellgemma_comparecluster.gloss`）双向实时打通：点击 `Trametinib`、`CRISPR`、`Vorinostat` 或 `Dexamethasone` 按钮，或者直接点一下 `IRF1` / `CIITA` 转录因子标签，左侧纯矢量图上的对应通路气泡立刻同步亮起，一秒看穿为什么地塞米松与曲美替尼走上了两条截然不同的生物学岔路！

![图 4 · 第三幕双视窗实景：CellGemma 虚拟药筛通路对比图与右侧 Perturbation Studio 联探窗实时联动，严格分层隔离虚拟预测与湿实验裁决（4 图全集仅 746 KB）](assets/panoramic/fig03_act3_cellgemma_virtual_vs_wetlab.png)

<details>
<summary>⚙ 幕后记录 · 第三幕跨平台 MCP 协同、父子晶核血缘与术语净化（技术读者参考）</summary>

```bash
# 1. Colab MCP 运行 google/cellgemma-e4b 虚拟扰动并严格打上 domain="in_silico_model" 标签
python3 showcase/run_cellgemma_case.py
# 2. 导出 4 颗父子血缘晶核（cg1 火山图 -> cg2 通路对比 / cg3 网络 -> cg4 湿实验对撞热图）
glt export-living showcase/output_cellgemma/cg1_resistant_volcano.gloss \
  --project-dir showcase/output_cellgemma --compress
# 实测 4 图全集仅 746 KB（单图仅 541 KB），GlossBundle SHA-256 校验通过
```

- **文案去黑话落地**：旧版令一线科研人员皱眉的「认识论账本（`.gloss.work`）」已在最新版画布中全面净化为 **`验证与讨论记录`**，「对象空间持久化产物」改为 **`交互工具与附件`**，同时完整保留 `in_silico_model` / `supports` / `refutes` / `unmeasured` 四层科学卫生契约。

</details>

---

## 第四幕（Day 2 · 15:40）· 病原进化树硬核攻坚：林澈连续搜索 WHO 毒株零失焦、屏蔽中间表与 MRCA 跨年重放

下午三点半，隔壁病原基因组组的博三学生**林澈**也带着他的 *Nature Communications* 24→28 株高致病性禽流感 H5N1（Clade 2.3.4.4b）进化树冲过来求助——他刚拿到 2025 年补测的 4 株加州新毒株。

进化树可视化历来是生信图表里的“魔鬼难度区”：
- **斜体物种名与 WHO 斜杠命名**：`parse=TRUE` 渲染出来的斜体毒株 `A/human/TX/18/2024` 容易丢行血缘，旧工具还常把带 `/` 的毒株名误切成四个碎词乱连跨图图谱；
- **多环多色阶改版惊魂**：`ggnewscale` 叠加了宿主、耐药 `IC50` 与测序深度三套色阶，一不留神转色盲版就会改了色块漏改图例、或者误伤外圈固定蓝色的测序深度柱；
- **局部放大与内部节点暗坑**：`viewClade()` 放大哺乳动物支系时，画布悄悄把 12 株野鸟藏在视口 `<clipPath>` 外面；写正文时一不小心把 23 个内部节点也数进去，险些把 `n = 24` 株写成 47 株；
- **跨年补新毒株全树编号漂移**：24 株扩到 28 株后，整数 `node` 编号全部重排，原先手调的配色、聚光灯和高亮标注往往瞬间作废；
- **还有周教授上回骂得最狠的 P0 前端 Bug**：旧版右侧「原始表」一打开就挤满 6 张 `built_layer1..6` 绘图中间表和满屏 `_row_id / PANEL / angle` 内部几何列，更离谱的是在搜索框每敲 1 个字母就整栏重绘踢掉光标，根本输不完一串毒株名！

打开**最新版 Gloss**，林澈当场体验了一把“丝滑起飞”：
1. **连续键入 18 字符丝滑锁定耐药人源株**：切到右侧 **`原始表 (1)`**，6 张 `built_layer*` 内部表已经默认优雅折叠进了次级开关 **`+ 绘图中间表 (6)`**，表格干干净净只露 `label / host / pb2_627 / na_275` 四列业务字段；他在搜索框一口气敲完 18 个字符 **`A/human/TX/18/2024`**，光标纹丝不动（焦点恒定在 `INPUT#inp-tbl-q`），毫秒级筛选出 **`1 / 47 行`**（`Human · K (Mammal) · Y (H275Y)`），点一下数据行，左图进化树上的红色靶标圆圈立即亮起！
2. **一等视图胶囊 + 诚实裁剪预警 + 跨年 MRCA 无损重放**：图框顶栏直接切换 **`原图 / 靶标聚光灯版 / ⇆ 对比原图`**；打开 `h4_viewclade_mammal.gloss` 时顶栏自动亮黄灯披露视口外隐藏的 `12/24` 株野鸟，样本量审计自动剔除 23 个内部节点核准 `n = 24`；2025 新增 4 株加州毒株后，凭不可漂移的单系拓扑指纹 **`clade_sha256` / `mrca_tips`**，一键把单栏色盲版与三套 `ggnewscale` 色阶无损重放到 `v2 (n=28)`（`Δ = 0.000 pt`，外圈常量深度柱零误伤），且整套 5 图离线包从旧版 **`6.00 MB` 暴瘦至 `896 KB`**！

![图 5 · 第四幕双视窗实景：林澈在最新版画布「原始表」连续键入 18 字符 A/human/TX/18/2024 零失焦命中，6 张 built_layer* 自动隐藏，底部展开 24→28 株 MRCA 跨年重放图谱](assets/panoramic/fig04_act4_h5n1_clean_search_and_mrca.png)

<details>
<summary>⚙ 幕后记录 · 第四幕表格局部刷新修复、WHO 原子命名保护与 MRCA 跨年重放（技术读者参考）</summary>

```bash
# 1. 凭稳定单系签名 clade_sha256 跨版本无损重放单栏色盲视图（24 株 -> 28 株）
glt view replay showcase/output_h5n1_story/h3_polar_multiring.gloss \
  --target showcase/output_h5n1_story/h5_polar_multiring_v2.gloss \
  --view natcomm_single_cb --out-view natcomm_single_cb_v2
# 2. 导出最新压缩版 H5N1 5 图离线活图：6.00 MB -> 896 KB（单图仅 583 KB）
glt export-living showcase/output_h5n1_story/h1_h5n1_rect_tree.gloss \
  --project-dir showcase/output_h5n1_story --compress
```

- **P0 搜索失焦 Bug 根治**：`drawer.js` 抽出独立函数 `updateTableResultsDom()`，在 `#inp-tbl-q` 输入时仅原地刷新 `#tbl-results-host` 表体与 `#tbl-match-count` 计数，绝不销毁重建 `<input>` 节点，原生支持连续键入与中文 IME 输入。
- **进化树底层硬核护栏**：支持 `StatTree*` 行血缘恢复、`parse=TRUE` plotmath AST 匹配、WHO 斜杠毒株名原子保护防误切、`viewClade` `<clipPath>` 裁切记账，以及 `ir.trees` Newick + `clade_sha256` 拓扑锚点。

</details>

---

## 第五幕（Day 2 · 21:10）· 肿瘤多组学八生态大修：林博士一键色盲改版、全彩卷帘比对与跨 7 图证据穿透

晚上九点，整场 72 小时攻坚迎来最硬核的硬仗——林博士必须在截稿前搞定 *Cancer Cell* 一审修回的 4 位审稿人意见，手头 8 颗核心晶核横跨 **`ComplexHeatmap`、`oncoPrint`、`use_raster=TRUE` 240 基因光栅热图、`ggbreak` 断轴、`pheatmap`（湿实验陈师姐的原始脚本）、`circlize` 细胞通讯弦图、`survminer` 生存曲线** 等主流 R 生态，还要在最后 48 小时塞进 8 例新增验证队列（48→56 例）！

在最新版 Gloss 画布里，林博士用三个动作一次打穿了全部修回硬指标：

1. **图框顶栏一等改版 + 全彩「⇆ 对比原图」卷帘把关**：不再像旧版那样把视图藏进三级菜单「检视 → 核验 → 受契约签核视图」。直接在 `c1_oncoprint_landscape` 图框右上角点亮 **`双栏色盲版`**，再点 **`⇆ 对比原图`** 拉开卷帘分割线——左半边原图红绿突变块 vs 右半边 Okabe-Ito 蓝橙色盲友好版，**全彩 100% 饱和度零压暗直观比对**！132 块复合突变、顶部 TMB 柱状轨与右侧双图例 100% 原子双射，几何偏移 **`Δ = 0.000 pt`**；
2. **点选异常患者 `HCC_P19` 直出核心业务指标 + 人性化跨图足迹**：点中这位高 TMB 却免疫耐药的关键异常患者，右侧「数据检视」栏不再只扔出一枚孤零零的空蓝药丸，而是立刻自动抽取并列清 **`HCC_P19 · 顶部临床注释`（`TMB = 14.6`、`Response = NonResponder`）** 与 **`HCC_P19 · 主矩阵 · oncoPrint`（`TP53 Missense`、`ARID1A Truncating`、`TERT Missense`）**；下方 **`跨图共享实体足迹`** 直接展示人类一眼看懂的 **`图1 · HCC Anti-PD-1 Cohort...（15 处）`**、**`图2 · 240-Gene Tumor Microe...（2 处）`**、**`图5 · Stacked T-Cell vs Mac...（19 处）`**，彻底消灭旧版 `c4_tcell_myeloid_vert` / `anno_top_oncoPrint_1` 等晦涩内部代号；
3. **跨八生态静默排雷与 48→56 例秒级重放**：
   - **240 基因 `use_raster=TRUE` 光栅热图**：哪怕整块热图只是单张嵌入位图，仍可解析反算精确像素带一键聚光灯框死 `HCC_P19` × `SPP1/CXCL9`，并在新增 8 例验证患者列序彻底洗牌后秒级无损重放至 `v2 (n=56)`；
   - **`ggbreak` 断轴与 `survminer` 生存护栏**：顶栏精准揪出落在 `ylim` 硬上限之外的极值样本 `HCC_P37`；生存曲线改字号时物理死保 19 枚删失 `+` 符号，并按初始风险人数自动核准临床入组人数 `cohort_n = 48`（绝不误算为 49 个时间点行）；
   - **接管合作者 `pheatmap` 与回炉病理台账**：无需重写湿实验陈师姐的 `pheatmap` 脚本即可原生拆解矩阵与聚类树并排对比；回炉 FFPE 病理台账（`RIN = 7.8`）当场证伪蜡块降解假说（`REFUTES`），把 `HCC_P19`、`SPP1`、`Macro_SPP1` 织进跨 7 图证据网。

![图 6 · 第五幕双视窗实景：林博士在最新版画布中开启 oncoPrint 全彩「⇆ 对比原图」卷帘比对双栏色盲版，右栏点选 HCC_P19 即刻直出临床与突变核心指标及人性化跨图足迹](assets/panoramic/fig05_act5_hcc_curtain_and_entity_values.png)

<details>
<summary>⚙ 幕后记录 · 第五幕全彩卷帘优化、8 生态保真门禁与 87% 压缩导出（技术读者参考）</summary>

```bash
# 1. 编译 132 块复合突变原子联动的双栏色盲版 + 48->56 例热图秒级重放
glt view apply showcase/output_hcc_story/c1_oncoprint_landscape.gloss --preset cc_double_cb
glt view replay showcase/output_hcc_story/c2_bulk240_raster_heatmap.gloss \
  --target showcase/output_hcc_story/c2_bulk240_raster_heatmap_v2.gloss --view reviewer2_spotlight
# 2. 导出双档最新版离线活图：全集 2.34 MB（原 17.97 MB，瘦身 87.0%），单图审阅版仅 628 KB
glt export-living showcase/output_hcc_story/c1_oncoprint_landscape.gloss \
  --project-dir showcase/output_hcc_story --compress -o CancerCell_HCC_8fig.gloss.html
glt export-living showcase/output_hcc_story/c1_oncoprint_landscape.gloss \
  --single-figure --compress -o CancerCell_Fig1_Review.gloss.html
```

- **卷帘全彩比对细节**：`stage.js` 在开启 `curtainCompare` 时自动保留选中实体的深色描边指示而不压暗其余数据色块（避免左右半图明暗失衡），确保原图红绿与 Okabe-Ito 色盲版全彩零偏差对照。
- **业务名称人性化映射**：`kernel.js` 新增 `humanizeTableName()` 与 `humanizeViewName()`，将 `anno_top_oncoPrint_1` 自动呈现为「顶部临床注释」、`matrix_oncoPrint_1` 呈现为「主矩阵 · oncoPrint」，跨图足迹优先呈现人类可读的图序号与标题。

</details>

---

## 第六幕（Day 3 · 09:40）· 红队博导的回马枪：周明远教授高铁断网实测最新版 Gloss

第三天早上，真正的“大考”来了。

开往北京的高铁上，53 岁的课题组导师、多家顶刊资深审稿人**周明远教授**掀开了他的 14 寸笔记本电脑。上个月，正是他对旧版 Gloss 做了一场毫不留情的 30 分钟毒舌体检，把团队骂得面红耳赤：
- *“一个 HTML 居然 18 MB，微信卡顿、学校邮箱退信，你让审稿人怎么收？”*
- *“我点进去只想核对两张图的数据，满屏‘认识论账本’‘受契约签核’‘Data-Rail’，谁看得懂？”*
- *“14 寸屏并排打开两张热图，右边 dock 和底栏把图挤成了两枚邮票！”*
- *“最让我反感的是顶栏那块绿盾牌——写着‘数据锁定 · 全部通过’，好像你们软件能替同行评议给科学结论背书一样！”*

这一次，林博士和小满在微信上只给他发来两个轻飘飘的文件：单图审阅版 **`628 KB`**，整套 8 图全集也才 **`2.34 MB`**（比旧版 `17.97 MB` 整整瘦身 **87.0%**）。高铁正好穿过隧道彻底断网，周教授**没装 R、没配环境、没开任何 AI 聊天框**，直接双击 `file://` 本地文件在浏览器里点开——短短 180 毫秒原生 Gzip 解压完毕，屏幕亮起的瞬间，周教授紧锁的眉头第一次松开了：

1. **离线默认清爽「审阅模式」**：一进界面不再有首屏矢量修图面板和 `.gloss.view/.json` 路径糊脸，视线 100% 落在干净的科研图表上；顶部只留最核心的搜索、版本、专注看图与导出；
2. **14 寸窄屏双图并排自动让位，不再是两枚“邮票”**：他在 `1024px` 宽的笔记本屏幕上把 `图1 · Stacked T-Cell %v% Myeloid` 和陈师姐的 `图6 · pheatmap` 并排钉上舞台，画布瞬间自动收起右侧栏与底部抽屉，弹出一句体贴提示「**已自动收起边栏以确保双图清晰可读**」，把 **95% 视口**稳稳让给了两张核心热图；顶栏想随时全屏看图，点一下 **`专注看图`** 即可；
3. **满屏黑话归零，底部工具条直接写人话**：没有 `M / B / C` 暗语考核，底部清楚印着 **`批注`**、**`框选`**、**`标注`**；
4. **最打动他的，是那块改头换面的「绘图未篡改」绿标**：周教授特意点开顶栏的绿色徽章——它不再吹嘘「数据锁定 / 全部通过」，而是端端正正地亮出一行 **「严谨边界声明」**：

> [!NOTE]
> **严谨边界声明（实机弹窗原文）**  
> **本绿标仅证明「绘图脚本生成的几何位置与打包后文件未被篡改」，不代表对上游实验设计、样本分组合理性或统计检验方法的背书，科学结论仍须经研究者与同行审稿人独立把关。**

周教授轻点了一下头，小声嘀咕了一句：*“嗯……这才像正经做科学的工具，知道自己能保证什么、不能保证什么。”*

![图 7 · 第六幕实景：周明远教授在高铁断网环境下通过 file:// 打开 2.34 MB 最新版离线活图（默认审阅模式），点击顶栏「绘图未篡改」查看谦逊严谨的几何核验边界声明](assets/panoramic/fig06_act6_prof_zhou_offline_hsr_review.png)

<details>
<summary>⚙ 幕后记录 · 第六幕 87% 压缩管线、窄屏自动让位与离线审阅态机制（技术读者参考）</summary>

- **三步 87% 极速瘦身（零外部依赖）**：
  1. `living_unit.py` 将 `project_crystals[primary_fig_id]` 替换为 `{"$ref_primary": true}`，消除主图双倍序列化冗余；
  2. 副图自动裁剪前端画布不消费的 `assets/preview.png` 与重复 `assets/original.svg`（主图 100% 保留原始文件通过 `GlossBundle` 严格 SHA-256 校验）；
  3. 采用 Python 标准库 `gzip` + Base64 写入 `<script id="gloss-crystal-payload" type="application/gloss+gzip-base64">`，浏览器端用原生 `DecompressionStream("gzip")` 毫秒级解压，Python `GlossBundle(html_path)` 透明回读兼容。
- **窄屏防挤压护栏**：`stage.js` 检测 `window.innerWidth < 1220` 且舞台并排 `>= 2` 张图时自动折叠底部抽屉（`< 1060` 同步折叠右侧栏）；`layout.css` 将 `.tb-right` 锁定 `flex: 0 0 auto`、`.picker-btn` 设为自适应省略号，彻底杜绝窄屏顶栏重叠。

</details>

---

## 第七幕（Day 3 · 10:16）· `1.6 KB` 离线批注回执一键合入：整间实验室的认知飞轮彻底合拢

真正让周教授决定“把这套流程推广到全实验室和期刊修回”的，是下高铁前的最后三分钟。

在旧版里，导师在离线网页写完批注居然弹出「回你的 Agent 聊天框继续操作」，或者只能把整份 `18 MB` 网页重新导出来发回去，审稿闭环彻底断链。

而在**最新版 Gloss** 里，离线 `file://` 模式自动感知「当前无本地后台，用户大概率是导师或审稿人」：
1. 周教授点击底部 **`批注`**，在 `c1_oncoprint_landscape` 的 `HCC_P19` 列和 `c4_tcell_myeloid_vert` 双热图上分别落下了 2 枚空间图钉（`CMT-ZHOU-01`、`CMT-ZHOU-02`）；期间所有文字实时缓存在浏览器 `localStorage`，哪怕误触关闭标签页也会触发 `beforeunload` 防丢提醒；
2. 写完两条意见后，他点击右栏蓝色的 **`导出批注回执 (.json)`**——电脑瞬间下载了一个仅仅 **`1.6 KB`（1,661 字节）** 的轻量结构化小文件 `prof_zhou_hsr_review.gloss-comments.json`（如果想直接粘进邮件正文，旁边还有一键 **`复制意见`** 生成带图元锚点的 Markdown 清单）；
3. 高铁一进站恢复信号，周教授随手把这枚 `1.6 KB` 的小文件甩进课题组微信群：*“两条意见都钉在原图坐标上了，补完图注和批次检验就按这版提交 Cancer Cell 修回！”*
4. 实验室里，林博士一行命令执行 **`glt comment import`**（或者直接把 `.gloss-comments.json` 拖进画布右上角），两条来自 `周明远教授` 的审阅批注瞬间按 `figure_id` 与 `comment_id` 幂等合入各自图表的 `.gloss.work/comments.json`——底层只读 `.gloss/` 晶核纹丝不动、SHA-256 指纹零变动！
5. 林博士联合 AI Agent 查完原始台账，补齐 `HCC_P19` 的 TMB 百分位（`14.6 mut/Mb`，队列第 96 百分位 `47/48`）与病理复核切片号（`HCC-2024-019-FFPE`，`RIN 7.8`），在画布中回复并解决 `CMT-ZHOU-01`，图钉立刻翻绿打勾；最后一键导出 **全套 `2.34 MB` 离线活研究单元**，连同修回信一起打包寄给 *Cancer Cell* 编辑部。

从林小满的研二组会破案与零代码学习，到 CellGemma 跨模型虚拟筛选证伪，到林澈的 H5N1 进化树跨年重放，再到林博士的 8 生态多组学大修与周明远教授的高铁断网终审——**整间实验室的认知飞轮，在这一刻彻底合拢。**

![图 8 · 第七幕双视窗实景：林博士通过 glt comment import 一键合入周明远教授微信发回的 1.6 KB 离线批注回执，右栏忠实呈现「周明远教授」与「林博士 × AI Agent」完整答复链并翻绿解决图钉](assets/panoramic/fig07_act7_receipt_import_and_full_loop.png)

<details>
<summary>⚙ 幕后记录 · 第七幕离线回执导出、幂等合入与零篡改验证（技术读者参考）</summary>

```bash
# 1. 作者端一键幂等合入导师微信发回的 1.6 KB 离线批注回执（只写 .gloss.work/，只读 .gloss/ 零改动）
glt comment import showcase/output_hcc_story prof_zhou_hsr_review.gloss-comments.json
# -> {"ok": true, "gate_status": "PASS", "added_threads": 2, "touched_figures": ["c1_oncoprint_landscape", "c4_tcell_myeloid_vert"]}

# 2. 核对底表与台账后回复并解决图钉，SSE 自动热同步至本地画布
glt comment reply showcase/output_hcc_story/c1_oncoprint_landscape.gloss CMT-ZHOU-01 \
  --body "已核对原始台账：HCC_P19 TMB = 14.6 (47/48, 第96百分位)，病理号 HCC-2024-019-FFPE (RIN 7.8)。" \
  --author "林博士 × AI Agent" --resolve

# 3. 交付前终极自检与最终活图导出
glt audit showcase/output_hcc_story/c1_oncoprint_landscape.gloss   # SHA-256 PASS, Δ = 0.000 pt
glt doctor .                                                        # 全栈环境与 6 套 Skills 全部 PASS
```

</details>

---

## 终章：一页纸上手手册——写给实验室里的三类角色

| 你的角色 | 每天在最新版 `gloss` 里最常用的 3 个动作 | 你再也不用担心的事 |
| :--- | :--- | :--- |
| **湿实验研究生**<br/>（如林小满） | 1. 盯紧顶栏 **`筛选提示`**，第一时间抓出被 AI 悄悄丢掉的别名/物种基因；<br/>2. 点图查底表、一键开 **非破坏性中文阅读译层**、必要时切 **`编辑排版`** 30 秒零鬼影修 `cnetplot`；<br/>3. 点开 **`绘图代码`** 零 RStudio 抽查 Agent 的物种库、`universe` 与 `BH` 校正参数。 | 再也不会“AI 吐啥信啥”，也不必为了挪一个重叠文字去 Illustrator 拆 256 层白边炸弹。 |
| **计算生信主力**<br/>（如林澈 / 林博士） | 1. 一次 `gl_write(gl_capture(...))` 锁死 8 大 R 生态源晶核（`ggtree` / `ComplexHeatmap` / `oncoPrint` / `pheatmap` / `circlize` / `survminer`）；<br/>2. 用 **`⇆ 对比原图`** 全彩卷帘把关色盲改版，新增样本/新毒株时凭 `clade_sha256` 或实体键秒级 `glt view replay`；<br/>3. 跨模型虚拟筛选严格打上 `in_silico_model` 标签回炉证伪，并按 `glt export-living --single-figure --compress` 发 **`~600 KB`** 轻量包给合作者。 | 再也不用反复回改 R 脚本调字号撞车、不怕截稿前补样本前功尽弃、不把模型预测和实测混成一锅粥。 |
| **博导 / 期刊审稿人**<br/>（如周明远教授） | 1. 零安装、断网直接双击几百 KB～2 MB 的 `.gloss.html` 进入清爽 **`审阅模式`**；<br/>2. 在图框顶栏拉动 **`⇆ 对比原图`**、点样本直看原始核心指标、在「原始表」丝滑搜索毒株/基因、14 寸窄屏双图自动清屏比对；<br/>3. 图上落钉批注后点 **`导出批注回执 (.json)`**（仅 `~1.5 KB`），微信发回学生一键合入。 | 不再被 18 MB 大文件、满屏技术黑话、失焦搜索框、邮票双图和越界“伪科学认证绿章”折磨。 |

> **工程基线确认**：本文全部实测数据、离线包体积、批注回执导入与 8 幅实机配图均基于最新版 `gloss-tools` 代码树实跑生成（`pytest 26/26 PASS`、`glt doctor PASS`、只读 `.gloss/` 全程零写入）。
