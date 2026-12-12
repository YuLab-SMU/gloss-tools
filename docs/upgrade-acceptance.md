# 实施与验收手册 · 从错误计数到修回清单

配套[升级方案](upgrade-plan.md)。以下工作包均为计划项。验收分两部分，先在基线 `c9723fc` 上复现问题，再用独立真值验证改动。每次合并记录提交号、测试输入、实际结果、失败原因和复核人。没有运行的项目保留为待测。

## 1. 开发顺序和责任分工

引擎负责人维护计算与存储契约，集成负责人维护 CLI、MCP、Canvas 和离线交付。研究者独立标注真值，判断原句是否需要修改。每行是一个可单独验收的工作包，可拆为多个小 PR。

| 编号与前置 | 牵头及改动位置 | 合并条件 |
| --- | --- | --- |
| T01 · 起点 | 引擎，`engine/tests`、`evals/run_evals.py`、CI | 最小样例无 R 可跑，评分依据实际分子、分母生成，故意失败能使检查失败 |
| T02 · T01 | 引擎，`audit.py`、`focus.py`、`plugins` | 两版散点计数正确，缺证据时不能误报通过 |
| T03 · T01、T02 | 集成，`living_unit.py`、`feedback.py`、`cli.py`、`server.py` | 反馈、导出、命令退出码与 MCP 一致传达审计结论 |
| T04 · T03 | 引擎，`living_unit.py`、`bundle.py`、`semantic_graph.py` | 分享预览与重读清单一致，单图无兄弟图内容，归档逐文件可验证 |
| T05 · T04 | 集成，Canvas `shell.js`、`kernel.js`、MCP、Skills | Review 与 Archive 可分别导出，离线打开和再次导出保持限制 |
| T06 · T02、T03 | 引擎，`lineage.py`、`audit.py`、新增比较模块 | 成员、数值、规则变动能区分，未关联版本不自动继承 |
| T07 · T06 | 集成，CLI、MCP、`gloss-audit-report` | 从两图和原稿生成 JSON 与逐句清单，结果可重算，默认零写入 |
| T08 · T06 | 引擎，`view_compiler.py`、`fidelity_gate.py`、`comments.py` | 重放重新核验，错误版本、重复和歧义批注处理正确 |
| T09 · T05、T07、T08 | 集成，Canvas `workspace-shell.js`、`drawer.js`、`shell.js` | 断网完成阅读、对照和批注回传。Public 通过内容检查再开放 |
| T10 · T07、T08 | 引擎，`workspace.py`、`feedback.py`、`gloss-investigate` | 保留反例与未测项，后续图建议说明能区分的解释 |
| T11 · T09、T10 | 研究者，`showcase/`、`evals/` | 完成人工对照与五组预实验，公布逐任务分母、失败样例和适用范围 |

引擎文件均位于 [gloss_tools](../packages/engine/src/gloss_tools/)，服务入口是 [server.py](../packages/mcp/src/gloss_mcp/server.py)，浏览器入口位于 [canvas/src](../packages/canvas/src/)。T04 和 T06 可以并行开发。T11 的留出集、评分规则和人工基线在 T01 冻结，避免拿开发案例证明泛化效果。

### 首周可以直接开工的三件事

1. **建立独立真值。** 参照 [现有小型测试包](../packages/engine/tests/test_ux_redesign.py)在临时目录从零生成一套最小测试输入。包括一个散点层、共享原表的文字层、两个组、一条越界记录和一条缺失记录。期望值由固定行表和图元清单给出，禁止从待测函数计算。
2. **把失败写进测试。** 同一个分组分别声明正确值与错误值，检查 `observed`、`status`、证据 ID 和退出码。先记录修复前的失败，再将测试和修复一起合并。另用故意失败的评分输入检查 Markdown、JSON 和进程状态。
3. **约定回执再接界面。** 准备通过、警告、失败、未核验四份输入。CLI、MCP 与 Canvas 共用样例，先实现“已写出文件，图注仍有冲突”的显示和错误传播。

## 2. 可复制的基线实验

以下命令从仓库根目录执行，使用 Python 3.11 及以上版本。优先复制现有咖啡店示例到临时目录。若本地没有示例，将调用 [run_showcase](../showcase/run_showcase.py)，这一步需要 Rscript、gloss、ggplot2、patchwork 和 ComplexHeatmap。生成器会清理目标目录，因此始终传入临时路径。常规单元测试应使用 T01 的小型输入。

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/engine/src:showcase python3 - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copytree
from gloss_tools import audit_bundle, export_living_unit, load_bundle
from gloss_tools import compile_feedback_packet, evaluate_convergence

