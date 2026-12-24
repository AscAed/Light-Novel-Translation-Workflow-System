"""Unified local command entry for the translation workflow."""

import argparse
import hashlib
import json
import math
import os
import re
import stat
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Callable, TextIO

from api_pool_runtime import (
    ProfileActivationCancelled,
    load_saved_embedding_environment,
    load_saved_provider_configuration_environment,
    load_saved_provider_environment,
)
from api_pool_diagnostics import (
    ApiDiagnostic,
    diagnose_api_pool,
    load_api_profile_metadata_routes,
    load_api_profile_knowledge_capability,
    load_api_profile_role_capability,
)
from api_pool_store import default_profile_path
from api_pool import POOL_ENV
from credential_store import CredentialStoreError
from model_capability_store import endpoint_fingerprint
from knowledge_cost_budget import (
    estimate_knowledge_cost_budget,
    normalize_cost_unit,
)
from knowledge_batching import validate_batch_budget
from knowledge_extraction_execution import find_unresolved_synthesis_requests
from local_bundle_translation_plan import verify_local_bundle_resume
from translation_plan_approval import (
    load_translation_plan,
    verify_approval_receipt,
    verify_plan_review_template,
)
from utils import open_regular_file, resolve_child_path, resolve_relative_path

try:
    from prompt_toolkit.shortcuts import PromptSession
except ImportError:
    PromptSession = None

from interactive_selector import (
    force_line_mode,
    select_option,
    supports_keyboard_selector,
)


REPO_ROOT = Path(__file__).resolve().parent
_TEMP_API_SESSION_ENV = "TRANSLATORAI_TEMP_API_SESSION"


@dataclass(frozen=True)
class Command:
    name: str
    label: str
    description: str
    menu_value: str


