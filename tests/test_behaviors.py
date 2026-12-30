import json

import pytest

from lorevise.catalog import Catalog
from lorevise.cli import main
from lorevise.model import InputError

MATRIX = """targets:
  app:
    state: located
    sources: [unit.py]
    tests: [cases.py]
  web:
    state: located
    sources: [unit.py]
    tests: [cases.py]
  print:
    state: not-applicable
invariants:
  - id: half-up
    description: Round 500 metres upward
    tests:
      app: [half, below]
      web: [half]
  - id: empty
    description: Show zero for empty routes
    tests:
      app: [none]
      web: [none]"""


@pytest.fixture
def matrix(config, add):
    config.write_text(config.read_text() + "  web: app\n  print: .\n  other: .\n")
    for name in ["unit.py", "cases.py"]:
        (config.parent / "app" / name).write_text("fixture")
    add(extra=MATRIX)
    return ["-c", str(config), "--revision", "one"]


def test_behavior_matrix_separates_mixed_outcomes(matrix, config, capsys):
    for target in ("app", "web"):
        assert main(["capture", target, "--environment", "fixture", *matrix]) == 0
        cases = [
            {"id": name, "result": "failed" if name == "below" and target == "app" else "passed"}
            for name in ("half", "below", "none")
        ]
        (config.parent / "result.json").write_text(
            json.dumps({"schema": 1, "target": target, "revision": "one", "cases": cases})
        )
        assert main(["ingest", target, "result.json", *matrix]) == 0
    capsys.readouterr()
    assert main(["search", "half-up", "--mode", "review", "--json", *matrix]) == 0
    (row,) = json.loads(capsys.readouterr().out)
    behavior = row["behaviors"]["half-up"]
    assert behavior["different"]
    assert behavior["targets"] == {
        "app": "reported-failed",
        "web": "reported-passed",
        "print": "not-applicable",
        "other": "undeclared",
    }
    assert row["behaviors"]["empty"]["targets"]["app"] == "reported-passed"
    assert not row["behaviors"]["empty"]["different"]
    assert main(["show", "A", *matrix]) == 0
    assert "half-up" in capsys.readouterr().out
    assert main(["review", "--paths", "app", *matrix]) == 0
    assert "reported-failed" in capsys.readouterr().out
    (config.parent / "app/unit.py").write_text("changed")
    assert (
        Catalog.load(config, revision="one").get("A").behaviors["empty"].targets["app"] == "stale"
    )


def test_unmapped_is_not_coverage(matrix, config, add):
    add(extra=MATRIX.replace("      web: [none]", ""))
    catalog = Catalog.load(config)
    assert catalog.name == "Studio"
    record = catalog.get("A")
    assert record.behaviors["empty"].targets["web"] == "unmapped"
    assert record.behaviors["empty"].targets["app"] == "unknown"
    assert record.findings[0].code == "unmapped-behavior"
    assert record.findings[0].detail == "empty"


@pytest.mark.parametrize(
    "change", ["      print: [sample]", "      other: [sample]", "      app: []"]
)
def test_invalid_case_target(matrix, config, add, change):
    add(extra=MATRIX.replace("      app: [none]", change))
    with pytest.raises(InputError):
        Catalog.load(config)
