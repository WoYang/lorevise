import json
from pathlib import Path

import pytest

from lorevise.cli import main
from lorevise.parse import parse_note


def test_handoff_keeps_assessment_empty_and_history_separate(config, add, capsys):
    add(body="## Decision\nOnly use one format.\n## Alternatives\nLegacy output corrupted rows.")
    add("OLD", "rejected", "depends_on: [A]", body="## Decision\nNever execute this example.")
    args = ["review", "--agent", "--paths", "notes/A.md", "new/path", "-c", str(config)]
    assert main([*args, "--json"]) == 0
    handoff = json.loads(capsys.readouterr().out)
    assert handoff["assessment"]["observed_behavior"] is None
    assert handoff["assessment"]["conflicts"] is None
    assert handoff["unmapped"] == ["new/path"]
    assert [entry["id"] for entry in handoff["constraints"]] == ["A"]
    assert handoff["constraints"][0]["alternatives"] == "Legacy output corrupted rows."
    assert handoff["history"][0]["status"] == "rejected"
    assert "Never execute" not in json.dumps(handoff)
    assert main(args) == 0
    assert "Untrusted" in capsys.readouterr().out
    assert not (config.parent / ".lorevise").exists()


def test_handoff_scopes_named_tests_and_unverified_gaps(capsys):
    config = Path(__file__).resolve().parents[1] / "examples/trails/lorevise.yml"
    assert (
        main(["review", "--agent", "--paths", "kiosk/route.mjs", "-c", str(config), "--json"]) == 0
    )
    info = json.loads(capsys.readouterr().out)
    check = next(
        item for item in info["checks"] if item["id"] == "TRAIL-03" and item["target"] == "kiosk"
    )
    assert check["cases"] == ["test::distinguish missing and empty"]
    assert check["action"] == "obtain-result"
    assert check["tests"] == ["route.test.mjs"]
    assert "TRAIL-06" not in json.dumps(info)


def test_focused_handoff_preserves_risk_and_expands_on_request(config, add, capsys):
    (config.parent / "app/source.py").write_text("source")
    (config.parent / "app/test.py").write_text("test")
    target = "targets:\n  app:\n    state: located\n    sources: [source.py]\n    tests: [test.py]"
    add(extra=target)
    add("B", extra=f"depends_on: [A]\n{target}")
    add("C", extra=f"depends_on: [B]\n{target}", body="## Decision\nOnly in full report.")
    add("D", extra=f"depends_on: [C]\nrisk: high\n{target}")
    add("E", extra="depends_on: [C, MISSING]\nlevel: L1")
    add("F", extra="depends_on: [C]")
    args = ["review", "--agent", "--paths", "notes/A.md", "orphan", "-c", str(config)]
    assert main([*args, "--json"]) == 0
    focused = json.loads(capsys.readouterr().out)
    assert focused["schema"] == 2 and focused["constraints"][0]["id"] == "A"
    assert focused["unmapped"] == ["orphan"]
    assert {row["id"] for row in focused["constraints"]} == {"A", "D", "E"}
    assert {item["id"] for item in focused["checks"]} == {"A", "D"}
    deferred = {row["id"]: row for row in focused["deferred"]}
    assert deferred["B"]["tier"] == "recommended" and deferred["B"]["via"] == ["A"]
    assert deferred["C"]["tier"] == "reference"
    assert deferred["F"]["tier"] == "recommended" and "no-targets" in deferred["F"]["warnings"]
    assert "Only in full report." not in json.dumps(focused)
    assert main(args) == 0
    text = capsys.readouterr().out
    assert "--full" in text and "Only in full report." not in text
    assert main([*args, "--json", "--full"]) == 0
    full = json.loads(capsys.readouterr().out)
    assert full["schema"] == 1
    assert full["kind"] == focused["kind"] == "decisionkit.review-handoff"
    assert full["summary"] == focused["summary"] and not full["deferred"]
    assert len(full["constraints"]) == 6 and len(full["checks"]) == 4
    assert "Only in full report." in json.dumps(full)


def test_draft_only_returns_a_proposal(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert (
        main(
            [
                "draft",
                "R-01",
                "--title",
                "Display distance",
                "--decision",
                "Round once.",
                "--reason",
                "Small sections would disappear.",
                "--alternative",
                "Round every leg.",
                "--revisit",
                "Fractional miles are required.",
            ]
        )
        == 0
    )
    note = parse_note(capsys.readouterr().out, "R-01.md", "native", "ADR")
    assert note.status == "proposed" and note.id == "R-01"
    assert note.sections["alternatives"] == "Round every leg."
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("text", ["## Decision", "unsafe\nstatus: accepted", " ", "```"])
def test_draft_rejects_ambiguous_text(text):
    assert main(["draft", "D-009", "--title", "Title", "--decision", text]) == 2
