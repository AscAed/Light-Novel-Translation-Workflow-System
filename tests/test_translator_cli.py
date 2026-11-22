import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import translator_cli


class TranslatorCliTests(unittest.TestCase):
    def test_command_registry_is_unique_and_menu_uses_registered_actions(self):
        names = [command.name for command in translator_cli.COMMANDS]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn(("api", "配置 API 池"), translator_cli.MENU_OPTIONS)
        self.assertIn(("project", "设置本次会话项目"), translator_cli.MENU_OPTIONS)
        self.assertIn(("project-clear", "清除会话项目"), translator_cli.MENU_OPTIONS)
        self.assertIn(("status", "查看本地配置状态"), translator_cli.MENU_OPTIONS)
        self.assertIn(("source-check", "校验来源清单"), translator_cli.MENU_OPTIONS)
        self.assertIn(("editions-check", "校验 AI/人读来源版"), translator_cli.MENU_OPTIONS)
        self.assertIn(("translation-plan", "预览翻译计划"), translator_cli.MENU_OPTIONS)
        self.assertIn(("translation-plan-save", "保存翻译计划"), translator_cli.MENU_OPTIONS)
        self.assertIn(
            ("translation-review-template", "生成计划审核模板"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-plan-approve", "审批翻译计划"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-review-prepare", "准备译文审核表"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-review-record", "记录人工审核结论"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-review-finalize", "完成译文审核"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-publish", "发布已审核译文"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(("knowledge-plan", "预检全书知识预算"), translator_cli.MENU_OPTIONS)
        self.assertIn(
            ("knowledge-generate", "生成全书知识候选"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("knowledge-review-plan", "预检知识候选审核预算"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("knowledge-review", "审核全书知识候选"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(("knowledge-check", "校验知识来源版本"), translator_cli.MENU_OPTIONS)
        self.assertIn(("tm-check", "校验 TM 来源版本"), translator_cli.MENU_OPTIONS)

    def test_tui_menu_can_scroll_to_exit_in_compact_terminal(self):
        if translator_cli.choice is None:
            self.skipTest("prompt_toolkit is not installed")

        from prompt_toolkit.application.current import create_app_session
        from prompt_toolkit.data_structures import Size
        from prompt_toolkit.input import create_pipe_input
        from prompt_toolkit.output.vt100 import Vt100_Output

        rendered = io.StringIO()
        output = Vt100_Output(
            rendered,
            get_size=lambda: Size(rows=16, columns=42),
            term="xterm",
        )
        with create_pipe_input() as input_stream:
            input_stream.send_text("\x1b[B" * 21 + "\r")
            with create_app_session(input=input_stream, output=output):
                selected = translator_cli.choice(
                    "翻译工作流",
                    options=translator_cli.MENU_OPTIONS,
                    bottom_toolbar="Enter 选择  |  Ctrl+C 退出",
                )

        self.assertEqual(len(translator_cli.MENU_OPTIONS), 23)
        self.assertEqual(selected, "quit")
        self.assertGreater(len(rendered.getvalue()), 0)

    def test_parse_command_rejects_shell_text_and_unknown_commands(self):
        self.assertEqual(translator_cli.parse_command("/API"), "api")
        for value in ("python script.py", "/api --clear-all", "/missing"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                translator_cli.parse_command(value)

    def test_project_context_is_applied_only_after_confirmation(self):
        context = {}
        output = io.StringIO()
        answers = iter(
            (
                "D:\\workspace",
                "catalog.raw.json",
                "checkpoint.current.json",
                "bundles\\bundle-set.json",
                "",
                "",
                "D:\\human edition",
                "D:\\AI edition",
                "D:\\Knowledge",
                "D:\\translations",
                "D:\\Workflow\\Runs\\run-a",
                "",
                "",
                "D:\\Knowledge\\KNOWLEDGE_PROVENANCE_draft.json",
                "D:\\Knowledge\\translation_memory.json",
                "D:\\human edition\\SOURCE_MAP.json",
                "D:\\Workflow\\Plans\\translation-plan.json",
                "D:\\Workflow\\Plans\\review.json",
                "D:\\Workflow\\Approvals\\receipt.json",
                "yes",
            )
        )

        translator_cli.dispatch(
            "project",
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        self.assertEqual(
            context,
            {
                "source_root": "D:\\workspace",
                "catalog": "catalog.raw.json",
                "checkpoint": "checkpoint.current.json",
                "bundle_set": "bundles\\bundle-set.json",
                "manifest": "source_manifest.json",
                "edition_manifest": "source_editions_manifest.json",
                "human_root": "D:\\human edition",
                "ai_root": "D:\\AI edition",
                "knowledge_root": "D:\\Knowledge",
                "translation_root": "D:\\translations",
                "translation_run": "D:\\Workflow\\Runs\\run-a",
                "knowledge_provenance": (
                    "D:\\Knowledge\\KNOWLEDGE_PROVENANCE_draft.json"
                ),
                "tm_path": "D:\\Knowledge\\translation_memory.json",
                "human_index": "D:\\human edition\\SOURCE_MAP.json",
                "translation_plan": "D:\\Workflow\\Plans\\translation-plan.json",
                "translation_review": "D:\\Workflow\\Plans\\review.json",
                "approval_receipt": "D:\\Workflow\\Approvals\\receipt.json",
            },
        )
        self.assertIn("仅保存在当前进程内", output.getvalue())
        self.assertIn("退出统一入口后自动丢弃", output.getvalue())

    def test_project_context_rejection_preserves_existing_values_and_clear_is_local(self):
        context = {"source_root": "D:\\existing"}
        answers = iter(
            (
                "D:\\replacement",
                "catalog.json",
                "",
                "",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "D:\\Knowledge",
                "D:\\translated",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "no",
            )
        )
        output = io.StringIO()

        translator_cli.dispatch(
            "project",
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )
        self.assertEqual(context, {"source_root": "D:\\existing"})

        translator_cli.dispatch(
            "project-clear",
            output=output,
            project_context=context,
        )
        self.assertEqual(context, {})
        self.assertIn("已清除当前进程内的会话项目路径", output.getvalue())

    def test_source_check_uses_confirmed_project_defaults(self):
        context = {
            "source_root": "D:\\workspace data",
            "manifest": "custom-source-manifest.json",
        }
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(("", "", "yes"))

        translator_cli.dispatch(
            "source-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        args, _ = runner.call_args
        self.assertEqual(args[0][-4:], [
            "--root",
            "D:\\workspace data",
            "--manifest",
            "custom-source-manifest.json",
        ])

    def test_project_context_persists_across_actions_in_one_session(self):
        selections = iter(("project", "source-check", "quit"))
        answers = iter(
            (
                "D:\\workspace data",
                "catalog.raw.json",
                "",
                "",
                "",
                "",
                "D:\\human edition",
                "D:\\AI edition",
                "D:\\Knowledge",
                "D:\\translations",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "yes",
                "",
                "",
                "yes",
            )
        )
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()

        result = translator_cli.run_session(
            menu_selector=lambda: next(selections),
            input_fn=lambda _: next(answers),
            output=output,
            process_runner=runner,
        )

        self.assertEqual(result, 0)
        args, _ = runner.call_args
        self.assertEqual(
            args[0][-4:],
            [
                "--root",
                "D:\\workspace data",
                "--manifest",
                "source_manifest.json",
            ],
        )

    def test_line_menu_reports_unknown_direct_command_and_keeps_running(self):
        selections = iter(("/missing", "/quit"))
        output = io.StringIO()
        result = translator_cli.run_session(
            menu_selector=lambda: next(selections),
            output=output,
        )
        self.assertEqual(result, 0)
        self.assertIn("未知命令：/missing", output.getvalue())

    def test_menu_and_slash_command_dispatch_api_through_same_adapter(self):
        for menu_selection, command_input in (
            ("api", None),
            ("command", "/api"),
        ):
            runner = Mock(return_value=Mock(returncode=0))
            output = io.StringIO()
            selections = iter((menu_selection, "quit"))
            command_reader = (
                (lambda value=command_input: value)
                if command_input is not None
                else None
            )
            with self.subTest(menu_selection=menu_selection):
                result = translator_cli.run_session(
                    menu_selector=lambda: next(selections),
                    command_reader=command_reader,
                    output=output,
                    process_runner=runner,
                )
            self.assertEqual(result, 0)
            runner.assert_called_once()
            args, kwargs = runner.call_args
            self.assertEqual(args[0][0], translator_cli.sys.executable)
            self.assertEqual(Path(args[0][1]).name, "configure_api_pool.py")
            self.assertFalse(kwargs["shell"])
            self.assertFalse(kwargs["check"])
            self.assertIsNone(kwargs["stdin"])
            self.assertIsNone(kwargs["stdout"])
            self.assertIsNone(kwargs["stderr"])
            self.assertEqual(kwargs["cwd"], str(translator_cli.REPO_ROOT))

    def test_api_subprocess_failure_is_reported_and_session_returns_to_menu(self):
        runner = Mock(return_value=Mock(returncode=2))
        selections = iter(("api", "quit"))
        output = io.StringIO()
        result = translator_cli.run_session(
            menu_selector=lambda: next(selections),
            output=output,
            process_runner=runner,
        )
        self.assertEqual(result, 0)
        self.assertIn("退出码：2", output.getvalue())

    def test_status_reports_existence_without_opening_profile(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / "api-pool.json"
            profile.touch()
            with patch.object(translator_cli, "default_profile_path", return_value=profile):
                translator_cli.dispatch("status", output=output)
        self.assertIn("已保存 API 配置", output.getvalue())
        self.assertIn("服务连通性仍未验证", output.getvalue())

    def test_status_handles_missing_local_profile_location(self):
        output = io.StringIO()
        with patch.object(
            translator_cli,
            "default_profile_path",
            side_effect=ValueError("no location"),
        ):
            translator_cli.dispatch("status", output=output)
        self.assertIn("未发现已保存 API 配置", output.getvalue())

    def test_source_check_uses_fixed_argv_and_confirms_read_only_scope(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\book data\\祝福",
                "SourceArchive/source_manifest.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "source-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(translator_cli.REPO_ROOT / "scripts" / "validate_source_manifest.py"),
                "--root",
                "D:\\book data\\祝福",
                "--manifest",
                "SourceArchive/source_manifest.json",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertFalse(kwargs["check"])
        self.assertEqual(kwargs["cwd"], str(translator_cli.REPO_ROOT))
        self.assertIn("不扫描目录、不联网、不写文件", output.getvalue())

    def test_source_check_cancel_and_rejected_confirmation_do_not_start_process(self):
        runner = Mock()
        for answers in (("",), ("D:\\book", "source_manifest.json", "no")):
            output = io.StringIO()
            with self.subTest(answers=answers):
                translator_cli.dispatch(
                    "source-check",
                    process_runner=runner,
                    input_fn=lambda _, values=iter(answers): next(values),
                    output=output,
                )
                self.assertIn("已取消", output.getvalue())
        runner.assert_not_called()

    def test_source_check_keyboard_interrupt_during_form_returns_without_process(self):
        runner = Mock()
        output = io.StringIO()

        def interrupt(_):
            raise KeyboardInterrupt

        keep_running = translator_cli.dispatch(
            "source-check",
            process_runner=runner,
            input_fn=interrupt,
            output=output,
        )

        self.assertTrue(keep_running)
        self.assertIn("已取消来源清单校验", output.getvalue())
        runner.assert_not_called()

    def test_source_check_keyboard_interrupt_during_check_returns_to_session(self):
        output = io.StringIO()
        answers = iter(("D:\\book", "", "yes"))

        def interrupt(*args, **kwargs):
            raise KeyboardInterrupt

        keep_running = translator_cli.dispatch(
            "source-check",
            process_runner=interrupt,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertTrue(keep_running)
        self.assertIn("来源清单校验已中断", output.getvalue())

    def test_source_check_reports_nonzero_exit_without_claiming_success(self):
        runner = Mock(return_value=Mock(returncode=1))
        output = io.StringIO()
        answers = iter(("D:\\book", "", "yes"))
        translator_cli.dispatch(
            "source-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        self.assertIn("来源清单校验未通过（退出码：1）", output.getvalue())

    def test_editions_check_uses_fixed_argv_and_confirms_read_only_scope(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive data\\祝福",
                "source_catalog.raw.json",
                "",
                "",
                "D:\\human edition",
                "D:\\AI edition",
                "",
                "",
                "yes",
            )
        )
        translator_cli.dispatch(
            "editions-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(translator_cli.REPO_ROOT / "scripts" / "validate_source_editions.py"),
                "--source-root",
                "D:\\archive data\\祝福",
                "--catalog",
                "source_catalog.raw.json",
                "--manifest",
                "source_manifest.json",
                "--edition-manifest",
                "source_editions_manifest.json",
                "--human-root",
                "D:\\human edition",
                "--ai-root",
                "D:\\AI edition",
                "--human-index",
                "SOURCE_MAP.json",
                "--ai-index",
                "catalog.json",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["cwd"], str(translator_cli.REPO_ROOT))
        self.assertIn("D:\\archive data\\祝福", output.getvalue())
        self.assertIn("SOURCE_MAP.json / catalog.json", output.getvalue())
        self.assertIn("最多读取 128 MiB 原文", output.getvalue())
        self.assertIn("不联网、不写文件", output.getvalue())

    def test_editions_check_cancels_when_required_path_is_missing(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            ("D:\\archive", "", "", "", "D:\\human", "D:\\ai", "", "")
        )
        translator_cli.dispatch(
            "editions-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        self.assertIn("必填路径为空", output.getvalue())
        runner.assert_not_called()

    def test_translation_plan_uses_explicit_ai_paths_and_read_only_flags(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive data\\祝福",
                "source_catalog.raw.json",
                "D:\\translation output",
                "D:\\AI edition",
                "custom-source-manifest.json",
                "custom-editions-manifest.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "translation-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "run_kakuyomu_workflow.py"
                ),
                "--source-root",
                "D:\\archive data\\祝福",
                "--catalog",
                "source_catalog.raw.json",
                "--translation-root",
                "D:\\translation output",
                "--source-edition",
                "ai",
                "--ai-edition-root",
                "D:\\AI edition",
                "--manifest",
                "custom-source-manifest.json",
                "--edition-manifest",
                "custom-editions-manifest.json",
                "--plan-only",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("不联网、不调用 Provider、不写计划文件", output.getvalue())
        self.assertIn("不输出来源正文", output.getvalue())

    def test_translation_plan_cancels_when_required_path_is_missing(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            ("D:\\archive", "", "D:\\translations", "D:\\ai", "", "")
        )
        translator_cli.dispatch(
            "translation-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        self.assertIn("必填路径为空", output.getvalue())
        runner.assert_not_called()

    def test_translation_plan_save_uses_create_only_output_and_updates_context(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary) / "计划 output.json"
            context = {}
            runner = Mock(return_value=Mock(returncode=0))
            output = io.StringIO()
            answers = iter(
                (
                    "D:\\archive data\\祝福",
                    "source_catalog.raw.json",
                    "D:\\translation output",
                    "D:\\AI edition",
                    "custom-source-manifest.json",
                    "custom-editions-manifest.json",
                    str(plan_path),
                    "yes",
                )
            )

            translator_cli.dispatch(
                "translation-plan-save",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )

            args, kwargs = runner.call_args
            self.assertEqual(
                args[0][-3:],
                [
                    "--plan-only",
                    "--plan-output",
                    str(plan_path),
                ],
            )
            self.assertFalse(kwargs["shell"])
            self.assertEqual(kwargs["cwd"], str(translator_cli.REPO_ROOT))
            self.assertEqual(context["translation_plan"], str(plan_path))
            self.assertIn("不调用 Provider", output.getvalue())
            self.assertIn("输出目录可能自动创建", output.getvalue())

    def test_translation_plan_save_rejects_existing_output_before_confirmation(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary) / "existing.json"
            plan_path.write_text("fixture", encoding="utf-8")
            runner = Mock()
            output = io.StringIO()
            answers = iter(
                (
                    "D:\\archive",
                    "catalog.json",
                    "D:\\translations",
                    "D:\\ai",
                    "",
                    "",
                    str(plan_path),
                )
            )

            translator_cli.dispatch(
                "translation-plan-save",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

            runner.assert_not_called()
            self.assertIn("目标已存在，拒绝启动", output.getvalue())

    def test_translation_plan_save_rejects_dangling_output_symlink(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary) / "plan-link.json"
            try:
                plan_path.symlink_to(Path(temporary) / "not-created.json")
            except OSError as exc:
                self.skipTest(f"symbolic links are unavailable: {exc}")
            runner = Mock()
            output = io.StringIO()
            answers = iter(
                (
                    "D:\\archive",
                    "catalog.json",
                    "D:\\translations",
                    "D:\\ai",
                    "",
                    "",
                    str(plan_path),
                    "yes",
                )
            )

            translator_cli.dispatch(
                "translation-plan-save",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

            runner.assert_not_called()
            self.assertIn("目标已存在，拒绝启动", output.getvalue())

    def test_translation_plan_save_cancel_and_failure_do_not_update_context(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary) / "plan.json"
            context = {"translation_plan": "D:\\old-plan.json"}
            runner = Mock(return_value=Mock(returncode=1))
            output = io.StringIO()
            common_answers = (
                "D:\\archive",
                "catalog.json",
                "D:\\translations",
                "D:\\ai",
                "",
                "",
                str(plan_path),
            )
            cancel_answers = iter((*common_answers, "no"))

            translator_cli.dispatch(
                "translation-plan-save",
                process_runner=runner,
                input_fn=lambda _: next(cancel_answers),
                output=output,
                project_context=context,
            )
            runner.assert_not_called()
            self.assertEqual(context["translation_plan"], "D:\\old-plan.json")

            answers = iter((*common_answers, "yes"))
            translator_cli.dispatch(
                "translation-plan-save",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )
            self.assertEqual(context["translation_plan"], "D:\\old-plan.json")
            self.assertIn("请先检查目标路径是否已生成", output.getvalue())

    def test_translation_review_template_uses_explicit_paths_and_updates_context(self):
        with tempfile.TemporaryDirectory() as temporary:
            review_path = Path(temporary) / "review 模板.json"
            context = {"translation_plan": "D:\\Workflow\\Plans\\plan.json"}
            runner = Mock(return_value=Mock(returncode=0))
            output = io.StringIO()
            answers = iter(
                (
                    "",
                    "D:\\人读版\\SOURCE_MAP.json",
                    str(review_path),
                    "yes",
                )
            )

            translator_cli.dispatch(
                "translation-review-template",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )

            args, kwargs = runner.call_args
            self.assertEqual(
                args[0],
                [
                    translator_cli.sys.executable,
                    str(
                        translator_cli.REPO_ROOT
                        / "scripts"
                        / "prepare_translation_plan_review.py"
                    ),
                    "--plan",
                    "D:\\Workflow\\Plans\\plan.json",
                    "--human-index",
                    "D:\\人读版\\SOURCE_MAP.json",
                    "--output",
                    str(review_path),
                ],
            )
            self.assertFalse(kwargs["shell"])
            self.assertEqual(context["translation_review"], str(review_path))
            self.assertEqual(context["human_index"], "D:\\人读版\\SOURCE_MAP.json")
            self.assertIn("pending", output.getvalue())
            self.assertIn("不含章节正文", output.getvalue())

    def test_translation_plan_approval_uses_completed_review_and_create_only_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            receipt_path = Path(temporary) / "审批回执.json"
            context = {
                "translation_plan": "D:\\Workflow\\Plans\\plan.json",
                "translation_review": "D:\\Workflow\\Plans\\review.json",
                "human_index": "D:\\人读版\\SOURCE_MAP.json",
            }
            runner = Mock(return_value=Mock(returncode=0))
            output = io.StringIO()
            answers = iter(("", "", "", "reviewer-local", str(receipt_path), "yes"))

            translator_cli.dispatch(
                "translation-plan-approve",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )

            args, kwargs = runner.call_args
            self.assertEqual(
                args[0],
                [
                    translator_cli.sys.executable,
                    str(
                        translator_cli.REPO_ROOT
                        / "scripts"
                        / "approve_translation_plan.py"
                    ),
                    "--plan",
                    "D:\\Workflow\\Plans\\plan.json",
                    "--review",
                    "D:\\Workflow\\Plans\\review.json",
                    "--human-index",
                    "D:\\人读版\\SOURCE_MAP.json",
                    "--receipt",
                    str(receipt_path),
                    "--reviewer",
                    "reviewer-local",
                ],
            )
            self.assertFalse(kwargs["shell"])
            self.assertEqual(context["approval_receipt"], str(receipt_path))
            self.assertIn("完整计划 SHA-256", output.getvalue())
            self.assertIn("未经身份认证", output.getvalue())

    def test_translation_plan_approval_rejects_missing_required_values(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(("", "", "", "", ""))

        translator_cli.dispatch(
            "translation-plan-approve",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("必填项为空", output.getvalue())

    def test_translation_review_prepare_uses_run_default_and_fixed_arguments(self):
        context = {"translation_run": "D:\\Runs\\run 1"}
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(("", "episode-0001", "yes"))

        translator_cli.dispatch(
            "translation-review-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "prepare_translation_review.py"
                ),
                "--run-directory",
                "D:\\Runs\\run 1",
                "--episode-id",
                "episode-0001",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertEqual(context["translation_run"], "D:\\Runs\\run 1")
        self.assertEqual(
            context["draft_review"],
            "D:\\Runs\\run 1\\Reviews\\episode-0001.json",
        )
        self.assertIn("所有决定保持 pending", output.getvalue())
        self.assertIn("不调用 Provider", output.getvalue())

    def test_translation_review_prepare_cancels_without_starting_process(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(("D:\\Runs\\run 1", "episode-0001", "no"))

        translator_cli.dispatch(
            "translation-review-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("尚未启动", output.getvalue())

    def test_translation_review_prepare_requires_run_and_episode_id(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(("", ""))

        translator_cli.dispatch(
            "translation-review-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("必填项为空", output.getvalue())

    def test_translation_review_prepare_failure_does_not_update_context(self):
        context = {"translation_run": "D:\\old-run"}
        runner = Mock(return_value=Mock(returncode=1))
        output = io.StringIO()
        answers = iter(("D:\\new-run", "episode-0001", "yes"))

        translator_cli.dispatch(
            "translation-review-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        self.assertEqual(context, {"translation_run": "D:\\old-run"})
        self.assertIn("检查该运行目录的 Reviews/", output.getvalue())

    def test_translation_review_record_uses_explicit_human_verdicts(self):
        context = {
            "translation_run": "D:\\Runs\\run 1",
            "review_policy": "D:\\Policies\\review.json",
        }
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        digest = "a" * 64
        answers = iter(
            (
                "",
                "episode-0001",
                "",
                digest,
                "human reviewer",
                "2026-11-22T10:00:00Z",
                "",
                "2",
                "pass",
                "pass",
                "pass",
                "yes",
            )
        )

        translator_cli.dispatch(
            "translation-review-record",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "record_translation_review_decision.py"
                ),
                "--run-directory",
                "D:\\Runs\\run 1",
                "--episode-id",
                "episode-0001",
                "--reviewer",
                "human reviewer",
                "--reviewed-at-utc",
                "2026-11-22T10:00:00Z",
                "--review-policy-file",
                "D:\\Policies\\review.json",
                "--max-rework-attempts",
                "2",
                "--reviewed-candidate-sha256",
                digest,
                "--stage-verdicts",
                '{"fidelity":["pass"],"fluency":["pass"],"style":["pass"]}',
                "--stage-issue-codes",
                '{"fidelity":[],"fluency":[],"style":[]}',
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertEqual(context["translation_run"], "D:\\Runs\\run 1")
        self.assertEqual(context["review_policy"], "D:\\Policies\\review.json")
        self.assertIn("reviewer 是未认证声明", output.getvalue())
        self.assertIn("不调用 Provider", output.getvalue())

    def test_translation_review_record_cancel_and_invalid_values_do_not_start(self):
        for invalid_verdict, expected_text in (
            ("approve", "结论无效"),
            ("fail", "issue code"),
        ):
            runner = Mock()
            output = io.StringIO()
            answers = [
                "D:\\Runs\\run",
                "episode-0001",
                "D:\\Policies\\review.json",
                "a" * 64,
                "reviewer",
                "2026-11-22T10:00:00Z",
                "",
                "2",
                invalid_verdict,
            ]
            if invalid_verdict == "fail":
                answers.extend(("",))
            else:
                answers.extend(("pass", "pass"))

            translator_cli.dispatch(
                "translation-review-record",
                process_runner=runner,
                input_fn=lambda _prompt, values=iter(answers): next(values),
                output=output,
            )

            runner.assert_not_called()
            self.assertIn(expected_text, output.getvalue())

        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "D:\\Runs\\run",
                "episode-0001",
                "D:\\Policies\\review.json",
                "a" * 64,
                "reviewer",
                "2026-11-22T10:00:00Z",
                "",
                "2",
                "pass",
                "pass",
                "pass",
                "no",
            )
        )
        translator_cli.dispatch(
            "translation-review-record",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        runner.assert_not_called()
        self.assertIn("尚未启动", output.getvalue())

    def test_translation_review_record_failure_does_not_update_context(self):
        context = {"translation_run": "D:\\old-run"}
        runner = Mock(return_value=Mock(returncode=1))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\new-run",
                "episode-0001",
                "D:\\Policies\\review.json",
                "b" * 64,
                "reviewer",
                "2026-11-22T10:00:00Z",
                "",
                "2",
                "pass",
                "pass",
                "pass",
                "yes",
            )
        )
        translator_cli.dispatch(
            "translation-review-record",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        self.assertEqual(context, {"translation_run": "D:\\old-run"})
        self.assertIn("检查该运行目录的 ReviewDecisions/", output.getvalue())

    def test_translation_review_finalize_uses_fixed_arguments_and_updates_context(self):
        context = {"translation_run": "D:\\Runs\\run 1"}
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "",
                "episode-0001",
                "independent reviewer",
                "2026-11-22T10:00:00Z",
                "yes",
                *("pass" for _ in range(8)),
                "yes",
            )
        )

        translator_cli.dispatch(
            "translation-review-finalize",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0][:4],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "finalize_translation_review.py"
                ),
                "--run-directory",
                "D:\\Runs\\run 1",
            ],
        )
        self.assertIn("--independence-confirmed", args[0])
        self.assertIn('"sensitive_content":"pass"', args[0][-1])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(context["translation_run"], "D:\\Runs\\run 1")
        self.assertTrue(
            context["draft_review"].endswith(
                "\\ReviewApprovals\\"
                + hashlib.sha256(b"episode-0001").hexdigest()
                + ".json"
            )
        )
        self.assertIn("未经身份认证", output.getvalue())

    def test_translation_review_finalize_requires_independence_and_all_pass(self):
        for independence, verdicts, expected in (
            ("no", (), "未确认独立审核"),
            ("yes", ("pass", "fail"), "未创建批准回执"),
        ):
            runner = Mock()
            output = io.StringIO()
            answers = iter(
                (
                    "D:\\Runs\\run",
                    "episode-0001",
                    "reviewer",
                    "2026-11-22T10:00:00Z",
                    independence,
                    *verdicts,
                )
            )
            translator_cli.dispatch(
                "translation-review-finalize",
                process_runner=runner,
                input_fn=lambda _prompt, values=answers: next(values),
                output=output,
            )
            runner.assert_not_called()
            self.assertIn(expected, output.getvalue())

    def test_translation_publish_shows_exact_target_and_uses_fixed_arguments(self):
        context = {
            "translation_run": "D:\\Runs\\run 1",
            "draft_review": "D:\\Runs\\run 1\\Reviews\\episode-0001.json",
        }
        target = {
            "episode_id": "episode-0001",
            "translation_file": "episode-0001.md",
            "output_path": "D:\\translated\\episode-0001.md",
            "output_exists": False,
        }
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(("", "episode-0001", "", "yes"))

        with patch(
            "translation_review.resolve_translation_publication_target",
            return_value=target,
        ):
            translator_cli.dispatch(
                "translation-publish",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "publish_reviewed_translation.py"
                ),
                "--run-directory",
                "D:\\Runs\\run 1",
                "--episode-id",
                "episode-0001",
                "--review",
                "D:\\Runs\\run 1\\Reviews\\episode-0001.json",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("D:\\translated\\episode-0001.md", output.getvalue())
        self.assertIn("冲突目标会失败关闭", output.getvalue())

    def test_translation_publish_cancel_and_failure_preserve_context(self):
        target = {
            "episode_id": "episode-0001",
            "translation_file": "episode-0001.md",
            "output_path": "D:\\translated\\episode-0001.md",
            "output_exists": True,
        }
        context = {
            "translation_run": "D:\\old-run",
            "draft_review": "D:\\old-run\\Reviews\\episode-0001.json",
        }
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "D:\\new-run",
                "episode-0001",
                "D:\\new-review.json",
                "no",
            )
        )
        with patch(
            "translation_review.resolve_translation_publication_target",
            return_value=target,
        ):
            translator_cli.dispatch(
                "translation-publish",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )
        runner.assert_not_called()
        self.assertEqual(
            context,
            {
                "translation_run": "D:\\old-run",
                "draft_review": "D:\\old-run\\Reviews\\episode-0001.json",
            },
        )
        self.assertIn("尚未启动", output.getvalue())

        runner = Mock(return_value=Mock(returncode=1))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\new-run",
                "episode-0001",
                "D:\\new-review.json",
                "yes",
            )
        )
        with patch(
            "translation_review.resolve_translation_publication_target",
            return_value=target,
        ):
            translator_cli.dispatch(
                "translation-publish",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )
        self.assertEqual(
            context,
            {
                "translation_run": "D:\\old-run",
                "draft_review": "D:\\old-run\\Reviews\\episode-0001.json",
            },
        )
        self.assertIn("检查发布目标", output.getvalue())

    def test_knowledge_plan_uses_only_explicit_inputs_and_requires_confirmation(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive data\\祝福",
                "source_catalog.raw.json",
                "source_checkpoint.raw-html.json",
                "bundles\\bundle-set.json",
                "custom-source-manifest.json",
                "custom-editions-manifest.json",
                "D:\\human edition",
                "D:\\AI edition",
                "D:\\tokenizers\\model tokenizer.json",
                "declared-model-id",
                "2000000",
                "128000",
                "8192",
                "4096",
                "128",
                "40",
                "yes",
            )
        )
        translator_cli.dispatch(
            "knowledge-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(translator_cli.REPO_ROOT / "scripts" / "plan_knowledge_extraction.py"),
                "--source-root",
                "D:\\archive data\\祝福",
                "--catalog",
                "source_catalog.raw.json",
                "--checkpoint",
                "source_checkpoint.raw-html.json",
                "--bundle-set",
                "bundles\\bundle-set.json",
                "--manifest",
                "custom-source-manifest.json",
                "--edition-manifest",
                "custom-editions-manifest.json",
                "--human-root",
                "D:\\human edition",
                "--ai-root",
                "D:\\AI edition",
                "--tokenizer-json",
                "D:\\tokenizers\\model tokenizer.json",
                "--model-id",
                "declared-model-id",
                "--max-input-characters",
                "2000000",
                "--context-window-tokens",
                "128000",
                "--max-output-tokens",
                "8192",
                "--safety-margin-tokens",
                "4096",
                "--message-overhead-tokens",
                "128",
                "--max-provider-calls",
                "40",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("不读取凭据、不联网、不写候选", output.getvalue())
        self.assertIn("端点兼容性、模型匹配和费用仍未核验", output.getvalue())
        self.assertIn("bundles\\bundle-set.json", output.getvalue())
        self.assertIn("model tokenizer.json", output.getvalue())
        self.assertIn("calls=40", output.getvalue())

    def test_knowledge_plan_rejects_invalid_budget_before_starting_process(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "D:\\tokenizer.json",
                "model-id",
                "100000",
                "64000",
                "4096",
                "2048",
                "64",
                "101",
            )
        )
        translator_cli.dispatch(
            "knowledge-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        self.assertIn("未启动预检", output.getvalue())
        runner.assert_not_called()

    def test_knowledge_generation_preflights_then_separately_confirms_provider(self):
        report = {
            "status": "ready_for_extraction",
            "episode_count": 88,
            "paragraph_count": 4100,
            "extraction_batch_count": 12,
            "minimum_provider_calls": 13,
            "max_provider_calls": 40,
            "tokenizer_sha256": "a" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        runner = Mock(
            side_effect=[
                Mock(returncode=0, stdout=json.dumps(report)),
                Mock(returncode=0),
            ]
        )
        output = io.StringIO()
        context = {}
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "D:\\project\\Knowledge",
                "sample-project",
                "",
                "D:\\tokenizer.json",
                "request-model",
                "2000000",
                "128000",
                "8192",
                "4096",
                "128",
                "40",
                "k5-run-01",
                "yes",
                "yes",
            )
        )

        translator_cli.dispatch(
            "knowledge-generate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        self.assertEqual(runner.call_count, 2)
        plan_call, execute_call = runner.call_args_list
        self.assertEqual(
            plan_call.args[0][1],
            str(
                translator_cli.REPO_ROOT
                / "scripts"
                / "plan_knowledge_extraction.py"
            ),
        )
        self.assertEqual(plan_call.kwargs["stdout"], translator_cli.subprocess.PIPE)
        self.assertEqual(plan_call.kwargs["stderr"], translator_cli.subprocess.PIPE)
        execute_argv = execute_call.args[0]
        self.assertEqual(
            execute_argv[1],
            str(
                translator_cli.REPO_ROOT
                / "scripts"
                / "auto_extract_knowledge.py"
            ),
        )
        self.assertIn("--full-book", execute_argv)
        self.assertIn("collections/ai/book.json", execute_argv)
        self.assertIn("--project", execute_argv)
        self.assertIn("sample-project", execute_argv)
        self.assertIn("a" * 64, execute_argv)
        self.assertFalse(execute_call.kwargs["shell"])
        self.assertIsNone(execute_call.kwargs["stdout"])
        self.assertIn("88 话，4100 段", output.getvalue())
        self.assertIn("source_text 和 book_knowledge", output.getvalue())
        self.assertEqual(
            context["knowledge_provenance"].replace("\\", "/").split("/")[-1],
            "KNOWLEDGE_PROVENANCE_draft.json",
        )

    def test_knowledge_generation_cancels_after_read_only_preflight(self):
        report = {
            "status": "ready_for_extraction",
            "episode_count": 1,
            "paragraph_count": 1,
            "extraction_batch_count": 1,
            "minimum_provider_calls": 1,
            "max_provider_calls": 5,
            "tokenizer_sha256": "b" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps(report)))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "D:\\project\\Knowledge",
                "sample-project",
                "",
                "D:\\tokenizer.json",
                "request-model",
                "100000",
                "64000",
                "4096",
                "2048",
                "64",
                "5",
                "run-cancelled",
                "yes",
                "no",
            )
        )
        translator_cli.dispatch(
            "knowledge-generate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        self.assertEqual(runner.call_count, 1)
        self.assertIn("Provider 未被调用", output.getvalue())

    def test_knowledge_generation_preflight_failure_never_starts_provider(self):
        runner = Mock(return_value=Mock(returncode=1, stdout="", stderr="private"))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "D:\\project\\Knowledge",
                "sample-project",
                "",
                "D:\\tokenizer.json",
                "request-model",
                "100000",
                "64000",
                "4096",
                "2048",
                "64",
                "5",
                "run-failed",
                "yes",
            )
        )
        translator_cli.dispatch(
            "knowledge-generate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        runner.assert_called_once()
        self.assertIn("未启动 Provider 调用", output.getvalue())
        self.assertNotIn("private", output.getvalue())

    def test_knowledge_review_plan_uses_explicit_read_only_arguments(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive data\\祝福",
                "source_catalog.raw.json",
                "source_checkpoint.raw-html.json",
                "bundles\\bundle-set.json",
                "custom-source-manifest.json",
                "custom-editions-manifest.json",
                "D:\\human edition",
                "D:\\AI edition",
                "D:\\Knowledge candidates",
                "D:\\tokenizers\\review tokenizer.json",
                "declared-review-model",
                "128000",
                "8192",
                "4096",
                "128",
                "24",
                "yes",
            )
        )

        translator_cli.dispatch(
            "knowledge-review-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "review_knowledge_candidates.py"
                ),
                "--knowledge-root",
                "D:\\Knowledge candidates",
                "--source-root",
                "D:\\archive data\\祝福",
                "--manifest",
                "custom-source-manifest.json",
                "--edition-manifest",
                "custom-editions-manifest.json",
                "--catalog",
                "source_catalog.raw.json",
                "--checkpoint",
                "source_checkpoint.raw-html.json",
                "--bundle-set",
                "bundles\\bundle-set.json",
                "--human-root",
                "D:\\human edition",
                "--ai-root",
                "D:\\AI edition",
                "--tokenizer-json",
                "D:\\tokenizers\\review tokenizer.json",
                "--model-id",
                "declared-review-model",
                "--context-window-tokens",
                "128000",
                "--max-output-tokens",
                "8192",
                "--safety-margin-tokens",
                "4096",
                "--message-overhead-tokens",
                "128",
                "--max-provider-calls",
                "24",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertNotIn("--execute", args[0])
        self.assertIn("不读取凭据、不联网、不写文件", output.getvalue())
        self.assertIn("不输出原文或候选证据段落", output.getvalue())
        self.assertIn("模型/tokenizer 匹配", output.getvalue())

    def test_knowledge_review_plan_cancels_before_start_when_paths_are_missing(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "",
            )
        )

        translator_cli.dispatch(
            "knowledge-review-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertIn("必填路径为空", output.getvalue())
        runner.assert_not_called()

    def test_knowledge_review_plan_uses_project_path_defaults(self):
        context = {
            "source_root": "D:\\archive",
            "catalog": "catalog.raw.json",
            "checkpoint": "checkpoint.full.json",
            "bundle_set": "bundles\\bundle-set.json",
            "manifest": "custom-source-manifest.json",
            "edition_manifest": "custom-editions-manifest.json",
            "human_root": "D:\\human",
            "ai_root": "D:\\ai",
            "knowledge_root": "D:\\Knowledge",
        }
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "D:\\tokenizer.json",
                "declared-model",
                "64000",
                "4096",
                "2048",
                "64",
                "",
                "yes",
            )
        )

        translator_cli.dispatch(
            "knowledge-review-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        arguments = runner.call_args.args[0]
        self.assertIn("--knowledge-root", arguments)
        self.assertEqual(
            arguments[arguments.index("--knowledge-root") + 1],
            "D:\\Knowledge",
        )
        self.assertEqual(
            arguments[arguments.index("--bundle-set") + 1],
            "bundles\\bundle-set.json",
        )
        self.assertEqual(
            arguments[arguments.index("--edition-manifest") + 1],
            "custom-editions-manifest.json",
        )

    def test_knowledge_review_plan_rejects_invalid_call_limit(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "D:\\Knowledge",
                "D:\\tokenizer.json",
                "model-id",
                "64000",
                "4096",
                "2048",
                "64",
                "101",
            )
        )

        translator_cli.dispatch(
            "knowledge-review-plan",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertIn("未启动预检", output.getvalue())
        runner.assert_not_called()

    def test_knowledge_review_preflights_then_requires_provider_confirmation(self):
        plan_report = {
            "status": "plan_ready",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "review_candidate_count": 12,
            "review_batch_count": 3,
            "minimum_provider_calls": 3,
            "tokenizer_sha256": "a" * 64,
        }
        review_report = {
            "status": "resolution_required",
            "output": "KNOWLEDGE_AI_REVIEW_sample.json",
            "decision_counts": {
                "approved": 9,
                "rejected": 1,
                "escalated": 2,
            },
            "automatic_publication": "not_performed",
        }
        runner = Mock(
            side_effect=(
                Mock(returncode=0, stdout=json.dumps(plan_report), stderr=""),
                Mock(returncode=0, stdout=json.dumps(review_report), stderr=""),
            )
        )
        output = io.StringIO()
        context = {}
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundles\\bundle-set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "D:\\project\\Knowledge\\Candidates\\run-01",
                "sample-project",
                "",
                "D:\\tokenizer.json",
                "request-model",
                "128000",
                "8192",
                "4096",
                "128",
                "24",
                "yes",
                "yes",
            )
        )

        translator_cli.dispatch(
            "knowledge-review",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        self.assertEqual(runner.call_count, 2)
        plan_call, review_call = runner.call_args_list
        plan_argv = plan_call.args[0]
        review_argv = review_call.args[0]
        self.assertEqual(plan_argv[1], review_argv[1])
        self.assertNotIn("--execute", plan_argv)
        self.assertIn("--execute", review_argv)
        self.assertIn("--project", review_argv)
        self.assertIn("sample-project", review_argv)
        self.assertIn("--expected-model-id", review_argv)
        self.assertIn("request-model", review_argv)
        self.assertFalse(plan_call.kwargs["shell"])
        self.assertFalse(review_call.kwargs["shell"])
        self.assertEqual(plan_call.kwargs["stdout"], translator_cli.subprocess.PIPE)
        self.assertEqual(review_call.kwargs["stdout"], translator_cli.subprocess.PIPE)
        self.assertIn("12 项候选，3 批", output.getvalue())
        self.assertIn("未自动发布知识", output.getvalue())
        self.assertEqual(
            context["knowledge_review_report"].replace("\\", "/").split("/")[-1],
            "KNOWLEDGE_AI_REVIEW_sample.json",
        )

    def test_knowledge_review_cancellation_never_starts_provider(self):
        plan_report = {
            "status": "plan_ready",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "review_candidate_count": 1,
            "review_batch_count": 1,
            "minimum_provider_calls": 1,
            "tokenizer_sha256": "a" * 64,
        }
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps(plan_report)))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "D:\\Knowledge\\Candidates\\run-01",
                "sample-project",
                "",
                "D:\\tokenizer.json",
                "request-model",
                "64000",
                "4096",
                "2048",
                "64",
                "10",
                "yes",
                "no",
            )
        )
        translator_cli.dispatch(
            "knowledge-review",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        runner.assert_called_once()
        self.assertIn("Provider 未被调用", output.getvalue())

    def test_knowledge_check_uses_explicit_bundle_paths_and_confirms_reads(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive data\\祝福",
                "catalog.raw.json",
                "checkpoint.raw.json",
                "bundles\\bundle-set.json",
                "custom-source-manifest.json",
                "custom-editions-manifest.json",
                "D:\\human edition",
                "D:\\AI edition",
                "D:\\Knowledge\\KNOWLEDGE_PROVENANCE_draft.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "knowledge-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "validate_knowledge_provenance.py"
                ),
                "--root",
                "D:\\archive data\\祝福",
                "--manifest",
                "custom-source-manifest.json",
                "--provenance",
                "D:\\Knowledge\\KNOWLEDGE_PROVENANCE_draft.json",
                "--catalog",
                "catalog.raw.json",
                "--checkpoint",
                "checkpoint.raw.json",
                "--bundle-set",
                "bundles\\bundle-set.json",
                "--human-root",
                "D:\\human edition",
                "--ai-root",
                "D:\\AI edition",
                "--edition-manifest",
                "custom-editions-manifest.json",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("不输出原文、不读取凭据、不联网、不写文件", output.getvalue())
        self.assertIn("custom-editions-manifest.json", output.getvalue())
        self.assertIn("KNOWLEDGE_PROVENANCE_draft.json", output.getvalue())

    def test_knowledge_check_cancels_when_bundle_or_provenance_path_is_missing(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "",
                "",
                "D:\\human",
                "",
                "provenance.json",
            )
        )
        translator_cli.dispatch(
            "knowledge-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        self.assertIn("必填路径为空", output.getvalue())
        runner.assert_not_called()

    def test_tm_check_uses_explicit_paths_and_confirms_no_config_access(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\Knowledge data\\translation_memory.json",
                "D:\\Source Archive",
                "D:\\Translated Output",
                "D:\\RAWs_AI",
                "custom-source-manifest.json",
                "custom-editions-manifest.json",
                "custom-ai-index.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "tm-check",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "validate_tm_provenance.py"
                ),
                "--tm",
                "D:\\Knowledge data\\translation_memory.json",
                "--source-root",
                "D:\\Source Archive",
                "--translation-root",
                "D:\\Translated Output",
                "--ai-root",
                "D:\\RAWs_AI",
                "--manifest",
                "custom-source-manifest.json",
                "--edition-manifest",
                "custom-editions-manifest.json",
                "--ai-index",
                "custom-ai-index.json",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("不读取配置或凭据、不联网、不写文件", output.getvalue())
        self.assertIn("只输出状态与原因", output.getvalue())

    def test_tm_check_cancel_does_not_start_process(self):
        runner = Mock()
        output = io.StringIO()
        translator_cli.dispatch(
            "tm-check",
            process_runner=runner,
            input_fn=lambda _: "",
            output=output,
        )
        self.assertIn("已取消 TM 来源校验", output.getvalue())
        runner.assert_not_called()

    def test_help_flag_does_not_start_interactive_session(self):
        with patch.object(translator_cli, "run_session") as run_session:
            with self.assertRaises(SystemExit) as exit_info:
                translator_cli.main(["--help"])
        self.assertEqual(exit_info.exception.code, 0)
        run_session.assert_not_called()


if __name__ == "__main__":
    unittest.main()
