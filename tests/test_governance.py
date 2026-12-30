import json
import subprocess

import pytest

from lorevise.catalog import Catalog
from lorevise.cli import main


@pytest.fixture
def invoke(config, capsys):
    def run(command, *args, exit_code=0):
        assert main([command, "-c", str(config), "--json", *args]) == exit_code
        output = capsys.readouterr()
        return json.loads(output.err if exit_code == 2 else output.out)

    return run


def apply_preview(config, patch):
    subprocess.run(["git", "apply", "-"], input=patch.encode(), cwd=config.parent, check=True)


def test_transition_preserves_crlf_bom_and_missing_final_newline(config, add, invoke):
    note = add(status="proposed")
    original = "---\r\nid: A\r\nstatus: proposed\r\n---\r\n# Title\r\n## Decision\r\nUse metres."
    note.write_bytes(original.encode("utf-8-sig"))
    preview = invoke("transition", "A", "accept", "--reason", "Agreed")
    apply_preview(config, preview["patch"])
    expected = original.replace(
        "status: proposed", "# proposed -> accepted: Agreed\r\nstatus: accepted"
    )
    assert note.read_bytes() == expected.encode("utf-8-sig")


def test_lifecycle_rejects_retired_predecessors_and_keeps_approval_manual(add, invoke):
    add(extra="level: L1")
    add("B", "proposed", "supersedes: [A]")
    add("C", "accepted", "supersedes: [A]\nlevel: L1")
    invoke("transition", "B", "accept", "--reason", "Overlapping changes", exit_code=2)
    invoke("transition", "B", "reject", "--reason", "line one\nline two", exit_code=2)


def test_transition_is_a_reviewable_patch_not_approval(config, add, invoke):
    original = add(extra="level: L1")
    successor = add("B", "proposed", "supersedes: [A]\nlevel: L1")
    successor.write_text(successor.read_text().replace("proposed", '"proposed"  # keep'))
    before = original.read_bytes(), successor.read_bytes()
    response = invoke("transition", "B", "accept", "--reason", "New counterexample")
    assert (original.read_bytes(), successor.read_bytes()) == before
    assert response["supersedes"] == ["A"] and not response["written"]
    apply_preview(config, response["patch"])
    assert original.read_bytes() == before[0]
    assert "New counterexample" in successor.read_text() and "# keep" in successor.read_text()
    catalog = Catalog.load(config)
    assert catalog.get("A").effective == "superseded"
    assert catalog.get("B").effective == "accepted"
    for key in ("A", "B"):
        invoke("transition", key, "archive", "--reason", "Retire", exit_code=2)


def test_reassessment_can_close_but_never_be_accepted(config, add, invoke):
    add(extra="level: L1\nowner: Guides")
    add("Q", "proposed", "reassesses: A", "## Context\nNew data.\n## Decision\nRevisit?")
    invoke("transition", "Q", "accept", "--reason", "Yes", exit_code=2)
    (question,) = invoke("audit", "--strict")["tasks"]
    assert question["code"] == "open-reassessment" and question["owner"] == "Guides"
    patch = invoke("transition", "Q", "archive", "--reason", "Keep the rule")["patch"]
    apply_preview(config, patch)
    assert not invoke("audit")["tasks"]
    assert Catalog.load(config).get("A").effective == "accepted"


def test_transition_rejects_broken_replacements_and_archive_adapters(config, add, invoke):
    note = add("B", "proposed", "supersedes: [MISSING]")
    invoke("transition", "B", "accept", "--reason", "Unknown", exit_code=2)
    patch = invoke("transition", "B", "reject", "--reason", "Missing prior decision")["patch"]
    apply_preview(config, patch)
    assert Catalog.load(config).get("B").effective == "rejected"
    config.write_text(config.read_text().replace("path: notes", "path: notes\n    format: adr"))
    note.write_text("# Old\nStatus: proposed\n## Decision\nOriginal.\n")
    assert (
        "read-only"
        in invoke("transition", "ADR-B", "accept", "--reason", "OK", exit_code=2)["error"]
    )


