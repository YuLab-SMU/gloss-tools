# `evals` — Empirical Benchmark Suite (Flat Image vs. `.gloss` Crystal Pipeline)

公开、可一键复现、纯确定性自动评分（Zero Subjective LLM-Judge）的四维受控评测套件，量化对比 **Baseline（高清 PNG / 裸 SVG + 前沿多模态模型）**、**无门控裸文件读取** 与 **`gloss-tools` 晶核门控管道** 的真实表现差距。

详细任务矩阵与指标定义见 [`docs/modules/06-showcase-and-evals.md`](../docs/modules/06-showcase-and-evals.md)：

1. **Task 1 — 跨源异常归因与防泛化幻觉**：考察真实机制召回率、实验日志伪混杂假说证伪率（Confounder Rejection Rate）与未验真文献幻觉率；
2. **Task 2 — 语义级智能排版与数据零失真率**：考察期刊换装、色盲同步换色与避让打标后的几何零失真合规率（`Δ < 10^-3 pt`）、语义同步准确率与跨版本重放成功率；
3. **Task 3 — 静默丢行与入图漏斗检出率**：考察对入图前过滤、`NA` 缺失丢弃、`scale limits` 越界硬裁剪与光栅化点层的精确召回率；
4. **Task 4 — 复杂坐标系读数与统计口径对账**：考察在对数轴、多面板与 SD / SE / 95% CI 混合场景下的定量声明核验 F1 与数值相对误差。
