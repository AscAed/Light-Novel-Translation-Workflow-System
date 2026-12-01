import asyncio
import json
import os
import tempfile
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import api_pool_runtime
import api_pool_store
from api_pool_runtime import resolve_runtime_reasoning_effort
from pipeline import UnifiedAgent, validate_provider_base_url
from scripts.configure_api_pool import ROLES, _minimum_grants
from model_capability_store import (
    endpoint_fingerprint,
    save_registry,
    unknown_reasoning_capability,
)


class _ReasoningLoopbackHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.append((self.path, json.loads(body)))
        responses = {
            "/v1/chat/completions": {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": "ok"},
                    }
                ]
            },
            "/v1/responses": {
                "status": "completed",
                "output_text": "ok",
            },
            "/v1/messages": {
                "content": [{"type": "text", "text": "ok"}],
                "stop_reason": "end_turn",
            },
            "/v1/interactions": {
                "status": "completed",
                "output_text": "ok",
            },
        }
        payload = json.dumps(responses[self.path]).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _format, *_args):
        return


@contextmanager
def _reasoning_loopback_server():
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        _ReasoningLoopbackHandler,
    )
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


_PROTOCOL_FIELDS = {
    "openai-compatible-chat": "reasoning_effort",
    "openai-responses": "reasoning.effort",
    "anthropic-messages": "output_config.effort",
    "google-interactions": "generation_config.thinking_level",
}


def _record(
    protocol,
    endpoint,
    *,
    provider_id="pool-main",
    model_id="synthetic-model",
    high_value="high",
):
    return {
        "provider_id": provider_id,
        "request_model_id": model_id,
        "endpoint_sha256": endpoint_fingerprint(endpoint),
        "protocol": protocol,
        "tokenizer_path": "",
        "tokenizer_sha256": "",
        "context_window_tokens": None,
        "max_output_tokens": None,
        "source_kind": "official_docs",
        "source_reference": "https://provider.example/model-capabilities",
        "source_checked_at": "2026-11-28",
        "reasoning": {
            "status": "supported",
            "native_field": _PROTOCOL_FIELDS[protocol],
            "intent_values": {
                "light": "low",
                "medium": "medium",
                "high": high_value,
                "extra_high": (
                    "xhigh" if protocol == "google-interactions" else "max"
                ),
            },
            "evidence_level": "documentation",
        },
    }


