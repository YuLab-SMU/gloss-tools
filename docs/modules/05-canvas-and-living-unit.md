# 模块 05：极简主容器（五大核心底层原语）、`window.gloss` SDK 与活研究单元规范

- **所属代码包**：`packages/canvas`（零外部依赖打包器 `build.py` -> 单文件纯静态 `packages/canvas/index.html`）
- **关联资产**：消费 `<fig>.gloss/`（只读）、`<fig>.gloss.view/`、`<fig>.gloss.work/`（含统一 `artifacts/`）与 `.gloss-space/artifacts/`，导出自包含离线 `<fig>.gloss.html`

---

## 1. 设计哲学：主容器只做通用原语，零碎全部交还 Agent 生长

科学数据可视化的形态高度多样（单细胞空间组学、生存曲线、进化树、热图、扰动网络、临床时间线、多子图异形拼版……）。如果把特定图表的探索面板、业务标签页、期刊组版模板或领域启发式写死在前端，不仅代码迅速膨胀、维护成本爆炸，更与 Agentic 理念背道而驰。

因此，`packages/canvas` 遵循严格的**极简主容器边界**：
1. **底层只沉淀 5 个跨所有图表通用的 UX/UI 核心原语**：空间舞台、寻址与跨板联动、受契约保护的直接操纵、沙箱微件运行时 SDK、极简信任与产物检视器；
2. **零图型特判、零写死模式、零模板枚举**：不猜测“这是不是火山图或通路气泡图”，不强分僵硬的“探索/排版”二元切换，不限制 Agent 生成微件的种类；
3. **过程生成物一等持久化**：Agent 针对手头具体图表生成的所有定制交互微件、镜头、过滤控件与布局，全部持久化保存在 `artifacts/` 中，由主容器按 `slot` 热挂载，并随 `.gloss.html` 一起离线流转，支持下一位研究者或 Agent 读取源码继续迭代维护。

---

## 2. 一套静态内核，四种零摩擦运行形态

| 运行形态 | 接入方式 | 典型使用场景 |
| :--- | :--- | :--- |
| **1. 工作台内嵌画布（MCP App）** | 由 `packages/mcp` 通过 `ui://gloss/canvas` 挂载进 Claude Code / Cursor / Antigravity 侧栏 | 人在主容器圈选反常或微调文字，Agent 即时收到意图并生成专属微件落盘热挂载 |
| **2. 本地实时共创服务（`glt open`）** | `serve.py` 启动本地 HTTP + SSE（`<400ms` 增量推送 `artifacts/` 与账本变更） | 科研工作区多图并排核验，CLI/MCP 的每次写盘实时驱动浏览器更新 |
| **3. 浏览器本地拖入台（Drop-in）** | 直接打开静态网页，拖入本地 `.gloss/` 目录或 `.gloss.html` 文件 | 零安装即开即用，无 Agent 时也能完成查真值、验哈希与文字微调 |
| **4. 自包含离线活研究单元（`.gloss.html`）** | `glt export-living`、`gloss_open_canvas` 或主容器一键导出 | 论文交互附件、组会汇报与课题交接：双击离线可交互，同时保留 `<script id="gloss-crystal-payload">` 供后续 Agent 无损接力 |

---

## 3. 主容器五大核心底层原语架构

```mermaid
flowchart LR
  subgraph StageCol["主舞台与通用插槽区"]
    Stage["1. 空间舞台与插槽外壳\n缩放/平移 · 多对象自由并排钉选 · 统一 Design Tokens\n+ 舞台级产物 (slot='stage')"]
    Overlay["悬浮产物槽\n(slot='overlay')"]
    Drawer["底部可调高抽屉槽\n(slot='drawer'，承载宽幅微件/时间线)"]
    Bus["2. 图元寻址与联动总线\nHover HUD · 点选 · Shift/B 矩形框选 · 跨板共振 · ⌘K"]
    Manip["3. 受契约直接操纵引擎\n可编辑文本拖拽/双击改字 · C 锚定引线 · Data-Rail 锁死 · ⌘Z/⇧Z"]
    Stage --- Bus & Manip
    Stage --- Overlay
    Stage --- Drawer
  end

  subgraph DockCol["右侧可调宽停靠槽 (Dock)"]
    T1["Tab 1 · 产物微件 (Artifacts)\n4. window.gloss SDK 沙箱宿主\n挂载 slot='dock' 微件 · 启用/隐藏/看源码 · 向 Agent 派发意图"]
    T2["Tab 2 · 对象检视 (Inspect)\n点选真值行 · 可编辑文本属性 · 跨图足迹 · 原始表搜索 · 源码快照"]
    T3["Tab 3 · 信任与视图 (Space)\n5. SHA-256 哈希锁 · 漏斗/丢行 X-Ray · .gloss.view 切换 · 认识论摘要"]
  end

  StageCol <-->|"window.gloss 双向消息桥"| DockCol
```

