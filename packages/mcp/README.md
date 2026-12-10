# `packages/mcp` — Semantic Gated MCP Server, Prompts, Resources & MCP App Adapter

面向 Claude Code、Claude Desktop、Cursor、Codex、Antigravity、Biomni 及任何兼容 Model Context Protocol（`2025-03-26`）的科研与编码工作台的**零外部依赖**标准 MCP 服务端。

完整接口契约与门控反馈协议见 [`docs/modules/04-agent-interfaces.md`](../../docs/modules/04-agent-interfaces.md)。

## 快速接入任意 Agent 工作台

```bash
# 1. 自动生成对应宿主的 MCP 配置（支持 --write 直接安全合并写入）
glt mcp config --client claude-code --raw
glt mcp config --client cursor --raw
glt mcp config --client antigravity --raw
glt mcp config --client codex --raw

# 2. 启动服务端（默认二进制安全 stdio，同时支持 Streamable HTTP）
glt mcp serve
glt mcp serve --transport http --host 127.0.0.1 --port 8766
```

## 完整 MCP 能力面

### 1. 15 个带标准 `annotations` 的门控语义工具（`tools/list`）
所有只读工具声明 `readOnlyHint: true` 方便宿主自动放行；所有写入工具严格保护只读 `.gloss/` 源核并返回结构化 `gate_status`（`PASS` / `WARN` / `FAIL`）与可执行 `retry_guidance`：
- **对象空间感知、渐进查询与产物持久化**：`gloss_inspect`、`gloss_query`、`gloss_artifact`、`gloss_audit`
- **语义智能呈现与保真校验**：`gloss_compile_view`、`gloss_replay_view`、`gloss_verify_view`
- **视觉焦点探针、四层认识论账本与跨图图谱**：`gloss_focus_probe`、`gloss_work_ledger`、`gloss_project_graph`、`gloss_graph_read`、`gloss_accrete_context`
- **主容器交互桥与活单元交付**：`gloss_open_canvas`、`gloss_drive_workbench`、`gloss_mount_ui`

### 2. MCP Resources & 动态 Resource Templates（`resources/list`, `resources/templates/list`）
- `ui://gloss/canvas`（`text/html;profile=mcp-app`）：内嵌式 Gloss 主容器交互画布
- `gloss://skill/{name}`（`text/markdown`）：无需本地安装技能文件，纯 MCP 客户端即可直接读取全部 6 套 `SKILL.md`
- `gloss://space/{target_path}`（`application/json`）：单图或项目级 Gloss 对象空间紧凑总览
- `gloss://artifact/{target_path}/{artifact_id}`：直接读取对象空间中持久化保存的过程产物源码

### 3. MCP Prompts（`prompts/list`, `prompts/get`）
- `gloss_author_artifact`：针对当前图表真实语法编撰并持久化定制微件/镜头/布局（反模板化 Agentic 流程）
- `gloss_investigate_anomaly`：四步异常调查与强制回炉数据证伪
- `gloss_design_publication`：契约级零失真出版排版与保真回执
- `gloss_audit_manuscript`：投稿前四门控统计对账与离线 `.gloss.html` 活研究单元导出

### 4. 双传输通道与跨厂商兼容
- **Binary-safe `stdio`**：原生支持 NDJSON 与字节精确的 `Content-Length` 帧（修复中文 UTF-8 字节计数偏差），支持 JSON-RPC 2.0 批处理与 `-32700` 解析错误恢复；
- **Streamable HTTP（`--transport http`）**：零外部依赖 `POST /mcp` JSON-RPC 2.0 + `GET /health` + CORS；
- **OpenAI / Gemini Strict Schema**：内置 `to_openai_strict_schema()` 兼容严格函数调用校验。
