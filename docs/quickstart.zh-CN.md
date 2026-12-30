# Lorevise 0.7.14 · 从一条决策开始

[首页](../README.zh-CN.md) · [版本路线](../ROADMAP.md) · [命令和格式](reference.md) · [架构与 Agent 工作流](architecture.zh-CN.md)

先用一个可以独立复核的案例。不要批量导入全部设计文档，也不要把离线看板当作当前事实。以下示例使用虚构的步道与图书目录。命令假定已按首页安装，使用可信工作区，且拥有读取和执行相应测试的权限。

## 用本项目的 DK-07 演练

假设有人希望“不同项目分别记住分栏宽度”。这是一个练习，不是已确认的需求。先看 [分栏实现](../src/lorevise/assets/splitters.js) 如何生成存储键，验证两个项目共用浏览器存储时的表现，再在 Lorevise 源码根目录执行：

```sh
lorevise review --paths src/lorevise/assets/splitters.js
lorevise board --lang zh-CN --include-source -o reading.html
```

1. 用 `⌘ K` 或 `Ctrl K` 打开 `DK-07`。「决策概览」要求存储键不含项目和决策标识。「决策依据」解释为什么不使用全局固定宽度。「查看原文」对照 [Markdown](decisions/07-widths.md)。`--include-source` 会嵌入所有记录的完整文本，不适合未授权分享。
2. 「实现与验证」列出 `check_widths`、`check_layout`。没有绑定本次输入的报告，就不能声称已通过。「切换视图 → 影响分析」核对依赖，「演进时间线」只读明确的更替。灰色入口表示该记录不适用或已被目标视图的筛选条件隐藏。
3. 仅修复拖动体验且没有改变取舍时，在评审中「复制引用」即可，不必新增决策。若需授权 Agent 复核，先独立看代码与反例，再用「复制给 Agent」预览，按需手选 `DK-06`。人决定是否分享；不会自动把整个目录交给模型。
4. 若确认不同项目需要独立布局，这正是原文写明的重评条件。用「提出复核」记录反例、隐私边界及待验证问题。若形成了不同方案，再用「提出替代」另起提案。以下命令只预览，相互独立，不改变 `DK-07`：

```sh
lorevise new CHECK-01 --reassesses DK-07 --title 'Revisit shared widths' --reason 'Two projects need different layouts.' --decision 'Check isolation and storage privacy.' --preview
lorevise new DEMO-01 --supersedes DK-07 --title 'Opt-in layouts' --reason 'Layouts conflict.' --decision 'Offer an explicit local layout profile.' --preview
```

负责人可维持原决策并归档复核结论，或要求补齐替代方案的范围、测试和迁移方式。仅当替代提案经人工评审后被标为 `accepted`，重新构建的目录才把 `DK-07` 视为已被取代；不改写旧文件。不要把练习提案放进正式目录。

## 从 DecisionKit 迁移

在新虚拟环境按首页从源码安装。Python 包、模块、命令统一为 `lorevise`，不安装旧命令别名。更新 CI、脚本和 [lorevise-review](../skills/lorevise-review/SKILL.md) 调用。

1. **先只读检查。** 在旧工作区运行 `lorevise doctor -c decisionkit.yml`，不要重新 `init`。仅有旧配置时仍会自动识别；两份配置并存时必须用 `-c` 明确选择。Git 评审按各自快照选择配置。
2. **保留原始证据。** 先结束正在进行的测试并停写，备份配置、笔记、原始报告与生成目录。将 `.decisionkit/` 和 `.lorevise/` 都加入 Git 忽略规则。使用旧配置并指定 `--revision` 时，只有新目录下该目标既无输入快照也无结果，才读取旧目录。新生成物默认只写入 `.lorevise/`，新一轮采集不能沿用旧的通过结论。
3. **切换并核对。** 原样将配置改名为 `lorevise.yml`。新配置不读取旧目录。如需保留报告，把同一次运行的 `inputs/` 和 `evidence/` 配对复制到空的 `.lorevise/`，或重新运行测试。不要混合不同轮次。用相同版本运行 `lorevise doctor --revision REV` 对比结果，再重新生成看板。
4. **需要回退时**，保留新增提案，用原备份恢复旧环境和工作区。决策 ID、格式 1 指纹、Agent 交接类型保持不变；不用改写 Markdown 或刷新指纹。详见[兼容规则](reference.md)。

## 已有 ADR：先检查，再选择一条记录接入

在可信仓库根目录运行 `lorevise inspect docs/adr`，将目录换成实际相对路径。它只读取 Markdown，不加载默认配置，不写文件、不调用 Git、不执行测试。`--json` 适合本地比较。未识别、重复或缺失的状态不算采纳，重复编号是人工排查线索，不是合并依据。

