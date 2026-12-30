"""Read existing Markdown in place. Only the document can declare intent and status."""

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .model import Decision, Finding, InputError
from .parse import (
    ADR_HEADINGS,
    IDENTIFIER,
    SECTION_NAMES,
    STATES,
    decision_from_fields,
    identifier,
    load_yaml,
    mapping,
    relative,
    scalar,
    sections,
)
from .workspace import Workspace


def source_specs(config: dict[str, Any]) -> Iterator[dict[str, Any]]:
    sources = config.get("sources")
    if not isinstance(sources, list) or not sources:
        raise InputError("sources must be a nonempty list")
    for raw in sources:
        source = mapping(raw, "source")
        adapter = scalar(source.get("format", "native"), "format", ("native", "adr"))
        allowed = "path format namespace"
        if adapter == "adr":
            allowed += " metadata headings status_aliases"
        mapping(source, "source", allowed)
        yield {
            **source,
            "path": relative(source.get("path")),
            "format": adapter,
            "namespace": identifier(source.get("namespace", "ADR")),
        }


def aliases(source: dict[str, Any], field: str, choices: tuple[str, ...]) -> dict[str, str]:
    result = ADR_HEADINGS.copy() if field == "headings" else {}
    for label, destination in mapping(source.get(field, {}), field).items():
        key = label.casefold()
        if key in result or key in choices:
            raise InputError(f"{field}: duplicate or reserved alias {label!r}")
        result[key] = scalar(scalar(destination, field).casefold(), field, choices)
    return result


def read_metadata(
    workspace: Workspace, folder: str, documents: set[str]
) -> dict[str, tuple[str, dict[str, Any]]]:
    if not workspace.directory(folder):
        raise InputError(f"missing metadata directory: {folder}")
    result: dict[str, tuple[str, dict[str, Any]]] = {}
    for path in workspace.documents(folder, (".yaml", ".yml")):
        try:
            data = mapping(
                load_yaml(workspace.text(relative(path))),
                "ADR metadata",
                "document id owner area risk date tags level depends_on targets invariants revisit",
            )
            document = relative(data.pop("document", None))
            if document not in documents:
                raise InputError(f"document not in this ADR source: {document}")
            if document in result:
                raise InputError(f"duplicate metadata for document {document}")
            data["id"] = identifier(data.get("id"))
            result[document] = (path, data)
        except InputError as exc:
            raise InputError(f"{path}: {exc}") from exc
    return result


@dataclass(frozen=True)
class Adr:
    note: Decision
    original: str
    findings: tuple[Finding, ...]
    unsupported: tuple[str, ...]


def read_adrs(
    workspace: Workspace, source: dict[str, Any], *, preflight: bool = False
) -> Iterator[Adr]:
    headings = aliases(source, "headings", (*SECTION_NAMES, "verification", "status"))
    statuses = aliases(source, "status_aliases", STATES)
    paths = workspace.documents(source["path"])
    metadata = (
        read_metadata(workspace, relative(source["metadata"]), set(paths))
        if "metadata" in source
        else {}
    )
    for path in paths:
        meta_path, fields = metadata.get(path, ("", {}))
        try:
            original = workspace.text(relative(path))
            parsed = sections(original, headings)
            key = fields.get("id", f"{source['namespace']}-{Path(path).stem}")
            findings: list[Finding] = []
            if preflight and not IDENTIFIER.fullmatch(key):
                findings.append(Finding("error", "invalid-id", key, path))
                key = "unassigned"
            status, issue = parsed.adr_status(statuses)
            if issue:
                findings.append(Finding("warning", issue, key, path))
            parts = parsed.parts
            if parsed.repeated_decision:
                parts.pop("decision", None)
                findings.append(Finding("error", "ambiguous-decision", key, path))
            elif not parts.get("decision"):
                severity = "error" if status == "accepted" else "warning"
                findings.append(Finding(severity, "missing-decision", key, path))
            if "revisit" in fields:
                if parts.get("revisit when"):
                    raise InputError("revisit already supplied by the document")
                parts["revisit when"] = scalar(fields["revisit"], "revisit")
            note = decision_from_fields(
                {**fields, "id": key, "status": status},
                parsed.title or Path(path).stem,
                parts,
                path,
                meta_path,
            )
        except InputError as exc:
            raise InputError(f"{path}{' + ' + meta_path if meta_path else ''}: {exc}") from exc
        yield Adr(note, original, tuple(findings), parsed.unsupported)


def inspect_adrs(directory: str, config: Path | None) -> dict[str, Any]:
    directory = relative(directory.rstrip("/"))
    workspace = Workspace(Path.cwd() if config is None else config.resolve().parent)
    if not workspace.directory(directory):
        raise InputError(f"missing ADR directory: {directory}")
    if config is None:
        source = {"path": directory, "namespace": "ADR"}
    else:
        if config.is_symlink():
            raise InputError("expected a regular configuration file")
        data = load_yaml(workspace.text(config.name))
        if data.get("version") != "1":
            raise InputError("expected version: 1")
        matches = [
            item
            for item in source_specs(data)
            if item["format"] == "adr" and item["path"] == directory
        ]
        if len(matches) != 1:
            raise InputError("select exactly one configured ADR source")
        source = matches[0]
    rows: list[dict[str, Any]] = []
    numbers: Counter[str] = Counter()
    ids: Counter[str] = Counter()
    for item in read_adrs(workspace, source, preflight=True):
        note = item.note
        issues = [finding.code for finding in item.findings]
        if item.unsupported:
            issues.append("unsupported-heading")
        if not any(link.sources for link in note.targets.values()):
            issues.append("unmapped")
        key = "" if "invalid-id" in issues else note.id
        match = re.match(r"[0-9]+", Path(note.source).stem)
        number = (match[0].lstrip("0") or "0") if match else ""
        ids[key.casefold()] += 1
        numbers[number] += 1
        rows.append(
            {
                "source": note.source,
                "metadata_source": note.metadata_source,
                "id": key,
                "number": number,
                "recognized_status": not any(code.endswith("-status") for code in issues),
                "has_decision": bool(note.sections.get("decision")),
                "declared": note.status,
                "status": note.review_status,
                "unsupported_headings": item.unsupported,
                "issues": issues,
            }
        )
    for row in rows:
        if row["number"] and numbers[row["number"]] > 1:
            row["issues"].append("duplicate-number")
        if row["id"] and ids[row["id"].casefold()] > 1:
            row["issues"].append("duplicate-id")
    return {
        "schema": 1,
        "directory": directory,
        "summary": {
            "documents": len(rows),
            "recognized_status": sum(row["recognized_status"] for row in rows),
            "structured_decisions": sum(row["has_decision"] for row in rows),
            "mapped_sources": sum("unmapped" not in row["issues"] for row in rows),
            "needs_review": sum(bool(row["issues"]) for row in rows),
        },
        "records": rows,
    }


def render_inspection(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        f"ADR compatibility: {report['directory']}",
        f"Documents: {summary['documents']} · Recognized status: {summary['recognized_status']} · "
        f"Structured decisions: {summary['structured_decisions']} · "
        f"Declared source mappings: {summary['mapped_sources']}",
    ]
    if not report["records"]:
        lines.append("empty: no Markdown records found")
    for row in report["records"]:
        details = ", ".join(row["issues"])
        if row["unsupported_headings"]:
            details += " (" + ", ".join(row["unsupported_headings"]) + ")"
        lines.append(f"{row['source']} · {row['id'] or '-'} [{row['status']}] {details}".rstrip())
    lines.append("Read only. No source files checked, tests run or decisions approved.")
    return "\n".join(lines)
