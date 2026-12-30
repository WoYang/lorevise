---
id: DK-05
status: accepted
level: L3
area: Reading
date: 2026-12-29
owner: Board maintainers
tags: [navigation, accessibility, offline]
depends_on: [DK-04]
targets:
  board:
    state: located
    sources: [src/lorevise/assets/board.html, src/lorevise/assets/board.css, src/lorevise/assets/board.js, src/lorevise/assets/views.css]
    tests: [tools/browser_smoke.py]
invariants:
  - id: selection
    description: View selection must work without hover or animation.
    tests:
      board: [check_dock, check_layout]
---
# Keep view selection independent of hover and motion

## Context
A permanent sidebar competes with the reader and the target matrix for width. Icons take less space but are hard to identify on a touch screen. A moving marker alone cannot reliably convey selection.

## Decision
Give the dock and the labeled project menu the same view definitions and selection state. Identify the current view with its heading and `aria-current` in both controls. Keep the dock outside the scrollable workbench so it cannot cover a result or an evidence action. [DK-06](06-density.md) defines its placement.

Move the decorative highlight from its visible position when a selection interrupts an animation. Do not wait for motion to finish before displaying the new view. Skip motion when the system requests it, and place the highlight directly when animation support is absent.

## Alternatives
Hover-only names exclude touch users. Keeping a separate mobile navigation model would duplicate view ordering and risk resetting filters when a reader resizes the window.

## Revisit when
The number of views or their labels no longer fits the smallest supported layout, or reviewers cannot find a view without guessing its icon.
