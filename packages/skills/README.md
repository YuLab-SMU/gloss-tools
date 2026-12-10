# `packages/skills` — Portable Agentic Workflow Protocols (`SKILL.md`)

面向 Claude Code、Codex、Cursor、Antigravity 及任何支持 `SKILL.md` 或 MCP Resources（`gloss://skill/<name>`）的科研与编码智能体的可移植协议族。

核心原则：**主容器负责通用的底层原语与护栏，Agent 在 Gloss 对象空间内按需生成、迭代并持久化专属微件、镜头、视图与分析产物（`gloss_artifact` / `glt artifact`），而不是把多样化的科学图表强塞进固定模板。**

## 一键安装与接入

```bash
# 查看全部内置技能
glt skills list

# 安装到通用 .agents/skills（Antigravity / 跨宿主标准）
glt skills install --target agents --scope project

# 安装到 Claude Code / Cursor / Codex（支持 --scope user 安装到全局用户目录）
glt skills install --target claude-code --scope project
glt skills install --target cursor --scope project
glt skills install --target codex --scope user

# 若宿主仅接入了 MCP（未本地安装 Skills），也可直接读取 MCP Resource：
#   gloss://skill/gloss
#   gloss://skill/gloss-workbench-copilot
```

## 六大协同协议包

| Skill 名称 | MCP Resource URI | 核心职责与适用场景 |
| :--- | :--- | :--- |
| **`gloss`** | `gloss://skill/gloss` | **总入口与对象空间渐进感知路由**：强制先执行 `space` / `inspect` / `query`，保持 `.gloss/` 源核只读，按任务分流并保持 MCP + CLI 双载体对等。 |
| **`gloss-workbench-copilot`** | `gloss://skill/gloss-workbench-copilot` | **主容器副驾驶与专属产物编撰协议**：按当前图表真实语法按需生成交互微件/镜头/布局，通过 `gloss_artifact` 持久化进对象空间并持续迭代维护，配合 `window.glossUI` 与 SSE 热挂载。 |
| **`gloss-investigate`** | `gloss://skill/gloss-investigate` | **开放世界异常破案协议**：视觉焦点探针 + `gloss_query` 表格/源码切片 + 三源证据锚定 + 强制回炉硬数据证伪（保留 `refutes` / `unmeasured`）+ 持久化调查产物。 |
| **`gloss-view-design`** | `gloss://skill/gloss-view-design` | **语义级智能呈现与跨版本重放协议**：不改源核，基于 `role_contracts` 编译零失真出版/汇报视图并通过 `verify_view` 数学保真校验，支持跨数据更新 `view replay`。 |
| **`gloss-audit-report`** | `gloss://skill/gloss-audit-report` | **投稿前四门控排雷与活研究单元交付协议**：全项目校验 SHA-256、漏斗/静默丢行与图注定量口径，打包导出携带全部视图、证据与过程产物的离线 `.gloss.html`。 |
| **`gloss-perturbation-discovery`** | `gloss://skill/gloss-perturbation-discovery` | **跨 MCP 开放世界虚拟扰动与机制裁决协议**：组合 `gloss-mcp` + 富集/机制裁决 MCP + 弹性算力/扰动模型 MCP + 文献检索，产出派生验证图与持久化的 Perturbation Studio 微件。 |