COMMANDS = (
    Command("api", "配置 API 池", "运行现有 API 配置向导。", "api"),
    Command(
        "api-diagnose",
        "诊断本地 API 配置",
        "只读检查本机 profile；不读取 Key、不联网、不写文件。",
        "api-diagnose",
    ),
    Command(
        "api-capabilities",
        "管理模型能力登记",
        "维护精确绑定到 API endpoint/model 的非秘密能力声明。",
        "api-capabilities",
    ),
    Command(
        "api-catalog-sync",
        "同步官方模型资料",
        "预览或同步固定第一方模型目录，并登记当前 API 池的匹配 route。",
        "api-catalog-sync",
    ),
    Command("project", "设置本次会话项目", "输入本次会话使用的共享路径。", "project"),
    Command("project-clear", "清除会话项目", "清除当前进程内的项目路径。", "project-clear"),
    Command("status", "查看本地配置状态", "只检查保存配置是否存在，不读取配置内容。", "status"),
    Command(
        "source-ingest",
        "采集公开来源",
        "从现有 catalog 或作品主页采集公开正文并创建版本化归档。",
        "source-ingest",
    ),
    Command(
        "source-import",
        "导入本地来源",
        "只归档显式 catalog 列出的本地文件，不访问网络。",
        "source-import",
    ),
    Command(
        "source-check",
        "校验来源清单",
        "只读核对来源清单列出的文件哈希。",
        "source-check",
    ),
    Command(
        "editions-prepare",
        "生成 AI/人读来源版",
        "从当前已校验来源生成独立的 AI 版与人读版。",
        "editions-prepare",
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
        "local-bundle-translation-plan",
        "从本地 verified bundle 创建翻译计划",
        "从当前 local v2 bundle 派生映射并排他新建 provider-free 计划。",
        "local-bundle-translation-plan",
    ),
    Command(
        "translation-review-template",
        "生成计划审核模板",
        "核验人读版映射并排他新建待审模板。",
        "translation-review-template",
    ),
    Command(
        "translation-plan-content-review",
        "审阅计划与来源内容",
        "逐话核对三版内容并记录可续审决定；不创建审批回执。",
        "translation-plan-content-review",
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
        "translation-publish-run",
        "批量发布已审核译文",
        "发布运行目录中所有可用的已通过审核话目。",
        "translation-publish-run",
    ),
    Command(
        "translation-run",
        "执行已批准的翻译计划",
        "预检来源与审批回执后，单独确认 Provider 翻译调用。",
        "translation-run",
    ),
    Command(
        "local-bundle-translation-run",
        "执行已批准的本地 bundle 计划",
        "重新核验 local v2 bundle、review 和审批后，单独确认 Provider 调用。",
        "local-bundle-translation-run",
    ),
    Command(
        "translation-ai-review",
        "AI 审核、返工并发布",
        "运行一话的有限 AI 审核/返工链；通过后沿用现有发布门禁。",
        "translation-ai-review",
    ),
    Command(
        "translation-decision-shadow",
        "Gemini D1 译文风险旁路",
        "显式发送单话原文/译文，记录不参与通过或发布的固定风险信号。",
        "translation-decision-shadow",
    ),
    Command(
        "epub-candidate",
        "构建 EPUB 候选",
        "按显式目录和资源上限创建不可发布的 EPUB 候选。",
        "epub-candidate",
    ),
    Command(
        "metadata-prepare",
        "创建元数据翻译计划",
        "从已验证 AI bundle 生成不含章节正文的来源绑定字段清单。",
        "metadata-prepare",
    ),
    Command(
        "metadata-generate",
        "生成元数据翻译候选",
        "选择获准且能力已登记的 API；先预算预检，再单独确认生成。",
        "metadata-generate",
    ),
    Command(
        "metadata-import",
        "导入元数据译文",
        "将外部完整译文导入为绑定来源的待审核候选。",
        "metadata-import",
    ),
    Command(
        "metadata-review",
        "审核元数据候选",
        "创建待审模板，或校验已填写模板并生成审核回执。",
        "metadata-review",
    ),
    Command(
        "metadata-publish",
        "发布已审核元数据",
        "复核当前来源与审核回执后创建双语 Metadata artifact。",
        "metadata-publish",
    ),
    Command(
        "metadata-epub-candidate",
        "构建元数据 EPUB 候选",
        "仅消费仍与当前来源匹配的已批准元数据。",
        "metadata-epub-candidate",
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
        "knowledge-review-prepare",
        "准备知识人工审核模板",
        "为术语表或概要候选创建绑定摘要的待审回执。",
        "knowledge-review-prepare",
    ),
    Command(
        "knowledge-publish",
        "发布已批准知识",
        "重新核验来源后创建已批准术语表或概要 artifact。",
        "knowledge-publish",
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
    Command(
        "tm-decision-evaluate",
        "评估 Gemini Decision 排序",
        "本地聚合匿名 Decision 指标；可选章节分组区间，不读取凭据或联网。",
        "tm-decision-evaluate",
    ),
    Command(
        "tm-decision-label",
        "标注 Gemini Decision 样本",
        "本地随机顺序审核 TM 原译对；不读取 API 配置、不联网。",
        "tm-decision-label",
    ),
    Command(
        "tm-decision-agreement",
        "比较 Gemini Decision 人工标注",
        "本地汇总两份独立盲标的一致性；不输出样本 ID、不联网。",
        "tm-decision-agreement",
    ),
    Command(
        "tm-decision-trial",
        "采集 Gemini Decision 试验",
        "预检、受控采集、冻结或消歧；发送前显示数据范围并再次确认。",
        "tm-decision-trial",
    ),
    Command(
        "tm-embedding-evaluate",
        "评估 Gemini Embedding 检索",
        "本地比较匿名 baseline/candidate 指标；默认只报告 development。",
        "tm-embedding-evaluate",
    ),
    Command(
        "tm-model-ablation-evaluate",
        "联合评估 Gemini Decision 与 Embedding",
        "本地比较 D1/Embedding；支持开发集冻结和一次性留出集记录。",
        "tm-model-ablation-evaluate",
    ),
    Command(
        "gemini-quality-review-export",
        "导出 Gemini development 盲评包",
        "仅将合成 development packet 和空白表导出到仓库外新目录；不含答案键。",
        "gemini-quality-review-export",
    ),
    Command(
        "gemini-quality-review-analyze",
        "分析 Gemini development 盲评表",
        "核对合成开发集植入项、控制项与评审一致度；不评估 Gemini。",
        "gemini-quality-review-analyze",
    ),
    Command(
        "tm-embedding-candidate",
        "生成 TM 嵌入候选",
        "按当前来源与翻译记忆创建不可覆盖的嵌入候选。",
        "tm-embedding-candidate",
    ),
    Command(
        "tm-review-prepare",
        "准备 TM 人工审核模板",
        "核验原译对来源后创建待审模板。",
        "tm-review-prepare",
    ),
    Command(
        "tm-publish-reviewed",
        "发布已批准 TM 快照",
        "校验来源与人工回执后创建独立检索快照。",
        "tm-publish-reviewed",
    ),
    Command("help", "查看帮助", "显示已接入的命令。", "help"),
    Command("menu", "返回主菜单", "重新显示主菜单。", "menu"),
    Command("quit", "退出", "结束统一入口。", "quit"),
)
COMMAND_BY_NAME = {command.name: command for command in COMMANDS}
MENU_OPTIONS = tuple(
    (command.menu_value, command.label)
    for command in COMMANDS
    if command.menu_value not in {"menu", "quit"}
) + (("command", "输入 / 命令"), ("quit", "退出"))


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


def _print_api_diagnosis(output: TextIO) -> None:
    for finding in diagnose_api_pool():
        print(f"[{finding.code}] {finding.message}", file=output)


def _process_runner_with_saved_profile(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    *,
    include_embedding_credentials: bool = True,
    include_decision_credentials: bool = True,
    embedding_only: bool = False,
) -> Callable[..., subprocess.CompletedProcess] | None:
    if os.environ.get(_TEMP_API_SESSION_ENV) == "1":
        environment = os.environ.copy()
        environment.pop(_TEMP_API_SESSION_ENV, None)
        environment.pop("TRANSLATORAI_API_PROFILE_PATH", None)
        environment.pop("TRANSLATORAI_API_PROFILE_SHA256", None)

        def run_with_temporary_profile(*args, **kwargs):
            kwargs["env"] = environment
            return process_runner(*args, **kwargs)

        return run_with_temporary_profile

    try:
        if embedding_only:
            environment = load_saved_embedding_environment(input_fn=input_fn)
        elif (
            include_embedding_credentials
            and include_decision_credentials
        ):
            environment = load_saved_provider_environment(input_fn=input_fn)
        else:
            environment = load_saved_provider_environment(
                input_fn=input_fn,
                include_embedding_credentials=include_embedding_credentials,
                include_decision_credentials=include_decision_credentials,
            )
    except (ProfileActivationCancelled, EOFError, KeyboardInterrupt):
        print("已取消 Provider 操作；未启动工具。", file=output)
        return None
    except (CredentialStoreError, OSError, RuntimeError, ValueError) as exc:
        print(
            "已保存 API 配置无法用于当前 Provider 操作 "
            f"({type(exc).__name__})；未启动工具。请通过 API 向导检查配置。",
            file=output,
        )
        return None
    if environment is None:
        return process_runner

    def run_with_profile(*args, **kwargs):
        kwargs["env"] = environment
        return process_runner(*args, **kwargs)

    return run_with_profile


def _run_api_setup(
    process_runner: Callable[..., subprocess.CompletedProcess],
    output: TextIO,
    *,
    line_mode: bool = False,
) -> None:
    script = REPO_ROOT / "scripts" / "configure_api_pool.py"
    if not script.is_file():
        print("API 配置向导不存在。", file=output)
        return
    command = [sys.executable, str(script), "--interactive"]
    if line_mode:
        command.append("--line-mode")
    try:
        result = process_runner(
            command,
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except KeyboardInterrupt:
        print("已取消 API 配置；已完成的配置写入可能仍然保留。", file=output)
        return
    if result.returncode == 130:
        print("已取消 API 配置，返回主菜单。", file=output)
    elif result.returncode:
        print(f"API 配置向导退出码：{result.returncode}", file=output)


def _run_api_capabilities(
    process_runner: Callable[..., subprocess.CompletedProcess],
    output: TextIO,
    *,
    line_mode: bool = False,
) -> None:
    script = REPO_ROOT / "scripts" / "configure_api_pool.py"
    if not script.is_file():
        print("API 配置向导不存在。", file=output)
        return
    arguments = [
        sys.executable,
        str(script),
        "--manage-capabilities",
    ]
    if line_mode:
        arguments.append("--line-mode")
    try:
        result = process_runner(
            arguments,
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except KeyboardInterrupt:
        print("已取消模型能力登记；API profile 和凭据未修改。", file=output)
        return
    if result.returncode == 130:
        print("已取消模型能力登记，返回主菜单。", file=output)
    elif result.returncode:
        print(f"模型能力登记退出码：{result.returncode}", file=output)


def _run_api_catalog_sync(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    *,
    line_mode: bool = False,
) -> None:
    script = REPO_ROOT / "scripts" / "configure_api_pool.py"
    if not script.is_file():
        print("API 配置工具不存在，未启动模型目录同步。", file=output)
        return

    try:
        with force_line_mode(line_mode):
            mode = select_option(
                "官方模型资料范围",
                (
                    ("preview-routes", "预览当前 API 池模型（不写入）"),
                    ("sync-routes", "同步当前 API 池模型并登记"),
                    ("preview-all", "预览完整官方目录（不写入）"),
                    ("sync-all", "同步完整官方目录并登记当前 route"),
                ),
                default="preview-routes",
                input_fn=input_fn,
                output=output,
            )
    except KeyboardInterrupt:
        print("已取消官方模型资料同步。", file=output)
        return
    if mode is None:
        print("已取消官方模型资料同步。", file=output)
        return

    dry_run = mode.startswith("preview-")
    include_all_model_details = mode.endswith("-all")
    arguments = [
        sys.executable,
        str(script),
        "--sync-public-model-catalog",
    ]
    if include_all_model_details:
        arguments.append("--all-model-details")
    if dry_run:
        arguments.append("--dry-run")
    else:
        scope = (
            "完整固定第一方目录的可枚举详情"
            if include_all_model_details
            else "当前 API 池匹配 route 的公开详情"
        )
        print(
            f"同步将联网读取{scope}，保存公开目录缓存并幂等登记"
            "已核验的非秘密模型能力；不会读取 API Key 或向 Provider 发送请求。",
            file=output,
        )
        try:
            confirmation = input_fn(
                "确认开始同步？输入 yes 确认 > "
            ).strip().casefold()
        except KeyboardInterrupt:
            print("已取消官方模型资料同步。", file=output)
            return
        if confirmation != "yes":
            print("未确认，未启动官方模型资料同步。", file=output)
            return

    try:
        result = process_runner(
            arguments,
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except KeyboardInterrupt:
        print(
            "官方模型资料同步已中断；请检查缓存与 binding 回读后再重试。",
            file=output,
        )
        return
    if result.returncode == 130:
        print("官方模型资料同步已取消，返回主菜单。", file=output)
    elif result.returncode:
        print(
            f"官方模型资料同步未完成（退出码：{result.returncode}）。",
            file=output,
        )


def _run_confirmed_read_only_script(
    script_name: str,
    arguments: list[str],
    summary: str,
    failure_label: str,
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    *,
    interruption_message: str | None = None,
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
        print(
            interruption_message
            or f"{failure_label}已中断；该操作不修改文件。",
            file=output,
        )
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
    *,
    additional_output_paths: tuple[str, ...] = (),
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

    additional_targets = []
    for path_text in additional_output_paths:
        additional = Path(path_text)
        if not additional.is_absolute() or additional.name in {"", ".", ".."}:
            print("附加输出路径无效，已取消。", file=output)
            return False
        try:
            additional_target = additional.resolve(strict=False)
        except (OSError, RuntimeError, ValueError):
            print("无法安全解析附加输出路径，已取消。", file=output)
            return False
        if (
            additional.is_symlink()
            or additional_target.is_symlink()
            or additional.exists()
            or additional_target.exists()
            or additional_target == target
        ):
            print(
                f"附加输出目标已存在、重复或为链接，拒绝启动：{additional_target}",
                file=output,
            )
            return False
        additional_targets.append(additional_target)

    print(
        f"{summary}\n输出：{target}"
        + "".join(f"\n附加输出：{path}" for path in additional_targets),
        file=output,
    )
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


def _run_source_ingestion(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "来源目录（保存 catalog、manifest、checkpoint 和采集正文）",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消来源采集。", file=output)
            return
        source_mode = select_option(
            "来源目录输入",
            (
                ("catalog", "使用已有 catalog 中的公开话目 URL"),
                ("work-url", "从作品主页发现公开话目目录"),
            ),
            default="catalog",
            input_fn=input_fn,
            output=output,
        )
        if source_mode is None:
            print("已取消来源采集。", file=output)
            return
        catalog = None
        work_url = None
        discovered_catalog = None
        if source_mode == "catalog":
            catalog = _prompt_path(
                input_fn,
                "现有 catalog 相对来源目录路径",
                _project_default(project_context, "catalog"),
            )
        elif source_mode == "work-url":
            work_url = input_fn("Kakuyomu 作品主页 URL> ").strip()
            discovered_catalog = _text_with_default(
                input_fn,
                "新发现 catalog 相对路径",
                "source_catalog.discovered.json",
            )
        else:
            print("来源模式无效，已取消采集。", file=output)
            return
        output_root = _prompt_path(
            input_fn,
            "来源 artifact 输出目录",
            source_root,
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        )
        checkpoint = _text_with_default(
            input_fn,
            "采集 checkpoint 相对路径",
            _project_default(
                project_context,
                "checkpoint",
                "source_checkpoint.json",
            ),
        )
        max_archive_text = input_fn(
            "本轮可追加的 manifest 内容字节上限（留空不设）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消来源采集。", file=output)
        return

    if not all((source_root, output_root, manifest, checkpoint)):
        print("必填项为空，已取消来源采集。", file=output)
        return
    if source_mode == "catalog" and not catalog:
        print("catalog 路径为空，已取消来源采集。", file=output)
        return
    if source_mode == "work-url" and not all((work_url, discovered_catalog)):
        print("作品主页 URL 或新 catalog 路径为空，已取消来源采集。", file=output)
        return
    if max_archive_text:
        try:
            max_archive_bytes = _positive_integer(max_archive_text)
        except ValueError:
            print("归档字节上限必须是正整数；未启动采集。", file=output)
            return
    else:
        max_archive_bytes = None

    arguments = [
        "--source-root",
        source_root,
        "--output-root",
        output_root,
        "--manifest",
        manifest,
        "--checkpoint",
        checkpoint,
    ]
    if catalog:
        arguments.extend(("--catalog", catalog))
    if work_url:
        arguments.extend(
            (
                "--work-url",
                work_url,
                "--discovered-catalog",
                discovered_catalog,
            )
        )
    if max_archive_bytes is not None:
        arguments.extend(("--max-archive-bytes", str(max_archive_bytes)))
    mode_description = (
        f"catalog {catalog}"
        if catalog
        else f"作品主页 {work_url}；新 catalog {discovered_catalog}"
    )
    summary = (
        "将访问 Kakuyomu 公开主页/话目页面，先核对 robots 规则并遵守请求间隔；"
        "把抓取到的原始页面/正文按版本追加到 manifest，并创建或续接 checkpoint。"
        "不登录、不访问私有/草稿话目、不调用翻译 Provider；请求失败后请根据 checkpoint 判断续采状态。"
        f"\n来源目录：{source_root}\n采集模式：{mode_description}"
        f"\n输出目录：{output_root}\nmanifest：{manifest}\ncheckpoint：{checkpoint}"
        f"\n本轮新增内容上限：{max_archive_bytes or '未单独设置（不是磁盘配额）'} bytes"
    )
    _run_confirmed_action(
        "ingest_kakuyomu_pages.py",
        arguments,
        summary,
        "确认访问公开站点并创建/续接来源归档？输入 yes 确认 > ",
        "来源采集命令已完成；请核对目录、manifest、checkpoint 与报告状态。",
        "来源采集未完成",
        process_runner,
        input_fn,
        output,
    )


def _run_local_source_import(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source_root = _prompt_path(
            input_fn,
            "本地来源文件根目录",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消本地来源导入。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "显式 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        )
        output_root = _prompt_path(
            input_fn,
            "归档输出根目录",
            source_root,
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        )
        checkpoint = _text_with_default(
            input_fn,
            "来源 checkpoint 相对路径",
            _project_default(
                project_context,
                "checkpoint",
                "source_checkpoint.json",
            ),
        )
        max_archive_text = input_fn(
            "本轮可追加的 manifest 内容字节上限（留空不设）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消本地来源导入。", file=output)
        return
    if not all((source_root, catalog, output_root, manifest, checkpoint)):
        print("必填项为空，已取消本地来源导入。", file=output)
        return
    if max_archive_text:
        try:
            max_archive_bytes = _positive_integer(max_archive_text)
        except ValueError:
            print("归档字节上限必须是正整数；未启动导入。", file=output)
            return
    else:
        max_archive_bytes = None
    arguments = [
        "--source-root",
        source_root,
        "--catalog",
        catalog,
        "--output-root",
        output_root,
        "--manifest",
        manifest,
        "--checkpoint",
        checkpoint,
    ]
    if max_archive_bytes is not None:
        arguments.extend(("--max-archive-bytes", str(max_archive_bytes)))
    summary = (
        "将只读取 catalog 明确列出的本地源文件，校验 UTF-8/大小限制并追加不可变来源 artifact、"
        "manifest 与 checkpoint；不扫描目录、不联网、不调用 Provider。"
        "manifest 上限只约束新增内容，不是物理磁盘配额。"
        f"\n来源根目录：{source_root}\ncatalog：{catalog}"
        f"\n输出根目录：{output_root}\nmanifest：{manifest}\ncheckpoint：{checkpoint}"
        f"\n新增内容上限：{max_archive_bytes or '未单独设置'} bytes"
    )
    _run_confirmed_action(
        "ingest_local_sources.py",
        arguments,
        summary,
        "确认读取 catalog 指定的本地来源并创建/续接归档？输入 yes 确认 > ",
        "本地来源导入已完成；请核对 manifest 与 checkpoint 状态。",
        "本地来源导入未完成",
        process_runner,
        input_fn,
        output,
    )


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


def _run_source_editions_prepare(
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
            print("已取消双版本生成。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "含章节分组的当前 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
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
            "人读版输出目录",
            _project_default(project_context, "human_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "AI 版输出目录",
            _project_default(project_context, "ai_root"),
        )
        refresh_indexes_text = _text_with_default(
            input_fn,
            "仅在底层安全校验允许时刷新已有索引？输入 yes/no",
            "no",
        ).casefold()
        if refresh_indexes_text not in {"yes", "no"}:
            print("索引刷新选项必须是 yes 或 no；未启动生成。", file=output)
            return
        max_total_text = input_fn(
            "读取来源总字节上限（留空使用工具默认值）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消双版本生成。", file=output)
        return

    if not all((catalog, manifest, edition_manifest, human_root, ai_root)):
        print("必填路径为空，已取消双版本生成。", file=output)
        return
    arguments = [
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
    ]
    if refresh_indexes_text == "yes":
        arguments.append("--refresh-indexes")
    if max_total_text:
        try:
            max_total_bytes = _positive_integer(max_total_text)
        except ValueError:
            print("来源总字节上限必须是正整数；未启动生成。", file=output)
            return
        arguments.extend(("--max-total-bytes", str(max_total_bytes)))

    _run_confirmed_action(
        "export_source_editions.py",
        arguments,
        (
            "将按 catalog 和 source manifest 读取当前来源，生成不可变的双版本归档、"
            "人读版/AI 版文件、索引及 edition manifest。现有文件只有字节完全一致时才复用；"
            "冲突由底层工具拒绝。索引刷新只在底层安全校验通过时生效。"
            "此操作不联网、不调用 Provider。"
            f"\n归档：{source_root}\ncatalog：{catalog}"
            f"\n来源 manifest：{manifest}\n双版本 manifest：{edition_manifest}"
            f"\n人读版：{human_root}\nAI 版：{ai_root}"
            f"\n索引刷新：{'启用（仍受底层安全校验约束）' if refresh_indexes_text == 'yes' else '关闭'}"
            f"\n来源总字节上限：{max_total_text or '工具默认值'}"
        ),
        "确认读取来源并生成双版本文件？输入 yes 确认 > ",
        "双版本生成工具已完成；建议运行 /editions-check 核对结果。",
        "双版本生成未完成",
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
            for key in (
                "translation_review",
                "translation_review_template",
                "translation_review_working",
                "approval_receipt",
            ):
                project_context.pop(key, None)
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


def _run_local_bundle_translation_plan(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        values = {
            "source_root": _prompt_path(
                input_fn,
                "来源归档根目录",
                _project_default(project_context, "source_root"),
            ),
            "catalog": _prompt_path(
                input_fn,
                "local v2 catalog 相对来源根目录路径",
                _project_default(project_context, "catalog"),
            ),
            "checkpoint": _prompt_path(
                input_fn,
                "完整 checkpoint 相对来源根目录路径",
                _project_default(project_context, "checkpoint"),
            ),
            "bundle_set": _prompt_path(
                input_fn,
                "verified bundle-set 相对来源根目录路径",
                _project_default(project_context, "bundle_set"),
            ),
            "human_root": _prompt_path(
                input_fn,
                "人读版目录",
                _project_default(project_context, "human_root"),
            ),
            "ai_root": _prompt_path(
                input_fn,
                "AI 版目录",
                _project_default(project_context, "ai_root"),
            ),
            "translation_root": _prompt_path(
                input_fn,
                "译文输出根目录",
                _project_default(project_context, "translation_root"),
            ),
        }
        values["manifest"] = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        )
        values["edition_manifest"] = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        output_path = _prompt_path(input_fn, "新计划 JSON 输出路径")
    except KeyboardInterrupt:
        print("已取消本地 bundle 翻译计划创建。", file=output)
        return

    if not all(values.values()) or not output_path:
        print("必填路径为空，已取消本地 bundle 翻译计划创建。", file=output)
        return
    arguments = []
    for key, option in (
        ("source_root", "--source-root"),
        ("catalog", "--catalog"),
        ("checkpoint", "--checkpoint"),
        ("bundle_set", "--bundle-set"),
        ("human_root", "--human-root"),
        ("ai_root", "--ai-root"),
        ("translation_root", "--translation-root"),
        ("manifest", "--manifest"),
        ("edition_manifest", "--edition-manifest"),
    ):
        arguments.extend((option, values[key]))
    arguments.extend(("--output", output_path))
    created = _run_confirmed_create_only_script(
        "prepare_local_bundle_translation_plan.py",
        arguments,
        (
            "从当前 verified local v2 AI bundle 派生全话映射并排他新建计划；"
            "计划摘要绑定 bundle-set 与 AI bundle。只读核验阶段不读取项目配置/凭据、"
            "不联网、不调用 Provider、不包含来源正文。人读/AI 语义决定仍须独立审阅。"
            f"\n来源：{values['source_root']}\ncatalog：{values['catalog']}"
            f"\nbundle-set：{values['bundle_set']}\n输出：{output_path}"
        ),
        "本地 bundle 翻译计划创建",
        output_path,
        process_runner,
        input_fn,
        output,
    )
    if created and project_context is not None:
        project_context["translation_plan"] = output_path
        project_context["human_index"] = _join_path_preserving_style(
            values["human_root"],
            "SOURCE_MAP.json",
        )
        for key in (
            "translation_review",
            "translation_review_template",
            "translation_review_working",
            "approval_receipt",
        ):
            project_context.pop(key, None)
        print("已将本地 bundle 计划路径保存在当前会话上下文。", file=output)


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
        project_context["translation_review_template"] = review_output
        project_context.pop("translation_review_working", None)
        project_context.pop("approval_receipt", None)
        project_context["human_index"] = human_index
        print("已将审核模板及人读版索引路径保存在当前会话上下文。", file=output)


def _run_translation_plan_content_review(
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
        template_default = _project_default(
            project_context,
            "translation_review_template",
            _project_default(project_context, "translation_review"),
        )
        template = _prompt_path(
            input_fn,
            "完整内容审核模板 JSON 路径",
            template_default,
        )
        human_index = _prompt_path(
            input_fn,
            "当前人读版 SOURCE_MAP.json 路径",
            _project_default(project_context, "human_index"),
        )
        working_default = _project_default(
            project_context,
            "translation_review_working",
        )
        if working_default is None and template:
            template_candidate = Path(template)
            if not template_candidate.is_absolute():
                template_candidate = REPO_ROOT / template_candidate
            working_default = str(
                template_candidate.with_name(
                    f"{template_candidate.stem}.content-review.json"
                )
            )
        working_review = _prompt_path(
            input_fn,
            "可新建或续写的内容审核工作文件 JSON 路径",
            working_default,
        )
    except KeyboardInterrupt:
        print("已取消翻译计划内容审阅。", file=output)
        return
    if not all((plan, template, human_index, working_review)):
        print("必填路径为空，已取消翻译计划内容审阅。", file=output)
        return

    candidate = Path(working_review)
    if not candidate.is_absolute():
        candidate = REPO_ROOT / candidate
    try:
        target = candidate.resolve(strict=False)
        input_targets = []
        for path_text in (plan, template, human_index):
            source_path = Path(path_text)
            if not source_path.is_absolute():
                source_path = REPO_ROOT / source_path
            input_targets.append(source_path.resolve(strict=False))
    except (OSError, RuntimeError, ValueError):
        print("无法安全解析审核工作文件路径，已取消。", file=output)
        return
    if any(
        os.path.normcase(str(target)) == os.path.normcase(str(source_target))
        for source_target in input_targets
    ):
        print("审核工作文件不得覆盖计划、模板或人读版索引。", file=output)
        return
    if _is_reparse_point(candidate):
        print("审核工作文件不能是符号链接或目录联接。", file=output)
        return
    if target.exists() and not target.is_file():
        print("审核工作文件目标不是普通文件，已取消。", file=output)
        return

    script = REPO_ROOT / "scripts" / "review_translation_plan_content.py"
    if not script.is_file():
        print("工具不存在：review_translation_plan_content.py", file=output)
        return
    arguments = [
        "--plan",
        plan,
        "--template",
        template,
        "--human-index",
        human_index,
        "--working-review",
        working_review,
    ]
    if target.exists():
        write_description = "校验现有工作文件后续审并逐项保存新决定"
    else:
        write_description = "新建审阅工作文件并逐项保存决定"
    print(
        "将逐话读取并显示已校验的原始来源、AI 清洗版和人读版；"
        f"{write_description}。每次变更决定后原子保存。"
        "不读取 API 配置/凭据、不联网、不调用 Provider，也不创建审批回执。"
        f"\n计划：{plan}\n审核模板：{template}"
        f"\n人读版索引：{human_index}\n审核工作文件：{target}",
        file=output,
    )
    try:
        confirmation = input_fn(
            "启动本地逐话内容审阅？输入 yes 确认 > "
        ).strip().casefold()
    except (EOFError, KeyboardInterrupt):
        print("已取消翻译计划内容审阅；尚未启动子命令。", file=output)
        return
    if confirmation != "yes":
        print("已取消翻译计划内容审阅；尚未启动子命令。", file=output)
        return

    if project_context is not None:
        project_context.pop("approval_receipt", None)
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
    except (
        KeyboardInterrupt,
        EOFError,
        OSError,
        ValueError,
        subprocess.SubprocessError,
    ):
        print(
            "内容审阅已中断；请先检查审核工作文件，再决定是否续审："
            f"{target}",
            file=output,
        )
        if (
            project_context is not None
            and target.is_file()
            and not _is_reparse_point(target)
        ):
            project_context["translation_plan"] = plan
            project_context["translation_review_template"] = template
            project_context["translation_review_working"] = str(target)
            project_context["translation_review"] = str(target)
            project_context["human_index"] = human_index
        return

    if (
        project_context is not None
        and target.is_file()
        and not _is_reparse_point(target)
    ):
        project_context["translation_plan"] = plan
        project_context["translation_review_template"] = template
        project_context["translation_review_working"] = str(target)
        project_context["translation_review"] = str(target)
        project_context["human_index"] = human_index
        project_context.pop("approval_receipt", None)
        print(
            "已将内容审核工作文件路径保存在当前会话上下文；"
            "审批步骤仍会重新校验完整决定。",
            file=output,
        )
    if result.returncode:
        print(
            "翻译计划内容审阅未完成（"
            f"退出码：{result.returncode}）；先检查工作文件再续审。",
            file=output,
        )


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


def _run_confirmed_action(
    script_name: str,
    arguments: list[str],
    summary: str,
    confirmation_prompt: str,
    success_message: str,
    failure_message: str,
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    *,
    provider_action: bool = False,
    provider_environment: str = "profile",
    include_embedding_credentials: bool = True,
    include_decision_credentials: bool = True,
) -> bool:
    if provider_environment not in {"profile", "embedding"}:
        raise ValueError("Provider environment scope is invalid.")
    script = REPO_ROOT / "scripts" / script_name
    if not script.is_file():
        print(f"工具不存在：{script_name}", file=output)
        return False
    print(summary, file=output)
    try:
        confirmation = input_fn(confirmation_prompt).strip().casefold()
    except KeyboardInterrupt:
        print("已取消；尚未启动工具。", file=output)
        return False
    if confirmation != "yes":
        print("已取消；尚未启动工具。", file=output)
        return False
    if provider_action:
        process_runner = _process_runner_with_saved_profile(
            process_runner,
            input_fn,
            output,
            include_embedding_credentials=include_embedding_credentials,
            include_decision_credentials=include_decision_credentials,
            embedding_only=provider_environment == "embedding",
        )
        if process_runner is None:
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
            f"{failure_message}；执行状态可能包含已完成的部分写入，请先检查领域状态后再决定是否恢复。",
            file=output,
        )
        return False
    if result.returncode:
        print(
            f"{failure_message}（退出码：{result.returncode}）；执行状态可能包含已完成的部分写入，请先检查领域状态后再决定是否恢复。",
            file=output,
        )
        return False
    print(success_message, file=output)
    return True


def _run_translation_execution(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    local_plan_path = _project_default(project_context, "translation_plan")
    if local_plan_path:
        if not Path(local_plan_path).is_file():
            print(
                "当前会话中的翻译计划不存在；未启动 Provider 翻译。",
                file=output,
            )
            return
        try:
            saved_plan = load_translation_plan(local_plan_path)
        except (OSError, UnicodeError, TypeError, ValueError):
            print("当前会话中的翻译计划无效；未启动 Provider 翻译。", file=output)
            return
        if isinstance(saved_plan, dict) and isinstance(
            saved_plan.get("verified_book_bundle"), dict
        ):
            _run_local_bundle_translation_execution(
                process_runner,
                input_fn,
                output,
                project_context,
                plan_path=local_plan_path,
                saved_plan=saved_plan,
            )
            return

    try:
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        if not source_root:
            print("已取消翻译执行。", file=output)
            return
        catalog = _prompt_path(
            input_fn,
            "已审批计划对应的现有 catalog 相对路径",
            _project_default(project_context, "catalog"),
        )
        translation_root = _prompt_path(
            input_fn,
            "译文发布根目录",
            _project_default(project_context, "translation_root"),
        )
        ai_root = _prompt_path(
            input_fn,
            "已核验的 RAWs_AI 目录",
            _project_default(project_context, "ai_root"),
        )
        config_file = _prompt_path(input_fn, "项目 JSON 配置文件路径")
        approval_receipt = _prompt_path(
            input_fn,
            "匹配当前计划的审批回执 JSON 路径",
            _project_default(project_context, "approval_receipt"),
        )
        review_default = _project_default(
            project_context,
            "translation_review_working",
            _project_default(project_context, "translation_review"),
        )
        review_path = _prompt_path(
            input_fn,
            "与审批回执绑定的当前完整内容审核 JSON 路径",
            review_default,
        )
        human_index_path = _prompt_path(
            input_fn,
            "当前人读版 SOURCE_MAP.json 路径",
            _project_default(project_context, "human_index"),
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
        checkpoint = _prompt_path(
            input_fn,
            "完整来源 checkpoint 相对路径（可选）",
            _project_default(project_context, "checkpoint"),
        )
        run_id = input_fn(
            "恢复已有 32 位 run ID（留空创建新 run）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消翻译执行。", file=output)
        return

    if not all(
        (
            catalog,
            translation_root,
            ai_root,
            config_file,
            approval_receipt,
            review_path,
            human_index_path,
        )
    ):
        print("必填项为空，已取消翻译执行。", file=output)
        return
    if run_id and not re.fullmatch(r"[0-9a-f]{32}", run_id):
        print("run ID 必须是 32 位小写十六进制；未启动翻译。", file=output)
        return

    plan_arguments = [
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
    plan_script = REPO_ROOT / "scripts" / "run_kakuyomu_workflow.py"
    if not plan_script.is_file():
        print("翻译工作流入口不存在。", file=output)
        return
    try:
        plan_result = process_runner(
            [sys.executable, str(plan_script), *plan_arguments],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print("来源计划预检未完成；未启动 Provider 翻译。", file=output)
        return

    try:
        plan = json.loads(plan_result.stdout)
        if (
            not isinstance(plan, dict)
            or plan.get("source_text_included") is not False
            or plan.get("network_requests") != 0
            or plan.get("provider_calls") != 0
            or plan.get("filesystem_writes") != 0
            or not isinstance(plan.get("episodes"), list)
        ):
            raise ValueError
        _, current_review_sha256 = verify_plan_review_template(
            review_path,
            plan,
            human_index_path,
            require_complete=True,
        )
        approval = verify_approval_receipt(
            approval_receipt,
            plan,
            current_review_sha256=current_review_sha256,
        )
    except (OSError, UnicodeError, TypeError, json.JSONDecodeError, ValueError):
        print(
            f"来源计划或审批回执预检未通过（退出码：{plan_result.returncode}）；未启动 Provider 翻译。",
            file=output,
        )
        return

    resumable = (
        plan.get("status") == "blocked"
        and isinstance(plan.get("issues"), list)
        and bool(plan["issues"])
        and all(
            isinstance(issue, dict)
            and issue.get("code") == "translation_target_exists"
            for issue in plan["issues"]
        )
        and any(
            isinstance(episode, dict)
            and episode.get("translation_target_exists") is False
            for episode in plan["episodes"]
        )
        and plan_result.returncode == 2
    )
    ready = plan.get("status") == "ready_for_review" and plan_result.returncode == 0
    if not (ready or resumable):
        print("当前计划不可执行或没有待处理话目；未启动 Provider 翻译。", file=output)
        return

    episode_count = plan.get("episode_count")
    if (
        isinstance(episode_count, bool)
        or not isinstance(episode_count, int)
        or episode_count != len(plan["episodes"])
    ):
        print("来源计划摘要无效；未启动 Provider 翻译。", file=output)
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
        "--config",
        config_file,
        "--approval-receipt",
        approval_receipt,
        "--review",
        review_path,
        "--human-index",
        human_index_path,
    ]
    if checkpoint:
        arguments.extend(("--checkpoint", checkpoint))
    if run_id:
        arguments.extend(("--run-id", run_id))

    print(
        f"本地预检通过：{episode_count} 话，计划 SHA-256 {plan['plan_sha256']}；"
        f"审批回执由 {approval['approved_by']} 提交。"
        f"\n来源：{source_root}\\{catalog}\nAI 正文目录：{ai_root}"
        f"\n配置：{config_file}\n译文发布根目录：{translation_root}"
        f"\n执行将重新验证项目配置、API 授权、来源/知识门禁和审批回执；"
        "读取选中 AI 正文并发送给配置的 Provider，写入 run 草稿、恢复记录及翻译记忆。"
        "若 API 池启用独立的 Google Gemini Decision 1（Gemini API）且审核过的 TM 有至少两条候选，"
        "还会使用其独立凭据及 source_text/translation_text 授权，发送当前原文和最多 8 条 TM 原文/译文；"
        "该 API 只调整检索顺序，不生成、写入或批准内容，服务不可用时保留 cosine 顺序。"
        "保存的 API 池凭据不会显示在此摘要中。仅对当前本地 catalog 执行，不访问 Kakuyomu。",
        file=output,
    )
    try:
        confirmation = input_fn(
            "确认将上文说明的数据发送给本机已配置的生成 Provider，"
            "并在启用时发送到独立的 Google Gemini Decision 1 API，"
            "然后创建或恢复该 run？输入 yes 确认 > "
        ).strip().casefold()
    except KeyboardInterrupt:
        print("已取消；Provider 未被调用。", file=output)
        return
    if confirmation != "yes":
        print("已取消；Provider 未被调用。", file=output)
        return
    provider_runner = _process_runner_with_saved_profile(
        process_runner,
        input_fn,
        output,
    )
    if provider_runner is None:
        return
    try:
        result = provider_runner(
            [sys.executable, str(plan_script), *arguments],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "翻译运行状态不确定；检查 Workflow/Runs、译文草稿和翻译记忆后再恢复，不要自动创建新 run。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"翻译运行未完成（退出码：{result.returncode}）；检查 run 状态和已生成的草稿后再恢复。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["source_root"] = source_root
        project_context["catalog"] = catalog
        project_context["translation_root"] = translation_root
        project_context["ai_root"] = ai_root
        project_context["manifest"] = manifest
        project_context["edition_manifest"] = edition_manifest
        project_context["approval_receipt"] = approval_receipt
    print("翻译命令已完成；请按输出中的 run 状态继续审核与发布。", file=output)


def _run_local_bundle_translation_execution(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None,
    *,
    plan_path: str | None = None,
    saved_plan: dict | None = None,
) -> None:
    if plan_path is None:
        try:
            plan_path = _prompt_path(
                input_fn,
                "已审批的 local bundle 翻译计划 JSON 路径",
                _project_default(project_context, "translation_plan"),
            )
        except KeyboardInterrupt:
            print("已取消翻译执行。", file=output)
            return
    if not plan_path:
        print("计划路径为空，已取消 local bundle 翻译执行。", file=output)
        return
    if saved_plan is None:
        try:
            saved_plan = load_translation_plan(plan_path)
        except (OSError, UnicodeError, TypeError, ValueError):
            print("local bundle 翻译计划无效；未启动 Provider 翻译。", file=output)
            return
    if not isinstance(saved_plan.get("verified_book_bundle"), dict):
        print("该计划未绑定 verified local bundle；未启动 Provider 翻译。", file=output)
        return
    bundle = saved_plan["verified_book_bundle"]
    human_index_path = _join_path_preserving_style(
        bundle["human_root"],
        "SOURCE_MAP.json",
    )
    try:
        config_file = _prompt_path(input_fn, "项目 JSON 配置文件路径")
        approval_receipt = _prompt_path(
            input_fn,
            "匹配当前 local bundle 计划的审批回执 JSON 路径",
            _project_default(project_context, "approval_receipt"),
        )
        review_path = _prompt_path(
            input_fn,
            "与审批回执绑定的当前完整内容审核 JSON 路径",
            _project_default(
                project_context,
                "translation_review_working",
                _project_default(project_context, "translation_review"),
            ),
        )
        run_id = input_fn(
            "恢复已有 32 位 run ID（留空创建新 run）> "
        ).strip()
        planned_episodes = saved_plan.get("episodes")
        planned_episode_ids = (
            [
                episode.get("episode_id")
                for episode in planned_episodes
                if isinstance(episode, dict)
            ]
            if isinstance(planned_episodes, list)
            else []
        )
        if (
            not planned_episode_ids
            or len(planned_episode_ids) != len(planned_episodes)
            or any(
                not isinstance(episode_id, str) or not episode_id
                for episode_id in planned_episode_ids
            )
            or len(planned_episode_ids) != len(set(planned_episode_ids))
        ):
            print("计划中的话目列表无效；未启动 Provider 翻译。", file=output)
            return
        scope_text = input_fn(
            "本次执行 episode ID（逗号分隔；输入 all 执行计划全部 "
            f"{len(planned_episode_ids)} 话；留空取消）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消翻译执行。", file=output)
        return

    if not all((config_file, approval_receipt, review_path)):
        print("必填项为空，已取消翻译执行。", file=output)
        return
    if not scope_text:
        print("未选择执行话目，已取消；Provider 未被调用。", file=output)
        return
    if scope_text.casefold() == "all":
        selected_episode_ids = planned_episode_ids
    else:
        selected_episode_ids = [
            episode_id.strip()
            for episode_id in scope_text.split(",")
        ]
        if (
            any(not episode_id for episode_id in selected_episode_ids)
            or len(selected_episode_ids) != len(set(selected_episode_ids))
            or not set(selected_episode_ids) <= set(planned_episode_ids)
        ):
            print("执行话目必须是计划中的唯一 episode ID；未启动 Provider 翻译。", file=output)
            return
    if run_id and not re.fullmatch(r"[0-9a-f]{32}", run_id):
        print("run ID 必须是 32 位小写十六进制；未启动翻译。", file=output)
        return

    script = REPO_ROOT / "scripts" / "run_kakuyomu_workflow.py"
    if not script.is_file():
        print("翻译工作流入口不存在。", file=output)
        return
    plan_arguments = [
        "--source-root",
        saved_plan["source_root"],
        "--translation-root",
        saved_plan["translation_root"],
        "--local-bundle-plan",
        plan_path,
        "--plan-only",
    ]
    try:
        plan_result = process_runner(
            [sys.executable, str(script), *plan_arguments],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        plan = json.loads(plan_result.stdout)
        blocked_plan = isinstance(plan, dict) and plan.get("status") == "blocked"
        if (
            not isinstance(plan, dict)
            or plan.get("status") not in {"ready_for_review", "blocked"}
            or plan.get("source_text_included") is not False
            or plan.get("network_requests") != 0
            or plan.get("provider_calls") != 0
            or plan.get("filesystem_writes") != 0
            or not isinstance(plan.get("episodes"), list)
            or plan_result.returncode != (2 if blocked_plan else 0)
        ):
            raise ValueError
        if blocked_plan:
            if plan["plan_sha256"] != saved_plan["plan_sha256"]:
                raise ValueError
            with open_regular_file(config_file) as config_stream:
                config = json.load(config_stream)
            workspace = (
                config.get("WORKSPACE_DIR") if isinstance(config, dict) else None
            )
            if not isinstance(workspace, str) or not workspace:
                raise ValueError
            verify_local_bundle_resume(plan, selected_episode_ids, workspace)
        _, current_review_sha256 = verify_plan_review_template(
            review_path,
            saved_plan if blocked_plan else plan,
            human_index_path,
            require_complete=True,
        )
        approval = verify_approval_receipt(
            approval_receipt,
            plan,
            current_review_sha256=current_review_sha256,
        )
    except (
        KeyError,
        OSError,
        UnicodeError,
        TypeError,
        json.JSONDecodeError,
        ValueError,
    ):
        print(
            f"local bundle 计划、review 或审批回执预检未通过"
            f"（退出码：{getattr(locals().get('plan_result'), 'returncode', 'unknown')}）；"
            "未启动 Provider 翻译。",
            file=output,
        )
        return

    episode_count = plan.get("episode_count")
    if (
        isinstance(episode_count, bool)
        or not isinstance(episode_count, int)
        or episode_count != len(plan["episodes"])
    ):
        print("local bundle 计划摘要无效；未启动 Provider 翻译。", file=output)
        return
    arguments = [
        "--source-root",
        saved_plan["source_root"],
        "--translation-root",
        saved_plan["translation_root"],
        "--local-bundle-plan",
        plan_path,
        "--config",
        config_file,
        "--approval-receipt",
        approval_receipt,
        "--review",
        review_path,
        "--human-index",
        human_index_path,
    ]
    if run_id:
        arguments.extend(("--run-id", run_id))
    for episode_id in selected_episode_ids:
        arguments.extend(("--episode-id", episode_id))
    print(
        f"本地预检通过：本次选择 {len(selected_episode_ids)}/{episode_count} 话 "
        f"（{', '.join(selected_episode_ids)}），计划 SHA-256 "
        f"{plan['plan_sha256']}；审批回执由 {approval['approved_by']} 提交。"
        f"\n来源：{saved_plan['source_root']}\\{saved_plan['catalog']}"
        f"\nAI 正文目录：{bundle['ai_root']}"
        f"\n配置：{config_file}\n译文发布根目录：{saved_plan['translation_root']}"
        "\n执行会重验 local catalog、verified bundle、内容审核、审批及知识门禁；"
        "读取 AI 正文并按项目配置发送给 Provider，输出写入受控 run 草稿。"
        "如启用独立 Gemini Decision 路由，它可能接收当前正文和审核过的 TM 候选。"
        "不会访问 Kakuyomu；保存的 API 凭据不会显示在此摘要中。",
        file=output,
    )
    try:
        confirmation = input_fn(
            "确认将上述数据发送给已配置的 Provider 并创建或恢复该 run？"
            "输入 yes 确认 > "
        ).strip().casefold()
    except KeyboardInterrupt:
        print("已取消；Provider 未被调用。", file=output)
        return
    if confirmation != "yes":
        print("已取消；Provider 未被调用。", file=output)
        return
    provider_runner = _process_runner_with_saved_profile(
        process_runner,
        input_fn,
        output,
    )
    if provider_runner is None:
        return
    try:
        result = provider_runner(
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
            "翻译运行状态不确定；检查 Workflow/Runs、译文草稿和翻译记忆后再恢复，"
            "不要自动创建新 run。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"翻译运行未完成（退出码：{result.returncode}）；检查 run 状态和草稿后再恢复。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["source_root"] = saved_plan["source_root"]
        project_context["catalog"] = saved_plan["catalog"]
        project_context["translation_root"] = saved_plan["translation_root"]
        project_context["ai_root"] = bundle["ai_root"]
        project_context["manifest"] = saved_plan["manifest"]
        project_context["edition_manifest"] = saved_plan["source_edition"][
            "manifest"
        ]
        project_context["approval_receipt"] = approval_receipt
    print("翻译命令已完成；请按输出中的 run 状态继续审核与发布。", file=output)


def _run_ai_translation_review(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        project = input_fn("项目目录名> ").strip()
        config_file = _prompt_path(
            input_fn,
            "项目 JSON 配置路径（可选；留空使用项目默认配置）",
        )
        run_directory = _prompt_path(
            input_fn,
            "包含 run.json 的翻译运行目录",
            _project_default(project_context, "translation_run"),
        )
        episode_id = input_fn("单话 episode ID> ").strip()
        policy_file = _prompt_path(
            input_fn,
            "译文 AI 审核策略 JSON 路径",
            _project_default(project_context, "review_policy"),
        )
        max_attempts_text = input_fn(
            "最大定向返工次数（留空使用工作流默认/已有预算）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消 AI 译文审核。", file=output)
        return
    if not all((project, run_directory, episode_id, policy_file)):
        print("必填项为空，已取消 AI 译文审核。", file=output)
        return
    arguments = [
        "--project",
        project,
        "--run-directory",
        run_directory,
        "--episode-id",
        episode_id,
        "--review-policy-file",
        policy_file,
    ]
    if config_file:
        arguments.extend(("--config", config_file))
    if max_attempts_text:
        try:
            max_attempts = _nonnegative_integer(max_attempts_text)
        except ValueError:
            print("最大返工次数必须是非负整数；未启动 AI 审核。", file=output)
            return
        arguments.extend(("--max-rework-attempts", str(max_attempts)))
    summary = (
        "将读取该 run 的当前来源、候选译文、审核策略及项目配置；"
        "向已配置 reviewer/返工 Provider 发送必要的原文、译文和审核 findings，"
        "最多按给定预算定向修改并复审。通过后才复用现有发布门禁发布。"
        "操作可能创建 AIReviews、ReviewCandidates、AIReworks 和发布回执；"
        "失败/中断后不自动重试，需依据 run 内账本判断是否可恢复。"
        f"\n项目：{project}\n运行目录：{run_directory}\n话目 ID：{episode_id}"
        f"\n审核策略：{policy_file}\n项目配置：{config_file or '项目默认配置'}"
    )
    if _run_confirmed_action(
        "run_ai_translation_workflow.py",
        arguments,
        summary,
        "确认调用 AI reviewer/返工 Provider 并运行审核链？输入 yes 确认 > ",
        "AI 审核链已完成；请核对其 JSON 决定和 run 状态。",
        "AI 审核链未完成",
        process_runner,
        input_fn,
        output,
        provider_action=True,
        include_embedding_credentials=False,
        include_decision_credentials=False,
    ) and project_context is not None:
        project_context["translation_run"] = run_directory
        project_context["review_policy"] = policy_file


def _run_translation_decision_shadow(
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
        episode_id = input_fn("单话 episode ID> ").strip()
        policy_file = _prompt_path(
            input_fn,
            "译文审核策略 JSON 路径",
            _project_default(project_context, "review_policy"),
        )
        candidate_file = _prompt_path(
            input_fn,
            "返工候选文件路径（初始草稿留空）",
        )
    except KeyboardInterrupt:
        print("已取消 Gemini Decision 风险旁路。", file=output)
        return
    if not all((run_directory, episode_id, policy_file)):
        print("必填项为空，已取消 Gemini Decision 风险旁路。", file=output)
        return

    arguments = [
        "--run-directory",
        run_directory,
        "--episode-id",
        episode_id,
        "--review-policy-file",
        policy_file,
        "--send",
    ]
    if candidate_file:
        arguments.extend(("--candidate-file", candidate_file))
    summary = (
        "将先在本机核对 run、来源、当前候选与审核策略，再显示哈希和文本长度。"
        "只有再输入 SEND 后，才会把完整原文/译文发送到 Google Gemini Decisions API "
        "的 Gemini Decision 1；最多 24,000 个序列化字符，超限拒绝且不截断。"
        "单次请求只返回语义偏移、实质漏译、无据增译三项数值信号，不生成评语或改写。"
        "结果保存在单独的 AIReviews/DecisionShadow 账本中，不进入 AI 终审报告、"
        "不改变审核 verdict、返工预算或发布门禁，也不自动发布。"
        f"\n运行目录：{run_directory}\n话目 ID：{episode_id}"
        f"\n审核策略：{policy_file}\n候选：{candidate_file or '当前初始草稿'}"
        "\n使用独立 Decision binding 授权；不读取项目 JSON 或仓库 .env。"
    )
    if _run_confirmed_action(
        "run_translation_decision_shadow.py",
        arguments,
        summary,
        "继续本地预检并进入 Gemini Decision shadow 确认？输入 yes 确认 > ",
        "Gemini Decision shadow 操作已完成；结果仅供提示，请继续现有审核流程。",
        "Gemini Decision shadow 未完成",
        process_runner,
        input_fn,
        output,
    ) and project_context is not None:
        project_context["translation_run"] = run_directory
        project_context["review_policy"] = policy_file


def _run_translation_publish_batch(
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
        review_directory = _prompt_path(
            input_fn,
            "审核回执目录（可选；留空使用 run 内 Reviews）",
        )
    except KeyboardInterrupt:
        print("已取消批量发布。", file=output)
        return
    if not run_directory:
        print("运行目录为空，已取消批量发布。", file=output)
        return
    arguments = ["--run-directory", run_directory]
    if review_directory:
        arguments.extend(("--review-directory", review_directory))
    summary = (
        "将扫描指定 run 的审核回执，只发布底层发布门禁确认通过且仍与当前来源/候选匹配的话目。"
        "未通过、缺失或冲突的话目会保留为未发布；操作不调用 Provider，可能追加发布快照/回执并更新 run 状态。"
        f"\n运行目录：{run_directory}"
        f"\n审核目录：{review_directory or 'run 内 Reviews'}"
    )
    if _run_confirmed_action(
        "publish_reviewed_run.py",
        arguments,
        summary,
        "确认批量发布所有当前可发布话目？输入 yes 确认 > ",
        "批量发布工具已完成；请核对已发布和保留话目计数。",
        "批量发布未完成",
        process_runner,
        input_fn,
        output,
    ) and project_context is not None:
        project_context["translation_run"] = run_directory


def _metadata_source_values(
    input_fn: Callable[[str], str],
    project_context: dict[str, str] | None,
) -> dict[str, str]:
    return {
        "source_root": _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        ),
        "catalog": _prompt_path(
            input_fn,
            "当前 catalog 相对来源根目录路径",
            _project_default(project_context, "catalog"),
        ),
        "manifest": _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        ),
    }


def _run_metadata_prepare(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        source = _metadata_source_values(input_fn, project_context)
        checkpoint = _prompt_path(
            input_fn,
            "当前完整 checkpoint 相对来源根目录路径",
            _project_default(project_context, "checkpoint"),
        )
        bundle_set = _prompt_path(
            input_fn,
            "verified bundle-set 相对来源根目录路径",
            _project_default(project_context, "bundle_set"),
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
        edition_manifest = _text_with_default(
            input_fn,
            "双版本 manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        plan_name = input_fn("Workflow/Plans 下的新 plan JSON 文件名 > ").strip()
    except KeyboardInterrupt:
        print("已取消元数据翻译计划创建。", file=output)
        return

    if not all(
        (
            source["source_root"],
            source["catalog"],
            checkpoint,
            bundle_set,
            human_root,
            ai_root,
            plan_name,
        )
    ):
        print("必填路径或计划文件名为空；未启动工具。", file=output)
        return
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.json", plan_name):
        print("计划名必须是简单的 JSON 文件名；未启动工具。", file=output)
        return

    arguments = [
        "--source-root",
        source["source_root"],
        "--catalog",
        source["catalog"],
        "--checkpoint",
        checkpoint,
        "--bundle-set",
        bundle_set,
        "--human-root",
        human_root,
        "--ai-root",
        ai_root,
        "--manifest",
        source["manifest"],
        "--edition-manifest",
        edition_manifest,
        "--plan-name",
        plan_name,
    ]
    success = _run_confirmed_action(
        "prepare_metadata_translation.py",
        arguments,
        (
            "将本地核验 verified AI bundle，并在现有 Workflow/Plans 中排他创建"
            "来源版本绑定的元数据字段清单；不包含章节正文、不调用 Provider。"
            f"\n来源：{source['source_root']}\ncatalog：{source['catalog']}"
            f"\ncheckpoint：{checkpoint}\nbundle-set：{bundle_set}"
            f"\n人读版：{human_root}\nAI 版：{ai_root}"
            f"\n新计划：{plan_name}"
        ),
        "确认创建元数据翻译计划？输入 yes 确认 > ",
        "元数据翻译计划已创建；请核对字段计数、摘要和输出路径。",
        "元数据翻译计划创建未完成",
        process_runner,
        input_fn,
        output,
    )
    if success and project_context is not None:
        project_context["metadata_plan"] = str(
            Path(source["source_root"]).parent
            / "Workflow"
            / "Plans"
            / plan_name
        )


def _metadata_capability_routes(output: TextIO) -> list[dict] | None:
    try:
        routes = [
            route
            for route in load_api_profile_metadata_routes(default_profile_path())
            if (
                route["model_origin_class"] == "overseas"
                and "METADATA_TRANSLATION_MODEL" in route["roles"]
            )
        ]
    except (OSError, TypeError, ValueError) as exc:
        code = str(exc)
        if not re.fullmatch(r"API_DIAG_[A-Z_]+", code):
            code = "API_DIAG_CAPABILITY_UNAVAILABLE"
        print(
            f"无法读取可用的元数据 Provider 路由（{code}）；"
            "未读取凭据或启动 Provider。请先通过 /api 和 /api-capabilities 检查。",
            file=output,
        )
        return None
    if not routes:
        print(
            "没有同时满足 metadata 专用职责、overseas 来源分类、source_text 授权和"
            "精确能力登记的 API。"
            "请先在 /api 配置职责和授权，并在 /api-capabilities 登记匹配的"
            "endpoint、model、tokenizer 与上下文限额。"
            "未读取凭据或启动 Provider。",
            file=output,
        )
        return None
    return routes


def _safe_display_text(value: str, *, limit: int = 120) -> str:
    rendered = "".join(
        character if character.isprintable() else f"\\u{ord(character):04x}"
        for character in value
    )
    return rendered if len(rendered) <= limit else rendered[: limit - 3] + "..."


class _MetadataRouteMismatch(RuntimeError):
    pass


def _metadata_route_guard(
    route: dict,
    process_runner: Callable[..., subprocess.CompletedProcess],
) -> Callable[..., subprocess.CompletedProcess]:
    def guarded_runner(*args, **kwargs):
        environment = kwargs.get("env")
        if not isinstance(environment, dict):
            raise _MetadataRouteMismatch
        try:
            pool = json.loads(environment.get(POOL_ENV, "{}"))
            policy = json.loads(environment.get("PROVIDER_DATA_POLICY", "{}"))
            entry = pool.get(route["slot"])
            actual_endpoint = endpoint_fingerprint(entry["base_url"])
            categories = policy.get(route["provider_id"], [])
        except (AttributeError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            raise _MetadataRouteMismatch from None
        if (
            not isinstance(entry, dict)
            or entry.get("model") != route["model_id"]
            or entry.get("protocol") != route["protocol"]
            or actual_endpoint != route["endpoint_sha256"]
            or environment.get("METADATA_TRANSLATION_MODEL")
            != f"pool:{route['slot']}"
            or not isinstance(categories, list)
            or "source_text" not in categories
            or not environment.get("TRANSLATORAI_API_PROFILE_PATH")
            or not isinstance(
                environment.get("TRANSLATORAI_API_PROFILE_SHA256"),
                str,
            )
            or not re.fullmatch(
                r"[0-9a-f]{64}",
                environment.get("TRANSLATORAI_API_PROFILE_SHA256", ""),
            )
        ):
            raise _MetadataRouteMismatch
        return process_runner(*args, **kwargs)

    return guarded_runner


def _run_metadata_generation(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    routes = _metadata_capability_routes(output)
    if routes is None:
        return
    options = tuple(
        (
            route["slot"],
            (
                f"pool:{route['slot']} | {_safe_display_text(route['model_id'])} | "
                f"{route['endpoint_label']} | "
                f"职责={','.join(route['roles']) or '备用'} | "
                f"能力来源={route['capability_source_kind']}（未经在线验证）"
            ),
        )
        for route in routes
    )
    try:
        slot = select_option(
            "选择元数据翻译 API",
            options,
            input_fn=input_fn,
            output=output,
        )
        if slot is None:
            print("已取消元数据 Provider 选择。", file=output)
            return
        route = next(item for item in routes if item["slot"] == slot)
        source = _metadata_source_values(input_fn, project_context)
        plan_path = _prompt_path(
            input_fn,
            "Workflow/Plans 中的元数据计划 JSON",
            _project_default(project_context, "metadata_plan"),
        )
        safety_margin = _positive_integer(
            input_fn("每批保留的安全余量 tokens > ").strip()
        )
        message_overhead = _positive_integer(
            input_fn("每请求的消息开销 tokens > ").strip()
        )
        input_price = _nonnegative_float(
            input_fn(
                "输入单价/百万 tokens（与输出单价和费用上限使用相同单位）> "
            ).strip()
        )
        output_price = _nonnegative_float(
            input_fn(
                "输出单价/百万 tokens（与输入单价和费用上限使用相同单位）> "
            ).strip()
        )
        max_cost = _positive_float(
            input_fn("本次估算费用上限 > ").strip()
        )
        max_calls = _positive_integer(
            _text_with_default(
                input_fn,
                "最大 Provider 调用数（1-100）",
                "100",
            ),
            maximum=100,
        )
    except KeyboardInterrupt:
        print("已取消元数据翻译预算设置；未读取来源或凭据。", file=output)
        return
    except (StopIteration, ValueError):
        print("预算参数必须是允许范围内的有效数值；未启动预检。", file=output)
        return

    if not all((source["source_root"], source["catalog"], plan_path)):
        print("必填路径为空；已取消元数据翻译。", file=output)
        return
    model_id = f"pool:{slot}"
    base_arguments = [
        "--plan",
        plan_path,
        "--source-root",
        source["source_root"],
        "--catalog",
        source["catalog"],
        "--manifest",
        source["manifest"],
        "--tokenizer-json",
        route["tokenizer_path"],
        "--model-id",
        model_id,
        "--context-window-tokens",
        str(route["context_window_tokens"]),
        "--max-output-tokens",
        str(route["max_output_tokens"]),
        "--safety-margin-tokens",
        str(safety_margin),
        "--message-overhead-tokens",
        str(message_overhead),
        "--input-price-per-million-tokens",
        str(input_price),
        "--output-price-per-million-tokens",
        str(output_price),
        "--max-estimated-cost",
        str(max_cost),
        "--max-provider-calls",
        str(max_calls),
    ]
    script = REPO_ROOT / "scripts" / "generate_metadata_translation_candidate.py"
    if not script.is_file():
        print("元数据翻译工具不存在；未读取来源或凭据。", file=output)
        return
    print(
        "将本地核验当前计划、来源和登记 tokenizer 并估算批次/费用；"
        "不读取凭据、不联网、不写文件。登记的模型能力与单价均不是上游认证事实。"
        f"\nAPI：pool:{slot} / {_safe_display_text(route['model_id'])}"
        f"\nendpoint：{route['endpoint_label']}"
        f"\n来源类型登记：{route['capability_source_kind']}；模型来源声明："
        f"{route['model_origin_class']}"
        f"\n模型/tokenizer：{route['tokenizer_sha256']}"
        f"\ncontext/output：{route['context_window_tokens']}/"
        f"{route['max_output_tokens']}"
        f"\n来源：{source['source_root']} / {source['catalog']}"
        f"\n计划：{plan_path}\n调用上限：{max_calls}\n费用上限：{max_cost}",
        file=output,
    )
    try:
        confirmation = input_fn(
            "开始只读元数据预算预检？输入 yes 确认 > "
        ).strip().casefold()
    except (KeyboardInterrupt, EOFError):
        print("已取消；未读取项目来源。", file=output)
        return
    if confirmation != "yes":
        print("已取消；未读取项目来源。", file=output)
        return

    try:
        plan_result = process_runner(
            [sys.executable, str(script), *base_arguments],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print("元数据预算预检未完成；未启动 Provider 调用。", file=output)
        return
    if plan_result.returncode:
        print(
            f"元数据预算预检未通过（退出码：{plan_result.returncode}）；"
            "未启动 Provider 调用。",
            file=output,
        )
        return
    try:
        report = json.loads(plan_result.stdout)
        estimated_cost = (
            report.get("estimated_cost_upper_bound")
            if isinstance(report, dict)
            else None
        )
        reported_cost_limit = (
            report.get("max_estimated_cost")
            if isinstance(report, dict)
            else None
        )
        reported_call_limit = (
            report.get("max_provider_calls")
            if isinstance(report, dict)
            else None
        )
        if (
            not isinstance(report, dict)
            or report.get("status") != "ready_for_operator_review"
            or report.get("model_id") != model_id
            or report.get("model_id_source") != "operator_declared_not_verified"
            or report.get("tokenizer_sha256") != route["tokenizer_sha256"]
            or type(report.get("provider_calls_made")) is not int
            or report["provider_calls_made"] != 0
            or type(report.get("files_written")) is not int
            or report["files_written"] != 0
            or report.get("source_values_in_report") is not False
            or report.get("provider_cost_cap_enforced") is not False
            or isinstance(report.get("planned_batch_count"), bool)
            or not isinstance(report.get("planned_batch_count"), int)
            or not 1 <= report["planned_batch_count"] <= max_calls
            or isinstance(report.get("field_count"), bool)
            or not isinstance(report.get("field_count"), int)
            or report["field_count"] < 1
            or isinstance(estimated_cost, bool)
            or not isinstance(estimated_cost, (int, float))
            or not math.isfinite(estimated_cost)
            or estimated_cost < 0
            or estimated_cost > max_cost
            or isinstance(reported_cost_limit, bool)
            or not isinstance(reported_cost_limit, (int, float))
            or not math.isfinite(reported_cost_limit)
            or reported_cost_limit != max_cost
            or isinstance(reported_call_limit, bool)
            or not isinstance(reported_call_limit, int)
            or reported_call_limit != max_calls
        ):
            raise ValueError
    except (TypeError, json.JSONDecodeError, ValueError):
        print("元数据预算预检未返回有效报告；未启动 Provider 调用。", file=output)
        return

    print(
        "预算预检通过："
        f"{report['field_count']} 个字段，{report['planned_batch_count']} 批，"
        f"估算费用上限 {estimated_cost} "
        f"（声明费用限额 {reported_cost_limit}）。"
        "\n费用限额只在本地预检中生效，服务商不会强制执行；"
        "收到未知响应后底层执行器会阻止自动重发。",
        file=output,
    )
    try:
        candidate_name = input_fn(
            "Workflow/Plans 下的新候选 JSON 文件名 > "
        ).strip()
        if not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.json",
            candidate_name,
        ):
            print("候选名必须是简单 JSON 文件名；未读取凭据。", file=output)
            return
        confirmation = input_fn(
            "确认发送来源元数据并创建/恢复候选？输入 yes 确认 > "
        ).strip().casefold()
    except (KeyboardInterrupt, EOFError):
        print("已取消；Provider 未被调用。", file=output)
        return
    if confirmation != "yes":
        print("已取消；Provider 未被调用。", file=output)
        return

    try:
        current_routes = _metadata_capability_routes(output)
        if current_routes is None:
            return
        current_route = next(
            (item for item in current_routes if item["slot"] == slot),
            None,
        )
        if current_route != route:
            print(
                "API profile 或能力登记已在预检后变化；请重新预检。"
                "未读取凭据或调用 Provider。",
                file=output,
            )
            return
    except (OSError, StopIteration, TypeError, ValueError):
        print(
            "API profile 或能力登记无法复核；请重新预检。"
            "未读取凭据或调用 Provider。",
            file=output,
        )
        return

    guarded_runner = _metadata_route_guard(route, process_runner)
    provider_runner = _process_runner_with_saved_profile(
        guarded_runner,
        input_fn,
        output,
        include_embedding_credentials=False,
        include_decision_credentials=False,
    )
    if provider_runner is None:
        return
    execute_arguments = [
        *base_arguments,
        "--candidate-name",
        candidate_name,
        "--execute",
        "--expected-provider-id",
        route["provider_id"],
        "--expected-endpoint-sha256",
        route["endpoint_sha256"],
        "--expected-protocol",
        route["protocol"],
        "--expected-capability-sha256",
        route["capability_sha256"],
    ]
    try:
        result = provider_runner(
            [sys.executable, str(script), *execute_arguments],
            cwd=str(REPO_ROOT),
            check=False,
            shell=False,
            stdin=None,
            stdout=None,
            stderr=None,
        )
    except _MetadataRouteMismatch:
        print(
            "Provider 路由、source_text 授权或凭据与预检选择不一致；"
            "未启动生成工具。",
            file=output,
        )
        return
    except (KeyboardInterrupt, OSError, ValueError, subprocess.SubprocessError):
        print(
            "元数据生成状态可能包含已写入的 intent/checkpoint；"
            "检查候选运行目录和服务端请求状态后再决定是否恢复，不能自动重发。",
            file=output,
        )
        return
    if result.returncode:
        print(
            f"元数据生成未完成（退出码：{result.returncode}）；"
            "检查候选运行目录和 intent 状态后再决定是否恢复。",
            file=output,
        )
        return
    if project_context is not None:
        project_context["metadata_plan"] = plan_path
        project_context["metadata_candidate"] = str(
            Path(plan_path).parent / candidate_name
        )
    print("元数据翻译候选生成完成；请核对候选摘要和恢复状态。", file=output)


def _run_metadata_import(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        plan_path = _prompt_path(
            input_fn,
            "Workflow/Plans 中的元数据计划 JSON",
            _project_default(project_context, "metadata_plan"),
        )
        translations_path = _prompt_path(input_fn, "完整外部译文 JSON 路径")
        candidate_name = input_fn(
            "Workflow/Plans 下的新候选 JSON 文件名 > "
        ).strip()
    except KeyboardInterrupt:
        print("已取消元数据译文导入。", file=output)
        return
    if not plan_path or not translations_path:
        print("计划或译文路径为空；未启动导入。", file=output)
        return
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.json",
        candidate_name,
    ):
        print("候选名必须是简单 JSON 文件名；未启动导入。", file=output)
        return
    success = _run_confirmed_action(
        "import_metadata_translation_candidate.py",
        [
            "--plan",
            plan_path,
            "--translations",
            translations_path,
            "--candidate-name",
            candidate_name,
        ],
        (
            "将读取完整外部译文 JSON，逐字段校验来源/译文摘要和 plan 摘要，"
            "在计划所属 Workflow/Plans 下 create-only 创建 review-pending 候选；"
            "不调用 Provider。"
            f"\n计划：{plan_path}\n外部译文：{translations_path}"
            f"\n候选：{candidate_name}"
        ),
        "确认导入完整元数据译文？输入 yes 确认 > ",
        "元数据译文候选已导入；状态仍为待审核。",
        "元数据译文导入未完成",
        process_runner,
        input_fn,
        output,
    )
    if success and project_context is not None:
        project_context["metadata_candidate"] = str(
            Path(plan_path).parent / candidate_name
        )


def _run_metadata_review(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    stage = select_option(
        "元数据人工审核",
        (
            ("prepare", "创建待编辑的审核模板"),
            ("finalize", "校验已编辑模板并生成审核回执"),
        ),
        input_fn=input_fn,
        output=output,
    )
    if stage is None:
        print("已取消元数据审核。", file=output)
        return
    try:
        plan_path = _prompt_path(
            input_fn,
            "Workflow/Plans 中的元数据计划 JSON",
            _project_default(project_context, "metadata_plan"),
        )
        candidate_name = _prompt_path(
            input_fn,
            "Workflow/Plans 中的候选 JSON 文件名",
            Path(_project_default(project_context, "metadata_candidate") or "").name
            or None,
        )
        source = _metadata_source_values(input_fn, project_context)
        if stage == "prepare":
            output_name = input_fn("新审核模板 JSON 文件名 > ").strip()
            report_name = ""
        else:
            output_name = input_fn("已编辑审核模板 JSON 文件名 > ").strip()
            report_name = input_fn("新审核回执 JSON 文件名 > ").strip()
    except KeyboardInterrupt:
        print("已取消元数据审核。", file=output)
        return
    if not all(
        (
            plan_path,
            candidate_name,
            source["source_root"],
            source["catalog"],
            output_name,
            *([report_name] if stage == "finalize" else []),
        )
    ):
        print("必填路径或文件名为空；未启动审核工具。", file=output)
        return
    if any(
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.json", name)
        for name in (candidate_name, output_name, report_name)
        if name
    ):
        print("审核文件名必须是简单 JSON 文件名；未启动工具。", file=output)
        return
    arguments = [
        "--plan",
        plan_path,
        "--candidate",
        candidate_name,
        "--source-root",
        source["source_root"],
        "--catalog",
        source["catalog"],
        "--manifest",
        source["manifest"],
    ]
    if stage == "prepare":
        arguments.extend(("--create-template", output_name))
        summary = (
            "将核验候选与当前来源摘要，在 Workflow/Plans 下 create-only 创建"
            "逐字段人工审核模板；不会批准候选或发布元数据。"
        )
        success_message = "元数据待审模板已创建；填写后再运行审核回执步骤。"
        failure_message = "元数据审核模板创建未完成"
    else:
        arguments.extend(
            (
                "--review-template",
                output_name,
                "--report-name",
                report_name,
            )
        )
        summary = (
            "将校验已编辑模板中的每字段决定、理由、候选摘要和当前来源；"
            "仅所有适用检查通过才写入审核回执，不直接发布元数据。"
        )
        success_message = "元数据审核回执已创建；请核对批准/拒绝/升级计数。"
        failure_message = "元数据审核回执创建未完成"
    success = _run_confirmed_action(
        "review_metadata_translation_candidate.py",
        arguments,
        (
            f"{summary}\n计划：{plan_path}\n候选：{candidate_name}"
            f"\n来源：{source['source_root']} / {source['catalog']}"
            f"\n模板：{output_name}"
            + (f"\n新回执：{report_name}" if report_name else "")
        ),
        "确认执行元数据审核步骤？输入 yes 确认 > ",
        success_message,
        failure_message,
        process_runner,
        input_fn,
        output,
    )
    if success and project_context is not None and stage == "finalize":
        project_context["metadata_review"] = str(
            Path(plan_path).parent / report_name
        )


def _run_metadata_publish(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        plan_path = _prompt_path(
            input_fn,
            "Workflow/Plans 中的元数据计划 JSON",
            _project_default(project_context, "metadata_plan"),
        )
        candidate_name = _prompt_path(
            input_fn,
            "Workflow/Plans 中的候选 JSON 文件名",
            Path(_project_default(project_context, "metadata_candidate") or "").name
            or None,
        )
        review_name = _prompt_path(
            input_fn,
            "Workflow/Plans 中的审核回执 JSON 文件名",
            Path(_project_default(project_context, "metadata_review") or "").name
            or None,
        )
        source = _metadata_source_values(input_fn, project_context)
        artifact_name = input_fn(
            "项目 Metadata 下的新双语 artifact JSON 文件名 > "
        ).strip()
    except KeyboardInterrupt:
        print("已取消已审核元数据发布。", file=output)
        return
    names = (candidate_name, review_name, artifact_name)
    if not all((plan_path, source["source_root"], source["catalog"], *names)):
        print("必填路径或文件名为空；未启动发布。", file=output)
        return
    if any(
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\.json", name)
        for name in names
    ):
        print("artifact 文件名必须是简单 JSON 文件名；未启动发布。", file=output)
        return
    success = _run_confirmed_action(
        "publish_metadata_translation.py",
        [
            "--plan",
            plan_path,
            "--candidate",
            candidate_name,
            "--review",
            review_name,
            "--source-root",
            source["source_root"],
            "--catalog",
            source["catalog"],
            "--manifest",
            source["manifest"],
            "--artifact-name",
            artifact_name,
        ],
        (
            "将重新核验计划、候选、审核回执及当前 catalog/manifest；"
            "仅创建经批准的双语 Metadata artifact，不覆盖已有冲突文件。"
            f"\n计划：{plan_path}\n候选：{candidate_name}\n审核：{review_name}"
            f"\n来源：{source['source_root']} / {source['catalog']}"
            f"\n新 artifact：{artifact_name}"
        ),
        "确认发布已审核元数据 artifact？输入 yes 确认 > ",
        "元数据 artifact 已发布；请核对摘要和输出路径。",
        "元数据 artifact 发布未完成",
        process_runner,
        input_fn,
        output,
    )
    if success and project_context is not None:
        project_context["metadata_artifact"] = str(
            Path(plan_path).parent.parent.parent / "Metadata" / artifact_name
        )


def _run_metadata_epub_candidate(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        input_root = _prompt_path(
            input_fn,
            "已审核译文输入根目录",
            _project_default(project_context, "translation_root"),
        )
        epub_catalog = _prompt_path(
            input_fn,
            "显式有序 EPUB catalog JSON 相对路径（相对于译文输入根目录，使用正斜杠）",
        )
        try:
            epub_catalog_path = resolve_relative_path(input_root, epub_catalog)
            with open_regular_file(epub_catalog_path, binary=True):
                pass
        except (OSError, ValueError):
            print(
                "EPUB catalog 必须是译文输入根目录内现有的普通文件，"
                "并使用正斜杠相对路径（例如 catalog.json）；未启动构建。",
                file=output,
            )
            return
        source = _metadata_source_values(input_fn, project_context)
        plan_path = _prompt_path(
            input_fn,
            "Workflow/Plans 中的元数据计划 JSON",
            _project_default(project_context, "metadata_plan"),
        )
        candidate_name = _prompt_path(
            input_fn,
            "Workflow/Plans 中的元数据候选 JSON 文件名",
            Path(_project_default(project_context, "metadata_candidate") or "").name
            or None,
        )
        review_name = _prompt_path(
            input_fn,
            "Workflow/Plans 中的审核回执 JSON 文件名",
            Path(_project_default(project_context, "metadata_review") or "").name
            or None,
        )
        artifact_name = _prompt_path(
            input_fn,
            "项目 Metadata 中的批准 artifact JSON 文件名",
            Path(_project_default(project_context, "metadata_artifact") or "").name
            or None,
        )
        output_root = _prompt_path(input_fn, "EPUB candidate 输出根目录")
        pandoc = _text_with_default(input_fn, "Pandoc 可执行文件", "pandoc")
        chapter_limit_text = _text_with_default(
            input_fn,
            "单章最大字节数",
            "16777216",
        )
        total_limit_text = _text_with_default(
            input_fn,
            "全部章节最大字节数",
            "1073741824",
        )
        output_limit_text = _text_with_default(
            input_fn,
            "EPUB 最大输出字节数",
            "1073741824",
        )
        timeout_text = _text_with_default(input_fn, "Pandoc 超时秒数", "120")
    except KeyboardInterrupt:
        print("已取消 metadata EPUB 候选构建。", file=output)
        return
    if not all(
        (
            input_root,
            epub_catalog,
            source["source_root"],
            plan_path,
            candidate_name,
            review_name,
            artifact_name,
            output_root,
            pandoc,
        )
    ):
        print("必填路径为空；已取消 metadata EPUB 构建。", file=output)
        return
    try:
        chapter_limit = _positive_integer(
            chapter_limit_text,
            maximum=1_073_741_824,
        )
        total_limit = _positive_integer(
            total_limit_text,
            maximum=1_073_741_824,
        )
        output_limit = _positive_integer(
            output_limit_text,
            maximum=1_073_741_824,
        )
        timeout = _positive_integer(timeout_text, maximum=86_400)
    except ValueError:
        print("EPUB 字节上限或超时值无效；未启动构建。", file=output)
        return
    arguments = [
        "--input-root",
        input_root,
        "--epub-catalog",
        epub_catalog,
        "--source-root",
        source["source_root"],
        "--source-manifest",
        source["manifest"],
        "--metadata-source-catalog",
        source["catalog"],
        "--metadata-plan",
        plan_path,
        "--metadata-candidate",
        candidate_name,
        "--metadata-review",
        review_name,
        "--metadata-artifact",
        artifact_name,
        "--output-root",
        output_root,
        "--pandoc",
        pandoc,
        "--max-chapter-bytes",
        str(chapter_limit),
        "--max-total-bytes",
        str(total_limit),
        "--max-output-bytes",
        str(output_limit),
        "--timeout-seconds",
        str(timeout),
    ]
    _run_confirmed_action(
        "build_epub_candidate_with_metadata.py",
        arguments,
        (
            "将仅把字段级 freshness 仍有效的批准元数据叠加到临时 EPUB catalog，"
            "构建新的不可发布候选；不改原 catalog、译文或批准 artifact。"
            f"\n译文：{input_root}\nEPUB catalog：{epub_catalog}"
            f"\n来源：{source['source_root']} / {source['catalog']}"
            f"\n计划/候选/审核/artifact：{plan_path} / {candidate_name} / "
            f"{review_name} / {artifact_name}\n输出根目录：{output_root}"
            f"\n限制：单章 {chapter_limit} bytes；总输入 {total_limit} bytes；"
            f"输出 {output_limit} bytes；超时 {timeout} 秒"
        ),
        "确认构建 metadata EPUB 候选？输入 yes 确认 > ",
        "Metadata EPUB candidate 已构建；请核对 build sidecar 与 Pandoc 检查结果。",
        "Metadata EPUB 候选构建未完成",
        process_runner,
        input_fn,
        output,
    )


def _run_epub_candidate(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        input_root = _prompt_path(
            input_fn,
            "已审核译文输入根目录",
            _project_default(project_context, "translation_root"),
        )
        catalog = _prompt_path(input_fn, "显式有序 EPUB catalog JSON 路径")
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        )
        output_root = _prompt_path(input_fn, "EPUB candidate 输出根目录")
        pandoc = _text_with_default(input_fn, "Pandoc 可执行文件", "pandoc")
        chapter_limit_text = _text_with_default(
            input_fn,
            "单章最大字节数",
            "16777216",
        )
        total_limit_text = _text_with_default(
            input_fn,
            "全部章节最大字节数",
            "1073741824",
        )
        output_limit_text = _text_with_default(
            input_fn,
            "EPUB 最大输出字节数",
            "1073741824",
        )
        timeout_text = _text_with_default(input_fn, "Pandoc 超时秒数", "120")
    except KeyboardInterrupt:
        print("已取消 EPUB 候选构建。", file=output)
        return
    if not all((input_root, catalog, source_root, output_root, pandoc)):
        print("必填项为空，已取消 EPUB 候选构建。", file=output)
        return
    try:
        chapter_limit = _positive_integer(chapter_limit_text, maximum=1_073_741_824)
        total_limit = _positive_integer(total_limit_text, maximum=1_073_741_824)
        output_limit = _positive_integer(output_limit_text, maximum=1_073_741_824)
        timeout = _positive_integer(timeout_text, maximum=86_400)
    except ValueError:
        print("EPUB 字节上限或超时值超出有效范围；未启动构建。", file=output)
        return
    arguments = [
        "--input-root",
        input_root,
        "--catalog",
        catalog,
        "--source-root",
        source_root,
        "--source-manifest",
        manifest,
        "--output-root",
        output_root,
        "--pandoc",
        pandoc,
        "--max-chapter-bytes",
        str(chapter_limit),
        "--max-total-bytes",
        str(total_limit),
        "--max-output-bytes",
        str(output_limit),
        "--timeout-seconds",
        str(timeout),
    ]
    summary = (
        "将只读显式 EPUB catalog、所选译文 Markdown 与来源 manifest，"
        "按 Pandoc 精确版本和给定资源上限创建新的 candidate.epub 与哈希 sidecar；"
        "该产物不是已审核或可发行 EPUB，不调用 Provider。输出目录可能自动创建，"
        "同一 work/build ID 的现存候选不会覆盖。"
        f"\n译文输入：{input_root}\ncatalog：{catalog}"
        f"\n来源：{source_root} / {manifest}\n输出根目录：{output_root}"
        f"\n限制：单章 {chapter_limit} bytes；总输入 {total_limit} bytes；"
        f"输出 {output_limit} bytes；超时 {timeout} 秒"
    )
    _run_confirmed_action(
        "build_epub_candidate.py",
        arguments,
        summary,
        "确认构建此 EPUB 候选？输入 yes 确认 > ",
        "EPUB candidate 已构建；请核对 build sidecar 和 Pandoc 结构检查结果。",
        "EPUB 候选构建未完成",
        process_runner,
        input_fn,
        output,
    )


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


def _nonnegative_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise ValueError from exc
    if parsed < 0 or not math.isfinite(parsed):
        raise ValueError
    return parsed


def _positive_float(value: str) -> float:
    parsed = _nonnegative_float(value)
    if parsed <= 0:
        raise ValueError
    return parsed


def _prompt_knowledge_cost_settings(
    input_fn: Callable[[str], str],
) -> tuple[float | None, float | None, str | None, float | None]:
    input_rate = input_fn(
        "输入单价/百万 tokens（留空=不估算费用、无费用上限）> "
    ).strip()
    if not input_rate:
        return None, None, None, None

    input_price = _nonnegative_float(input_rate)
    output_price = _nonnegative_float(
        input_fn(
            "输出单价/百万 tokens（与输入单价使用相同费用单位）> "
        ).strip()
    )
    cost_unit = normalize_cost_unit(
        input_fn("费用单位（如 USD、CNY 或 credits）> ").strip()
    )
    cost_limit = input_fn(
        f"本次本地估算费用上限（{cost_unit}；留空=不设上限）> "
    ).strip()
    max_estimated_cost = (
        _positive_float(cost_limit) if cost_limit else None
    )
    return input_price, output_price, cost_unit, max_estimated_cost


def _append_knowledge_cost_arguments(
    arguments: list[str],
    *,
    input_price: float | None,
    output_price: float | None,
    cost_unit: str | None,
    max_estimated_cost: float | None,
) -> None:
    if input_price is None:
        return
    arguments.extend(
        (
            "--cost-unit",
            cost_unit,
            "--input-price-per-million-tokens",
            str(input_price),
            "--output-price-per-million-tokens",
            str(output_price),
        )
    )
    if max_estimated_cost is not None:
        arguments.extend(
            ("--max-estimated-cost", str(max_estimated_cost))
        )


def _expected_knowledge_cost_estimate(
    *,
    input_price: float | None,
    output_price: float | None,
    cost_unit: str | None,
    max_estimated_cost: float | None,
    max_input_tokens_per_request: int,
    max_output_tokens_per_request: int,
    max_provider_calls: int,
) -> dict | None:
    if input_price is None:
        return None
    return estimate_knowledge_cost_budget(
        cost_unit=cost_unit,
        input_price_per_million_tokens=input_price,
        output_price_per_million_tokens=output_price,
        max_estimated_cost=max_estimated_cost,
        max_input_tokens_per_request=max_input_tokens_per_request,
        max_output_tokens_per_request=max_output_tokens_per_request,
        max_provider_calls=max_provider_calls,
    )


def _knowledge_cost_settings_summary(
    *,
    input_price: float | None,
    output_price: float | None,
    cost_unit: str | None,
    max_estimated_cost: float | None,
) -> str:
    if input_price is None:
        return (
            "费用估算=未知（未提供渠道费率），"
            "本地费用上限=不设；Provider 实际账单未知"
        )
    cap = (
        "不设"
        if max_estimated_cost is None
        else f"{max_estimated_cost} {cost_unit}"
    )
    return (
        f"费率={input_price}/{output_price} {cost_unit}/百万 tokens，"
        f"本地费用上限={cap}；Provider 实际账单未知"
    )


def _knowledge_cost_report_summary(cost_report: dict | None) -> str:
    if cost_report is None:
        return (
            "\n费用估算未知（未提供渠道费率）；本地费用上限不设，"
            "Provider 实际账单未知。"
        )
    estimate = cost_report["estimated_cost_at_request_limits"]
    unit = cost_report["cost_unit"]
    cap = cost_report["max_estimated_cost"]
    cap_text = "不设本地上限" if cap is None else f"本地上限 {cap} {unit}"
    return (
        f"\n按请求 token 上限估算：{estimate} {unit}；{cap_text}。"
        "Provider 实际账单未知。"
    )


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


def _resolve_private_evaluation_dataset(path_text: str) -> Path:
    if not path_text.strip():
        raise ValueError("Evaluation dataset path is empty.")
    candidate = Path(path_text)
    if _is_reparse_point(candidate):
        raise ValueError("Evaluation dataset must not be a link.")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_file():
        raise ValueError("Evaluation dataset must be a regular file.")
    repository = REPO_ROOT.resolve(strict=True)
    try:
        common = os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(resolved)),
            )
        )
    except ValueError:
        common = ""
    if common == os.path.normcase(str(repository)):
        raise ValueError("Evaluation dataset must be outside the repository.")
    return resolved


def _resolve_private_evaluation_output_directory(path_text: str) -> Path:
    if not path_text.strip():
        raise ValueError("Evaluation output directory is empty.")
    candidate = Path(path_text)
    if not candidate.is_absolute():
        raise ValueError("Evaluation output directory must be absolute.")
    if _is_reparse_point(candidate):
        raise ValueError("Evaluation output directory must not be a link.")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_dir():
        raise ValueError("Evaluation output must be an existing directory.")
    repository = REPO_ROOT.resolve(strict=True)
    try:
        common = os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(resolved)),
            )
        )
    except ValueError:
        common = ""
    if common == os.path.normcase(str(repository)):
        raise ValueError("Evaluation output directory must be outside the repository.")
    return resolved


def _resolve_private_new_file(path_text: str) -> Path:
    if not path_text.strip():
        raise ValueError("Output path is empty.")
    candidate = Path(path_text)
    if not candidate.is_absolute() or not candidate.name:
        raise ValueError("Output path must be absolute.")
    if _is_reparse_point(candidate.parent) or not candidate.parent.is_dir():
        raise ValueError("Output parent must be an existing, non-linked directory.")
    parent = candidate.parent.resolve(strict=True)
    target = resolve_child_path(str(parent), candidate.name, allow_missing=True)
    if _is_reparse_point(target) or target.exists():
        raise ValueError("Output path already exists or is linked.")
    repository = REPO_ROOT.resolve(strict=True)
    try:
        common = os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(target)),
            )
        )
    except ValueError:
        common = ""
    if common == os.path.normcase(str(repository)):
        raise ValueError("Output path must be outside the repository.")
    return target


def _resolve_private_new_directory(path_text: str) -> Path:
    if not path_text.strip():
        raise ValueError("Output directory path is empty.")
    candidate = Path(path_text)
    if not candidate.is_absolute() or not candidate.name:
        raise ValueError("Output directory must be an absolute new path.")
    if _is_reparse_point(candidate.parent) or not candidate.parent.is_dir():
        raise ValueError("Output parent must be an existing, non-linked directory.")
    parent = candidate.parent.resolve(strict=True)
    target = resolve_child_path(str(parent), candidate.name, allow_missing=True)
    if target.exists() or _is_reparse_point(target):
        raise ValueError("Output directory already exists or is linked.")
    repository = REPO_ROOT.resolve(strict=True)
    try:
        common = os.path.commonpath(
            (
                os.path.normcase(str(repository)),
                os.path.normcase(str(target)),
            )
        )
    except ValueError:
        common = ""
    if common == os.path.normcase(str(repository)):
        raise ValueError("Output directory must be outside the repository.")
    return target


def _prompt_path(
    input_fn: Callable[[str], str],
    prompt: str,
    default: str | None = None,
) -> str:
    if default:
        return _text_with_default(input_fn, prompt, default)
    return input_fn(f"{prompt}（留空取消）> ").strip()


_RELATIVE_PATH_ARGUMENTS = frozenset(
    {
        "--ai-index",
        "--bundle-set",
        "--catalog",
        "--checkpoint",
        "--edition-manifest",
        "--manifest",
    }
)


def _normalize_relative_path_arguments(arguments: list[str]) -> list[str]:
    normalized = list(arguments)
    for index, option in enumerate(normalized[:-1]):
        if option not in _RELATIVE_PATH_ARGUMENTS:
            continue
        value = normalized[index + 1]
        windows_path = PureWindowsPath(value)
        if windows_path.drive or windows_path.root:
            continue
        normalized[index + 1] = value.replace("\\", "/")
    return normalized


def _join_path_preserving_style(root: str, child: str) -> str:
    windows_path = PureWindowsPath(root)
    if windows_path.drive or windows_path.root or ("\\" in root and "/" not in root):
        return str(windows_path / child)
    return str(Path(root) / child)


def _process_runner_with_relative_path_normalization(
    process_runner: Callable[..., subprocess.CompletedProcess],
) -> Callable[..., subprocess.CompletedProcess]:
    def run(arguments, *args, **kwargs):
        if isinstance(arguments, (list, tuple)):
            arguments = _normalize_relative_path_arguments(list(arguments))
        return process_runner(arguments, *args, **kwargs)

    return run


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


def _select_knowledge_artifact(
    input_fn: Callable[[str], str],
    output: TextIO,
) -> str | None:
    return select_option(
        "知识类型",
        (
            ("glossary", "术语表 Glossary"),
            ("summary", "全书概要"),
        ),
        input_fn=input_fn,
        output=output,
    )


def _run_knowledge_review_prepare(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        artifact_kind = _select_knowledge_artifact(input_fn, output)
        if artifact_kind is None:
            print("已取消知识审核模板准备。", file=output)
            return
        knowledge_root = _prompt_path(
            input_fn,
            "候选知识目录",
            _project_default(project_context, "knowledge_root"),
        )
        filename = input_fn("新待审回执文件名（相对知识目录）> ").strip()
    except KeyboardInterrupt:
        print("已取消知识审核模板准备。", file=output)
        return
    if not knowledge_root or not filename:
        print("必填项为空，已取消知识审核模板准备。", file=output)
        return
    if Path(filename).name != filename or filename in {".", ".."}:
        print("回执必须是知识目录中的单个文件名；未启动工具。", file=output)
        return
    if artifact_kind == "glossary":
        script_name = "apply_knowledge_review.py"
        arguments = [
            "--knowledge-root",
            knowledge_root,
            "--create-template",
            filename,
        ]
        summary = (
            "将读取术语表候选及 provenance，按候选字节摘要排他创建所有决定均为 pending 的人工审核模板；"
            "不读取章节正文、不调用 Provider，模板自身不能发布术语表。"
        )
    else:
        script_name = "apply_story_summary_review.py"
        arguments = [
            "--knowledge-root",
            knowledge_root,
            "--create-template",
            filename,
        ]
        summary = (
            "将读取全书概要及来源 provenance，按候选字节摘要排他创建 pending 人工审核模板；"
            "不调用 Provider，模板自身不能发布概要。"
        )
    _run_confirmed_action(
        script_name,
        arguments,
        f"{summary}\n知识目录：{knowledge_root}\n新回执：{filename}",
        "确认创建待审回执？输入 yes 确认 > ",
        "知识人工审核模板已创建；需由审核者填写决定与理由后才能发布。",
        "知识人工审核模板未创建",
        process_runner,
        input_fn,
        output,
    )


def _run_knowledge_publish(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        artifact_kind = _select_knowledge_artifact(input_fn, output)
        if artifact_kind is None:
            print("已取消知识发布。", file=output)
            return
        knowledge_root = _prompt_path(
            input_fn,
            "候选知识目录",
            _project_default(project_context, "knowledge_root"),
        )
        receipt = input_fn("已完成的审核回执文件名> ").strip()
        output_name = input_fn("新 reviewed artifact 文件名> ").strip()
        source_root = _prompt_path(
            input_fn,
            "来源归档根目录",
            _project_default(project_context, "source_root"),
        )
        manifest = _text_with_default(
            input_fn,
            "来源 manifest 相对路径",
            _project_default(project_context, "manifest", "source_manifest.json"),
        )
        source_input_root = _prompt_path(
            input_fn,
            "已核验 AI 输入根目录（可选）",
            _project_default(project_context, "ai_root"),
        )
        bundle_scope = None
        if artifact_kind == "glossary":
            bundle_scope = select_option(
                "术语表来源范围",
                (
                    ("full-book", "核验完整 AI book bundle"),
                    ("chapter-local", "核验候选声明的局部来源"),
                ),
                default="full-book",
                input_fn=input_fn,
                output=output,
            )
            if bundle_scope is None:
                print("已取消知识发布。", file=output)
                return
            if bundle_scope == "full-book":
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
                edition_manifest = _text_with_default(
                    input_fn,
                    "双版本 manifest 相对路径",
                    _project_default(
                        project_context,
                        "edition_manifest",
                        "source_editions_manifest.json",
                    ),
                )
            else:
                catalog = checkpoint = bundle_set = human_root = ai_root = ""
                edition_manifest = ""
    except KeyboardInterrupt:
        print("已取消知识发布。", file=output)
        return
    if not all((knowledge_root, receipt, output_name, source_root, manifest)):
        print("必填项为空，已取消知识发布。", file=output)
        return
    if any(
        Path(name).name != name or name in {".", ".."}
        for name in (receipt, output_name)
    ):
        print("审核回执与输出必须是知识目录中的单个文件名；未启动工具。", file=output)
        return

    if artifact_kind == "glossary":
        if bundle_scope == "full-book" and not all(
            (catalog, checkpoint, bundle_set, human_root, ai_root, edition_manifest)
        ):
            print("完整 book bundle 参数不完整；未启动发布。", file=output)
            return
        arguments = [
            "--knowledge-root",
            knowledge_root,
            "--source-root",
            source_root,
            "--manifest",
            manifest,
            "--review",
            receipt,
            "--output",
            output_name,
        ]
        if bundle_scope == "full-book":
            arguments.extend(
                (
                    "--require-full-book-coverage",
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
                )
            )
        summary = (
            "将复核术语候选、回执、来源证据和当前 manifest；"
            "完整全书模式还会加载并验证当前 AI book bundle。"
            "只有所有术语决定及来源门禁通过才会排他创建 reviewed glossary；"
            "检查过程会读取被引用的本地来源正文，不调用 Provider。"
        )
        script_name = "apply_knowledge_review.py"
    else:
        if not output_name.lower().endswith(".json"):
            print("已审核概要输出文件名必须以 .json 结尾；未启动工具。", file=output)
            return
        arguments = [
            "--knowledge-root",
            knowledge_root,
            "--source-root",
            source_root,
            "--manifest",
            manifest,
            "--review",
            receipt,
            "--output",
            output_name,
        ]
        if source_input_root:
            arguments.extend(("--source-input-root", source_input_root))
        summary = (
            "将验证概要候选/来源 provenance、人工批准回执和当前 source manifest，"
            "读取来源正文重验版本与 claim evidence 后排他创建 reviewed summary bundle；"
            "不调用 Provider。"
        )
        script_name = "apply_story_summary_review.py"
    _run_confirmed_action(
        script_name,
        arguments,
        (
            f"{summary}\n知识目录：{knowledge_root}\n来源根目录：{source_root}"
            f"\n审核回执：{receipt}\n新输出：{output_name}"
        ),
        "确认创建已批准知识 artifact？输入 yes 确认 > ",
        "已批准知识 artifact 已创建；请核对来源摘要和输出路径。",
        "知识发布未完成",
        process_runner,
        input_fn,
        output,
    )


def _confirm_approximate_tokenizer(
    capability: dict,
    *,
    scope: str,
    input_fn: Callable[[str], str] | None,
    output: TextIO,
) -> dict | bool:
    if capability.get("tokenizer_compatibility", "exact") != "approximate":
        return capability
    print(
        f"近似 tokenizer：{capability.get('tokenizer_source_model_id')} "
        f"用于估算 {capability['model_id']}。这不代表两者计数相同，"
        f"只对本次{scope}生效。",
        file=output,
    )
    if input_fn is None:
        print("未显式接受 approximate；已停止。", file=output)
        return False
    try:
        confirmation = input_fn("本次明确允许 approximate？输入 yes 确认 > ")
    except KeyboardInterrupt:
        print("已取消 approximate 使用。", file=output)
        return False
    if confirmation.strip().casefold() != "yes":
        print("未接受 approximate；已停止。", file=output)
        return False
    return capability


def _knowledge_capability_for_cli(
    output: TextIO,
    input_fn: Callable[[str], str] | None = None,
) -> dict | None | bool:
    try:
        profile_path = Path(default_profile_path())
        try:
            profile_mode = profile_path.lstat().st_mode
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise ValueError("API_DIAG_PROFILE_UNREADABLE") from exc
        if not stat.S_ISREG(profile_mode):
            raise ValueError("API_DIAG_PROFILE_NOT_REGULAR")
        try:
            return load_api_profile_knowledge_capability(profile_path)
        except ValueError as exc:
            if str(exc) != "API_DIAG_TOKENIZER_APPROXIMATE":
                raise
            capability = load_api_profile_knowledge_capability(
                profile_path,
                allow_approximate_tokenizer=True,
            )
            return _confirm_approximate_tokenizer(
                capability,
                scope="知识预算估算或有界知识抽取",
                input_fn=input_fn,
                output=output,
            )
    except (OSError, TypeError, ValueError) as exc:
        code = str(exc)
        if not re.fullmatch(r"API_DIAG_[A-Z_]+", code):
            code = "API_DIAG_CAPABILITY_UNAVAILABLE"
        print(
            f"无法将知识职责绑定到已登记的 API 能力（{code}）；"
            "未启动预检或 Provider。请先通过 /api 和 /api-capabilities 检查。",
            file=output,
        )
        return False


def _expected_knowledge_capability_arguments(capability: dict) -> list[str]:
    names = {
        "provider_id": "--expected-provider-id",
        "endpoint_sha256": "--expected-endpoint-sha256",
        "protocol": "--expected-protocol",
        "capability_sha256": "--expected-capability-sha256",
    }
    return [
        argument
        for field, name in names.items()
        for argument in (name, capability[field])
    ]


def _knowledge_capability_is_current(capability: dict) -> bool:
    try:
        if capability.get("tokenizer_compatibility") == "approximate":
            current = load_api_profile_knowledge_capability(
                default_profile_path(),
                allow_approximate_tokenizer=True,
            )
        else:
            current = load_api_profile_knowledge_capability(
                default_profile_path()
            )
    except (OSError, TypeError, ValueError):
        return False
    return current == capability


def _api_role_capability_for_cli(
    role: str,
    output: TextIO,
    input_fn: Callable[[str], str] | None = None,
) -> dict | None | bool:
    try:
        profile_path = Path(default_profile_path())
        try:
            profile_mode = profile_path.lstat().st_mode
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise ValueError("API_DIAG_PROFILE_UNREADABLE") from exc
        if not stat.S_ISREG(profile_mode):
            raise ValueError("API_DIAG_PROFILE_NOT_REGULAR")
        try:
            return load_api_profile_role_capability(
                profile_path,
                role=role,
            )
        except ValueError as exc:
            if str(exc) != "API_DIAG_TOKENIZER_APPROXIMATE":
                raise
            capability = load_api_profile_role_capability(
                profile_path,
                role=role,
                allow_approximate_tokenizer=True,
            )
            return _confirm_approximate_tokenizer(
                capability,
                scope="候选知识证据审核的预算估算或执行",
                input_fn=input_fn,
                output=output,
            )
    except (OSError, TypeError, ValueError) as exc:
        code = str(exc)
        if not re.fullmatch(r"API_DIAG_[A-Z_]+", code):
            code = "API_DIAG_CAPABILITY_UNAVAILABLE"
        print(
            f"无法将 {role} 职责绑定到已登记的 API 能力（{code}）；"
            "未启动预检或 Provider。请先通过 /api 和 /api-capabilities 检查。",
            file=output,
        )
        return False


def _expected_api_role_capability_arguments(capability: dict) -> list[str]:
    fields = {
        "provider_id": "--expected-provider-id",
        "endpoint_sha256": "--expected-endpoint-sha256",
        "protocol": "--expected-protocol",
        "capability_sha256": "--expected-capability-sha256",
    }
    return [
        argument
        for field, name in fields.items()
        for argument in (name, capability[field])
    ]


def _api_role_capability_is_current(capability: dict, role: str) -> bool:
    try:
        if capability.get("tokenizer_compatibility") == "approximate":
            current = load_api_profile_role_capability(
                default_profile_path(),
                role=role,
                allow_approximate_tokenizer=True,
            )
        else:
            current = load_api_profile_role_capability(
                default_profile_path(),
                role=role,
            )
    except (OSError, TypeError, ValueError):
        return False
    return current == capability


def _run_knowledge_plan(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    capability = _knowledge_capability_for_cli(output, input_fn)
    if capability is False:
        return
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
        if capability is None:
            tokenizer_json = input_fn("匹配模型的 tokenizer.json 路径 > ").strip()
            model_id = input_fn("本次声明的模型 ID > ").strip()
        else:
            tokenizer_json = capability["tokenizer_path"]
            model_id = capability["model_id"]
            context_window_tokens = capability["context_window_tokens"]
            max_input_tokens = capability["max_input_tokens"]
            max_output_tokens = capability["max_output_tokens"]
        max_input_characters = _positive_integer(
            input_fn("最大输入字符数 > ").strip()
        )
        if capability is None:
            context_window_tokens = _positive_integer(
                input_fn("context window tokens > ").strip()
            )
            max_input_tokens = None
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
        (
            input_price,
            output_price,
            cost_unit,
            max_estimated_cost,
        ) = _prompt_knowledge_cost_settings(input_fn)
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
        print("预算参数或费用单位无效；未启动预检。", file=output)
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
    ]
    if context_window_tokens is not None:
        arguments.extend(
            ("--context-window-tokens", str(context_window_tokens))
        )
    if max_input_tokens is not None:
        arguments.extend(("--max-input-tokens", str(max_input_tokens)))
    arguments.extend(
        (
            "--max-output-tokens",
            str(max_output_tokens),
            "--safety-margin-tokens",
            str(safety_margin_tokens),
            "--message-overhead-tokens",
            str(message_overhead_tokens),
            "--max-provider-calls",
            str(max_provider_calls),
        )
    )
    _append_knowledge_cost_arguments(
        arguments,
        input_price=input_price,
        output_price=output_price,
        cost_unit=cost_unit,
        max_estimated_cost=max_estimated_cost,
    )
    if capability is not None:
        arguments.append("--require-registered-capability")
        if capability.get("tokenizer_compatibility") == "approximate":
            arguments.append("--allow-approximate-tokenizer")
        capability_summary = (
            f"\n已绑定 API 能力登记：{capability['provider_id']} / {model_id} / "
            f"{capability['protocol']}（来源类型={capability['source_kind']}；"
            "登记声明未经在线验证）"
            + (
                f"\n本次按用户确认使用 approximate tokenizer，来源模型 "
                f"{capability.get('tokenizer_source_model_id')}；"
                "估算可能偏离服务端计数。"
                if capability.get("tokenizer_compatibility") == "approximate"
                else ""
            )
        )
    else:
        capability_summary = (
            f"\n模型仅按调用者声明：{model_id}；当前无向导 profile，"
            "端点、模型匹配与能力未验证。"
        )
    summary = (
        "将本地读取并验证所选 AI bundle 和 tokenizer，计算分批 token/调用计划；"
        "不读取凭据、不联网、不写候选或其他文件、不输出原文。"
        f"{capability_summary}"
        f"\n归档：{source_root}\ncatalog：{catalog}\ncheckpoint：{checkpoint}"
        f"\nbundle-set：{bundle_set}\nmanifests：{manifest} / {edition_manifest}"
        f"\n人读版：{human_root}\nAI 版：{ai_root}"
    )
    summary += (
            f"\ntokenizer：{tokenizer_json}"
            if capability is None
            else ""
    )
    summary += (
        f"\n限制：characters={max_input_characters}, context={context_window_tokens}, "
        f"output={max_output_tokens}, safety={safety_margin_tokens}, "
        f"message_overhead={message_overhead_tokens}, calls={max_provider_calls}; "
        + _knowledge_cost_settings_summary(
            input_price=input_price,
            output_price=output_price,
            cost_unit=cost_unit,
            max_estimated_cost=max_estimated_cost,
        )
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
    capability = _knowledge_capability_for_cli(output, input_fn)
    if capability is False:
        return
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
        if capability is None:
            tokenizer_json = input_fn("匹配模型的 tokenizer.json 路径 > ").strip()
            model_id = input_fn("计划使用的实际请求模型 ID > ").strip()
            max_input_tokens = None
        else:
            tokenizer_json = capability["tokenizer_path"]
            model_id = capability["model_id"]
            context_window_tokens = capability["context_window_tokens"]
            max_input_tokens = capability["max_input_tokens"]
            max_output_tokens = capability["max_output_tokens"]
        max_input_characters = _positive_integer(
            input_fn("最大输入字符数 > ").strip()
        )
        if capability is None:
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
        (
            input_price,
            output_price,
            cost_unit,
            max_estimated_cost,
        ) = _prompt_knowledge_cost_settings(input_fn)
        candidate_id = input_fn(
            "Knowledge/Candidates 下的运行 ID（可用于恢复）> "
        ).strip()
    except KeyboardInterrupt:
        print("已取消全书知识候选生成。", file=output)
        return
    except ValueError:
        print("预算参数或费用单位无效；未启动预检。", file=output)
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
    try:
        unresolved_synthesis_requests = find_unresolved_synthesis_requests(
            candidate_dir
        )
    except (OSError, ValueError):
        print("候选运行账本无效；未启动预检或 Provider 调用。", file=output)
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
        "--max-output-tokens",
        str(max_output_tokens),
        "--safety-margin-tokens",
        str(safety_margin_tokens),
        "--message-overhead-tokens",
        str(message_overhead_tokens),
        "--max-provider-calls",
        str(max_provider_calls),
    ]
    _append_knowledge_cost_arguments(
        plan_arguments,
        input_price=input_price,
        output_price=output_price,
        cost_unit=cost_unit,
        max_estimated_cost=max_estimated_cost,
    )
    if context_window_tokens is not None:
        plan_arguments.extend(
            ("--context-window-tokens", str(context_window_tokens))
        )
    if max_input_tokens is not None:
        plan_arguments.extend(("--max-input-tokens", str(max_input_tokens)))
    if capability is not None:
        plan_arguments.append("--require-registered-capability")
        if capability.get("tokenizer_compatibility") == "approximate":
            plan_arguments.append("--allow-approximate-tokenizer")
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
        expected_input_token_limit = validate_batch_budget(
            context_window_tokens=context_window_tokens,
            max_input_tokens=max_input_tokens,
            max_output_tokens=max_output_tokens,
            safety_margin_tokens=safety_margin_tokens,
            message_overhead_tokens=message_overhead_tokens,
        )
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
            or report.get("model_id") != model_id
            or report.get("max_input_tokens_per_request")
            != expected_input_token_limit
            or report.get("max_output_tokens_per_request") != max_output_tokens
            or report.get("max_provider_calls") != max_provider_calls
            or report.get("model_id_source")
            != (
                "saved_api_profile_capability_registry"
                if capability is not None
                else "caller_declared_not_verified"
            )
            or report.get("api_capability")
            != (
                {
                    "provider_id": capability["provider_id"],
                    "endpoint_sha256": capability["endpoint_sha256"],
                    "protocol": capability["protocol"],
                    "capability_sha256": capability["capability_sha256"],
                    **(
                        {
                            "tokenizer_compatibility": "approximate",
                            "tokenizer_source_model_id": capability[
                                "tokenizer_source_model_id"
                            ],
                            "tokenizer_artifact_id": capability[
                                "tokenizer_artifact_id"
                            ],
                        }
                        if capability is not None
                        and capability.get("tokenizer_compatibility")
                        == "approximate"
                        else {}
                    ),
                }
                if capability is not None
                else None
            )
            or (
                capability is not None
                and capability.get("tokenizer_compatibility") == "approximate"
                and (
                    report.get("tokenizer_compatibility") != "approximate"
                    or report.get("tokenizer_source_model_id")
                    != capability["tokenizer_source_model_id"]
                    or report.get("tokenizer_artifact_id")
                    != capability["tokenizer_artifact_id"]
                    or report.get("tokenizer_approximation_opt_in") is not True
                )
            )
        ):
            raise ValueError
        expected_cost_estimate = _expected_knowledge_cost_estimate(
            cost_unit=cost_unit,
            input_price=input_price,
            output_price=output_price,
            max_estimated_cost=max_estimated_cost,
            max_input_tokens_per_request=expected_input_token_limit,
            max_output_tokens_per_request=max_output_tokens,
            max_provider_calls=max_provider_calls,
        )
        if report.get("provider_cost_estimate") != expected_cost_estimate:
            raise ValueError
    except (TypeError, json.JSONDecodeError, ValueError):
        print("知识预算预检未返回有效报告；未启动 Provider 调用。", file=output)
        return

    capability_status = (
        f"\n能力登记绑定：{capability['provider_id']} / "
        f"{capability['protocol']}；登记值不是在线验证。"
        if capability is not None
        else "\n模型、tokenizer 与端点匹配仅为调用者声明，尚未核验。"
    )
    checkpoint_only_revalidation_available = (
        bool(unresolved_synthesis_requests)
        and all(
            item["status"]
            in {"response_checkpointed", "checkpoint_revalidated"}
            for item in unresolved_synthesis_requests
        )
    )
    next_action_summary = (
        "\n可选仅在本机复验已保存响应；若后续 synthesis round 缺少 checkpoint，流程会停止且不生成完整草稿。"
        "该路径不加载凭据、不发送原文或调用 Provider。"
        if checkpoint_only_revalidation_available
        else (
            "\n下一步会把日文来源文本与提取出的知识候选发送给所选 Provider，"
            "类别为 source_text 和 book_knowledge。"
            if not unresolved_synthesis_requests
            else "\n继续执行将使用当前候选运行中已有的本地 checkpoint；未保存响应的请求可能调用 Provider。"
        )
    )
    print(
        "预检通过："
        f"{report['episode_count']} 话，{report['paragraph_count']} 段，"
        f"{report['extraction_batch_count']} 个抽取批次，至少 "
        f"{report['minimum_provider_calls']} 次、最多 "
        f"{report['max_provider_calls']} 次请求。"
        f"{_knowledge_cost_report_summary(report['provider_cost_estimate'])}"
        f"\n模型：{model_id}；tokenizer SHA-256：{report['tokenizer_sha256']}"
        f"{capability_status}"
        f"\n候选目录：{candidate_dir}"
        f"{next_action_summary} "
        "无本地费用上限不代表费用为零；"
        "Provider 实际账单未知。单次未知响应会留下 intent 并阻止自动重发。",
        file=output,
    )
    retry_unknown_synthesis = False
    revalidate_synthesis_checkpoint = False
    if unresolved_synthesis_requests:
        request_ids = ", ".join(
            f"{item['request_id']} ({item['status']})"
            for item in unresolved_synthesis_requests
        )
        print(
            "发现未完成的综合请求："
            f"{request_ids}。原请求可能已送达；新请求会独立记录，"
            "可能造成重复处理与额外费用。费率和实际账单未知。",
            file=output,
        )
        if checkpoint_only_revalidation_available:
            print(
                "checkpoint yes 会沿已记录 retry 链复用保存的响应做本地重验并保留失败历史；"
                "只有所需 synthesis round 都有 checkpoint 时才会产出完整草稿。"
                "retry yes 会复用已本地验证的 checkpoint，并为缺失 round 新建关联请求；"
                "仍可能有重复处理与额外费用。",
                file=output,
            )
        try:
            if checkpoint_only_revalidation_available:
                confirmation = input_fn(
                    "输入 checkpoint yes 本地重验，或 retry yes 创建新 Provider 请求 > "
                ).strip().casefold()
            else:
                confirmation = input_fn(
                    "确认创建新的综合请求并接受重复处理风险？"
                    "输入 retry yes 确认 > "
                ).strip().casefold()
        except KeyboardInterrupt:
            print("已取消；Provider 未被调用。", file=output)
            return
        if confirmation == "checkpoint yes" and checkpoint_only_revalidation_available:
            revalidate_synthesis_checkpoint = True
        elif confirmation == "retry yes":
            retry_unknown_synthesis = True
        else:
            print("已取消综合重试；Provider 未被调用。", file=output)
            return
    if not revalidate_synthesis_checkpoint:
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

    if capability is not None and not _knowledge_capability_is_current(capability):
        print(
            "API profile 或能力登记已在预检后变化；请重新预检。"
            "未加载 API 凭据，也未调用 Provider。",
            file=output,
        )
        return

    if revalidate_synthesis_checkpoint:
        try:
            environment = load_saved_provider_configuration_environment()
        except (OSError, RuntimeError, ValueError) as exc:
            print(
                "无法读取本地重验所需的 API 路由配置 "
                f"({type(exc).__name__})；未加载凭据，也未调用 Provider。",
                file=output,
            )
            return
        if environment is None:
            print(
                "未发现已保存 API 路由配置；未加载凭据，也未调用 Provider。",
                file=output,
            )
            return

        def run_with_configuration(*args, **kwargs):
            kwargs["env"] = environment
            return process_runner(*args, **kwargs)

        provider_runner = run_with_configuration
    else:
        provider_runner = _process_runner_with_saved_profile(
            process_runner,
            input_fn,
            output,
            include_embedding_credentials=False,
            include_decision_credentials=False,
        )
        if provider_runner is None:
            return

    execution_arguments = [
        "--full-book",
        "--max-input-characters",
        str(max_input_characters),
        "--tokenizer-json",
        tokenizer_json,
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
    if retry_unknown_synthesis:
        execution_arguments.append("--retry-unknown-synthesis")
    if revalidate_synthesis_checkpoint:
        execution_arguments.append("--revalidate-synthesis-checkpoint")
    _append_knowledge_cost_arguments(
        execution_arguments,
        input_price=input_price,
        output_price=output_price,
        cost_unit=cost_unit,
        max_estimated_cost=max_estimated_cost,
    )
    if context_window_tokens is not None:
        execution_arguments.extend(
            ("--context-window-tokens", str(context_window_tokens))
        )
    if max_input_tokens is not None:
        execution_arguments.extend(("--max-input-tokens", str(max_input_tokens)))
    if capability is not None:
        execution_arguments.extend(
            _expected_knowledge_capability_arguments(capability)
        )
        if capability.get("tokenizer_compatibility") == "approximate":
            execution_arguments.append("--allow-approximate-tokenizer")
    try:
        result = provider_runner(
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
    capability = _api_role_capability_for_cli(
        "KNOWLEDGE_REVIEW_MODEL",
        output,
        input_fn,
    )
    if capability is False:
        return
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
        if capability is None:
            tokenizer_json = input_fn("匹配模型的 tokenizer.json 路径 > ").strip()
            model_id = input_fn("本次声明的审核模型 ID > ").strip()
            context_window_tokens = _positive_integer(
                input_fn("context window tokens > ").strip()
            )
            max_input_tokens = None
            max_output_tokens = _positive_integer(
                input_fn("每次最大输出 tokens > ").strip()
            )
        else:
            tokenizer_json = capability["tokenizer_path"]
            model_id = capability["model_id"]
            context_window_tokens = capability["context_window_tokens"]
            max_input_tokens = capability.get("max_input_tokens")
            max_output_tokens = capability["max_output_tokens"]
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
        (
            input_price,
            output_price,
            cost_unit,
            max_estimated_cost,
        ) = _prompt_knowledge_cost_settings(input_fn)
        if not tokenizer_json or not model_id:
            print("tokenizer 路径或模型 ID 为空，已取消知识候选审核预检。", file=output)
            return
    except KeyboardInterrupt:
        print("已取消知识候选审核预算预检。", file=output)
        return
    except ValueError:
        print("预算参数或费用单位无效；未启动预检。", file=output)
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
    _append_knowledge_cost_arguments(
        arguments,
        input_price=input_price,
        output_price=output_price,
        cost_unit=cost_unit,
        max_estimated_cost=max_estimated_cost,
    )
    if max_input_tokens is not None:
        max_input_index = arguments.index("--context-window-tokens")
        arguments[max_input_index:max_input_index] = [
            "--max-input-tokens",
            str(max_input_tokens),
        ]
    if capability is not None:
        arguments.extend(
            _expected_api_role_capability_arguments(capability)
        )
        if capability.get("tokenizer_compatibility") == "approximate":
            arguments.append("--allow-approximate-tokenizer")
    capability_summary = (
        f"\n知识审核职责 API 能力已登记：{capability['provider_id']} / "
        f"{model_id} / {capability['protocol']}；此登记是本地声明，"
        "不代表 endpoint 或模型能力已在线验证。"
        if capability is not None
        else f"\n模型仅按调用者声明：{model_id}；模型/tokenizer 匹配、"
        "endpoint 和费用均未核验。"
    )
    summary = (
        "将本地读取并验证当前完整 AI bundle、知识候选和 tokenizer，"
        "计算证据审核批次与 token 预算；不读取凭据、不联网、不写文件、"
        "不输出原文或候选证据段落。"
        + capability_summary
        + f"\n归档：{source_root}\ncatalog：{catalog}\ncheckpoint：{checkpoint}"
        + f"\nbundle-set：{bundle_set}\nmanifests：{manifest} / {edition_manifest}"
        + f"\n人读版：{human_root}\nAI 版：{ai_root}"
        + f"\n知识目录：{knowledge_root}\ntokenizer：{tokenizer_json}"
        + f"\n限制：context={context_window_tokens}, output={max_output_tokens}, "
        f"safety={safety_margin_tokens}, message_overhead={message_overhead_tokens}, "
        f"calls={max_provider_calls}; "
        + _knowledge_cost_settings_summary(
            input_price=input_price,
            output_price=output_price,
            cost_unit=cost_unit,
            max_estimated_cost=max_estimated_cost,
        )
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
    capability = _api_role_capability_for_cli(
        "KNOWLEDGE_REVIEW_MODEL",
        output,
        input_fn,
    )
    if capability is False:
        return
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
        if capability is None:
            tokenizer_json = input_fn(
                "匹配实际请求模型的 tokenizer.json 路径 > "
            ).strip()
            model_id = input_fn("实际请求模型 ID > ").strip()
            context_window_tokens = _positive_integer(
                input_fn("context window tokens > ").strip()
            )
            max_input_tokens = None
            max_output_tokens = _positive_integer(
                input_fn("每次最大输出 tokens > ").strip()
            )
        else:
            tokenizer_json = capability["tokenizer_path"]
            model_id = capability["model_id"]
            context_window_tokens = capability["context_window_tokens"]
            max_input_tokens = capability.get("max_input_tokens")
            max_output_tokens = capability["max_output_tokens"]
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
        (
            input_price,
            output_price,
            cost_unit,
            max_estimated_cost,
        ) = _prompt_knowledge_cost_settings(input_fn)
    except KeyboardInterrupt:
        print("已取消知识候选审核。", file=output)
        return
    except ValueError:
        print("预算参数或费用单位无效；未启动预检。", file=output)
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
    _append_knowledge_cost_arguments(
        arguments,
        input_price=input_price,
        output_price=output_price,
        cost_unit=cost_unit,
        max_estimated_cost=max_estimated_cost,
    )
    if max_input_tokens is not None:
        max_input_index = arguments.index("--context-window-tokens")
        arguments[max_input_index:max_input_index] = [
            "--max-input-tokens",
            str(max_input_tokens),
        ]
    if capability is not None:
        arguments.extend(
            _expected_api_role_capability_arguments(capability)
        )
        if capability.get("tokenizer_compatibility") == "approximate":
            arguments.append("--allow-approximate-tokenizer")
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
        expected_input_token_limit = validate_batch_budget(
            context_window_tokens=context_window_tokens,
            max_input_tokens=max_input_tokens,
            max_output_tokens=max_output_tokens,
            safety_margin_tokens=safety_margin_tokens,
            message_overhead_tokens=message_overhead_tokens,
        )
        expected_cost_estimate = _expected_knowledge_cost_estimate(
            cost_unit=cost_unit,
            input_price=input_price,
            output_price=output_price,
            max_estimated_cost=max_estimated_cost,
            max_input_tokens_per_request=expected_input_token_limit,
            max_output_tokens_per_request=max_output_tokens,
            max_provider_calls=max_provider_calls,
        )
        report = json.loads(plan_result.stdout)
        expected_capability = (
            {
                field: capability[field]
                for field in (
                    "provider_id",
                    "endpoint_sha256",
                    "protocol",
                    "capability_sha256",
                )
            }
            if capability is not None
            else None
        )
        if (
            not isinstance(report, dict)
            or report.get("status") != "plan_ready"
            or report.get("model_id") != model_id
            or report.get("model_id_source")
            != (
                "saved_api_profile_capability_registry"
                if capability is not None
                else "caller_declared_not_verified"
            )
            or (
                capability is not None
                and report.get("api_capability") != expected_capability
            )
            or type(report.get("review_candidate_count")) is not int
            or type(report.get("review_batch_count")) is not int
            or type(report.get("minimum_provider_calls")) is not int
            or report.get("max_input_tokens_per_request")
            != expected_input_token_limit
            or report.get("max_output_tokens_per_request")
            != max_output_tokens
            or report.get("max_provider_calls") != max_provider_calls
            or report.get("provider_cost_estimate")
            != expected_cost_estimate
            or not isinstance(report.get("tokenizer_sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", report["tokenizer_sha256"])
            or (
                capability is not None
                and capability.get("tokenizer_compatibility") == "approximate"
                and (
                    report.get("tokenizer_compatibility") != "approximate"
                    or report.get("tokenizer_source_model_id")
                    != capability["tokenizer_source_model_id"]
                    or report.get("tokenizer_artifact_id")
                    != capability["tokenizer_artifact_id"]
                    or report.get("tokenizer_approximation_opt_in") is not True
                )
            )
        ):
            raise ValueError
    except (TypeError, json.JSONDecodeError, ValueError):
        print("知识审核预检未返回有效报告；未启动 Provider 调用。", file=output)
        return

    review_route_summary = (
        f"\n知识审核职责 API 能力登记：{capability['provider_id']} / "
        f"{model_id} / {capability['protocol']}；未在线验证 endpoint 或服务能力。"
        if capability is not None
        else f"\n模型仅按调用者声明：{model_id}；模型/tokenizer 匹配、"
        "endpoint 和费用仍未核验。"
    )
    print(
        "预检通过："
        f"{report['review_candidate_count']} 项候选，"
        f"{report['review_batch_count']} 批，至少 "
        f"{report['minimum_provider_calls']} 次请求。"
        + review_route_summary
        + _knowledge_cost_report_summary(expected_cost_estimate)
        + f"\ntokenizer SHA-256：{report['tokenizer_sha256']}"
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
    if capability is not None and not _api_role_capability_is_current(
        capability,
        "KNOWLEDGE_REVIEW_MODEL",
    ):
        print(
            "知识审核职责 API 能力登记在预检后发生变化；Provider 未被调用。"
            "请重新运行审核预检。",
            file=output,
        )
        return

    provider_runner = _process_runner_with_saved_profile(
        process_runner,
        input_fn,
        output,
        include_embedding_credentials=False,
        include_decision_credentials=False,
    )
    if provider_runner is None:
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
        result = provider_runner(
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
            or not isinstance(execution_report.get("budget"), dict)
            or execution_report["budget"].get("provider_cost_estimate")
            != expected_cost_estimate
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


def _select_project_or_config(
    input_fn: Callable[[str], str],
    output: TextIO,
) -> tuple[str, str] | None:
    choice = select_option(
        "项目配置来源",
        (
            ("project", "使用 projects/ 下的项目名"),
            ("config", "使用显式 JSON 配置文件"),
        ),
        default="project",
        input_fn=input_fn,
        output=output,
    )
    if choice is None:
        return None
    if choice == "project":
        value = input_fn("项目目录名> ").strip()
        return ("--project", value) if value else None
    value = _prompt_path(input_fn, "项目 JSON 配置文件路径")
    return ("--config", value) if value else None


def _run_tm_embedding_candidate(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        config_arg = _select_project_or_config(input_fn, output)
        if config_arg is None:
            print("配置来源为空或已取消，未生成 TM 候选。", file=output)
            return
        output_name = _text_with_default(
            input_fn,
            "TM 目录中的新候选文件名",
            "translation_memory.reembedded.json",
        )
        batch_size_text = _text_with_default(input_fn, "嵌入批次大小", "50")
    except KeyboardInterrupt:
        print("已取消 TM 嵌入候选生成。", file=output)
        return
    if Path(output_name).name != output_name or not output_name.lower().endswith(".json"):
        print("候选输出必须是 TM 目录中的 .json 文件名；未启动工具。", file=output)
        return
    try:
        batch_size = _positive_integer(batch_size_text, maximum=512)
    except ValueError:
        print("嵌入批次大小必须为 1 至 512；未启动工具。", file=output)
        return
    arguments = [
        config_arg[0],
        config_arg[1],
        "--output",
        output_name,
        "--batch-size",
        str(batch_size),
    ]
    _run_confirmed_action(
        "rebuild_tm_embeddings.py",
        arguments,
        (
            "将从配置的 TM 选择并核验当前来源版本，向已配置 embedding Provider 发送所选原文段落，"
            "创建新嵌入候选。候选 create-only；不修改原 TM 或 reviewed snapshot。"
            "调用需要 source_text 授权，并可能产生费用；生成后仍需人工审核和显式切换。"
            f"\n配置：{config_arg[1]}\n候选文件：{output_name}\n批次大小：{batch_size}"
        ),
        "确认向 embedding Provider 发送 TM 原文并创建候选？输入 yes 确认 > ",
        "TM 嵌入候选已创建；请按回执核对摘要并进入人工审核。",
        "TM 嵌入候选未创建",
        process_runner,
        input_fn,
        output,
        provider_action=True,
        provider_environment="embedding",
    )


def _collect_tm_review_arguments(
    input_fn: Callable[[str], str],
    project_context: dict[str, str] | None,
    *,
    publish: bool,
) -> tuple[list[str], str] | None:
    tm_path = _prompt_path(
        input_fn,
        "当前 translation_memory.json 路径",
        _project_default(project_context, "tm_path"),
    )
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
    manifest = _text_with_default(
        input_fn,
        "来源 manifest 相对路径",
        _project_default(project_context, "manifest", "source_manifest.json"),
    )
    ai_root_default = _project_default(project_context, "ai_root")
    if ai_root_default:
        ai_root = (
            input_fn(
                f"AI edition 根目录（输入 - 按归档原文核验）"
                f" [{ai_root_default}] > "
            ).strip()
            or ai_root_default
        )
    else:
        ai_root = input_fn("AI edition 根目录（留空按归档原文核验）> ").strip()
    if ai_root == "-":
        ai_root = ""
    edition_manifest = ""
    ai_index = ""
    if ai_root:
        edition_manifest = _text_with_default(
            input_fn,
            "edition manifest 相对路径",
            _project_default(
                project_context,
                "edition_manifest",
                "source_editions_manifest.json",
            ),
        )
        ai_index = _text_with_default(
            input_fn,
            "AI edition 索引相对路径",
            _project_default(project_context, "ai_index", "catalog.json"),
        )
    if not all((tm_path, source_root, translation_root, manifest)):
        return None
    arguments = [
        "--tm",
        tm_path,
        "--source-root",
        source_root,
        "--translation-root",
        translation_root,
        "--manifest",
        manifest,
    ]
    if ai_root:
        arguments.extend(
            (
                "--ai-root",
                ai_root,
                "--edition-manifest",
                edition_manifest,
                "--ai-index",
                ai_index,
            )
        )
    if publish:
        receipt_name = input_fn("TM 目录中的已完成审核回执文件名> ").strip()
        output_name = input_fn("新 reviewed TM 快照文件名> ").strip()
        if not receipt_name or not output_name:
            return None
        if any(
            Path(name).name != name or name in {".", ".."}
            for name in (receipt_name, output_name)
        ):
            return None
        receipt = str(Path(tm_path).parent / receipt_name)
        arguments.extend(
            (
                "--review",
                receipt,
                "--output",
                output_name,
            )
        )
        details = (
            f"TM：{tm_path}\n来源：{source_root}\n译文：{translation_root}"
            f"\n回执：{receipt_name}\n新快照：{output_name}"
        )
    else:
        filename = input_fn("新 pending TM 审核模板文件名> ").strip()
        if (
            not filename
            or Path(filename).name != filename
            or filename in {".", ".."}
        ):
            return None
        arguments.extend(("--create-template", filename))
        details = (
            f"TM：{tm_path}\n来源：{source_root}\n译文：{translation_root}"
            f"\n新回执：{filename}"
        )
    if ai_root:
        details += (
            f"\nAI 版：{ai_root}\n版次 manifest：{edition_manifest}"
            f"\nAI 索引：{ai_index}"
        )
    return arguments, details


def _run_tm_review_prepare(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        collected = _collect_tm_review_arguments(
            input_fn,
            project_context,
            publish=False,
        )
    except KeyboardInterrupt:
        print("已取消 TM 审核模板准备。", file=output)
        return
    if collected is None:
        print("路径或文件名无效，已取消 TM 审核模板准备。", file=output)
        return
    arguments, details = collected
    _run_confirmed_action(
        "apply_tm_review.py",
        arguments,
        (
            "将读取 TM、当前 manifest、所选原文与译文以核验来源/候选摘要，"
            "再在 TM 文件所在目录排他创建全部为 pending 的回执；"
            "回执不包含原文/译文，也不作审核决定，不调用 Provider。"
            f"\n{details}"
        ),
        "确认创建 TM 人工审核回执？输入 yes 确认 > ",
        "TM 审核模板已创建；所有 pair 仍须人工给出决定。",
        "TM 审核模板未创建",
        process_runner,
        input_fn,
        output,
    )


def _run_tm_review_publish(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    project_context: dict[str, str] | None = None,
) -> None:
    try:
        collected = _collect_tm_review_arguments(
            input_fn,
            project_context,
            publish=True,
        )
    except KeyboardInterrupt:
        print("已取消 reviewed TM 快照发布。", file=output)
        return
    if collected is None:
        print("路径或文件名无效，已取消 reviewed TM 快照发布。", file=output)
        return
    arguments, details = collected
    _run_confirmed_action(
        "apply_tm_review.py",
        arguments,
        (
            "将按回执逐 pair 核对决定，重验当前 TM 摘要、来源/译文与 manifest，"
            "并排他创建独立 reviewed retrieval snapshot；原 TM 和现有快照不改写。"
            "该操作不调用 Provider；切换运行时检索仍需显式配置。"
            f"\n{details}"
        ),
        "确认创建 reviewed TM 快照？输入 yes 确认 > ",
        "reviewed TM 快照已创建；当前运行配置未自动切换。",
        "reviewed TM 快照未创建",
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


def _run_tm_ranking_evaluation(
    script_name: str,
    label: str,
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
    *,
    supports_human_scores: bool = False,
) -> None:
    human_score_labels_path = None
    query_groups_path = None
    try:
        raw_path = _prompt_path(
            input_fn,
            "仓库外的匿名评测 JSON 路径",
        )
        if not raw_path:
            print(f"已取消{label}。", file=output)
            return
        dataset_path = _resolve_private_evaluation_dataset(raw_path)
        split = select_option(
            "选择评测数据集",
            (
                ("development", "Development（默认，仅查看开发集）"),
                ("held_out", "Held-out（仅在方案和门槛冻结后查看）"),
            ),
            default="development",
            input_fn=input_fn,
            output=output,
        )
        if split is not None and supports_human_scores:
            human_score_text = input_fn(
                "可选的仓库外 0–4 人工评分 sidecar 路径（留空跳过）> "
            ).strip()
            if human_score_text:
                human_score_labels_path = _resolve_private_evaluation_dataset(
                    human_score_text
                )
        if split is not None:
            query_groups_text = input_fn(
                "可选的仓库外匿名章节分组 sidecar 路径（留空跳过区间估计）> "
            ).strip()
            if query_groups_text:
                query_groups_path = _resolve_private_evaluation_dataset(
                    query_groups_text
                )
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"{label}输入无效（{type(exc).__name__}）；未启动工具。", file=output)
        return
    except KeyboardInterrupt:
        print(f"已取消{label}。", file=output)
        return
    if split is None:
        print(f"已取消{label}。", file=output)
        return

    arguments = [str(dataset_path), "--split", split]
    if human_score_labels_path is not None:
        arguments.extend(
            ("--human-score-labels", str(human_score_labels_path))
        )
    if query_groups_path is not None:
        arguments.extend(("--query-groups", str(query_groups_path)))
    score_summary = (
        f"\n人工评分 sidecar：{human_score_labels_path}"
        if human_score_labels_path is not None
        else "\n人工评分 sidecar：未提供"
    )
    group_summary = (
        f"\n匿名章节分组 sidecar：{query_groups_path}"
        if query_groups_path is not None
        else "\n匿名章节分组 sidecar：未提供"
    )
    _run_confirmed_read_only_script(
        script_name,
        arguments,
        (
            f"将只读本机匿名评测数据，输出所选 {split} split 的聚合指标；"
            "不读取 API profile/凭据，不联网，不修改数据，也不输出 query/candidate ID。"
            f"\n数据集：{dataset_path}\nsplit：{split}{score_summary}{group_summary}"
        ),
        label,
        process_runner,
        input_fn,
        output,
    )


def _run_tm_model_ablation_evaluation(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    try:
        raw_paths = []
        for prompt in (
            "仓库外的匿名 Embedding baseline/candidate 排名 gold JSON",
            "仓库外的 baseline Embedding 对应 Decision gold JSON",
            "仓库外的 candidate Embedding 对应 Decision gold JSON",
        ):
            path_text = _prompt_path(input_fn, prompt)
            if not path_text:
                print("已取消 Gemini 联合评估。", file=output)
                return
            raw_paths.append(_resolve_private_evaluation_dataset(path_text))

        operation = select_option(
            "选择联合评测操作",
            (
                ("development", "Development（仅查看开发集）"),
                ("freeze-development", "复核报告并冻结 development"),
                ("held_out", "冻结后一次性评估 held-out"),
            ),
            default="development",
            input_fn=input_fn,
            output=output,
        )
        if operation is None:
            print("已取消 Gemini 联合评估。", file=output)
            return

        split = "held_out" if operation == "held_out" else "development"
        state_directory = None
        if operation != "development":
            state_text = _prompt_path(
                input_fn,
                "仓库外已有的私有冻结/评测状态目录",
            )
            if not state_text:
                print("已取消 Gemini 联合评估。", file=output)
                return
            state_directory = _resolve_private_evaluation_output_directory(
                state_text
            )

        query_groups_path = None
        query_groups_text = input_fn(
            "可选的仓库外匿名章节分组 sidecar 路径（留空跳过区间估计）> "
        ).strip()
        if query_groups_text:
            query_groups_path = _resolve_private_evaluation_dataset(
                query_groups_text
            )
    except (OSError, RuntimeError, ValueError) as exc:
        print(
            f"Gemini 联合评估输入无效（{type(exc).__name__}）；未启动工具。",
            file=output,
        )
        return
    except KeyboardInterrupt:
        print("已取消 Gemini 联合评估。", file=output)
        return

    arguments = [str(path) for path in raw_paths]
    arguments.extend(("--split", split))
    if operation == "freeze-development":
        arguments.append("--freeze-development")
    if state_directory is not None:
        arguments.extend(("--state-directory", str(state_directory)))
    if query_groups_path is not None:
        arguments.extend(("--query-groups", str(query_groups_path)))
    group_summary = (
        f"\n匿名章节分组 sidecar：{query_groups_path}"
        if query_groups_path is not None
        else "\n匿名章节分组 sidecar：未提供"
    )
    if operation == "development":
        operation_summary = (
            "只读 development gold 并输出聚合指标；"
            "不读取 API profile/凭据、不联网、不修改文件。"
        )
    elif operation == "freeze-development":
        operation_summary = (
            "复核 development-only 聚合报告；脚本会要求输入 "
            "FREEZE DEVELOPMENT，并在仓库外状态目录排他创建冻结记录。"
        )
    else:
        operation_summary = (
            "校验冻结记录及 held-out-only gold；脚本会要求输入 "
            "RUN HELD_OUT ONCE，并在仓库外状态目录排他创建结果记录。"
            "同一状态目录下不能重复运行。"
        )
    _run_confirmed_read_only_script(
        "evaluate_tm_model_ablation.py",
        arguments,
        (
            f"{operation_summary}比较两种 Embedding 排名与 "
            "cosine/Noul/Choice/Score 聚合指标；不输出 query/candidate/group ID。"
            f"\nEmbedding gold：{raw_paths[0]}"
            f"\nbaseline Decision gold：{raw_paths[1]}"
            f"\ncandidate Decision gold：{raw_paths[2]}"
            f"\nsplit：{split}"
            f"\n状态目录：{state_directory}"
            f"{group_summary}"
        ),
        "Gemini 联合评估",
        process_runner,
        input_fn,
        output,
        interruption_message=(
            "联合评测已中断；请检查仓库外状态目录中的冻结/结果记录。"
        ),
    )


def _run_gemini_quality_review_export(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    script = REPO_ROOT / "scripts" / "export_gemini_quality_calibration_packet.py"
    if not script.is_file():
        print("Gemini 质量评审包导出工具不存在。", file=output)
        return
    try:
        path_text = _prompt_path(
            input_fn,
            "仓库外的新建 development 评审包目录绝对路径",
        )
        if not path_text:
            print("已取消 development 评审包导出。", file=output)
            return
        target = _resolve_private_new_directory(path_text)
    except (OSError, RuntimeError, ValueError) as exc:
        print(
            f"development 评审包输出路径无效（{type(exc).__name__}）；未启动工具。",
            file=output,
        )
        return
    except KeyboardInterrupt:
        print("已取消 development 评审包导出。", file=output)
        return

    print(
        "将仅复制原创合成 development packet 和空白 reviewer 表，"
        "排他新建 export manifest；不读取/导出答案键、held-out packet、"
        "API profile、凭据或项目原文，不联网。"
        f"\n输出目录：{target}",
        file=output,
    )
    try:
        confirmation = input_fn(
            "确认导出并新建此目录？输入 yes 确认 > "
        ).strip().casefold()
    except KeyboardInterrupt:
        print("已取消；尚未启动导出。", file=output)
        return
    if confirmation != "yes":
        print("已取消；尚未启动导出。", file=output)
        return

    try:
        result = process_runner(
            [
                sys.executable,
                str(script),
                "--output-dir",
                str(target),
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
            "development 评审包导出未完成；检查目标目录后再决定是否重试："
            f"{target}",
            file=output,
        )
        return
    if result.returncode:
        print(
            "development 评审包导出未通过（"
            f"退出码：{result.returncode}）；检查目标目录后再决定是否重试："
            f"{target}",
            file=output,
        )
        return
    print(f"development 评审包导出完成：{target}", file=output)


def _run_gemini_quality_review_analyze(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    script = REPO_ROOT / "scripts" / "evaluate_gemini_quality_calibration.py"
    if not script.is_file():
        print("Gemini development 评审分析工具不存在。", file=output)
        return
    try:
        count_text = input_fn("development 评审 CSV 数量（2-10）> ").strip()
        if not count_text.isascii() or not count_text.isdecimal():
            raise ValueError("Reviewer form count must be an ASCII integer.")
        count = int(count_text)
        if count < 2 or count > 10:
            raise ValueError("Reviewer form count must be between 2 and 10.")
        form_paths = []
        for index in range(1, count + 1):
            form_text = _prompt_path(
                input_fn,
                f"第 {index} 份仓库外、已冻结的 development reviewer CSV",
            )
            if not form_text:
                print("已取消 development 评审分析。", file=output)
                return
            candidate = Path(form_text)
            if not candidate.is_absolute():
                raise ValueError("Reviewer form path must be absolute.")
            form_paths.append(
                _resolve_private_evaluation_dataset(str(candidate))
            )
        if len(set(form_paths)) != len(form_paths):
            raise ValueError("Reviewer form paths must be distinct.")
        output_text = _prompt_path(
            input_fn,
            "仓库外的新建聚合 JSON 报告绝对路径",
        )
        if not output_text:
            print("已取消 development 评审分析。", file=output)
            return
        target = _resolve_private_new_file(output_text)
    except (OSError, RuntimeError, ValueError) as exc:
        print(
            f"development 评审分析输入无效（{type(exc).__name__}）；"
            "未启动工具。",
            file=output,
        )
        return
    except (EOFError, KeyboardInterrupt):
        print("已取消 development 评审分析。", file=output)
        return

    arguments = []
    for path in form_paths:
        arguments.extend(("--review-form", str(path)))
    arguments.extend(("--output", str(target)))
    print(
        "将读取仓库内隔离的原创 synthetic development 答案键，"
        "核对已冻结的评审表；报告只含匿名汇总与输入哈希，不含正文、"
        "评审理由或原始评审 ID。该结果不评价 Gemini、不构成翻译质量"
        "结论，也不授权生产切换。"
        f"\n评审表数量：{len(form_paths)}"
        f"\n输出报告：{target}",
        file=output,
    )
    try:
        confirmation = input_fn(
            "确认读取 development 答案键并新建报告？输入 yes > "
        ).strip().casefold()
    except (EOFError, KeyboardInterrupt):
        print("已取消；尚未启动分析。", file=output)
        return
    if confirmation != "yes":
        print("已取消；尚未启动分析。", file=output)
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
            "development 评审分析未完成；检查输出路径后再决定是否重试："
            f"{target}",
            file=output,
        )
        return
    if result.returncode:
        print(
            "development 评审分析未通过（"
            f"退出码：{result.returncode}）；检查输出路径后再决定是否重试："
            f"{target}",
            file=output,
        )
        return
    print(f"development 评审汇总完成：{target}", file=output)


def _run_tm_decision_label(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    try:
        worksheet_text = _prompt_path(
            input_fn,
            "仓库外的 Decision 人工标注工作表",
        )
        if not worksheet_text:
            print("已取消 Decision 样本标注。", file=output)
            return
        worksheet = _resolve_private_evaluation_dataset(worksheet_text)
        output_text = _prompt_path(
            input_fn,
            "仓库外的新建标注 trial JSON 绝对路径",
        )
        if not output_text:
            print("已取消 Decision 样本标注。", file=output)
            return
        target = _resolve_private_new_file(output_text)
        default_score_target = target.with_name(
            f"{target.stem}.human-scores.json"
        )
        score_target = _resolve_private_new_file(str(default_score_target))
        if score_target == target:
            print("trial 与人工评分 sidecar 输出路径不能相同。", file=output)
            return
        reviewer = input_fn("审核者不透明标签（未经身份认证）> ").strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", reviewer):
            print("审核者标签无效，未启动标注工具。", file=output)
            return
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Decision 标注路径无效（{type(exc).__name__}）；未启动工具。", file=output)
        return
    except KeyboardInterrupt:
        print("已取消 Decision 样本标注。", file=output)
        return

    _run_confirmed_create_only_script(
        "label_tm_decision.py",
        [
            str(worksheet),
            str(target),
            "--reviewer",
            reviewer,
            "--human-score-output",
            str(score_target),
        ],
        (
            "将读取仓库外 worksheet，在本机终端以随机顺序展示 query 与 TM 原译对，"
            "并创建带人工审核声明的 trial 输入及 0–4 人工评分 sidecar；"
            "不读取 API profile/凭据、不联网、不调用 Provider。"
            "两个输出必须都为新文件；原始数据访问权限仍取决于当前账户。"
            f"\n工作表：{worksheet}\n审核者标签：{reviewer}"
        ),
        "Decision 样本标注",
        str(target),
        process_runner,
        input_fn,
        output,
        additional_output_paths=(str(score_target),),
    )


def _run_tm_decision_label_agreement(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    try:
        first_text = _prompt_path(input_fn, "第一位审核者的仓库外评分 sidecar")
        if not first_text:
            print("已取消 Decision 标注一致性评估。", file=output)
            return
        first_path = _resolve_private_evaluation_dataset(first_text)
        second_text = _prompt_path(input_fn, "第二位审核者的仓库外评分 sidecar")
        if not second_text:
            print("已取消 Decision 标注一致性评估。", file=output)
            return
        second_path = _resolve_private_evaluation_dataset(second_text)
        if first_path == second_path:
            raise ValueError("Reviewer sidecar paths must be distinct.")
    except (OSError, RuntimeError, ValueError) as exc:
        print(
            f"Decision 标注一致性输入无效（{type(exc).__name__}）；未启动工具。",
            file=output,
        )
        return
    except KeyboardInterrupt:
        print("已取消 Decision 标注一致性评估。", file=output)
        return

    _run_confirmed_read_only_script(
        "compare_tm_decision_labels.py",
        [str(first_path), str(second_path)],
        (
            "将只读两份仓库外 Decision 人工评分 sidecar，输出相关性、忠实度、"
            "usable 标签及 0–4 评分的一致性聚合指标；不读取含原译文的 trial 文件，"
            "不输出 query/candidate ID，不读取 API profile/凭据、不联网、不修改文件。"
            "审核者标签只是操作者声明，不能证明身份或审核独立性。"
            f"\n第一份 sidecar：{first_path}\n第二份 sidecar：{second_path}"
        ),
        "Decision 标注一致性评估",
        process_runner,
        input_fn,
        output,
    )


def _run_tm_decision_trial(
    process_runner: Callable[..., subprocess.CompletedProcess],
    input_fn: Callable[[str], str],
    output: TextIO,
) -> None:
    try:
        trial_text = _prompt_path(
            input_fn,
            "仓库外的 Gemini Decision trial JSON",
        )
        if not trial_text:
            print("已取消 Gemini Decision 试验。", file=output)
            return
        trial_path = _resolve_private_evaluation_dataset(trial_text)
        output_text = _prompt_path(
            input_fn,
            "仓库外已有的试验输出目录",
        )
        if not output_text:
            print("已取消 Gemini Decision 试验。", file=output)
            return
        output_directory = _resolve_private_evaluation_output_directory(
            output_text
        )
        split = select_option(
            "选择试验 split",
            (
                ("development", "Development"),
                ("held_out", "Held-out（仅在方案冻结后运行）"),
            ),
            default="development",
            input_fn=input_fn,
            output=output,
        )
        if split is None:
            print("已取消 Gemini Decision 试验。", file=output)
            return
        operation = select_option(
            "Gemini Decision 试验操作",
            (
                ("dry-run", "本地预检，不读取配置或联网"),
                ("send", "发送试验数据到 Google Gemini Decision 1"),
                ("freeze-development", "冻结 development 结果"),
                ("resolve-unknown", "处理 sent_unknown 请求"),
            ),
            default="dry-run",
            input_fn=input_fn,
            output=output,
        )
        if operation is None:
            print("已取消 Gemini Decision 试验。", file=output)
            return
        if operation == "freeze-development" and split != "development":
            print("只能冻结 development split；未启动试验工具。", file=output)
            return

        arguments = [
            str(trial_path),
            str(output_directory),
            "--split",
            split,
        ]
        query_id = None
        resolution = None
        if operation == "send":
            arguments.append("--send")
        elif operation == "freeze-development":
            arguments.append("--freeze-development")
        elif operation == "resolve-unknown":
            query_id = input_fn("待处理的 query ID > ").strip()
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", query_id):
                print("query ID 无效；未启动试验工具。", file=output)
                return
            resolution = select_option(
                "sent_unknown 处理方式",
                (
                    (
                        "confirmed_not_sent",
                        "服务商记录确认未收到，解除后允许重试",
                    ),
                    ("record_as_error", "记录为错误并永久跳过重试"),
                ),
                input_fn=input_fn,
                output=output,
            )
            if resolution is None:
                print("已取消 Gemini Decision 消歧。", file=output)
                return
            arguments.extend(
                (
                    "--resolve-unknown",
                    query_id,
                    "--resolution",
                    resolution,
                )
            )
    except (OSError, RuntimeError, ValueError) as exc:
        print(
            f"Gemini Decision 试验路径无效（{type(exc).__name__}）；未启动工具。",
            file=output,
        )
        return
    except (KeyboardInterrupt, EOFError):
        print("已取消 Gemini Decision 试验。", file=output)
        return

    if operation == "send":
        summary = (
            "将把 query、日文原文与中文译文发送到已配置的 Google Gemini "
            "Decision 1 binding；每条 query 一个共享 Noul/Choice/Score 请求，"
            "费用不预估。请先核对 endpoint、source_text/translation_text "
            "授权及预算。请求状态未知时不会自动重发。"
        )
    elif operation == "freeze-development":
        summary = (
            "将按已完成的 development checkpoint 写入冻结状态；不读取 "
            "API profile/凭据，不联网。"
        )
    elif operation == "resolve-unknown":
        summary = (
            "将处理指定 sent_unknown intent。只有服务商侧记录确认未收到时才选 "
            "confirmed_not_sent；否则可将其固定记录为 request_error。"
        )
    else:
        summary = (
            "只在本机校验 trial 输入和输出目录；不读取 API profile/凭据、"
            "不联网、不写试验结果。"
        )
    print(
        f"{summary}\nTrial：{trial_path}\n输出目录：{output_directory}"
        f"\nsplit：{split}"
        + (f"\nquery ID：{query_id}\nresolution：{resolution}" if query_id else ""),
        file=output,
    )
    try:
        confirmation = input_fn("启动该操作？输入 yes 确认 > ").strip().casefold()
    except (KeyboardInterrupt, EOFError):
        print("已取消 Gemini Decision 试验。", file=output)
        return
    if confirmation != "yes":
        print("已取消 Gemini Decision 试验；未启动子命令。", file=output)
        return

    script = REPO_ROOT / "scripts" / "run_tm_decision_trial.py"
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
    except (KeyboardInterrupt, EOFError, OSError, ValueError, subprocess.SubprocessError):
        if operation == "send":
            message = (
                "Gemini Decision 发送已中断；先检查输出目录中的 sent_unknown "
                "intent 和服务商状态，不要直接重试。"
            )
        else:
            message = (
                "Gemini Decision 本地操作已中断；检查输出目录中的 checkpoint/"
                "intent 状态后再继续。"
            )
        print(message, file=output)
        return
    if result.returncode:
        print(
            f"Gemini Decision 试验未完成（退出码：{result.returncode}）；"
            "检查输出目录的 checkpoint/intent 后再决定下一步。",
            file=output,
        )


def dispatch(
    name: str,
    *,
    process_runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
    input_fn: Callable[[str], str] = input,
    output: TextIO = sys.stdout,
    project_context: dict[str, str] | None = None,
    line_mode: bool = False,
) -> bool:
    """Run one registered action; return False when the session should exit."""
    process_runner = _process_runner_with_relative_path_normalization(
        process_runner
    )
    if name == "api":
        _run_api_setup(process_runner, output, line_mode=line_mode)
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
    elif name == "api-diagnose":
        _print_api_diagnosis(output)
    elif name == "api-capabilities":
        _run_api_capabilities(
            process_runner,
            output,
            line_mode=line_mode,
        )
    elif name == "api-catalog-sync":
        _run_api_catalog_sync(
            process_runner,
            input_fn,
            output,
            line_mode=line_mode,
        )
    elif name == "source-ingest":
        _run_source_ingestion(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "source-import":
        _run_local_source_import(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "source-check":
        _run_source_manifest_check(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "editions-prepare":
        _run_source_editions_prepare(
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
    elif name == "local-bundle-translation-plan":
        _run_local_bundle_translation_plan(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-review-template":
        _run_translation_review_template(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-plan-content-review":
        _run_translation_plan_content_review(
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
    elif name == "translation-publish-run":
        _run_translation_publish_batch(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-run":
        _run_translation_execution(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "local-bundle-translation-run":
        _run_local_bundle_translation_execution(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-ai-review":
        _run_ai_translation_review(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "translation-decision-shadow":
        _run_translation_decision_shadow(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "epub-candidate":
        _run_epub_candidate(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "metadata-prepare":
        _run_metadata_prepare(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "metadata-generate":
        _run_metadata_generation(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "metadata-import":
        _run_metadata_import(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "metadata-review":
        _run_metadata_review(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "metadata-publish":
        _run_metadata_publish(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "metadata-epub-candidate":
        _run_metadata_epub_candidate(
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
    elif name == "knowledge-review-prepare":
        _run_knowledge_review_prepare(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "knowledge-publish":
        _run_knowledge_publish(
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
    elif name == "tm-decision-evaluate":
        _run_tm_ranking_evaluation(
            "evaluate_tm_decision.py",
            "Gemini Decision 排序评估",
            process_runner,
            input_fn,
            output,
            supports_human_scores=True,
        )
    elif name == "tm-decision-label":
        _run_tm_decision_label(
            process_runner,
            input_fn,
            output,
        )
    elif name == "tm-decision-agreement":
        _run_tm_decision_label_agreement(
            process_runner,
            input_fn,
            output,
        )
    elif name == "tm-decision-trial":
        _run_tm_decision_trial(
            process_runner,
            input_fn,
            output,
        )
    elif name == "tm-embedding-evaluate":
        _run_tm_ranking_evaluation(
            "evaluate_tm_embeddings.py",
            "Gemini Embedding 检索评估",
            process_runner,
            input_fn,
            output,
        )
    elif name == "tm-model-ablation-evaluate":
        _run_tm_model_ablation_evaluation(
            process_runner,
            input_fn,
            output,
        )
    elif name == "gemini-quality-review-export":
        _run_gemini_quality_review_export(
            process_runner,
            input_fn,
            output,
        )
    elif name == "gemini-quality-review-analyze":
        _run_gemini_quality_review_analyze(
            process_runner,
            input_fn,
            output,
        )
    elif name == "tm-embedding-candidate":
        _run_tm_embedding_candidate(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "tm-review-prepare":
        _run_tm_review_prepare(
            process_runner,
            input_fn,
            output,
            project_context,
        )
    elif name == "tm-publish-reviewed":
        _run_tm_review_publish(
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


def _select_menu_item(
    output: TextIO,
    input_fn: Callable[[str], str],
    *,
    line_mode: bool = False,
) -> str:
    if not line_mode and supports_keyboard_selector():
        selected = select_option(
            "翻译工作流",
            MENU_OPTIONS,
            input_fn=input_fn,
            output=output,
        )
        return "quit" if selected is None else selected
    print("\n翻译工作流", file=output)
    for index, (_, label) in enumerate(MENU_OPTIONS, start=1):
        print(f"  {index}. {label}", file=output)
    commands = "、".join(f"/{command.name}" for command in COMMANDS)
    print(f"也可直接输入 {commands}。", file=output)
    return input_fn("选择> ").strip()


def _run_session(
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
        and supports_keyboard_selector()
    )
    prompt_session = PromptSession() if use_tui and PromptSession is not None else None
    project_context: dict[str, str] = {}

    while True:
        try:
            selected = (
                menu_selector()
                if menu_selector is not None
                else _select_menu_item(output, input_fn, line_mode=line_mode)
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
                line_mode=line_mode,
            ):
                return 0
        except (EOFError, KeyboardInterrupt):
            print("\n已退出统一入口。", file=output)
            return 0
        except (OSError, subprocess.SubprocessError) as exc:
            print(f"操作未能启动：{type(exc).__name__}", file=output)


def run_session(
    *,
    line_mode: bool = False,
    menu_selector: Callable[[], str] | None = None,
    command_reader: Callable[[], str] | None = None,
    input_fn: Callable[[str], str] = input,
    output: TextIO = sys.stdout,
    process_runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> int:
    with force_line_mode(line_mode):
        return _run_session(
            line_mode=line_mode,
            menu_selector=menu_selector,
            command_reader=command_reader,
            input_fn=input_fn,
            output=output,
            process_runner=process_runner,
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="翻译工作流统一交互入口")
    parser.add_argument(
        "--line-mode",
        action="store_true",
        help="使用逐行菜单，适用于不支持交互式 TUI 的终端。",
    )
    args = parser.parse_args(argv)
    return run_session(line_mode=args.line_mode)
