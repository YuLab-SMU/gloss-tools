# 常见问题与 20 条提问示例

读图遇到问题，先看画布里有什么信息。要把问题交给 Agent，带上文件名、图号和对象名，再说明希望它用什么来核对。

[试着从一颗气泡找 B2M](https://yulab-smu.top/gloss-tools/examples.html#members)

## 打不开图，或找不到数据

- **只能看到图片**　把 `.gloss.html` 保存到本地，用浏览器打开。若收到的是 `.gloss.zip` 或文件夹，请看[文件打开方式](02-quickstart-5min.md)。
- **选错了，回不去**　点「返回全图」重新选。跨图追踪中可以返回成员列表。网页练习的「重来」会重新载入画布，需要保留的批注先导出。
- **表里有，图里没有**　先看[核验面板](03-plotting-and-auditing.md)。若只出现在气泡的名单里，点「查看基因」或带人数的成员入口。没有行绑定时，请作者提供原表和标识列。
- **没有编辑、原始字段或导出选项**　检查拿到的是否为公开版、审阅版或精简画布。需要更多数据或源图编辑权限时，请联系作者。

## 点过「问 AI」，为什么没有回复？

网页示例和单机 HTML 可以复制问题。请在获准的对话中粘贴并发送。连接本地工作区时，核对是否已经提交，以及 Agent 有没有读取。刷新前先保存草稿。

本机终端运行 `glt doctor` 检查环境，用 `glt server status` 查看本地服务。若没有运行，用 `glt open figures/first.gloss` 打开已有图。环境配置见[接入指南](../agent-setup.md)。

## 修改保存在哪里？

| 位置 | 保留的内容 |
| --- | --- |
| `.gloss/` | 原始图表与文件清单。保留原样。 |
| `.gloss.view/` | 已保存的排版方案、渲染结果和核验记录 |
| `.gloss.work/` | 工作区的批注、研究依据、假说核验与决定 |
| `.gloss-project.json` | 项目中跨图的对象和版本关系 |

网页练习里的操作不会自动写回这些目录。下载静态图只保留画面，返回意见要另外[导出批注回执](06-reviewer-and-sharing.md)。

## 按任务选择一句话

在教程网页中展开一组，点「复制」取用其中一句。点页顶的「EN」可以切换到英文提问。把文件名和对象换成自己的内容，交给有权读取项目的 Agent。离线时，附上自己核对过、允许分享的选区信息。

### 画图与检查

| 任务 | 中文 | English |
| --- | --- | --- |
| 出图 | 用 `deg.csv` 画火山图，注明分子和分母，保留基因名供点选。 | Plot `deg.csv` with group order and selectable gene names. |
| 旧脚本 | 保留 `fig2.R` 原文，检查哪些输入行没有画出。 | Check which rows `fig2.R` leaves out. Keep the script unchanged. |
| 行数 | 列出图 2 的原始、筛选后和实际绘制行数。 | Report input, retained and plotted rows for Figure 2. |
| 越界 | 查 `HLA-A` 的原表坐标，标明哪条轴超出范围。 | Find the source coordinates for `HLA-A` and the clipped axis. |
| 自检 | 运行 `glt doctor`，指出当前任务缺少哪些依赖。 | Run `glt doctor` and identify dependencies missing for this task. |

### 选区与证据

| 任务 | 中文 | English |
| --- | --- | --- |
| 选区 | 列出我框选的样本名和对应行号，标明未绑定的点。 | List selected IDs, source rows and unmatched points. |
| 集合 | 列出图 2 当前气泡的成员，保留分组和来源行。 | List members of this bubble with their group and source row. |
| 跨图 | 在图 1 和图 4 查 `B2M`，分别标出比较组和单位。 | Find `B2M` in Figures 1 and 4 with groups and units. |
| 核验 | 这条假说比较了哪些行？区分直接核验与引用。 | Separate checked rows from cited evidence for this hypothesis. |
| 反例 | 保留与当前判断相反的记录，另列尚未测量的项目。 | Keep contradictory evidence and list unmeasured items separately. |

### 排版与修订

| 任务 | 中文 | English |
| --- | --- | --- |
| 排版 | 给图 2 另存一版双栏排版，核对图例与颜色。 | Save a two-column view of Figure 2 and check legend colors. |
| 引线 | 只拉开 `ETV4` 标签并检查引线指向，保持点位不变。 | Move only the `ETV4` label. Verify its line and data anchor. |
| 保存 | 将本地排版保存为 `pub-final`，列出核验结果。 | Save the local edits as `pub-final` and report verification results. |
| 重放 | 先预览旧版排版应用到新版的结果，列出不匹配项。 | Preview the old layout on the new figure and list mismatches. |
| 核稿 | 对比两版图 2，列出 `draft.md` 里要重新核对的数字。 | Compare both versions of Figure 2 and flag numbers in `draft.md`. |

### 批注与分享

| 任务 | 中文 | English |
| --- | --- | --- |
| 看批注 | 汇总图 2 未解决的批注，按对象归类。 | Group open comments on Figure 2 by object. |
| 迁移 | 在新图中查找旧批注的位置，有歧义的留给我确认。 | Find new anchors for old comments and flag ambiguous matches. |
| 审阅 | 在本机生成单图审阅文件，列出保留的列，等我确认再发。 | Prepare a local review file and list included columns for approval. |
| 回执 | 检查 `review.gloss-comments.json` 对应的图和版本。 | Check the target figure and version of `review.gloss-comments.json`. |
| 交付 | 列出图注、图中文字和批注里需要人工核对的标识符。 | Flag identifiers in captions, labels and comments for manual review. |
