import hashlib
import io
import json
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest
import yaml

from lorevise.cli import main
from tools import ci_history, ci_review

ROOT = Path(__file__).resolve().parents[1]
REVISION = "a" * 40


def archive(name="window.json", payload=b"{}"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as output:
        output.writestr(name, payload)
    return buffer.getvalue()


@pytest.fixture
def actions():
    repository = {"id": 99, "full_name": "sample/project"}
    run = {
        "repository": repository,
        "head_repository": repository,
        "path": ".github/workflows/ci.yml",
        "event": "push",
        "head_branch": "main",
        "head_sha": REVISION,
        "status": "completed",
        "conclusion": "failure",
        "id": 7,
        "run_attempt": 3,
    }
    payload = archive()
    artifact = {
        "id": 42,
        "name": f"lorevise-history-{REVISION}-3",
        "expired": False,
        "size_in_bytes": len(payload),
        "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        "workflow_run": {
            "id": 7,
            "head_sha": REVISION,
            "head_branch": "main",
            "repository_id": 99,
            "head_repository_id": 99,
        },
    }
    return {
        f"workflows/ci.yml/runs?branch=main&event=push&head_sha={REVISION}": {
            "workflow_runs": [run]
        },
        f"runs/7/artifacts?name=lorevise-history-{REVISION}-3": {"artifacts": [artifact]},
        "artifacts/42/zip": payload,
    }


def download(actions):
    def get(endpoint):
        value = actions[endpoint]
        return value if isinstance(value, bytes) else json.dumps(value).encode()

    return ci_history.download("sample/project", "main", REVISION, get)


def test_history_uses_failures_and_the_exact_attempt(actions):
    assert download(actions) == (b"{}", {"run_id": 7, "attempt": 3})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("event", "pull_request"),
        ("head_branch", "feature"),
        ("path", ".github/workflows/other.yml"),
        ("head_sha", "b" * 40),
        ("head_repository", {"full_name": "another/project"}),
        ("conclusion", "cancelled"),
        ("status", "in_progress"),
    ],
)
def test_history_rejects_untrusted_runs(actions, field, value):
    next(iter(actions.values()))["workflow_runs"][0][field] = value
    with pytest.raises(ValueError):
        download(actions)


@pytest.mark.parametrize(
    "fault", ["attempt", "expired", "owner", "digest", "path", "duplicate", "size"]
)
def test_history_rejects_ambiguous_or_damaged_archives(actions, fault):
    records = list(actions.values())[1]["artifacts"]
    artifact = records[0]
    if fault == "attempt":
        artifact["name"] = f"lorevise-history-{REVISION}-2"
    elif fault == "expired":
        artifact["expired"] = True
    elif fault == "owner":
        artifact["workflow_run"]["id"] = 8
    elif fault == "digest":
        artifact["digest"] = "sha256:" + "0" * 64
    elif fault == "path":
        payload = archive("../window.json")
        artifact["digest"] = "sha256:" + hashlib.sha256(payload).hexdigest()
        actions["artifacts/42/zip"] = payload
    elif fault == "size":
        artifact["size_in_bytes"] = ci_history.LIMIT + 1
    else:
        records.append(artifact)
    with pytest.raises(ValueError):
        download(actions)


def test_artifact_credentials_do_not_follow_redirects(monkeypatch):
    def receive(request, timeout):
        assert request.host == "api.github.com" and timeout > 0
        assert "Authorization" in request.unredirected_hdrs
        assert "Authorization" not in request.headers
        raise OSError

    monkeypatch.setattr(ci_history, "urlopen", receive)
    with pytest.raises(OSError):
        ci_history.request("sample/project", "artifacts/42/zip", "fixture")


def test_ci_uses_default_branch_merge_base_not_feature_history(monkeypatch):
    commands = []

    def git(*args):
        commands.append(args)
        return REVISION if args[0] == "rev-parse" else "b" * 40

    monkeypatch.setattr(ci_history, "git", git)
    assert ci_history.source("main", REVISION, "c" * 40, False) == "b" * 40
    assert commands[-1] == ("merge-base", REVISION, "refs/remotes/origin/main")
    assert ci_history.source("main", REVISION, "c" * 40, True) == "c" * 40
    assert commands[-1] == ("merge-base", "--is-ancestor", "c" * 40, REVISION)


