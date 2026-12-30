import json
import subprocess

import pytest

from lorevise.changes import analyze
from lorevise.cli import main


@pytest.fixture
def repo(config, add):
    root = config.parent

    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    git("init", "-q")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture" + "@" + "localhost")
    git("config", "commit.gpgsign", "false")
    git("config", "core.autocrlf", "false")
    (root / "app/a file.py").write_text("source\n")
    add(extra="targets:\n  app:\n    state: located\n    sources: [a file.py]")
    add("B", extra="depends_on: [A]")
    add("C", status="proposed", extra="supersedes: [B]")
    git("add", "--", "lorevise.yml", "notes", "app/a file.py")
    git("commit", "-qm", "fictional workspace")
    return git


@pytest.fixture
def review(config, capsys):
    def run(*args):
        assert main(["review", "-c", str(config), "--json", *args]) == 0
        return json.loads(capsys.readouterr().out)

    return run


def test_worktree_includes_untracked_gaps_and_inactive_history(repo, review, config):
    assert review()["changes"] == []
    (config.parent / "app/a file.py").write_text("edit")
    (config.parent / "orphan.txt").write_text("new")
    report = review()
    assert report["unmapped"] == ["orphan.txt"]
    rows = {row["id"]: row for row in report["decisions"]}
    assert rows["A"]["paths"] == ["app/a file.py"]
    assert rows["B"]["via"] == ["A"]
    assert rows["C"]["status"] == "proposed"
    assert report["summary"]["accepted"] == 2
    assert repo("diff", "--cached", "--name-only") == ""


def test_adr_metadata_review_respects_git_snapshots(repo, config, review):
    root = config.parent
    (root / "archive").mkdir()
    (root / "links").mkdir()
    config.write_text(
        config.read_text().replace(
            "targets:", "  - {path: archive, format: adr, metadata: links}\ntargets:"
        )
    )
    (root / "archive/first.md").write_text("Status: accepted\n## Decision\nIndex titles.\n")
    link = root / "links/book.yaml"
    link.write_text("id: BOOK\ndocument: archive/first.md\nlevel: L1\n")
    repo("add", "--", "lorevise.yml", "archive/first.md", "links/book.yaml")
    repo("commit", "-qm", "adopt fixture")
    base = repo("rev-parse", "HEAD")
    repo("mv", "archive/first.md", "archive/second.md")
    link.write_text("id: BOOK\ndocument: archive/second.md\nlevel: L1\n")
    repo("add", "--", "links/book.yaml")
    link.write_text("unrelated working copy")
    staged = review("--staged")
    repo("commit", "-qm", "rename fixture")
    for report in (staged, review("--base", base)):
        assert not report["unmapped"]
        (row,) = report["decisions"]
        assert row["id"] == "BOOK" and row["previous_status"] == "accepted"
        assert row["paths"] == ["archive/first.md", "archive/second.md", "links/book.yaml"]
        assert row["metadata_source"] == "links/book.yaml"


def test_rename_reads_index_and_old_links_not_dirty_notes(config, repo, review):
    repo("mv", "app/a file.py", "app/new name.py")
    (config.parent / "notes/A.md").write_text("broken")
    result = review("--staged")
    assert result["changes"] == [{"kind": "R", "paths": ["app/a file.py", "app/new name.py"]}]
    assert result["decisions"][0]["targets"]["app"]["verification"] == "missing"
    assert result["unmapped"] == ["app/new name.py"]


def test_selected_config_applies_to_both_review_snapshots(config, repo, monkeypatch, capsys):
    monkeypatch.chdir(config.parent)
    custom = config.parent / "custom.yml"
    custom.write_bytes(config.read_bytes())
    config.write_bytes(b"not the selected config")
    repo("add", "--", config.name, custom.name)
    repo("commit", "-qm", "select a separate configuration")
    base = repo("rev-parse", "HEAD")
    custom.write_text(custom.read_text().replace("Studio", "Gallery"))
    repo("add", "--", custom.name)
    custom.write_bytes(b"unrelated working copy")
    args = ["review", "-c", custom.name, "--json"]
    assert main([*args, "--staged"]) == 0
    staged = json.loads(capsys.readouterr().out)
    repo("commit", "-qm", "update project name")
    assert main([*args, "--base", base]) == 0
    for result in (staged, json.loads(capsys.readouterr().out)):
        assert not result["unmapped"]
        assert {row["id"] for row in result["decisions"]} == {"A", "B", "C"}
        for row in result["decisions"]:
            assert row["previous_status"] == row["status"]
            assert row["paths"] == [custom.name]


