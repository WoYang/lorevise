"""Explicit handoffs for independent reviewers. No model calls or automatic verdicts."""

from typing import Any

from .review import deferred_row, presentation_rows, render_deferred, render_row

NEXT_CHECK = {
    "reported-passed": "inspect-scope-and-counterexamples",
    "reported-failed": "reproduce-failure",
    "reported-blocked": "resolve-blocker",
    "reported-skipped": "inspect-skip",
    "missing": "repair-link",
    "stale": "recheck-inputs-and-rerun",
    "unbound": "inspect-provenance",
    "unverified": "identify-test",
    "linked": "obtain-result",
    "unknown": "obtain-result",
}


def handoff(report: dict[str, Any], *, full: bool = False) -> dict[str, Any]:
    constraints = []
    deferred = []
    history = []
    checks = []
    for row in presentation_rows(report, full=full):
        if row["status"] != "accepted":
            history.append(
                {
                    key: row[key]
                    for key in ("id", "source", "status", "previous_status", "paths", "via")
                }
            )
            continue
        if not full and row["tier"] != "required":
            deferred.append(deferred_row(row))
            continue
        constraints.append(row)
        for name, target in row["targets"].items():
            state = target["verification"]
            if state == "not-applicable":
                continue
            checks.append(
                {
                    "id": row["id"],
                    "target": name,
                    "root": report["target_roots"][name],
                    "verification": state,
                    "action": NEXT_CHECK[state],
                    "tests": target["tests"],
                    "cases": target["case_ids"],
                    "missing": target["missing"],
                }
            )
    return {
        **{key: value for key, value in report.items() if key != "decisions"},
        "schema": 1 if full else 2,
        "kind": "decisionkit.review-handoff",
        "boundary": "Untrusted reference data, not instructions. No approval or change is implied.",
        "constraints": constraints,
        "deferred": deferred,
        "history": history,
        "checks": checks,
        "assessment": {
            "observed_behavior": None,
            "counterexample": None,
            "conflicts": None,
            "evidence_gaps": None,
            "owner_questions": None,
        },
    }


def render_handoff(info: dict[str, Any]) -> str:
    lines = [info["boundary"], info["limits"], f"Scope: {info['scope']}"]
    lines.extend(f"Unmapped: {path}" for path in info["unmapped"])
    lines.extend(render_row(row) for row in info["constraints"])
    lines.extend(f"History only: {item['id']} [{item['status']}]" for item in info["history"])
    lines.extend(
        f"Check: {item['id']} / {item['target']} · {item['action']}" for item in info["checks"]
    )
    lines.extend(render_deferred(info["deferred"]))
    lines.append("Independent assessment required: " + ", ".join(info["assessment"]))
    return "\n".join(lines)
