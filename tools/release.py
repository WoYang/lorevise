"""Create a reviewable source bundle. Publication is separate and opt-in."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import zlib
from importlib.metadata import Distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "public-files.txt"
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")
SENSITIVE = re.compile(
    rb"(?i)(?:/(?:Users|home)/[^/\s]+/|[A-Z]:[\\/]Users[\\/]|"
    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|(?:gh[pousr]_|github_pat_)[a-z0-9_]{20,}|"
    rb"https?://[^\s/]+:[^\s/]+@|[\w.+-]+@[\w.-]+\.[a-z]{2,})"
)


def check_screenshot(blob: bytes) -> None:
    if not blob.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("expected a PNG screenshot")
    offset = 8
    chunks = []
    while offset < len(blob):
        size = int.from_bytes(blob[offset : offset + 4], "big")
        kind = blob[offset + 4 : offset + 8]
        end = offset + 8 + size
        if end + 4 > len(blob) or kind not in (b"IHDR", b"IDAT", b"IEND"):
            raise ValueError("unexpected screenshot metadata or invalid PNG")
        if zlib.crc32(blob[offset + 4 : end]) != int.from_bytes(blob[end : end + 4], "big"):
            raise ValueError("damaged screenshot")
        chunks.append(kind)
        offset = end + 4
    if (
        len(chunks) < 3
        or chunks[0] != b"IHDR"
        or chunks[-1] != b"IEND"
        or set(chunks[1:-1]) != {b"IDAT"}
    ):
        raise ValueError("incomplete screenshot")


def private_terms(path: Path | None) -> tuple[str, ...]:
    if path is None:
        return ()
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("keep the private term list outside the source tree")
    terms = tuple(
        line.strip().casefold()
        for line in path.read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    )
    if not terms:
        raise ValueError("empty private term list")
    return terms


def collect(root: Path, terms: tuple[str, ...] = ()) -> dict[str, bytes]:
    manifest = root / MANIFEST
    if manifest.is_symlink():
        raise ValueError("symlinked manifest")
    names = manifest.read_text(encoding="utf-8").splitlines()
    if names != sorted(set(names)) or MANIFEST not in names:
        raise ValueError("manifest must include itself and be sorted and unique")
    result = {}
    for name in names:
        path = root
        for part in name.split("/"):
            if not re.fullmatch(r"[.a-zA-Z0-9_][.a-zA-Z0-9_-]*", part) or part in (".", ".."):
                raise ValueError("invalid public path")
            if part.startswith(".") and part not in (
                ".github",
                ".gitignore",
                ".gitattributes",
                ".editorconfig",
            ):
                raise ValueError("unknown hidden path")
            path /= part
            if path.is_symlink():
                raise ValueError(f"symlink in public path: {name}")
        if not path.is_file() or path.stat().st_size > 1024 * 1024:
            raise ValueError(f"invalid public file: {name}")
        blob = path.read_bytes()
        searchable = name.casefold()
        if name == "docs/board.png":
            check_screenshot(blob)
        else:
            text = blob.decode("utf-8").replace("\r\n", "\n")
            searchable += "\n" + text.casefold()
            blob = text.encode()
            if b"\x00" in blob or SENSITIVE.search(blob):
                raise ValueError(f"inspect possible private data: {name}")
        if any(term in searchable for term in terms):
            raise ValueError(
                "private term found; review the allowlisted paths and contents locally"
            )
        result[name] = blob
    return result


def bundle(payload: dict[str, bytes], path: Path) -> str:
    with zipfile.ZipFile(path, "x") as archive:
        for name, content in sorted(payload.items()):
            entry = zipfile.ZipInfo(f"lorevise/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(folder: Path, args: list[str], env: dict[str, str], capture: bool = False) -> str:
    result = subprocess.run(
        args,
        cwd=folder,
        env=env,
        check=True,
        stdout=subprocess.PIPE if capture else None,
        text=True,
    )
    return result.stdout or ""


def verify(stage: Path, out: Path) -> None:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "GH_", "GITHUB_")) and key != "PYTHONPATH"
    }
    env.update(
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        SOURCE_DATE_EPOCH="1609459200",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
        PIP_NO_INDEX="1",
    )
    python = sys.executable
    for args in (
        [python, "-m", "ruff", "check", "."],
        [python, "-m", "ruff", "format", "--check", "."],
        [python, "-m", "mypy", "src"],
        [python, "-m", "coverage", "run", "-m", "pytest", "-q"],
        [python, "-m", "coverage", "report"],
        [python, "examples/trails/guide/test_route.py"],
        ["node", "--test", "examples/trails/kiosk/route.test.mjs"],
        ["node", "--check", "src/lorevise/assets/board.js"],
        ["node", "--check", "src/lorevise/assets/citations.js"],
        ["node", "--check", "src/lorevise/assets/drafts.js"],
        ["node", "--check", "src/lorevise/assets/splitters.js"],
        ["node", "--check", "src/lorevise/assets/views.js"],
        [python, "-m", "build", "--no-isolation", "--outdir", str(out)],
    ):
        command(stage, args, env)
    (wheel,) = out.glob("*.whl")
    installed = out.parent / "installed"
    command(
        stage,
        [
            python,
            "-m",
            "pip",
            "install",
            "--no-index",
            "--no-deps",
            "--target",
            str(installed),
            str(wheel),
        ],
        env,
    )
    (metadata,) = installed.glob("*.dist-info")
    distribution = Distribution.at(metadata)
    scripts = {
        entry.name: entry.value
        for entry in distribution.entry_points.select(group="console_scripts")
    }
    if distribution.name != "lorevise" or scripts != {"lorevise": "lorevise.cli:main"}:
        raise ValueError("unexpected wheel identity or console script")
    version = command(installed, [python, "-m", "lorevise", "--version"], env, capture=True)
    if version.strip() != f"Lorevise {distribution.version}":
        raise ValueError("module and wheel versions differ")
    setup = [python, "-m", "lorevise", "setup", str(stage), "--non-interactive", "--preview"]
    command(installed, [*setup, "--ci", "github", "--ci", "gitlab"], env, capture=True)
    for mode in ("on-demand", "proactive"):
        preview = command(installed, [*setup, "--mode", mode], env, capture=True)
        template = stage / "src/lorevise/templates" / f"lorevise-{mode}" / "SKILL.md"
        if template.read_text(encoding="utf-8").strip() not in preview:
            raise ValueError(f"installed {mode} skill does not match reviewed source")
    config = stage / "examples/trails/lorevise.yml"
    command(
        installed,
        [
            python,
            "-m",
            "lorevise",
            "inspect",
            "archive",
            "--strict",
            "-c",
            str(config.with_name("archive.yml")),
        ],
        env,
    )
    command(
        installed,
        [python, "-m", "lorevise", "check", "--strict", "-c", str(stage / "lorevise.yml")],
        env,
    )
    command(installed, [python, "-m", "lorevise", "board", "-c", str(config)], env)
    command(installed, [python, "-m", "lorevise", "check", "-c", str(config)], env)


def confirm(repository: str, approval: str, digest: str) -> None:
    if not REPOSITORY.fullmatch(repository) or repository.endswith((".git", ".")):
        raise ValueError("expected OWNER/REPO on github.com")
    if approval != digest:
        raise ValueError(
            "bundle changed or approval missing; review the ZIP and confirm its SHA-256"
        )


def publish(stage: Path, repository: str, payload: dict[str, bytes]) -> None:
    if not shutil.which("gh"):
        raise ValueError("install and authenticate GitHub CLI first")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        GH_HOST="github.com",
        GH_PROMPT_DISABLED="1",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_TERMINAL_PROMPT="0",
        TZ="UTC",
    )
    env.pop("GH_REPO", None)
    command(stage, ["gh", "api", "user", "--silent"], env)
    command(stage, ["git", "init", "-q", "-b", "main"], env)
    command(stage, ["git", "add", "--", *payload.keys()], env)
    staged = command(stage, ["git", "ls-files", "-z"], env, capture=True)
    if set(staged.split("\0")[:-1]) != set(payload):
        raise ValueError("unexpected staged files")
    command(
        stage,
        [
            "git",
            "-c",
            "user.name=Lorevise contributors",
            "-c",
            "user.email=",
            "commit",
            "-q",
            "-m",
            "Initial public release of Lorevise",
        ],
        env,
    )
    command(
        stage,
        [
            "gh",
            "repo",
            "create",
            repository,
            "--public",
            "--description",
            "Engineering decision management and verification for software teams.",
        ],
        env,
    )
    command(
        stage,
        [
            "git",
            "-c",
            "credential.https://github.com.helper=!gh auth git-credential",
            "push",
            f"https://github.com/{repository}.git",
            "main:main",
        ],
        env,
    )


def materialize(folder: Path, payload: dict[str, bytes]) -> None:
    folder.mkdir()
    for name, blob in payload.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(blob)


def release(repository: str, approval: str, deny_file: Path | None = None) -> None:
    payload = collect(ROOT, private_terms(deny_file))
    with tempfile.TemporaryDirectory(prefix="lorevise-") as temp:
        work = Path(temp)
        out = work / "out"
        out.mkdir()
        archive = out / "lorevise-public.zip"
        digest = bundle(payload, archive)
        if repository:
            confirm(repository, approval, digest)
        stage = work / "review"
        materialize(stage, payload)
        verify(stage, out)
        if collect(stage) != payload:
            raise ValueError("source changed during verification")
        checksums = "".join(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
            for path in sorted(out.iterdir())
        )
        (out / "SHA256SUMS").write_bytes(checksums.encode())
        destination = ROOT / "dist"
        if destination.is_symlink():
            raise ValueError("dist must not be a symlink")
        destination.mkdir(exist_ok=True)
        for artifact in out.iterdir():
            filename = destination / artifact.name
            if filename.is_symlink() or (filename.exists() and not filename.is_file()):
                raise ValueError("invalid distribution destination")
            shutil.copyfile(artifact, filename)
        print(f"Reviewed source: dist/{archive.name}\nSHA-256: {digest}")
        if repository:
            clean = work / "public"
            materialize(clean, payload)
            publish(clean, repository, payload)
        else:
            print("Local build only. No repository created; nothing published.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--publish", default="", metavar="OWNER/REPO", help="create a NEW PUBLIC GitHub repository"
    )
    parser.add_argument(
        "--approve", default="", metavar="SHA256", help="confirm the reviewed source ZIP"
    )
    parser.add_argument(
        "--deny-file",
        type=Path,
        metavar="PATH",
        help="private list of forbidden terms outside the source tree",
    )
    args = parser.parse_args()
    if bool(args.publish) != bool(args.approve):
        parser.error("--publish and --approve must be specified together")
    try:
        release(args.publish, args.approve, args.deny_file)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
