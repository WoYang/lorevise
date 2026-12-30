---
id: LV-10
status: proposed
level: L3
area: Adoption
owner: Core maintainers
risk: normal
depends_on: [DK-13, LV-04]
targets:
  core:
    state: located
    sources: [src/lorevise/adoption.py, src/lorevise/cli.py]
    tests: [tests/test_adoption.py]
invariants:
  - id: opt-in-sources
    description: Preview without writes, do not infer approval or fabricate notes, and preserve existing sources.
    tests:
      core: ['tests.test_adoption::test_setup_preview_and_repeat_without_fake_decisions', 'tests.test_adoption::test_setup_requires_explicit_archive_and_preserves_original', 'tests.test_adoption::test_setup_reuses_only_the_project_config']
  - id: portable-workspace
    description: A clean checkout can load the empty source without tracking the local board.
    tests:
      core: ['tests.test_adoption::test_setup_fresh_checkout_keeps_notes_but_not_private_board']
  - id: refuse-partial-setup
    description: Check inputs and output paths before writing; unwind new files on ordinary write failures.
    tests:
      core: ['tests.test_adoption::test_setup_invalid_archive_or_target_is_read_only', 'tests.test_adoption::test_setup_rolls_back_its_own_files_on_write_error', 'tests.test_adoption::test_setup_previews_reject_unsafe_destinations']
---
# Make local setup repeatable without adopting a team policy

## Context
An example proposal is useful in a sandbox but looks like real project history in a shared repository. An empty directory alone disappears from a Git checkout. A repository may already own ADRs, ignore patterns, CI jobs and review instructions.

## Decision
Offer one explicit, previewable action for a trusted project. Reuse a single existing configuration or plan a minimal workspace, run the same diagnostics and generate the offline board. Keep the empty notes directory portable with a marker. Read an unconfigured archive only when selected. Do not infer status, install hooks, configure CI, inject context or publish artifacts.

## Alternatives
Changing `init` would break the tutorial and scripts using the example. Importing every Markdown file would mix unrelated documents with decisions. Updating the project's ignore file or pipeline without review would turn local setup into a team policy change.

## Consequences
The team reviews the configuration and records in Git. Generated output stays local. An existing different board requires a deliberate refresh. A fresh, empty workspace reports a warning until a real record exists; setup alone establishes neither adoption nor verification.

## Revisit when
Field trials show that teams cannot onboard without a custom wrapper, or that review, privacy or clean-checkout costs exceed the convenience of the shortcut.
