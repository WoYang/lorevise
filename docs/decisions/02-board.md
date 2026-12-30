---
id: DK-02
status: accepted
level: L3
area: Reading
date: 2026-12-28
owner: Board maintainers
tags: [offline, privacy, html]
depends_on: [DK-01]
targets:
  core:
    state: located
    sources: [src/lorevise/cli.py]
    tests: [tests/test_cli.py]
  board:
    state: located
    sources: [src/lorevise/assets/board.html, src/lorevise/assets/board.css, src/lorevise/assets/board.js]
    tests: [tools/browser_smoke.py]
invariants:
  - id: passive-snapshot
    description: Treat notes as data and allow the exported board to be read offline.
    tests:
      core: ['tests.test_cli::test_no_board_injection_or_implicit_overwrite']
      board: [check_offline, check_reader, check_edge_cases]
---
# Ship a self-contained, read-only board

## Context
Reviewers need a common view without a service account or a running server. Notes can contain arbitrary text, including HTML.

## Decision
Embed one JSON snapshot and local assets in HTML. Insert note content as text, never as markup. Keep evidence labels visible and offer a JSON export for readers without JavaScript.

## Alternatives
Remote assets complicate offline reading. A live server introduces an access-control boundary that is not necessary for local review.

## Assumptions
Recipients may read all indexed notes. Filtering the board does not redact its embedded data.

## Revisit when
The whole catalog becomes too large to distribute safely as one file.

## Consequences
The board cannot detect subsequent edits. Regenerate it before each review.
