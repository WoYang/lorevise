# Lorevise 项目框架与 Agent 评审流程

[English](architecture.md) · [中文首页](../README.zh-CN.md) · [格式与命令](reference.md) · [评审步骤](../skills/lorevise-review/SKILL.md) · [安全说明](../SECURITY.md)

**为什么「架构约束」里有一条决策，默认搜索却找不到？** 前者回答“团队采纳过什么”，后者回答“哪些记录可以优先拿来参考”。一条已采纳的决策可以同时带有过期报告。它仍然值得复核，但不能拿那份报告证明当前实现。

下文用[步道示例](../examples/trails)追踪同一条决策 `TRAIL-02`：两段各 450 米的路线，最终该显示 0 公里还是 1 公里？

## 1. 项目框架：一次命令如何读取工作区

![项目框架：加载配置和决策，解析依赖与取代关系，检查目标文件，组装记录并分别提供检索、诊断和快照。](diagrams/architecture.zh-CN.svg)

上图是核心读取流程。`init` 创建工作区，`draft` 只输出候选文本。查询直接读取所选工作区、暂存区或提交树，不回读已导出的目录。图中的 03A、03B 表示两类信息来源，不是两个并发任务。先校验关系图，再按依赖顺序计算记录；`--revision` 显式叠加测试结果，不改变决策状态。

```mermaid
flowchart LR
    Paths[计划路径或 Git 变更] --> Review[核查变更前后的关联]
    Catalog[当前决策关系] --> Review
    Capture[测试前输入快照] --> Ingest[按用例导入]
    CI[外部测试流程] --> Ingest
    Ingest -->|显式指定版本| Catalog
    Review --> Agent[按需生成核查清单]
    Agent --> Human[独立验证与人工复核]
    Human --> Draft[可选提案 不自动批准]
```

| 入口与源码 | 输入 → 输出 | 关键边界 |
| --- | --- | --- |
| [cli.py](../src/lorevise/cli.py) · `run` | 参数和 `-c` → `Catalog.load` | `init` 单独创建配置与提案。查询不读取上次生成的索引。 |
| [接入计划](../src/lorevise/adoption.py) 与[终端向导](../src/lorevise/onboarding.py) | 首次交互或显式重开时先询问，再统一诊断、预检和确认看板、可选[任务 Skill](decisions/28-task-review.md) 及独立的 CI 草稿。向[外部调用方](../skills/lorevise-setup/SKILL.md)说明为何跳过。 | 不保存授权、不注册 Agent、不安装钩子，不在接入时触发评审或启用 CI。 |
| [parse.py](../src/lorevise/parse.py) 与 [adr.py](../src/lorevise/adr.py) | 原生 Markdown 或原始 ADR 与可选元数据 → `Decision` | 共用分级和链接校验。仅原文提供状态与决策正文，不从文字说明猜测批准、路径或测试结果。 |
| [catalog.py](../src/lorevise/catalog.py) · `resolve_graph` | `depends_on`、`supersedes` → 处理顺序和后继 | 关系成环会阻止加载；引用了不存在的编号则保留记录并报告错误。 |
| [catalog.py](../src/lorevise/catalog.py) · `observe` | 每个目标引用的源码、测试和报告 → `Observation` | 只核查声明的文件，不分析函数语义、不执行测试。 |
| [model.py](../src/lorevise/model.py) · `Record` | 原始决策、生效状态、后继、各目标观察、诊断 | `current` 判断默认搜索资格，不是正确性评分。 |
| [cli.py](../src/lorevise/cli.py) · `write_artifact` | `Catalog.export()` → JSON 或单文件 HTML | 两份快照独立生成。导出成功不表示检查通过，旧页面不会自动更新。 |
| [变更审查](../src/lorevise/changes.py) | [工作区或 Git 快照](../src/lorevise/workspace.py) → 直接与间接关联 | 不推断调用链，不操作暂存区。 |
| [自动化证据](../src/lorevise/evidence.py) | 测试前输入 + 外部 JSON / JUnit → 行为矩阵 | 不执行测试，也不证明报告来源可信。 |
| [Agent 交接](../src/lorevise/agent.py) | 变更范围 → 有效约束、历史指针与待核查项 | 不调用模型，不代替人判断。 |

