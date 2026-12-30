---
id: TRAIL-04
status: rejected
area: Presentation
date: 2025-05-01
owner: Kiosk team
depends_on: [TRAIL-03]
---
# Save already formatted labels in the route cache

## Decision
Do not cache final labels. A change in display units would leave the old unit in saved text.

## Revisit when
The cache key includes a versioned locale and display policy.