def test_base_keeps_deleted_note_and_uses_head(repo, review, config):
    base = repo("rev-parse", "HEAD")
    repo("rm", "notes/A.md", "app/a file.py")
    repo("commit", "-qm", "remove fixture")
    (config.parent / "notes/B.md").write_text("broken")
    report = review("--base", base)
    assert report["base"] == base and report["head"] == repo("rev-parse", "HEAD")
    rows = {row["id"]: row for row in report["decisions"]}
    assert rows["A"]["status"] == "removed"
    assert rows["A"]["previous_status"] == "accepted"
    assert rows["A"]["tier"] == "history" and rows["A"]["distance"] == 0
    assert rows["B"]["tier"] == "required" and rows["B"]["distance"] == 1
    assert rows["C"]["tier"] == "history" and rows["C"]["distance"] == 2
    assert rows["B"]["findings"][0]["code"] == "broken-reference"


def test_unborn_index_and_invalid_base(config, review, capsys, add):
    add()
    subprocess.run(["git", "init", "-q"], cwd=config.parent, check=True)
    subprocess.run(["git", "add", "--", "lorevise.yml", "notes"], cwd=config.parent, check=True)
    assert review("--staged")["decisions"][0]["id"] == "A"
    assert main(["review", "-c", str(config), "--base", "not-a-ref", "--json"]) == 2
    assert "error" in json.loads(capsys.readouterr().err)


def test_paths_without_git_and_human_output(config, review, add, capsys):
    add()
    assert review("--paths", "notes")["decisions"][0]["id"] == "A"
    assert main(["review", "-c", str(config), "--paths", "new/file"]) == 0
    assert "Unmapped: new/file" in capsys.readouterr().out
    assert main(["review", "-c", str(config), "--paths", "../outside"]) == 2


def test_review_tiers_keep_shortest_path_and_full_graph(config, review, add, capsys):
    add(extra="level: L1")
    add("B", extra="level: L1\ndepends_on: [A]")
    add("C", extra="level: L1\ndepends_on: [B]", body="## Decision\nDistant detail.")
    add("D", extra="level: L1\ndepends_on: [A, C]")
    args = ["--paths", "notes/A.md"]
    report = review(*args)
    rows = {row["id"]: row for row in report["decisions"]}
    assert {key: (row["distance"], row["tier"]) for key, row in rows.items()} == {
        "A": (0, "required"),
        "B": (1, "recommended"),
        "C": (2, "reference"),
        "D": (1, "recommended"),
    }
    assert rows["D"]["via"] == ["A", "C"]
    assert rows["C"]["intent"] == "Distant detail."
    assert main(["review", "-c", str(config), *args]) == 0
    text = capsys.readouterr().out
    assert "Distant detail." not in text and "--full" in text and "Recommended" in text
    assert main(["review", "-c", str(config), *args, "--full"]) == 0
    assert "Distant detail." in capsys.readouterr().out
    both = review(*args, "notes/C.md")
    direct = next(row for row in both["decisions"] if row["id"] == "C")
    assert direct["distance"] == 0 and direct["tier"] == "required"


def test_subdirectory_workspace_isolated_from_siblings(repo, config):
    nested = config.parent / "first"
    assert main(["init", str(nested)]) == 0
    repo("add", "--", "first/lorevise.yml", "first/docs/decisions/D-001.md")
    repo("commit", "-qm", "nested sample")
    base = repo("rev-parse", "HEAD")
    note = nested / "docs/decisions/D-001.md"
    note.write_text(note.read_text().replace("proposed", "accepted"))
    (config.parent / "app/a file.py").write_text("unrelated")
    repo("add", "--", "first/docs/decisions/D-001.md", "app/a file.py")
    staged = analyze(nested / "lorevise.yml", staged=True)
    repo("commit", "-qm", "update nested sample")
    committed = analyze(nested / "lorevise.yml", base=base)
    for result in [staged, committed]:
        assert result["changes"] == [{"kind": "M", "paths": ["docs/decisions/D-001.md"]}]
        assert result["decisions"][0]["previous_status"] == "proposed"
        assert result["decisions"][0]["status"] == "accepted"
