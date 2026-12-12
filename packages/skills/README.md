# `packages/skills` — Portable Agentic Workflow Protocols (`SKILL.md`)

面向 Claude Code、Codex、Cursor、Antigravity 及任何支持 `SKILL.md` 或 MCP Resources（`gloss://skill/<name>`）的科研与编码智能体的可移植协议族。

核心原则：**用户全程用自然科研语言指挥 Agent，无需手写 R 或背诵 `.gloss` 术语；Agent 调 R 画图时默认经由 `gloss_capture` 生成可交互、可自动排雷的活图表，并自动读取用户在画布上的框选与批注继续协作。**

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

# 写入常驻默认出图规则（让 Agent 逢 R 画图自动走 gloss，哪怕目录里还没有 .gloss）
glt rules --client claude-code --write CLAUDE.md
# 或 Cursor: glt rules --client cursor --write .cursor/rules/gloss-figures.mdc

# 若宿主仅接入了 MCP（未本地安装 Skills），也可直接读取 MCP Resource：
#   gloss://skill/gloss
#   gloss://skill/gloss-workbench-copilot
```

## 内置协同协议包

| Skill 名称 | MCP Resource URI | 核心职责与适用场景 |
| :--- | :--- | :--- |
| **`gloss`** | `gloss://skill/gloss` | **默认 R 出图总入口与路由**：只要用户让 Agent 画图/改图/查异常/核对图注，自动通过 `gloss_capture` 出图、报静默丢点、开交互画布，并读取用户框选与空间批注。 |
| **`gloss-workbench-copilot`** | `gloss://skill/gloss-workbench-copilot` | **主容器副驾驶与专属产物编撰协议**：按当前图表真实语法按需生成交互微件/镜头/布局，通过 `gloss_artifact` 持久化并热挂载到实时画布。 |
| **`gloss-investigate`** | `gloss://skill/gloss-investigate` | **开放世界异常破案协议**：读取用户在图上框选的焦点探针 + `gloss_query` 表格/源码切片 + 三源证据锚定 + 强制回炉硬数据证伪。 |
| **`gloss-view-design`** | `gloss://skill/gloss-view-design` | **零失真出版排版与跨版本重放协议**：不改 R 源数据，编译 Nature/Cell 期刊单双栏与色盲安全配色，数学校验坐标零偏移，并支持数据更新后重放。 |
| **`gloss-audit-report`** | `gloss://skill/gloss-audit-report` | **投稿前四门控排雷、Figure Diff 修回核对与离线交付协议**：核对正文/图注与图表底层数据，重跑图后逐句定位过期原句，导出单文件离线 `.gloss.html`。 |
| **`gloss-perturbation-discovery`** | `gloss://skill/gloss-perturbation-discovery` | **跨 MCP 虚拟扰动与机制裁决协议**：组合 `gloss-mcp` + 富集/扰动模型 MCP + 文献检索，产出派生验证图与交互镜头。 |
| **`gloss-perturbation-loop`** / **`gloss-phylogeny-loop`** / **`gloss-spatial-loop`** | `gloss://skill/gloss-*-loop` | **领域闭环专项协议**：面向 Perturb-seq、ggtree 系统发育与 Visium HD 空间转录组的多轮闭环收敛验证。 |
