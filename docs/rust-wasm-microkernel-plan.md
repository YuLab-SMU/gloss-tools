# `gloss-tools` 长期语言与内核演进方案：Rust/WASM 确定性微内核 + Python 认知编排双层架构

> **状态**：已立项实施。  
> **核心架构决断**：不推翻现有 ~3.1 万行零依赖 Python 认知与生态编排层，也不在生信/HPC 现场强引入 Node 运行时；而是将**纯函数、重算力、需跨端字节级一致的 ~4,500 行几何与契约校验底座**下沉为独立 Rust 微内核（`packages/core-rs/`），一次编写同步编译为 **`PyO3 abi3` / `C-ABI` 原生扩展 + `< 180 KB`（gzip `< 75 KB`）浏览器 WebAssembly + 独立轻量原生 CLI**，彻底终结“Python 后端 vs 浏览器离线 JS 双栈重写”，并解锁 5 万–10 万图元级单细胞/空间图实时几何求解与在线零上传 PWA 真保真回执。

---

## 1. 解决的四大结构性问题与量化目标

基于当前代码库基线（`packages/engine` ~2.95 万行 Python、`packages/mcp` ~1.7 千行 Python、`packages/canvas` ~2.43 万行原生 JS/CSS，以及已落地的[双轨 Web App 架构](webapp-architecture-plan.md)），本方案系统解决四项长期演进约束：

| 结构性痛点 | 代码定位 | 目标硬指标 |
| :--- | :--- | :--- |
| **1. 前后端双写与离线态降级** | `packages/canvas/src/layout-engine.js` 手工镜像 `living_grammar.py`；离线 `.gloss.html` 与零上传 PWA 缺本地门控，编辑后被迫标 `offlineEditedAfterVerify = true` | **100% 同源单内核**：`worker-compute.js` 加载 `gloss_core.wasm`，在线零上传 PWA 与离线可编辑包本地签发与 CLI 字节级一致的 `.receipt.json` |
| **2. 高通量图形纯 Python 热循环** | 为恪守 `dependencies = []`，`scene_graph.py`、`perceptual_gate.py`、`view_compiler.py` 依赖 `ElementTree` + 正则与纯解释器循环 | • 20 MB SVG 场景索引：`> 30x` 提速（`< 40 ms`）<br/>• 8 万 Visium HD 多边形 / 10 万散点框选：`< 3 ms`<br/>• `sparse_*.bin` 单列解压：`< 0.3 ms`（释放 Python GIL） |
| **3. 非 Python 3.11+ 环境与 R 端分发** | `pyproject.toml` 强依赖宿主机 `python >= 3.11`，RHEL/Rocky 9 默认 `3.9` 或纯 R 环境存在装机摩擦 | 预编译 5 平台 `abi3-py311` 零依赖 Wheel + 原生 `C-ABI` 头文件（`include/gloss_core.h`）供上游 R 直连 + 零 Python 轻量 `gloss-core-cli` |
| **4. 5.5 万行双动态栈契约漂移** | Python `dict[str, Any]` 与前端 2.4 万行无类型 JS 靠人工同步 Schema `1.2 → 1.4` 字段 | 以 `schemas/v1.4/*.schema.json` 为单一真源，联动 Rust `serde` 强类型、Python `TypedDict` 与前端零转译 `tsc --noEmit --checkJs` |

---

## 2. 总体架构与五 Crate 工作区布局

```mermaid
flowchart TB
  Schemas["schemas/v1.4/*.schema.json\n单一契约真源"]

  subgraph CoreRS["packages/core-rs/ (Cargo Workspace)"]
    Core["crates/gloss-core\nvfs/manifest · tabular/CSC · scene(SVG/Affine) · spatial(R-Tree)\ngates(fidelity+perceptual) · grammar(layout algebra) · view(solver)"]
    Wasm["crates/gloss-wasm\nwasm32-unknown-unknown\n零 glue 工具链 · 纯线性内存 ABI (<180KB / gzip <75KB)"]
    FFI["crates/gloss-ffi\ncdylib / staticlib + include/gloss_core.h\nPython ctypes(GIL-free) & 上游 R extendr/.Call"]
    Py["crates/gloss-py\nPyO3 abi3-py311 官方预编译 Wheel"]
    Cli["crates/gloss-cli\n零 Python 独立校验/索引二进制"]
    Core --> Wasm & FFI & Py & Cli
  end

  subgraph PythonEngine["packages/engine/ & packages/mcp/"]
    Bridge["_core_bridge.py\nGLOSS_ENGINE_BACKEND=auto|rust|python\n透明加速 + 差分回退"]
    Orch["四层认识论账本 · SQLite 多层语义图谱\n领域闭环插件 · Figure Diff · Daemon/Serve · MCP Server"]
    Bridge --> Orch
  end

  subgraph WebCanvas["packages/canvas/ (tsc --checkJs)"]
    Worker["worker-compute.js v2\n按需加载 gloss_core.wasm"]
    Modes["本地 Web App (127.0.0.1) · 零上传 PWA (app/)\n单文件 .gloss.html (lite 免 WASM / multi&full 内嵌)"]
    Worker --> Modes
  end

  Schemas -.-> Core & Bridge & Worker
  Py & FFI --> Bridge
  Wasm --> Worker
```

