# Changelog (`gloss-tools`)

本文件记录 `gloss-tools` 从核心协议底座到产品化科学矢量工作台（Gloss Workbench）的阶段性工程实现与关键变更。

---

## [0.8.0] - 2026-12-30 — 把一次追问保存下来，交给合作者核对

- **追问与复核**。CLI、Canvas 和 MCP 可以读取同一个研究单元。保存问题、原始行与核验依据，区分支持、反驳和未测量。图表或行绑定失效时提示重新核验。
- **按范围分享**。审阅件只包含获准分享的字段和来源。增加单元格授权、修订冲突检查和预览摘要校验。离线 HTML 可按行搜索，支持小屏阅读和键盘恢复。收紧授权无法撤回已发出的副本。见[审阅教程](docs/guide/11-research-units.md)。
- **图表交互**。可直接高亮树的一支、命名、标记末端和外圈注释。双图比较根据可用空间调整，进入编辑模式时不再淡化其他图元。
- **安装与验证**。统一安装包包含 21 个 MCP 工具、9 套技能和静态画布，要求 Python 3.11 或更新版本。原生加速扩展单独提供。双后端测试使用独立示例，安装检查从源码包构建 wheel 后执行。
- **兼容性**。保留原有源图、视图和工作区。新单元写入项目的 `.gloss-space/artifacts/`。回退到 v0.7.0 可继续使用原图，请保留新单元以便升级后读取。

---

## [0.7.0] - 2026-12-16 — 从读图到跨图追踪

- **读图与工作台**。打开图表先看读图提示，可直接搜索或点选对象。切到工作台后保留选中项，按需查看原始行、批注和对比结果。
- **集合与关系图**。选中富集气泡后，可逐个追踪成员在其他图里的点、节点和热图行。图表连线与对象匹配放在同一页，点连线可查两图同名对象，并排核对后可返回原处。集合统计量只属于原条目。
- **假说与证据**。按当前对象筛选记录，区分直接核验、经证据关联和人的决定。基因、药物、文件与变量分开显示，可展开核验过程和原文。审阅包和公开展示包默认移除含原文的导读。
- **点与标签**。对筛选后行号错位的点图层，在坐标未经变换且能唯一匹配时恢复原始行绑定。无法确定的绑定会提示核对。核验面板说明绘图前筛选和越界情况，关系图单独标明「有记录，未定位」的对象。
- **使用指南**。新增读图、工作台、集合成员和关系图的操作示例，见 [画布读图指南](docs/canvas-reading.md)。

---

## [0.6.0] - 2026-12-15 — 画布工作台与引线编辑

- **工作台**。从左侧图表栏切换或并排查看图表，点选图元后可直接查看数据、筛选表格、添加批注。自由分屏支持调整分隔线、保存布局和撤销。窄屏下，数据表和属性面板轮流使用画布下方的空间。
- **引线编辑**。进入编辑模式后，可直接选中引线，或按标签名选择短线和重叠线。拖动文字或引线时，文字端跟随标签边界，数据端保持固定。支持拉开标签、取文字色、调整线型、线宽和间距，也可同步到全图或重置。适用于有明确标签绑定的 SVG 直线和折线。
- **保存与核验**。完整归档保留引线设置，视图编译器支持回放 `style_leader`。浏览器和引擎都会检查原有引线的数据端是否缺失或偏移。导出 SVG 时会移除用于拾取细线的辅助区域。
- **交互回归**。新增 `scripts/verify_canvas_workbench.py`，覆盖桌面和模拟触控操作、撤销、离线归档重开、分享范围与引线锚点核验。

---

## [0.5.0] - 2026-12-12 — 告别 Illustrator：出版级编辑工作台（Publication Studio）、多图拼版工坊与跨版本签名固化闭环

### 1. P0 单图出版级精修工作台 (`packages/canvas/src/editor-studio.js`, `editor-studio.css`)
- **专属编辑工作区与物理版心**：新增编辑模式底部矢量工具栏与右侧「编辑排版」专属抽屉，内置 6 套期刊一键预设（Nature 单栏 `89 mm`、Nature 双栏 `183 mm`、Cell 全宽 `174 mm`、极简 PoV、组会大字版 `254 mm`、黑白印刷安全）与自定义物理 `mm` 尺寸，导出矢量 SVG 保留精确毫米物理宽/高。
- **离散/连续色板与图例原子联动**：支持 Okabe-Ito、Nature NPG、Science AAAS、Lancet、黑白印刷与单组调色/分组聚光，及 Viridis / Cividis / Magma / PuOr / RdBu / Blues / Reds 连续色带反转，内置零依赖纯 JS PNG 编码器实时重绘连续 colorbar `<image>`。
- **全局与分角色排版 + 数据轨道红线**：支持全图字体、`tabular-nums` 等宽数字与按语义角色独立调字阶/配色/加粗；开放 `axis_tick` 样式与锚点旋转（`0° / -30° / -45° / -90°`）以防重叠，同时物理锁死数据图元坐标与刻度数值文本内容；支持面板底色、L 型坐标轴、网格降噪、空心圆环（Hollow）、双通道虚线（Dual-Dash）与整组图例拖拽/四角停靠/直接分组标注。

