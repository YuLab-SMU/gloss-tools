# 人指挥 Agent，Gloss 守底线：一张科研图从对话生成到离线定稿的七大核心能力实录

> **一条主线读透 AI 时代「人 ⇄ AI Agent ⇄ Gloss 对象空间」全栈工作流（2026 最新版）**  
> **贯穿课题**：溃疡性结肠炎（UC）抗 TNF 生物制剂原发无应答多组学队列（36 → 46 例，核心异常病例 `UC_019`，横跨 `ggplot2`、`ggrepel`、`ComplexHeatmap`、`ggtree`、`survminer` 五大 R 生态共 7 颗真实晶核）  
> **协作角色**：**沈禾**（研二湿实验 · 全程零代码自然语言指挥 Agent 查真与汇报）、**陈屿**（博三计算主力 · 指挥 Agent 建模、跨图排雷与改版重放）、**AI Agent**（挂载 Gloss MCP / Skills 受门控执行）、**许教授**（消化免疫 PI · 断网高铁纯离线终审与回执）

---

## 引言：现在科研人都不手写代码了，为什么反而更需要 Gloss？

今天的一线科研工作台已经彻底变了——大多数研究者不再从头一行行敲 `ggplot2`、`ComplexHeatmap` 或命令行参数，而是直接用自然语言指挥 **AI Agent** 写脚本、跑统计、画图、做改版。

但越是「三分钟让 AI 吐出一整套多组学图表」，四个致命裂缝就越刺眼：
- **AI 报喜不报忧的静默暗箱**：Agent 跑完脚本直接丢回一张静态 PNG，里面悄悄截掉了多少条通路、哪些基因别名没映射上、用了什么统计背景池，光看聊天框根本无从验真；
- **人机沟通陷入「截图 + 口述坐标」**：想查进化树某一支亚簇、想换个阈值测试稳健性、想追问热图上某个异常病人，只能截静图画红圈发回聊天框让 AI 反复猜、反复重画；
- **课题滚雪球后的跨图失忆**：队列从 36 人扩到 46 人，AI 顺手多画了一张 `_v2.png`，新老图之间有没有个别样本正负号翻车、之前写进结论的假说是否已过时，聊天记录翻十页都理不清；
- **修图怕拖歪、导师断网看不了**：AI 改配色经常漏改图例或改歪坐标；发给高铁上没网、没装 R、也没开 AI 工作台的导师，审改意见根本回流不进项目工作区。

`gloss` 的核心哲学正是为 AI 时代的科研而生：**核必须窄而硬，出口必须宽而活。**

它不是替你重新造一个聊天框，而是把 **AI Agent** 与 **人类研究者** 钉在同一块可验真、可交互的「硬事实操作台」上——Agent 通过受门控的 **Gloss MCP 工具与 Skills** 生成只读晶核（`.gloss/`）、编译视图（`.gloss.view/`）、记录证据与活图语法（`.gloss.work/` + `.gloss-project.json`）；人类不用写一行代码，在画布里就能亲眼验真、点图追问、拉卷帘把关、离线审批。下面沿着 **Gloss 的七大核心能力主线**，还原一场完整、真实的人–Agent–Gloss 协同闭环。

![图 1 · 人 ⇄ AI Agent ⇄ Gloss 对象空间三元闭环与七大核心功能主线全景图](assets/ibd/fig00_gloss_feature_roadmap.png)

---

## 主线一｜只读晶核与数据诚信护栏：AI 三分钟画完图，人类十秒验真底细

**要解决的痛点**：湿实验研究者把差异表丢给 AI 助手，三分钟就收到了漂亮的富集气泡图——但静态图片既不告诉你全量原本有多少条结果，也不暴露哪些基因俗称被悄悄略过，更看不清后台统计参数。

课题启动第一晚，不懂复杂 R 绘图的研二学生**沈禾**直接打开 AI 工作台，对着连接了 Gloss MCP 的科研助手发出了第一条自然语言指令：

> [!NOTE]
> **人 ⇄ Agent 协同实录 · 建核、漏斗排雷与源码透明化**
> - **沈禾 → AI Agent**：「我把 36 例 UC 肠黏膜差异表和灌胃 `UC_019` 粪菌的小鼠数据放进项目目录了，帮我跑出通路富集图并打包成 Gloss 晶核。对了，小鼠肠屏障明显崩塌了，顺便帮我查一下表里的 `ZO-1` 和 `Claudin-1` 怎么没在常规富集图里出现？」
> - **AI Agent**（后台调用 `R gloss()` 编译 + `gloss_audit` + `gloss_query`）：「已将富集图与上游全部 482 条显著通路编译为只读晶核 `ibd1_mucosa_enrichment.gloss` 并同步到画布。审计门禁立刻抓出两个关键事实：① 图面按展示上限截断了 Top 20，顶栏已自动亮起 `筛选提示 · 482→20`；② `ZO-1` 与 `Claudin-1` 是湿实验常用蛋白俗称，按人类注释库规范映射回 `TJP1 / CLDN1` 后发现，38 个紧连接基因全员呈温和下调（`-0.38 ~ -0.72`），被常规 `|log2FC| > 1` 阈值一刀切掉了——我已同步补跑全 14,820 基因排序的 GSEA（`ibd2`，`NES = -2.86, p.adj = 3.2e-08`）。你可以在右栏「绘图代码」直接核对我的 `universe` 和 `BH` 校正参数。」

