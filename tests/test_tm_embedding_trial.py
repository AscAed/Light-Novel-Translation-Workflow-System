import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import call, patch

from scripts.collect_tm_embedding_rankings import (
    _query_binding,
    main as capture_cli_main,
)
from api_pool_store import save_profile
from api_pool_runtime import load_saved_embedding_environment
from embedding_provider import validate_embedding_request
from pipeline import validate_provider_base_url
from tm_embedding_trial import (
    EmbeddingTrialInputError,
    EmbeddingTrialStateError,
    execute_trial,
    freeze_development,
    load_indexes,
    load_input,
    resolve_unknown_request,
    validate_input,
    write_candidate_map,
    _validate_checkpoint,
    CHECKPOINT_SCHEMA,
)


_IDENTITY = {
    "schema_version": 1,
    "provider": "gemini",
    "protocol": "google-genai",
    "model": "gemini-embedding-2",
    "task_type": "gemini-embedding-2-search-v1",
    "dimensions": 3,
}
_SECOND_IDENTITY = {
    **_IDENTITY,
    "model": "gemini-embedding-2-candidate",
    "task_type": "gemini-embedding-2-search-v1",
}


def _pair(raw, translated, embedding):
    return {
        "raw": raw,
        "translated": translated,
        "embedding": embedding,
        "embedding_identity": dict(_IDENTITY),
    }


def _index(chapter_pairs):
    return {"chapters": {"chapter-001": chapter_pairs}}


def _input(split="development", query_id="dev-q-1"):
    return {
        "schema": "translatorai.tm-embedding-ranking-input.v1",
        "experiment": {
            "dataset_id": "synthetic-ranking-trial",
            "baseline_index_id": "baseline-v1",
            "candidate_index_id": "candidate-v2",
        },
        "split": split,
        "records": [{"query_id": query_id, "query": "private query text"}],
    }


class TranslationMemoryEmbeddingTrialTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.output = self.root / "private-output"
        self.output.mkdir()
        self.query_path = self.root / "queries.json"
        self.query_path.write_text(
            json.dumps(_input()),
            encoding="utf-8",
        )
        self.baseline_path = self.root / "baseline.json"
        self.candidate_path = self.root / "candidate.json"
        self.baseline_path.write_text("{}", encoding="utf-8")
        self.candidate_path.write_text("{}", encoding="utf-8")
        self.baseline = _index(
            [
                _pair("source A", "translation A", [1.0, 0.0, 0.0]),
                _pair("source B", "translation B", [0.0, 1.0, 0.0]),
            ]
        )
        self.candidate = _index(
            [
                _pair("source A", "translation A", [0.0, 1.0, 0.0]),
                _pair("source B", "translation B", [1.0, 0.0, 0.0]),
            ]
        )
        self._load_reviewed = patch(
            "tm_embedding_trial.load_reviewed_tm_snapshot",
            side_effect=self._reviewed_snapshot,
        )
        self._load_reviewed.start()
        self.addCleanup(self._load_reviewed.stop)
        self.trial, self.input_sha256 = load_input(self.query_path)
        self.baseline_index, self.candidate_index = load_indexes(
            self.baseline_path,
            self.candidate_path,
            "source-root",
            "translation-root",
            "manifest.json",
        )

    def tearDown(self):
        self.temporary.cleanup()

    def _reviewed_snapshot(self, path, *args, **kwargs):
        return (
            self.baseline
            if Path(path).name == self.baseline_path.name
            else self.candidate
        )

    def _execute(self, trial=None, input_sha256=None, generator=None):
        return execute_trial(
            trial or self.trial,
            input_sha256 or self.input_sha256,
            self.baseline_index,
            self.candidate_index,
            self.output,
            embedding_generator=generator
            or (lambda query, **kwargs: ([1.0, 0.0, 0.0], dict(_IDENTITY))),
        )

    def test_unknown_embedding_origin_rejects_trial_before_key_or_intent(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-28",
        }
        with (
            patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                    "PROVIDER_DATA_POLICY": '{"gemini":["source_text"]}',
                    "MOCK_SERVER_PORT": "",
                },
                clear=True,
            ),
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="unknown",
            ),
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as get_key,
        ):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                execute_trial(
                    self.trial,
                    self.input_sha256,
                    self.baseline_index,
                    self.candidate_index,
                    self.output,
                )

        get_key.assert_not_called()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_paired_capture_keeps_text_out_of_artifacts_and_resumes(self):
        calls = []

        def generator(query, **kwargs):
            calls.append(query)
            return [1.0, 0.0, 0.0], dict(_IDENTITY)

        result = self._execute(generator=generator)
        first_bytes = result.read_bytes()
        capture = json.loads(first_bytes)
        record = capture["records"][0]
        self.assertEqual(record["baseline_order"], ["tm-00000001", "tm-00000002"])
        self.assertEqual(record["candidate_order"], ["tm-00000002", "tm-00000001"])
        self.assertEqual(calls, ["private query text"])

        map_path = write_candidate_map(
            self.trial,
            self.baseline_index,
            self.candidate_index,
            self.output,
        )
        self.assertEqual(
            json.loads(map_path.read_text(encoding="utf-8"))["pairs"][0],
            {
                "candidate_id": "tm-00000001",
                "chapter_key": "chapter-001",
                "pair_index": 1,
            },
        )
        for artifact in self.output.iterdir():
            if artifact.is_file():
                content = artifact.read_bytes()
                self.assertNotIn(b"private query text", content)
                self.assertNotIn(b"source A", content)
                self.assertNotIn(b"translation A", content)

        self._execute(generator=lambda *args, **kwargs: self.fail("resend"))
        self.assertEqual(result.read_bytes(), first_bytes)

    def test_cross_identity_capture_uses_each_reviewed_vector_space(self):
        candidate_with_distinct_identity = _index(
            [
                {
                    **_pair(
                        "source A",
                        "translation A",
                        [0.0, 1.0, 0.0],
                    ),
                    "embedding_identity": dict(_SECOND_IDENTITY),
                },
                {
                    **_pair(
                        "source B",
                        "translation B",
                        [1.0, 0.0, 0.0],
                    ),
                    "embedding_identity": dict(_SECOND_IDENTITY),
                },
            ]
        )
        with patch(
            "tm_embedding_trial.load_reviewed_tm_snapshot",
            side_effect=(self.baseline, candidate_with_distinct_identity),
        ):
            baseline, candidate = load_indexes(
                self.baseline_path,
                self.candidate_path,
                "source-root",
                "translation-root",
                "manifest.json",
            )

        calls = []

        def baseline_generator(query, **kwargs):
            calls.append(("baseline", query))
            return [1.0, 0.0, 0.0], dict(_IDENTITY)

        def candidate_generator(query, **kwargs):
            calls.append(("candidate", query))
            return [1.0, 0.0, 0.0], dict(_SECOND_IDENTITY)

        result = execute_trial(
            self.trial,
            self.input_sha256,
            baseline,
            candidate,
            self.output,
            baseline_embedding_generator=baseline_generator,
            candidate_embedding_generator=candidate_generator,
        )
        capture = json.loads(result.read_text(encoding="utf-8"))
        self.assertEqual(
            capture["experiment"]["baseline_embedding_identity"],
            _IDENTITY,
        )
        self.assertEqual(
            capture["experiment"]["candidate_embedding_identity"],
            _SECOND_IDENTITY,
        )
        record = capture["records"][0]
        self.assertEqual(record["baseline_order"], ["tm-00000001", "tm-00000002"])
        self.assertEqual(record["candidate_order"], ["tm-00000002", "tm-00000001"])
        self.assertGreaterEqual(record["baseline_embedding_latency_ms"], 0)
        self.assertGreaterEqual(record["candidate_embedding_latency_ms"], 0)
        self.assertEqual(
            calls,
            [
                ("baseline", "private query text"),
                ("candidate", "private query text"),
            ],
        )

    def test_cross_identity_requires_two_generators_before_writing_intent(self):
        candidate = {
            **self.candidate_index,
            "identity": dict(_SECOND_IDENTITY),
        }
        with self.assertRaisesRegex(EmbeddingTrialInputError, "Both baseline"):
            execute_trial(
                self.trial,
                self.input_sha256,
                self.baseline_index,
                candidate,
                self.output,
                baseline_embedding_generator=lambda *args, **kwargs: self.fail(
                    "request must not start"
                ),
            )
        self.assertEqual(list(self.output.iterdir()), [])

    def test_bad_baseline_identity_stops_before_candidate_request(self):
        candidate = {
            **self.candidate_index,
            "identity": dict(_SECOND_IDENTITY),
        }
        candidate_calls = []
        with self.assertRaisesRegex(EmbeddingTrialStateError, "[Bb]aseline"):
            execute_trial(
                self.trial,
                self.input_sha256,
                self.baseline_index,
                candidate,
                self.output,
                baseline_embedding_generator=lambda *args, **kwargs: (
                    [1.0, 0.0, 0.0],
                    dict(_SECOND_IDENTITY),
                ),
                candidate_embedding_generator=lambda *args, **kwargs: (
                    candidate_calls.append("sent")
                ),
            )
        self.assertEqual(candidate_calls, [])

    def test_second_profile_failure_leaves_one_unknown_state_without_resending(self):
        candidate = {
            **self.candidate_index,
            "identity": dict(_SECOND_IDENTITY),
        }
        sent = []

        def baseline_generator(query, **kwargs):
            sent.append("baseline")
            return [1.0, 0.0, 0.0], dict(_IDENTITY)

        def failed_candidate_generator(query, **kwargs):
            sent.append("candidate")
            raise TimeoutError("private transport detail")

        with self.assertRaises(TimeoutError):
            execute_trial(
                self.trial,
                self.input_sha256,
                self.baseline_index,
                candidate,
                self.output,
                baseline_embedding_generator=baseline_generator,
                candidate_embedding_generator=failed_candidate_generator,
            )
        self.assertEqual(sent, ["baseline", "candidate"])

        with self.assertRaisesRegex(EmbeddingTrialStateError, "unknown request"):
            execute_trial(
                self.trial,
                self.input_sha256,
                self.baseline_index,
                candidate,
                self.output,
                baseline_embedding_generator=lambda *args, **kwargs: self.fail(
                    "baseline must not be resent"
                ),
                candidate_embedding_generator=lambda *args, **kwargs: self.fail(
                    "candidate must not be resent"
                ),
            )
        self.assertEqual(sent, ["baseline", "candidate"])

        action = resolve_unknown_request(
            self.trial,
            self.input_sha256,
            self.baseline_index,
            candidate,
            self.output,
            "dev-q-1",
            "record_as_error",
        )
        self.assertEqual(action, "request_recorded_as_error")

    def test_profile_query_binding_uses_that_profiles_grants(self):
        environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": "{}",
            "TRANSLATORAI_EMBEDDING_KEY": "synthetic-key",
            "PROVIDER_DATA_POLICY": '{"gemini":["source_text"]}',
        }
        response = ([[1.0, 0.0, 0.0]], dict(_IDENTITY))
        with (
            patch(
                "scripts.collect_tm_embedding_rankings.validate_embedding_request",
                return_value=object(),
            ) as validate,
            patch(
                "scripts.collect_tm_embedding_rankings.embedding_identity_for_vector",
                return_value=dict(_IDENTITY),
            ),
            patch(
                "scripts.collect_tm_embedding_rankings.generate_embeddings",
                return_value=response,
            ) as generate,
        ):
            generator = _query_binding(environment, self.baseline_index, label="baseline")
            vector, identity = generator(
                "private query text",
                api_timeout=7,
                provider_data_policy={"stale-provider": ["source_text"]},
            )

        self.assertEqual(
            validate.call_args_list,
            [
                call(
                    input_role="query",
                    provider_data_policy={
                        "gemini": frozenset({"source_text"})
                    },
                    require_api_key=False,
                    resolve_api_key=False,
                ),
                call(
                    input_role="query",
                    provider_data_policy={
                        "gemini": frozenset({"source_text"})
                    },
                    require_api_key=True,
                ),
            ],
        )
        generate.assert_called_once_with(
            ["private query text"],
            input_role="query",
            batch_size=1,
            api_timeout=7,
            provider_data_policy={"gemini": frozenset({"source_text"})},
            require_api_key=True,
        )
        self.assertEqual(vector, response[0][0])
        self.assertEqual(identity, _IDENTITY)

    def test_query_binding_identity_mismatch_rejects_before_profile_key_read(self):
        environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(
                {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "paid",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Google",
                    "model_origin_evidence": "synthetic test fixture",
                    "model_origin_verified_at": "2026-11-28",
                }
            ),
            "PROVIDER_DATA_POLICY": '{"gemini":["source_text"]}',
            "MOCK_SERVER_PORT": "",
        }
        incompatible_index = {
            **self.baseline_index,
            "identity": {
                **_IDENTITY,
                "model": "different-reviewed-model",
            },
        }
        with (
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="overseas",
            ),
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as get_key,
            patch(
                "scripts.collect_tm_embedding_rankings.generate_embeddings"
            ) as generate,
        ):
            with self.assertRaisesRegex(
                EmbeddingTrialInputError,
                "identity does not match",
            ):
                _query_binding(
                    environment,
                    incompatible_index,
                    label="candidate",
                )

        get_key.assert_not_called()
        generate.assert_not_called()

    def test_freeze_is_idempotent_and_held_out_requires_disjoint_query_ids(self):
        self._execute()
        freeze_path = freeze_development(
            self.trial,
            self.input_sha256,
            self.baseline_index,
            self.candidate_index,
            self.output,
        )
        frozen_bytes = freeze_path.read_bytes()
        freeze_development(
            self.trial,
            self.input_sha256,
            self.baseline_index,
            self.candidate_index,
            self.output,
        )
        self.assertEqual(freeze_path.read_bytes(), frozen_bytes)

        held_out_path = self.root / "held-out.json"
        held_out_path.write_text(
            json.dumps(_input("held_out", "test-q-1")),
            encoding="utf-8",
        )
        held_out, held_out_digest = load_input(held_out_path, split="held_out")
        result = self._execute(held_out, held_out_digest)
        capture = json.loads(result.read_text(encoding="utf-8"))
        self.assertEqual(
            {record["split"] for record in capture["records"]},
            {"development", "held_out"},
        )

        overlapping = _input("held_out", "dev-q-1")
        with self.assertRaisesRegex(EmbeddingTrialInputError, "cross"):
            from tm_embedding_trial import _validate_held_out_freeze

            _validate_held_out_freeze(
                validate_input(overlapping),
                "b" * 64,
                self.baseline_index,
                self.candidate_index,
                self.output,
            )

    def test_unknown_request_requires_explicit_resolution_and_never_resends(self):
        def failed_request(*args, **kwargs):
            raise TimeoutError("sensitive transport detail")

        with self.assertRaises(TimeoutError):
            self._execute(generator=failed_request)
        with self.assertRaisesRegex(EmbeddingTrialStateError, "unknown request"):
            self._execute(generator=lambda *args, **kwargs: self.fail("resend"))

        action = resolve_unknown_request(
            self.trial,
            self.input_sha256,
            self.baseline_index,
            self.candidate_index,
            self.output,
            "dev-q-1",
            "record_as_error",
        )
        self.assertEqual(action, "request_recorded_as_error")
        result = self._execute(generator=lambda *args, **kwargs: self.fail("resend"))
        record = json.loads(result.read_text(encoding="utf-8"))["records"][0]
        self.assertEqual(record["status"], "request_error")

    def test_confirmed_not_sent_unlocks_only_the_named_query(self):
        with self.assertRaises(TimeoutError):
            self._execute(
                generator=lambda *args, **kwargs: (_ for _ in ()).throw(
                    TimeoutError()
                )
            )
        action = resolve_unknown_request(
            self.trial,
            self.input_sha256,
            self.baseline_index,
            self.candidate_index,
            self.output,
            "dev-q-1",
            "confirmed_not_sent",
        )
        self.assertEqual(action, "retry_unlocked")
        self._execute()

    def test_candidate_map_rejects_different_pair_counts(self):
        shortened = {
            **self.candidate_index,
            "pairs": self.candidate_index["pairs"][:1],
        }
        with self.assertRaisesRegex(EmbeddingTrialInputError, "pair maps"):
            write_candidate_map(
                self.trial,
                self.baseline_index,
                shortened,
                self.output,
            )

    def test_checkpoint_rejects_unhashable_candidate_ids_as_state_error(self):
        manifest = {
            "experiment": {"dataset_id": "synthetic-ranking-trial"},
            "split": "development",
            "baseline_index_sha256": "a" * 64,
            "candidate_index_sha256": "b" * 64,
        }
        checkpoint = {
            "schema": CHECKPOINT_SCHEMA,
            "dataset_id": "synthetic-ranking-trial",
            "split": "development",
            "query_id": "dev-q-1",
            "query_sha256": "c" * 64,
            "baseline_index_sha256": "a" * 64,
            "candidate_index_sha256": "b" * 64,
            "record": {
                "split": "development",
                "query_id": "dev-q-1",
                "status": "captured",
                "candidate_ids": [[]],
                "baseline_order": [],
                "candidate_order": [],
                "baseline_latency_ms": 1.0,
                "candidate_latency_ms": 1.0,
                "query_embedding_latency_ms": 1.0,
            },
        }
        invalid_records = (checkpoint["record"],)
        ranking_checkpoint = json.loads(json.dumps(checkpoint))
        ranking_checkpoint["record"]["candidate_ids"] = ["tm-00000001"]
        ranking_checkpoint["record"]["baseline_order"] = [[]]
        invalid_records += (ranking_checkpoint["record"],)
        for record in invalid_records:
            with self.subTest(record=record):
                invalid_checkpoint = json.loads(json.dumps(checkpoint))
                invalid_checkpoint["record"] = record
                with self.assertRaises(EmbeddingTrialStateError):
                    _validate_checkpoint(
                        invalid_checkpoint,
                        manifest,
                        "dev-q-1",
                        "c" * 64,
                    )

    def test_rejects_malformed_input_and_unreviewed_or_mismatched_indexes(self):
        bad = _input()
        bad["records"][0]["query_id"] = "private query text"
        with self.assertRaises(EmbeddingTrialInputError):
            validate_input(bad)

        mismatch = _index(
            [
                _pair("different source", "translation A", [1.0, 0.0, 0.0]),
                _pair("source B", "translation B", [0.0, 1.0, 0.0]),
            ]
        )
        with patch(
            "tm_embedding_trial.load_reviewed_tm_snapshot",
            side_effect=(self.baseline, mismatch),
        ):
            with self.assertRaisesRegex(EmbeddingTrialInputError, "same reviewed"):
                load_indexes(
                    self.baseline_path,
                    self.candidate_path,
                    "source-root",
                    "translation-root",
                    "manifest.json",
                )

    def test_cli_dry_run_does_not_load_profiles_or_print_query_text(self):
        output = io.StringIO()
        args = [
            str(self.query_path),
            str(self.baseline_path),
            str(self.candidate_path),
            str(self.output),
            "--source-root",
            "source-root",
            "--translation-root",
            "translation-root",
            "--manifest",
            "manifest.json",
        ]
        with (
            patch(
                "scripts.collect_tm_embedding_rankings.load_indexes",
                return_value=(self.baseline_index, self.candidate_index),
            ),
            patch(
                "scripts.collect_tm_embedding_rankings.load_saved_embedding_environment",
                side_effect=AssertionError("credentials must not be read"),
            ),
            redirect_stdout(output),
        ):
            self.assertEqual(capture_cli_main(args), 0)
        self.assertIn("Dry run only", output.getvalue())
        self.assertNotIn("private query text", output.getvalue())

    def test_cli_loads_two_profiles_only_after_send_confirmation(self):
        baseline_profile = self.root / "baseline-profile.json"
        candidate_profile = self.root / "candidate-profile.json"
        baseline_profile.write_text("{}", encoding="utf-8")
        candidate_profile.write_text("{}", encoding="utf-8")
        baseline_environment = {"PROVIDER_DATA_POLICY": '{"gemini":["source_text"]}'}
        candidate_environment = {"PROVIDER_DATA_POLICY": '{"gemini":["source_text"]}'}
        output = io.StringIO()
        args = [
            str(self.query_path),
            str(self.baseline_path),
            str(self.candidate_path),
            str(self.output),
            "--source-root",
            "source-root",
            "--translation-root",
            "translation-root",
            "--manifest",
            "manifest.json",
            "--baseline-profile",
            str(baseline_profile),
            "--candidate-profile",
            str(candidate_profile),
            "--send",
        ]
        with (
            patch(
                "scripts.collect_tm_embedding_rankings.load_saved_embedding_environment",
                side_effect=(baseline_environment, candidate_environment),
            ) as load_profile,
            patch(
                "scripts.collect_tm_embedding_rankings._query_binding",
                side_effect=("baseline-generator", "candidate-generator"),
            ) as query_binding,
            patch(
                "scripts.collect_tm_embedding_rankings.write_candidate_map",
                return_value=self.output / "candidate-map.json",
            ),
            patch(
                "scripts.collect_tm_embedding_rankings.execute_trial",
                return_value=self.output / "capture.json",
            ) as execute,
            patch(
                "builtins.input",
                return_value="SEND",
            ),
            redirect_stdout(output),
        ):
            self.assertEqual(capture_cli_main(args), 0)

        self.assertEqual(
            [call.kwargs["path"] for call in load_profile.call_args_list],
            [baseline_profile.resolve(), candidate_profile.resolve()],
        )
        self.assertEqual(
            [call.args[0] for call in query_binding.call_args_list],
            [baseline_environment, candidate_environment],
        )
        self.assertEqual(
            execute.call_args.kwargs["baseline_embedding_generator"],
            "baseline-generator",
        )
        self.assertEqual(
            execute.call_args.kwargs["candidate_embedding_generator"],
            "candidate-generator",
        )
        self.assertIn("up to two requests", output.getvalue())

    def test_cli_rejects_candidate_binding_before_key_or_artifacts(self):
        baseline_profile = self.root / "baseline-profile.json"
        candidate_profile = self.root / "candidate-profile.json"
        baseline_profile.write_text("{}", encoding="utf-8")
        candidate_profile.write_text("{}", encoding="utf-8")
        baseline_environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(
                {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "paid",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Google",
                    "model_origin_evidence": "synthetic test fixture",
                    "model_origin_verified_at": "2026-11-28",
                }
            ),
            "PROVIDER_DATA_POLICY": '{"gemini":["source_text"]}',
            "MOCK_SERVER_PORT": "",
        }
        candidate_environment = {
            **baseline_environment,
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(
                {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "paid",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Google",
                    "model_origin_evidence": "synthetic test fixture",
                    "model_origin_verified_at": "2026-11-28",
                }
            ),
        }
        cases = (
            (
                "unknown-origin",
                candidate_environment,
                ("overseas", "overseas", "unknown"),
            ),
            (
                "missing-source-grant",
                {
                    **candidate_environment,
                    "PROVIDER_DATA_POLICY": "{}",
                },
                ("overseas", "overseas", "overseas", "overseas"),
            ),
        )
        for case_name, rejected_environment, origins in cases:
            with self.subTest(case=case_name):
                output = io.StringIO()
                output_path = self.root / f"private-output-{case_name}"
                output_path.mkdir()
                args = [
                    str(self.query_path),
                    str(self.baseline_path),
                    str(self.candidate_path),
                    str(output_path),
                    "--source-root",
                    "source-root",
                    "--translation-root",
                    "translation-root",
                    "--manifest",
                    "manifest.json",
                    "--baseline-profile",
                    str(baseline_profile),
                    "--candidate-profile",
                    str(candidate_profile),
                    "--send",
                ]
                with (
                    patch(
                        "scripts.collect_tm_embedding_rankings.load_saved_embedding_environment",
                        side_effect=(baseline_environment, rejected_environment),
                    ),
                    patch(
                        "api_pool.model_origin_class_for_provider",
                        side_effect=origins,
                    ),
                    patch(
                        "api_pool_runtime.get_runtime_profile_credential",
                        return_value="synthetic-key",
                    ) as get_key,
                    patch(
                        "scripts.collect_tm_embedding_rankings.write_candidate_map"
                    ) as write_candidate_map,
                    patch(
                        "scripts.collect_tm_embedding_rankings.execute_trial"
                    ) as execute,
                    patch(
                        "scripts.collect_tm_embedding_rankings.generate_embeddings"
                    ) as generate,
                    patch("builtins.input", return_value="SEND"),
                    redirect_stdout(output),
                    redirect_stderr(output),
                ):
                    self.assertEqual(capture_cli_main(args), 2)

                get_key.assert_called_once_with("embedding")
                write_candidate_map.assert_not_called()
                execute.assert_not_called()
                generate.assert_not_called()
                self.assertEqual(list(output_path.iterdir()), [])
                self.assertIn("sensitive content was not included", output.getvalue())

    def test_cli_send_cancellation_does_not_read_either_profile(self):
        output = io.StringIO()
        args = [
            str(self.query_path),
            str(self.baseline_path),
            str(self.candidate_path),
            str(self.output),
            "--source-root",
            "source-root",
            "--translation-root",
            "translation-root",
            "--manifest",
            "manifest.json",
            "--send",
        ]
        with (
            patch(
                "scripts.collect_tm_embedding_rankings.load_saved_embedding_environment",
                side_effect=AssertionError("credentials must not be read"),
            ),
            patch(
                "builtins.input",
                return_value="NO",
            ),
            redirect_stdout(output),
        ):
            self.assertEqual(capture_cli_main(args), 130)
        self.assertIn("Capture cancelled", output.getvalue())

    def test_cli_unknown_request_retry_requires_all_recipients_to_confirm(self):
        prompts = []
        output = io.StringIO()
        args = [
            str(self.query_path),
            str(self.baseline_path),
            str(self.candidate_path),
            str(self.output),
            "--source-root",
            "source-root",
            "--translation-root",
            "translation-root",
            "--manifest",
            "manifest.json",
            "--resolve-unknown",
            "dev-q-1",
            "--resolution",
            "confirmed_not_sent",
        ]
        with (
            patch(
                "scripts.collect_tm_embedding_rankings.resolve_unknown_request",
                return_value="retry_unlocked",
            ) as resolve,
            patch(
                "builtins.input",
                side_effect=lambda prompt: prompts.append(prompt)
                or "CONFIRM NOT SENT",
            ),
            redirect_stdout(output),
        ):
            self.assertEqual(capture_cli_main(args), 0)

        self.assertEqual(len(prompts), 1)
        self.assertIn("both must confirm", prompts[0])
        resolve.assert_called_once()

    def test_saved_embedding_activation_defers_key_until_authorized_query(self):
        profile_path = self.root / "api-pool.json"
        secret_values = {}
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
                "model": "generation-model",
                "protocol": "openai-compatible-chat",
            }
        }
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-embedding-key",
            "grants": ["source_text"],
        }
        with patch(
            "api_pool_store.write_secret",
            side_effect=lambda ref, value: secret_values.update({ref: value}),
        ):
            save_profile(
                pool,
                {role: "main" for role in roles},
                "",
                {
                    "pool-main": [
                        "book_knowledge",
                        "source_text",
                        "translation_text",
                    ]
                },
                {"main": "synthetic-generation-key"},
                validate_provider_base_url,
                embedding=embedding,
                path=profile_path,
                profile_version=8,
            )
        saved = json.loads(profile_path.read_text(encoding="utf-8"))
        embedding_ref = saved["embedding"]["credential_ref"]
        profile_refs = {
            entry["credential_ref"] for entry in saved["pool"].values()
        }
        read_refs = []

        def read_secret(reference):
            read_refs.append(reference)
            return secret_values[reference]

        with patch("api_pool_store.read_secret", side_effect=read_secret):
            environment = load_saved_embedding_environment(
                path=profile_path,
                base_environment={
                    "INITIAL_MODEL": "stale-route",
                    "TRANSLATORAI_POOL_KEY_MAIN": "stale-key",
                    "PATH": "synthetic-path",
                },
            )

        self.assertEqual(read_refs, [])
        self.assertTrue(profile_refs.isdisjoint(read_refs))
        self.assertNotIn("INITIAL_MODEL", environment)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_MAIN", environment)
        self.assertEqual(environment["PATH"], "synthetic-path")
        self.assertNotIn("TRANSLATORAI_EMBEDDING_KEY", environment)
        self.assertEqual(
            json.loads(environment["TRANSLATORAI_EMBEDDING_CONFIG"])["model"],
            "gemini-embedding-2",
        )
        with patch.dict(os.environ, environment, clear=True):
            with patch(
                "api_pool_store.read_secret",
                side_effect=read_secret,
            ) as read_credential:
                with self.assertRaises(PermissionError):
                    validate_embedding_request(
                        input_role="query",
                        provider_data_policy={},
                        require_api_key=True,
                    )
                read_credential.assert_not_called()
                validate_embedding_request(
                    input_role="query",
                    provider_data_policy={"gemini": {"source_text"}},
                    require_api_key=True,
                )
        self.assertEqual(read_refs, [embedding_ref])


if __name__ == "__main__":
    unittest.main()
