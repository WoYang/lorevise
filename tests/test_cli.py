import base64
import hashlib
import json
import re
from pathlib import Path

import pytest

from lorevise.cli import main

TRAILS = str(Path(__file__).resolve().parents[1] / "examples/trails/lorevise.yml")


def test_init_is_safe_and_ready_for_review(tmp_path, capsys):
    assert main(["init", str(tmp_path)]) == 0
    assert main(["init", str(tmp_path)]) == 2
    assert "refusing" in capsys.readouterr().err
    options = ["-c", str(tmp_path / "lorevise.yml")]
    assert main(["search", "encoding", *options]) == 0
    assert "No matching" in capsys.readouterr().out
    assert main(["search", "encoding", "--all", "--json", *options]) == 0
    assert json.loads(capsys.readouterr().out)[0]["id"] == "D-001"
    assert main(["check", "--strict", *options]) == 0
    assert main(["board", *options]) == 0
    assert main(["board", *options]) == 2
    assert main(["board", "--force", *options]) == 0


def test_legacy_workspace_requires_unambiguous_selection(config, add, monkeypatch, capsys):
    add(extra="level: L1")
    monkeypatch.chdir(config.parent)
    legacy = config.rename("decisionkit.yml")
    assert main(["init", "--empty"]) == 2
    assert not config.exists() and not Path("docs").exists()
    assert main(["check", "--strict"]) == 0
    assert main(["check", "-c", "lorevise.yml"]) == 2
    assert main(["board"]) == 0
    assert Path(".lorevise/board.html").is_file()
    assert not Path(".decisionkit").exists()
    config.write_bytes(legacy.read_bytes())
    assert main(["doctor"]) == 2
    assert "-c" in capsys.readouterr().err
    assert main(["check", "-c", "lorevise.yml"]) == 0
    assert main(["check", "-c", "decisionkit.yml"]) == 0


@pytest.mark.parametrize(("command", "extension"), [("index", "json"), ("board", "html")])
def test_old_exports_require_explicit_replacement(config, add, command, extension):
    add()
    path = config.parent / f"old.{extension}"
    args = [command, "-c", str(config), "-o", str(path)]
    assert main(args) == 0
    current = path.read_bytes()
    assert b'lorevise"' in current[:100]
    legacy = current.replace(b'lorevise"', b'decisionkit"', 1)
    path.write_bytes(legacy)
    assert main(args) == 2
    assert path.read_bytes() == legacy
    assert main([*args, "--force"]) == 0
    assert path.read_bytes() == current


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["related", "guide"], "TRAIL-03"),
        (["impact", "TRAIL-01"], "TRAIL-05"),
        (["show", "TRAIL-02"], "reported-passed"),
        (["show", "TRAIL-01"], "Replaced by"),
        (["show", "TRAIL-06"], "no-tests"),
        (["fingerprint", "TRAIL-02", "guide"], ""),
    ],
)
def test_commands(capsys, arguments, expected):
    assert main([*arguments, "-c", TRAILS]) == 0
    output = capsys.readouterr().out
    if expected:
        assert expected in output
    else:
        assert re.fullmatch("[a-f0-9]{64}\\n", output)


def test_check_exit_codes(config, add, capsys):
    options = ["-c", str(config), "--json"]
    assert main(["check", *options]) == 0
    assert json.loads(capsys.readouterr().out)[0]["code"] == "empty"
    assert main(["check", "--strict", *options]) == 1
    add(extra="depends_on: [NOPE]")
    assert main(["check", *options]) == 1
    assert main(["fingerprint", "A", "app", *options]) == 2
    assert "error" in json.loads(capsys.readouterr().err)


def test_no_board_injection_or_implicit_overwrite(config, add, tmp_path):
    payload = "</script><script>alert('hello')</script>"
    add(body="## Decision\n" + payload)
    output = tmp_path / "board.html"
    args = ["board", "--lang", "zh-CN", "-o", str(output), "-c", str(config)]
    assert main(args) == 0
    text = output.read_text(encoding="utf-8")
    assert payload not in text and "\\u003c/script>" in text
    assert 'lang="zh-CN"' in text and 'src="http' not in text
    assert "innerHTML" not in text
    assert "unsafe-inline" not in text
    for tag in ("style", "script"):
        content = text.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
        digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in text
    output.write_text("keep")
    assert main([*args, "--force"]) == 2
    assert output.read_text() == "keep"
    assert main(["index", "-o", str(output), "-c", str(config)]) == 2


def test_source_snapshot_requires_explicit_consent(config, add):
    original = add(body="## Decision\nRead.\n## Appendix\nUnindexed </script> text")
    options = ["-c", str(config)]
    output = config.parent / ".lorevise/board.html"
    assert main(["board", *options]) == 0
    assert "Unindexed" not in output.read_text(encoding="utf-8")
    assert main(["board", *options, "--include-source", "--force"]) == 0
    text = output.read_text(encoding="utf-8")
    assert "Unindexed </script>" not in text
    snapshot = json.loads(
        text.split('id="dataset" type="application/json">')[1].split("</script>")[0]
    )
    assert snapshot["sourceTexts"] == {"A": original.read_text(encoding="utf-8")}
    assert main(["index", *options]) == 0
    assert "Unindexed" not in (output.parent / "index.json").read_text(encoding="utf-8")


def test_deterministic_json_index(config, add):
    add()
    path = config.parent / ".lorevise/index.json"
    assert main(["index", "-c", str(config)]) == 0
    original = path.read_bytes()
    assert main(["index", "--force", "-c", str(config)]) == 0
    assert json.loads(original)["records"][0]["decision"]["title"] == "Title A"
    assert path.read_bytes() == original
