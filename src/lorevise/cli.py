"""Command-line interface. Query commands never write a cache or start a server."""

import argparse
import base64
import hashlib
import json
import sys
from dataclasses import asdict
from functools import partial
from importlib.resources import files
from pathlib import Path
from typing import Any

from . import __version__
from .adoption import (
    CI_DESTINATIONS,
    ci_templates,
    create_proposal,
    create_setup_files,
    diagnose,
    initialize,
    plan_review_skill,
    plan_setup,
    render_diagnosis,
    setup_workspace,
    target_roots,
)
from .adr import inspect_adrs, render_inspection
from .agent import handoff, render_handoff
from .audit import audit, render_audit
from .catalog import Catalog
from .changes import analyze, render_changes
from .evidence import GENERATOR, prepare_bundle
from .lifecycle import ACTIONS, transition
from .model import InputError, Record
from .onboarding import (
    USAGE_MODES,
    SetupCancelled,
    choose_setup,
    confirm_setup,
    onboarding_status,
    render_setup,
)
from .parse import under
from .proposal import draft
from .review import behavior_lines, render_row, review_row
from .workspace import DEFAULT_CONFIG, Workspace

EXAMPLE = """---
id: D-001
status: proposed
area: Exports
risk: normal
tags: [csv, encoding]
targets:
  app:
    state: unknown
---
# Encode catalog exports as UTF-8

## Context
Readers need to exchange titles across languages.

## Decision
Use UTF-8 for the catalog CSV export.

## Alternatives
Using the local system default ties the file to the exporting machine.

## Assumptions
Supported readers accept UTF-8.

## Revisit when
A supported reader requires an explicit encoding marker.
"""


def policy_hash(asset: str) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(asset.encode()).digest()).decode("ascii")


def board(
    catalog: Catalog,
    language: str,
    *,
    revision: str | None = None,
    root: Path = Path("."),
    since: str | None = None,
    rules: str | None = None,
    filename: str = DEFAULT_CONFIG,
    previous: list[str] | None = None,
    resolutions: str | None = None,
    as_of: str | None = None,
) -> str:
    report = audit(
        root,
        catalog,
        revision,
        since,
        rules,
        filename=filename,
        previous=previous,
        resolutions=resolutions,
        as_of=as_of,
    )
    return render_board(catalog, language, report)


def render_board(
    catalog: Catalog, language: str, report: dict[str, Any], *, ci: dict[str, Any] | None = None
) -> str:
    assets = files("lorevise").joinpath("assets")
    template = assets.joinpath("board.html").read_text(encoding="utf-8")

    def combine(*names: str) -> str:
        return "\n".join(assets.joinpath(name).read_text(encoding="utf-8") for name in names)

    script = combine("splitters.js", "views.js", "citations.js", "drafts.js", "board.js")
    style = combine("board.css", "views.css")
    snapshot = {
        **catalog.export(),
        "sourceTexts": catalog.source_texts,
        "targetRoots": catalog.targets,
        "revision": report["revision"],
        "audit": report,
        **({"ci": ci} if ci else {}),
    }
    data = json.dumps(snapshot, ensure_ascii=True).replace("<", "\\u003c")
    return (
        template.replace("@@LANG@@", language)
        .replace("@@CSS_HASH@@", policy_hash(style))
        .replace("@@JS_HASH@@", policy_hash(script))
        .replace("@@STYLE@@", style)
        .replace("@@SCRIPT@@", script)
        .replace("@@DATA@@", data)
    )


def proposal_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("id")
    command.add_argument("--title", required=True)
    command.add_argument("--decision", required=True)
    command.add_argument("--reason")
    command.add_argument("--alternative")
    command.add_argument("--revisit")


