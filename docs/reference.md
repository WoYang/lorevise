# Lorevise reference · format 1

[Home](../README.md) · [Architecture](architecture.md) · [Worked example](../examples/trails/decisions/02-sum.md)

The [decision record](decisions/18-positioning.md) is the starting point for team review. Use `show` to trace its rationale and successors, `review` to locate affected records and `check` to flag gaps in the declared evidence. None requires an AI agent or establishes that the implementation is correct.

## Workspace

Paths are relative to the directory containing `lorevise.yml`, **not** the shell's working directory. A single workspace can name several implementations. Choose a common parent directory rather than linking outside it.

Git review and audit look for the same configuration filename on both sides of a comparison. Use `-c PATH` on commands that accept it to select another file. Captures and run results live only under `.lorevise/inputs/` and `.lorevise/evidence/`. Both bundle validation and replacement of existing exports require the `lorevise` generator. This marker is not proof of provenance.

**Version boundary in 0.7.16.** The binding tag is `lorevise/1`. An otherwise valid manual binding from 0.7.14, or a case result read with `--revision` from that release, is `stale` under this reader. This is not a failed test. Preserve prior reports separately, use one build throughout a run, and capture fresh inputs before testing and ingesting new results. For manual evidence, review the new report before updating the declaration and its fingerprint. Never rebind an old pass just to clear a warning. Check `kind: lorevise.review-handoff` in clients of both Agent schemas. Decision IDs and Markdown records do not need rewriting.

```yaml
version: 1
name: Walking guide
sources:
  - path: decisions
targets:
  guide: guide
  kiosk: kiosk
```

- `version`, `name` and a nonempty list of `sources` are required. `targets` is an optional mapping of target IDs to directory paths. `.` is allowed as a target root. Targets can share a root.
- Each source is a directory (`path`) with optional `format: native` or `format: adr` and `namespace` for ADRs. ADR sources can also declare `headings`, `status_aliases` and `metadata`. Choose disjoint directories containing only records. The reader walks `*.md` recursively, ignoring hidden descendants.
- Use forward slashes. Absolute paths, `..`, `.git`, symlinks in referenced paths and empty segments are not supported. Keep paths case-correct and portable. Do not use linked or untrusted workspaces.
- IDs and namespaces use 1–96 ASCII characters: an initial letter or digit followed by letters, digits, `.`, `_` or `-`. Decision IDs must be unique ignoring case. References use exact spelling.
- Config and note files are UTF-8, at most 512 KiB each. YAML is interpreted as scalar text, sequences and mappings. No merge keys, duplicate keys, aliases or constructors. Unknown metadata keys are errors. Quote YAML-sensitive strings.

## Native record

The smallest record has front matter, a title and a decision:

```markdown
---
id: WALK-01
status: proposed
---
# Round a route once

## Decision
Sum whole metres before rounding the displayed total.
```

Use `---` on its own line. Supported unindented headings are `# Title` and `## Context`, `## Decision`, `## Alternatives`, `## Assumptions`, `## Revisit when`, `## Consequences`. Section names are case insensitive. Use these English headings with prose in any language. This is a deliberately small reader, not a full Markdown renderer. Other second-level sections are not indexed. The original note remains authoritative for its full wording.

| Metadata | Meaning |
| --- | --- |
| `id`, `status` | Required stable ID and declared state. |
| `date` | Optional calendar date `YYYY-MM-DD` for sorting notes, not deployments. |
| `area`, `owner` | Optional scope (default `General`) and responsible role. |
| `risk` | `normal` (default), `high` or `critical`. A sorting hint, not a risk calculation. |
| `tags` | Optional list of unique search terms. |
| `depends_on`, `supersedes` | Lists of exact decision IDs. Relations may cross source directories. |
| `reassesses` | One exact decision ID. A request for review, never a replacement or dependency. Requires a 0.7.4+ reader. |
| `targets` | Optional map keyed by a target ID from the workspace. |

### Status and relationships

`proposed`, `accepted`, `rejected`, `archived` and `superseded` are the allowed states. Preserve old records when the rationale changes. Create a proposal with `supersedes: [OLD-ID]`. Only a successor declared `accepted` or `superseded` retires its predecessor; this keeps older links retired along a replacement chain. The old file is not edited. `show` distinguishes declared and effective status.

The combined dependency/replacement graph must be acyclic. Missing IDs are errors. Multiple successors, a superseded decision with no successor, and a direct dependency on a non-current status deserve review. `impact` follows both types of incoming edges transitively, including proposals and rejected records. It is not a static code dependency analyzer.

A reassessment records a question in `## Decision` and a reason in `## Context`. It starts `proposed`; humans close it as `archived` with the outcome or `rejected` with a reason. It cannot be accepted, reference itself or also declare `supersedes`. The request does not enter the dependency or replacement graph, change effective status, or invalidate evidence. A subsequent replacement is a separate record. Upgrade all readers before opting in; to roll back, keep these new notes outside the older reader's configured source directories.

### Read-only ADR adapter

```yaml
version: 1
name: Reading room
sources:
  - path: adr
    format: adr
    namespace: LIB
```

An [existing record](../examples/library/adr/001-spelling.md) becomes `LIB-001-spelling` from the namespace (default `ADR`) and full filename stem, not its numeric prefix. The first H1 or filename supplies the title. Without metadata, renaming a file changes its ID. Links and owners are not guessed; expect `no-targets` for accepted ADRs without scope.

#### Check compatibility before initialization

Run `lorevise inspect docs/adr` relative to the current directory. No workspace file is loaded implicitly. `lorevise inspect docs/adr -c lorevise.yml` instead matches exactly one `format: adr` source relative to that configuration. Both read only local data. They do not check implementation files, resolve the full workspace graph, consult Git, execute tests or create an index. Use `check` or `doctor` afterwards.

`--json` returns schema 1, the directory, per-document records and a summary. `recognized_status` counts explicit recognized declarations of **any** state, not just accepted ones. `structured_decisions` counts unique nonempty decision sections. `mapped_sources` counts **documents** declaring source links, not files found. `needs_review` counts records with any issue. Inspection identifies unsupported H2 headings, missing, unrecognized or ambiguous status, missing or repeated decision sections, absent source mappings, invalid or duplicate IDs, and repeated leading numbers (ignoring leading zeros). A repeated prefix does not merge records or invalidate distinct IDs. The catalog rejects duplicate IDs even if only their case differs.

