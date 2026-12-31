"""Replayable terminal choices. No choice grants ongoing access or changes a pipeline."""

from collections.abc import Collection
from pathlib import Path
from typing import Any

from .adoption import CI_DESTINATIONS, REVIEW_SKILLS, render_diagnosis
from .workspace import DEFAULT_CONFIG

USAGE_MODES = {"1": "local", "2": "on-demand", "3": "proactive"}


class SetupCancelled(Exception):
    def __init__(self, code: int = 1):
        self.code = code


def _answer(prompt: str) -> str:
    try:
        return input(prompt).strip().casefold()
    except (EOFError, KeyboardInterrupt) as exc:
        raise SetupCancelled(130) from exc


def _choice(chinese: bool, options: Collection[str]) -> str:
    while True:
        answer = _answer("请选择 [1] " if chinese else "Choose [1] ") or "1"
        if answer in ("0", "n", "no", "否"):
            raise SetupCancelled
        if answer in options:
            return answer
        print("请选择菜单中的选项。" if chinese else "Choose a listed option.")


def choose_setup(lang: str) -> tuple[str, list[str]]:
    chinese = lang == "zh-CN"
    if chinese:
        print(
            "Lorevise · 为什么坚持显式启用？\n"
            "代码反映当前实现，历史决策记录当时的意图，可能已经过期。\n"
            "为避免开发者和 Agent 先入为主，先看实现和测试，再核对决策。\n\n"
            "  1 仅本地看板 (默认)\n"
            "  2 本地看板 + 按需决策审查：仅在请求时查询决策。\n"
            "  3 本地看板 + 主动决策审查 (实验性)：修改前查询，设计时对比策略，实施后复核。\n"
            "  0 暂不接入\n\n"
            "2、3 生成本地 Skill，需明确交给 Agent 使用。发现新策略时提示 ADR，等待确认。\n"
            "提交前的决策审查和严格检查均为手动。"
            "不会安装 Git 钩子、改写现有 Agent 指令或自动注入决策。"
        )
    else:
        print(
            "Lorevise · Why opt in?\n"
            "Code shows the current implementation. Decisions record intent and may be outdated.\n"
            "Inspect code and tests before consulting notes.\n\n"
            "  1 Local board (default)\n"
            "  2 Local board + on-demand decision review: look up decisions only on request.\n"
            "  3 Local board + proactive decision review (experimental): compare before and after edits.\n"
            "  0 Cancel\n\n"
            "2 and 3 prepare a local skill for explicit agent use. Both flag new policy and ask\n"
            "for confirmation before acting. Both pre-commit checks are manual.\n"
            "Setup installs no Git hooks, edits no agent instructions and injects no context."
        )
    usage = _choice(chinese, (*USAGE_MODES, "y", "yes", "是"))
    if chinese:
        print("是否准备 CI 接入草稿？仅生成本地文件，不会启用流水线。")
        print("  1 暂不接入   2 GitHub   3 GitLab   4 两者都生成   0 取消初始化")
    else:
        print("Prepare local CI drafts? No pipeline will be enabled.")
        print("  1 Skip CI   2 GitHub   3 GitLab   4 Both   0 Cancel setup")
    options = {"1": [], "2": ["github"], "3": ["gitlab"], "4": ["github", "gitlab"]}
    return USAGE_MODES.get(usage, "local"), options[_choice(chinese, options)]


def confirm_setup(lang: str, root: Path, config: str | None, pending: list[str]) -> None:
    chinese = lang == "zh-CN"
    print(f"\n{'项目目录' if chinese else 'Project'}: {str(root)!r}")
    print(f"{'配置' if chinese else 'Configuration'} · {DEFAULT_CONFIG}")
    if config is None:
        print("复用已有配置，不会修改。" if chinese else "Reuse existing config unchanged.")
    else:
        print(config.rstrip())
    if not pending:
        return
    print("将创建以下文件：" if chinese else "Files to create:")
    for path in pending:
        print(f"  {path}")
    print(
        "看板包含决策内容，请保留在本地。不会覆盖现有文件、提交改动或启用 CI。"
        if chinese
        else "Keep the board private: it contains decision text. No overwrites, commits or CI changes."
    )
    while True:
        answer = _answer("确认写入？ [y/N] " if chinese else "Write these files? [y/N] ")
        if answer in ("y", "yes", "是"):
            return
        if answer in ("n", "no", "否", ""):
            raise SetupCancelled
        print("请输入 y 或 n。" if chinese else "Enter y or n.")


