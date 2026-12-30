import json
from pathlib import Path

import pytest

from lorevise.catalog import Catalog
from lorevise.cli import main
from lorevise.model import InputError
from lorevise.parse import parse_note


def candidate(key, *options):
    return ["new", key, "--title", "Keep labels", "--decision", "Store original text.", *options]


def test_request_and_successor_leave_original_untouched(config, add, capsys):
    old = add(extra="level: L1")
    original = old.read_bytes()
    common = ["-c", str(config), "--reason", "A new counterexample."]
    for key, option in [("ASK", "--reassesses"), ("NEXT", "--supersedes")]:
        args = candidate(key, option, "A", *common)
        path = old.parent / f"{key}.md"
        assert main([*args, "--preview"]) == 0
        preview = capsys.readouterr().out
        assert not path.exists()
        assert main(args) == 0
        capsys.readouterr()
        assert preview.strip() == path.read_text().strip()
        assert Catalog.load(config).get(key).effective == "proposed"
    catalog = Catalog.load(config)
    assert catalog.get("A").current and not catalog.get("A").successors
    assert catalog.get("ASK").decision.reassesses == "A"
    assert [record.decision.id for record in catalog.impact("A")] == ["NEXT"]
    assert main(["show", "ASK", "-c", str(config)]) == 0
    assert "Reassesses: A" in capsys.readouterr().out
    for key, outcome in [("ASK", "archived"), ("NEXT", "accepted")]:
        path = old.parent / f"{key}.md"
        path.write_text(path.read_text().replace("status: proposed", f"status: {outcome}"))
    catalog = Catalog.load(config)
    assert catalog.get("A").effective == "superseded"
    assert catalog.get("A").successors == ("NEXT",)
    assert catalog.get("ASK").effective == "archived"
    assert old.read_bytes() == original


@pytest.mark.parametrize("option", ["--reassesses", "--supersedes"])
def test_proposal_relation_requires_current_record_and_reason(config, add, option):
    add(extra="depends_on: [NEXT]")
    add("OLD", "archived")
    common = ["-c", str(config), option]
    assert main(candidate("NEXT", *common, "A")) == 2
    for invalid in ("OLD", "other", "a", ""):
        assert main(candidate("NEXT", *common, invalid, "--reason", "Changed.")) == 2
    if option == "--supersedes":
        assert main(candidate("NEXT", *common, "A", "--reason", "Changed.")) == 2
    assert not (config.parent / "notes/NEXT.md").exists()


def test_reassessment_cannot_become_a_constraint_or_replacement(config, add):
    body = "## Context\nNew evidence.\n## Decision\nRecheck."
    note = add("ASK", "proposed", "reassesses: A", body=body)
    assert [issue.code for issue in Catalog.load(config).findings()] == ["broken-reference"]
    for invalid in ("accepted", "superseded", "proposed\nsupersedes: [A]"):
        with pytest.raises(InputError, match="reassessment"):
            parse_note(note.read_text().replace("proposed", invalid), "ASK.md", "native", "ADR")
    with pytest.raises(InputError, match="Context"):
        parse_note(note.read_text().replace("## Context", "## Other"), "ASK.md", "native", "ADR")


def test_adopt_existing_adr_and_remove_without_rewriting_it(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "docs/decisions"
    folder.mkdir(parents=True)
    old = folder / "001-original.md"
    contents = b"# Original\nStatus: accepted\n## Decision\nKeep original text.\n"
    old.write_bytes(contents)
    assert (
        main(
            [
                "init",
                "--adr-dir",
                "docs/decisions",
                "--notes",
                "notes",
                "--empty",
                "--name",
                "Another workspace",
                "--target",
                "client=.",
                "--target",
                "web=.",
            ]
        )
        == 0
    )
    assert main(candidate("N1", "--reason", "Preserve accents.")) == 0
    config = Path("lorevise.yml")
    catalog = Catalog.load(config)
    assert catalog.name == "Another workspace"
    assert catalog.get("ADR-001-original").effective == "accepted"
    assert catalog.get("N1").effective == "proposed"
    assert main(candidate("n1")) == 2
    assert main(candidate("N1")) == 2
    capsys.readouterr()
    assert main(["doctor", "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["levels"]["L1"] == 1
    assert result["levels"]["legacy"] == 1
    assert result["targets"] == ["client", "web"]
    assert not Path(".lorevise").exists()
    config.unlink()
    assert "Preserve accents" in Path("notes/N1.md").read_text()
    assert old.read_bytes() == contents


def test_three_levels_are_safe_by_default(config, capsys):
    root = config.parent / "app"
    for name in ("label.py", "test.py"):
        (root / name).write_text("valid")
    common = ["-c", str(config)]
    linked = [
        "--target",
        "app",
        "--source",
        "label.py",
        "--owner",
        "Reader",
        "--revisit",
        "Rules change.",
    ]
    full = [*linked, "--test", "test.py", "--case", "Reader::test_labels", "--behavior", "label"]
    for level, options in [("L1", []), ("L2", linked), ("L3", full)]:
        args = candidate(level, "--level", level, *options, *common)
        note = config.parent / "notes" / f"{level}.md"
        assert main([*args, "--preview"]) == 0
        assert not note.exists()
        assert main(args) == 0
        assert main(args) == 2
        text = note.read_text()
        assert "status: proposed" in text
        note.write_text(text.replace("status: proposed", "status: accepted"))
    catalog = Catalog.load(config)
    assert not catalog.findings()
    assert catalog.get("L3").behaviors["label"].targets["app"] == "unknown"
    assert main(["doctor", *common]) == 0
    assert "not proof" in capsys.readouterr().out
    assert main(["doctor", "--strict", "--revision", "missing", *common]) == 1
    (root / "test.py").unlink()
    assert main(["doctor", *common]) == 1


@pytest.mark.parametrize(
    "args",
    [
        ["--level", "L2"],
        ["--level", "L3"],
        ["--target", "app"],
        ["--source", "invalid"],
        ["--notes", "../elsewhere"],
        ["--level", "L2", "--source", "../x", "--target", "app", "--owner", "A", "--revisit", "B"],
    ],
)
def test_reject_bad_proposals_without_partial_files(config, args):
    assert main(candidate("A", "-c", str(config), *args)) == 2
    assert not list((config.parent / "notes").iterdir())


@pytest.mark.parametrize(
    "args",
    [
        ["--target", "../x"],
        ["--target", "client=missing"],
        ["--target", "a=.", "--target", "a=."],
        ["--adr-dir", "missing"],
        ["--notes", "../unsafe"],
        ["--notes", ".git"],
    ],
)
def test_init_validates_before_writing(tmp_path, args):
    assert main(["init", str(tmp_path), *args]) == 2
    assert not list(tmp_path.iterdir())


def test_doctor_reports_missing_config(tmp_path, capsys):
    assert main(["doctor", "--json", "-c", str(tmp_path / "missing.yml")]) == 2
    assert "init" in json.loads(capsys.readouterr().err)["error"]
