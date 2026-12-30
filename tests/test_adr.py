import json
from pathlib import Path

import pytest

from lorevise.catalog import Catalog
from lorevise.changes import analyze
from lorevise.cli import main
from lorevise.model import InputError

NOTE = """# 保留标点
状态\uff1a已采纳

## 背景
书名可能包含标点。
## 决策
只在检索时忽略标点。
## 备选方案
改写书名。
## 前提条件
检索键与书名分离。
## 重新准入条件
更换索引时复核。
## 验证
文档写着通过。没有运行结果。
## 后果
展示原文。
"""
CONFIG = """version: 1
name: Archive
sources:
  - path: notes
    format: adr
    namespace: BOOK
    status_aliases: {已采纳: accepted, accepted and implemented: accepted}
    headings: {选定方案: decision}
    metadata: links
targets: {app: app}
"""
META = """id: BOOK-SEARCH
document: notes/05-index.md
level: L2
owner: Librarians
risk: high
targets:
  app:
    state: located
    sources: [query.py]
    tests: [test_query.py]
"""


@pytest.fixture
def archive(config, monkeypatch):
    monkeypatch.chdir(config.parent)
    config.write_text(CONFIG, encoding="utf-8")
    Path("notes/05-index.md").write_text(NOTE, encoding="utf-8")
    Path("links").mkdir()
    Path("links/search.yml").write_text(META, encoding="utf-8")
    Path("app/query.py").write_text("source")
    Path("app/test_query.py").write_text("test")
    return config


