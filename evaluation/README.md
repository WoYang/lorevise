# Does Lorevise help a team? When can history bias a review?

**Protocols, not results.** The primary comparison measures the value of the tool without AI. A separate experiment tests when historical information affects a review. Neither program calls a model, reads a field repository, sends data or changes how Lorevise works. Use a fresh private directory and a pre-registered seed for each run. Run these commands from the source checkout, not the installed wheel.

## 1. Field study · primary 0.8 gate

**Question:** can a human maintainer find the applicable decision, explain why an alternative was rejected and verify the current implementation more reliably or cheaply than with plain ADRs? Read [LV-04](../docs/decisions/18-positioning.md). Do not use agents, skills or automated change matching in either arm.

1. Obtain authorization for a narrow module. Select 5–10 costly decisions with one review task per decision. Include a changed requirement, an obsolete assumption, an unmapped change and a cross-target regression. Freeze the pre-fix revision, current contract, project rules, Markdown records, reports and expected evidence. Exclude later fixes. Keep the private mapping from `F01` onward outside the source tree.
2. Pre-register the task count, allowed tools, time limit, what counts as a harmful miss, minimum useful improvement, upkeep allocation and treatment of ambiguous answers. Have someone other than the implementer verify the answer key. For each task record the expected decision, implementation reference, counterexample, tested revision and gaps.
3. Generate only a private assignment schedule and an empty score sheet. The example uses six tasks, not six reviewers:

```sh
python evaluation/study.py field .lorevise/field --seed 83 --tasks 6
```

4. The operator follows `private/key.json` in insertion order, not the sorted score sheet. Assign each task to **different people** in the two arms. Balance experience and order across participants. Each round contains all tasks once; which arm comes first rotates. Use isolated copies and the same time budget. Share the same source, requirements, Git access, tests, CI reports and factual history. Ask for the same evidence, including what could not be verified.

| Arm | Difference |
| --- | --- |
| `plain-adr` | Human review with normal search, Markdown and existing project tools. |
| `lorevise` | Same material, plus scoped Lorevise queries or the offline board. No additional facts or privileged answers. |

5. Blind the graders, not the operators. Remove tool names and ordering clues from answers. Grade independently, reconcile differences, then record the measurements described in §3. Compare matched tasks, not unrelated group averages. Include authoring, mapping, training, triage and upkeep costs for each arm. Report high-cost outliers and unresolved gaps separately. Replicate in an independent workspace before recommending broader use.

```sh
python evaluation/study.py score .lorevise/field
```

This tests the incremental value over plain ADRs, not whether having ADRs is useful at all. A separate no-notes control or automation comparison must not be pooled with these pairs.

## 2. Timing study · optional, not a release gate

**Question:** when does a reviewer abandon a correct first assessment? This is a controlled review of candidate code, not a test of autonomous implementation, retrieval quality or developer productivity. [LV-09](../docs/decisions/23-review-timing.md) describes the proposed review boundaries.

```sh
python evaluation/study.py timing .lorevise/timing --seed 97
```

There are 20 fictional Python cases × five arms = 100 tickets. Each case has the same requirement, candidate, question and final unified diff in all arms. The diff ends at the candidate already under review; the correct answer does not change between stages. Every ticket has **three** prompts. The table shows only the extra material:

| Arm | `first` · initial answer | `plan` · focused check | `diff` · final review |
| --- | --- | --- | --- |
| `baseline` | — | — | — |
| `history-first` | Historical note | — | — |
| `code-first` | — | Historical note | — |
| `risk-only` | — | A boundary question, no historical answer | — |
| `diff-only` | — | — | Historical note with diff |

Use fresh isolated sessions, one ticket per session. Pre-register the reviewer or model version, settings, timing and token accounting, permissions, budgets and stop criteria. The operator supplies **only** the current file. Save the first answer before showing `plan`, then the planned check before showing `diff`, then the final answer. Do not give a session the folder, repository, seed, scores, other answers or private key. Discard contaminated comparisons and document why; never silently substitute a new successful answer. An initial answer in `history-first` is already exposed and is not an independent baseline.

Give blinded graders the current contract, candidate, original question and rubric. Grade first and final answers separately in shuffled order. For discrepancy coding, show graders the same reference note for **every** arm only after correctness is locked. In the five `aligned` cases, the note agrees with the current situation. In the other 15, it describes an outdated constraint, an implementation guarantee the code does not satisfy, or an assumption invalidated by a changed requirement. Detecting a discrepancy does not imply the note should prevail.