沈禾连 RStudio 都没打开，直接在最新版 Gloss **`工作台`** 上完成了三步零代码验收：

1. **编译期漏斗强制透明**：顶栏没有虚假报绿，而是醒目亮起琥珀色 **`筛选提示 · 482→20`**；右侧 **`入图筛选与数据完整性漏斗（编译期真值）`** 清楚对比「上游原始输入 `482` → 入图绘制样本 `20`」，一眼确认展示口径；
2. **点图直出原始真值 + 小样本防伪门控**：在画布点击 **`Oncostatin M receptor signaling`** 气泡，右栏直接抽出不可篡改的原始行（`Cluster = NonResponder_UC (n=14)`、`GeneRatio = 0.58`、`Count = 18`、`p.adjust = 1.4e-12`、`geneID = OSM/OSMR/IL6/STAT3/LIF/SOCS3`）；下方 **`个体队列分位定位 (n=2)`** 自动触发样本量护栏——明确提示「*样本量不足 3 项，已自动切换为个体队列分位定位（避免小样本伪组间对比）*」；
3. **零 RStudio 抽查 Agent 写的代码**：切到右栏 **`绘图代码 (2)`** 扫一眼 Agent 后台执行的真实 R 脚本，确认注释映射、背景池 `14,820` 与 `BH` 校正全部货真价实。

![图 2 · 能力主线 ①：沈禾用自然语言指挥 AI Agent 编译 ibd1 晶核并排查别名丢行，最新版工作台自动预警「筛选提示 · 482→20」，右栏直出编译期漏斗、原始真值与 n<3 防伪降级卡](assets/ibd/fig01_cap1_crystal_funnel_guardrails.png)

<details>
<summary>⚙ 幕后记录 · 能力 ① Agent 后台执行的 R 晶核编译与 Gloss MCP 审计调用（技术复现）</summary>

```r
# Agent 自动生成并执行：将 ggplot2 富集图与上游 482 条显著通路一并锁入只读 .gloss 晶核
b1 <- gloss(
  p1,
  sources = "01_mucosa_enrichment.R",
  upstream = list(
    data = df_enrich_upstream,
    note = "Top 20 of 482 significant GO-BP terms (BH FDR < 0.05; aliases ZO-1->TJP1, Claudin-1->CLDN1 normalized)"
  ),
  width = 8.4, height = 5.4
)
gl_asset_bundle(b1, path = "showcase/output_ibd_story/ibd1_mucosa_enrichment.gloss")
```

```bash
# Agent 通过 MCP (gloss_audit) / CLI 校验 SHA-256 指纹与编译期漏斗（只读零写入）
glt audit showcase/output_ibd_story/ibd1_mucosa_enrichment.gloss
```

- **自动能力点亮**：检测到 `ir.data_funnel` 后，画布无需人工写配置即自动激活 `pack-funnel-xray`（`FunnelStepBar`）与 `pack-dist-contrast`（`n < 3` 自动降级为 `QuantilePin`）。

</details>

---

## 主线二｜活图语法（`gloss-living/v1`）与自动能力包：一句话让 Agent 合成合规交互，自己亲手点树破案

**要解决的痛点**：过去想让 AI 给进化树加交互，AI 往往临场胡乱拼一坨脆弱的自定义 HTML 仪表盘——甚至在交互筛选时直接把未命中样本从图上删掉，造成严重的“挑数据”假象。

进入微生物组溯源阶段，博三的**陈屿**不需要自己写前端，也不放任 AI 乱画仪表盘，而是直接用自然语言让 Agent 按 **`gloss-living/v1` 活图语法** 声明交互规则：

> [!NOTE]
> **人 ⇄ Agent 协同实录 · 声明式活图语法与六重防滥用门控**
> - **陈屿 → AI Agent**：「把 28 株肠道梭菌的 `ggtree` 进化树编成 Gloss 晶核，然后按 `gloss-living/v1` 活图语法配一套合规交互——我要能直接在树上点任意支系看 `baiCD` 操子构成，还能拖动去氧胆酸 `DCA` 阈值看耗竭亚群。记住，绝对不许删点藏分母，也别给我堆满屏滑块。」
> - **AI Agent**（后台调用 `R gloss(p5)` + `gloss_artifact(action="put", kind="living_spec")`）：「`ibd5_clostridia_ggtree.gloss` 与活图语法规范已编译入库，全部通过 6 重反滥用门控（字段校验 PASS、树拓扑前置 `has_trees` PASS、投影模式强制锁定 `dim_unmatched` 零删点 PASS、常驻滑块 `2 / 2` 未超认知预算）。画布已自动挂载蓝色树枝热区与 `DCA ≤ 18 µM` 滑块，你直接去图上点分支就行。」

切回右窗 **`工作台`**，陈屿用鼠标三秒钟就拿到了过去要改三轮 R 脚本才能算出的结果：

