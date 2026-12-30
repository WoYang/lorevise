---
id: DK-07
status: accepted
level: L3
area: Reading
date: 2026-12-29
owner: Board maintainers
tags: [layout, accessibility]
depends_on: [DK-06]
targets:
  board:
    state: located
    sources: [src/lorevise/assets/splitters.js, src/lorevise/assets/board.js, src/lorevise/assets/views.js, src/lorevise/assets/board.css, src/lorevise/assets/views.css]
    tests: [tools/browser_smoke.py]
invariants:
  - id: independent-widths
    description: Resizing adjacent panes preserves access to their contents.
    tests:
      board: [check_widths, check_layout]
---
# Let readers adjust neighboring columns independently

## Context
A reviewer scanning long titles needs a wider list. The same reviewer checking a decision may need that space for the text or a test path. One fixed split cannot serve both tasks, and a single global preference would also change unrelated comparisons.

## Decision
Start with the desktop layout from DK-06. Offer a keyboard-focusable divider between adjacent visible columns. Moving it changes only its two neighbors. Keep each usable at its minimum width and leave room for a target beside the pinned matrix column. Allow the reader to cancel a drag or reset just one column group.

Store numeric proportions by view, column group and visible column count in the browser. Do not include project or decision identifiers. Use memory when browser storage is unavailable. Adapt the proportions to the available width without replacing them when the window shrinks. Reading preferences never modify notes, evidence or exports.

## Alternatives
Fixed pixel widths do not adapt to split windows. A settings panel separates each adjustment from the content it affects. Writing personal layout choices into the project would make one reviewer's changes affect everyone who opens a new snapshot.

## Revisit when
Reviewers need separate layouts for projects using the same browser storage, or a comparison must support moving or hiding individual columns.
