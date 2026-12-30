"""Create an unapproved note from explicitly supplied text only."""

from typing import Any

import yaml

from .model import InputError
from .parse import identifier, parse_note, scalar


def draft(
    key: str,
    title: str,
    decision: str,
    reason: str | None,
    alternative: str | None,
    revisit: str | None,
    metadata: dict[str, Any] | None = None,
) -> str:
    key = identifier(key)
    header = {**(metadata or {}), "id": key, "status": "proposed"}
    fields = yaml.safe_dump(header, allow_unicode=True, sort_keys=False, width=4096).strip()
    content = [f"---\n{fields}\n---\n# {scalar(title, 'title')}"]
    for label, text in (
        ("Context", reason),
        ("Decision", decision),
        ("Alternatives", alternative),
        ("Revisit when", revisit),
    ):
        if text is not None:
            body = scalar(text, label)
            if body.startswith(("# ", "## ", "```", "~~~", "---")):
                raise InputError(f"expected plain prose for {label}")
            content.append(f"## {label}\n{body}")
    note = "\n\n".join(content) + "\n"
    parse_note(note, key + ".md", "native", "ADR")
    return note
