# 07 · 常见问题与“人话指令”一页速查卡

遇到小疑问时不用翻长文档，在这里 10 秒找到答案；文末附 15 句可直接发给 AI Agent 的科研人话配方。

---

## 一、 课题目录里多出来的几个 `.gloss*` 文件夹是什么？

Agent 帮你画图和迭代时，为了守住“原始数据绝不被篡改”的红线，会自动把文件分开放好。你只需要知道它们的分工：

| 文件 / 文件夹 | 里面是什么 | 能不能删？ | 要不要进 Git？ | 要不要发给导师？ |
| :--- | :--- | :--- | :--- | :--- |
| **`<fig>.gloss/`** | 原始数据表、矢量底图、源码与 SHA-256 校验锁（**只读源图**） | 重新跑 R 可再生；保留它就能随时零失真改版与对账 | 体积小时建议保留，或仅保留 R 脚本 + 重跑生成 | 不需要（导师无法双击文件夹看） |
| **`<fig>.gloss.view/`** | 期刊排版规范（如 Nature 双栏）、衍生 SVG 与保真校验回执 | 删了可让 AI 重编 | 建议进 Git（体积极小，换数据后可一键重放排版） | 不需要 |
| **`<fig>.gloss.work/`** | 你的空间批注、查证记录、待确认队列与 AI 定制微件 | 含人工批注和排查结论，**别误删** | 建议进 Git（纯 JSON/HTML，方便团队接力） | 不需要 |
| **`.gloss-project.json`** | 同目录多张图之间的共享样本/基因轻索引 | 删了会自动重建 | 可选 | 不需要 |
| **`<fig>.gloss.html`** | **单文件离线活图**（给人类直接双击浏览器看的成品） | 随时可重新导出 | 通常放发布目录或补充材料，不必频繁提交 | **发这个！**（建议导出 `review` 审阅版） |

---

## 二、 高频问题快速排查

### 1. 我装了 `gloss-tools`，为什么对 Agent 说“画张火山图”它还是吐了一张普通 PNG？
通常是下面 3 个原因之一：
- **没有重载 MCP**：刚改完 `.mcp.json` / `.cursor/mcp.json` 后需要重启或刷新一次客户端 MCP；
- **当前新项目还没写入默认出图规则**：发给 AI 一句 `请运行 glt rules 帮我把 Gloss 默认出图规则写入当前项目，再跑 glt doctor 检查`；
- **本机没装上游 R 包 `gloss`**：发给 AI 一句 `帮我检查并安装 R 包 YuLab-SMU/gloss`。

### 2. 我电脑没装 R（或平时只做论文核稿/看别人发来的图），能用吗？
**完全可以。** `gloss-tools` 的 Python 引擎、MCP 服务和浏览器画布**零 R 依赖**：你可以直接审阅、审计、改版、对比和导出别人发来的 `.gloss/` 或 `.gloss.html`。只有在需要让 Agent **现场执行 R 代码画新图**时才需要本机有 R + `gloss` 包。

### 3. 导出的 `.gloss.html` 文件有点大，微信或邮箱不好传怎么办？
- 发给导师审阅时，明确对 Agent 说 **“导出单图审阅版（review 模式）”**——它会自动启用压缩、只打包当前单图并剔除冗余预览图与非必需数据列，常见单图通常只有几百 KB 到 2 MB 左右。
- 导师审完后不需要把 `.gloss.html` 传回来，只要点顶栏 **「导出批注回执」** 发回一个 `2 KB` 的 `.json` 文件（或直接点「复制意见」发微信文字）即可。

### 4. 如何把 `.gloss.html` 嵌进 Quarto 报告、Notion 或汇报网页里，且不显得拥挤？
画布容器原生支持**嵌入自适应模式**：
- 放进 `<iframe>` 时会自动识别并切换为精简顶栏，窄宽度下自动折叠视图下拉与悬浮抽屉，缩放全程不重建 SVG；
- 你也可以在 URL 后追加参数精确控制外观：
  - `?chrome=minimal`：极简 38px 控制条（只留图名、视图切换与 `⋯`）；
  - `?chrome=none`：隐藏整条顶栏，只在右上角留一枚轻量悬浮按钮 `⋯ 视图`；
  - `?surface=manuscript-plate` 或 `?surface=figure-graph`：打开时直接进入指定视图形态。

### 5. 我怎么确认 Agent 改完配色或排版后没有把数据改歪？
点画布顶栏的绿色 **「绘图未篡改」** 胶囊，或者在图框右上角点 **「⇆ 对比原图」** 拉动卷帘——每次出版视图编译都会经过独立的仿射保真校验，任何篡改散点坐标、删点或改刻度的行为都会直接报错拦截。

---