下面使用独立的虚构[步道档案](../examples/trails/archive/012-distance.md)，不会修改常规步道示例。进入源码根目录下的 `examples/trails`：

```sh
lorevise inspect archive
lorevise inspect archive -c archive.yml --strict
lorevise check -c archive.yml --strict
lorevise review -c archive.yml --paths guide/route.py
lorevise board -c archive.yml --lang zh-CN -o archive.html
```

1. 第一次预检识别 `## 决策`，但不会猜测「已采纳」的含义。第二次显式选择[示例配置](../examples/trails/archive.yml)，按 `status_aliases` 将「已采纳」精确对应到 `accepted`，按 `headings` 将「选择理由」对应到 `context`。映射对整个来源目录生效，请先逐条复核；禁止把「决策提案」一概当成已确认正文。
2. [独立元数据](../examples/trails/links/distance.yml)的 `document` 相对配置文件指向原始 Markdown，`sources` 和 `tests` 相对目标根目录。`id` 是稳定标识，移动原文时仅更新 `document` 和必要的引用，不要更换 ID。老文件已经被引用时，优先保留原有完整 ID。两个同号文件不共用 ID。
3. `inspect` 只统计声明。`check` 才核对文件，`review` 才按范围匹配。样例中 `WALK-DISTANCE` 直接命中，显示 `linked`。看板的「决策依据」下，`## 验证` 是文字说明，不能代替运行结果。
4. 找不到唯一的状态声明或有效正文时，先核对原文与负责人。不要为通过预检伪造状态、关联或验证结果。`inspect --strict` 在目录为空、有不兼容项或未关联实现时返回 1，默认仅报告。无效输入返回 2。

**退出与回退：** 新配置键要求读取端均使用 0.7.6 或以上版本。回退前备份配置、映射、依赖这些 ID 的记录和证据，一起恢复到兼容快照。旧版的标题与状态判定可能不同；先核对新旧目录和 `review` 结果，不要仅删除元数据后沿用旧结论。原始 ADR 始终未被改写。

## 1. 选一种接入方式

在新目录运行 `lorevise init sample`，会生成配置和一条 `proposed` 示例。要接入已有项目，请在项目根目录按实际路径选择**一条**命令：

```sh
lorevise init --empty --name Catalog
lorevise init --empty --name Trails --target guide=guide --target kiosk=kiosk
lorevise init --empty --name Library --adr-dir docs/decisions --notes docs/native
```

第一条默认目标为 `app=.`。第二条使用已经存在的两个目录。第三条原地读取已有 ADR，新增记录放到另一目录。不会覆盖配置或接管旧目录。只读查看时也可直接使用[图书馆配置](../examples/library/lorevise.yml)。把 `.lorevise/` 加入项目忽略规则，正式记录与配置由项目自行评审和版本管理。

运行 `lorevise doctor`。初始化空目录会提示 `empty`，不等于初始化失败。普通 ADR 没有目标关联时可能显示 `no-targets`，不要为了清警告编造实现或测试。

## 2. 只记录值得保留的事实

以下命令使用默认的 `app=.`，假定 `catalog.py`、`test_catalog.py` 已存在且有内容。文件路径相对目标根目录。先 `--preview`，经授权再去掉该选项写入。三条是互斥示例，不需要把同一决定抄三遍。

```sh
lorevise new CAT-01 --level L1 --title "标题拼写" --decision "保留原始标题。" --reason "可还原出版物原文。" --alternative "直接覆盖为检索键。" --preview

lorevise new CAT-02 --level L2 --title "展示与检索分离" --decision "检索键不改变展示标题。" --owner Catalog --revisit "更换索引实现时" --target app --source catalog.py --preview

lorevise new CAT-03 --level L3 --title "标题展示" --decision "搜索后展示的标题仍与原文相同。" --owner Catalog --revisit "更换索引实现时" --target app --source catalog.py --test test_catalog.py --case 'test_catalog::test_display' --behavior original-title --preview
```

- **L1**：保留取舍，不要求实现链接；不能通过业务源码路径自动找回。需要变更提醒时升为 L2。
- **L2**：声明负责人、复核条件和实现位置；没有测试时仍是未验证，并不表示通过。
- **L3**：增加用例映射。`--case` 必须与报告完全一致。可重复指定 `--source`、`--test`、`--case`。多目标行为参见[步道记录](../examples/trails/decisions/03-format.md)。

`draft` 不读取项目、只输出提案。`new` 也只创建提案，不改写同名记录。由负责人核对证据、历史原因和适用范围，确认后才手动把决策提案改为 `accepted`。有新决定取代旧决定时，保留旧记录并声明 `supersedes`。

