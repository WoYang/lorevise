"""First-run terminal choices. No choice grants ongoing access or changes a pipeline."""

from pathlib import Path
from typing import Any

from .adoption import render_diagnosis
from .workspace import DEFAULT_CONFIG


class SetupCancelled(Exception):
    def __init__(self, code: int = 1):
        self.code = code


def _answer(prompt: str) -> str:
    try:
        return input(prompt).strip().casefold()
    except (EOFError, KeyboardInterrupt) as exc:
        raise SetupCancelled(130) from exc


def _require_yes(prompt: str, chinese: bool, *, default: bool) -> None:
    while True:
        answer = _answer(prompt + (" [Y/n] " if default else " [y/N] "))
        if answer in ("y", "yes", "是") or (not answer and default):
            return
        if answer in ("n", "no", "否", ""):
            raise SetupCancelled
        print("请输入 y 或 n。" if chinese else "Enter y or n.")


def choose_drafts(lang: str) -> list[str]:
    chinese = lang == "zh-CN"
    if chinese:
        print(
            "Lorevise · 为什么坚持显式启用？\n"
            "代码反映当前实现，历史决策记录当时的意图，可能已经过期。\n"
            "为避免开发者和 Agent 先入为主，建议先看实现和测试，再按需核对决策。\n"
            "不会安装 Git 钩子、修改 Agent 指令或在编辑前自动注入决策。"
        )
        _require_yes("是否继续初始化，按需使用 Lorevise？", chinese, default=True)
        print("是否准备 CI 接入草稿？仅生成本地文件，不会启用流水线。")
        print("  1 暂不接入   2 GitHub   3 GitLab   4 两者都生成   0 取消初始化")
    else:
        print(
            "Lorevise · Why opt in?\n"
            "Code shows the current implementation. Decisions record intent and may be outdated.\n"
            "To avoid biasing developers and agents, inspect code and tests before consulting notes.\n"
            "Setup installs no Git hooks, edits no agent instructions and injects no context."
        )
        _require_yes("Continue with on-demand use of Lorevise?", chinese, default=True)
        print("Prepare local CI drafts? No pipeline will be enabled.")
        print("  1 Skip CI   2 GitHub   3 GitLab   4 Both   0 Cancel setup")
    options = {"1": [], "2": ["github"], "3": ["gitlab"], "4": ["github", "gitlab"]}
    while True:
        answer = _answer("请选择 [1] " if chinese else "Choose [1] ") or "1"
        if answer == "0":
            raise SetupCancelled
        if answer in options:
            return options[answer]
        print("请输入 0 到 4。" if chinese else "Enter a number from 0 to 4.")


def confirm_setup(lang: str, root: Path, config: str, pending: list[str]) -> None:
    chinese = lang == "zh-CN"
    print(f"\n{'项目目录' if chinese else 'Project'}: {str(root)!r}")
    print(f"{'配置' if chinese else 'Configuration'} · {DEFAULT_CONFIG}")
    print(config.rstrip())
    print("将创建以下文件：" if chinese else "Files to create:")
    for path in pending:
        print(f"  {path}")
    print(
        "看板包含决策内容，请保留在本地。不会覆盖现有文件、提交改动或启用 CI。"
        if chinese
        else "Keep the board private: it contains decision text. No overwrites, commits or CI changes."
    )
    _require_yes("确认写入？" if chinese else "Write these files?", chinese, default=False)


def render_setup(lang: str, result: dict[str, Any]) -> str:
    chinese = lang == "zh-CN"
    diagnosis = result["diagnosis"]
    preview = result["preview"]
    board = result["board"]
    config = result["config"]
    if chinese:
        lines = [
            f"决策：{diagnosis['decisions']} 条 · 目标：{', '.join(diagnosis['targets'])}",
            "仅检查关联关系，未运行测试，不代表行为已验证。",
        ]
        for item in diagnosis["findings"]:
            if item["code"] == "empty":
                lines.append("提示：还没有决策记录。")
            else:
                lines.append(
                    f"{item['severity']} {item['decision']} {item['target']} "
                    f"{item['code']}: {item['detail']}"
                )
    else:
        lines = [render_diagnosis(diagnosis)]
    if not board:
        lines.append(
            "请先解决诊断错误，未写入任何文件。"
            if chinese
            else "Resolve the errors before setup. Nothing written."
        )
        return "\n".join(lines)
    if result["create"]:
        created = "已创建：" if chinese else "Created: "
        planned = "将创建：" if chinese else "Would create: "
        lines.append((planned if preview else created) + ", ".join(result["create"]))
    else:
        lines.append("已初始化，无需更改。" if chinese else "Already set up. No changes.")
    lines.append(
        f"配置：{config} · 本地看板：{board}"
        if chinese
        else f"Config: {config} · Local board: {board}"
    )
    if not diagnosis["decisions"]:
        lines.append(
            "启用严格检查前，请先用 lorevise new 记录真实提案。用法：lorevise new --help"
            if chinese
            else "Record a real proposal with 'lorevise new --help' before strict checks."
        )
    refresh = f"lorevise board --lang {lang} --force"
    lines.append(
        f"在项目根目录刷新看板：{refresh}"
        if chinese
        else f"To refresh from the project root: {refresh}"
    )
    drafts = result.get("ci", {})
    if drafts:
        lines.append(
            "未改动流水线。请先评审草稿并设置 LOREVISE_WHEEL_URL。"
            if chinese
            else "No pipeline changed. Review drafts and set LOREVISE_WHEEL_URL first."
        )
        manual = "人工合并，不要覆盖" if chinese else "manual, never overwrite"
        for provider, item in drafts.items():
            lines.append(f"{item['draft']} -> {item['destination']} ({manual})")
            if provider == "gitlab":
                lines.append(
                    "在 .gitlab-ci.yml 的 include 列表中追加 '- local: /ci/lorevise.yml'。"
                    if chinese
                    else "Add '- local: /ci/lorevise.yml' to the .gitlab-ci.yml include list."
                )
            if preview:
                lines.append(item["yaml"].rstrip())
    return "\n".join(lines)
