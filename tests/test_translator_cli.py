import asyncio
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from api_pool_runtime import load_saved_provider_environment
from api_pool_store import save_profile
from knowledge_cost_budget import estimate_knowledge_cost_budget
from knowledge_extraction_execution import KnowledgeExtractionLedger
from pipeline import validate_provider_base_url
import translator_cli


def _knowledge_cost_report(input_limit, output_limit, calls):
    return estimate_knowledge_cost_budget(
        cost_unit="USD",
        input_price_per_million_tokens=0.5,
        output_price_per_million_tokens=2,
        max_estimated_cost=100,
        max_input_tokens_per_request=input_limit,
        max_output_tokens_per_request=output_limit,
        max_provider_calls=calls,
    )


def _knowledge_review_cost_report(
    *,
    context_window_tokens=128000,
    max_input_tokens=None,
    output_tokens=8192,
    safety_margin_tokens=4096,
    message_overhead_tokens=128,
    calls=24,
):
    input_limit = translator_cli.validate_batch_budget(
        context_window_tokens=context_window_tokens,
        max_input_tokens=max_input_tokens,
        max_output_tokens=output_tokens,
        safety_margin_tokens=safety_margin_tokens,
        message_overhead_tokens=message_overhead_tokens,
    )
    return _knowledge_cost_report(input_limit, output_tokens, calls)


def _knowledge_generation_answers(run_id="k5-run-01"):
    return iter(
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
            "0.5",
            "2",
            "USD",
            "100",
            run_id,
            "yes",
            "yes",
        )
    )


def _create_unknown_synthesis_attempt(candidate_dir, *, checkpointed=False):
    ledger = KnowledgeExtractionLedger(
        candidate_dir,
        {"synthetic_cli_retry": True},
    )

    if checkpointed:
        async def invalid_response():
            response = SimpleNamespace(
                id="synthetic-checkpointed-response",
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content='{"ok":true}'),
                        finish_reason="stop",
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=1),
            )
            return response

        def reject_response(text, finish_reason, prompt_tokens):
            raise ValueError("synthetic validation failure")
    else:
        async def invalid_response():
            raise TimeoutError("synthetic timeout")

        reject_response = lambda text, finish_reason, prompt_tokens: text

    try:
        asyncio.run(
            ledger.execute(
                "synthesis-R001B0001",
                phase="synthesis",
                model_id="synthetic-model",
                request_payload={"messages": [{"role": "user", "content": "test"}]},
                provider_call=invalid_response,
                validate_response=reject_response,
            )
        )
    except (TimeoutError, ValueError):
        pass


