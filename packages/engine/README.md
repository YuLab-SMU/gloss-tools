# `packages/engine` — Core Runtime, Gloss Object Space & Unified CLI (`glt`)

纯 Python 确定性核心引擎与统一命令行工具（`gloss-tools` / 简写 `glt`），零外部依赖、零活体 R 会话依赖，直接消费开放 `<fig>.gloss/`（目录 / `.gloss.zip` / `.gloss.tar.gz` / `.gloss.html`），向上统一支撑 CLI、MCP Server、SessionStart Hooks 与主容器运行时。

[研究单元教程](../../docs/guide/11-research-units.md)演示如何将原始行绑定到问题，核对可见字段，再用 `--expect-digest` 导出已审阅的版本。

## 核心子模块与职责

1. **协议加载、渐进查询与可信审计护栏**（[模块 01](../../docs/modules/01-engine-and-audit.md)）
   - `bundle.py` / `inspect.py` / `query.py`：只读零侵入多容器加载器、`< 4 KB` 全局感知摘要，以及对内部数据表（过滤/排序/分页）、嵌入源码、语义场景与文件列表的受控渐进查询；
   - `audit.py` / `lineage.py`：`manifest.json` SHA-256 哈希锁核验、`data_funnel` + `row_accounting` + `omitted.json` 全链路样本损耗排查、图注定量声明对账与 `parent_capture_id` 演化差异审计。
2. **Gloss 对象空间产物持久化层**
   - `artifacts.py`：面向单图（`<fig>.gloss.work/artifacts/`）与多图项目（`.gloss-space/artifacts/`）的开放式过程产物存储，保存并维护 Agent 与人协作过程中生成的定制微件、镜头、布局、脚本、派生视图与笔记（绑定源核哈希、自动检测过期、严格禁止写入只读 `.gloss/`），并自动随 `.gloss.html` 打包流转。
3. **语义场景图与约束式智能呈现编译器**（[模块 02](../../docs/modules/02-semantic-view-engine.md)）
   - `scene_graph.py` / `view_compiler.py` / `fidelity_gate.py` / `visual_gate.py`：三级编辑契约（`locked` / `editable` / `gated`）、语义令牌同步换色、文字避让补引线、跨版本视图重放与数学保真回执。
4. **视觉焦点探针、四层认知账本与跨图图谱**（[模块 03](../../docs/modules/03-cognition-and-graph.md)）
   - `focus.py` / `workspace.py` / `project_graph.py` / `semantic_graph.py`：双向视觉寻址探针、四层认识论卫生账本、跨图实体穿透网与多层次语义图谱。
5. **Agent 生态接入载体**
   - `ecosystem.py` / `serve.py` / `living_unit.py`：多客户端 MCP 配置生成、便携 Skills 一键安装、`SessionStart` 确定性态势钩子、`doctor` 环境自检、SSE 实时容器桥与离线 `.gloss.html` 导出。

## 统一 CLI 命令树（`glt [--format json|compact] [--fail-on-warn]`）

```text
glt
├── space         # 单图或项目 Gloss 对象空间总览（源图 + 视图 + 认知态 + 持久化产物）
├── inspect       # 毫秒级渐进感知源图结构、语义色板与静默隐患预警
├── query         # 受控渐进查询内部数据表（过滤/排序/分页）、源码、语义场景或文件清单
├── artifact      # 保存与查询产物，预览、保存和导出研究单元（unit | save-unit | open-unit | export-unit）
├── audit         # 四门控哈希完整性、样本损耗漏斗、图注定量对账与谱系审计
├── diff-lineage  # 比对前后两代图表对象的样本增删与参数变更
├── view          # compile | replay | verify | check-visual | profiles
├── focus         # decode | locate（图面视觉选区/分支 <-> 实体与数据行双向寻址）
├── work          # init | show | add-evidence | add-hypothesis | reverify | decide | accrete | mount-ui | drive | inbox
├── project       # index | lookup（.gloss-project.json 跨图实体穿透）
├── graph         # build | read | digest（多层次语义图谱与首跳态势卡）
├── open          # 启动本地零后端交互容器 + SSE 双向热同步服务
├── export-living # 打包只读源图、多态视图、认知账本与全部持久化产物为离线 .gloss.html
├── mcp           # serve (--transport stdio|http) | config (--client claude-code|cursor|codex|antigravity)
├── skills        # list | show | install (--target agents|claude-code|cursor|codex|antigravity)
├── hook          # session-start | config（确定性 SessionStart 上下文注入钩子）
└── doctor        # 一键自检 Python、MCP、容器模板、内置 Skills 与工作区 .gloss 对象状态
```
