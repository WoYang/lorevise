---
id: DK-03
status: accepted
level: L3
area: Distribution
date: 2026-12-28
owner: Release maintainers
risk: critical
tags: [distribution, privacy, review]
depends_on: [DK-02]
targets:
  release:
    state: located
    sources: [tools/release.py, public-files.txt]
    tests: [tests/test_release.py]
invariants:
  - id: allowlisted-source
    description: Rebuild the same source bundle from the reviewed file list.
    tests:
      release: ['tests.test_release::test_bundle_is_reproducible_and_allowlisted']
  - id: explicit-approval
    description: Stop before publication on a failed approval check.
    tests:
      release: ['tests.test_release::test_failed_review_stops_before_build_or_publication']
---
# Publish only an explicitly reviewed source tree

## Context
Local workspaces can contain generated boards, test outputs and unrelated files. None belongs in a public repository by default.

## Decision
Build an allowlisted archive, verify a clean copy, and require explicit approval of its digest before creating a new public repository. Prepare the first commit in a separate directory with no inherited history.

## Alternatives
Copying a working tree with an exclusion list publishes new file types by default. Reusing a checkout also carries its history and configuration.

## Assumptions
Maintainers inspect the exact staged files and confirm redistribution rights. Pattern checks can miss private material.

## Revisit when
Maintainers need a tagged release from an existing public repository. The bootstrap command is not an update mechanism.

## Consequences
Every new public file requires a manifest entry. A changed archive requires a new review.
