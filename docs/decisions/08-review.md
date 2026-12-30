---
id: DK-08
status: accepted
level: L3
owner: Core maintainers
area: Review
risk: high
depends_on: [DK-01]
targets:
  core:
    state: located
    sources: [src/lorevise/catalog.py, src/lorevise/model.py, src/lorevise/review.py]
    tests: [tests/test_review.py]
invariants:
  - id: visible-on-drift
    description: Input drift does not withdraw accepted constraints from review.
    tests:
      core: ['tests.test_review::test_newline_does_not_hide_an_accepted_constraint']
  - id: failure-priority
    description: Bound failures receive review priority.
    tests:
      core: ['tests.test_review::test_matching_failed_report_gets_review_priority']
---
# Keep accepted constraints visible during review

## Decision
Use the effective decision state for review eligibility. Use findings and declared risk for ordering, not as evidence that a decision has been withdrawn. Keep conservative reference lookup separate.

## Alternatives
Reusing the default search hides a constraint just when a bound test reports a failure. Injecting all historical notes also presents rejected drafts as current advice.

## Revisit when
Review outcomes show a priority rule systematically hides a serious issue.
