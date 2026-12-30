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
    assert output.index("Code") < output.index("[Y/n]") < output.index("GitHub")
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