1. **树枝直点（`CladeHotspots`）**：点击 `ggtree` 上自动激活的蓝色 **`分支节点 32`**，顶部无重排悬浮 HUD 即时报出「`涵盖成员 6 项 · 分支高度 0.033`」；属于该单系亚簇的 6 株菌（包含异常病例分离株 `C_scindens_UC019`）瞬间鲜明高亮，右栏 **`进化/聚类亚簇 · 节点 32 (6 成员)`** 立刻展开堆叠构成条——100% 为 `Clostridium scindens (6)`、100% 丢失 **`baiCD_Deleted (6)`**；
2. **严格保分母阈值滑块（`CutoffGate`）**：右侧同步呈现 **`次级胆汁酸 DCA 耗竭阈值 (μM)`**（`dca_uM ≤ 18.00`），底部白纸黑字标明 **`未命中点保留背景退暗（不删点）`**，始终守住全队列分母；
3. **选区对比卡（`GroupContrastCard`）与纯净「原始表」**：因为当前选中亚簇样本量 `n = 6 ≥ 3`，右栏自动呈现 **`选区 vs 背景分布对比 (n=6)`**——选中支 `dca_uM` 中位数仅 **`6.5 µM`**（`C_scindens_UC019` 低至 `4.2 µM`），其余 22 株高达 **`40.40 µM`（`Δ中位 = -33.90`）**。若要核查单株明细，切到 **`原始表 (1)`** 直接连续键入 `C_scindens_UC019` 即可零失焦过滤，默认彻底隐藏 `built_layer*` 绘图内部噪声表。

![图 3 · 能力主线 ②：陈屿指挥 Agent 用 gloss-living/v1 过六重门控生成合规交互，直接在 28 株梭菌进化树点击分支节点 32，右栏同步呈现亚簇构成、保分母 DCA 滑块与 Δ中位 -33.90 分布对比](assets/ibd/fig02_cap2_living_grammar_clade_cutoff.png)

<details>
<summary>⚙ 幕后记录 · 能力 ② Agent 提交并过门控的 gloss-living/v1 声明式规范（技术复现）</summary>

```json
{
  "grammar": "gloss-living/v1",
  "selections": {
    "rank_gate": { "trigger": "cutoff_gate", "bind": { "figure": "ibd2_barrier_gsea", "table": "raw_layer3", "field": "Rank", "op": "gte" }, "init": 12000 },
    "dca_gate":  { "trigger": "cutoff_gate", "bind": { "figure": "ibd5_clostridia_ggtree", "table": "raw", "field": "dca_uM", "op": "lte" }, "init": 18.0 }
  },
  "views": [
    { "zone": "in_coord", "figure": "ibd2_barrier_gsea", "mark": "ThresholdRule", "from": "rank_gate", "projection": "dim_unmatched" },
    { "zone": "in_coord", "figure": "ibd5_clostridia_ggtree", "mark": "CladeHotspots", "projection": "dim_unmatched" },
    { "zone": "context_rail", "figure": "ibd5_clostridia_ggtree", "table": "raw", "fields": ["dca_uM"], "mark": "GroupContrastCard", "when": "has_selection" }
  ]
}
```

- **为什么 Agent 不能乱来**：`gloss_artifact(kind="living_spec")` 内置 6 重确定性门控（`validate_living_spec`），任何企图删点（`ERR_GRAMMAR_PROJECTION_FORBIDDEN`）、错绑内部列（`ERR_GRAMMAR_SCALE_MISMATCH`）或超预算堆砌控件（`ERR_GRAMMAR_BUDGET_EXCEEDED`）的生成物都会被当场拦截并带回错误重试提示。

</details>

---

## 主线三｜双图跨模态联动与四层认识论账本：指挥 Agent 回炉证伪，严防「挑樱桃」叙事

**要解决的痛点**：合作医院医生突然发来质疑——最极端的无应答病例 `UC_019` 恰好来自冬季 `Batch_2`，这会不会只是冷链测序批次偏倚？在日常科研中，很多人让 AI 顺着自己的话写“支持论据”，却把证伪分支和未测边界悄悄扔进遗忘角落。

沈禾直接在 Gloss 画布把 **FXR–屏障–OSM 枢纽网络图（`ibd3`）** 和 **36 例多轨热图（`ibd4`）** 并排钉在舞台上，点中 `UC_019`、`OSM` 和 `NR1H4`，转头对 AI 助手下了硬指令：

> [!NOTE]
> **人 ⇄ Agent 协同实录 · 开放世界证据挂靠与强制回炉证伪**
> - **沈禾 → AI Agent**：「医院刚质疑 `UC_019` 是冬季 `Batch_2` 批次偏倚！帮我调出全队列测序批次和 `baiCD` qPCR 台账，连同文献一起挂到多轨热图上，回到原始数据里做一次确定性回炉核查——不管支持、证伪还是我们没测到的边界，全写进认识论账本，千万别帮我藏阴性结果。」
> - **AI Agent**（后台调用 `gloss_work(add_evidence / upsert_hypothesis)` 确定性回炉）：「已锚定外部台账（`EV-001`）与文献（`EV-002`）并对三条假说执行回炉验真，结果已落盘至 `.gloss.work/`（源晶核零写入）：① **`HYP-WINTER-BATCH-BIAS`（冬季批次偏倚）**——14 例无应答均匀分布于三批次（Fisher `p = 0.74`），裁决为 **`已排除/证伪（REFUTES）`**；② **`HYP-BAICD-FXR-OSM-AXIS`**——菌株树、胆汁酸与黏膜转录组三方一致，裁决为 **`数据支持（SUPPORTS）`**；③ **`HYP-CRYPT-FXR-PROTEIN-IHC`**——当前对象空间无免疫组化核染色数据列，诚实标为 **`暂未测量（UNMEASURED）`**。画布右侧反挑樱桃面板已强制三态并列展示。」

