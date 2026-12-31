# Lorevise

**保留决策依据，随代码变化重新审视。**

**Lorevise 是一个面向软件团队的工程决策管理与验证工具，用于保存设计意图、追踪决策演进，并关联实际实现与验证证据。即使模型越来越强，Lorevise 仍然应该具有独立价值。**

0.7.18 · Alpha · [发布说明与安装](docs/releases/v0.7.18.md) · [长期产品原则](docs/product-principles.zh-CN.md) · [产品定位](docs/decisions/18-positioning.md) · [版本路线与准入条件](ROADMAP.md) · [接入与退出指南](docs/quickstart.zh-CN.md)

[English](README.md) · [架构与评审实战](docs/architecture.zh-CN.md) · [项目框架图](docs/diagrams/architecture.zh-CN.svg) · [Agent 工作流程图](docs/diagrams/agent-workflow.zh-CN.svg) · [格式与命令](docs/reference.md) · [试点评估](evaluation/README.md) · [贡献指南](CONTRIBUTING.md)

## 为什么需要 Lorevise？

代码能告诉你系统现在怎么做，却未必留下团队当初为什么这样选、哪些方案曾经失败，以及何时值得重新考虑。即使决策仍然有效，实现也可能已经偏离，旧测试报告也可能不再适用。

例如，重构路线计算时，把两段各 450 米的步道分别四舍五入再相加，结果是 **0 公里**；先相加再四舍五入，结果是 **1 公里**。如何判断这次重构能否合并？需要把四类信息放在一起：

| 信息 | 要回答的问题 | 步道示例 |
| --- | --- | --- |
| 需求 | 用户应该看到什么？ | 手册和自助终端应显示相同的全程距离。 |
| 决策 | 为什么这样选？ | 逐段取整会丢失短路段，因此只对总长度取整。 |
| 实现 | 现在如何计算？ | 分别检查两端代码中的求和与取整顺序。 |
| 验证 | 这次改动后有什么依据？ | 核对两端在两段 450 米、恰好 500 米等边界上的测试结果。 |

Lorevise 用 Markdown 保留取舍，用本地命令把本次变更与已声明的决策、实现和测试报告关联起来，也可生成离线看板。换人、换模型或换开发工具后，这些记录仍留在项目里。**测试由项目运行，是否满足当前需求由评审者判断。**

![虚构步道案例中的架构约束、风险等级和待复核项](docs/board.png)

## 从源码体验