看板中的「决策目录 → 新建决策」生成 L1 草案。打开已采纳记录，可以「提出复核」或「提出替代」。预览并复制或下载 Markdown，关闭预览可返回编辑，关闭表单则丢弃草案。另存到已配置的原生决策目录前，核对编号和路径，按需补齐负责人、源码和测试。不要覆盖原文件，也不要沿用旧报告。运行 `lorevise check`，由人评审差异，再重新生成看板。

复核请求用 `reassesses: 原编号`，必须写明背景和待核实的问题，不会使原决策失效。它不能被采纳为约束；核实后记录结论并归档，或写明否决理由。需要替代时另建 `supersedes: [原编号]` 提案。先把所有读取端升级到 0.7.4 或更高版本再使用 `reassesses`，回退时将这类新增记录单独保存。

## 3. 让代码审查带出历史风险

先核对当前契约、实现和反例。进入 `examples/trails`，在没有 Git 历史的源码包中也能运行：

```sh
lorevise review --paths kiosk/route.mjs --agent --json
lorevise search rounding --mode review
lorevise show TRAIL-02
```

`TRAIL-02` 和 `TRAIL-03` 是当前约束；被否决的 `TRAIL-04` 和待讨论的 `TRAIL-05` 只能作为历史线索。`assessment` 中的空值要由评审人独立回答。`unmapped` 是尚无已声明关联的路径，不是无风险证明。

默认只展开**必查**项：直接命中、声明为高风险或关键风险，以及出现错误或报告失败的已采纳决策。其余一跳关联或带告警的记录列为**建议复核**，更远且无告警的记录列为**关联参考**。`distance` 取新旧快照各自最短距离的较小值。距离不是安全结论。

`review --json` 仍返回完整关系。`review --agent --json`（schema 2）把后两组放进 `deferred`，不为它们生成默认检查项。检查告警及关联原因，保留原范围和 `--revision` 加 `--full` 可展开；依赖旧版完整清单的脚本请用 `review --agent --full --json`（schema 1）。

在有历史的仓库，`review` 默认核查工作区相对 HEAD 的变化，含未忽略的新文件；`--staged` 仅读取暂存快照；`--base main` 比较共同祖先至 HEAD，不含未提交修改。需要相应历史存在，不自动拉取。`review` 返回 0 仅表示生成了报告。

## 4. 从真实测试获得跨端证据

在源码根目录的**干净副本**中执行。需要 pytest 和能输出 JUnit 的 Node 测试运行器。为每次运行选择唯一标识；在 CI 中优先使用实际提交号与独立的任务目录。先捕获，后运行，最后导入。下例演示成功路径，CI 中即使测试失败也应收集报告并保留原失败状态。

```sh
cd examples/trails
lorevise capture guide --revision demo-1 --environment CPython
lorevise capture kiosk --revision demo-1 --environment Node
python -m pytest -q guide/test_route.py --junitxml=.lorevise/guide.xml
node --test --test-reporter=junit kiosk/route.test.mjs > .lorevise/kiosk.xml
lorevise ingest guide .lorevise/guide.xml --format junit --revision demo-1
lorevise ingest kiosk .lorevise/kiosk.xml --format junit --revision demo-1
lorevise review --paths kiosk/route.mjs --revision demo-1 --agent --json
lorevise doctor --revision demo-1
lorevise board --revision demo-1 --lang zh-CN --force
```

检查 `TRAIL-03` 的 `missing-vs-empty`，分别查看两个目标的结果。JUnit 用例名取 `classname::name`，运行根目录和报告器版本可能影响名称；不匹配时为未知。`TRAIL-06` 有两处刻意保留的 `no-tests`，故示例严格检查不应全绿。`TRAIL-02` 的 `guide` 仍展示原有手工报告，不是本次按用例导入的证据。

验证失败时，先确定哪个目标、哪个行为、哪条断言失败。不要自动重算指纹。先前的结果与新捕获不一致时会标记过期。显式 `--force` 只用于经授权的新一轮生成。没有 `--revision` 的普通查询不会读取用例证据。查看[实际 CI 配置](../.github/workflows/ci.yml)了解如何组合多个目标和两种输入格式。

## 5. 退出与回退

先停止 CI 检查和 Agent 调用，归档需保留的原始报告、输入标识及环境。保留 Markdown 和配置，按项目要求单独处理 `.lorevise/` 临时文件。卸载工具不会改变原项目运行时。新字段不能被旧版自动识别；回退时使用原版本的配置与笔记备份，不可直接丢弃新决策。未经脱敏与授权不要上传任何看板、用例结果、试点评分或本地路径。
