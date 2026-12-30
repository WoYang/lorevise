---
id: DK-04
status: accepted
level: L3
area: Reading
date: 2026-12-28
owner: Board maintainers
tags: [review, evidence, navigation]
depends_on: [DK-02]
targets:
  board:
    state: located
    sources: [src/lorevise/assets/views.js, src/lorevise/assets/views.css, src/lorevise/assets/board.js]
    tests: [tools/browser_smoke.py]
invariants:
  - id: scoped-reading
    description: Keep the current decision and filter scope visible while changing views.
    tests:
      board: [check_reviews, check_filters, check_edge_cases]
---
# Use different reading layouts over one offline snapshot

## Context
Looking for missing evidence, tracing a replacement and reading a discarded option require different comparisons. A single status color hides the difference between a test reference and a recorded outcome.

## Decision
Keep one catalog, navigation model and reader. Project observations into a target matrix, findings into a review queue, explicit references into a local map and note sections into comparisons. Keep missing evidence and unresolved links visible. Use only recorded text and status; never infer deployment or code behavior from a layout.

## Alternatives
A combined health score would imply an unsupported ranking of unrelated gaps. A global graph would obscure individual edges, particularly where a proposal references a current decision.

## Revisit when
Reviewers need to compare different snapshots or navigate catalogs too large to render locally.
