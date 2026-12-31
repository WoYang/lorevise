---
id: LV-12
status: proposed
level: L3
area: Adoption
owner: Core maintainers
risk: normal
depends_on: [LV-10, LV-11]
targets:
  core:
    state: located
    sources: [src/lorevise/adoption.py, src/lorevise/cli.py, src/lorevise/onboarding.py]
    tests: [tests/test_onboarding.py]
invariants:
  - id: visible-choice
    description: Explain on-demand review, default to no CI and show the exact files before asking for permission to write.
    tests:
      core: ['tests.test_onboarding::test_first_setup_explains_opt_in_and_defaults_to_local', 'tests.test_onboarding::test_guided_setup_shows_exact_plan_before_confirming']
  - id: drafts-only
    description: Selecting a provider prepares a local draft only, never a live pipeline.
    tests:
      core: ['tests.test_onboarding::test_guided_provider_is_only_a_draft[2-github]', 'tests.test_onboarding::test_guided_provider_is_only_a_draft[3-gitlab]']
  - id: no-implicit-write
    description: A refusal, interrupted prompt or preflight conflict leaves the workspace unchanged.
    tests:
      core: ['tests.test_onboarding::test_setup_cancellation_never_writes', 'tests.test_onboarding::test_guided_setup_preflights_before_confirmation']
  - id: automation
    description: Explicit automation, preview, selected providers and redirected input or output never wait for a prompt.
    tests:
      core: ['tests.test_onboarding::test_setup_automation_never_prompts']
---
# Ask before first local setup, not before every edit

## Context
A maintainer needs to know whether trying the board changes how people or agents work. Decisions can be outdated. Seeing a prior answer before looking at the code can bias a review. The [review timing study](23-review-timing.md) is a proposal, not evidence that automatic reminders help.

## Decision
For a new workspace in an interactive terminal, explain on-demand use first. Offer [local CI drafts](25-ci-templates.md) separately, with no provider selected by default. Show the proposed configuration and preflighted file list. Require a positive final answer before any writes. Reuse the [same setup plan](24-project-setup.md) for automation, without prompting. Store no consent flag or user identity.

## Alternatives
Silent setup hides the scope of the change. Repeated prompts block scripts and distract returning maintainers. A switch for automatic agent context or CI activation would suggest a capability and trust decision that local setup does not provide.

## Consequences
Automatic prompts are limited to first use. A maintainer can decline and leave no files behind, or request a draft later with `setup --ci`. Neither choice enables a workflow or changes how decisions become effective. [LV-13](27-replayable-setup.md) adds explicit replay and a handoff for callers without a terminal.

## Revisit when
Observed onboarding failures show unclear consent, accidental writes or prompts in scripts. Evaluate any proposal for ongoing automation independently of the setup experience.