def audit_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--previous",
        action="append",
        metavar="PATH",
        help="compare a versioned audit JSON; repeat oldest first",
    )
    command.add_argument("--resolutions", metavar="PATH", help="review notes for check IDs")
    command.add_argument("--as-of", metavar="DATE", help="evaluate exceptions on YYYY-MM-DD (UTC)")
    command.add_argument(
        "--since", metavar="REF", help="flag changes to declared implementation files"
    )
    command.add_argument(
        "--rules", metavar="PATH", help="check tracked sources against a local YAML policy"
    )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="lorevise", description=__doc__)
    root.add_argument("--version", action="version", version=f"Lorevise {__version__}")
    commands = root.add_subparsers(dest="command", required=True)
    create = commands.add_parser("init", help="create a proposed note and starter config")
    setup = commands.add_parser(
        "setup", help="prepare a project, check links and build a local board"
    )
    for start in (create, setup):
        start.add_argument("directory", nargs="?", type=Path, default=Path("."))
        start.add_argument("--name")
        start.add_argument("--notes", help="new native notes directory")
        start.add_argument("--adr-dir", help="existing read-only ADR directory")
        start.add_argument("--target", action="append", default=[], metavar="NAME=DIR")
    create.set_defaults(name="Decision workspace", notes="docs/decisions")
    create.add_argument("--empty", action="store_true", help="omit the example proposal")
    setup.add_argument(
        "--lang", choices=("en", "zh-CN"), default="en", help="setup and board language"
    )
    setup.add_argument(
        "--guided",
        action="store_true",
        help="ask in a terminal even with an existing config; incompatible with automation flags",
    )
    setup.add_argument(
        "--non-interactive",
        action="store_true",
        help="skip first-run prompts; write the requested files unless --preview is set",
    )
    setup.add_argument(
        "--mode",
        choices=tuple(USAGE_MODES.values()),
        help="skip prompts and prepare a local board with an optional task skill; never activate it",
    )
    setup.add_argument(
        "--ci",
        action="append",
        choices=tuple(CI_DESTINATIONS),
        default=[],
        help="draft an advisory job under .lorevise/ci; repeat for both, never enable it",
    )
    setup.add_argument("--preview", action="store_true", help="show planned files without writing")
    setup.add_argument("--json", action="store_true", help="print machine-readable output")
    preview = commands.add_parser("draft", help="print a proposed Markdown note without writing")
    preview.add_argument("--json", action="store_true")
    proposal_arguments(preview)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "-c", "--config", type=Path, help=f"workspace file (default: {DEFAULT_CONFIG})"
    )
    common.add_argument("--json", action="store_true", help="print machine-readable output")
    inspect = commands.add_parser("inspect", help="check ADR compatibility without writing")
    inspect.add_argument("directory", help="workspace-relative ADR directory")
    inspect.add_argument("-c", "--config", type=Path, help="opt into configured ADR mappings")
    inspect.add_argument("--strict", action="store_true", help="fail on compatibility gaps")
    inspect.add_argument("--json", action="store_true")
    new = commands.add_parser(
        "new", parents=[common], help="create one proposed note; never approve"
    )
    proposal_arguments(new)
    relation = new.add_mutually_exclusive_group()
    relation.add_argument("--reassesses", metavar="ID", help="request review of accepted intent")
    relation.add_argument("--supersedes", metavar="ID", help="propose replacing accepted intent")
    new.add_argument("--notes", help="configured native source directory")
    new.add_argument("--level", choices=("L1", "L2", "L3"), default="L1", type=str.upper)
    new.add_argument("--risk", choices=("normal", "high", "critical"), default="normal")
    new.add_argument("--owner")
    new.add_argument("--target")
    for field in ("source", "test", "case"):
        new.add_argument("--" + field, action="append", default=[])
    new.add_argument("--behavior", help="optional invariant ID for an L3 proposal")
    new.add_argument("--preview", action="store_true", help="only print the validated proposal")
    status = commands.add_parser(
        "transition", parents=[common], help="preview a native status patch; never apply it"
    )
    status.add_argument("id")
    status.add_argument("action", choices=tuple(ACTIONS))
    status.add_argument("--reason", required=True, help="single-line rationale for reviewers")
    common.add_argument("--revision", help="include case results for this explicit tested revision")
    queue = commands.add_parser("audit", parents=[common], help="list team review tasks")
    audit_arguments(queue)
    queue.add_argument(
        "--strict", action="store_true", help="fail on warnings, not informational tasks"
    )
    doctor = commands.add_parser(
        "doctor", parents=[common], help="diagnose adoption and evidence gaps"
    )
    doctor.add_argument("--strict", action="store_true", help="also fail on warnings")
    for name in ("capture", "ingest"):
        evidence = commands.add_parser(name, parents=[common], help=f"{name} a target test run")
        evidence.add_argument("target")
        evidence.add_argument(
            "--force", action="store_true", help="replace this generated artifact"
        )
        if name == "capture":
            evidence.add_argument("--environment", required=True)
        else:
            evidence.add_argument("report", help="workspace-relative path to fresh test output")
            evidence.add_argument("--format", choices=("json", "junit"), default="json")
    for name in ("index", "board"):
        export = commands.add_parser(name, parents=[common], help=f"write a standalone {name}")
        export.add_argument("-o", "--output", type=Path, help="new output path relative to cwd")
        export.add_argument("--force", action="store_true", help="replace a generated file")
        if name == "board":
            audit_arguments(export)
            export.add_argument("--lang", choices=("en", "zh-CN"), default="en")
            export.add_argument(
                "--include-source", action="store_true", help="embed ALL original Markdown notes"
            )
    search = commands.add_parser("search", parents=[common], help="find decision references")
    search.add_argument("query")
    search.add_argument("--all", action="store_true", help="include history, proposals and errors")
    search.add_argument("--mode", choices=("reference", "review", "history"))
    search.add_argument("--limit", type=int)
    for name, help_text in (
        ("show", "inspect intent, evidence and references"),
        ("impact", "list transitive dependents and replacement proposals"),
        ("fingerprint", "compute a binding for a specific recorded test report"),
    ):
        command = commands.add_parser(name, parents=[common], help=help_text)
        command.add_argument("id")
        if name == "fingerprint":
            command.add_argument("target")
    related = commands.add_parser(
        "related", parents=[common], help="look up an exact path or subtree"
    )
    related.add_argument("path", help="path relative to the workspace root")
    check = commands.add_parser("check", parents=[common], help="diagnose links and evidence drift")
    check.add_argument("--strict", action="store_true", help="fail on warnings too")
    review = commands.add_parser(
        "review", parents=[common], help="review changes against declared decisions"
    )
    review.add_argument(
        "--agent", action="store_true", help="separate constraints, history and checks for handoff"
    )
    review.add_argument(
        "--full", action="store_true", help="expand indirect decisions and all agent checks"
    )
    scope = review.add_mutually_exclusive_group()
    scope.add_argument(
        "--staged", action="store_true", help="review only the Git index against HEAD"
    )
    scope.add_argument("--base", help="review commits since the merge base with REF")
    scope.add_argument("--paths", nargs="+", help="review planned paths without Git")
    return root


