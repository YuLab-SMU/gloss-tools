# `packages/mcp` — Semantic Gated MCP Server & Interactive MCP App Adapter

面向主流科研与编码 AI 工作台（Claude Science、Claude Code、Codex、Cursor、Antigravity、Biomni）的标准 Model Context Protocol 服务端与交互画布桥接层。

完整接口契约与门控反馈协议见 [`docs/modules/04-agent-interfaces.md`](../../docs/modules/04-agent-interfaces.md)。

## 核心设计原则

1. **高层语义原语，拒绝原始大文件倾倒**：全部确定性逻辑委托给 `packages/engine`，返回紧凑 JSON 载荷与明确的 `gate_status`（`PASS` / `WARN` / `FAIL`）及可执行 `retry_guidance`，支持 Agent 在安全边界内自动重试收敛。
2. **工具与空间画布一体联动（MCP Apps）**：除暴露 8 个核心数据/渲染/认知工具外，通过 `gloss_open_canvas` 与 `ui://gloss/canvas` 资源直接将 [`packages/canvas`](../canvas/README.md) 挂载进工作台侧栏，实现“人用鼠标圈选异常或微调排版 ↔ Agent 跨源检索验真与全局布局求解”的实时协作。

## 暴露的 9 个标准工具

- **感知与可信护栏**：`gloss_inspect`、`gloss_audit`
- **语义智能呈现与重放**：`gloss_compile_view`、`gloss_replay_view`、`gloss_verify_view`
- **结晶核探针、认知账本与跨图图谱**：`gloss_focus_probe`、`gloss_project_graph`、`gloss_work_ledger`
- **空间交互画布挂载**：`gloss_open_canvas`