**路径示例。** [lorevise.yml](../examples/trails/lorevise.yml) 把 `guide` 映射到 `guide/`。[决策原文](../examples/trails/decisions/02-sum.md) 在该目标下写 `route.py`，因此 `related` 查询的是工作区相对路径 `guide/route.py`。配置文件所在目录决定工作区根目录，运行命令的目录只影响相对 `-c` 和显式 `-o` 的解析。

### 一条记录里有哪些不同的事实

| 字段 | 示例中的值 | 如何解读 |
| --- | --- | --- |
| `decision.status` / `effective` | `TRAIL-01`：`accepted` / `superseded` | `TRAIL-02` 已取代它，旧文件不必改写。只有状态为 `accepted` 或 `superseded` 的后继能取代前序，提案不能。 |
| `decision.targets.guide.state` | `TRAIL-02`：`located` | 作者声明了实现位置，不代表实现满足要求。 |
| `observations.guide.verification` | `reported-passed` | 声明的输入与一份声称通过的报告匹配，不是本次运行结果。 |
| `observations.kiosk.verification` | `linked` | 有测试文件，记录里没有报告。不能推断通过或失败。 |
| `findings` | 原始 `TRAIL-02` 为空 | 没发现工具能检测的问题，不等于两端行为相同。 |

## 2. 证据状态：哪些变化会影响默认搜索

![证据判定：按顺序排除不适用、缺失文件、无报告、未绑定和指纹不符，只有输入匹配时才显示报告声称的结果。](diagrams/evidence.zh-CN.svg)

**指纹覆盖什么？** 绑定版本 `lorevise/1`、解析出的决策内容（不含整个目标集合）、当前目标编号和根路径、该目标声明（不含指纹本身），以及所列源文件、测试和报告的字节摘要。不同目标独立计算，同次加载对同一个文件只计算一次摘要。

- 只改 `guide/route.py` 的空白也能让 `guide` 的报告过期。过期表示输入变了，不表示算法错了。
- 未列出的依赖、运行环境变化、未被解析的段落或不真实的报告可能不会触发告警。指纹匹配不能证明来源可信。
- 目标未声明时，看板显示未知；显式写 `not-applicable` 才表示不适用。两者不能互换。

上图对应手工报告。默认 `search` 要求 `effective` 为 `accepted`，没有错误，也没有 `stale`、`unbound`、`reported-failed`、`reported-blocked`、`reported-skipped`、`unknown`、`inactive-dependency` 或 `unreliable-dependency`。影响沿 `depends_on` 传递。单独的 `no-tests` 不排除记录。审查时使用 `--mode review` 保留所有匹配的已采纳约束。`related` 和 `show` 不套用默认搜索的筛选条件。

## 3. 七个视图如何使用同一份数据

[看板外壳](../src/lorevise/assets/board.js)管理导航、筛选和阅读状态，[专用视图](../src/lorevise/assets/views.js)展示对照与关系，[分栏组件](../src/lorevise/assets/splitters.js)只处理本地宽度偏好。页面不回读仓库，也不把交互结果写回原文。

导出时，`board` 将[审计结果](../src/lorevise/audit.py)嵌入 HTML 快照，不改变 `index`。每项已有诊断只生成一条任务，另加待评审提案、复核请求，以及显式启用的源码变更提示与[规则检查](../src/lorevise/rules.py)结果。页面按决策编号分组，不重新执行检查。任务和规则结果都不会改变 `current`、生效状态或测试观察。

以一条决策记录为中心，阅读器在适用的视图间传递同一个编号。[引用组件](../src/lorevise/assets/citations.js)只导出手选记录，不附加完整 Markdown 或自动展开依赖。[草案组件](../src/lorevise/assets/drafts.js)生成独立的提案，不修改快照。`reassesses` 是复核引用，单列在影响图之外；它不使原决策失效，也不改变原决策的证据。详见[生命周期提案](decisions/16-lifecycle.md)。

| 视图 | 数据来源 | 用样例核对什么 |
| --- | --- | --- |
| 架构约束 | `effective` 为 `accepted` 的记录及可选的 `audit.rules` | `TRAIL-02` 即使出现 `stale` 仍保留。启用示例策略后，两条规则各检查一个文件。 |
| 决策目录 | 全部记录、来源与负责人 | 能找到已经被取代的 `TRAIL-01`。 |
| 演进时间线 | 声明日期、取代引用与已确认后继 | 对照 `TRAIL-01` 与 `TRAIL-02`；日期不是上线时间。 |
| 避坑依据 | 有备选方案的记录或已否决记录 | 用两个 450 米路段说明逐段取整为什么会丢失距离。 |
| 跨端一致性 | 每个目标的声明与 `observations` | 同一决策的 `guide` 有报告，`kiosk` 只有测试路径。 |
| 影响分析 | 依赖和取代引用的反向遍历 | `TRAIL-03` 依赖 `TRAIL-02`，不代表两个函数互相调用。 |
| 决策健康度 | 按决策分组的 `audit.tasks` | `TRAIL-06` 有两条 `no-tests` 提醒，`TRAIL-05` 有一个待评审提案，共两条决策、三项任务。 |