def write_artifact(args: argparse.Namespace, catalog: Catalog) -> Path:
    html = args.command == "board"
    suffix = ".html" if html else ".json"
    if args.output:
        output = Path(args.output)
    else:
        output = under(args.config.resolve().parent, ".lorevise/" + args.command + suffix)
    text = (
        board(
            catalog,
            args.lang,
            revision=args.revision,
            root=args.config.resolve().parent,
            since=args.since,
            rules=args.rules,
            filename=args.config.name,
            previous=args.previous,
            resolutions=args.resolutions,
            as_of=args.as_of,
        )
        if html
        else json.dumps({"generator": GENERATOR, **catalog.export()}, indent=2, ensure_ascii=False)
        + "\n"
    )
    return write_output(output, text, args.force, suffix)


def write_output(output: Path, text: str, force: bool, suffix: str = ".json") -> Path:
    if output.suffix != suffix or output.is_symlink():
        raise InputError(f"expected a regular {suffix} output")
    if output.exists():
        if not force or not output.is_file():
            raise InputError("output exists; choose another path or use --force")
        marker = (
            f'<!doctype html>\n<html data-generator="{GENERATOR}"'.encode()
            if suffix == ".html"
            else f'{{\n  "generator": "{GENERATOR}",'.encode()
        )
        with output.open("rb") as stream:
            if stream.read(len(marker)) != marker:
                raise InputError("refusing to replace a file not generated by Lorevise")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        from tempfile import NamedTemporaryFile

        with NamedTemporaryFile(dir=output.parent, delete=False) as stream_out:
            temporary = Path(stream_out.name)
            try:
                stream_out.write(text.encode())
                stream_out.close()
                temporary.replace(output)
            finally:
                temporary.unlink(missing_ok=True)
    else:
        with output.open("xb") as stream_new:
            stream_new.write(text.encode())
    return output


