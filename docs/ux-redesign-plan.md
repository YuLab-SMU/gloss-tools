# `gloss-tools` 用户体验、审阅闭环与诚实护栏系统优化方案

> **驱动来源**：基于 [《周明远教授实测 `gloss` 30 分钟的毒舌体检实录》](stories/03-prof-zhou-gloss-redteam-critique.md) 暴露的 10 项真实 UI/UX、文案用词、前端交互 Bug、离线包膨胀与认识论边界问题，制定本系统化根治与落地规范。  
> **设计底线**：严守 `AGENTS.md` 六大原则——**零外部 Python/JS 依赖、不触碰只读 `.gloss/` 源晶核、保持 `GlossBundle(.gloss.html)` 100% 往返校验兼容、把导师与期刊审稿人提升为一等公民用户**。

---

## 一、问题诊断与七大根治支柱映射

```mermaid
flowchart LR
  subgraph Critiques["博导红队实测暴露的核心裂痕"]
    C1["P0: 搜索框每敲1字重绘失焦 & 裸奔 built_layer*"]
    C2["P0: 离线 18 MB 巨包 & 离线批注让导师『回 Agent 聊天框』"]
    C3["P0: 视图切换深埋三级菜单 & 首屏糊脸修图按钮"]
    C4["P0: 满屏『认识论账本 / 受契约签核 / Data-Rail』黑话"]
    C5["P1: 14寸窄屏双图变邮票 & 6枚无字纯图标逼背快捷键"]
    C6["P1: 绿盾牌『数据锁定 / 全部通过』制造伪科学认证幻觉"]
  end

  subgraph Solutions["七大工程落地支柱"]
    S1["支柱 1：科研人话全面净化 + 诚实谦逊保真边界"]
    S2["支柱 2：审阅/编辑双态分离 + 一等版本胶囊与卷帘对比"]
    S3["支柱 3：表格局部刷新保焦点 + 隐藏内部表 + 实体直出真值"]
    S4["支柱 4：离线态感知 + 2 KB 轻量批注回执导出/导入 + 防丢失"]
    S5["支柱 5：主图去重 + 副图瘦身 + 原生 Gzip 载荷压缩 (>80% 减重)"]
    S6["支柱 6：窄屏智能让位 + 专注看图全屏 + 中文图文工具栏"]
    S7["支柱 7：全自动回归测试 + 实机浏览器前后对比验收"]
  end

  C1 --> S3
  C2 --> S4 & S5
  C3 --> S2
  C4 --> S1
  C5 --> S6
  C6 --> S1
  S1 & S2 & S3 & S4 & S5 & S6 --> S7
```

---

## 二、核心工程改造规范

### 1. 文案去黑话与「诚实绿盾」认识论边界（`shell.js`, `drawer.js`, `template.html`）
- **术语映射标准**：
  - `认识论账本 (.gloss.work)` → **`验证与讨论记录`**
  - `受契约签核视图 (.gloss.view)` → **`排版与配色版本`**
  - `对象空间持久化产物 (Artifacts)` → **`交互工具与附件`**
  - `只读源图与可信护栏` → **`图形保真与核验记录`**
  - `数据锁定 · Δ=0.000pt` → **`绘图未篡改`**
  - `撤销/重做直接操纵` → **`撤销/重做编辑`**
- **诚实边界披露**：可信度弹窗明确区分「**成图几何与文件校验通过**（渲染层坐标零偏移、无静默丢点）」与「**上游实验设计、样本分组及统计检验方法需由研究者与审稿人独立把关**」，杜绝用工程绿章替代科学同行评议。

### 2. 「审阅模式 / 编辑模式」双态分离与一等视图切换 + 卷帘对比（`stage.js`, `drawer.js`, `shell.js`）
- **默认审阅友好**：纯离线 `file://` 打开 `.gloss.html` 默认进入 **`审阅模式`**（隐藏首屏修图排版面板与内部 JSON 路径，聚焦版本对比、点图查数与批注审阅）；顶栏支持一键切换 **`审阅 / 编辑`**。
- **一等版本切换与 `⇆ 卷帘对比`（Curtain Diff）**：当图表包含衍生版本（`.gloss.view`）时，直接在图框顶栏展示版本切换胶囊（`原图` / 各衍生版本）及 **`⇆ 对比原图`** 卷帘开关，支持鼠标拖动分割线实时比对原图与改版图。

### 3. 数据表局部刷新保焦点、内部表折叠与实体卡片直出核心数值（`drawer.js`, `kernel.js`）
- **修复 `#inp-tbl-q` 键入失焦 Bug**：输入过滤词时仅调用局部 `updateTableResultsDom()` 更新 `<tbody>` 与命中计数，绝不销毁重建 `<input>` 节点，原生兼容连续键入与中文 IME 输入。
- **隐藏绘图中间噪声**：默认仅展示业务原表（`raw`、`matrix_*`、`anno_*`、`p*_raw`），将 `built_layer*` 与 `_row_id / PANEL / group / x / y / angle` 等内部几何列折叠进可选的「高级内部表/列」开关。
- **选中实体直出真值**：无论通过点选、搜索还是微件调用 `selectEntities()`，右侧「检视」栏均自动从主业务表抽取该实体的前 8 项非几何核心业务指标直接展示，彻底告别“只给一枚空蓝药丸”。

