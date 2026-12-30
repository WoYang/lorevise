import json
import subprocess
from pathlib import Path

import pytest

from lorevise.audit import render_audit
from lorevise.catalog import Catalog
from lorevise.cli import main
from tools import ci_review


@pytest.fixture
def run(config, capsys):
    def invoke(command, *options, code=0):
        assert main([command, "-c", str(config), "--json", *options]) == code
        output = capsys.readouterr()
        return json.loads(output.err if code == 2 else output.out)

    return invoke


@pytest.fixture
def contract(config, add):
    root = config.parent
    for name in ("app/source.py", "app/test.py"):
        (root / name).write_text("example")
    note = add(
        extra="""owner: Guides
targets:
  app:
    state: located
    sources: [source.py]
    tests: [test.py]
    cases: ['suite::edge']"""
    )
    (root / "rules.yml").write_text("""rules:
  - {id: local, decision: A, target: app, files: '*.py', forbid: external}
  - {id: data, decision: A, target: app, files: source.py, forbid: personal}
""")

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    git("init", "-q")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture" + "@" + "localhost")
    git("config", "commit.gpgsign", "false")
    git("add", "--", "app", "notes", "rules.yml", config.name)
    git("commit", "-qm", "contract")
    return note, git


@pytest.fixture
def observe(config, run):
    def record(revision, outcome, *options, code=0):
        args = ["--revision", revision]
        run("capture", "app", "--force", "--environment", "CI", *args)
        payload = {
            "schema": 1,
            "revision": revision,
            "target": "app",
            "cases": [{"id": "suite::edge", "result": outcome}],
        }
        (config.parent / "report.json").write_text(json.dumps(payload))
        run("ingest", "app", "report.json", "--force", *args)
        result = run("audit", "--strict", *args, *options, code=code)
        (config.parent / f"{revision}.json").write_text(json.dumps(result))
        return result

    return record


def test_removed_case_cannot_clear_a_failure(contract, observe, run):
    note, git = contract
    observe("bad", "failed", code=1)
    note.write_text(
        note.read_text().split("    cases:")[0] + "---\n# Title A\n\n## Decision\nUse metres.\n"
    )
    assert run("doctor", "--strict", "--revision", "bad")["evidence"] == {"linked": 1}
    args = ("--since", "HEAD", "--strict", "--revision", "bad")
    result = run("audit", *args, code=1)
    (issue,) = result["tasks"]
    assert issue["code"] == "scope-reduced" and issue["decision"] == "A"
    assert "suite::edge" in issue["detail"] and issue["owner"] == "Guides"
    git("add", "--", "notes/A.md")
    note.write_text("dirty checkout")
    assert run("review", "--staged")["reductions"][0]["detail"] == issue["detail"]
    git("commit", "-qm", "remove binding")
    assert run("review", "--base", "HEAD~1")["reductions"][0]["detail"] == issue["detail"]


def test_behavior_scope_cannot_be_hidden_by_a_target_case(contract, run):
    note, git = contract
    typed = (
        note.read_text()
        .replace("owner:", "level: L3\nowner:")
        .replace(
            "---\n# Title",
            """invariants:
  - id: round
    description: Round only once.
    tests: {app: ['suite::edge']}
---
# Title""",
        )
        + "\n## Revisit when\nUnits change.\n"
    )
    note.write_text(typed)
    assert not run("review")["reductions"]
    git("add", "--", "notes/A.md")
    git("commit", "-qm", "add behavior")
    note.write_text(
        typed.replace("L3", "L2").replace(
            "invariants:\n  - id: round\n    description: Round only once.\n    tests: {app: ['suite::edge']}\n",
            "",
        )
    )
    issues = run("audit", "--since", "HEAD", "--strict", code=1)["tasks"]
    assert any("round" in issue["detail"] for issue in issues)
    assert any("L3" in issue["detail"] for issue in issues)


def test_rule_reductions_are_reviewable_without_disclosing_policy(contract, config, run):
    rules = config.parent / "rules.yml"
    rules.write_text(rules.read_text().split("  - {id: data")[0].replace("*.py", "source.py"))
    report = run("audit", "--rules", rules.name, "--since", "HEAD", "--strict", code=1)
    assert {item["rule"] for item in report["tasks"]} == {"local", "data"}
    assert not any(token in json.dumps(report) for token in ("external", "personal"))
    assert report["rules"][0]["status"] == "clean"


