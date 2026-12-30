# 把一行数据交给合作者核对

合作者问，S48 门店的评分到底下降了多少？你想让对方核对原始数值，同时保留组会记录和内部推测。这份示例只分享四家模拟门店的四列数据。

[打开门店审阅件](https://yulab-smu.top/gloss-tools/demos/stores-review.html)

## 1　找到 S48

在搜索框输入 `S48`。表中只剩一行，配送延误为 **6.8 分钟**，评分变化为 **−44.2%**。这两项是同一行里的观测值。仅凭它们无法断定配送延误导致评分下降。

按 `Esc` 清除筛选，再输入 `Hub_B`，就能对比 S48 和 S49。搜索只在这份文件获准展示的内容中进行。“没有匹配”可以清除筛选重试。“尚未授权”需要项目负责人检查分享范围。

## 2　在本地生成同一份审阅件

在 v0.8.0 的源码目录中运行以下命令。需要 Python 3.11 或更新版本。请给示例选一个尚不存在的目录。

```bash
python3 -m pip install .
python3 showcase/run_research_unit.py store-demo
glt artifact unit store-demo --id stores --share-mode review
```

示例把问题和引用保存到项目的 `.gloss-space/artifacts/`。用浏览器打开 `store-demo/stores-review.html` 就能离线查数。给合作者发送这份 HTML 即可，项目目录还包含内部材料。

## 3　确认即将发出的内容

预览结果中的 `turns` 列出能看到的记录。确认只有门店、配送中心、延误分钟数和评分变化四列。复制同一份结果中完整的 `digest`，含开头的 `sha256:`，替换下面的占位文字。

```bash
glt artifact export-unit store-demo --id stores \
  --share-mode review --expect-digest '粘贴完整摘要' \
  --out checked-review.html
```

查看回执中的 `verified` 是否为 `true`。遇到 `STALE_UNIT_VIEW` 表示当前内容与预览不一致，命令会停止写入。重新预览并核对差异后再导出。若提示 `STALE_UNIT`，请先检查图表版本和引用的原始行。

| 研究单元的范围 | 可以查看的内容 |
| --- | --- |
| `review`（默认） | 明确授权的原表字段，以及获准分享的公开 HTTPS 来源标题和链接。请检查字段值和链接本身是否适合外发。 |
| `archive` | 项目内部的原问题、核验、历史和来源。请留在项目组内。 |
| `public` | 仅显示范围提示。导出需要额外指定 `--allow-public`。 |

## 4　收回后续访问

新建示例的修订号是 1。下面的命令把这一版的审阅授权清空，再查看新的审阅结果。已有项目可以先用 `--share-mode archive` 查看当前的 `revision`。

```bash
glt artifact save-unit store-demo --id stores \
  --unit-revision 1 --review '{}'
glt artifact unit store-demo --id stores
```

此时会看到“尚未授权”。**已下载的 HTML 仍然保留原有内容。** 分享前请先离线打开副本检查，后续修改授权无法撤回对方手中的文件。
