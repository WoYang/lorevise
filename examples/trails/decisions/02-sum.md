---
id: TRAIL-02
status: accepted
area: Measurement
date: 2025-03-09
owner: Route planning
risk: high
tags: [distance, units, rounding, 距离]
supersedes: [TRAIL-01]
targets:
  guide:
    state: located
    sources: [route.py]
    tests: [test_route.py]
    evidence:
      result: passed
      report: result.txt
      environment: CPython 3.12 / example unit tests
      observed: 2026-12-28
      fingerprint: 723ed0da19ab19a9dae0e90ab7077de0b5e5f72bba1e80fdb97ca8bcd4b501f5
  kiosk:
    state: located
    sources: [route.mjs]
    tests: [route.test.mjs]
    cases: ['test::round the total, with halves upwards']
---
# Round once, after adding the full route

## Context
A guidebook and a kiosk should agree on routes assembled from several short legs.

## Decision
Add non-negative integer metres before rounding to the nearest kilometre. At exactly 500 metres, round up.

## Alternatives
Round each leg separately. Two 450 m legs would then display 0 km instead of 1 km.

## Assumptions
Route imports are validated in metres. Totals fit the supported integer range.

## Revisit when
The display needs fractional kilometres or a different unit system.
