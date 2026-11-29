# `packages/canvas` — Investigation & Constrained Styling Canvas + Living Research Unit

零强制后台依赖的纯静态 Web 交互画布与自包含**“活研究单元（Living Research Unit）”**导出壳，补齐主流 AI 工作台缺失的**图形空间交互界面**。

完整交互架构与导出格式规范见 [`docs/modules/05-canvas-and-living-unit.md`](../../docs/modules/05-canvas-and-living-unit.md)。

## 双模协同核心能力

1. **探索汇流模式（Investigation Mode）**
   - **视觉点火**：支持矢量图元框选、聚类热图树分支点选与十万点级光栅层空间拾取，实时生成外部寻址探针 `FocusProbe`；
   - **三源同屏汇流**：右侧并列呈现 **① 账本内真相**（实体身份、组内偏离度、协变量共变、漏画同伴预警）、**② 本地现场线索**（实验日志、临床备注、代码变更）与 **③ 外部世界证据及回炉验真状态**（醒目区分 `supports` 已证实、`refutes` 已证伪排除与 `unmeasured` 未测量）；
   - **跨图穿梭与科学裁决**：一键跳看选中实体在全课题其余 `.gloss` 图中的落点，记录人类研究者的最终科学裁决至 `decisions.json`。
2. **受约束智能排版模式（Constrained Styling Mode）**
   - **人机共创直接操纵**：物理锁死数据坐标零漂移（Data Rail），支持自由拖拽标签实时弹性重连引线与碰撞预警、点击语义令牌全图+图例原子同步换色、图例磁吸停靠及期刊/汇报主题实时预览；
   - **统一声明式规范与实时保真绿灯**：人工微调与 Agent 自动排版统一序列化为可跨版本重放的 `.gloss.view/specs/*.json`，前端常驻仿射不变性保真校验徽章（`Δ < 0.001 pt`）。

## 四种零摩擦运行与交付形态

- **工作台侧栏挂载（MCP App）**：通过 `packages/mcp` 直接在 Claude / Cursor / Antigravity 内同屏联动；
- **浏览器本地拖入（Drop-in Viewer）**：免安装直接拖入 `.gloss` 目录或压缩包；
- **报告内嵌组件（Quarto / HTML Widget）**：无缝嵌入动态分析文档；
- **自包含活知识晶体（`<fig>.gloss.html`）**：单文件打包晶核、多态视图与完整证据排除链，双击离线可查、后续 Agent 读取可继续追问，亦可作为共享工作记录（Shared Working Record）中的一等图形证据对象。
