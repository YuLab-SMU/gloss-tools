# `packages/canvas` — Gloss Main Container (5 Core Primitives + `window.gloss` Runtime SDK)

零外部依赖、零强制后台的纯静态 **Gloss 对象空间主容器** 与自包含离线 **`.gloss.html` 活研究单元** 壳。

遵循 **“主容器只做通用底层原语，多样化业务界面交由 Agent 生成并持久化进 `artifacts/`”** 的 Agentic 架构，源码由原本 ~7,770 行模板化工作台精简收敛至 **~3,570 行（打包单文件 ~162 KB，压缩 54%）**，彻底移除写死模式、组版模板与图型启发式。

完整架构规范见 [`docs/modules/05-canvas-and-living-unit.md`](../../docs/modules/05-canvas-and-living-unit.md)。

## 五大核心底层原语

1. **空间舞台与插槽外壳（`Stage & Slot Shell`）**：高清 SVG 视口缩放/平移、多对象自由并排钉选（底部轻量 Object Strip，无固定 `2×2` 模板）、四大通用插槽（右侧 `dock`、底部可调高 `drawer`、悬浮 `overlay`、舞台并排 `stage`）及浅/深色单色系 Design Tokens。
2. **图元寻址与联动总线（`Selection & Event Bus`）**：通用 `asset-map.json` 解析（零图型特判、零生信硬编码）、悬停 HUD、点选、矩形框选（`B` 或 `Shift+拖拽`）、跨板同实体实时共振高亮与全局 `⌘K` 对象/产物检索。
3. **受约束直接操纵与物理护栏（`Contract-Guarded Manipulation`）**：基于 `role_contracts`，可编辑文本支持 1:1 比例保真渲染、跟手拖拽位移、双击原位改字、物理锚点锁定引线标注（`C`）与 `⌘Z`/`⌘⇧Z` 撤销重做；锁定的 `data_mark` 触发 `Data-Rail Δ = 0.000 pt` 物理护栏。
4. **`window.gloss` 运行时 SDK 与沙箱微件宿主（`runtime.js`）**：在 `sandbox="allow-scripts"` iframe 中安全挂载 `artifacts/` 内的任意 Agent 生成微件（向下兼容 `window.glossUI`），提供双向 `postMessage` API：
   - `gloss.getState()` / `gloss.onUpdate(fn)`
   - `gloss.selectEntities(ids)` / `gloss.hoverEntity(id)` / `gloss.clearSelection()`
   - `gloss.focusFigure(figId, { pin })` / `gloss.setView(viewId)`
   - `gloss.queryTable(tableId, { where, search, sortBy, descending, limit })`（浏览器内离线直查，零后端依赖）
   - `gloss.askAgent(prompt, { entities })` / `gloss.saveArtifact(id, content, opts)`
5. **极简信任与产物检视器（`drawer.js`）**：无 Agent 时亦开箱可用——仅保留 3 个通用内核标签（`产物微件`、`对象检视`、`信任与视图`），覆盖 SHA-256 完整性、漏斗/丢行 X-Ray、`.gloss.view` 切换、底层原始表与源码查看，以及 SVG / 300 DPI PNG / 自包含 `.gloss.html` 导出。

## 模块结构

```text
packages/canvas/
├── build.py                # 零依赖打包器 -> 生成单文件 packages/canvas/index.html
├── index.html              # 打包产物（保留 #gloss-crystal-payload 注入点）
└── src/
    ├── template.html       # 主容器外壳 + 四大插槽 + ⌘K 命令面板 + 信任/导出弹窗
    ├── tokens.css          # 浅/深色 Mineral Stone + Prussian Ink 设计令牌
    ├── layout.css          # 极简容器布局样式
    ├── icons.js            # 1.75px 纯几何矢量 SVG 图标
    ├── kernel.js           # 通用 .gloss 解析、双向实体索引、本地有界表查询与统一产物水合
    ├── stage.js            # 空间舞台、跨板共振、框选解码与受契约保护的直接操纵
    ├── runtime.js          # window.gloss SDK、沙箱微件挂载与双向消息桥
    ├── drawer.js           # 底部抽屉、悬浮槽与右侧 3 标签通用内核检视器
    └── shell.js            # 启动引导、本地拖入加载、Live SSE 热同步、⌘K 与多格式导出
```

### 构建命令

```bash
python3 packages/canvas/build.py
```