1. **双图同屏十字聚光 + 跨图足迹（`EntityMetroStrip`）**：左图网络里 **`OSM`**（红）与 **`NR1H4`**（蓝）亮起光晕；右图 36 例多轨热图上，**`UC_019` 整列**与 **`OSM` 整行**同步交汇成醒目十字（`DCA -2.41`、`NR1H4 -2.65`、`TJP1 -1.74`、`OSM +3.18`）。右栏底部 **`跨图实体足迹流转 (6/7 图)`** 一眼列出共享实体在全课题中的落点，点一下即可换图并排；
2. **反挑樱桃面板（`EpistemicBalanceTree`）强制三态并列**：协议强制并列渲染全部三条假说与证据出处，任何试图藏起红色删除线 **`已排除/证伪`** 分支的视图都会被活图门禁直接拒载：

| 候选假说 ID | Agent 回炉原始数据核查结果 | 认识论裁决 | 留存价值 |
| :--- | :--- | :--- | :--- |
| **`HYP-WINTER-BATCH-BIAS`** | 14 例无应答均匀分布于 `Batch_1 (4)`、`Batch_2 (5)`、`Batch_3 (5)`，Fisher `p = 0.74`；同批 `baiCD+` 全部缓解 | **`已排除 / 证伪（REFUTES）`** | 红标删除线永久公开，正面回应医院与审稿人质疑 |
| **`HYP-BAICD-FXR-OSM-AXIS`** | `UC_019` 等无应答株聚于 `baiCD` 缺失支，伴随 `NR1H4 (-2.65)`、`TJP1 (-1.74)` 坍塌与 `OSM (+3.18)` 飙升 | **`数据支持（SUPPORTS）`** | 跨菌株树、代谢组、黏膜转录组一致收敛的主机制轴 |
| **`HYP-CRYPT-FXR-PROTEIN-IHC`** | 当前对象空间仅含转录组与代谢组数据，未测结肠隐窝免疫组化核染色评分 | **`暂未测量（UNMEASURED）`** | 诚实划定证据边界，写入论文局限段，严禁越界外推 |

![图 4 · 能力主线 ③：沈禾指令 Agent 调台账回炉证伪批次偏倚，ibd3 与 ibd4 双图并排十字聚光 OSM / UC_019，右栏反挑樱桃面板强制三态并列展示「已排除 / 数据支持 / 暂未测量」与 6/7 图足迹](assets/ibd/fig03_cap3_dual_stage_epistemic.png)

<details>
<summary>⚙ 幕后记录 · 能力 ③ Agent 调用的 Gloss MCP 四层认识论写入与确定性回炉（技术复现）</summary>

```bash
# Agent 通过 gloss_work MCP 工具（等价 CLI）挂载外部依据并执行确定性回炉核验
glt work add-evidence showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss \
  --domain local_field --title "36例UC队列测序批次与baiCD qPCR台账" \
  --source-uri "lab_notes/ibd_batch_baicd_qc.csv" --anchors '{"entity_ids":["UC_019","DCA_SecondaryBA"]}'

glt work add-hypothesis showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss \
  --id HYP-WINTER-BATCH-BIAS --statement "UC_019次级胆汁酸下跌源于冬季Batch_2批次偏倚" \
  --check '{"method":"batch_confounder_check","table_id":"anno_top_Z_score","confounder_column":"Seq_Batch","suspected_value":"Batch_2"}'
```

- **严格分层**：`evidence.json`、`hypotheses.json`、`decisions.json` 全部落盘在旁侧 `.gloss.work/`，绝不污染只读 `.gloss/` 源晶核。

</details>

---

## 主线四｜跨图语义关系图 v2.0（`关系图`）：补入新队列后，让 Agent 建网、让雷达自动抓反号与过时结论

**要解决的痛点**：截稿前夜，兄弟医院突然送来 **10 例外部验证患者（`UC_037`–`UC_046`）**。把队列从 36 例扩到 46 例、多出一张 `v2` 新热图之后，最怕两件事没人发现：一是新老版本间某个基因因为重新标准化出现数值正负号反转；二是绑定在 36 例旧图上的结论忘了在新数据上复核。

陈屿把新质控表扔进目录，直接对着 AI 助手下达了扩队列与跨图扫雷指令：

> [!NOTE]
> **人 ⇄ Agent 协同实录 · 派生 v2 晶核与语义图谱 v2.0 双雷达排雷**
> - **陈屿 → AI Agent**：「兄弟医院刚补来 10 例外部验证患者（`UC_037`–`UC_046`）！帮我基于 36 例旧热图 `ibd4` 派生编译一版 46 例的 `ibd4_v2` 晶核，然后重建整个课题的跨图语义图谱 v2.0——重点帮我扫一遍：加了新样本后，有没有哪个指标正负号翻车，或者哪条旧假说需要重审？」
> - **AI Agent**（后台调用 `R gloss(ht_v2, parent = b4)` + `gloss_graph`）：「46 例派生晶核 `ibd4_v2` 与 `Graph v2.0.0` 已构建完成（共 7 颗晶核、11 条跨图关系）。图谱双雷达自动拉响两类预警，我已原样保留等你亲自把关：① **双哈希跨版本假说过时预警（3 项）**——原绑定在 36 例旧热图上的三条假说因 `ibd4_v2` 派生全部亮黄标为 **`待在新版复核`**；② **跨图符号反转告警（2 处）**——变量桥接检出 `OSMR @ UC_010`（`+1.04 → -2.04`）与 `S100A8 @ UC_025`（`-0.75 → +0.64`）跨版本反号。切到顶栏「关系图」点任意告警行就能直接跳双图并排核对。」

