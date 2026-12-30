"""Preview one native status change without approving or editing a record."""

import re
from dataclasses import replace
from difflib import unified_diff
from pathlib import Path
from typing import Any

from .adr import source_specs
from .catalog import Catalog
from .model import InputError
from .parse import MAX_DOCUMENT, decode_document, load_yaml, parse_note, read_text, scalar, under

ACTIONS = {"accept": "accepted", "reject": "rejected", "archive": "archived"}


def transition(config: Path, key: str, action: str, reason: str) -> dict[str, Any]:
    catalog = Catalog.load(config)
    record = catalog.get(key)
    note = record.decision
    native = any(
        source["format"] == "native" and note.source.startswith(source["path"] + "/")
        for source in source_specs(load_yaml(read_text(config)))
    )
    if not native:
        raise InputError("imported ADRs are read-only; review the original archive")
    new = ACTIONS[action]
    if record.effective != "proposed" and not (
        record.effective == "accepted" and action == "archive"
    ):
        raise InputError(f"cannot {action} {record.effective} decision {key}")
    if note.status == "accepted" and note.supersedes:
        raise InputError("archiving this successor could reactivate history; propose a successor")
    if action == "accept":
        if note.reassesses:
            raise InputError("a reassessment can only be archived or rejected")
        for prior in note.supersedes + note.depends_on:
            if catalog.get(prior).effective != "accepted":
                raise InputError(f"{prior} is not currently accepted")
        if set(note.depends_on).intersection(note.supersedes):
            raise InputError("a successor cannot depend on a decision it retires")

    with under(config.resolve().parent, note.source).open("rb") as stream:
        text = stream.read(MAX_DOCUMENT + 1).decode()
    reason = scalar(reason, "reason")
    status = re.search(rf"""(?m)^status:[ \t]+(['"]?){note.status}\1(?=[ \t]*(\r?$|#))""", text)
    if not status:
        raise InputError("expected a single-line top-level status field; edit manually")
    newline = "\r\n" if "\r\n" in text else "\n"
    replacement = f"# {note.status} -> {new}: {reason}{newline}" + status[0].replace(
        note.status, new
    )
    updated = text[: status.start()] + replacement + text[status.end() :]
    checked = decode_document(updated.encode(), note.source)
    if parse_note(checked, note.source, "native", "ADR") != replace(note, status=new):
        raise InputError("could not isolate the status change; edit manually")
    diff = unified_diff(
        text.splitlines(keepends=True),
        updated.splitlines(keepends=True),
        "a/" + note.source,
        "b/" + note.source,
    )
    patch = "".join(
        line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in diff
    )
    return {
        "decision": key,
        "from": note.status,
        "to": new,
        "supersedes": list(note.supersedes) if action == "accept" else [],
        "written": False,
        "patch": patch,
    }
