# 模块 03：视觉焦点探针、认知挂靠与跨图证据网规范（`.gloss.work` & `.gloss-project.json`）

- **所属代码包**：`packages/engine`（核心子模块：`focus.py`、`workspace.py`、`reverify.py`、`project_graph.py`）
- **关联资产**：`<fig>.gloss/`（只读源图） + `<fig>.gloss.work/`（旁侧认知生长层） + `.gloss-project.json`（跨图实体与谱系索引）

---

## 1. 模块定位：让视觉直觉获得数据地址，让外部知识回到硬数据验真

如果 `gloss` 只用来查图内数字和改图排版，视角仍困在单张图框之内。在真实研究中，**图负责显影“哪里反常、哪里有张力”，而解释这个反常的因果线索散落在图框之外的实验现场与世界知识中**。

本模块将 `.gloss` 落到实处地打造为**开放世界认知网络的“硬事实锚点”**，完整支撑“人 · 图 · Agent · 外部信息”的四步科学发现循环：

```mermaid
flowchart TB
  Step1["1. 凝视与点火\n研究者或 Agent 在图面锁定反常局部\n（离群点簇 · 热图特异分支 · 生存曲线交叉段）"]
  Step2["2. Gloss 对象解码（Focus Probe）\n瞬间还原为精确外部寻址探针：\n实体 ID · 原始行号 · 组内偏离度 · 漏画同伴 · 计算边界"]
  Step3A["3a. 向内翻私有现场\nELN 实验记录 · 临床随访表\n测序质控单 · Git 代码演化"]
  Step3B["3b. 向外查公共世界\n最新预印本与文献 · 代谢/信号通路库\n药物敏感库 · 公开队列对照"]
  Step3C["3c. 强制回炉硬数据证伪（关键筛子！）\n回到本图账本与全课题跨图矩阵核查：\nsupports（证实）| refutes（证伪排除）| unmeasured（未测）"]
  Step4["4. 挂靠沉淀与图表派生演化\n人类专家做出科学裁决，将证据链与排除项挂回图元，\n并触发分层重算长出下一颗验证图表对象"]

  Step1 --> Step2
  Step2 --> Step3A & Step3B
  Step3A & Step3B --> Step3C
  Step3C --> Step4
  Step4 -.->|"parent_capture_id + 共享实体"| Step1
```

---

## 2. 双向寻址探针协议（Bidirectional Focus Probe）

普通图像最大的问题是“没有地址”——人只能说“右上角那几个红点”。`focus.py` 建立图面视觉空间与底层实体空间之间的双向精确翻译。

### 2.1 正向解码：从视觉焦点到外部寻址探针（Visual → `FocusProbe`）
支持四种输入选择器，兼容普通矢量图层与十万点级光栅化图层（`rasterized: true`）：
1. **画布框选或套索（`box` / `polygon` in pt or normalized `[0,1]`）**：自动结合面板视口与逆比例尺变换，命中区域内的全部矢量图元及光栅化空间索引行；
2. **语义图元或结构切片（`mark_ids[]` / `tree_node_id` / `panel_id + group`）**：直接定位散点簇、箱线图某组，或利用 `ir.trees` 与 `built_row_id` + `built_col_id` 双轴映射一键点选 `ComplexHeatmap` 的特定行列聚类子树及局部矩阵块；
3. **数值/时间窗口（`data_range`）**：例如定位生存曲线第 `6–9` 个月发生交叉的风险集样本。

解码生成的 `FocusProbe`（同步写入 `<fig>.gloss.work/focus.json`）不仅返回原始行号，还直接组装好供 Agent 出击外部世界的**高信噪比寻址包**：
- **核心实体身份（`entities`）**：如 `{"patient_id": ["P047", "P048", "P049", "P050"], "batch_id": ["B1", "B2", "B4"]}`；
- **账本内对比画像（`in_bundle_context`）**：
  - 选中样本在 X/Y 主变量上的组内 Z-score、中位数倍数偏离（Fold Change）与百分位；
  - 扫描当前已打包数据表的**其余协变量列**，自动高亮选中子集显著富集或偏离的内部特征（如测序深度、年龄段、基线指标）；
  - **漏画同伴预警（`unrendered_peers`）**：检查同一分组或同一实体集合中，是否有样本因 `NA` 或 `oob` 越界裁剪未出现在画面上；
- **生成边界条件（`generation_constraints`）**：对应图层使用的统计函数、坐标变换与上游 `data_funnel` 过滤表达式。

### 2.2 反向投射：从实体/表行到图面空间定位（Entities/Rows → Visual Overlay）
当研究者在临床表格、质控日志或另一张热图中筛出若干可疑实体（如 `patient_id in ["P047", "P051"]`）时，反向探针立即回答：
1. 这些实体在当前图中对应哪些 `mark_id`、落在哪个面板的什么像素与数据坐标；
2. 若某个目标实体未出现在图面上，精确说明原因（是在入图前被 `filter()` 剔除，还是在图内因 `ylim` 越界被裁掉）；
3. 一键生成非破坏性的高亮叠加规范（可直接送入 [模块 02](02-semantic-view-engine.md) 渲染出背景压暗、目标样本高亮打标的定位图）。