def emit(args: argparse.Namespace, value: Any, human: str) -> None:
    print(json.dumps(value, ensure_ascii=False) if args.json else human)


def describe(record: Record) -> str:
    note = record.decision
    lines = [
        f"{note.id} [{record.effective}] {note.title}",
        f"Source: {note.source} | Declared: {note.status} | Risk: {note.risk}",
        "Intent is not runtime evidence. Inspect the target revision independently.",
    ]
    if note.metadata_source:
        lines.append(f"Metadata: {note.metadata_source}")
    for heading, text in note.sections.items():
        lines.append(f"\n{heading.title()}\n{text}")
    for name, values in (
        ("Depends on", note.depends_on),
        ("Reassesses", (note.reassesses,) if note.reassesses else ()),
        ("Replaces or proposes to replace", note.supersedes),
        ("Replaced by", record.successors),
    ):
        if values:
            lines.append(f"{name}: {', '.join(values)}")
    for target, status in record.observations.items():
        link = note.targets[target]
        lines.append(f"{target}: {status.implementation} / {status.verification}")
        if status.run:
            lines.append(
                f"  Run: {status.run['revision']} · {status.run['environment']} · {status.run['observed']}"
            )
        lines.extend(f"  Case: {case} · {status.cases.get(case, 'unknown')}" for case in link.cases)
        lines.extend(f"  Source: {item}" for item in link.sources)
        lines.extend(f"  Test: {item}" for item in link.tests)
        if link.evidence:
            lines.append(
                f"  Report: {link.evidence.report} ({link.evidence.observed}, {link.evidence.environment})"
            )
    lines.extend(behavior_lines(review_row(record)["behaviors"]))
    lines.extend(f"{issue.code}: {issue.detail}" for issue in record.findings)
    return "\n".join(lines)


def skipped_prompts(args: argparse.Namespace, configured: bool) -> list[str]:
    terminal = sys.stdin is not None and sys.stdin.isatty() and sys.stdout.isatty()
    flags = []
    if args.non_interactive:
        flags.append("non-interactive")
    if args.preview:
        flags.append("preview")
    elif args.json:
        flags.append("json")
    if args.mode:
        flags.append("mode")
    if args.ci:
        flags.append("ci")
    if args.guided:
        if flags:
            raise InputError(f"--guided cannot be combined with --{flags[0]}")
        if not terminal:
            raise InputError(
                "--guided 需要交互式终端。请用 setup --preview --json 预览后向用户询问。"
                if args.lang == "zh-CN"
                else "--guided requires a terminal. Use setup --preview --json and ask the user."
            )
        return []
    if not terminal and not flags:
        flags.append("non-tty")
    if configured:
        flags.insert(0, "existing-config")
    return flags


