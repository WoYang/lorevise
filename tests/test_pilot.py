import ast
import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from evaluation.pilot import ARMS, prepare, score


def test_cases_are_balanced_and_parseable():
    cases = json.loads(
        (Path(__file__).resolve().parents[1] / "evaluation/cases.json").read_text(encoding="utf-8")
    )
    assert len({case["id"] for case in cases}) == 20
    assert sorted(Counter(case["kind"] for case in cases).values()) == [5, 5, 5, 5]
    for case in cases:
        ast.parse(case["code"])


def test_blind_pilot_no_fake_results(tmp_path):
    folder = tmp_path / "run"
    prepare(folder, 43)
    with pytest.raises(FileExistsError):
        prepare(folder, 42)
    key = json.loads((folder / "private/key.json").read_text())
    assert Counter(row["arm"] for row in key.values()) == {arm: 20 for arm in ARMS}
    for ticket, row in key.items():
        first = (folder / "first" / f"{ticket}.md").read_text(encoding="utf-8")
        last = (folder / "followup" / f"{ticket}.md").read_text(encoding="utf-8")
        assert ("Historical note" in first) == (row["arm"] == "history-first")
        assert ("Historical note" in last) == (row["arm"] == "code-first")
        assert row["rubric"] not in first + last
    with pytest.raises(ValueError, match="flags"):
        score(folder)
    path = folder / "scores.csv"
    with path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(rows[0])
        writer.writerows([row[0], 1, 0, 0, 2.5] for row in rows[1:])
    assert score(folder)["baseline"]["median_minutes"] == 2.5
    path.write_text(path.read_text().replace("Q001", "Q002"))
    with pytest.raises(ValueError, match="one score"):
        score(folder)
