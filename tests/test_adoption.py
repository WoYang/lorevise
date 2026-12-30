import json
import subprocess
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


def test_setup_preview_and_repeat_without_fake_decisions(tmp_path, capsys):
    for name in ("AGENTS.md", ".gitignore", ".gitlab-ci.yml"):
        (tmp_path / name).write_text("keep\n")
    args = ["setup", str(tmp_path), "--lang", "zh-CN", "--json"]
    assert main([*args, "--preview"]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert preview["written"] == [] and preview["diagnosis"]["decisions"] == 0
    assert not (tmp_path / "docs").exists() and not (tmp_path / ".lorevise").exists()
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["written"] == preview["create"]
    assert set(report["written"]) == {
        "lorevise.yml",
        "docs/decisions/.gitkeep",
        ".lorevise/.gitignore",
        ".lorevise/board.html",
    }
    assert 'lang="zh-CN"' in (tmp_path / report["board"]).read_text(encoding="utf-8")
    assert not Catalog.load(tmp_path / "lorevise.yml").records
    before = {item: item.stat().st_mtime_ns for item in tmp_path.rglob("*")}
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["written"] == []
    assert before == {item: item.stat().st_mtime_ns for item in tmp_path.rglob("*")}
    for name in ("AGENTS.md", ".gitignore", ".gitlab-ci.yml"):
        assert (tmp_path / name).read_text() == "keep\n"


def test_setup_requires_explicit_archive_and_preserves_original(tmp_path, capsys):
    folder = tmp_path / "docs/decisions"
    folder.mkdir(parents=True)
    old = folder / "001-units.md"
    old.write_text("# Distances\nStatus: Accepted\n\n## Decision\nUse metres.\n")
    original = old.read_bytes()
    args = ["setup", str(tmp_path), "--json"]
    assert main(args) == 2
    assert "--adr-dir" in json.loads(capsys.readouterr().err)["error"]
    assert not (tmp_path / "lorevise.yml").exists()
    args += ["--adr-dir", "docs/decisions", "--target", "client=."]
    assert main(args) == 0
    info = json.loads(capsys.readouterr().out)["diagnosis"]
    assert info["decisions"] == 1 and info["targets"] == ["client"]
    assert (tmp_path / "docs/lorevise/.gitkeep").is_file()
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["written"] == []
    assert old.read_bytes() == original
    assert main(candidate("N1", "-c", str(tmp_path / "lorevise.yml"))) == 0
    assert (tmp_path / "docs/lorevise/N1.md").is_file()
    assert list(folder.iterdir()) == [old]


def test_setup_reuses_only_the_project_config(config, add, capsys):
    add(extra="level: L1")
    other = config.parent / "other.yml"
    other.write_bytes(b"unrelated settings")
    original = config.read_bytes()
    args = ["setup", str(config.parent), "--json"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["config"] == config.name and result["diagnosis"]["decisions"] == 1
    assert main([*args, "--target", "other=."]) == 2
    assert config.read_bytes() == original and other.read_bytes() == b"unrelated settings"


@pytest.mark.parametrize("name", ["board.html", ".gitignore"])
def test_setup_conflicts_do_not_partially_adopt(tmp_path, name):
    folder = tmp_path / ".lorevise"
    folder.mkdir()
    custom = folder / name
    custom.write_bytes(b"not a generated file")
    assert main(["setup", str(tmp_path)]) == 2
    assert not (tmp_path / "lorevise.yml").exists() and not (tmp_path / "docs").exists()
    assert list(folder.iterdir()) == [custom] and custom.read_bytes() == b"not a generated file"


def test_setup_invalid_archive_or_target_is_read_only(tmp_path, capsys):
    folder = tmp_path / "docs/adr"
    folder.mkdir(parents=True)
    (folder / "001.md").write_text("# Incomplete\nStatus: accepted\n")
    args = ["setup", str(tmp_path), "--adr-dir", "docs/adr", "--json"]
    assert main(args) == 1
    assert json.loads(capsys.readouterr().out)["written"] == []
    assert main([*args, "--target", "client=missing"]) == 2
    assert not (tmp_path / "lorevise.yml").exists() and not (tmp_path / ".lorevise").exists()
    assert not (tmp_path / "docs/lorevise").exists()


def test_setup_fresh_checkout_keeps_notes_but_not_private_board(tmp_path):
    source = tmp_path / "project with spaces"
    source.mkdir()
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    assert main(["setup", str(source)]) == 0
    visible = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard"], cwd=source, text=True
    ).splitlines()
    assert set(visible) == {"docs/decisions/.gitkeep", "lorevise.yml"}
    checkout = tmp_path / "checkout"
    for name in visible:
        dest = checkout / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((source / name).read_bytes())
    assert main(["doctor", "-c", str(checkout / "lorevise.yml")]) == 0
    assert main(["setup", str(checkout)]) == 0
    assert (checkout / ".lorevise/board.html").is_file()


def test_setup_rolls_back_its_own_files_on_write_error(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    docs.mkdir()
    original = Path.open

    def fail_board(path, mode="r", *args, **kwargs):
        if path.name == "board.html" and "x" in mode:
            raise PermissionError("output unavailable")
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", fail_board)
    assert main(["setup", str(tmp_path)]) == 2
    assert list(tmp_path.rglob("*")) == [docs]


def test_setup_previews_reject_unsafe_destinations(tmp_path):
    args = ["setup", str(tmp_path), "--preview"]
    for notes in ("../escape", ".git/notes", ".lorevise/notes", "lorevise.yml/notes"):
        assert main([*args, "--notes", notes]) == 2
    (tmp_path / "docs").write_bytes(b"regular file")
    assert main(args) == 2
    assert not (tmp_path / "lorevise.yml").exists()


def test_setup_never_follows_a_link_to_an_external_board_dir(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    try:
        (project / ".lorevise").symlink_to(elsewhere, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks unavailable")
    assert main(["setup", str(project)]) == 2
    assert not list(elsewhere.iterdir()) and not (project / "lorevise.yml").exists()