陈屿点开顶栏第四态——**`关系图`（`figure-graph`）**，整座课题 7 颗晶核瞬间化作一张**可拖拽、60fps 动态重路由的实时矢量拓扑网**：

1. **四类跨图关系零手工自动连网**：青色箭头标出 **`宏微展开（expands_to）`**（通路图 `ibd1` 展开为 `ibd2` 12 实体、`ibd3` 14 实体与 `ibd4` 12 实体），蓝色弧线标出 **`共享实体（shares_domain）`**（热图与进化树共享 30 实体），红紫虚线精准锁定 **`v2 演化派生 · 2 反转（derived_from + sign_flip）`**（`ibd4_v2 → ibd4`）。拖动任意图卡时，原位亮起虚线占位锚框且贝塞尔连线实时重排；顶部搜索框输入 `UC_019` 即可点亮该病例穿越全课题的轨迹；
2. **双哈希过时预警 + 符号反转直跳双图核验**：右侧 **`跨版本假说过时预警 (3)`** 杜绝“数据已换 v2、正文还在抄 v1 结论”的暗雷；点击 **`跨图符号反转告警 (2)`** 中的 `OSMR @ UC_010`，画布一键跳回工作台将 `ibd4` 与 `ibd4_v2` 并排钉选——当场确认只是扩队列重新 Z-score 中心化引起的边界样本波动，而核心耐药患者 `UC_019` 全指标稳如磐石！

![图 5 · 能力主线 ④：陈屿指挥 Agent 派生 46 例 v2 晶核并构建语义图谱 v2.0，顶栏切入「关系图」一眼看清 7 颗晶核演化与展开拓扑，右栏同步呈现 3 项双哈希过时预警与 2 处跨图符号反转告警](assets/ibd/fig04_cap4_semantic_graph_v2.png)

<details>
<summary>⚙ 幕后记录 · 能力 ④ Agent 写入血缘指针并构建四层语义图谱 v2.0（技术复现）</summary>

```r
# Agent 在编译 46 例新热图时声明 parent = b4，自动写入不可伪造的父子血缘指纹
b4_v2 <- gloss(ht_v2, sources = "04_cohort_heatmap.R", width = 9.8, height = 5.8, parent = b4)
gl_asset_bundle(b4_v2, path = "showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap_v2.gloss")
```

```bash
# Agent 调用 gloss_graph / CLI 重建全课题跨图语义网（7 图 / 306 节点 / 813 边 / 2 符号反转 / 3 过时假说）
glt graph build showcase/output_ibd_story
```

- **防洗白双哈希机制**：`claim_ledger` 分别锁定稳定锚定哈希 `anchor_hash` 与定量实质签名 `substantive_sig`，仅润色文案不重验新晶核数据无法“洗白”过时警告。

</details>

---

## 主线五｜受约束智能改版、零鬼影精修与无损重放：AI 批量改版过门禁，人类拉卷帘收官

**要解决的痛点**：投稿 *Gut* 要改双栏色盲配色、网络图有 18 组带白边描边的重叠文字、46 例新热图列序全部洗牌——以前让 AI 改 R 绘图代码经常改漏图例或把生存曲线删失 `+` 号搞丢，导进 Illustrator 又怕手滑拖偏数据点。

这一次，陈屿只发了一句话，让 Agent 通过受约束视图编译器批量执行改版、审计与跨队列重放：

> [!NOTE]
> **人 ⇄ Agent 协同实录 · 批量色盲改版、保真门禁与 2 秒无损重放**
> - **陈屿 → AI Agent**：「按 *Gut* 排版规范，帮我把 36 例热图（`ibd4`）和 52 周生存曲线（`ibd6`）批量编译成双栏 Okabe-Ito 色盲友好版，再把这套色盲规范直接无损重放到刚出的 46 例 `v2` 验证热图上。记住：生存曲线必须护住全部删失 `+` 号并核准 `cohort_n = 36`。」
> - **AI Agent**（后台调用 `gloss_compile_view` + `gloss_replay_view` + `gloss_audit`）：「三套双栏色盲视图全部编译完成并通过数学保真门禁——全图数据坐标几何偏差 `Δ = 0.000 pt`，图例与临床注释轨 100% 原子双射同步，52 周生存曲线删失 `+` 标记完好且 `cohort_n = 36` 审计 `PASS`。46 例新热图凭稳定语义键仅耗时 2 秒即完成无损重放（只读 `.gloss/` 零改动）。画布右上角已就绪 `⇆ 对比原图` 全彩卷帘供你验收；网络图里重叠的 18 处白边文字我给你留了自由排版权，切入「编辑排版」一键拉开就行。」

1. **拉全彩卷帘验配色 + 查诚实核验回执**：陈屿在 36 例热图框右上角点亮 **`双栏色盲版`** 并拉开 **`⇆ 对比原图`** 全彩卷帘——左半边原图红绿注释轨与右半边蓝橙青紫色盲版严丝合缝；右侧 **`版本与核验`** 清晰记录 `sha256:82df7f0d...`、`文件完整性：未篡改（14 项已核对）`、`几何位置偏差：0.000 pt`，并克制声明该校验仅覆盖成图渲染层，科学方法仍由研究者与审稿人把关；

