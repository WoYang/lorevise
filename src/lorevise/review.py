"""Risk-oriented views of declared intent, never verdicts on runtime behavior."""

from dataclasses import asdict
from typing import Any

from .model import Record


def review_row(record: Record) -> dict[str, Any]:
    note = record.decision
    return {
        "id": note.id,
        "title": note.title,
        "source": note.source,
        **({"metadata_source": note.metadata_source} if note.metadata_source else {}),
        "status": record.effective,
        "risk": note.risk,
        "owner": note.owner,
        "assumptions": note.sections.get("assumptions", ""),
        "priority": record.priority,
        "behaviors": {key: asdict(value) for key, value in record.behaviors.items()},
        "intent": note.sections.get("decision", ""),
        "alternatives": note.sections.get("alternatives", ""),
        "revisit": note.sections.get("revisit when", ""),
        "targets": {
            name: {
                **asdict(observed),
                "sources": note.targets[name].sources,
                "tests": note.targets[name].tests,
                "case_ids": note.targets[name].cases,
            }
            for name, observed in record.observations.items()
        },
        "findings": [asdict(finding) for finding in record.findings],
    }


def presentation_rows(report: dict[str, Any], *, full: bool) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = report["decisions"]
    if full:
        return rows
    return sorted(rows, key=lambda row: (row["tier"] != "required", not row["paths"]))


def deferred_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        **{key: row[key] for key in ("id", "title", "tier", "priority", "distance", "via")},
        "warnings": sorted({item["code"] for item in row["findings"]}),
    }


def render_deferred(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return []
    lines = []
    references = 0
    for row in rows:
        if row["tier"] == "reference":
            references += 1
            continue
        warnings = ", ".join(row["warnings"])
        suffix = f" · {warnings}" if warnings else ""
        lines.append(
            f"Recommended: {row['id']} {row['title']} · via {', '.join(row['via'])}{suffix}"
        )
    if references:
        lines.append(f"Reference only: {references} more distant decisions.")
    lines.append("Use --full to expand all matches and checks.")
    return lines


def behavior_lines(record: dict[str, Any]) -> list[str]:
    lines = []
    for key, item in record.items():
        states = ", ".join(f"{name}: {status}" for name, status in item["targets"].items())
        lines.append(f"  {key} · {item['description']} · {states}")
    return lines


def render_row(row: dict[str, Any]) -> str:
    lines = [
        f"{row['priority'].upper()} {row['id']} [{row['status']}] {row['title']} · {row['source']}"
    ]
    if row.get("tier") == "required":
        match = "direct" if row["paths"] else "indirect"
        lines[0] = f"Required ({match}): {lines[0]}"
    if row.get("metadata_source"):
        lines.append(f"  Metadata: {row['metadata_source']}")
    for key in ("intent", "alternatives", "assumptions", "revisit"):
        if row[key]:
            lines.append(f"  {key}: {row[key]}")
    for name, target in row["targets"].items():
        tests = ", ".join(target["tests"]) or "none declared"
        lines.append(
            f"  {name}: {target['implementation']} / {target['verification']} · tests: {tests}"
        )
        for case in target["case_ids"]:
            lines.append(f"    {case}: {target['cases'].get(case, 'unknown')}")
    lines.extend(behavior_lines(row["behaviors"]))
    lines.extend(f"  {item['code']}: {item['detail']}" for item in row["findings"])
    return "\n".join(lines)