#### Explicit vocabulary and sidecars (requires 0.7.6+)

The [archive configuration](../examples/trails/archive.yml) is independent of the native trail workspace. Run from `examples/trails`:

```sh
lorevise inspect archive
lorevise inspect archive -c archive.yml --strict
lorevise check -c archive.yml --strict
lorevise review -c archive.yml --paths guide/route.py
```

```yaml
version: 1
name: Trail archive
sources:
  - path: archive
    format: adr
    namespace: WALK
    headings: {选择理由: context}
    status_aliases: {已采纳: accepted}
    metadata: links
targets: {guide: guide}
```

- Use one unindented `Status:` or `状态：` line before the first H2 (either colon is accepted), or one `## Status` / `## 状态` section. Fenced examples are not declarations. Match the entire trimmed value case-insensitively against a canonical state or an explicitly configured alias. Do not infer approval from narrative text, dates, filenames or a passing test. Missing, unknown or multiple declarations stay proposed with diagnostics.
- H2 names use the same case-insensitive matching. The canonical destinations are `context`, `decision`, `alternatives`, `assumptions`, `revisit when`, `consequences`, `verification` and `status`. Built-in aliases are 背景, 决策, 备选方案 / Considered Options, 前提条件 / 成立前提, 重新准入条件 / 重新评估条件 / 复核条件, 后果, 验证 and 状态 respectively. `verification` is searchable prose, **never a result**. Native headings remain unchanged. Unrecognized H2s are listed by `inspect`, not silently interpreted as decisions. A declared `accepted` record without one unambiguous nonempty decision section is reported as an error and kept out of active constraints (`proposed` for review). Its declaration is preserved by `show`.
- Aliases apply to the whole source, never by substring or regular expression. Do not redefine built-ins or case variants. Audit all affected notes before adopting an alias. Put unrelated vocabularies in separate source directories.
- `metadata` names a dedicated workspace-relative directory of `.yml` or `.yaml` files, recursive, excluding hidden descendants. Each [sidecar](../examples/trails/links/distance.yml) requires a unique `id` and a `document` path relative to the workspace root matching exactly one Markdown file in that source. Keep the ID when moving a record; update `document` in the same change. Preserve existing full IDs where possible. Non-ASCII filenames can use explicit ASCII IDs. Duplicate or dangling mappings are input errors.
- Optional fields: `owner`, `area`, `risk`, `date`, `tags`, `level`, `depends_on`, `targets`, `invariants` and `revisit` (a single line only if the original has no revisit condition). The same level, target and evidence validation applies as for native records. A sidecar cannot supply a title, decision, status or replacement. `related` and `review` match both the document and metadata paths, including the selected Git snapshots. Records expose `metadata_source`; `--include-source` embeds the original Markdown, not the YAML file.

Before upgrading, compare IDs, active records and findings. New built-in headings may expose previously unindexed text. Back up configuration, metadata, related records and evidence as a unit. Older readers reject the new keys; roll back the whole snapshot and recheck the original IDs and reported results. No ADR rewrite is needed.

## Implementation and evidence

Add this structure to a native header. All paths inside a target are relative to its configured root. The example initially omits the fingerprint deliberately. The [evidence decision tree](diagrams/evidence.svg) shows the order of checks and the [worked review](architecture.md) demonstrates how a stale report affects dependent decisions.

```yaml
targets:
  guide:
    state: located
    sources: [route.py]
    tests: [test_route.py]
    evidence:
      result: passed
      report: result.txt
      observed: 2026-12-28
      environment: CPython 3.12 / example unit tests
  kiosk:
    state: planned
```

`state` is a declaration, not an inference. `unknown` means not established, `planned` means intended, `located` requires at least one source, and `not-applicable` forbids all links. An omitted target appears as unknown in the parity table. Evidence requires a located source, at least one test, a nonempty report file, `observed` date, `environment` and `result` (`passed`, `failed` or `blocked`).

| Verification label | What the tool established |
| --- | --- |
| `not-applicable` | Author explicitly excluded the target. |
| `missing` | A target root, referenced file or nonempty file content is missing. |
| `unverified` | No tests declared. |
| `linked` | Test paths exist; no test result was supplied. |
| `unbound` | A result was declared without a fingerprint. |
| `stale` | The recorded fingerprint no longer matches the declared inputs. |
| `reported-passed`, `reported-failed`, `reported-blocked` | Bound inputs match a reported result. The result was not independently checked. |

### Recording a result

1. Use the project's normal test procedure on a trusted revision. Inspect the command, assertions, environment, result and report. Save a sanitized report or a reviewed summary, not a raw log containing personal data.
2. Add the evidence fields without `fingerprint`. `check` will warn `unbound`.
3. Run `lorevise fingerprint WALK-01 guide`. After review, put the returned 64 lowercase hex characters into `fingerprint` alongside `result`. The command does not write to the note.
4. Run `check` again. When an input changes, investigate and repeat the relevant checks. **Never auto-refresh fingerprints just to clear warnings.**

To see a real binding, run `lorevise fingerprint TRAIL-02 guide -c examples/trails/lorevise.yml` at the source root and compare the result with the [note](../examples/trails/decisions/02-sum.md). In a disposable copy, edit the linked source and run `check`: expect `stale`. `show` still exposes the original declaration.

### Case-level evidence (optional)

For a located target with test files, use `cases: ['test::round the total, with halves upwards']` **instead of** manual `evidence`. A test file is a dependency, not a suite verdict. Use a clean, trusted checkout per run. The following commands run from `examples/trails` with a Node runtime whose JUnit reporter emits class `test`:

```sh
lorevise capture kiosk --revision run-1 --environment Node
node --test --test-reporter=junit kiosk/route.test.mjs > .lorevise/result.xml
lorevise ingest kiosk .lorevise/result.xml --format junit --revision run-1
lorevise show TRAIL-02 --revision run-1
lorevise review --paths kiosk/route.mjs --revision run-1 --json
lorevise board --revision run-1 --lang zh-CN --force
```