### 2. P1 科研富文本、矢量标注与无变形局部放大镜
- **科研富文本排版**：支持 `*斜体*`、`**粗体**`、`^上标^`、`_下标_`、多行换行及 `× ± μ α β ≤ ≥ Δ` 快捷符号栏，编译为跨软件通用的标准 SVG `<tspan>`（含 `dy` 基线偏移与回位）。
- **科研专属矢量标注**：新增拖拽式显著性门形括号（`S`，带快捷 P 值芯片与独立端/脚柄）、增强引线标注（`C`，直/折/曲线与圆点/箭头端点）、非破坏性高亮图形（`R`，框/圆/阴影带/箭头/直线与缩放柄）、自由富文本框（`T`，可选卡片底框）、实时矢量局部放大插图（`Z`，严格等比例单因子 `scale(s)` 零拉伸变形、剥离克隆图元 `data-gloss-*` 绑定防保真误报），以及框选多选对齐/等距分布、`⌘D` 复制与方向键微调。

### 3. P3 画布精修 ↔ 可回放 `.gloss.view` 签名固化与印刷导出 (`view_compiler.py`, `serve.py`, `cli.py`, `workspace.py`)
- **语义视图编译器与无损跨版本重放**：新增 `canvas_edits_to_operations` / `promote_canvas_edits` 与 CLI `glt view promote`，将画布精修编译为基于语义选择器的 `gloss-view-spec` 并通过双后端 `fidelity_gate` 签发 `Δ = 0.0000 pt` 保真回执，支持 `glt view replay` 一键迁移到新版 `v2.gloss`；严格拦截任何锁定刻度或数据标签内容篡改（`CONTRACT_LOCKED_VIOLATION`）。
- **本地服务强化与出版交付**：新增 `/api/promote-canvas-edits`、`/api/verify-canvas-svg`、`/api/export-figure`（自动探测 `rsvg-convert` / `inkscape` / `cairosvg` 输出原生矢量 PDF，离线/缺失转换器时自动走纯净矢量打印流）；补全 `save_canvas_edits` 全字段持久化并抑制自保存 SSE 抖动。

### 4. P2 多图出版拼版工坊与专题用户指南 (`surfaces.js`, `docs/guide/08-publication-studio-editing.md`)
- **交互式多图拼版（`组图版 → 拼版编辑`）**：支持 5 套期刊版心（89 / 120 / 174 / 183 / 254 mm）、跨子图物理字号统一（`unifyFontPt`）、A/B/C 角标、行列排序与相对宽度权重调节，并通过 `composePlateSvg()` 自动做子图级 SVG ID 命名空间隔离，一键导出整版矢量 SVG / 600 DPI PNG / 矢量 PDF；精简审阅包 `canvas-lite.html` 维持 `443 KB`（`< 460 KB` 门禁）。
- **完整图文用户文档**：新增专题教程 `docs/guide/08-publication-studio-editing.md` 及 4 份 Playwright 实机高清截图与操作动图（`docs/guide/assets/08..11`），并同步更新总览指南、FAQ 速查卡与 GitHub Pages 文档目录。

---

## [0.4.0] - 2026-12-12 — Rust/WASM 确定性微内核、双轨 Web App 工作台与 M3 论文修回闭环

