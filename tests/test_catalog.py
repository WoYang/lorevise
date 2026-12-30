import json
from pathlib import Path

import pytest

from lorevise.catalog import Catalog
from lorevise.model import InputError
from lorevise.parse import load_yaml, parse_note, read_text, relative

ROOT = Path(__file__).resolve().parents[1]


def test_bundled_targets_and_adr_archive():
    trails = Catalog.load(ROOT / "examples/trails/lorevise.yml")
    assert len(trails.records) == 6
    assert trails.get("TRAIL-02").observations["guide"].verification == "reported-passed"
    assert trails.get("TRAIL-02").observations["kiosk"].verification == "linked"
    assert {record.decision.id for record in trails.search("distance")} == {"TRAIL-02", "TRAIL-06"}
    assert len(trails.search("距离")) == 1
    assert len(trails.search("distance", history=True)) == 3
    assert len(trails.related("guide/route.py")) == 2
    assert len(trails.related("guide")) == 2
    assert len(trails.related("guide/result.txt")) == 1
    assert not trails.related("gui")
    assert len(trails.impact("TRAIL-01")) == 4
    assert [issue.code for issue in trails.findings()] == ["no-tests", "no-tests"]
    assert str(ROOT) not in json.dumps(trails.export())
    book = Catalog.load(ROOT / "examples/library/lorevise.yml")
    assert book.get("LIB-001-spelling").effective == "accepted"
    assert book.get("LIB-002-cards").effective == "proposed"


def test_proposal_never_retires_an_accepted_note(config, add):
    add()
    add("B", "proposed", "supersedes: [A]")
    assert Catalog.load(config).get("A").current
    add("B", extra="supersedes: [A]")
    add("C", extra="depends_on: [B]")
    add("D", extra="depends_on: [B, C]")
    catalog = Catalog.load(config)
    assert catalog.get("A").effective == "superseded"
    assert catalog.get("A").successors == ("B",)
    assert [item.decision.id for item in catalog.impact("A")] == ["B", "C", "D"]
    assert len(catalog.search("Title")) == 3
    with pytest.raises(InputError, match="unknown decision"):
        catalog.impact("X")
    with pytest.raises(InputError, match="positive"):
        catalog.search(" ")


def test_broken_reference_and_non_current_dependency(config, add):
    add(extra="depends_on: [unknown]")
    add("B", "superseded")
    add("C", extra="depends_on: [B]")
    catalog = Catalog.load(config)
    assert not catalog.get("A").current
    assert {issue.code for issue in catalog.findings()} >= {
        "broken-reference",
        "no-successor",
        "inactive-dependency",
    }


def test_cycle_and_duplicate_ids(config, add):
    first = add(extra="depends_on: [B]")
    add("B", extra="supersedes: [A]")
    with pytest.raises(InputError, match="cycle"):
        Catalog.load(config)
    (first.parent / "copy.md").write_text(first.read_text().replace("id: A", "id: a"))
    with pytest.raises(InputError, match="duplicate"):
        Catalog.load(config)


EVIDENCE = """targets:
  app:
    state: located
    sources: [source.py]
    tests: [test.py]
    evidence:
      result: passed
      report: report.txt
      observed: 2025-04-10
      environment: test rig"""


@pytest.mark.parametrize("file", ["source.py", "test.py", "report.txt", "note", "result", "target"])
def test_report_binding_requires_matching_inputs(config, add, file):
    root = config.parent / "app"
    for name in ["source.py", "test.py", "report.txt"]:
        (root / name).write_text("unchanged")
    add(extra=EVIDENCE)
    initial = Catalog.load(config).get("A").observations["app"]
    assert initial.verification == "unbound"
    bound = EVIDENCE + "\n      fingerprint: " + initial.fingerprint
    add(extra=bound)
    assert Catalog.load(config).get("A").observations["app"].verification == "reported-passed"
    if file == "note":
        add(extra=bound, body="## Decision\nUse inches.")
    elif file == "result":
        add(extra=bound.replace("passed", "failed"))
    elif file == "target":
        root.rename(root.parent / "different")
        config.write_text(config.read_text().replace("app: app", "app: different"))
    else:
        (root / file).write_text("changed")
    changed = Catalog.load(config)
    assert changed.get("A").observations["app"].verification == "stale"
    assert not changed.search("metres")


