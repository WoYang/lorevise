"""Produce a team review queue without changing decision or verification state."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from .catalog import Catalog
from .changes import changed_files, reductions
from .model import Finding, InputError
from .parse import scalar
from .rules import check_rules, parse_rules
from .verification import verification
from .workspace import DEFAULT_CONFIG, LEGACY_CONFIG, GitTree, Workspace, git

NEXT_STEP = {
    "open-proposal": "Review the rationale before accepting or rejecting the proposal.",
    "open-reassessment": "Review the current decision and record the outcome on this request.",
    "source-changed": "Compare the changed source with the decision; a change is not a violation.",
    "missing-link": "Restore or correct the declared path.",
    "no-tests": "Identify a relevant test or explicitly limit the scope of the claim.",
    "stale": "Capture current inputs and collect fresh results; do not reuse the old report.",
    "unbound": "Check which inputs the report actually covered before binding it.",
    "unknown": "Check the revision and collect results for the declared cases.",
    "reported-failed": "Inspect the failing case and reproduce it before changing intent.",
    "rule-violation": "Check the literal match in context; fix the code or propose a rule change.",
    "unmatched-rule": "Check the target, tracked paths and pattern; no source was checked.",
    "inactive-rule": "Review the decision's status; retire or explicitly reassign the rule.",
    "scope-reduced": "Restore coverage or review the changed obligation; removal is not a retest.",
    "contract-changed": "Review the changed intent or rule separately from its new result.",
    "exception-expired": "Revisit the exception and collect fresh evidence.",
}


def audit(
    root: Path,
    catalog: Catalog,
    revision: str | None,
    since: str | None,
    rules: str | None,
    *,
    filename: str = DEFAULT_CONFIG,
    previous: list[str] | None = None,
    resolutions: str | None = None,
    as_of: str | None = None,
) -> dict[str, Any]:
    tasks = []
    baseline = None
    if (previous or resolutions or as_of) and not revision:
        raise InputError("verification history and resolutions require --revision")
    if as_of and not resolutions:
        raise InputError("--as-of requires --resolutions")

    def enqueue(issue: Finding, rule: str = "") -> None:
        record = catalog.records.get(issue.decision)
        if not record and baseline:
            record = baseline.records.get(issue.decision)
        owner = record.decision.owner if record else ""
        if record and record.decision.reassesses and not owner:
            original = catalog.records.get(record.decision.reassesses)
            owner = original.decision.owner if original else ""
        tasks.append(
            {
                **asdict(issue),
                "owner": owner or "unassigned",
                "rule": rule,
                "action": NEXT_STEP.get(issue.code, "Review the decision and its declared links."),
            }
        )

    before = None
    tree = None
    changed: set[str] = set()
    if since is not None:
        ref = scalar(since, "since")
        if ref.startswith("-"):
            raise InputError("--since requires a commit")
        before = (
            git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
            .decode()
            .strip()
        )
        changed = {
            path
            for item in changed_files(root, before, "worktree", before)
            for path in item["paths"]
        }
        tree = GitTree(root, before)
        if not tree.contains(filename) and filename in (DEFAULT_CONFIG, LEGACY_CONFIG):
            filename = tree.config_name()
        if tree.contains(filename):
            baseline = Catalog.build(tree, filename, allow_deleted=True)
            for issue in reductions(baseline, catalog):
                enqueue(issue)
    for finding in catalog.findings():
        enqueue(finding)
    for key, record in catalog.records.items():
        note = record.decision
        if record.effective == "proposed" and note.status == "proposed":
            code = "open-reassessment" if note.reassesses else "open-proposal"
            enqueue(Finding("info", code, key, note.reassesses or note.source))
        if record.effective != "accepted" or not changed:
            continue
        for target, link in note.targets.items():
            for name in link.sources:
                path = (Path(catalog.targets[target]) / name).as_posix()
                if path in changed:
                    enqueue(Finding("info", "source-changed", key, name, target))

    results = []
    policy = []
    if rules is not None:
        definitions = parse_rules(Workspace(root).text(rules))
        by_id = {rule.id: rule for rule in definitions}
        unchanged = set()
        if tree and tree.contains(rules):
            for old in parse_rules(tree.text(rules)):
                if by_id.get(old.id) == old:
                    unchanged.add(old.id)
                else:
                    change = "changed" if old.id in by_id else "removed"
                    issue = Finding(
                        "warning",
                        "scope-reduced",
                        old.decision,
                        f"{change} policy: {old.id}",
                        old.target,
                    )
                    enqueue(issue, old.id)
        for result, findings in check_rules(root, catalog, definitions, tree, unchanged):
            results.append(asdict(result))
            policy.append((by_id[result.id], result))
            for finding in findings:
                enqueue(finding, result.id)
    checks: list[dict[str, Any]] = []
    if revision:
        checks, problems = verification(
            root, catalog, revision, policy, previous or [], resolutions, as_of
        )
        for problem in problems:
            enqueue(problem)
    rank = {"error": 0, "warning": 1, "info": 2}
    tasks.sort(
        key=lambda item: (
            rank[item["severity"]],
            item["owner"],
            item["decision"],
            item["target"],
            item["code"],
        )
    )
    return {
        "schema": 1,
        "workspace": catalog.name,
        "revision": revision,
        "since": before,
        "rules": results,
        "checks": checks,
        "tasks": tasks,
    }


def render_audit(report: dict[str, Any]) -> str:
    lines = [f"{report['workspace']}: {len(report['tasks'])} tasks. No tests executed."]
    if not report["revision"]:
        lines.append("Case reports not loaded; use --revision REV to include them.")
    for check in report["checks"]:
        if check["state"] != "observed":
            label = check["state"]
            if check["change"] and check["change"] != label:
                label += ", " + check["change"]
            lines.append(
                "{id} [{decision}/{target}] {name}: {outcome}".format(**check) + f" ({label})"
            )
    for result in report["rules"]:
        lines.append("{id} [{decision}/{target}]: {status} ({matched} files)".format(**result))
    for item in report["tasks"]:
        label = " · ".join(filter(None, (item["decision"], item["target"], item["rule"])))
        lines.append(
            f"{item['severity']} {item['owner']} · {label} · {item['code']}: {item['detail']}\n  {item['action']}"
        )
    return "\n".join(lines)
