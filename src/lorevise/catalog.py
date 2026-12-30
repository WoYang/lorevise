"""Rebuild a workspace from explicit local roots, without executing project code."""

import hashlib
import json
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any

from .adr import read_adrs, source_specs
from .evidence import behavior_matrix, load_run, with_results
from .model import Decision, Finding, InputError, Link, Observation, Record
from .parse import identifier, load_yaml, mapping, parse_note, relative, scalar
from .workspace import LEGACY_CONFIG, Workspace


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def observe(
    workspace: Workspace,
    note: Decision,
    target: str,
    location: str,
    link: Link,
    cache: dict[str, str],
) -> Observation:
    if link.state == "not-applicable":
        return Observation(link.state, "not-applicable")
    evidence = link.evidence
    paths = link.sources + link.tests + ((evidence.report,) if evidence else ())
    missing: list[str] = []
    files: dict[str, str] = {}
    if not workspace.directory(location):
        return Observation("unknown", "missing", missing=("target root",))
    for name in sorted(set(paths)):
        path = (Path(location) / name).as_posix()
        if path not in cache:
            cache[path] = workspace.digest(path)
        if not cache[path]:
            missing.append(name)
            continue
        files[name] = cache[path]
    if missing:
        return Observation("review", "missing", missing=tuple(missing))
    state = "linked" if link.tests else "unverified"
    digest = ""
    if evidence or link.cases:
        intent = asdict(note)
        del intent["targets"]
        if not note.metadata_source:
            del intent["metadata_source"]
        if not note.reassesses:
            del intent["reassesses"]
        if not note.level:
            del intent["level"]
        if not note.invariants:
            del intent["invariants"]
        else:
            for rule in intent["invariants"]:
                rule["tests"] = rule["tests"].get(target, ())
        declaration = asdict(link)
        if evidence:
            del declaration["cases"]
            del declaration["evidence"]["fingerprint"]
        payload = ["decisionkit/1", intent, target, location, declaration, files]
        digest = hashlib.sha256(canonical(payload)).hexdigest()
    if evidence:
        if not evidence.fingerprint:
            state = "unbound"
        elif digest != evidence.fingerprint:
            state = "stale"
        else:
            state = f"reported-{evidence.result}"
    return Observation(link.state, state, digest, tuple(missing))


def read_notes(
    workspace: Workspace,
    config: dict[str, Any],
    allow_deleted: bool,
    source_texts: dict[str, str] | None = None,
) -> tuple[dict[str, Decision], dict[str, tuple[Finding, ...]]]:
    notes: dict[str, Decision] = {}
    diagnostics: dict[str, tuple[Finding, ...]] = {}
    ids: set[str] = set()

    def register(note: Decision, text: str) -> None:
        if note.id.casefold() in ids:
            raise InputError(f"{note.source}: duplicate decision ID {note.id}")
        ids.add(note.id.casefold())
        notes[note.id] = note
        if source_texts is not None:
            source_texts[note.id] = text

    for source in source_specs(config):
        name = source["path"]
        if not workspace.directory(name) and not allow_deleted:
            raise InputError(f"missing source directory: {name}")
        if source["format"] == "adr":
            for item in read_adrs(workspace, source):
                register(item.note, item.original)
                diagnostics[item.note.id] = item.findings
            continue
        for path in workspace.documents(name):
            try:
                text = workspace.text(relative(path))
                note = parse_note(text, path, "native", source["namespace"])
            except InputError as exc:
                raise InputError(f"{path}: {exc}") from exc
            register(note, text)
    return notes, diagnostics


def resolve_graph(notes: dict[str, Decision]) -> tuple[list[str], dict[str, list[str]]]:
    graph = {note.id: note.depends_on + note.supersedes for note in notes.values()}
    try:
        order = [key for key in TopologicalSorter(graph).static_order() if key in notes]
    except CycleError as exc:
        raise InputError("relation cycle: " + " -> ".join(exc.args[1])) from exc
    successors: dict[str, list[str]] = defaultdict(list)
    for note in notes.values():
        if note.review_status in ("accepted", "superseded"):
            for replaced in note.supersedes:
                successors[replaced].append(note.id)
    return order, successors


