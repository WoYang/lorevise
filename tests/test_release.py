import re
import subprocess
import tomllib
import zipfile
from pathlib import Path

import pytest

from tools import release


def test_public_release_notes_match_package_version():
    files = release.collect(release.ROOT)
    version = tomllib.loads(files["pyproject.toml"].decode())["project"]["version"]
    notes = f"docs/releases/v{version}.md"
    for name in ("README.md", "README.zh-CN.md"):
        intro = files[name].decode().split("\n## ", 1)[0]
        assert f"\n{version} · " in intro and f"]({notes})" in intro, name
    assert files["docs/quickstart.zh-CN.md"].decode().startswith(f"# Lorevise {version} · ")
    assert files[notes].decode().startswith(f"# Lorevise v{version} · ")
    releases = re.findall(r"^## (\d+\.\d+\.\d+) · ", files["CHANGELOG.md"].decode(), re.MULTILINE)
    assert releases[0] == version


def test_public_documents_link_within_the_bundle(tmp_path):
    payload = release.collect(release.ROOT)
    stage = tmp_path / "review"
    release.materialize(stage, payload)
    for name, blob in payload.items():
        if not name.endswith(".md"):
            continue
        for target in re.findall(r"\]\(([^)]+)\)", blob.decode()):
            destination = (stage / Path(name).parent / target).resolve()
            assert destination.is_relative_to(stage.resolve())
            assert destination.exists(), (name, target)


def test_private_terms_are_optional_external_and_not_echoed(tmp_path):
    outside = tmp_path / "values.txt"
    outside.write_text("Needle\n", encoding="utf-8")
    root = tmp_path / "source"
    root.mkdir()
    (root / release.MANIFEST).write_text("note.md\npublic-files.txt\n")
    (root / "note.md").write_text("The NEEDLE in the haystack.")
    with pytest.raises(ValueError, match="private term found") as failure:
        release.collect(root, release.private_terms(outside))
    assert "needle" not in str(failure.value).casefold()
    with pytest.raises(ValueError, match="outside"):
        release.private_terms(release.ROOT / release.MANIFEST)


def test_screenshot_rejects_extra_bytes_and_invalid_data():
    screenshot = (release.ROOT / "docs/board.png").read_bytes()
    release.check_screenshot(screenshot)
    for invalid in (screenshot + b"trailing", screenshot[:-1], b"", screenshot[:8]):
        with pytest.raises(ValueError):
            release.check_screenshot(invalid)


def test_failed_review_stops_before_build_or_publication(monkeypatch):
    def forbidden(*args):
        pytest.fail("must not build or publish after a failed approval check")

    monkeypatch.setattr(release, "publish", forbidden)
    monkeypatch.setattr(release, "verify", forbidden)
    with pytest.raises(ValueError, match="changed"):
        release.release("org/demo", "0" * 64)


def test_bundle_is_reproducible_and_allowlisted(tmp_path):
    manifest = tmp_path / release.MANIFEST
    manifest.write_text("note.md\npublic-files.txt\n")
    (tmp_path / "local.txt").write_text("not for distribution")
    (tmp_path / "note.md").write_text("hello")
    files = release.collect(tmp_path)
    assert "local.txt" not in files
    digest = release.bundle(files, tmp_path / "one.zip")
    assert release.bundle(files, tmp_path / "two.zip") == digest
    with zipfile.ZipFile(tmp_path / "one.zip") as archive:
        assert archive.namelist() == ["lorevise/note.md", "lorevise/public-files.txt"]
    release.confirm("example/tools", digest, digest)
    (tmp_path / "note.md").write_text("updated")
    changed = release.bundle(release.collect(tmp_path), tmp_path / "three.zip")
    with pytest.raises(ValueError, match="changed"):
        release.confirm("example/tools", digest, changed)
    with pytest.raises(ValueError, match="OWNER"):
        release.confirm("-unsafe/repo", digest, digest)


@pytest.mark.parametrize("path", [".private", "../notes", "/root", ".git/config"])
def test_no_implicit_private_files(tmp_path, path):
    (tmp_path / release.MANIFEST).write_text(f"{path}\npublic-files.txt\n")
    with pytest.raises(ValueError):
        release.collect(tmp_path)


def test_sensitive_text_blocks_release(tmp_path):
    (tmp_path / release.MANIFEST).write_text("note.md\npublic-files.txt\n")
    (tmp_path / "note.md").write_text("dev" + "@" + "example.org")
    with pytest.raises(ValueError, match="inspect"):
        release.collect(tmp_path)


def test_publication_commands_are_isolated(tmp_path, monkeypatch):
    calls = []
    run = release.command

    def fake_command(folder, args, env, capture=False):
        assert folder == tmp_path and env["GH_HOST"] == "github.com"
        assert "GIT_DIR" not in env and "GH_REPO" not in env
        calls.append(args)
        if args[0] == "git" and (args[1] in {"init", "add", "ls-files"} or "commit" in args):
            return run(folder, args, env, capture)
        return ""

    (tmp_path / "note.md").write_bytes(b"example")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Fixture")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "fixture@localhost")
    monkeypatch.setenv("GIT_DIR", "unexpected")
    monkeypatch.setattr(release.shutil, "which", lambda name: name)
    monkeypatch.setattr(release, "command", fake_command)
    release.publish(tmp_path, "org/demo", {"note.md": b"example"})
    assert calls[-2][:5] == ["gh", "repo", "create", "org/demo", "--public"]
    assert calls[-1][-1] == "main:main"
    monkeypatch.delenv("GIT_DIR")
    raw = subprocess.check_output(["git", "cat-file", "commit", "HEAD"], cwd=tmp_path, text=True)
    assert "\nparent " not in raw
    for role in ("author", "committer"):
        assert re.search(rf"^{role} Lorevise contributors <> \d+ \+0000$", raw, re.MULTILINE)
    subprocess.run(["git", "fsck", "--strict"], cwd=tmp_path, check=True)