### 3.1 统一交互（告别僵硬双模式切换）
- **悬停/点选 `locked` 数据图元**：实时高亮跨板同实体并查看底层绑定原始数据行；尝试拖拽触发 `Data-Rail Δ = 0.000 pt` 物理锁死提示；
- **拖拽/双击 `editable` 文本图元**：1:1 比例保真（自动移除破坏字形比例的 `textLength` / `lengthAdjust`），跟手平移与原位改字，完整支持 `⌘Z` / `⌘⇧Z` 撤销重做；
- **矩形框选（`B` 或 `Shift+拖拽`）与物理锚定引线标注（`C`）**：圈选任意视觉区域自动解码并广播给所有挂载微件；锚定标注的引线终点物理锁死在数据点中心。

---

## 4. `window.gloss` 运行时 SDK 契约（`runtime.js`）

主容器将任意 `text/html` 过程产物挂载在 `sandbox="allow-scripts"` 受控沙箱 iframe 中，自动注入浅/深色统一 CSS Tokens（`--bg`、`--bg-subtle`、`--border`、`--text`、`--text-muted`、`--accent`、`--green`、`--rose`、`--amber`）以及 **`window.gloss`**（同时保留 `window.glossUI` 别名以完全兼容旧微件）：

| SDK 方法 | 方向 | 能力说明 |
| :--- | :---: | :--- |
| `gloss.getState()` | 容器 → 微件 | 获取当前对象空间快照（`figureId`、`stageFigIds`、`selectedEntities`、`hoveredEntity`、`selectedMark`、`tables`、`evidence`、`hypotheses`、`views`、`artifacts`、`theme`） |
| `gloss.onUpdate(fn)` | 容器 → 微件 | 订阅实时状态推送（`<16ms` 响应画布悬停、点选、框选、视图切换、产物刷新与明暗主题切换） |
| `gloss.selectEntities(ids)` / `clearSelection()` | 微件 → 容器 | 驱动舞台全部可见图表对象高亮并聚焦指定实体列表 |
| `gloss.hoverEntity(id)` / `hoverFeature(name)` | 微件 → 容器 | 触发跨板瞬时悬停共振高亮 |
| `gloss.focusFigure(figId, { pin })` | 微件 → 容器 | 切换主图或将关联图表对象并排钉选到舞台 |
| `gloss.setView(viewId)` | 微件 → 容器 | 切换当前图表对象已签核的 `.gloss.view` 视图变体 |
| `await gloss.queryTable(tableId, opts)` | 双向 RPC | 在浏览器本地有界查询当前图表对象数据表（支持 `where`、`search`、`sortBy`、`descending`、`limit`），**完全离线零后端可用** |
| `await gloss.askAgent(prompt, { entities })` | 微件 → Agent | 打包 `FocusProbe` 与意图推送至 Live `/api/inbox`（离线自动复制结构化 JSON） |
| `await gloss.saveArtifact(id, content, opts)` | 微件 → 对象空间 | 将微件运行中产生的派生配置/笔记/结果持久化写回对象空间（Live 写盘至 `artifacts/`，离线写回内存载荷随 `.gloss.html` 导出） |

### 离线与安全三铁律
1. **沙箱隔离**：所有 Agent 生成微件均在无同源宿主逃逸的 `sandbox="allow-scripts"` 中运行，仅经由受控 `postMessage` 访问 `window.gloss`；
2. **零外部 CDN 依赖**：生成微件只使用原生 HTML/SVG/Canvas/CSS 与容器令牌，保证 `.gloss.html` 断网离线永久可用；
3. **只读源图隔离**：微件对 `.gloss/` 仅具只读查询权，绝不直接篡改源数据坐标。

---

## 5. 自包含“活研究单元”（`.gloss.html`）封装规范

`glt export-living`、`gloss_open_canvas` 或主容器导出按钮生成的单文件 `<fig>.gloss.html` 封装四重完整载荷：
1. **只读源图核心**：完整 `bundle_files`（含 `manifest.json` SHA-256，可被 `GlossBundle(html_path)` 无损反读验真）；
2. **受签核多态视图集**：`.gloss.view` 全部编译 SVG 与数学保真回执；
3. **四层认识论工作态**：证据链、已证实与已证伪排除假说、人类裁决记录；
4. **全量持久化过程产物**：单图 `artifacts` 与项目级 `project_artifacts` 的元数据与源码正文——打开文件即刻恢复全部 Agent 生成的专属交互微件，且后续接手的 Agent 只需读取这一个 HTML 文件就能直接继续迭代维护！
