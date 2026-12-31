# 用 gloss-tools 读三张 clusterProfiler 研究图

[在线交互](https://yulab-smu.top/gloss-tools/studies.html) · [GO 富集](https://yulab-smu.top/gloss-tools/studies.html#dose) · [百香果花柱](https://yulab-smu.top/gloss-tools/studies.html#flower) · [杨树与干旱](https://yulab-smu.top/gloss-tools/studies.html#poplar)

每个 ZIP 只包含一张新生成的只读 `.gloss/` 图。点击图上的点查看绘图行，或在 Gloss 画布中打开「查看原始字段」。下载的离线对照表只含该案例预选的两个条目，完整绘图数据由 CSV 单独提供。

## 数据和可解释范围

### 01　GO 生物过程富集 · 实际重算

从 `clusterProfiler-agent/tmp/inputs/de_entrez.txt` 读取 100 个 Entrez ID，顺序与 [DOSE 的 geneList](https://yulab-smu.top/biomedical-knowledge-mining-book/interpretation.html) 前 100 名相同。用 [clusterProfiler](https://bioconductor.org/packages/clusterProfiler) 的 `enrichGO` 运行 BP 过度表示分析。使用默认注释背景，P 阈值为 0.05，按 BH 校正，q 阈值为 0.2。输出的 GeneRatio 分母为 99，BgRatio 分母为 18,860。

按 GO ID 对齐 `tests/data/ref_enrichGO_BP.csv`，267 项的名称、两种比例和命中数全部匹配，校正后 P 值的最大绝对差为 5.030698 × 10⁻¹⁷。重算环境为 R 4.5.2、clusterProfiler 4.18.2、DOSE 4.4.0、org.Hs.eg.db 和 GO.db 3.22.0。更新注释版本可能改变结果。

图上横轴为富集倍数，对数刻度以 2 为底。纵轴为 −log₁₀(BH 校正后 P)。这些数值描述所选基因集相对于背景的富集情况，不能直接推断因果机制。

### 02　百香果花柱 · 表 2 重绘

数据来自 [Gao 等，BMC Plant Biology 25, 1468 (2025)，表 2](https://doi.org/10.1186/s12870-025-07431-8)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。[原表](https://pmc.ncbi.nlm.nih.gov/articles/PMC12574184/#Tab2) 节选 16 个基因。研究中使用 clusterProfiler 展示富集结果。

保留 T1（盛开）、T2（30 分钟）、T5（120 分钟）的 FPKM 和作者报告的两次 log₂FC 与 FDR。补齐合并的通路名，规范负号，每个基因展开为两个对比点，保留完整 ID。首次比较中 16 个基因均上升，随后 13 个下降。结果仅适用于表中条目，未重跑测序分析。

### 03　杨树干旱响应 · 表 1 重绘

数据来自 [Peña-Ponton 等，Journal of Experimental Botany 75 (2024)，表 1](https://doi.org/10.1093/jxb/erae262)，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。作者使用 clusterProfiler 进行 GO 富集分析。

将[原表](https://pmc.ncbi.nlm.nih.gov/articles/PMC11427840/#T1)的 32 个条目与 7 个基因集转为 224 个点，按原顺序转置。原表的 × 记为 `marked`（原表注明 P < 0.05），空白记为 `blank`，不赋予效应量或 P 值。CHH-DMRs 一列是选取比较条目的依据。图中只保留发表的标记，未重算富集。

## 从快照构建和验证

在仓库根目录执行。构建只需 Python 3.11 或更新版本。浏览器测试另需 Playwright 和 Chromium。

```sh
python3 scripts/build_pages.py --out dist/pages
python3 scripts/verify_studies.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist/pages
```

打开 [本地案例](http://127.0.0.1:8000/studies.html)。`publish.py` 用 gloss-tools v0.8.0 首次完成以下核对，每次构建都以当前工作树的引擎重新验证。

| 图 | SVG 点与原始行逐一对应 | 核对项通过 | 离线对照行 |
| --- | ---: | ---: | ---: |
| dose | 267 | 5 | 2 |
| flower | 32 | 3 | 4 |
| poplar | 224 | 3 | 14 |

引擎检查清单摘要、缺失行、裁剪和数值声明。构建程序沿 SVG 元素、图层行、绘图原表行逐级绑定点击位置。每组预选条目通过 `answer_context`、`save_unit`、`project_unit` 和 `export_unit` 输出限定字段的审阅副本。完整画布通过 `export_living_unit` 另行导出并核验解包结果。

## 从本地源重新采集

需要相邻的两个输入目录和上述 R 环境。两份开放许可的 XML 文件位于 `clusterprofiler-articles/data/fulltext/`。在单独的 R 进程中用 gloss 0.2.0 和 ggplot2 4.0.3.9000 编图。若已安装 gloss，可省略 `GLOSS_R_PATH`。

```sh
out=$(mktemp -d)
case_dir=showcase/clusterprofiler
Rscript --vanilla "$case_dir/recompute.R" ../clusterProfiler-agent "$out"
python3 "$case_dir/extract.py" ../clusterprofiler-articles "$out"
GLOSS_R_PATH=../gloss Rscript --vanilla -e 'source("showcase/clusterprofiler/capture.R")' "$out"
for name in dose flower poplar; do
  unzip -p "$case_dir/$name.zip" "$name.gloss/tables/raw.csv" | cmp - "$out/$name.gloss/tables/raw.csv"
done
```

比较绘图表可以避开采集时间等会话差异。本次读入的文件摘要如下，可用于排查本地版本差异。

```text
f812fc68a5cf7c9e8041e76984f3d821221f027dde92193fc4dabbaa8a648828  PMC12574184.xml
ad01e7633ce7e1dd46eb32229c94d86eb62e0095b93df2f31f548dfd5e5100b0  PMC11427840.xml
e11c0b8710a894bc52837f5c1c20d2ff5669272f8cb5d279dc27fb0468a72b6b  de_entrez.txt
f485f9871da5716196473f4c09c32e48922847a21cbd8e2c030f72c08ab0b8b9  ref_enrichGO_BP.csv
```