`capture` stores the declared input bindings in `.lorevise/inputs/TARGET.json`. `ingest` checks those bindings again and reads a newer, workspace-relative report (UTF-8, up to 8 MiB). It writes only mapped results, report digest, timestamps, revision, environment and bindings to `.lorevise/evidence/TARGET.json`. Both writes refuse existing files without `--force`; replace only for a new authorized run. Do not edit these files, commit them, or refresh them to remove warnings. Sidecar checksums and modification times are not proof of provenance. Archive reports privately if traceability is required. Do not mix parallel runs for the same target. Preserve the test runner's own exit status, including when ingesting failures.

JSON is the default: `{"schema":1,"target":"kiosk","revision":"run-1","cases":[{"id":"test::round the total, with halves upwards","result":"failed"}]}`. JUnit uses exact `classname::name` or `name` without a class. Use standard `testsuite` or `testsuites` with `testcase` children. Errors and failures count as failed. Unsupported states are not passes. Reject duplicate IDs, DTDs and ambiguous inputs. Check the actual IDs emitted by your runner. Selection precedence: failed, blocked, unknown (including absent IDs), skipped, passed. Only a complete set of passing cases yields `reported-passed`.

Pass the same `--revision` on `show`, `review`, `check`, `search`, `board` or `index` to include case results. For Git scopes the caller supplies the tested revision; the CLI compares the selected snapshot's declared input bytes too. A mismatching binding or revision yields `stale`, and missing results are `unknown`. Only declared targets are read. Without the flag these sidecars are **not** read. `check --strict` fails on findings, not on the mere existence of a `linked` file. Prefer `--mode review` for investigating failure and uncertainty. Optional new metadata requires a reader supporting it; existing notes and manual bindings still load without migration.

### Behavioral contracts

Optional native metadata (requires 0.5+):

```yaml
invariants:
  - id: missing-vs-empty
    description: Distinguish an absent route from a measured empty route.
    tests:
      guide: ['examples.trails.guide.test_route.RouteTest::test_missing']
      kiosk: ['test::distinguish missing and empty']
```

Use unique invariant IDs per decision and nonempty exact case lists on located targets with declared sources and test files. The reader combines these with optional target-level `cases` for capture. Do not bind a manual report to the same target. A change to a rule's description affects all bindings; another target's case list does not. No empty `invariants` field is added to legacy fingerprints.

`show --json` and review rows expose `behaviors[ID]` with description, tests, targets and `different`. Only the cases for that rule count. Missing, stale and mixed outcomes retain their meaning. No result means unknown. Omitted targets are undeclared; explicit exclusions are not applicable. Neither contributes to `different`. Other declared targets without a mapping are `unmapped` and generate `unmapped-behavior` for accepted decisions. Differences are review prompts, never assertions that runtime behavior differs. In the trail fixture, run `python -m pytest examples/trails/guide/test_route.py --junitxml=examples/trails/.lorevise/guide.xml` from the source root between capture and ingest for `guide`. Use the same revision as `kiosk` for a combined report.

## Command line

### One-step project setup

`setup [DIRECTORY] [--guided | --non-interactive] [--preview] [--json] [--mode local|on-demand|proactive] [--ci github|gitlab ...] [--lang en|zh-CN] [--name NAME] [--notes DIR] [--adr-dir DIR] [--target NAME=DIR ...]` uses a trusted **existing** directory (default: current directory). [0.7.18](releases/v0.7.18.md) adds task skills to the [replayable guide](releases/v0.7.17.md). Alternatively, use `uvx --no-config --isolated --no-cache --from /path/to/lorevise lorevise setup` with a trusted local checkout. The launcher may fetch dependencies; `setup` itself needs neither Git nor network access.

```sh
lorevise setup
lorevise setup --guided
lorevise setup --preview --json
lorevise setup --mode proactive --preview --json
lorevise setup --non-interactive --target guide=guide --target kiosk=kiosk
lorevise setup --ci github --ci gitlab --preview
```

**Terminal guide.** Plain `setup` asks automatically on first use when `lorevise.yml` is absent and both streams are terminals. Use `--guided` to ask again, even with an existing configuration. It requires terminal input and output and rejects `--preview`, `--json`, `--non-interactive`, `--mode` and `--ci` (exit `2`, no writes). English is the default; `--lang zh-CN` sets both guide and board language. Preserve the existing language, targets and source options on reruns.

1. After directory and target checks, choose `1` (local board, default), `2` (board plus on-demand review skill), `3` (board plus experimental proactive review skill) or `0` (cancel). Yes means `1`, no cancels. No mode runs a review, registers an agent or stores consent.
2. Choose `1` (default: no CI), `2` (GitHub), `3` (GitLab), `4` (both drafts) or `0` (cancel all setup). These are local drafts, not permission to activate a pipeline.
3. Lorevise reads and diagnoses the decisions. Errors stop before file creation and final confirmation. Check the project root, new configuration or reuse notice, and preflighted list of new files. If nothing is pending, there is no write prompt. Otherwise confirm with `y` or `yes`. Enter at this final prompt cancels. Invalid answers repeat the question. A refusal exits `1`; EOF or Ctrl+C at a prompt exits `130`. Neither writes project files.

**Without `--guided`**, `--non-interactive`, `--json`, `--preview`, explicit `--mode` or `--ci`, a non-terminal stream or an existing configuration skip questions. Only `--preview` makes these runs read-only. No CI drafts are generated unless selected. To add a draft later, repeat the same project options with `--ci github` or `--ci gitlab`. Skipping drafts leaves existing files in place.

**Task skills.** The default `--mode local` prepares only the board and any explicitly selected CI drafts. `--mode on-demand` adds the [on-demand procedure](../src/lorevise/templates/lorevise-on-demand/SKILL.md). It consults decisions only on request but raises a new policy when noticed. `--mode proactive` adds the [experimental procedure](../src/lorevise/templates/lorevise-proactive/SKILL.md): independently assess code, review planned paths, compare policy and targets, maintain authorized links and review the actual working tree. Both ask for owner confirmation before implementing material policy changes. A policy choice is not ADR acceptance. Uninspected targets remain unknown.