def test_lost_rule_input_does_not_count_as_revalidation(contract, config, run):
    _, git = contract
    extra = config.parent / "app/extra.py"
    extra.write_text("external")
    git("add", "--", "app/extra.py")
    git("commit", "-qm", "add input")
    args = ("--rules", "rules.yml", "--revision")
    failed = run("audit", *args, "bad", code=1)
    (config.parent / "bad.json").write_text(json.dumps(failed))
    extra.unlink()
    report = run("audit", *args, "now", "--since", "HEAD", "--previous", "bad.json")
    assert any(
        item["code"] == "scope-reduced" and item["rule"] == "local" for item in report["tasks"]
    )
    check = next(item for item in report["checks"] if item["name"] == "local")
    assert check["state"] == "changed" and check["outcome"] == "clean"


def test_incomplete_input_is_not_a_past_failure(contract, observe):
    observe("gap", "skipped", code=1)
    observed = observe("complete", "passed", "--previous", "gap.json")["checks"][0]
    assert observed["state"] == "observed"


def test_obligation_must_be_retested_and_can_reopen(contract, observe, run):
    initial = observe("bad", "failed", code=1)["checks"][0]
    assert initial["state"] == "open"
    history = ["--previous", "bad.json"]
    gap = run("audit", "--revision", "other", *history)["checks"][0]
    assert gap["state"] == "open" and gap["outcome"] == "stale"
    fixed = observe("good", "passed", *history)["checks"][0]
    assert fixed["state"] == "revalidated" and fixed["id"] == initial["id"]
    again = observe("again", "failed", *history, "--previous", "good.json", code=1)["checks"][0]
    assert again["state"] == "reopened" and again["id"] == initial["id"]
    assert [item["revision"] for item in again["history"]] == ["bad", "good"]


def test_missing_mapping_is_not_a_successful_retest(contract, observe, run):
    note, _ = contract
    observe("bad", "failed", code=1)
    note.write_text(note.read_text().replace("    cases: ['suite::edge']", ""))
    result = run("audit", "--revision", "next", "--previous", "bad.json", "--strict", code=1)
    assert result["checks"][0]["state"] == "withdrawn"
    assert result["tasks"][0]["code"] == "scope-reduced"


def test_exception_expires_without_turning_failure_into_pass(contract, observe, config, run):
    finding = observe("bad", "failed", code=1)["checks"][0]
    resolutions = config.parent / "reviews.yml"
    resolutions.write_text(f"""resolutions:
  - check: {finding["id"]}
    revision: bad
    state: exception
    reviewer: Guides
    reference: PR-12
    reason: Temporary compatibility window
    expires: 2026-03-01
""")
    args = ("--resolutions", resolutions.name, "--revision", "bad", "--strict", "--as-of")
    current = run("audit", *args, "2026-02-28", code=1)
    assert current["checks"][0]["state"] == "exception"
    assert current["checks"][0]["outcome"] == "reported-failed"
    expired = run("audit", *args, "2026-03-01", code=1)
    assert expired["checks"][0]["state"] == "expired"
    assert any(item["code"] == "exception-expired" for item in expired["tasks"])
    resolutions.write_text(resolutions.read_text().replace("exception", "revalidated"))
    run("audit", *args, "2026-03-01", code=2)


def test_self_contracts_cover_every_accepted_target():
    catalog = Catalog.load(Path(__file__).resolve().parents[1] / "lorevise.yml")
    for record in catalog.records.values():
        if record.effective != "accepted":
            continue
        note = record.decision
        assert note.owner and note.sections.get("revisit when"), note.id
        assert note.level in ("L1", "L2", "L3"), note.id
        for name, link in note.targets.items():
            if note.level == "L3" and link.state != "not-applicable":
                mapped = {case for rule in note.invariants for case in rule.tests.get(name, ())}
                assert mapped and mapped == set(link.cases), note.id


def test_ci_distinguishes_incidents_from_repeated_samples(contract, observe):
    previous = []
    for revision, outcome, change in (
        ("start", "passed", ""),
        ("break", "failed", "new-failure"),
        ("still", "failed", "persistent"),
        ("fix", "passed", "revalidated"),
        ("again", "failed", "reopened"),
        ("repeat", "failed", "persistent"),
    ):
        report = observe(revision, outcome, *previous, code=int(outcome == "failed"))
        assert report["checks"][0]["change"] == change
        if change:
            assert change in render_audit(report)
        previous.extend(("--previous", f"{revision}.json"))


