---
id: DK-06
status: accepted
level: L3
area: Reading
date: 2026-12-29
owner: Board maintainers
tags: [evidence, layout]
depends_on: [DK-04, DK-05]
targets:
  board:
    state: located
    sources: [src/lorevise/assets/board.css, src/lorevise/assets/board.js, src/lorevise/assets/views.css, src/lorevise/assets/views.js]
    tests: [tools/browser_smoke.py]
invariants:
  - id: comparison-space
    description: Leave room to compare multiple rows on desktop displays.
    tests:
      board: [check_density, check_layout]
---
# Give comparison rows priority over optional details

## Context
Desktop reviewers compare decisions while sharing the screen with an editor. A bottom dock and a preview below a wide matrix take height away from the rows being compared. Expanding every path and excerpt has the same cost on long lists.

## Decision
Keep the desktop layout in split windows. Place the compact dock to the left of the workbench, outside its scrolling area. Keep the list beside the reader and the targets in table columns. Resizing must not reopen a view or reset its filters, selection or reading tab. Use extra reader width for parallel evidence cards and note references.

Use a side preview where the target columns have room. Keep the preview below the matrix when columns compete for width. Show extra metadata in rows only when all filtered records still fit. Keep the decision, risk and target states available in compact rows, with complete paths in the preview.

## Alternatives
Overlaying navigation on the last row can hide a focused cell. Always showing excerpts reduces the number of visible decisions. Always hiding them leaves reviewers opening each record even when the full list and excerpts would fit together.

## Revisit when
Larger catalogs require virtualized rows or reviewers need to compare evidence from several records at once.
