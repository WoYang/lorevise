"""Bind externally run test cases to an explicit pre-run snapshot. No test execution."""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from xml.etree import ElementTree

from .model import Behavior, Decision, InputError, Observation
from .parse import identifier, mapping, relative, scalar, under

if TYPE_CHECKING:
    from .catalog import Catalog

LIMIT = 8 * 1024 * 1024
GENERATOR = "lorevise"
READABLE_GENERATORS = (GENERATOR, "decisionkit")
RESULTS = ("failed", "blocked", "unknown", "skipped", "passed")


def read_data(path: Path) -> bytes:
    if not path.is_file():
        raise InputError(f"expected a regular file: {path.name}")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise InputError("evidence exceeds 8 MiB")
    return raw


def parse_json(raw: bytes) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        if len(pairs) != len(dict(pairs)):
            raise InputError("duplicate JSON key")
        return dict(pairs)

    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as exc:
        raise InputError("invalid JSON report") from exc
    return mapping(data, "report")


def junit(raw: bytes) -> list[dict[str, str]]:
    text = raw.decode("utf-8-sig")
    if "\x00" in text or re.search(r"<!\s*(DOCTYPE|ENTITY)", text, re.I):
        raise InputError("expected UTF-8 JUnit XML without DTDs or entities")
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise InputError("invalid JUnit XML") from exc
    if root.tag not in ("testsuites", "testsuite"):
        raise InputError("expected JUnit testsuite or testsuites")
    rows = []
    for case in root.iter("testcase"):
        name = scalar(case.get("name"), "test name")
        group = case.get("classname")
        key = f"{group}::{name}" if group else name
        tags = {child.tag for child in case}
        states = {case.get(field, "").strip().lower() for field in ("status", "result")} - {""}
        result = "passed"
        if tags.intersection(("failure", "error")) or states.intersection(
            ("failed", "failure", "error")
        ):
            result = "failed"
        elif "skipped" in tags or states.intersection(("skipped", "notrun", "disabled")):
            result = "skipped"
        elif tags - {"system-out", "system-err", "properties"} or states - {
            "run",
            "passed",
            "completed",
        }:
            result = "unknown"
        rows.append({"id": key, "result": result})
    return rows


def cases_from(raw: bytes, fmt: str, target: str, revision: str) -> dict[str, str]:
    if fmt == "junit":
        rows = junit(raw)
    else:
        report = mapping(parse_json(raw), "JSON report", "schema target revision cases")
        if (
            report.get("schema") != 1
            or report.get("target") != target
            or report.get("revision") != revision
        ):
            raise InputError("expected schema 1 for the captured target and revision")
        entries = report.get("cases")
        if not isinstance(entries, list):
            raise InputError("cases must be a list")
        rows = entries
    results = {}
    for item in rows:
        entry = mapping(item, "case", "id result")
        key = scalar(entry.get("id"), "case ID")
        if key in results:
            raise InputError("duplicate test case ID; use an unambiguous report")
        results[key] = scalar(entry.get("result"), "result", RESULTS)
    return results


