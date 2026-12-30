"""Select an explicit scope and match both sides of a change against declared paths."""

from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from .catalog import Catalog
from .model import InputError
from .parse import relative, scalar
from .review import deferred_row, presentation_rows, render_deferred, render_row, review_row
from .workspace import GitTree, Workspace, git


def git_path(value: str) -> str:
    if value != relative(value):
        raise InputError("unsupported whitespace in Git path")
    return value


def changed_files(root: Path, before: str, scope: str, head: str) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    if before or scope == "staged":
        revisions = [before] if before else []
        if scope == "staged":
            revisions.insert(0, "--cached")
        elif scope == "base":
            revisions.append(head)
        raw = git(
            root,
            "diff",
            "--name-status",
            "-z",
            "--relative",
            "--find-renames",
            "--no-ext-diff",
            "--no-textconv",
            *revisions,
            "--",
            ".",
        )
        fields = iter(raw.decode().split("\0")[:-1])
        for status in fields:
            if status == "U":
                raise InputError("resolve unmerged files before reviewing")
            paths = [git_path(next(fields))]
            if status.startswith(("R", "C")):
                paths.append(git_path(next(fields)))
            changes.append({"kind": status[0], "paths": paths})
    if scope == "worktree":
        cached = [] if head else ["--cached"]
        names = git(root, "ls-files", "-z", "--others", "--exclude-standard", *cached, "--", ".")
        for name in names.decode().split("\0")[:-1]:
            changes.append({"kind": "A", "paths": [git_path(name)]})
    return sorted(changes, key=lambda item: item["paths"])


def analyze(
    config: Path | None,
    *,
    staged: bool = False,
    base: str | None = None,
    paths: list[str] | None = None,
    revision: str | None = None,
) -> dict[str, Any]:
    root = config.parent.resolve() if config is not None else Path.cwd()
    selected = relative(config.name) if config is not None else None
    current: Workspace = Workspace(root)
    previous = None
    previous_name = ""
    before = head = ""
    if paths:
        scope = "paths"
        changes = [{"kind": "path", "paths": [relative(path)]} for path in sorted(set(paths))]
    else:
        scope = "base" if base is not None else "staged" if staged else "worktree"
        head = git(root, "rev-parse", "--verify", "--quiet", "HEAD", optional=True).decode().strip()
        before = head
        if base is not None:
            ref = scalar(base, "base")
            if ref.startswith("-") or not head:
                raise InputError("--base needs a valid commit and HEAD")
            oid = (
                git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
                .decode()
                .strip()
            )
            before = git(root, "merge-base", oid, head).decode().strip()
            current = GitTree(root, head)
        if staged:
            current = GitTree(root)
        changes = changed_files(root, before, scope, head)
        if before:
            tree = GitTree(root, before)
            previous_name = selected or tree.config_name()
            if previous_name in tree.entries:
                previous = Catalog.build(tree, previous_name, allow_deleted=True)
    filename = selected or current.config_name()
    catalog = Catalog.build(
        current, filename, allow_deleted=previous is not None, revision=revision
    )
    return {
        "schema": 1,
        "scope": scope,
        "target_roots": catalog.targets,
        "revision": revision,
        "base": before or None,
        "head": head or None,
        **match_changes(catalog, previous, changes, filename, previous_name),
    }


def review_tier(row: dict[str, Any], distance: int) -> str:
    if row["status"] != "accepted":
        return "history"
    if distance == 0 or row["risk"] in ("high", "critical") or row["priority"] == "critical":
        return "required"
    if distance == 1 or row["findings"]:
        return "recommended"
    return "reference"


def match_changes(
    catalog: Catalog,
    previous: Catalog | None,
    changes: list[dict[str, Any]],
    filename: str,
    previous_name: str,
) -> dict[str, Any]:
    paths = {path for change in changes for path in change["paths"]}
    direct: dict[str, set[str]] = defaultdict(set)
    via: dict[str, set[str]] = defaultdict(set)
    distances: dict[str, int] = {}
    old = previous.records if previous else {}
    for snapshot, config_name in ((previous, previous_name), (catalog, filename)):
        if snapshot is None:
            continue
        reverse: dict[str, set[str]] = defaultdict(set)
        affected: dict[str, int] = {}
        for key, record in snapshot.records.items():
            note = record.decision
            for parent in note.depends_on + note.supersedes:
                reverse[parent].add(key)
            for path in (config_name, *snapshot.links(record)):
                for candidate in (path, *(parent.as_posix() for parent in Path(path).parents)):
                    if candidate in paths:
                        direct[key].add(candidate)
                        affected[key] = 0
        queue = deque(affected)
        while queue:
            parent = queue.popleft()
            for child in reverse[parent]:
                via[child].add(parent)
                if child not in affected:
                    queue.append(child)
                    affected[child] = affected[parent] + 1
        for key, distance in affected.items():
            distances[key] = min(distance, distances.get(key, distance))
    rows = []
    for key, distance in distances.items():
        record = catalog.records[key] if key in catalog.records else old[key]
        row = review_row(record)
        if key not in catalog.records:
            row["status"] = "removed"
        row.update(
            distance=distance,
            tier=review_tier(row, distance),
            paths=sorted(direct[key]),
            via=sorted(via[key]),
            previous_status=old[key].effective if key in old else None,
        )
        rows.append(row)
    rows.sort(key=lambda row: (row["status"] != "accepted", row["priority"], row["id"]))
    unmapped = sorted(paths.difference(*direct.values()))
    return {
        "changes": changes,
        "decisions": rows,
        "unmapped": unmapped,
        "summary": {
            "direct": sum(bool(row["paths"]) for row in rows),
            "indirect_only": sum(not row["paths"] for row in rows),
            "accepted": sum(row["status"] == "accepted" for row in rows),
            "unmapped": len(unmapped),
        },
        "limits": "Declared links only. Unmapped does not mean safe. No tests executed.",
    }


def render_changes(report: dict[str, Any], *, full: bool = False) -> str:
    summary = report["summary"]
    lines = [
        f"{report['scope']}: {len(report['changes'])} changes · {summary['direct']} direct · "
        f"{summary['indirect_only']} indirect only",
        report["limits"],
    ]
    lines.extend(f"Unmapped: {path}" for path in report["unmapped"])
    deferred = []
    for row in presentation_rows(report, full=full):
        if not full and row["tier"] in ("recommended", "reference"):
            deferred.append(deferred_row(row))
            continue
        if not full and row["tier"] == "history":
            lines.append(f"History only: {row['id']} [{row['status']}] · {row['source']}")
            continue
        lines.append(render_row(row))
        if row["paths"]:
            lines.append("  Paths: " + ", ".join(row["paths"]))
        if row["via"]:
            lines.append("  Via: " + ", ".join(row["via"]))
    lines.extend(render_deferred(deferred))
    return "\n".join(lines)