### 2.1 零外部 WASM 工具链的精简线性内存 ABI
为避免 `wasm-bindgen-cli` 版本漂移及 30–50 KB 胶水膨胀，`crates/gloss-wasm` 与 `crates/gloss-ffi` 共享同一套极简 C/WASM 二进制安全调用契约：
- `gloss_alloc(len) -> ptr` / `gloss_dealloc(ptr, len)`
- `gloss_invoke(op_ptr, op_len, req_ptr, req_len) -> u64`（高 32 位为返回指针、低 32 位为字节长度，执行纯内存 JSON/二进制算子后由调用方调用 `gloss_free_result(ptr, len)` 回收）
- `gloss_invoke_bin(op_ptr, op_len, meta_ptr, meta_len, bin_ptr, bin_len) -> u64`（零 Base64 拷贝直传 `.bin` / `.svg` / 原始字节块）

该设计使纯 `cargo build --target wasm32-unknown-unknown --release` 即可零额外工具吐出独立 `.wasm` 文件，直接运行于经典 Web Worker、单文件 `.gloss.html`、Node 与 Bun 测试环境。

### 2.2 模块边界守则
- **下沉至 `gloss-core`（Rust）**：`manifest` SHA-256 批量校验、`gloss-sparse-csc-v1` 列式解压/压缩、RFC-4180 CSV 列扫描 + `quantile_r7`/MAD/Spearman、零分配 SVG 场景与仿射/Path 紧包围盒、紧凑静态 2D R-Tree（多边形 + 高密散点）、`fidelity_gate`、`perceptual_gate`、可组合布局代数解析与六门控、`view_compiler` 碰撞避让与无损 SVG 写出。
- **保留在 Python（`packages/engine` + `packages/mcp`）**：四层认识论账本（`workspace.py` / `comments.py` / `artifacts.py` / `lineage.py`）、SQLite 多层语义图谱（`semantic_graph.py`）、领域闭环插件（`plugins/*` / `feedback.py`）、`figure_diff.py`、`counting.py`、`serve.py` / `daemon.py` / `cli.py` / `living_unit.py`、`gloss_mcp` 与未来 Python 绘图捕获器。

---

## 3. 五阶段落地计划（P0 → P4）

- **Phase 0（契约真源、差分测试台与前端类型检查）**：落盘 `schemas/v1.4/*.schema.json`、`gloss_tools/_core_bridge.py`、`evals/parity_harness.py` 与 `packages/canvas/tsconfig.json`（`tsc --noEmit --checkJs`）。
- **Phase 1（`packages/core-rs` 建仓与数据/空间热路径）**：实现 `vfs/manifest`、`tabular/csc` 与 `spatial` 平面 R-Tree；打通 `gloss-ffi` / `gloss-py` / `gloss-wasm` 并接入 Python `_core_bridge.py` 与前端 `worker-compute.js`。
- **Phase 2（SVG 场景内核与双门控同构）**：实现 `scene`、`fidelity_gate`、`perceptual_gate`；在线零上传 PWA 与离线可编辑包支持本地真保真回执签发与视觉感知审计。
- **Phase 3（布局代数与视图编译器大一统）**：实现 `grammar` 与 `view`（碰撞避让、主题 Profile、SVG 写出）；收敛前端重复布局代数解析，严控 `.wasm <= 180 KB`（gzip `<= 75 KB`）且单图 `canvas-lite.html` 维持无 WASM `< 450 KB`。
- **Phase 4（多平台预编译分发、R `C-ABI` 与独立 CLI）**：产出 `include/gloss_core.h`、`gloss-core-cli`、双后端 CI 差分矩阵与 5 平台 `abi3-py311` Wheel 构建流（`.github/workflows/build-core.yml`）。