def checksum(data: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def location(root: Path, kind: str, target: str, *, legacy: bool = False) -> Path:
    directory = ".decisionkit" if legacy else ".lorevise"
    return under(root, f"{directory}/{kind}/{identifier(target)}.json")


def read_bundle(path: Path, kind: str, target: str) -> dict[str, Any]:
    data = parse_json(read_data(path))
    if data.pop("checksum", None) != checksum(data):
        raise InputError("evidence integrity check failed")
    if (
        data.get("generator") not in READABLE_GENERATORS
        or data.get("schema") != 1
        or data.get("kind") != kind
        or data.get("target") != target
    ):
        raise InputError("unexpected artifact type, version or target")
    for key in ("revision", "environment", "captured"):
        scalar(data.get(key), key)
    mapping(data.get("inputs"), "inputs")
    if kind == "evidence":
        for key in ("observed", "report_sha256", "format"):
            scalar(data.get(key), key)
        for name, result in mapping(data.get("cases"), "cases").items():
            scalar(name, "case ID")
            scalar(result, "result", RESULTS)
    return data


def collect_inputs(catalog: "Catalog", target: str) -> tuple[dict[str, str], set[str]]:
    inputs = {}
    wanted: set[str] = set()
    for key, record in catalog.records.items():
        link = record.decision.targets.get(target)
        if not link or not link.cases:
            continue
        binding = record.observations[target].fingerprint
        if not binding:
            raise InputError(f"{key}: check missing source or test files before capturing")
        inputs[key] = binding
        wanted.update(link.cases)
    if not inputs:
        raise InputError(f"no mapped test cases for {target}")
    return inputs, wanted


def prepare_bundle(
    root: Path,
    catalog: "Catalog",
    target: str,
    revision: str,
    environment: str = "",
    report: str | None = None,
    fmt: str = "json",
) -> tuple[Path, str]:
    target = identifier(target)
    revision = scalar(revision, "revision")
    inputs, wanted = collect_inputs(catalog, target)
    now = datetime.now(UTC).isoformat()
    path = location(root, "inputs", target)
    data: dict[str, Any]
    if report is None:
        data = {
            "generator": GENERATOR,
            "schema": 1,
            "kind": "inputs",
            "target": target,
            "revision": revision,
            "environment": scalar(environment, "environment"),
            "captured": now,
            "inputs": inputs,
        }
    else:
        data = read_bundle(path, "inputs", target)
        if data["revision"] != revision or data["inputs"] != inputs:
            raise InputError("revision or declared inputs changed after capture; rerun tests")
        source = under(root, relative(report))
        if source.stat().st_mtime_ns < path.stat().st_mtime_ns:
            raise InputError("report predates input capture; rerun tests")
        raw = read_data(source)
        results = cases_from(raw, fmt, target, revision)
        data.update(
            generator=GENERATOR,
            kind="evidence",
            observed=now,
            format=fmt,
            report_sha256=hashlib.sha256(raw).hexdigest(),
            cases={name: results.get(name, "unknown") for name in sorted(wanted)},
        )
        path = location(root, "evidence", target)
    data["checksum"] = checksum(data)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if len(text.encode()) > LIMIT:
        raise InputError("normalized evidence exceeds 8 MiB")
    return path, text


def load_run(root: Path, target: str, *, legacy: bool = False) -> dict[str, Any]:
    path = location(root, "evidence", target)
    capture = location(root, "inputs", target)
    if legacy and not path.exists() and not capture.exists():
        path = location(root, "evidence", target, legacy=True)
        capture = location(root, "inputs", target, legacy=True)
    if not path.exists():
        return {}
    data = read_bundle(path, "evidence", target)
    data["path"] = path.relative_to(root).as_posix()
    if capture.exists():
        latest = read_bundle(capture, "inputs", target)
        data["outdated"] = any(
            data[field] != latest[field]
            for field in ("captured", "revision", "inputs", "environment")
        )
    return data


def summarize(results: list[str]) -> str:
    result = min(results, key=RESULTS.index)
    return result if result == "unknown" else "reported-" + result


def behavior_matrix(
    note: Decision, targets: dict[str, str], observations: dict[str, Observation]
) -> dict[str, Behavior]:
    matrix = {}
    for rule in note.invariants:
        states = {}
        for name in targets:
            observation = observations.get(name)
            if not observation:
                state = "undeclared"
            elif observation.verification == "not-applicable":
                state = "not-applicable"
            elif name not in rule.tests:
                state = "unmapped"
            elif observation.verification in ("missing", "stale"):
                state = observation.verification
            else:
                state = summarize(
                    [observation.cases.get(case, "unknown") for case in rule.tests[name]]
                )
            states[name] = state
        applicable = set(states.values()) - {"undeclared", "not-applicable"}
        matrix[rule.id] = Behavior(rule.description, rule.tests, states, len(applicable) > 1)
    return matrix


def with_results(
    observed: Observation, cases: tuple[str, ...], key: str, revision: str, data: dict[str, Any]
) -> Observation:
    state = "unknown"
    metadata: dict[str, str] = {}
    results = dict.fromkeys(cases, "unknown")
    if data:
        metadata = {
            field: data[field]
            for field in ("revision", "observed", "environment", "format", "report_sha256", "path")
        }
        if (
            data.get("outdated")
            or data["revision"] != revision
            or data["inputs"].get(key) != observed.fingerprint
        ):
            state = "stale"
            results = dict.fromkeys(cases, state)
        else:
            results = {case: data["cases"].get(case, "unknown") for case in cases}
            state = summarize(list(results.values()))
    return Observation(
        observed.implementation, state, observed.fingerprint, cases=results, run=metadata
    )