def test_ci_protects_history_and_pages():
    jobs = yaml.safe_load((ROOT / ci_history.WORKFLOW).read_text(encoding="utf-8"))["jobs"]
    pages = jobs["pages"]
    assert set(pages["needs"]) == {"review", "test"}
    assert not any("checkout" in step.get("uses", "") for step in pages["steps"])
    assert "LOREVISE_PUBLISH_PAGES" in pages["if"] and "!cancelled()" in pages["if"]
    assert pages["environment"]["name"] == "github-pages"
    assert all(value == "read" for value in jobs["review"]["permissions"].values())
    reader = next(step for step in jobs["review"]["steps"] if "GH_TOKEN" in step.get("env", {}))
    assert 'git show "$trusted:tools/ci_history.py"' in reader["run"]
    assert 'python -I "$RUNNER_TEMP/ci_history.py"' in reader["run"]
    uploads = [step for step in jobs["review"]["steps"] if "uses" in step]
    history = next(step for step in uploads if "lorevise-history-" in str(step))
    assert "always()" in history["if"]
    for step in [history, uploads[-1], pages]:
        assert "github.event_name == 'push'" in step["if"]
        assert "github.event.repository.default_branch" in step["if"]


def workflow():
    path = ROOT / ci_history.WORKFLOW
    return yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def test_ci_limits_branch_pushes_to_scope_and_linux():
    checks = workflow()
    jobs = checks["jobs"]
    assert checks["on"] == {"push": "", "pull_request": "", "workflow_dispatch": ""}
    quick = jobs["quick"]
    assert quick["if"] == (
        "github.event_name == 'push' && github.ref_type == 'branch' && "
        "github.ref_name != github.event.repository.default_branch"
    )
    assert quick["runs-on"] == "ubuntu-latest"
    commands = "\n".join(step.get("run", "") for step in quick["steps"])
    for command in ("pytest", "git merge-base", "lorevise review --base", "--rules rules.yml"):
        assert command in commands
    for command in ("--revision", "playwright", "release.py", "upload-artifact", "ci_history"):
        assert command not in str(quick)
    full = (
        "github.event_name != 'push' || github.ref_type != 'branch' || "
        "github.ref_name == github.event.repository.default_branch"
    )
    assert jobs["review"]["if"] == jobs["test"]["if"] == full
    matrix = jobs["test"]["strategy"]["matrix"]
    assert matrix["os"] == ["ubuntu-latest"]
    assert matrix["python"] == ["3.11", "3.12", "3.13", "3.14"]
    assert matrix["include"] == [{"os": "windows-latest", "python": "3.12"}]
    assert "macos" not in str(matrix)
    assert "tools/browser_smoke.py" in str(jobs["review"])
    assert "tools/release.py" in str(jobs["review"])


def test_macos_only_runs_for_new_release_tags():
    jobs = workflow()["jobs"]
    review = jobs["review"]
    tag = next(step for step in review["steps"] if step.get("id") == "tag")
    assert tag["if"] == (
        "github.event_name == 'push' && github.ref_type == 'tag' && github.event.created"
    )
    assert review["outputs"]["release"] == "${{ steps.tag.outputs.release }}"
    for path in (ROOT / ".github/workflows").glob("*.y*ml"):
        if path != ROOT / ci_history.WORKFLOW:
            assert "macos-" not in path.read_text(encoding="utf-8").lower()
    assert [name for name, job in jobs.items() if "macos-" in str(job)] == ["macos"]
    macos = jobs["macos"]
    assert macos["runs-on"] == "macos-15-intel"
    assert set(macos["needs"]) == {"test", "review"}
    assert macos["if"] == "needs.review.outputs.release == 'true'"
    assert macos["outputs"]["suite"] == "${{ steps.suite.outcome }}"
    suite = next(step for step in macos["steps"] if step.get("id") == "suite")
    assert "if" not in suite
    assert suite["run"].splitlines() == [
        "python -m coverage run -m pytest -q",
        "python -m coverage report",
        "lorevise check -c examples/trails/lorevise.yml",
    ]
    assert "continue-on-error" not in str(macos)
    assert "upload-artifact" not in str(macos)
    assert "continue-on-error" not in str(jobs["release"])
    assert jobs["release"]["if"] == "always() && needs.review.outputs.release == 'true'"
    assert set(jobs["release"]["needs"]) == {"test", "review", "macos"}
    assert not jobs["release"]["permissions"]
    assert "--publish" not in str(jobs)


