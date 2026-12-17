# 打开一张图，或用自己的数据出图

先看手里的文件。已经收到 `.gloss.html`，用浏览器打开即可。只有图片时，需要向作者索取交互文件才能查原始行。

[先用示例试一次点选](https://yulab-smu.top/gloss-tools/examples.html#cellgemma-perturbation)

## 我收到了一份文件

| 拿到的文件 | 怎么打开 |
| --- | --- |
| `.gloss.html` | 保存到本机，用浏览器打开。邮件和聊天软件的预览窗口可能不执行交互脚本。 |
| `.gloss.zip` 或 `.gloss` 文件夹 | 打开[网页画布](https://yulab-smu.top/gloss-tools/canvas/)，按页面提示选择压缩包或文件夹。保留目录结构。 |
| `.png`、普通 `.svg` 或 `.pdf` | 可以看图。要查数据，请作者按[分享指南](06-reviewer-and-sharing.md)导出单图审阅文件。 |

看到「读图提示」后，点一个带名字的对象，核对高亮和名称。有些文件会直接打开组图或工作台。想专心看一张图，可以进入「工作台」，选图，再点「读图」。

## 我有一张数据表，想请 Agent 画图

先按[接入指南](../agent-setup.md)配置本机环境。只看网页示例可跳过这一步。用 R 出新图需要 R、绘图依赖和 `gloss` 包，终端用 `glt doctor` 检查配置。

第一次可以复制这段给有权访问本机项目的 Agent，用 R 内置数据试跑。

```text
请用 mtcars 画散点图。横轴为 wt，纵轴为 mpg，按 cyl 分组上色，保留车型名作为每个点的标识。
用 Gloss 保存图和点对应的原表行，打开画布。报告输入行数和画出的点数，如果不同，请列出原因。
```

**验收**　点一个样本，查看车型、`wt` 和 `mpg`，核对它们来自同一行。只收到图片时，明确请 Agent 同时交付 `.gloss.html` 或图表目录。

## 我有现成的 R 脚本

假设脚本 `plot.R` 已把图保存为对象 `p`。先检查脚本来源和依赖，再在项目目录运行以下命令。将输出名换成尚未使用的名称，保留原版本。

```bash
glt capture --script plot.R --plot-var p --out-bundle figures/first.gloss
glt audit figures/first.gloss
glt open figures/first.gloss
```

如果核验提示有数据未画出，先看[图上少了哪些点](03-plotting-and-auditing.md)。要把批注交给作者，请看[审阅与回传](06-reviewer-and-sharing.md)。
