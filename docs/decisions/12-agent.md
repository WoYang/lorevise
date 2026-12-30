---
id: DK-12
status: accepted
level: L3
owner: Core maintainers
area: Review
risk: high
depends_on: [DK-09, DK-11]
targets:
  core:
    state: located
    sources: [src/lorevise/agent.py, src/lorevise/proposal.py, skills/lorevise-review/SKILL.md]
    tests: [tests/test_agent.py]
invariants:
  - id: independent-assessment
    description: Leave the reviewer's assessment empty and separate history from constraints.
    tests:
      core: ['tests.test_agent::test_handoff_keeps_assessment_empty_and_history_separate']
  - id: proposal-only
    description: Drafting does not approve a decision.
    tests:
      core: ['tests.test_agent::test_draft_only_returns_a_proposal']
---
# Keep handoffs scoped, explicit and non-authoritative

## Decision
After independent assessment an authorized reviewer can request relevant accepted constraints and a verification checklist. Inactive records are references only. Leave conclusions unanswered; a candidate draft has no approval or persistence by default.

## Alternatives
Sending the whole history first encourages anchoring and discloses unrelated records. Inferring the reason for a change can turn a plausible guess into institutional memory.

## Revisit when
A handoff changes the review order, disclosed material or approval authority.
