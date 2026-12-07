import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx2
from google.genai import _interactions
from google.genai.errors import ClientError

from gemini_decision import (
    _TM_REUSABILITY_SCORE_CRITERIA,
    rerank_translation_memory,
)


_CONFIG = {
    "provider": "gemini-decision",
    "protocol": "google-decisions",
    "model": "gemini-decision-1",
    "google_data_tier": "paid",
    "model_origin_class": "overseas",
    "model_producer": "Synthetic Google",
    "model_origin_evidence": "synthetic test fixture",
    "model_origin_verified_at": "2026-11-25",
}
_ENVIRONMENT = {
    "TRANSLATORAI_DECISION_CONFIG": json.dumps(_CONFIG),
    "TRANSLATORAI_DECISION_KEY": "synthetic-key",
    "PROVIDER_DATA_POLICY": json.dumps(
        {
            "gemini-decision": [
                "source_text",
                "translation_text",
            ]
        }
    ),
}
_CANDIDATES = [
    {"raw": "source sentinel alpha", "translated": "translation sentinel alpha"},
    {"raw": "source sentinel beta", "translated": "translation sentinel beta"},
]


def _answers(first_scores=None, second_scores=None):
    first_scores = first_scores or (0.6, 0.6, 0.7, 0.7)
    second_scores = second_scores or (0.9, 0.9, 0.92, 0.92)
    result = {}
    for index, scores in enumerate((first_scores, second_scores)):
        for dimension, probability, confidence in zip(
            ("relevance", "fidelity"),
            scores[::2],
            scores[1::2],
        ):
            result[f"candidate_{index}_{dimension}"] = SimpleNamespace(
                type="noul",
                noul=probability,
                confidence=confidence,
            )
    return result