class ModelReasoningRuntimeTests(unittest.TestCase):
    def _environment(self, profile_path, intent="high"):
        return {
            "TRANSLATORAI_API_PROFILE_PATH": str(profile_path),
            "TRANSLATORAI_API_PROFILE_SHA256": "a" * 64,
            "TRANSLATORAI_REASONING_INTENTS": json.dumps(
                {"INITIAL_MODEL": intent}
            ),
        }

    def _resolve(self, environment, **overrides):
        route = {
            "role": "INITIAL_MODEL",
            "provider_id": "pool-main",
            "request_model": "synthetic-model",
            "endpoint": "https://provider.example/v1",
            "protocol": "openai-compatible-chat",
            "environment": environment,
        }
        route.update(overrides)
        return resolve_runtime_reasoning_effort(**route)

    def test_only_exact_evidenced_routes_receive_native_reasoning(self):
        for protocol in _PROTOCOL_FIELDS:
            with self.subTest(protocol=protocol), tempfile.TemporaryDirectory() as directory:
                profile_path = Path(directory) / "api-pool.json"
                endpoint = "https://provider.example/v1"
                capability_path = profile_path.with_name(
                    "model-capabilities.json"
                )
                save_registry([_record(protocol, endpoint)], capability_path)
                environment = self._environment(profile_path)

                with patch(
                    "api_pool_runtime.get_profile_digest",
                    return_value="a" * 64,
                ):
                    value = self._resolve(
                        environment,
                        protocol=protocol,
                    )

                self.assertEqual(value, "high")

    def test_google_extra_high_intent_maps_to_supported_native_xhigh(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            endpoint = "https://provider.example/v1"
            save_registry(
                [_record("google-interactions", endpoint)],
                profile_path.with_name("model-capabilities.json"),
            )
            environment = self._environment(
                profile_path,
                intent="extra_high",
            )

            with patch(
                "api_pool_runtime.get_profile_digest",
                return_value="a" * 64,
            ):
                value = self._resolve(
                    environment,
                    protocol="google-interactions",
                )

        self.assertEqual(value, "xhigh")

    def test_saved_profile_and_capability_registry_drive_four_protocol_loopback(self):
        expected_fields = {
            "openai-compatible-chat": ("reasoning_effort", "high"),
            "openai-responses": ("reasoning", {"effort": "high"}),
            "anthropic-messages": (
                "output_config",
                {"effort": "high"},
            ),
            "google-interactions": (
                "generation_config",
                {
                    "temperature": 0.1,
                    "top_p": 1.0,
                    "max_output_tokens": 4096,
                    "thinking_level": "high",
                },
            ),
        }
        for protocol, (field, expected) in expected_fields.items():
            with self.subTest(protocol=protocol), tempfile.TemporaryDirectory() as directory:
                with _reasoning_loopback_server() as server:
                    endpoint = (
                        f"http://127.0.0.1:{server.server_port}/v1"
                    )
                    profile_path = Path(directory) / "api-pool.json"
                    capability_path = profile_path.with_name(
                        "model-capabilities.json"
                    )
                    pool = {
                        "main": {
                            "base_url": endpoint,
                            "model": "synthetic-model",
                            "protocol": protocol,
                            "model_origin_class": "unknown",
                            "model_producer": "",
                            "model_origin_evidence": "",
                            "model_origin_verified_at": "",
                        }
                    }
                    assignments = {
                        role: "main" for role, _, _ in ROLES
                    }
                    grants = _minimum_grants(
                        assignments,
                        "",
                        version=15,
                    )
                    credential_vault = {}
                    with patch(
                        "api_pool_store.write_secret",
                        side_effect=lambda reference, value: (
                            credential_vault.__setitem__(reference, value)
                        ),
                    ), patch(
                        "api_pool_store.read_secret",
                        side_effect=lambda reference: credential_vault[reference],
                    ), patch(
                        "api_pool_store.delete_secret",
                        side_effect=lambda reference: credential_vault.pop(
                            reference,
                            None,
                        ),
                    ):
                        api_pool_store.save_profile(
                            pool,
                            assignments,
                            "",
                            grants,
                            {"main": "synthetic-key"},
                            validate_provider_base_url,
                            reasoning_intents={"INITIAL_MODEL": "high"},
                            path=profile_path,
                        )
                        profile_digest = api_pool_store.get_profile_digest(
                            path=profile_path
                        )
                        runtime_environment = (
                            api_pool_runtime.load_saved_provider_environment(
                                path=profile_path,
                                base_environment={
                                    "NO_PROXY": "127.0.0.1,localhost",
                                    "no_proxy": "127.0.0.1,localhost",
                                },
                                include_embedding_credentials=False,
                                include_decision_credentials=False,
                            )
                        )
                    save_registry(
                        [_record(protocol, endpoint)],
                        capability_path,
                    )
                    self.assertEqual(
                        api_pool_store.get_profile_version(path=profile_path),
                        15,
                    )
                    self.assertEqual(
                        api_pool_store.get_profile_reasoning_intents(
                            path=profile_path
                        ),
                        {"INITIAL_MODEL": "high"},
                    )
                    self.assertEqual(
                        runtime_environment[
                            "TRANSLATORAI_API_PROFILE_SHA256"
                        ],
                        profile_digest,
                    )
                    self.assertNotIn(
                        "synthetic-key",
                        profile_path.read_text(encoding="utf-8"),
                    )

                    def load_synthetic_credential(
                        binding,
                        *,
                        path,
                        expected_profile_sha256,
                        slot=None,
                    ):
                        self.assertEqual(binding, "pool")
                        self.assertEqual(slot.casefold(), "main")
                        self.assertEqual(path, str(profile_path))
                        self.assertEqual(
                            expected_profile_sha256,
                            profile_digest,
                        )
                        return "synthetic-key"

                    with patch.dict(
                        os.environ,
                        runtime_environment,
                        clear=True,
                    ), patch(
                        "api_pool_runtime.load_profile_credential",
                        side_effect=load_synthetic_credential,
                    ):
                        result = asyncio.run(
                            UnifiedAgent(
                                "pool:main",
                                "synthetic system",
                                data_categories=[],
                                reasoning_role="INITIAL_MODEL",
                            )._call_primary(
                                "synthetic prompt",
                                "synthetic system",
                                max_retries=0,
                            )
                        )

                    self.assertEqual(result, "ok")
                    self.assertEqual(len(server.requests), 1)
                    path, payload = server.requests[0]
                    self.assertEqual(
                        path,
                        {
                            "openai-compatible-chat": "/v1/chat/completions",
                            "openai-responses": "/v1/responses",
                            "anthropic-messages": "/v1/messages",
                            "google-interactions": "/v1/interactions",
                        }[protocol],
                    )
                    self.assertEqual(payload[field], expected)
                    self.assertEqual(payload["model"], "synthetic-model")

                    unknown = _record(protocol, endpoint)
                    unknown["reasoning"] = unknown_reasoning_capability()
                    save_registry([unknown], capability_path)
                    server.requests.clear()
                    with patch.dict(
                        os.environ,
                        runtime_environment,
                        clear=True,
                    ), patch(
                        "api_pool_runtime.load_profile_credential",
                        side_effect=load_synthetic_credential,
                    ):
                        result = asyncio.run(
                            UnifiedAgent(
                                "pool:main",
                                "synthetic system",
                                data_categories=[],
                                reasoning_role="INITIAL_MODEL",
                            )._call_primary(
                                "synthetic prompt",
                                "synthetic system",
                                max_retries=0,
                            )
                        )

                    self.assertEqual(result, "ok")
                    self.assertEqual(len(server.requests), 1)
                    _, payload = server.requests[0]
                    self.assertNotIn("reasoning_effort", payload)
                    self.assertNotIn("reasoning", payload)
                    if protocol == "anthropic-messages":
                        self.assertNotIn("effort", payload.get("output_config", {}))
                    if protocol == "google-interactions":
                        self.assertNotIn(
                            "thinking_level",
                            payload.get("generation_config", {}),
                        )

    def test_provider_model_endpoint_and_protocol_mismatches_omit_native_value(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            endpoint = "https://provider.example/v1"
            save_registry(
                [_record("openai-compatible-chat", endpoint)],
                profile_path.with_name("model-capabilities.json"),
            )
            environment = self._environment(profile_path)
            mismatches = (
                {"provider_id": "pool-other"},
                {"request_model": "different-model"},
                {"endpoint": "https://provider.example/v2"},
                {"protocol": "openai-responses"},
            )

            with patch(
                "api_pool_runtime.get_profile_digest",
                return_value="a" * 64,
            ):
                for mismatch in mismatches:
                    with self.subTest(mismatch=mismatch):
                        self.assertIsNone(
                            self._resolve(environment, **mismatch)
                        )

    def test_fallback_route_uses_its_own_capability_record(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            primary = _record(
                "openai-compatible-chat",
                "https://provider.example/v1",
            )
            fallback = _record(
                "openai-compatible-chat",
                "https://backup.example/v1",
                provider_id="pool-backup",
                model_id="backup-model",
                high_value="medium",
            )
            save_registry(
                [primary, fallback],
                profile_path.with_name("model-capabilities.json"),
            )
            environment = self._environment(profile_path)

            with patch(
                "api_pool_runtime.get_profile_digest",
                return_value="a" * 64,
            ):
                primary_value = self._resolve(environment)
                fallback_value = self._resolve(
                    environment,
                    provider_id="pool-backup",
                    request_model="backup-model",
                    endpoint="https://backup.example/v1",
                )

        self.assertEqual(primary_value, "high")
        self.assertEqual(fallback_value, "medium")

    def test_unknown_unsupported_and_unmapped_capabilities_omit_native_value(self):
        endpoint = "https://provider.example/v1"
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            capability_path = profile_path.with_name(
                "model-capabilities.json"
            )
            base = _record("openai-compatible-chat", endpoint)
            unknown = {
                **base,
                "reasoning": unknown_reasoning_capability(),
            }
            unsupported = {
                **base,
                "reasoning": {
                    "status": "unsupported",
                    "native_field": "",
                    "intent_values": unknown_reasoning_capability()[
                        "intent_values"
                    ],
                    "evidence_level": "documentation",
                },
            }
            unmapped = {
                **base,
                "reasoning": {
                    **base["reasoning"],
                    "intent_values": {
                        **base["reasoning"]["intent_values"],
                        "high": None,
                    },
                },
            }
            environment = self._environment(profile_path)

            for record in (unknown, unsupported, unmapped):
                with self.subTest(status=record["reasoning"]["status"]):
                    save_registry([record], capability_path)
                    with patch(
                        "api_pool_runtime.get_profile_digest",
                        return_value="a" * 64,
                    ):
                        self.assertIsNone(self._resolve(environment))

    def test_owner_declaration_alone_is_not_runtime_evidence(self):
        endpoint = "https://provider.example/v1"
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            record = _record("openai-compatible-chat", endpoint)
            record["reasoning"]["evidence_level"] = "owner_declared"
            save_registry(
                [record],
                profile_path.with_name("model-capabilities.json"),
            )
            environment = self._environment(profile_path)

            with patch(
                "api_pool_runtime.get_profile_digest",
                return_value="a" * 64,
            ):
                self.assertIsNone(self._resolve(environment))

    def test_missing_role_intent_does_not_read_capability_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            environment = self._environment(
                Path(directory) / "api-pool.json",
                intent="medium",
            )
            with patch(
                "api_pool_runtime.get_profile_digest",
                return_value="a" * 64,
            ), patch(
                "model_capability_store.load_registry",
                side_effect=AssertionError("no intent means no lookup"),
            ):
                self.assertIsNone(
                    self._resolve(
                        environment,
                        role="STYLE_MODEL",
                    )
                )

    def test_profile_change_rejects_stale_runtime_intent(self):
        with tempfile.TemporaryDirectory() as directory:
            environment = self._environment(
                Path(directory) / "api-pool.json"
            )
            with patch(
                "api_pool_runtime.get_profile_digest",
                return_value="b" * 64,
            ):
                with self.assertRaisesRegex(ValueError, "配置在本次运行期间已更改"):
                    self._resolve(environment)