---

## 3. `<fig>.gloss.work/` 四层认识论卫生数据规范

为防止 Agent 的搜索摘要与底层计算事实混杂污染，旁侧工作目录 `<fig>.gloss.work/` 严格拆分为职责正交的五个 JSON 文件，任何条目均采用稳定 ID 与追加式版本留痕：

```text
fig1_response.gloss.work/
├── workspace.json     # 绑定源对象 capture_id 与 manifest_sha256，防止源图替换后错位挂靠
├── focus.json         # 当前与历史保存的视觉焦点选区及解码后的 FocusProbe 列表
├── evidence.json      # 第 2 层：来自私有现场与公共世界的带出处外部证据条目
├── hypotheses.json    # 第 3 层：候选解释机制 + 回炉硬数据核验结果（含已证伪/未测项）
└── decisions.json     # 第 4 层：人类研究者的科学裁决、审阅签核与下游衍生Gloss 对象链接
```

### 3.1 `evidence.json` —— 精确锚定、来源可溯的外部证据层
任何外部线索不得笼统地“贴在项目边上”，必须通过 `anchors` 精确挂靠到图面焦点、图元或数据实体上：

```json
{
  "evidence_id": "EV-001",
  "domain": "local_field",
  "category": "lab_notebook",
  "title": "Batch 3 thawing delay note",
  "claim_summary": "Run log notes Batch 3 plasma tubes thawed 35 min longer at room temperature.",
  "source_uri": "file:///lab-notes/2026-10-14-run3.md#L42-L46",
  "retrieved_at": "2026-11-27T06:10:00Z",
  "added_by": "agent:claude-science",
  "anchors": {
    "focus_id": "FOC-01",
    "entity_role": "patient_id",
    "entity_ids": ["P047", "P048", "P049", "P050"]
  }
}
```
- `domain` 枚举：`local_field`（实验记录本、临床随访、质控单、Git 代码提交差异、讨论纪要）与 `public_world`（同行评审论文 DOI/PMID、预印本、通路/靶点数据库、公开队列）。
- **硬性准入校验**：缺少 `source_uri`、`retrieved_at` 或 `anchors` 的条目将被 `workspace.py` 直接拒绝写入（`ERR_UNANCHORED_EVIDENCE`）。

### 3.2 `hypotheses.json` —— 强制回炉硬数据证伪的假说筛子
这是将 `gloss-tools` 从“资料收集器”升维为“科学认知引擎”的核心设计：**不允许只写猜想而不回查数据；同时完整保留被数据证伪的阴性假说，避免团队重复踩坑。**

```json
{
  "hypothesis_id": "HYP-002",
  "focus_id": "FOC-01",
  "statement": "Bypass receptor AXL upregulation drives non-response in outlier treated patients P047–P050.",
  "supporting_evidence_ids": ["EV-003", "EV-004"],
  "reverification_status": "supports",
  "reverification_checks": [
    {
      "check_id": "CHK-01",
      "target_scope": "cross_figure:fig3_rna_heatmap.gloss",
      "method": "deterministic_table_query",
      "query_summary": "Compare normalized AXL expression between [P047,P048,P049,P050] vs remaining treated responders (n=26)",
      "observed_result": "Outlier group median AXL = 8.42 vs responders 1.95 (4.32x, Mann-Whitney p = 0.0018)",
      "verdict": "supports",
      "verified_at": "2026-11-27T06:12:30Z"
    }
  ]
}
```

回炉验真状态（`reverification_status`）严格限定为四态机：
1. **`pending_check`**：刚提出候选假说，尚未执行数据回查（在 UI 上标为待验草稿，**禁止直接作为结论导出或进入人类采纳签核**）；
2. **`supports`**：经当前图表对象账本或课题跨图 `.gloss` 硬数据定量核查，结果与假说预测一致；
3. **`refutes`**：硬数据直接反驳该假说（例如：怀疑第 3 批样品解冻异常导致 4 人离群，但回查硬数据发现 4 人分属 Batch 1/2/4，且 Batch 3 的 12 名受试者全部正常响应）——**作为“已排除混杂项”永久归档留存**；
4. **`unmeasured`**：核查确认当前项目所有数据集中均未测量验证该假说所需的关键变量（如缺少磷酸化蛋白组数据），明确提示需补充实验而非武断否定。

### 3.3 `decisions.json` —— 人类科学裁决与图表派生演化入口
记录研究者对审计体检单、视图呈现以及假说证据链的最终判断：
- `decision_type`：`hypothesis_ruling` | `audit_signoff` | `view_approval`；
- `disposition`：
  - `accepted`（采纳并沉淀为核心结论）；
  - `ruled_out`（确认为已排除混杂因素）；
  - `parked`（证据不足，暂存挂起）；
  - `spawn_verification`（决定修改分析脚本做分层重算或补充验证图，绑定下游新生成的 `spawned_capture_ids[]`）。

