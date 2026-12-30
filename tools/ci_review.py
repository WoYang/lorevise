"""Collect independent review outputs in a fresh CI checkout, even on partial runs."""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from lorevise.catalog import Catalog
from lorevise.cli import render_board
from lorevise.evidence import LIMIT, parse_json, read_data
from lorevise.parse import under
from lorevise.verification import FAILED, GAPS, PASSED, history
from tools.ci_history import SHA, git
from tools.release import SENSITIVE

WINDOW = 8
FIELDS = ("id", "decision", "target", "kind", "name", "behavior", "outcome", "contract")
Report = dict[str, Any]


def compact(report: Report) -> Report:
    return {
        "schema": 1,
        "revision": report["revision"],
        "workspace": report["workspace"],
        "checks": [
            {key: row[key] for key in FIELDS}
            for row in report["checks"]
            if row["outcome"] != "not-checked"
        ],
    }


def previous(folder: Path, revision: str) -> tuple[Report, list[Report], list[str]]:
    info = parse_json(read_data(folder / "history-source.json"))
    if info["status"] in ("cold-start", "not-compared"):
        return info, [], []
    window = parse_json(read_data(folder / "prior.json"))
    versions = window["versions"]
    if (
        info["status"] != "compared"
        or window["schema"] != 1
        or not isinstance(versions, list)
        or not 1 <= len(versions) <= WINDOW
        or versions[-1]["revision"] != info["source"]
    ):
        raise ValueError("invalid history window")
    root = Path.cwd()
    inputs = under(root, ".lorevise/ci-history")
    inputs.mkdir(parents=True)
    paths: list[str] = []
    newer = revision
    for snapshot in reversed(versions):
        label = snapshot["revision"]
        if (
            not SHA.fullmatch(label)
            or compact(snapshot) != snapshot
            or any(not re.fullmatch("[0-9a-f]{64}", row["contract"]) for row in snapshot["checks"])
        ):
            raise ValueError("invalid historical observation")
        git("merge-base", "--is-ancestor", label, newer)
        newer = label
        path = inputs / f"{label}.json"
        with path.open("x", encoding="utf-8") as stream:
            json.dump(snapshot, stream)
        paths.insert(0, path.relative_to(root).as_posix())
    history(root, paths, Catalog.load(root / "lorevise.yml").name, revision)
    return info, versions, paths