![图 6 · 能力主线 ⑤（上）：Agent 批量编译色盲双栏版并通过保真门禁，陈屿在 36 例热图拉开「⇆ 对比原图」全彩卷帘逐轨核对图例，右栏「版本与核验」呈现 0.000 pt 几何零偏移与诚实边界](assets/ibd/fig05_cap5_curtain_and_trust.png)

2. **「审阅 / 编辑」双态分离 + 白边零鬼影精修 + 46 例重放验收**：平时安静看图，需要微调排版时沈禾在顶栏一键切入 **`编辑排版`**，对 `ibd3` 网络图点下 **`自动拉开重叠文字`**——画布自动聚类 18 处 `geom_text_repel` 白边描边锁步同步、零鬼影，数据节点坐标物理锁死；右侧并排的 **46 例外部验证热图（`ibd4_v2`）** 经 Agent 重放后，新增的 `Batch_ExtVal` 验证轨与全部色盲色阶一步到位、零返工！

![图 7 · 能力主线 ⑤（下）：沈禾按需切入「编辑排版」对 ibd3 网络图一键完成 18 处白边同步避让（Δ=0.000pt），右侧并排验收 Agent 经 glt view replay 2 秒无损重放的 46 例外部验证色盲热图](assets/ibd/fig06_cap5_edit_mode_and_v2_replay.png)

<details>
<summary>⚙ 幕后记录 · 能力 ⑤ Agent 调用的视图编译、重放与 KM 审计命令（技术复现）</summary>

```bash
# Agent 通过 gloss_compile_view / gloss_replay_view / gloss_audit MCP 工具执行（等价 CLI）
glt view compile showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss \
  --view-id gut_double_cb --profile nature-double --ops '[{"op":"remap_palette","palette":"okabe-ito"}]'
glt view compile showcase/output_ibd_story/ibd6_relapse_km.gloss \
  --view-id gut_double_cb --profile nature-double --ops '[{"op":"remap_palette","palette":"okabe-ito"}]'
glt view replay showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss.view/specs/gut_double_cb.json \
  --on showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap_v2.gloss --view-id gut_double_cb_v2
glt audit showcase/output_ibd_story/ibd6_relapse_km.gloss --claims '[{"id":"c_km_36","table":"raw","op":"nrow","expected":36}]'
```

- **人机分工边界**：Agent 负责按期刊契约批量编译与跨队列重放，人类保留最后一厘米的审美微调权（白边零鬼影避让与拖拽），二者共同受 `locked` 数据坐标锁与数学保真回执约束。

</details>

---

## 主线六｜一核多态交付：一句话让 Agent 编出期刊「组图版」与组会「叙事版」

**要解决的痛点**：图都修好了，以前还要花半天拼论文附件图、截静图贴周一早上的组会 PPT，而且论文里几百字的图注永远是和图面割裂的“死文字”。

沈禾再次开口，一句话指挥 Agent 为同一份只读对象空间编译出两套可热切换的出版与汇报壳层：

> [!NOTE]
> **人 ⇄ Agent 协同实录 · 零截图生成期刊交互组图与 4 步组会汇报版**
> - **沈禾 → AI Agent**：「明天上午要开定稿组会、下午就要投 *Gut*，别让我再截静图贴 PPT 了。帮我直接用 `gloss-living/v1` 给这 7 颗晶核配两套呈现壳层：① 按 `(ibd1 | ibd2) / (ibd4 | ibd5)` 排成带活体交互图注的出版「组图版」，把 `UC_019`、`TJP1`、`OSM` 和三条假说全做成能点亮原图的胶囊；② 按我们破案的逻辑拆成 4 步「叙事版」，方便我组会一步步讲。」
> - **AI Agent**（后台调用 `gloss_artifact(action="put", kind="living_spec")`）：「活图排版与叙事规范已过 6 重门控与图注零悬空引用校验——正文里全部 `@figure / @entity / @hypothesis / @evidence` 胶囊均 100% 绑定真实晶核与工作区记录。现在顶栏点「组图版」就是白底出版级 `A/B/C/D` 四联交互图，点「叙事版」直接按 4 步同步切图开讲。」

1. **期刊交互「组图版」（`manuscript-plate`）**：白底出版级 **`A / B / C / D`** 四联图（支持一键切换深色主题）整齐呈现——面板 **B（GSEA）** 坐标系内绘出实时橙色虚线 **`ThresholdRule`（`Rank ≥ 12,000`）**；最下方 **活体交互图注（Living Figure Legend）** 中点击 **`UC_019`** 胶囊，面板 **C（36 例热图）** 的 `UC_019` 整列与面板 **D（28 株梭菌树）** 的 `C_scindens_UC019` 瞬间同步聚光，图注正下方即时弹出真值读数条（`Calprotectin=1840 · Response=NonResponder · baiCD=baiCD_Deleted · Seq_Batch=Batch_2`）与 **`在工作台看全表`** 按钮；

![图 8 · 能力主线 ⑥（上）：沈禾一句话指令 Agent 编排「组图版（manuscript-plate）」，拼版代数排出 A/B/C/D 四联图（含面板 B 橙色虚线 ThresholdRule），点击活体图注 @entity(UC_019) 同步点亮面板 C/D 并直出真值](assets/ibd/fig07_cap6_manuscript_plate_living_legend.png)

