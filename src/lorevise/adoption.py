"""Opt-in setup and diagnostics for small, portable decision workspaces."""

from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

import yaml

from .catalog import Catalog, resolve_graph
from .model import InputError
from .parse import identifier, load_yaml, parse_note, read_text, relative, scalar, under
from .proposal import draft
from .workspace import DEFAULT_CONFIG, LEGACY_CONFIG, Workspace


def initialize(
    root: Path, name: str, notes: str, targets: list[str], adr: str | None, example: str | None
) -> None:
    root = root.resolve()
    config = root / DEFAULT_CONFIG
    workspace = Workspace(root)
    notes = relative(notes)
    folder = under(root, notes)
    if (
        workspace.contains(DEFAULT_CONFIG)
        or workspace.contains(LEGACY_CONFIG)
        or folder.exists()
        or any(folder.is_relative_to(root / name) for name in (DEFAULT_CONFIG, LEGACY_CONFIG))
    ):
        raise InputError("existing config or decisions directory; refusing to overwrite")
    sources = [{"path": notes}]
    if adr is not None:
        existing = under(root, relative(adr))
        if (
            not existing.is_dir()
            or folder.is_relative_to(existing)
            or existing.is_relative_to(folder)
        ):
            raise InputError("--adr-dir must be an existing directory separate from --notes")
        sources.append({"path": relative(adr), "format": "adr", "namespace": "ADR"})
    roots: dict[str, str] = {}
    for spec in targets or ["app=."]:
        key, _, value = spec.partition("=")
        key = identifier(key)
        if key.casefold() in {item.casefold() for item in roots}:
            raise InputError(f"duplicate target: {key}")
        if value != "." and not under(root, relative(value)).is_dir():
            raise InputError("target must be an existing directory or .")
        roots[key] = value if value == "." else relative(value)
    data = {"version": 1, "name": scalar(name, "name"), "sources": sources, "targets": roots}
    content = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    folder.mkdir(parents=True)
    if example:
        with (folder / "D-001.md").open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(example.replace("  app:", f"  {next(iter(roots))}:"))
    with config.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


def create_proposal(
    config: Path,
    catalog: Catalog,
    key: str,
    title: str,
    decision: str,
    *,
    level: str,
    reason: str | None,
    alternative: str | None,
    revisit: str | None,
    owner: str | None,
    risk: str,
    target: str | None,
    sources: list[str],
    tests: list[str],
    cases: list[str],
    behavior: str | None,
    notes: str | None,
    preview: bool,
    reassesses: str | None = None,
    supersedes: str | None = None,
) -> tuple[Path, str]:
    root = config.resolve().parent
    key = identifier(key)
    if key.casefold() in {name.casefold() for name in catalog.records}:
        raise InputError(f"duplicate decision ID: {key}")
    native = [
        relative(item["path"])
        for item in load_yaml(read_text(config))["sources"]
        if item.get("format", "native") == "native"
    ]
    if notes is None and len(native) == 1:
        notes = native[0]
    if not notes or notes not in native:
        raise InputError("select exactly one configured native directory with --notes")
    path = under(root, f"{notes}/{key}.md")
    if path.exists():
        raise InputError("refusing to overwrite an existing note")
    metadata: dict[str, Any] = {"level": level, "risk": risk}
    if reassesses is not None or supersedes is not None:
        if reassesses is not None and supersedes is not None:
            raise InputError("choose either --reassesses or --supersedes")
        original = identifier(reassesses if reassesses is not None else supersedes)
        if catalog.get(original).effective != "accepted":
            raise InputError("select an effective accepted decision")
        if not reason:
            raise InputError("explain the proposed change with --reason")
        if reassesses is not None:
            metadata["reassesses"] = original
        else:
            metadata["supersedes"] = [original]
    if owner is not None:
        metadata["owner"] = scalar(owner, "owner")
    if level != "L3" and (tests or cases or behavior):
        raise InputError("provide --level L3 for test mappings")
    if level == "L1":
        if target or sources:
            raise InputError("provide --level L2 or L3 for target links")
    else:
        if not target or target not in catalog.targets or not sources:
            raise InputError("provide a declared --target and at least one --source")
        location = catalog.targets[target]
        for entry in sources + tests:
            linked = under(root, (Path(location) / relative(entry)).as_posix())
            if not linked.is_file() or not linked.stat().st_size:
                raise InputError(f"missing or empty linked file: {entry}")
        link: dict[str, Any] = {"state": "located", "sources": sources}
        metadata["targets"] = {target: link}
        if level == "L3":
            if not tests or not cases:
                raise InputError("provide --test and --case for a verifiable proposal")
            link["tests"] = tests
            if behavior:
                metadata["invariants"] = [
                    {"id": identifier(behavior), "description": decision, "tests": {target: cases}}
                ]
            else:
                link["cases"] = cases
    note = draft(key, title, decision, reason, alternative, revisit, metadata)
    if supersedes is not None:
        decisions = {name: record.decision for name, record in catalog.records.items()}
        decisions[key] = parse_note(note, path.name, "native", "ADR")
        resolve_graph(decisions)
    if not preview:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(note)
    return path, note


def diagnose(catalog: Catalog, root: Path, revision: str | None) -> dict[str, Any]:
    levels = Counter(record.decision.level or "legacy" for record in catalog.records.values())
    evidence = Counter(
        item.verification
        for record in catalog.records.values()
        for item in record.observations.values()
    )
    findings = [asdict(item) for item in catalog.findings()]
    for key, folder in catalog.targets.items():
        if folder != "." and not under(root, folder).is_dir():
            findings.append(
                {
                    "code": "missing-root",
                    "severity": "error",
                    "target": key,
                    "decision": "-",
                    "detail": folder,
                }
            )
    return {
        "schema": 1,
        "workspace": catalog.name,
        "targets": list(catalog.targets),
        "decisions": len(catalog.records),
        "levels": dict(levels),
        "evidence": dict(evidence),
        "revision": revision,
        "findings": findings,
        "limits": "Link health is not proof of behavior. No tests executed.",
    }


def render_diagnosis(info: dict[str, Any]) -> str:
    lines = [
        f"{info['workspace']}: {info['decisions']} decisions · targets: "
        + (", ".join(info["targets"]) or "none"),
        info["limits"],
    ]
    for key in ("levels", "evidence"):
        summary = ", ".join(f"{name}: {count}" for name, count in sorted(info[key].items()))
        lines.append(f"{key}: {summary or 'none'}")
    if not info["revision"]:
        lines.append("Use --revision REV to include captured case results.")
    lines.extend(
        f"{item['severity']} {item['decision']} {item['target']} {item['code']}: {item['detail']}"
        for item in info["findings"]
    )
    return "\n".join(lines)
