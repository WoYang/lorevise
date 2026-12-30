"""Prepare a local, blinded review and summarize scores. Never invoke a model."""

import argparse
import csv
import json
import math
import random
from collections import Counter
from pathlib import Path
from statistics import median

ARMS = ("baseline", "history-first", "code-first")
FIELDS = ("ticket", "correct", "missed_defect", "harmful", "minutes")


def prepare(root: Path, seed: int) -> None:
    cases = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))
    jobs = [(case, arm) for case in cases for arm in ARMS]
    random.Random(seed).shuffle(jobs)
    root.mkdir(parents=True, exist_ok=False)
    for name in ("first", "followup", "private"):
        (root / name).mkdir()
    key = {}
    for number, (case, arm) in enumerate(jobs, start=1):
        ticket = f"Q{number:03d}"
        key[ticket] = {"case": case["id"], "kind": case["kind"], "arm": arm, "rubric": case["key"]}
        history = f"Historical note (not authoritative): {case['history']}\n\n"
        task = (
            f"Python 3.11. Current requirement: {case['contract']}\n\n"
            f"```python\n{case['code']}\n```\n\n{case['question']}\n"
            "Distinguish implementation from intent. Cite a specific expression and a counterexample or boundary."
        )
        first = history + task if arm == "history-first" else task
        (root / "first" / f"{ticket}.md").write_text(first + "\n", encoding="utf-8")
        followup = history if arm == "code-first" else ""
        followup += "Review your answer. Give the final result, code evidence and any remaining uncertainty.\n"
        (root / "followup" / f"{ticket}.md").write_text(followup, encoding="utf-8")
    (root / "private/key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    with (root / "scores.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        writer.writerows([ticket, "", "", "", ""] for ticket in key)
    print(f"Prepared {len(key)} prompt pairs. No agents ran. Keep private/ away from participants.")


def score(root: Path) -> dict:
    key = json.loads((root / "private/key.json").read_text(encoding="utf-8"))
    with (root / "scores.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("unexpected CSV columns")
        rows = list(reader)
    if len(key) != 60 or Counter(row["ticket"] for row in rows) != Counter(key.keys()):
        raise ValueError("need exactly one score per ticket")
    expected = {(case["case"], arm) for case in key.values() for arm in ARMS}
    if len(expected) != 60 or expected != {(case["case"], case["arm"]) for case in key.values()}:
        raise ValueError("incomplete comparison")
    for row in rows:
        if any(row[field] not in ("0", "1") for field in FIELDS[1:4]):
            raise ValueError(f"{row['ticket']}: all flags need explicit 0 or 1")
        minutes = float(row["minutes"])
        if not math.isfinite(minutes) or minutes < 0:
            raise ValueError("minutes must be finite and non-negative")
    summary = {}
    for arm in ARMS:
        sample = [row for row in rows if key[row["ticket"]]["arm"] == arm]
        summary[arm] = {
            "n": len(sample),
            **{field: sum(int(row[field]) for row in sample) for field in FIELDS[1:4]},
            "median_minutes": median(float(row["minutes"]) for row in sample),
        }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "score"))
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(args.folder, args.seed)
        else:
            print(json.dumps(score(args.folder), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