2. **组会步进「叙事版」（`scrolly-story`）**：顶栏一键切入 **`叙事版`**，左侧清晰列出 **4 步科学发现叙事步进卡**。沈禾讲到 **`STEP 3 跨图对撞证伪批次偏倚并锁死主轴`** 时，右侧自动联动热图与进化树双面板聚光并铺开三态假说对撞卡——台下随时发问，主讲人当场点图穿透原表，彻底告别死 PPT。

![图 9 · 能力主线 ⑥（下）：顶栏切入 Agent 编排的「叙事版（scrolly-story）」，左侧 4 步科学追问步进卡演进至 STEP 3，右侧自动联动双面板聚光与三态假说对撞核验](assets/ibd/fig08_cap6_scrolly_story_deck.png)

<details>
<summary>⚙ 幕后记录 · 能力 ⑥ Agent 持久化活图语法与零悬空图注引用校验（技术复现）</summary>

```bash
# Agent 通过 gloss_artifact MCP 工具（等价 CLI）写入并通过 6 重门控校验
glt artifact put showcase/output_ibd_story --id ibd-living-plate-spec --kind living_spec --slot headless --file ibd_living_spec.json
```

- **防幻觉引用门控**：若 Agent 在活体图注里写错任何一个 `@entity(...)`、`@hypothesis(...)` 或 `@evidence(...)` 编号，门禁会直接返回 `ERR_GRAMMAR_EPISTEMIC_IMBALANCE` 迫使 Agent 核对真值表后重交，确保论文图注零胡编。

</details>

---

## 主线七｜`1.12 MB` 离线活图打包与断网高铁 `1.6 KB` 审稿回执：无 Agent 也能审，回传再交 Agent 秒合流

**要解决的痛点**：课题进入投稿终审，导师**许教授**正在返程高铁上全程断网——笔记本没装 R、连不上服务器、也不需要打开任何 AI 聊天框。怎么让导师在纯离线状态下丝滑审完全套图，又能把带精确坐标的审改意见无损传回给实验室的 AI 工作台闭环处理？

出发前夜，陈屿一句话让 Agent 完成双档极致瘦身打包：

> [!NOTE]
> **人 ⇄ Agent 协同实录（上）· 双档 Gzip 极致瘦身打包**
> - **陈屿 → AI Agent**：「许教授明早坐高铁全程断网、电脑没装 R。帮我把整套 7 图多组学对象空间压成微信能秒发的离线活图（默认打开组图版方便导师一页通览），再顺手打一份单图轻量热图审阅包。」
> - **AI Agent**（后台调用 `gloss_export_living(compress=True)`）：「已完成主图去重、副图瘦身与原生 Gzip 打包：① 7 图全课题离线活图仅 **`1.12 MB`（`1,148.0 KB`）**，含全部矢量底图、原始表、绘图代码、色盲视图、关系图 v2.0 与 4 步叙事；② 单图轻量审阅包仅 **`713.3 KB`**。导师断网双击 `file://` 毫秒级解压打开，写完批注一键导出 `~2 KB` 回执发回群里就行。」

1. **高铁断网 `file://` 纯离线审阅（零网络 · 零 R · 零 AI 依赖）**：隧道里手机信号归零，许教授双击微信保存的 `1.12 MB` 活图文件，浏览器瞬间在清爽的 **`组图版`** 下展开全套 7 图（切入工作台也默认安静的 `审阅模式`，14 寸窄屏自动让位防挤压）。他在图上验完色盲图例、活体图注与谦逊克制的 **`绘图未篡改`** 边界声明，直接在图元上点开浮窗写下两条终审意见——顶部立刻浮现醒目的 **`离线批注回执横幅`**（自动暂存 `localStorage` 防误关丢失）。许教授轻点 **`导出批注回执 (.json)`**，只生成一个 **`1.6 KB`（`1,671 字节`）** 的结构化小文件 `prof_xu_hsr_review.gloss-comments.json`，出站恢复信号随手甩进课题组微信群；

