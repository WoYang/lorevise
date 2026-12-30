---
id: LV-04
status: accepted
level: L1
area: Product
date: 2026-12-30
owner: Core maintainers
tags: [design-intent, evolution, evidence]
depends_on: [DK-01]
---
# Help software teams manage and verify engineering decisions independently of AI

## Context
Code can reveal that a team rounds a route's total distance. It cannot tell us whether the team considered rounding each leg, which counterexample ruled that out or who later approved a change. A more capable model can suggest a plausible explanation without knowing what the team actually decided.

## Decision
Keep the decision record at the center of Lorevise. A team must be able to recover the original design intent, trace revisions and replacements, and compare the current implementation with evidence from the relevant tests. These tasks must remain possible without an AI model.

## Alternatives
Optimizing primarily for faster agent onboarding makes the product depend on what a model cannot do today. Plain Markdown ADRs are a valid alternative when a team can already trace changes and check evidence at lower cost.

## Consequences
Agent handoffs are optional. As in DK-01, distinguish what the team intended, what the code does and what a test report covers. Reviewers decide whether the evidence is sufficient. Evaluate the benefit over plain ADRs without AI, including the cost of maintaining links and reviewing alerts.

## Revisit when
Independent team reviews find that maintaining these links costs more than it saves, or that reviewers miss defects they would have caught with plain ADRs.
