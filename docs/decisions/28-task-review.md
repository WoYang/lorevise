---
id: LV-14
status: proposed
level: L3
area: Review
owner: Core maintainers
risk: high
depends_on: [LV-04, LV-09, LV-13, DK-12]
targets:
  core:
    state: located
    sources:
      - src/lorevise/adoption.py
      - src/lorevise/cli.py
      - src/lorevise/onboarding.py
      - src/lorevise/templates/lorevise-on-demand/SKILL.md
      - src/lorevise/templates/lorevise-proactive/SKILL.md
      - skills/lorevise-setup/SKILL.md
    tests: [tests/test_onboarding.py]
invariants:
  - id: manual-commit
    description: Offer proactive worktree review without a hook, commit gate or automatically executed pre-commit check.
    tests:
      core: ['tests.test_onboarding::test_proactive_guide_separates_agent_work_from_manual_commit_checks']
  - id: explicit-task
    description: Preview the selected skill, never register it or inherit permission from its presence.
    tests:
      core: ['tests.test_onboarding::test_review_skills_preview_and_apply_without_activation[on-demand]', 'tests.test_onboarding::test_review_skills_preview_and_apply_without_activation[proactive]']
  - id: safe-exit
    description: Cancellation, invalid decisions and a conflicting skill must leave the project unchanged.
    tests:
      core: ['tests.test_onboarding::test_proactive_cancel_blocker_and_custom_skill_never_write']
---
# Separate task review from commit enforcement

## Context
A change from rounding the total distance to rounding each leg could redefine the product without a decision. Reviewing only at commit time is late, yet showing an old answer before inspecting the code risks bias. A working tree can also contain fixes missing from a partial commit.

## Decision
Extend [replayable setup](27-replayable-setup.md) with two optional, project-local task skills. Default to the board alone. The on-demand skill asks about a material policy change when one arises, without a routine lookup. The experimental proactive skill first assesses the code, reviews planned paths before edits, compares policy and target differences, maintains authorized links and reviews the actual working tree. Both defer the affected work to the owner when a policy needs confirmation. Keep successor proposals separate from accepted intent.

Prepare, do not register, the selected skill. Never infer authorization from a checkout. Keep `review --staged` and `check --strict` manual in every mode. No hooks or Git interception. The former reports index scope; the latter diagnoses the workspace, not the exact commit. Teams decide separately what their CI requires.

## Alternatives
Installing a hook or changing a shared agent instruction would apply a personal choice to other work. A single automatic history lookup would undermine the independent assessment. A model's policy classification is not a deterministic merge rule.

## Consequences
An agent must be explicitly given the skill and can miss a policy change. A final partial commit may omit an ADR. Report checks not run rather than implying coverage. Without an agent, reproduce the comparison using `review --paths`, the actual diff, the Markdown records and real test reports. The tests cover preparation and workflow boundaries, not model compliance or field benefit.

## Revisit when
Compare missed policies, unnecessary pauses, incorrect reversals, cross-target gaps and time spent maintaining links against on-demand use. Keep the [independent field comparison](../../evaluation/README.md) separate. Reconsider the experimental option if review quality drops or the extra work exceeds the benefit.