Review the generated file and explicitly give it to a trusted agent for the task. It is not installed or automatically loaded. Both `review --staged` (index) and `check --strict` (workspace) remain manual; neither procedure blocks a commit. A partial commit may omit a change seen in the workspace. No workflow automatically executes tests or grants write permission. To stop, omit the skill and undo any separate registration you made. Switching modes neither deletes nor activates earlier files.

**Agent handoff.** Start with `setup --preview --json`, not `setup --json`. The [setup procedure](../skills/lorevise-setup/SKILL.md) asks about use and drafts in conversation, previews the selected options and confirms the exact plan. This is a caller responsibility, not an authorization token or an automatic integration. The additive schema-1 `onboarding` object describes **this invocation**:

| Field | Interpretation |
| --- | --- |
| `mode` | `non-interactive` for JSON. A terminal guide uses `guided` internally and never mixes prompts with JSON. |
| `usage_mode` | `local`, `on-demand` or `proactive` for this request only. Absent in older versions. Not the active state of any agent. |
| `project_configured` | `lorevise.yml` was present at entry. This does not establish validity or personal consent. |
| `skipped_reasons` | `existing-config` plus applicable `non-interactive`, `preview`, `json`, `mode` or `ci` flags. Preview takes precedence over JSON. `non-tty` explains redirection when no explicit flags suppress prompts. |
| `available_choices` | `on-demand-review`, `proactive-review`, `github-ci-draft` and `gitlab-ci-draft`. Also offer local board only, no CI and cancellation. No choice grants future access. |
| `requires_user_confirmation` | True when the CLI did not ask. A caller acting for someone must obtain their choices and approval before applying. Not a technical lock: unattended scripts can still write. Check `written` separately. |
| `blocked` | True for diagnostic errors or a failed plan. Do not apply. A successful preview is not approval. |

Check the exit status first. Diagnostic blockers return `1` with `board: null`, `create: []` and `written: []`. For invalid inputs or conflicts during planning, `--preview --json` returns `2` and reports `error` with blocked `onboarding` on stderr. Invalid command lines or roots may fail before a handoff exists. Missing state never implies permission. Fix errors with the owner, then preview again.

For a non-blocked skill plan the top-level `workflow` describes `skill` (relative path), `experimental` (boolean), `activation: explicit` and `pre_commit: manual`. Preview includes the entire skill as `workflow.markdown`. The packaged templates are independent of project content. `.lorevise/skills/.gitignore` ignores only itself and the two generated `SKILL.md` paths. Conflicting files block the whole plan. Existing identical files are not rewritten. A skipped prompt, a preview, a skill or a pre-existing file never authorizes its use.

- For a new workspace the defaults are `Decision workspace`, `app=.` and `docs/decisions`. Share `lorevise.yml` and the native notes directory, including its `.gitkeep` marker, so a new checkout can read the empty source. There is no tutorial record. `empty` is a warning, not a verification result; add a genuine proposal before using strict checks.
- Without explicit sources, a candidate `docs/decisions`, `docs/adr`, `docs/adrs`, `doc/adr`, `adr` or `adrs` stops setup. These are path checks, not exhaustive discovery. Inspect the archive, then opt in via `--adr-dir DIR` (read in place; new notes default to `docs/lorevise`) or select a separate new `--notes DIR`. Use manual configuration for custom aliases and metadata. Never infer approval from the path.
- An existing `lorevise.yml` is reused. Supplied options must agree with it. Validation uses the same reader and diagnostics as `doctor`; errors stop before writing. This does not run tests, edit hooks, configure a pipeline, update agent instructions or commit files.
- The offline snapshot at `.lorevise/board.html` includes decision content, not the full source export. Keep it private. The local `.lorevise/.gitignore` ignores only itself and this board. It does not untrack previously committed files or replace the team's ignore policy for other evidence. Check Git status before sharing. Repeating the same plan leaves identical files alone. Different output is never overwritten: inspect it and deliberately use `board --force` with the desired language for an existing generated board.
- `--preview` validates and renders in memory. JSON lists project-relative `config`, `board`, `create`, `written`, the preview flag and `diagnosis`. Exit 0 includes warnings, 1 indicates diagnostic errors with no writes, 2 indicates invalid or conflicting inputs or I/O failure. Ordinary write errors trigger cleanup of new files only; this is not crash recovery. To opt out, remove only unneeded files from the original `written` list after checking their current contents. Keep decisions, evidence and any pre-existing configuration.
- `--ci github` and `--ci gitlab` add local drafts to that **same** plan. Repeat for both; duplicates are ignored. In JSON mode, omitting `--ci` omits the `ci` field. A requested provider adds `ci.<provider>.draft` (local path) and `destination` (suggested activation path only). `--preview` also prints the complete YAML, in `ci.<provider>.yaml` for JSON. Diagnostic errors leave `ci` empty. Drafts come from packaged templates; setup never merges or enables a workflow.
- `.lorevise/ci/.gitignore` ignores itself and the two draft names, not other files. A different draft or ignore file blocks the entire operation, including a fresh setup. Keep edits elsewhere. For updates, compare a new preview in a clean checkout before manually merging changes. See [CI adoption](continuous-verification.md) for runner requirements, `LOREVISE_WHEEL_URL`, optional `LOREVISE_RULES`, staged rollout and removal.

### Adopt a workspace

Choose **one** initialization template in a trusted directory. Target directories must already exist. Keep `.lorevise/` out of version control.

```sh
lorevise init sample
lorevise init --empty --name Routes --target guide=guide --target kiosk=kiosk
lorevise init --empty --name Library --adr-dir docs/decisions --notes docs/native
```

The first creates one proposed example with `app=.`. The second configures multiple targets. The third reads existing ADRs in place and puts new proposals in a separate native directory. `--empty` omits the example. `--notes` must be a new directory on initialization; on `new` it selects one existing native source when more than one is configured. ADR-only sources are never written by the CLI.

For `app=.` with real `catalog.py` and `test_catalog.py` files, preview one level rather than recording a decision three times:

```sh
lorevise new R1 --title Spelling --decision 'Retain display text.' --reason 'Preserve accents.' --preview
lorevise new Q1 --reassesses D1 --title 'Revisit D1' --reason 'New input format.' --decision 'Recheck loss of accents.' --preview
lorevise new R4 --supersedes D1 --title 'Keep originals' --reason 'Search loses accents.' --decision 'Store a separate search key.' --preview
lorevise new R2 --level L2 --title Spelling --decision 'Keep search keys separate.' --owner Catalog --revisit 'Index replacement' --target app --source catalog.py --preview
lorevise new R3 --level L3 --title Spelling --decision 'Show original spelling after search.' --owner Catalog --revisit 'Index replacement' --target app --source catalog.py --test test_catalog.py --case 'test_catalog::test_display' --behavior display --preview
```

After review remove `--preview` to write **one new proposed note**, never an approval. IDs must be unique ignoring case. `--risk` defaults to `normal`; `--alternative`, `--reason` and `--revisit` use the same plain-text rules as `draft`. Repeat `--source`, `--test` or `--case` on one target. `--behavior` binds the decision sentence to the provided invariant ID. Describe additional targets manually using the behavior example. Use these optional `level` values:

| Level | Required scope | Boundary |
| --- | --- | --- |
| L1 (new default) | Title, ID, decision; no targets or invariants | No obligation to link code. Cannot surface through implementation paths. |
| L2 | Owner, revisit condition and located source | No test obligation. No result means unverified. |
| L3 | L2 plus a test file and case mapping, or a manual report in a hand-authored record | A mapping is not a pass. Check with `--revision` after ingest. |

The reader preserves prior diagnostics for unlevelled records (`legacy` in `doctor`). Explicit L1 suppresses `no-targets`; L2 suppresses `no-tests` only. `doctor` reports levels, roots, evidence counts and findings. Missing configuration or malformed input exits 2, errors exit 1, warnings exit 1 only with `--strict`. Generated artifacts are disposable only after archiving required evidence privately. Remove CI and agent hooks to exit; leave Markdown in place. Back up original notes before adding fields unsupported by older readers.

### Lifecycle patches and team audit (opt-in preview)

`transition` and `audit` are independent of `check` and `review`. The offline board uses the same audit computation. No rule is enabled by default. Neither command writes to the workspace, approves a record, runs tests, contacts an issue tracker or changes the format-1 evidence fingerprint protocol. See [LV-05](decisions/19-team-audit.md).

**Preview a transition.** From the workspace root, for example `examples/trails`:

```sh
lorevise transition TRAIL-05 reject --reason "Keep the current legend" > review.patch
git apply --check review.patch
```

The shell creates `review.patch`. Read the diff and inspect `lorevise impact TRAIL-05` before applying it manually. Patch paths are relative to the configuration directory. If that is a subdirectory of a Git repository, run Git from the repository root with `--directory=examples/trails` (or the appropriate prefix). After review run `check` and submit the Markdown change for team approval. Git records authorship and time; a YAML comment preserves the single-line reason. `--json` returns `decision`, `from`, `to`, `supersedes`, `written: false` and the patch.

| Current record | Action | Effect after applying and reviewing the patch |
| --- | --- | --- |
| Native proposal | `accept`, `reject`, `archive` | Only `accept` makes it a constraint. Dependencies and replaced records must still be accepted. |
| Open reassessment | `archive`, `reject` | Record its outcome without changing the questioned decision. |
| Accepted record without predecessors | `archive` | Retire it without a replacement. Inspect dependent decisions. |
| Accepted successor | Propose another successor | Direct archival could silently reactivate previously replaced decisions. |

For replacement, use `new NEW --supersedes OLD` with the required proposal arguments, then preview `transition NEW accept --reason "..."`. The original stays untouched; the catalog derives its superseded state. Imported ADRs, retired records and nonstandard status fields must be reviewed manually. Never update an evidence fingerprint to make a status change look verified.

**Review team tasks.** `lorevise audit [--since REF] [--revision REV] [--rules PATH] [--previous PATH ...] [--resolutions PATH] [--as-of DATE] [--strict] [--json]` rebuilds a queue. No Git access is needed without `--since` or `--rules`.

- `--since REF` compares a commit directly to the working tree, including local changes. A declared source edit is informational. A lost obligation on a previously accepted decision triggers `scope-reduced` (warning). With `--rules`, this includes changed or removed policy entries and formerly matched paths. `review --base REF` compares committed changes from the merge base, including removed records and indirect impacts. Its `reductions` list is informational and excludes external policy. With no baseline, neither command infers historical coverage.
- `--revision REV` selects previously ingested case results, not a Git comparison base. Without it case reports are not loaded. Existing evidence findings such as `stale` and `reported-failed` are independent of text checks.
- Versioned audits add `checks` for accepted decisions. Repeat `--previous` with distinct trusted audit files, oldest first. `--resolutions` reads reviewer annotations; `--as-of YYYY-MM-DD` evaluates their expiry instead of using the current UTC date. Both features require `--revision`. Paths are relative to the workspace. See [identity, review format, history and retention](verification.md). A resolution never changes the outcome or relaxes the exit policy.
- `checks[].change` is an additive comparison label: `first-failure`, `new-failure`, `persistent`, `revalidated`, `reopened` or an empty string. It is separate from `state` (including reviewer annotations) and the actual `outcome`. A continued failure after recurrence is persistent, not a second recurrence. The [Actions adapter](continuous-verification.md) supplies the bounded history on full reviews; the CLI itself never connects to GitHub. A branch scope check without `--revision` cannot revalidate a case. Platform job results are not case evidence.
- `--json` returns schema 1 with workspace, revision, resolved `since` commit, `rules` and `tasks`. Each task has a decision, target, owner, rule ID where relevant, severity, code, detail and suggested action. Unowned reassessments use the original decision's owner if available; otherwise unowned tasks say `unassigned`. Informational proposals and source edits never block. Exit 1 means at least one error, or a warning with `--strict`; exit 2 means bad input or incomplete execution. Do not treat either as a clean result.

**Opt into a policy.** Pass a workspace-relative YAML file explicitly. This example assumes `UI-01` declares a located `desktop` target. See the [runnable trail policy](../examples/trails/rules.yml) for a two-target example.

