"""Opt-in setup and diagnostics for small, portable decision workspaces."""

from collections import Counter
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path
from textwrap import indent
from typing import Any

import yaml

from .adr import source_specs
from .catalog import Catalog, resolve_graph
from .model import InputError
from .parse import identifier, load_yaml, parse_note, read_text, relative, scalar, under
from .proposal import draft
from .workspace import DEFAULT_CONFIG, Workspace

CI_DESTINATIONS = {"github": ".github/workflows/lorevise.yml", "gitlab": "ci/lorevise.yml"}
REVIEW_SKILLS = {"on-demand": "lorevise-on-demand", "proactive": "lorevise-proactive"}


def plan_review_skill(mode: str, planned: dict[str, str], *, preview: bool) -> dict[str, Any]:
    """Stage a portable task procedure, not a project instruction or an activation flag."""
    name = REVIEW_SKILLS[mode]
    skill = f".lorevise/skills/{name}/SKILL.md"
    template = files("lorevise").joinpath("templates", name, "SKILL.md")
    text = template.read_text(encoding="utf-8")
    planned[".lorevise/skills/.gitignore"] = "/.gitignore\n" + "".join(
        f"/{folder}/SKILL.md\n" for folder in REVIEW_SKILLS.values()
    )
    planned[skill] = text
    return {
        "skill": skill,
        "experimental": mode == "proactive",
        "activation": "explicit",
        "pre_commit": "manual",
        **({"markdown": text} if preview else {}),
    }


def ci_templates(providers: list[str]) -> dict[str, str]:
    """Render standalone drafts from packaged resources, never from the target checkout."""
    templates = files("lorevise").joinpath("templates")
    script = templates.joinpath("review.sh").read_text(encoding="utf-8")
    result = {}
    for provider in CI_DESTINATIONS:
        if provider not in providers:
            continue
        template = templates.joinpath(f"{provider}.yml.in").read_text(encoding="utf-8")
        prefix, slot = template.rstrip().rsplit("\n", 1)
        if slot.strip() != "@@REVIEW@@":
            raise InputError(f"invalid packaged template: {provider}")
        result[provider] = prefix + "\n" + indent(script, slot.removesuffix("@@REVIEW@@"))
    return result


def target_roots(root: Path, targets: list[str]) -> dict[str, str]:
    roots: dict[str, str] = {}
    for spec in targets:
        key, _, value = spec.partition("=")
        key = identifier(key)
        if key.casefold() in {item.casefold() for item in roots}:
            raise InputError(f"duplicate target: {key}")
        if value != "." and not under(root, relative(value)).is_dir():
            raise InputError("target must be an existing directory or .")
        roots[key] = value if value == "." else relative(value)
    return roots


def starter_config(
    root: Path, name: str, notes: str, roots: dict[str, str], adr: str | None
) -> tuple[str, str]:
    workspace = Workspace(root)
    notes = relative(notes)
    folder = under(root, notes)
    if (
        workspace.contains(DEFAULT_CONFIG)
        or folder.exists()
        or folder.is_relative_to(root / DEFAULT_CONFIG)
    ):
        raise InputError("existing config or decisions directory; refusing to overwrite")
    sources = [{"path": notes}]
    if adr is not None:
        existing = under(root, relative(adr))
        if (
            not existing.is_dir()
            or folder.is_relative_to(existing)
            or existing.is_relative_to(folder)
        ):
            raise InputError("--adr-dir must be an existing directory separate from --notes")
        sources.append({"path": relative(adr), "format": "adr", "namespace": "ADR"})
    roots = roots or {"app": "."}
    data = {"version": 1, "name": scalar(name, "name"), "sources": sources, "targets": roots}
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False), next(iter(roots))


def initialize(
    root: Path, name: str, notes: str, targets: list[str], adr: str | None, example: str | None
) -> None:
    root = root.resolve()
    content, first = starter_config(root, name, notes, target_roots(root, targets), adr)
    config = root / DEFAULT_CONFIG
    folder = under(root, notes)
    folder.mkdir(parents=True)
    if example:
        with (folder / "D-001.md").open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(example.replace("  app:", f"  {first}:"))
    with config.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


