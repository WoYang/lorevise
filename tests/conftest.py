from pathlib import Path

import pytest


@pytest.fixture
def config(tmp_path: Path) -> Path:
    path = tmp_path / "lorevise.yml"
    path.write_text(
        "version: 1\nname: Studio\nsources:\n  - path: notes\ntargets:\n  app: app\n",
        encoding="utf-8",
    )
    (tmp_path / "notes").mkdir()
    (tmp_path / "app").mkdir()
    return path


@pytest.fixture
def add(config):
    def write(key="A", status="accepted", extra="", body="## Decision\nUse metres."):
        path = config.parent / "notes" / f"{key}.md"
        path.write_text(
            f"---\nid: {key}\nstatus: {status}\n{extra}\n---\n# Title {key}\n\n{body}\n",
            encoding="utf-8",
        )
        return path

    return write