## 4. Agent 工作流程：何时查、何时停

![Agent 先读代码，再按权限查询历史或直接评审。两条路径都回到独立验证，按一致、依据不足、冲突分别处理。](diagrams/agent-workflow.zh-CN.svg)

Agent 是工具外部的调用者。以下是[可选评审流程](../skills/lorevise-review/SKILL.md)，不是 CLI 自动执行的步骤。历史记录是待核实的材料，不能覆盖项目规则或扩大授权。

**第一步，先固定判断。** 明确目标版本、有效契约、配置和可运行的测试。读 [guide 的实现](../examples/trails/guide/route.py) 与 [kiosk 的实现](../examples/trails/kiosk/route.mjs)，记录“先求和再取整”。若逐段取整，`[450, 450]` 会得到 0 公里；先求和则得到 1 公里。再检查 499 米与 500 米的边界。此时还不需要查历史。

**第二步，选择复核时机。** 普通可回滚的修改可以等到有实际差异时再查。涉及数据迁移、公共契约等高风险修改时，先提出一个不包含历史答案的问题，例如“旧版能读回新版写入的记录吗？”再按授权查看有效约束和对应证据。若初判前已经看到决策，应注明这一限制。相关命令会直接显示记录，并非只返回问题的过滤器。

在 `examples/trails/` 中运行。按主题或路径选一个入口，只打开相关编号。只有明确授权研究历史时才用 `search --all`。

```sh
lorevise search rounding --json
lorevise review --paths kiosk/route.mjs --agent --json
lorevise related guide/route.py --json
lorevise show TRAIL-02 --json
lorevise impact TRAIL-02 --json
```

`search` 在原始样例中命中 `TRAIL-02`；`related` 还命中处理未知距离的 `TRAIL-03`。`impact` 返回 `TRAIL-03`、已否决的 `TRAIL-04` 和提案 `TRAIL-05`。后两条是间接引用，不是待修改文件清单。

**第三步，验证而不是照抄。** 无权限或无工具就跳过检索；零命中只表示当前查询没有结果；加载失败则单列错误。任何分支都要回到代码。在可信的样例副本中，获准后可分别运行：

```sh
python guide/test_route.py
node --test kiosk/route.test.mjs
```

这两条命令分别需要 Python 和 Node.js。即使本次两端都通过测试，`kiosk` 的历史记录仍是 `linked`，因为测试命令不会修改决策。不能运行某端时，明确标记为未验证。

| 复核结果 | 评审者下一步 | 不应做什么 |
| --- | --- | --- |
| 代码、契约与用例一致 | 写明版本、目标、命令、断言和通过范围 | 将单个用例推广到所有环境 |
| 缺少证据或报告过期 | 列出缺失输入与最小补测步骤 | 把 `linked` 当作通过，或为消除告警直接刷新指纹 |
| 代码与历史不一致 | 复现差异，核对当前契约与原前提，未解决时交给负责人 | 未经裁决就让代码迁就旧文档，或倒改历史掩盖偏差 |

### 一份可复核的交付示例

以下示范在原始样例副本中执行两组测试并通过后的写法。实际评审应附对应版本与环境，没有运行的项目直接写“未执行”。

- **实际行为：** 示例两端先对米数求和。`[450, 450]` 的预期是 `1 km`，而不是逐段取整的 `0 km`。
- **设计意图：** `TRAIL-02` 取代 `TRAIL-01`，避免多段短路线的距离丢失。
- **验证依据：** `python guide/test_route.py` 通过 2 项，`node --test kiosk/route.test.mjs` 通过 2 项。两端都断言 `[450, 450]`、`[499]`、`[500]` 分别显示 `1 km`、`0 km`、`1 km`。
- **缺口：** `kiosk` 未绑定报告；样例单元测试不覆盖真实设备。
- **下一步：** 若要求可追溯的跨端结果，由负责人核查测试环境、断言与脱敏报告，再决定是否绑定。