def test_no_report_is_not_a_pass(config, add):
    add(extra=EVIDENCE)
    status = Catalog.load(config).get("A").observations["app"]
    assert status.verification == "missing"
    assert set(status.missing) == {"source.py", "test.py", "report.txt"}
    (config.parent / "app").rmdir()
    assert Catalog.load(config).get("A").observations["app"].implementation == "unknown"


@pytest.mark.parametrize("result", ["blocked", "failed"])
def test_default_search_does_not_promote_unreliable_dependencies(config, add, result):
    for name in ("source.py", "test.py", "report.txt"):
        (config.parent / "app" / name).write_text("content")
    declaration = EVIDENCE.replace("passed", result)
    add("Z", extra=declaration)
    digest = Catalog.load(config).get("Z").observations["app"].fingerprint
    add("Z", extra=declaration + "\n      fingerprint: " + digest)
    add("B", extra="depends_on: [Z]")
    add("A", extra="depends_on: [B]")
    catalog = Catalog.load(config)
    assert not catalog.search("metres")
    assert len(catalog.search("metres", history=True)) == 3
    assert {
        finding.decision
        for finding in catalog.findings()
        if finding.code == "unreliable-dependency"
    } == {"A", "B"}


@pytest.mark.parametrize(
    "name",
    [
        "../hidden",
        "src/../test",
        "/usr/bin",
        "C:/tmp",
        "app\\file",
        ".git/config",
        "./file",
        "root//file",
        "test:stream",
    ],
)
def test_unsafe_relative_paths(name):
    with pytest.raises(InputError):
        relative(name)


def test_symlink_rejected(config, add):
    add(extra=EVIDENCE)
    try:
        (config.parent / "app" / "source.py").symlink_to(config)
    except OSError:
        pytest.skip("symlink creation unavailable")
    with pytest.raises(InputError, match="symlink"):
        Catalog.load(config)


@pytest.mark.parametrize(
    "raw",
    [
        "key: 1\nkey: 2",
        "name: &ref hi\ncopy: *ref",
        "[",
        "",
        "- item",
        "nested: " + "[" * 24 + "]" * 24,
    ],
)
def test_reject_ambiguous_yaml(raw):
    with pytest.raises(InputError):
        load_yaml(raw)


@pytest.mark.parametrize(
    "extra",
    [
        "date: 2025-02-30",
        "risk: unsafe",
        "area: []",
        "tags: text",
        "tags: [a, a]",
        "typo: true",
        "targets: {app: {state: located}}",
        "targets: {typo: {state: unknown}}",
        "targets: {app: {state: not-applicable, tests: [test.py]}}",
        EVIDENCE + "\n      fingerprint: not-a-digest",
        EVIDENCE.replace("tests: [test.py]", "tests: []"),
    ],
)
def test_invalid_metadata(config, add, extra):
    add(extra=extra)
    with pytest.raises(InputError):
        Catalog.load(config)


@pytest.mark.parametrize("body", ["missing", "---\nid: A", "---\nid: A\n---\n# Heading\n"])
def test_bad_native_document(body):
    with pytest.raises(InputError):
        parse_note(body, "bad.md", "native", "")


def test_invalid_bytes_and_sizes(tmp_path):
    path = tmp_path / "input"
    for payload in [b"a" * 524289, b"nul\x00", b"\x1b[31m"]:
        path.write_bytes(payload)
        with pytest.raises(InputError):
            read_text(path)


def test_adr_fields_do_not_use_fenced_status():
    body = "# Draft\n\n```\nStatus: accepted\n## Decision\nwrong\n```\n## Decision\nright"
    item = parse_note(body, "one.md", "adr", "LIB")
    assert item.sections == {"decision": "right"}
    assert item.status == "proposed"
    assert parse_note("Status: accepted\n", "title.md", "adr", "LIB").status == "accepted"
    assert parse_note("## Status\nunknown", "title.md", "adr", "LIB").status == "proposed"
