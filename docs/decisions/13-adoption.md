---
id: DK-13
status: accepted
level: L3
area: Adoption
owner: Core maintainers
depends_on: [DK-12]
targets:
  core:
    state: located
    sources: [src/lorevise/adoption.py, src/lorevise/cli.py, src/lorevise/proposal.py]
    tests: [tests/test_adoption.py]
invariants:
  - id: preserve-existing-records
    description: Reading ADRs and creating a proposal must leave existing records unchanged.
    tests:
      core: ['tests.test_adoption::test_adopt_existing_adr_and_remove_without_rewriting_it']
  - id: draft-only
    description: Every generated level starts proposed and can be previewed without persistence.
    tests:
      core: ['tests.test_adoption::test_three_levels_are_safe_by_default']
---
# Opt into scope and validation without migrating an entire archive

## Decision
Create proposals only in an explicitly configured native directory. Keep existing ADRs readable in place. Require scope for L2 and a case or report mapping for L3. L1 carries no claim about the implementation.

## Alternatives
Rewriting every ADR couples adoption to a bulk migration. Requiring a passing test for every rationale invites low-value links and makes valuable historical context too expensive to preserve.

## Revisit when
An authorized field pilot shows recurring friction or missing evidence obscured by the selected levels.