def test_preflight_is_read_only_and_does_not_assume_aliases(archive, capsys):
    Path("notes/05-desk.md").write_text(
        "# Desk\nStatus: accepted and implemented\n## Local notes\nPrivate text."
    )
    Path("notes/.hidden.md").write_text("# Hidden")
    before = {path: path.read_bytes() for path in Path.cwd().rglob("*") if path.is_file()}
    assert main(["inspect", "notes", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["summary"]["documents"] == 2
    assert report["summary"]["recognized_status"] == 0
    assert report["summary"]["structured_decisions"] == 1
    assert report["summary"]["mapped_sources"] == 0
    assert report["records"][0]["unsupported_headings"] == ["Local notes"]
    assert "Private text" not in str(report)
    assert all("duplicate-number" in row["issues"] for row in report["records"])
    assert main(["inspect", "notes", "--strict"]) == 1
    assert "duplicate-number" in capsys.readouterr().out
    assert main(["inspect", "notes", "-c", str(archive), "--json"]) == 0
    configured = json.loads(capsys.readouterr().out)
    assert configured["summary"]["recognized_status"] == 2
    assert configured["summary"]["mapped_sources"] == 1
    assert configured["records"][1]["id"] == "BOOK-SEARCH"
    assert before == {path: path.read_bytes() for path in Path.cwd().rglob("*") if path.is_file()}


def test_metadata_links_without_rewriting_the_adr(archive, capsys):
    catalog = Catalog.load(archive, include_source=True)
    record = catalog.get("BOOK-SEARCH")
    assert record.current and not record.findings
    assert record.decision.source == "notes/05-index.md"
    assert record.decision.metadata_source == "links/search.yml"
    assert catalog.source_texts == {"BOOK-SEARCH": NOTE}
    assert record.decision.sections["alternatives"] == "改写书名。"
    assert record.decision.sections["consequences"] == "展示原文。"
    assert record.decision.sections["assumptions"] == "检索键与书名分离。"
    assert record.decision.sections["verification"].startswith("文档")
    assert record.observations["app"].verification == "linked"
    assert catalog.related("links/search.yml") == [record]
    assert catalog.search("检索时") == [record]
    assert main(["inspect", "notes", "-c", str(archive), "--strict"]) == 0
    assert main(["show", "BOOK-SEARCH"]) == 0
    assert "links/search.yml" in capsys.readouterr().out
    report = analyze(archive, paths=["app/query.py", "app/test_query.py", "elsewhere"])
    assert report["decisions"][0]["tier"] == "required"
    assert report["unmapped"] == ["elsewhere"]
    assert Path("notes/05-index.md").read_text(encoding="utf-8") == NOTE


@pytest.mark.parametrize(
    ("status", "code"),
    [
        ("", "missing-status"),
        ("状态为已采纳。", "missing-status"),
        ("状态\uff1a已采纳。后来废弃。", "unknown-status"),
        ("Status: accepted\n状态\uff1a已采纳", "ambiguous-status"),
        ("Status: accepted\n## History\nStatus: rejected", "ambiguous-status"),
        ("Status: accepted\n## 状态\nRejected", "ambiguous-status"),
        ("## Status\naccepted\narchived", "unknown-status"),
        ("~~~\n状态\uff1a已采纳\n## Decision\nInvalid\n~~~", "missing-status"),
    ],
)
def test_uncertain_status_is_never_active(archive, status, code):
    Path("notes/05-index.md").write_text(NOTE.replace("状态\uff1a已采纳", status), encoding="utf-8")
    catalog = Catalog.load(archive)
    record = catalog.get("BOOK-SEARCH")
    assert record.effective == "proposed"
    assert record.decision.sections["decision"] == "只在检索时忽略标点。"
    assert code in {item.code for item in record.findings}
    assert analyze(archive, paths=["app/query.py"])["decisions"][0]["tier"] == "history"


def test_only_explicit_sections_become_decisions(archive):
    path = Path("notes/05-index.md")
    path.write_text(NOTE.replace("## 决策", "## 选定方案"), encoding="utf-8")
    assert Catalog.load(archive).get("BOOK-SEARCH").current
    for body, issue in [
        (NOTE.replace("## 决策", "## 初步提案"), "missing-decision"),
        (NOTE + "\n## Decision\nAnother decision", "ambiguous-decision"),
    ]:
        path.write_text(body, encoding="utf-8")
        record = Catalog.load(archive).get("BOOK-SEARCH")
        assert record.decision.status == "accepted"
        assert record.effective == "proposed"
        assert issue in {item.code for item in record.findings}


def test_explicit_id_survives_unicode_rename_and_binds_evidence(archive, capsys):
    path = Path("notes/05-index.md")
    new = path.rename("notes/书名.md")
    assert main(["inspect", "notes", "--json"]) == 0
    assert "invalid-id" in json.loads(capsys.readouterr().out)["records"][0]["issues"]
    meta = META.replace(str(path.as_posix()), new.as_posix()).replace("L2", "L3")
    meta += "    cases: [preserves-punctuation]\n"
    Path("links/search.yml").write_text(meta, encoding="utf-8")
    original = Catalog.load(archive).get("BOOK-SEARCH").observations["app"]
    new.write_text(NOTE.replace("只在检索时", "仅检索时"), encoding="utf-8")
    changed = Catalog.load(archive).get("BOOK-SEARCH").observations["app"]
    assert original.fingerprint and original.fingerprint != changed.fingerprint
    assert changed.verification == "linked"


@pytest.mark.parametrize(
    ("field", "value"),
    [("status", "accepted"), ("decision", "Other"), ("revisit", "Other"), ("other", "test")],
)
def test_metadata_cannot_override_original(archive, field, value):
    Path("links/search.yml").write_text(f"{META}{field}: {value}\n")
    with pytest.raises(InputError, match=field):
        Catalog.load(archive)


def test_duplicate_and_orphan_metadata_are_rejected(archive):
    extra = Path("links/extra.yaml")
    extra.write_text(META)
    with pytest.raises(InputError, match="duplicate"):
        Catalog.load(archive)
    extra.write_text(META.replace("notes/05-index.md", "notes/missing.md"))
    with pytest.raises(InputError, match="document"):
        Catalog.load(archive)
    extra.write_text(META.replace("notes/05-index.md", "../outside.md"))
    with pytest.raises(InputError, match="workspace-relative"):
        Catalog.load(archive)


def test_aliases_cannot_redefine_existing_fields(archive):
    for invalid in [
        CONFIG.replace("已采纳: accepted", "rejected: accepted"),
        CONFIG.replace("已采纳: accepted", "Yes: proposed, YES: accepted"),
        CONFIG.replace("已采纳: accepted", "Maybe: tentative"),
        CONFIG.replace("选定方案: decision", "Context: decision"),
        CONFIG.replace("选定方案: decision", "背景: decision"),
        CONFIG.replace("format: adr", "format: native"),
    ]:
        archive.write_text(invalid, encoding="utf-8")
        with pytest.raises(InputError):
            Catalog.load(archive)


def test_inspect_rejects_unsafe_inputs_and_handles_empty(archive, capsys):
    assert main(["inspect", "../outside"]) == 2
    assert main(["inspect", "missing"]) == 2
    assert main(["inspect", "app", "-c", str(archive)]) == 2
    assert main(["inspect", "app", "--strict"]) == 1
    assert "empty" in capsys.readouterr().out
    assert main(["inspect", "app", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["summary"]["documents"] == 0


def test_conflicting_ids_are_visible_before_adoption(archive, capsys):
    Path("notes/Search.md").write_text("# Search\n## Decision\nLimit results.")
    assert main(["inspect", "notes", "-c", str(archive), "--json", "--strict"]) == 1
    rows = json.loads(capsys.readouterr().out)["records"]
    assert all("duplicate-id" in row["issues"] for row in rows)
    with pytest.raises(InputError, match="duplicate decision ID"):
        Catalog.load(archive)


def test_metadata_revisit_provenance_and_missing_links(archive, capsys):
    Path("notes/05-index.md").write_text("# Index\n## Status\nAccepted\n## Decision\nStore titles.")
    Path("links/search.yml").write_text(META + "revisit: Replace the catalog.\n", encoding="utf-8")
    Path("app/query.py").unlink()
    assert main(["inspect", "notes", "-c", str(archive), "--strict"]) == 0
    record = Catalog.load(archive).get("BOOK-SEARCH")
    assert record.decision.sections["revisit when"] == "Replace the catalog."
    assert not record.current
    assert record.observations["app"].verification == "missing"
    assert main(["review", "--paths", "links/search.yml"]) == 0
    assert "Metadata: links/search.yml" in capsys.readouterr().out


def test_metadata_symlinks_and_missing_directory_fail_closed(archive):
    Path("links/search.yml").rename("meta.yml")
    Path("links").rmdir()
    with pytest.raises(InputError, match="missing metadata directory"):
        Catalog.load(archive)
    Path("links").mkdir()
    try:
        Path("links/search.yml").symlink_to(Path.cwd() / "meta.yml")
    except OSError:
        pytest.skip("symlinks unavailable")
    with pytest.raises(InputError, match="symlink"):
        Catalog.load(archive)
