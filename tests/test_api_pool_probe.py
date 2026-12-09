import json
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.request import ProxyHandler, build_opener

from api_pool_probe import (
    ApiProbeError,
    ApiProbeResult,
    _request_json,
    list_models,
    test_chat_completion,
    test_generation,
    probe_gemini_decision,
    probe_gemini_embedding,
)
from api_pool_store import load_profile, save_profile
from interactive_selector import force_line_mode
from outbound_content_safety import ContentSafetyReviewRequired
from pipeline import validate_provider_base_url
from scripts.configure_api_pool import (
    _api_endpoint_label,
    _manage_saved_profile,
    _new_api_probe_menu,
    _refresh_api_models,
    _test_api_connection,
    main as configure_api_pool_main,
)


class _ProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._respond()

    def do_POST(self):
        self._respond()

    def _respond(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.append(
            (
                self.command,
                self.path,
                self.headers.get("Authorization"),
                body,
            )
        )
        self.server.request_headers.append(
            {
                name.lower(): value
                for name, value in self.headers.items()
            }
        )
        status, headers, response_body = self.server.responses.get(
            (self.command, self.path),
            (404, {}, b"{}"),
        )
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def log_message(self, _format, *_args):
        return


def _valid_decision_probe_answers():
    return {
        "synthetic_noul": {
            "type": "noul",
            "noul": 0.95,
            "confidence": 0.95,
        },
        "synthetic_choice": {
            "type": "choice",
            "choice": "correct",
            "probabilities": {"correct": 0.95, "incorrect": 0.05},
            "confidence": 0.95,
        },
        "synthetic_score": {
            "type": "score",
            "legend": {
                "0": "The arithmetic statement is incorrect.",
                "1": "The arithmetic statement is uncertain.",
                "2": "The arithmetic statement is correct.",
            },
            "probabilities": {"0": 0.01, "1": 0.04, "2": 0.95},
            "score": 1.94,
            "confidence": 0.95,
        },
    }


class ApiPoolProbeTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _ProbeHandler)
        self.server.requests = []
        self.server.request_headers = []
        self.server.responses = {}
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/v1"
        self._build_opener = patch(
            "api_pool_probe.build_opener",
            side_effect=lambda *handlers: build_opener(
                ProxyHandler({}),
                *handlers,
            ),
        )
        self._build_opener.start()

    def tearDown(self):
        self._build_opener.stop()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _respond_json(self, method, path, value, *, status=200, headers=None):
        response_headers = {"Content-Type": "application/json"}
        response_headers.update(headers or {})
        self.server.responses[(method, path)] = (
            status,
            response_headers,
            json.dumps(value).encode("utf-8"),
        )

    def test_confirmation_endpoint_label_includes_scheme_and_port_not_path(self):
        self.assertEqual(
            _api_endpoint_label(
                {"base_url": "https://provider.example:8443/private/v1"}
            ),
            "https://provider.example:8443",
        )

    def test_model_catalog_returns_unique_exact_ids(self):
        self._respond_json(
            "GET",
            "/v1/models",
            {
                "data": [
                    {"id": "model-a"},
                    {"id": "model-a"},
                    {"id": " model-with-padding "},
                    {"id": 7},
                    None,
                    {"id": "model-b"},
                ]
            },
        )

        catalog = list_models(self.base_url, "synthetic-key")

        self.assertEqual(catalog.model_ids, ("model-a", "model-b"))
        self.assertFalse(catalog.truncated)
        self.assertEqual(
            self.server.requests,
            [("GET", "/v1/models", "Bearer synthetic-key", b"")],
        )

    def test_model_catalog_bounds_displayed_entries(self):
        self._respond_json(
            "GET",
            "/v1/models",
            {"data": [{"id": f"model-{index}"} for index in range(205)]},
        )

        catalog = list_models(self.base_url, "synthetic-key")

        self.assertEqual(len(catalog.model_ids), 200)
        self.assertTrue(catalog.truncated)

    def test_model_catalog_retains_only_explicit_exact_model_limits(self):
        self._respond_json(
            "GET",
            "/v1/models",
            {
                "data": [
                    {
                        "id": "model-a",
                        "context_window_tokens": 128000,
                        "max_output_tokens": 8192,
                    },
                    {
                        "id": "model-b",
                        "context_window_tokens": True,
                        "max_output_tokens": "4096",
                    },
                    {
                        "id": "model-c",
                        "context_window_tokens": 64000,
                        "context_length": 32000,
                        "max_completion_tokens": 2048,
                    },
                    {
                        "id": "model-d",
                        "context_window_tokens": 64000,
                        "context_length": "unknown",
                    },
                ]
            },
        )

        catalog = list_models(self.base_url, "synthetic-key")

        self.assertEqual(
            catalog.metadata_for("model-a").context_window_tokens,
            128000,
        )
        self.assertEqual(catalog.metadata_for("model-a").max_output_tokens, 8192)
        self.assertIsNone(catalog.metadata_for("model-b").context_window_tokens)
        self.assertIsNone(catalog.metadata_for("model-b").max_output_tokens)
        self.assertIsNone(catalog.metadata_for("model-c").context_window_tokens)
        self.assertIsNone(catalog.metadata_for("model-c").max_input_tokens)
        self.assertEqual(catalog.metadata_for("model-c").max_output_tokens, 2048)
        self.assertIsNone(catalog.metadata_for("model-d").context_window_tokens)
        self.assertIsNone(catalog.metadata_for("not-listed"))

    def test_chat_probe_sends_fixed_synthetic_prompt_once(self):
        self._respond_json(
            "POST",
            "/v1/chat/completions",
            {
                "id": "response-1",
                "model": "reported-model",
                "choices": [
                    {
                        "message": {"role": "assistant", "content": "OK"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 8, "completion_tokens": 1},
            },
            headers={"X-Request-ID": "request-1"},
        )

        result = test_chat_completion(
            self.base_url,
            "synthetic-key",
            "requested-model",
        )

        method, path, authorization, body = self.server.requests[0]
        request = json.loads(body)
        self.assertEqual(method, "POST")
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(authorization, "Bearer synthetic-key")
        self.assertEqual(request["model"], "requested-model")
        self.assertEqual(request["max_tokens"], 4)
        self.assertEqual(request["temperature"], 0)
        self.assertEqual(
            request["messages"],
            [
                {
                    "role": "user",
                    "content": "Reply with exactly: TRANSLATORAI_API_TEST_OK",
                }
            ],
        )
        self.assertEqual(result.request_id, "request-1")
        self.assertEqual(result.response_model, "reported-model")
        self.assertEqual(result.prompt_tokens, 8)
        self.assertEqual(result.completion_tokens, 1)
        self.assertGreaterEqual(result.latency_ms, 0)

    def test_gemini_decision_probe_uses_one_fixed_synthetic_decision(self):
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(
            model="gemini-decision-1",
            answers=_valid_decision_probe_answers(),
            usage=SimpleNamespace(
                total_input_tokens=42,
                total_cached_tokens=9,
            ),
        )

        with patch("google.genai.Client", return_value=client) as genai_client:
            result = probe_gemini_decision("synthetic-key")

        self.assertEqual(client.decisions.create.call_count, 1)
        request = client.decisions.create.call_args.kwargs
        self.assertEqual(request["model"], "gemini-decision-1")
        self.assertEqual(
            request["input"],
            "TranslatorAI synthetic API probe. Statement: 2 + 2 = 4.",
        )
        self.assertEqual(
            {
                name: question["type"]
                for name, question in request["questions"].items()
            },
            {
                "synthetic_noul": "noul",
                "synthetic_choice": "choice",
                "synthetic_score": "score",
            },
        )
        self.assertEqual(genai_client.call_args.kwargs["api_key"], "synthetic-key")
        self.assertEqual(
            genai_client.call_args.kwargs["http_options"].api_version,
            "v1beta",
        )
        self.assertEqual(
            genai_client.call_args.kwargs["http_options"].retry_options.attempts,
            1,
        )
        self.assertEqual(result.response_model, "gemini-decision-1")
        self.assertEqual(result.prompt_tokens, 42)
        self.assertIsNone(result.completion_tokens)
        self.assertEqual(result.capabilities, ("noul", "choice", "score"))
        self.assertEqual(result.cached_input_tokens, 9)
        self.assertGreaterEqual(result.latency_ms, 0)
        client.close.assert_called_once()

    def test_gemini_decision_probe_ignores_invalid_cached_usage_token_count(self):
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(
            answers=_valid_decision_probe_answers(),
            usage={
                "total_input_tokens": 42,
                "total_cached_tokens": True,
            },
        )

        with patch("google.genai.Client", return_value=client):
            result = probe_gemini_decision("synthetic-key")

        self.assertEqual(result.prompt_tokens, 42)
        self.assertIsNone(result.completion_tokens)
        self.assertIsNone(result.cached_input_tokens)

    def test_gemini_decision_probe_uses_sdk_loopback_and_accepts_one_response(self):
        self.server.responses[("POST", "/v1beta/decisions")] = (
            200,
            {"Content-Type": "application/json"},
            json.dumps(
                {
                    "usage": {
                        "total_input_tokens": 37,
                        "total_cached_tokens": 7,
                    },
                    "answers": {
                        **_valid_decision_probe_answers()
                    }
                }
            ).encode("utf-8"),
        )
        from google import genai
        from google.genai import types

        real_client = genai.Client
        endpoint = self.base_url.removesuffix("/v1")

        def create_loopback_client(api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        with patch(
            "google.genai.Client",
            side_effect=create_loopback_client,
        ):
            result = probe_gemini_decision("synthetic-key")

        self.assertEqual(len(self.server.requests), 1)
        method, path, _, body = self.server.requests[0]
        request = json.loads(body)
        self.assertEqual((method, path), ("POST", "/v1beta/decisions"))
        self.assertEqual(request["model"], "gemini-decision-1")
        self.assertEqual(result.prompt_tokens, 37)
        self.assertIsNone(result.completion_tokens)
        self.assertEqual(result.cached_input_tokens, 7)
        self.assertEqual(
            request["input"],
            "TranslatorAI synthetic API probe. Statement: 2 + 2 = 4.",
        )
        self.assertEqual(
            {
                name: question["type"]
                for name, question in request["questions"].items()
            },
            {
                "synthetic_noul": "noul",
                "synthetic_choice": "choice",
                "synthetic_score": "score",
            },
        )
        self.assertEqual(result.response_model, "gemini-decision-1")

    def test_gemini_decision_probe_sdk_loopback_rate_limit_is_not_retried(self):
        self.server.responses[("POST", "/v1beta/decisions")] = (
            429,
            {},
            b'{"error":{"message":"synthetic rate limit"}}',
        )
        from google import genai
        from google.genai import types

        real_client = genai.Client
        endpoint = self.base_url.removesuffix("/v1")

        def create_loopback_client(api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        with patch(
            "google.genai.Client",
            side_effect=create_loopback_client,
        ):
            with self.assertRaises(ApiProbeError) as caught:
                probe_gemini_decision("synthetic-key")

        self.assertEqual(caught.exception.category, "rate_limited")
        self.assertEqual(len(self.server.requests), 1)

    def test_gemini_decision_probe_reports_rate_limit_without_retry(self):
        class RateLimitError(Exception):
            status_code = 429

        client = MagicMock()
        client.decisions.create.side_effect = RateLimitError()
        with patch("google.genai.Client", return_value=client):
            with self.assertRaisesRegex(ApiProbeError, "HTTP 429") as caught:
                probe_gemini_decision("synthetic-key")

        self.assertEqual(caught.exception.category, "rate_limited")
        self.assertEqual(client.decisions.create.call_count, 1)
        client.close.assert_called_once()

    def test_gemini_decision_probe_result_survives_client_close_error(self):
        client = MagicMock()
        client.decisions.create.return_value = SimpleNamespace(
            answers=_valid_decision_probe_answers()
        )
        client.close.side_effect = OSError("synthetic close failure")

        with patch("google.genai.Client", return_value=client):
            result = probe_gemini_decision("synthetic-key")

        self.assertEqual(result.response_model, "gemini-decision-1")
        client.close.assert_called_once()

    def test_gemini_decision_probe_rejects_invalid_typed_answer(self):
        client = MagicMock()
        answers = _valid_decision_probe_answers()
        answers["synthetic_score"]["probabilities"] = {
            "0": 0.2,
            "1": 0.2,
            "2": 0.2,
        }
        client.decisions.create.return_value = SimpleNamespace(answers=answers)

        with patch("google.genai.Client", return_value=client):
            with self.assertRaisesRegex(ApiProbeError, "Noul、Choice 与 Score"):
                probe_gemini_decision("synthetic-key")

        client.close.assert_called_once()

    def test_gemini_embedding_probe_validates_one_synthetic_vector(self):
        client = MagicMock()
        client.models.count_tokens.return_value = SimpleNamespace(
            total_tokens=8
        )
        client.models.embed_content.return_value = SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.25] * 1024)]
        )

        with patch("google.genai.Client", return_value=client) as genai_client:
            result = probe_gemini_embedding(
                "synthetic-key",
                output_dimensionality=1024,
            )

        self.assertEqual(client.models.embed_content.call_count, 1)
        self.assertEqual(client.models.count_tokens.call_count, 1)
        token_request = client.models.count_tokens.call_args.kwargs
        request = client.models.embed_content.call_args.kwargs
        self.assertEqual(token_request["model"], "gemini-embedding-2")
        self.assertEqual(token_request["contents"], request["contents"])
        self.assertEqual(request["model"], "gemini-embedding-2")
        self.assertEqual(
            request["contents"][0]["parts"][0]["text"],
            "title: none | text: TranslatorAI synthetic embedding probe.",
        )
        self.assertEqual(request["config"].output_dimensionality, 1024)
        self.assertEqual(genai_client.call_args.kwargs["api_key"], "synthetic-key")
        self.assertEqual(result.vector_dimensions, 1024)
        self.assertEqual(result.prompt_tokens, 8)
        self.assertIsNone(result.completion_tokens)
        client.close.assert_called_once()

    def test_gemini_embedding_probe_sdk_loopback_rate_limit_is_not_retried(self):
        self._respond_json(
            "POST",
            "/v1beta/models/gemini-embedding-2:countTokens",
            {"totalTokens": 8},
        )
        self.server.responses[
            ("POST", "/v1beta/models/gemini-embedding-2:batchEmbedContents")
        ] = (
            429,
            {"Content-Type": "application/json"},
            b'{"error":{"code":429,"message":"synthetic rate limit"}}',
        )
        from google import genai
        from google.genai import types

        real_client = genai.Client
        endpoint = self.base_url.removesuffix("/v1")

        def create_loopback_client(api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        with patch(
            "google.genai.Client",
            side_effect=create_loopback_client,
        ):
            with self.assertRaises(ApiProbeError) as caught:
                probe_gemini_embedding(
                    "synthetic-key",
                    output_dimensionality=768,
                )

        self.assertEqual(caught.exception.category, "rate_limited")
        self.assertEqual(len(self.server.requests), 2)
        count_method, count_path, _, count_body = self.server.requests[0]
        self.assertEqual(
            (count_method, count_path),
            (
                "POST",
                "/v1beta/models/gemini-embedding-2:countTokens",
            ),
        )
        count_request = json.loads(count_body)
        method, path, _, body = self.server.requests[1]
        request = json.loads(body)
        self.assertEqual(
            count_request["contents"][0],
            request["requests"][0]["content"],
        )
        self.assertEqual(
            (method, path),
            (
                "POST",
                "/v1beta/models/gemini-embedding-2:batchEmbedContents",
            ),
        )
        self.assertEqual(len(request["requests"]), 1)

    def test_gemini_embedding_count_tokens_rate_limit_fails_closed_without_retry(self):
        self.server.responses[
            ("POST", "/v1beta/models/gemini-embedding-2:countTokens")
        ] = (
            429,
            {"Content-Type": "application/json"},
            b'{"error":{"code":429,"message":"synthetic rate limit"}}',
        )

        from google import genai
        from google.genai import types

        real_client = genai.Client
        endpoint = self.base_url.removesuffix("/v1")

        def create_loopback_client(api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        with patch(
            "google.genai.Client",
            side_effect=create_loopback_client,
        ):
            with self.assertRaises(ApiProbeError) as caught:
                probe_gemini_embedding("synthetic-key")

        self.assertEqual(caught.exception.category, "rate_limited")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertIn("HTTP 429", str(caught.exception))
        self.assertIn("no embedding request was sent", str(caught.exception))
        self.assertNotIn("synthetic rate limit", str(caught.exception))
        self.assertNotIn("synthetic-key", str(caught.exception))
        self.assertEqual(len(self.server.requests), 1)
        method, path, _, _ = self.server.requests[0]
        self.assertEqual(
            (method, path),
            (
                "POST",
                "/v1beta/models/gemini-embedding-2:countTokens",
            ),
        )

    def test_gemini_embedding_probe_stops_when_token_preflight_fails(self):
        client = MagicMock()
        client.models.count_tokens.side_effect = RuntimeError(
            "synthetic countTokens failure"
        )

        with patch("google.genai.Client", return_value=client):
            with self.assertRaises(ApiProbeError) as caught:
                probe_gemini_embedding("synthetic-key")

        self.assertEqual(caught.exception.category, "token_preflight")
        self.assertIn("no embedding request was sent", str(caught.exception))
        client.models.count_tokens.assert_called_once()
        client.models.embed_content.assert_not_called()
        client.close.assert_called_once()

    def test_gemini_embedding_probe_rejects_non_integer_dimensions_before_client(self):
        for dimensions in (True, 127, 3073, 768.0):
            with self.subTest(dimensions=dimensions):
                with patch("google.genai.Client") as genai_client:
                    with self.assertRaisesRegex(ApiProbeError, "输出维度无效"):
                        probe_gemini_embedding(
                            "synthetic-key",
                            output_dimensionality=dimensions,
                        )
                genai_client.assert_not_called()

    def test_gemini_embedding_probe_rejects_truncation_and_bad_dimensions(self):
        truncated_client = MagicMock()
        truncated_client.models.count_tokens.return_value = SimpleNamespace(
            total_tokens=8
        )
        truncated_client.models.embed_content.return_value = SimpleNamespace(
            truncated=True,
            embeddings=[SimpleNamespace(values=[0.25, 0.75])],
        )
        with patch("google.genai.Client", return_value=truncated_client):
            with self.assertRaises(ApiProbeError) as caught:
                probe_gemini_embedding("synthetic-key")
        self.assertEqual(caught.exception.category, "truncated")
        truncated_client.close.assert_called_once()

        dimension_client = MagicMock()
        dimension_client.models.count_tokens.return_value = SimpleNamespace(
            total_tokens=8
        )
        dimension_client.models.embed_content.return_value = SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.25, 0.75])]
        )
        with patch("google.genai.Client", return_value=dimension_client):
            with self.assertRaisesRegex(ApiProbeError, "维度"):
                probe_gemini_embedding(
                    "synthetic-key",
                    output_dimensionality=768,
                )
        dimension_client.close.assert_called_once()

    def test_model_catalog_uses_protocol_specific_auth_and_response_shapes(self):
        cases = (
            (
                "openai-responses",
                {"data": [{"id": "responses-model"}]},
                "authorization",
                "Bearer synthetic-key",
            ),
            (
                "anthropic-messages",
                {
                    "data": [
                        {
                            "id": "claude-model",
                            "max_input_tokens": 200000,
                            "max_tokens": 8192,
                        }
                    ]
                },
                "x-api-key",
                "synthetic-key",
            ),
            (
                "google-interactions",
                {
                    "models": [
                        {
                            "name": "models/gemini-model",
                            "inputTokenLimit": 1000000,
                            "outputTokenLimit": 65536,
                        }
                    ]
                },
                "x-goog-api-key",
                "synthetic-key",
            ),
        )
        for protocol, payload, header, expected_value in cases:
            with self.subTest(protocol=protocol):
                self.server.responses.clear()
                catalog_path = (
                    "/v1beta/models"
                    if protocol == "google-interactions"
                    else "/v1/models"
                )
                self._respond_json("GET", catalog_path, payload)

                catalog = list_models(
                    self.base_url,
                    "synthetic-key",
                    protocol=protocol,
                )

                self.assertEqual(len(catalog.model_ids), 1)
                metadata = catalog.metadata_for(catalog.model_ids[0])
                if protocol == "anthropic-messages":
                    self.assertIsNone(metadata.context_window_tokens)
                    self.assertEqual(metadata.max_input_tokens, 200000)
                    self.assertEqual(metadata.max_output_tokens, 8192)
                elif protocol == "google-interactions":
                    self.assertIsNone(metadata.context_window_tokens)
                    self.assertEqual(metadata.max_input_tokens, 1000000)
                    self.assertEqual(metadata.max_output_tokens, 65536)
                else:
                    self.assertIsNone(metadata.context_window_tokens)
                    self.assertIsNone(metadata.max_input_tokens)
                    self.assertIsNone(metadata.max_output_tokens)
                self.assertEqual(
                    self.server.request_headers[-1].get(header),
                    expected_value,
                )
                self.assertEqual(
                    self.server.requests[-1][:2],
                    ("GET", catalog_path),
                )
                if protocol == "anthropic-messages":
                    self.assertEqual(
                        self.server.request_headers[-1].get("anthropic-version"),
                        "2026-10-21",
                    )

    def test_generation_probe_builds_protocol_requests_and_parses_results(self):
        cases = (
            (
                "openai-responses",
                {
                    "id": "response-2",
                    "status": "completed",
                    "output_text": "OK",
                    "usage": {"input_tokens": 8, "output_tokens": 1},
                },
                "/v1/responses",
                "authorization",
                "Bearer synthetic-key",
            ),
            (
                "anthropic-messages",
                {
                    "id": "message-2",
                    "content": [{"type": "text", "text": "OK"}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 8, "output_tokens": 1},
                },
                "/v1/messages",
                "x-api-key",
                "synthetic-key",
            ),
            (
                "google-interactions",
                {
                    "id": "interaction-2",
                    "status": "completed",
                    "output_text": "OK",
                    "usage": {
                        "total_input_tokens": 8,
                        "total_output_tokens": 1,
                    },
                },
                "/v1/interactions",
                "x-goog-api-key",
                "synthetic-key",
            ),
        )
        for protocol, payload, path, header, expected_value in cases:
            with self.subTest(protocol=protocol):
                self.server.responses.clear()
                self._respond_json("POST", path, payload)

                result = test_generation(
                    self.base_url,
                    "synthetic-key",
                    "requested-model",
                    protocol=protocol,
                )

                request = self.server.requests[-1]
                body = json.loads(request[3])
                self.assertEqual((request[0], request[1]), ("POST", path))
                self.assertEqual(
                    self.server.request_headers[-1].get(header),
                    expected_value,
                )
                self.assertEqual(body["model"], "requested-model")
                self.assertEqual(result.prompt_tokens, 8)
                self.assertEqual(result.completion_tokens, 1)
                if protocol == "google-interactions":
                    self.assertFalse(body["store"])

    def test_probe_rejects_redirect_without_following_or_echoing_key(self):
        self.server.responses[("GET", "/v1/models")] = (
            302,
            {"Location": "/v1/forwarded"},
            b"synthetic-key",
        )

        with self.assertRaises(ApiProbeError) as caught:
            list_models(self.base_url, "synthetic-key")

        self.assertEqual(caught.exception.category, "redirect_blocked")
        self.assertNotIn("synthetic-key", str(caught.exception))
        self.assertEqual(len(self.server.requests), 1)

    def test_http_error_is_classified_without_echoing_body_or_key(self):
        cases = (
            (401, "unauthorized"),
            (403, "forbidden"),
            (429, "rate_limited"),
            (500, "server_error"),
        )
        for status, category in cases:
            with self.subTest(status=status):
                self.server.responses[("GET", "/v1/models")] = (
                    status,
                    {"Content-Type": "text/plain"},
                    b"rejected synthetic-key",
                )

                with self.assertRaises(ApiProbeError) as caught:
                    list_models(self.base_url, "synthetic-key")

                self.assertEqual(caught.exception.category, category)
                self.assertEqual(caught.exception.status_code, status)
                self.assertNotIn("synthetic-key", str(caught.exception))
                self.assertNotIn("rejected", str(caught.exception))

    def test_invalid_api_key_is_rejected_before_network_access(self):
        for invalid_key in (
            "synthetic-key\r\nInjected: value",
            "synthetic-key\x01",
            "synthetic-key\x1f",
            "synthetic-key\x7f",
        ):
            with self.subTest(invalid_key=repr(invalid_key)):
                with self.assertRaises(ApiProbeError) as caught:
                    list_models(self.base_url, invalid_key)

                self.assertEqual(caught.exception.category, "invalid_key")
        self.assertEqual(self.server.requests, [])

    def test_invalid_model_id_is_rejected_before_network_access(self):
        for model_id in ("model-\x01", "model-\x1f", "model-\x7f"):
            with self.subTest(model_id=repr(model_id)):
                with self.assertRaises(ApiProbeError) as caught:
                    test_chat_completion(
                        self.base_url,
                        "synthetic-key",
                        model_id,
                    )
                self.assertEqual(caught.exception.category, "invalid_model")
        self.assertEqual(self.server.requests, [])

    def test_probe_rejects_oversized_response(self):
        self.server.responses[("GET", "/v1/models")] = (
            200,
            {"Content-Type": "application/json"},
            b" " * (1_048_577),
        )

        with self.assertRaisesRegex(ApiProbeError, "1 MiB"):
            list_models(self.base_url, "synthetic-key")

    def test_model_selection_changes_only_after_confirmation(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "old-model",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Producer",
                    "model_origin_evidence": "synthetic evidence",
                    "model_origin_verified_at": "2026-11-23",
                    "protocol": "openai-compatible-chat",
                }
            },
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text", "book_knowledge"]},
            {"main": "synthetic-key"},
            None,
        )
        output = StringIO()
        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "scripts.configure_api_pool.fetch_api_models",
            return_value=type(
                "Catalog",
                (),
                {
                    "model_ids": ("new-model",),
                    "truncated": False,
                    "fetched_at_utc": "2026-11-23T00:00:00+00:00",
                },
            )(),
        ), patch(
            "scripts.configure_api_pool.select_option",
            return_value=("model", "new-model"),
        ), patch(
            "builtins.input",
            side_effect=("yes", "yes"),
        ), redirect_stdout(output):
            updated = _refresh_api_models(None, settings)

        self.assertEqual(updated[0]["main"]["model"], "new-model")
        self.assertEqual(updated[0]["main"]["model_origin_class"], "unknown")
        self.assertEqual(updated[0]["main"]["model_origin_evidence"], "")
        self.assertEqual(updated[1], settings[1])
        self.assertEqual(updated[3], settings[3])
        self.assertEqual(updated[4], settings[4])

    def test_declined_model_query_does_not_access_endpoint(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "existing-model",
                    "protocol": "openai-compatible-chat",
                }
            },
            {},
            "",
            {},
            {"main": "synthetic-key"},
            None,
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "scripts.configure_api_pool.fetch_api_models",
        ) as fetch_models, patch(
            "builtins.input",
            return_value="no",
        ), redirect_stdout(StringIO()):
            unchanged = _refresh_api_models(None, settings)

        self.assertIs(unchanged, settings)
        fetch_models.assert_not_called()

    def test_model_picker_reports_endpoint_declared_limits_without_claiming_tokenizer(self):
        settings = (
            {
                "main": {
                    "base_url": self.base_url,
                    "model": "model-a",
                    "protocol": "openai-compatible-chat",
                }
            },
            {},
            "",
            {},
            {"main": "synthetic-key"},
            None,
        )
        self._respond_json(
            "GET",
            "/v1/models",
            {
                "data": [
                    {
                        "id": "model-a",
                        "context_window_tokens": 64000,
                        "max_input_tokens": 60000,
                        "max_output_tokens": 4096,
                    }
                ]
            },
        )
        output = StringIO()
        with (
            patch("scripts.configure_api_pool._select_api", return_value="main"),
            patch(
                "scripts.configure_api_pool.select_option",
                return_value=("model", "model-a"),
            ),
            patch("builtins.input", side_effect=("yes", "yes")),
            redirect_stdout(output),
        ):
            result = _refresh_api_models(None, settings)

        self.assertEqual(result[0]["main"]["model"], "model-a")
        self.assertIn("context window=64000", output.getvalue())
        self.assertIn("max input=60000", output.getvalue())
        self.assertIn("max_output=4096", output.getvalue())
        self.assertIn("不会推断 tokenizer", output.getvalue())
        self.assertIn("不会自动写入知识 route 能力登记", output.getvalue())

    def test_catalog_failure_can_fall_back_to_manual_model_id(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "existing-model",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Producer",
                    "model_origin_evidence": "synthetic evidence",
                    "model_origin_verified_at": "2026-11-23",
                    "protocol": "openai-compatible-chat",
                }
            },
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text", "book_knowledge"]},
            {"main": "synthetic-key"},
            None,
        )
        output = StringIO()
        with (
            patch(
                "scripts.configure_api_pool._select_api",
                return_value="main",
            ),
            patch(
                "scripts.configure_api_pool.fetch_api_models",
                side_effect=ApiProbeError("timeout", "synthetic timeout"),
            ) as fetch_models,
            patch(
                "builtins.input",
                side_effect=("yes", "yes", "manual-model", "yes"),
            ),
            redirect_stdout(output),
        ):
            updated = _refresh_api_models(None, settings)

        fetch_models.assert_called_once()
        self.assertEqual(settings[0]["main"]["model"], "existing-model")
        self.assertEqual(updated[0]["main"]["model"], "manual-model")
        self.assertEqual(updated[0]["main"]["model_origin_class"], "unknown")
        self.assertEqual(updated[1], settings[1])
        self.assertEqual(updated[3], settings[3])
        self.assertEqual(updated[4], settings[4])
        self.assertIn("可以不联网手动输入模型 ID", output.getvalue())

    def test_declined_http_consent_can_use_manual_model_id_without_request(self):
        settings = (
            {
                "main": {
                    "base_url": "http://provider.example/v1",
                    "model": "existing-model",
                    "allow_insecure_http": True,
                    "protocol": "openai-compatible-chat",
                }
            },
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text", "book_knowledge"]},
            {"main": "synthetic-key"},
            None,
        )
        output = StringIO()
        with (
            patch(
                "scripts.configure_api_pool._select_api",
                return_value="main",
            ),
            patch(
                "scripts.configure_api_pool.fetch_api_models",
            ) as fetch_models,
            patch(
                "builtins.input",
                side_effect=("yes", "no", "yes", "manual-model", "yes"),
            ),
            redirect_stdout(output),
        ):
            updated = _refresh_api_models(None, settings)

        fetch_models.assert_not_called()
        self.assertEqual(self.server.requests, [])
        self.assertEqual(updated[0]["main"]["model"], "manual-model")
        self.assertEqual(updated[0]["main"]["model_origin_class"], "unknown")
        self.assertEqual(updated[1], settings[1])
        self.assertEqual(updated[3], settings[3])
        self.assertEqual(updated[4], settings[4])
        self.assertIn("未发送模型目录请求", output.getvalue())

    def test_empty_catalog_manual_fallback_cancel_preserves_configuration(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "existing-model",
                    "protocol": "openai-compatible-chat",
                }
            },
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text", "book_knowledge"]},
            {"main": "synthetic-key"},
            None,
        )
        empty_catalog = type(
            "Catalog",
            (),
            {
                "model_ids": (),
                "truncated": False,
                "fetched_at_utc": "2026-11-23T00:00:00+00:00",
            },
        )()
        with (
            patch(
                "scripts.configure_api_pool._select_api",
                return_value="main",
            ),
            patch(
                "scripts.configure_api_pool.fetch_api_models",
                return_value=empty_catalog,
            ),
            patch("builtins.input", side_effect=("yes", "no")),
            redirect_stdout(StringIO()),
        ):
            unchanged = _refresh_api_models(None, settings)

        self.assertIs(unchanged, settings)

    def test_remote_http_probe_requires_separate_consent_and_fails_closed(self):
        settings = (
            {
                "main": {
                    "base_url": "http://provider.example/v1",
                    "model": "configured-model",
                    "allow_insecure_http": True,
                    "protocol": "openai-compatible-chat",
                }
            },
            {},
            "",
            {},
            {"main": "synthetic-key"},
            None,
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "scripts.configure_api_pool.probe_generation",
        ) as probe, patch(
            "builtins.input",
            side_effect=("yes", "no"),
        ), redirect_stdout(StringIO()):
            returned = _test_api_connection(None, settings)

        self.assertIs(returned, settings)
        probe.assert_not_called()

    def test_catalog_model_update_replaces_profile_and_preserves_secret_and_grants(self):
        assignments = {
            role: "main"
            for role in (
                "ANNOTATION_MODEL",
                "KNOWLEDGE_MODEL",
                "INITIAL_MODEL",
                "PROOFREAD_MODEL",
                "REFLECTION_MODEL",
                "STYLE_MODEL",
            )
        }
        pool = {
            "main": {
                "base_url": self.base_url,
                "model": "old-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        }
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        }
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ), patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ), patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=6,
                )
                settings = load_profile(validate_provider_base_url, path=path)
                previous_ref = json.loads(
                    path.read_text(encoding="utf-8")
                )["pool"]["main"]["credential_ref"]
                self._respond_json(
                    "GET",
                    "/v1/models",
                    {"data": [{"id": "new-model"}]},
                )
                with patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("models", "main", ("model", "new-model"), "use"),
                ) as select, patch(
                    "builtins.input",
                    side_effect=("yes", "yes"),
                ), redirect_stdout(StringIO()):
                    updated = _manage_saved_profile(path, settings)

                saved_profile = json.loads(
                    path.read_text(encoding="utf-8")
                )
                new_ref = saved_profile["pool"]["main"]["credential_ref"]
                self.assertEqual(saved_profile["pool"]["main"]["model"], "new-model")
                self.assertEqual(
                    saved_profile["pool"]["main"]["model_origin_class"],
                    "unknown",
                )
                self.assertEqual(saved_profile["assignments"], assignments)
                self.assertEqual(saved_profile["grants"], grants)
                self.assertNotEqual(new_ref, previous_ref)
                self.assertNotIn(previous_ref, vault)
                self.assertIn(new_ref, vault)
                self.assertNotIn(b"synthetic-key", path.read_bytes())
                self.assertEqual(select.call_count, 4)
                self.assertEqual(updated[4], {"main": "synthetic-key"})
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-key"},
                )

    def test_manual_fallback_replaces_saved_profile_and_preserves_secret_and_grants(self):
        assignments = {
            role: "main"
            for role in (
                "ANNOTATION_MODEL",
                "KNOWLEDGE_MODEL",
                "INITIAL_MODEL",
                "PROOFREAD_MODEL",
                "REFLECTION_MODEL",
                "STYLE_MODEL",
            )
        }
        pool = {
            "main": {
                "base_url": self.base_url,
                "model": "old-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Producer",
                "model_origin_evidence": "synthetic evidence",
                "model_origin_verified_at": "2026-11-23",
            }
        }
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        }
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ), patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ), patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=6,
                )
                settings = load_profile(validate_provider_base_url, path=path)
                previous_ref = json.loads(
                    path.read_text(encoding="utf-8")
                )["pool"]["main"]["credential_ref"]
                output = StringIO()
                with (
                    patch(
                        "scripts.configure_api_pool._select_api",
                        return_value="main",
                    ),
                    patch(
                        "scripts.configure_api_pool.fetch_api_models",
                        side_effect=ApiProbeError(
                            "network_error",
                            "synthetic endpoint failure",
                        ),
                    ),
                    patch(
                        "builtins.input",
                        side_effect=("yes", "yes", "manual-model", "yes"),
                    ),
                    redirect_stdout(output),
                ):
                    updated = _refresh_api_models(path, settings)

                saved_profile = json.loads(
                    path.read_text(encoding="utf-8")
                )
                new_ref = saved_profile["pool"]["main"]["credential_ref"]
                self.assertEqual(saved_profile["pool"]["main"]["model"], "manual-model")
                self.assertEqual(
                    saved_profile["pool"]["main"]["model_origin_class"],
                    "unknown",
                )
                self.assertEqual(
                    saved_profile["pool"]["main"]["model_producer"],
                    "",
                )
                self.assertEqual(saved_profile["assignments"], assignments)
                self.assertEqual(saved_profile["grants"], grants)
                self.assertNotEqual(new_ref, previous_ref)
                self.assertNotIn(previous_ref, vault)
                self.assertIn(new_ref, vault)
                self.assertNotIn(b"synthetic-key", path.read_bytes())
                self.assertIn(
                    "请求模型 ID 已保存",
                    output.getvalue(),
                )
                self.assertEqual(updated[0]["main"]["model"], "manual-model")
                self.assertEqual(updated[4], {"main": "synthetic-key"})
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-key"},
                )

    def test_connection_result_does_not_modify_api_configuration(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "configured-model",
                    "protocol": "openai-compatible-chat",
                }
            },
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text", "book_knowledge"]},
            {"main": "synthetic-key"},
            None,
        )
        result = ApiProbeResult(
            request_id="request-1",
            response_model="reported-model",
            prompt_tokens=5,
            completion_tokens=1,
            latency_ms=12,
        )
        output = StringIO()
        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "scripts.configure_api_pool.probe_generation",
            return_value=result,
        ) as probe, patch(
            "builtins.input",
            return_value="yes",
        ), redirect_stdout(output):
            returned = _test_api_connection(None, settings)

        self.assertIs(returned, settings)
        probe.assert_called_once_with(
            "https://provider.example/v1",
            "synthetic-key",
            "configured-model",
            protocol="openai-compatible-chat",
            allow_insecure_http=False,
        )
        self.assertIn("TRANSLATORAI_API_TEST_OK", output.getvalue())
        self.assertNotIn("synthetic-key", output.getvalue())
        self.assertIn("request-1", output.getvalue())

    def test_confirmed_external_connection_stays_in_menu_when_safety_blocks(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "configured-model",
                    "protocol": "openai-compatible-chat",
                }
            },
            {"INITIAL_MODEL": "main"},
            "",
            {},
            {"main": "synthetic-key"},
            None,
        )
        output = StringIO()
        with (
            patch("scripts.configure_api_pool._select_api", return_value="main"),
            patch("builtins.input", return_value="yes"),
            patch("api_pool_probe.build_opener") as transport,
            redirect_stdout(output),
        ):
            returned = _test_api_connection(None, settings)

        self.assertIs(returned, settings)
        transport.assert_not_called()
        self.assertIn("安全门禁", output.getvalue())
        self.assertIn("未发送", output.getvalue())
        self.assertNotIn("synthetic-key", output.getvalue())
        self.assertNotIn("endpoint 已接受", output.getvalue())

    def test_confirmed_saved_https_probe_sends_only_fixed_generation_payload(self):
        slot = "main"
        route = {
            "base_url": "https://provider.example/v1",
            "model": "configured-model",
            "protocol": "openai-compatible-chat",
            "profile_sha256": "1" * 64,
        }
        output = StringIO()
        with (
            patch("scripts.configure_api_pool.load_api_profile_routes", return_value={slot: route}),
            patch("scripts.configure_api_pool.load_profile_credential", return_value="synthetic-key") as credential,
            patch("builtins.input", return_value="yes"),
            patch("api_pool_probe.build_opener") as build_opener,
            redirect_stdout(output),
        ):
            response = build_opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps({
                "choices": [{
                    "message": {"content": "TRANSLATORAI_API_TEST_OK"},
                    "finish_reason": "stop",
                }],
                "usage": {"prompt_tokens": 5, "completion_tokens": 2},
            }).encode("utf-8")
            response.headers = {}
            returned = configure_api_pool_main(["--probe-saved", slot])

        self.assertEqual(returned, 0)
        credential.assert_called_once()
        self.assertEqual(credential.call_args.kwargs["expected_profile_sha256"], route["profile_sha256"])
        send = build_opener.return_value.open
        send.assert_called_once()
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, "https://provider.example/v1/chat/completions")
        self.assertEqual(json.loads(request.data), {
            "model": route["model"],
            "messages": [{"role": "user", "content": "Reply with exactly: TRANSLATORAI_API_TEST_OK"}],
            "temperature": 0,
            "max_tokens": 512,
        })
        self.assertIn("输入 token=5", output.getvalue())
        self.assertIn("固定应答=匹配", output.getvalue())
        self.assertNotIn("TRANSLATORAI_API_TEST_OK", output.getvalue())
        self.assertNotIn("synthetic-key", output.getvalue())

    def test_fixed_probe_option_cannot_send_modified_payload_or_use_external_http(self):
        with patch("api_pool_probe.build_opener") as transport:
            with self.assertRaises(ContentSafetyReviewRequired):
                _request_json(
                    "https://provider.example/v1",
                    "synthetic-key",
                    protocol="openai-compatible-chat",
                    operation="generate",
                    payload={"model": "model-id", "messages": [{"role": "user", "content": "other input"}]},
                    synthetic_model="model-id",
                )
            with self.assertRaises(ContentSafetyReviewRequired):
                test_generation(
                    "http://provider.example/v1",
                    "synthetic-key",
                    "model-id",
                    allow_insecure_http=True,
                    confirmed_fixed_probe=True,
                )
        transport.assert_not_called()

    def test_saved_probe_cancellation_and_stale_profile_stop_before_transport(self):
        route = {
            "base_url": "https://provider.example/v1",
            "model": "configured-model",
            "protocol": "openai-compatible-chat",
            "profile_sha256": "1" * 64,
        }
        for confirmation, exit_code in (("no", 0), ("yes", 1)):
            with (
                self.subTest(confirmation=confirmation),
                patch("scripts.configure_api_pool.load_api_profile_routes", return_value={"main": route}),
                patch("scripts.configure_api_pool.load_profile_credential", side_effect=ValueError) as credential,
                patch("builtins.input", return_value=confirmation),
                patch("api_pool_probe.build_opener") as transport,
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(configure_api_pool_main(["--probe-saved", "main"]), exit_code)
                self.assertEqual(credential.call_count, int(confirmation == "yes"))
                transport.assert_not_called()

    def test_saved_probe_reports_response_stage_without_response_content(self):
        route = {
            "base_url": "https://provider.example/v1",
            "model": "configured-model",
            "protocol": "openai-compatible-chat",
            "profile_sha256": "1" * 64,
        }
        for body, stage in (
            (b"raw-response-body", "json_decode"),
            (b'["raw-response-body"]', "json_object"),
            (b'{"message":"raw-response-body"}', "generation_protocol.missing_choice"),
            (
                b'{"choices":[{"finish_reason":"length","message":{"content":""}}]}',
                "generation_protocol.output_limit",
            ),
            (
                b'{"choices":[{"finish_reason":"stop","message":{"content":"raw-response-body"}}]}',
                "固定应答=不匹配",
            ),
        ):
            output = StringIO()
            with (
                self.subTest(stage=stage),
                patch("scripts.configure_api_pool.load_api_profile_routes", return_value={"main": route}),
                patch("scripts.configure_api_pool.load_profile_credential", return_value="synthetic-key"),
                patch("builtins.input", return_value="yes"),
                patch("api_pool_probe.build_opener") as opener,
                redirect_stdout(output),
            ):
                opener.return_value.open.return_value.__enter__.return_value.read.return_value = body
                self.assertEqual(configure_api_pool_main(["--probe-saved", "main"]), 1)
                opener.return_value.open.assert_called_once()
                self.assertIn(stage, output.getvalue())
                self.assertNotIn("raw-response-body", output.getvalue())

    def test_confirmed_connection_action_uses_loopback_and_hides_response_body(self):
        self._respond_json(
            "POST",
            "/v1/chat/completions",
            {
                "id": "response-1",
                "model": "reported-model",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "must-not-appear-in-output",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 6, "completion_tokens": 1},
            },
            headers={"X-Request-ID": "request-1"},
        )
        pool = {
            "main": {
                "base_url": self.base_url,
                "model": "configured-model",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
                "protocol": "openai-compatible-chat",
            }
        }
        assignments = {
            role: "main"
            for role in (
                "ANNOTATION_MODEL",
                "KNOWLEDGE_MODEL",
                "INITIAL_MODEL",
                "PROOFREAD_MODEL",
                "REFLECTION_MODEL",
                "STYLE_MODEL",
            )
        }
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        }
        vault = {}
        output = StringIO()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ), patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ), patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-key"},
                    validate_provider_base_url,
                    path=path,
                    profile_version=6,
                )
                settings = load_profile(validate_provider_base_url, path=path)
                original_profile = path.read_bytes()
                with patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("test", "main", "use"),
                ) as select, patch(
                    "builtins.input",
                    return_value="yes",
                ), redirect_stdout(output):
                    returned = _manage_saved_profile(path, settings)

                self.assertIs(returned, settings)
                self.assertEqual(select.call_count, 3)
                self.assertEqual(path.read_bytes(), original_profile)
                self.assertNotIn(b"synthetic-key", original_profile)

        self.assertEqual(len(self.server.requests), 1)
        method, request_path, authorization, body = self.server.requests[0]
        request = json.loads(body)
        self.assertEqual(method, "POST")
        self.assertEqual(request_path, "/v1/chat/completions")
        self.assertEqual(authorization, "Bearer synthetic-key")
        self.assertEqual(request["model"], "configured-model")
        self.assertEqual(
            request["messages"],
            [
                {
                    "role": "user",
                    "content": "Reply with exactly: TRANSLATORAI_API_TEST_OK",
                }
            ],
        )
        rendered = output.getvalue()
        self.assertIn("request-1", rendered)
        self.assertIn("reported-model", rendered)
        self.assertNotIn("synthetic-key", rendered)
        self.assertNotIn("must-not-appear-in-output", rendered)

    def test_declined_connection_test_does_not_send_request(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "configured-model",
                    "protocol": "openai-compatible-chat",
                }
            },
            {},
            "",
            {},
            {"main": "synthetic-key"},
            None,
        )
        with patch(
            "scripts.configure_api_pool._select_api",
            return_value="main",
        ), patch(
            "scripts.configure_api_pool.probe_generation",
        ) as probe, patch(
            "builtins.input",
            return_value="no",
        ), redirect_stdout(StringIO()):
            returned = _test_api_connection(None, settings)

        self.assertIs(returned, settings)
        probe.assert_not_called()

    def test_new_api_probe_menu_defaults_to_no_network(self):
        settings = (
            {
                "main": {
                    "base_url": "https://provider.example/v1",
                    "model": "configured-model",
                    "protocol": "openai-compatible-chat",
                }
            },
            {},
            "",
            {},
            {"main": "synthetic-key"},
            None,
        )
        with patch(
            "scripts.configure_api_pool.fetch_api_models",
        ) as catalog, patch(
            "scripts.configure_api_pool.probe_generation",
        ) as probe, patch(
            "builtins.input",
            return_value="",
        ) as input_fn, redirect_stdout(StringIO()), force_line_mode():
            returned = _new_api_probe_menu(settings)

        self.assertIs(returned, settings)
        input_fn.assert_called_once()
        catalog.assert_not_called()
        probe.assert_not_called()

    def test_new_api_probe_menu_queries_and_tests_before_profile_save(self):
        self._respond_json(
            "GET",
            "/v1/models",
            {"data": [{"id": "selected-model"}]},
        )
        self._respond_json(
            "POST",
            "/v1/chat/completions",
            {
                "id": "response-1",
                "model": "reported-model",
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "must-not-appear-in-output",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 6, "completion_tokens": 1},
            },
            headers={"X-Request-ID": "request-1"},
        )
        settings = (
            {
                "main": {
                    "base_url": self.base_url,
                    "model": "configured-model",
                    "protocol": "openai-compatible-chat",
                    "model_origin_class": "unknown",
                    "model_producer": "",
                    "model_origin_evidence": "",
                    "model_origin_verified_at": "",
                }
            },
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text", "book_knowledge"]},
            {"main": "synthetic-key"},
            None,
        )
        output = StringIO()
        selections = (
            "models",
            "main",
            ("model", "selected-model"),
            "test",
            "main",
            "continue",
        )
        with (
            patch(
                "scripts.configure_api_pool.select_option",
                side_effect=selections,
            ) as select,
            patch("scripts.configure_api_pool.save_profile") as save,
            patch("builtins.input", side_effect=("yes", "yes", "yes")),
            redirect_stdout(output),
            force_line_mode(),
        ):
            updated = _new_api_probe_menu(settings)

        self.assertEqual(select.call_count, len(selections))
        save.assert_not_called()
        self.assertEqual(settings[0]["main"]["model"], "configured-model")
        self.assertEqual(updated[0]["main"]["model"], "selected-model")
        self.assertEqual(updated[0]["main"]["model_origin_class"], "unknown")
        self.assertIs(updated[1], settings[1])
        self.assertIs(updated[3], settings[3])
        self.assertIs(updated[4], settings[4])
        self.assertEqual(
            [request[:3] for request in self.server.requests],
            [
                ("GET", "/v1/models", "Bearer synthetic-key"),
                ("POST", "/v1/chat/completions", "Bearer synthetic-key"),
            ],
        )
        chat_request = json.loads(self.server.requests[1][3])
        self.assertEqual(chat_request["model"], "selected-model")
        self.assertEqual(
            chat_request["messages"],
            [
                {
                    "role": "user",
                    "content": "Reply with exactly: TRANSLATORAI_API_TEST_OK",
                }
            ],
        )
        rendered = output.getvalue()
        self.assertIn("request-1", rendered)
        self.assertNotIn("synthetic-key", rendered)
        self.assertNotIn("must-not-appear-in-output", rendered)

if __name__ == "__main__":
    unittest.main()
