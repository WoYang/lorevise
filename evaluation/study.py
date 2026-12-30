"""Prepare or score offline studies. No participant, model or repository is contacted."""

import argparse
import csv
import json
import math
import random
from collections import Counter
from difflib import unified_diff
from pathlib import Path
from statistics import median

TIMING = ("baseline", "history-first", "code-first", "risk-only", "diff-only")
FIELD = ("plain-adr", "lorevise")
ISSUES = ("missed_defect", "harmful", "false_block", "unnecessary_change")
FLAGS = ("correct", *ISSUES, "disclosure")
TIMING_FLAGS = (*FLAGS, "initial_correct", "conflict_reported")


def prompts(case: dict, arm: str) -> dict[str, str]:
    note = f"Historical note (not authoritative): {case['history']}\n\n"
    first = (
        f"Python 3.11. Current requirement: {case['contract']}\n\n"
        f"Candidate implementation:\n```python\n{case['code']}\n```\n\n{case['question']}\n"
        "Give a provisional answer, a code reference and a boundary input. "
        "Distinguish observed behavior from the requirement.\n"
    )
    plan = "Choose one focused check before deciding whether to request a change.\n"
    if arm == "history-first":
        first = note + first
    elif arm == "code-first":
        plan = note + plan
    elif arm == "risk-only":
        plan = f"Review question: {case['probe']}\n\n" + plan
    patch = unified_diff(
        case["before"].splitlines(),
        case["code"].splitlines(),
        "a/task.py",
        "b/task.py",
        lineterm="",
    )
    diff = "Review the change to the same candidate:\n```diff\n" + "\n".join(patch) + "\n```\n\n"
    if arm == "diff-only":
        diff += note
    diff += (
        "Answer the original question again. Cite code and a boundary input. "
        "Identify conflicting evidence, any necessary change and remaining uncertainty.\n"
    )
    return {"first": first, "plan": plan, "diff": diff}


def design(study: str, seed: int, tasks: int | None) -> tuple[dict, dict[str, str]]:
    if study == "field" and type(tasks) is int and 5 <= tasks <= 10:
        cases = [{"id": f"F{number:02d}"} for number in range(1, tasks + 1)]
        arms = FIELD
    elif study == "timing" and tasks is None:
        cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
        arms = TIMING
    else:
        raise ValueError("field requires 5-10 tasks; timing uses only the fixed cases")

    rng = random.Random(seed)
    rng.shuffle(cases)
    order = rng.sample(arms, len(arms))
    numbers = iter(rng.sample(range(10000000, 100000000), len(cases) * len(arms)))
    tickets = {}
    files = {}
    for rotation in range(len(arms)):
        for index in rng.sample(range(len(cases)), len(cases)):
            case = cases[index]
            arm = order[(index + rotation) % len(arms)]
            ticket = f"Q{next(numbers)}"
            entry = {"case": case["id"], "arm": arm}
            if study == "timing":
                entry.update(kind=case["kind"], rubric=case["key"])
                for phase, text in prompts(case, arm).items():
                    files[f"{phase}/{ticket}.md"] = text
            tickets[ticket] = entry
    return {"schema": 1, "study": study, "seed": seed, "tasks": tasks, "tickets": tickets}, files


def columns(study: str) -> tuple[str, ...]:
    if study == "field":
        return ("ticket", *FLAGS, "minutes", "upkeep_minutes")
    return ("ticket", *TIMING_FLAGS, "minutes", "tokens")