### 1. Rust/WASM 确定性微内核与四端同构 (`packages/core-rs/`, `schemas/v1.4/`)
- **五 Crate Rust 确定性微内核 (`packages/core-rs/`)**：将纯函数重算力底座下沉为零 `regex`、零系统 C 库依赖的 `gloss-core`，同步编译为 `gloss-ffi`（稳定 C-ABI 动态/静态库 + `include/gloss_core.h`，供 Python `ctypes` 释放 GIL 调用与上游 R `gloss` 直连）、`gloss-wasm`（零胶水线性内存 `wasm32-unknown-unknown`）、`gloss-py`（`PyO3 abi3-py311`）与 `gloss-cli`（零 Python 独立原生二进制 `gloss-core-cli`）。
- **核心算子全覆盖与 100% 差分对账**：覆盖 `manifest` SHA-256 批量校验、`gloss-sparse-csc-v1` 列式 zlib 编解码（5 万细胞 `< 0.2 ms`）、RFC-4180 流式 CSV 列投影、`quantile_r7` / Spearman 秩相关、紧凑平面 2D BVH/R-Tree（多边形 + 散点空间反查）、零分配 `roxmltree` SVG 场景/仿射/Path 紧包围盒、`fidelity_gate`、`perceptual_gate`（Machado CVD + CIEDE2000 + $O(N \log N)$ 扫描线遮挡）、可组合布局代数解析与坐标感知多障碍标签避让求解。
- **Python 透明加速与自动回退 (`_core_bridge.py`)**：支持 `GLOSS_ENGINE_BACKEND=auto|rust|python` 无缝切换，无预编译二进制时自动回退纯 Python 参照实现；`glt doctor` 新增 `core_kernel` 状态自检；新增 `evals/parity_harness.py` 与双后端 CI 矩阵回归。
- **浏览器 WASM 算力宿主与前端 TypeScript 静态护栏 (`packages/canvas/`)**：新增 `schemas/v1.4/` 七套单一契约 JSON Schema、`packages/canvas/tsconfig.json`（零转译 `tsc --noEmit --checkJs`）、`src/wasm-bridge.js` 与 `src/worker-compute.js` v2；模块化 Web App 与零上传在线 PWA 按需懒加载 `gloss_core.wasm`（首屏 `+0 B`），单图只读 `canvas-lite.html` 维持 `426.8 KB` 零 WASM 开销。

### 2. 双轨 Web App 工作台、单实例守护进程与零上传在线 PWA (`packages/canvas/`, `packages/engine/`)
- **三层渐进运行态**：确立本地引擎托管的多文件模块化 Web App（`127.0.0.1`，`glt open` 单实例守护进程 `daemon.py` + 流式 `/api/bootstrap` + HTTP `Range` 二进制流 + `< 1 KB` 增量 SSE + Token/Origin 本地锁）为主力工作台；复用同源产物支撑零上传在线 PWA（`File System Access API` 本地目录直挂与 `⌘S` 回写 `.gloss.work/`）；按图能力裁剪单文件 `.gloss.html`（单图 `review` 空壳由 `1.88 MB` 压降至 `~427 KB`）。
- **可信修回与多模态演进（M3 T01–T11）**：落地 `diff_figures`（`glt diff` / `gloss_diff`）论文原句对账、安全视图重放与批注迁移、`archive`/`review`/`public` 分享隔离边界、活图布局语法（`gloss-living/v1`）、Points-of-View 感知门控以及 Perturbation / Spatial / Phylogeny 领域闭环插件。

---

## [0.3.0] - 2026-11-29 — 产品化四模态工作台、两级编辑契约与图例⇄主图双向语义联动

### 1. 图例 ⇄ 主图底层语义标尺图谱与同步编辑 (`packages/canvas/`, `packages/engine/`)
- **语义标尺与图例解析器 (`scaleGraph` & `semanticGuides`)**：
  - 在 `packages/canvas/index.html` 中完整接通 `.gloss/asset-map.json` 的 `ir.scales`（支持 `log-10`、`log2`、`log`、`sqrt`、`reverse`、`identity` 变换与分数字符串如 `GeneRatio`）、`ir.layers.aes` 通道映射及 `ir.guides.entries`（`swatch_elements`、`label_elements`、`bar_elements`、`tick_elements`）。
  - 自动拟合不同绘图引擎（`ggplot2` / `clusterProfiler` vs `ComplexHeatmap`）连续色条的上下极性（`topIsHigh`），并将每个语义图例拆分为左侧图层树中的独立图层（`guide:G1`、`guide:G2` 等），支持实时矢量缩略图预览与单图例独立拖拽位移（`doc.guideOffsets`）。
- **主图 ⇄ 图例双向实时交互**：
  - **主图 → 图例**：悬停主图任意数据图元时，在绑定的连续色条上实时渲染刻度指针与精确数值胶囊，并在离散图例或尺寸图例上同步高亮对应分类/尺寸档位；悬停提示框（`#float-tip`）自动向光标左侧避让，保证右侧图例全程无遮挡。
  - **图例 → 主图**：支持悬停图例条目预览对应数据图元、点击离散类别或尺寸档位聚光过滤主图、以及在连续色条上按住上下拖拽进行数值区间刷选（Range Brushing），过滤结果实时同步至跨图实体选中态与右侧属性滑块。
- **100% 同步样式编辑与导出保真**：
  - **连续色阶矢量同步**：切换预设双极/单调色阶、三段自定义色标或反转色阶方向时，同时重绘 `ggplot2` 连续散点/气泡、`ComplexHeatmap` 矩阵单元，并用动态 `<linearGradient>` 矢量 `<rect data-gloss-synth-cbar>` 替换 `ggplot2` 原始静态 PNG `<image>` 色条，确保画布与导出的 SVG / 600 DPI PNG 完全一致。
  - **散点尺寸与图例圆同步缩放**：前端 `doc.pointScale` 与后端编译器 `packages/engine/src/gloss_tools/view_compiler.py`（`resize_points`）同步按比例缩放主图 `data_mark` `<circle>` 与 `size` 图例 `swatch_elements` `<circle>`。
  - **离散色块与分类重命名联动**：单类别调色器与分类名称内联重命名（`doc.scaleLabelOverrides`）在图例色块、SVG 图例文本与主图图元之间实时联动。

