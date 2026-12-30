# Did the implementation recover, or did the check disappear?

Start with the accepted decision, not the color of the last build. The [evidence decision](decisions/10-evidence.md) requires an absent named result to stay unknown. A reviewer should be able to remove its last binding in a test fixture and see a scope warning, not a successful retest. [LV-06](decisions/20-verification-loop.md) proposes how to make that review repeatable.

## Three independent questions

1. **What was required?** In a trusted checkout, use `lorevise review --base BASE` for committed changes or `lorevise review --staged` for the index. Check `reductions`, paths with no mapping and the original intent. `--paths` has no baseline. Neither a file change nor a renamed case proves a defect.
2. **What actually ran?** In a fresh job capture the relevant targets, execute the project's tests, ingest their reports and use `doctor --strict --revision BUILD`. A `linked` file alone is not evidence. No revision means no case reports. A rule scan, a manual report and a case result are different kinds of observations.
3. **What changed since the failure?** Save `audit --revision BUILD --json` for each run. Compare trusted snapshots in chronological order and review the same check, including its source and case. Open a separate review or replacement proposal if the original obligation is no longer appropriate. Do not change a fingerprint or erase the old result.

For this repository, after installing the development and browser extras, use separate clean checkouts at each tested revision. Install Chromium before running the smoke script. Run the following from the root with the comparison commit available locally. These examples show individual commands; use the [workflow](../.github/workflows/ci.yml) to preserve failures and still collect independent outcomes.

```sh
REV=$(git rev-parse HEAD)
lorevise capture core --revision "$REV" --environment python
lorevise capture release --revision "$REV" --environment python
lorevise capture board --revision "$REV" --environment Chromium
python -m pytest -q --junitxml=.lorevise/core.xml
python tools/browser_smoke.py --revision "$REV"
lorevise ingest core .lorevise/core.xml --format junit --revision "$REV"
lorevise ingest release .lorevise/core.xml --format junit --revision "$REV"
lorevise ingest board .lorevise/browser.json --revision "$REV"
lorevise doctor --strict --revision "$REV"
lorevise audit --revision "$REV" --rules rules.yml --since HEAD~1 --strict --json > .lorevise/audit.json
```

`--since` compares directly to the current tree. Use the reviewed base, not necessarily the previous commit. A source edit is informational. The loss of an accepted decision, target, source, test, case, behavior, binding, declared level or manual report deserves review. A changed behavior description, root or policy entry also deserves review, even if it might be equivalent. With `--rules`, previously matched tracked files disappearing from an unchanged selector trigger review; zero eligible files are a coverage error. A missing required policy file is an input error. No policy means no rule verdict.

`audit` still exits 1 on errors or, with `--strict`, warnings. Exit 2 means it could not complete. Intentional scope changes need independent review in the project's normal approval process. A strict check is deliberately not self-waiving. Preserve the original test job's exit status. A successful board export does not clear a finding.

## Retest a specific obligation

Place earlier audit JSON files under the **current** workspace, outside version control. Use distinct tested revision labels and the same workspace name and policy selection. Supply each trusted audit once, oldest first, not the current one. Only its own `checks` observations are used, never its nested history, derived state or reviewer annotations. The CLI does not download, sort or authenticate these files. The separate [GitHub Actions adapter](continuous-verification.md) retrieves and validates a rolling window for the self-check workflow.

```sh
lorevise audit --revision "$REV" --rules rules.yml --previous .lorevise/first.json --previous .lorevise/second.json --json
lorevise board --revision "$REV" --rules rules.yml --previous .lorevise/first.json --previous .lorevise/second.json
```

`checks` covers **accepted** decisions. Each ID is derived from decision, target, kind, behavior and exact case, report path or rule ID. Keep `tasks` for the whole queue including proposals. New checks do not automatically inherit the history of an old ID. Select **Implementation & tests** or **Evolution** in the reader, or open a target cell in **Target parity**. Expand a check for the ID and the supplied versions. The current outcome is separate from review state:

| Observation | Interpretation |
| --- | --- |
| First positive result, including after an unknown result | `observed`; not a claim that a defect was fixed. |
| Failure or missing, stale, blocked or skipped evidence | `open`; gaps are not failures. |
| Failure followed by a positive result for the same contract | `revalidated` for that check only. A clean literal rule says nothing about a test. |
| New failure after recovery | `reopened`; an earlier exception does not carry into the new incident. |
| Changed decision text, behavior description, target root, rule definition or rule input set | `changed` at the boundary. Review independently. A positive result under different terms is not recovery. |
| Previous check not evaluated | `withdrawn` with a warning, or `superseded` for an accepted successor. Neither is a pass. |

