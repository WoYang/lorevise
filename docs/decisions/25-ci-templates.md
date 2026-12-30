---
id: LV-11
status: proposed
level: L3
area: Adoption
owner: Core maintainers
risk: high
depends_on: [LV-07, LV-10]
targets:
  core:
    state: located
    sources: [src/lorevise/adoption.py, src/lorevise/cli.py, src/lorevise/templates/github.yml.in, src/lorevise/templates/gitlab.yml.in, src/lorevise/templates/review.sh]
    tests: [tests/test_ci_templates.py]
invariants:
  - id: draft-only
    description: Preview complete jobs and write only local drafts, preserving project pipelines and refusing conflicts.
    tests:
      core: ['tests.test_ci_templates::test_ci_drafts_are_local_repeatable_and_opt_in', 'tests.test_ci_templates::test_ci_draft_conflict_blocks_entire_setup', 'tests.test_ci_templates::test_ci_drafts_reject_linked_directory']
  - id: advisory-scope
    description: Use the checked-out revision and one comparison base, preserve findings and never substitute a snapshot for missing change scope.
    tests:
      core: ['tests.test_ci_templates::test_ci_starters_are_advisory_and_read_only', 'tests.test_ci_templates::test_ci_review_uses_the_checkout_and_rejects_missing_scope[github]', 'tests.test_ci_templates::test_ci_review_uses_the_checkout_and_rejects_missing_scope[gitlab]']
---
# Separate drafting a CI check from granting it authority

## Context
A maintainer wants to know whether a change removed a decision's coverage. Local setup cannot decide which runner, branch policy or audience the team authorizes. A project-specific test adapter makes those choices too early for a first review.

## Decision
Extend [local setup](24-project-setup.md) with explicit, repeatable provider choices. Generate reviewable drafts outside active workflow paths. Share one pinned, language-independent check across both providers. Keep failures visible in the job while making it advisory. Use the actual checkout and the resolved comparison base; a manual snapshot has no change claim. Print counts rather than exporting records.

## Alternatives
Automatically merging pipeline files risks changing other jobs and trust boundaries. Treating an optional job as successful on errors hides missing coverage. Running a generic test command or collecting prior artifacts would imply a verification contract the team did not choose.

## Consequences
The team must review triggers, runner access, dependency pins, variables and ownership, then apply a draft manually. Full history costs time. A reviewer needs a trusted checkout to inspect details. A summary does not replace [test evidence and history](21-ci-history.md). Removing the job does not remove the decisions.

## Revisit when
Hosted trials show inaccurate comparisons, unaffordable checkout costs, excessive maintenance of pins or a need for an explicitly authorized private report.
