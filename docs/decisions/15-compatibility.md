---
id: LV-01
status: proposed
owner: Core maintainers
area: Workspace
risk: high
depends_on: [DK-09, DK-10, DK-12, DK-13]
targets:
  core:
    state: located
    sources: [src/lorevise/workspace.py, src/lorevise/changes.py, src/lorevise/catalog.py, src/lorevise/evidence.py, src/lorevise/cli.py, src/lorevise/agent.py]
    tests: [tests/test_cli.py, tests/test_changes.py, tests/test_catalog.py, tests/test_evidence.py, tests/test_agent.py]
    cases:
      - tests.test_cli::test_custom_config_requires_explicit_selection
      - tests.test_cli::test_force_rejects_foreign_exports[index-json]
      - tests.test_cli::test_force_rejects_foreign_exports[board-html]
      - tests.test_changes::test_selected_config_applies_to_both_review_snapshots
      - tests.test_catalog::test_bundled_targets_and_adr_archive
      - tests.test_evidence::test_evidence_requires_local_directory_and_own_generator
      - tests.test_agent::test_focused_handoff_preserves_risk_and_expands_on_request
---
# Use one workspace identity for review and evidence

## Context
A checkout can contain multiple project configurations and saved test runs. A review must identify which declarations it compared and which inputs a result covers. Discovering an unrelated file must not silently change either answer.

## Decision
Use `lorevise.yml` by default and the same selected filename in both Git snapshots. Read captured inputs and evidence only from `.lorevise/`. Require the `lorevise` generator on bundles and before replacing exports. Bind inputs under `lorevise/1`. Identify both optional Agent handoff schemas as `lorevise.review-handoff`.

## Alternatives
Searching other directories after a missing or damaged result could hide a failed check. Treating a valid checksum as proof of provenance would trust unrelated artifacts. Automatically refreshing a fingerprint would attribute a result to inputs that were not tested.

## Consequences
Different bindings are stale, not a new test verdict. Review affected evidence and rerun the relevant tests. Consumers must check both the handoff kind and schema. Decision IDs remain independent of the package and evidence formats.

## Revisit when
Teams need multiple independent workspaces in one checkout or a new evidence format changes the declared inputs. Require explicit selection and a way to verify each result independently.
