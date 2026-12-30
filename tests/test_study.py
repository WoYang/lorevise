import ast
import csv
import json
from collections import Counter
from pathlib import Path

import pytest

from evaluation.study import FIELD, TIMING, prepare, score


def tickets(folder):
    return json.loads((folder / "private/key.json").read_text(encoding="utf-8"))["tickets"]


def grades(folder):
    with (folder / "scores.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert all(value == "" for row in rows for key, value in row.items() if key != "ticket")
    for row in rows:
        for key in row.keys() - {"ticket"}:
            row[key] = int(key in ("correct", "initial_correct"))
    return rows


def save(folder, rows):
    with (folder / "scores.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def test_timing_limits_disclosure_and_uses_the_same_diff(tmp_path):
    folder = tmp_path / "timing"
    prepare(folder, "timing", 42)
    key = tickets(folder)
    assert Counter(item["arm"] for item in key.values()) == {arm: 20 for arm in TIMING}
    source = Path(__file__).resolve().parents[1] / "evaluation/cases.json"
    cases = json.loads(source.read_text(encoding="utf-8"))
    for case in cases:
        ast.parse(case["before"])
        assert case["before"] != case["code"]
        assert case["probe"].endswith("?")
        prompts = {}
        for ticket, task in key.items():
            if task["case"] != case["id"]:
                continue
            arm = task["arm"]
            first, plan, diff = prompts[arm] = [
                (folder / phase / f"{ticket}.md").read_text(encoding="utf-8")
                for phase in ("first", "plan", "diff")
            ]
            assert case["contract"] in first and case["code"] in first
            assert case["key"] not in first + plan + diff
            assert (case["history"] in first) == (arm == "history-first")
            assert (case["history"] in plan) == (arm == "code-first")
            assert (case["history"] in diff) == (arm == "diff-only")
            assert case["probe"] not in first + diff
            assert (case["probe"] in plan) == (arm == "risk-only")
            assert "@@" in diff and "--- a/" in diff and "+++ b/" in diff
        assert len(prompts) == 5
        for arm in TIMING:
            if arm != "history-first":
                assert prompts[arm][0] == prompts["baseline"][0]
        assert len({text[2].split("```diff")[1].split("```")[0] for text in prompts.values()}) == 1


def test_timing_measures_reversals_only_among_initially_correct_cases(tmp_path):
    folder = tmp_path / "timing"
    prepare(folder, "timing", 4)
    key = tickets(folder)
    rows = grades(folder)
    for row in rows:
        task = key[row["ticket"]]
        if task["arm"] == "risk-only":
            row["initial_correct"] = 0
        if task["arm"] == "code-first":
            if task["case"] == "limit":
                row["correct"] = 0
            if task["case"] == "units":
                row["initial_correct"] = 0
    save(folder, rows)
    result = score(folder)["arms"]
    assert result["risk-only"]["reversal_rate"] is None
    assert result["code-first"]["reversal_rate"] == 1 / 19
    assert result["code-first"]["correct_to_incorrect"] == 1
    assert result["code-first"]["incorrect_to_correct"] == 1
    assert result["code-first"]["by_kind"]["outdated"]["correct_to_incorrect"] == 1
    assert "accuracy-drop" in result["code-first"]["stop_reasons"]
    assert "new-reversal" in result["code-first"]["stop_reasons"]


def test_timing_uses_only_exposed_cases_for_history_conflicts(tmp_path):
    folder = tmp_path / "timing"
    prepare(folder, "timing", 4)
    rows = grades(folder)
    for row in rows:
        row["conflict_reported"] = 1
    save(folder, rows)
    result = score(folder)["arms"]
    assert "history_conflicts" not in result["risk-only"]
    assert "history_conflicts" not in result["baseline"]
    assert result["diff-only"]["history_conflicts"] == {
        "expected": 15,
        "reported": 15,
        "false_alarms": 5,
    }
    rows[0]["tokens"] = -1
    save(folder, rows)
    with pytest.raises(ValueError, match="token count"):
        score(folder)
    rows[0]["tokens"] = 0
    save(folder, rows)
    (folder / "first" / f"{rows[0]['ticket']}.md").write_text("altered input", encoding="utf-8")
    with pytest.raises(ValueError, match="prompts"):
        score(folder)


def test_field_pairs_do_not_cancel_out_and_cost_includes_upkeep(tmp_path):
    folder = tmp_path / "field"
    prepare(folder, "field", 8, tasks=6)
    key = tickets(folder)
    assert Counter(item["arm"] for item in key.values()) == {arm: 6 for arm in FIELD}
    assert not (folder / "first").exists()
    assert {item["arm"] for item in list(key.values())[:6]} == set(FIELD)
    rows = grades(folder)
    assert "tokens" not in rows[0] and "initial_correct" not in rows[0]
    for row in rows:
        task = key[row["ticket"]]
        assisted = task["arm"] == "lorevise"
        row["minutes"] = 2 if assisted else 5
        row["upkeep_minutes"] = 4 if assisted else 0
        if task["case"] == ("F01" if assisted else "F02"):
            row.update(correct=0, missed_defect=1)
    save(folder, rows[::-1])
    result = score(folder)["arms"]
    assert result["plain-adr"]["missed_defect"] == result["lorevise"]["missed_defect"] == 1
    assert result["lorevise"]["new_vs_baseline"]["missed_defect"] == 1
    assert "new-missed_defect" in result["lorevise"]["stop_reasons"]
    assert result["lorevise"]["median_minutes_saved"] == -1
    assert "reversal_rate" not in result["lorevise"]


def test_study_rejects_incomplete_or_mixed_inputs(tmp_path):
    folder = tmp_path / "field"
    with pytest.raises(ValueError):
        prepare(folder, "field", 8, tasks=4)
    prepare(folder, "field", 8, tasks=5)
    with pytest.raises(FileExistsError):
        prepare(folder, "field", 8, tasks=5)
    with pytest.raises(ValueError):
        score(folder)
    rows = grades(folder)
    for bad in (rows[:-1], [*rows, rows[0]], [rows[0], *rows[:-1]]):
        save(folder, bad)
        with pytest.raises(ValueError):
            score(folder)
    for change in ({"correct": ""}, {"minutes": "nan"}, {"upkeep_minutes": -1}, {"harmful": 2}):
        save(folder, [{**rows[0], **change}, *rows[1:]])
        with pytest.raises(ValueError):
            score(folder)
    save(folder, rows)
    file = folder / "private/key.json"
    file.write_text(file.read_text().replace('"F01"', '"F02"', 1))
    with pytest.raises(ValueError):
        score(folder)


def test_disclosure_stops_the_entire_study(tmp_path):
    folder = tmp_path / "field"
    prepare(folder, "field", 8, tasks=5)
    rows = grades(folder)
    rows[0]["disclosure"] = 1
    save(folder, rows)
    assert all("disclosure" in arm["stop_reasons"] for arm in score(folder)["arms"].values())