def test_change_of_intent_is_not_a_retest(contract, observe, config, run):
    note, _ = contract
    observe("old", "failed", code=1)
    note.write_text(note.read_text().replace("metres", "miles"))
    result = observe("new", "passed", "--previous", "old.json", code=1)
    assert result["checks"][0]["state"] == "changed"
    assert not result["checks"][0]["change"]
    assert result["tasks"][0]["code"] == "contract-changed"
    run("audit", "--previous", "old.json", code=2)
    args = ("--revision", "new", "--previous")
    run("audit", *args, "new.json", code=2)
    run("audit", *args, "../outside", code=2)
    original = config.parent / "old.json"
    sample = json.loads(original.read_text())
    sample["workspace"] = "Not Studio"
    original.write_text(json.dumps(sample))
    run("audit", *args, original.name, code=2)
    sample["workspace"] = "Studio"
    sample["checks"].append(sample["checks"][0])
    original.write_text(json.dumps(sample))
    run("audit", *args, original.name, code=2)


def test_previous_rule_is_not_evidence_for_a_case(contract, observe, run, config):
    before = observe("first", "failed", "--rules", "rules.yml", code=1)
    assert {item["kind"] for item in before["checks"]} == {"case", "rule"}
    after = observe("next", "passed", "--previous", "first.json", code=1)
    assert {item["state"] for item in after["checks"]} == {"revalidated", "withdrawn"}
    run("board", "--revision", "next", "--previous", "first.json")
    html = (config.parent / ".lorevise/board.html").read_text(encoding="utf-8")
    embedded = json.loads(
        html.split('id="dataset" type="application/json">')[1].split("</script>")[0]
    )
    assert embedded["audit"] == after


def test_removed_decision_and_target_remain_reviewable(contract, config, run):
    note, _ = contract
    note.write_text(
        note.read_text().split("targets:")[0]
        + "targets:\n  app: {state: not-applicable}\n---\n# Title A\n## Decision\nUse metres.\n"
    )
    args = ("--since", "HEAD", "--strict")
    report = run("audit", *args, code=1)
    assert report["tasks"][0]["target"] == "app"
    note.unlink()
    report = run("audit", *args, code=1)
    assert any(
        task["owner"] == "Guides" and "removed" in task["detail"] for task in report["tasks"]
    )
    run("audit", *args, "--rules", "rules.yml", code=2)


def test_review_annotation_cannot_cross_an_incident(contract, config, observe, run):
    initial = observe("first", "failed", code=1)["checks"][0]
    decisions = config.parent / "reviews.yml"
    decisions.write_text(f"""resolutions:
  - check: {initial["id"]}
    revision: first
    state: fixed
    reviewer: Guides
    reason: Awaiting verification
    reference: PR-34
""")
    args = ("--resolutions", decisions.name)
    assert run("audit", "--revision", "first", *args)["checks"][0]["state"] == "fixed"
    assert (
        observe("second", "passed", *args, "--previous", "first.json")["checks"][0]["state"]
        == "revalidated"
    )
    report = observe(
        "third", "failed", *args, "--previous", "first.json", "--previous", "second.json", code=1
    )
    assert report["checks"][0]["state"] == "reopened"
    run("audit", "--revision", "third", *args, code=2)
    decisions.write_text("resolutions: [{check: A, state: exception}]")
    run("audit", "--revision", "third", *args, code=2)


@pytest.mark.parametrize("failure", ["partial", "test", "none"])
def test_ci_aggregates_without_masking_failures(tmp_path, monkeypatch, failure):
    commands = []

    def execute(command, **kwargs):
        commands.append(command)
        failed = failure == "partial" and "core" in command
        return subprocess.CompletedProcess(command, 2 if failed else 0, stdout=b"{}")

    monkeypatch.setattr(subprocess, "run", execute)
    output = tmp_path / "reports"
    steps = dict.fromkeys(("capture", "unit", "browser"), "success")
    if failure == "test":
        steps["unit"] = "failure"
    base = "0" * 40 if failure == "none" else "base"
    assert ci_review.collect(output, "merge", "feature", base, steps) == (failure != "none")
    run = json.loads((output / "run.json").read_text())
    assert (
        run["status"] == {"partial": "incomplete", "test": "failed", "none": "completed"}[failure]
    )
    assert run["tested"] == "merge" and run["head"] == "feature"
    assert run["exit_codes"]["board"] == 0 and (output / "audit.json").exists()
    assert (output / "review.json").exists() == (failure != "none")
    assert all("merge" in command for command in commands)
    assert "--strict" in commands[-1] and "--rules" in commands[-1]