with TemporaryDirectory() as tmp:
    project = Path(tmp) / "project"
    src = Path("showcase/output")
    stem = "fig2_store_promo"
    names = [stem + ".gloss", stem + "_v2.gloss"]
    if all((src / n / "manifest.json").is_file() for n in names):
        copytree(src, project)
    else:
        from run_showcase import run_showcase
        run_showcase(project)

    for name, expected in zip(names, (24, 28)):
        claim = dict(op="n_rendered", table="raw", expected=expected,
                     where={"campaign": "Promo"})
        result = audit_bundle(project / name, claims=[claim])
        row = result["claim_results"][0]
        print(name, expected, row.get("observed"), row["status"])

    old, new = (project / n for n in names)
    feedback = compile_feedback_packet(old, save=False)
    diff = evaluate_convergence(old, new, save=False)
    print("base audit", audit_bundle(old)["gate_status"])
    print("feedback", feedback["gate_status"], feedback["overall_loop_action"])
    print("comparison", diff["convergence_status"])

    out = Path(tmp) / "test.gloss.html"
    receipt = export_living_unit(
        project / names[0], out_html_path=out,
        claims=[dict(op="n_rendered", table="raw", expected=50)],
        include_project_crystals=False)
    print("receipt", receipt["gate_status"], "written", out.exists())
    if out.exists():
        env = load_bundle(out).living_envelope
        print("audit", env["audit_summary"]["gate_status"])
        print("figures", len(env["project_crystals"]),
              "indexed", len(env["project_slice"]["figures"]))