如果查阅历史后改变初判，指出是哪条新证据推翻了原判断。实现违反现行契约时按项目流程修复；若需求改变，可提交带 `supersedes` 的新提案。Agent 不自动批准或发布决策。

[任务 Skill](quickstart.zh-CN.md) 改变的是审查时机，不是决策权。模式 2 按需查阅，模式 3 在独立初判后执行 `review --paths`，实现后执行工作区 `review`。经授权可维护提案和关联，策略变化先等负责人确认。两项提交前检查都保留手动操作。不使用 Agent 也能核对同一批记录、变更和测试报告。

## 5. 复现实验：测试通过，为什么报告却过期？

把 `examples/trails/` **复制到仓库外的临时目录**，进入包含 `lorevise.yml` 的副本。不要操作原文件。先运行下面这组命令，之后每做一次变更都重新运行同一组：

```sh
python guide/test_route.py
lorevise show TRAIL-02 --json
lorevise search rounding --json
lorevise search TRAIL-03 --json
lorevise related guide/route.py --json
lorevise check --json
```

第一次变更只给源码末尾增加一个换行。第二次变更在此基础上临时移走报告。两条命令之间务必重复上面的检查。

```sh
python -c "from pathlib import Path; Path('guide/route.py').open('ab').write(b'\n')"
```

```sh
python -c "from pathlib import Path; Path('guide/result.txt').rename('guide/result.saved')"
```

| 观察点 | 原始副本 | 增加换行 | 再移走报告 |
| --- | --- | --- | --- |
| `guide` 两项单元测试 | 通过 | 通过 | 通过 |
| `TRAIL-02` 的 `effective` | `accepted` | `accepted` | `accepted` |
| `guide` 的验证状态 | `reported-passed` | `stale` | `missing` |
| `kiosk` 的验证状态 | `linked` | `linked` | `linked` |
| `TRAIL-03` 的诊断 | 无 | `unreliable-dependency` | `unreliable-dependency` |
| 两次默认搜索 | 分别命中 02、03 | 均为空 | 均为空 |
| 按路径查 `related` | 02、03 | 02、03 | 02、03 |
| 普通 `check` | 2 条告警，退出 0 | 4 条告警，退出 0 | 3 条告警、1 条 `missing-link` 错误，退出 1 |

`TRAIL-06` 原本就有两条刻意保留的 `no-tests`，故 `check --strict` 三次都返回 1。比较诊断编号和目标，不要只看退出码。空行改变了文件字节，没有改变示例中的计算；报告缺失时，工具在比较指纹之前就停止了该目标的核查。

**如何收尾？** 实验结束丢弃副本即可。真实项目应先核对变更、重跑必要测试、审阅脱敏报告，再用 `lorevise fingerprint ID TARGET` 获取候选指纹。它不写回记录。经人工评审后更新声明、重新 `check`，按需重新生成 `board` 或 `index`。快照包含索引文本和路径，启用 `--include-source` 时还包含所有原文，分享前应单独检查。

## 6. 接入现有项目

先按[分级模板与退出步骤](quickstart.zh-CN.md)选择一个独立工作区。`doctor` 诊断配置，`new --preview` 校验提案；`draft` 不操作工作区。原始 ADR 只读，`new` 只在原生目录创建提案。

1. **选一条真实决策。** 工具单独安装，项目只保留 `lorevise.yml` 和经评审的原始记录。已有 ADR 可参考[只读适配示例](../examples/library/lorevise.yml)，先不迁移格式。
2. **确定工作区边界。** `sources` 指向决策目录，`targets` 按平台或职责映射到工作区内的实现目录。跨仓库时选共同父目录，未获得实现时写 `unknown`，不要虚构路径。
3. **先观察，再启用严格检查。** 先用 `lorevise check --json` 盘点已有问题。解决已知缺口后，在可信变更上运行 `lorevise check --strict`。项目测试仍需独立执行，不把生成的看板当作默认公开产物。
4. **按需接入 Agent。** 显式指定允许查询的工作区，先独立判断再查历史。[人工对照与五组时机实验](../evaluation/README.md)分开评估维护成本和判断反转；后者不能替代前者。
5. **保留退出方式。** 移除评审步骤和 CI 命令，删除生成物即可。Markdown 原文仍可直接阅读，项目运行时无需依赖 Lorevise。