@pytest.fixture
def project(config, add):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=config.parent, text=True).strip()

    git("init", "-q")
    source = config.parent / "app/ui/view.py"
    source.parent.mkdir()
    source.write_text("import service\n")
    add(
        extra="owner: Guides\ntargets:\n  app: {state: located, sources: [ui/view.py], tests: [test.py]}"
    )
    (config.parent / "app/test.py").write_text("test stub")
    rules = config.parent / "rules.yml"
    rules.write_text(
        "rules:\n  - id: no-db\n    decision: A\n    target: app\n"
        "    files: ui/**/*.py\n    forbid: import database\n"
    )
    git("add", "--", "app", "notes", "rules.yml", config.name)
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture" + "@" + "localhost",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-qm",
        "base",
    )
    return source, rules, git


def test_audit_distinguishes_drift_from_rule_violations(project, invoke):
    source, rules, git = project
    source.write_text("import service\nprint(1)\n")
    args = ("--rules", rules.name, "--since", "HEAD")
    report = invoke("audit", *args, "--strict")
    assert report["since"] == git("rev-parse", "HEAD")
    assert report["rules"][0]["status"] == "clean"
    (changed,) = report["tasks"]
    assert changed["code"] == "source-changed" and changed["severity"] == "info"
    source.write_text("import service\nimport database  # private snippet\n")
    report = invoke("audit", *args, exit_code=1)
    assert "private snippet" not in json.dumps(report)
    (issue,) = [item for item in report["tasks"] if item["code"] == "rule-violation"]
    assert issue["rule"] == "no-db" and issue["owner"] == "Guides" and issue["action"]
    assert issue["detail"] == "ui/view.py:2" and issue["target"] == "app"
    assert report["rules"][0]["status"] == "violated"
    assert not invoke("check")
    assert invoke("audit", *args, exit_code=1) == report


def test_audit_checks_all_tracked_files_not_only_changed_or_bound_files(project, invoke):
    source, rules, git = project
    nested = source.parent / "admin/bad.py"
    nested.parent.mkdir()
    nested.write_text("import database")
    git("add", "--", "app/ui/admin/bad.py")
    report = invoke("audit", "--rules", rules.name, exit_code=1)
    assert report["rules"][0]["matched"] == 2
    assert report["tasks"][0]["detail"] == "ui/admin/bad.py:1"
    rules.write_text(
        rules.read_text().replace("ui/**/*.py", "ui/*.py").replace("forbid:", "require:")
    )
    report = invoke("audit", "--rules", rules.name, exit_code=1)
    assert report["rules"][0]["matched"] == 1
    assert report["tasks"][0]["detail"] == "ui/view.py"


def test_quoted_whitespace_is_part_of_the_rule(project, invoke):
    source, rules, _ = project
    rules.write_text(rules.read_text().replace("import database", "'import database '"))
    source.write_text("import database_helper\n")
    assert not invoke("audit", "--rules", rules.name)["tasks"]


def test_passing_a_rule_is_not_a_test_result(project, add, invoke):
    _, rules, _ = project
    add(
        extra="targets:\n  app: {state: located, sources: [ui/view.py], tests: [test.py], cases: [case]}"
    )
    report = invoke("audit", "--rules", rules.name, "--revision", "build", "--strict", exit_code=1)
    assert report["rules"][0]["status"] == "clean"
    assert [item["code"] for item in report["tasks"]] == ["unknown"]
    assert (
        invoke("show", "A", "--revision", "build")["observations"]["app"]["verification"]
        == "unknown"
    )


def test_unmatched_rules_never_pass_and_inactive_rules_do_not_execute(project, add, invoke):
    source, rules, _ = project
    rules.write_text(rules.read_text().replace("ui/**/*.py", "old/*.py"))
    (source.parents[1] / "old").mkdir()
    (source.parents[1] / "old/untracked.py").write_text("import service")
    report = invoke("audit", "--rules", rules.name, exit_code=1)
    assert report["rules"][0]["status"] == "unmatched"
    assert report["tasks"][0]["code"] == "unmatched-rule"
    add("B", "accepted", "supersedes: [A]\nlevel: L1")
    report = invoke("audit", "--rules", rules.name)
    assert report["rules"][0]["status"] == "inactive"
    assert report["tasks"][0]["code"] == "inactive-rule"
    invoke("audit", "--rules", rules.name, "--strict", exit_code=1)