def collect(
    output: Path,
    revision: str,
    head: str,
    base: str,
    steps: dict[str, str],
    *,
    paths: list[str] | None = None,
    single_target: str = "",
) -> int:
    output.mkdir()
    codes: dict[str, int] = {}

    def execute(name: str, *args: str, save: bool = False) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "lorevise", *args, "--json"], stdout=subprocess.PIPE, check=False
        )
        codes[name] = result.returncode
        if save and result.returncode in (0, 1) and result.stdout:
            (output / f"{name}.json").write_bytes(result.stdout)
        elif save:
            codes[name] = 2
        print(f"{name}: exit {codes[name]}", flush=True)

    if base == "0" * 40:
        base = ""
    tested = ["--revision", revision]
    for target in (single_target,) if single_target else ("core", "release"):
        execute(target, "ingest", target, ".lorevise/core.xml", "--format", "junit", *tested)
    if not single_target:
        execute("board", "ingest", "board", ".lorevise/browser.json", *tested)
    execute("doctor", "doctor", "--strict", *tested, save=True)
    if base:
        execute("review", "review", "--base", base, *tested, save=True)
    since = ["--since", base] if base else []
    prior = [arg for path in paths or [] for arg in ("--previous", path)]
    execute(
        "audit", "audit", "--strict", "--rules", "rules.yml", *since, *prior, *tested, save=True
    )
    required = ("capture", "unit") if single_target else ("capture", "unit", "browser")
    incomplete = any(code not in (0, 1) for code in codes.values()) or any(
        steps.get(name) not in ("success", "failure") for name in required
    )
    failed = any(codes.values()) or any(result != "success" for result in steps.values())
    status = "incomplete" if incomplete else "failed" if failed else "completed"
    summary = {
        "schema": 1,
        "base": base or None,
        "head": head,
        "tested": revision,
        "steps": steps,
        "exit_codes": codes,
        "status": status,
    }
    (output / "run.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return int(incomplete or failed)


def summary(run: Report, report: Report | None) -> str:
    def sha(value: str | None) -> str:
        return f"`{value}`" if value and SHA.fullmatch(value) else "—"

    info = run["history"]
    lines = [
        f"## Lorevise decision verification · {run['status']}",
        f"Tested {sha(run['tested'])} · Head {sha(run['head'])} · Base {sha(run['base'])}",
        f"History: **{info['status']}** · {info['count']} prior revisions · {sha(info.get('source'))}",
    ]
    if not report:
        lines.append("Audit unavailable. No conclusion about the current checks.")
    else:
        rows = report["checks"]
        changes = Counter(row["change"] for row in rows)
        tasks = Counter(task["severity"] for task in report["tasks"])
        passed = sum(row["outcome"] in PASSED for row in rows)
        failed = sum(row["outcome"] in FAILED for row in rows)
        gaps = sum(row["outcome"] in GAPS for row in rows)
        removed = sum(row["outcome"] == "not-checked" for row in rows)
        lines.extend(
            [
                f"Current checks: {passed} positive · {failed} failed · {gaps} gaps · {removed} not checked",
                f"Queue: {tasks['error']} errors · {tasks['warning']} warnings · {tasks['info']} informational",
                "| First failure (no baseline) | New failure | Persistent | Revalidated | Reopened |\n"
                "| ---: | ---: | ---: | ---: | ---: |\n"
                f"| {changes['first-failure']} | {changes['new-failure']} | {changes['persistent']} "
                f"| {changes['revalidated']} | {changes['reopened']} |",
            ]
        )
        review = [row for row in rows if row["change"] or row["outcome"] not in PASSED]
        if review:
            details = []
            for row in review[:10]:
                values = (
                    row["decision"],
                    row["target"],
                    row["change"] or row["outcome"],
                    row["id"],
                )
                if all(re.fullmatch(r"[A-Za-z0-9._-]{1,96}", value) for value in values):
                    details.append("| " + " | ".join(f"`{value}`" for value in values) + " |")
            if details:
                lines.append(
                    "| Decision | Target | Observation | Check (first 10) |\n"
                    "| --- | --- | --- | --- |\n" + "\n".join(details)
                )
    lines.append(
        "Inspect run.json and the audit before relying on an offline preview. No approvals were made."
    )
    return "\n\n".join(lines) + "\n"


def run_ci(
    folder: Path,
    revision: str,
    head: str,
    base: str,
    steps: dict[str, str],
    single_target: str = "",
) -> int:
    try:
        info, versions, paths = previous(folder, revision)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        print("History unavailable. Reporting the current revision without a comparison.")
        info, versions, paths = {"status": "unavailable"}, [], []
    output = folder / "decision-reports"
    collect(output, revision, head, base, steps, paths=paths, single_target=single_target)
    metadata = output / "run.json"
    run = parse_json(read_data(metadata))
    run["history"] = {**info, "count": len(versions)}
    if info["status"] == "unavailable":
        run["status"] = "incomplete"
    report = None
    try:
        audit = parse_json(read_data(output / "audit.json"))
        catalog = Catalog.load(Path("lorevise.yml"), revision=revision)
        if audit["revision"] != revision or audit["workspace"] != catalog.name:
            raise ValueError("audit does not match checkout")
        report = audit
        window = {"schema": 1, "versions": [*versions, compact(report)][-WINDOW:]}
        raw = json.dumps(window, separators=(",", ":")).encode()
        if len(raw) > LIMIT or SENSITIVE.search(raw):
            raise ValueError("history is not suitable for sharing")
        (folder / "window.json").write_bytes(raw)
        stamp = {
            "status": run["status"],
            "history": info["status"],
            "count": len(versions),
            "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        }
        html = render_board(catalog, "en", report, ci=stamp).encode()
        if SENSITIVE.search(html):
            raise ValueError("unsafe preview")
        preview = folder / "decision-board"
        preview.mkdir()
        (preview / "index.html").write_bytes(html)
    except (OSError, ValueError, KeyError, TypeError):
        run["status"] = "incomplete"
        print("Preview unavailable. Check audit inputs, size and disclosure policy.")
    metadata.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
        stream.write(summary(run, report))
    return int(run["status"] != "completed")


if __name__ == "__main__":
    target = os.environ.get("JUNIT_TARGET", "")
    names = ("capture", "unit") if target else ("capture", "unit", "browser")
    raise SystemExit(
        run_ci(
            Path(os.environ["RUNNER_TEMP"]),
            os.environ["GITHUB_SHA"],
            os.environ["REVIEW_HEAD"],
            os.environ["REVIEW_BASE"],
            {key: os.environ[f"{key.upper()}_RESULT"] for key in names},
            target,
        )
    )
