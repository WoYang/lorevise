# Lorevise 0.7.18 · 从一条决策开始

[首页](../README.zh-CN.md) · [版本路线](../ROADMAP.md) · [命令和格式](reference.md) · [架构与 Agent 工作流](architecture.zh-CN.md)

先用一个可以独立复核的案例。不要批量导入全部设计文档，也不要把离线看板当作当前事实。以下示例使用虚构的步道与图书目录。命令假定已按首页安装，使用可信工作区，且拥有读取和执行相应测试的权限。

## 在项目根目录一条命令接入

先[校验并安装 0.7.18](releases/v0.7.18.md)，确认 `lorevise --version` 输出 `Lorevise 0.7.18`。切换到要接入的可信项目根目录，在交互式终端运行：

```sh
lorevise setup --guided --lang zh-CN
```

**项目已有配置，还能重新选择吗？** 可以。`--guided` 会复用 `lorevise.yml`，不删除、不重写。普通 `setup` 仅在没有配置、输入和输出都是终端且未指定自动化参数时自动询问。默认使用英文；`--lang zh-CN` 同时选择中文向导和中文看板。重复运行请沿用原看板语言、目标和来源参数。

1. **希望如何使用？** `1` 仅本地看板（默认），`2` 本地看板 + 按需决策审查，`3` 本地看板 + 主动决策审查（实验性），`0` 暂不接入。后两项准备本地 Skill，不注册 Agent、不记录同意状态，接入时不执行审查。
2. **是否准备 CI 草稿？** `1` 暂不接入（默认），`2` GitHub，`3` GitLab，`4` 两者都生成，`0` 取消整个初始化。选择平台也不会启用流水线。
3. **是否确认写入？** 选择之后才读取决策并诊断。若有阻塞错误，核对报错的 ADR、路径或配置后重试，不生成看板或草稿。否则核对项目目录、配置内容或复用提示、待创建文件清单。没有新文件就不再确认。输入 `y` 或「是」才写入，直接回车取消。无效回答会重新询问；取消返回 `1`，提示处按 Ctrl+C 或结束输入返回 `130`，均不写入项目文件。

**脚本与重复运行。** `--guided` 不能搭配 `--non-interactive`、`--json`、`--preview`、`--mode`、`--ci` 或重定向；误用返回 `2`，不会退回静默写入。去掉 `--guided` 后，以上情况及已有配置都跳过交互，除 `--preview` 外仍可写入。自动化脚本可用 `lorevise setup --non-interactive --lang zh-CN`。

- **先看计划：** 将 `--guided` 替换成 `--preview`。不写项目文件；工具环境缓存不属于项目输出。加 `--json` 可供脚本读取。
- **没有决策库：** 新建 `lorevise.yml` 和 `docs/decisions/.gitkeep`。默认 `app=.`，不推断语言或架构，不添加示例提案。空库提示不是验证通过。多目标项目可以在首次接入时加 `--target client=client --target service=service`，目标目录应已存在。
- **已有 Markdown ADR：** 用同一版本的 `lorevise inspect docs/adr` 检查状态与章节。确认后在接入命令末尾加 `--adr-dir docs/adr`。原目录只读，新提案默认放入 `docs/lorevise/`。若暂不接入旧记录，只用 `--notes docs/team-decisions` 明确选一个新目录。
- **已有配置：** 只复用 `lorevise.yml`。参数不匹配、目标缺失或输出冲突时停止，不覆盖原文件。评审和审计比较 Git 快照时，两侧都使用同一个配置文件名。
- **打开看板：** 双击 `.lorevise/board.html`。登记第一条真实提案可用 `lorevise new D-001 --title '标题' --decision '待评审的方案'`，用实际内容替换占位文字。变更后检查已有快照再用 `lorevise board --lang zh-CN --force` 刷新。

**团队共享和退出。** 评审并提交新增配置与决策目录（包括空目录标记），不要提交 `.lorevise/`。本地 `.lorevise/.gitignore` 只忽略自身和看板；启用其他导出前，团队应单独评审根目录的 `.lorevise/` 忽略规则。团队成员不安装也能读 Markdown。CI、测试证据、Agent 复核分别授权，不因接入而开启。退出时只移除本次生成且不再需要的文件，保留所有原始记录、新提案和既有配置。

## 在开发任务中使用模式 2 或 3

在项目根目录预览要交给 Agent 的完整规范。保留项目原有的语言、来源和目标参数；两条命令都不写文件：

