from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from api_pool import model_origin_class_for_provider
from embedding_provider import (
    embedding_identity_for_vector,
    generate_embeddings,
    is_compatible_embedding,
    validate_gemini_embedding_2_input_tokens,
)


class EmbeddingProviderTests(unittest.TestCase):
    def setUp(self):
        origin_patch = patch(
            "api_pool.model_origin_class_for_provider",
            return_value="overseas",
        )
        origin_patch.start()
        self.addCleanup(origin_patch.stop)
        self.config = {
            "provider": "embed_primary",
            "protocol": "openai-compatible",
            "base_url": "https://embed.example.test/v1",
            "model": "embed-model-v2",
        }
        self.environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(self.config),
            "TRANSLATORAI_EMBEDDING_KEY": "synthetic-secret",
        }
        self.policy = {"embed_primary": frozenset({"source_text"})}

    @staticmethod
    def _response(vectors):
        return SimpleNamespace(
            data=[
                SimpleNamespace(index=index, embedding=vector)
                for index, vector in enumerate(vectors)
            ]
        )

    def test_gemini_embedding_2_custom_dimensions_cover_the_documented_range(self):
        from embedding_provider import is_valid_gemini_embedding_dimensionality

        for dimensions in (128, 768, 1024, 3072):
            with self.subTest(dimensions=dimensions):
                self.assertTrue(
                    is_valid_gemini_embedding_dimensionality(dimensions)
                )
        for dimensions in (True, 127, 3073, 768.0, "1024"):
            with self.subTest(dimensions=dimensions):
                self.assertFalse(
                    is_valid_gemini_embedding_dimensionality(dimensions)
                )

    def test_gemini_token_preflight_returns_exact_total_after_split_validation(self):
        client = MagicMock()
        client.models.count_tokens.side_effect = (
            SimpleNamespace(total_tokens=8193),
            SimpleNamespace(total_tokens=4000),
            SimpleNamespace(total_tokens=4193),
        )

        result = validate_gemini_embedding_2_input_tokens(
            client,
            [{"text": "first"}, {"text": "second"}],
        )

        self.assertEqual(result, 8193)
        self.assertEqual(client.models.count_tokens.call_count, 3)

    def test_openai_compatible_embeddings_are_ordered_and_identity_bound(self):
        client = MagicMock()
        client.embeddings.create.return_value = SimpleNamespace(
            data=[
                SimpleNamespace(index=1, embedding=[0.0, 1.0]),
                SimpleNamespace(index=0, embedding=[1.0, 0.0]),
            ]
        )
        with patch.dict(
            os.environ,
            {**self.environment, "MOCK_SERVER_PORT": ""},
        ), patch(
            "openai.OpenAI", return_value=client
        ) as openai_client:
            vectors, identity = generate_embeddings(
                ["first", "second"],
                batch_size=2,
                api_timeout=3,
                provider_data_policy=self.policy,
            )

        self.assertEqual(vectors, [[1.0, 0.0], [0.0, 1.0]])
        self.assertEqual(
            identity,
            embedding_identity_for_vector(vectors[0], self.config),
        )
        self.assertEqual(openai_client.call_args.kwargs["api_key"], "synthetic-secret")
        self.assertEqual(
            openai_client.call_args.kwargs["base_url"],
            self.config["base_url"],
        )
        self.assertEqual(openai_client.call_args.kwargs["timeout"], 3)
        self.assertEqual(openai_client.call_args.kwargs["max_retries"], 0)
        self.assertEqual(
            client.embeddings.create.call_args.kwargs,
            {
                "model": "embed-model-v2",
                "input": ["first", "second"],
                "encoding_format": "float",
            },
        )

    def test_v5_embedding_origin_metadata_survives_activation_and_authorization(self):
        origin_fields = {
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Provider",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-23",
        }
        config = {**self.config, **origin_fields}
        client = MagicMock()
        client.embeddings.create.return_value = SimpleNamespace(
            data=[SimpleNamespace(index=0, embedding=[0.25, 0.75])]
        )
        environment = {
            **self.environment,
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
            "MOCK_SERVER_PORT": "",
        }
        with patch.dict(os.environ, environment), patch(
            "api_pool.model_origin_class_for_provider",
            wraps=model_origin_class_for_provider,
        ) as origin_lookup, patch("openai.OpenAI", return_value=client):
            vectors, identity = generate_embeddings(
                ["synthetic source"],
                provider_data_policy=self.policy,
            )

        self.assertEqual(vectors, [[0.25, 0.75]])
        self.assertEqual(identity, embedding_identity_for_vector(vectors[0], config))
        origin_lookup.assert_called_once_with("embed_primary", "embed-model-v2")

    def test_embedding_origin_metadata_must_be_complete(self):
        config = {
            **self.config,
            "model_origin_class": "overseas",
        }
        with patch.dict(
            os.environ,
            {
                **self.environment,
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "MOCK_SERVER_PORT": "",
            },
        ):
            with self.assertRaisesRegex(
                ValueError,
                "Embedding provider configuration is invalid",
            ):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy=self.policy,
                )

    def test_remote_http_embedding_requires_explicit_opt_in(self):
        config = {
            **self.config,
            "base_url": "http://embedding.example.test/v1",
            "allow_insecure_http": True,
        }
        client = MagicMock()
        client.embeddings.create.return_value = SimpleNamespace(
            data=[SimpleNamespace(index=0, embedding=[0.25, 0.75])]
        )
        with patch.dict(
            os.environ,
            {
                **self.environment,
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "MOCK_SERVER_PORT": "",
            },
        ), patch("openai.OpenAI", return_value=client) as openai_client:
            vectors, identity = generate_embeddings(
                ["synthetic source"],
                provider_data_policy=self.policy,
            )

        self.assertEqual(vectors, [[0.25, 0.75]])
        self.assertEqual(identity["provider"], "embed_primary")
        self.assertEqual(
            openai_client.call_args.kwargs["base_url"],
            config["base_url"],
        )

    def test_remote_http_embedding_is_rejected_without_opt_in(self):
        config = {
            **self.config,
            "base_url": "http://embedding.example.test/v1",
        }
        with patch.dict(
            os.environ,
            {
                **self.environment,
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "MOCK_SERVER_PORT": "",
            },
        ), patch("openai.OpenAI") as openai_client:
            with self.assertRaisesRegex(
                ValueError,
                "Non-loopback provider URLs must use HTTPS",
            ):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy=self.policy,
                )
        openai_client.assert_not_called()

    def test_openai_compatible_sdk_uses_loopback_embedding_route(self):
        captured = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                size = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(size).decode("utf-8"))
                captured.append((self.path, self.headers.get("Authorization"), payload))
                response = {
                    "object": "list",
                    "data": [
                        {
                            "object": "embedding",
                            "index": index,
                            "embedding": [float(index + 1), 0.5],
                        }
                        for index, _ in enumerate(payload["input"])
                    ],
                    "model": payload["model"],
                    "usage": {
                        "prompt_tokens": len(payload["input"]),
                        "total_tokens": len(payload["input"]),
                    },
                }
                body = json.dumps(response).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        config = {
            **self.config,
            "base_url": f"http://127.0.0.1:{server.server_address[1]}/v1",
        }
        environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
            "TRANSLATORAI_EMBEDDING_KEY": "synthetic-loopback-key",
            "MOCK_SERVER_PORT": "",
            "NO_PROXY": "127.0.0.1,localhost",
            "no_proxy": "127.0.0.1,localhost",
        }
        try:
            with patch.dict(os.environ, environment):
                vectors, identity = generate_embeddings(
                    ["one", "two"],
                    batch_size=2,
                    provider_data_policy=self.policy,
                )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(vectors, [[1.0, 0.5], [2.0, 0.5]])
        self.assertTrue(identity["endpoint_sha256"])
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0], "/v1/embeddings")
        self.assertEqual(captured[0][1], "Bearer synthetic-loopback-key")
        self.assertEqual(
            captured[0][2],
            {
                "input": ["one", "two"],
                "model": "embed-model-v2",
                "encoding_format": "float",
            },
        )

    def test_embedding_requires_provider_specific_source_authorization(self):
        environment = dict(self.environment)
        environment.pop("TRANSLATORAI_EMBEDDING_KEY")
        with patch.dict(
            os.environ,
            {**environment, "MOCK_SERVER_PORT": ""},
        ), patch(
            "api_pool_runtime.get_runtime_profile_credential"
        ) as get_key, patch("openai.OpenAI") as openai_client:
            with self.assertRaises(PermissionError):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy={"another-provider": {"source_text"}},
                )
        get_key.assert_not_called()
        openai_client.assert_not_called()

    def test_gemini_embedding_rejects_missing_grant_before_saved_key_read(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
        }
        with (
            patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                    "MOCK_SERVER_PORT": "",
                },
                clear=True,
            ),
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as get_key,
            patch("google.genai.Client") as genai_client,
        ):
            with self.assertRaises(PermissionError):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy={},
                )

        get_key.assert_not_called()
        genai_client.assert_not_called()

    def test_gemini_embedding_rejects_unknown_origin_before_saved_key_read(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
        }
        with (
            patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                    "MOCK_SERVER_PORT": "",
                },
                clear=True,
            ),
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="unknown",
            ) as origin_lookup,
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as get_key,
        ):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy={"gemini": {"source_text"}},
                )

        origin_lookup.assert_called_once_with(
            "gemini",
            "gemini-embedding-2",
        )
        get_key.assert_not_called()

    def test_configured_gemini_uses_dedicated_key_and_selected_model(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "custom-embedding-model",
            "google_data_tier": "paid",
        }
        client = MagicMock()
        client.models.count_tokens.return_value = SimpleNamespace(total_tokens=4)
        client.models.embed_content.return_value = SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.25, 0.75])]
        )
        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                "MOCK_SERVER_PORT": "",
            },
        ), patch("google.genai.Client", return_value=client) as genai_client:
            vectors, identity = generate_embeddings(
                ["synthetic source"],
                provider_data_policy={"gemini": {"source_text"}},
            )

        self.assertEqual(vectors, [[0.25, 0.75]])
        self.assertEqual(identity["model"], "custom-embedding-model")
        self.assertEqual(genai_client.call_args.kwargs["api_key"], "synthetic-gemini-key")
        self.assertEqual(
            client.models.embed_content.call_args.kwargs,
            {
                "model": "custom-embedding-model",
                "contents": ["synthetic source"],
            },
        )

    def test_unknown_google_data_tier_blocks_request_before_client_creation(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
        }
        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                "MOCK_SERVER_PORT": "",
            },
            clear=True,
        ), patch("google.genai.Client") as genai_client:
            with self.assertRaisesRegex(RuntimeError, "data tier is unknown"):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy={"gemini": {"source_text"}},
                )
        genai_client.assert_not_called()

    def test_gemini_embedding_2_batches_distinct_prefixed_contents(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        client = MagicMock()
        client.models.count_tokens.return_value = SimpleNamespace(total_tokens=12)
        client.models.embed_content.side_effect = [
            SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=[1.0, 0.0]),
                    SimpleNamespace(values=[0.0, 1.0]),
                ]
            ),
            SimpleNamespace(embeddings=[SimpleNamespace(values=[0.5, 0.5])]),
            SimpleNamespace(embeddings=[SimpleNamespace(values=[1.0, 0.0])]),
        ]
        environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
            "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
            "MOCK_SERVER_PORT": "",
        }
        with patch.dict(os.environ, environment), patch(
            "google.genai.Client", return_value=client
        ) as genai_client:
            document_vectors, document_identity = generate_embeddings(
                ["source one", "source two", "source three"],
                batch_size=2,
                provider_data_policy={"gemini": {"source_text"}},
            )
            query_vectors, query_identity = generate_embeddings(
                ["source query"],
                input_role="query",
                provider_data_policy={"gemini": {"source_text"}},
            )

        self.assertEqual(client.models.embed_content.call_count, 3)
        self.assertEqual(client.models.count_tokens.call_count, 3)
        self.assertEqual(
            client.models.count_tokens.call_args_list[0].kwargs["contents"],
            client.models.embed_content.call_args_list[0].kwargs["contents"],
        )
        for call in genai_client.call_args_list:
            self.assertEqual(
                call.kwargs["http_options"].api_version,
                "v1beta",
            )
            self.assertEqual(
                call.kwargs["http_options"].retry_options.attempts,
                1,
            )
        document_contents = client.models.embed_content.call_args_list[0].kwargs[
            "contents"
        ]
        second_document_contents = client.models.embed_content.call_args_list[
            1
        ].kwargs["contents"]
        query_contents = client.models.embed_content.call_args_list[2].kwargs[
            "contents"
        ]
        self.assertEqual(
            document_contents,
            [
                {
                    "role": "user",
                    "parts": [{"text": "title: none | text: source one"}],
                },
                {
                    "role": "user",
                    "parts": [{"text": "title: none | text: source two"}],
                },
            ],
        )
        self.assertEqual(
            second_document_contents,
            [
                {
                    "role": "user",
                    "parts": [{"text": "title: none | text: source three"}],
                }
            ],
        )
        self.assertEqual(
            query_contents,
            [
                {
                    "role": "user",
                    "parts": [{"text": "task: search result | query: source query"}],
                }
            ],
        )
        self.assertEqual(
            document_vectors,
            [[1.0, 0.0], [0.0, 1.0], [0.5, 0.5]],
        )
        self.assertEqual(query_vectors, [[1.0, 0.0]])
        self.assertEqual(document_identity["task_type"], "gemini-embedding-2-search-v1")
        self.assertEqual(document_identity, query_identity)

    def test_gemini_embedding_2_sdk_loopback_batches_distinct_content_vectors(self):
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
                if self.path.endswith(":countTokens"):
                    result = {"totalTokens": 8}
                else:
                    result = {
                        "embeddings": [
                            {"values": [0.25 + index, 0.75]}
                            for index, _ in enumerate(body.get("requests", []))
                        ]
                    }
                payload = json.dumps(result).encode("utf-8")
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

        real_client = genai.Client

        def create_loopback_client(*, api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        try:
            with patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                    "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                    "MOCK_SERVER_PORT": "",
                },
            ), patch(
                "google.genai.Client",
                side_effect=create_loopback_client,
            ):
                vectors, _ = generate_embeddings(
                    ["source one", "source two"],
                    batch_size=2,
                    provider_data_policy={"gemini": {"source_text"}},
                )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(vectors, [[0.25, 0.75], [1.25, 0.75]])
        self.assertEqual(len(requests), 2)
        count_request, request = requests
        self.assertEqual(
            count_request["path"],
            "/v1beta/models/gemini-embedding-2:countTokens",
        )
        self.assertEqual(count_request["key"], "synthetic-gemini-key")
        self.assertEqual(
            [
                item["parts"][0]["text"]
                for item in count_request["body"]["contents"]
            ],
            ["title: none | text: source one", "title: none | text: source two"],
        )
        self.assertEqual(request["key"], "synthetic-gemini-key")
        self.assertEqual(
            request["path"],
            "/v1beta/models/gemini-embedding-2:batchEmbedContents",
        )
        request_batch = request["body"].get("requests")
        self.assertIsInstance(request_batch, list)
        self.assertEqual(len(request_batch), 2)
        request_texts = [
            item["content"]["parts"][0]["text"]
            for item in request_batch
        ]
        self.assertEqual(
            request_texts,
            ["title: none | text: source one", "title: none | text: source two"],
        )
        self.assertTrue(
            all("autoTruncate" not in item for item in request_batch)
        )

    def test_gemini_embedding_2_sdk_loopback_sends_output_dimensions(self):
        requests = []
        requested_dimensions = 1024

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(body)
                if self.path.endswith(":countTokens"):
                    result = {"totalTokens": 4}
                else:
                    result = {
                        "embeddings": [
                            {"values": [0.25] * requested_dimensions}
                            for _ in body.get("requests", [])
                        ]
                    }
                payload = json.dumps(result).encode("utf-8")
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

        real_client = genai.Client

        def create_loopback_client(*, api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "output_dimensionality": requested_dimensions,
        }
        try:
            with patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                    "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                    "MOCK_SERVER_PORT": "",
                },
            ), patch(
                "google.genai.Client",
                side_effect=create_loopback_client,
            ):
                vectors, identity = generate_embeddings(
                    ["source one"],
                    provider_data_policy={"gemini": {"source_text"}},
                )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(len(requests), 2)
        self.assertIn("contents", requests[0])
        self.assertEqual(
            requests[1]["requests"][0]["outputDimensionality"],
            requested_dimensions,
        )
        self.assertNotIn(
            "autoTruncate",
            requests[1]["requests"][0],
        )
        self.assertEqual(len(vectors[0]), requested_dimensions)
        self.assertEqual(identity["dimensions"], requested_dimensions)

    def test_gemini_embedding_2_rejects_invalid_output_dimensions(self):
        for dimensions in (True, 127, 3073, "768"):
            with self.subTest(dimensions=dimensions):
                config = {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "paid",
                    "output_dimensionality": dimensions,
                }
                with patch.dict(
                    os.environ,
                    {
                        "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                        "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                        "MOCK_SERVER_PORT": "",
                    },
                ), patch("google.genai.Client") as genai_client:
                    with self.assertRaisesRegex(
                        ValueError,
                        "Embedding provider configuration is invalid",
                    ):
                        generate_embeddings(
                            ["synthetic source"],
                            provider_data_policy={"gemini": {"source_text"}},
                        )
                genai_client.assert_not_called()

    def test_gemini_embedding_2_rejects_response_dimension_mismatch(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "output_dimensionality": 768,
        }
        client = MagicMock()
        client.models.count_tokens.return_value = SimpleNamespace(total_tokens=4)
        client.models.embed_content.return_value = SimpleNamespace(
            embeddings=[SimpleNamespace(values=[0.25, 0.75])]
        )
        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                "MOCK_SERVER_PORT": "",
            },
        ), patch("google.genai.Client", return_value=client):
            with self.assertRaisesRegex(
                RuntimeError,
                "did not match the requested output dimensionality",
            ):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy={"gemini": {"source_text"}},
                )

    def test_gemini_embedding_2_rejects_reported_truncation(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        responses = (
            SimpleNamespace(
                truncated=True,
                embeddings=[SimpleNamespace(values=[0.25, 0.75])],
            ),
            SimpleNamespace(
                embeddings=[
                    SimpleNamespace(
                        values=[0.25, 0.75],
                        statistics=SimpleNamespace(truncated=True),
                    )
                ],
            ),
        )
        for response in responses:
            with self.subTest(response=response):
                client = MagicMock()
                client.models.count_tokens.return_value = SimpleNamespace(
                    total_tokens=4
                )
                client.models.embed_content.return_value = response
                with patch.dict(
                    os.environ,
                    {
                        "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                        "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                        "MOCK_SERVER_PORT": "",
                    },
                ), patch("google.genai.Client", return_value=client):
                    with self.assertRaisesRegex(RuntimeError, "truncated input"):
                        generate_embeddings(
                            ["synthetic source"],
                            provider_data_policy={"gemini": {"source_text"}},
                        )
                client.close.assert_called_once()

    def test_gemini_embedding_2_rejects_oversized_input_before_embedding(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        client = MagicMock()
        client.models.count_tokens.return_value = SimpleNamespace(
            total_tokens=8193
        )
        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                "MOCK_SERVER_PORT": "",
            },
        ), patch("google.genai.Client", return_value=client):
            with self.assertRaisesRegex(RuntimeError, "exceeds the 8192-token"):
                generate_embeddings(
                    ["synthetic oversized source"],
                    provider_data_policy={"gemini": {"source_text"}},
                )

        client.models.embed_content.assert_not_called()
        client.close.assert_called_once()

    def test_gemini_embedding_2_token_preflight_failure_fails_closed(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        client = MagicMock()
        client.models.count_tokens.side_effect = TimeoutError()
        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                "MOCK_SERVER_PORT": "",
            },
        ), patch("google.genai.Client", return_value=client):
            with self.assertRaisesRegex(RuntimeError, "token preflight failed"):
                generate_embeddings(
                    ["synthetic source"],
                    provider_data_policy={"gemini": {"source_text"}},
                )

        client.models.embed_content.assert_not_called()
        client.close.assert_called_once()

    def test_gemini_embedding_2_splits_aggregate_counts_without_splitting_vectors(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        client = MagicMock()
        client.models.count_tokens.side_effect = [
            SimpleNamespace(total_tokens=9000),
            SimpleNamespace(total_tokens=4500),
            SimpleNamespace(total_tokens=4500),
        ]
        client.models.embed_content.return_value = SimpleNamespace(
            embeddings=[
                SimpleNamespace(values=[1.0, 0.0]),
                SimpleNamespace(values=[0.0, 1.0]),
            ]
        )
        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                "MOCK_SERVER_PORT": "",
            },
        ), patch("google.genai.Client", return_value=client):
            vectors, _ = generate_embeddings(
                ["synthetic source one", "synthetic source two"],
                batch_size=2,
                provider_data_policy={"gemini": {"source_text"}},
            )

        self.assertEqual(vectors, [[1.0, 0.0], [0.0, 1.0]])
        self.assertEqual(client.models.count_tokens.call_count, 3)
        self.assertEqual(client.models.embed_content.call_count, 1)

    def test_gemini_embedding_request_does_not_retry_http_503(self):
        from google.genai.errors import ServerError

        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                request_body = self.rfile.read(length)
                requests.append((self.path, request_body))
                if self.path.endswith(":countTokens"):
                    response_body = json.dumps({"totalTokens": 4}).encode("utf-8")
                    self.send_response(200)
                else:
                    response_body = json.dumps(
                        {
                            "error": {
                                "code": 503,
                                "message": "synthetic provider unavailable",
                                "status": "UNAVAILABLE",
                            }
                        }
                    ).encode("utf-8")
                    self.send_response(503)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_address[1]}"
        from google import genai
        from google.genai import types

        real_client = genai.Client

        def create_loopback_client(*, api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        try:
            with patch.dict(
                os.environ,
                {
                    "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                    "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                    "MOCK_SERVER_PORT": "",
                },
            ), patch(
                "google.genai.Client",
                side_effect=create_loopback_client,
            ):
                with self.assertRaises(ServerError):
                    generate_embeddings(
                        ["synthetic source"],
                        provider_data_policy={"gemini": {"source_text"}},
                    )
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(
            [path for path, _ in requests],
            [
                "/v1beta/models/gemini-embedding-2:countTokens",
                "/v1beta/models/gemini-embedding-2:batchEmbedContents",
            ],
        )
        self.assertEqual(len(requests), 2)

    def test_gemini_embedding_2_mock_batches_distinct_contents(self):
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
        }
        response = json.dumps(
            {
                "embeddings": [
                    {"values": [0.5, 0.5]},
                    {"values": [0.25, 0.75]},
                ]
            }
        ).encode("utf-8")
        requests = []

        def send_request(request, timeout):
            requests.append((json.loads(request.data.decode("utf-8")), timeout))
            response_stream = MagicMock()
            response_stream.__enter__.return_value = response_stream
            response_stream.read.return_value = response
            return response_stream

        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                "TRANSLATORAI_EMBEDDING_KEY": "synthetic-gemini-key",
                "MOCK_SERVER_PORT": "12345",
            },
        ), patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.side_effect = send_request
            vectors, _ = generate_embeddings(
                ["source one", "source two"],
                batch_size=2,
                provider_data_policy={"gemini": {"source_text"}},
            )

        self.assertEqual(vectors, [[0.5, 0.5], [0.25, 0.75]])
        self.assertEqual(len(requests), 1)
        self.assertEqual(
            [
                content["parts"][0]["text"]
                for content in requests[0][0]["contents"]
            ],
            [
                "title: none | text: source one",
                "title: none | text: source two",
            ],
        )

    def test_inconsistent_response_count_index_and_dimensions_fail_closed(self):
        scenarios = (
            SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[1.0])]),
            SimpleNamespace(
                data=[
                    SimpleNamespace(index=0, embedding=[1.0]),
                    SimpleNamespace(index=0, embedding=[0.0]),
                ]
            ),
            SimpleNamespace(
                data=[
                    SimpleNamespace(index=0, embedding=[1.0]),
                    SimpleNamespace(index=1, embedding=[0.0, 1.0]),
                ]
            ),
        )
        for response in scenarios:
            with self.subTest(response=response), patch.dict(
                os.environ,
                {**self.environment, "MOCK_SERVER_PORT": ""},
            ), patch("openai.OpenAI") as openai_client:
                openai_client.return_value.embeddings.create.return_value = response
                with self.assertRaises(RuntimeError):
                    generate_embeddings(
                        ["one", "two"],
                        provider_data_policy=self.policy,
                    )

    def test_vector_identity_separates_models_providers_and_endpoints(self):
        vector = [0.1, 0.2]
        identity = embedding_identity_for_vector(vector, self.config)
        other_endpoint = {
            **self.config,
            "base_url": "https://other.example.test/v1",
        }
        other_model = {**self.config, "model": "different-model"}
        other_provider = {**self.config, "provider": "other-provider"}

        self.assertTrue(is_compatible_embedding(vector, identity, self.config))
        self.assertFalse(
            is_compatible_embedding(vector, identity, other_endpoint)
        )
        self.assertFalse(is_compatible_embedding(vector, identity, other_model))
        self.assertFalse(
            is_compatible_embedding(vector, identity, other_provider)
        )
        self.assertFalse(
            is_compatible_embedding(
                vector,
                {
                    "schema_version": 1,
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "task_type": "default",
                    "dimensions": 2,
                },
                self.config,
            )
        )

    def test_endpoint_identity_preserves_case_sensitive_path(self):
        vector = [0.1, 0.2]
        base_url = "https://embed.example.test/CaseSensitive/v1"
        first_config = {**self.config, "base_url": base_url}
        second_config = {
            **self.config,
            "base_url": "https://embed.example.test/casesensitive/v1",
        }
        first_identity = embedding_identity_for_vector(vector, first_config)

        self.assertFalse(
            is_compatible_embedding(vector, first_identity, second_config)
        )

    def test_malformed_embedding_configuration_is_rejected(self):
        with patch.dict(
            os.environ,
            {
                **self.environment,
                "TRANSLATORAI_EMBEDDING_CONFIG": "{",
                "MOCK_SERVER_PORT": "",
            },
        ):
            with self.assertRaisesRegex(ValueError, "valid JSON"):
                generate_embeddings(
                    ["synthetic"],
                    provider_data_policy=self.policy,
                )

    def test_control_character_embedding_model_is_rejected_before_provider_call(self):
        for model in ("embed-\x01", "embed-\x7f", "e" * 257):
            with self.subTest(model=repr(model)):
                config = {**self.config, "model": model}
                with patch.dict(
                    os.environ,
                    {
                        **self.environment,
                        "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
                        "MOCK_SERVER_PORT": "",
                    },
                ), patch("openai.OpenAI") as openai_client:
                    with self.assertRaisesRegex(
                        ValueError,
                        "Embedding provider configuration is invalid",
                    ):
                        generate_embeddings(
                            ["synthetic"],
                            provider_data_policy=self.policy,
                        )
                openai_client.assert_not_called()

    def test_openai_compatible_embeddings_do_not_fall_through_to_real_service_in_mock_mode(self):
        with patch.dict(
            os.environ,
            {**self.environment, "MOCK_SERVER_PORT": "12345"},
        ), patch("openai.OpenAI") as openai_client:
            with self.assertRaisesRegex(RuntimeError, "local mock endpoint"):
                generate_embeddings(
                    ["synthetic"],
                    provider_data_policy=self.policy,
                )
        openai_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