class _PlannedWorkspace(Workspace):
    """Expose an unwritten starter config and its empty notes directory to the real reader."""

    def __init__(self, root: Path, config: str, notes: str):
        super().__init__(root)
        self.config = config
        self.notes = notes

    def text(self, name: str) -> str:
        return self.config if name == DEFAULT_CONFIG else super().text(name)

    def directory(self, name: str) -> bool:
        return name == self.notes or super().directory(name)


def setup_workspace(root: Path) -> Workspace:
    if not root.is_dir() or root.is_symlink():
        raise InputError("setup requires an existing project directory, not a symlink")
    root = root.resolve()
    if any(part.casefold() == ".git" for part in root.parts):
        raise InputError("setup requires a project directory outside Git metadata")
    return Workspace(root)


def plan_setup(
    workspace: Workspace,
    name: str | None,
    notes: str | None,
    targets: dict[str, str],
    adr: str | None,
) -> tuple[str, Catalog, dict[str, str]]:
    root = workspace.root
    if adr is not None:
        adr = relative(adr.rstrip("/"))
    if notes is not None:
        notes = relative(notes.rstrip("/"))
    filename = DEFAULT_CONFIG
    if workspace.contains(filename):
        catalog = Catalog.load(root / filename)
        sources = list(source_specs(load_yaml(workspace.text(filename))))
        if (
            (name is not None and name != catalog.name)
            or (targets and targets != catalog.targets)
            or any(
                path is not None
                and not any(item["format"] == kind and item["path"] == path for item in sources)
                for kind, path in (("native", notes), ("adr", adr))
            )
        ):
            raise InputError("options do not match the existing configuration; review it manually")
        return filename, catalog, {}

    if notes is None and adr is None:
        for candidate in ("docs/decisions", "docs/adr", "docs/adrs", "doc/adr", "adr", "adrs"):
            if workspace.contains(candidate):
                raise InputError(
                    f"found {candidate}; inspect with 'lorevise inspect {candidate}' first, "
                    f"then choose --adr-dir {candidate} or --notes NEW_DIRECTORY"
                )
    folder = notes or ("docs/lorevise" if adr else "docs/decisions")
    for source in (folder, adr):
        if source and source.split("/")[0].casefold() == ".lorevise":
            raise InputError("decision sources must be separate from generated artifacts")
    content, _ = starter_config(
        root, name if name is not None else "Decision workspace", folder, targets, adr
    )
    catalog = Catalog.build(_PlannedWorkspace(root, content, folder), filename)
    return filename, catalog, {f"{folder}/.gitkeep": "", filename: content}


def create_setup_files(
    root: Path,
    files: dict[str, str],
    preview: bool,
    *,
    confirm: Callable[[list[str]], None] | None = None,
) -> list[str]:
    """Preflight all destinations. On write failure undo only this invocation's creations."""
    pending: dict[str, bytes] = {}
    for name, text in files.items():
        path = under(root, name)
        for parent in path.relative_to(root).parents:
            if (root / parent).exists() and not (root / parent).is_dir():
                raise InputError(f"expected a directory: {parent}")
        data = text.encode("utf-8")
        if not path.exists():
            pending[name] = data
            continue
        if not path.is_file() or path.stat().st_size != len(data) or path.read_bytes() != data:
            hint = "review existing files first"
            if name == ".lorevise/board.html":
                hint = "check the file; refresh a generated snapshot with 'lorevise board --force'"
            raise InputError(f"refusing to overwrite {name}; {hint}")
    if not preview:
        if confirm is not None:
            confirm(list(pending))
        with ExitStack() as rollback:
            for name, data in pending.items():
                path = under(root, name)
                for parent in reversed(path.relative_to(root).parents):
                    folder = root / parent
                    if not folder.exists():
                        folder.mkdir()
                        rollback.callback(folder.rmdir)
                with path.open("xb") as stream:
                    rollback.callback(path.unlink)
                    stream.write(data)
            rollback.pop_all()
    return list(pending)