def test_release_tag_matches_package_version(tmp_path, monkeypatch):
    steps = workflow()["jobs"]["review"]["steps"]
    step = next(step for step in steps if step.get("id") == "tag")
    assert step["shell"] == "python"
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    stable = f"v{project['version']}"
    output = tmp_path / "output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    other = (f"{stable}-rc.1", f"{stable}+build", project["version"], "v1.2", "latest")
    for tag in (*other, "v0.0.0", stable):
        monkeypatch.setenv("GITHUB_REF_NAME", tag)
        output.write_text("", encoding="utf-8")
        process = subprocess.run([sys.executable, "-c", step["run"]], cwd=ROOT, check=False)
        assert process.returncode == int(tag == "v0.0.0")
        expected = "release=true" if tag == stable else ""
        assert output.read_text(encoding="utf-8").strip() == expected


def test_release_requires_success_from_every_job(tmp_path, monkeypatch):
    gate = workflow()["jobs"]["release"]
    step = gate["steps"][0]
    assert step["shell"] == "python"
    monkeypatch.setenv("GITHUB_SHA", REVISION)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert step["env"]["SUITE"] == "${{ needs.macos.outputs.suite }}"
    monkeypatch.setenv("SUITE", "success")
    for name in gate["needs"]:
        assert step["env"][name.upper()] == "${{ needs." + name + ".result }}"
        monkeypatch.setenv(name.upper(), "success")
    for name in [*gate["needs"], "suite"]:
        for outcome in ("failure", "cancelled", "skipped", "", None, "success"):
            summary.unlink(missing_ok=True)
            if outcome is None:
                monkeypatch.delenv(name.upper(), raising=False)
            else:
                monkeypatch.setenv(name.upper(), outcome)
            process = subprocess.run([sys.executable, "-c", step["run"]], check=False)
            assert process.returncode == int(outcome != "success")
            report = summary.read_text(encoding="utf-8")
            assert REVISION in report
            if not outcome:
                assert "incomplete" in report


@pytest.mark.parametrize(
    ("job", "suite", "expected"),
    [
        ("success", "success", "passed"),
        ("failure", "failure", "failed"),
        ("cancelled", "", "incomplete"),
        ("failure", "", "incomplete"),
        ("failure", "skipped", "incomplete"),
        ("success", "", "incomplete"),
    ],
)
def test_macos_distinguishes_missing_execution(tmp_path, monkeypatch, job, suite, expected):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setenv("GITHUB_SHA", REVISION)
    monkeypatch.setenv("TEST", "success")
    monkeypatch.setenv("REVIEW", "success")
    monkeypatch.setenv("MACOS", job)
    monkeypatch.setenv("SUITE", suite)
    step = workflow()["jobs"]["release"]["steps"][0]
    assert step["shell"] == "python"
    process = subprocess.run([sys.executable, "-c", step["run"]], check=False)
    assert process.returncode == int(expected != "passed")
    text = summary.read_text(encoding="utf-8")
    assert f"macOS: {expected}" in text and REVISION in text


