import json
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.run_tm_decision_trial import main as trial_cli_main
from tm_decision_evaluation import evaluate_dataset
from tm_decision_trial import (
    TrialInputError,
    TrialStateError,
    TrialRunLock,
    _artifact_id,
    _active_decision_binding,
    _checkpoint_name,
    _decision_environment,
    _intent_name,
    _record_from_observation,
    _validate_captured_record,
    execute_trial,
    freeze_development,
    load_trial_input,
    resolve_unknown_request,
    validate_trial_input,
    validate_trial_paths,
)


def _raw_dataset(split, query_id):
    return {
        "schema": "translatorai.tm-decision-trial-input.v1",
        "experiment": {
            "dataset_id": "d1-trial-2026",
            "cosine_index_id": "tm-index-1",
        },
        "split": split,
        "labels_reviewed": True,
        "labeling_protocol_id": "manual-pair-review-v1",
        "records": [
            {
                "query_id": query_id,
                "query": "private Japanese query text",
                "candidate_ids": ["tm-a", "tm-b"],
                "cosine_order": ["tm-a", "tm-b"],
                "candidates": {
                    "tm-a": {
                        "raw": "private source A",
                        "translated": "private translation A",
                    },
                    "tm-b": {
                        "raw": "private source B",
                        "translated": "private translation B",
                    },
                },
                "judgments": {
                    "tm-a": {
                        "relevant": True,
                        "translation_faithful": False,
                    },
                    "tm-b": {
                        "relevant": True,
                        "translation_faithful": True,
                    },
                },
            }
        ],
    }


def _trial(raw, split=None):
    return validate_trial_input(raw, split=split)


def _score_experiment():
    return {
        "status": "valid",
        "order": [1, 0],
        "scores": [
            {
                "score": 1.2,
                "probabilities": [0.0, 0.8, 0.2, 0.0, 0.0],
                "confidence": 0.63,
            },
            {
                "score": 3.0,
                "probabilities": [0.0, 0.0, 0.1, 0.8, 0.1],
                "confidence": 0.57,
            },
        ],
    }


def _promoted_rerank(query, candidates, **kwargs):
    kwargs["observation_callback"](
        {
            "request_count": 1,
            "latency_ms": 12.5,
            "decision_status": "promoted",
            "candidate_scores": [
                {
                    "relevance_yes_probability": 0.65,
                    "relevance_confidence": 0.65,
                    "translation_faithful_yes_probability": 0.9,
                    "translation_faithful_confidence": 0.9,
                },
                {
                    "relevance_yes_probability": 0.94,
                    "relevance_confidence": 0.94,
                    "translation_faithful_yes_probability": 0.93,
                    "translation_faithful_confidence": 0.93,
                },
            ],
            "decision_order": [1, 0],
            "provider_input_tokens": 88,
            "provider_cached_input_tokens": 41,
            "choice_experiment": {
                "status": "promoted",
                "order": [1, 0],
                "probabilities": [0.04, 0.92],
                "none_probability": 0.04,
                "confidence": 0.92,
            },
            "score_experiment": _score_experiment(),
        }
    )
    return [1, 0]


def _uncertain_rerank(query, candidates, **kwargs):
    kwargs["observation_callback"](
        {
            "request_count": 1,
            "latency_ms": 9.0,
            "decision_status": "uncertain",
            "candidate_scores": [
                {
                    "relevance_yes_probability": 0.78,
                    "relevance_confidence": 0.78,
                    "translation_faithful_yes_probability": 0.77,
                    "translation_faithful_confidence": 0.77,
                },
                {
                    "relevance_yes_probability": 0.76,
                    "relevance_confidence": 0.76,
                    "translation_faithful_yes_probability": 0.76,
                    "translation_faithful_confidence": 0.76,
                },
            ],
            "decision_order": None,
            "provider_input_tokens": 81,
            "choice_experiment": {
                "status": "uncertain",
                "order": None,
                "probabilities": [0.43, 0.42],
                "none_probability": 0.15,
                "confidence": 0.43,
            },
            "score_experiment": _score_experiment(),
        }
    )
    return None


