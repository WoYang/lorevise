import json
import shutil
import subprocess
from pathlib import Path

import pytest

from lorevise.catalog import Catalog
from lorevise.cli import main
from lorevise.evidence import cases_from, checksum
from lorevise.model import InputError


def test_alternate_junit_states_are_not_silently_passed():
    raw = b"""<testsuite>
        <testcase name="one" status="failed"/>
        <testcase name="two" result="skipped"/>
        <testcase name="three" result="other"/>
        <testcase name="four"><skipped/></testcase>
        <testcase name="five"><error/></testcase>
    </testsuite>"""
    assert cases_from(raw, "junit", "app", "one") == {
        "one": "failed",
        "two": "skipped",
        "three": "unknown",
        "four": "skipped",
        "five": "failed",
    }


def test_new_capture_does_not_reuse_same_revision_result(case, config):
    capture = ["capture", "app", "--environment", "CI", *case]
    assert main(capture) == 0
    report(config)
    assert main(["ingest", "app", "report.json", *case]) == 0
    assert main([*capture, "--force"]) == 0
    assert main(["check", "--strict", *case]) == 1
    assert (
        Catalog.load(config, revision="build-1").get("A").observations["app"].verification
        == "stale"
    )


def test_skip_or_wrong_target_is_not_approval(case, config):
    assert main(["capture", "app", "--environment", "CI", *case]) == 0
    report(config, target="other")
    assert main(["ingest", "app", "report.json", *case]) == 2
    assert main(["ingest", "app", "../report.json", *case]) == 2
    assert main(["capture", "app", "--environment", "CI", "-c", str(config)]) == 2


@pytest.fixture
def case(config, add):
    for name in ("source.py", "test.py"):
        (config.parent / "app" / name).write_text("example")
    add(
        extra="""targets:
  app:
    state: located
    sources: [source.py]
    tests: [test.py]
    cases: ['suite::boundary']"""
    )
    return ["--revision", "build-1", "-c", str(config)]


def report(config, result="passed", **overrides):
    data = {
        "schema": 1,
        "revision": "build-1",
        "target": "app",
        "cases": [{"id": "suite::boundary", "result": result}],
        **overrides,
    }
    (config.parent / "report.json").write_text(json.dumps(data))


def test_legacy_bundles_are_read_only_and_never_mask_a_new_capture(config, case):
    capture = ["capture", "app", "--environment", "CI", *case]
    assert main(capture) == 0
    report(config)
    assert main(["ingest", "app", "report.json", *case]) == 0
    current = config.parent / ".lorevise"
    old = current.rename(config.parent / ".decisionkit")
    for path in old.glob("*/*.json"):
        saved = json.loads(path.read_bytes())
        assert saved["generator"] == "lorevise"
        saved.pop("checksum")
        saved["generator"] = "decisionkit"
        saved["checksum"] = checksum(saved)
        path.write_text(json.dumps(saved, indent=2))
    before = {path: path.read_bytes() for path in old.glob("*/*.json")}
    assert Catalog.load(config, "build-1").get("A").observations["app"].verification == "unknown"
    legacy = config.rename(config.parent / "decisionkit.yml")
    observed = Catalog.load(legacy, "build-1").get("A").observations["app"]
    assert observed.verification == "reported-passed"
    assert observed.run["path"] == ".decisionkit/evidence/app.json"
    assert not current.exists()
    assert main([*capture[:-1], str(legacy)]) == 0
    assert Catalog.load(legacy, "build-1").get("A").observations["app"].verification == "unknown"
    assert before == {path: path.read_bytes() for path in old.glob("*/*.json")}
    shutil.copytree(old, current, dirs_exist_ok=True)
    legacy.rename(config)
    assert (
        Catalog.load(config, "build-1").get("A").observations["app"].verification
        == "reported-passed"
    )
    (current / "evidence/app.json").write_text("{}")
    with pytest.raises(InputError, match="integrity"):
        Catalog.load(config, "build-1")


def test_distant_failure_is_required_in_focused_handoff(case, config, add, capsys):
    add("ROOT", extra="level: L1")
    add("MID", extra="level: L1\ndepends_on: [ROOT]")
    note = config.parent / "notes/A.md"
    note.write_text(note.read_text().replace("targets:", "depends_on: [MID]\ntargets:"))
    assert main(["capture", "app", "--environment", "CI", *case]) == 0
    report(config, "failed")
    assert main(["ingest", "app", "report.json", *case]) == 0
    capsys.readouterr()
    assert main(["review", "--agent", "--paths", "notes/ROOT.md", "--json", *case]) == 0
    info = json.loads(capsys.readouterr().out)
    failure = next(row for row in info["constraints"] if row["id"] == "A")
    assert failure["distance"] == 2 and failure["tier"] == "required"
    assert info["checks"][0]["action"] == "reproduce-failure"