def test_ci_replays_verified_observations_and_keeps_failures(config, add, monkeypatch, actions):
    root = config.parent
    monkeypatch.chdir(root)
    monkeypatch.setenv("PYTHONPATH", str(ROOT / "src"))
    monkeypatch.setenv("GITHUB_REPOSITORY", "sample/project")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("DEFAULT_BRANCH", "main")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    add(
        extra="""targets:
  app:
    state: located
    sources: [source.py]
    tests: [test.py]
    cases: ['suite::edge']"""
    )
    for name in ("source.py", "test.py"):
        (root / "app" / name).write_text("example")
    (root / "rules.yml").write_text(
        "rules: [{id: local, decision: A, target: app, files: source.py, forbid: network}]"
    )
    ci_history.git("init", "-q")
    ci_history.git("config", "user.name", "Fixture")
    ci_history.git("config", "user.email", "fixture" + "@" + "localhost")
    ci_history.git("config", "commit.gpgsign", "false")
    workflow = root / ci_history.WORKFLOW
    workflow.parent.mkdir(parents=True)
    workflow.write_text("name: lorevise-history-test")
    ci_history.git("add", "--", "app", "notes", "rules.yml", config.name, ci_history.WORKFLOW)
    last = ""
    window = b""

    def request(repository, endpoint, token):
        assert repository == "sample/project" and token == "fixture"
        payload = archive(payload=window)
        if endpoint == "artifacts/42/zip":
            return payload
        data = actions[endpoint.replace(last, REVISION)]
        if "artifacts" in data:
            data["artifacts"][0]["digest"] = "sha256:" + hashlib.sha256(payload).hexdigest()
        return json.dumps(data).replace(REVISION, last).encode()

    monkeypatch.setattr(ci_history, "request", request)
    for label, change, status in (
        ("baseline", "", "completed"),
        ("broken", "new-failure", "failed"),
        ("still", "persistent", "failed"),
        ("fixed", "revalidated", "completed"),
        ("regression", "reopened", "failed"),
        ("missing", "", "incomplete"),
        ("corrupt", "", "incomplete"),
    ):
        ci_history.git("commit", "--allow-empty", "-qm", label)
        revision = ci_history.git("rev-parse", "HEAD")
        folder = root / label
        folder.mkdir()
        monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(folder / "summary.md"))
        monkeypatch.setenv("GH_TOKEN", "fixture")
        monkeypatch.setenv("GITHUB_SHA", revision)
        monkeypatch.setenv("REVIEW_BASE", last or "0" * 40)
        if label == "corrupt":
            window = b"{}"
        ci_history.restore(folder)
        assert main(["capture", "app", "--revision", revision, "--environment", "fixture"]) == 0
        failed = status == "failed"
        case = '<failure message="private details"/>' if failed else ""
        if label != "missing":
            (root / ".lorevise/core.xml").write_text(
                f'<testsuite><testcase classname="suite" name="edge">{case}</testcase></testsuite>'
            )
        steps = {"capture": "success", "unit": "failure" if failed else "success"}
        assert ci_review.run_ci(folder, revision, revision, last, steps, "app") == (
            status != "completed"
        )
        output = folder / "decision-reports"
        run = json.loads((output / "run.json").read_text())
        assert run["status"] == status
        if last and label != "corrupt":
            assert run["history"]["source"] == last and run["history"]["attempt"] == 3
        report = json.loads((output / "audit.json").read_text())
        assert report["checks"][0]["change"] == change
        if label == "missing":
            assert report["checks"][0]["outcome"] == "unknown"
        if label == "corrupt":
            assert run["history"]["status"] == "unavailable"
            assert not report["checks"][0]["history"]
        summary = (folder / "summary.md").read_text(encoding="utf-8")
        assert revision in summary and status in summary and "private details" not in summary
        html = (folder / "decision-board/index.html").read_text(encoding="utf-8")
        assert json.dumps(report).replace("<", "\\u003c") in html
        assert f'"ci": {{"status": "{status}"' in html
        window = (folder / "window.json").read_bytes()
        assert b'"history"' not in window and b"private details" not in window
        last = revision
        shutil.rmtree(root / ".lorevise")


def test_ci_without_audit_never_offers_old_preview(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    monkeypatch.setattr(
        subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess([], 2, b"")
    )
    assert ci_review.run_ci(tmp_path, REVISION, "<untrusted>", "", {"unit": "skipped"}) == 1
    text = (tmp_path / "summary.md").read_text(encoding="utf-8")
    assert "Audit unavailable" in text and "<untrusted>" not in text
    assert not (tmp_path / "decision-board").exists() and not (tmp_path / "window.json").exists()