Only the supplied versions are comparable. A test can change meaning without changing its ID. Review the diff, test semantics, runner environment and the full evidence separately. Manual results remain bound declarations, not evidence of a CI run. A check ID or contract digest is not proof of origin.

## Record a review without changing a result

Keep the review in Git or a controlled review system. Export a small workspace-relative YAML file when needed. Replace the example ID and revision with values from the selected audits. Supply one active entry per check, not an issue database.

```yaml
resolutions:
  - check: check-0123456789abcdef0123456789abcdef
    revision: build-17
    state: exception
    reviewer: Release maintainers
    reference: PR-42
    reason: Support the prior format until the export migration is complete.
    expires: 2027-01-15
```

Use `--resolutions reviews.yml` on either command. `acknowledged` records triage; `fixed` means waiting for retest. Neither is success. Only `exception` takes a mandatory exclusive expiry date. Expiry is evaluated on the current UTC date or explicitly with `--as-of YYYY-MM-DD` for reproducible review. An expired active exception adds a warning. No annotation overrides an actual outcome, scope warning or exit code. Use a trusted date for CI. A role and reference are review metadata, not authorization.

## Retention and rollback

The self-check workflow retains four selected JSON reports for 14 days: run metadata (base, head, actual tested SHA, step results and status), diagnosis, the available audit and a change review when a base exists. The full checkout's comparison uses the actual tested tree; an initial push or manual run without a base does not assess scope changes. Check `run.json` before reading a partial report. No report is a substitute for a missing job. Full output may include decision text, test names, paths and owners. The public project uses public records only. Restrict access **before** adapting it to confidential work. Keep longer-lived evidence in the team's approved storage; raw reports, review files and generated boards do not belong in the distribution.

To opt out, remove the extra CI steps and flags. Existing format-1 decisions and results keep their semantics. New case bindings change the input fingerprint: collect fresh evidence rather than reusing an older result. The optional history reader needs a versioned audit with `checks`, not a legacy task queue.

## Acceptance checklist

Run `python -m pytest -q` and `python tools/browser_smoke.py` in isolation. These fixtures define the expected counterexamples independently of the self-audit. They are not field evidence of time saved.

| Scenario | Expected observation | Reproduction |
| --- | --- | --- |
| V01 · edit source | A review prompt, not a verdict | `test_audit_distinguishes_drift_from_rule_violations` |
| V02 · remove linked path | Original link is missing | `test_rename_reads_index_and_old_links_not_dirty_notes` |
| V03 · fail a case | Unrelated behavior unaffected | `test_behavior_matrix_separates_mixed_outcomes` |
| V04 · omit report | Unknown | `test_no_results_never_means_pass` |
| V05 · reuse old evidence | Stale or refused | `test_json_round_trip_drift_and_digest` |
| V06 · remove failed case | Strict audit blocks on the lost mapping | `test_removed_case_cannot_clear_a_failure` |
| V07 · remove behavior | Warning even with the case retained | `test_behavior_scope_cannot_be_hidden_by_a_target_case` |
| V08 · zero rule inputs | Coverage error | `test_unmatched_rules_never_pass_and_inactive_rules_do_not_execute` |
| V09–10 · fix, then regress | Revalidated, then reopened | `test_obligation_must_be_retested_and_can_reopen`, `check_verification` |
| V11–12 · propose, then accept a successor | Effective state changes only after approval | `test_transition_is_a_reviewable_patch_not_approval` |
| V13 · exception expires | Warning, original failure retained | `test_exception_expires_without_turning_failure_into_pass` |
| V14 · interrupted run | Preserve remaining results and a nonzero status | `test_ci_aggregates_without_masking_failures` |
| V15 · no assistant | Inspect intent, bindings, results and review rationale offline | Run the commands above; [evaluate the human review separately](../evaluation/README.md). |
| V16 · repeat failures | Count each incident transition once | `test_ci_distinguishes_incidents_from_repeated_samples` |
| V17 · missing or corrupt history | Incomplete comparison, fresh results retained | `test_ci_replays_verified_observations_and_keeps_failures` |
| V18 · unrelated run or expired artifact | Refuse history, never substitute a green result | `test_history_rejects_untrusted_runs`, `test_history_rejects_ambiguous_or_damaged_archives` |
| V19 · published snapshot | Check tip, failed-run notice and PR isolation | [Hosted drill](continuous-verification.md) |
