---
id: LV-01
status: proposed
owner: Core maintainers
area: Compatibility
risk: high
depends_on: [DK-09, DK-10, DK-12, DK-13]
targets:
  core:
    state: located
    sources: [src/lorevise/workspace.py, src/lorevise/changes.py, src/lorevise/catalog.py, src/lorevise/evidence.py, src/lorevise/cli.py, src/lorevise/agent.py]
    tests: [tests/test_cli.py, tests/test_changes.py, tests/test_catalog.py, tests/test_evidence.py, tests/test_agent.py]
    cases:
      - tests.test_cli::test_legacy_workspace_requires_unambiguous_selection
      - tests.test_changes::test_config_rename_preserves_both_review_snapshots
      - tests.test_catalog::test_bundled_targets_and_legacy
      - tests.test_evidence::test_legacy_bundles_are_read_only_and_never_mask_a_new_capture
      - tests.test_agent::test_focused_handoff_preserves_risk_and_expands_on_request
---
# Separate product identity from persistent format identifiers

## Context
The package and executable can change without changing the reviewed inputs. Substituting a new name in the format-1 binding would make unchanged reports appear stale.

## Decision
Use Lorevise for discovery, commands and new outputs. Preserve decision IDs, the fingerprint domain and the Agent handoff type. Select one configuration per snapshot. Only read legacy sidecars with the legacy configuration and no new capture or result for that target. Never rewrite historical evidence during a query.

## Alternatives
Writing both directories leaves two plausible sources for one run. Falling back after a damaged report can hide a failure. Automatically rebinding old results would falsely attribute observations to different inputs.

## Revisit when
A new format needs different inputs or existing consumers can no longer interpret the handoff. Require a migration test and an explicit rollback path before changing either contract.
