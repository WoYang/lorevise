---
id: LV-09
status: proposed
level: L3
area: Review
owner: Core maintainers
risk: high
depends_on: [DK-12, LV-04]
targets:
  core:
    state: located
    sources: [evaluation/study.py, evaluation/cases.json, evaluation/README.md, skills/lorevise-review/SKILL.md]
    tests: [tests/test_study.py]
invariants:
  - id: separate-studies
    description: Compare human reviews on paired tasks with upkeep included, independently of prompt order.
    tests:
      core: ['tests.test_study::test_field_pairs_do_not_cancel_out_and_cost_includes_upkeep']
  - id: disclosure-order
    description: Hold the candidate and diff constant; give the risk-only arm a question without the decision.
    tests:
      core: ['tests.test_study::test_timing_limits_disclosure_and_uses_the_same_diff', 'tests.test_study::test_timing_uses_only_exposed_cases_for_history_conflicts']
  - id: protect-first-assessment
    description: Preserve the denominator for reversals and reject incomplete scores or changed inputs.
    tests:
      core: ['tests.test_study::test_timing_measures_reversals_only_among_initially_correct_cases', 'tests.test_study::test_study_rejects_incomplete_or_mixed_inputs', 'tests.test_study::test_disclosure_stops_the_entire_study']
---
# Test when to consult history without changing the default workflow

## Context
An earlier decision can explain a failure mode, but its assumptions may no longer hold. Showing the conclusion first can bias an otherwise correct assessment. Waiting until a diff exists can make a wrong design expensive to undo.

## Decision
Keep [independent assessment](12-agent.md) and [model-independent review](18-positioning.md). Test two questions separately: do human reviewers benefit from Lorevise over the same Markdown and reports, and when does historical context help or harm an optional assisted review? Neither study installs hooks, makes model calls or authorizes a change of defaults.

For a requested review, identify current obligations, inspect code and save a falsifiable first assessment. For a reversible edit, prefer reviewing the actual diff. Before an expensive or hard-to-reverse change, ask a narrow question about a boundary input. Consult the relevant approved constraint and evidence with permission. Open historical rationale only if necessary and authorized. If history was already visible, disclose that limitation rather than calling the assessment independent.

## Alternatives
Injecting a short note on every edit still reveals a conclusion before the reviewer has looked at the implementation. Reviewing only after edits can miss a chance to question an irreversible migration. A file match alone cannot distinguish either risk.

## Consequences
The [protocols](../../evaluation/README.md) require independent grading, private answer handling and time to maintain the links. The tests check the instruments, not the benefit. A reversal is a reason to investigate, not proof of causation. An assistant's assessment alone cannot block a merge.

## Revisit when
An independently graded field comparison and a separate timing study are available, or a new miss, harmful recommendation, reversal or disclosure calls for an earlier review. Any rollout needs an explicit team decision.