def onboarding_status(
    configured: bool, skipped: list[str], usage_mode: str, *, blocked: bool
) -> dict[str, Any]:
    return {
        "mode": "non-interactive" if skipped else "guided",
        "usage_mode": usage_mode,
        "project_configured": configured,
        "skipped_reasons": skipped,
        "available_choices": [
            *(f"{name}-review" for name in REVIEW_SKILLS),
            *(f"{name}-ci-draft" for name in CI_DESTINATIONS),
        ],
        "requires_user_confirmation": bool(skipped),
        "blocked": blocked,
    }


def render_workflow(chinese: bool, workflow: dict[str, Any]) -> list[str]:
    skill = workflow["skill"]
    if workflow["experimental"]:
        summary = (
            "主动决策审查 (实验性)：先独立查看代码和测试，再按路径核对决策。\n"
            "修改前：lorevise review --paths PATH ... --agent --json，比较新旧策略、影响范围与跨端差异。\n"
            "实现后：维护源码和测试关联，用 lorevise review --agent --json 复核工作区并报告验证缺口。"
            if chinese
            else "Proactive review (experimental): assess code and tests first.\n"
            "Before edits: lorevise review --paths PATH ... --agent --json. Compare policy, impact and targets.\n"
            "After edits: maintain links, run lorevise review --agent --json on the working tree "
            "and report evidence gaps."
        )
    else:
        summary = (
            "按需决策审查：先独立检查代码和测试，仅按需运行 lorevise review 核对变更。"
            if chinese
            else "On-demand review: inspect code and tests first. Run lorevise review only on request."
        )
    lines = [
        summary,
        "发现重要策略新增或变更时，提示新增或替代 ADR，等待负责人确认后再实施相关改动。"
        if chinese
        else "For new or changed policy, suggest a new or replacement ADR and wait for owner confirmation.",
        f"未启用 Agent。核对文件后可对 Agent 说：本次任务请按 {skill} 执行。"
        if chinese
        else f"No agent activated. After inspection, ask your agent: Follow {skill} for this task.",
        "提交前仅手动，未执行，不阻断提交：lorevise review --staged · lorevise check --strict"
        if chinese
        else "Manual only before commit (not run, non-blocking): lorevise review --staged · lorevise check --strict",
    ]
    if "markdown" in workflow:
        lines.append(workflow["markdown"].rstrip())
    return lines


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
    skipped = result["onboarding"]["skipped_reasons"]
    if skipped:
        labels = {
            "existing-config": "已有配置" if chinese else "existing configuration",
            "non-tty": "非交互终端" if chinese else "redirected input or output",
        }
        reasons = ", ".join(labels.get(reason, f"--{reason}") for reason in skipped)
        command = f"lorevise setup --guided --lang {lang}"
        lines.insert(
            0,
            f"已跳过向导：{reasons}。如需重新选择，在项目根目录保留项目参数运行：{command}"
            if chinese
            else f"Guide skipped ({reasons}). Revisit from the project root in a terminal "
            f"with the same project options: {command}",
        )
    if preview:
        lines.insert(0, "仅预览，不写入文件。" if chinese else "Preview only. Nothing written.")
    if not board:
        lines.append(
            "请核对报错的决策及关联路径，修复后用原参数重试。未写入任何文件。"
            if chinese
            else "Check the listed decisions and paths, fix the errors and retry. Nothing written."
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
    if "workflow" in result:
        lines.extend(render_workflow(chinese, result["workflow"]))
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