---

## 4. 跨图实体证据网与图表谱系（`.gloss-project.json`）

一个真实课题通常由 10–30 张从不同切面展开的图表（质控图、PCA/UMAP 分群图、差异火山图、多组学聚类热图、Kaplan-Meier 生存图、亚群分层验证图）组成。`project_graph.py` 扫描工作区，将这些孤立Gloss 对象编织成一张轻量、秒级可查的图谱。

### 4.1 双重连接经纬
1. **横向经线——共享真实世界实体（Shared Entity Keys）**  
   通过标准化实体角色与主键（如 `patient_id`、`sample_id`、`gene_symbol`、`cell_cluster`、`batch_id`、`drug_id`）及底层数据源哈希（`domain_sha256`），建立多对多倒排索引：
   - 给定任意一组样本（如临床结局图上无响应的 `P047..P050`），`project_lookup` 一次性拉出它们在全项目所有 `.gloss` 图表中的坐标落点、分组归属、关键数值、是否曾被某张图静默裁掉，以及散落在各图 `.gloss.work/` 中的全部关联现场证据。
2. **纵向纬线——Gloss 对象演化与假说繁衍有向图（Crystal Lineage DAG）**  
   结合 `.gloss/manifest.json` 中的 `parent_capture_id` 与 `.gloss.work/decisions.json` 中的 `spawned_capture_ids`，构建完整的研究演进图谱：
   ```text
   fig1_cohort_qc.gloss
      └── fig2_drug_response.gloss  --(FOC-01 + HYP-002: AXL 耐药亚群假说)-->  fig2b_axl_stratified_km.gloss
   ```

---

## 5. CLI 子命令接口（`glt focus` / `glt work` / `glt project`）

```bash
# 正向解码：由图面区域或图元 ID 生成结构化寻址探针（并可选写入 focus.json）
glt focus decode <fig>.gloss --box 0.65,0.10,0.92,0.35 [--panel panel_1] [--save FOC-01]

# 反向定位：查询目标实体在图中的落点与漏画状态，并可选生成高亮定位视图
glt focus locate <fig>.gloss --entity patient_id=P047,P048,P049,P050 [--render-overlay out.svg]

# 记录带出处外部证据、提交回炉验真假说或写入人类科学裁决
glt work add-evidence <fig>.gloss --from evidence_item.json
glt work add-hypothesis <fig>.gloss --from hypothesis_with_check.json
glt work decide <fig>.gloss --target HYP-002 --disposition accepted --rationale "..." --reviewer "Dr. Lin"

# 构建/刷新全课题跨图实体网，并执行跨图实体穿透查询
glt project index <project_dir>
glt project lookup <project_dir> --entity patient_id=P047,P048,P049,P050 [--include-work]

# 四层多尺度语义关系网（semantic_graph.py v2.0 + 可丢弃 SQLite WAL 缓存 .gloss-cache/semantic-graph.sqlite）
glt graph build <project_dir> [--refresh]
glt graph read <project_dir> [--mode overview|node|bridge|search] [--node-id PHGDH] [--hops 1] [--tree]
glt graph digest <project_dir> --max-tokens 350 --raw   # SessionStart 确定性首跳态势卡（含符号分歧/丢点/过期假说）
```

---

## 6. 四层多尺度语义关系网（`semantic_graph.py` v2.0）

在原有扁平倒排索引之上，`semantic_graph.py` 确定性构建零大模型调用的四层有向属性图，并将紧凑投影同源内嵌至 `.gloss.html`（`envelope.semantic_graph`）与可随时删除重建的 `.gloss-cache/semantic-graph.sqlite`（WAL 模式）：
- **L0（图内懒展开）**：`VisualMark` / `DropGhost` 与底表行绑定；
- **L1（图内结构与变量）**：解析 `ir.trees` 计算 LCA 共聚类兄弟（`co_clustered_with`）、解析 `cnetplot`/`ggtree` 显式拓扑边（`connects_to`）、拆解 `geneID`/`core_enrichment` 集合（`contains_member`）、计算数值变量 MAD 离群与同表相关性；
- **L2（跨图桥接与变量分歧雷达）**：规范化剥离轴计数后缀（如 `CRISPR_KD_MAP2K1\n(35)` → `CRISPR_KD_MAP2K1`），引入泛词惩罚（`Control`/`Cluster_1` $\gamma=0.12$）与加权重叠度门控生成 `expands_to` / `shares_domain` / `derived_from`；跨图对齐共享实体的 1D/2D 数值变量计算 Spearman $\rho$ 并自动检测显著**符号分歧（`contradicts_sign`）**；
- **L3（双哈希认知账本）**：分离稳定身份 `anchor_hash` 与定量实质签名 `substantive_sig`，防止Gloss 对象升级后仅润色假说措辞导致的“静默假新鲜”；
- **四级证据基底（`basis`）**：每条边显式标注 `compiled` | `normalized` | `computed` | `declared`，严守事实与推演边界。
