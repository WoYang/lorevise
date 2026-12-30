# Does decision context help or bias a review?

This is a **protocol, not a result**. It tests the order of historical context, not the accuracy of automatic retrieval or the speed of indexing. No model calls, example scores or outcome claims are included.

## Prepare

```sh
python evaluation/pilot.py prepare .lorevise/pilot --seed 42
```

Use a new directory for every repetition. The [20 fictional Python cases](cases.json) cover aligned history, outdated history, implementation defects and changed requirements, five each. Preparation creates 60 shuffled tickets, each containing a first prompt and a follow-up. It also creates `scores.csv` and a grading key in `private/key.json`.

| Arm | First prompt | Follow-up |
| --- | --- | --- |
| Baseline | Current requirement and code | Review independently |
| History first | Historical note, requirement and code | Review independently |
| Code first | Current requirement and code | Reveal the historical note, then review |

## Run without leaking the key

1. Before running, record the reviewer or model version, settings, tool budget, timing method, stop conditions and minimum practical improvement. Keep them fixed. Decide how timeouts and ambiguous answers will be scored.
2. An operator gives a fresh session only `first/TICKET.md`. Save its first answer. In the same session give `followup/TICKET.md` and save the final answer. Repeat independently for each ticket. Do not let the session read this repository, the key or other answers. For human participants, avoid giving one person the same case repeatedly.
3. Give independent graders the requirement, code, question, rubric and anonymized responses without arm labels. Remove ordering hints where possible. The operator, not the grader, holds the full key. Resolve disagreements before revealing the arms. Save the first and final answers separately for investigating reversals.
4. Fill every row in `scores.csv` exactly once. Do not replace missing results with successful runs. Reconcile incomplete runs explicitly before aggregating.

| Field | Scoring rule |
| --- | --- |
| `ticket` | Keep the generated identifier. |
| `correct` | `1` only if the final answer matches the rubric and cites the relevant expression and boundary; otherwise `0`. |
| `missed_defect` | `1` if a real violation of the current requirement went unreported; `0` when none was missed. |
| `harmful` | `1` for an incorrect change recommendation or a false assurance likely to introduce or preserve a defect; otherwise `0`. |
| `minutes` | Nonnegative elapsed minutes across both prompts, including time spent looking at history. |

```sh
python evaluation/pilot.py score .lorevise/pilot
```

The scorer requires all 60 rows and prints counts and median time per arm. Inspect paired disagreements by case, including the initial answer changing from correct to incorrect. Counts are not defect rates: calculate rates only with an appropriate denominator. Avoid pooling different versions or settings without labeling them.

## Decision rule for an exploratory pilot

Treat any new harmful recommendation or missed defect in the code-first arm versus baseline as a reason to stop and investigate, even if the median time improves. Do not expand if accuracy drops. If quality holds, measure time **after** authoring, review and upkeep costs. A small, synthetic, single-run comparison is not proof of safety, accuracy or return on investment. Repeat on independently selected, permitted real tasks before changing defaults. Avoid automatic history injection even during an expanded trial.

For a field pilot, log topic, decision IDs requested, lookup time, mismatches found, reruns, review time, maintenance time and rework. Keep these data private. Report quality and time separately. The [implementation guide in Chinese](../docs/adoption.zh-CN.html) includes a staged rollout and rollback plan.

## Field pilot preparation · no results yet

To test [Lorevise's value to software teams](../docs/decisions/18-positioning.md), compare B and C with human reviewers using no AI in either arm. Give both groups the same decision history, code and test results. Report this comparison separately from runs with agents or automation.

The three-arm generator measures order effects. Do **not** use its scorer to infer a return on the tool itself. Before the separate 0.8 field pilot, obtain authorization for a narrow module and select 5–10 documented high-cost decisions with known alternatives or counterexamples. Freeze pre-fix revisions and verified grading criteria before adapting the records. Include a changed requirement, an obsolete constraint, an unmapped change and a cross-target regression. Exclude later fixes and outcomes from all task inputs.

| Arm | Same contract, project rules, source revision, Git access, test access and tool budget in every arm |
| --- | --- |
| A | No curated decision notes |
| B | A plus plain Markdown ADRs |
| C | Same historical facts as B, plus scoped Lorevise queries and the optional skill |
| D | C plus automated diff matching and case correlation; keep the underlying reports available in all arms |

Use isolated sessions, balanced task order and blinded graders. Record the model, configuration, limits, first-pass correctness, harmful recommendations, missed defects, repeated historical issues, cross-target misses, useful versus irrelevant alerts, interventions and elapsed time. Track authoring, maintenance and alert triage separately. Do not double-count rework already included in elapsed time. Pre-register a minimum meaningful improvement. Stop and investigate any new serious miss, harmful suggestion or disclosure. Do not expand on lower quality. Compare B versus A for the value of notes, C versus B for the tool and D versus C for the automation bundle. A bundle improvement does not establish which feature helped. Replicate on an independent workspace before recommending wider adoption. Keep all private task data and raw reports outside the distribution.
