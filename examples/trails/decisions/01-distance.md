---
id: TRAIL-01
status: accepted
area: Measurement
date: 2025-01-10
owner: Guide editors
tags: [distance, units, history]
---
# Round distances when importing a route

## Context
The original guide printed only whole kilometres.

## Decision
Store each imported distance as a rounded kilometre count.

## Consequences
Two short sections can display zero even if the total is more than half a kilometre.

## Revisit when
An itinerary combines multiple sections.
