# Continuous verification

## Optional starters for GitHub Actions and GitLab CI

**Review question:** did this change touch a declared implementation, remove an accepted obligation or leave a link broken? Start here for any project language. For actual test results, skip to the separate [single-target GitHub example](../examples/github-actions/ci.yml). Neither a successful starter job nor a green pipeline proves that a behavior passed.

Use the [0.7.18 CLI](releases/v0.7.18.md) from a trusted project root. The pinned 0.7.14 wheel can **run the checks**, but cannot **generate the drafts**. See [setup](reference.md) for existing ADRs, targets and the local board. Keep the same setup options on reruns. No local review mode enables a pipeline or makes a developer's pre-commit checks mandatory.

```sh
lorevise setup --ci github --ci gitlab --preview
lorevise setup --ci github
lorevise setup --ci gitlab
```

In a terminal, `lorevise setup --guided` also offers no CI (the default), GitHub, GitLab or both, even in an existing project. Explicit `--ci` replaces `--guided` and skips prompts. The first command prints both complete YAML files without writes. The other commands perform normal setup and add local, Git-ignored drafts. Do not commit `.lorevise/`. Review the workspace, note paths and at least one real decision in a fresh checkout before enabling a job. No provider account, runner or network is needed to generate the drafts.

**Evidence version boundary:** these starters pin the published 0.7.14 wheel. Manual bindings made with the `lorevise/1` tag in 0.7.16–0.7.18 will be stale for that wheel, and conversely. For newer bindings, update the wheel filename check, URL and reviewed hash together before activation. Keep the same reviewed tool build for binding and validation. The starter jobs do not read captured case results. Do not change a digest or rebind a pass merely to clear a warning.

| Provider | Local draft → reviewed destination | Events after activation | Comparison |
| --- | --- | --- | --- |
| GitHub | `.lorevise/ci/github.yml` → `.github/workflows/lorevise.yml` | Same-repository `pull_request`, manual `workflow_dispatch` | PR base against the checkout, normally the test merge commit |
| GitLab | `.lorevise/ci/gitlab.yml` → `ci/lorevise.yml` plus a local include | Same-project `merge_request_event`, manual `web` pipeline | Pipeline base when available; otherwise the MR diff base for detached pipelines or the merge's first parent for merged results and trains |

**Before activating either job:**

1. Authorize a trusted, disposable Linux runner with Git and Python 3.12 on x86-64 or arm64. Review the pinned actions or container digest, full history cost, log access and network egress. Avoid privileged runners, credentials, untrusted changes to workflow files and secrets in environment variables. The same-project filter is not a trust guarantee. Protect CI and decision files separately.
2. Set `LOREVISE_WHEEL_URL` as a **non-secret** Actions repository variable or GitLab project CI/CD variable available to the selected events. Use the direct HTTPS asset URL from the reviewed [0.7.14 release](releases/v0.7.14.md), not the release page, or mirror the exact bytes at a trusted HTTPS endpoint. It must end in `/lorevise-0.7.14-py3-none-any.whl` without credentials, query or fragment. A missing URL is an error. The job installs the wheel and PyYAML into a temporary environment with mandatory hashes and binary-only installs. For private networks, review an explicit internal `--index-url` for PyYAML too; isolated pip does not use the user's index settings. Update versions and hashes together, never disable verification.
3. Optionally set `LOREVISE_RULES` to a reviewed repository-relative policy path such as `rules.yml`. An unset variable disables literal rules; a named but missing policy is an error. The starter never assumes a test runner, agent, target name or rules file. Review the [security boundaries](../SECURITY.md), including Git operations on trusted inputs.

**GitHub.** Add the reviewed file as a separate workflow in a change request. If its destination already exists, merge deliberately or choose another unused workflow name. Keep `contents: read`, `persist-credentials: false` and `continue-on-error: true` during the trial. Manual dispatch requires the workflow on the default branch. Do not use a privileged PR trigger.

**GitLab.** Add the reviewed job file and merge the entry below into the root `.gitlab-ci.yml` include list, not a second `include` key. Check that `lorevise-review` is unique and `test` is a valid stage; adapt the stage or runner tags to the project. The job uses `needs: []`, opts out of defaults and does not inherit top-level YAML variables. Check the final merged configuration for inherited scripts and access. Keep `allow_failure: true` during the trial.

