import json
import os
import threading
import time
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from api_protocol_client import (
    ApiProtocolClient,
    ApiProtocolResponseError,
    ApiProtocolStatusError,
)
from api_protocols import (
    ANTHROPIC_API_VERSION,
    build_generation_request,
    extract_model_ids,
    generation_endpoint,
    models_endpoint,
    parse_generation_response,
    protocol_headers,
)


_SCHEMA = {
    "type": "object",
    "properties": {"translations": {"type": "array"}},
    "required": ["translations"],
}


class ApiProtocolContractTests(unittest.TestCase):
    def test_generation_and_model_endpoints_cover_all_supported_protocols(self):
        cases = (
            (
                "openai-compatible-chat",
                "https://provider.test/v1",
                "https://provider.test/v1/chat/completions",
                "https://provider.test/v1/models",
            ),
            (
                "openai-responses",
                "https://provider.test/v1",
                "https://provider.test/v1/responses",
                "https://provider.test/v1/models",
            ),
            (
                "anthropic-messages",
                "https://api.anthropic.com/v1",
                "https://api.anthropic.com/v1/messages",
                "https://api.anthropic.com/v1/models",
            ),
            (
                "google-interactions",
                "https://generativelanguage.googleapis.com",
                "https://generativelanguage.googleapis.com/v1/interactions",
                "https://generativelanguage.googleapis.com/v1beta/models",
            ),
        )
        for protocol, base_url, generation, models in cases:
            with self.subTest(protocol=protocol):
                self.assertEqual(
                    generation_endpoint(base_url, protocol),
                    generation,
                )
                self.assertEqual(models_endpoint(base_url, protocol), models)

    def test_explicit_operation_paths_are_reduced_before_model_path_is_added(self):
        cases = (
            (
                "openai-compatible-chat",
                "https://provider.test/v1/chat/completions",
                "https://provider.test/v1/models",
            ),
            (
                "openai-responses",
                "https://provider.test/v1/responses",
                "https://provider.test/v1/models",
            ),
            (
                "anthropic-messages",
                "https://api.anthropic.com/v1/messages",
                "https://api.anthropic.com/v1/models",
            ),
            (
                "google-interactions",
                "https://generativelanguage.googleapis.com/v1beta/interactions",
                "https://generativelanguage.googleapis.com/v1beta/models",
            ),
        )
        for protocol, endpoint, expected in cases:
            with self.subTest(protocol=protocol):
                self.assertEqual(models_endpoint(endpoint, protocol), expected)

    def test_google_honors_an_explicit_beta_base_url(self):
        base_url = "https://generativelanguage.googleapis.com/v1beta"
        self.assertEqual(
            generation_endpoint(base_url, "google-interactions"),
            f"{base_url}/interactions",
        )
        self.assertEqual(
            models_endpoint(base_url, "google-interactions"),
            f"{base_url}/models",
        )

    def test_google_defaults_to_stable_interactions_and_beta_models_paths(self):
        base_url = "https://generativelanguage.googleapis.com"
        self.assertEqual(
            generation_endpoint(base_url, "google-interactions"),
            f"{base_url}/v1/interactions",
        )
        self.assertEqual(
            models_endpoint(base_url, "google-interactions"),
            f"{base_url}/v1beta/models",
        )

    def test_google_honors_stable_interactions_and_beta_models_paths(self):
        base_url = "https://generativelanguage.googleapis.com/v1"
        self.assertEqual(
            generation_endpoint(base_url, "google-interactions"),
            f"{base_url}/interactions",
        )
        self.assertEqual(
            models_endpoint(base_url, "google-interactions"),
            "https://generativelanguage.googleapis.com/v1beta/models",
        )

    def test_protocol_headers_use_provider_specific_authentication(self):
        self.assertEqual(
            protocol_headers("openai-responses", "synthetic-key")[
                "Authorization"
            ],
            "Bearer synthetic-key",
        )
        anthropic_headers = protocol_headers(
            "anthropic-messages",
            "synthetic-key",
        )
        self.assertEqual(anthropic_headers["x-api-key"], "synthetic-key")
        self.assertEqual(
            anthropic_headers["anthropic-version"],
            ANTHROPIC_API_VERSION,
        )
        self.assertEqual(
            protocol_headers("google-interactions", "synthetic-key")[
                "x-goog-api-key"
            ],
            "synthetic-key",
        )

    def test_setup_wizard_offers_the_selected_generation_protocols(self):
        from api_protocols import (
            GENERATION_PROTOCOL_LABELS,
            SUPPORTED_GENERATION_PROTOCOLS,
        )
        from scripts.configure_api_pool import _select_generation_protocol

        with patch(
            "scripts.configure_api_pool.select_option",
            return_value="google-interactions",
        ) as select:
            selected = _select_generation_protocol()

        self.assertEqual(selected, "google-interactions")
        offered = select.call_args.args[1]
        self.assertEqual(
            offered,
            tuple(
                (protocol, GENERATION_PROTOCOL_LABELS[protocol])
                for protocol in SUPPORTED_GENERATION_PROTOCOLS
            ),
        )

    def test_request_mappings_preserve_text_history_and_json_schema(self):
        messages = [
            {"role": "system", "content": "Translate faithfully."},
            {"role": "user", "content": "First passage."},
            {"role": "assistant", "content": "First translation."},
            {"role": "user", "content": "Second passage."},
        ]
        options = {
            "model": "synthetic-model",
            "messages": messages,
            "temperature": 0.2,
            "top_p": 0.9,
            "max_tokens": 256,
            "response_format": {"type": "json_object"},
            "response_schema": _SCHEMA,
        }

        responses = build_generation_request("openai-responses", **options)
        self.assertEqual(responses["instructions"], "Translate faithfully.")
        self.assertNotIn("reasoning", responses)
        self.assertEqual(
            responses["input"],
            [
                {"role": "user", "content": "First passage."},
                {"role": "assistant", "content": "First translation."},
                {"role": "user", "content": "Second passage."},
            ],
        )
        self.assertEqual(responses["max_output_tokens"], 256)
        self.assertEqual(responses["text"]["format"]["schema"], _SCHEMA)

        anthropic = build_generation_request(
            "anthropic-messages",
            **options,
        )
        self.assertEqual(anthropic["system"], "Translate faithfully.")
        self.assertEqual(anthropic["max_tokens"], 256)
        self.assertNotIn("temperature", anthropic)
        self.assertNotIn("top_p", anthropic)
        self.assertEqual(
            anthropic["output_config"]["format"]["schema"],
            _SCHEMA,
        )
        self.assertEqual(
            [message["role"] for message in anthropic["messages"]],
            ["user", "assistant", "user"],
        )

        google = build_generation_request("google-interactions", **options)
        self.assertEqual(google["system_instruction"], "Translate faithfully.")
        self.assertFalse(google["store"])
        self.assertEqual(
            [step["type"] for step in google["input"]],
            ["user_input", "model_output", "user_input"],
        )
        self.assertEqual(
            google["generation_config"]["max_output_tokens"],
            256,
        )
        self.assertNotIn("thinking_level", google["generation_config"])
        self.assertEqual(google["response_format"]["schema"], _SCHEMA)

    def test_native_reasoning_effort_maps_to_protocol_specific_fields(self):
        messages = [{"role": "user", "content": "Translate this."}]
        for protocol, field, expected in (
            (
                "openai-compatible-chat",
                "reasoning_effort",
                "high",
            ),
            (
                "openai-responses",
                "reasoning",
                {"effort": "high"},
            ),
        ):
            with self.subTest(protocol=protocol):
                payload = build_generation_request(
                    protocol,
                    model="synthetic-model",
                    messages=messages,
                    native_reasoning_effort="high",
                )
                self.assertEqual(payload[field], expected)

        anthropic = build_generation_request(
            "anthropic-messages",
            model="synthetic-model",
            messages=messages,
            response_format={"type": "json_object"},
            response_schema=_SCHEMA,
            native_reasoning_effort="high",
        )
        self.assertEqual(
            anthropic["output_config"],
            {
                "format": {"type": "json_schema", "schema": _SCHEMA},
                "effort": "high",
            },
        )

        google = build_generation_request(
            "google-interactions",
            model="synthetic-model",
            messages=messages,
            max_tokens=32,
            native_reasoning_effort="high",
        )
        self.assertEqual(
            google["generation_config"],
            {"max_output_tokens": 32, "thinking_level": "high"},
        )

    def test_native_reasoning_effort_rejects_unvalidated_values(self):
        for value in ("", " high", "high\n", "x" * 33, 1, True):
            with self.subTest(value=value), self.assertRaisesRegex(
                ValueError,
                "Native reasoning effort",
            ):
                build_generation_request(
                    "google-interactions",
                    model="synthetic-model",
                    messages=[{"role": "user", "content": "synthetic"}],
                    native_reasoning_effort=value,
                )

    def test_google_interactions_rejects_non_native_thinking_level(self):
        with self.assertRaisesRegex(ValueError, "Google thinking level"):
            build_generation_request(
                "google-interactions",
                model="synthetic-model",
                messages=[{"role": "user", "content": "synthetic"}],
                native_reasoning_effort="extra_high",
            )

    def test_google_interactions_accepts_xhigh_thinking_level(self):
        payload = build_generation_request(
            "google-interactions",
            model="synthetic-model",
            messages=[{"role": "user", "content": "synthetic"}],
            native_reasoning_effort="xhigh",
        )

        self.assertEqual(
            payload["generation_config"]["thinking_level"],
            "xhigh",
        )

    def test_google_model_catalog_normalizes_names_and_pagination(self):
        ids, has_more = extract_model_ids(
            "google-interactions",
            {
                "models": [
                    {"name": "models/gemini-model"},
                    {"name": "models/gemini-model"},
                    {"name": "models/second-model"},
                ],
                "nextPageToken": "next-page",
            },
        )
        self.assertEqual(ids, ("gemini-model", "second-model"))
        self.assertTrue(has_more)

    def test_response_parsers_normalize_text_refusal_and_usage(self):
        cases = (
            (
                "openai-responses",
                {
                    "id": "response-1",
                    "status": "completed",
                    "output": [
                        {
                            "type": "message",
                            "content": [
                                {"type": "output_text", "text": "translated"},
                            ],
                        }
                    ],
                    "usage": {"input_tokens": 7, "output_tokens": 3},
                },
                "translated",
                "stop",
                7,
                3,
            ),
            (
                "anthropic-messages",
                {
                    "id": "msg-1",
                    "content": [{"type": "text", "text": "translated"}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 8, "output_tokens": 4},
                },
                "translated",
                "stop",
                8,
                4,
            ),
            (
                "google-interactions",
                {
                    "id": "interaction-1",
                    "status": "completed",
                    "steps": [
                        {
                            "type": "model_output",
                            "content": [
                                {"type": "text", "text": "translated"},
                            ],
                        }
                    ],
                    "usage": {
                        "total_input_tokens": 9,
                        "total_output_tokens": 5,
                    },
                },
                "translated",
                "stop",
                9,
                5,
            ),
        )
        for protocol, decoded, text, finish_reason, prompt, completion in cases:
            with self.subTest(protocol=protocol):
                response = parse_generation_response(protocol, decoded)
                self.assertEqual(
                    response.choices[0].message.content,
                    text,
                )
                self.assertEqual(
                    response.choices[0].finish_reason,
                    finish_reason,
                )
                self.assertEqual(response.usage.prompt_tokens, prompt)
                self.assertEqual(response.usage.completion_tokens, completion)

    def test_incomplete_and_unsupported_responses_are_rejected(self):
        cases = (
            (
                "openai-compatible-chat",
                {
                    "choices": [
                        {
                            "message": {"content": "partial"},
                            "finish_reason": "length",
                        }
                    ]
                },
            ),
            (
                "openai-compatible-chat",
                {
                    "choices": [
                        {
                            "message": {
                                "content": "partial",
                                "tool_calls": [{"type": "function"}],
                            },
                            "finish_reason": "stop",
                        }
                    ]
                },
            ),
            (
                "openai-responses",
                {
                    "status": "incomplete",
                    "incomplete_details": {"reason": "max_output_tokens"},
                    "output_text": "partial",
                },
            ),
            (
                "openai-responses",
                {
                    "status": "in_progress",
                    "output_text": "partial",
                },
            ),
            (
                "openai-responses",
                {
                    "status": "completed",
                    "output_text": "partial",
                    "output": [{"type": "function_call", "name": "search"}],
                },
            ),
            (
                "anthropic-messages",
                {
                    "content": [{"type": "text", "text": "partial"}],
                    "stop_reason": "max_tokens",
                },
            ),
            (
                "anthropic-messages",
                {
                    "content": [
                        {"type": "text", "text": "partial"},
                        {"type": "tool_use", "name": "lookup"},
                    ],
                    "stop_reason": "tool_use",
                },
            ),
            (
                "google-interactions",
                {
                    "status": "requires_continuation",
                    "output_text": "partial",
                },
            ),
            (
                "google-interactions",
                {
                    "status": "completed",
                    "output_text": "partial",
                    "output": [{"type": "function_call", "name": "lookup"}],
                },
            ),
        )
        for protocol, decoded in cases:
            with self.subTest(protocol=protocol, decoded=decoded):
                with self.assertRaises(ValueError):
                    parse_generation_response(protocol, decoded)

    def test_content_filter_responses_remain_distinguishable(self):
        cases = (
            (
                "openai-compatible-chat",
                {
                    "choices": [
                        {
                            "message": {"content": "blocked"},
                            "finish_reason": "content_filter",
                        }
                    ]
                },
            ),
            (
                "openai-responses",
                {
                    "status": "incomplete",
                    "incomplete_details": {"reason": "content_filter"},
                    "output_text": "blocked",
                },
            ),
            (
                "anthropic-messages",
                {
                    "content": [{"type": "text", "text": "blocked"}],
                    "stop_reason": "refusal",
                },
            ),
            (
                "google-interactions",
                {
                    "status": "blocked",
                    "output_text": "blocked",
                },
            ),
        )
        for protocol, decoded in cases:
            with self.subTest(protocol=protocol):
                response = parse_generation_response(protocol, decoded)
                self.assertEqual(response.choices[0].finish_reason, "content_filter")

    def test_non_text_message_content_is_rejected(self):
        with self.assertRaises(ValueError):
            build_generation_request(
                "google-interactions",
                model="synthetic-model",
                messages=[
                    {"role": "user", "content": [{"type": "image"}]},
                ],
            )