def setup_project(
    args: argparse.Namespace, workspace: Workspace, configured: bool, skipped: list[str]
) -> int:
    root = workspace.root
    targets = target_roots(root, args.target)
    usage, providers = (args.mode or "local", args.ci) if skipped else choose_setup(args.lang)
    filename, catalog, planned = plan_setup(workspace, args.name, args.notes, targets, args.adr_dir)
    if configured != (filename not in planned):
        raise InputError("configuration changed during setup; review it and retry")
    diagnosis = diagnose(catalog, root, None)
    blocked = any(item["severity"] == "error" for item in diagnosis["findings"])
    output = ".lorevise/board.html"
    pending = []
    drafts = {}
    workflow = None
    if not blocked:
        confirm = None
        if not skipped:
            confirm = partial(confirm_setup, args.lang, root, planned.get(filename))
        planned[".lorevise/.gitignore"] = "/board.html\n/.gitignore\n"
        planned[output] = board(catalog, args.lang, root=root, filename=filename)
        if usage != "local":
            workflow = plan_review_skill(usage, planned, preview=args.preview)
        if providers:
            planned[".lorevise/ci/.gitignore"] = "/.gitignore\n/github.yml\n/gitlab.yml\n"
            for provider, text in ci_templates(providers).items():
                draft = f".lorevise/ci/{provider}.yml"
                planned[draft] = text
                drafts[provider] = {"draft": draft, "destination": CI_DESTINATIONS[provider]}
                if args.preview:
                    drafts[provider]["yaml"] = text
        pending = create_setup_files(root, planned, args.preview, confirm=confirm)
    result = {
        "schema": 1,
        "config": filename,
        "board": None if blocked else output,
        "preview": args.preview,
        "create": pending,
        "written": [] if args.preview else pending,
        "diagnosis": diagnosis,
        "onboarding": onboarding_status(configured, skipped, usage, blocked=blocked),
        **({"workflow": workflow} if workflow else {}),
        **({"ci": drafts} if providers else {}),
    }
    emit(args, result, render_setup(args.lang, result))
    return int(blocked)


