---
id: LV-06
status: proposed
level: L3
area: Evidence
owner: Core maintainers
risk: high
depends_on: [DK-09, DK-10, DK-11, LV-04]
targets:
  core:
    state: located
    sources: [src/lorevise/changes.py, src/lorevise/audit.py, src/lorevise/verification.py, src/lorevise/rules.py, src/lorevise/cli.py, tools/ci_review.py, .github/workflows/ci.yml, rules.yml]
    tests: [tests/test_verification.py]
    cases:
      - tests.test_verification::test_self_contracts_cover_every_accepted_target
      - tests.test_verification::test_removed_case_cannot_clear_a_failure
      - tests.test_verification::test_behavior_scope_cannot_be_hidden_by_a_target_case
      - tests.test_verification::test_lost_rule_input_does_not_count_as_revalidation
      - tests.test_verification::test_obligation_must_be_retested_and_can_reopen
      - tests.test_verification::test_exception_expires_without_turning_failure_into_pass
      - tests.test_verification::test_ci_aggregates_without_masking_failures[partial]
  board:
    state: located
    sources: [src/lorevise/assets/board.js, src/lorevise/assets/views.js, src/lorevise/assets/views.css]
    tests: [tools/browser_smoke.py]
    cases: [check_verification]
---
# Keep the verification obligation visible across revisions

## Context
A team can fix a failing check, change its meaning, or remove its mapping. A clean queue in the new revision does not distinguish these outcomes. A legacy record can still link a test file after losing its last case.

## Decision
Compare accepted obligations on both sides of a change. Report losses independently of today's test outcomes. Use versioned audit reports to follow an individual case, manual report or rule. Require a positive observation under the same contract to report revalidation. Keep a reviewer's explanation, a temporary exception and the actual result separate. Leave approval and retention with the team.

## Alternatives
Failing every source edit turns impact analysis into a verdict. Treating a disappearing problem as fixed rewards deleting the check. A central ticket database would duplicate existing review systems and make offline review harder.

## Consequences
An equivalent replacement, a valid retirement or a changed set of rule inputs can require human review. The caller must supply trusted reports in order. A new snapshot does not retroactively prove an unobserved version. No check result approves this proposal.

## Revisit when
Reviews find that identity changes, false alarms or maintaining snapshots obscure real regressions. Measure the cost against the same Markdown and CI results without the tool.