class _ProtocolHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.append(
            {
                "method": self.command,
                "path": self.path,
                "headers": dict(self.headers.items()),
                "body": body,
            }
        )
        status, response = self.server.responses.get(
            self.path,
            (404, {"error": "missing"}),
        )
        response_body = json.dumps(response).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        chunks = self.server.response_chunks.get(self.path)
        if chunks is None:
            self.wfile.write(response_body)
            return
        if b"".join(chunks) != response_body:
            raise AssertionError("Configured response chunks do not match the body.")
        for index, chunk in enumerate(chunks):
            self.wfile.write(chunk)
            self.wfile.flush()
            if index + 1 < len(chunks):
                time.sleep(0.02)

    def log_message(self, _format, *_args):
        return


@contextmanager
def _protocol_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ProtocolHandler)
    server.requests = []
    server.responses = {}
    server.response_chunks = {}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class ApiProtocolClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_chat_protocol_can_be_enabled_for_qualification_calls(self):
        with _protocol_server() as server:
            server.responses["/v1/chat/completions"] = (
                200,
                {
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"content": '{"status":"ok"}'},
                        }
                    ]
                },
            )
            client = ApiProtocolClient(
                base_url=f"http://127.0.0.1:{server.server_port}/v1",
                api_key="synthetic-key",
                protocol="openai-compatible-chat",
                timeout=2,
                max_retries=0,
                allow_chat_protocol=True,
                operation="api_l2_held_out_adjudication",
            )
            with patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK": "1",
                    "NO_PROXY": "127.0.0.1,localhost",
                    "no_proxy": "127.0.0.1,localhost",
                },
            ):
                response = await client.chat.completions.create(
                    model="synthetic-model",
                    messages=[{"role": "user", "content": "synthetic"}],
                )

        self.assertEqual(
            response.choices[0].message.content,
            '{"status":"ok"}',
        )
        self.assertEqual(server.requests[0]["path"], "/v1/chat/completions")

    async def test_response_json_is_accumulated_across_network_chunks(self):
        payload = {
            "id": "response-chunked",
            "status": "completed",
            "output_text": "chunked response",
            "usage": {"input_tokens": 4, "output_tokens": 2},
        }
        response_body = json.dumps(payload).encode("utf-8")
        with _protocol_server() as server:
            server.responses["/v1/responses"] = (200, payload)
            server.response_chunks["/v1/responses"] = [
                response_body[:7],
                response_body[7:19],
                response_body[19:],
            ]
            client = ApiProtocolClient(
                base_url=f"http://127.0.0.1:{server.server_port}/v1",
                api_key="synthetic-key",
                protocol="openai-responses",
                timeout=2,
                max_retries=0,
            )
            with patch.dict(
                os.environ,
                {
                    "NO_PROXY": "127.0.0.1,localhost",
                    "no_proxy": "127.0.0.1,localhost",
                },
            ):
                response = await client.chat.completions.create(
                    model="synthetic-model",
                    messages=[{"role": "user", "content": "synthetic"}],
                )
        self.assertEqual(
            response.choices[0].message.content,
            "chunked response",
        )

    async def test_gemini_fallback_posts_stable_interactions_contract(self):
        from pipeline import Config, UnifiedAgent

        schema = {
            "type": "object",
            "properties": {"translated": {"type": "boolean"}},
            "required": ["translated"],
        }
        with _protocol_server() as server:
            server.responses["/v1/interactions"] = (
                200,
                {
                    "id": "interaction-fallback",
                    "status": "completed",
                    "output_text": '{"translated": true}',
                    "usage": {
                        "total_input_tokens": 8,
                        "total_output_tokens": 3,
                    },
                },
            )
            base_url = f"http://127.0.0.1:{server.server_port}/v1"
            agent = UnifiedAgent(
                "deepseek-test",
                "instruction",
                response_schema=schema,
                data_categories=["source_text"],
            )

            with (
                patch.dict(
                    os.environ,
                    {
                        "NO_PROXY": "127.0.0.1,localhost",
                        "no_proxy": "127.0.0.1,localhost",
                    },
                ),
                patch.object(
                    Config,
                    "PROVIDER_DATA_POLICY",
                    {"gemini": frozenset({"source_text"})},
                ),
                patch(
                    "api_pool.model_origin_class_for_provider",
                    return_value="overseas",
                ),
                patch("pipeline.GEMINI_INTERACTIONS_BASE_URL", base_url),
                patch("pipeline.get_api_key", return_value="synthetic-key"),
            ):
                result = await agent._call_gemini("translate this", "system rules")

        self.assertEqual(result, {"translated": True})
        request = server.requests[-1]
        self.assertEqual(request["path"], "/v1/interactions")
        self.assertEqual(
            request["headers"].get("x-goog-api-key"),
            "synthetic-key",
        )
        payload = json.loads(request["body"])
        self.assertEqual(payload["model"], "gemini-3.1-flash-lite")
        self.assertFalse(payload["store"])
        self.assertEqual(payload["system_instruction"], "system rules")
        self.assertEqual(
            payload["input"],
            [
                {
                    "type": "user_input",
                    "content": [{"type": "text", "text": "translate this"}],
                }
            ],
        )
        self.assertEqual(payload["generation_config"], {"temperature": 0.1})
        self.assertEqual(
            payload["response_format"],
            {"type": "text", "mime_type": "application/json", "schema": schema},
        )

    async def test_non_chat_adapters_post_expected_contract_and_normalize_output(self):
        responses = {
            "/v1/responses": {
                "id": "response-1",
                "status": "completed",
                "output_text": "responses output",
                "usage": {"input_tokens": 4, "output_tokens": 2},
            },
            "/v1/messages": {
                "id": "message-1",
                "content": [{"type": "text", "text": "anthropic output"}],
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 5, "output_tokens": 3},
            },
            "/v1/interactions": {
                "id": "interaction-1",
                "status": "completed",
                "output_text": "google output",
                "usage": {"total_input_tokens": 6, "total_output_tokens": 4},
            },
        }
        with _protocol_server() as server:
            server.responses.update(
                {path: (200, payload) for path, payload in responses.items()}
            )
            base_url = f"http://127.0.0.1:{server.server_port}/v1"
            proxy_env = {
                "NO_PROXY": "127.0.0.1,localhost",
                "no_proxy": "127.0.0.1,localhost",
            }
            with patch.dict(os.environ, proxy_env):
                for protocol, expected_path, auth_name, auth_value in (
                    (
                        "openai-responses",
                        "/v1/responses",
                        "Authorization",
                        "Bearer synthetic-key",
                    ),
                    (
                        "anthropic-messages",
                        "/v1/messages",
                        "x-api-key",
                        "synthetic-key",
                    ),
                    (
                        "google-interactions",
                        "/v1/interactions",
                        "x-goog-api-key",
                        "synthetic-key",
                    ),
                ):
                    with self.subTest(protocol=protocol):
                        client = ApiProtocolClient(
                            base_url=base_url,
                            api_key="synthetic-key",
                            protocol=protocol,
                            timeout=2,
                            max_retries=0,
                        )
                        response = await client.chat.completions.create(
                            model="synthetic-model",
                            messages=[
                                {"role": "system", "content": "Be concise."},
                                {"role": "user", "content": "Translate this."},
                            ],
                            temperature=0,
                            max_tokens=12,
                            response_format={"type": "json_object"},
                            response_schema=_SCHEMA,
                            native_reasoning_effort="high",
                        )
                        request = server.requests[-1]
                        self.assertEqual(request["path"], expected_path)
                        self.assertEqual(
                            request["headers"].get(auth_name),
                            auth_value,
                        )
                        body = json.loads(request["body"])
                        self.assertEqual(body["model"], "synthetic-model")
                        self.assertEqual(response.choices[0].finish_reason, "stop")
                        self.assertGreater(
                            response.usage.completion_tokens,
                            0,
                        )
                        if protocol == "google-interactions":
                            self.assertFalse(body["store"])
                            self.assertEqual(
                                body["generation_config"]["thinking_level"],
                                "high",
                            )
                        if protocol == "openai-responses":
                            self.assertEqual(
                                body["reasoning"],
                                {"effort": "high"},
                            )
                        if protocol == "anthropic-messages":
                            self.assertEqual(
                                request["headers"]["anthropic-version"],
                                ANTHROPIC_API_VERSION,
                            )
                            self.assertEqual(
                                body["output_config"]["effort"],
                                "high",
                            )

    async def test_status_and_invalid_json_errors_are_bounded_and_sanitized(self):
        with _protocol_server() as server:
            base_url = f"http://127.0.0.1:{server.server_port}/v1"
            server.responses["/v1/responses"] = (
                401,
                {"error": "synthetic-key rejected"},
            )
            client = ApiProtocolClient(
                base_url=base_url,
                api_key="synthetic-key",
                protocol="openai-responses",
                timeout=2,
                max_retries=0,
            )
            request = {
                "model": "synthetic-model",
                "messages": [{"role": "user", "content": "synthetic"}],
            }
            with patch.dict(
                os.environ,
                {
                    "NO_PROXY": "127.0.0.1,localhost",
                    "no_proxy": "127.0.0.1,localhost",
                },
            ):
                with self.assertRaises(ApiProtocolStatusError) as caught:
                    await client.chat.completions.create(**request)
            self.assertEqual(caught.exception.status_code, 401)
            self.assertNotIn("synthetic-key", str(caught.exception))

            server.responses["/v1/responses"] = (200, ["invalid", "shape"])
            with patch.dict(
                os.environ,
                {
                    "NO_PROXY": "127.0.0.1,localhost",
                    "no_proxy": "127.0.0.1,localhost",
                },
            ):
                with self.assertRaises(ApiProtocolResponseError):
                    await client.chat.completions.create(**request)

    async def test_generation_request_does_not_retry_without_explicit_policy(self):
        with _protocol_server() as server:
            server.responses["/v1/responses"] = (
                503,
                {"error": "temporary synthetic failure"},
            )
            client = ApiProtocolClient(
                base_url=f"http://127.0.0.1:{server.server_port}/v1",
                api_key="synthetic-key",
                protocol="openai-responses",
                timeout=2,
            )
            request = {
                "model": "synthetic-model",
                "messages": [{"role": "user", "content": "synthetic"}],
            }
            with patch.dict(
                os.environ,
                {
                    "NO_PROXY": "127.0.0.1,localhost",
                    "no_proxy": "127.0.0.1,localhost",
                },
            ):
                with self.assertRaises(ApiProtocolStatusError):
                    await client.chat.completions.create(**request)
            self.assertEqual(len(server.requests), 1)

    async def test_retry_with_consumed_permit_is_denied_before_second_request(self):
        import hashlib
        import tempfile
        from datetime import datetime, timedelta, timezone
        from pathlib import Path

        from api_outbound_permit import (
            OutboundPermitBinding,
            bind_api_outbound_permit,
            bind_logical_api_call_intent,
            issue_api_outbound_permit,
        )
        from outbound_content_safety import ContentSafetyReviewRequired

        request = {
            "model": "synthetic-model",
            "messages": [{"role": "user", "content": "synthetic"}],
        }
        payload = build_generation_request(
            "openai-responses",
            model=request["model"],
            messages=request["messages"],
        )
        body = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")

        with _protocol_server() as server:
            endpoint = f"http://127.0.0.1:{server.server_port}/v1/responses"
            server.responses["/v1/responses"] = (
                503,
                {"error": "temporary synthetic failure"},
            )
            client = ApiProtocolClient(
                base_url=f"http://127.0.0.1:{server.server_port}/v1",
                api_key="synthetic-key",
                protocol="openai-responses",
                timeout=2,
                max_retries=1,
            )
            binding = OutboundPermitBinding(
                intent_id="run-001-protocol-retry",
                run_id="run-001",
                bundle_sha256="1" * 64,
                approval_sha256="2" * 64,
                policy_sha256="3" * 64,
                profile_sha256="4" * 64,
                provider_id="provider-test",
                endpoint=endpoint,
                protocol="openai-responses",
                model="synthetic-model",
                grant_categories=("source_text", "translation_text"),
                operation="provider_protocol_request",
                payload_sha256=hashlib.sha256(body).hexdigest(),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            )
            with tempfile.TemporaryDirectory() as temporary:
                permit = issue_api_outbound_permit(
                    binding,
                    intent_ledger=Path(temporary),
                )
                with (
                    patch.dict(
                        os.environ,
                        {
                            "NO_PROXY": "127.0.0.1,localhost",
                            "no_proxy": "127.0.0.1,localhost",
                            "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK": "",
                        },
                    ),
                    bind_api_outbound_permit(permit, binding),
                    bind_logical_api_call_intent(binding.intent_id),
                ):
                    with self.assertRaises(ContentSafetyReviewRequired) as raised:
                        await client.chat.completions.create(**request)

            self.assertEqual(len(server.requests), 1)
            self.assertEqual(
                raised.exception.reason_code,
                "api_outbound_intent_replay",
            )

    async def test_streaming_and_unknown_options_fail_before_network_access(self):
        with _protocol_server() as server:
            client = ApiProtocolClient(
                base_url=f"http://127.0.0.1:{server.server_port}/v1",
                api_key="synthetic-key",
                protocol="openai-responses",
                timeout=2,
                max_retries=0,
            )
            with self.assertRaisesRegex(ValueError, "Streaming"):
                await client.chat.completions.create(
                    model="synthetic-model",
                    messages=[{"role": "user", "content": "synthetic"}],
                    stream=True,
                )
            with self.assertRaisesRegex(ValueError, "options"):
                await client.chat.completions.create(
                    model="synthetic-model",
                    messages=[{"role": "user", "content": "synthetic"}],
                    seed=1,
                )
            self.assertEqual(server.requests, [])