def run(args: argparse.Namespace) -> int:
    if args.command == "setup":
        workspace = setup_workspace(args.directory)
        configured = workspace.contains(DEFAULT_CONFIG)
        skipped = skipped_prompts(args, configured)
        try:
            return setup_project(args, workspace, configured, skipped)
        except (OSError, InputError, UnicodeError) as exc:
            if not (args.json and args.preview):
                raise
            onboarding = onboarding_status(configured, skipped, args.mode or "local", blocked=True)
            print(json.dumps({"error": str(exc), "onboarding": onboarding}), file=sys.stderr)
            return 2
        except SetupCancelled as exc:
            print(
                "\n已取消，未写入任何文件。"
                if args.lang == "zh-CN"
                else "\nCancelled. Nothing written."
            )
            return exc.code
    if args.command == "inspect":
        inspection = inspect_adrs(args.directory, args.config)
        emit(args, inspection, render_inspection(inspection))
        return int(
            args.strict and (not inspection["records"] or inspection["summary"]["needs_review"] > 0)
        )
    if args.command == "draft":
        note = draft(
            args.id, args.title, args.decision, args.reason, args.alternative, args.revisit
        )
        emit(args, {"status": "proposed", "markdown": note}, note.rstrip())
        return 0
    if args.command == "init":
        initialize(
            args.directory,
            args.name,
            args.notes,
            args.target,
            args.adr_dir,
            None if args.empty else EXAMPLE,
        )
        print(
            f"Created {DEFAULT_CONFIG}"
            + ("." if args.empty else f" and {args.notes}/D-001.md (proposed).")
        )
        return 0
    if args.command != "review" and args.config is None:
        args.config = Path(DEFAULT_CONFIG)
    if args.command == "transition":
        preview = transition(args.config, args.id, args.action, args.reason)
        if args.json:
            print(json.dumps(preview, ensure_ascii=False))
        else:
            sys.stdout.buffer.write(preview["patch"].encode())
        return 0
    if args.command == "new":
        dest, note = create_proposal(
            args.config,
            Catalog.load(args.config),
            args.id,
            args.title,
            args.decision,
            level=args.level,
            reason=args.reason,
            alternative=args.alternative,
            revisit=args.revisit,
            owner=args.owner,
            risk=args.risk,
            target=args.target,
            sources=args.source,
            tests=args.test,
            cases=args.case,
            behavior=args.behavior,
            notes=args.notes,
            preview=args.preview,
            reassesses=args.reassesses,
            supersedes=args.supersedes,
        )
        emit(
            args,
            {
                "output": str(dest.relative_to(args.config.resolve().parent)),
                "status": "proposed",
                "written": not args.preview,
                "markdown": note,
            },
            note.rstrip() if args.preview else f"Created {dest} (proposed).",
        )
        return 0
    if args.command == "review":
        report = analyze(
            args.config,
            staged=args.staged,
            base=args.base,
            paths=args.paths,
            revision=args.revision,
        )
        if args.agent:
            info = handoff(report, full=args.full)
            emit(args, info, render_handoff(info))
        else:
            emit(args, report, render_changes(report, full=args.full))
        return 0
    if args.command in ("capture", "ingest"):
        if not args.revision:
            raise InputError("provide the tested --revision")
        output, text = prepare_bundle(
            args.config.resolve().parent,
            Catalog.load(args.config),
            args.target,
            args.revision,
            getattr(args, "environment", ""),
            getattr(args, "report", None),
            getattr(args, "format", "json"),
        )
        write_output(output, text, args.force)
        emit(
            args,
            {"output": str(output), "target": args.target},
            f"Wrote {output}. No tests executed.",
        )
        return 0
    if args.command == "doctor" and not args.config.exists():
        raise InputError("no configuration; select -c PATH or run lorevise init in a new workspace")
    catalog = Catalog.load(
        args.config,
        revision=args.revision,
        include_source=args.command == "board" and args.include_source,
    )
    if args.command == "audit":
        queue = audit(
            args.config.resolve().parent,
            catalog,
            args.revision,
            args.since,
            args.rules,
            filename=args.config.name,
            previous=args.previous,
            resolutions=args.resolutions,
            as_of=args.as_of,
        )
        emit(args, queue, render_audit(queue))
        blocked = {"error", "warning"} if args.strict else {"error"}
        return int(any(item["severity"] in blocked for item in queue["tasks"]))
    if args.command == "doctor":
        diagnosis = diagnose(catalog, args.config.resolve().parent, args.revision)
        emit(args, diagnosis, render_diagnosis(diagnosis))
        return int(
            any(args.strict or issue["severity"] == "error" for issue in diagnosis["findings"])
        )
    if args.command in ("index", "board"):
        path = write_artifact(args, catalog)
        emit(args, {"output": str(path), "records": len(catalog.records)}, f"Wrote {path}")
    elif args.command == "check":
        issues = catalog.findings()
        lines = [f"{len(catalog.records)} decisions; {len(issues)} findings. No tests executed."]
        lines.extend(
            f"{issue.severity} {issue.decision} {issue.target} {issue.code}: {issue.detail}"
            for issue in issues
        )
        emit(args, [asdict(issue) for issue in issues], "\n".join(lines))
        return int(any(args.strict or issue.severity == "error" for issue in issues))
    elif args.command == "show":
        record = catalog.get(args.id)
        emit(args, asdict(record), describe(record))
    elif args.command == "fingerprint":
        status = catalog.get(args.id).observations.get(args.target)
        if (
            not status
            or not status.fingerprint
            or not catalog.get(args.id).decision.targets[args.target].evidence
        ):
            raise InputError("requires an evidence declaration and all referenced files")
        emit(args, {"fingerprint": status.fingerprint}, status.fingerprint)
    else:
        if args.command == "search":
            if args.mode and args.all:
                raise InputError("choose --mode or --all, not both")
            records = catalog.search(
                args.query, args.all, args.limit, mode=args.mode or "reference"
            )
            if args.mode == "review":
                review_rows = [review_row(record) for record in records]
                emit(
                    args,
                    review_rows,
                    "\n".join(map(render_row, review_rows)) or "No matching decisions.",
                )
                return 0
        elif args.command == "impact":
            records = catalog.impact(args.id)
        else:
            records = catalog.related(args.path)
        rows = [
            {
                "id": item.decision.id,
                "title": item.decision.title,
                "status": item.effective,
                "source": item.decision.source,
                "findings": len(item.findings),
            }
            for item in records
        ]
        lines = [
            "{id} [{status}] {title}  ·  {source}  ·  {findings} findings".format(**row)
            for row in rows
        ]
        emit(args, rows, "\n".join(lines) or "No matching decisions.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return run(args)
    except (OSError, InputError, UnicodeError) as exc:
        message = str(exc)
        if getattr(args, "json", False):
            print(json.dumps({"error": message}), file=sys.stderr)
        else:
            print(f"lorevise: {message}", file=sys.stderr)
        return 2
