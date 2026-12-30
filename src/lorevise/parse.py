"""Bounded, data-only input parsing for native notes and conventional ADRs."""

import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path, PureWindowsPath
from typing import Any

import yaml

from .model import Decision, Evidence, InputError, Invariant, Link

IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
STATES = ("proposed", "accepted", "rejected", "archived", "superseded")
MAX_DOCUMENT = 512 * 1024


def read_text(path: Path) -> str:
    if not path.is_file():
        raise InputError(f"not a regular file: {path.name}")
    with path.open("rb") as stream:
        raw = stream.read(MAX_DOCUMENT + 1)
    return decode_document(raw, path.name)


def decode_document(raw: bytes, name: str) -> str:
    if len(raw) > MAX_DOCUMENT:
        raise InputError(f"document over 512 KiB: {name}")
    text = raw.decode("utf-8-sig")
    if any(ord(char) < 32 and char not in "\n\t\r" for char in text):
        raise InputError("control character in document")
    return text.replace("\r\n", "\n")


def mapping(value: Any, name: str, allowed: str = "") -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputError(f"{name} must be a mapping")
    if allowed and (unknown := sorted(set(value) - set(allowed.split()))):
        raise InputError(f"{name}: unsupported key {unknown[0]!r}")
    return value


def scalar(value: Any, name: str, choices: tuple[str, ...] = ()) -> str:
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise InputError(f"{name} must be nonempty single-line text")
    result = value.strip()
    if choices and result not in choices:
        raise InputError(f"{name} must be one of {', '.join(choices)}")
    return result


def identifier(value: Any) -> str:
    text = scalar(value, "identifier")
    if not IDENTIFIER.fullmatch(text):
        raise InputError(f"invalid identifier: {text!r}")
    return text


def relative(value: Any) -> str:
    text = scalar(value, "path")
    parts = text.split("/")
    if (
        PureWindowsPath(text).drive
        or "\\" in text
        or ":" in text
        or any(
            part in ("", ".", "..") or part.lower() == ".git" or part.rstrip(" .") != part
            for part in parts
        )
    ):
        raise InputError(f"expected a workspace-relative POSIX path: {text!r}")
    return text


def under(root: Path, name: str) -> Path:
    path = root
    for part in relative(name).split("/"):
        path /= part
        if path.is_symlink():
            raise InputError(f"symlink is not allowed: {name}")
    if not path.resolve().is_relative_to(root.resolve()):
        raise InputError(f"outside workspace: {name}")
    return path


def load_yaml(text: str) -> dict[str, Any]:
    """Accept only plain sequences, string-keyed maps and scalars, never constructors."""
    seen: set[int] = set()

    def visit(node: yaml.Node, depth: int) -> Any:
        if depth > 16 or id(node) in seen or len(seen) >= 10000:
            raise InputError("YAML aliases or excessive nesting/size")
        seen.add(id(node))
        if isinstance(node, yaml.ScalarNode):
            return node.value
        if isinstance(node, yaml.SequenceNode):
            return [visit(item, depth + 1) for item in node.value]
        if not isinstance(node, yaml.MappingNode):
            raise InputError("invalid YAML node")
        result: dict[str, Any] = {}
        for key, value in node.value:
            label = scalar(visit(key, depth + 1), "key")
            if label in result or label == "<<":
                raise InputError(f"duplicate or merge key: {label}")
            result[label] = visit(value, depth + 1)
        return result

    try:
        tree = yaml.compose(text, Loader=yaml.BaseLoader)
    except (yaml.YAMLError, RecursionError) as exc:
        mark = getattr(exc, "problem_mark", None)
        line = f" at line {mark.line + 1}" if mark else ""
        raise InputError(f"invalid YAML{line}") from exc
    if not tree:
        raise InputError("empty YAML")
    return mapping(visit(tree, 0), "metadata")


def day(value: Any) -> str:
    text = scalar(value, "date")
    try:
        if date.fromisoformat(text).isoformat() != text:
            raise ValueError
    except ValueError as exc:
        raise InputError("expected YYYY-MM-DD") from exc
    return text


def strings(data: dict[str, Any], key: str) -> tuple[str, ...]:
    raw = data.get(key, [])
    if not isinstance(raw, list):
        raise InputError(f"{key} must be a list")
    values = tuple(scalar(item, key) for item in raw)
    if len(values) != len(set(values)):
        raise InputError(f"duplicate value in {key}")
    return values