### 2. 两级可编辑契约显式化与原位交互打磨 (`packages/canvas/index.html`)
- **两级编辑心智透明化（Two-Tier Safe Edit Contract）**：
  - **自由布局层（蓝色四手柄选框 · `grab` 光标）**：标题、副标题、轴标题、数据标签、独立图例、引线批注与局部放大窗支持 1:1 跟手拖拽（拖拽期间保持 SVG DOM 原位挂载不重建，彻底消除坐标跳变）与画布双击原位改字（`#canvas-inline-editor`，自动清理固定 `textLength` 防止截断，并通过 `data-orig-tf` 保留旋转轴标题角度）。
  - **数据护栏层（琥珀色虚线锁框 · `Data-Rail Δ = 0.000 pt`）**：散点、气泡、热图矩阵、进化树拓扑分支与坐标轴刻度严禁几何篡改，拖拽触发脉冲提示并一键引导至右侧合法样式通道（色板、半径倍率、误差棒线宽、刻度字号）。
- **`shadowtext` 描边副本聚合与 `ComplexHeatmap` 文本角色归一**：
  - 在 `packages/canvas/index.html` 与 `packages/engine/src/gloss_tools/view_compiler.py` 中自动识别 `enrichplot::cnetplot` / `ggrepel` 同坐标 `built_row_id` 的 16 层白边描边 `<text>` 克隆并绑定共移，消除防重叠避让时的放射性残影虚线。
  - 兼容 `ComplexHeatmap` 中 `leaves.json` 缺失语义角色时的 `layout_slot` 回退识别，并实现 RFC-4180 多行引号 CSV 解析器以支持含换行的轴分类标签。

### 3. 四模态产品架构与可插拔双侧边栏 (`packages/canvas/index.html`, `packages/engine/src/gloss_tools/serve.py`)
- **四大明确工作模态**：
  1. `静态成稿 PDF`：模拟论文排版纸面效果，内置定量图注自动对账（样本数、裁剪漏斗、统计口径一键修正）。
  2. `单图探索`：顶部认知状态条（Prism Telemetry）、越界丢点透视（OOB X-Ray）、热图聚类树动态横切、进化支遍历与同名通路基因集解包。
  3. `图层精修`：专业矢量图层面板、刊物级预设方案、自然语言协同改图与拉帘像素级保真对比（Curtain Diff）。
  4. `多图联探`：双晶核并排联动投射与认识论假说账本（严格区分 `SUPPORTS` / `REFUTES` / `UNMEASURED`）。
- **模块化工作台布局与纯矢量图标体系**：
  - 左侧停靠栏升级为可独立开关、单独关闭及上下分屏的模块栈（项目晶核库 / 图层与图元树 / 视图快照与样本集）；右侧采用插件注册表架构（`inspector`、`lineage`、`data`、`topology`、`phylo`、`enrichment`、`investigation`、`ai_ui`）。
  - 全仓前端实现零 Emoji，统一采用 1.75px 描边 `<svg class="ico">` 矢量图标与 Figma/Linear 级分割线排版；`serve.py` 支持多项目实时热切换（`/api/switch-project`）与 SSE 增量推送。

### 4. 双标杆案例与受控实证评测 (`showcase/`, `evals/`)
- **新增高分生信全链路标杆 (`showcase/run_natmed_case.py`)**：构建 *Nature Medicine* 2024 人脑边界与胶质瘤髓系谱系案例，打通 `ggtree`、`clusterProfiler::compareCluster`、`enrichplot::cnetplot`、`GOSemSim::treeplot` 与 `ComplexHeatmap` 五张晶核的四重命名空间穿透（进化支 ⇄ GO 通路 ⇄ 效应基因包 ⇄ 空间蛋白矩阵）。
- **零门槛商业/统计多引擎标杆 (`showcase/run_showcase.py`)**：覆盖 `ggplot2`、`ComplexHeatmap`、`patchwork` 与 `Base R`，验证混杂因素证伪、跨图机制归因与增量数据视图无损重放。
- **核心引擎、MCP Server、Skills 与四套基准评测 (`packages/engine/`, `packages/mcp/`, `packages/skills/`, `evals/run_evals.py`)**：单元测试全绿，四大评测套件（离群归因与认识论卫生、7 套样式编译与 5 类对抗篡改拦截、静默丢行召回、定量图注对账）全部 100% 通过。
