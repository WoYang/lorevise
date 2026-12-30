"""Read one exact default-branch Actions artifact before installing project code."""

import hashlib
import io
import json
import os
import re
import subprocess
import zipfile
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

LIMIT = 8 * 1024 * 1024
SHA = re.compile("[0-9a-f]{40}")
WORKFLOW = ".github/workflows/ci.yml"


def request(repository: str, endpoint: str, token: str) -> bytes:
    query = Request(f"https://api.github.com/repos/{repository}/actions/{endpoint}")
    query.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(query, timeout=25) as response:
        body: bytes = response.read(LIMIT + 1)
        if not response.url.startswith("https://") or len(body) > LIMIT:
            raise ValueError("invalid Actions response")
    return body


def download(
    repository: str, branch: str, revision: str, get: Callable[[str], bytes]
) -> tuple[bytes, dict[str, int]]:
    params = urlencode({"branch": branch, "event": "push", "head_sha": revision})
    runs = json.loads(get(f"workflows/ci.yml/runs?{params}"))["workflow_runs"]
    run = max(runs, key=lambda item: item["id"])
    run_id, attempt = run["id"], run["run_attempt"]
    if (
        run["repository"]["full_name"] != repository
        or run["head_repository"]["full_name"] != repository
        or run["path"] != WORKFLOW
        or run["event"] != "push"
        or run["head_branch"] != branch
        or run["head_sha"] != revision
        or run["status"] != "completed"
        or run["conclusion"] not in ("success", "failure")
        or not all(type(value) is int and value > 0 for value in (run_id, attempt))
    ):
        raise ValueError("unexpected history run")
    name = f"lorevise-history-{revision}-{attempt}"
    listing = json.loads(get(f"runs/{run_id}/artifacts?name={name}"))
    (artifact,) = listing["artifacts"]
    owner = artifact["workflow_run"]
    if (
        artifact["name"] != name
        or artifact["expired"] is not False
        or not 0 < artifact["size_in_bytes"] <= LIMIT
        or type(artifact["id"]) is not int
        or owner["id"] != run_id
        or owner["head_sha"] != revision
        or owner["head_branch"] != branch
        or owner["repository_id"] != run["repository"]["id"]
        or owner["head_repository_id"] != run["repository"]["id"]
    ):
        raise ValueError("unexpected history artifact")
    raw = get(f"artifacts/{artifact['id']}/zip")
    if artifact["digest"] != "sha256:" + hashlib.sha256(raw).hexdigest():
        raise ValueError("history digest mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        (entry,) = archive.infolist()
        if entry.filename != "window.json" or entry.file_size > LIMIT:
            raise ValueError("unexpected history archive")
        return archive.read(entry), {"run_id": run_id, "attempt": attempt}


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True, timeout=20).strip()


def source(branch: str, revision: str, before: str, default_push: bool) -> str:
    if not SHA.fullmatch(revision) or git("rev-parse", "HEAD") != revision:
        raise ValueError("checkout does not match tested SHA")
    if not default_push:
        common = git("merge-base", revision, f"refs/remotes/origin/{branch}")
        return common if common != revision else ""
    if before == "0" * 40:
        return ""
    if not SHA.fullmatch(before) or before == revision:
        raise ValueError("invalid previous SHA")
    git("merge-base", "--is-ancestor", before, revision)
    return before


def restore(folder: Path) -> None:
    token = os.environ.pop("GH_TOKEN")
    repository = os.environ["GITHUB_REPOSITORY"]
    branch = os.environ["DEFAULT_BRANCH"]
    push = os.environ["GITHUB_EVENT_NAME"] == "push" and os.environ["GITHUB_REF"] == (
        f"refs/heads/{branch}"
    )
    anchor = source(branch, os.environ["GITHUB_SHA"], os.environ.get("REVIEW_BASE", ""), push)
    info: dict[str, str | int] = {
        "status": "cold-start" if push or anchor else "not-compared",
        "source": anchor,
    }
    if (
        anchor
        and git("ls-tree", "--name-only", anchor, "--", WORKFLOW)
        and "lorevise-history-" in git("show", f"{anchor}:{WORKFLOW}")
    ):
        raw, metadata = download(
            repository, branch, anchor, lambda endpoint: request(repository, endpoint, token)
        )
        (folder / "prior.json").write_bytes(raw)
        info = {"status": "compared", "source": anchor, **metadata}
    (folder / "history-source.json").write_text(json.dumps(info), encoding="utf-8")


if __name__ == "__main__":
    try:
        restore(Path(os.environ["RUNNER_TEMP"]))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        zipfile.BadZipFile,
    ):
        raise SystemExit(
            "Trusted history unavailable; retain current evidence separately."
        ) from None
