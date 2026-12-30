---
id: DK-14
status: proposed
owner: Core maintainers
area: Review
depends_on: [DK-09, DK-12]
targets:
  core:
    state: located
    sources: [src/lorevise/changes.py, src/lorevise/review.py, src/lorevise/agent.py, src/lorevise/cli.py]
    tests: [tests/test_changes.py, tests/test_agent.py, tests/test_evidence.py]
    cases: ['tests.test_changes::test_review_tiers_keep_shortest_path_and_full_graph', 'tests.test_agent::test_focused_handoff_preserves_risk_and_expands_on_request', 'tests.test_evidence::test_distant_failure_is_required_in_focused_handoff']
---
# Separate graph reachability from review obligations

## Context
A change to a shared catalog can reach both evidence handling and the board's column widths. Both are reachable, but they need not generate the same review workload.

## Decision
Keep the complete graph. Expand direct accepted matches, declared high or critical risks, errors and reported failures at any distance. Recommend other immediate neighbors and records with warnings. Leave more distant records as references. Use a distinct focused handoff schema so consumers can explicitly request the full checklist.

## Alternatives
A fixed result limit can hide a failure. Truncating the traversal loses distant risks. Expanding every reachable target gives incidental layout choices the same attention as directly changed behavior.

## Revisit when
Independent reviews find missed constraints among deferred records, or indirect checks still dominate routine changes.