PY
```

这段实验只打印观测值，进程正常结束表示复现流程完成。下表区分已测基线与目标。单图索引数量会随本地项目变化。

| 核查项 | 基线实测 | 修复后要求 |
| --- | --- | --- |
| 旧图 Promo，声明实绘 24 | 26，`MISMATCH` | 24，`VERIFIED`。声明 26 应冲突 |
| 新图 Promo，声明实绘 28 | 30，`MISMATCH` | 28，`VERIFIED`。声明 30 应冲突 |
| 无插件时的通用反馈 | 审计 `WARN`，反馈 `PASS`，跨版 `CONVERGED` | 反馈保留警告，两版仍越界的实体列入未解决项 |
| 旧图全体，故意声明实绘 50 | 文件回执 `PASS`，内嵌审计 `FAIL` | 总回执 `FAIL`。若保留诊断文件，内部同为 `FAIL` |
| 单图导出，项目含 7 图 | 1 个图条目，索引含 7 图，仍有跨图图谱 | 仅本图或空索引，无兄弟图引用或内容 |

**独立复核方法**　示例旧版、新版的输入表分别有 50、58 行。核对 `asset-map.json` 中散点层的行账本、`built_layer2` 的原行映射和 `scene/scene.svg` 内数据组 `L008`，排除图例。两个版本的 S25、S26 均因越界没有纵坐标。旧版两组各 24 点，新版各 28 点，新加入的门店为 S57 至 S64。`L008` 只用于这份固定样例的人工复核，运行时应按语义绑定定位。

## 3. 发版检查表

### P0 · 数字、回执与分享

1. **A1 计数分母。**　同时核对全图、分组、空组、真实零值和不存在的列。合法空组为 0，缺列不可验证。核对返回的行 ID 排除了丢弃行。
2. **A2 多层映射。**　点与文字同源、不同面板重复实体、统计汇总、缺失逐行映射。不得把标记数当人数。多层冲突必须指出需要指定的层。
3. **A3 统计口径。**　SE、SD、置信区间并存时按目标图层判定。保留领域插件对队列总数的独立测试，避免退回时间点行数。
4. **A4 多端回执。**　故意错填样本量。Python 返回失败，CLI 为 1，MCP 为错误且附证据，HTML 不显示通过。只有警告时测试普通模式和 `--fail-on-warn`。
5. **A5 分享边界。**　在兄弟图标题、源码、证据、微件、批注、预览行与延迟加载块各放不同的测试标记。检查普通和压缩文件、解压块、页面 DOM 与再次导出的文件。
6. **A6 归档完整性。**　对每个选中源包核对清单与字节哈希。缺图、文件读取失败、超出数量上限均明确报告。不得把省略原图的轻量副本标为完整归档。
7. **A7 评分一致性。**　人为让一项必测指标失败和一项缺失，核对分数、总状态、Markdown 和退出码。无样本不得计满分。
8. **A8 跨版本反馈。**　在无插件和有插件两种条件下检查 `findings`。越界持续、已修复、新增各一例。通用警告不得因插件未启用或返回空结果而消失。

分享测试同时验证允许的字段确实留下。Review 的指定证据可打开，Public 的禁带标记为零，Archive 的源包可重读。打开外部文件后不能通过切换模式还原原先未包含的内容。文件损坏、策略不支持或访问范围不明确时阻止导出。

### P1 · 从两版图到一次真实修回

1. **D1 对齐。** 依次验证只改行序、同样本改数值、等量替换样本、仅改配色、同名异义实体、重复语义键和父标识不符。内容不变时不得误报统计变化。删除样本须查明该次过滤是否覆盖对应实体。
2. **D2 原句。** 为[示例报告](upgrade-plan.md)的四项各写一条断言，再加入重复句、原文变动、单位切换、舍入和缺失统计量。每项必须有证据或明确的不可核验原因。无输入稿件时不得报告已核对全文。
3. **D3 重放。** 先核验普通换色和排版，再尝试沿用旧版裁剪授权、移动数据点或改写刻度。后三项不得静默生效。记录每个视图的核验结果、最大偏差和所用阈值。
4. **D4 批注。** 对唯一匹配、目标删除、同名冲突、旧回执缺版本、纯坐标锚点分别测试。相同回执导入两次只出现一个线程，未确认批注必须可找回。
5. **D5 离线。** 在 1024 和 1440 像素宽的浏览器断网打开审阅包。新读者能看到完整主图，点选后找到证据，复核者能定位改动、写批注、导出回执。作者导入后核实署名与原对象。保留截图、操作耗时和失败步骤。

为 D1–D5 比较执行前后两份源包和原稿的字节摘要。只读比较还须检查工作目录无写入。重复运行时忽略生成时间，修订项编号、顺序和证据应一致。按[场景验收方法](methodology.md)分别覆盖新手、熟练作者、审稿人和陌生领域复核者。

### P2 · 调查与研究评测

用 S47 至 S50 的调查验证三条分支。配送仓假说应保留反例，等待负荷的关联应保留支持依据，缺少日志的应用故障应标为未测。把一个支持信号改为弱证据，检验系统不会无条件推成反驳。再让新项目的复核者检查后续图建议能否区分候选解释。

## 4. 两条评测线分别回答什么

**工程回归**验证已知输入下的确定性。每次合并运行无 R 的轻量测试、CLI 与 MCP 契约测试。涉及 Canvas 时在隔离目录构建，检查浏览器导出与离线回传。发布前在临时工作区运行完整示例，记录环境和夹具版本。现有 [run_evals.py](../evals/run_evals.py) 会重建示例输出，且依赖额外的项目数据。未准备好输入时标记缺测，不能把本机已有缓存当成 CI 前提。

**模型对照**评估不同信息条件对任务的影响。冻结模型版本、题目、时间与 token 上限、评分器、工具权限和重复次数。按项目划分开发集与留出集，剔除工作账本里的答案、示范脚本和历史报告。各组独立会话，随机顺序，每题每组建议先跑 3 次。

| 组别 | 输入和权限 | 主要比较 |
| --- | --- | --- |
| A | PNG | 从图像读数 |
| B | 普通 SVG，去掉专用语义标记 | 矢量信息的增益 |
| C | PNG、对应原始数据和绘图代码 | 可查原始材料的常规流程 |
| D | 完整的只读 `.gloss`，仅通用文件工具 | 与 C 比较封装和附加信息的综合收益 |
| E | D 的同一份包，加 gloss-tools 工具 | 与 D 比较工具增益 |

同题提供相同的原稿与获准的外部材料。任务覆盖实体定位、丢行、定量核对、解释证据、修改保真和跨版本失效。分别给出正确、错误、合理弃答、无依据断言、超时的数量和分母，报告召回率、精确率、保真通过率、耗时与 token。对缺信息组单列可回答率。C 与 D 的信息量有差异，不能将其全部解释为格式效应。

**试点决策**由两名复核者先独立标出关键错误，再处理分歧。以同一对图为单位，让不同人员交叉使用人工流程和工具流程，轮换任务，计入准备声明与复核误报的时间。每对图的节时比例为 `1 − 工具耗时 / 人工耗时`。报告这个比例的中位数、关键错误漏报数、批注错挂数、自动匹配比例与未检查比例。全量弃答或没有实际匹配不能算通过。若有关键漏报或错挂，先回到对应测试补反例。仅在正确性达标后判断是否达到 30% 节时目标。

## 5. 兼容、发布和回退

- **先加字段，再切默认值。** 保留 `glt diff-lineage`、`glt audit --parent` 与现有完整包的读取。旧版仅有 `gate_status` 的导出回执显示为范围未知。新增分享用途时，旧脚本先保留内部归档语义并提示显式选用途，公开分享须单独选择。
- **逐步开放。** 先内部验证，再由试点团队使用，最后更新默认入口。每批同步 CLI 帮助、MCP 参数、Skills、示例与变更记录。新旧客户端不兼容时拒绝扩大分享范围。
- **阻断与回退。** 发生错判通过、导出超范围、锁定属性漂移、打错批注或源文件改写，立即关闭对应新路径。保留只读核查、原图和历史回执。暂停有问题的外发入口，不能回退到已知存在误判或越界问题的导出逻辑。
- **重新放行。** 将失败输入缩成独立反例，修复后重跑关联测试与完整修回流程。对受影响的历史报告提示重新核验，保留原报告。用新回执、页面实测和复核人记录更新[路线图](roadmap.md)。