## 三、 15 句直接发给 AI Agent 的“科研人话配方”

把下面任意一句按你的文件名改一改，直接发给 Claude Code / Cursor / Codex / Antigravity 即可（全程无需提及 `gloss`）：

| 任务类型 | 中文直接说 | English Equivalent |
| :--- | :--- | :--- |
| **从零画图** | 用 `data/deg.csv` 画一张差异表达火山图，标出 Top 10 基因并在浏览器打开给我看。 | Plot a volcano chart from `data/deg.csv`, label the top 10 genes, and open it interactively. |
| **体检旧脚本** | 不改动原代码，帮我跑一遍 `scripts/fig2.R`，检查画图过程中有没有静默丢掉样本。 | Run `scripts/fig2.R` without modifying it and check whether any rows were silently dropped. |
| **记录质控漏斗** | 画热图前我们从 240 例筛掉了 22 例低质控样本，请把过滤漏斗也一并记录下来。 | Record the pre-plot QC exclusion funnel (240 down to 218 samples) alongside the heatmap. |
| **查刚选的点** | 帮我查查我刚才在图上选的那几个离群点，把它们的原始指标和组内偏离度列出来。 | Inspect the outlier points I just selected on the figure and summarize how they deviate from their group. |
| **结合笔记破案** | 针对图上我圈出的这批异常样本，结合 `notes/lab_log.md` 和同目录其他图核查原因，把证实和排除的假说都记下来。 | Investigate the selected outliers using `notes/lab_log.md` and sibling figures, recording both supported and refuted hypotheses. |
| **处理图上批注** | 读取我在图上插图钉留的所有未解决批注，逐条查证并直接回复到批注串里。 | Read all open pin comments on the figure, verify each one against the data, and reply directly to resolve them. |
| **定制交互卡片** | 在画布右边帮我加一个交互筛选面板，可以按批次和临床分期动态高亮样本。 | Add a custom interactive filter panel on the side to dynamically highlight samples by batch and clinical stage. |
| **换顶刊配色** | 不要重跑分析脚本，把图 2 编译成 Nature 双栏色盲安全版，把重叠标签避让开。 | Style Figure 2 for Nature double-column with a colorblind-safe palette and resolve overlapping labels without rerunning R. |
| **汇报高亮版** | 再出一版组会汇报用的高亮视图，把响应组重点突出、其余点适当淡化。 | Create a presentation spotlight variant highlighting responders while muting background points. |
| **更新数据重跑** | 我更新了 `cohort_v2.csv`，帮我重跑图 2 生成 v2，并和旧版关联。 | Rerun Figure 2 on updated `cohort_v2.csv` as v2 and link it to the previous version. |
| **修回核对论文** | 对比图 2 的 v1 和 v2，逐句检查 `manuscript.md` 里哪些数字和结论过期必须改。 | Diff Figure 2 v1 vs v2 against `manuscript.md` and list every sentence that must be updated. |
| **重放旧排版** | 把 v1 调好的 Nature 双栏配色排版直接重放到 v2 上并核验零偏移。 | Replay the Nature double-column styling from v1 onto v2 and verify zero coordinate distortion. |
| **迁移旧批注** | 把 v1 上未解决的批注迁移到 v2，有歧义的放到待确认列表让我自己点。 | Migrate open comments from v1 to v2 and flag any ambiguous targets for my confirmation. |
| **安全发给导师** | 把图 2 打包成轻量审阅版发给导师，不要包含 R 源码和未入图的敏感临床列。 | Export a lightweight review package of Figure 2 for my advisor, excluding R source code and unmapped sensitive columns. |
| **导入导师回执** | 导入导师发回的 `advisor.gloss-comments.json`，汇总成一份修改待办清单。 | Import `advisor.gloss-comments.json` from my advisor and turn the pin threads into a revision checklist. |

---

## 四、 想了解更多底层设计或完整科研实战？

- **真实全链路科研故事**：
  - [故事一：林澈的 H5N1 进化树破案、顶刊改版与跨年重放实录](../stories/01-lin-che-h5n1-phylogeny.md)
  - [故事二：林博士的 Cancer Cell 十四天一审修回夜战实录](../stories/02-dr-lin-hcc-multiomics-revision.md)
  - [故事三：周明远教授的 30 分钟红队批评实录](../stories/03-prof-zhou-gloss-redteam-critique.md)
- **面向开发者与架构师**：
  - [Agent 自动接入手册（供 AI 执行）](../agent-setup.md)
  - [文档全景导航与架构规范](../README.md)

---

**← 上一篇：[06 · 导师与审稿人免装指南 & 安全分享](06-reviewer-and-sharing.md)** ｜ **回到开头：[01 · 3 分钟认识 Gloss](01-what-is-gloss.md)**
