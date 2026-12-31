---
id: LV-13
status: proposed
level: L3
area: Adoption
owner: Core maintainers
risk: normal
depends_on: [LV-12]
targets:
  core:
    state: located
    sources: [src/lorevise/cli.py, src/lorevise/onboarding.py, src/lorevise/adoption.py, skills/lorevise-setup/SKILL.md]
    tests: [tests/test_onboarding.py]
invariants:
  - id: replay
    description: Revisit local choices without rewriting shared configuration or recording a personal preference.
    tests:
      core: ['tests.test_onboarding::test_guided_reopens_existing_config_without_rewriting', 'tests.test_onboarding::test_guided_never_falls_back_to_unattended_writes']
  - id: blocked-setup
    description: Offer choices before reading decisions but withhold all setup writes and final confirmation on errors.
    tests:
      core: ['tests.test_onboarding::test_choices_precede_adr_errors_without_write_prompt', 'tests.test_onboarding::test_guided_broken_config_and_error_preview']
  - id: caller-handoff
    description: Explain skipped prompts and require a separate human decision without changing script write semantics.
    tests:
      core: ['tests.test_onboarding::test_preview_explains_skipped_guide_without_inferring_consent', 'tests.test_onboarding::test_agent_preview_is_not_an_apply']
---
# Separate project configuration from a person's setup choices

## Context
Someone joining an existing project can inherit `lorevise.yml` without seeing the first-run explanation in [LV-12](26-guided-setup.md). An agent often has no terminal. A read-only preview or an ADR error can also hide the questions. None of these conditions answers whether the person wants a board, review instructions or CI drafts.

## Decision
Keep first-run defaults and add an explicit terminal replay. Ask about usage and drafts before reading the decision catalog. Validate sources and destinations before confirming any writes. Treat the review option as instructions, not a new operating mode. A preview exposes the configuration state at entry, skipped prompts and blockers. The [optional setup procedure](../../skills/lorevise-setup/SKILL.md) asks in conversation and confirms an exact plan. No personal state is stored.

## Alternatives
Requiring prompts on every run breaks unattended scripts. A shared consent bit answers for the wrong person. Continuing after an invalid decision could hide a broken obligation. Automatic agent integration would change how developers work without a separate decision.

## Consequences
The CLI cannot enforce a third-party caller's conversation. Existing scripts may write without a terminal; agents must start with `--preview --json`. Maintain the preview contract and the conversational procedure together. A successful setup is not evidence of a successful review or a live pipeline. [LV-14](28-task-review.md) extends the usage choice with portable task skills, not persistent authorization.

## Revisit when
People still mistake a preview for approval, or an authorized automation needs a verifiable binding between the reviewed plan and the files it creates.
