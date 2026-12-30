import json
import os
import re
import shutil
import subprocess
import venv
from pathlib import Path

import pytest
import yaml

from lorevise.cli import main

ROOT = Path(__file__).resolve().parents[1]
PROVIDERS = ["--ci", "github", "--ci", "gitlab"]


def test_ci_drafts_are_local_repeatable_and_opt_in(tmp_path, capsys):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    active = [".github/workflows/lorevise.yml", ".gitlab-ci.yml", "ci/lorevise.yml"]
    for name in active:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"owned by project\n")
    args = ["setup", str(tmp_path), "--json"]
    assert main(args) == 0
    assert "ci" not in json.loads(capsys.readouterr().out)
    local = tmp_path / ".lorevise/ci"
    assert not local.exists()
    args.extend([*PROVIDERS, "--ci", "github"])
    assert main([*args, "--preview"]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert not local.exists() and preview["written"] == []
    assert set(preview["ci"]) == {"github", "gitlab"}
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["written"] == preview["create"]
    assert len(result["written"]) == 3
    for provider, destination in zip(("github", "gitlab"), active[::2], strict=True):
        proposal = result["ci"][provider]
        assert proposal == {"draft": f".lorevise/ci/{provider}.yml", "destination": destination}
        draft = (tmp_path / proposal["draft"]).read_bytes()
        assert draft == preview["ci"][provider]["yaml"].encode()
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["written"] == []
    assert all((tmp_path / name).read_bytes() == b"owned by project\n" for name in active)
    visible = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard", "--", ".lorevise"], cwd=tmp_path
    )
    assert not visible


def test_ci_draft_conflict_blocks_entire_setup(tmp_path, capsys):
    draft = tmp_path / ".lorevise/ci/gitlab.yml"
    draft.parent.mkdir(parents=True)
    draft.write_bytes(b"custom job")
    for options in (["--preview"], []):
        assert main(["setup", str(tmp_path), *PROVIDERS, "--json", *options]) == 2
        assert "refusing to overwrite" in json.loads(capsys.readouterr().err)["error"]
    assert draft.read_bytes() == b"custom job"
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == [draft]


def test_ci_preview_shows_standalone_yaml_without_activating(tmp_path, capsys):
    assert main(["setup", str(tmp_path), "--preview", "--ci", "gitlab"]) == 0
    preview = capsys.readouterr().out
    assert "- local: /ci/lorevise.yml" in preview and "LOREVISE_WHEEL_URL" in preview
    assert "lorevise-review:" in preview and "allow_failure: true" in preview
    assert "github.yml" not in preview and not list(tmp_path.iterdir())