### 4. 离线审稿真闭环：2 KB 轻量批注回执导出/合并 + 自动草稿防丢失（`drawer.js`, `shell.js`, `comments.py`, `cli.py`）
- **离线感知引导**：当 `liveServer === false` 时，彻底隐藏「回你的 Agent 聊天框」文案，自动展示面向导师与审稿人的轻量批注回传指引。
- **2 KB 轻量批注回执（`.gloss-comments.json`）与一键导入**：
  - 审阅者在离线网页点击 **`导出批注回执 (.json)`** 即可下载仅数 KB 的结构化批注包（或一键复制带图元锚点的 Markdown 审稿意见）；
  - 作者端既可将 `.gloss-comments.json` 直接拖入画布合并，也可在命令行运行 `glt comment import <bundle_or_project> <review.json>` 自动按 `figure_id` / `comment_id` 幂等合并至 `.gloss.work/comments.json`。
- **草稿缓存与离开保护**：离线新增/编辑批注实时同步至 `localStorage` 并在未导出回执前注册 `beforeunload` 关闭提醒。

### 5. `.gloss.html` 离线活图 80%+ 减重（`living_unit.py`, `bundle.py`, `kernel.js`, `shell.js`）
- **消除主图双份冗余**：`project_crystals[primary_fig_id]` 改为 `{"$ref_primary": true}` 引用根级字段，立省主图双倍体积；
- **副图冗余资产裁剪**：多图打包时，副图自动省略前端画布不消费的 `assets/preview.png` 与重复的 `assets/original.svg`（主图保留 100% 原始文件以通过 `GlossBundle` SHA-256 严格审计）；
- **零依赖内联 Gzip 压缩载荷**：支持 `compress=True`（默认开启），以 `<script id="gloss-crystal-payload" type="application/gloss+gzip-base64">` 存储标准 Gzip + Base64 载荷；Python 端 `GlossBundle` 用标准库 `gzip` 自动透明解压，浏览器端用原生 `DecompressionStream("gzip")` 毫秒级解压（同时完全向后兼容未压缩 JSON），将 8 图多组学离线包从 **`18.0 MB` 压降至 `~2.2 MB`**！
- **前端双档导出**：导出弹窗同时提供 **「单图轻量审阅包（推荐发微信/导师，数百 KB）」** 与 **「全课题离线交互包」**。

### 6. 窄屏反「邮票化」与带中文标签的直观工具条（`template.html`, `layout.css`, `stage.js`, `shell.js`）
- **中文图文工具按钮**：底部主工具按钮配齐简短中文标签（`批注`、`框选`、`标注`），无需记忆 `M / B / C` 快捷键；
- **专注看图全屏模式 & 窄屏自动让位**：顶栏新增 **`专注看图`** 按钮一键收起双侧边栏；在 `< 1220px` 笔记本窄屏开启双图并排时自动收起抽屉与侧栏，确保核心科研图表始终占据主角视野。

---

## 三、落地代码模块与量化验收结果

### 1. 跨层落地模块清单

| 层级 | 核心修改文件 | 关键落地能力 |
| :--- | :--- | :--- |
| **Python 核心引擎** | `packages/engine/src/gloss_tools/living_unit.py`<br/>`packages/engine/src/gloss_tools/bundle.py` | 主图 `$ref_primary` 去重、副图冗余光栅/重复 SVG 瘦身、`compress="auto"` / `True` 标准 Gzip+Base64 内联压缩载荷及 `GlossBundle` 透明解压往返校验 |
| **批注回执合并 & CLI** | `packages/engine/src/gloss_tools/comments.py`<br/>`packages/engine/src/gloss_tools/cli.py`<br/>`packages/engine/src/gloss_tools/serve.py` | `import_comments()` 幂等合并离线 `.gloss-comments.json` 回执至 `.gloss.work/comments.json`（严守 `.gloss/` 只读不变量）；新增 `glt comment import` 与 `glt export-living --single-figure / --compress` |
| **纯静态审阅与排版画布** | `packages/canvas/src/template.html`<br/>`packages/canvas/src/layout.css`<br/>`packages/canvas/src/kernel.js`<br/>`packages/canvas/src/stage.js`<br/>`packages/canvas/src/drawer.js`<br/>`packages/canvas/src/shell.js` | 浏览器原生 `DecompressionStream("gzip")` 解压；离线默认 **`审阅模式`**；图框一等版本胶囊 + **`⇆ 对比原图`** 卷帘对比；`#inp-tbl-q` 局部刷新保焦点；默认隐藏 `built_layer*` 与内部几何列；选中实体直出核心业务指标与人性化图名；离线 `~2 KB` 批注回执导出/拖拽导入 + `localStorage` 草稿防丢；诚实几何核验边界声明 |
| **自动化回归与实机验收** | `packages/engine/tests/test_ux_redesign.py`<br/>`showcase/verify_ux_redesign.py` | 覆盖 Gzip 压缩 `.gloss.html` 往返 SHA-256 审计、单图审阅包导出、批注回执幂等合并、全套黑话清零断言及 Chromium 实机交互测试（`26/26 pytest` 全绿） |

