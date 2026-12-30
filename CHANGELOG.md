# Changelog

## 0.7.14 · Continuous decision verification (source preview)

[Release notes and upgrade guidance · 发布说明与升级指南](docs/releases/v0.7.14.md)

- Separate branch scope checks from full PR evidence. Reserve macOS for new stable release tags matching the package version, after Linux, Windows, review and build checks pass. See [LV-08](docs/decisions/22-tiered-ci.md).
- Add a [continuous verification adapter](docs/continuous-verification.md) and a single-target Actions example. Distinguish first, new and persistent failures from revalidation and recurrence. Attach a revision-stamped seven-view preview, summarize the same audit, and isolate optional public deployment from testing. No local network behavior or automatic approvals. See [LV-07](docs/decisions/21-ci-history.md).
- Compare accepted verification obligations across Git snapshots, including removed legacy case mappings. `audit --since REF --strict` can fail on a review warning even if `doctor` reports healthy links. `review` remains informational.
- Compare explicit `--previous` audits and optionally read `--resolutions` in `audit` and `board`. Explain changed contracts, missing checks, revalidation, recurrence and expiring reviews separately from current outcomes. See [LV-06](docs/decisions/20-verification-loop.md).
- Exercise the repository's own behavioral contracts, literal checks and CI reporting. Existing native notes remain readable; the revised self-records require fresh evidence.
- Integrate owner and severity filters into **Decision health** and optional rule results into **Architecture constraints**. `board --rules PATH --since REF` shares the audit computation; neither flag is required. The seven views and evidence semantics stay unchanged.
- Add opt-in `transition` patch previews and an `audit` queue for proposals, reassessments, evidence findings and changed sources. Optional literal rules distinguish a violation from a selector checking zero tracked files. No policy or CI is installed in consuming projects. See [LV-05](docs/decisions/19-team-audit.md).
- Document the [product principles](docs/product-principles.md) behind [Lorevise's purpose](docs/decisions/18-positioning.md), including five questions for evaluating new features and the limits of model assistance. No command or record format changes.

## 0.7.6 · Read existing ADR archives (source preview)

- Use a project identity, an empty email and UTC timestamps for the initial source commit. The repository owner and account activity remain visible on GitHub.
- Add `inspect DIRECTORY [--json] [--strict]` for a read-only preflight. Explicit `-c` compares configured mappings against the same archive.
- Recognize Chinese ADR headings and opt-in exact aliases. Keep ambiguous statuses and accepted declarations without a unique decision body out of active constraints. Review any change in effective status or newly indexed text before sharing a board.
- Attach stable IDs, owners, scoped paths and evidence in separate YAML files. Review changes to the metadata as well as the original. No new dependency or native format migration. Upgrade readers before using the new configuration keys. See [compatibility rules](docs/reference.md) and the [design proposal](docs/decisions/17-adr-archives.md).

## 0.7.5 · One record across seven views (local milestone, not published)

- Follow one decision across eligible views without clearing filters. Start a review request from an affected target or finding. Compare replacement proposals with effective successors and navigate review requests separately from dependencies.
- Exercise the full lifecycle on a temporary workspace, including archived requests, a manually accepted successor and a byte-for-byte unchanged original. [Read the design proposal](docs/decisions/16-lifecycle.md).

## 0.7.4 · Proposal drafts (local milestone, not published)

- Generate a proposed L1 Markdown note from the catalog, or open an accepted decision to request review or propose a replacement. Preview, copy or explicitly download a separate file. No checkout is changed by the board.
- `new --reassesses ID` and `new --supersedes ID` require a reason and a currently accepted decision. The optional `reassesses` header requires a 0.7.4+ reader; existing notes and format-1 bindings need no migration.

## 0.7.3 · Scoped decision references (local milestone, not published)

- Copy one citation or preview a manually selected set as text or `lorevise.decision-context` JSON. No relationships are expanded. Only accepted intent is marked as such; proposals and history remain references.
- Keep the preview local, show exactly what will be copied and provide a selectable fallback if clipboard access is denied. Existing CLI handoff formats are unchanged.

## 0.7.2 · Decision reader (local milestone, not published)

- Open one decision from any view and move between overview, rationale, implementation and tests, relations, and evolution. Compare declared and effective status without inferring a deployment from a date.
- `board --include-source` optionally embeds the original Markdown read during indexing. The default board exposes the note path, not unindexed sections. JSON exports and evidence bindings do not include the extra text.

## 0.7.1 · Lorevise (local milestone, not published)

- DecisionKit is now **Lorevise**. The Python distribution, module and command are `lorevise`. New workspaces use `lorevise.yml` and `.lorevise/`; the optional skill is `lorevise-review`.
- [Read or migrate an existing workspace](docs/reference.md) without renumbering decisions or rebinding reports. Git review resolves the configuration in each snapshot. Historical fingerprints and handoff type identifiers stay stable.

### Focused change review

- `review` expands direct and high-risk constraints, errors and reported failures. Other nearby or flagged matches get short recommendations; more distant matches remain available with `--full`. Plain `review --json` keeps the full graph and adds `distance` and `tier`.
- `review --agent --json` now emits focused handoff schema 2 with compact `deferred` references. For the complete schema 1 checklist, use `review --agent --full --json`. No note migration is needed.

## 0.7.0 · Adoption (local milestone, not published)

- `init` supports multiple roots and a read-only ADR directory. `new` previews or writes L1–L3 proposals without overwriting or approving. `doctor` distinguishes link health from run evidence.
- The CI review job captures core, distribution and browser inputs, ingests JUnit and JSON and checks the combined results. No private reports are distributed.
- Preserve workspace names in behavior matrices. Interpret alternate JUnit statuses conservatively. A new capture supersedes the previous run even when a revision label is reused.
- Format 1 remains readable. Back up notes before adopting `cases`, `invariants` or `level`; older readers reject unknown metadata. JSON fields are additive. The original reference defaults and exit codes remain available.

## 0.6.0 · Agent integration (local milestone)

- `review --agent` separates accepted constraints, inactive references and next checks. `draft` previews a proposal without writing. The optional workflow covers planning, edits, review, verification and escalation.

## 0.5.0 · Behavioral contracts (local milestone)

- Map invariant IDs to named test cases per target. Inspect mixed outcomes and unmapped behavior in search, change reports, individual records and the offline evidence matrix.

## 0.4.0 · Evidence automation (local milestone)

- Capture declared inputs before a run, then ingest exact cases from JSON or JUnit. `--revision` opts into normalized sidecars. The project CI uses its own case bindings.

## 0.3.0 · Change review (local milestone)

- Review the working tree, index, committed changes or planned paths. Include both sides of a rename, removed records, affected dependents and unmapped paths.

## 0.2.0 · Review queries (local milestone)

- Separate risk review from reference search. Preserve accepted constraints with failed, stale or missing evidence. Keep the existing three-result default and `--all` behavior.

## 0.1.0 · Alpha baseline (local milestone)

- Local Markdown workspaces, a conventional ADR adapter, explicit replacement chains and dependency queries.
- Separate target declarations, test links, report bindings and drift diagnostics. Search defaults to a small set of accepted references.
- A bilingual, seven-view offline desktop board with a split reader, searchable file references, per-view filters and keyboard navigation. Versioned JSON export.
- Inline target evidence with arrow-key navigation, a per-finding review queue, a navigable reference map, revision comparisons and switchable alternative readings. System-aware light and dark themes. No format change.
- A floating glass dock on the left keeps the last row clear. A vertical highlight tracks the selected view. Use the up and down arrows to focus icons or the project menu to browse names, counts and areas. Reduced motion disables gliding and magnification.
- Compact controls give more space to decisions. Resizing preserves the selected tab and filters. Wide readers show evidence cards side by side, the matrix places its preview according to target count and window width, and short lists use spare room for excerpts or file paths.
- Drag or use the keyboard to resize adjacent panes and comparison columns in all seven views. Reset one group at a time. Width ratios stay local to the browser, with an in-memory fallback when storage is unavailable.
- A fictional two-target walking guide, a small library catalog, and a searchable record of Lorevise's own design choices.
- An opt-in review procedure and a three-arm evaluation kit with no bundled performance claims.
- English and Simplified Chinese guides trace the CLI, seven board views, target verification and optional agent review. A reproducible exercise shows how passing tests, stale reports and missing files affect search differently.
- Cross-platform CI configuration and an allowlisted source ZIP, wheel, source distribution and opt-in first-publication helper.

No previous release or migration is required. Format 1 is experimental; review changes before adopting it as a long-lived automation contract.