```yaml
rules:
  - id: ui-no-storage
    decision: UI-01
    target: desktop
    files: 'src/ui/**/*.py'
    forbid: 'from storage import '
```

Use a nonempty list, unique IDs ignoring case and exactly one of `forbid` or `require` per rule. Match case-sensitive, single-line literal text in each file, including comments and strings. Quoted whitespace matters. No regex, commands or plugins. For a forbidden match the task reports the first line per file, not the source text. A missing required literal reports the file. Use architecture tests and `ingest` for semantic checks.

Selectors are case-sensitive, relative to the target root and anchored. `*` and `?` match within one path segment. One `**/` can span zero or more directory levels. The scan considers **all currently present Git-tracked paths**, not just changed paths or the decision's declared files. It reads worktree bytes, not staged blobs; untracked files do not satisfy coverage. Use a complete, clean checkout in CI. Select only regular, nonempty UTF-8 source files up to 512 KiB. Invalid rules, missing decisions, invalid active targets, symlinks and unreadable inputs fail the command.

| Rule status | Meaning | Team action |
| --- | --- | --- |
| `clean` | At least one file checked; no literal violation | Inspect tests separately. |
| `violated` | `rule-violation` error | Inspect the reported path and code context. |
| `unmatched` | `unmatched-rule` error, zero files checked | Repair the path or target, or retire the rule. |
| `inactive` | `inactive-rule` warning, skipped because the decision is not effective | Retire or review the binding; no automatic transfer to a successor. |

**Weekly CI review.** Schedule a trusted job in your own CI; nothing is installed automatically. In a clean checkout after the project's capture, tests and ingest steps, run `lorevise audit --rules rules.yml --revision "$TESTED_REVISION" --json > decision-audit.json`. For change-based review add `--since "$LAST_REVIEWED_COMMIT"` with that commit available locally. Retain the report privately even on exit 1, preserve the exit code and never override a failed test job. Route tasks by owner. Review the code, fix the binding, collect new evidence or propose a replacement. Rerun on the reviewed revision and compare the queue. Use your existing tracker for acknowledgements; this is not a persistent issue database. To opt out, remove the job and policy file, not the Markdown history.

### Optional handoff

`review --agent --json` accepts the same scopes and evidence selector as `review`. The focused `lorevise.review-handoff` (schema 2) expands only required `constraints` and their `checks`. Inspect `deferred` for all other accepted matches: ID, title, tier, priority, distance, immediate `via` parents and warning codes. These are not cleared checks. The `summary` counts the complete graph. Use `show ID` with the same revision for a workspace note, or repeat the same scope with `--full` for all accepted constraints and checks in the selected snapshot.

**Migration:** consumers expecting the original complete handoff should use `review --agent --full --json` (schema 1, empty `deferred`). Both modes keep history pointers without inactive text, changed and unmapped paths, and checks with target roots, relative test files and exact case IDs. Action labels are suggestions, never commands. The `assessment` fields are deliberately null; the independent reviewer supplies facts, counterexamples, conflicts, gaps and questions. Empty checks are not approval. Keep outputs private.

`lorevise draft D-024 --title "Route display" --decision "Round after summing." --reason "Preserve short sections." --alternative "Per-leg rounding." --revisit "Fractional units become available."` prints proposed Markdown without reading a workspace. Only ID, title and decision are required. Optional `--json` wraps the draft. Use single-line prose, not headings or instructions. Human review is required before saving or accepting anything.

### Change scope

By default, text and agent reviews focus on the following tiers. `distance` is the shortest number of reverse links from a direct path match, computed separately in each snapshot and then minimized. Multiple paths never duplicate a decision. `via` still includes all affected immediate parents, not just the shortest route.

| Tier | First matching condition | Default text |
| --- | --- | --- |
| `history` | Not currently accepted, including removed decisions | Pointer, never a check |
| `required` | Direct match (distance 0), declared high or critical risk, an error or a reported failure at any distance | Full details |
| `recommended` | Distance 1 or any remaining finding | Title, parents and warning codes |
| `reference` | More distant accepted match without findings | Count |

`review --full` expands all rows. Regular `review --json` always returns the complete graph with additive `tier` and `distance` fields. Tier controls presentation, not the validity of a decision or its evidence. `impact` and search are unchanged.

`review` compares the current workspace with HEAD including non-ignored untracked files. `--staged` compares the Git index with HEAD, even with unstaged changes. `--base REF` compares the merge base with committed HEAD, not local edits. A shallow checkout must include the base and ancestry. Without a first commit, local and staged files are additions. `--paths PATH ...` inspects planned paths or subtrees on disk without Git. Choose one scope. Operate inside a trusted checkout, with configuration present in the selected snapshot. Use Git only for Git scopes and Git fixture tests.

`review --json` returns schema 1, scope, base and HEAD identifiers where available, change kinds and paths, decision rows, summary, unmapped paths and limitations. Rows include the effective status (`removed` for old-only records), previous status, direct paths and immediate `via` parents along reverse dependency/replacement edges. Both old and new declarations count. A changed configuration selects all notes. Proposals and history are context, not current obligations. No call graph or semantic coverage is inferred. Exit 0 means a report was produced, **not** approval; invalid inputs exit 2. No checkouts, staging or tests are performed.

`lorevise --version` identifies the installed distribution. Except for `setup`, `init` and workspace-free `draft`, place `-c PATH` (or `--config PATH`) **after** the subcommand. All commands except `init` accept `--json`. The default config is `lorevise.yml` in the current directory, except for `inspect`, which reads configuration only on explicit request. `python -m lorevise` is equivalent.

