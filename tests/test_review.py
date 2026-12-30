import json
import shutil
from pathlib import Path

import pytest

from lorevise.catalog import Catalog
from lorevise.cli import main


@pytest.fixture
def trails(tmp_path):
    source = Path(__file__).resolve().parents[1] / "examples/trails"
    root = shutil.copytree(
        source, tmp_path / "trails", ignore=shutil.ignore_patterns(".lorevise", ".decisionkit")
    )
    return root / "lorevise.yml"


def test_newline_does_not_hide_an_accepted_constraint(trails):
    path = trails.parent / "guide/route.py"
    path.write_bytes(path.read_bytes() + b"\n")
    catalog = Catalog.load(trails)
    for key in ("TRAIL-02", "TRAIL-03"):
        assert not catalog.search(key)
        assert catalog.search(key, mode="review") == [catalog.get(key)]
    assert catalog.get("TRAIL-02").observations["guide"].verification == "stale"
    assert catalog.get("TRAIL-03").findings[0].code == "unreliable-dependency"


def test_unreported_regression_is_not_inferred_from_file_existence(trails):
    source = trails.parent / "kiosk/route.mjs"
    source.write_text(source.read_text().replace("+ 500", "+ 499"))
    catalog = Catalog.load(trails)
    record = catalog.get("TRAIL-02")
    assert record.observations["kiosk"].verification == "linked"
    assert record.current and not record.findings
    assert catalog.search("TRAIL-02", mode="review") == [record]


def test_matching_failed_report_gets_review_priority(trails, capsys):
    path = trails.parent / "decisions/02-sum.md"
    (trails.parent / "kiosk/failed.txt").write_text("Fixture: 500 metres displayed as 0 km")
    body = path.read_text().replace(
        "    tests: [route.test.mjs]",
        """    tests: [route.test.mjs]
    evidence:
      result: failed
      report: failed.txt
      environment: fixture
      observed: 2026-12-29""",
    )
    body = body.replace("    cases: ['test::round the total, with halves upwards']\n", "")
    path.write_text(body)
    digest = Catalog.load(trails).get("TRAIL-02").observations["kiosk"].fingerprint
    path.write_text(body.replace("2026-12-29", f"2026-12-29\n      fingerprint: {digest}"))
    args = ["search", "TRAIL-02", "-c", str(trails), "--json"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == []
    assert main([*args, "--mode", "review"]) == 0
    (row,) = json.loads(capsys.readouterr().out)
    assert row["status"] == "accepted" and row["priority"] == "critical"
    assert row["targets"]["kiosk"]["verification"] == "reported-failed"
    assert row["targets"]["guide"]["verification"] == "reported-passed"


def test_review_does_not_truncate_or_promote_history(config, add, capsys):
    for key in ("A", "B", "C", "D"):
        add(key)
    add("E", "rejected")
    args = ["search", "Title", "-c", str(config), "--json"]
    for switches, expected in [
        ([], 3),
        (["--all"], 3),
        (["--mode", "history"], 5),
        (["--mode", "review"], 4),
        (["--mode", "review", "--limit", "1"], 1),
    ]:
        assert main([*args, *switches]) == 0
        assert len(json.loads(capsys.readouterr().out)) == expected
    assert main([*args, "--mode", "review", "--all"]) == 2
