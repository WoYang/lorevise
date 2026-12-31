import json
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
    plan = output.split("[y/N]")[0]
    assert "app: ." in plan
    assert not (tmp_path / ".lorevise/ci").exists()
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
    assert "lorevise review" in capsys.readouterr().out
    local = root / ".lorevise"
    assert {path.relative_to(local).as_posix() for path in local.rglob("*") if path.is_file()} == {
        ".gitignore",
        "board.html",
        "ci/.gitignore",
        "ci/gitlab.yml",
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
        "project_configured": True,
        "skipped_reasons": ["existing-config", "preview"],
        "available_choices": ["on-demand-review", "github-ci-draft", "gitlab-ci-draft"],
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
    for flags in (["--json"], ["--preview"], ["--non-interactive"], ["--ci", "gitlab"]):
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
