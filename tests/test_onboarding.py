import json
import subprocess
import sys

import pytest

from lorevise.cli import main


@pytest.fixture
def terminal(monkeypatch):
    def supply(*answers):
        monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
        monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
        remaining = iter(answers)

        def respond(prompt):
            print(prompt)
            answer = next(remaining)
            if isinstance(answer, BaseException):
                raise answer
            return answer

        monkeypatch.setattr("builtins.input", respond)

    return supply


def test_first_setup_explains_opt_in_and_defaults_to_local(tmp_path, capsys, terminal):
    terminal("", "", "yes")
    args = ["setup", str(tmp_path)]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert output.index("Code") < output.index("1 Local board") < output.index("GitHub")
    assert "outdated" in output and "agent" in output and "hooks" in output
    assert "3 Local board + proactive decision review (experimental)" in output
    plan = output.split("[y/N]")[0]
    assert "app: ." in plan
    assert not (tmp_path / ".lorevise/ci").exists()
    assert not (tmp_path / ".lorevise/skills").exists()
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert path.relative_to(tmp_path).as_posix() in plan
    assert main(args) == 0
    assert "Already set up" in capsys.readouterr().out


def test_guided_setup_shows_exact_plan_before_confirming(tmp_path, capsys, terminal):
    archive = tmp_path / "docs/adr"
    archive.mkdir(parents=True)
    terminal("?", "是", "5", "4", "?", "是")
    args = ["setup", str(tmp_path), "--lang", "zh-CN", "--adr-dir", "docs/adr"]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert output.index("显式启用") < output.index("代码") < output.index("GitHub")
    assert "过期" in output and "先入为主" in output and "不会启用" in output
    plan, result = output.split("[y/N]", 1)
    assert "docs/adr" in plan and "docs/lorevise/.gitkeep" in plan
    assert "已创建" in result and "LOREVISE_WHEEL_URL" in result
    for name in (".gitignore", "github.yml", "gitlab.yml"):
        assert f".lorevise/ci/{name}" in plan
        assert (tmp_path / ".lorevise/ci" / name).is_file()
    assert not (tmp_path / ".gitlab-ci.yml").exists() and not (tmp_path / ".github").exists()
    assert not list(archive.iterdir())


@pytest.mark.parametrize(("choice", "provider"), [("2", "github"), ("3", "gitlab")])
def test_guided_provider_is_only_a_draft(tmp_path, terminal, choice, provider):
    terminal("y", choice, "Y")
    assert main(["setup", str(tmp_path)]) == 0
    assert [path.stem for path in (tmp_path / ".lorevise/ci").glob("*.yml")] == [provider]
    assert {path.name for path in tmp_path.iterdir()} == {"docs", ".lorevise", "lorevise.yml"}


def test_setup_cancellation_never_writes(tmp_path, capsys, terminal):
    for answers in (("n",), ("y", "0"), ("y", "2", "no"), ("", "4", "")):
        terminal(*answers)
        assert main(["setup", str(tmp_path)]) == 1
        assert "Nothing written" in capsys.readouterr().out
        assert not list(tmp_path.iterdir())
    for answers in ((EOFError(),), ("", KeyboardInterrupt()), ("", "4", EOFError())):
        terminal(*answers)
        assert main(["setup", str(tmp_path), "--lang", "zh-CN"]) == 130
        assert "未写入" in capsys.readouterr().out
        assert not list(tmp_path.iterdir())


def test_setup_automation_never_prompts(tmp_path, capsys, terminal, monkeypatch):
    terminal()
    for flag in ("--preview", "--json", "--ci", "--non-interactive", "stdin", "stdout"):
        project = tmp_path / flag
        project.mkdir()
        args = ["setup", str(project)]
        with monkeypatch.context() as patch:
            if flag in ("stdin", "stdout"):
                patch.setattr(getattr(sys, flag), "isatty", lambda: False)
            else:
                args.append(flag)
                if flag == "--ci":
                    args.append("gitlab")
            assert main(args) == 0
        output = capsys.readouterr().out
        if flag == "--json":
            assert json.loads(output)["config"] == "lorevise.yml"
        assert (project / "lorevise.yml").exists() == (flag != "--preview")
        assert (project / ".lorevise/ci").exists() == (flag == "--ci")