```yaml
include:
  - local: /ci/lorevise.yml
```

The root configuration itself must allow the selected pipelines. For MR pipelines, ensure a matching job `rules` or `workflow: rules` exists **directly in the root file**. The included job alone is not sufficient. Only in an otherwise empty GitLab project, the following root policy can accompany the include. Do not replace a project's existing event rules with it.

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "web"'
```

### Read and validate a starter run

- Check the logged checkout SHA. Manual runs report **snapshot only**: `doctor --strict` and `audit --strict` without a change comparison. A PR/MR also runs `review --base REF`, then uses its resolved merge base for `audit --since`. Missing comparison inputs must not be treated as a clean snapshot. No ordinary push or scheduled job is added.
- The job prints counts, not decision text or raw JSON. It never uploads reports, opens a board, publishes a site, imports case history or runs project tests. Inspect the job even on a green pipeline: strict findings return 1 inside an advisory job. Invalid input, checkout failures, missing history or install errors mean **incomplete**, not approval. Unmapped paths need independent review.
- Reproduce at the logged SHA in a clean trusted checkout with the same wheel. Run `lorevise doctor --strict`, `lorevise review --base BASE` and `lorevise audit --strict --since BASE`; add `--rules PATH` only when configured. Omit the review and `--since` for a manual snapshot. Use `lorevise board --since BASE` with the same rules for private inspection. Do not post raw findings in public logs.
- Trial on fictional data: verify a manual snapshot, remove an accepted mapping on a PR/MR, observe a reduction and a nonzero job step without blocking other jobs, then restore the mapping. Confirm a missing base or invalid policy fails visibly. Check that no duplicate push job or uploaded artifact appears. Hosted acceptance is separate from local tests.
- Only after reviewing noise, ownership and failure handling should the team remove `continue-on-error` or `allow_failure` and decide which checks to require. Do not require a job on events it skips. To withdraw, first release any required-check policy, then remove only the added workflow or job/include and unused variables. Restore prior event rules. Keep the records and the project's tests.

## Lorevise's own GitHub Actions workflow

Push a change or open a pull request. No local install, bot or model is required. Start in **Actions → Checks → Summary** for the tested commit. A green test job alone cannot answer which decision was checked or whether a failure returned.

### Choose the right check

These tiers apply to Lorevise's own [Checks](../.github/workflows/ci.yml) workflow, not to the starters or the single-target example.

| Event | Checks | Evidence and publication |
| --- | --- | --- |
| Non-default branch push | `quick`: Linux 3.12 tests, strict diagnostics, decision review and rules against the default branch's merge base | Scope only. No case comparison, browser run, distribution build or preview. |
| Pull request | Linux 3.11–3.14, Windows 3.12, full decision review, Chromium and distribution checks | Compare the tested merge revision with trusted history. Attach JSON and the offline board. Never publish history or Pages. |
| Default-branch push | Same full checks as a PR, without macOS | Only this push can advance history and deploy an opted-in site. |
| Manual **Checks** run or non-release tag (including `v1.2.3-rc.1`) | Full checks without macOS, even if a manual run selects a stable tag | Preview only. No release verdict. |
| New stable tag `vX.Y.Z` matching the package version | Full checks first, then Python 3.12 on `macos-15-intel` (x86_64 only) | `release` requires successful results for the same SHA. No history update, deployment or package publication. |

**Release only.** A new tag with three numeric parts must match `v` plus the version in `pyproject.toml`. A mismatch fails `review` without requesting a macOS runner. No branch (including `main` and `release/*`), pull request, schedule or manual dispatch requests one. A stable tag push must pass the Linux and Windows matrix, review and build before requesting macOS. A green branch therefore says nothing about macOS compatibility.

The `release` summary reports macOS as `passed` only if both the job and suite succeeded, `failed` for an executed suite failure, and `incomplete` for missing execution, setup failure or cancellation. If the whole run is cancelled there may be no verdict. Neither a missing verdict nor an incomplete run is approval. Inspect the job annotations and rerun the original tag workflow on the same SHA if necessary. Do not move the tag or substitute a manual dispatch. See the [release checklist](releasing.md).

Require the full review and Linux/Windows checks on PRs, not `quick`, `macos` or `release`. A green board describes decision evidence, not release readiness. See [LV-08](decisions/22-tiered-ci.md).

## Full review path

```mermaid
flowchart LR
    Push[Full review] --> Inputs[Capture declared inputs]
    Inputs --> Tests[Project tests]
    Tests --> Import[Ingest available reports]
    History[Exact trusted push] --> Audit[Strict audit]
    Import --> Audit
    Audit --> Summary[Summary and JSON]
    Audit --> Board[One offline board · seven views]
    Audit -->|default push only| Window[Bounded observations]
    Window -->|next revision| History
    Board -->|opt-in public default branch| Pages[Board or failure notice]
    Summary --> Human[Review intent, scope and exceptions]
```

## Read a run

1. Verify **Tested**, **Head** and **Base**. A pull request normally tests the merge commit, not the contributor's head. `review --base` concerns committed changes; `audit --since` compares the base with the tested checkout. An initial push or manual run can lack a scope comparison.
2. Check the decision job's `completed`, `failed` or `incomplete` status, then check the independent platform matrix and distribution job steps. A failed test still fails the workflow. A report that could not be ingested cannot count as a pass. A summary of decision checks is not the overall workflow conclusion.
3. Download the revision's `decisions-…` reports. Match the check ID in `audit.json` to the decision, target, exact case or rule, contract and prior observations. Inspect `run.json` first for missing steps or a broken comparison. The other available files are `doctor.json` and, with a base, `review.json`.
4. For reviewed artifacts, unzip `decision-board-…` and open `index.html`. Inspect **Decision health** for tasks, **Architecture constraints** for literal rule results, then **Evolution** or the target evidence for the check history. The same `audit.json` supplies the board. The header gives the tested SHA prefix and comparison status; hover for the full SHA and generation time. Treat HTML from an untrusted branch like any other executable artifact; prefer the JSON or regenerate locally.
5. Fix the implementation, restore coverage or propose a change to the decision. Push again. Only a fresh positive observation under the same contract can revalidate a failure. Changing scope, accepting a successor and approving exceptions remain human decisions.

| Comparable observations in time order | Latest `change` | Interpretation |
| --- | --- | --- |
| Fail without a prior conclusive result | `first-failure` | Observed failure, no evidence it is new |
| Pass → fail | `new-failure` | New failure in the available window |
| Fail → fail | `persistent` | Same unresolved failure, not another incident |
| Fail → pass | `revalidated` | Same check and contract, fresh positive observation |
| Fail → pass → fail | `reopened` | A confirmed recovery preceded this failure |
| Fail → unknown, removal or changed contract | Empty | No verified recovery; inspect `state`, `outcome` and tasks |

Gaps do not settle an incident. A rule and a test remain separate checks. A clean rule is not proof that the code is correct. Counts are checks, not unique defects or decisions. The adapter never modifies the records or writes review annotations.

## What is trusted

- The [reader](../tools/ci_history.py) runs before dependency installation. The self-check extracts it from the trusted default branch, not a contributor's checkout. The template uses a separately pinned adapter. The read-only token is passed explicitly to that step and is not forwarded to the artifact redirect. The source must be a completed `push` (success **or failure**) to this repository's default branch, in `.github/workflows/ci.yml`. The adapter rejects mismatched repositories, branches, commits, attempts, duplicate or expired artifacts and unexpected archives. It reads only `window.json` in memory, not an extracted directory. Maximum response and expanded size: 8 MiB each.
- For a default-branch push use the exact `before` SHA and require ancestry. For other events use the merge base with the fetched default branch, never the feature branch's previous run. A checkout already at that merge base has no distinct comparison (`not-compared`). With no prior workflow producing the named history artifact, bootstrap as `cold-start`. No older green result is searched for.
- The [collector](../tools/ci_review.py) validates the workspace, SHA ancestry, identities, contracts and outcomes. It passes prior observations oldest first to the same offline `audit --previous` path used by humans. A rolling window retains at most eight snapshots including its own revision, never nested history, diagnoses, reviewer comments, raw XML or browser output. It can still disclose check names and IDs.
- Only default-branch pushes upload a history artifact, including failures with a usable audit. Missing, corrupt or expired expected history produces `unavailable` and a nonzero, incomplete run. The current audit runs without a comparison and can seed a fresh window. Investigate the break; rerun after restoring the exact predecessor if possible. Without a usable current audit there is no new window. A skipped push, a partial rerun with a new attempt number or a rewritten branch may require a fresh baseline.
- Reports and previews request 14 days of retention; history artifacts request 90 days. A carried observation can outlive its original artifact. Archive the original evidence separately when required. The window cannot prove what happened between samples, before its oldest sample, or in a different branch. The artifact digest checks transfer integrity, not the truth of the test or the trustworthiness of a maintainer.

## Advanced GitHub example with JUnit and history

Use the [single-target workflow](../examples/github-actions/ci.yml) as `.github/workflows/ci.yml` in a disposable project first. If that file exists, merge the job rather than replacing existing checks. The workflow path and the history name are part of the reader's trust policy; update both sides together. The template does not deploy Pages or require write permissions.

1. Protect the default branch and require review for changes to workflows, decision records, rules and verification tooling. Use isolated hosted runners. Do not grant secrets or privileged triggers to pull requests. Decide who may read summaries, logs, reports and previews **before** enabling uploads.
2. Define repository variables `LOREVISE_REPOSITORY` (a reviewed public `OWNER/REPOSITORY`) and `LOREVISE_REVISION` (a full 40-character commit containing both CI adapters). The template checks it out beside the project. Do not use a moving branch, a floating release or an older wheel without the adapters.
3. Provide a root `lorevise.yml`, accepted decision with mapped cases, and a reviewed `rules.yml`. Set `JUNIT_TARGET` to that target and replace the dependency and test steps as needed. The test step must write fresh JUnit to `.lorevise/core.xml`. Keep the target name distinct from the adapter's `doctor`, `review` and `audit` step names. See the [multi-target implementation](../.github/workflows/ci.yml) for multiple reports. Never check generated evidence into Git.
4. Exercise the sequence below before making the job required. Check the cost of review and the quality of alerts. To roll back, remove the job, variables and artifacts under the team's retention policy. Markdown stays readable and no runtime dependency is added.

## Publishing is separate

The self-check workflow requires a **public, non-fork** repository, a default-branch push and the explicit repository variable `LOREVISE_PUBLISH_PAGES=true`. Configure Pages to build from GitHub Actions, restrict the `github-pages` environment to that branch and review the full public catalog and history first. Do not reuse a site that serves unrelated content. The example template never publishes.

Only the deployment job has Pages and identity-token write permissions. It does not check out or execute project code. It checks that the tested SHA still equals the default-branch tip. If both the Linux/Windows matrix and full review succeed, it deploys the single board, not the reports. Otherwise it deploys a minimal failure notice with the SHA and run link. Cancellation, a hosting outage, environment rejection or failed deployment can leave an older page online: compare its displayed SHA with the repository tip and the Actions run. Never use Pages as a merge gate. Disabling the variable stops future publication; to remove a live site, unpublish it separately.

## Acceptance drill

Run `python -m pytest -q tests/test_ci.py tests/test_verification.py` in a clean checkout for isolated Git fixtures and simulated Actions responses. This is **not** a hosted deployment test. For hosted acceptance use a separate authorized repository with a protected test default branch and fictional data. Do not intentionally break a production branch.

1. Push a passing baseline, then fail one mapped case without changing its identity. Push again with the failure intact. Expect `new-failure` then `persistent`. Check the history artifact on each red run.
2. Repair the implementation, then reproduce the same failure on another push. Expect `revalidated` then `reopened` for the same ID. Compare the job summary, JSON and offline board. Wait for each run to finish before the next push.
3. Open a pull request with a passing result. Check the tested merge SHA. Confirm the preview exists, and no history publication or Pages job runs. Confirm a subsequent default push still compares against the prior default push.
4. In the disposable project omit a report, then remove an expected history artifact. Confirm incomplete verification rather than a false pass. If public hosting is separately authorized, verify the notice on a failed push, restored board on success and no deployment from an old rerun. Record the run URLs, SHAs and gaps before enabling the gate.