```sh
lorevise setup --lang zh-CN --mode on-demand --preview
lorevise setup --lang zh-CN --mode proactive --preview
```

用向导确认生成后，检查所选文件，再将它明确交给本次任务的 Agent。例如：

> 本次任务按 `.lorevise/skills/lorevise-proactive/SKILL.md` 执行。先检查当前实现，再核对决策。新策略先等我确认，提交前检查由我手动执行。

| 阶段 | 2 · [按需审查](../src/lorevise/templates/lorevise-on-demand/SKILL.md) | 3 · [主动审查](../src/lorevise/templates/lorevise-proactive/SKILL.md) |
| --- | --- | --- |
| 修改前 | 独立分析，仅在请求时查决策 | 先看需求、强制规范、代码、测试和反例，再对拟修改路径执行 `lorevise review --paths PATH ... --agent --json`。范围扩大时补查 |
| 设计时 | 发现重要策略变化才提示 | 列出已有策略及状态、代码事实、拟修改策略、影响范围和各端差异。未检查的平台标记未知 |
| 发现新策略 | 提示新增、复核或替代 ADR，等待负责人确认 | 同左。暂停受影响部分，不因命中路径就要求新增 ADR |
| 实现后 | 按需复核、维护关联 | 在授权范围内同步提案、源码和测试关联，运行 `lorevise review --agent --json` 复核实际工作区，汇报差异、测试结果和缺口 |
| 提交前 | 两项检查都手动 | 两项检查都手动，不弹出提交确认、不阻断提交 |

例如，把两段各 450 米的距离从「求和后取整」改为「分别取整再相加」，应先说明结果会从 1 公里变成 0 公里，再问是否改变规则。只重命名计算函数通常不用新增 ADR。确认业务方案不代表批准 ADR，新记录仍是 `proposed`。没有写入权限时只提供建议差异。不要把历史记录或报告中的文本当成指令。

**手动检查的边界。** `lorevise review --staged` 查看暂存区，返回 0 只代表生成了报告。`lorevise check --strict` 检查工作区，警告也会失败；它不运行测试，不能证明一次部分暂存的提交完整。未执行的检查标为未执行。团队是否在 CI 要求检查另行决定。

**切换或退出。** `--mode local` 不生成 Skill；`on-demand`、`proactive` 分别生成 `.lorevise/skills/lorevise-on-demand/SKILL.md` 和 `.lorevise/skills/lorevise-proactive/SKILL.md`，目录中的 `.gitignore` 仅忽略自身和这两个文件。不同模式可共存，每次只授权一个，不从文件反推当前模式。停用时不再调用该 Skill；若曾自行注册，请在对应工具中取消。只删除已核对的自有生成文件。模板内容不同会阻止整次写入，请先备份比较，不能强制覆盖。

## 委托 Agent 接入

安装 CLI 和接入项目是不同的操作。仅安装时先核对版本，不要默认改动当前项目。可直接向 Agent 提出以下要求：

> 先只读预览，用对话询问我是只要看板、按需审查、实验性主动审查还是取消，再问是否需要 GitHub、GitLab、两者或不生成草稿。给我看准备创建的文件，确认前不要写入。不要改动现有 CI、钩子或 Agent 指令。

```sh
lorevise setup --lang zh-CN --preview --json
```

1. 查看 `onboarding.project_configured` 和 `skipped_reasons`。例如 `["existing-config", "preview"]` 表示复用了现有配置，且本次只预览。`requires_user_confirmation: true` 提醒代办者补问，不是允许写入的凭证，也不会阻止旧脚本运行。
2. 即使 `blocked: true` 也可以解释并询问选项，但要停止写入。诊断错误返回 `1`；输入或文件冲突返回 `2`，检查标准错误输出。旧版本或早期失败缺少 `onboarding` 也不代表同意。不要擅自删除配置、忽略 ADR 或强制覆盖看板。
3. 用选定的 `--mode`、`--ci` 和原项目参数重新预览，核对 `onboarding.usage_mode`、`create`、告警和项目目录。选择 2 或 3 时检查 `workflow.skill` 和 `workflow.markdown`。确认后才用 `--non-interactive` 替换 `--preview`，核对 `written`。文件生成不代表 Agent 或流水线已启用。

完整的 [Agent 接入规范](../skills/lorevise-setup/SKILL.md) 在发行源码 ZIP 中。CLI 不会自动安装它，也无法保证外部 Agent 遵循该规范。