### 2. 核心指标实测对比（Before vs. After）

| 验收维度 | 优化前（周明远教授红队实测） | 优化后（实机验证值） | 改善幅度 / 结论 |
| :--- | :--- | :--- | :--- |
| **HCC 8 图多组学离线包体积** | `17.97 MB`（邮件拒收、微信卡顿） | **`2.40 MB`**（Gzip + 主图去重 + 副图瘦身） | **体积缩减 `86.6%`**，秒级双击加载 |
| **HCC 单图导师轻量审阅包** | 不支持（强制捆绑全课题 8 图） | **`711 KB`**（`--single-figure --compress`） | **不足 `1 MB`**，微信/邮件随手即发 |
| **H5N1 5 图进化树离线包体积** | `6.00 MB` | **`1.03 MB`** | **体积缩减 `82.8%`** |
| **表格搜索框连续输入焦点** | 输入 1 个字符即重绘销毁 `<input>` 失焦（`BODY#`） | 连续键入 18 字符 `A/human/TX/18/2024` 焦点恒定（`INPUT#inp-tbl-q`） | **P0 交互阻断彻底根治**（精准命中 `1 / 47 行`） |
| **默认暴露内部中间表/几何列** | 6 张 `built_layer*` 挤占标签栏 + `_row_id / PANEL` 占满首屏 | 默认仅显 `原始数据表` 与业务列，内部表/列折叠为可选开关 | **零生信底层噪声干扰** |
| **离线导师批注回传成本** | 提示“回你的 Agent 聊天框”或需重传 `18 MB` 网页 | 一键下载 **`~2 KB` `.gloss-comments.json` 批注回执** + `glt comment import` 合并 | **离线审阅 → 作者合并全闭环打通** |

---

## 四、实机 Chromium 修复后界面走查（After 截图）

### 1. 默认「审阅模式」+ 一等版本胶囊 + `⇆ 对比原图` 卷帘对比 + 实体直出核心指标
离线打开默认进入清爽的**审阅模式**（无首屏矢量微调按钮糊脸）；图框右上角直接展示 `原图` / `双栏色盲版` 与 **`⇆ 对比原图`** 卷帘手柄，左右拖动即可全彩对比红绿原图与 Okabe-Ito 色盲安全配色；右侧点选 `HCC_P19` 立即直出 `顶部临床注释 (TMB=14.6, NonResponder)`、`主矩阵 · oncoPrint (TP53/ARID1A/TERT)` 与人性化跨图足迹：

![审阅模式卷帘对比与实体直出业务指标](stories/assets/ux_verified/after01_review_mode_curtain_and_entity_values.png)

### 2. 数据表连续输入零失焦 + 默认隐藏 `built_layer*` 与内部几何列
连续键入完整毒株号 `A/human/TX/18/2024` 全程保持焦点不中断，默认仅展示 `原始数据表` 的 `label / host / pb2_627 / na_275` 业务列，6 张 `built_layer*` 绘图中间表优雅收纳在次级开关内：

![表格连续键入不失焦与业务列净化](stories/assets/ux_verified/after02_table_search_focus_fixed_clean_cols.png)

### 3. 离线审阅专属引导与 `2 KB` 批注回执一键导出
离线 `file://` 环境下彻底移除“回 Agent 聊天框”提示，顶部醒目提供 **`导出批注回执 (.json)`** 与 **`复制意见`**，学生收到 `2 KB` 回执后拖入画布或执行 `glt comment import` 即可无损合并进 `.gloss.work/comments.json`：

![离线审阅专属批注回执导出闭环](stories/assets/ux_verified/after03_offline_reviewer_comments_loop.png)

### 4. 诚实谦逊的「绘图未篡改」几何核验边界声明
将易引发误解的“数据锁定 / 全部通过”正名为 **`绘图未篡改`**，弹窗内显式声明本绿标仅证明“绘图脚本生成的几何位置与打包后文件未被手工拖偏或篡改，**不代表对上游实验设计、样本分组合理性或统计检验方法的背书**”：

![诚实谦逊的几何校验边界说明](stories/assets/ux_verified/after04_humble_geometry_scope_shield.png)

### 5. `1024×680` 笔记本窄屏双图并排自动收起边栏反「邮票化」+ 中文工具栏
在 14 寸笔记本窄屏开启双图并排对比时，自动收起侧边栏与底部抽屉把 95% 视口让给两张核心热图，顶栏零重叠，底部工具条配齐 `批注 / 框选 / 标注` 中文图文标签：

![窄屏双图并排自动让位与中文工具条](stories/assets/ux_verified/after05_narrow_laptop_auto_yield_split.png)

