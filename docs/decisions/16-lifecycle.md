---
id: LV-02
status: proposed
area: Reading
owner: Board maintainers
risk: high
tags: [citations, reassessment, lifecycle]
depends_on: [DK-02, DK-04, DK-12, DK-13]
targets:
  core:
    state: located
    sources: [src/lorevise/model.py, src/lorevise/parse.py, src/lorevise/catalog.py, src/lorevise/adoption.py, src/lorevise/proposal.py, src/lorevise/cli.py]
    tests: [tests/test_adoption.py, tests/test_cli.py]
    cases:
      - tests.test_adoption::test_request_and_successor_leave_original_untouched
      - tests.test_adoption::test_reassessment_cannot_become_a_constraint_or_replacement
      - tests.test_cli::test_source_snapshot_requires_explicit_consent
  board:
    state: located
    sources: [src/lorevise/assets/board.html, src/lorevise/assets/board.js, src/lorevise/assets/board.css, src/lorevise/assets/citations.js, src/lorevise/assets/drafts.js, src/lorevise/assets/views.js, src/lorevise/assets/views.css, src/lorevise/cli.py]
    tests: [tools/browser_smoke.py]
    cases: [check_references, check_drafts, check_lifecycle, check_layout, check_offline]
---
# Keep the decision record at the center of review

## Context
A developer can identify a rule without knowing how to cite it, question its assumptions or propose a successor. A question about that rule should not change which constraints apply to everyone else.

## Decision
Follow one record across seven views. Export only explicitly selected references and keep historical material separate from accepted intent. Record a reassessment as a separate question, not a dependency or a replacement. Draft successors without copying prior results. The offline reader never writes to the checkout or grants approval.

## Alternatives
A work queue organizes short-lived assignments rather than durable reasoning. Editing accepted notes in place loses the original rationale. Sharing the complete board discloses unrelated history and can bias independent reviewers.

## Assumptions
Humans inspect the current code, contract and counterexamples independently. They review the exact material being shared and control changes to the Markdown sources.

## Revisit when
An authorized trial shows that reviewers lose track of open questions, mistake drafts for approved rules or cannot reconstruct why a successor was adopted.