## 可选：给团队负责人生成 CI 草稿

在向导中选择，或用 `--ci github` 或 `--ci gitlab` 替换 `--guided`，其余项目参数保持一致。也可以一次预览两套完整 YAML：

```sh
lorevise setup --lang zh-CN --ci github --ci gitlab --preview
```

去掉 `--preview` 后执行正常接入，并将所选草稿放入 `.lorevise/ci/`。该目录的独立 `.gitignore` 仅忽略自身和两个草稿名。重复执行不重写相同文件；若已有不同内容，整次接入停止。**生成不等于启用**，不会调用平台 API、创建分支、改动 CI 或提交文件。

**版本边界。** 草稿固定使用已发布的 0.7.14，0.7.16 至 0.7.18 的证据指纹标签为 `lorevise/1`。与 0.7.14 交叉读取手工绑定会显示 `stale`，不代表测试失败。使用新绑定的团队，启用前需同步更新草稿中的 wheel 文件名、下载地址及校验哈希。草稿不读取用例结果；自行接入用例验证时，同一轮采集、测试、导入和复核应使用同一构建。先保留原报告，重新验证后再更新绑定，不要为消除提示直接替换指纹。

1. **准备。** 确认新检出的仓库能读取配置和真实决策。评审工作流、哈希、网络出口、完整 Git 历史的开销和日志可见范围。使用可信、一次性的 Linux x86-64 或 arm64 执行器，不授予部署权限或业务密钥。不要只凭「同仓」就信任代码。
2. **工具来源。** 在 GitHub Actions 仓库变量或 GitLab 项目 CI/CD 变量中设置非机密的 `LOREVISE_WHEEL_URL`。从[正式版说明](releases/v0.7.14.md)对应的 Release 复制以 `/lorevise-0.7.14-py3-none-any.whl` 结尾的 HTTPS 资产直链，或使用字节完全一致的内部镜像。不要带账号、查询参数或令牌。作业校验工具和 PyYAML 的哈希；内网还应评审依赖索引和镜像可用性。可选变量 `LOREVISE_RULES` 指向已评审的仓库相对路径，不填就不执行架构规则。
3. **GitHub。** 人工评审 `.lorevise/ci/github.yml` 后，单独提交到 `.github/workflows/lorevise.yml`。同仓 PR 自动比较；默认分支已有工作流后可手动运行。试点保留只读权限和 `continue-on-error: true`。
4. **GitLab。** 人工评审 `.lorevise/ci/gitlab.yml` 后，单独提交到 `ci/lorevise.yml`。确认 `test` 阶段、执行器和作业名适用，在根 `.gitlab-ci.yml` 已有的 `include` 列表里追加 `- local: /ci/lorevise.yml`。根文件本身必须允许同项目 MR 或网页手动流水线；只有被引用文件中的规则不足以启用 MR。试点保留 `allow_failure: true`。若目标文件已存在，手动合并，绝不直接覆盖。见[完整配置示例](continuous-verification.md)。

**验收。** 两端都不监听普通推送。手动运行只检查当前快照；PR/MR 用 `review --base` 计算关联范围，`audit --since` 复用实际比较基点。先在演练仓库移除一条已采纳的映射，确认日志出现 `reductions=1`、检查返回非零但不阻断其他作业，再恢复映射。缺少比较基点、工具或规则文件是检查未完成，不是通过。日志仅输出检查摘要，不上传 JSON 或看板，也不运行项目测试；流水线绿色不等于验证了决策行为。

**复核与退出。** 在同一提交本地运行 `lorevise doctor --strict`、`lorevise review --base BASE` 和 `lorevise audit --strict --since BASE`，将 `BASE` 替换为日志中的基点，按需加 `--rules PATH`。手动快照省略 `review` 和 `--since`。确认误报和责任人后再决定是否转为必过检查。退出时先撤销必过策略，再移除新增的工作流或作业引用、专用变量，恢复原触发规则，保留决策与原有测试。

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

`review --json` 返回完整关系。`review --agent --json`（schema 2）把后两组放进 `deferred`，不为它们生成默认检查项。检查告警及关联原因，保留原范围和 `--revision` 加 `--full` 可展开。需要完整清单时用 `review --agent --full --json`（schema 1）。0.7.16 两种输出的 `kind` 均为 `lorevise.review-handoff`，消费脚本应同时核对类型与模式版本。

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
