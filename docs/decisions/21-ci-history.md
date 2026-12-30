---
id: LV-07
status: proposed
level: L3
area: Evidence
owner: Core maintainers
risk: high
depends_on: [DK-02, DK-10, LV-04, LV-06]
targets:
  core:
    state: located
    sources: [.github/workflows/ci.yml, examples/github-actions/ci.yml, tools/ci_history.py, tools/ci_review.py, src/lorevise/verification.py, src/lorevise/audit.py]
    tests: [tests/test_ci.py, tests/test_verification.py]
  board:
    state: located
    sources: [src/lorevise/cli.py, src/lorevise/assets/board.js, src/lorevise/assets/board.css, src/lorevise/assets/views.js]
    tests: [tools/browser_smoke.py]
invariants:
  - id: trusted-history
    description: Only compare an exact trusted push, including a failed observation, never an arbitrary preview.
    tests:
      core: ['tests.test_ci::test_history_uses_failures_and_the_exact_attempt', 'tests.test_ci::test_history_rejects_untrusted_runs[event-pull_request]', 'tests.test_ci::test_history_rejects_ambiguous_or_damaged_archives[digest]', 'tests.test_ci::test_ci_uses_default_branch_merge_base_not_feature_history']
  - id: observable-retest
    description: Keep a failed run visible and require a comparable positive result for recovery.
    tests:
      core: ['tests.test_ci::test_ci_replays_verified_observations_and_keeps_failures', 'tests.test_verification::test_ci_distinguishes_incidents_from_repeated_samples']
  - id: separate-publication
    description: Label a snapshot with its tested revision and withhold publication rights from test jobs.
    tests:
      core: ['tests.test_ci::test_ci_protects_history_and_pages', 'tests.test_ci::test_ci_without_audit_never_offers_old_preview']
      board: [check_verification]
---
# Compare trusted observations without making a dashboard authoritative

## Context
Looking up prior reports by hand is easy to skip. Selecting the last successful build erases the very failure a reviewer wants to follow. A branch preview or an old green page can also look like a current result.

## Decision
Keep history retrieval in a read-only CI adapter, outside the offline CLI. Compare the exact trusted predecessor and carry a bounded window of observations, including failures. Publish a review summary and one revision-stamped board. Limit deployment to an explicitly enabled public default branch, separately from tests. Never adopt a proposal or grant an exception in CI.

## Alternatives
Saving generated HTML in Git couples review to a derived file. A global latest-artifact lookup mixes unrelated branches. A mandatory hosted database adds another authority over decisions and evidence.

## Consequences
The first run establishes a baseline. A missing expected artifact makes the comparison incomplete; do not silently substitute an older success. Retention and review of the branch, workflow and publishing environment are part of operating this adapter. A window is not a permanent incident log.

## Revisit when
The retention horizon hides material incidents, teams cannot protect their publishing environment, or review time and false alarms exceed the benefit over inspecting CI reports directly.