def test_ci_drafts_reject_linked_directory(tmp_path):
    local = tmp_path / ".lorevise"
    local.mkdir()
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    try:
        (local / "ci").symlink_to(workflows, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks unavailable")
    assert main(["setup", str(tmp_path), "--ci", "github"]) == 2
    assert not list(workflows.iterdir()) and not (tmp_path / "lorevise.yml").exists()


@pytest.fixture
def templates(tmp_path, capsys):
    assert main(["setup", str(tmp_path), *PROVIDERS, "--preview", "--json"]) == 0
    return {
        key: yaml.load(item["yaml"], Loader=yaml.BaseLoader)
        for key, item in json.loads(capsys.readouterr().out)["ci"].items()
    }


def test_ci_starters_are_advisory_and_read_only(templates):
    github = templates["github"]
    assert set(github["on"]) == {"pull_request", "workflow_dispatch"}
    assert github["permissions"] == {"contents": "read"}
    job = github["jobs"]["lorevise"]
    assert job["continue-on-error"] == "true" and job["runs-on"].startswith("ubuntu-")
    assert "github.event.pull_request.head.repo.full_name == github.repository" in job["if"]
    checkout, setup, verify = job["steps"]
    assert checkout["with"] == {"fetch-depth": "0", "persist-credentials": "false"}
    assert re.fullmatch(r"actions/checkout@[0-9a-f]{40}", checkout["uses"])
    assert re.fullmatch(r"actions/setup-python@[0-9a-f]{40}", setup["uses"])
    assert "github.event.pull_request.base.sha" in str(verify["env"])
    assert set(templates["gitlab"]) == {"lorevise-review"}
    gitlab = templates["gitlab"]["lorevise-review"]
    assert gitlab["allow_failure"] == "true" and gitlab["needs"] == []
    assert gitlab["inherit"]["default"] == "false"
    assert gitlab["variables"]["GIT_DEPTH"] == "0"
    assert re.fullmatch(r"python:3.12-bookworm@sha256:[0-9a-f]{64}", gitlab["image"])
    merge, web = gitlab["rules"]
    assert '== "merge_request_event"' in merge["if"] and "SOURCE_PROJECT_ID" in merge["if"]
    assert web == {"if": '$CI_PIPELINE_SOURCE == "web"'}
    for script in (verify["run"], gitlab["script"][0]):
        assert "--require-hashes" in script and "--only-binary=:all:" in script
        assert "8c95c54b658064c0876cc3348b7bc4fe4768a78d3f359857654c0e5c48ebe417" in script
        assert "@@" not in script
    for forbidden in (
        "pytest",
        "pull_request_target",
        "upload-artifact",
        "artifacts",
        "--revision",
    ):
        assert forbidden not in str(templates)


@pytest.fixture(scope="module")
def offline_python(tmp_path_factory):
    folder = tmp_path_factory.mktemp("ci-cli")
    venv.create(folder, with_pip=False)
    python = folder / "bin/python"
    site = subprocess.check_output(
        [python, "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"], text=True
    )
    (Path(site.strip()) / "local.pth").write_text(
        f"{ROOT / 'src'}\n{Path(yaml.__file__).parents[1]}\n", encoding="utf-8"
    )
    return str(python)


@pytest.mark.skipif(os.name != "posix" or not shutil.which("sh"), reason="POSIX runner required")
@pytest.mark.parametrize("provider", ["github", "gitlab"])
def test_ci_review_uses_the_checkout_and_rejects_missing_scope(
    provider, templates, tmp_path, capsys, offline_python
):
    assert main(["setup", str(tmp_path), "--ci", provider]) == 0
    assert "No pipeline changed" in capsys.readouterr().out
    assert not (tmp_path / (".gitlab-ci.yml" if provider == "gitlab" else ".github")).exists()
    assert [item.stem for item in (tmp_path / ".lorevise/ci").glob("*.yml")] == [provider]

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    note = tmp_path / "docs/decisions/A.md"
    note.write_text(
        "---\nid: A\nstatus: accepted\nlevel: L1\n---\n# Private title\n\n## Decision\nKeep units.\n"
    )
    (tmp_path / "lorevise.py").write_text("raise SystemExit('not the installed tool')\n")
    git("add", "lorevise.yml", "docs/decisions")
    identity = ["-c", "user.name=Fixture", "-c", "user.email=fixture" + "@" + "localhost"]
    git(*identity, "commit", "-qm", "baseline")
    baseline = git("rev-parse", "HEAD")
    note.write_text(note.read_text().replace("accepted", "archived"))
    git(*identity, "commit", "-qm", "reduce scope", "--", "docs/decisions/A.md")
    head = git("rev-parse", "HEAD")
    if provider == "github":
        script = templates[provider]["jobs"]["lorevise"]["steps"][-1]["run"]
        event, revision, ref = "GITHUB_EVENT_NAME", "GITHUB_SHA", "REVIEW_BASE"
        change, manual = "pull_request", "workflow_dispatch"
    else:
        script = templates[provider]["lorevise-review"]["script"][0]
        event, revision = "CI_PIPELINE_SOURCE", "CI_COMMIT_SHA"
        ref = "CI_MERGE_REQUEST_DIFF_BASE_SHA"
        change, manual = "merge_request_event", "web"
    subprocess.run(["sh", "-n"], input=script, text=True, check=True)
    install = script[script.index("python -I -m venv") : script.index('"$python" -I - "$revision"')]
    offline = script.replace(install, 'python="$TEST_PYTHON"\n')

    def run(source, base, sha=head, **variables):
        env = {
            "PATH": os.environ["PATH"],
            "TEST_PYTHON": offline_python,
            "LOREVISE_WHEEL_URL": "https://example.org/lorevise-0.7.14-py3-none-any.whl",
            event: source,
            revision: sha,
            ref: base,
            **variables,
        }
        return subprocess.run(
            ["sh", "-e"], cwd=tmp_path, env=env, input=offline, capture_output=True, text=True
        )

    manual_check = run(manual, "")
    assert manual_check.returncode == 0 and "snapshot only" in manual_check.stdout
    result = run(change, baseline)
    assert result.returncode == 1 and "reductions=1" in result.stdout
    assert head in result.stdout and baseline in result.stdout
    assert "Private title" not in result.stdout + result.stderr
    assert run(change, "").returncode != 0
    assert run(change, "0" * 40).returncode != 0
    assert run(change, baseline, sha=baseline).returncode != 0
    assert run(manual, "", LOREVISE_RULES="missing.yml").returncode == 2
    assert run(manual, "", LOREVISE_WHEEL_URL="").returncode == 2
    if provider == "gitlab":
        git("checkout", "-q", "--detach", baseline)
        git(*identity, "merge", "--no-ff", "-qm", "merge", head)
        merged = git("rev-parse", "HEAD")
        result = run(change, head, merged, CI_MERGE_REQUEST_EVENT_TYPE="merged_result")
        assert result.returncode == 1 and f"base={baseline}" in result.stdout
        result = run(change, head, merged, CI_MERGE_REQUEST_PIPELINE_BASE_SHA=baseline)
        assert result.returncode == 1 and f"base={baseline}" in result.stdout
