---
id: DK-10
status: accepted
level: L3
owner: Core maintainers
area: Evidence
risk: critical
depends_on: [DK-01, DK-08]
targets:
  core:
    state: located
    sources: [src/lorevise/evidence.py, src/lorevise/parse.py, src/lorevise/catalog.py]
    tests: [tests/test_evidence.py]
invariants:
  - id: captured-inputs
    description: Reject a missing capture, modified inputs or a different tested revision.
    tests:
      core: ['tests.test_evidence::test_ingest_refuses_missing_capture_stale_inputs_and_wrong_revision']
  - id: missing-result
    description: An absent named result stays unknown.
    tests:
      core: ['tests.test_evidence::test_no_results_never_means_pass']
  - id: fresh-run
    description: A new capture cannot silently inherit results from the same revision.
    tests:
      core: ['tests.test_evidence::test_new_capture_does_not_reuse_same_revision_result']
---
# Separate high-frequency observations from reviewed intent

## Decision
Capture declared inputs before an authorized run, then ingest externally generated case results. Match exact IDs and explicit revisions. Retain sanitized outcomes outside notes. Do not infer results for unmapped cases.

## Alternatives
Refreshing the previous report's fingerprint silently attributes old outcomes to new code. A suite verdict incorrectly attributes one failure to every decision linked to the file.

## Assumptions
The caller supplies an isolated trusted runner, accurate environment and fresh report. Checksums detect drift but do not authenticate runs.

## Revisit when
Report formats, trust boundaries or the inputs bound to a run change.
