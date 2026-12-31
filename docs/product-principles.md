# Lorevise product principles

[简体中文](product-principles.zh-CN.md) · [Product decision · LV-04](decisions/18-positioning.md) · [Roadmap](../ROADMAP.md)

Lorevise helps software teams manage and verify engineering decisions. It preserves design intent, tracks how decisions evolve and links them to implementations and verification evidence. **Lorevise must remain useful even as AI models improve.** A model might explain every line of code, but the code alone cannot establish which trade-off the team approved or which tests ran on a given revision.

## What a team should be able to recover

Start with one decision. A reviewer who was not there when it was made should be able to answer three questions without an AI model:

| Question | What to preserve |
| --- | --- |
| Why did we choose this approach? | The problem, constraints, alternatives, counterexamples and assumptions behind the choice. |
| What changed, and which decision applies now? | The original record, review outcomes, reasons for change and links to any successor. A proposal alone does not retire an accepted decision. |
| What have we checked on this version? | The relevant implementation, target, revision, test cases and reported results, including gaps and stale evidence. |

Keep these records readable outside any particular assistant or session. Keep decision history with the project and retain sensitive reports under the team's own access controls.

## Keep claims separate

**A decision records intent. Code shows the implementation. A report describes observations for particular inputs.** If they disagree, show the discrepancy and point to the sources. A changed file calls for review; it does not by itself establish a violation. Missing evidence is not a pass or a failure.

For example, [TRAIL-02](../examples/trails/decisions/02-sum.md) says to round the total route distance once. The [guide report](../examples/trails/guide/result.txt) covers the guide. The [kiosk test](../examples/trails/kiosk/route.test.mjs) specifies an expected result for two 450 m legs. Without a matching kiosk result, the reviewer can explain why the expected answer is 1 km but cannot say the kiosk passed.

## Product boundaries

The core review must work without AI: find the applicable decision, inspect the implementation, check the evidence, identify gaps and record the team's conclusion. Code analysis, documentation and issue tracking belong in scope only where they support that review. Use the project's existing tools to run tests and coordinate work.

Models may help find a record, draft a proposal or suggest a counterexample. Their output cannot substitute for the team's approval or a test run. A model's verdict alone must never block a merge. The team decides whether to accept, revise or retire a decision and whether the evidence is sufficient.

**Protect the first assessment.** Keep current requirements, mandatory project rules and evidence visible from the start. Do not automatically insert historical conclusions into the task. A reviewer can raise a boundary question before opening an old answer. [Testing when to consult history](decisions/23-review-timing.md) is separate from measuring the value of the tool itself.

**Assist during development, leave commits to developers.** With explicit authorization, an agent may compare planned changes with decisions, maintain links and review the result. When a durable policy changes, ask the responsible person before implementing that part. A policy choice does not approve an ADR. Pre-commit review and strict diagnostics stay manual, including in the [experimental proactive workflow](decisions/28-task-review.md). Report checks that did not run. Teams choose their own CI requirements independently. Removing the workflow must leave the records and core review usable.

## Five questions for a proposed feature

1. **Decision focus.** Which decision can a reviewer record, trace, check or revisit more effectively?
2. **Independent value.** If a model could explain the entire codebase, what would the team still need to know? How can it complete the underlying review without a model?
3. **Traceability.** Can a reviewer follow each claim to a decision, implementation or result and tell what remains unknown?
4. **Continuity.** Can a new maintainer recover the reasoning and verify the evidence after changing tools or losing access to a conversation?
5. **Maintenance cost.** Compared with Markdown decisions and the same CI reports, what improves after accounting for writing notes, maintaining links and reviewing alerts?

Use a concrete review task to answer these questions. If the benefit is uncertain, [test it without AI](../evaluation/README.md) before expanding the workflow. Evaluate optional assistance separately. Faster reviews do not justify missing more defects.