def parse_link(raw: Any) -> Link:
    data = mapping(raw, "target", "state sources tests evidence cases")
    state = scalar(data.get("state"), "state", ("planned", "located", "not-applicable", "unknown"))
    sources = tuple(map(relative, strings(data, "sources")))
    tests = tuple(map(relative, strings(data, "tests")))
    evidence = None
    if "evidence" in data:
        meta = mapping(
            data["evidence"], "evidence", "result report observed environment fingerprint"
        )
        digest = meta.get("fingerprint", "")
        if not isinstance(digest, str) or (digest and not re.fullmatch(r"[a-f0-9]{64}", digest)):
            raise InputError("fingerprint must be a lowercase SHA-256 digest")
        evidence = Evidence(
            scalar(meta.get("result"), "result", ("passed", "failed", "blocked")),
            relative(meta.get("report")),
            scalar(meta.get("environment"), "environment"),
            day(meta.get("observed")),
            digest,
        )
    if state == "located" and not sources:
        raise InputError("located requires sources")
    if state == "not-applicable" and (sources or tests or evidence):
        raise InputError("not-applicable cannot have links")
    if evidence and (not tests or state != "located"):
        raise InputError("evidence requires located sources and tests")
    cases = strings(data, "cases")
    if cases and (evidence or not tests or state != "located"):
        raise InputError("cases require located sources, tests and no manual evidence")
    return Link(state, sources, tests, evidence, cases)


def parse_invariants(raw: Any, links: dict[str, Link]) -> tuple[Invariant, ...]:
    if not isinstance(raw, list):
        raise InputError("invariants must be a list")
    items: list[Invariant] = []
    seen = set()
    for item in raw:
        data = mapping(item, "invariant", "id description tests")
        key = identifier(data.get("id"))
        if key.casefold() in seen:
            raise InputError(f"duplicate invariant ID: {key}")
        seen.add(key.casefold())
        tests = mapping(data.get("tests", {}), "invariant tests")
        bindings = {}
        for name in tests:
            cases = strings(tests, name)
            link = links.get(name)
            if not cases or not link or not link.tests or link.state != "located" or link.evidence:
                raise InputError(f"{key}: map nonempty cases to a located test target: {name}")
            bindings[name] = cases
            links[name] = replace(link, cases=tuple(dict.fromkeys(link.cases + cases)))
        items.append(Invariant(key, scalar(data.get("description"), "description"), bindings))
    return tuple(items)


SECTION_NAMES = (
    "context",
    "decision",
    "alternatives",
    "assumptions",
    "revisit when",
    "consequences",
)
ADR_HEADINGS = {
    "状态": "status",
    "背景": "context",
    "决策": "decision",
    "备选方案": "alternatives",
    "前提条件": "assumptions",
    "成立前提": "assumptions",
    "后果": "consequences",
    "重新准入条件": "revisit when",
    "重新评估条件": "revisit when",
    "复核条件": "revisit when",
    "验证": "verification",
    "considered options": "alternatives",
}


@dataclass(frozen=True)
class Sections:
    title: str
    parts: dict[str, str]
    statuses: tuple[str, ...]
    unsupported: tuple[str, ...]
    repeated_decision: bool

    def adr_status(self, aliases: dict[str, str]) -> tuple[str, str]:
        if not self.statuses:
            return "proposed", "missing-status"
        if len(self.statuses) != 1:
            return "proposed", "ambiguous-status"
        value = self.statuses[0]
        status = aliases.get(value, value)
        if status not in STATES:
            return "proposed", "unknown-status"
        return status, ""