def create_proposal(
    config: Path,
    catalog: Catalog,
    key: str,
    title: str,
    decision: str,
    *,
    level: str,
    reason: str | None,
    alternative: str | None,
    revisit: str | None,
    owner: str | None,
    risk: str,
    target: str | None,
    sources: list[str],
    tests: list[str],
    cases: list[str],
    behavior: str | None,
    notes: str | None,
    preview: bool,
    reassesses: str | None = None,
    supersedes: str | None = None,
) -> tuple[Path, str]:
    root = config.resolve().parent
    key = identifier(key)
    if key.casefold() in {name.casefold() for name in catalog.records}:
        raise InputError(f"duplicate decision ID: {key}")
    native = [
        relative(item["path"])
        for item in load_yaml(read_text(config))["sources"]
        if item.get("format", "native") == "native"
    ]
    if notes is None and len(native) == 1:
        notes = native[0]
    if not notes or notes not in native:
        raise InputError("select exactly one configured native directory with --notes")
    path = under(root, f"{notes}/{key}.md")
    if path.exists():
        raise InputError("refusing to overwrite an existing note")
    metadata: dict[str, Any] = {"level": level, "risk": risk}
    if reassesses is not None or supersedes is not None:
        if reassesses is not None and supersedes is not None:
            raise InputError("choose either --reassesses or --supersedes")
        original = identifier(reassesses if reassesses is not None else supersedes)
        if catalog.get(original).effective != "accepted":
            raise InputError("select an effective accepted decision")
        if not reason:
            raise InputError("explain the proposed change with --reason")
        if reassesses is not None:
            metadata["reassesses"] = original
        else:
            metadata["supersedes"] = [original]
    if owner is not None:
        metadata["owner"] = scalar(owner, "owner")
    if level != "L3" and (tests or cases or behavior):
        raise InputError("provide --level L3 for test mappings")
    if level == "L1":
        if target or sources:
            raise InputError("provide --level L2 or L3 for target links")
    else:
        if not target or target not in catalog.targets or not sources:
            raise InputError("provide a declared --target and at least one --source")
        location = catalog.targets[target]
        for entry in sources + tests:
            linked = under(root, (Path(location) / relative(entry)).as_posix())
            if not linked.is_file() or not linked.stat().st_size:
                raise InputError(f"missing or empty linked file: {entry}")
        link: dict[str, Any] = {"state": "located", "sources": sources}
        metadata["targets"] = {target: link}
        if level == "L3":
            if not tests or not cases:
                raise InputError("provide --test and --case for a verifiable proposal")
            link["tests"] = tests
            if behavior:
                metadata["invariants"] = [
                    {"id": identifier(behavior), "description": decision, "tests": {target: cases}}
                ]
            else:
                link["cases"] = cases
    note = draft(key, title, decision, reason, alternative, revisit, metadata)
    if supersedes is not None:
        decisions = {name: record.decision for name, record in catalog.records.items()}
        decisions[key] = parse_note(note, path.name, "native", "ADR")
        resolve_graph(decisions)
    if not preview:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(note)
    return path, note


def diagnose(catalog: Catalog, root: Path, revision: str | None) -> dict[str, Any]:
    levels = Counter(record.decision.level or "legacy" for record in catalog.records.values())
    evidence = Counter(
        item.verification
        for record in catalog.records.values()
        for item in record.observations.values()
    )
    findings = [asdict(item) for item in catalog.findings()]
    for key, folder in catalog.targets.items():
        if folder != "." and not under(root, folder).is_dir():
            findings.append(
                {
                    "code": "missing-root",
                    "severity": "error",
                    "target": key,
                    "decision": "-",
                    "detail": folder,
                }
            )
    return {
        "schema": 1,
        "workspace": catalog.name,
        "targets": list(catalog.targets),
        "decisions": len(catalog.records),
        "levels": dict(levels),
        "evidence": dict(evidence),
        "revision": revision,
        "findings": findings,
        "limits": "Link health is not proof of behavior. No tests executed.",
    }


def render_diagnosis(info: dict[str, Any]) -> str:
    lines = [
        f"{info['workspace']}: {info['decisions']} decisions · targets: "
        + (", ".join(info["targets"]) or "none"),
        info["limits"],
    ]
    for key in ("levels", "evidence"):
        summary = ", ".join(f"{name}: {count}" for name, count in sorted(info[key].items()))
        lines.append(f"{key}: {summary or 'none'}")
    if not info["revision"]:
        lines.append("Use --revision REV to include captured case results.")
    lines.extend(
        f"{item['severity']} {item['decision']} {item['target']} {item['code']}: {item['detail']}"
        for item in info["findings"]
    )
    return "\n".join(lines)
