---
id: LV-03
status: proposed
area: Adoption
owner: Core maintainers
risk: high
depends_on: [DK-01, DK-09, DK-13]
targets:
  core:
    state: located
    sources: [src/lorevise/adr.py, src/lorevise/parse.py, src/lorevise/model.py, src/lorevise/catalog.py, src/lorevise/workspace.py, src/lorevise/review.py, src/lorevise/cli.py]
    tests: [tests/test_adr.py, tests/test_changes.py]
    cases:
      - tests.test_adr::test_preflight_is_read_only_and_does_not_assume_aliases
      - tests.test_adr::test_metadata_links_without_rewriting_the_adr
      - tests.test_adr::test_only_explicit_sections_become_decisions
      - tests.test_changes::test_adr_metadata_review_respects_git_snapshots
  board:
    state: located
    sources: [src/lorevise/assets/board.js, src/lorevise/assets/views.js]
    tests: [tools/browser_smoke.py]
    cases: [check_adr]
---
# Preserve the original decision when mapping an archive

## Context
A team may already link to its own Markdown documents from specs, reviews and tests. Requiring a second copy of each decision creates two competing histories. Headings, status values and numbering conventions vary by archive.

## Decision
Inspect without writing. Match explicitly declared states and exact heading aliases. Keep ambiguous records out of active constraints. Allow a separate, reviewable binding for identity and scope, not for approval or a replacement decision. Compare both paths in the selected snapshot. Verification prose is not a test observation.

## Alternatives
A translated copy can drift from the original. Substring matching cannot distinguish a past approval from a current rule. Using only a numeric prefix conflates independently authored records.

## Revisit when
An authorized archive requires a new declaration syntax or field validation cannot identify contradictory mappings without reading prose.