| Command | Behavior |
| --- | --- |
| `setup [DIRECTORY] [--mode MODE] [--preview] [--ci PROVIDER ...]` | Prepare the board, optional task skill and CI drafts. Use `--guided` instead of automation flags to replay both choices. |
| `init [DIRECTORY]` | Create a configuration and proposed example. Refuse existing configuration or decisions folder. |
| `inspect DIRECTORY [-c CONFIG] [--strict]` | Read-only ADR preflight. Exit 0 for a report, 1 in strict mode for an empty archive or any issue, 2 for invalid inputs. |
| `new ID --title TEXT --decision TEXT [--preview]` | Validate a proposed L1, L2 or L3 note in a selected native source. Optional `--reassesses ID` or `--supersedes ID` requires an existing accepted decision (D1 in the examples) and `--reason`. |
| `draft ID --title TEXT --decision TEXT` | Print a proposal without workspace access. |
| `doctor [--strict]` | Summarize workspace, evidence coverage and diagnostics. |
| `review [--staged or --base REF or --paths PATH ...] [--agent] [--full]` | Correlate changes with both snapshots. No Git needed for planned paths. |
| `capture TARGET --revision REV --environment LABEL` | Write pre-run bindings for mapped cases. |
| `ingest TARGET REPORT --revision REV [--format junit]` | Import a new test run. JSON by default. |
| `check [--strict]` | Print findings without running tests. Strict mode also fails on warnings. |
| `search TEXT [--limit N] [--all or --mode reference/review/history]` | Match every whitespace-separated term as a case-insensitive substring. Prefer exact IDs and titles, areas and tags. Return up to three references by default. |
| `show ID` | Read one complete indexed record, with its declared paths, evidence and findings. |
| `related PATH` | Return references mentioning the exact workspace-relative file or a descendant of that directory. Includes history. |
| `impact ID` | Return all reachable incoming references once, excluding the starting ID. |
| `fingerprint ID TARGET` | Calculate a proposed digest. Requires a declared report and all inputs. |
| `index [-o FILE] [--force]` | Write `.lorevise/index.json` beside the config by default. |
| `board [--lang en\|zh-CN] [--include-source] [--rules PATH] [--since REF] [--previous PATH ...] [--resolutions PATH] [--as-of DATE] [-o FILE] [--force]` | Write `.lorevise/board.html` beside the config by default. The embedded audit includes any supplied history and review text. |

Explicit `-o` paths are relative to the current working directory or absolute. Use a trusted output location. The extension must match the export. `--force` only replaces a file with the expected generator marker; the marker is not proof of origin.

Default search returns accepted **references**, not verdicts. It skips records with errors, stale or unbound evidence, reported failures or blocked results. These exclusions and inactive status propagate to dependents through `depends_on`. Other warnings are counted; inspect them before using a result. `--all` includes history and problematic records. The board deliberately shows all accepted intentions, including ones that need attention.

`--mode review` includes all matching effective accepted intentions, even with findings. Errors and reported failures raise priority to critical; other findings raise normal to high. Declared risk is a floor. Review lists priority first, then relevance and ID, with target details. `--mode history` includes all statuses. Both are unlimited unless `--limit` is set. `--mode reference` is the default. Legacy `--all` keeps its three-item default. Do not combine `--all` with a mode.

The [project architecture](diagrams/architecture.svg) shows which files each stage reads. The [Agent review workflow](diagrams/agent-workflow.svg) shows when to request references and how to proceed without them. It is an [optional review procedure](../skills/lorevise-review/SKILL.md), not a command run by Lorevise.

The source-only [evaluation scripts](../evaluation/README.md) are not CLI subcommands or hooks. `python evaluation/study.py field DIR --tasks 6 --seed 83` schedules paired human reviews. `python evaluation/study.py timing DIR --seed 97` creates a separate five-arm study with staged prompts. Use different new directories. `python evaluation/study.py score DIR` reads the private assignment and completed scores, checks the design and prints diagnostic JSON. A reported stop reason is for trial review, never an automated project gate.

### Reviewing the offline board

`board` computes `audit` at export time from the same catalog. Without Git it includes existing findings once, open proposals and reassessments. In a trusted checkout, add `--rules PATH` for a workspace-relative policy and/or `--since REF` to flag changes to declared sources. `--since` does not restrict which files the policy checks. `--revision REV` separately loads case evidence. Example from the source root:

```sh
lorevise board -c examples/trails/lorevise.yml --rules rules.yml --since HEAD -o trails-audit.html
```

A successful export means the snapshot was written, even with error tasks. Use `audit` with the same inputs for CI status. Invalid policy or Git input stops export before replacing the previous board. The HTML includes task owners, details, rule IDs, counts and the resolved comparison base when requested. The scanner does not embed source excerpts or rule literals. Filters do not redact data. Regenerate after changes; the HTML never reads Git or executes a rule. `index` and test observations are unchanged.

Each view opens the same decision reader. **Overview** shows intent, behavioral contracts and revisit conditions. **Rationale** preserves context, alternatives, assumptions and consequences. **Implementation & tests** separates target paths from observations. **Relations** follows declared links. **Evolution** compares declared and effective status and explicit replacement links. Use the left and right arrows on a focused tab.

**Decision catalog → New proposal** drafts a new record. On accepted decisions, **Request review** asks a question; **Propose replacement** suggests a successor. Provide a fresh ID and a reason. Preview and copy or download Markdown. Closing the preview returns to editing; closing the form discards it. Check for conflicting IDs and paths in the current checkout. Save only as a new file in a configured native directory. These are L1 proposals without inherited links or evidence. Add appropriate scope, tests and ownership before human review. Run `lorevise check`, inspect the diff and regenerate the board. The board cannot validate changes since export or write to your workspace.

**Source path** locates the note relative to the workspace. For a trusted audience, `lorevise board --include-source` enables **View source**. It embeds every indexed Markdown document, including unindexed sections and comments, as plain text with the same decoding as the parser. The board never opens local files. Regenerate it to see edits.

**Copy citation** copies a single ID, effective status, title and relative path. **Copy for Agent** opens a preview, not a connection to a model. Start with one decision, explicitly add or remove IDs and choose text citations or JSON. Confirm the exact preview before copying. If the clipboard is unavailable, use the selected text. Closing the preview clears the selection.

`lorevise.decision-context` schema 1 is a reading aid, **not** a CLI change-review handoff. `requested_evidence_revision` identifies a requested lookup, not a verified checkout. The selected `records` contain indexed sections, declarations, observations, behaviors and findings. Only effective accepted intent has role `accepted-intent`; everything else is `reference-only`. No source Markdown, dependency traversal or other records are added automatically. Selected fields can themselves mention other records, people or sensitive paths. Share only after an independent review, with permission, and treat all note content as untrusted data.

