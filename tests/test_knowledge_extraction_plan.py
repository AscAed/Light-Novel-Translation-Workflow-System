import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts.plan_knowledge_extraction import plan_full_book_extraction
from scripts import plan_knowledge_extraction


class CharacterTokenizer:
    def encode(self, text):
        return SimpleNamespace(ids=list(text))


class TestKnowledgeExtractionPlan(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.texts = [
            "Synthetic source marker one.\n\nSecond paragraph.",
            "Synthetic source marker two.",
        ]
        self.bundle = self._bundle()
        self.tokenizer_patch = patch(
            "scripts.plan_knowledge_extraction.load_tokenizer_json",
            return_value=(CharacterTokenizer(), "a" * 64),
        )
        self.tokenizer_patch.start()
        self.addCleanup(self.tokenizer_patch.stop)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _bundle(self, *, status="verified"):
        episodes = {}
        for position, text in enumerate(self.texts, start=1):
            source_input_file = f"episodes/episode-{position}.md"
            episodes[source_input_file] = {
                "position": position,
                "source_file": f"editions/ai/episode-{position}.md",
                "source_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "source_text": text,
            }
        return {
            "status": status,
            "source_snapshot_id": "source-v1-" + "b" * 64,
            "ai_bundle_id": "ai-v1-" + "c" * 64,
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "bundle_set_sha256": "d" * 64,
            "ai_bundle_relative_path": "collections/ai/book-ai.json",
            "ai_bundle_sha256": "e" * 64,
            "episode_count": len(episodes),
            "episodes_by_source_input_file": episodes,
        }

    def _plan(self, **overrides):
        arguments = {
            "source_root": str(self.root / "SourceArchive"),
            "catalog_relative_path": "catalog.json",
            "checkpoint_relative_path": "checkpoint.json",
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "human_root": str(self.root / "human"),
            "ai_root": str(self.root / "ai"),
            "tokenizer_json": str(self.root / "tokenizer.json"),
            "model_id": "synthetic-model-v1",
            "max_input_characters": 1000,
            "context_window_tokens": 10000,
            "max_output_tokens": 100,
            "safety_margin_tokens": 100,
            "message_overhead_tokens": 10,
            "max_provider_calls": 10,
            "cost_unit": "USD",
            "input_price_per_million_tokens": 0.5,
            "output_price_per_million_tokens": 2,
            "max_estimated_cost": 1,
            "manifest_relative_path": "source_manifest.json",
            "edition_manifest_relative_path": "source_editions_manifest.json",
        }
        arguments.update(overrides)
        with patch(
            "scripts.plan_knowledge_extraction.load_verified_ai_book_bundle",
            return_value=self.bundle,
        ):
            return plan_full_book_extraction(**arguments)

    def test_plan_is_content_free_and_reports_zero_calls_and_writes(self):
        report = self._plan()

        self.assertEqual(report["status"], "ready_for_extraction")
        self.assertEqual(report["scope"], "all_verified_ai_bundle_chapters")
        self.assertEqual(report["episode_count"], 2)
        self.assertEqual(report["paragraph_count"], 3)
        self.assertEqual(report["model_id_source"], "caller_declared_not_verified")
        self.assertEqual(report["provider_calls_made"], 0)
        self.assertEqual(report["files_written"], 0)
        self.assertIsNone(report["synthesis_batch_policy_version"])
        self.assertIsNone(report["synthesis_max_candidates_per_request"])
        self.assertFalse(report["source_text_included"])
        self.assertEqual(
            report["provider_cost_estimate"]["estimated_cost_at_request_limits"],
            0.051,
        )
        self.assertFalse(
            report["provider_cost_estimate"]["provider_cost_cap_enforced"]
        )
        serialized = json.dumps(report, ensure_ascii=False)
        self.assertNotIn(self.texts[0], serialized)
        self.assertNotIn(self.texts[1], serialized)
        self.assertNotIn("episode-1.md", serialized)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_approximate_tokenizer_plan_requires_capability_and_opt_in(self):
        with self.assertRaisesRegex(ValueError, "registered API capability"):
            self._plan(
                tokenizer_compatibility="approximate",
                tokenizer_source_model_id="gemini-3.5-flash",
                tokenizer_artifact_id="google/gemma-4@revision/tokenizer.json",
                allow_approximate_tokenizer=True,
            )

        report = self._plan(
            model_id="gemini-3.6-flash",
            capability_provider_id="pool-main",
            capability_endpoint_sha256="d" * 64,
            capability_protocol="openai-compatible-chat",
            capability_sha256="e" * 64,
            tokenizer_compatibility="approximate",
            tokenizer_source_model_id="gemini-3.5-flash",
            tokenizer_artifact_id="google/gemma-4@revision/tokenizer.json",
            allow_approximate_tokenizer=True,
        )

        self.assertEqual(report["tokenizer_compatibility"], "approximate")
        self.assertEqual(
            report["tokenizer_source_model_id"],
            "gemini-3.5-flash",
        )
        self.assertTrue(report["tokenizer_approximation_opt_in"])
        self.assertEqual(
            report["warnings"],
            ["approximate_tokenizer_model_mapping"],
        )
        self.assertEqual(
            report["api_capability"]["tokenizer_compatibility"],
            "approximate",
        )

    def test_plan_uses_published_max_input_when_total_context_is_unknown(self):
        report = self._plan(
            context_window_tokens=None,
            max_input_tokens=1000,
            max_output_tokens=100,
            safety_margin_tokens=50,
        )

        self.assertIsNone(report["context_window_tokens"])
        self.assertEqual(report["model_max_input_tokens"], 1000)
        self.assertEqual(report["max_input_tokens_per_request"], 950)

    def test_registered_capability_accepts_each_supported_protocol(self):
        from api_protocols import SUPPORTED_GENERATION_PROTOCOLS

        for protocol in SUPPORTED_GENERATION_PROTOCOLS:
            with self.subTest(protocol=protocol):
                report = self._plan(
                    capability_provider_id="pool-main",
                    capability_endpoint_sha256="d" * 64,
                    capability_protocol=protocol,
                    capability_sha256="e" * 64,
                )
                self.assertEqual(report["status"], "ready_for_extraction")
        with self.assertRaisesRegex(ValueError, "capability"):
            self._plan(
                capability_provider_id="pool-main",
                capability_endpoint_sha256="d" * 64,
                capability_protocol="unknown-protocol",
                capability_sha256="e" * 64,
            )

    def test_plan_reserves_a_synthesis_call_for_multiple_batches(self):
        with patch(
            "scripts.plan_knowledge_extraction.plan_paragraph_batches",
            return_value=[
                {"user_text": "batch one", "input_tokens": 20},
                {"user_text": "batch two", "input_tokens": 30},
            ],
        ):
            report = self._plan(max_provider_calls=5, max_output_tokens=8192)

        self.assertEqual(report["extraction_batch_count"], 2)
        self.assertEqual(report["minimum_provider_calls"], 3)
        self.assertEqual(
            report["synthesis_batch_policy_version"],
            "candidate-cap-v1",
        )
        self.assertEqual(
            report["synthesis_max_candidates_per_request"],
            16,
        )
        self.assertEqual(
            report["remaining_provider_call_budget_for_synthesis"], 3
        )

    def test_cost_estimate_uses_request_limits_and_rejects_budget_overrun(self):
        report = self._plan(
            max_provider_calls=2,
            input_price_per_million_tokens=1,
            output_price_per_million_tokens=1,
            max_estimated_cost=1,
        )
        estimate = report["provider_cost_estimate"]
        self.assertEqual(estimate["reserved_input_tokens"], 19_600)
        self.assertEqual(estimate["reserved_output_tokens"], 200)
        self.assertEqual(
            estimate["estimated_cost_at_request_limits"],
            0.0198,
        )

        with self.assertRaisesRegex(ValueError, "exceeds the declared cost budget"):
            self._plan(
                max_provider_calls=2,
                input_price_per_million_tokens=1,
                output_price_per_million_tokens=1,
                max_estimated_cost=0.01,
            )

    def test_cost_estimate_requires_both_rates_but_not_a_cost_limit(self):
        with self.assertRaisesRegex(ValueError, "requires a unit and both rates"):
            self._plan(
                input_price_per_million_tokens=1,
                output_price_per_million_tokens=None,
                max_estimated_cost=None,
            )
        with self.assertRaisesRegex(ValueError, "local cost cap requires"):
            self._plan(
                cost_unit=None,
                input_price_per_million_tokens=None,
                output_price_per_million_tokens=None,
                max_estimated_cost=1,
            )

    def test_plan_runs_without_cost_rates_or_local_limit(self):
        report = self._plan(
            cost_unit=None,
            input_price_per_million_tokens=None,
            output_price_per_million_tokens=None,
            max_estimated_cost=None,
        )

        self.assertEqual(report["status"], "ready_for_extraction")
        self.assertIsNone(report["provider_cost_estimate"])

    def test_cost_estimate_is_available_without_local_cost_limit(self):
        report = self._plan(max_estimated_cost=None)

        self.assertEqual(report["status"], "ready_for_extraction")
        self.assertIsNone(
            report["provider_cost_estimate"]["max_estimated_cost"]
        )

    def test_plan_rejects_input_character_overflow(self):
        with self.assertRaisesRegex(ValueError, "character limit"):
            self._plan(max_input_characters=10)

    def test_plan_rejects_unverified_bundle_before_batching(self):
        self.bundle = self._bundle(status="stale")
        with patch(
            "scripts.plan_knowledge_extraction.plan_paragraph_batches"
        ) as batch_planner:
            with self.assertRaisesRegex(ValueError, "not verified"):
                self._plan()
        batch_planner.assert_not_called()

    def test_plan_rejects_inconsistent_bundle_chapter_count(self):
        self.bundle["episode_count"] = 3
        with self.assertRaisesRegex(ValueError, "chapter count"):
            self._plan()

    def test_plan_rejects_boolean_bundle_chapter_count(self):
        self.bundle["episode_count"] = True
        with self.assertRaisesRegex(ValueError, "chapter count"):
            self._plan()

    def test_plan_rejects_chapter_digest_mismatch(self):
        self.bundle["episodes_by_source_input_file"][
            "episodes/episode-1.md"
        ]["source_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "digest is inconsistent"):
            self._plan()

    def test_plan_rejects_missing_synthesis_call_reserve(self):
        with patch(
            "scripts.plan_knowledge_extraction.plan_paragraph_batches",
            return_value=[
                {"user_text": "batch one", "input_tokens": 20},
                {"user_text": "batch two", "input_tokens": 30},
            ],
        ):
            with self.assertRaisesRegex(ValueError, "reserve"):
                self._plan(max_provider_calls=2)

    def test_cli_resolves_registered_capability_itself(self):
        tokenizer_path = self.root / "tokenizer.json"
        tokenizer_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "registered-model",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": str(tokenizer_path),
            "tokenizer_sha256": "a" * 64,
            "tokenizer_source_model_id": "registered-model",
            "tokenizer_compatibility": "exact",
            "tokenizer_artifact_id": "synthetic:registered-model",
            "context_window_tokens": 128000,
            "max_input_tokens": None,
            "max_output_tokens": 8192,
            "source_kind": "channel_docs",
            "capability_sha256": "b" * 64,
        }
        output = io.StringIO()
        arguments = [
            "--source-root", str(self.root / "archive"),
            "--catalog", "catalog.json",
            "--checkpoint", "checkpoint.json",
            "--bundle-set", "bundle-set.json",
            "--human-root", str(self.root / "human"),
            "--ai-root", str(self.root / "ai"),
            "--tokenizer-json", str(tokenizer_path),
            "--model-id", "registered-model",
            "--max-input-characters", "100000",
            "--context-window-tokens", "128000",
            "--max-output-tokens", "8192",
            "--safety-margin-tokens", "1000",
            "--message-overhead-tokens", "20",
            "--max-provider-calls", "10",
            "--require-registered-capability",
        ]

        with (
            patch(
                "scripts.plan_knowledge_extraction.load_api_profile_knowledge_capability",
                return_value=capability,
            ),
            patch(
                "scripts.plan_knowledge_extraction.plan_full_book_extraction",
                return_value={"status": "ready_for_extraction"},
            ) as build_plan,
            redirect_stdout(output),
        ):
            result = plan_knowledge_extraction.main(arguments)

        self.assertEqual(result, 0)
        self.assertEqual(
            build_plan.call_args.kwargs["capability_provider_id"],
            "pool-main",
        )
        self.assertEqual(
            build_plan.call_args.kwargs["capability_endpoint_sha256"],
            "d" * 64,
        )
        self.assertEqual(
            build_plan.call_args.kwargs["capability_sha256"],
            "b" * 64,
        )

    def test_cli_requires_registered_opt_in_for_approximate_tokenizer(self):
        tokenizer_path = self.root / "tokenizer.json"
        tokenizer_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "gemini-3.6-flash",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": str(tokenizer_path),
            "tokenizer_sha256": "a" * 64,
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_compatibility": "approximate",
            "tokenizer_artifact_id": "google/gemma-4@revision/tokenizer.json",
            "context_window_tokens": 1_000_000,
            "max_input_tokens": 1_048_576,
            "max_output_tokens": 65_536,
            "source_kind": "official_docs",
            "capability_sha256": "b" * 64,
        }
        arguments = [
            "--source-root", str(self.root / "archive"),
            "--catalog", "catalog.json",
            "--checkpoint", "checkpoint.json",
            "--bundle-set", "bundle-set.json",
            "--human-root", str(self.root / "human"),
            "--ai-root", str(self.root / "ai"),
            "--tokenizer-json", str(tokenizer_path),
            "--model-id", "gemini-3.6-flash",
            "--max-input-characters", "100000",
            "--context-window-tokens", "1000000",
            "--max-input-tokens", "1048576",
            "--max-output-tokens", "65536",
            "--safety-margin-tokens", "1000",
            "--message-overhead-tokens", "20",
            "--max-provider-calls", "10",
            "--require-registered-capability",
            "--allow-approximate-tokenizer",
        ]
        output = io.StringIO()

        with (
            patch(
                "scripts.plan_knowledge_extraction.load_api_profile_knowledge_capability",
                return_value=capability,
            ) as load_capability,
            patch(
                "scripts.plan_knowledge_extraction.plan_full_book_extraction",
                return_value={"status": "ready_for_extraction"},
            ) as build_plan,
            redirect_stdout(output),
        ):
            result = plan_knowledge_extraction.main(arguments)

        self.assertEqual(result, 0)
        load_capability.assert_called_once_with(
            allow_approximate_tokenizer=True
        )
        self.assertEqual(
            build_plan.call_args.kwargs["tokenizer_compatibility"],
            "approximate",
        )
        self.assertEqual(
            build_plan.call_args.kwargs["tokenizer_source_model_id"],
            "gemini-3.5-flash",
        )
        self.assertTrue(
            build_plan.call_args.kwargs["allow_approximate_tokenizer"]
        )

    def test_cli_rejects_registered_capability_input_mismatch(self):
        tokenizer_path = self.root / "tokenizer.json"
        tokenizer_path.write_text("{}", encoding="utf-8")
        capability = {
            "provider_id": "pool-main",
            "model_id": "registered-model",
            "endpoint_sha256": "d" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": str(tokenizer_path),
            "tokenizer_sha256": "a" * 64,
            "tokenizer_source_model_id": "registered-model",
            "tokenizer_compatibility": "exact",
            "tokenizer_artifact_id": "synthetic:registered-model",
            "context_window_tokens": 128000,
            "max_input_tokens": None,
            "max_output_tokens": 8192,
            "source_kind": "unknown",
            "capability_sha256": "b" * 64,
        }
        errors = io.StringIO()
        arguments = [
            "--source-root", str(self.root / "archive"),
            "--catalog", "catalog.json",
            "--checkpoint", "checkpoint.json",
            "--bundle-set", "bundle-set.json",
            "--human-root", str(self.root / "human"),
            "--ai-root", str(self.root / "ai"),
            "--tokenizer-json", str(tokenizer_path),
            "--model-id", "caller-model",
            "--max-input-characters", "100000",
            "--context-window-tokens", "128000",
            "--max-output-tokens", "8192",
            "--safety-margin-tokens", "1000",
            "--message-overhead-tokens", "20",
            "--max-provider-calls", "10",
            "--require-registered-capability",
        ]

        with (
            patch(
                "scripts.plan_knowledge_extraction.load_api_profile_knowledge_capability",
                return_value=capability,
            ),
            patch(
                "scripts.plan_knowledge_extraction.plan_full_book_extraction"
            ) as build_plan,
            redirect_stderr(errors),
        ):
            result = plan_knowledge_extraction.main(arguments)

        self.assertEqual(result, 1)
        build_plan.assert_not_called()
        self.assertIn("ValueError", errors.getvalue())

    def test_cli_stops_before_bundle_planning_when_capability_is_unknown(self):
        errors = io.StringIO()
        arguments = [
            "--source-root", str(self.root / "source"),
            "--catalog", "catalog.json",
            "--checkpoint", "checkpoint.json",
            "--bundle-set", "bundle-set.json",
            "--human-root", str(self.root / "human"),
            "--ai-root", str(self.root / "ai"),
            "--tokenizer-json", str(self.root / "tokenizer.json"),
            "--model-id", "caller-model",
            "--max-input-characters", "100000",
            "--context-window-tokens", "128000",
            "--max-output-tokens", "8192",
            "--safety-margin-tokens", "1000",
            "--message-overhead-tokens", "20",
            "--max-provider-calls", "10",
            "--require-registered-capability",
        ]

        with (
            patch(
                "scripts.plan_knowledge_extraction.load_api_profile_knowledge_capability",
                side_effect=ValueError("API_DIAG_CAPABILITY_UNKNOWN"),
            ),
            patch(
                "scripts.plan_knowledge_extraction.plan_full_book_extraction"
            ) as build_plan,
            redirect_stderr(errors),
        ):
            result = plan_knowledge_extraction.main(arguments)

        self.assertEqual(result, 1)
        build_plan.assert_not_called()
        self.assertIn("ValueError", errors.getvalue())
        self.assertNotIn("API_DIAG_CAPABILITY_UNKNOWN", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