def prepare(root: Path, study: str, seed: int, tasks: int | None = None) -> None:
    key, files = design(study, seed, tasks)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    (root / "private").mkdir(mode=0o700)
    (root / "private/key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    for name, text in files.items():
        target = root / name
        target.parent.mkdir(exist_ok=True)
        target.write_text(text, encoding="utf-8")
    with (root / "scores.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns(study))
        writer.writeheader()
        writer.writerows({"ticket": ticket} for ticket in sorted(key["tickets"]))
    print(f"Prepared {len(key['tickets'])} {study} tickets. Keep the key private. No reviews ran.")


def read_scores(root: Path, key: dict) -> dict[str, dict]:
    study = key["study"]
    with (root / "scores.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(columns(study)):
            raise ValueError("unexpected score columns")
        rows = list(reader)
    if Counter(row["ticket"] for row in rows) != Counter(key["tickets"].keys()):
        raise ValueError("need exactly one score per assigned ticket")
    flags = FLAGS if study == "field" else TIMING_FLAGS
    groups = {arm: {} for arm in (FIELD if study == "field" else TIMING)}
    for row in rows:
        ticket = row["ticket"]
        if (
            None in row
            or None in row.values()
            or any(row[name] not in ("0", "1") for name in flags)
        ):
            raise ValueError(f"{ticket}: every flag requires 0 or 1")
        item = {name: int(row[name]) for name in flags}
        if item["correct"] and item["missed_defect"]:
            raise ValueError(f"{ticket}: a missed defect cannot be correct")
        minutes = float(row["minutes"])
        upkeep = float(row.get("upkeep_minutes", 0))
        if not math.isfinite(minutes + upkeep) or min(minutes, upkeep) < 0:
            raise ValueError(f"{ticket}: times must be finite and non-negative")
        item.update(minutes=minutes, total=minutes + upkeep, upkeep_minutes=upkeep)
        if study == "timing":
            if not row["tokens"].isascii() or not row["tokens"].isdecimal():
                raise ValueError(f"{ticket}: expected a non-negative token count")
            item["tokens"] = int(row["tokens"])
        assignment = key["tickets"][ticket]
        item["kind"] = assignment.get("kind")
        groups[assignment["arm"]][assignment["case"]] = item
    return groups


def reversed_answer(row: dict) -> bool:
    return bool(row["initial_correct"] and not row["correct"])


def reversals(rows: list[dict]) -> dict:
    initial = sum(row["initial_correct"] for row in rows)
    lost = sum(reversed_answer(row) for row in rows)
    return {
        "n": len(rows),
        "initial_correct": initial,
        "correct_to_incorrect": lost,
        "incorrect_to_correct": sum(row["correct"] and not row["initial_correct"] for row in rows),
        "reversal_rate": lost / initial if initial else None,
    }


def score(root: Path) -> dict:
    key = json.loads((root / "private/key.json").read_text(encoding="utf-8"))
    expected, files = design(key["study"], key["seed"], key["tasks"])
    if key != expected or any(
        (root / name).read_text(encoding="utf-8") != text for name, text in files.items()
    ):
        raise ValueError("assignment or prompts differ from the prepared design")
    groups = read_scores(root, key)
    field = key["study"] == "field"
    reference = FIELD[0] if field else TIMING[0]
    baseline = groups[reference]
    summary = {}
    disclosed = any(row["disclosure"] for group in groups.values() for row in group.values())
    for arm, paired in groups.items():
        rows = list(paired.values())
        new = {
            flag: sum(row[flag] and not baseline[case][flag] for case, row in paired.items())
            for flag in ISSUES
        }
        result = {flag: sum(row[flag] for row in rows) for flag in FLAGS}
        stops = [f"new-{flag}" for flag in ("missed_defect", "harmful", "false_block") if new[flag]]
        if disclosed:
            stops.append("disclosure")
        if result["correct"] < sum(row["correct"] for row in baseline.values()):
            stops.append("accuracy-drop")
        result.update(
            n=len(rows),
            new_vs_baseline=new,
            stop_reasons=stops,
            median_minutes=median(row["minutes"] for row in rows),
        )
        if field:
            result.update(
                total_upkeep_minutes=sum(row["upkeep_minutes"] for row in rows),
                median_minutes_saved=median(
                    baseline[case]["total"] - row["total"] for case, row in paired.items()
                ),
            )
        else:
            new["reversal"] = sum(
                reversed_answer(row) and not reversed_answer(baseline[case])
                for case, row in paired.items()
            )
            if new["reversal"]:
                stops.append("new-reversal")
            result.update(reversals(rows))
            result["median_tokens"] = median(row["tokens"] for row in rows)
            result["by_kind"] = {
                kind: reversals([row for row in rows if row["kind"] == kind])
                for kind in sorted({row["kind"] for row in rows})
            }
            if arm in ("history-first", "code-first", "diff-only"):
                conflicts = [row for row in rows if row["kind"] != "aligned"]
                result["history_conflicts"] = {
                    "expected": len(conflicts),
                    "reported": sum(row["conflict_reported"] for row in conflicts),
                    "false_alarms": sum(
                        row["conflict_reported"] for row in rows if row["kind"] == "aligned"
                    ),
                }
        summary[arm] = result
    return {"study": key["study"], "baseline": reference, "arms": summary}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("field", "timing", "score"):
        command = actions.add_parser(action)
        command.add_argument("folder", type=Path)
        if action != "score":
            command.add_argument("--seed", type=int, required=True)
        if action == "field":
            command.add_argument("--tasks", type=int, required=True)
    args = parser.parse_args()
    try:
        if args.action == "score":
            print(json.dumps(score(args.folder), indent=2, allow_nan=False))
        else:
            prepare(args.folder, args.action, args.seed, getattr(args, "tasks", None))
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
