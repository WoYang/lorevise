---
id: DK-01
status: accepted
level: L3
area: Evidence
date: 2026-12-28
owner: Core maintainers
risk: high
tags: [evidence, drift, search]
targets:
  core:
    state: located
    sources: [src/lorevise/model.py, src/lorevise/catalog.py]
    tests: [tests/test_catalog.py]
invariants:
  - id: no-inferred-success
    description: An existing test is not a passing result.
    tests:
      core: ['tests.test_catalog::test_no_report_is_not_a_pass']
  - id: bound-source
    description: Changing a declared source invalidates the previous report.
    tests:
      core: ['tests.test_catalog::test_report_binding_requires_matching_inputs[source.py]']
---
# Keep intent separate from implementation and test reports

## Context
A decision can be valid even when a change violates it. A test can exist without ever having run.

## Decision
Record intent, declared locations and reported observations on separate axes. Bind a report to the parsed intent, one target and the files it cites. Exclude decisions with stale, unbound, failed or blocked reports and their dependents from default search. Keep them available for explicit review.

## Alternatives
A green check based on file existence hides both untested code and reports about another revision. A repository-wide revision would invalidate unrelated results.

## Assumptions
Authors identify the meaningful inputs. A matching digest does not establish provenance or cover unlisted dependencies.

## Revisit when
Reviewers need to compare several runs per target or validate signed build attestations.

## Consequences
Changes to a referenced file require review even when only whitespace changed. A missing dependency in the record can still hide drift.
