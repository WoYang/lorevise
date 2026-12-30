---
id: LV-05
status: proposed
area: Review
owner: Core maintainers
risk: high
depends_on: [LV-04, DK-08, DK-10, DK-13]
targets:
  core:
    state: located
    sources: [src/lorevise/audit.py, src/lorevise/lifecycle.py, src/lorevise/rules.py, src/lorevise/cli.py]
    tests: [tests/test_governance.py]
    cases:
      - tests.test_governance::test_transition_is_a_reviewable_patch_not_approval
      - tests.test_governance::test_reassessment_can_close_but_never_be_accepted
      - tests.test_governance::test_audit_distinguishes_drift_from_rule_violations
      - tests.test_governance::test_unmatched_rules_never_pass_and_inactive_rules_do_not_execute
      - tests.test_governance::test_passing_a_rule_is_not_a_test_result
      - tests.test_governance::test_board_embeds_local_tasks_without_git_or_duplicate_findings
      - tests.test_governance::test_board_and_cli_share_rule_outcomes_not_policy_or_source
  board:
    state: located
    sources: [src/lorevise/cli.py, src/lorevise/audit.py, src/lorevise/rules.py, src/lorevise/assets/board.html, src/lorevise/assets/board.js, src/lorevise/assets/views.js, src/lorevise/assets/views.css]
    tests: [tools/browser_smoke.py]
    cases: [check_audit, check_reviews, check_lifecycle, check_layout, check_offline]
---
# Separate team review tasks from approval and test evidence

## Context
A source edit deserves attention but does not demonstrate a violation. A rule aimed at a removed directory can look green without inspecting a single file. Neither signal answers whether a decision should be replaced.

## Decision
Preview a native status change as a patch. Keep approval in human review and compute replacement from the accepted successor. Route proposals, changed sources, existing findings and optional literal checks to named owners. Treat a rule with no eligible files as a coverage error. Never execute note content or turn a clean scan into a test observation.

Keep the decision as the unit of navigation. Export the same audit report the CLI computes. Group tasks under their decisions in Decision health. Show rule outcomes beside accepted intent in Architecture constraints and link exceptions to their tasks without clearing the reader's filters. A skipped rule stays in health, not among active constraints.

## Alternatives
Rewriting both sides of a replacement risks two histories. Executing policy scripts from a checkout would change the trust boundary. Failing every edit conflates a review request with a confirmed defect. A separate audit view would duplicate the path from an affected decision to its evidence.

## Consequences
The queue is rebuilt from current inputs, not a second issue tracker. Text checks can match comments and miss semantic equivalents. A project must run its own architecture tests for semantic checks and review changes to policy independently.

## Revisit when
Field reviews find that manual triage or maintaining selectors costs more than the missed checks it prevents.
