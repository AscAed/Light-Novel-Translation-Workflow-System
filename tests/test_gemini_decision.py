import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from gemini_decision import (
    _TM_REUSABILITY_SCORE_CRITERIA,
    audit_translation_candidate_risk,
    rerank_translation_memory,
    translation_risk_input_char_count,
    _create_client,
)


_ORIGIN = {
    "model_origin_class": "overseas",
    "model_producer": "Synthetic Google",
    "model_origin_evidence": "synthetic test fixture",
    "model_origin_verified_at": "2026-11-25",
}
_CONFIG = {
    "provider": "gemini-decision",
    "protocol": "google-decisions",
    "model": "gemini-decision-1",
    "google_data_tier": "paid",
    **_ORIGIN,
}
_CANDIDATES = [
    {"raw": "source one", "translated": "translation one"},
    {"raw": "source two", "translated": "translation two"},
]


class GeminiDecisionTests(unittest.TestCase):
    def setUp(self):
        self.environment = {
            "TRANSLATORAI_DECISION_CONFIG": json.dumps(_CONFIG),
            "TRANSLATORAI_DECISION_KEY": "synthetic-decision-key",
            "MOCK_SERVER_PORT": "",
            "PROVIDER_DATA_POLICY": json.dumps(
                {
                    "gemini-decision": [
                        "source_text",
                        "translation_text",
                    ]
                }
            ),
            "NO_PROXY": "127.0.0.1,localhost",
            "no_proxy": "127.0.0.1,localhost",
        }

    def test_sdk_client_uses_v1beta_timeout_and_disables_retries(self):
        fake_client = MagicMock()
        with patch("google.genai.Client", return_value=fake_client) as client_factory:
            self.assertIs(_create_client("synthetic-key", 3.5), fake_client)

        options = client_factory.call_args.kwargs["http_options"]
        self.assertEqual(options.api_version, "v1beta")
        self.assertEqual(options.timeout, 3500)
        self.assertEqual(options.retry_options.attempts, 1)

    def test_multiple_candidate_questions_share_one_sdk_request(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(
                    {
                        "path": self.path,
                        "key": self.headers.get("x-goog-api-key"),
                        "body": body,
                    }
                )
                answers = {
                    "candidate_0_relevance": {
                        "type": "noul",
                        "noul": 0.95,
                        "confidence": 0.95,
                    },
                    "candidate_0_fidelity": {
                        "type": "noul",
                        "noul": 0.06,
                        "confidence": 0.94,
                    },
                    "candidate_1_relevance": {
                        "type": "noul",
                        "noul": 0.92,
                        "confidence": 0.92,
                    },
                    "candidate_1_fidelity": {
                        "type": "noul",
                        "noul": 0.9,
                        "confidence": 0.9,
                    },
                    "best_candidate": {
                        "type": "choice",
                        "choice": "candidate_1",
                        "probabilities": {
                            "candidate_0": 0.05,
                            "candidate_1": 0.9,
                            "none_usable": 0.05,
                        },
                        "confidence": 0.9,
                    },
                }
                for candidate_id, score, probabilities in (
                    (
                        "candidate_0",
                        1.2,
                        {"0": 0.0, "1": 0.8, "2": 0.2, "3": 0.0, "4": 0.0},
                    ),
                    (
                        "candidate_1",
                        3.0,
                        {"0": 0.0, "1": 0.0, "2": 0.1, "3": 0.8, "4": 0.1},
                    ),
                ):
                    answers[f"{candidate_id}_reusability_score"] = {
                        "type": "score",
                        "score": score,
                        "probabilities": probabilities,
                        "confidence": (
                            0.63 if candidate_id == "candidate_0" else 0.57
                        ),
                        "legend": {
                            str(index): description
                            for index, description in enumerate(
                                _TM_REUSABILITY_SCORE_CRITERIA
                            )
                        },
                    }
                payload = json.dumps(
                    {
                        "answers": answers,
                        "usage": {"total_input_tokens": 61},
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_address[1]}"
        from google import genai
        from google.genai import types

        def create_loopback_client(api_key, timeout):
            return genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version="v1beta",
                    timeout=int(timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )

        try:
            observations = []
            with patch.dict(os.environ, self.environment), patch(
                "gemini_decision._create_client",
                side_effect=create_loopback_client,
            ):
                order = rerank_translation_memory(
                    "query text",
                    _CANDIDATES,
                    provider_data_policy={
                        "gemini-decision": {
                            "source_text",
                            "translation_text",
                        }
                    },
                    api_timeout=2,
                    observation_callback=observations.append,
                    include_choice_experiment=True,
                    include_score_experiment=True,
                )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(order, [1, 0])
        self.assertEqual(len(requests), 1)
        self.assertEqual(observations[0]["provider_input_tokens"], 61)
        self.assertEqual(
            observations[0]["score_experiment"],
            {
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
            },
        )
        request = requests[0]
        self.assertEqual(request["path"], "/v1beta/decisions")
        self.assertEqual(request["key"], "synthetic-decision-key")
        self.assertEqual(request["body"]["model"], "gemini-decision-1")
        self.assertEqual(
            set(request["body"]["questions"]),
            {
                "candidate_0_relevance",
                "candidate_0_fidelity",
                "candidate_1_relevance",
                "candidate_1_fidelity",
                "best_candidate",
                "candidate_0_reusability_score",
                "candidate_1_reusability_score",
            },
        )
        self.assertEqual(
            request["body"]["questions"]["candidate_0_relevance"]["criteria"].keys(),
            {"true_description", "false_description"},
        )
        self.assertEqual(
            request["body"]["questions"]["candidate_0_relevance"]["type"],
            "noul",
        )
        self.assertEqual(
            request["body"]["questions"]["candidate_0_reusability_score"][
                "criteria"
            ],
            list(_TM_REUSABILITY_SCORE_CRITERIA),
        )
        self.assertEqual(
            request["body"]["questions"]["candidate_0_reusability_score"]["type"],
            "score",
        )
        self.assertEqual(observations[0]["choice_experiment"]["status"], "promoted")
        shared_input = json.loads(request["body"]["input"])
        self.assertEqual(shared_input["query"], "query text")
        self.assertEqual(
            [candidate["id"] for candidate in shared_input["candidates"]],
            ["candidate_0", "candidate_1"],
        )

    def test_decision_api_429_is_not_retried(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                return

            def do_POST(self):
                requests.append(self.path)
                payload = b'{"error":{"message":"synthetic rate limit"}}'
                self.send_response(429)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_address[1]}"
        from google import genai
        from google.genai import types

        def create_loopback_client(api_key, timeout):
            return genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version="v1beta",
                    timeout=int(timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )

        try:
            with patch.dict(os.environ, self.environment), patch(
                "gemini_decision._create_client",
                side_effect=create_loopback_client,
            ):
                with self.assertRaises(Exception):
                    rerank_translation_memory(
                        "query text",
                        _CANDIDATES,
                        provider_data_policy={
                            "gemini-decision": {
                                "source_text",
                                "translation_text",
                            }
                        },
                        api_timeout=2,
                    )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(requests, ["/v1beta/decisions"])

    def test_decision_api_content_block_error_is_observed_without_details(self):
        requests = []
        error_body = json.dumps(
            {
                "error": {
                    "code": "content_blocked",
                    "message": "private provider detail",
                }
            }
        ).encode("utf-8")

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                return

            def do_POST(self):
                requests.append(self.path)
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(error_body)))
                self.end_headers()
                self.wfile.write(error_body)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_address[1]}"
        from google import genai
        from google.genai import types
        from google.genai._interactions import BadRequestError

        def create_loopback_client(api_key, timeout):
            return genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version="v1beta",
                    timeout=int(timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )

        try:
            observations = []
            with patch.dict(os.environ, self.environment), patch(
                "gemini_decision._create_client",
                side_effect=create_loopback_client,
            ), self.assertRaises(BadRequestError):
                rerank_translation_memory(
                    "query text",
                    _CANDIDATES,
                    provider_data_policy={
                        "gemini-decision": {
                            "source_text",
                            "translation_text",
                        }
                    },
                    api_timeout=2,
                    observation_callback=observations.append,
                    include_choice_experiment=True,
                    include_score_experiment=True,
                )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(requests, ["/v1beta/decisions"])
        self.assertEqual(len(observations), 1)
        observation = observations[0]
        self.assertEqual(observation["decision_status"], "prompt_blocked")
        self.assertEqual(
            observation["choice_experiment"]["status"],
            "prompt_blocked",
        )
        self.assertEqual(
            observation["score_experiment"]["status"],
            "prompt_blocked",
        )
        serialized = json.dumps(observation)
        self.assertNotIn("content_blocked", serialized)
        self.assertNotIn("private provider detail", serialized)
        self.assertNotIn("query text", serialized)

    def test_data_origin_and_grant_are_required_before_key_or_client(self):
        cases = (
            (
                {
                    **_CONFIG,
                    "model_origin_class": "unknown",
                    "model_producer": "",
                    "model_origin_evidence": "",
                    "model_origin_verified_at": "",
                },
                {
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
            ),
            (
                _CONFIG,
                {"gemini-decision": {"source_text"}},
            ),
        )
        for config, policy in cases:
            environment = {
                key: value
                for key, value in self.environment.items()
                if key != "TRANSLATORAI_DECISION_KEY"
            }
            environment["TRANSLATORAI_DECISION_CONFIG"] = json.dumps(config)
            with self.subTest(origin=config["model_origin_class"], policy=policy):
                with (
                    patch.dict(os.environ, environment, clear=True),
                    patch(
                        "api_pool_runtime.get_runtime_profile_credential"
                    ) as get_key,
                    patch("gemini_decision._create_client") as create_client,
                ):
                    with self.assertRaises(PermissionError):
                        rerank_translation_memory(
                            "query text",
                            _CANDIDATES,
                            provider_data_policy=policy,
                            api_timeout=2,
                        )

                get_key.assert_not_called()
                create_client.assert_not_called()

    def test_translation_shadow_grant_is_required_before_key_or_intent(self):
        environment = {
            key: value
            for key, value in self.environment.items()
            if key != "TRANSLATORAI_DECISION_KEY"
        }
        intent_callback = MagicMock(return_value=None)
        with (
            patch.dict(os.environ, environment, clear=True),
            patch("api_pool_runtime.get_runtime_profile_credential") as get_key,
            patch("gemini_decision._create_client") as create_client,
        ):
            with self.assertRaises(PermissionError):
                audit_translation_candidate_risk(
                    "source text",
                    "translation text",
                    provider_data_policy={
                        "gemini-decision": {"source_text"}
                    },
                    api_timeout=2,
                    request_intent_callback=intent_callback,
                )

        get_key.assert_not_called()
        create_client.assert_not_called()
        intent_callback.assert_not_called()

    def test_translation_shadow_unknown_origin_is_rejected_before_key_or_intent(self):
        environment = {
            key: value
            for key, value in self.environment.items()
            if key != "TRANSLATORAI_DECISION_KEY"
        }
        unknown_origin_config = {
            **_CONFIG,
            "model_origin_class": "unknown",
            "model_producer": "",
            "model_origin_evidence": "",
            "model_origin_verified_at": "",
        }
        environment["TRANSLATORAI_DECISION_CONFIG"] = json.dumps(
            unknown_origin_config
        )
        intent_callback = MagicMock(return_value=None)
        with (
            patch.dict(os.environ, environment, clear=True),
            patch("api_pool_runtime.get_runtime_profile_credential") as get_key,
            patch("gemini_decision._create_client") as create_client,
        ):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                audit_translation_candidate_risk(
                    "source text",
                    "translation text",
                    provider_data_policy={
                        "gemini-decision": {
                            "source_text",
                            "translation_text",
                        }
                    },
                    api_timeout=2,
                    request_intent_callback=intent_callback,
                )

        get_key.assert_not_called()
        create_client.assert_not_called()
        intent_callback.assert_not_called()

    def test_translation_shadow_uses_one_request_for_three_closed_questions(self):
        answers = {
            "semantic_distortion": SimpleNamespace(
                type="noul", noul=0.1, confidence=0.9
            ),
            "material_omission": SimpleNamespace(
                type="noul", noul=0.25, confidence=0.75
            ),
            "unsupported_addition": SimpleNamespace(
                type="noul", noul=0.05, confidence=0.95
            ),
        }
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(
            answers=answers,
            usage=SimpleNamespace(total_input_tokens=37),
        )
        callback = MagicMock(return_value=None)

        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            result = audit_translation_candidate_risk(
                "synthetic source",
                "synthetic translation",
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                request_intent_callback=callback,
            )

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["request_count"], 1)
        self.assertEqual(result["provider_input_tokens"], 37)
        self.assertEqual(
            set(result["risk_checks"]),
            {
                "semantic_distortion",
                "material_omission",
                "unsupported_addition",
            },
        )
        request = client.decisions.create.call_args.kwargs
        self.assertEqual(request["model"], "gemini-decision-1")
        self.assertEqual(len(request["questions"]), 3)
        self.assertEqual(
            {item["type"] for item in request["questions"].values()},
            {"noul"},
        )
        self.assertEqual(
            [call.args[0] for call in callback.call_args_list],
            ["lookup", "prepare", "complete"],
        )
        self.assertTrue(
            all(
                call.args[1]["policy_id"]
                == "translation-risk-signals-v1"
                for call in callback.call_args_list
            )
        )

    def test_translation_shadow_lookup_reuses_result_without_client_or_key(self):
        cached = None

        def callback(action, event):
            nonlocal cached
            if action == "lookup":
                cached = {
                    "request_sha256": event["request_sha256"],
                    "policy_id": event["policy_id"],
                    "input_sha256": event["input_sha256"],
                    "request_count": 1,
                    "status": "request_error",
                    "risk_checks": None,
                    "latency_ms": 4,
                    "provider_input_tokens": None,
                }
                return cached
            self.fail(f"Unexpected callback action: {action}")

        config_only = {
            "TRANSLATORAI_DECISION_CONFIG": self.environment[
                "TRANSLATORAI_DECISION_CONFIG"
            ],
        }
        with patch.dict(os.environ, config_only, clear=True), patch(
            "gemini_decision._create_client"
        ) as create_client:
            result = audit_translation_candidate_risk(
                "synthetic source",
                "synthetic translation",
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                request_intent_callback=callback,
            )

        self.assertEqual(result, cached)
        create_client.assert_not_called()

    def test_translation_shadow_request_error_is_redacted_and_durable(self):
        client = MagicMock()
        client.decisions.create.side_effect = RuntimeError(
            "synthetic private provider detail"
        )
        callback = MagicMock(return_value=None)
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            result = audit_translation_candidate_risk(
                "synthetic source",
                "synthetic translation",
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                request_intent_callback=callback,
            )

        self.assertEqual(result["status"], "request_error")
        self.assertEqual(result["request_count"], 1)
        self.assertNotIn("synthetic private provider detail", repr(result))
        self.assertEqual(
            callback.call_args_list[-1].args[0],
            "complete",
        )
        self.assertNotIn(
            "synthetic private provider detail",
            repr(callback.call_args_list[-1].args[1]),
        )
        client.close.assert_called_once()

    def test_translation_shadow_input_limit_is_serialized_and_no_truncation(self):
        self.assertEqual(
            translation_risk_input_char_count("a", "b"),
            len('{"source_text":"a","translation":"b"}'),
        )
        with self.assertRaisesRegex(ValueError, "no text was truncated or sent"):
            translation_risk_input_char_count("a" * 12000, "b" * 12000)

        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client"
        ) as create_client:
            with self.assertRaises(PermissionError):
                rerank_translation_memory(
                    "query text",
                    _CANDIDATES,
                    provider_data_policy={"gemini-decision": {"source_text"}},
                    api_timeout=2,
                )
        create_client.assert_not_called()

    def test_unknown_google_data_tier_blocks_request_before_client_creation(self):
        config = {**_CONFIG}
        config.pop("google_data_tier")
        with patch.dict(
            os.environ,
            {
                **self.environment,
                "TRANSLATORAI_DECISION_CONFIG": json.dumps(config),
            },
        ), patch("gemini_decision._create_client") as create_client:
            with self.assertRaisesRegex(RuntimeError, "data tier is unknown"):
                rerank_translation_memory(
                    "query text",
                    _CANDIDATES,
                    provider_data_policy={
                        "gemini-decision": {
                            "source_text",
                            "translation_text",
                        }
                    },
                    api_timeout=2,
                )
        create_client.assert_not_called()

    def test_low_confidence_and_oversized_input_keep_cosine_order(self):
        response = SimpleNamespace(
            answers={
                "candidate_0_relevance": SimpleNamespace(
                    type="noul",
                    noul=0.55,
                    confidence=0.55,
                ),
                "candidate_0_fidelity": SimpleNamespace(
                    type="noul",
                    noul=0.9,
                    confidence=0.9,
                ),
                "candidate_1_relevance": SimpleNamespace(
                    type="noul",
                    noul=0.45,
                    confidence=0.55,
                ),
                "candidate_1_fidelity": SimpleNamespace(
                    type="noul",
                    noul=0.9,
                    confidence=0.9,
                ),
            }
        )
        client = MagicMock()
        client.decisions.create.return_value = response
        policy = {
            "gemini-decision": {"source_text", "translation_text"}
        }
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client", return_value=client
        ):
            self.assertIsNone(
                rerank_translation_memory(
                    "query text",
                    _CANDIDATES,
                    provider_data_policy=policy,
                    api_timeout=2,
                )
            )
            self.assertIsNone(
                rerank_translation_memory(
                    "x" * 24001,
                    _CANDIDATES,
                    provider_data_policy=policy,
                    api_timeout=2,
                )
            )
        client.decisions.create.assert_called_once()

    def test_noul_confidence_must_match_most_likely_outcome_probability(self):
        response = SimpleNamespace(
            answers={
                "candidate_0_relevance": SimpleNamespace(
                    type="noul", noul=0.6, confidence=0.6
                ),
                "candidate_0_fidelity": SimpleNamespace(
                    type="noul", noul=0.7, confidence=0.7
                ),
                "candidate_1_relevance": SimpleNamespace(
                    type="noul", noul=0.92, confidence=0.95
                ),
                "candidate_1_fidelity": SimpleNamespace(
                    type="noul", noul=0.94, confidence=0.94
                ),
            }
        )
        client = MagicMock()
        client.decisions.create.return_value = response
        observations = []
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            result = rerank_translation_memory(
                "query text",
                _CANDIDATES,
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                observation_callback=observations.append,
            )

        self.assertIsNone(result)
        self.assertEqual(observations[0]["decision_status"], "invalid_response")
        self.assertIsNone(observations[0]["candidate_scores"])

    def test_noul_probability_must_match_the_api_range(self):
        answers = {
            "candidate_0_relevance": SimpleNamespace(
                type="noul", noul=0.9, confidence=0.9
            ),
            "candidate_0_fidelity": SimpleNamespace(
                type="noul", noul=0.9, confidence=0.9
            ),
            "candidate_1_relevance": SimpleNamespace(
                type="noul", noul=0.85, confidence=0.85
            ),
            "candidate_1_fidelity": SimpleNamespace(
                type="noul", noul=0.9, confidence=0.9
            ),
        }
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(answers=answers)
        observations = []
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            for probability in (0.0, 1.0):
                answers["candidate_0_relevance"] = SimpleNamespace(
                    type="noul",
                    noul=probability,
                    confidence=1.0,
                )
                result = rerank_translation_memory(
                    "query text",
                    _CANDIDATES,
                    provider_data_policy={
                        "gemini-decision": {
                            "source_text",
                            "translation_text",
                        }
                    },
                    api_timeout=2,
                    observation_callback=observations.append,
                )
                self.assertIsNone(result)

        self.assertEqual(
            [item["decision_status"] for item in observations],
            ["invalid_response", "invalid_response"],
        )
        self.assertTrue(
            all(item["candidate_scores"] is None for item in observations)
        )

    def test_choice_experiment_is_opt_in_and_keeps_noul_result_unchanged(self):
        answers = {
            "candidate_0_relevance": SimpleNamespace(
                type="noul", noul=0.6, confidence=0.6
            ),
            "candidate_0_fidelity": SimpleNamespace(
                type="noul", noul=0.65, confidence=0.65
            ),
            "candidate_1_relevance": SimpleNamespace(
                type="noul", noul=0.92, confidence=0.92
            ),
            "candidate_1_fidelity": SimpleNamespace(
                type="noul", noul=0.94, confidence=0.94
            ),
            "best_candidate": SimpleNamespace(
                type="choice",
                choice="candidate_1",
                probabilities={
                    "candidate_0": 0.04,
                    "candidate_1": 0.92,
                    "none_usable": 0.04,
                },
                confidence=0.92,
            ),
        }
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(answers=answers)
        observations = []
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            result = rerank_translation_memory(
                "query text",
                _CANDIDATES,
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                observation_callback=observations.append,
                include_choice_experiment=True,
            )

        self.assertEqual(result, [1, 0])
        request_questions = client.decisions.create.call_args.kwargs["questions"]
        self.assertEqual(request_questions["best_candidate"]["type"], "choice")
        self.assertEqual(
            set(request_questions["best_candidate"]["criteria"]),
            {"candidate_0", "candidate_1", "none_usable"},
        )
        self.assertEqual(
            observations[0]["choice_experiment"],
            {
                "status": "promoted",
                "order": [1, 0],
                "probabilities": [0.04, 0.92],
                "none_probability": 0.04,
                "confidence": 0.92,
            },
        )

    def test_choice_experiment_round_trips_through_genai_sdk_loopback(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(body)
                answers = {
                    "candidate_0_relevance": {
                        "type": "noul",
                        "noul": 0.6,
                        "confidence": 0.6,
                    },
                    "candidate_0_fidelity": {
                        "type": "noul",
                        "noul": 0.65,
                        "confidence": 0.65,
                    },
                    "candidate_1_relevance": {
                        "type": "noul",
                        "noul": 0.92,
                        "confidence": 0.92,
                    },
                    "candidate_1_fidelity": {
                        "type": "noul",
                        "noul": 0.94,
                        "confidence": 0.94,
                    },
                    "best_candidate": {
                        "type": "choice",
                        "choice": "candidate_1",
                        "probabilities": {
                            "candidate_0": 0.04,
                            "candidate_1": 0.92,
                            "none_usable": 0.04,
                        },
                        "confidence": 0.92,
                    },
                }
                payload = json.dumps({"answers": answers}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_address[1]}"
        from google import genai
        from google.genai import types

        def create_loopback_client(api_key, timeout):
            return genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version="v1beta",
                    timeout=int(timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )

        try:
            observations = []
            with patch.dict(os.environ, self.environment), patch(
                "gemini_decision._create_client",
                side_effect=create_loopback_client,
            ):
                result = rerank_translation_memory(
                    "query text",
                    _CANDIDATES,
                    provider_data_policy={
                        "gemini-decision": {
                            "source_text",
                            "translation_text",
                        }
                    },
                    api_timeout=2,
                    observation_callback=observations.append,
                    include_choice_experiment=True,
                )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(result, [1, 0])
        self.assertEqual(len(requests), 1)
        self.assertEqual(
            requests[0]["questions"]["best_candidate"]["type"],
            "choice",
        )
        self.assertEqual(
            observations[0]["choice_experiment"]["status"],
            "promoted",
        )
        self.assertEqual(
            observations[0]["choice_experiment"]["probabilities"],
            [0.04, 0.92],
        )

    def test_missing_choice_keeps_valid_noul_result_and_records_invalid_trial(self):
        answers = {
            "candidate_0_relevance": SimpleNamespace(
                type="noul", noul=0.6, confidence=0.6
            ),
            "candidate_0_fidelity": SimpleNamespace(
                type="noul", noul=0.65, confidence=0.65
            ),
            "candidate_1_relevance": SimpleNamespace(
                type="noul", noul=0.92, confidence=0.92
            ),
            "candidate_1_fidelity": SimpleNamespace(
                type="noul", noul=0.94, confidence=0.94
            ),
        }
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(answers=answers)
        observations = []
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            result = rerank_translation_memory(
                "query text",
                _CANDIDATES,
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                observation_callback=observations.append,
                include_choice_experiment=True,
            )

        self.assertEqual(result, [1, 0])
        self.assertEqual(observations[0]["decision_status"], "promoted")
        self.assertEqual(
            observations[0]["choice_experiment"]["status"],
            "invalid_response",
        )
        self.assertIsNone(
            observations[0]["choice_experiment"]["probabilities"]
        )

    def test_choice_abstention_requires_frozen_probability_and_confidence(self):
        answers = {
            "candidate_0_relevance": SimpleNamespace(
                type="noul", noul=0.6, confidence=0.6
            ),
            "candidate_0_fidelity": SimpleNamespace(
                type="noul", noul=0.65, confidence=0.65
            ),
            "candidate_1_relevance": SimpleNamespace(
                type="noul", noul=0.92, confidence=0.92
            ),
            "candidate_1_fidelity": SimpleNamespace(
                type="noul", noul=0.94, confidence=0.94
            ),
            "best_candidate": SimpleNamespace(
                type="choice",
                choice="none_usable",
                probabilities={
                    "candidate_0": 0.04,
                    "candidate_1": 0.05,
                    "none_usable": 0.91,
                },
                confidence=0.91,
            ),
        }
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(answers=answers)
        observations = []
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            rerank_translation_memory(
                "query text",
                _CANDIDATES,
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                observation_callback=observations.append,
                include_choice_experiment=True,
            )

        self.assertEqual(
            observations[0]["choice_experiment"]["status"],
            "no_usable_candidate",
        )
        self.assertEqual(observations[0]["choice_experiment"]["order"], [])

        answers["best_candidate"] = SimpleNamespace(
            type="choice",
            choice="none_usable",
            probabilities={
                "candidate_0": 0.15,
                "candidate_1": 0.25,
                "none_usable": 0.6,
            },
            confidence=0.6,
        )
        client.decisions.create.reset_mock()
        observations.clear()
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            rerank_translation_memory(
                "query text",
                _CANDIDATES,
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                observation_callback=observations.append,
                include_choice_experiment=True,
            )

        self.assertEqual(
            observations[0]["choice_experiment"]["status"],
            "uncertain",
        )
        self.assertEqual(
            observations[0]["choice_experiment"]["probabilities"],
            [0.15, 0.25],
        )

        answers["best_candidate"] = SimpleNamespace(
            type="choice",
            choice="candidate_1",
            probabilities={
                "candidate_0": 0.45,
                "candidate_1": 0.45,
                "none_usable": 0.1,
            },
            confidence=0.45,
        )
        client.decisions.create.reset_mock()
        observations.clear()
        with patch.dict(os.environ, self.environment), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            rerank_translation_memory(
                "query text",
                _CANDIDATES,
                provider_data_policy={
                    "gemini-decision": {
                        "source_text",
                        "translation_text",
                    }
                },
                api_timeout=2,
                observation_callback=observations.append,
                include_choice_experiment=True,
            )

        self.assertEqual(
            observations[0]["choice_experiment"]["status"],
            "uncertain",
        )
        self.assertEqual(
            observations[0]["choice_experiment"]["probabilities"],
            [0.45, 0.45],
        )


if __name__ == "__main__":
    unittest.main()