class TranslatorCliTests(unittest.TestCase):
    def test_join_path_preserves_windows_and_native_posix_styles(self):
        self.assertEqual(
            translator_cli._join_path_preserving_style(
                "D:\\HumanEdition",
                "SOURCE_MAP.json",
            ),
            "D:\\HumanEdition\\SOURCE_MAP.json",
        )
        posix_root = "/tmp/human-edition"
        self.assertEqual(
            translator_cli._join_path_preserving_style(
                posix_root,
                "SOURCE_MAP.json",
            ),
            str(Path(posix_root) / "SOURCE_MAP.json"),
        )

    def setUp(self):
        self.profile_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.profile_directory.cleanup)
        self.profile_path = Path(self.profile_directory.name) / "api-pool.json"
        profile_path_patch = patch.object(
            translator_cli,
            "default_profile_path",
            return_value=self.profile_path,
        )
        profile_path_patch.start()
        self.addCleanup(profile_path_patch.stop)
        loader_patch = patch.object(
            translator_cli,
            "load_saved_provider_environment",
            return_value=None,
        )
        loader_patch.start()
        self.addCleanup(loader_patch.stop)

    def test_command_registry_is_unique_and_menu_uses_registered_actions(self):
        names = [command.name for command in translator_cli.COMMANDS]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn(("api", "配置 API 池"), translator_cli.MENU_OPTIONS)
        self.assertIn(("api-diagnose", "诊断本地 API 配置"), translator_cli.MENU_OPTIONS)
        self.assertIn(("api-capabilities", "管理模型能力登记"), translator_cli.MENU_OPTIONS)
        self.assertIn(
            ("api-catalog-sync", "同步官方模型资料"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(("project", "设置本次会话项目"), translator_cli.MENU_OPTIONS)
        self.assertIn(("project-clear", "清除会话项目"), translator_cli.MENU_OPTIONS)
        self.assertIn(("status", "查看本地配置状态"), translator_cli.MENU_OPTIONS)
        self.assertIn(
            ("source-ingest", "采集公开来源"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("source-import", "导入本地来源"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(("source-check", "校验来源清单"), translator_cli.MENU_OPTIONS)
        self.assertIn(
            ("editions-prepare", "生成 AI/人读来源版"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(("editions-check", "校验 AI/人读来源版"), translator_cli.MENU_OPTIONS)
        self.assertIn(("translation-plan", "预览翻译计划"), translator_cli.MENU_OPTIONS)
        self.assertIn(("translation-plan-save", "保存翻译计划"), translator_cli.MENU_OPTIONS)
        self.assertIn(
            (
                "local-bundle-translation-plan",
                "从本地 verified bundle 创建翻译计划",
            ),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-review-template", "生成计划审核模板"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-plan-content-review", "审阅计划与来源内容"),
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
        self.assertIn(
            ("translation-publish-run", "批量发布已审核译文"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-run", "执行已批准的翻译计划"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("local-bundle-translation-run", "执行已批准的本地 bundle 计划"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-ai-review", "AI 审核、返工并发布"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("translation-decision-shadow", "Gemini D1 译文风险旁路"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("epub-candidate", "构建 EPUB 候选"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("metadata-prepare", "创建元数据翻译计划"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("metadata-generate", "生成元数据翻译候选"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("metadata-import", "导入元数据译文"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("metadata-review", "审核元数据候选"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("metadata-publish", "发布已审核元数据"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("metadata-epub-candidate", "构建元数据 EPUB 候选"),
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
        self.assertIn(
            ("knowledge-review-prepare", "准备知识人工审核模板"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("knowledge-publish", "发布已批准知识"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(("knowledge-check", "校验知识来源版本"), translator_cli.MENU_OPTIONS)
        self.assertIn(("tm-check", "校验 TM 来源版本"), translator_cli.MENU_OPTIONS)
        self.assertIn(
            ("tm-decision-evaluate", "评估 Gemini Decision 排序"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("tm-decision-label", "标注 Gemini Decision 样本"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("tm-decision-agreement", "比较 Gemini Decision 人工标注"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("tm-decision-trial", "采集 Gemini Decision 试验"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("tm-embedding-evaluate", "评估 Gemini Embedding 检索"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            (
                "tm-model-ablation-evaluate",
                "联合评估 Gemini Decision 与 Embedding",
            ),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            (
                "gemini-quality-review-export",
                "导出 Gemini development 盲评包",
            ),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            (
                "gemini-quality-review-analyze",
                "分析 Gemini development 盲评表",
            ),
            translator_cli.MENU_OPTIONS,
        )
        self.assertEqual(
            translator_cli.parse_command("/gemini-quality-review-export"),
            "gemini-quality-review-export",
        )
        self.assertEqual(
            translator_cli.parse_command("/gemini-quality-review-analyze"),
            "gemini-quality-review-analyze",
        )
        self.assertEqual(
            translator_cli.parse_command("/tm-model-ablation-evaluate"),
            "tm-model-ablation-evaluate",
        )
        self.assertIn(
            ("tm-embedding-candidate", "生成 TM 嵌入候选"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("tm-review-prepare", "准备 TM 人工审核模板"),
            translator_cli.MENU_OPTIONS,
        )
        self.assertIn(
            ("tm-publish-reviewed", "发布已批准 TM 快照"),
            translator_cli.MENU_OPTIONS,
        )

    def test_tm_ranking_evaluators_use_private_dataset_and_fixed_local_argv(self):
        dataset_path = Path(self.profile_directory.name) / "evaluation.json"
        human_score_path = Path(self.profile_directory.name) / "human-scores.json"
        query_groups_path = Path(self.profile_directory.name) / "query-groups.json"
        dataset_path.write_text("{}", encoding="utf-8")
        human_score_path.write_text("{}", encoding="utf-8")
        query_groups_path.write_text("{}", encoding="utf-8")
        for command_name, script_name, label, supports_human_scores in (
            (
                "tm-decision-evaluate",
                "evaluate_tm_decision.py",
                "Gemini Decision 排序评估",
                True,
            ),
            (
                "tm-embedding-evaluate",
                "evaluate_tm_embeddings.py",
                "Gemini Embedding 检索评估",
                False,
            ),
        ):
            with self.subTest(command=command_name):
                runner = Mock(return_value=Mock(returncode=0))
                output = io.StringIO()
                answers = iter(
                    (
                        (
                            str(dataset_path),
                            "1",
                            str(human_score_path),
                            str(query_groups_path),
                            "yes",
                        )
                        if supports_human_scores
                        else (
                            str(dataset_path),
                            "1",
                            str(query_groups_path),
                            "yes",
                        )
                    )
                )
                translator_cli.dispatch(
                    command_name,
                    process_runner=runner,
                    input_fn=lambda _: next(answers),
                    output=output,
                )

                args, kwargs = runner.call_args
                expected_argv = [
                    translator_cli.sys.executable,
                    str(translator_cli.REPO_ROOT / "scripts" / script_name),
                    str(dataset_path.resolve()),
                    "--split",
                    "development",
                ]
                if supports_human_scores:
                    expected_argv.extend(
                        [
                            "--human-score-labels",
                            str(human_score_path.resolve()),
                        ]
                    )
                expected_argv.extend(
                    ["--query-groups", str(query_groups_path.resolve())]
                )
                self.assertEqual(
                    args[0],
                    expected_argv,
                )
                self.assertFalse(kwargs["shell"])
                self.assertIn("不读取 API profile/凭据，不联网", output.getvalue())
                translator_cli.load_saved_provider_environment.assert_not_called()

    def test_tm_model_ablation_evaluator_uses_private_datasets_and_fixed_argv(self):
        root = Path(self.profile_directory.name)
        dataset_paths = [
            root / "embedding-ranking.json",
            root / "baseline-decision.json",
            root / "candidate-decision.json",
        ]
        query_groups_path = root / "query-groups.json"
        for path in [*dataset_paths, query_groups_path]:
            path.write_text("{}", encoding="utf-8")

        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                *(str(path) for path in dataset_paths),
                "1",
                str(query_groups_path),
                "yes",
            )
        )
        translator_cli.dispatch(
            "tm-model-ablation-evaluate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        argv, kwargs = runner.call_args
        self.assertEqual(
            argv[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "evaluate_tm_model_ablation.py"
                ),
                *(str(path.resolve()) for path in dataset_paths),
                "--split",
                "development",
                "--query-groups",
                str(query_groups_path.resolve()),
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("held-out", output.getvalue())
        self.assertIn("不读取 API profile/凭据", output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_tm_model_ablation_evaluator_rejects_repository_dataset(self):
        root = Path(self.profile_directory.name)
        embedding_path = root / "embedding-ranking.json"
        embedding_path.write_text("{}", encoding="utf-8")
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                str(embedding_path),
                str(translator_cli.REPO_ROOT / "translator_cli.py"),
            )
        )

        translator_cli.dispatch(
            "tm-model-ablation-evaluate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("未启动工具", output.getvalue())

    def test_tm_model_ablation_evaluator_requires_explicit_held_out_selection(self):
        root = Path(self.profile_directory.name)
        dataset_paths = [root / f"dataset-{index}.json" for index in range(3)]
        for path in dataset_paths:
            path.write_text("{}", encoding="utf-8")

        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            [
                *(str(path) for path in dataset_paths),
                "3",
                str(root),
                "",
                "yes",
            ]
        )
        translator_cli.dispatch(
            "tm-model-ablation-evaluate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        argv, kwargs = runner.call_args
        self.assertIn("--split", argv[0])
        self.assertEqual(argv[0][argv[0].index("--split") + 1], "held_out")
        self.assertIn("--state-directory", argv[0])
        self.assertFalse(kwargs["shell"])
        self.assertIn("held_out", output.getvalue())

    def test_tm_model_ablation_evaluator_cancel_does_not_start_tool(self):
        root = Path(self.profile_directory.name)
        dataset_paths = [root / f"dataset-{index}.json" for index in range(3)]
        for path in dataset_paths:
            path.write_text("{}", encoding="utf-8")
        runner = Mock()
        output = io.StringIO()
        answers = iter([*(str(path) for path in dataset_paths), "1", "", "no"])

        translator_cli.dispatch(
            "tm-model-ablation-evaluate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("已取消校验", output.getvalue())

    def test_gemini_quality_review_export_uses_private_new_directory(self):
        target = Path(self.profile_directory.name) / "reviewer-01"
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter((str(target), "yes"))

        translator_cli.dispatch(
            "gemini-quality-review-export",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        argv, kwargs = runner.call_args
        self.assertEqual(
            argv[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "export_gemini_quality_calibration_packet.py"
                ),
                "--output-dir",
                str(target.resolve()),
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("不读取/导出答案键、held-out packet", output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_gemini_quality_review_export_rejects_repository_path(self):
        target = translator_cli.REPO_ROOT / "not-created-review-export"
        runner = Mock()
        output = io.StringIO()
        answers = iter((str(target),))

        translator_cli.dispatch(
            "gemini-quality-review-export",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("未启动工具", output.getvalue())
        self.assertFalse(target.exists())

    def test_gemini_quality_review_export_cancel_does_not_start_tool(self):
        target = Path(self.profile_directory.name) / "reviewer-01"
        runner = Mock()
        output = io.StringIO()
        answers = iter((str(target), "no"))

        translator_cli.dispatch(
            "gemini-quality-review-export",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("已取消；尚未启动导出", output.getvalue())

    def test_gemini_quality_review_export_runs_through_session_menu(self):
        target = Path(self.profile_directory.name) / "reviewer-01"
        output = io.StringIO()
        selected = iter(("gemini-quality-review-export", "quit"))
        answers = iter((str(target), "yes"))

        def capture_runner(arguments, **kwargs):
            kwargs.update(
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            return subprocess.run(arguments, **kwargs)

        result = translator_cli._run_session(
            menu_selector=lambda: next(selected),
            input_fn=lambda _: next(answers),
            output=output,
            process_runner=capture_runner,
        )

        self.assertEqual(0, result)
        self.assertIn("development 评审包导出完成", output.getvalue())
        self.assertEqual(
            {
                "review-packet.json",
                "reviewer-form.csv",
                "export-manifest.json",
            },
            {path.name for path in target.iterdir()},
        )

    def test_gemini_quality_review_analyze_uses_external_forms_and_new_report(self):
        forms = [
            Path(self.profile_directory.name) / "reviewer-01.csv",
            Path(self.profile_directory.name) / "reviewer-02.csv",
        ]
        for path in forms:
            path.write_text("case_id,reviewer_id\n", encoding="utf-8")
        target = Path(self.profile_directory.name) / "calibration-report.json"
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "2",
                str(forms[0]),
                str(forms[1]),
                str(target),
                "yes",
            )
        )

        translator_cli.dispatch(
            "gemini-quality-review-analyze",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        argv, kwargs = runner.call_args
        self.assertEqual(
            argv[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "evaluate_gemini_quality_calibration.py"
                ),
                "--review-form",
                str(forms[0].resolve()),
                "--review-form",
                str(forms[1].resolve()),
                "--output",
                str(target.resolve()),
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("不评价 Gemini", output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_gemini_quality_review_analyze_rejects_repository_paths(self):
        form = translator_cli.REPO_ROOT / "README.md"
        target = translator_cli.REPO_ROOT / "not-created-calibration.json"
        runner = Mock()
        output = io.StringIO()
        answers = iter(("2", str(form), str(form), str(target)))

        translator_cli.dispatch(
            "gemini-quality-review-analyze",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("未启动工具", output.getvalue())
        self.assertFalse(target.exists())

    def test_gemini_quality_review_analyze_rejects_relative_form_paths(self):
        target = Path(self.profile_directory.name) / "calibration-report.json"
        runner = Mock()
        output = io.StringIO()
        answers = iter(("2", "reviewer-01.csv"))

        translator_cli.dispatch(
            "gemini-quality-review-analyze",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("未启动工具", output.getvalue())
        self.assertFalse(target.exists())

    def test_gemini_quality_review_analyze_cancel_does_not_start_tool(self):
        forms = [
            Path(self.profile_directory.name) / "reviewer-01.csv",
            Path(self.profile_directory.name) / "reviewer-02.csv",
        ]
        for path in forms:
            path.write_text("case_id,reviewer_id\n", encoding="utf-8")
        target = Path(self.profile_directory.name) / "calibration-report.json"
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            ("2", str(forms[0]), str(forms[1]), str(target), "no")
        )

        translator_cli.dispatch(
            "gemini-quality-review-analyze",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("已取消；尚未启动分析", output.getvalue())

    def test_gemini_quality_review_analyze_runs_through_session_menu(self):
        from tests.test_gemini_quality_calibration import _review_form

        forms = [
            Path(self.profile_directory.name) / "reviewer-01.csv",
            Path(self.profile_directory.name) / "reviewer-02.csv",
        ]
        forms[0].write_bytes(_review_form("reviewer-alpha"))
        forms[1].write_bytes(_review_form("reviewer-beta"))
        target = Path(self.profile_directory.name) / "calibration-report.json"
        output = io.StringIO()
        selected = iter(("gemini-quality-review-analyze", "quit"))
        answers = iter(
            (
                "2",
                str(forms[0]),
                str(forms[1]),
                str(target),
                "yes",
            )
        )

        def run_confirmed_analysis(arguments, **kwargs):
            kwargs.pop("stdin", None)
            kwargs.update(
                input="ANALYZE DEVELOPMENT CALIBRATION\n",
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            return subprocess.run(arguments, **kwargs)

        result = translator_cli._run_session(
            menu_selector=lambda: next(selected),
            input_fn=lambda _: next(answers),
            output=output,
            process_runner=run_confirmed_analysis,
        )

        self.assertEqual(0, result)
        self.assertIn("development 评审汇总完成", output.getvalue())
        report = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(2, report["reviewer_count"])

    def test_tm_decision_evaluator_can_skip_optional_human_score_labels(self):
        dataset_path = Path(self.profile_directory.name) / "evaluation.json"
        dataset_path.write_text("{}", encoding="utf-8")
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter((str(dataset_path), "1", "", "", "yes"))

        translator_cli.dispatch(
            "tm-decision-evaluate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertEqual(
            runner.call_args.args[0][-2:],
            ["--split", "development"],
        )
        self.assertIn("人工评分 sidecar：未提供", output.getvalue())

    def test_tm_decision_evaluator_rejects_repository_sidecar(self):
        dataset_path = Path(self.profile_directory.name) / "evaluation.json"
        dataset_path.write_text("{}", encoding="utf-8")
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                str(dataset_path),
                "1",
                str(translator_cli.REPO_ROOT / "translator_cli.py"),
            )
        )

        translator_cli.dispatch(
            "tm-decision-evaluate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("未启动工具", output.getvalue())

    def test_tm_decision_label_uses_confirmed_private_local_tool(self):
        root = Path(self.profile_directory.name)
        worksheet = root / "label-sheet.json"
        output_path = root / "labeled-trial.json"
        score_path = root / "labeled-trial.human-scores.json"
        worksheet.write_text("{}", encoding="utf-8")
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                str(worksheet),
                str(output_path),
                "reviewer-01",
                "yes",
            )
        )

        translator_cli.dispatch(
            "tm-decision-label",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        argv = runner.call_args.args[0]
        self.assertEqual(
            argv[:2],
            [
                translator_cli.sys.executable,
                str(translator_cli.REPO_ROOT / "scripts" / "label_tm_decision.py"),
            ],
        )
        self.assertTrue(Path(argv[2]).samefile(worksheet))
        self.assertEqual(Path(argv[3]).name, output_path.name)
        self.assertTrue(Path(argv[3]).parent.samefile(root))
        self.assertEqual(
            argv[4:7],
            ["--reviewer", "reviewer-01", "--human-score-output"],
        )
        self.assertEqual(Path(argv[7]).name, score_path.name)
        self.assertTrue(Path(argv[7]).parent.samefile(root))
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("不读取 API profile/凭据、不联网", output.getvalue())
        self.assertIn(score_path.name, output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_tm_decision_label_rejects_existing_default_score_sidecar(self):
        root = Path(self.profile_directory.name)
        worksheet = root / "label-sheet.json"
        output_path = root / "labeled-trial.json"
        score_path = root / "labeled-trial.human-scores.json"
        worksheet.write_text("{}", encoding="utf-8")
        score_path.write_text("existing", encoding="utf-8")
        runner = Mock()
        output = io.StringIO()
        answers = iter((str(worksheet), str(output_path)))

        translator_cli.dispatch(
            "tm-decision-label",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("路径无效", output.getvalue())

    def test_tm_decision_agreement_uses_confirmed_private_local_tool(self):
        root = Path(self.profile_directory.name)
        first_path = root / "reviewer-01.json"
        second_path = root / "reviewer-02.json"
        first_path.write_text("{}", encoding="utf-8")
        second_path.write_text("{}", encoding="utf-8")
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter((str(first_path), str(second_path), "yes"))

        translator_cli.dispatch(
            "tm-decision-agreement",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertEqual(
            runner.call_args.args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "compare_tm_decision_labels.py"
                ),
                str(first_path.resolve()),
                str(second_path.resolve()),
            ],
        )
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("不读取含原译文的 trial 文件", output.getvalue())
        self.assertIn("不能证明身份或审核独立性", output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_tm_decision_agreement_rejects_same_sidecar_path(self):
        path = Path(self.profile_directory.name) / "reviewer.json"
        path.write_text("{}", encoding="utf-8")
        runner = Mock()
        output = io.StringIO()
        answers = iter((str(path), str(path)))

        translator_cli.dispatch(
            "tm-decision-agreement",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("未启动工具", output.getvalue())

    def test_tm_decision_trial_dry_run_uses_private_paths_and_fixed_argv(self):
        root = Path(self.profile_directory.name)
        trial_path = root / "trial.json"
        output_directory = root / "results"
        trial_path.write_text("{}", encoding="utf-8")
        output_directory.mkdir()
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter((str(trial_path), str(output_directory), "1", "1", "yes"))

        translator_cli.dispatch(
            "tm-decision-trial",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertEqual(
            runner.call_args.args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "run_tm_decision_trial.py"
                ),
                str(trial_path.resolve()),
                str(output_directory.resolve()),
                "--split",
                "development",
            ],
        )
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIsNone(runner.call_args.kwargs["stdin"])
        self.assertIn("不读取 API profile/凭据", output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_tm_decision_trial_send_requires_explicit_confirmation(self):
        root = Path(self.profile_directory.name)
        trial_path = root / "trial.json"
        output_directory = root / "results"
        trial_path.write_text("{}", encoding="utf-8")
        output_directory.mkdir()
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter((str(trial_path), str(output_directory), "1", "2", "yes"))

        translator_cli.dispatch(
            "tm-decision-trial",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertEqual(runner.call_args.args[0][-1], "--send")
        self.assertIsNone(runner.call_args.kwargs["stdin"])
        self.assertIn("日文原文与中文译文", output.getvalue())
        self.assertIn("source_text/translation_text 授权及预算", output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_tm_decision_trial_resolution_uses_explicit_mode_and_query(self):
        root = Path(self.profile_directory.name)
        trial_path = root / "trial.json"
        output_directory = root / "results"
        trial_path.write_text("{}", encoding="utf-8")
        output_directory.mkdir()
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                str(trial_path),
                str(output_directory),
                "1",
                "4",
                "dev-q-1",
                "1",
                "yes",
            )
        )

        translator_cli.dispatch(
            "tm-decision-trial",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertEqual(
            runner.call_args.args[0][-6:],
            [
                "--split",
                "development",
                "--resolve-unknown",
                "dev-q-1",
                "--resolution",
                "confirmed_not_sent",
            ],
        )
        self.assertIn("服务商记录确认未收到", output.getvalue())
        translator_cli.load_saved_provider_environment.assert_not_called()

    def test_tm_decision_trial_cancellation_and_invalid_held_out_freeze_do_not_run(self):
        root = Path(self.profile_directory.name)
        trial_path = root / "trial.json"
        output_directory = root / "results"
        trial_path.write_text("{}", encoding="utf-8")
        output_directory.mkdir()
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter((str(trial_path), str(output_directory), "2", "3"))

        translator_cli.dispatch(
            "tm-decision-trial",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("只能冻结 development split", output.getvalue())

        output = io.StringIO()
        answers = iter((str(trial_path), str(output_directory), "1", "2", "no"))
        translator_cli.dispatch(
            "tm-decision-trial",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        runner.assert_not_called()
        self.assertIn("未启动子命令", output.getvalue())

    def test_tm_decision_evaluator_requires_explicit_held_out_selection(self):
        dataset_path = Path(self.profile_directory.name) / "evaluation.json"
        dataset_path.write_text("{}", encoding="utf-8")
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter((str(dataset_path), "2", "", "", "yes"))

        translator_cli.dispatch(
            "tm-decision-evaluate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertEqual(
            runner.call_args.args[0][-2:],
            ["--split", "held_out"],
        )
        self.assertIn("仅在方案和门槛冻结后查看", output.getvalue())

    def test_tm_ranking_evaluator_rejects_dataset_inside_repository(self):
        with self.assertRaisesRegex(
            ValueError,
            "outside the repository",
        ):
            translator_cli._resolve_private_evaluation_dataset(
                str(translator_cli.REPO_ROOT / "translator_cli.py")
            )

    def test_tm_decision_trial_rejects_output_directory_inside_repository(self):
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            translator_cli._resolve_private_evaluation_output_directory(
                str(translator_cli.REPO_ROOT)
            )

    def test_metadata_prepare_uses_existing_bundle_contract(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        context = {
            "source_root": "D:\\project\\SourceArchive",
            "catalog": "catalog.json",
            "checkpoint": "checkpoint.json",
            "bundle_set": "bundles\\set.json",
            "human_root": "D:\\project\\生肉",
            "ai_root": "D:\\project\\RAWs_AI",
        }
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
                "metadata-plan.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "metadata-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0][1],
            str(translator_cli.REPO_ROOT / "scripts" / "prepare_metadata_translation.py"),
        )
        self.assertEqual(
            args[0][2:],
            [
                "--source-root",
                context["source_root"],
                "--catalog",
                context["catalog"],
                "--checkpoint",
                context["checkpoint"],
                "--bundle-set",
                context["bundle_set"].replace("\\", "/"),
                "--human-root",
                context["human_root"],
                "--ai-root",
                context["ai_root"],
                "--manifest",
                "source_manifest.json",
                "--edition-manifest",
                "source_editions_manifest.json",
                "--plan-name",
                "metadata-plan.json",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertEqual(
            context["metadata_plan"],
            str(
                Path(context["source_root"]).parent
                / "Workflow"
                / "Plans"
                / "metadata-plan.json"
            ),
        )
        self.assertIn("不包含章节正文", output.getvalue())

    def test_metadata_import_and_review_use_fixed_script_arguments(self):
        runner = Mock(return_value=Mock(returncode=0))
        project_root = Path(self.profile_directory.name).resolve()
        plan_path = (
            project_root
            / "Workflow"
            / "Plans"
            / "plan.json"
        )
        source_root = project_root / "SourceArchive"
        translation_path = (
            project_root
            / "Translations"
            / "translated.json"
        )
        context = {"metadata_plan": str(plan_path)}
        output = io.StringIO()
        import_answers = iter(
            (
                "",
                str(translation_path),
                "imported.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "metadata-import",
            process_runner=runner,
            input_fn=lambda _: next(import_answers),
            output=output,
            project_context=context,
        )
        self.assertEqual(
            runner.call_args.args[0][1],
            str(
                translator_cli.REPO_ROOT
                / "scripts"
                / "import_metadata_translation_candidate.py"
            ),
        )
        self.assertIn(
            str(translation_path.resolve()),
            runner.call_args.args[0],
        )
        self.assertEqual(
            context["metadata_candidate"],
            str((plan_path.parent / "imported.json").resolve()),
        )

        runner.reset_mock()
        review_answers = iter(
            (
                "1",
                "",
                "imported.json",
                str(source_root),
                "catalog.json",
                "",
                "review-template.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "metadata-review",
            process_runner=runner,
            input_fn=lambda _: next(review_answers),
            output=output,
            project_context=context,
            line_mode=True,
        )
        command = runner.call_args.args[0]
        self.assertIn(
            str(
                translator_cli.REPO_ROOT
                / "scripts"
                / "review_metadata_translation_candidate.py"
            ),
            command,
        )
        self.assertIn("--create-template", command)
        self.assertIn("review-template.json", command)
        self.assertIn("待编辑", output.getvalue())

    def test_metadata_review_finalize_and_publish_update_context(self):
        runner = Mock(return_value=Mock(returncode=0))
        project_root = Path(self.profile_directory.name).resolve()
        plan_path = project_root / "Workflow" / "Plans" / "plan.json"
        candidate_path = plan_path.parent / "candidate.json"
        source_root = project_root / "SourceArchive"
        context = {
            "metadata_plan": str(plan_path),
            "metadata_candidate": str(candidate_path),
        }
        output = io.StringIO()
        review_answers = iter(
            (
                "2",
                "",
                "",
                str(source_root),
                "catalog.json",
                "",
                "review-template.json",
                "review.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "metadata-review",
            process_runner=runner,
            input_fn=lambda _: next(review_answers),
            output=output,
            project_context=context,
            line_mode=True,
        )
        review_command = runner.call_args.args[0]
        self.assertIn("--review-template", review_command)
        self.assertIn("--report-name", review_command)
        self.assertEqual(
            context["metadata_review"],
            str((plan_path.parent / "review.json").resolve()),
        )

        runner.reset_mock()
        publish_answers = iter(
            (
                "",
                "",
                "",
                str(source_root),
                "catalog.json",
                "",
                "approved-metadata.json",
                "yes",
            )
        )
        translator_cli.dispatch(
            "metadata-publish",
            process_runner=runner,
            input_fn=lambda _: next(publish_answers),
            output=output,
            project_context=context,
        )
        publish_command = runner.call_args.args[0]
        self.assertEqual(
            publish_command[1],
            str(
                translator_cli.REPO_ROOT
                / "scripts"
                / "publish_metadata_translation.py"
            ),
        )
        self.assertIn("review.json", publish_command)
        self.assertIn("approved-metadata.json", publish_command)
        self.assertEqual(
            context["metadata_artifact"],
            str(
                (project_root / "Metadata" / "approved-metadata.json").resolve()
            ),
        )

    def test_metadata_epub_candidate_binds_approved_inputs_and_limits(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as temporary_root:
            project_root = Path(temporary_root).resolve()
            input_root = project_root / "Translations"
            input_root.mkdir()
            (input_root / "catalog.json").write_text("{}", encoding="utf-8")
            metadata_plan = (
                project_root / "Workflow" / "Plans" / "plan.json"
            )
            metadata_candidate = metadata_plan.parent / "candidate.json"
            metadata_review = metadata_plan.parent / "review.json"
            metadata_artifact = project_root / "Metadata" / "approved.json"
            source_root = project_root / "SourceArchive"
            output_root = project_root / "EPUBCandidates"
            context = {
                "translation_root": str(input_root),
                "metadata_plan": str(metadata_plan),
                "metadata_candidate": str(metadata_candidate),
                "metadata_review": str(metadata_review),
                "metadata_artifact": str(metadata_artifact),
            }
            prompts = []
            answers = iter(
                (
                    "",
                    "catalog.json",
                    str(source_root),
                    "catalog.json",
                    "",
                    "",
                    "",
                    "",
                    "",
                    str(output_root),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "yes",
                )
            )
            translator_cli.dispatch(
                "metadata-epub-candidate",
                process_runner=runner,
                input_fn=lambda prompt: (
                    prompts.append(prompt),
                    next(answers),
                )[1],
                output=output,
                project_context=context,
            )

        command = runner.call_args.args[0]
        self.assertEqual(
            command[1],
            str(
                translator_cli.REPO_ROOT
                / "scripts"
                / "build_epub_candidate_with_metadata.py"
            ),
        )
        self.assertIn("--metadata-artifact", command)
        self.assertEqual(
            command[command.index("--metadata-artifact") + 1],
            metadata_artifact.name,
        )
        self.assertIn("--max-chapter-bytes", command)
        self.assertIn("16777216", command)
        self.assertIn("--timeout-seconds", command)
        self.assertIn("120", command)
        self.assertEqual(command[command.index("--epub-catalog") + 1], "catalog.json")
        self.assertTrue(any("相对路径" in prompt for prompt in prompts))

    def test_metadata_epub_candidate_rejects_absolute_catalog_before_build(self):
        runner = Mock()
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as temporary_root:
            input_root = Path(temporary_root) / "Translations"
            input_root.mkdir()
            absolute_catalog = input_root / "catalog.json"
            absolute_catalog.write_text("{}", encoding="utf-8")

            answers = iter((str(input_root), str(absolute_catalog)))
            translator_cli.dispatch(
                "metadata-epub-candidate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        runner.assert_not_called()
        self.assertIn("正斜杠相对路径", output.getvalue())
        self.assertIn("未启动构建", output.getvalue())

    def test_metadata_generation_preflights_then_executes_exact_registered_route(self):
        project_root = Path(self.profile_directory.name).resolve()
        metadata_plan = project_root / "Workflow" / "Plans" / "plan.json"
        metadata_candidate = metadata_plan.parent / "candidate.json"
        archive_root = project_root / "archive"
        route = {
            "slot": "main",
            "provider_id": "pool-main",
            "model_id": "synthetic-metadata-model",
            "endpoint_sha256": translator_cli.endpoint_fingerprint(
                "https://provider.test/v1"
            ),
            "endpoint_label": "https://provider.test",
            "protocol": "openai-compatible-chat",
            "model_origin_class": "overseas",
            "roles": ("METADATA_TRANSLATION_MODEL",),
            "tokenizer_path": str(project_root / "tokenizers" / "synthetic.json"),
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 8192,
            "max_output_tokens": 2048,
            "capability_source_kind": "channel_docs",
            "capability_sha256": "c" * 64,
        }
        report = {
            "status": "ready_for_operator_review",
            "model_id": "pool:main",
            "model_id_source": "operator_declared_not_verified",
            "tokenizer_sha256": "a" * 64,
            "provider_calls_made": 0,
            "files_written": 0,
            "source_values_in_report": False,
            "provider_cost_cap_enforced": False,
            "planned_batch_count": 2,
            "field_count": 3,
            "estimated_cost_upper_bound": 0.5,
            "max_estimated_cost": 1.0,
            "max_provider_calls": 100,
        }
        profile_environment = {
            "TRANSLATORAI_API_POOL": json.dumps(
                {
                    "main": {
                        "base_url": "https://provider.test/v1",
                        "model": "synthetic-metadata-model",
                        "protocol": "openai-compatible-chat",
                    }
                }
            ),
            "PROVIDER_DATA_POLICY": json.dumps(
                {"pool-main": ["source_text"]}
            ),
            "TRANSLATORAI_API_PROFILE_PATH": str(project_root / "api-pool.json"),
            "TRANSLATORAI_API_PROFILE_SHA256": "d" * 64,
            "METADATA_TRANSLATION_MODEL": "pool:main",
        }
        runner = Mock(
            side_effect=(
                Mock(returncode=0, stdout=json.dumps(report)),
                Mock(returncode=0),
            )
        )
        output = io.StringIO()
        context = {"metadata_plan": str(metadata_plan)}
        answers = iter(
            (
                "1",
                str(archive_root),
                "catalog.json",
                "",
                "",
                "256",
                "64",
                "0",
                "0",
                "1",
                "",
                "yes",
                "candidate.json",
                "yes",
            )
        )
        with (
            patch.object(
                translator_cli,
                "_metadata_capability_routes",
                side_effect=([route], [route]),
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
                return_value=profile_environment,
            ) as load_profile,
        ):
            translator_cli.dispatch(
                "metadata-generate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
                line_mode=True,
            )

        self.assertEqual(runner.call_count, 2)
        load_profile.assert_called_once()
        preflight_command = runner.call_args_list[0].args[0]
        execute_call = runner.call_args_list[1]
        execute_command = execute_call.args[0]
        self.assertNotIn("--execute", preflight_command)
        self.assertIn("--execute", execute_command)
        self.assertIn("--expected-capability-sha256", execute_command)
        self.assertIn("c" * 64, execute_command)
        self.assertNotIn(
            "TRANSLATORAI_POOL_KEY_MAIN",
            execute_call.kwargs["env"],
        )
        self.assertEqual(
            execute_call.kwargs["env"]["TRANSLATORAI_API_PROFILE_SHA256"],
            "d" * 64,
        )
        self.assertEqual(
            context["metadata_candidate"],
            str(metadata_candidate.resolve()),
        )
        self.assertIn("服务商不会强制执行", output.getvalue())
        self.assertNotIn("synthetic-key", output.getvalue())

    def test_metadata_generation_rejects_budget_report_limit_mismatch(self):
        route = {
            "slot": "main",
            "provider_id": "pool-main",
            "model_id": "synthetic-metadata-model",
            "endpoint_sha256": translator_cli.endpoint_fingerprint(
                "https://provider.test/v1"
            ),
            "endpoint_label": "https://provider.test",
            "protocol": "openai-compatible-chat",
            "model_origin_class": "overseas",
            "roles": ("METADATA_TRANSLATION_MODEL",),
            "tokenizer_path": "D:\\tokenizers\\synthetic.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 8192,
            "max_output_tokens": 2048,
            "capability_source_kind": "channel_docs",
            "capability_sha256": "c" * 64,
        }
        report = {
            "status": "ready_for_operator_review",
            "model_id": "pool:main",
            "model_id_source": "operator_declared_not_verified",
            "tokenizer_sha256": "a" * 64,
            "provider_calls_made": 0,
            "files_written": 0,
            "source_values_in_report": False,
            "provider_cost_cap_enforced": False,
            "planned_batch_count": 1,
            "field_count": 1,
            "estimated_cost_upper_bound": 0.5,
            "max_estimated_cost": 2.0,
            "max_provider_calls": 99,
        }
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps(report)))
        answers = iter(
            (
                "1",
                "D:\\archive",
                "catalog.json",
                "",
                "D:\\project\\Workflow\\Plans\\plan.json",
                "256",
                "64",
                "0",
                "0",
                "1",
                "",
                "yes",
            )
        )
        output = io.StringIO()
        with (
            patch.object(
                translator_cli,
                "_metadata_capability_routes",
                return_value=[route],
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
            ) as load_profile,
        ):
            translator_cli.dispatch(
                "metadata-generate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context={
                    "metadata_plan": "D:\\project\\Workflow\\Plans\\plan.json"
                },
                line_mode=True,
            )

        runner.assert_called_once()
        load_profile.assert_not_called()
        self.assertIn("未返回有效报告", output.getvalue())

    def test_metadata_generation_stops_when_route_changes_after_preflight(self):
        route = {
            "slot": "main",
            "provider_id": "pool-main",
            "model_id": "synthetic-metadata-model",
            "endpoint_sha256": "b" * 64,
            "endpoint_label": "https://provider.test",
            "protocol": "openai-compatible-chat",
            "model_origin_class": "overseas",
            "roles": ("METADATA_TRANSLATION_MODEL",),
            "tokenizer_path": "D:\\tokenizers\\synthetic.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 8192,
            "max_output_tokens": 2048,
            "capability_source_kind": "channel_docs",
            "capability_sha256": "c" * 64,
        }
        report = {
            "status": "ready_for_operator_review",
            "model_id": "pool:main",
            "model_id_source": "operator_declared_not_verified",
            "tokenizer_sha256": "a" * 64,
            "provider_calls_made": 0,
            "files_written": 0,
            "source_values_in_report": False,
            "provider_cost_cap_enforced": False,
            "planned_batch_count": 1,
            "field_count": 1,
            "estimated_cost_upper_bound": 0.5,
            "max_estimated_cost": 1.0,
            "max_provider_calls": 100,
        }
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps(report)))
        answers = iter(
            (
                "1",
                "D:\\archive",
                "catalog.json",
                "",
                "D:\\project\\Workflow\\Plans\\plan.json",
                "256",
                "64",
                "0",
                "0",
                "1",
                "",
                "yes",
                "candidate.json",
                "yes",
            )
        )
        output = io.StringIO()
        with (
            patch.object(
                translator_cli,
                "_metadata_capability_routes",
                side_effect=([route], []),
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
            ) as load_profile,
        ):
            translator_cli.dispatch(
                "metadata-generate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context={
                    "metadata_plan": "D:\\project\\Workflow\\Plans\\plan.json"
                },
                line_mode=True,
            )

        runner.assert_called_once()
        load_profile.assert_not_called()
        self.assertIn("未读取凭据或调用 Provider", output.getvalue())

    def test_metadata_generation_excludes_non_overseas_routes_before_preflight(self):
        routes = [
            {
                "slot": "main",
                "model_origin_class": "unknown",
            },
            {
                "slot": "domestic",
                "model_origin_class": "domestic",
            },
        ]
        output = io.StringIO()
        runner = Mock()
        with patch.object(
            translator_cli,
            "load_api_profile_metadata_routes",
            return_value=routes,
        ):
            translator_cli.dispatch(
                "metadata-generate",
                process_runner=runner,
                input_fn=lambda _: self.fail("No prompt is expected."),
                output=output,
                line_mode=True,
            )

        runner.assert_not_called()
        self.assertIn("metadata 专用职责", output.getvalue())
        self.assertIn("未读取凭据或启动 Provider", output.getvalue())

    def test_tui_menu_can_scroll_to_exit_in_compact_terminal(self):
        from interactive_selector import Application, select_option

        if Application is None:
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
            input_stream.send_text(
                "\x1b[B" * (len(translator_cli.MENU_OPTIONS) - 1) + "\r"
            )
            with create_app_session(input=input_stream, output=output):
                with patch(
                    "interactive_selector.supports_keyboard_selector",
                    return_value=True,
                ):
                    selected = select_option(
                        "翻译工作流",
                        translator_cli.MENU_OPTIONS,
                    )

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

    def test_explicit_line_mode_uses_numbered_menu_when_tty_is_available(self):
        output = io.StringIO()
        with patch(
            "translator_cli.supports_keyboard_selector",
            return_value=True,
        ):
            result = translator_cli.run_session(
                line_mode=True,
                input_fn=lambda _: "/quit",
                output=output,
            )

        self.assertEqual(result, 0)
        self.assertIn("1. 配置 API 池", output.getvalue())
        self.assertIn(
            f"{len(translator_cli.MENU_OPTIONS)}. 退出",
            output.getvalue(),
        )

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

    def test_api_subprocess_cancellation_returns_to_menu_without_failure_status(self):
        runner = Mock(return_value=Mock(returncode=130))
        selections = iter(("api", "quit"))
        output = io.StringIO()
        result = translator_cli.run_session(
            menu_selector=lambda: next(selections),
            output=output,
            process_runner=runner,
        )

        self.assertEqual(result, 0)
        self.assertIn("已取消 API 配置，返回主菜单。", output.getvalue())
        self.assertNotIn("退出码：130", output.getvalue())

    def test_api_setup_starts_isolated_interactive_child_and_propagates_line_mode(self):
        runner = Mock(return_value=Mock(returncode=0))
        translator_cli.dispatch(
            "api",
            process_runner=runner,
            output=io.StringIO(),
            line_mode=True,
        )

        command = runner.call_args.args[0]
        self.assertEqual(command[-2:], ["--interactive", "--line-mode"])
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIsNone(runner.call_args.kwargs["stdin"])

    def test_temporary_api_session_skips_saved_profile_and_strips_internal_marker(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        with (
            patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_TEMP_API_SESSION": "1",
                    "TRANSLATORAI_POOL_KEY_MAIN": "synthetic-key",
                    "TRANSLATORAI_API_PROFILE_PATH": "C:\\synthetic\\api-pool.json",
                    "TRANSLATORAI_API_PROFILE_SHA256": "a" * 64,
                },
                clear=True,
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
            ) as load_profile,
        ):
            provider_runner = translator_cli._process_runner_with_saved_profile(
                runner,
                input_fn=lambda _: "no",
                output=output,
            )
            provider_runner(["python", "workflow.py"], check=False, shell=False)

        load_profile.assert_not_called()
        environment = runner.call_args.kwargs["env"]
        self.assertEqual(environment["TRANSLATORAI_POOL_KEY_MAIN"], "synthetic-key")
        self.assertNotIn("TRANSLATORAI_TEMP_API_SESSION", environment)
        self.assertNotIn("TRANSLATORAI_API_PROFILE_PATH", environment)
        self.assertNotIn("TRANSLATORAI_API_PROFILE_SHA256", environment)

    def test_provider_runner_can_load_only_embedding_or_generation_bindings(self):
        runner = Mock(return_value=Mock(returncode=0))
        input_fn = lambda _: "yes"
        output = io.StringIO()
        generation_environment = {
            "INITIAL_MODEL": "pool:main",
            "TRANSLATORAI_POOL_KEY_MAIN": "synthetic-generation-key",
        }
        with patch(
            "translator_cli.load_saved_provider_environment",
            return_value=generation_environment,
        ) as load_profile:
            generation_runner = translator_cli._process_runner_with_saved_profile(
                runner,
                input_fn=input_fn,
                output=output,
                include_embedding_credentials=False,
                include_decision_credentials=False,
            )
            generation_runner(
                ["python", "metadata.py"],
                check=False,
                shell=False,
            )

        load_profile.assert_called_once_with(
            input_fn=input_fn,
            include_embedding_credentials=False,
            include_decision_credentials=False,
        )
        self.assertEqual(
            runner.call_args.kwargs["env"],
            generation_environment,
        )

        embedding_environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": '{"model":"gemini-embedding-2"}',
            "TRANSLATORAI_EMBEDDING_KEY": "synthetic-embedding-key",
        }
        with patch(
            "translator_cli.load_saved_embedding_environment",
            return_value=embedding_environment,
        ) as load_embedding:
            embedding_runner = translator_cli._process_runner_with_saved_profile(
                runner,
                input_fn=input_fn,
                output=output,
                embedding_only=True,
            )
            embedding_runner(
                ["python", "rebuild_tm_embeddings.py"],
                check=False,
                shell=False,
            )

        load_embedding.assert_called_once_with(input_fn=input_fn)
        self.assertEqual(
            runner.call_args.kwargs["env"],
            embedding_environment,
        )

    def test_confirmed_action_rejects_unknown_provider_environment_scope(self):
        with self.assertRaisesRegex(ValueError, "Provider environment scope"):
            translator_cli._run_confirmed_action(
                "missing.py",
                [],
                "summary",
                "confirm",
                "success",
                "failure",
                Mock(),
                input_fn=lambda _: "yes",
                output=io.StringIO(),
                provider_environment="unknown",
            )

    def test_saved_profile_flows_through_cli_wrapper_into_provider_child(self):
        roles = (
            "ANNOTATION_MODEL",
            "KNOWLEDGE_MODEL",
            "INITIAL_MODEL",
            "PROOFREAD_MODEL",
            "REFLECTION_MODEL",
            "STYLE_MODEL",
        )
        pool = {
            "main": {
                "base_url": "https://api.example/v1",
                "model": "synthetic-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        }
        assignments = {role: "main" for role in roles}
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        }
        vault = {}
        with patch(
            "api_pool_store.write_secret",
            side_effect=lambda reference, value: vault.update(
                {reference: value}
            ),
        ):
            save_profile(
                pool,
                assignments,
                "",
                grants,
                {"main": "synthetic-profile-key"},
                validate_provider_base_url,
                path=self.profile_path,
                profile_version=6,
            )

        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        parent_environment = {
            "PATH": os.environ.get("PATH", ""),
            "INITIAL_MODEL": "legacy-model",
            "TRANSLATORAI_POOL_KEY_STALE": "stale-key",
            "PROVIDER_DATA_POLICY": '{"legacy":["source_text"]}',
        }
        with (
            patch.dict(os.environ, parent_environment, clear=True),
            patch(
                "api_pool_runtime.default_profile_path",
                return_value=self.profile_path,
            ),
            patch(
                "api_pool_store.read_secret",
                side_effect=lambda reference: vault[reference],
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
                side_effect=load_saved_provider_environment,
            ),
        ):
            provider_runner = translator_cli._process_runner_with_saved_profile(
                runner,
                input_fn=lambda _: self.fail("HTTPS profile needs no prompt"),
                output=output,
            )
            self.assertIsNotNone(provider_runner)
            provider_runner(
                ["python", "workflow.py"],
                check=False,
                shell=False,
            )
            child_environment = runner.call_args.kwargs["env"]
            with patch.dict(os.environ, child_environment, clear=True):
                from pipeline import get_api_key

                resolved_key = get_api_key("TRANSLATORAI_POOL_KEY_MAIN")
            self.assertEqual(os.environ["INITIAL_MODEL"], "legacy-model")
            self.assertEqual(
                os.environ["TRANSLATORAI_POOL_KEY_STALE"],
                "stale-key",
            )
            self.assertEqual(
                os.environ["PROVIDER_DATA_POLICY"],
                parent_environment["PROVIDER_DATA_POLICY"],
            )

        self.assertEqual(runner.call_count, 1)
        self.assertEqual(child_environment["INITIAL_MODEL"], "pool:main")
        self.assertEqual(child_environment["KNOWLEDGE_MODEL"], "pool:main")
        self.assertEqual(resolved_key, "synthetic-profile-key")
        self.assertNotIn("TRANSLATORAI_POOL_KEY_MAIN", child_environment)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_STALE", child_environment)
        self.assertNotIn("legacy", child_environment["PROVIDER_DATA_POLICY"])
        self.assertNotIn(
            "synthetic-profile-key",
            self.profile_path.read_text(encoding="utf-8"),
        )
        self.assertNotIn("synthetic-profile-key", output.getvalue())

    def test_api_keyboard_interrupt_returns_to_menu_as_cancelled(self):
        runner = Mock(side_effect=KeyboardInterrupt)
        selections = iter(("api", "quit"))
        output = io.StringIO()
        result = translator_cli.run_session(
            menu_selector=lambda: next(selections),
            output=output,
            process_runner=runner,
        )

        self.assertEqual(result, 0)
        self.assertIn("已取消 API 配置", output.getvalue())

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

    def test_api_diagnose_dispatch_is_local_and_does_not_start_a_subprocess(self):
        runner = Mock()
        output = io.StringIO()
        finding = translator_cli.ApiDiagnostic(
            code="API_DIAG_EXTERNAL_UNVERIFIED",
            message="未联网。",
        )
        with patch.object(
            translator_cli,
            "diagnose_api_pool",
            return_value=(finding,),
        ):
            translator_cli.dispatch(
                "api-diagnose",
                process_runner=runner,
                output=output,
            )

        runner.assert_not_called()
        self.assertIn("[API_DIAG_EXTERNAL_UNVERIFIED] 未联网。", output.getvalue())

    def test_api_capabilities_dispatch_uses_dedicated_safe_mode(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        translator_cli.dispatch(
            "api-capabilities",
            process_runner=runner,
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(translator_cli.REPO_ROOT / "scripts" / "configure_api_pool.py"),
                "--manage-capabilities",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertFalse(kwargs["check"])
        self.assertEqual(kwargs["cwd"], str(translator_cli.REPO_ROOT))

    def test_api_capabilities_dispatch_propagates_line_mode(self):
        runner = Mock(return_value=Mock(returncode=0))
        translator_cli.dispatch(
            "api-capabilities",
            process_runner=runner,
            output=io.StringIO(),
            line_mode=True,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0][-2:],
            ["--manage-capabilities", "--line-mode"],
        )
        self.assertFalse(kwargs["shell"])

    def test_api_catalog_sync_route_preview_uses_fixed_dry_run_argv(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(("1",))

        translator_cli.dispatch(
            "api-catalog-sync",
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
                    / "configure_api_pool.py"
                ),
                "--sync-public-model-catalog",
                "--dry-run",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertFalse(kwargs["check"])
        self.assertEqual(kwargs["cwd"], str(translator_cli.REPO_ROOT))
        self.assertIn("预览当前 API 池模型", output.getvalue())

    def test_api_catalog_sync_route_registration_requires_confirmation(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(("2", "yes"))

        translator_cli.dispatch(
            "api-catalog-sync",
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
                    / "configure_api_pool.py"
                ),
                "--sync-public-model-catalog",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertFalse(kwargs["check"])
        self.assertIn("当前 API 池匹配 route", output.getvalue())
        self.assertIn("不会读取 API Key", output.getvalue())

    def test_api_catalog_sync_full_directory_requires_confirmation(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        selections = iter(("api-catalog-sync", "quit"))
        answers = iter(("4", "yes"))

        result = translator_cli.run_session(
            line_mode=True,
            menu_selector=lambda: next(selections),
            input_fn=lambda _: next(answers),
            output=output,
            process_runner=runner,
        )

        self.assertEqual(result, 0)
        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(
                    translator_cli.REPO_ROOT
                    / "scripts"
                    / "configure_api_pool.py"
                ),
                "--sync-public-model-catalog",
                "--all-model-details",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertIn("不会读取 API Key", output.getvalue())

    def test_api_catalog_sync_rejected_confirmation_and_cancel_do_not_start(self):
        runner = Mock()
        for answers in (("0",), ("2", "no")):
            output = io.StringIO()
            with self.subTest(answers=answers):
                translator_cli.dispatch(
                    "api-catalog-sync",
                    process_runner=runner,
                    input_fn=lambda _, values=iter(answers): next(values),
                    output=output,
                )
                self.assertIn("取消" if answers == ("0",) else "未确认", output.getvalue())
        runner.assert_not_called()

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

    def test_editions_prepare_uses_fixed_argv_and_confirms_write_scope(self):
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
                "no",
                "",
                "yes",
            )
        )
        translator_cli.dispatch(
            "editions-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        args, kwargs = runner.call_args
        self.assertEqual(
            args[0],
            [
                translator_cli.sys.executable,
                str(translator_cli.REPO_ROOT / "scripts" / "export_source_editions.py"),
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
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["cwd"], str(translator_cli.REPO_ROOT))
        self.assertIn("D:\\archive data\\祝福", output.getvalue())
        self.assertIn("现有文件只有字节完全一致时才复用", output.getvalue())
        self.assertIn("不联网、不调用 Provider", output.getvalue())

    def test_editions_prepare_passes_explicit_safe_index_refresh_and_byte_limit(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "",
                "",
                "D:\\human",
                "D:\\ai",
                "yes",
                "4096",
                "yes",
            )
        )
        translator_cli.dispatch(
            "editions-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        argv = runner.call_args.args[0]
        self.assertIn("--refresh-indexes", argv)
        self.assertEqual(
            argv[argv.index("--max-total-bytes") + 1],
            "4096",
        )
        self.assertIn("安全校验约束", output.getvalue())

    def test_editions_prepare_rejects_invalid_limit_or_declined_confirmation(self):
        for limit, confirmation in (("0", None), ("", "no")):
            with self.subTest(limit=limit, confirmation=confirmation):
                runner = Mock()
                output = io.StringIO()
                answers = iter(
                    (
                        "D:\\archive",
                        "catalog.json",
                        "",
                        "",
                        "D:\\human",
                        "D:\\ai",
                        "no",
                        limit,
                        *(() if confirmation is None else (confirmation,)),
                    )
                )
                translator_cli.dispatch(
                    "editions-prepare",
                    process_runner=runner,
                    input_fn=lambda _: next(answers),
                    output=output,
                )
                runner.assert_not_called()
                if limit == "0":
                    self.assertIn("必须是正整数", output.getvalue())
                else:
                    self.assertIn("尚未启动工具", output.getvalue())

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

    def test_local_bundle_translation_plan_uses_verified_bundle_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary) / "plan.json"
            context = {}
            runner = Mock(return_value=Mock(returncode=0))
            output = io.StringIO()
            answers = iter(
                (
                    "D:\\archive",
                    "catalog-v2.json",
                    "source_checkpoint.json",
                    "collections/bundle-set.json",
                    "D:\\human-edition",
                    "D:\\ai-edition",
                    "D:\\translations",
                    "source_manifest.json",
                    "source_editions_manifest.json",
                    str(plan_path),
                    "yes",
                )
            )

            translator_cli.dispatch(
                "local-bundle-translation-plan",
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
                        / "prepare_local_bundle_translation_plan.py"
                    ),
                    "--source-root",
                    "D:\\archive",
                    "--catalog",
                    "catalog-v2.json",
                    "--checkpoint",
                    "source_checkpoint.json",
                    "--bundle-set",
                    "collections/bundle-set.json",
                    "--human-root",
                    "D:\\human-edition",
                    "--ai-root",
                    "D:\\ai-edition",
                    "--translation-root",
                    "D:\\translations",
                    "--manifest",
                    "source_manifest.json",
                    "--edition-manifest",
                    "source_editions_manifest.json",
                    "--output",
                    str(plan_path),
                ],
            )
            self.assertFalse(kwargs["shell"])
            self.assertEqual(context["translation_plan"], str(plan_path))
            self.assertEqual(
                context["human_index"],
                "D:\\human-edition\\SOURCE_MAP.json",
            )
            self.assertIn("不调用 Provider", output.getvalue())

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

    def test_translation_plan_content_review_runs_resumable_local_reviewer(self):
        with tempfile.TemporaryDirectory() as temporary:
            template = Path(temporary) / "审核模板.json"
            working_review = Path(temporary) / "内容审阅.json"
            context = {
                "translation_plan": "D:\\Workflow\\Plans\\plan.json",
                "translation_review": str(template),
                "translation_review_template": str(template),
                "human_index": "D:\\人读版\\SOURCE_MAP.json",
            }
            def run_review(*args, **kwargs):
                working_review.write_text("synthetic completed review")
                return Mock(returncode=0)

            runner = Mock(side_effect=run_review)
            output = io.StringIO()
            answers = iter(("", "", "", str(working_review), "yes"))

            translator_cli.dispatch(
                "translation-plan-content-review",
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
                        / "review_translation_plan_content.py"
                    ),
                    "--plan",
                    "D:\\Workflow\\Plans\\plan.json",
                    "--template",
                    str(template),
                    "--human-index",
                    "D:\\人读版\\SOURCE_MAP.json",
                    "--working-review",
                    str(working_review),
                ],
            )
            self.assertFalse(kwargs["shell"])
            self.assertIsNone(kwargs["stdin"])
            self.assertEqual(
                context["translation_review_template"],
                str(template),
            )
            self.assertEqual(
                context["translation_review_working"],
                str(working_review.resolve()),
            )
            self.assertEqual(
                context["translation_review"],
                str(working_review.resolve()),
            )
            self.assertIn("逐话读取并显示", output.getvalue())
            self.assertIn("不创建审批回执", output.getvalue())

    def test_translation_plan_content_review_allows_existing_work_file_resume(self):
        with tempfile.TemporaryDirectory() as temporary:
            template = Path(temporary) / "template.json"
            working_review = Path(temporary) / "working.json"
            working_review.write_text("synthetic existing checkpoint")
            runner = Mock(return_value=Mock(returncode=130))
            output = io.StringIO()
            context = {
                "translation_plan": str(Path(temporary) / "plan.json"),
                "translation_review_template": str(template),
                "human_index": str(Path(temporary) / "SOURCE_MAP.json"),
                "translation_review_working": str(working_review),
            }
            answers = iter(("", "", "", "", "yes"))

            translator_cli.dispatch(
                "translation-plan-content-review",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )

            runner.assert_called_once()
            self.assertEqual(
                context["translation_review"],
                str(working_review.resolve()),
            )
            self.assertEqual(
                working_review.read_text(),
                "synthetic existing checkpoint",
            )
            self.assertIn("先检查工作文件再续审", output.getvalue())

    def test_translation_plan_content_review_cannot_overwrite_template(self):
        with tempfile.TemporaryDirectory() as temporary:
            template = Path(temporary) / "template.json"
            template.write_text("{}")
            runner = Mock()
            output = io.StringIO()
            context = {
                "translation_plan": str(Path(temporary) / "plan.json"),
                "translation_review_template": str(template),
                "human_index": str(Path(temporary) / "SOURCE_MAP.json"),
            }
            answers = iter(("", "", "", str(template)))

            translator_cli.dispatch(
                "translation-plan-content-review",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )

            runner.assert_not_called()
            self.assertIn("不得覆盖计划、模板或人读版索引", output.getvalue())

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
        run_directory = (
            Path(self.profile_directory.name).resolve() / "Runs" / "run 1"
        )
        context = {"translation_run": str(run_directory)}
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
                str(run_directory),
                "--episode-id",
                "episode-0001",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertEqual(context["translation_run"], str(run_directory))
        self.assertEqual(
            context["draft_review"],
            str(run_directory / "Reviews" / "episode-0001.json"),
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
        run_directory = (
            Path(self.profile_directory.name).resolve() / "Runs" / "run 1"
        )
        context = {"translation_run": str(run_directory)}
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
                str(run_directory),
            ],
        )
        self.assertIn("--independence-confirmed", args[0])
        self.assertIn('"sensitive_content":"pass"', args[0][-1])
        self.assertFalse(kwargs["shell"])
        self.assertEqual(context["translation_run"], str(run_directory))
        self.assertEqual(
            Path(context["draft_review"]).resolve(),
            (
                run_directory
                / "ReviewApprovals"
                / (
                    hashlib.sha256(b"episode-0001").hexdigest()
                    + ".json"
                )
            ).resolve(),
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
                "",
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
                "bundles/bundle-set.json",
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
        self.assertIn("端点、模型匹配与能力未验证", output.getvalue())
        self.assertIn("bundles\\bundle-set.json", output.getvalue())
        self.assertIn("model tokenizer.json", output.getvalue())
        self.assertIn("calls=40", output.getvalue())
        self.assertIn("本地费用上限=不设", output.getvalue())
        self.assertIn("Provider 实际账单未知", output.getvalue())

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

    def test_knowledge_plan_uses_registered_capability_without_manual_model_fields(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "registered-model",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\private\\tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 128000,
            "max_input_tokens": None,
            "max_output_tokens": 8192,
            "source_kind": "channel_docs",
            "capability_sha256": "b" * 64,
        }
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundles\\set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "2000000",
                "4096",
                "128",
                "40",
                "0.5",
                "2",
                "USD",
                "100",
                "yes",
            )
        )

        with patch.object(
            translator_cli,
            "load_api_profile_knowledge_capability",
            return_value=capability,
        ):
            translator_cli.dispatch(
                "knowledge-plan",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        argv = runner.call_args.args[0]
        self.assertIn("--model-id", argv)
        self.assertEqual(argv[argv.index("--model-id") + 1], "registered-model")
        self.assertEqual(
            argv[argv.index("--tokenizer-json") + 1],
            "D:\\private\\tokenizer.json",
        )
        self.assertEqual(
            argv[argv.index("--context-window-tokens") + 1],
            "128000",
        )
        self.assertEqual(
            argv[argv.index("--max-output-tokens") + 1],
            "8192",
        )
        self.assertIn("--require-registered-capability", argv)
        self.assertNotIn("pool-main", argv)
        self.assertNotIn("d" * 64, argv)
        self.assertNotIn("D:\\private\\tokenizer.json", output.getvalue())
        self.assertIn("已绑定 API 能力登记", output.getvalue())
        self.assertIn("登记声明未经在线验证", output.getvalue())

    def test_knowledge_plan_uses_registered_input_limit_without_total_context(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "registered-model",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\private\\tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": None,
            "max_input_tokens": 1048576,
            "max_output_tokens": 65536,
            "source_kind": "official_docs",
            "capability_sha256": "b" * 64,
        }
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundles\\set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "2000000",
                "4096",
                "128",
                "40",
                "0.5",
                "2",
                "USD",
                "100",
                "yes",
            )
        )

        with patch.object(
            translator_cli,
            "load_api_profile_knowledge_capability",
            return_value=capability,
        ):
            translator_cli.dispatch(
                "knowledge-plan",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        argv = runner.call_args.args[0]
        self.assertIn("--max-input-tokens", argv)
        self.assertEqual(argv[argv.index("--max-input-tokens") + 1], "1048576")
        self.assertNotIn("--context-window-tokens", argv)
        self.assertIn("--require-registered-capability", argv)
        self.assertNotIn("D:\\private\\tokenizer.json", output.getvalue())

    def test_knowledge_plan_fails_closed_when_saved_profile_has_no_capability(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        runner = Mock()
        output = io.StringIO()
        with patch.object(
            translator_cli,
            "load_api_profile_knowledge_capability",
            side_effect=ValueError("API_DIAG_CAPABILITY_UNKNOWN"),
        ):
            translator_cli.dispatch(
                "knowledge-plan",
                process_runner=runner,
                input_fn=lambda _: self.fail("must stop before prompting"),
                output=output,
            )

        runner.assert_not_called()
        self.assertIn("API_DIAG_CAPABILITY_UNKNOWN", output.getvalue())
        self.assertIn("未启动预检或 Provider", output.getvalue())
        self.assertIn("/api-capabilities", output.getvalue())

    def test_knowledge_plan_requires_explicit_approximate_confirmation(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "gemini-3.6-flash",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\private\\tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_compatibility": "approximate",
            "tokenizer_artifact_id": "google/gemma-4-E4B-it@revision",
            "context_window_tokens": 1000000,
            "max_input_tokens": 1048576,
            "max_output_tokens": 65536,
            "source_kind": "official_docs",
            "capability_sha256": "b" * 64,
        }
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "yes",
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundles\\set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "2000000",
                "65536",
                "4096",
                "100",
                "0.5",
                "2",
                "USD",
                "100",
                "yes",
            )
        )
        with patch.object(
            translator_cli,
            "load_api_profile_knowledge_capability",
            side_effect=[
                ValueError("API_DIAG_TOKENIZER_APPROXIMATE"),
                capability,
            ],
        ) as load_capability:
            translator_cli.dispatch(
                "knowledge-plan",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        argv = runner.call_args.args[0]
        self.assertIn("--require-registered-capability", argv)
        self.assertIn("--allow-approximate-tokenizer", argv)
        self.assertTrue(load_capability.call_args.kwargs["allow_approximate_tokenizer"])
        self.assertIn("本次按用户确认使用 approximate tokenizer", output.getvalue())

    def test_knowledge_plan_declined_approximation_never_starts_preflight(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "gemini-3.6-flash",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\private\\tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_compatibility": "approximate",
            "tokenizer_artifact_id": "google/gemma-4-E4B-it@revision",
            "context_window_tokens": 1000000,
            "max_input_tokens": 1048576,
            "max_output_tokens": 65536,
            "source_kind": "official_docs",
            "capability_sha256": "b" * 64,
        }
        runner = Mock()
        output = io.StringIO()
        answers = iter(("no",))
        with patch.object(
            translator_cli,
            "load_api_profile_knowledge_capability",
            side_effect=[
                ValueError("API_DIAG_TOKENIZER_APPROXIMATE"),
                capability,
            ],
        ):
            translator_cli.dispatch(
                "knowledge-plan",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )
        runner.assert_not_called()
        self.assertIn("未接受 approximate", output.getvalue())

    def test_knowledge_generation_uses_registered_capability_and_cancels_before_key_load(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "request-model",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\private\\tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 128000,
            "max_input_tokens": None,
            "max_output_tokens": 8192,
            "source_kind": "channel_docs",
            "capability_sha256": "b" * 64,
        }
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "saved_api_profile_capability_registry",
            "api_capability": {
                "provider_id": "pool-main",
                "endpoint_sha256": "d" * 64,
                "protocol": "openai-compatible-chat",
                "capability_sha256": "b" * 64,
            },
            "episode_count": 1,
            "paragraph_count": 2,
            "extraction_batch_count": 1,
            "minimum_provider_calls": 1,
            "max_provider_calls": 40,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "provider_cost_estimate": _knowledge_cost_report(115712, 8192, 40),
            "tokenizer_sha256": "a" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        runner = Mock(
            return_value=Mock(returncode=0, stdout=json.dumps(report))
        )
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundles\\set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "D:\\project\\Knowledge",
                "sample-project",
                "",
                "2000000",
                "4096",
                "128",
                "40",
                "0.5",
                "2",
                "USD",
                "100",
                "k5-run-01",
                "yes",
                "no",
            )
        )

        with (
            patch.object(
                translator_cli,
                "load_api_profile_knowledge_capability",
                return_value=capability,
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
            ) as load_provider_environment,
        ):
            translator_cli.dispatch(
                "knowledge-generate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        argv = runner.call_args.args[0]
        self.assertEqual(runner.call_count, 1)
        self.assertIn("--require-registered-capability", argv)
        self.assertNotIn("D:\\private\\tokenizer.json", output.getvalue())
        self.assertIn("Provider 未被调用", output.getvalue())
        load_provider_environment.assert_not_called()

    def test_knowledge_generation_passes_registered_identity_to_execution(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "request-model",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\private\\tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 128000,
            "max_input_tokens": None,
            "max_output_tokens": 8192,
            "source_kind": "channel_docs",
            "capability_sha256": "b" * 64,
        }
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "saved_api_profile_capability_registry",
            "api_capability": {
                "provider_id": "pool-main",
                "endpoint_sha256": "d" * 64,
                "protocol": "openai-compatible-chat",
                "capability_sha256": "b" * 64,
            },
            "episode_count": 1,
            "paragraph_count": 2,
            "extraction_batch_count": 1,
            "minimum_provider_calls": 1,
            "max_provider_calls": 40,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "provider_cost_estimate": _knowledge_cost_report(115712, 8192, 40),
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
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundles\\set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "D:\\project\\Knowledge",
                "sample-project",
                "",
                "2000000",
                "4096",
                "128",
                "40",
                "0.5",
                "2",
                "USD",
                "100",
                "k5-run-01",
                "yes",
                "yes",
            )
        )

        with (
            patch.object(
                translator_cli,
                "load_api_profile_knowledge_capability",
                return_value=capability,
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
                return_value={},
            ) as load_provider_environment,
        ):
            translator_cli.dispatch(
                "knowledge-generate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        self.assertEqual(runner.call_count, 2)
        plan_argv = runner.call_args_list[0].args[0]
        execution_argv = runner.call_args_list[1].args[0]
        self.assertIn("--require-registered-capability", plan_argv)
        self.assertIn("--expected-provider-id", execution_argv)
        self.assertEqual(
            execution_argv[execution_argv.index("--expected-provider-id") + 1],
            "pool-main",
        )
        self.assertEqual(
            execution_argv[
                execution_argv.index("--expected-endpoint-sha256") + 1
            ],
            "d" * 64,
        )
        self.assertEqual(
            execution_argv[
                execution_argv.index("--expected-capability-sha256") + 1
            ],
            "b" * 64,
        )
        load_provider_environment.assert_called_once()
        self.assertIn("知识候选草稿已生成", output.getvalue())

    def test_knowledge_generation_rejects_capability_change_before_loading_profile(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "request-model",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\private\\tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 128000,
            "max_input_tokens": None,
            "max_output_tokens": 8192,
            "source_kind": "channel_docs",
            "capability_sha256": "b" * 64,
        }
        changed_capability = dict(capability)
        changed_capability["capability_sha256"] = "c" * 64
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "saved_api_profile_capability_registry",
            "api_capability": {
                "provider_id": "pool-main",
                "endpoint_sha256": "d" * 64,
                "protocol": "openai-compatible-chat",
                "capability_sha256": "b" * 64,
            },
            "episode_count": 1,
            "paragraph_count": 2,
            "extraction_batch_count": 1,
            "minimum_provider_calls": 1,
            "max_provider_calls": 40,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "provider_cost_estimate": _knowledge_cost_report(115712, 8192, 40),
            "tokenizer_sha256": "a" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        runner = Mock(
            return_value=Mock(returncode=0, stdout=json.dumps(report))
        )
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundles\\set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "D:\\project\\Knowledge",
                "sample-project",
                "",
                "2000000",
                "4096",
                "128",
                "40",
                "0.5",
                "2",
                "USD",
                "100",
                "k5-run-01",
                "yes",
                "yes",
            )
        )

        with (
            patch.object(
                translator_cli,
                "load_api_profile_knowledge_capability",
                side_effect=[capability, changed_capability],
            ),
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
            ) as load_provider_environment,
        ):
            translator_cli.dispatch(
                "knowledge-generate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        self.assertEqual(runner.call_count, 1)
        self.assertIn("API profile 或能力登记已在预检后变化", output.getvalue())
        self.assertIn("未加载 API 凭据", output.getvalue())
        load_provider_environment.assert_not_called()

    def test_knowledge_generation_preflights_then_separately_confirms_provider(self):
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "api_capability": None,
            "episode_count": 88,
            "paragraph_count": 4100,
            "extraction_batch_count": 12,
            "minimum_provider_calls": 13,
            "max_provider_calls": 40,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "provider_cost_estimate": None,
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
                "",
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

        self.assertEqual(runner.call_count, 2, output.getvalue())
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
        self.assertNotIn("--cost-unit", plan_call.args[0])
        self.assertNotIn("--max-estimated-cost", execute_argv)
        self.assertFalse(execute_call.kwargs["shell"])
        self.assertIsNone(execute_call.kwargs["stdout"])
        self.assertIn("88 话，4100 段", output.getvalue())
        self.assertIn("source_text 和 book_knowledge", output.getvalue())
        self.assertIn("本地费用上限不设", output.getvalue())
        self.assertIn("Provider 实际账单未知", output.getvalue())
        self.assertEqual(
            context["knowledge_provenance"].replace("\\", "/").split("/")[-1],
            "KNOWLEDGE_PROVENANCE_draft.json",
        )

    def test_knowledge_generation_requires_explicit_confirmation_for_linked_synthesis_retry(self):
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "api_capability": None,
            "episode_count": 88,
            "paragraph_count": 4100,
            "extraction_batch_count": 12,
            "minimum_provider_calls": 13,
            "max_provider_calls": 40,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "provider_cost_estimate": _knowledge_cost_report(
                115712,
                8192,
                40,
            ),
            "tokenizer_sha256": "a" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        with tempfile.TemporaryDirectory() as temporary:
            knowledge_root = Path(temporary) / "Knowledge"
            candidate_dir = knowledge_root / "Candidates" / "k5-run-retry"
            _create_unknown_synthesis_attempt(candidate_dir, checkpointed=True)
            answers = list(_knowledge_generation_answers("k5-run-retry"))
            answers[8] = str(knowledge_root)
            answers[25:25] = ["retry yes"]
            runner = Mock(
                side_effect=[
                    Mock(returncode=0, stdout=json.dumps(report)),
                    Mock(returncode=0),
                ]
            )
            output = io.StringIO()

            translator_cli.dispatch(
                "knowledge-generate",
                process_runner=runner,
                input_fn=lambda _: answers.pop(0),
                output=output,
            )

        self.assertEqual(runner.call_count, 2, output.getvalue())
        execution_argv = runner.call_args_list[1].args[0]
        self.assertIn("--retry-unknown-synthesis", execution_argv)
        self.assertIn("可能造成重复处理与额外费用", output.getvalue())
        self.assertIn("response_checkpointed", output.getvalue())
        self.assertIn("保留失败历史", output.getvalue())
        self.assertIn("synthesis-R001B0001", output.getvalue())

    def test_knowledge_generation_can_revalidate_checkpoint_without_loading_credentials(self):
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "api_capability": None,
            "episode_count": 88,
            "paragraph_count": 4100,
            "extraction_batch_count": 12,
            "minimum_provider_calls": 13,
            "max_provider_calls": 40,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "provider_cost_estimate": _knowledge_cost_report(
                115712,
                8192,
                40,
            ),
            "tokenizer_sha256": "a" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        with tempfile.TemporaryDirectory() as temporary:
            knowledge_root = Path(temporary) / "Knowledge"
            candidate_dir = knowledge_root / "Candidates" / "k5-run-local"
            _create_unknown_synthesis_attempt(candidate_dir, checkpointed=True)
            answers = list(_knowledge_generation_answers("k5-run-local"))
            answers[8] = str(knowledge_root)
            answers[25] = "checkpoint yes"
            runner = Mock(
                side_effect=[
                    Mock(returncode=0, stdout=json.dumps(report)),
                    Mock(returncode=0),
                ]
            )
            output = io.StringIO()
            child_environment = {
                "KNOWLEDGE_MODEL": "pool:main",
                "TRANSLATORAI_POOL_CONFIG": "synthetic-route-only",
            }

            with (
                patch.object(
                    translator_cli,
                    "load_saved_provider_environment",
                ) as load_provider_environment,
                patch.object(
                    translator_cli,
                    "load_saved_provider_configuration_environment",
                    return_value=child_environment,
                ) as load_provider_configuration,
                patch.object(
                    translator_cli,
                    "_knowledge_capability_is_current",
                    return_value=True,
                ),
            ):
                translator_cli.dispatch(
                    "knowledge-generate",
                    process_runner=runner,
                    input_fn=lambda _: answers.pop(0),
                    output=output,
                )

        self.assertEqual(runner.call_count, 2, output.getvalue())
        execution_argv = runner.call_args_list[1].args[0]
        self.assertIn("--revalidate-synthesis-checkpoint", execution_argv)
        self.assertNotIn("--retry-unknown-synthesis", execution_argv)
        self.assertFalse(runner.call_args_list[1].kwargs["shell"])
        self.assertEqual(
            runner.call_args_list[1].kwargs["env"],
            child_environment,
        )
        load_provider_configuration.assert_called_once_with()
        load_provider_environment.assert_not_called()
        self.assertIn("不加载凭据", output.getvalue())

    def test_knowledge_generation_retry_decline_stops_before_profile_load(self):
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "api_capability": None,
            "episode_count": 88,
            "paragraph_count": 4100,
            "extraction_batch_count": 12,
            "minimum_provider_calls": 13,
            "max_provider_calls": 40,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "provider_cost_estimate": _knowledge_cost_report(
                115712,
                8192,
                40,
            ),
            "tokenizer_sha256": "a" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        with tempfile.TemporaryDirectory() as temporary:
            knowledge_root = Path(temporary) / "Knowledge"
            candidate_dir = knowledge_root / "Candidates" / "k5-run-retry"
            _create_unknown_synthesis_attempt(candidate_dir)
            answers = list(_knowledge_generation_answers("k5-run-retry"))
            answers[8] = str(knowledge_root)
            answers[25] = "no"
            runner = Mock(
                return_value=Mock(returncode=0, stdout=json.dumps(report))
            )
            output = io.StringIO()

            with patch.object(
                translator_cli,
                "load_saved_provider_environment",
            ) as load_provider_environment:
                translator_cli.dispatch(
                    "knowledge-generate",
                    process_runner=runner,
                    input_fn=lambda _: answers.pop(0),
                    output=output,
                )

        runner.assert_called_once()
        load_provider_environment.assert_not_called()
        self.assertIn("已取消综合重试", output.getvalue())

    def test_knowledge_generation_cancels_after_read_only_preflight(self):
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "api_capability": None,
            "episode_count": 1,
            "paragraph_count": 1,
            "extraction_batch_count": 1,
            "minimum_provider_calls": 1,
            "max_provider_calls": 5,
            "max_input_tokens_per_request": 57856,
            "max_output_tokens_per_request": 4096,
            "provider_cost_estimate": _knowledge_cost_report(57856, 4096, 5),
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
                "0.5",
                "2",
                "USD",
                "100",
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
                "0.5",
                "2",
                "USD",
                "100",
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

    def test_knowledge_generation_rejects_report_with_understated_input_limit(self):
        report = {
            "status": "ready_for_extraction",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "api_capability": None,
            "max_input_tokens_per_request": 105712,
            "max_output_tokens_per_request": 8192,
            "max_provider_calls": 40,
            "provider_cost_estimate": _knowledge_cost_report(105712, 8192, 40),
            "tokenizer_sha256": "a" * 64,
            "book_bundle": {
                "ai_bundle_relative_path": "collections/ai/book.json",
            },
        }
        runner = Mock(
            return_value=Mock(returncode=0, stdout=json.dumps(report), stderr="")
        )
        output = io.StringIO()
        answers = _knowledge_generation_answers("k5-limit")

        translator_cli.dispatch(
            "knowledge-generate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        self.assertEqual(runner.call_count, 1, output.getvalue())
        self.assertIn("未启动 Provider 调用", output.getvalue())
        self.assertIn("未返回有效报告", output.getvalue())

    def test_knowledge_generation_normalizes_windows_relative_paths(self):
        runner = Mock(return_value=Mock(returncode=1, stdout="", stderr=""))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\archive",
                "metadata\\catalog.json",
                "metadata\\checkpoint.json",
                "collections\\bundle-set.json",
                "manifests\\source.json",
                "manifests\\editions.json",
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
                "0.5",
                "2",
                "USD",
                "100",
                "run-windows-paths",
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
        argv = runner.call_args.args[0]
        for option, expected in (
            ("--source-root", "D:\\archive"),
            ("--catalog", "metadata/catalog.json"),
            ("--checkpoint", "metadata/checkpoint.json"),
            ("--bundle-set", "collections/bundle-set.json"),
            ("--manifest", "manifests/source.json"),
            ("--edition-manifest", "manifests/editions.json"),
            ("--human-root", "D:\\human"),
            ("--ai-root", "D:\\ai"),
        ):
            self.assertEqual(argv[argv.index(option) + 1], expected)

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
                "0.5",
                "2",
                "USD",
                "100",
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
                "bundles/bundle-set.json",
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
                "--cost-unit",
                "USD",
                "--input-price-per-million-tokens",
                "0.5",
                "--output-price-per-million-tokens",
                "2.0",
                "--max-estimated-cost",
                "100.0",
            ],
        )
        self.assertFalse(kwargs["shell"])
        self.assertNotIn("--execute", args[0])
        self.assertIn("不读取凭据、不联网、不写文件", output.getvalue())
        self.assertIn("不输出原文或候选证据段落", output.getvalue())
        self.assertIn("模型/tokenizer 匹配", output.getvalue())

    def test_knowledge_review_plan_uses_registered_proofread_capability(self):
        capability = {
            "provider_id": "pool-review",
            "model_id": "review-model",
            "endpoint_sha256": "a" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\tokenizers\\review.json",
            "tokenizer_sha256": "b" * 64,
            "context_window_tokens": 128000,
            "max_output_tokens": 8192,
            "source_kind": "provider_docs",
            "capability_sha256": "c" * 64,
        }
        self.profile_path.write_text("{}", encoding="utf-8")
        report = {
            "status": "plan_ready",
            "model_id": "review-model",
            "model_id_source": "saved_api_profile_capability_registry",
            "api_capability": {
                key: capability[key]
                for key in (
                    "provider_id",
                    "endpoint_sha256",
                    "protocol",
                    "capability_sha256",
                )
            },
            "review_candidate_count": 2,
            "review_batch_count": 1,
            "minimum_provider_calls": 1,
            "tokenizer_sha256": "b" * 64,
        }
        runner = Mock(
            return_value=Mock(
                returncode=0,
                stdout=json.dumps(report),
                stderr="",
            )
        )
        output = io.StringIO()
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
                "D:\\Knowledge",
                "4096",
                "128",
                "24",
                "0.5",
                "2",
                "USD",
                "100",
                "yes",
            )
        )

        with patch.object(
            translator_cli,
            "load_api_profile_role_capability",
            return_value=capability,
        ):
            translator_cli.dispatch(
                "knowledge-review-plan",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        argv = runner.call_args.args[0]
        self.assertIn("D:\\tokenizers\\review.json", argv)
        self.assertIn("review-model", argv)
        self.assertIn("--expected-provider-id", argv)
        self.assertIn("pool-review", argv)
        self.assertIn("--expected-capability-sha256", argv)
        self.assertIn("能力已登记", output.getvalue())

    def test_knowledge_review_plan_requires_explicit_approximation_opt_in(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-review",
            "model_id": "gemini-3.6-flash",
            "endpoint_sha256": "a" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\tokenizers\\gemini-3.5.json",
            "tokenizer_sha256": "b" * 64,
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_compatibility": "approximate",
            "tokenizer_artifact_id": "google/gemma-4-E4B-it@revision",
            "context_window_tokens": 1000000,
            "max_input_tokens": 1048576,
            "max_output_tokens": 65536,
            "source_kind": "official_docs",
            "capability_sha256": "c" * 64,
        }
        report = {
            "status": "plan_ready",
            "model_id": "gemini-3.6-flash",
            "model_id_source": "saved_api_profile_capability_registry",
            "api_capability": {
                key: capability[key]
                for key in (
                    "provider_id",
                    "endpoint_sha256",
                    "protocol",
                    "capability_sha256",
                )
            },
            "review_candidate_count": 2,
            "review_batch_count": 1,
            "minimum_provider_calls": 1,
            "tokenizer_sha256": "b" * 64,
            "tokenizer_compatibility": "approximate",
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_artifact_id": "google/gemma-4-E4B-it@revision",
            "tokenizer_approximation_opt_in": True,
        }
        runner = Mock(
            return_value=Mock(
                returncode=0,
                stdout=json.dumps(report),
                stderr="",
            )
        )
        output = io.StringIO()
        answers = iter(
            (
                "yes",
                "D:\\archive",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "D:\\human",
                "D:\\ai",
                "D:\\Knowledge",
                "4096",
                "128",
                "24",
                "0.5",
                "2",
                "USD",
                "100",
                "yes",
            )
        )
        with patch.object(
            translator_cli,
            "load_api_profile_role_capability",
            side_effect=[
                ValueError("API_DIAG_TOKENIZER_APPROXIMATE"),
                capability,
            ],
        ) as load_capability:
            translator_cli.dispatch(
                "knowledge-review-plan",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        argv = runner.call_args.args[0]
        self.assertIn("--allow-approximate-tokenizer", argv)
        self.assertIn("--max-input-tokens", argv)
        self.assertIn("1048576", argv)
        self.assertTrue(load_capability.call_args.kwargs["allow_approximate_tokenizer"])
        self.assertIn("gemini-3.5-flash", output.getvalue())
        self.assertIn("本地读取并验证", output.getvalue())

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
                "0.5",
                "2",
                "USD",
                "100",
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
            "bundles/bundle-set.json",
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
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "max_provider_calls": 24,
            "provider_cost_estimate": None,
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
            "budget": {
                "provider_cost_estimate": None,
            },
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
                "",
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

        self.assertEqual(runner.call_count, 2, output.getvalue())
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
        self.assertIn("本地费用上限不设", output.getvalue())
        self.assertNotIn("--cost-unit", plan_argv)
        self.assertNotIn("--max-estimated-cost", review_argv)
        self.assertEqual(
            context["knowledge_review_report"].replace("\\", "/").split("/")[-1],
            "KNOWLEDGE_AI_REVIEW_sample.json",
        )

    def test_knowledge_review_uses_registered_capability_for_plan_and_execution(self):
        capability = {
            "provider_id": "pool-review",
            "model_id": "request-model",
            "endpoint_sha256": "a" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "D:\\tokenizer.json",
            "tokenizer_sha256": "b" * 64,
            "context_window_tokens": 128000,
            "max_output_tokens": 8192,
            "source_kind": "provider_docs",
            "capability_sha256": "c" * 64,
        }
        api_capability = {
            key: capability[key]
            for key in (
                "provider_id",
                "endpoint_sha256",
                "protocol",
                "capability_sha256",
            )
        }
        plan_report = {
            "status": "plan_ready",
            "model_id": "request-model",
            "model_id_source": "saved_api_profile_capability_registry",
            "api_capability": api_capability,
            "review_candidate_count": 12,
            "review_batch_count": 3,
            "minimum_provider_calls": 3,
            "tokenizer_sha256": "b" * 64,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "max_provider_calls": 24,
            "provider_cost_estimate": _knowledge_review_cost_report(),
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
            "budget": {
                "provider_cost_estimate": _knowledge_review_cost_report(),
            },
        }
        runner = Mock(
            side_effect=(
                Mock(returncode=0, stdout=json.dumps(plan_report), stderr=""),
                Mock(returncode=0, stdout=json.dumps(review_report), stderr=""),
            )
        )
        self.profile_path.write_text("{}", encoding="utf-8")
        output = io.StringIO()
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
                "4096",
                "128",
                "24",
                "0.5",
                "2",
                "USD",
                "100",
                "yes",
                "yes",
            )
        )

        with patch.object(
            translator_cli,
            "load_api_profile_role_capability",
            return_value=capability,
        ):
            translator_cli.dispatch(
                "knowledge-review",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        self.assertEqual(runner.call_count, 2, output.getvalue())
        plan_argv = runner.call_args_list[0].args[0]
        execute_argv = runner.call_args_list[1].args[0]
        self.assertIn("--expected-capability-sha256", plan_argv)
        self.assertIn("--expected-capability-sha256", execute_argv)
        self.assertIn("D:\\tokenizer.json", plan_argv)
        self.assertIn("request-model", plan_argv)
        self.assertIn("--execute", execute_argv)
        self.assertIn("--expected-model-id", execute_argv)
        self.assertIn("能力登记", output.getvalue())
        self.assertIn("未自动发布知识", output.getvalue())

    def test_knowledge_review_fails_closed_when_saved_profile_lacks_capability(self):
        self.profile_path.write_text("{}", encoding="utf-8")
        runner = Mock()
        output = io.StringIO()

        with patch.object(
            translator_cli,
            "load_api_profile_role_capability",
            side_effect=ValueError("API_DIAG_CAPABILITY_UNKNOWN"),
        ):
            translator_cli.dispatch(
                "knowledge-review",
                process_runner=runner,
                input_fn=lambda _: self.fail("should not prompt"),
                output=output,
            )

        runner.assert_not_called()
        self.assertIn("API_DIAG_CAPABILITY_UNKNOWN", output.getvalue())
        self.assertIn("未启动预检或 Provider", output.getvalue())

    def test_knowledge_review_cancellation_never_starts_provider(self):
        plan_report = {
            "status": "plan_ready",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "review_candidate_count": 1,
            "review_batch_count": 1,
            "minimum_provider_calls": 1,
            "tokenizer_sha256": "a" * 64,
            "max_input_tokens_per_request": 57856,
            "max_output_tokens_per_request": 4096,
            "max_provider_calls": 10,
            "provider_cost_estimate": _knowledge_review_cost_report(
                context_window_tokens=64000,
                output_tokens=4096,
                safety_margin_tokens=2048,
                message_overhead_tokens=64,
                calls=10,
            ),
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
                "0.5",
                "2",
                "USD",
                "100",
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

    def test_knowledge_review_rejects_mismatched_cost_report_before_confirmation(
        self,
    ):
        cost_report = _knowledge_review_cost_report()
        cost_report["max_estimated_cost"] = 101.0
        plan_report = {
            "status": "plan_ready",
            "model_id": "request-model",
            "model_id_source": "caller_declared_not_verified",
            "review_candidate_count": 1,
            "review_batch_count": 1,
            "minimum_provider_calls": 1,
            "tokenizer_sha256": "a" * 64,
            "max_input_tokens_per_request": 115712,
            "max_output_tokens_per_request": 8192,
            "max_provider_calls": 24,
            "provider_cost_estimate": cost_report,
        }
        runner = Mock(
            return_value=Mock(
                returncode=0,
                stdout=json.dumps(plan_report),
                stderr="",
            )
        )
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
                "128000",
                "8192",
                "4096",
                "128",
                "24",
                "0.5",
                "2",
                "USD",
                "100",
                "yes",
            )
        )
        translator_cli.dispatch(
            "knowledge-review",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_called_once()
        self.assertIn("未启动 Provider 调用", output.getvalue())
        self.assertNotIn("确认向配置的 Provider 发送审核输入", output.getvalue())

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
                "bundles/bundle-set.json",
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

    def test_source_ingest_collects_public_pages_only_after_confirmation(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\作品\\SourceArchive",
                "source_catalog.json",
                "",
                "",
                "",
                "",
                "yes",
            )
        )
        with patch.object(
            translator_cli,
            "select_option",
            return_value="catalog",
        ):
            translator_cli.dispatch(
                "source-ingest",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "ingest_kakuyomu_pages.py")
        self.assertIn("--catalog", argv)
        self.assertIn("source_catalog.json", argv)
        self.assertIn("--checkpoint", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("核对 robots 规则", output.getvalue())
        self.assertIn("不调用翻译 Provider", output.getvalue())

    def test_source_ingest_work_url_cancel_does_not_fetch(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "D:\\SourceArchive",
                "https://kakuyomu.jp/works/synthetic",
                "catalog.new.json",
                "",
                "",
                "",
                "",
                "no",
            )
        )
        with patch.object(
            translator_cli,
            "select_option",
            return_value="work-url",
        ):
            translator_cli.dispatch(
                "source-ingest",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )
        runner.assert_not_called()
        self.assertIn("已取消；尚未启动工具", output.getvalue())

    def test_source_ingest_rejects_invalid_archive_limit(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "SourceArchive",
                "catalog.json",
                "",
                "",
                "",
                "not-a-number",
            )
        )
        with patch.object(
            translator_cli,
            "select_option",
            return_value="catalog",
        ):
            translator_cli.dispatch(
                "source-ingest",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )
        runner.assert_not_called()
        self.assertIn("归档字节上限必须是正整数", output.getvalue())

    def test_local_source_import_uses_catalog_and_never_networks(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\Local source",
                "catalog.json",
                "",
                "",
                "",
                "",
                "yes",
            )
        )
        translator_cli.dispatch(
            "source-import",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "ingest_local_sources.py")
        self.assertIn("--catalog", argv)
        self.assertIn("catalog.json", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("不联网、不调用 Provider", output.getvalue())

    def test_local_source_import_invalid_limit_does_not_start_process(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "source",
                "catalog.json",
                "",
                "",
                "",
                "0",
            )
        )
        translator_cli.dispatch(
            "source-import",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        runner.assert_not_called()
        self.assertIn("归档字节上限必须是正整数", output.getvalue())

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

    def test_translation_execution_preflights_plan_receipt_then_confirms_provider(self):
        plan = {
            "status": "ready_for_review",
            "plan_sha256": "a" * 64,
            "episode_count": 2,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{}, {}],
        }
        runner = Mock(
            side_effect=(
                Mock(returncode=0, stdout=json.dumps(plan), stderr=""),
                Mock(returncode=0),
            )
        )
        output = io.StringIO()
        context = {}
        prompts = []
        answers = iter(
            (
                "D:\\归档",
                "catalog.json",
                "D:\\译文",
                "D:\\RAWs_AI",
                "D:\\项目 config.json",
                "D:\\审批\\receipt.json",
                "D:\\Plans\\review.json",
                "D:\\人读版\\SOURCE_MAP.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "",
                "a" * 32,
                "yes",
            )
        )

        def answer(prompt):
            prompts.append(prompt)
            return next(answers)

        with patch.object(
            translator_cli,
            "verify_plan_review_template",
            return_value=({}, "b" * 64),
        ) as verify_review, patch.object(
            translator_cli,
            "verify_approval_receipt",
            return_value={"approved_by": "local reviewer"},
        ) as verify_receipt:
            translator_cli.dispatch(
                "translation-run",
                process_runner=runner,
                input_fn=answer,
                output=output,
                project_context=context,
            )

        self.assertEqual(runner.call_count, 2)
        plan_call, execute_call = runner.call_args_list
        self.assertIn("--plan-only", plan_call.args[0])
        self.assertEqual(plan_call.kwargs["stdout"], translator_cli.subprocess.PIPE)
        self.assertEqual(plan_call.kwargs["stderr"], translator_cli.subprocess.PIPE)
        execute_argv = execute_call.args[0]
        self.assertEqual(
            Path(execute_argv[1]).name,
            "run_kakuyomu_workflow.py",
        )
        self.assertIn("--approval-receipt", execute_argv)
        self.assertIn("D:\\审批\\receipt.json", execute_argv)
        self.assertIn("--review", execute_argv)
        self.assertIn("D:\\Plans\\review.json", execute_argv)
        self.assertIn("--human-index", execute_argv)
        self.assertIn("D:\\人读版\\SOURCE_MAP.json", execute_argv)
        self.assertIn("--run-id", execute_argv)
        self.assertIn("a" * 32, execute_argv)
        self.assertFalse(execute_call.kwargs["shell"])
        self.assertIn("读取选中 AI 正文", output.getvalue())
        self.assertIn("本地 catalog", output.getvalue())
        self.assertIn(
            "独立的 Google Gemini Decision 1（Gemini API）",
            output.getvalue(),
        )
        self.assertIn(
            "独立凭据及 source_text/translation_text 授权",
            output.getvalue(),
        )
        self.assertIn("最多 8 条 TM 原文/译文", output.getvalue())
        self.assertTrue(
            any("独立的 Google Gemini Decision 1 API" in prompt for prompt in prompts)
        )
        self.assertTrue(
            any("本机已配置的生成 Provider" in prompt for prompt in prompts)
        )
        self.assertFalse(any("上文列出的生成 Provider" in prompt for prompt in prompts))
        self.assertEqual(context["source_root"], "D:\\归档")
        verify_review.assert_called_once()
        verify_receipt.assert_called_once_with(
            "D:\\审批\\receipt.json",
            plan,
            current_review_sha256="b" * 64,
        )

    def test_local_bundle_translation_execution_uses_saved_approved_plan(self):
        plan = {
            "status": "ready_for_review",
            "plan_sha256": "c" * 64,
            "episode_count": 1,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{"episode_id": "local-episode-1"}],
        }
        saved_plan = {
            "source_root": "D:\\SourceArchive",
            "catalog": "catalog.json",
            "translation_root": "D:\\Translations",
            "manifest": "source_manifest.json",
            "source_edition": {
                "manifest": "source_editions_manifest.json",
            },
            "verified_book_bundle": {
                "human_root": "D:\\HumanEdition",
                "ai_root": "D:\\RAWs_AI",
            },
            "episodes": [{"episode_id": "local-episode-1"}],
        }
        runner = Mock(
            side_effect=(
                Mock(returncode=0, stdout=json.dumps(plan), stderr=""),
                Mock(returncode=0),
            )
        )
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary, "local-plan.json")
            plan_path.write_text("{}", encoding="utf-8")
            answer_values = iter(
                (
                    str(plan_path),
                    "D:\\project.json",
                    "D:\\approval.json",
                    "D:\\review.json",
                    "a" * 32,
                    "local-episode-1",
                    "yes",
                )
            )
            with (
                patch.object(
                    translator_cli,
                    "load_translation_plan",
                    return_value=saved_plan,
                ),
                patch.object(
                    translator_cli,
                    "verify_plan_review_template",
                    return_value=({}, "d" * 64),
                ) as verify_review,
                patch.object(
                    translator_cli,
                    "verify_approval_receipt",
                    return_value={"approved_by": "local reviewer"},
                ) as verify_receipt,
                patch.object(
                    translator_cli,
                    "_process_runner_with_saved_profile",
                    return_value=runner,
                ),
            ):
                translator_cli.dispatch(
                    "local-bundle-translation-run",
                    process_runner=runner,
                    input_fn=lambda _: next(answer_values),
                    output=output,
                    project_context={},
                )

        self.assertEqual(runner.call_count, 2)
        plan_argv = runner.call_args_list[0].args[0]
        execution_argv = runner.call_args_list[1].args[0]
        self.assertIn("--local-bundle-plan", plan_argv)
        self.assertIn(str(plan_path), plan_argv)
        self.assertIn("--plan-only", plan_argv)
        self.assertIn("--local-bundle-plan", execution_argv)
        self.assertIn("--approval-receipt", execution_argv)
        self.assertIn("--review", execution_argv)
        self.assertIn("--human-index", execution_argv)
        self.assertIn("--run-id", execution_argv)
        self.assertIn("--episode-id", execution_argv)
        self.assertIn("local-episode-1", execution_argv)
        self.assertIn("D:\\HumanEdition\\SOURCE_MAP.json", execution_argv)
        verify_review.assert_called_once()
        verify_receipt.assert_called_once_with(
            "D:\\approval.json",
            plan,
            current_review_sha256="d" * 64,
        )
        self.assertIn("bundle", output.getvalue())

    def test_translation_execution_refuses_missing_saved_plan_without_fallback(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary, "deleted-local-plan.json")
            output = io.StringIO()
            process_runner = Mock()
            with (
                patch.object(
                    translator_cli,
                    "_run_local_bundle_translation_execution",
                ) as local_executor,
                patch.object(
                    translator_cli,
                    "load_translation_plan",
                ) as load_plan,
            ):
                translator_cli.dispatch(
                    "translation-run",
                    process_runner=process_runner,
                    input_fn=lambda _: self.fail(
                        "A missing saved plan must not enter the generic workflow."
                    ),
                    output=output,
                    project_context={"translation_plan": str(plan_path)},
                )

        self.assertIn("当前会话中的翻译计划不存在", output.getvalue())
        self.assertIn("未启动 Provider 翻译", output.getvalue())
        process_runner.assert_not_called()
        local_executor.assert_not_called()
        load_plan.assert_not_called()

    def test_local_bundle_translation_execution_rejects_stale_plan_before_provider(self):
        plan = {
            "status": "blocked",
            "plan_sha256": "c" * 64,
            "episode_count": 1,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{"episode_id": "local-episode-1"}],
        }
        saved_plan = {
            "source_root": "D:\\SourceArchive",
            "catalog": "catalog.json",
            "translation_root": "D:\\Translations",
            "manifest": "source_manifest.json",
            "source_edition": {"manifest": "source_editions_manifest.json"},
            "verified_book_bundle": {
                "human_root": "D:\\HumanEdition",
                "ai_root": "D:\\RAWs_AI",
            },
            "episodes": [{"episode_id": "local-episode-1"}],
        }
        runner = Mock(
            return_value=Mock(
                returncode=2,
                stdout=json.dumps(plan),
                stderr="",
            )
        )
        answers = iter(
            (
                "D:\\project.json",
                "D:\\approval.json",
                "D:\\review.json",
                "",
                "all",
            )
        )
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary, "local-plan.json")
            plan_path.write_text("{}", encoding="utf-8")
            with (
                patch.object(
                    translator_cli,
                    "load_translation_plan",
                    return_value=saved_plan,
                ),
                patch.object(
                    translator_cli,
                    "_process_runner_with_saved_profile",
                ) as provider_runner,
                patch.object(
                    translator_cli,
                    "verify_approval_receipt",
                ) as verify_receipt,
            ):
                output = io.StringIO()
                translator_cli.dispatch(
                    "translation-run",
                    process_runner=runner,
                    input_fn=lambda _: next(answers),
                    output=output,
                    project_context={"translation_plan": str(plan_path)},
                )

        runner.assert_called_once()
        provider_runner.assert_not_called()
        verify_receipt.assert_not_called()
        self.assertIn("local bundle 计划、review 或审批回执预检未通过", output.getvalue())

    def test_local_bundle_translation_execution_cancel_skips_profile_and_provider(self):
        plan = {
            "status": "ready_for_review",
            "plan_sha256": "c" * 64,
            "episode_count": 1,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{"episode_id": "local-episode-1"}],
        }
        saved_plan = {
            "source_root": "D:\\SourceArchive",
            "catalog": "catalog.json",
            "translation_root": "D:\\Translations",
            "manifest": "source_manifest.json",
            "source_edition": {"manifest": "source_editions_manifest.json"},
            "verified_book_bundle": {
                "human_root": "D:\\HumanEdition",
                "ai_root": "D:\\RAWs_AI",
            },
            "episodes": [{"episode_id": "local-episode-1"}],
        }
        runner = Mock(
            return_value=Mock(
                returncode=0,
                stdout=json.dumps(plan),
                stderr="",
            )
        )
        with tempfile.TemporaryDirectory() as temporary:
            plan_path = Path(temporary, "local-plan.json")
            plan_path.write_text("{}", encoding="utf-8")
            answers = iter(
                (
                    str(plan_path),
                    "D:\\project.json",
                    "D:\\approval.json",
                    "D:\\review.json",
                    "",
                    "local-episode-1",
                    "no",
                )
            )
            with (
                patch.object(
                    translator_cli,
                    "load_translation_plan",
                    return_value=saved_plan,
                ),
                patch.object(
                    translator_cli,
                    "verify_plan_review_template",
                    return_value=({}, "d" * 64),
                ),
                patch.object(
                    translator_cli,
                    "verify_approval_receipt",
                    return_value={"approved_by": "local reviewer"},
                ),
                patch.object(
                    translator_cli,
                    "_process_runner_with_saved_profile",
                ) as load_profile,
            ):
                output = io.StringIO()
                translator_cli.dispatch(
                    "local-bundle-translation-run",
                    process_runner=runner,
                    input_fn=lambda _: next(answers),
                    output=output,
                    project_context={},
                )

        runner.assert_called_once()
        load_profile.assert_not_called()
        self.assertIn("已取消；Provider 未被调用", output.getvalue())

    def test_translation_execution_loads_profile_only_after_provider_confirmation(self):
        plan = {
            "status": "ready_for_review",
            "plan_sha256": "a" * 64,
            "episode_count": 1,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{}],
        }
        runner = Mock(
            side_effect=(
                Mock(returncode=0, stdout=json.dumps(plan), stderr=""),
                Mock(returncode=0),
            )
        )
        events = []
        answers = iter(
            (
                "source",
                "catalog.json",
                "translations",
                "RAWs_AI",
                "config.json",
                "receipt.json",
                "review.json",
                "human/SOURCE_MAP.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "",
                "",
                "yes",
            )
        )

        def input_fn(prompt):
            answer = next(answers)
            events.append(("input", answer))
            return answer

        environment = {"TRANSLATORAI_API_POOL": "synthetic-profile"}
        with (
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
                side_effect=lambda **kwargs: (
                    events.append(("profile", None)) or environment
                ),
            ) as load_profile,
            patch.object(
                translator_cli,
                "verify_plan_review_template",
                return_value=({}, "b" * 64),
            ),
            patch.object(translator_cli, "verify_approval_receipt"),
        ):
            translator_cli.dispatch(
                "translation-run",
                process_runner=runner,
                input_fn=input_fn,
                output=io.StringIO(),
            )

        self.assertEqual(runner.call_count, 2)
        self.assertEqual(events[-2:], [("input", "yes"), ("profile", None)])
        self.assertNotIn("env", runner.call_args_list[0].kwargs)
        self.assertEqual(runner.call_args_list[1].kwargs["env"], environment)
        load_profile.assert_called_once()

    def test_translation_execution_does_not_load_profile_when_provider_is_cancelled(self):
        plan = {
            "status": "ready_for_review",
            "plan_sha256": "a" * 64,
            "episode_count": 1,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{}],
        }
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps(plan)))
        answers = iter(
            (
                "source",
                "catalog.json",
                "translations",
                "RAWs_AI",
                "config.json",
                "receipt.json",
                "review.json",
                "human/SOURCE_MAP.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "",
                "",
                "no",
            )
        )
        with (
            patch.object(
                translator_cli,
                "load_saved_provider_environment",
            ) as load_profile,
            patch.object(
                translator_cli,
                "verify_plan_review_template",
                return_value=({}, "b" * 64),
            ),
            patch.object(translator_cli, "verify_approval_receipt"),
        ):
            translator_cli.dispatch(
                "translation-run",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=io.StringIO(),
            )

        runner.assert_called_once()
        load_profile.assert_not_called()

    def test_provider_action_stops_when_saved_profile_cannot_be_loaded(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "demo",
                "",
                "D:\\Workflow\\Runs\\run-a",
                "episode-1",
                "review-policy.json",
                "",
                "yes",
            )
        )
        with patch.object(
            translator_cli,
            "load_saved_provider_environment",
            side_effect=RuntimeError("synthetic-secret-value"),
        ) as load_profile:
            translator_cli.dispatch(
                "translation-ai-review",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        load_profile.assert_called_once()
        runner.assert_not_called()
        self.assertIn("未启动工具", output.getvalue())
        self.assertNotIn("synthetic-secret-value", output.getvalue())

    def test_translation_execution_cancel_after_preflight_never_calls_provider(self):
        plan = {
            "status": "ready_for_review",
            "plan_sha256": "a" * 64,
            "episode_count": 1,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{}],
        }
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps(plan)))
        output = io.StringIO()
        answers = iter(
            (
                "source",
                "catalog.json",
                "translations",
                "RAWs_AI",
                "config.json",
                "receipt.json",
                "review.json",
                "human/SOURCE_MAP.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "",
                "",
                "no",
            )
        )
        with (
            patch.object(
                translator_cli,
                "verify_plan_review_template",
                return_value=({}, "b" * 64),
            ),
            patch.object(translator_cli, "verify_approval_receipt"),
        ):
            translator_cli.dispatch(
                "translation-run",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        runner.assert_called_once()
        self.assertIn("Provider 未被调用", output.getvalue())

    def test_translation_execution_rejects_stale_approval_before_confirmation(self):
        plan = {
            "status": "ready_for_review",
            "plan_sha256": "a" * 64,
            "episode_count": 1,
            "source_text_included": False,
            "network_requests": 0,
            "provider_calls": 0,
            "filesystem_writes": 0,
            "episodes": [{}],
        }
        runner = Mock(return_value=Mock(returncode=0, stdout=json.dumps(plan)))
        output = io.StringIO()
        answers = iter(
            (
                "source",
                "catalog.json",
                "translations",
                "RAWs_AI",
                "config.json",
                "stale-receipt.json",
                "review.json",
                "human/SOURCE_MAP.json",
                "source_manifest.json",
                "source_editions_manifest.json",
                "",
                "",
            )
        )
        with (
            patch.object(
                translator_cli,
                "verify_plan_review_template",
                return_value=({}, "b" * 64),
            ),
            patch.object(
                translator_cli,
                "verify_approval_receipt",
                side_effect=ValueError("approval mismatch"),
            ),
        ):
            translator_cli.dispatch(
                "translation-run",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )

        runner.assert_called_once()
        self.assertIn("审批回执预检未通过", output.getvalue())

    def test_menu_and_slash_translation_execution_share_dispatch(self):
        for selection, command_reader in (
            ("translation-run", None),
            ("command", lambda: "/translation-run"),
        ):
            with self.subTest(selection=selection):
                output = io.StringIO()
                selections = iter((selection, "quit"))
                with patch.object(
                    translator_cli,
                    "_run_translation_execution",
                ) as action:
                    result = translator_cli.run_session(
                        menu_selector=lambda: next(selections),
                        command_reader=command_reader,
                        output=output,
                    )
                self.assertEqual(result, 0)
                action.assert_called_once()

    def test_local_bundle_translation_run_dispatches_to_bundle_executor(self):
        runner = Mock()
        with patch.object(
            translator_cli,
            "_run_local_bundle_translation_execution",
        ) as action:
            translator_cli.dispatch(
                "local-bundle-translation-run",
                process_runner=runner,
                input_fn=lambda _: "",
                output=io.StringIO(),
                project_context={},
            )
        action.assert_called_once()

    def test_ai_translation_review_uses_fixed_argv_and_reports_provider_scope(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        context = {}
        answers = iter(
            (
                "sample-project",
                "D:\\project config.json",
                "D:\\Workflow\\Runs\\run-1",
                "episode-123",
                "D:\\policy.json",
                "0",
                "yes",
            )
        )
        translator_cli.dispatch(
            "translation-ai-review",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "run_ai_translation_workflow.py")
        self.assertIn("--max-rework-attempts", argv)
        self.assertIn("0", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("发送必要的原文、译文", output.getvalue())
        self.assertEqual(context["translation_run"], "D:\\Workflow\\Runs\\run-1")

    def test_ai_translation_review_rejects_invalid_retry_budget_before_confirmation(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "sample-project",
                "",
                "run",
                "episode-1",
                "policy.json",
                "-1",
            )
        )
        translator_cli.dispatch(
            "translation-ai-review",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        runner.assert_not_called()
        self.assertIn("最大返工次数必须是非负整数", output.getvalue())

    def test_translation_decision_shadow_uses_explicit_gemini_scope(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        context = {}
        answers = iter(
            (
                "D:\\Workflow\\Runs\\run-1",
                "episode-123",
                "D:\\policy.json",
                "",
                "yes",
            )
        )
        translator_cli.dispatch(
            "translation-decision-shadow",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )

        argv = runner.call_args.args[0]
        self.assertEqual(
            Path(argv[1]).name,
            "run_translation_decision_shadow.py",
        )
        self.assertIn("--send", argv)
        self.assertNotIn("--candidate-file", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("Google Gemini Decisions API", output.getvalue())
        self.assertIn("不改变审核 verdict", output.getvalue())
        self.assertEqual(context["translation_run"], "D:\\Workflow\\Runs\\run-1")
        self.assertEqual(context["review_policy"], "D:\\policy.json")

    def test_translation_decision_shadow_cancel_does_not_start_provider_process(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "run",
                "episode-1",
                "policy.json",
                "",
                "no",
            )
        )
        translator_cli.dispatch(
            "translation-decision-shadow",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )

        runner.assert_not_called()
        self.assertIn("已取消", output.getvalue())

    def test_batch_publish_uses_confirmed_run_publisher(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        context = {"translation_run": "D:\\Workflow\\Runs\\run-1"}
        answers = iter(("", "D:\\reviews", "yes"))
        translator_cli.dispatch(
            "translation-publish-run",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
            project_context=context,
        )
        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "publish_reviewed_run.py")
        self.assertIn("--run-directory", argv)
        self.assertIn("--review-directory", argv)
        self.assertIn("D:\\reviews", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("只发布底层发布门禁确认通过", output.getvalue())
        self.assertEqual(context["translation_run"], "D:\\Workflow\\Runs\\run-1")

    def test_epub_candidate_uses_explicit_bounds_and_create_only_builder(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\译文",
                "D:\\catalog.json",
                "D:\\归档",
                "source_manifest.json",
                "D:\\EPUB output",
                "pandoc",
                "16777216",
                "1073741824",
                "1073741824",
                "120",
                "yes",
            )
        )
        translator_cli.dispatch(
            "epub-candidate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "build_epub_candidate.py")
        self.assertIn("--max-chapter-bytes", argv)
        self.assertIn("--max-total-bytes", argv)
        self.assertIn("--max-output-bytes", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("不是已审核或可发行 EPUB", output.getvalue())

    def test_epub_candidate_rejects_excessive_output_limit(self):
        runner = Mock()
        output = io.StringIO()
        answers = iter(
            (
                "translations",
                "catalog.json",
                "source",
                "source_manifest.json",
                "output",
                "pandoc",
                "16777216",
                "1073741824",
                "1073741825",
                "120",
            )
        )
        translator_cli.dispatch(
            "epub-candidate",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=output,
        )
        runner.assert_not_called()
        self.assertIn("超出有效范围", output.getvalue())

    def test_knowledge_review_prepare_creates_glossary_template_by_fixed_argv(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(("D:\\Knowledge", "review.json", "yes"))
        with patch.object(
            translator_cli,
            "select_option",
            return_value="glossary",
        ):
            translator_cli.dispatch(
                "knowledge-review-prepare",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )
        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "apply_knowledge_review.py")
        self.assertIn("--create-template", argv)
        self.assertIn("review.json", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])
        self.assertIn("不能发布术语表", output.getvalue())

    def test_knowledge_publish_requires_bundle_inputs_for_full_book_glossary(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "D:\\Knowledge",
                "review.json",
                "Glossary_reviewed.json",
                "D:\\SourceArchive",
                "source_manifest.json",
                "D:\\RAWs_AI",
                "catalog.json",
                "checkpoint.json",
                "bundle-set.json",
                "D:\\human",
                "D:\\RAWs_AI",
                "source_editions_manifest.json",
                "yes",
            )
        )
        with patch.object(
            translator_cli,
            "select_option",
            side_effect=("glossary", "full-book"),
        ):
            translator_cli.dispatch(
                "knowledge-publish",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )
        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "apply_knowledge_review.py")
        self.assertIn("--require-full-book-coverage", argv)
        self.assertIn("--bundle-set", argv)
        self.assertIn("bundle-set.json", argv)
        self.assertIn("当前 AI book bundle", output.getvalue())

    def test_knowledge_publish_summary_uses_current_ai_input_root(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        context = {
            "knowledge_root": "D:\\Knowledge",
            "source_root": "D:\\SourceArchive",
            "ai_root": "D:\\RAWs_AI",
        }
        answers = iter(
            (
                "",
                "review.json",
                "STORY_SUMMARY_reviewed.json",
                "",
                "source_manifest.json",
                "",
                "yes",
            )
        )
        with patch.object(
            translator_cli,
            "select_option",
            return_value="summary",
        ):
            translator_cli.dispatch(
                "knowledge-publish",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
                project_context=context,
            )
        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "apply_story_summary_review.py")
        self.assertIn("--source-input-root", argv)
        self.assertIn("D:\\RAWs_AI", argv)
        self.assertFalse(runner.call_args.kwargs["shell"])

    def test_tm_embedding_candidate_uses_explicit_provider_confirmation(self):
        runner = Mock(return_value=Mock(returncode=0))
        output = io.StringIO()
        answers = iter(
            (
                "sample-project",
                "translation_memory.reembedded.json",
                "50",
                "yes",
            )
        )
        with patch.object(
            translator_cli,
            "select_option",
            return_value="project",
        ), patch.object(
            translator_cli,
            "load_saved_embedding_environment",
            return_value=None,
        ) as load_embedding:
            translator_cli.dispatch(
                "tm-embedding-candidate",
                process_runner=runner,
                input_fn=lambda _: next(answers),
                output=output,
            )
        load_embedding.assert_called_once()
        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "rebuild_tm_embeddings.py")
        self.assertIn("--project", argv)
        self.assertIn("--batch-size", argv)
        self.assertIn("source_text", output.getvalue())
        self.assertFalse(runner.call_args.kwargs["shell"])

    def test_tm_review_prepare_and_publish_are_confirmed_local_actions(self):
        for action, answers, expected_mode in (
            (
                "tm-review-prepare",
                (
                    "D:\\tm.json",
                    "D:\\SourceArchive",
                    "D:\\Translations",
                    "source_manifest.json",
                    "",
                    "review.json",
                    "yes",
                ),
                "--create-template",
            ),
            (
                "tm-publish-reviewed",
                (
                    str(Path("tmp") / "tm.json"),
                    "D:\\SourceArchive",
                    "D:\\Translations",
                    "source_manifest.json",
                    "D:\\RAWs_AI",
                    "source_editions_manifest.json",
                    "catalog.json",
                    "review.json",
                    "translation_memory.reviewed.json",
                    "yes",
                ),
                "--review",
            ),
        ):
            with self.subTest(action=action):
                runner = Mock(return_value=Mock(returncode=0))
                output = io.StringIO()
                answers_iter = iter(answers)
                translator_cli.dispatch(
                    action,
                    process_runner=runner,
                    input_fn=lambda _: next(answers_iter),
                    output=output,
                )
                argv = runner.call_args.args[0]
                self.assertEqual(Path(argv[1]).name, "apply_tm_review.py")
                self.assertIn(expected_mode, argv)
                if action == "tm-publish-reviewed":
                    self.assertIn("--ai-root", argv)
                    self.assertIn("D:\\RAWs_AI", argv)
                    self.assertIn("--edition-manifest", argv)
                    self.assertIn("--ai-index", argv)
                    self.assertEqual(
                        argv[argv.index("--review") + 1],
                        str(Path("tmp") / "review.json"),
                    )
                self.assertFalse(runner.call_args.kwargs["shell"])
                self.assertIn("不调用 Provider", output.getvalue())

    def test_tm_review_can_override_project_ai_root_with_archive_mode(self):
        runner = Mock(return_value=Mock(returncode=0))
        answers = iter(("", "", "", "", "-", "review.json", "yes"))
        translator_cli.dispatch(
            "tm-review-prepare",
            process_runner=runner,
            input_fn=lambda _: next(answers),
            output=io.StringIO(),
            project_context={
                "tm_path": "D:\\tm.json",
                "source_root": "D:\\SourceArchive",
                "translation_root": "D:\\Translations",
                "manifest": "source_manifest.json",
                "ai_root": "D:\\RAWs_AI",
                "edition_manifest": "source_editions_manifest.json",
                "ai_index": "catalog.json",
            },
        )

        argv = runner.call_args.args[0]
        self.assertEqual(Path(argv[1]).name, "apply_tm_review.py")
        self.assertIn("--create-template", argv)
        self.assertNotIn("--ai-root", argv)

    def test_help_flag_does_not_start_interactive_session(self):
        with patch.object(translator_cli, "run_session") as run_session:
            with self.assertRaises(SystemExit) as exit_info:
                translator_cli.main(["--help"])
        self.assertEqual(exit_info.exception.code, 0)
        run_session.assert_not_called()


if __name__ == "__main__":
    unittest.main()