def test_guided_setup_preflights_before_confirmation(tmp_path, terminal):
    args = ["setup", str(tmp_path)]
    terminal()
    assert main([*args, "--target", "app=missing"]) == 2
    draft = tmp_path / ".lorevise/ci/github.yml"
    draft.parent.mkdir(parents=True)
    draft.write_bytes(b"owned by project")
    terminal("", "2")
    assert main(args) == 2
    assert draft.read_bytes() == b"owned by project"
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == [draft]


def test_guided_reopens_existing_config_without_rewriting(config, terminal, capsys):
    root = config.parent
    original = config.read_bytes() + b"# Private project note\n"
    config.write_bytes(original)
    args = ["setup", str(root), "--guided", "--lang", "zh-CN"]
    terminal("2", "3", "")
    assert main(args) == 1
    text = capsys.readouterr().out
    assert "复用" in text and "Private project note" not in text
    assert "gitlab.yml" in text and "确认写入" in text and not (root / ".lorevise").exists()
    terminal("2", "3", "是")
    assert main(args) == 0
    result = capsys.readouterr().out
    assert "lorevise review" in result and "等待" in result and "ADR" in result
    local = root / ".lorevise"
    assert {path.relative_to(local).as_posix() for path in local.rglob("*") if path.is_file()} == {
        ".gitignore",
        "board.html",
        "ci/.gitignore",
        "ci/gitlab.yml",
        "skills/.gitignore",
        "skills/lorevise-on-demand/SKILL.md",
    }
    assert config.read_bytes() == original
    assert not (root / ".gitlab-ci.yml").exists() and not (root / "AGENTS.md").exists()
    terminal("1", "1")
    assert main(args) == 0
    text = capsys.readouterr().out
    assert "无需更改" in text and "lorevise review" not in text
    assert config.read_bytes() == original and (local / "ci/gitlab.yml").exists()