class GeminiDecisionObservationTests(unittest.TestCase):
    def _run(
        self,
        client,
        callback,
        query="query sentinel text",
        *,
        request_intent_callback=None,
        include_choice_experiment=False,
        include_score_experiment=False,
    ):
        return rerank_translation_memory(
            query,
            _CANDIDATES,
            provider_data_policy={
                "gemini-decision": {
                    "source_text",
                    "translation_text",
                }
            },
            api_timeout=2,
            observation_callback=callback,
            request_intent_callback=request_intent_callback,
            include_choice_experiment=include_choice_experiment,
            include_score_experiment=include_score_experiment,
        )

    def _client(self, answers, usage=None):
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(
            answers=answers,
            usage=(
                SimpleNamespace(
                    total_input_tokens=64,
                    total_cached_tokens=7,
                )
                if usage is None
                else usage
            ),
        )
        return client

    def test_promotion_observation_is_numeric_and_contains_no_input_text(self):
        client = self._client(_answers())
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=client,
        ), patch(
            "gemini_decision.time.perf_counter",
            side_effect=(10.0, 10.025),
        ):
            order = self._run(client, observations.append)

        self.assertEqual(order, [1, 0])
        self.assertEqual(len(observations), 1)
        observation = observations[0]
        self.assertEqual(observation["request_count"], 1)
        self.assertEqual(observation["latency_ms"], 25.0)
        self.assertEqual(observation["provider_input_tokens"], 64)
        self.assertEqual(observation["provider_cached_input_tokens"], 7)
        self.assertEqual(observation["decision_status"], "promoted")
        self.assertEqual(observation["decision_order"], [1, 0])
        self.assertEqual(len(observation["candidate_scores"]), 2)
        serialized = json.dumps(observation)
        for sentinel in (
            "query sentinel",
            "source sentinel",
            "translation sentinel",
        ):
            self.assertNotIn(sentinel, serialized)
        client.close.assert_called_once_with()

    def test_request_intent_is_prepared_before_call_and_completed_after_response(self):
        events = []
        client = self._client(_answers())
        client.decisions.create.side_effect = lambda **kwargs: (
            events.append("request"),
            SimpleNamespace(
                answers=_answers(),
                usage=SimpleNamespace(
                    total_input_tokens=64,
                    total_cached_tokens=7,
                ),
            ),
        )[1]

        def record_intent(phase, event):
            events.append((phase, dict(event)))

        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            side_effect=lambda *_args, **_kwargs: (
                events.append("client"),
                client,
            )[1],
        ):
            order = self._run(
                client,
                lambda observation: events.append(("observation", observation)),
                request_intent_callback=record_intent,
            )

        self.assertEqual(order, [1, 0])
        self.assertEqual(
            [
                event if isinstance(event, str) else event[0]
                for event in events
            ],
            [
                "lookup",
                "prepare",
                "client",
                "request",
                "complete",
                "observation",
            ],
        )
        prepared = events[1][1]
        completed = events[4][1]
        self.assertRegex(prepared["request_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(prepared["candidate_count"], 2)
        self.assertEqual(completed["request_sha256"], prepared["request_sha256"])
        self.assertEqual(completed["decision_status"], "promoted")
        self.assertEqual(completed["decision_order"], [1, 0])
        self.assertEqual(completed["provider_input_tokens"], 64)
        self.assertEqual(completed["provider_cached_input_tokens"], 7)
        for private_text in (
            "query sentinel",
            "source sentinel",
            "translation sentinel",
        ):
            self.assertNotIn(private_text, json.dumps(events))

    def test_reused_and_unknown_intents_do_not_create_provider_clients(self):
        for status, expected_order in (
            ("reused", [1, 0]),
            ("prior_request_unknown", None),
        ):
            with self.subTest(status=status):
                observations = []
                client_factory = MagicMock()

                def prepare(phase, _event):
                    self.assertEqual(phase, "lookup")
                    return {
                        "decision_status": status,
                        "decision_order": expected_order,
                    }

                environment = {
                    key: value
                    for key, value in _ENVIRONMENT.items()
                    if key != "TRANSLATORAI_DECISION_KEY"
                }
                with patch.dict(os.environ, environment, clear=True), patch(
                    "gemini_decision._create_client", client_factory
                ):
                    result = self._run(
                        None,
                        observations.append,
                        request_intent_callback=prepare,
                    )

                self.assertEqual(result, expected_order)
                client_factory.assert_not_called()
                self.assertEqual(len(observations), 1)
                self.assertEqual(observations[0]["request_count"], 0)
                self.assertEqual(
                    observations[0]["decision_status"],
                    status,
                )
                self.assertIsNone(observations[0]["latency_ms"])
                self.assertIsNone(
                    observations[0]["provider_input_tokens"]
                )
                self.assertIsNone(
                    observations[0]["provider_cached_input_tokens"]
                )

    def test_intent_persistence_failure_prevents_provider_client_creation(self):
        client_factory = MagicMock()

        def fail_before_send(phase, _event):
            if phase == "lookup":
                return None
            self.assertEqual(phase, "prepare")
            raise OSError("synthetic intent write failure")

        with (
            patch.dict(os.environ, _ENVIRONMENT),
            patch("gemini_decision._create_client", client_factory),
            self.assertRaisesRegex(OSError, "intent write failure"),
        ):
            self._run(
                None,
                None,
                request_intent_callback=fail_before_send,
            )

        client_factory.assert_not_called()

    def test_missing_key_does_not_create_unknown_intent(self):
        phases = []
        client_factory = MagicMock()
        environment = {
            key: value
            for key, value in _ENVIRONMENT.items()
            if key != "TRANSLATORAI_DECISION_KEY"
        }

        with (
            patch.dict(os.environ, environment, clear=True),
            patch("gemini_decision._create_client", client_factory),
            self.assertRaisesRegex(RuntimeError, "API key is missing"),
        ):
            self._run(
                None,
                None,
                request_intent_callback=lambda phase, _event: (
                    phases.append(phase),
                    None,
                )[1],
            )

        self.assertEqual(phases, ["lookup"])
        client_factory.assert_not_called()

    def test_unchanged_and_invalid_response_emit_distinct_outcomes(self):
        unchanged_client = self._client(
            _answers(
                first_scores=(0.95, 0.95, 0.95, 0.95),
                second_scores=(0.6, 0.6, 0.6, 0.6),
            )
        )
        invalid_client = self._client({"unexpected": object()})
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            side_effect=(unchanged_client, invalid_client),
        ):
            self.assertIsNone(self._run(unchanged_client, observations.append))
            self.assertIsNone(self._run(invalid_client, observations.append))

        self.assertEqual(
            [item["decision_status"] for item in observations],
            ["unchanged", "invalid_response"],
        )
        self.assertIsNone(observations[0]["decision_order"])
        self.assertIsNotNone(observations[0]["candidate_scores"])
        self.assertIsNone(observations[1]["decision_order"])
        self.assertIsNone(observations[1]["candidate_scores"])
        self.assertEqual(observations[1]["provider_input_tokens"], 64)
        self.assertEqual(observations[1]["provider_cached_input_tokens"], 7)

    def test_invalid_usage_is_omitted_without_changing_ranking(self):
        client = self._client(
            _answers(),
            usage=SimpleNamespace(total_input_tokens=True),
        )
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            order = self._run(client, observations.append)

        self.assertEqual(order, [1, 0])
        self.assertIsNone(observations[0]["provider_input_tokens"])
        self.assertIsNone(observations[0]["provider_cached_input_tokens"])

        malformed_cached_client = self._client(
            _answers(),
            usage=SimpleNamespace(
                total_input_tokens=64,
                total_cached_tokens=True,
            ),
        )
        malformed_cached_observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=malformed_cached_client,
        ):
            order = self._run(
                malformed_cached_client,
                malformed_cached_observations.append,
            )

        self.assertEqual(order, [1, 0])
        self.assertEqual(
            malformed_cached_observations[0]["provider_input_tokens"],
            64,
        )
        self.assertIsNone(
            malformed_cached_observations[0]["provider_cached_input_tokens"]
        )

        inconsistent_client = self._client(
            _answers(),
            usage={
                "total_input_tokens": 4,
                "total_cached_tokens": 5,
            },
        )
        inconsistent_observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=inconsistent_client,
        ):
            order = self._run(
                inconsistent_client,
                inconsistent_observations.append,
            )

        self.assertEqual(order, [1, 0])
        self.assertIsNone(
            inconsistent_observations[0]["provider_cached_input_tokens"]
        )

    def test_invalid_score_isolated_from_valid_noul_and_choice(self):
        answers = _answers()
        answers["best_candidate"] = SimpleNamespace(
            type="choice",
            choice="candidate_1",
            probabilities={
                "candidate_0": 0.05,
                "candidate_1": 0.9,
                "none_usable": 0.05,
            },
            confidence=0.9,
        )
        good_probabilities = [0.0, 0.0, 0.0, 0.8, 0.2]
        answers["candidate_0_reusability_score"] = SimpleNamespace(
            type="score",
            score=3.2,
            probabilities={
                str(index): value
                for index, value in enumerate(good_probabilities)
            },
            confidence=0.8,
            legend={
                str(index): description
                for index, description in enumerate(_TM_REUSABILITY_SCORE_CRITERIA)
            },
        )
        answers["candidate_1_reusability_score"] = SimpleNamespace(
            type="score",
            score=3.2,
            probabilities={
                str(index): value
                for index, value in enumerate(good_probabilities)
            },
            confidence=0.8,
            legend={"0": "unexpected rubric"},
        )
        client = self._client(answers)
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            order = self._run(
                client,
                observations.append,
                include_choice_experiment=True,
                include_score_experiment=True,
            )

        self.assertEqual(order, [1, 0])
        self.assertEqual(observations[0]["decision_status"], "promoted")
        self.assertEqual(
            observations[0]["choice_experiment"]["status"],
            "promoted",
        )
        self.assertEqual(
            observations[0]["score_experiment"]["status"],
            "invalid_response",
        )
        self.assertIsNone(observations[0]["score_experiment"]["scores"])

    def test_request_error_observation_omits_exception_and_input(self):
        client = MagicMock()
        client.decisions.create.side_effect = RuntimeError(
            "synthetic failure query sentinel source sentinel"
        )
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=client,
        ), self.assertRaisesRegex(RuntimeError, "synthetic failure"):
            self._run(client, observations.append)

        self.assertEqual(len(observations), 1)
        self.assertEqual(
            observations[0]["decision_status"],
            "request_error",
        )
        self.assertIsNone(observations[0]["provider_input_tokens"])
        self.assertIsNone(observations[0]["provider_cached_input_tokens"])
        self.assertIsNone(observations[0]["candidate_scores"])
        self.assertNotIn(
            "synthetic failure",
            json.dumps(observations[0]),
        )

    def test_structured_google_block_error_is_observed_without_details(self):
        blocked_codes = (
            "safety",
            "prohibited_content",
            "blocklist",
            "image_safety",
            "content_blocked",
        )
        for code in blocked_codes:
            with self.subTest(code=code):
                client = MagicMock()
                client.decisions.create.side_effect = ClientError(
                    400,
                    {
                        "error": {
                            "code": code,
                            "message": "private provider detail query sentinel",
                        }
                    },
                )
                observations = []
                intent_events = []

                def record_intent(phase, event):
                    intent_events.append((phase, dict(event)))

                with patch.dict(os.environ, _ENVIRONMENT), patch(
                    "gemini_decision._create_client",
                    return_value=client,
                ), self.assertRaises(ClientError):
                    self._run(
                        client,
                        observations.append,
                        request_intent_callback=record_intent,
                        include_choice_experiment=True,
                        include_score_experiment=True,
                    )

                client.decisions.create.assert_called_once()
                client.close.assert_called_once_with()
                self.assertEqual(
                    [phase for phase, _event in intent_events],
                    ["lookup", "prepare", "complete"],
                )
                observation = observations[0]
                self.assertEqual(
                    observation["decision_status"],
                    "prompt_blocked",
                )
                self.assertEqual(
                    intent_events[-1][1]["decision_status"],
                    "prompt_blocked",
                )
                self.assertEqual(
                    observation["choice_experiment"]["status"],
                    "prompt_blocked",
                )
                self.assertEqual(
                    observation["score_experiment"]["status"],
                    "prompt_blocked",
                )
                serialized = json.dumps(observation)
                serialized_intent = json.dumps(intent_events)
                self.assertNotIn("private provider detail", serialized)
                self.assertNotIn(code, serialized)
                self.assertNotIn("query sentinel", serialized)
                self.assertNotIn("private provider detail", serialized_intent)
                self.assertNotIn(code, serialized_intent)
                self.assertNotIn("query sentinel", serialized_intent)

    def test_unrecognized_google_400_remains_request_error(self):
        client = MagicMock()
        client.decisions.create.side_effect = ClientError(
            400,
            {
                "error": {
                    "code": "INVALID_ARGUMENT",
                    "message": "private provider detail",
                }
            },
        )
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=client,
        ), self.assertRaises(ClientError):
            self._run(client, observations.append)

        self.assertEqual(
            observations[0]["decision_status"],
            "request_error",
        )
        self.assertNotIn(
            "private provider detail",
            json.dumps(observations[0]),
        )

    def test_current_decisions_sdk_error_body_is_classified(self):
        for code, expected_status in (
            ("content_blocked", "prompt_blocked"),
            ("INVALID_ARGUMENT", "request_error"),
        ):
            with self.subTest(code=code):
                client = MagicMock()
                response = httpx2.Response(
                    400,
                    request=httpx2.Request(
                        "POST",
                        "https://example.test/v1beta/decisions",
                    ),
                )
                client.decisions.create.side_effect = (
                    _interactions.BadRequestError(
                        "API error occurred",
                        response=response,
                        body={
                            "error": {
                                "code": code,
                                "message": (
                                    "private provider detail query sentinel"
                                ),
                            }
                        },
                    )
                )
                observations = []
                with patch.dict(os.environ, _ENVIRONMENT), patch(
                    "gemini_decision._create_client",
                    return_value=client,
                ), self.assertRaises(_interactions.BadRequestError):
                    self._run(
                        client,
                        observations.append,
                        include_choice_experiment=True,
                        include_score_experiment=True,
                    )

                client.decisions.create.assert_called_once()
                client.close.assert_called_once_with()
                observation = observations[0]
                self.assertEqual(
                    observation["decision_status"],
                    expected_status,
                )
                self.assertEqual(
                    observation["choice_experiment"]["status"],
                    expected_status,
                )
                self.assertEqual(
                    observation["score_experiment"]["status"],
                    expected_status,
                )
                serialized = json.dumps(observation)
                self.assertNotIn("private provider detail", serialized)
                self.assertNotIn("content_blocked", serialized)
                self.assertNotIn("query sentinel", serialized)

    def test_prompt_block_is_reported_without_provider_details_or_retry(self):
        response = {
            "answers": {},
            "prompt_feedback": {
                "block_reason": "SAFETY",
                "block_reason_message": "private prompt details",
            },
            "usage": {"total_input_tokens": 64},
        }
        client = MagicMock()
        client.decisions.create.return_value = response
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            result = self._run(
                client,
                observations.append,
                include_choice_experiment=True,
                include_score_experiment=True,
            )

        self.assertIsNone(result)
        client.decisions.create.assert_called_once()
        client.close.assert_called_once_with()
        observation = observations[0]
        self.assertEqual(observation["decision_status"], "prompt_blocked")
        self.assertIsNone(observation["candidate_scores"])
        self.assertEqual(
            observation["choice_experiment"]["status"],
            "prompt_blocked",
        )
        self.assertEqual(
            observation["score_experiment"]["status"],
            "prompt_blocked",
        )
        serialized = json.dumps(observation)
        self.assertNotIn("SAFETY", serialized)
        self.assertNotIn("private prompt details", serialized)
        self.assertNotIn("query sentinel", serialized)

    def test_unspecified_prompt_block_reason_does_not_change_invalid_response(self):
        response = SimpleNamespace(
            answers={},
            prompt_feedback=SimpleNamespace(block_reason=0),
        )
        client = MagicMock()
        client.decisions.create.return_value = response
        observations = []
        with patch.dict(os.environ, _ENVIRONMENT), patch(
            "gemini_decision._create_client",
            return_value=client,
        ):
            self.assertIsNone(self._run(client, observations.append))

        self.assertEqual(
            observations[0]["decision_status"],
            "invalid_response",
        )


if __name__ == "__main__":
    unittest.main()