def sections(body: str, headings: dict[str, str] | None = None) -> Sections:
    title = ""
    heading = ""
    fence = ""
    names = SECTION_NAMES if headings is None else (*SECTION_NAMES, "verification")
    statuses: list[list[str]] = []
    unsupported: set[str] = set()
    decisions = 0
    chunks: dict[str, list[str]] = {}
    for line in body.splitlines():
        if not fence and (match := re.match(r"^ {0,3}(`{3,}|~{3,})", line)):
            fence = match[1]
        elif fence and line.strip().startswith(fence) and not line.strip().strip(fence[0]):
            fence = ""
        elif not fence and line.startswith("# ") and not title:
            title = scalar(line[2:], "title")
            continue
        elif not fence and line.startswith("## "):
            original = line[3:].strip()
            heading = original.casefold()
            if headings is not None:
                heading = headings.get(heading, heading)
            if heading == "status":
                statuses.append([])
            elif heading == "decision":
                decisions += 1
            elif heading not in names:
                unsupported.add(original)
            continue
        elif (
            headings is not None
            and not fence
            and (match := re.match(r"^(?:status|状态)\s*[:\uff1a](.*)$", line, re.IGNORECASE))
        ):
            if not heading:
                statuses.append([match[1]])
                continue
            if heading != "status":
                statuses.append([])
        if heading == "status":
            statuses[-1].append(line)
        elif heading in names:
            chunks.setdefault(heading, []).append(line)
    return Sections(
        title,
        {key: "\n".join(chunks[key]).strip() for key in names if key in chunks},
        tuple("\n".join(lines).strip().casefold() for lines in statuses),
        tuple(sorted(unsupported)),
        decisions > 1,
    )


def parse_note(text: str, path: str, adapter: str, namespace: str) -> Decision:
    if adapter == "adr":
        parsed = sections(text, ADR_HEADINGS)
        status, _ = parsed.adr_status({})
        return Decision(
            identifier(f"{namespace}-{Path(path).stem}"),
            parsed.title or Path(path).stem,
            status,
            path,
            sections=parsed.parts,
        )
    if not text.startswith("---\n"):
        raise InputError("missing YAML front matter")
    header, delimiter, body = text[4:].partition("\n---\n")
    if not delimiter:
        raise InputError("unclosed front matter")
    data = mapping(
        load_yaml(header),
        "note",
        "id status date area owner risk tags depends_on supersedes targets invariants level reassesses",
    )
    parsed = sections(body)
    if not parsed.title or not parsed.parts.get("decision"):
        raise InputError("a # title and ## Decision are required")
    return decision_from_fields(data, parsed.title, parsed.parts, path)


def decision_from_fields(
    data: dict[str, Any], title: str, parts: dict[str, str], path: str, metadata_source: str = ""
) -> Decision:
    key = identifier(data.get("id"))
    status = scalar(data.get("status"), "status", STATES)
    reassesses = identifier(data["reassesses"]) if "reassesses" in data else ""
    if reassesses:
        if reassesses.casefold() == key.casefold() or data.get("supersedes"):
            raise InputError("a reassessment cannot reference itself or replace a decision")
        if status not in ("proposed", "archived", "rejected"):
            raise InputError("a reassessment can only be proposed, archived or rejected")
        if not parts.get("context"):
            raise InputError("a reassessment requires Context explaining why")
    targets = mapping(data.get("targets", {}), "targets")
    links = {identifier(key): parse_link(value) for key, value in targets.items()}
    invariants = parse_invariants(data.get("invariants", []), links)
    level = scalar(data["level"], "level", ("L1", "L2", "L3")) if "level" in data else ""
    if level == "L1" and (links or invariants):
        raise InputError("use L2 or L3 for scoped decisions")
    if level in ("L2", "L3"):
        if not data.get("owner") or not parts.get("revisit when"):
            raise InputError("L2 and L3 require an owner and Revisit when")
        if not any(link.state == "located" for link in links.values()):
            raise InputError("L2 and L3 require a located source")
        if level == "L3" and not any(link.cases or link.evidence for link in links.values()):
            raise InputError("L3 requires named test cases or a manual evidence declaration")
    return Decision(
        id=key,
        title=title,
        status=status,
        source=path,
        date=day(data["date"]) if "date" in data else "",
        area=scalar(data.get("area", "General"), "area"),
        risk=scalar(data.get("risk", "normal"), "risk", ("normal", "high", "critical")),
        owner=scalar(data["owner"], "owner") if "owner" in data else "",
        tags=strings(data, "tags"),
        depends_on=tuple(map(identifier, strings(data, "depends_on"))),
        supersedes=tuple(map(identifier, strings(data, "supersedes"))),
        sections=parts,
        targets=links,
        invariants=invariants,
        level=level,
        reassesses=reassesses,
        metadata_source=metadata_source,
    )
