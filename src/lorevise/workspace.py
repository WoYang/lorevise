"""Read declared inputs from one working directory, Git index or immutable tree."""

import hashlib
import os
import subprocess
from pathlib import Path

from .model import InputError
from .parse import MAX_DOCUMENT, decode_document, read_text, under

DEFAULT_CONFIG = "lorevise.yml"
LEGACY_CONFIG = "decisionkit.yml"


class Workspace:
    def __init__(self, root: Path):
        self.root = root

    def contains(self, name: str) -> bool:
        path = self.root / name
        return path.exists() or path.is_symlink()

    def config_name(self) -> str:
        if self.contains(LEGACY_CONFIG):
            if self.contains(DEFAULT_CONFIG):
                raise InputError("both workspace configurations exist; select one with -c PATH")
            return LEGACY_CONFIG
        return DEFAULT_CONFIG

    def directory(self, name: str) -> bool:
        return name == "." or under(self.root, name).is_dir()

    def documents(self, name: str, suffixes: tuple[str, ...] = (".md",)) -> list[str]:
        folder = under(self.root, name)
        return sorted(
            path.relative_to(self.root).as_posix()
            for path in folder.rglob("*")
            if path.name.endswith(suffixes)
            and not any(part.startswith(".") for part in path.relative_to(folder).parts)
        )

    def text(self, name: str) -> str:
        return read_text(under(self.root, name))

    def digest(self, name: str) -> str:
        path = under(self.root, name)
        if not path.is_file() or not path.stat().st_size:
            return ""
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()


def git(root: Path, *args: str, optional: bool = False) -> bytes:
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    try:
        result = subprocess.run(
            ["git", "--no-pager", "-c", "core.fsmonitor=false", *args],
            cwd=root,
            env=environment,
            capture_output=True,
            timeout=30,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InputError("Git unavailable or timed out; use --paths for manual review") from exc
    if result.returncode:
        if optional and result.returncode == 1:
            return b""
        raise InputError(f"git {args[0]} failed; check the repository, index and revision history")
    return result.stdout


class GitTree(Workspace):
    def __init__(self, root: Path, revision: str = ""):
        super().__init__(root)
        command = ("ls-tree", "-r", "-z", revision) if revision else ("ls-files", "--stage", "-z")
        self.entries: dict[str, tuple[str, str]] = {}
        self.folders = {"."}
        for entry in git(root, *command, "--", ".").split(b"\0"):
            if not entry:
                continue
            fields, path = entry.decode().split("\t", 1)
            mode, middle, last = fields.split()
            if not revision and last != "0":
                raise InputError("resolve index conflicts before reviewing staged changes")
            self.entries[path] = (mode, last if revision else middle)
            self.folders.update(parent.as_posix() for parent in Path(path).parents)

    def contains(self, name: str) -> bool:
        return name in self.entries or name in self.folders

    def directory(self, name: str) -> bool:
        return name in self.folders

    def documents(self, name: str, suffixes: tuple[str, ...] = (".md",)) -> list[str]:
        return sorted(
            path
            for path in self.entries
            if path.startswith(name + "/")
            and path.endswith(suffixes)
            and not any(part.startswith(".") for part in Path(path).relative_to(name).parts)
        )

    def blob(self, name: str) -> str:
        mode, oid = self.entries.get(name, ("", ""))
        if mode not in ("100644", "100755"):
            raise InputError(f"not a regular Git file: {name}")
        return oid

    def text(self, name: str) -> str:
        oid = self.blob(name)
        if int(git(self.root, "cat-file", "-s", oid)) > MAX_DOCUMENT:
            raise InputError(f"document over 512 KiB: {name}")
        return decode_document(git(self.root, "cat-file", "blob", oid), name)

    def digest(self, name: str) -> str:
        if name not in self.entries:
            return ""
        raw = git(self.root, "cat-file", "blob", self.blob(name))
        return hashlib.sha256(raw).hexdigest() if raw else ""
