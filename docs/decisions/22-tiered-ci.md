---
id: LV-08
status: proposed
level: L3
area: Evidence
owner: Release maintainers
risk: high
depends_on: [LV-07, DK-03, DK-10]
targets:
  core:
    state: located
    sources: [.github/workflows/ci.yml, pyproject.toml]
    tests: [tests/test_ci.py]
invariants:
  - id: review-scope
    description: Distinguish lightweight branch scope checks from full evidence and trusted publication.
    tests:
      core: ['tests.test_ci::test_ci_limits_branch_pushes_to_scope_and_linux', 'tests.test_ci::test_ci_protects_history_and_pages']
  - id: release-compatibility
    description: Reserve macOS for matching stable release tags and never count missing execution as a pass.
    tests:
      core: ['tests.test_ci::test_macos_only_runs_for_new_release_tags', 'tests.test_ci::test_release_tag_matches_package_version', 'tests.test_ci::test_release_requires_success_from_every_job', 'tests.test_ci::test_macos_distinguishes_missing_execution[cancelled--incomplete]']
---
# Separate platform availability from decision evidence

## Context
An unavailable hosted runner can prevent a suite from starting. Requiring it for every push delays unrelated reviews and can replace a usable decision board with a failure notice. A successful Linux result still says nothing about macOS compatibility.

## Decision
Keep the trusted history and publication boundaries of [LV-07](21-ci-history.md). Run a scope check and Linux tests on ordinary branches. Collect case evidence, check the browser and build distributions on full reviews. Only a new stable `vX.Y.Z` tag matching the package version can request a macOS runner, after Linux, Windows and review succeed. Require a fresh passing macOS suite on that revision before publication. Do not publish automatically.

Use `macos-15-intel` for the required Python 3.12 suite. It verifies macOS on x86_64, not native Apple Silicon. If ARM64 becomes a requirement, verify it in a separate environment rather than inferring compatibility from Intel results.

## Alternatives
Ignoring a platform failure hides regressions. A separate default-branch or scheduled run still consumes scarce capacity. An older green compatibility result need not cover the release revision.

## Consequences
The fast path cannot revalidate an incident. A current board is not release approval. macOS-specific regressions may surface only at release time. If a runner is unavailable, withhold publication and rerun the original tag workflow without moving the tag.

## Revisit when
Platform-specific regressions routinely reach the default branch, or teams start treating lightweight checks as complete evidence.
