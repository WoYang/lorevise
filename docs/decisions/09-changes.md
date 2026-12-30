---
id: DK-09
status: accepted
level: L3
owner: Core maintainers
area: Review
risk: high
depends_on: [DK-08]
targets:
  core:
    state: located
    sources: [src/lorevise/changes.py, src/lorevise/workspace.py]
    tests: [tests/test_changes.py]
invariants:
  - id: both-snapshots
    description: Review renamed and deleted paths against the selected Git snapshots.
    tests:
      core: ['tests.test_changes::test_rename_reads_index_and_old_links_not_dirty_notes', 'tests.test_changes::test_base_keeps_deleted_note_and_uses_head']
---
# Match the declared paths on both sides of a change

## Decision
Read the selected index or commit directly. Include old names, removed records and explicitly declared downstream relations. Report unlinked paths, not a safety verdict.

## Alternatives
Looking up only the new path misses deleted links. Looking at the working directory during staged review can accidentally incorporate an unrelated edit or a different test result.

## Revisit when
The comparison base or the meaning of the tested tree changes.