def test_real_js_failure_maps_only_one_case(tmp_path, capsys):
    if not shutil.which("node"):
        pytest.skip("requires Node for the end-to-end fixture")
    root = shutil.copytree(
        Path(__file__).resolve().parents[1] / "examples/trails",
        tmp_path / "trails",
        ignore=shutil.ignore_patterns(".lorevise", ".decisionkit"),
    )
    source = root / "kiosk/route.mjs"
    source.write_text(source.read_text().replace("+ 500", "+ 499"))
    config = root / "lorevise.yml"
    args = ["-c", str(config), "--revision", "fixture"]
    assert main(["capture", "kiosk", "--environment", "Node", *args]) == 0
    with (root / "result.xml").open("wb") as stream:
        run = subprocess.run(
            ["node", "--test", "--test-reporter=junit", "kiosk/route.test.mjs"],
            cwd=root,
            stdout=stream,
        )
    assert run.returncode == 1
    assert main(["ingest", "kiosk", "result.xml", "--format", "junit", *args]) == 0
    catalog = Catalog.load(config, revision="fixture")
    assert catalog.get("TRAIL-02").observations["kiosk"].verification == "reported-failed"
    assert catalog.get("TRAIL-02").observations["guide"].verification == "reported-passed"
    assert catalog.get("TRAIL-03").observations["kiosk"].verification == "reported-passed"
    assert "unreliable-dependency" in {item.code for item in catalog.get("TRAIL-03").findings}
    assert str(root) not in (root / ".lorevise/evidence/kiosk.json").read_text()
    capsys.readouterr()
    assert main(["review", "--paths", "kiosk/route.mjs", "--json", *args]) == 0
    row = json.loads(capsys.readouterr().out)["decisions"][0]
    assert row["priority"] == "critical" and row["id"] == "TRAIL-02"


@pytest.mark.parametrize("outcome", ["passed", "failed", "skipped", "blocked", "unknown"])
def test_json_round_trip_drift_and_digest(case, config, outcome):
    assert main(["capture", "app", "--environment", "CI", *case]) == 0
    report(config, outcome)
    assert main(["ingest", "app", "report.json", *case]) == 0

    def observed(revision):
        return Catalog.load(config, revision=revision).get("A").observations["app"]

    assert observed(None).verification == "linked"
    assert observed("build-1").verification == (
        "unknown" if outcome == "unknown" else "reported-" + outcome
    )
    assert observed("build-2").verification == "stale"
    assert main(["check", "--strict", *case]) == (0 if outcome == "passed" else 1)
    (config.parent / "app/source.py").write_text("changed")
    assert observed("build-1").verification == "stale"
    saved = config.parent / ".lorevise/evidence/app.json"
    saved.write_text(saved.read_text().replace('"CI"', '"changed"'))
    with pytest.raises(InputError, match="integrity"):
        observed("build-1")


def test_ingest_refuses_missing_capture_stale_inputs_and_wrong_revision(case, config):
    ingest = ["ingest", "app", "report.json", *case]
    assert main(ingest) == 2
    capture = ["capture", "app", "--environment", "CI", *case]
    assert main(capture) == 0
    assert main(capture) == 2
    assert main([*capture, "--force"]) == 0
    report(config, revision="build-2")
    assert main(ingest) == 2
    report(config)
    (config.parent / "app/test.py").write_text("changed")
    assert main(ingest) == 2
    assert not (config.parent / ".lorevise/evidence/app.json").exists()


@pytest.mark.parametrize(
    "payload",
    [
        "<!DOCTYPE testsuite><testsuite/>",
        "<bad/>",
        "<broken",
        '<testsuite><testcase name="name"/><testcase name="name"/></testsuite>',
        '{"schema":1,"schema":1}',
        "null",
        "{",
    ],
)
def test_reject_ambiguous_or_malformed_report(case, config, payload):
    assert main(["capture", "app", "--environment", "CI", *case]) == 0
    (config.parent / "report").write_text(payload)
    assert (
        main(
            [
                "ingest",
                "app",
                "report",
                "--format",
                "junit" if payload.startswith("<") else "json",
                *case,
            ]
        )
        == 2
    )


def test_no_results_never_means_pass(case, config):
    assert main(["check", "--strict", *case]) == 1
    assert main(["capture", "app", "--environment", "CI", *case]) == 0
    report(config, cases=[])
    assert main(["ingest", "app", "report.json", *case]) == 0
    assert (
        Catalog.load(config, revision="build-1").get("A").observations["app"].verification
        == "unknown"
    )
