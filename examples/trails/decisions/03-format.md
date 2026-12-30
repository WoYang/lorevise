---
id: TRAIL-03
status: accepted
area: Presentation
date: 2025-04-02
owner: Accessibility
risk: normal
depends_on: [TRAIL-02]
targets:
  guide:
    state: located
    sources: [route.py]
    tests: [test_route.py]
  kiosk:
    state: located
    sources: [route.mjs]
    tests: [route.test.mjs]
invariants:
  - id: missing-vs-empty
    description: Only an absent itinerary displays Unknown. A measured empty route displays zero.
    tests:
      guide: ['examples.trails.guide.test_route.RouteTest::test_missing']
      kiosk: ['test::distinguish missing and empty']
---
# Distinguish an unknown length from zero

## Decision
An absent itinerary is labelled “Unknown”. An empty but measured itinerary displays “0 km”.

## Alternatives
Falling back to zero on missing data would make an unmeasured trip look effortless.
