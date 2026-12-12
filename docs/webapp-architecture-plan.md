# `gloss-tools` 双轨架构演进方案与落地计划
## —— 本地引擎承载 Web App 主工作台 + 极致轻量单文件 `.gloss.html` 交付

> **状态**：已立项实施（基线 `c408c06`）。  
> **核心架构转向**：将单文件 `.gloss.html` 从**唯一底层运行架构**降级为**末端轻量审阅/归档交付格式之一**；将由 `gloss-tools` 在用户本机承载、Agent 按需一键拉起的多文件模块化 **Local Web App（`127.0.0.1`）** 确立为第一主力工作台，并同步复用同一套前端产物支撑**零上传在线静态 Web App（PWA）**。全程坚守 `.gloss/` 只读不可变、100% 本地算力零云端上传、Python 引擎零重型第三方框架依赖三大铁律。

---

## 1. 现状诊断与目标指标

| 瓶颈维度 | 代码定位 | 基线现状 | 目标双轨指标 |
| :--- | :--- | :--- | :--- |
| **空壳运行时膨胀** | `packages/canvas/src/vendor-entry.js`、`packages/canvas/build.py` | 空壳 `index.html` 达 **`1.8 MB`**（`vendor.bundle.js` 占 `1.1 MB`，主要为全量内联的 `ag-grid-community`）；单图导出动辄 `4.2 MB` | Web App 首屏核心 **`< 250 KB`**（重组件按需懒加载）；单图 `review` 单文件空壳压回 **`< 380–450 KB`**（缩减 **>75%**） |
| **本地服务假装单文件** | `packages/engine/src/gloss_tools/serve.py` | `GET /` 将整目录多图 CSV/SVG 塞入 `#gloss-crystal-payload`；每次改 100 字节批注，SSE 重新序列化推送数 MB 全量 JSON | `GET /api/bootstrap` 首屏元数据 **`< 120 KB`**；表格/二进制侧车按需流式读取（含 HTTP `Range`）；SSE 仅推送 **`< 1 KB`** 细粒度增量事件 |
| **MCP 打开即写巨型文件** | `packages/mcp/src/gloss_mcp/server.py` | `gloss_open_canvas` 默认调 `export_living_unit` 往磁盘写出多兆 `.gloss.html` | Agent 默认幂等复用单实例本地守护服务并挂载项目（`< 80 ms`），导出单文件独立归位至 `gloss_export_living` / `mode="export_html"` |
| **在线静态台读写残缺** | `packages/canvas/src/shell.js` | `importLocalFiles` 仅对单目录调 `.text()`，不支持同目录多图、`.gloss.view/`、`.gloss.work/`、`.csv.gz`、`sparse_*.bin` 与原位保存 | 在线 PWA 通过 `File System Access API` 直挂载完整本地课题目录、支持 `⌘S` 原位写回 `.gloss.work/`、`.zip`/二进制直读与 Web Crypto 原生 `SHA-256` 校验 |

---

## 2. 总体架构：一套同构源码，三层渐进运行态

1. **主力生产态：`gloss-tools` 本地 Web App（`127.0.0.1`）**
   - 多文件静态产物内置于 `packages/engine/src/gloss_tools/_webapp/` 随 Python wheel 分发，零外网依赖；
   - Agent 通过单实例守护进程（`~/.gloss/webapp-daemon.json`）幂等拉起并动态挂载多工作区；
   - `LocalEngineAdapter` 对接 `/api/bootstrap`、`/api/figures/<id>/scene`、`/api/figures/<id>/files/<rel>`（支持 `Range`）、`/api/query`、`/api/diff`、`/api/share-preview`、`/api/export-living` 与增量 SSE，并实施 `127.0.0.1` + `Origin` + `X-Gloss-Session-Token` 安全防护。
2. **免装协作态：零上传在线 Web App（GitHub Pages `app/` PWA）**
   - 复用完全相同的多文件前端产物 + Service Worker 离线缓存；
   - `BrowserLocalFSAdapter` 支持 Chrome/Edge `showDirectoryPicker` 直挂多图课题目录与 `⌘S` 写回 `.gloss.work/`（物理拒绝写入 `.gloss/`），兼容 `.gloss.zip` / `.csv.gz` / `sparse_*.bin` 本地解压与 Web Crypto `SHA-256` 校验，Network 零外部上传。
3. **极简传阅/归档态：瘦身单文件（`<fig>.gloss.html`）**
   - 由本地 Web App 或 CLI 按当前图 `capabilities` 与 `share_mode` 裁剪内联模块（`review`/`public` 默认剔除 `ag-grid-community` 与 `driver.js`），保留双击 `file://` 即看、点图查数、卷帘对比、导出 `2 KB` 批注回执及顶部一键在 Web 工作台打开提示。

---

## 3. 四阶段落地里程碑（M1 → M4）

- **M1（前端分包与单文件能力裁剪瘦身）**：拆分 `vendor-core` 与懒加载 `ag-grid` / `onboarding` 分包，新增 `chunk-loader.js`，升级 `build.py` 同步构建 `_webapp/`、全量 `index.html` 与可裁剪单文件模板 `canvas-lite.html`，并在 `living_unit.py` 实现按 `capabilities` 与 `share_mode` 裁剪导出。
- **M2（`GlossDataAdapter`、流式引擎服务与增量 SSE）**：引入统一异步 `GlossDataAdapter`，升级 `serve.py` 提供 `/static/*`、`/api/bootstrap`、按图 `/scene`、Range 二进制文件流、引擎 RPC（`/api/diff`、`/api/share-preview`、`/api/export-living`）、分域增量 SSE 与 `Origin`/Token 本地安全锁。
- **M3（Agent 单实例守护生命周期与 MCP/CLI 无缝衔接）**：实现 `daemon.py` 单实例守护管理与多工作区动态挂载（`/api/workspaces/mount`、`glt open`、`glt server status|stop`），升级 `gloss_open_canvas` 默认走 Web App 模式并暴露 `gloss_export_living`，同步更新 Skills 与文档。
- **M4（零上传在线 PWA 与本地文件夹直读写）**：实现 `BrowserLocalFSAdapter`（`showDirectoryPicker`、`⌘S` 原位回写 `.gloss.work/`、`.gloss.zip` / `.csv.gz` / `sparse_*.bin` 解包、Web Crypto `SHA-256` 校验）与 Service Worker，集成至 `scripts/build_pages.py` 发布 `dist/pages/app/`。