def _prompt_blocked_rerank(query, candidates, **kwargs):
    kwargs["observation_callback"](
        {
            "request_count": 1,
            "latency_ms": 10.0,
            "decision_status": "prompt_blocked",
            "candidate_scores": None,
            "decision_order": None,
            "provider_input_tokens": 64,
            "choice_experiment": {
                "status": "prompt_blocked",
                "order": None,
                "probabilities": None,
                "none_probability": None,
                "confidence": None,
            },
            "score_experiment": {
                "status": "prompt_blocked",
                "order": None,
                "scores": None,
            },
        }
    )
    return None


def _no_usable_rerank(query, candidates, **kwargs):
    kwargs["observation_callback"](
        {
            "request_count": 1,
            "latency_ms": 10.0,
            "decision_status": "promoted",
            "candidate_scores": [
                {
                    "relevance_yes_probability": 0.65,
                    "relevance_confidence": 0.65,
                    "translation_faithful_yes_probability": 0.9,
                    "translation_faithful_confidence": 0.9,
                },
                {
                    "relevance_yes_probability": 0.94,
                    "relevance_confidence": 0.94,
                    "translation_faithful_yes_probability": 0.93,
                    "translation_faithful_confidence": 0.93,
                },
            ],
            "decision_order": [1, 0],
            "provider_input_tokens": 88,
            "choice_experiment": {
                "status": "no_usable_candidate",
                "order": [],
                "probabilities": [0.05, 0.05],
                "none_probability": 0.9,
                "confidence": 0.9,
            },
            "score_experiment": _score_experiment(),
        }
    )
    return [1, 0]


_BINDING = {
    "provider": "gemini-decision",
    "protocol": "google-decisions",
    "model": "gemini-decision-1",
    "google_data_tier": "paid",
    "model_origin_class": "overseas",
    "model_producer": "Synthetic Google",
    "model_origin_evidence": "synthetic test fixture",
    "model_origin_verified_at": "2026-11-25",
    "api_key": "synthetic-decision-key",
    "grants": ["source_text", "translation_text"],
}


class TranslationMemoryDecisionTrialTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.output = self.root / "private-results"
        self.output.mkdir()

    def tearDown(self):
        self.temporary.cleanup()

    def _execute(self, trial, input_digest, rerank):
        with patch(
            "tm_decision_trial._active_decision_binding",
            return_value=dict(_BINDING),
        ):
            return execute_trial(
                trial,
                input_digest,
                self.output,
                rerank=rerank,
            )

    def test_saved_decision_binding_is_loaded_without_reading_its_key(self):
        profile_path = self.root / "api-pool.json"
        binding = {
            key: value
            for key, value in _BINDING.items()
            if key != "api_key"
        }
        with (
            patch("api_pool_store.default_profile_path", return_value=profile_path),
            patch("api_pool_store.get_profile_digest", return_value="a" * 64),
            patch(
                "api_pool_store.get_profile_http_consent_targets",
                return_value=([], False),
            ),
            patch(
                "api_pool_store.load_decision_binding",
                return_value=binding,
            ) as load_binding,
            patch("api_pool_store.read_secret") as read_secret,
        ):
            active = _active_decision_binding()

        load_binding.assert_called_once()
        self.assertEqual(
            load_binding.call_args.kwargs["path"],
            profile_path,
        )
        self.assertFalse(load_binding.call_args.kwargs["include_credential"])
        read_secret.assert_not_called()
        self.assertNotIn("api_key", active)
        self.assertEqual(
            active["_credential_profile_path"],
            str(profile_path),
        )
        with patch.dict(os.environ, {}, clear=True), _decision_environment(active):
            self.assertNotIn("TRANSLATORAI_DECISION_KEY", os.environ)
            self.assertEqual(
                os.environ["TRANSLATORAI_API_PROFILE_SHA256"],
                "a" * 64,
            )

    def test_missing_grant_is_rejected_even_when_binding_has_key(self):
        trial = _trial(_raw_dataset("development", "denied-query"), "development")
        binding = {
            key: value
            for key, value in _BINDING.items()
            if key != "api_key"
        }
        binding["grants"] = []
        binding["api_key"] = "synthetic-decision-key"
        binding.update(
            {
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Google",
                "model_origin_evidence": "synthetic test fixture",
                "model_origin_verified_at": "2026-11-25",
            }
        )
        binding["_credential_profile_path"] = str(self.root / "api-pool.json")
        binding["_credential_profile_sha256"] = "a" * 64
        with (
            patch(
                "tm_decision_trial._active_decision_binding",
                return_value=binding,
            ),
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as resolve_credential,
        ):
            rerank = Mock()
            with self.assertRaisesRegex(
                PermissionError,
                "not authorized to receive",
            ):
                execute_trial(
                    trial,
                    "f" * 64,
                    self.output,
                    rerank=rerank,
                )

        resolve_credential.assert_not_called()
        rerank.assert_not_called()
        self.assertEqual(list(self.output.glob("*.intent.json")), [])

    def test_unknown_origin_is_rejected_before_credential_or_send_intent(self):
        trial = _trial(_raw_dataset("development", "unknown-origin-query"), "development")
        binding = {
            key: value
            for key, value in _BINDING.items()
            if key != "api_key"
        }
        binding["_credential_profile_path"] = str(self.root / "api-pool.json")
        binding["_credential_profile_sha256"] = "a" * 64
        binding.update(
            {
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        )
        with (
            patch(
                "tm_decision_trial._active_decision_binding",
                return_value=binding,
            ),
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as resolve_credential,
        ):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                execute_trial(
                    trial,
                    "f" * 64,
                    self.output,
                    rerank=Mock(),
                )

        resolve_credential.assert_not_called()
        self.assertEqual(list(self.output.glob("*.intent.json")), [])

    def test_validates_human_review_and_rejects_malformed_trials(self):
        raw = _raw_dataset("development", "dev-q-1")
        with self.assertRaisesRegex(TrialInputError, "human-label"):
            validate_trial_input({**raw, "labels_reviewed": False})

        bad = _raw_dataset("development", "dev-q-1")
        bad["records"][0]["cosine_order"] = [["tm-a"], "tm-b"]
        with self.assertRaisesRegex(TrialInputError, "cosine_order"):
            validate_trial_input(bad)

        bad = _raw_dataset("development", "dev-q-1")
        bad["records"][0]["judgments"]["tm-a"]["relevant"] = 1
        with self.assertRaisesRegex(TrialInputError, "boolean"):
            validate_trial_input(bad)

    def test_rejects_trial_inputs_and_output_inside_repository(self):
        project_root = Path(__file__).resolve().parents[1]
        with self.assertRaisesRegex(TrialInputError, "outside the repository"):
            validate_trial_paths(
                project_root / ".not-a-real-trial-input.json",
                self.output,
            )
        input_path = self.root / "empty.json"
        input_path.write_bytes(b"{}")
        with self.assertRaisesRegex(TrialInputError, "outside the repository"):
            validate_trial_paths(
                input_path,
                project_root,
            )

    def test_dry_run_and_cancel_do_not_load_saved_credentials(self):
        input_path = self.root / "trial.json"
        input_path.write_text(
            json.dumps(_raw_dataset("development", "dev-q-1")),
            encoding="utf-8",
        )
        output = io.StringIO()
        with patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("dry run must not load credentials"),
        ) as load_binding, redirect_stdout(output):
            self.assertEqual(
                trial_cli_main([str(input_path), str(self.output)]),
                0,
            )
        load_binding.assert_not_called()
        self.assertNotIn("private Japanese query text", output.getvalue())

        output = io.StringIO()
        with patch("builtins.input", return_value="no"), patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("cancel must not load credentials"),
        ) as load_binding, redirect_stdout(output):
            self.assertEqual(
                trial_cli_main(
                    [
                        str(input_path),
                        str(self.output),
                        "--send",
                    ]
                ),
                130,
            )
        load_binding.assert_not_called()
        self.assertEqual(list(self.output.glob("*.intent.json")), [])
        self.assertIn(
            "these do not add another request",
            output.getvalue(),
        )

    def test_execution_normalizes_saved_grants_before_decision_adapter(self):
        captured_policy = {}
        trial = _trial(_raw_dataset("development", "dev-q-policy"))

        def capture_policy(query, candidates, **kwargs):
            captured_policy.update(kwargs["provider_data_policy"])
            return _promoted_rerank(query, candidates, **kwargs)

        self._execute(trial, "a" * 64, capture_policy)

        self.assertEqual(
            captured_policy,
            {
                "gemini-decision": frozenset(
                    {"source_text", "translation_text"}
                )
            },
        )

    def test_resolution_options_must_be_paired_before_input_access(self):
        invalid_args = (
            [
                "missing.json",
                str(self.output),
                "--resolution",
                "confirmed_not_sent",
            ],
            [
                "missing.json",
                str(self.output),
                "--send",
                "--resolution",
                "record_as_error",
            ],
            [
                "missing.json",
                str(self.output),
                "--resolve-unknown",
                "dev-q-1",
            ],
        )
        for argv in invalid_args:
            with self.subTest(argv=argv):
                with patch(
                    "scripts.run_tm_decision_trial.validate_trial_paths",
                    side_effect=AssertionError(
                        "invalid CLI combinations must fail before file access"
                    ),
                ) as validate_paths, redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as raised:
                        trial_cli_main(argv)
                self.assertEqual(raised.exception.code, 2)
                validate_paths.assert_not_called()

    def test_captures_content_free_records_and_never_persists_input_text(self):
        raw = _raw_dataset("development", "dev-q-1")
        trial = _trial(raw, "development")
        input_digest = "a" * 64
        result_path = self._execute(trial, input_digest, _promoted_rerank)
        result_bytes = result_path.read_bytes()
        result = json.loads(result_bytes)

        self.assertEqual(result["records"][0]["decision_order"], ["tm-b", "tm-a"])
        self.assertEqual(
            result["experiment"]["choice_policy_id"],
            "choice-noul-gated-0.8-0.15-v1",
        )
        self.assertEqual(
            result["experiment"]["score_policy_id"],
            "tm-reusability-score-0-4-v1",
        )
        self.assertEqual(result["records"][0]["choice_status"], "promoted")
        self.assertEqual(result["records"][0]["choice_order"], ["tm-b", "tm-a"])
        self.assertEqual(result["records"][0]["score_status"], "valid")
        self.assertEqual(result["records"][0]["score_order"], ["tm-b", "tm-a"])
        self.assertEqual(
            result["records"][0]["score_values"]["tm-b"]["score"],
            3.0,
        )
        self.assertEqual(result["records"][0]["provider_input_tokens"], 88)
        self.assertEqual(result["schema"], "translatorai.tm-decision-gold.v6")
        self.assertEqual(
            result["records"][0]["provider_cached_input_tokens"],
            41,
        )
        self.assertEqual(result["records"][0]["reported_cost"], None)
        for text in (
            raw["records"][0]["query"],
            raw["records"][0]["candidates"]["tm-a"]["raw"],
            raw["records"][0]["candidates"]["tm-a"]["translated"],
            _BINDING["api_key"],
        ):
            self.assertNotIn(text.encode("utf-8"), result_bytes)
        manifest = next(self.output.glob("*.manifest.json")).read_text(
            encoding="utf-8"
        )
        self.assertNotIn(raw["records"][0]["query"], manifest)
        self.assertEqual(list(self.output.glob("*.intent.json")), [])

    def test_resumes_legacy_checkpoint_and_emits_v6_with_unknown_cached_usage(self):
        trial = _trial(
            _raw_dataset("development", "dev-q-legacy-checkpoint"),
            "development",
        )
        result_path = self._execute(trial, "a" * 64, _promoted_rerank)
        checkpoint_path = next(self.output.glob("*.checkpoint.json"))
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        checkpoint["schema"] = "translatorai.tm-decision-trial-checkpoint.v3"
        checkpoint["record"].pop("provider_cached_input_tokens")
        checkpoint_path.write_text(json.dumps(checkpoint), encoding="utf-8")
        dataset = json.loads(result_path.read_text(encoding="utf-8"))
        dataset["records"][0]["provider_cached_input_tokens"] = None
        result_path.write_text(json.dumps(dataset), encoding="utf-8")

        with patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("completed legacy checkpoint must resume"),
        ):
            resumed_path = execute_trial(
                trial,
                "a" * 64,
                self.output,
                rerank=Mock(side_effect=AssertionError("must not resend")),
            )

        resumed = json.loads(resumed_path.read_text(encoding="utf-8"))
        self.assertEqual(resumed["schema"], "translatorai.tm-decision-gold.v6")
        self.assertIsNone(
            resumed["records"][0]["provider_cached_input_tokens"]
        )

    def test_invalid_cached_token_observation_is_recorded_as_unknown(self):
        trial = _trial(
            _raw_dataset("development", "dev-q-cached-invalid"),
            "development",
        )
        source = trial["records"][0]
        for invalid in (True, 89):
            observations = []
            _promoted_rerank(
                source["query"],
                source["candidates"],
                observation_callback=observations.append,
            )
            observations[0]["provider_cached_input_tokens"] = invalid
            with self.subTest(value=invalid):
                record = _record_from_observation(
                    trial,
                    source,
                    observations[0],
                )
                self.assertIsNone(record["provider_cached_input_tokens"])

    def test_rejects_noul_confidence_mismatch_in_observations_and_checkpoints(self):
        trial = _trial(_raw_dataset("development", "dev-q-contract"), "development")
        source = trial["records"][0]
        observations = []
        _promoted_rerank(
            source["query"],
            source["candidates"],
            observation_callback=observations.append,
        )
        observation = observations[0]
        observation["candidate_scores"][0]["relevance_confidence"] = 0.9
        with self.assertRaisesRegex(TrialStateError, "confidence is inconsistent"):
            _record_from_observation(trial, source, observation)

        _promoted_rerank(
            source["query"],
            source["candidates"],
            observation_callback=observations.append,
        )
        record = _record_from_observation(trial, source, observations[-1])
        record["decision_scores"]["tm-a"]["relevance_confidence"] = 0.9
        with self.assertRaisesRegex(TrialStateError, "Decision confidence"):
            _validate_captured_record(record, "development", "dev-q-contract")

    def test_rejects_noul_probability_outside_api_range_in_trial_state(self):
        trial = _trial(
            _raw_dataset("development", "dev-q-probability-range"),
            "development",
        )
        source = trial["records"][0]
        for probability in (0.0, 1.0):
            observations = []
            _promoted_rerank(
                source["query"],
                source["candidates"],
                observation_callback=observations.append,
            )
            observation = observations[0]
            observation["candidate_scores"][0][
                "relevance_yes_probability"
            ] = probability
            observation["candidate_scores"][0]["relevance_confidence"] = 1.0
            with self.subTest(stage="observation", probability=probability):
                with self.assertRaisesRegex(
                    TrialStateError, "Decision observation scores are invalid"
                ):
                    _record_from_observation(trial, source, observation)

            observations = []
            _promoted_rerank(
                source["query"],
                source["candidates"],
                observation_callback=observations.append,
            )
            record = _record_from_observation(
                trial,
                source,
                observations[0],
            )
            record["decision_scores"]["tm-a"][
                "relevance_yes_probability"
            ] = probability
            record["decision_scores"]["tm-a"]["relevance_confidence"] = 1.0
            with self.subTest(stage="checkpoint", probability=probability):
                with self.assertRaisesRegex(
                    TrialStateError, "Trial checkpoint decision scores are invalid"
                ):
                    _validate_captured_record(
                        record,
                        "development",
                        "dev-q-probability-range",
                    )

    def test_captures_choice_abstention_without_changing_noul_result(self):
        trial = _trial(
            _raw_dataset("development", "dev-q-none"),
            "development",
        )

        result = json.loads(
            self._execute(trial, "a" * 64, _no_usable_rerank).read_text(
                encoding="utf-8"
            )
        )
        record = result["records"][0]
        self.assertEqual(record["decision_order"], ["tm-b", "tm-a"])
        self.assertEqual(record["choice_status"], "no_usable_candidate")
        self.assertEqual(record["choice_order"], [])
        self.assertEqual(record["choice_none_probability"], 0.9)

    def test_prompt_block_is_preserved_as_a_content_free_fallback_status(self):
        trial = _trial(
            _raw_dataset("development", "dev-q-blocked"),
            "development",
        )
        result_path = self._execute(
            trial,
            "b" * 64,
            _prompt_blocked_rerank,
        )
        dataset = json.loads(result_path.read_text(encoding="utf-8"))
        record = dataset["records"][0]

        self.assertEqual(record["decision_status"], "prompt_blocked")
        self.assertIsNone(record["decision_scores"])
        self.assertIsNone(record["decision_order"])
        self.assertEqual(record["choice_status"], "prompt_blocked")
        self.assertEqual(record["score_status"], "prompt_blocked")
        self.assertNotIn(b"prompt details", result_path.read_bytes())

        report = evaluate_dataset(dataset)
        requests = report["splits"]["development"]["requests"]
        self.assertEqual(requests["total_count"], 1)
        self.assertEqual(requests["fallback_query_count"], 1)
        self.assertEqual(requests["status_counts"]["prompt_blocked"], 1)
        self.assertEqual(requests["choice_fallback_query_count"], 1)
        self.assertEqual(requests["choice_status_counts"]["prompt_blocked"], 1)
        self.assertEqual(requests["score_fallback_query_count"], 1)
        self.assertEqual(requests["score_status_counts"]["prompt_blocked"], 1)

    def test_unknown_request_state_blocks_automatic_resend(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")
        attempts = []

        def unknown_request(*_args, **_kwargs):
            attempts.append("sent")
            raise TimeoutError("provider completion unknown")

        with patch(
            "tm_decision_trial._active_decision_binding",
            return_value=dict(_BINDING),
        ):
            with self.assertRaises(TimeoutError):
                execute_trial(trial, "b" * 64, self.output, rerank=unknown_request)

        with patch(
            "tm_decision_trial._active_decision_binding",
            return_value=dict(_BINDING),
        ):
            with self.assertRaisesRegex(TrialStateError, "automatic resend"):
                execute_trial(
                    trial,
                    "b" * 64,
                    self.output,
                    rerank=_promoted_rerank,
                )
        self.assertEqual(attempts, ["sent"])

    def test_unknown_request_can_be_finalized_as_error_without_retry(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")

        def unknown_request(*_args, **_kwargs):
            raise TimeoutError("provider completion unknown")

        with patch(
            "tm_decision_trial._active_decision_binding",
            return_value=dict(_BINDING),
        ):
            with self.assertRaises(TimeoutError):
                execute_trial(trial, "2" * 64, self.output, rerank=unknown_request)
        resolution = resolve_unknown_request(
            trial,
            "2" * 64,
            self.output,
            "dev-q-1",
            "record_as_error",
        )
        self.assertEqual(resolution, "recorded_as_request_error")
        result = json.loads(
            (self.output / "tm-decision-gold-v6.json").read_text(encoding="utf-8")
        )
        self.assertEqual(result["records"][0]["decision_status"], "request_error")
        with patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("resolved error must not retry"),
        ):
            execute_trial(
                trial,
                "2" * 64,
                self.output,
                rerank=_promoted_rerank,
            )

    def test_retry_requires_explicit_confirmation_that_request_was_not_sent(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")

        def unknown_request(*_args, **_kwargs):
            raise TimeoutError("provider completion unknown")

        with patch(
            "tm_decision_trial._active_decision_binding",
            return_value=dict(_BINDING),
        ):
            with self.assertRaises(TimeoutError):
                execute_trial(trial, "3" * 64, self.output, rerank=unknown_request)
        resolution = resolve_unknown_request(
            trial,
            "3" * 64,
            self.output,
            "dev-q-1",
            "confirmed_not_sent",
        )
        self.assertEqual(resolution, "retry_allowed_after_confirmation")
        self._execute(trial, "3" * 64, _promoted_rerank)

    def test_freezes_development_then_seals_and_captures_held_out_once(self):
        development_raw = _raw_dataset("development", "dev-q-1")
        development = _trial(development_raw, "development")
        development_result_path = self._execute(
            development,
            "c" * 64,
            _promoted_rerank,
        )
        freeze_development(development, "c" * 64, self.output)

        development_dataset = json.loads(
            development_result_path.read_text(encoding="utf-8")
        )
        development_report = evaluate_dataset(development_dataset)
        self.assertEqual(
            set(development_report["splits"]),
            {"development"},
        )

        held_out_raw = _raw_dataset("held_out", "test-q-1")
        held_out = _trial(held_out_raw, "held_out")
        result_path = self._execute(held_out, "d" * 64, _uncertain_rerank)
        dataset = json.loads(result_path.read_text(encoding="utf-8"))
        report = evaluate_dataset(dataset)
        self.assertEqual(
            set(report["splits"]),
            {"development"},
        )
        self.assertEqual(
            set(evaluate_dataset(dataset, split="held_out")["splits"]),
            {"held_out"},
        )

        def should_not_rerank(*_args, **_kwargs):
            raise AssertionError("completed split must not resend")

        with patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("completed split must not read credentials"),
        ):
            result_again = execute_trial(
                held_out,
                "d" * 64,
                self.output,
                rerank=should_not_rerank,
            )
        self.assertEqual(result_again.read_bytes(), result_path.read_bytes())

    def test_held_out_requires_freeze_and_rejects_changed_sealed_input(self):
        held_out = _trial(_raw_dataset("held_out", "test-q-1"), "held_out")
        with patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("profile must not be read before freeze"),
        ):
            with self.assertRaisesRegex(TrialStateError, "Development must be frozen"):
                execute_trial(
                    held_out,
                    "e" * 64,
                    self.output,
                    rerank=_uncertain_rerank,
                )

        development = _trial(
            _raw_dataset("development", "dev-q-1"),
            "development",
        )
        self._execute(development, "f" * 64, _promoted_rerank)
        freeze_development(development, "f" * 64, self.output)
        self._execute(held_out, "e" * 64, _uncertain_rerank)

        changed_raw = _raw_dataset("held_out", "test-q-1")
        changed_raw["records"][0]["query"] = "changed held out input"
        changed = _trial(changed_raw, "held_out")
        with patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("changed data must fail before profile access"),
        ):
            with self.assertRaisesRegex(
                TrialStateError,
                "sealed confirmation set",
            ):
                execute_trial(
                    changed,
                    "1" * 64,
                    self.output,
                    rerank=_uncertain_rerank,
                )

    def test_trial_lock_rejects_a_second_process_lock(self):
        path = self.output / "lock"
        with TrialRunLock(path):
            with self.assertRaises(TrialStateError):
                with TrialRunLock(path):
                    pass

    def test_malformed_checkpoint_identity_fails_closed(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")
        checkpoint_path = self.output / _checkpoint_name(
            "d1-trial-2026",
            "development",
            "dev-q-1",
        )
        checkpoint_path.write_text(
            json.dumps(
                {
                    "schema": "translatorai.tm-decision-trial-checkpoint.v1",
                    "dataset_id": "d1-trial-2026",
                    "split": [],
                    "query_id": "dev-q-1",
                    "input_sha256": [],
                    "record": {},
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(TrialStateError, "identity"):
            self._execute(trial, "9" * 64, _promoted_rerank)

    def test_malformed_intent_identity_fails_closed(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")
        intent_path = self.output / _intent_name(
            "d1-trial-2026",
            "development",
            "dev-q-1",
        )
        intent_path.write_text(
            json.dumps(
                {
                    "schema": "translatorai.tm-decision-trial-checkpoint.v1",
                    "dataset_id": "d1-trial-2026",
                    "split": [],
                    "query_id": "dev-q-1",
                    "input_sha256": [],
                    "status": "sent_unknown",
                    "created_at_utc": "2026-11-25T00:00:00+00:00",
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(TrialStateError, "intent identity"):
            self._execute(trial, "7" * 64, _promoted_rerank)

    def test_existing_unowned_result_is_preserved_before_profile_access(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")
        target = self.output / "tm-decision-gold-v6.json"
        original = b'"user-owned result"\n'
        target.write_bytes(original)
        with patch(
            "tm_decision_trial._active_decision_binding",
            side_effect=AssertionError("conflicting output must fail before profile"),
        ) as load_binding:
            with self.assertRaisesRegex(
                TrialStateError,
                "not owned by this capture run",
            ):
                execute_trial(
                    trial,
                    "6" * 64,
                    self.output,
                    rerank=_promoted_rerank,
                )
        load_binding.assert_not_called()
        self.assertEqual(target.read_bytes(), original)

    def test_legacy_v5_dataset_is_preserved_when_v6_is_written(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")
        legacy_target = self.output / "tm-decision-gold-v5.json"
        original = b'{"schema":"translatorai.tm-decision-gold.v5"}\n'
        legacy_target.write_bytes(original)

        result_path = self._execute(trial, "5" * 64, _promoted_rerank)

        self.assertEqual(result_path.name, "tm-decision-gold-v6.json")
        self.assertTrue(result_path.is_file())
        self.assertEqual(legacy_target.read_bytes(), original)

    def test_failed_development_freeze_does_not_leave_a_freeze_marker(self):
        trial = _trial(_raw_dataset("development", "dev-q-1"), "development")
        self._execute(trial, "8" * 64, _promoted_rerank)
        marker = self.output / (
            f".d1-trial-v5-{_artifact_id('d1-trial-2026')}.development-freeze.json"
        )

        with patch(
            "tm_decision_trial._write_manifest",
            side_effect=OSError("synthetic manifest failure"),
        ):
            with self.assertRaisesRegex(OSError, "manifest failure"):
                freeze_development(trial, "8" * 64, self.output)

        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