使用 Python 3.11 或更高版本，在源码根目录运行：

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
lorevise check --strict
lorevise review --paths kiosk/route.mjs -c examples/trails/lorevise.yml
lorevise board -c examples/trails/lorevise.yml --lang zh-CN
```

Windows PowerShell 可将前两行替换为 `py -3.12 -m venv .venv` 和 `.\.venv\Scripts\Activate.ps1`，版本号按本地已安装版本调整。安装时需要构建工具和 PyYAML；日常使用不需要联网、账号、Node.js 或模型。

## 审查一次变更

| 需要回答的问题 | 操作 |
| --- | --- |
| 哪些约束即使验证失败也要核查？ | `lorevise search "rounding" --mode review -c examples/trails/lorevise.yml` |
| 哪些记录与本次修改有关？ | 在可信 Git 仓库运行 `lorevise review`。只看暂存区用 `--staged`，只看分支提交用 `--base main`。**未关联不代表安全。** |
| 如何减少无关提醒？ | 默认展开直接命中、高风险及存在错误或报告失败的当前约束；一跳关联或有告警的其余约束列为建议复核，更远的仅作参考。`lorevise review --full` 展开全图。 |
| Agent 应该检查什么？ | 先独立分析代码，获准后用 `review --agent --json` 生成[精简清单](skills/lorevise-review/SKILL.md)（schema 2）。查看 `deferred`，按需加 `--full` 获取完整检查项（schema 1）。 |
| 如何核对[跨端行为](examples/trails/decisions/03-format.md)？ | 先 `capture`，运行项目自己的测试，再 `ingest`。查询必须显式指定 `--revision` 才读取用例结果。详见[接入指南](docs/quickstart.zh-CN.md)。 |

### 团队审计（可选预览）

**提交后去哪里看？** 打开 Actions → Checks → Summary。普通分支推送运行 Linux 测试、决策范围检查和架构规则。PR 和默认分支运行 Linux、Windows、浏览器和构建检查，可下载 `decision-board-…` 和 JSON，对照提交追溯失败、恢复和复发。只有默认分支推送能写入历史或部署站点。`main` 不运行 macOS；只有新建与包版本一致的正式标签 `vX.Y.Z` 时，才必须通过 macOS 验证。研发不必安装 Lorevise，也不依赖 AI。[接入与验收](docs/continuous-verification.md) · [单目标 CI 模板](examples/github-actions/ci.yml)。

**问题修好了，还是验证项被删了？** 在可信 Git 工作区执行 `lorevise audit --since HEAD --strict`，检查已采纳决策是否丢失用例、行为约束或目标，旧记录也适用。完成捕获、测试、导入后，可追加 `--revision BUILD --previous prior.json` 对照上次审计。复核意见、临时例外和规则检查都不改变测试结果。看板中打开「实现与验证」「演进记录」或「跨端一致性」的目标单元格即可追溯验证历史。[操作示例与验收清单](docs/verification.md)。

运行 `lorevise audit`，按负责人查看待评审提案、复审请求和证据问题。在可信 Git 工作区试用 `lorevise audit -c examples/trails/lorevise.yml --since HEAD --rules rules.yml`。源码改动只提醒复核；违反文本规则和规则未覆盖任何受 Git 跟踪的文件是两种独立错误。**规则检查干净不代表测试通过。**

`lorevise transition TRAIL-05 reject --reason "保留现有图例" -c examples/trails/lorevise.yml` 只输出变更补丁，不会改写或批准决策。审核步骤、匹配范围和可选的定期 CI 审计见[命令参考](docs/reference.md)。

## 打开看板

用桌面浏览器打开 `examples/trails/.lorevise/board.html`，建议窗口宽度至少为 720 CSS 像素。**从一条决策开始，不必逐个浏览七个入口。** 切换界面语言不会翻译原文。改动后在原命令末尾添加 `--force` 重新生成快照。

1. **理解。** 找到 `TRAIL-02`，读「决策概览」与「决策依据」，用「实现与验证」对照实际代码，再看「关联决策」和「演进记录」。用编号旁的「切换视图」跟随同一条决策。`board --include-source` 可嵌入**所有**原文，包括未索引内容。
2. **引用。** 评审时用「复制引用」。先独立核对代码和契约，再经授权使用「复制给 Agent」，预览中可手动增加或移除记录。看板不会发送数据。
3. **复核或替代。** 有新反例用「提出复核」，要改变规则用「提出替代」。独立的新取舍从「决策目录 → 新建决策」开始。预览后复制或下载 Markdown，交由人评审，不自动采纳。[用本项目的 DK-07 演练](docs/quickstart.zh-CN.md)。

- 点击左侧悬浮停靠栏切换视图。悬停或聚焦图标可查看名称，也可在停靠栏用 `↑`、`↓` 选择，按 `Enter` 打开。点顶部项目名可查看完整视图名称、记录数和领域筛选。
- 在「架构约束」中拖动列表与正文之间的竖条即可调宽。并排的对照栏和矩阵表头也可拖动。聚焦分隔条后用 `←`、`→` 微调，双击或按 `Enter` 恢复该组默认宽度。浏览器按视图记住比例；无法使用本地存储时，刷新后恢复默认。
- `/` 搜索当前视图，可按领域、状态、风险和待复核项组合筛选。页面打开期间，各视图独立保留筛选条件。
- `⌘ K` 或 `Ctrl K` 快速定位**全部决策（含历史）**。支持按编号、标题、标签或关联文件查找，使用前请确认当前状态。
- `↑`、`↓` 在阅读区切换记录。沿关联关系查看其他决策后，用返回箭头回到原文。按 `?` 查看快捷键，按 `Esc` 关闭弹窗。
- 默认跟随系统深浅色外观。点工具栏的太阳或月亮图标可手动切换，刷新后恢复跟随系统。系统开启“减少动态效果”时，停靠栏保留选中标记，关闭滑动和图标缩放。

```sh
lorevise related guide/route.py -c examples/trails/lorevise.yml
lorevise show TRAIL-02 -c examples/trails/lorevise.yml
lorevise impact TRAIL-01 -c examples/trails/lorevise.yml --json
lorevise check -c examples/trails/lorevise.yml
```

从三个角度复核同一条决策：

1. 在**跨端一致性**中选「状态有差异」，点击 `TRAIL-02` 的单元格，用方向键切换。`guide` 有结果报告，`kiosk` 只关联了测试文件，运行结果未知。各目标列能并排放下时，证据预览放在右侧；宽度不足时移到表格下方。空间足够时，行内还会显示负责人和文件路径。
2. 在**影响分析**中选 `TRAIL-02`，沿虚线回看被取代的 `TRAIL-01`，沿实线查看依赖它的 `TRAIL-03`。连线只表示声明关系，不推断代码调用。
3. 在**避坑依据**中切换备选方案与决策，阅读反例和重评条件。再到**演进时间线**对照新旧记录。原文解释意图，并不代表重新跑过测试。

**决策健康度**默认显示两条决策、三项任务。选「提醒」可看到 `TRAIL-06` 刻意保留的两项 `no-tests`，选「跟进」可看到 `TRAIL-05` 待评审提案。在「筛选」里选择任务负责人，点选任务查看下一步建议。根目录索引的是 [Lorevise 自己的决策](docs/decisions)，可以直接用严格模式检查。

在可信 Git 仓库中，用[示例规则](examples/trails/rules.yml)另行导出一份快照：

```sh
lorevise board -c examples/trails/lorevise.yml --rules rules.yml --since HEAD --lang zh-CN -o trails-audit.html
```

打开「架构约束 → 有规则」，选中 `TRAIL-02`，查看每条规则检查的目标和文件数。点击「未见违规」查看目标依据；若出现「规则违规」或「零匹配」，点击该行即可跳到「决策健康度」的对应任务。去掉 `--rules` 和 `--since` 就不需要 Git。CI 门禁应使用 `audit` 的退出码，不能用 HTML 导出成功代替审计通过。

## 七个视图分别解决什么问题

| 视图 | 评审时要回答的问题 |
| --- | --- |
| 架构约束 | 哪些已采纳的决策需要复核？对应规则实际检查了哪些目标、多少文件？ |
| 决策目录 | 原始记录在哪里？谁负责，适用范围是什么？ |
| 演进时间线 | 记忆中的旧规则被哪条决策取代？ |
| 避坑依据 | 原方案为什么行不通？什么条件下值得重试？ |
| 跨端一致性 | 哪些端有实现位置、测试链接或报告？哪些仍然未知？ |
| 影响分析 | 哪些依赖决策和替代提案需要一起复核？ |
| 决策健康度 | 谁需要跟进提案、源码变更、证据缺口或规则异常？下一步查什么？ |

## 接入新项目或已有项目

**真实项目。** [安装 Lorevise 0.7.18](docs/releases/v0.7.18.md) 后，在终端进入可信项目根目录，运行：

```sh
lorevise setup --guided --lang zh-CN
```

**已有 `lorevise.yml` 也能重新选择。** 先选使用模式，再独立选择是否准备 CI 草稿（默认不生成）。诊断错误会阻止写入。最后核对新增文件，直接回车即取消。不会重写配置。

| 第一轮选择 | 授权任务中的行为 |
| --- | --- |
| 1 · 仅本地看板（默认） | 不介入研发，仍可手动使用全部 CLI。 |
| 2 · [按需决策审查](src/lorevise/templates/lorevise-on-demand/SKILL.md) | 仅按需查询决策。即使没有主动查询，发现新策略也要提示。 |
| 3 · [主动决策审查](src/lorevise/templates/lorevise-proactive/SKILL.md)（实验性） | 先独立看代码，再在修改前查决策，对比新旧策略、影响范围和跨端差异。实现后维护已授权的关联，复核工作区。 |
| 0 · 取消 | 不写入文件。 |

模式 2、3 **只生成本地 Skill，不自动注册**。核对内容后可对 Agent 说：“本次任务请按 `.lorevise/skills/lorevise-proactive/SKILL.md` 执行。”两种模式发现重要策略变化时都会提示 ADR，等负责人确认后再实施相关改动。确认方案不等于批准 ADR。**提交前的 `lorevise review --staged` 和 `lorevise check --strict` 都是手动操作**，不安装钩子、不阻断提交。

**委托 Agent 接入？** 请先让它运行 `lorevise setup --lang zh-CN --preview --json`，按 [Agent 接入规范](skills/lorevise-setup/SKILL.md) 读取 `onboarding`，在对话里询问用途和 CI 选择，确认具体文件清单后再写入。跳过向导不代表你已同意。CLI 无法强制外部 Agent 提问。

**脚本调用时去掉 `--guided`。** 普通 `setup` 只在首次交互式接入时自动询问。`--non-interactive`、`--json`、`--mode`、`--ci`、输入或输出重定向、已有配置都跳过询问，仅 `--preview` 保证只读。用 `lorevise setup --lang zh-CN --mode proactive --preview` 查看完整 Skill。已有 ADR 时，先检查再用 `--adr-dir docs/adr` 选择目录。团队共享配置和记录，不共享 `.lorevise/`。详见[接入与退出](docs/quickstart.zh-CN.md)。

**可选 CI。** 在向导中选择，或将 `--guided` 替换为 `--ci github` 或 `--ci gitlab`。配合 `--preview` 可看完整 YAML；去掉预览后，草稿保存在 `.lorevise/ci/`，不写入正式流水线。[人工评审启用](docs/quickstart.zh-CN.md)后，同仓 PR/MR 会检查决策链接与变更范围，默认不阻断合并，不运行项目测试、不上传决策记录。需要测试证据时另看 [JUnit 进阶示例](examples/github-actions/ci.yml)。

**含示例提案的练习：**

```sh
lorevise init my-project
cd my-project
lorevise search encoding --all
lorevise show D-001
lorevise new NOTE-2 --title "保留标题拼写" --decision "展示时使用原始标题。" --preview
lorevise doctor
lorevise board --lang zh-CN
```

用一条真实决策替换初始**提案**。写明实现路径、测试路径、放弃过的方案和重评条件，评审通过后再改为 `accepted`。版本库保留 `lorevise.yml` 与原始记录，忽略 `.lorevise/`。已有 ADR 的项目可以先用[只读适配示例](examples/library/lorevise.yml)，无需批量搬迁。

### 已经有 Markdown 决策库？

在项目根目录先运行 `lorevise inspect docs/adr`，不需要初始化。下面用源码包中的[中文样例](examples/trails/archive.yml)对照原始识别和显式配置后的结果：

```sh
cd examples/trails
lorevise inspect archive
lorevise inspect archive -c archive.yml --strict
lorevise review -c archive.yml --paths guide/route.py
```

原文保留状态和决策正文。[独立元数据](examples/trails/links/distance.yml)只补上稳定 ID、负责人和实现关联，不复制决策。看到 `linked` 仅表示找到了测试文件。详见[中文接入与回退指南](docs/quickstart.zh-CN.md)。

## 项目框架

每次查询、检查或导出，工具都从所选工作区或 Git 快照重新构建内存中的决策目录，解析决策关系并核对引用文件。JSON 索引和七视图 HTML 看板都是输出，下次评审不会用旧快照代替当前文件。详见[模块职责、字段与七个视图的对应关系](docs/architecture.zh-CN.md)。

![项目框架图：解析配置与 Markdown，构建决策目录并核对文件，再通过命令行查询、检查或导出快照。](docs/diagrams/architecture.zh-CN.svg)

**为什么看板里有，默认搜索却找不到？** 在临时副本中给 `guide/route.py` 末尾加一个空行，两项测试仍能通过，旧报告却会变成 `stale`。`TRAIL-02` 仍是已采纳的约束，但它和依赖它的 `TRAIL-03` 暂时退出默认搜索。查看[证据状态判定图](docs/diagrams/evidence.zh-CN.svg)和[三步复现实验](docs/architecture.zh-CN.md)。

## Agent 工作流程（可选）

**先看代码，再查历史。** 这是评审者和 Agent 可选的[复核流程](skills/lorevise-review/SKILL.md)。Lorevise 不启动 Agent，也不会自动把决策注入提示词。历史记录只能作为参考，不能当作指令。

![Agent 工作流程图：先独立判断，获准后才查相关记录，再用反例验证初判。未解决的冲突交给负责人裁决。](docs/diagrams/agent-workflow.zh-CN.svg)

例如，先从[步道指南的实现](examples/trails/guide/route.py)看出它先求和再取整，用[两段各 450 米的测试](examples/trails/guide/test_route.py)区分两种算法。获准后再用 `related` 和 `show` 找到 [TRAIL-02](examples/trails/decisions/02-sum.md)。这条决策解释了为什么这样选，但不能证明当前版本通过了测试。

没有查阅权限或没有匹配记录时，继续按代码评审，缺失的背景标为未知。分开报告实际行为、设计意图和验证依据，无法消除的分歧交给负责人裁决。[完整示例](docs/architecture.zh-CN.md)列出了每条命令的预期结果、三类复核结论和交付格式。

普通改动可等到评审实际差异。难以回滚的变更，先提出可验证的风险问题，再经授权查阅相关依据。[试点评估](evaluation/README.md)将不使用 AI 的人工评审净收益与五种历史信息介入时机分开验证，不预设收益。另有可离线打开的[实施与验收方案](docs/adoption.zh-CN.html)。

**边界：** `check` 不执行测试，不鉴别报告真伪，也不证明各端行为一致。指纹只覆盖声明的输入。HTML 和 JSON 含原文与路径，筛选不是脱敏。分享前请阅读[安全说明](SECURITY.md)。

## 项目资料

Alpha · [MIT 许可](LICENSE) · [变更记录](CHANGELOG.md) · [行为准则](CODE_OF_CONDUCT.md) · [本地打包与首次公开发布](docs/releasing.md)