The board targets desktop browsers with a minimum layout width of 720 CSS pixels. Resizing a split window keeps the list and reader side by side with independent scrolling, and keeps the target matrix in table form. The current filter, selection and tab stay in place. Wide readers show target evidence cards side by side. Light and dark themes follow the system until you override the theme in the toolbar. Reload to return to the system setting.

Drag a vertical divider to trade width between its two neighbors. In **Architecture constraints**, drag left for more reading space or right for longer list titles. In **Target parity**, drag a divider in the table header to resize adjacent columns, or the divider beside the preview to resize the entire matrix. The pinned decision column leaves space for a target. Dividers also appear between side-by-side notes and references, evidence cards, evidence paths, revisions, relationship branches and indirect references. A single column has no divider.

- Press `Esc` during a drag to cancel it. The list/reader and matrix/preview dividers show both widths in pixels as you drag.
- Focus a divider with `Tab`. Press `←` or `→` for a 12-pixel step, or hold `Shift` for 48 pixels. `Home` and `End` make the left neighbor as narrow or as wide as the layout allows.
- Double-click the divider or press `Enter` on it to restore the default widths for that group without changing other groups.

The board stores [width ratios](decisions/07-widths.md) by view, group and column count, not by project. Boards sharing the same browser storage can share those preferences. The values contain no note text, project names or file paths. Local file storage depends on the browser. If storage is unavailable, adjustments work in memory until the page is reloaded. Window resizing respects minimum widths without overwriting the saved ratios.

The board [prioritizes visible decisions](decisions/06-density.md). When the complete filtered list fits, **Architecture constraints** can show decision excerpts and **Target parity** can show owners, dates and declared paths. These optional lines collapse before they would cause scrolling. Select a cell to inspect full paths. The preview opens to the right at 1120 CSS pixels for up to three targets. Each additional target raises this threshold by 280 pixels. Below the threshold the preview moves under the table. Closing it returns its space to the table.

The floating dock on the left and the project menu open the same seven views. Hover over an icon or focus it to see its name. In the dock, `↑` and `↓` move focus, `Home` and `End` move to the first and last icons, and `Enter` or `Space` opens the focused view. Moving focus alone changes neither the view nor the decision. With reduced motion enabled the active marker moves instantly and icons keep their size.

Select the project name in the toolbar to browse all view names and unfiltered decision counts without hovering. Selecting an area opens **Decision catalog** with that area as the only filter. Selecting it again from that catalog clears the filter. The count beside the page title reflects the current filters.

Use **View in** beside a decision ID to follow that record into another view without resetting filters. Inapplicable views and views that currently filter out that decision are disabled. In **Target parity** the selected cell opens a preview; use **Open decision** for the reader. A target or finding can start a review request with its identifier, not a verdict. Reassessment links appear separately from the impact graph, including after the request is closed.

- **Architecture constraints** lists accepted decisions only. *Findings* includes errors and warnings, not informational source changes. With a policy, *Rules* narrows the list to decisions with rule results. **Overview** shows the target, file count and status for each rule. A clean result opens the target evidence; a violation or unmatched selector opens its first task in **Decision health**. If that task is filtered out, clear the relevant health filters first. Inactive rules are skipped and appear as warnings in health, not as active constraints. No policy means no rule check, not a clean scan. **Decision catalog** also lists proposals and historical records.
- **Target parity** includes history unless filtered by status. Select a cell or use the arrow keys on a focused cell to preview source, test and report paths. Open the decision for the complete evidence. *Different states* compares implementation and verification labels, treating an undeclared target as a separate unknown, not a failure. It does not compare path contents or prove behavioral differences. *No-test alerts* means a `no-tests` finding, not every missing declaration. Quick filters count decisions after search and regular filters.
- **Decision health** groups tasks by decision and sorts by highest severity first. The heading counts decisions. The severity buttons count tasks after search and regular filters, including *Task owner*. Choose *Error*, *Warning* or *Info* to narrow the queue, or *Tasks* to restore all severities. Select a task in **Implementation & tests** to see the owner, reason, location where available and next check. A review draft for an accepted decision includes the task code and any target and rule ID. The board does not run tests, rebind reports, mark tasks done or assign a health score.
- **Impact** centers the selected record between its outgoing and incoming references. Solid lines mark dependencies. Dashed lines include both confirmed and proposed replacements; read the edge label and status. Select a neighbor to recenter or expand indirect references. Missing IDs are not navigable. These links come from notes, not an analysis of source code.
- **Timeline** compares explicitly related versions, not merely adjacent dates. **Alternatives** lets you switch between the original alternatives and decision text when both exist. Reconsideration conditions come only from the note. No counterexample is executed.

Search with `/` inside a view, or press `Ctrl K` / `⌘ K` to jump to a decision in the full catalog. The latter includes proposals, retired records and records with findings, unlike default CLI search. The list keeps its own search, filters and sort order per view until reload. Following a relation does not discard the source selection. Inspect source and test paths relative to each target root. No user notes, navigation history or filters are saved to disk by the board.

### Automation

- Exit `0`: command succeeded, including empty search or non-strict warnings. Exit `1`: `check` found errors or strict-mode warnings. Exit `2`: usage, input or I/O failure. Exporting is not a check gate.
- `check --json` emits an array of `{severity, code, decision, detail, target}`. Query lists contain `{id, title, status, source, findings}` where `findings` is a count. `show --json` emits one record. `fingerprint --json` emits `{fingerprint}`. For exports, `--json` describes `{output, records}` on stdout, not the file contents. Input errors go to stderr; argument parsing errors use normal CLI help text.
- `index` produces `{generator, schema, name, targets, records, findings}`. Require `generator: lorevise` and `schema: 1`. Each record holds `decision`, `effective`, `successors`, `observations` and `findings`. Consumers should tolerate new fields and reject unknown schema versions.
- Empty workspaces, missing targets or tests on accepted records, inactive dependencies, ambiguous replacements, unbound or stale results, reported failures and blocked results are warnings. Missing linked files, unresolved IDs and accepted ADRs without decision text are errors. Invalid input structure, duplicate IDs or cycles prevent loading altogether.