@dataclass
class Catalog:
    name: str
    targets: dict[str, str]
    records: dict[str, Record]
    source_texts: dict[str, str] = field(default_factory=dict, repr=False)

    @classmethod
    def load(
        cls, path: Path, revision: str | None = None, *, include_source: bool = False
    ) -> "Catalog":
        if path.is_symlink():
            raise InputError("expected a regular configuration file")
        return cls.build(
            Workspace(path.resolve().parent),
            path.name,
            revision=revision,
            include_source=include_source,
        )

    @classmethod
    def build(
        cls,
        workspace: Workspace,
        filename: str,
        *,
        allow_deleted: bool = False,
        revision: str | None = None,
        include_source: bool = False,
    ) -> "Catalog":
        config = mapping(
            load_yaml(workspace.text(filename)), "workspace", "version name sources targets"
        )
        if config.get("version") != "1":
            raise InputError("expected version: 1")
        workspace_name = scalar(config.get("name"), "name")
        targets = {
            identifier(key): relative(value) if value != "." else "."
            for key, value in mapping(config.get("targets", {}), "targets").items()
        }
        for location in targets.values():
            workspace.directory(location)
        source_texts: dict[str, str] = {}
        notes, diagnostics = read_notes(
            workspace, config, allow_deleted, source_texts if include_source else None
        )
        runs: dict[str, dict[str, Any]] = {}
        if revision is not None:
            revision = scalar(revision, "revision")
        order, successors = resolve_graph(notes)
        records: dict[str, Record] = {}
        cache: dict[str, str] = {}
        for key in order:
            note = notes[key]
            findings = list(diagnostics.get(key, ()))
            if note.reassesses and note.reassesses not in notes:
                findings.append(Finding("error", "broken-reference", key, note.reassesses))
            for related in note.depends_on + note.supersedes:
                if related not in notes:
                    findings.append(Finding("error", "broken-reference", key, related))
            next_ids = tuple(sorted(successors.get(key, ())))
            effective = "superseded" if next_ids else note.review_status
            if effective == "superseded" and not next_ids:
                findings.append(Finding("warning", "no-successor", key, note.source))
            if len(next_ids) > 1:
                findings.append(Finding("warning", "multiple-successors", key, ", ".join(next_ids)))
            if effective == "accepted":
                for dependency in note.depends_on:
                    if dependency in records and not records[dependency].current:
                        active = records[dependency].effective == "accepted"
                        code = "unreliable-dependency" if active else "inactive-dependency"
                        findings.append(Finding("warning", code, key, dependency))
                if not note.targets and note.level != "L1":
                    findings.append(Finding("warning", "no-targets", key, note.source))
            observations: dict[str, Observation] = {}
            for target, link in sorted(note.targets.items()):
                if target not in targets:
                    raise InputError(f"{key}: undeclared target {target}")
                observed = observe(workspace, note, target, targets[target], link, cache)
                if revision and link.cases and observed.fingerprint:
                    if target not in runs:
                        runs[target] = load_run(
                            workspace.root, target, legacy=filename == LEGACY_CONFIG
                        )
                    observed = with_results(observed, link.cases, key, revision, runs[target])
                observations[target] = observed
                status = observed.verification
                if status == "missing":
                    findings.append(
                        Finding("error", "missing-link", key, ", ".join(observed.missing), target)
                    )
                elif status in (
                    "stale",
                    "unbound",
                    "reported-failed",
                    "reported-blocked",
                    "reported-skipped",
                    "unknown",
                ):
                    findings.append(Finding("warning", status, key, note.source, target))
                elif effective == "accepted" and status == "unverified" and note.level != "L2":
                    findings.append(Finding("warning", "no-tests", key, note.source, target))
            behaviors = behavior_matrix(note, targets, observations)
            if effective == "accepted":
                for behavior_id, behavior in behaviors.items():
                    for name, value in behavior.targets.items():
                        if value == "unmapped":
                            findings.append(
                                Finding("warning", "unmapped-behavior", key, behavior_id, name)
                            )
            records[key] = Record(
                note, effective, next_ids, observations, tuple(sorted(findings)), behaviors
            )
        return cls(workspace_name, targets, dict(sorted(records.items())), source_texts)

    def get(self, key: str) -> Record:
        if key not in self.records:
            raise InputError(f"unknown decision: {key}")
        return self.records[key]

    def findings(self) -> list[Finding]:
        if not self.records:
            return [Finding("warning", "empty", "-", "No decisions found")]
        return [issue for record in self.records.values() for issue in record.findings]

    def export(self) -> dict[str, Any]:
        return {
            "schema": 1,
            "name": self.name,
            "targets": list(self.targets),
            "records": [asdict(record) for record in self.records.values()],
            "findings": [asdict(issue) for issue in self.findings()],
        }

    def search(
        self,
        query: str,
        history: bool = False,
        limit: int | None = None,
        *,
        mode: str = "reference",
    ) -> list[Record]:
        if mode not in ("reference", "review", "history") or (history and mode != "reference"):
            raise InputError("choose --mode or --all, not both")
        if limit is None and mode == "reference":
            limit = 3
        if history:
            mode = "history"
        terms = set(query.casefold().split())
        if not terms or (limit is not None and limit < 1):
            raise InputError("search needs text and a positive limit")
        results: list[tuple[int, int, str]] = []
        for key, record in self.records.items():
            if mode == "reference" and not record.current:
                continue
            if mode == "review" and record.effective != "accepted":
                continue
            note = record.decision
            primary = " ".join((key, note.title, note.area, *note.tags)).casefold()
            rules = (f"{rule.id} {rule.description}" for rule in note.invariants)
            cases = (case for link in note.targets.values() for case in link.cases)
            text = " ".join(
                (primary, note.source, *note.sections.values(), *rules, *cases)
            ).casefold()
            if all(term in text for term in terms):
                score = 10 * (key.casefold() in terms) + sum(term in primary for term in terms)
                priority = (
                    ("critical", "high", "normal").index(record.priority) if mode == "review" else 0
                )
                results.append((priority, -score, key))
        return [self.records[key] for _, _, key in sorted(results)[:limit]]

    def links(self, record: Record) -> list[str]:
        paths = [record.decision.source]
        if record.decision.metadata_source:
            paths.append(record.decision.metadata_source)
        for target, link in record.decision.targets.items():
            assets = link.sources + link.tests + ((link.evidence.report,) if link.evidence else ())
            paths.extend((Path(self.targets[target]) / asset).as_posix() for asset in assets)
        return paths

    def related(self, path: str) -> list[Record]:
        needle = relative(path)
        return [
            record
            for record in self.records.values()
            if any(item == needle or item.startswith(needle + "/") for item in self.links(record))
        ]

    def impact(self, key: str) -> list[Record]:
        self.get(key)
        reverse: dict[str, list[str]] = defaultdict(list)
        for record in self.records.values():
            note = record.decision
            for source in note.depends_on + note.supersedes:
                reverse[source].append(note.id)
        pending = deque([key])
        found = {key}
        result = []
        while pending:
            for child in reverse[pending.popleft()]:
                if child not in found:
                    result.append(self.records[child])
                    pending.append(child)
                    found.add(child)
        return result