@pytest.mark.parametrize("edit", ["../bad", "ui/**/**/x", "a/**"])
def test_unsafe_or_ambiguous_rule_patterns_fail_closed(project, invoke, edit):
    _, rules, _ = project
    rules.write_text(rules.read_text().replace("ui/**/*.py", edit))
    invoke("audit", "--rules", rules.name, exit_code=2)


def test_untrusted_configuration_cannot_run_commands_or_skip_checks(project, invoke):
    source, rules, _ = project
    original = rules.read_text()
    for invalid in (
        original + "    command: echo unsafe\n",
        original + "    require: test\n",
        original + original[7:],
        original.replace("decision: A", "decision: B"),
        original.replace("target: app", "target: typo"),
        "rules: []",
    ):
        rules.write_text(invalid)
        invoke("audit", "--rules", rules.name, exit_code=2)
    rules.write_text(original)
    source.write_bytes(b"\0")
    invoke("audit", "--rules", rules.name, exit_code=2)
    invoke("audit", "--since=--help", exit_code=2)


def test_audit_keeps_existing_evidence_failures_separate_from_rules(config, add, invoke):
    add(
        extra="targets:\n  app:\n    state: located\n    sources: [route.py]\n    tests: [test.py]\n"
        '    evidence: {result: passed, observed: 2026-01-01, environment: test, report: log, fingerprint: "'
        + "a" * 64
        + '"}'
    )
    for name in ("route.py", "test.py", "log"):
        (config.parent / "app" / name).write_text("test")
    report = invoke("audit", "--strict", exit_code=1)
    assert report["rules"] == []
    (issue,) = report["tasks"]
    assert issue["code"] == "stale" and issue["owner"] == "unassigned"


def board_data(path):
    html = path.read_text(encoding="utf-8")
    return json.loads(html.split('id="dataset" type="application/json">')[1].split("</script>")[0])


def test_board_embeds_local_tasks_without_git_or_duplicate_findings(config, add, invoke):
    add(extra="owner: Guides\ntargets: {app: {state: planned}}")
    add("P", "proposed")
    add("Q", "proposed", "reassesses: A", "## Context\nQuestion.\n## Decision\nReview.")
    output = config.parent / "report.html"
    invoke("board", "-o", str(output))
    data = board_data(output)
    assert data["audit"] == invoke("audit")
    assert [task["code"] for task in data["audit"]["tasks"]] == [
        "no-tests",
        "open-reassessment",
        "open-proposal",
    ]
    assert len(data["findings"]) == 1 and data["audit"]["rules"] == []
    invoke("index")
    assert "audit" not in json.loads((config.parent / ".lorevise/index.json").read_text())


def test_board_and_cli_share_rule_outcomes_not_policy_or_source(project, invoke):
    source, rules, _ = project
    output = rules.parent / "audit.html"
    source.write_text("import database\n# private content </script>\n")
    args = ("--rules", rules.name, "--since", "HEAD", "--revision", "build-7")
    expected = invoke("audit", *args, exit_code=1)
    invoke("board", "-o", str(output), *args)
    data = board_data(output)
    assert data["audit"] == expected and data["revision"] == "build-7"
    assert data["audit"]["rules"][0]["status"] == "violated"
    assert data["findings"] == [] and not data["records"][0]["findings"]
    assert data["records"][0]["observations"]["app"]["verification"] == "linked"
    before = output.read_bytes()
    assert b"private content" not in before and b"import database" not in before
    rules.write_text("rules: []")
    invoke("board", "-o", str(output), "--force", *args, exit_code=2)
    assert output.read_bytes() == before