def test_choices_precede_adr_errors_without_write_prompt(tmp_path, capsys, terminal):
    archive = tmp_path / "docs/adr"
    archive.mkdir(parents=True)
    note = archive / "001.md"
    note.write_text("# Incomplete\nStatus: accepted\n", encoding="utf-8")
    args = ["setup", str(tmp_path), "--adr-dir", "docs/adr"]
    terminal("1", "4")
    assert main(args) == 1
    text = capsys.readouterr().out
    assert text.index("Why opt in") < text.index("GitHub") < text.index("missing-decision")
    assert "Write these files" not in text and "Nothing written" in text
    terminal()
    assert main([*args, "--preview", "--json", "--ci", "github"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["onboarding"]["blocked"] and result["onboarding"]["requires_user_confirmation"]
    assert result["written"] == result["create"] == [] and not result["ci"]
    assert result["board"] is None
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == [note]


def test_preview_explains_skipped_guide_without_inferring_consent(config, capsys, terminal):
    terminal()
    args = ["setup", str(config.parent), "--preview"]
    assert main([*args, "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["onboarding"] == {
        "mode": "non-interactive",
        "usage_mode": "local",
        "project_configured": True,
        "skipped_reasons": ["existing-config", "preview"],
        "available_choices": [
            "on-demand-review",
            "proactive-review",
            "github-ci-draft",
            "gitlab-ci-draft",
        ],
        "requires_user_confirmation": True,
        "blocked": False,
    }
    assert result["written"] == [] and "ci" not in result
    assert main([*args, "--lang", "zh-CN"]) == 0
    text = capsys.readouterr().out
    assert "--guided" in text and "跳过" in text and "预览" in text
    assert not (config.parent / ".lorevise").exists()


def test_guided_broken_config_and_error_preview(config, capsys, terminal):
    config.write_bytes(b"version: [")
    terminal("1", "2")
    args = ["setup", str(config.parent)]
    assert main([*args, "--guided"]) == 2
    captured = capsys.readouterr()
    assert "GitHub" in captured.out and "Write these files" not in captured.out
    assert main([*args, "--preview", "--json"]) == 2
    result = json.loads(capsys.readouterr().err)
    assert result["error"] and result["onboarding"]["project_configured"]
    assert result["onboarding"]["blocked"] and result["onboarding"]["requires_user_confirmation"]
    assert config.read_bytes() == b"version: [" and not (config.parent / ".lorevise").exists()


def test_guided_never_falls_back_to_unattended_writes(tmp_path, capsys, terminal, monkeypatch):
    terminal()
    args = ["setup", str(tmp_path), "--guided"]
    for flags in (
        ["--json"],
        ["--preview"],
        ["--non-interactive"],
        ["--ci", "gitlab"],
        ["--mode", "proactive"],
    ):
        assert main([*args, *flags]) == 2
        error = capsys.readouterr().err
        assert "--guided" in error and flags[0] in error
    for stream in (sys.stdin, sys.stdout):
        with monkeypatch.context() as patch:
            patch.setattr(stream, "isatty", lambda: False)
            assert main(args) == 2
            assert "--preview --json" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_agent_preview_is_not_an_apply(tmp_path, capsys):
    args = ["setup", str(tmp_path), "--json"]
    assert main([*args, "--preview"]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert preview["onboarding"]["skipped_reasons"] == ["preview"]
    assert not preview["onboarding"]["project_configured"] and not list(tmp_path.iterdir())
    assert main([*args, "--non-interactive"]) == 0
    applied = json.loads(capsys.readouterr().out)
    assert not applied["onboarding"]["project_configured"]
    assert "non-interactive" in applied["onboarding"]["skipped_reasons"]
    assert applied["written"] == preview["create"]


def test_proactive_guide_separates_agent_work_from_manual_commit_checks(
    tmp_path, terminal, capsys, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("setup must not run reviews, Git or external checks")

    monkeypatch.setattr("lorevise.cli.analyze", unexpected)
    monkeypatch.setattr(subprocess, "run", unexpected)
    monkeypatch.setattr(subprocess, "Popen", unexpected)
    terminal("3", "", "是")
    assert main(["setup", str(tmp_path), "--lang", "zh-CN"]) == 0
    plan, result = capsys.readouterr().out.split("[y/N]")
    skill = ".lorevise/skills/lorevise-proactive/SKILL.md"
    assert plan.index("主动决策审查 (实验性)") < plan.index("GitHub") < plan.index(skill)
    assert "手动" in plan and "手动" in result and "未执行" in result
    assert "lorevise review --staged" in result and "lorevise check --strict" in result
    assert "跨端" in result and "ADR" in result and skill in result
    assert (tmp_path / skill).is_file()
    assert not (tmp_path / ".lorevise/ci").exists()
    assert {path.name for path in tmp_path.iterdir()} == {"docs", ".lorevise", "lorevise.yml"}


@pytest.mark.parametrize("mode", ["on-demand", "proactive"])
def test_review_skills_preview_and_apply_without_activation(tmp_path, mode, terminal, capsys):
    terminal()
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    for name in ("AGENTS.md", ".git/hooks/pre-commit", ".gitlab-ci.yml"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(b"project owned\n")
    args = ["setup", str(tmp_path), "--json", "--mode", mode, "--ci", "github"]
    assert main([*args, "--preview"]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert preview["onboarding"]["usage_mode"] == mode
    assert preview["onboarding"]["skipped_reasons"] == ["preview", "mode", "ci"]
    assert preview["onboarding"]["requires_user_confirmation"]
    assert not preview["written"] and not (tmp_path / ".lorevise").exists()
    workflow = preview["workflow"]
    assert workflow["activation"] == "explicit" and workflow["pre_commit"] == "manual"
    assert workflow["experimental"] == (mode == "proactive")
    assert workflow["skill"] == f".lorevise/skills/lorevise-{mode}/SKILL.md"
    assert workflow["skill"] in preview["create"] and "github" in preview["ci"]
    assert main(args) == 0
    applied = json.loads(capsys.readouterr().out)
    assert applied["written"] == preview["create"] and "markdown" not in applied["workflow"]
    skill = (tmp_path / workflow["skill"]).read_text(encoding="utf-8")
    assert skill == workflow["markdown"] and f"name: lorevise-{mode}" in skill
    assert "ADR" in skill and "confirmation" in skill and "proposed" in skill
    assert ("review --paths" in skill) == (mode == "proactive")
    steps, manual = skill.split("## Manual checks only")
    for check in ("lorevise review --staged", "lorevise check --strict"):
        assert check not in steps and check in manual
    assert main(args) == 0
    assert not json.loads(capsys.readouterr().out)["written"]
    assert main(["setup", str(tmp_path), "--json"]) == 0
    repeat = json.loads(capsys.readouterr().out)
    assert repeat["onboarding"]["usage_mode"] == "local" and "workflow" not in repeat
    assert not repeat["written"] and "ci" not in repeat
    for name in ("AGENTS.md", ".git/hooks/pre-commit", ".gitlab-ci.yml"):
        assert (tmp_path / name).read_bytes() == b"project owned\n"
    assert not (tmp_path / ".agents").exists() and not (tmp_path / ".github").exists()
    visible = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard"], cwd=tmp_path, text=True
    )
    assert ".lorevise/" not in visible and "lorevise.yml" in visible


def test_switch_modes_does_not_inherit_or_replace_a_skill(tmp_path, terminal, capsys):
    args = ["setup", str(tmp_path), "--guided"]
    terminal("2", "1", "yes")
    assert main(args) == 0
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    capsys.readouterr()
    terminal("3", "1", "yes")
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "lorevise-proactive/SKILL.md" in output and "lorevise-on-demand" not in output
    assert (tmp_path / ".lorevise/skills/lorevise-proactive/SKILL.md").is_file()
    assert all(path.read_bytes() == content for path, content in before.items())
    terminal("1", "1")
    assert main(args) == 0
    result = capsys.readouterr().out
    assert "No changes" in result and "SKILL.md" not in result


def test_proactive_cancel_blocker_and_custom_skill_never_write(tmp_path, terminal, capsys):
    args = ["setup", str(tmp_path)]
    terminal("3", "4", "")
    assert main(args) == 1
    assert not list(tmp_path.iterdir())
    capsys.readouterr()
    terminal()
    args.extend(["--mode", "proactive", "--json", "--ci", "gitlab"])
    skill = tmp_path / ".lorevise/skills/lorevise-proactive/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_bytes(b"user content")
    assert main([*args, "--preview"]) == 2
    error = json.loads(capsys.readouterr().err)
    assert error["onboarding"]["usage_mode"] == "proactive" and error["onboarding"]["blocked"]
    assert "user content" not in str(error)
    assert main(args) == 2
    assert skill.read_bytes() == b"user content"
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == [skill]
    archive = tmp_path / "archive"
    archive.mkdir()
    (archive / "01.md").write_text("# Incomplete\nStatus: accepted\n")
    assert main([*args, "--adr-dir", "archive"]) == 1
    blocked = json.loads(capsys.readouterr().out)
    assert blocked["onboarding"]["blocked"] and "workflow" not in blocked
    assert not blocked["written"] and not blocked["create"]
    assert not (tmp_path / "lorevise.yml").exists()