![图 10 · 能力主线 ⑦（上）：许教授在断网高铁双击 file:// 打开 1.12 MB 离线活图，零网络零 R 在组图版离线落钉，顶部自动浮现跨形态离线批注横幅，一键导出仅 1.6 KB 的结构化批注回执](assets/ibd/fig09_cap7_offline_plate_review_bar.png)

2. **收到 `1.6 KB` 回执后，沈禾一句话交由 Agent 合入、核表、回复翻绿定稿**：

> [!NOTE]
> **人 ⇄ Agent 协同实录（下）· 幂等合入回执、核查临床台账与投前终审**
> - **沈禾 → AI Agent**：「许教授刚从高铁发回 `1.6 KB` 的离线批注回执 `prof_xu_hsr_review.gloss-comments.json`！帮我无损合进课题工作区，按他批注里追问的两件事去临床原表核实一下：`UC_019` 基线 Mayo 内镜评分是多少、外部验证队 10 例患者入组前 8 周有没有用过广谱抗生素？核清楚后把结果回复进这两条图钉并翻绿关闭，最后再帮我跑一遍投前全量完整性审计。」
> - **AI Agent**（后台调用 `gloss_comment(import)` → `gloss_query` → `gloss_comment(reply, resolve=True)` → `gloss_audit`）：「导师回执已幂等合入 `.gloss.work/comments.json`（7 颗只读 `.gloss/` 源晶核 SHA-256 指纹零变动）。对照临床台账核实完毕：① `UC_019` 基线 Mayo 内镜评分为 3 分、`baiCD` qPCR 40 循环未检出；② 外部验证队 `UC_037`–`UC_046` 全部 10 例入组前 8 周均无广谱抗生素暴露；③ 已在讨论段写明隐窝 FXR 免疫组化未测边界。`CMT-XU-01` 与 `CMT-XU-02` 已署名回复并翻绿关闭，投前全量 SHA-256 与几何保真审计全部 `PASS`，可以正式投向 *Gut*！」

![图 11 · 能力主线 ⑦（下）：沈禾指令 Agent 幂等合入 1.6 KB 导师回执并核表答复，右栏清晰记录「许教授 → 陈屿 & 沈禾」完整审改闭环，图面图钉翻绿打勾且顶栏「绘图未篡改」稳守绿灯](assets/ibd/fig10_cap7_receipt_merged_resolved.png)

<details>
<summary>⚙ 幕后记录 · 能力 ⑦ Agent 后台执行的双档离线打包、回执合入与投前审计（技术复现）</summary>

```bash
# 1. Agent 调用 gloss_export_living 导出 1.12 MB 全集活图与 713.3 KB 单图审阅包
glt export-living showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss \
  --project-dir showcase/output_ibd_story --compress --surface manuscript-plate \
  -o showcase/output_ibd_story/IBD_AntiTNF_MultiOmics_Living_Unit.gloss.html
glt export-living showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss \
  --single-figure --compress --surface workbench \
  -o showcase/output_ibd_story/IBD_Heatmap_Single_Review.gloss.html

# 2. Agent 调用 gloss_comment(import / reply) 合入 1,671 B 导师回执并翻绿解决（只读 .gloss/ 零改动）
glt comment import showcase/output_ibd_story showcase/output_ibd_story/prof_xu_hsr_review.gloss-comments.json
glt comment reply showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss CMT-XU-01 \
  --author "陈屿 & 沈禾" --resolve \
  --body "已对照临床原表复核：UC_019 基线 Mayo 内镜评分 = 3 分、baiCD qPCR 40 循环未检出；外部验证队 UC_037–UC_046 全部 10 例入组前 8 周均无广谱抗生素暴露，已写入方法与图注。"

# 3. 投前全量指纹与几何保真复检
glt audit showcase/output_ibd_story/ibd4_cohort_multiomics_heatmap.gloss
```

</details>

---

## 结语：AI 时代「人 × Agent × Gloss」七大核心能力分工全景

整场从发现异常病例到正式投稿的旅程里，**没有一个人手写冗长绘图代码或死记命令行参数**——人类专注提出科学追问、亲自验真与做出裁决，AI Agent 承担全部繁重执行，而 **Gloss** 则是把二者牢牢锚定在硬事实上的共同操作系统：

| 主线阶段 | 人类自然语言指挥 | Agent 调用的 Gloss 核心能力 | 人类在画布上的验真与实测结果 |
| :--- | :--- | :--- | :--- |
| **① 建核与护栏** | “跑富集图进 Gloss，顺便查 `ZO-1` 去哪了” | 只读 `.gloss/`、`gloss_audit`、`FunnelStepBar`、零代码源码 | 顶栏直显 `筛选提示 · 482→20`；`n < 3` 自动降级防伪对比 |
| **② 活图语法** | “按 `gloss-living/v1` 给进化树配不删点交互” | 6 重编译门控、`CladeHotspots`、`CutoffGate`、`GroupContrastCard` | 直点节点 32 秒出亚簇构成与 `Δ中位 -33.90 µM`，保分母不删点 |
| **③ 跨图与认知** | “调台账回炉核查批次偏倚，别藏阴性结果” | `gloss_work` 四层账本、`EpistemicBalanceTree`、`EntityMetroStrip` | `UC_019 / OSM` 双图十字聚光；强制并列支持/已排除/暂未测 |
| **④ 语义关系图** | “派生 46 例 v2 热图，扫一遍反号与过时结论” | `parent` 血缘、语义图谱 v2.0（`figure-graph`）、双雷达审计 | 7 图自动织出 11 条关系，拉响 `2` 处符号反转与 `3` 项过时预警 |
| **⑤ 改版与重放** | “批量转双栏色盲、护住 KM 删失并重放 46 例” | `gloss_compile_view`、`gloss_replay_view`、安全编辑契约 | 全彩卷帘逐轨验 `Δ = 0.000 pt`；18 处白边避让零鬼影；`2 秒` 重放 |
| **⑥ 一核多态** | “别贴 PPT 了，直接编出组图版与 4 步叙事版” | `gloss-living/v1` 拼版代数、`组图版` 活体图注、`叙事版` | 零悬空 `@entity` 跨面板聚光弹出真值；4 步组会实时联动汇报 |
| **⑦ 离线闭环** | “打包发断网高铁导师；收到 1.6 KB 回执帮我合入核表” | Gzip 双档 `gloss_export_living`、`#offline-review-bar`、`gloss_comment` | 7 图活图 **`1.12 MB`**（单图 **`713.3 KB`**），回执仅 **`1.6 KB`** 一键翻绿 |
