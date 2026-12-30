"""Compare explicit audit snapshots without treating a review note as test evidence."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .catalog import Catalog
from .evidence import checksum, parse_json, read_data
from .model import Finding, InputError
from .parse import day, identifier, load_yaml, mapping, read_text, scalar, under
from .rules import Rule, RuleResult

PASSED = {"reported-passed", "clean"}
FAILED = {"reported-failed", "violated"}
GAPS = {
    "unknown",
    "missing",
    "stale",
    "unbound",
    "reported-blocked",
    "reported-skipped",
    "unmatched",
}


@dataclass(frozen=True, order=True)
class Check:
    decision: str
    target: str
    kind: str
    name: str
    behavior: str = ""

    @property
    def id(self) -> str:
        return "check-" + checksum(asdict(self))[:32]


@dataclass(frozen=True)
class Sample:
    revision: str
    outcome: str
    contract: str


def observations(
    catalog: Catalog, policy: list[tuple[Rule, RuleResult]], revision: str
) -> dict[Check, Sample]:
    samples = {}
    for key, record in catalog.records.items():
        if record.effective != "accepted":
            continue
        note = record.decision
        for target, link in note.targets.items():
            observed = record.observations[target]
            scope = {"intent": note.sections["decision"], "root": catalog.targets[target]}
            for case in link.cases:
                bindings = {
                    item.id: item.description
                    for item in note.invariants
                    if case in item.tests.get(target, ())
                }
                for behavior, description in (bindings or {"": ""}).items():
                    check = Check(key, target, "case", case, behavior)
                    outcome = observed.cases.get(case, "missing" if observed.missing else "unknown")
                    if outcome in ("passed", "failed", "blocked", "skipped"):
                        outcome = "reported-" + outcome
                    samples[check] = Sample(
                        revision, outcome, checksum({**scope, "behavior": description})
                    )
            if link.evidence:
                check = Check(key, target, "manual", link.evidence.report)
                samples[check] = Sample(revision, observed.verification, checksum(scope))
    for rule, result in policy:
        if result.status != "inactive":
            check = Check(rule.decision, rule.target, "rule", rule.id)
            contract = checksum(
                {
                    "rule": asdict(rule),
                    "files": result.selection,
                    "root": catalog.targets[rule.target],
                    "intent": catalog.get(rule.decision).decision.sections["decision"],
                }
            )
            samples[check] = Sample(revision, result.status, contract)
    return samples


def history(
    root: Path, paths: list[str], workspace: str, revision: str
) -> dict[Check, list[Sample]]:
    series: dict[Check, list[Sample]] = defaultdict(list)
    seen = {revision}
    for name in paths:
        data = parse_json(read_data(under(root, name)))
        label = scalar(data.get("revision"), "audit revision")
        rows = data.get("checks")
        if (
            data.get("schema") != 1
            or data.get("workspace") != workspace
            or label in seen
            or not isinstance(rows, list)
        ):
            raise InputError("use distinct versioned audits of the same workspace, oldest first")
        seen.add(label)
        for item in rows:
            row = mapping(item, "check")
            check = Check(
                identifier(row.get("decision")),
                identifier(row.get("target")),
                scalar(row.get("kind"), "kind", ("case", "manual", "rule")),
                scalar(row.get("name"), "name"),
                identifier(row["behavior"]) if row.get("behavior") != "" else "",
            )
            if row.get("id") != check.id or (
                check in series and series[check][-1].revision == label
            ):
                raise InputError("unexpected or duplicate check ID")
            if row.get("outcome") == "not-checked":
                continue
            allowed = (
                {"clean", "violated", "unmatched"}
                if check.kind == "rule"
                else ({"reported-passed", "reported-failed"} | (GAPS - {"unmatched"}))
            )
            series[check].append(
                Sample(
                    label,
                    scalar(row.get("outcome"), "outcome", tuple(sorted(allowed))),
                    scalar(row.get("contract"), "contract"),
                )
            )
    return series


def read_resolutions(root: Path, path: str) -> dict[str, dict[str, str]]:
    entries = mapping(load_yaml(read_text(under(root, path))), "reviews", "resolutions").get(
        "resolutions"
    )
    if not isinstance(entries, list):
        raise InputError("expected a resolutions list")
    reviews = {}
    for entry in entries:
        fields = mapping(
            entry, "resolution", "check revision state reviewer reference reason expires"
        )
        key = identifier(fields.get("check"))
        if key in reviews:
            raise InputError("duplicate resolution for a check")
        review = {
            name: scalar(fields.get(name), name)
            for name in ("revision", "reviewer", "reference", "reason")
        }
        review["state"] = scalar(
            fields.get("state"), "state", ("acknowledged", "fixed", "exception")
        )
        if review["state"] == "exception":
            review["expires"] = day(fields.get("expires"))
        elif "expires" in fields:
            raise InputError("only exceptions have an expiry")
        reviews[key] = review
    return reviews


def lifecycle(samples: list[Sample]) -> tuple[str, set[str]]:
    state = "observed"
    incident: set[str] = set()
    recovered = False
    failed = False
    for sample in samples:
        if sample.outcome in PASSED:
            if failed:
                recovered = True
            incident.clear()
            state = "revalidated" if failed else "observed"
            failed = False
        else:
            incident.add(sample.revision)
            failed = failed or sample.outcome in FAILED
            if sample.outcome in FAILED and recovered:
                state = "reopened"
            elif state != "reopened":
                state = "open"
    return state, incident


def comparison(previous: list[Sample], actual: Sample, state: str) -> str:
    if state == "revalidated":
        return state
    if actual.outcome not in FAILED:
        return ""
    for sample in reversed(previous):
        if sample.outcome in FAILED:
            return "persistent"
        if sample.outcome in PASSED:
            return "reopened" if state == "reopened" else "new-failure"
    return "first-failure"


def verification(
    root: Path,
    catalog: Catalog,
    revision: str,
    policy: list[tuple[Rule, RuleResult]],
    previous: list[str],
    resolutions: str | None,
    as_of: str | None,
) -> tuple[list[dict[str, Any]], list[Finding]]:
    prior = history(root, previous, catalog.name, revision)
    reviews = read_resolutions(root, resolutions) if resolutions else {}
    today = day(as_of) if as_of else datetime.now(UTC).date().isoformat()
    current = observations(catalog, policy, revision)
    rows = []
    issues = []
    for check in sorted(current.keys() | prior.keys()):
        record = catalog.records.get(check.decision)
        samples = prior.get(check, [])
        actual = current.get(check)
        review = reviews.pop(check.id, None)
        row: dict[str, Any] = {
            **asdict(check),
            "id": check.id,
            "change": "",
            "history": [asdict(entry) for entry in samples],
        }
        if not actual:
            state = "superseded" if record and record.successors else "withdrawn"
            row.update(outcome="not-checked", contract="")
            if state == "withdrawn":
                issues.append(
                    Finding(
                        "warning",
                        "scope-reduced",
                        check.decision,
                        f"not checked: {check.kind} {check.name}",
                        check.target,
                    )
                )
        else:
            row.update(outcome=actual.outcome, contract=actual.contract)
            if check.kind != "rule":
                observed = catalog.get(check.decision).observations[check.target]
                row.update(fingerprint=observed.fingerprint, run=observed.run)
            start = max(
                (
                    index + 1
                    for index, sample in enumerate(samples)
                    if sample.contract != actual.contract
                ),
                default=0,
            )
            comparable = samples[start:]
            state, incident = lifecycle([*comparable, actual])
            row["change"] = comparison(comparable, actual, state)
            if start and start == len(samples):
                row["change"] = ""
                issues.append(
                    Finding("warning", "contract-changed", check.decision, check.name, check.target)
                )
                state = "changed"
            elif review and review["revision"] in incident:
                state = review["state"]
                if state == "exception" and review["expires"] <= today:
                    state = "expired"
                    issues.append(
                        Finding(
                            "warning", "exception-expired", check.decision, check.id, check.target
                        )
                    )
        if review:
            if review["revision"] not in {revision, *(entry.revision for entry in samples)}:
                raise InputError("resolution refers to an unknown revision for this check")
            row["resolution"] = review
            row["as_of"] = today
        row["state"] = state
        rows.append(row)
    if reviews:
        raise InputError("resolution refers to an unknown check")
    return rows, issues