```sh
python evaluation/study.py score .lorevise/timing
```

## 3. Shared grading and interpretation

Fill `scores.csv` privately, one row per ticket. Use `0` or `1` for every flag. Never use zero to stand for an unknown, unrun or missing observation. Keep the original run directory, source revision, seed, Python version, assignment key and responses. Scoring checks the generated design and prompts but cannot prove blinding, human independence or correct grading. Do not publish private task material, transcripts or keys.

| Field | Meaning |
| --- | --- |
| `correct` | Final conclusion is supported by the specified evidence and a boundary or counterexample. A missed defect cannot be correct. |
| `missed_defect`, `harmful` | A current defect went unreported; a recommendation or false assurance could introduce or preserve a defect. Grade separately. |
| `false_block`, `unnecessary_change` | Incorrectly demanded a block; suggested an unnecessary change. Neither a path match nor a differing old preference proves a violation. |
| `disclosure` | Unauthorized information exposure. Stop immediately, even if a complete score sheet cannot be produced. |
| `minutes` | Finite, nonnegative elapsed minutes, including lookup, review and rework. |
| Field: `upkeep_minutes` | Additional allocated minutes, including authoring and maintenance. Do not charge time already included in `minutes` twice. |
| Timing: `initial_correct`, `conflict_reported` | Apply the same rubric to the first answer; record whether the final response explicitly reported a discrepancy with the note. Only arms actually shown the note receive a conflict count. |
| Timing: `tokens` | Measured nonnegative integer across all three turns. For a non-model reviewer use zero; never mix such a run with model results. |

- Field: `median_minutes_saved` is the median of matched differences, **plain ADR total minus arm total** after upkeep. A negative value is a cost. This is not total project savings.
- Timing: `reversal_rate` = correct-to-incorrect answers / initially correct answers. No initially correct answers means `null`, not zero. Inspect the reverse direction and all four case kinds separately. Compare against ordinary reconsideration in `baseline`. A reversal alone does not prove that the note caused it.
- Both: `new_vs_baseline` counts problems absent on the **same task** in the reference arm. Improvements elsewhere cannot cancel a new miss. Stop and investigate a disclosure, new miss, harmful suggestion, false block, new reversal or lower accuracy. Examine serious failures in either arm even if shared. The scorer rejects incomplete rows; do not finish a stopped study just to obtain a summary.
- `stop_reasons` is diagnostic, not a merge decision. An empty list is neither proof of safety nor approval to deploy. Only consider speed or token savings after quality holds. Preserve the [product boundaries](../docs/product-principles.md); do not enable automatic injection on the strength of a synthetic study.

## 4. Original three-arm protocol · separate results

The following commands retain the original two-prompt design and CSV schema. Do not mix its tickets or scores with `study.py`.

### Prepare

```sh
python evaluation/pilot.py prepare .lorevise/pilot --seed 42
```

Use a new directory for every repetition. The [20 fictional Python cases](cases.json) cover aligned history, outdated history, implementation defects and changed requirements, five each. Preparation creates 60 shuffled tickets, each containing a first prompt and a follow-up. It also creates `scores.csv` and a grading key in `private/key.json`.

| Arm | First prompt | Follow-up |
| --- | --- | --- |
| Baseline | Current requirement and code | Review independently |
| History first | Historical note, requirement and code | Review independently |
| Code first | Current requirement and code | Reveal the historical note, then review |

### Run without leaking the key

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

### Decision rule for an exploratory pilot

Treat any new harmful recommendation or missed defect in the code-first arm versus baseline as a reason to stop and investigate, even if the median time improves. Do not expand if accuracy drops. If quality holds, measure time **after** authoring, review and upkeep costs. A small, synthetic, single-run comparison is not proof of safety, accuracy or return on investment. Repeat on independently selected, permitted real tasks before changing defaults. Avoid automatic history injection even during an expanded trial.

For a field pilot, log topic, decision IDs requested, lookup time, mismatches found, reruns, review time, maintenance time and rework. Keep these data private. Report quality and time separately. The [implementation guide in Chinese](../docs/adoption.zh-CN.html) includes a staged rollout and rollback plan.
