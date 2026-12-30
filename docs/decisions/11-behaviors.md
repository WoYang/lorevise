---
id: DK-11
status: accepted
level: L3
owner: Core maintainers
area: Evidence
risk: high
depends_on: [DK-10]
targets:
  core:
    state: located
    sources: [src/lorevise/parse.py, src/lorevise/evidence.py, src/lorevise/model.py]
    tests: [tests/test_behaviors.py]
invariants:
  - id: independent-cases
    description: A failing case does not mark an unrelated behavior as failed.
    tests:
      core: ['tests.test_behaviors::test_behavior_matrix_separates_mixed_outcomes']
  - id: no-inferred-coverage
    description: An applicable target without mapped cases has an explicit gap.
    tests:
      core: ['tests.test_behaviors::test_unmapped_is_not_coverage']
---
# Compare the same behavior across declared targets

## Decision
Bind each invariant to exact case IDs for each applicable target. Surface uncovered behaviors and describe differences in reported outcomes, not equivalence of production behavior.

## Alternatives
A single worst-case status for the whole target hides different combinations of passing and failing behaviors. Requiring a bespoke assertion language duplicates the project's test framework.

## Revisit when
Teams need to compare behavior across different target sets or case identifiers.
