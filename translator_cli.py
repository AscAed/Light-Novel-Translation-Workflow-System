"""Unified local command entry for the translation workflow."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, TextIO

from api_pool_store import default_profile_path

try:
    from prompt_toolkit.shortcuts import PromptSession, choice
except ImportError:
    PromptSession = None
    choice = None


REPO_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Command:
    name: str
    label: str
    description: str
    menu_value: str


COMMANDS = (
    Command("api", "配置 API 池", "运行现有 API 配置向导。", "api"),
    Command("project", "设置本次会话项目", "输入本次会话使用的共享路径。", "project"),
    Command("project-clear", "清除会话项目", "清除当前进程内的项目路径。", "project-clear"),
    Command("status", "查看本地配置状态", "只检查保存配置是否存在，不读取配置内容。", "status"),
    Command(
        "source-check",
        "校验来源清单",
        "只读核对来源清单列出的文件哈希。",
        "source-check",
    ),
    Command(
        "editions-check",
        "校验 AI/人读来源版",
        "只读核对原文归档及 AI/人读清洗版。",
        "editions-check",
    ),
    Command(
        "translation-plan",
        "预览翻译计划",
        "本地只读核验 AI 来源并预览话目映射。",
        "translation-plan",
    ),
    Command(
        "translation-plan-save",
        "保存翻译计划",
        "核验 AI 来源并排他新建计划 JSON。",
        "translation-plan-save",
    ),
    Command(
        "translation-review-template",
        "生成计划审核模板",
        "核验人读版映射并排他新建待审模板。",
        "translation-review-template",
    ),
    Command(
        "translation-plan-approve",
        "审批翻译计划",
        "检查话目映射并按计划摘要排他新建回执。",
        "translation-plan-approve",
    ),
    Command(
        "translation-review-prepare",
        "准备译文审核表",
        "为一话的当前 run 候选创建或核对待审 checklist。",
        "translation-review-prepare",
    ),
    Command(
        "translation-review-record",
        "记录人工审核结论",
        "按显式 policy 和候选摘要追加单话质量结论。",
        "translation-review-record",
    ),
    Command(
        "translation-review-finalize",
        "完成译文审核",
        "核对八项发布检查并创建不可变批准回执。",
        "translation-review-finalize",
    ),
    Command(
        "translation-publish",
        "发布已审核译文",
        "按当前审核回执发布一话候选，不覆盖冲突内容。",
        "translation-publish",
    ),
    Command(
        "knowledge-plan",
        "预检全书知识预算",
        "本地核验 AI bundle、tokenizer 和全书调用预算。",
        "knowledge-plan",
    ),
    Command(
        "knowledge-generate",
        "生成全书知识候选",
        "先执行只读预算预检，再单独确认 Provider 调用。",
        "knowledge-generate",
    ),
    Command(
        "knowledge-review-plan",
        "预检知识候选审核预算",
        "只读核验全书知识候选并计算审核批次预算。",
        "knowledge-review-plan",
    ),
    Command(
        "knowledge-review",
        "审核全书知识候选",
        "先只读预检，再单独确认 Provider 证据审核。",
        "knowledge-review",
    ),
    Command(
        "knowledge-check",
        "校验知识来源版本",
        "只读核对知识草稿与当前 verified bundle 的来源版本。",
        "knowledge-check",
    ),
    Command(
        "tm-check",
        "校验 TM 来源版本",
        "只读核对翻译记忆中的原译对与当前 AI 来源版本。",
        "tm-check",
    ),
    Command("help", "查看帮助", "显示已接入的命令。", "help"),
    Command("menu", "返回主菜单", "重新显示主菜单。", "menu"),
    Command("quit", "退出", "结束统一入口。", "quit"),
)
COMMAND_BY_NAME = {command.name: command for command in COMMANDS}
MENU_OPTIONS = tuple(
    (command.menu_value, command.label)
    for command in COMMANDS
    if command.menu_value != "menu"
) + (("command", "输入 / 命令"),)


def parse_command(text: str) -> str | None:
    value = text.strip()
    if not value:
        return None
    if not value.startswith("/") or len(value.split()) != 1:
        raise ValueError("请输入一个命令，例如 /api 或 /help。")
    name = value[1:].casefold()
    if name not in COMMAND_BY_NAME:
        raise ValueError(f"未知命令：{value}")
    return name


def _print_help(output: TextIO) -> None:
    print("可用命令：", file=output)
    name_width = max(len(command.name) for command in COMMANDS)
    for command in COMMANDS:
        print(f"  /{command.name:<{name_width}} {command.description}", file=output)
    print("方向键选择菜单项，Enter 确认；也可选择“输入 / 命令”。", file=output)


def _print_status(output: TextIO) -> None:
    try:
        configured = default_profile_path().is_file()
    except (OSError, ValueError):
        configured = False
    if configured:
        print("已保存 API 配置；本检查未读取配置内容，服务连通性仍未验证。", file=output)
    else:
        print("未发现已保存 API 配置；服务连通性未检查。", file=output)


def _run_api_setup(
    process_runner: Callable[..., subprocess.CompletedProcess],
    output: TextIO,
) -> None:
    script = REPO_ROOT / "scripts" / "configure_api_pool.py"
    if not script.is_file():
        print("API 配置向导不存在。", file=output)
        return
    try:
        result = process_runner(
            [sys.executable, str(script)],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except KeyboardInterrupt:
        print("API 向导已中断；已完成的配置写入可能仍然保留。", file=output)
        return
    if result.returncode:
        print(f"API 配置向导退出码：{result.returncode}", file=output)


def _run_confirmed_read_only_script(
    script_name: str,
    arguments: list[str],
    summary: str,
    failure_label: str,
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    script = REPO_ROOT / "scripts" / script_name
    if not script.is_file():
        print(f"校验器不存在：{script_name}", file=output)
        return

    print(summary, file=output)
    try:
        confirmation = input_fn("开始校验？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消校验。", file=output)
        return
    if confirmation != "yes":
        print("已取消校验。", file=output)
        return

    try:
        result = process_runner(
            [sys.executable, str(script), *arguments],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except KeyboardInterrupt:
        print(f"{failure_label}已中断；该操作不修改文件。", file=output)
        return
    if result.returncode:
        print(f"{failure_label}未通过（退出码：{result.returncode}）。", file=output)


def _run_confirmed_create_only_script(
    script_name: str,
    arguments: list[str],
    summary: str,
    failure_label: str,
    output_path: str,
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> bool:
    script = REPO_ROOT / "scripts" / script_name
    if not script.is_file():
        print(f"工具不存在：{script_name}", file=output)
        return False
    if not output_path.strip():
        print("输出路径为空，已取消。", file=output)
        return False

    candidate = Path(output_path)
    if not candidate.is_absolute():
        candidate = REPO_ROOT / candidate
    try:
        target = candidate.resolve(strict=False)
    except (OSError, RuntimeError, ValueError):
        print("无法安全解析输出路径，已取消。", file=output)
        return False
    if (
        candidate.exists()
        or candidate.is_symlink()
        or target.exists()
        or target.is_symlink()
    ):
        print(f"目标已存在，拒绝启动以避免覆盖：{target}", file=output)
        return False

    print(f"{summary}\n输出：{target}", file=output)
    try:
        confirmation = input_fn("确认执行并新建此文件？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消；尚未启动写入工具。", file=output)
        return False
    if confirmation != "yes":
        print("已取消；尚未启动写入工具。", file=output)
        return False

    try:
        result = process_runner(
            [sys.executable, str(script), *arguments],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            f"{failure_label}未完成；请先检查目标路径是否已生成，再决定后续操作：{target}",
            file=output,
        )
        return False
    if result.returncode:
        print(
            f"{failure_label}未通过（退出码：{result.returncode}）；"
            f"请先检查目标路径是否已生成：{target}",
            file=output,
        )
        return False
    return True


def _run_source_manifest_check(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        root = _prompt_path(
            input_fn,
            "来源数据根目录",
            _project_default(project_context, "source_root"),
        )
        if not root:
            print("已取消来源清单校验。", file=output)
            return
        manifest = _prompt_path(
            input_fn,
            "清单相对路径",
            _project_default(
                project_context,
                "manifest",
                "source_manifest.json",
            ),
        )
    except KeyboardInterrupt:
        print("已取消来源清单校验。", file=output)
        return

    _run_confirmed_read_only_script(
        "validate_source_manifest.py",
        ["--root", root, "--manifest", manifest],
        f"将只读核对 {root} 下由 {manifest} 列出的文件哈希；不扫描目录、不联网、不写文件。",
        "来源清单校验",
        process_runner,
        input_fn,
        output,
    )


def _run_source_editions_check(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消来源版本校验。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "原始 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(
                project_context,
                "manifest",
                "source_manifest.json",
            ),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        human_root = _prompt_path(
            input_fn,
            "人读版目录",
            _project_default(project_context, "human_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        human_index = _text_with_default(
            input_fn,
            "人读版索引相对路径",
            "SOURCE_MAP.json",
        )
        ai_index = _text_with_default(
            input_fn,
            "AI 版索引相对路径",
            "catalog.json",
        )
        if not all((catalog, human_root, ai_root)):
            print("必填路径为空，已取消来源版本校验。", file=output)
            return
    except KeyboardInterrupt:
        print("已取消来源版本校验。", file=output)
        return

    _run_confirmed_read_only_script(
        "validate_source_editions.py",
        [
            "--source-root",
            source_root,
            "--catalog",
            catalog,
            "--manifest",
            manifest,
            "--edition-manifest",
            edition_manifest,
            "--human-root",
            human_root,
            "--ai-root",
            ai_root,
            "--human-index",
            human_index,
            "--ai-index",
            ai_index,
        ],
        (
            "将只读验证原文归档、catalog、人读版和 AI 版的当前来源及哈希；"
            "最多读取 128 MiB 原文，不联网、不写文件。"
            f"\n归档：{source_root}\ncatalog：{catalog}"
            f"\n人读版：{human_root}\nAI 版：{ai_root}"
            f"\n来源 manifests：{manifest} / {edition_manifest}"
            f"\n双版本索引：{human_index} / {ai_index}"
        ),
        "来源版本校验",
        process_runner,
        input_fn,
        output,
    )


def _run_translation_plan(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
    *,
    save: bool = False,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消翻译计划预览。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "现有 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        translation_root = _prompt_path(
            input_fn,
            "现有译文根目录",
            _project_default(project_context, "translation_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(
                project_context,
                "manifest",
                "source_manifest.json",
            ),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        plan_output = (
            _prompt_path(input_fn, "新计划 JSON 输出路径")
            if save
            else None
        )
        if not all((catalog, translation_root, ai_root)):
            action = "保存" if save else "预览"
            print(f"必填路径为空，已取消翻译计划{action}。", file=output)
            return
        if save and not plan_output:
            print("计划输出路径为空，已取消保存。", file=output)
            return
    except KeyboardInterrupt:
        print(
            "已取消翻译计划保存。" if save else "已取消翻译计划预览。",
            file=output,
        )
        return

    arguments = [
        "--source-root",
        source_root,
        "--catalog",
        catalog,
        "--translation-root",
        translation_root,
        "--source-edition",
        "ai",
        "--ai-edition-root",
        ai_root,
        "--manifest",
        manifest,
        "--edition-manifest",
        edition_manifest,
        "--plan-only",
    ]
    if save:
        arguments.extend(["--plan-output", plan_output])
        summary = (
            "将本地核验当前来源 manifest、catalog 和 AI edition 索引/文件哈希，"
            "并排他新建一份不含来源正文的计划 JSON。该计划动作不读取项目配置/凭据、"
            "不联网、不调用 Provider；输出目录可能自动创建，计划须存放在当前来源根目录之外。"
            f"\n归档：{source_root}\ncatalog：{catalog}\n译文：{translation_root}"
            f"\nAI 版：{ai_root}\n来源 manifest：{manifest}"
            f"\nedition manifest：{edition_manifest}"
        )
        created = _run_confirmed_create_only_script(
            "run_kakuyomu_workflow.py",
            arguments,
            summary,
            "翻译计划保存",
            plan_output,
            process_runner,
            input_fn,
            output,
        )
        if created and project_context is not None:
            project_context["translation_plan"] = plan_output
            print("已将计划路径保存在当前会话上下文。", file=output)
        return

    summary = (
        "将只读核验当前来源 manifest、catalog 和 AI edition 索引/文件哈希，"
        "并输出话目映射及目标文件存在状态；不读取项目配置/凭据、不联网、不调用 Provider、不写计划文件，"
        "不输出来源正文。"
        f"\n归档：{source_root}\ncatalog：{catalog}\n译文：{translation_root}"
        f"\nAI 版：{ai_root}\n来源 manifest：{manifest}"
        f"\nedition manifest：{edition_manifest}"
    )
    _run_confirmed_read_only_script(
        "run_kakuyomu_workflow.py",
        arguments,
        summary,
        "翻译计划预览",
        process_runner,
        input_fn,
        output,
    )


def _run_translation_review_template(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        plan = _prompt_path(
            input_fn,
            "已保存的翻译计划 JSON 路径",
            _project_default(project_context, "translation_plan"),
        )
        human_index = _prompt_path(
            input_fn,
            "当前人读版 SOURCE_MAP.json 路径",
            _project_default(project_context, "human_index"),
        )
        review_output = _prompt_path(input_fn, "新审核模板 JSON 输出路径")
    except KeyboardInterrupt:
        print("已取消计划审核模板生成。", file=output)
        return
    if not all((plan, human_index, review_output)):
        print("必填路径为空，已取消计划审核模板生成。", file=output)
        return

    arguments = [
        "--plan",
        plan,
        "--human-index",
        human_index,
        "--output",
        review_output,
    ]
    summary = (
        "将本地读取计划、人读版索引及其索引文件，以核对话目映射和来源版本；"
        "模板只含映射/审核元数据，所有人工决定初始为 pending，不含章节正文。"
        "不读取项目配置/凭据、不联网、不调用 Provider；输出目录可能自动创建，"
        "输出路径必须在计划绑定的来源根目录之外。"
        f"\n计划：{plan}\n人读版索引：{human_index}"
    )
    created = _run_confirmed_create_only_script(
        "prepare_translation_plan_review.py",
        arguments,
        summary,
        "计划审核模板生成",
        review_output,
        process_runner,
        input_fn,
        output,
    )
    if created and project_context is not None:
        project_context["translation_review"] = review_output
        project_context["human_index"] = human_index
        print("已将审核模板及人读版索引路径保存在当前会话上下文。", file=output)


def _run_translation_plan_approval(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        plan = _prompt_path(
            input_fn,
            "已保存的翻译计划 JSON 路径",
            _project_default(project_context, "translation_plan"),
        )
        review = _prompt_path(
            input_fn,
            "已完成的人读映射审核模板路径",
            _project_default(project_context, "translation_review"),
        )
        human_index = _prompt_path(
            input_fn,
            "当前人读版 SOURCE_MAP.json 路径",
            _project_default(project_context, "human_index"),
        )
        reviewer = input_fn(
            "审核者标签（作为填写者声明记录，不认证身份）> "
        ).strip()
        receipt = _prompt_path(input_fn, "新审批回执 JSON 输出路径")
    except KeyboardInterrupt:
        print("已取消翻译计划审批。", file=output)
        return
    if not all((plan, review, human_index, reviewer, receipt)):
        print("必填项为空，已取消翻译计划审批。", file=output)
        return

    arguments = [
        "--plan",
        plan,
        "--review",
        review,
        "--human-index",
        human_index,
        "--receipt",
        receipt,
        "--reviewer",
        reviewer,
    ]
    summary = (
        "将本地验证已完成的映射审核模板并展示计划映射；子命令随后要求输入完整计划 SHA-256 "
        "才会排他新建回执。审核者标签是未经身份认证的填写者声明。"
        "不读取项目配置/凭据、不联网、不调用 Provider；回执必须存放在计划绑定的来源根目录之外。"
        f"\n计划：{plan}\n审核模板：{review}\n人读版索引：{human_index}"
        f"\n审核者标签：{reviewer}"
    )
    created = _run_confirmed_create_only_script(
        "approve_translation_plan.py",
        arguments,
        summary,
        "翻译计划审批",
        receipt,
        process_runner,
        input_fn,
        output,
    )
    if created and project_context is not None:
        project_context["approval_receipt"] = receipt
        print("已将回执路径保存在当前会话上下文。", file=output)


def _run_translation_review_prepare(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        run_directory = _prompt_path(
            input_fn,
            "包含 run.json 的翻译运行目录",
            _project_default(project_context, "translation_run"),
        )
        episode_id = input_fn("单话 episode ID（留空取消）> ").strip()
    except KeyboardInterrupt:
        print("已取消译文审核表准备。", file=output)
        return
    if not run_directory or not episode_id:
        print("必填项为空，已取消译文审核表准备。", file=output)
        return

    script = REPO_ROOT / "scripts" / "prepare_translation_review.py"
    if not script.is_file():
        print("工具不存在：prepare_translation_review.py", file=output)
        return

    arguments = [
        "--run-directory",
        run_directory,
        "--episode-id",
        episode_id,
    ]
    print(
        "将本地核验当前 run、来源和单话候选，在 run 的 Reviews/ 下创建待审 checklist；"
        "所有决定保持 pending。若已存在完全相同的模板则复用，内容不同的现存文件会被拒绝。"
        "不读取项目配置/凭据、不联网、不调用 Provider；输入文本只在本地用于版本与摘要核验，"
        "不由统一 CLI 输出。"
        f"\n运行目录：{run_directory}\n话目 ID：{episode_id}",
        file=output,
    )
    try:
        confirmation = input_fn("确认准备此话审核表？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消；尚未启动审核表工具。", file=output)
        return
    if confirmation != "yes":
        print("已取消；尚未启动审核表工具。", file=output)
        return

    try:
        result = process_runner(
            [
                sys.executable,
                str(script),
                *arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "译文审核表准备状态不确定；请检查该运行目录的 Reviews/ 后再重试。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"译文审核表准备未通过（退出码：{result.returncode}）；"
            "请检查该运行目录的 Reviews/ 后再重试。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["translation_run"] = run_directory
        run_path = Path(run_directory)
        if not run_path.is_absolute():
            run_path = REPO_ROOT / run_path
        project_context["draft_review"] = str(
            (run_path / "Reviews" / f"{episode_id}.json").resolve(strict=False)
        )
    print("译文审核表已生成或核对完成；审核决定仍为 pending。", file=output)


def _run_translation_review_finalize(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    checks = (
        "fidelity",
        "completeness",
        "terminology",
        "character_voice",
        "continuity",
        "readability",
        "format",
        "sensitive_content",
    )
    try:
        run_directory = _prompt_path(
            input_fn,
            "包含 run.json 的翻译运行目录",
            _project_default(project_context, "translation_run"),
        )
        episode_id = input_fn("单话 episode ID（留空取消）> ").strip()
        reviewer = input_fn("独立审核者标签（未经身份认证）> ").strip()
        reviewed_at_utc = input_fn("审核时间（UTC ISO 8601）> ").strip()
        independence = input_fn(
            "确认审核者未参与该候选的生成或返工？输入 yes 确认 > "
        ).strip().casefold()
        if independence != "yes":
            print("未确认独立审核；未创建批准回执。", file=output)
            return

        verdicts: dict[str, str] = {}
        for check in checks:
            verdict = input_fn(
                f"{check} 发布检查（pass/fail/inconclusive）> "
            ).strip().casefold()
            if verdict not in {"pass", "fail", "inconclusive"}:
                print(f"{check} 结论无效；未创建批准回执。", file=output)
                return
            if verdict != "pass":
                print(
                    "审核清单含失败或未决项；未创建批准回执。"
                    "请先按现有决定链处理返工或人工升级。",
                    file=output,
                )
                return
            verdicts[check] = verdict
    except KeyboardInterrupt:
        print("已取消译文审核完成操作。", file=output)
        return

    if not all((run_directory, episode_id, reviewer, reviewed_at_utc)):
        print("必填项为空；未创建批准回执。", file=output)
        return
    if any(verdict != "pass" for verdict in verdicts.values()):
        print(
            "审核清单含失败或未决项；未创建批准回执。"
            "请先按现有决定链处理返工或人工升级。",
            file=output,
        )
        return
    try:
        parsed_timestamp = datetime.fromisoformat(
            reviewed_at_utc.replace("Z", "+00:00")
        )
    except ValueError:
        print("审核时间格式无效；未创建批准回执。", file=output)
        return
    if (
        parsed_timestamp.tzinfo is None
        or parsed_timestamp.utcoffset() != timezone.utc.utcoffset(parsed_timestamp)
    ):
        print("审核时间必须使用 UTC；未创建批准回执。", file=output)
        return

    script = REPO_ROOT / "scripts" / "finalize_translation_review.py"
    if not script.is_file():
        print("工具不存在：finalize_translation_review.py", file=output)
        return
    run_path = Path(run_directory)
    if not run_path.is_absolute():
        run_path = REPO_ROOT / run_path
    approval_name = f"{hashlib.sha256(episode_id.encode('utf-8')).hexdigest()}.json"
    review_path = (
        run_path / "ReviewApprovals" / approval_name
    ).resolve(strict=False)
    if review_path.exists():
        target_state = "目标已存在；只复用字节完全相同的回执"
    else:
        target_state = "目标当前不存在"
    checks_json = json.dumps(
        verdicts,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    arguments = [
        "--run-directory",
        run_directory,
        "--episode-id",
        episode_id,
        "--reviewer",
        reviewer,
        "--reviewed-at-utc",
        reviewed_at_utc,
        "--independence-confirmed",
        "--checks",
        checks_json,
    ]
    print(
        "将核对审核决策链与当前 checklist，并在全部八项通过后创建不可变批准回执。"
        "审核者标签未经身份认证；本操作不读取配置/凭据、不联网、不调用 Provider。"
        f"\n运行目录：{run_directory}\n话目 ID：{episode_id}"
        f"\n审核者：{reviewer}\n审核时间：{reviewed_at_utc}"
        f"\n检查项：{', '.join(checks)}\n批准回执：{review_path}\n{target_state}",
        file=output,
    )
    try:
        confirmation = input_fn("确认完成本话审核？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消；尚未启动审核完成工具。", file=output)
        return
    if confirmation != "yes":
        print("已取消；尚未启动审核完成工具。", file=output)
        return

    try:
        result = process_runner(
            [
                sys.executable,
                str(script),
                *arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "审核完成状态不确定；请检查 run 的 ReviewApprovals/ 后再重试。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"审核完成未通过（退出码：{result.returncode}）；"
            "请检查 ReviewApprovals/ 和 Reviews/ 的状态。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["translation_run"] = run_directory
        project_context["draft_review"] = str(review_path)
    print("审核批准回执已创建或核对完成，可交给发布器复验。", file=output)


def _run_translation_review_record(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    stages = ("fidelity", "fluency", "style")
    verdicts: dict[str, list[str]] = {}
    issue_codes: dict[str, list[str]] = {}
    try:
        run_directory = _prompt_path(
            input_fn,
            "包含 run.json 的翻译运行目录",
            _project_default(project_context, "translation_run"),
        )
        episode_id = input_fn("单话 episode ID（留空取消）> ").strip()
        policy_file = _prompt_path(
            input_fn,
            "schema v1 审核策略文件路径",
            _project_default(project_context, "review_policy"),
        )
        candidate_sha256 = input_fn(
            "已审核候选的 SHA-256（64 位小写十六进制）> "
        ).strip()
        reviewer = input_fn("审核者标签（未经身份认证）> ").strip()
        reviewed_at_utc = input_fn("审核时间（UTC ISO 8601）> ").strip()
        candidate_file = input_fn(
            "返工候选相对 run 的路径（初次审核留空）> "
        ).strip()
        budget_text = _text_with_default(
            input_fn,
            "最大返工次数（0 表示不自动返工）",
            "2",
        )
        for stage in stages:
            verdict = input_fn(
                f"{stage} 结论（pass/fail/inconclusive）> "
            ).strip().casefold()
            if verdict not in {"pass", "fail", "inconclusive"}:
                print(f"{stage} 结论无效，未启动审核记录工具。", file=output)
                return
            verdicts[stage] = [verdict]
            if verdict == "fail":
                codes = [
                    code.strip()
                    for code in input_fn(
                        f"{stage} 的 policy issue code（逗号分隔）> "
                    ).split(",")
                    if code.strip()
                ]
                if not codes or any(
                    not re.fullmatch(
                        r"[a-z][a-z0-9]*(?:_[a-z0-9]+){0,7}",
                        code,
                    )
                    for code in codes
                ):
                    print(
                        f"{stage} 必须提供有效 issue code；未启动审核记录工具。",
                        file=output,
                    )
                    return
                issue_codes[stage] = codes
            else:
                issue_codes[stage] = []
    except KeyboardInterrupt:
        print("已取消人工审核结论记录。", file=output)
        return

    try:
        max_rework_attempts = _nonnegative_integer(budget_text)
    except ValueError:
        print("最大返工次数必须是非负整数；未启动审核记录工具。", file=output)
        return
    if not all(
        (
            run_directory,
            episode_id,
            policy_file,
            candidate_sha256,
            reviewer,
            reviewed_at_utc,
        )
    ):
        print("必填项为空，已取消人工审核结论记录。", file=output)
        return
    if not re.fullmatch(r"[0-9a-f]{64}", candidate_sha256):
        print("候选摘要格式无效；未启动审核记录工具。", file=output)
        return

    stage_verdicts_json = json.dumps(
        verdicts,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    stage_issue_codes_json = json.dumps(
        {stage: issue_codes[stage] for stage in stages},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    arguments = [
        "--run-directory",
        run_directory,
        "--episode-id",
        episode_id,
        "--reviewer",
        reviewer,
        "--reviewed-at-utc",
        reviewed_at_utc,
        "--review-policy-file",
        policy_file,
        "--max-rework-attempts",
        str(max_rework_attempts),
        "--reviewed-candidate-sha256",
        candidate_sha256,
        "--stage-verdicts",
        stage_verdicts_json,
        "--stage-issue-codes",
        stage_issue_codes_json,
    ]
    if candidate_file:
        arguments.extend(("--candidate-file", candidate_file))

    script = REPO_ROOT / "scripts" / "record_translation_review_decision.py"
    if not script.is_file():
        print("工具不存在：record_translation_review_decision.py", file=output)
        return
    print(
        "将按你提供的 policy、候选摘要和人工阶段结论，在 run 内追加一条内容无关的审核决策；"
        "脚本会重验来源与候选哈希，并由现有状态机判定 passed/rework/needs_human。"
        "reviewer 是未认证声明；本操作不读取项目配置/凭据、不联网、不调用 Provider。"
        "\n阶段结论："
        + ", ".join(f"{stage}={verdicts[stage][0]}" for stage in stages)
        + f"\n运行目录：{run_directory}\n话目 ID：{episode_id}"
        + f"\n审核策略：{policy_file}\n审核者：{reviewer}"
        + f"\n候选 SHA-256：{candidate_sha256}",
        file=output,
    )
    try:
        confirmation = input_fn("确认追加此审核决策？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消；尚未启动审核记录工具。", file=output)
        return
    if confirmation != "yes":
        print("已取消；尚未启动审核记录工具。", file=output)
        return

    try:
        result = process_runner(
            [
                sys.executable,
                str(script),
                *arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "审核决策记录状态不确定；请检查该运行目录的 ReviewDecisions/ 与 ReviewPolicies/。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"审核决策记录未通过（退出码：{result.returncode}）；"
            "请检查该运行目录的 ReviewDecisions/ 与 ReviewPolicies/。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["translation_run"] = run_directory
        project_context["review_policy"] = policy_file
    print("人工审核决策已记录；具体状态由子命令报告。", file=output)


def _run_translation_publish(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        run_directory = _prompt_path(
            input_fn,
            "包含 run.json 的翻译运行目录",
            _project_default(project_context, "translation_run"),
        )
        episode_id = input_fn("单话 episode ID（留空取消）> ").strip()
        review_file = _prompt_path(
            input_fn,
            "已通过审核的 review JSON 路径",
            _project_default(project_context, "draft_review"),
        )
    except KeyboardInterrupt:
        print("已取消译文发布。", file=output)
        return
    if not all((run_directory, episode_id, review_file)):
        print("必填项为空，已取消译文发布。", file=output)
        return

    try:
        from translation_review import resolve_translation_publication_target

        target = resolve_translation_publication_target(run_directory, episode_id)
    except (OSError, UnicodeError, ValueError, RuntimeError, KeyError) as exc:
        print(
            f"无法安全解析发布目标（{type(exc).__name__}）；未启动发布工具。",
            file=output,
        )
        return

    script = REPO_ROOT / "scripts" / "publish_reviewed_translation.py"
    if not script.is_file():
        print("工具不存在：publish_reviewed_translation.py", file=output)
        return
    arguments = [
        "--run-directory",
        run_directory,
        "--episode-id",
        episode_id,
        "--review",
        review_file,
    ]
    target_state = (
        "目标当前已存在；底层发布器仅接受字节完全一致的既有译文"
        if target["output_exists"]
        else "目标当前不存在"
    )
    print(
        "将调用现有发布门禁，重验当前来源、候选与审核回执后，排他创建或核对译文、"
        "review snapshot、publication receipt，并更新 run 状态。冲突目标会失败关闭。"
        "目标解析只读了 run.json；本操作不读取项目配置/凭据、不联网、不调用 Provider。"
        f"\n话目 ID：{episode_id}\n发布目标：{target['output_path']}\n{target_state}"
        f"\n审核回执：{review_file}",
        file=output,
    )
    try:
        confirmation = input_fn("确认发布此话译文？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消；尚未启动发布工具。", file=output)
        return
    if confirmation != "yes":
        print("已取消；尚未启动发布工具。", file=output)
        return

    try:
        result = process_runner(
            [
                sys.executable,
                str(script),
                *arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "译文发布状态不确定；请检查发布目标以及 run 的 Published/ 后再重试。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"译文发布未通过（退出码：{result.returncode}）；"
            "请检查发布目标以及 run 的 Published/ 后再重试。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["translation_run"] = run_directory
        project_context["draft_review"] = review_file
    print("译文发布工具已完成；请核对其回执状态。", file=output)


def _nonnegative_integer(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError from exc
    if parsed < 0:
        raise ValueError
    return parsed


def _positive_integer(value: str, *, maximum: int | None = None) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValueError from exc
    if parsed < 1 or (maximum is not None and parsed > maximum):
        raise ValueError
    return parsed


def _text_with_default(
    input_fn: Callable[[str], str],
    prompt: str,
    default: str,
) -> str:
    return input_fn(f"{prompt} [{default}] > ").strip() or default


def _project_default(
    project_context: dict[str, str] | None,
    key: str,
    fallback: str | None = None,
) -> str | None:
    value = (project_context or {}).get(key)
    return value or fallback


def _is_reparse_point(path: Path) -> bool:
    is_junction = getattr(path, "is_junction", None)
    return path.is_symlink() or (callable(is_junction) and is_junction())


def _prompt_path(
    input_fn: Callable[[str], str],
    prompt: str,
    default: str | None = None,
) -> str:
    if default:
        return _text_with_default(input_fn, prompt, default)
    return input_fn(f"{prompt}（留空取消）> ").strip()


def _run_project_setup(
    project_context: dict[str, str],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    current = project_context.copy()
    try:
        values = {
            "source_root": _prompt_path(
                input_fn,
                "来源归档根目录",
                current.get("source_root"),
            ),
            "catalog": _prompt_path(
                input_fn,
                "当前 catalog 相对来源根目录路径",
                current.get("catalog"),
            ),
            "checkpoint": _prompt_path(
                input_fn,
                "完整 checkpoint 相对来源根目录路径",
                current.get("checkpoint"),
            ),
            "bundle_set": _prompt_path(
                input_fn,
                "verified bundle-set 相对来源根目录路径",
                current.get("bundle_set"),
            ),
            "manifest": _prompt_path(
                input_fn,
                "来源 manifest 相对路径",
                current.get("manifest", "source_manifest.json"),
            ),
            "edition_manifest": _prompt_path(
                input_fn,
                "双版本 manifest 相对路径",
                current.get("edition_manifest", "source_editions_manifest.json"),
            ),
            "human_root": _prompt_path(
                input_fn,
                "人读版目录",
                current.get("human_root"),
            ),
            "ai_root": _prompt_path(
                input_fn,
                "AI 版目录",
                current.get("ai_root"),
            ),
            "knowledge_root": _prompt_path(
                input_fn,
                "知识目录",
                current.get("knowledge_root"),
            ),
            "translation_root": _prompt_path(
                input_fn,
                "译文根目录",
                current.get("translation_root"),
            ),
            "translation_run": _prompt_path(
                input_fn,
                "当前翻译运行目录（包含 run.json，可选）",
                current.get("translation_run"),
            ),
            "review_policy": _prompt_path(
                input_fn,
                "人工审核策略文件路径（可选）",
                current.get("review_policy"),
            ),
            "draft_review": _prompt_path(
                input_fn,
                "当前译文审核回执 JSON 路径（可选）",
                current.get("draft_review"),
            ),
            "knowledge_provenance": _prompt_path(
                input_fn,
                "知识 provenance 文件路径",
                current.get("knowledge_provenance"),
            ),
            "tm_path": _prompt_path(
                input_fn,
                "translation_memory.json 路径",
                current.get("tm_path"),
            ),
            "human_index": _prompt_path(
                input_fn,
                "人读版 SOURCE_MAP.json 路径",
                current.get("human_index"),
            ),
            "translation_plan": _prompt_path(
                input_fn,
                "已保存的翻译计划 JSON 路径",
                current.get("translation_plan"),
            ),
            "translation_review": _prompt_path(
                input_fn,
                "已完成的计划审核模板路径",
                current.get("translation_review"),
            ),
            "approval_receipt": _prompt_path(
                input_fn,
                "已生成的审批回执 JSON 路径",
                current.get("approval_receipt"),
            ),
        }
    except KeyboardInterrupt:
        print("已取消会话项目设置。", file=output)
        return

    if not all(
        values[key]
        for key in (
            "source_root",
            "catalog",
            "manifest",
            "edition_manifest",
            "human_root",
            "ai_root",
            "translation_root",
        )
    ):
        print("必填路径为空，未更改会话项目。", file=output)
        return

    optional_paths = (
        "checkpoint",
        "bundle_set",
        "knowledge_root",
        "translation_run",
        "review_policy",
        "draft_review",
        "knowledge_provenance",
        "tm_path",
        "human_index",
        "translation_plan",
        "translation_review",
        "approval_receipt",
    )
    for key in optional_paths:
        if not values[key]:
            values.pop(key)
    print("会话项目路径（仅保存在当前进程内）：", file=output)
    for key, value in values.items():
        print(f"  {key}: {value}", file=output)
    try:
        confirmation = input_fn("应用这些路径？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消会话项目设置；原上下文未改变。", file=output)
        return
    if confirmation != "yes":
        print("已取消会话项目设置；原上下文未改变。", file=output)
        return
    project_context.clear()
    project_context.update(values)
    print("会话项目已设置；退出统一入口后自动丢弃。", file=output)


def _run_knowledge_plan(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消知识预算预检。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "原始 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        checkpoint = _prompt_path(
            input_fn,
            "当前完整 checkpoint 相对来源根目录路径",
            _project_default(project_context, "checkpoint"),
        )
        bundle_set = _prompt_path(
            input_fn,
            "已验证 bundle-set 相对来源根目录路径",
            _project_default(project_context, "bundle_set"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(
                project_context,
                "manifest",
                "source_manifest.json",
            ),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        human_root = _prompt_path(
            input_fn,
            "人读版目录",
            _project_default(project_context, "human_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        tokenizer_json = input_fn("匹配模型的 tokenizer.json 路径 > ").strip()
        model_id = input_fn("本次声明的模型 ID > ").strip()
        max_input_characters = _positive_integer(
            input_fn("最大输入字符数 > ").strip()
        )
        context_window_tokens = _positive_integer(
            input_fn("context window tokens > ").strip()
        )
        max_output_tokens = _positive_integer(
            input_fn("每次最大输出 tokens > ").strip()
        )
        safety_margin_tokens = _positive_integer(
            input_fn("安全余量 tokens > ").strip()
        )
        message_overhead_tokens = _positive_integer(
            input_fn("每请求消息开销 tokens > ").strip()
        )
        max_provider_calls = _positive_integer(
            input_fn("本次最大 Provider 调用数（1-100）> ").strip(),
            maximum=100,
        )
        if not all(
            (
                catalog,
                checkpoint,
                bundle_set,
                human_root,
                ai_root,
                tokenizer_json,
                model_id,
            )
        ):
            print("必填参数为空，已取消知识预算预检。", file=output)
            return
    except KeyboardInterrupt:
        print("已取消知识预算预检。", file=output)
        return
    except ValueError:
        print("预算参数必须是允许范围内的正整数；未启动预检。", file=output)
        return

    arguments = [
        "--source-root",
        source_root,
        "--catalog",
        catalog,
        "--checkpoint",
        checkpoint,
        "--bundle-set",
        bundle_set,
        "--manifest",
        manifest,
        "--edition-manifest",
        edition_manifest,
        "--human-root",
        human_root,
        "--ai-root",
        ai_root,
        "--tokenizer-json",
        tokenizer_json,
        "--model-id",
        model_id,
        "--max-input-characters",
        str(max_input_characters),
        "--context-window-tokens",
        str(context_window_tokens),
        "--max-output-tokens",
        str(max_output_tokens),
        "--safety-margin-tokens",
        str(safety_margin_tokens),
        "--message-overhead-tokens",
        str(message_overhead_tokens),
        "--max-provider-calls",
        str(max_provider_calls),
    ]
    summary = (
        "将本地读取并验证所选 AI bundle 和 tokenizer，计算分批 token/调用计划；"
        "不读取凭据、不联网、不写候选或其他文件、不输出原文。"
        f"\n模型仅按调用者声明：{model_id}；端点兼容性、模型匹配和费用仍未核验。"
        f"\n归档：{source_root}\ncatalog：{catalog}\ncheckpoint：{checkpoint}"
        f"\nbundle-set：{bundle_set}\nmanifests：{manifest} / {edition_manifest}"
        f"\n人读版：{human_root}\nAI 版：{ai_root}\ntokenizer：{tokenizer_json}"
        f"\n限制：characters={max_input_characters}, context={context_window_tokens}, "
        f"output={max_output_tokens}, safety={safety_margin_tokens}, "
        f"message_overhead={message_overhead_tokens}, calls={max_provider_calls}"
    )
    _run_confirmed_read_only_script(
        "plan_knowledge_extraction.py",
        arguments,
        summary,
        "知识预算预检",
        process_runner,
        input_fn,
        output,
    )


def _run_knowledge_generation(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        catalog = _prompt_path(
            input_fn,
            "原始 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        checkpoint = _prompt_path(
            input_fn,
            "当前完整 checkpoint 相对来源根目录路径",
            _project_default(project_context, "checkpoint"),
        )
        bundle_set = _prompt_path(
            input_fn,
            "已验证 bundle-set 相对来源根目录路径",
            _project_default(project_context, "bundle_set"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        human_root = _prompt_path(
            input_fn,
            "人读版目录",
            _project_default(project_context, "human_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        knowledge_root = _prompt_path(
            input_fn,
            "项目 Knowledge 目录",
            _project_default(project_context, "knowledge_root"),
        )
        project = input_fn("项目名（与 JSON 配置二选一）> ").strip()
        config_file = input_fn("JSON 配置文件路径（与项目名二选一）> ").strip()
        tokenizer_json = input_fn("匹配模型的 tokenizer.json 路径 > ").strip()
        model_id = input_fn("计划使用的实际请求模型 ID > ").strip()
        max_input_characters = _positive_integer(
            input_fn("最大输入字符数 > ").strip()
        )
        context_window_tokens = _positive_integer(
            input_fn("context window tokens > ").strip()
        )
        max_output_tokens = _positive_integer(
            input_fn("每次最大输出 tokens > ").strip()
        )
        safety_margin_tokens = _positive_integer(
            input_fn("安全余量 tokens > ").strip()
        )
        message_overhead_tokens = _positive_integer(
            input_fn("每请求消息开销 tokens > ").strip()
        )
        max_provider_calls = _positive_integer(
            _text_with_default(
                input_fn,
                "最大 Provider 调用数（1-100）",
                "100",
            ),
            maximum=100,
        )
        candidate_id = input_fn(
            "Knowledge/Candidates 下的运行 ID（可用于恢复）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消全书知识候选生成。", file=output)
        return
    except ValueError:
        print("预算参数必须是允许范围内的正整数；未启动预检。", file=output)
        return

    if not all(
        (
            source_root,
            catalog,
            checkpoint,
            bundle_set,
            manifest,
            edition_manifest,
            human_root,
            ai_root,
            knowledge_root,
            tokenizer_json,
            model_id,
            candidate_id,
        )
    ):
        print("必填路径为空，已取消全书知识候选生成。", file=output)
        return
    if bool(project) == bool(config_file):
        print("请只填写项目名或 JSON 配置文件其中一项。", file=output)
        return
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", candidate_id):
        print("运行 ID 格式无效；未启动预检。", file=output)
        return

    candidate_root = Path(knowledge_root) / "Candidates"
    requested_candidate_dir = candidate_root / candidate_id
    if (
        _is_reparse_point(Path(knowledge_root))
        or _is_reparse_point(candidate_root)
        or _is_reparse_point(requested_candidate_dir)
    ):
        print("候选运行目录不能通过符号链接或 junction 指向其他路径。", file=output)
        return
    candidate_dir = requested_candidate_dir.resolve(strict=False)
    if candidate_dir.parent != candidate_root.resolve(strict=False):
        print("候选运行目录必须是 Knowledge/Candidates 的直接子目录。", file=output)
        return

    plan_arguments = [
        "--source-root",
        source_root,
        "--catalog",
        catalog,
        "--checkpoint",
        checkpoint,
        "--bundle-set",
        bundle_set,
        "--manifest",
        manifest,
        "--edition-manifest",
        edition_manifest,
        "--human-root",
        human_root,
        "--ai-root",
        ai_root,
        "--tokenizer-json",
        tokenizer_json,
        "--model-id",
        model_id,
        "--max-input-characters",
        str(max_input_characters),
        "--context-window-tokens",
        str(context_window_tokens),
        "--max-output-tokens",
        str(max_output_tokens),
        "--safety-margin-tokens",
        str(safety_margin_tokens),
        "--message-overhead-tokens",
        str(message_overhead_tokens),
        "--max-provider-calls",
        str(max_provider_calls),
    ]
    print(
        "只读预检将核验当前 verified AI bundle 和 tokenizer，并计算请求预算；"
        "不读取凭据、不联网、不写文件，也不会输出来源正文。",
        file=output,
    )
    try:
        confirmation = input_fn("开始只读预检？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消；未读取项目来源。", file=output)
        return
    if confirmation != "yes":
        print("已取消；未读取项目来源。", file=output)
        return

    plan_script = REPO_ROOT / "scripts" / "plan_knowledge_extraction.py"
    try:
        plan_result = process_runner(
            [
                sys.executable,
                str(plan_script),
                *plan_arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print("知识预算预检未完成；未启动 Provider 调用。", file=output)
        return
    if plan_result.returncode:
        print(
            f"知识预算预检未通过（退出码：{plan_result.returncode}）；"
            "未启动 Provider 调用。",
            file=output,
        )
        return
    try:
        report = json.loads(plan_result.stdout)
        if (
            not isinstance(report, dict)
            or report.get("status") != "ready_for_extraction"
            or not isinstance(report.get("tokenizer_sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", report["tokenizer_sha256"])
            or not isinstance(report.get("book_bundle"), dict)
            or not isinstance(
                report["book_bundle"].get("ai_bundle_relative_path"),
                str,
            )
        ):
            raise ValueError
    except (TypeError, json.JSONDecodeError, ValueError):
        print("知识预算预检未返回有效报告；未启动 Provider 调用。", file=output)
        return

    print(
        "预检通过："
        f"{report['episode_count']} 话，{report['paragraph_count']} 段，"
        f"{report['extraction_batch_count']} 个抽取批次，至少 "
        f"{report['minimum_provider_calls']} 次、最多 "
        f"{report['max_provider_calls']} 次请求。"
        f"\n模型声明：{model_id}；tokenizer SHA-256：{report['tokenizer_sha256']}"
        f"\n候选目录：{candidate_dir}"
        "\n下一步会把日文来源文本与提取出的知识候选发送给所选 Provider，"
        "类别为 source_text 和 book_knowledge。端点、实际费用及 tokenizer/模型兼容性"
        "仍需项目配置与服务方核实；单次未知响应会留下 intent 并阻止自动重发。",
        file=output,
    )
    try:
        confirmation = input_fn(
            "确认调用 Provider 并创建或恢复此候选运行？输入 yes 确认 > "
        ).strip().casefold()
    except KeyboardInterrupt:
        print("已取消；Provider 未被调用。", file=output)
        return
    if confirmation != "yes":
        print("已取消；Provider 未被调用。", file=output)
        return

    execution_arguments = [
        "--full-book",
        "--max-input-characters",
        str(max_input_characters),
        "--tokenizer-json",
        tokenizer_json,
        "--context-window-tokens",
        str(context_window_tokens),
        "--max-output-tokens",
        str(max_output_tokens),
        "--safety-margin-tokens",
        str(safety_margin_tokens),
        "--message-overhead-tokens",
        str(message_overhead_tokens),
        "--max-provider-calls",
        str(max_provider_calls),
        "--catalog",
        catalog,
        "--checkpoint",
        checkpoint,
        "--bundle-set",
        bundle_set,
        "--book-bundle",
        report["book_bundle"]["ai_bundle_relative_path"],
        "--human-root",
        human_root,
        "--source-manifest",
        manifest,
        "--edition-manifest",
        edition_manifest,
        "--project" if project else "--config",
        project or config_file,
        "--candidate-dir",
        str(candidate_dir),
        "--expected-source-root",
        source_root,
        "--expected-ai-root",
        ai_root,
        "--expected-manifest",
        manifest,
        "--expected-model-id",
        model_id,
        "--expected-tokenizer-sha256",
        report["tokenizer_sha256"],
    ]
    try:
        result = process_runner(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "auto_extract_knowledge.py"),
                *execution_arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "知识候选执行未完成；请检查候选运行目录的 intent、checkpoint 和草稿后再恢复。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"知识候选执行未通过（退出码：{result.returncode}）；"
            "请检查候选运行目录的恢复状态。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["knowledge_provenance"] = str(
            candidate_dir / "KNOWLEDGE_PROVENANCE_draft.json"
        )
    print("知识候选草稿已生成；草稿仍需人工审核。", file=output)


def _run_knowledge_review_plan(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消知识候选审核预算预检。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "当前 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        checkpoint = _prompt_path(
            input_fn,
            "当前完整 checkpoint 相对来源根目录路径",
            _project_default(project_context, "checkpoint"),
        )
        bundle_set = _prompt_path(
            input_fn,
            "当前 verified bundle-set 相对来源根目录路径",
            _project_default(project_context, "bundle_set"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(
                project_context,
                "manifest",
                "source_manifest.json",
            ),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        human_root = _prompt_path(
            input_fn,
            "人读版目录",
            _project_default(project_context, "human_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        knowledge_root = _prompt_path(
            input_fn,
            "知识候选目录",
            _project_default(project_context, "knowledge_root"),
        )
        required_paths = (
            catalog,
            checkpoint,
            bundle_set,
            human_root,
            ai_root,
            knowledge_root,
        )
        if not all(required_paths):
            print("必填路径为空，已取消知识候选审核预检。", file=output)
            return
        tokenizer_json = input_fn("匹配模型的 tokenizer.json 路径 > ").strip()
        model_id = input_fn("本次声明的审核模型 ID > ").strip()
        context_window_tokens = _positive_integer(
            input_fn("context window tokens > ").strip()
        )
        max_output_tokens = _positive_integer(
            input_fn("每次最大输出 tokens > ").strip()
        )
        safety_margin_tokens = _positive_integer(
            input_fn("安全余量 tokens > ").strip()
        )
        message_overhead_tokens = _positive_integer(
            input_fn("每请求消息开销 tokens > ").strip()
        )
        max_provider_calls = _positive_integer(
            _text_with_default(
                input_fn,
                "最大 Provider 调用数（1-100）",
                "100",
            ),
            maximum=100,
        )
        if not tokenizer_json or not model_id:
            print("tokenizer 路径或模型 ID 为空，已取消知识候选审核预检。", file=output)
            return
    except KeyboardInterrupt:
        print("已取消知识候选审核预算预检。", file=output)
        return
    except ValueError:
        print("预算参数必须是允许范围内的正整数；未启动预检。", file=output)
        return

    arguments = [
        "--knowledge-root",
        knowledge_root,
        "--source-root",
        source_root,
        "--manifest",
        manifest,
        "--edition-manifest",
        edition_manifest,
        "--catalog",
        catalog,
        "--checkpoint",
        checkpoint,
        "--bundle-set",
        bundle_set,
        "--human-root",
        human_root,
        "--ai-root",
        ai_root,
        "--tokenizer-json",
        tokenizer_json,
        "--model-id",
        model_id,
        "--context-window-tokens",
        str(context_window_tokens),
        "--max-output-tokens",
        str(max_output_tokens),
        "--safety-margin-tokens",
        str(safety_margin_tokens),
        "--message-overhead-tokens",
        str(message_overhead_tokens),
        "--max-provider-calls",
        str(max_provider_calls),
    ]
    summary = (
        "将本地读取并验证当前完整 AI bundle、知识候选和 tokenizer，"
        "计算证据审核批次与 token 预算；不读取凭据、不联网、不写文件、"
        "不输出原文或候选证据段落。"
        f"\n模型仅按调用者声明：{model_id}；模型/tokenizer 匹配、"
        "endpoint 和费用均未核验。"
        f"\n归档：{source_root}\ncatalog：{catalog}\ncheckpoint：{checkpoint}"
        f"\nbundle-set：{bundle_set}\nmanifests：{manifest} / {edition_manifest}"
        f"\n人读版：{human_root}\nAI 版：{ai_root}"
        f"\n知识目录：{knowledge_root}\ntokenizer：{tokenizer_json}"
        f"\n限制：context={context_window_tokens}, output={max_output_tokens}, "
        f"safety={safety_margin_tokens}, message_overhead={message_overhead_tokens}, "
        f"calls={max_provider_calls}"
    )
    _run_confirmed_read_only_script(
        "review_knowledge_candidates.py",
        arguments,
        summary,
        "知识候选审核预算预检",
        process_runner,
        input_fn,
        output,
    )


def _run_knowledge_review(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        catalog = _prompt_path(
            input_fn,
            "当前 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        checkpoint = _prompt_path(
            input_fn,
            "当前完整 checkpoint 相对来源根目录路径",
            _project_default(project_context, "checkpoint"),
        )
        bundle_set = _prompt_path(
            input_fn,
            "当前 verified bundle-set 相对来源根目录路径",
            _project_default(project_context, "bundle_set"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        human_root = _prompt_path(
            input_fn,
            "人读版目录",
            _project_default(project_context, "human_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        knowledge_root = _prompt_path(
            input_fn,
            "Knowledge/Candidates 下的候选运行目录",
            _project_default(project_context, "knowledge_candidate_dir"),
        )
        project = input_fn("项目名（与 JSON 配置二选一）> ").strip()
        config_file = input_fn("JSON 配置文件路径（与项目名二选一）> ").strip()
        tokenizer_json = input_fn("匹配实际请求模型的 tokenizer.json 路径 > ").strip()
        model_id = input_fn("实际请求模型 ID > ").strip()
        context_window_tokens = _positive_integer(
            input_fn("context window tokens > ").strip()
        )
        max_output_tokens = _positive_integer(
            input_fn("每次最大输出 tokens > ").strip()
        )
        safety_margin_tokens = _positive_integer(
            input_fn("安全余量 tokens > ").strip()
        )
        message_overhead_tokens = _positive_integer(
            input_fn("每请求消息开销 tokens > ").strip()
        )
        max_provider_calls = _positive_integer(
            _text_with_default(
                input_fn,
                "最大 Provider 调用数（1-100）",
                "100",
            ),
            maximum=100,
        )
    except KeyboardInterrupt:
        print("已取消知识候选审核。", file=output)
        return
    except ValueError:
        print("预算参数必须是允许范围内的正整数；未启动预检。", file=output)
        return

    if not all(
        (
            source_root,
            catalog,
            checkpoint,
            bundle_set,
            human_root,
            ai_root,
            knowledge_root,
            tokenizer_json,
            model_id,
        )
    ):
        print("必填路径为空，已取消知识候选审核。", file=output)
        return
    if bool(project) == bool(config_file):
        print("请只填写项目名或 JSON 配置文件其中一项。", file=output)
        return

    arguments = [
        "--knowledge-root",
        knowledge_root,
        "--source-root",
        source_root,
        "--manifest",
        manifest,
        "--edition-manifest",
        edition_manifest,
        "--catalog",
        catalog,
        "--checkpoint",
        checkpoint,
        "--bundle-set",
        bundle_set,
        "--human-root",
        human_root,
        "--ai-root",
        ai_root,
        "--tokenizer-json",
        tokenizer_json,
        "--model-id",
        model_id,
        "--context-window-tokens",
        str(context_window_tokens),
        "--max-output-tokens",
        str(max_output_tokens),
        "--safety-margin-tokens",
        str(safety_margin_tokens),
        "--message-overhead-tokens",
        str(message_overhead_tokens),
        "--max-provider-calls",
        str(max_provider_calls),
    ]
    script = REPO_ROOT / "scripts" / "review_knowledge_candidates.py"
    print(
        "只读预检将核验当前 verified AI bundle、候选证据和 tokenizer，"
        "计算批次与 token 预算；不加载配置或凭据，不联网、不写文件，"
        "也不输出来源段落或候选正文。",
        file=output,
    )
    try:
        confirmation = input_fn("开始只读预检？输入 yes 确认 > ").strip().casefold()
    except KeyboardInterrupt:
        print("已取消；未读取候选或来源。", file=output)
        return
    if confirmation != "yes":
        print("已取消；未读取候选或来源。", file=output)
        return

    try:
        plan_result = process_runner(
            [
                sys.executable,
                str(script),
                *arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print("知识审核预检未完成；未启动 Provider 调用。", file=output)
        return
    if plan_result.returncode:
        print(
            f"知识审核预检未通过（退出码：{plan_result.returncode}）；"
            "未启动 Provider 调用。",
            file=output,
        )
        return
    try:
        report = json.loads(plan_result.stdout)
        if (
            not isinstance(report, dict)
            or report.get("status") != "plan_ready"
            or report.get("model_id") != model_id
            or report.get("model_id_source") != "caller_declared_not_verified"
            or type(report.get("review_candidate_count")) is not int
            or type(report.get("review_batch_count")) is not int
            or type(report.get("minimum_provider_calls")) is not int
            or not isinstance(report.get("tokenizer_sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", report["tokenizer_sha256"])
        ):
            raise ValueError
    except (TypeError, json.JSONDecodeError, ValueError):
        print("知识审核预检未返回有效报告；未启动 Provider 调用。", file=output)
        return

    print(
        "预检通过："
        f"{report['review_candidate_count']} 项候选，"
        f"{report['review_batch_count']} 批，至少 "
        f"{report['minimum_provider_calls']} 次请求。"
        f"\n模型声明：{model_id}；tokenizer SHA-256：{report['tokenizer_sha256']}"
        f"\n候选目录：{knowledge_root}"
        "\n下一步会将候选知识及其引用的 AI 版证据段落发送到配置所选 Provider，"
        "类别为 source_text 和 book_knowledge。此命令只生成审核报告，不发布知识；"
        "模型/tokenizer 匹配、远端授权、endpoint 和费用仍须核实。未知响应会留下"
        " intent 并阻止自动重发。",
        file=output,
    )
    try:
        confirmation = input_fn(
            "确认向配置的 Provider 发送审核输入？输入 yes 确认 > "
        ).strip().casefold()
    except KeyboardInterrupt:
        print("已取消；Provider 未被调用。", file=output)
        return
    if confirmation != "yes":
        print("已取消；Provider 未被调用。", file=output)
        return

    execution_arguments = [
        *arguments,
        "--execute",
        "--expected-model-id",
        report["model_id"],
        "--project" if project else "--config",
        project or config_file,
    ]
    try:
        result = process_runner(
            [
                sys.executable,
                str(script),
                *execution_arguments,
            ],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "知识审核执行状态不确定；请检查候选目录中的 intent、checkpoint 和报告，"
            "不要直接重发未完成批次。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"知识审核未通过（退出码：{result.returncode}）；请检查候选目录中的 "
            "intent、checkpoint 和报告；未自动重发或发布知识。",
            file=output,
        )
        return
    try:
        execution_report = json.loads(result.stdout)
        counts = execution_report["decision_counts"]
        report_name = execution_report["output"]
        status = execution_report["status"]
        if (
            status not in {"all_candidates_approved", "resolution_required", "already_reviewed"}
            or not isinstance(report_name, str)
            or not isinstance(counts, dict)
            or any(type(counts.get(key)) is not int for key in ("approved", "rejected", "escalated"))
            or execution_report.get("automatic_publication") != "not_performed"
        ):
            raise ValueError
    except (KeyError, TypeError, json.JSONDecodeError, ValueError):
        print(
            "知识审核已返回但报告格式无法确认；请检查候选目录中的审核报告和 checkpoint。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["knowledge_review_report"] = str(
            Path(knowledge_root) / report_name
        )
    print(
        f"知识审核完成：{status}；approved={counts['approved']}，"
        f"rejected={counts['rejected']}，escalated={counts['escalated']}。"
        f"\n报告：{Path(knowledge_root) / report_name}"
        "\n未自动发布知识；请按现有回执门禁处理明确批准项。",
        file=output,
    )


def _run_knowledge_check(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消知识来源校验。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "当前 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        checkpoint = _prompt_path(
            input_fn,
            "当前完整 checkpoint 相对来源根目录路径",
            _project_default(project_context, "checkpoint"),
        )
        bundle_set = _prompt_path(
            input_fn,
            "当前 verified bundle-set 相对来源根目录路径",
            _project_default(project_context, "bundle_set"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(
                project_context,
                "manifest",
                "source_manifest.json",
            ),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        human_root = _prompt_path(
            input_fn,
            "人读版目录",
            _project_default(project_context, "human_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        provenance = _prompt_path(
            input_fn,
            "KNOWLEDGE_PROVENANCE_draft.json 路径",
            _project_default(project_context, "knowledge_provenance"),
        )
        if not all(
            (
                catalog,
                checkpoint,
                bundle_set,
                human_root,
                ai_root,
                provenance,
            )
        ):
            print("必填路径为空，已取消知识来源校验。", file=output)
            return
    except KeyboardInterrupt:
        print("已取消知识来源校验。", file=output)
        return

    arguments = [
        "--root",
        source_root,
        "--manifest",
        manifest,
        "--provenance",
        provenance,
        "--catalog",
        catalog,
        "--checkpoint",
        checkpoint,
        "--bundle-set",
        bundle_set,
        "--human-root",
        human_root,
        "--ai-root",
        ai_root,
        "--edition-manifest",
        edition_manifest,
    ]
    summary = (
        "将复核知识草稿绑定的 bundle identity、当前 manifest/checkpoint 和 AI/人读版 lineage，"
        "并核对草稿引用的 AI 来源哈希。可能读取完整本地 bundle 与来源正文；"
        "不输出原文、不读取凭据、不联网、不写文件。"
        f"\n归档：{source_root}\ncatalog：{catalog}\ncheckpoint：{checkpoint}"
        f"\nbundle-set：{bundle_set}\n来源 manifest：{manifest}"
        f"\nedition manifest：{edition_manifest}"
        f"\n人读版：{human_root}\nAI 版：{ai_root}\n知识 provenance：{provenance}"
    )
    _run_confirmed_read_only_script(
        "validate_knowledge_provenance.py",
        arguments,
        summary,
        "知识来源校验",
        process_runner,
        input_fn,
        output,
    )


def _run_tm_check(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        tm_path = _prompt_path(
            input_fn,
            "translation_memory.json 路径",
            _project_default(project_context, "tm_path"),
        )
        if not tm_path:
            print("已取消 TM 来源校验。", file=output)
            return
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        translation_root = _prompt_path(
            input_fn,
            "译文根目录",
            _project_default(project_context, "translation_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版目录",
            _project_default(project_context, "ai_root"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(
                project_context,
                "manifest",
                "source_manifest.json",
            ),
        )
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        ai_index = _text_with_default(
            input_fn,
            "AI 版索引相对路径",
            "catalog.json",
        )
        if not all((source_root, translation_root, ai_root)):
            print("必填路径为空，已取消 TM 来源校验。", file=output)
            return
    except KeyboardInterrupt:
        print("已取消 TM 来源校验。", file=output)
        return

    arguments = [
        "--tm",
        tm_path,
        "--source-root",
        source_root,
        "--translation-root",
        translation_root,
        "--ai-root",
        ai_root,
        "--manifest",
        manifest,
        "--edition-manifest",
        edition_manifest,
        "--ai-index",
        ai_index,
    ]
    summary = (
        "将只读读取 TM、对应译文和已索引 AI 来源，核验原译对、段落映射及 manifest 版本；"
        "只输出状态与原因，不输出原文/译文、不读取配置或凭据、不联网、不写文件。"
        f"\nTM：{tm_path}\n归档：{source_root}\n译文：{translation_root}"
        f"\nAI 版：{ai_root}\n来源 manifest：{manifest}"
        f"\nedition manifest：{edition_manifest}\nAI 索引：{ai_index}"
    )
    _run_confirmed_read_only_script(
        "validate_tm_provenance.py",
        arguments,
        summary,
        "TM 来源校验",
        process_runner,
        input_fn,
        output,
    )


def dispatch(
    name: str,
    *,
    process_runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    input_fn: Callable[[str], str] = input,
    output: TextIO = sys.stdout,
    project_context: dict[str, str] | None = None,
) -> bool:
    """Run one registered action; return False when the session should exit."""
    if name == "api":
        _run_api_setup(process_runner, output)
    elif name == "project":
        if project_context is None:
            print("会话项目上下文不可用。", file=output)
        else:
            _run_project_setup(project_context, input_fn, output)
    elif name == "project-clear":
        if project_context is not None:
            project_context.clear()
        print("已清除当前进程内的会话项目路径。", file=output)
    elif name == "status":
        _print_status(output)
    elif name == "source-check":
        _run_source_manifest_check(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "editions-check":
        _run_source_editions_check(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-plan":
        _run_translation_plan(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-plan-save":
        _run_translation_plan(
            process_runner,
            input_fn,
            output,
            project_context,
            save=True,
        )
    elif name == "translation-review-template":
        _run_translation_review_template(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-plan-approve":
        _run_translation_plan_approval(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-review-prepare":
        _run_translation_review_prepare(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-review-record":
        _run_translation_review_record(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-review-finalize":
        _run_translation_review_finalize(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-publish":
        _run_translation_publish(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "knowledge-plan":
        _run_knowledge_plan(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "knowledge-generate":
        _run_knowledge_generation(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "knowledge-review-plan":
        _run_knowledge_review_plan(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "knowledge-review":
        _run_knowledge_review(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "knowledge-check":
        _run_knowledge_check(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "tm-check":
        _run_tm_check(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "help":
        _print_help(output)
    elif name in {"menu", "command"}:
        return True
    elif name == "quit":
        return False
    else:
        raise ValueError(f"Unregistered command: {name}")
    return True


def _select_menu_item(output: TextIO, input_fn: Callable[[str], str]) -> str:
    if choice is not None and sys.stdin.isatty() and sys.stdout.isatty():
        return choice(
            "翻译工作流",
            options=MENU_OPTIONS,
            bottom_toolbar="Enter 选择  |  Ctrl+C 退出",
        )
    print("\n翻译工作流", file=output)
    for index, (_, label) in enumerate(MENU_OPTIONS, start=1):
        print(f"  {index}. {label}", file=output)
    commands = "、".join(f"/{command.name}" for command in COMMANDS)
    print(f"也可直接输入 {commands}。", file=output)
    return input_fn("选择> ").strip()


def run_session(
    *,
    line_mode: bool = False,
    menu_selector: Callable[[], str] | None = None,
    command_reader: Callable[[], str] | None = None,
    input_fn: Callable[[str], str] = input,
    output: TextIO = sys.stdout,
    process_runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    use_tui = (
        not line_mode
        and menu_selector is None
        and choice is not None
        and sys.stdin.isatty()
        and sys.stdout.isatty()
    )
    prompt_session = PromptSession() if use_tui and PromptSession is not None else None
    project_context: dict[str, str] = {}

    while True:
        try:
            selected = (
                menu_selector()
                if menu_selector is not None
                else _select_menu_item(output, input_fn)
            )
            if selected == "command":
                if command_reader is not None:
                    raw_command = command_reader()
                elif prompt_session is not None:
                    raw_command = prompt_session.prompt("命令> ")
                else:
                    raw_command = input_fn("命令> ")
                try:
                    name = parse_command(raw_command)
                except ValueError as exc:
                    print(exc, file=output)
                    continue
                if name is None:
                    continue
            elif selected in COMMAND_BY_NAME:
                name = selected
            else:
                try:
                    index = int(selected) - 1
                    name = MENU_OPTIONS[index][0]
                except (ValueError, IndexError):
                    try:
                        name = parse_command(selected)
                    except ValueError as exc:
                        print(exc, file=output)
                        continue
                    if name is None:
                        continue
            if name == "command":
                continue
            if not dispatch(
                name,
                process_runner=process_runner,
                input_fn=input_fn,
                output=output,
                project_context=project_context,
            ):
                return 0
        except (EOFError, KeyboardInterrupt):
            print("\n已退出统一入口。", file=output)
            return 0
        except (OSError, subprocess.SubprocessError) as exc:
            print(f"操作未能启动：{type(exc).__name__}", file=output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="翻译工作流统一交互入口")
    parser.add_argument(
        "--line-mode",
        action="store_true",
        help="使用逐行菜单，适用于不支持交互式 TUI 的终端。",
    )
    args = parser.parse_args(argv)
    return run_session(line_mode=args.line_mode)
