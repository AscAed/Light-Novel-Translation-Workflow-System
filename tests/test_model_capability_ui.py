import os
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from model_capability_store import (
    capability_registry_path,
    endpoint_fingerprint,
    load_registry,
    save_registry,
)
from official_model_catalog import (
    build_catalog_field_coverage,
    catalog_cache_path,
    match_catalog_routes,
    validate_catalog_cache,
)
from public_model_binding_store import (
    load_public_model_bindings,
    public_model_bindings_path,
)
from scripts.configure_api_pool import (
    _manage_model_capabilities,
    _print_catalog_pricing,
    _register_scanned_catalog_routes,
    main,
)


def _public_doc(provider, kind, url, content):
    return {
        "provider": provider,
        "kind": kind,
        "url": url,
        "fetched_at": "2026-11-29T08:00:00+00:00",
        "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "content": content,
    }


class ModelCapabilityUiTests(unittest.TestCase):
    def test_structured_pricing_preview_keeps_tier_and_date_labels(self):
        output = io.StringIO()
        model = {
            "pricing": [
                {
                    "schedule": "Standard",
                    "columns": [
                        "Feature",
                        "Free Tier",
                        "Paid Tier, per 1M tokens in USD",
                    ],
                    "rows": [
                        [
                            "Text input price",
                            "Free of charge",
                            "$0.75 through December 31, 2026; $1.50 starting January 1, 2027",
                        ]
                    ],
                }
            ]
        }

        with redirect_stdout(output):
            _print_catalog_pricing(model)

        self.assertIn("Standard | Text input price", output.getvalue())
        self.assertIn("Free Tier=Free of charge", output.getvalue())
        self.assertIn("$1.50 starting January 1, 2027", output.getvalue())
        self.assertIn("不证明中转渠道价格", output.getvalue())

    def test_existing_tokenizer_prompt_hides_full_local_path(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            private_tokenizer_path = (
                Path(directory) / "private-user-folder" / "tokenizer.json"
            )
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "request-model",
                        "endpoint_sha256": endpoint_fingerprint(
                            "https://api.example/v1"
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": str(private_tokenizer_path),
                        "tokenizer_sha256": "a" * 64,
                        "context_window_tokens": None,
                        "max_output_tokens": None,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    }
                ],
                capability_registry_path(profile_path),
            )
            output = io.StringIO()
            prompts = []
            answers = iter(("", "", "", "", "", "yes"))

            def read_input(prompt=""):
                prompts.append(prompt)
                return next(answers)

            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("main", "manual", "unknown", "unknown"),
                ),
                patch("builtins.input", side_effect=read_input),
                redirect_stdout(output),
            ):
                _manage_model_capabilities(profile_path, self._settings())

        self.assertNotIn(str(private_tokenizer_path), output.getvalue())
        self.assertNotIn(str(private_tokenizer_path), prompts[0])
        self.assertIn("[tokenizer.json]", prompts[0])

    def test_line_mode_registers_capabilities_without_reading_or_changing_profile(self):
        profile = {
            "version": 6,
            "pool": {
                "main": {
                    "base_url": "https://api.example/v1",
                    "model": "request-model",
                    "credential_ref": (
                        "TranslatorAI/API/"
                        "00000000000000000000000000000001"
                    ),
                    "protocol": "openai-compatible-chat",
                    "model_origin_class": "unknown",
                    "model_producer": "",
                    "model_origin_evidence": "",
                    "model_origin_verified_at": "",
                }
            },
            "assignments": {
                "ANNOTATION_MODEL": "main",
                "KNOWLEDGE_MODEL": "main",
                "INITIAL_MODEL": "main",
                "PROOFREAD_MODEL": "main",
                "REFLECTION_MODEL": "main",
                "STYLE_MODEL": "main",
            },
            "fallback": "",
            "grants": {
                "pool-main": ["book_knowledge", "source_text", "translation_text"]
            },
            "embedding": None,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app_directory = root / "TranslatorAI"
            app_directory.mkdir()
            profile_path = app_directory / "api-pool.json"
            profile_bytes = json.dumps(profile).encode("utf-8")
            profile_path.write_bytes(profile_bytes)
            environment = os.environ.copy()
            environment["LOCALAPPDATA"] = directory
            environment["XDG_CONFIG_HOME"] = directory
            environment["PYTHONIOENCODING"] = "utf-8"
            script = (
                Path(__file__).resolve().parents[1]
                / "scripts"
                / "configure_api_pool.py"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--manage-capabilities",
                    "--line-mode",
                ],
                input=(
                    "1\n"
                    "3\n"
                    "\n\n\n\n"
                    "4\n"
                    "Synthetic public docs\n"
                    "2026-11-23\n"
                    "1\n"
                    "yes\n"
                    "/quit\n"
                ),
                capture_output=True,
                cwd=script.parents[1],
                encoding="utf-8",
                env=environment,
                timeout=30,
                check=False,
            )
            registry_path = capability_registry_path(profile_path)
            saved_profile = profile_path.read_bytes()
            records = load_registry(registry_path)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("不读取系统凭据", result.stdout)
        self.assertIn("tokenizer 或上下文限制已知", result.stdout)
        self.assertIn("需填写与该请求模型匹配的 tokenizer.json", result.stdout)
        self.assertIn("不请求配置的 API endpoint", result.stdout)
        self.assertIn("已保存 pool-main/request-model", result.stdout)
        self.assertEqual(saved_profile, profile_bytes)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["source_reference"], "Synthetic public docs")

    def test_line_mode_imports_cached_catalog_without_network_or_profile_changes(self):
        profile = {
            "version": 6,
            "pool": {
                "main": {
                    "base_url": "https://api.example/v1",
                    "model": "gpt-4.1",
                    "credential_ref": (
                        "TranslatorAI/API/"
                        "00000000000000000000000000000001"
                    ),
                    "protocol": "openai-compatible-chat",
                    "model_origin_class": "unknown",
                    "model_producer": "",
                    "model_origin_evidence": "",
                    "model_origin_verified_at": "",
                }
            },
            "assignments": {
                "ANNOTATION_MODEL": "main",
                "KNOWLEDGE_MODEL": "main",
                "INITIAL_MODEL": "main",
                "PROOFREAD_MODEL": "main",
                "REFLECTION_MODEL": "main",
                "STYLE_MODEL": "main",
            },
            "fallback": "",
            "grants": {
                "pool-main": ["book_knowledge", "source_text", "translation_text"]
            },
            "embedding": None,
        }
        index_url = "https://developers.openai.com/api/docs/models/all.md"
        detail_url = "https://developers.openai.com/api/docs/models/gpt-4.1.md"
        index = (
            "# All models\n## Flagship models\n"
            "- [GPT-4.1](/api/docs/models/gpt-4.1.md): Synthetic model fixture.\n"
        )
        detail = (
            "# GPT-4.1\nModel ID: `gpt-4.1`\n\n## Model details\n"
            "- Input modalities: text, image\n"
            "- Output modalities: text\n"
            "- 1,047,576 context window\n"
            "- Maximum input tokens: 1,000,000\n"
            "- 32,768 max output tokens\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            local_app_data = Path(directory)
            app_directory = local_app_data / "TranslatorAI"
            app_directory.mkdir()
            profile_path = app_directory / "api-pool.json"
            profile_bytes = json.dumps(profile).encode("utf-8")
            profile_path.write_bytes(profile_bytes)
            cache_path = catalog_cache_path(profile_path)
            cache_path.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "refreshed_at": "2026-11-29T08:00:00+00:00",
                        "documents": [
                            _public_doc("openai", "index", index_url, index),
                            _public_doc("openai", "detail", detail_url, detail),
                        ],
                    }
                ),
                encoding="utf-8",
            )
            cache_bytes = cache_path.read_bytes()
            environment = os.environ.copy()
            environment["LOCALAPPDATA"] = directory
            environment["XDG_CONFIG_HOME"] = directory
            environment["PYTHONIOENCODING"] = "utf-8"
            script = (
                Path(__file__).resolve().parents[1]
                / "scripts"
                / "configure_api_pool.py"
            )
            result = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--manage-capabilities",
                    "--line-mode",
                ],
                input="1\n2\nyes\n",
                capture_output=True,
                cwd=script.parents[1],
                encoding="utf-8",
                env=environment,
                timeout=30,
                check=False,
            )
            saved_profile = profile_path.read_bytes()
            saved_cache = cache_path.read_bytes()
            records = load_registry(capability_registry_path(profile_path))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("匹配依据：exact official ID", result.stdout)
        self.assertIn("审查状态：等待本次操作确认", result.stdout)
        self.assertIn("Tokenizer：unknown", result.stdout)
        self.assertIn("已登记官方模型映射", result.stdout)
        self.assertEqual(saved_profile, profile_bytes)
        self.assertEqual(saved_cache, cache_bytes)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["official_model_id"], "gpt-4.1")
        self.assertEqual(records[0]["context_window_tokens"], 1_047_576)
        self.assertEqual(records[0]["max_input_tokens"], 1_000_000)
        self.assertEqual(records[0]["max_output_tokens"], 32_768)
        self.assertEqual(records[0]["tokenizer_path"], "")

    def test_dedicated_mode_reads_only_safe_routes_and_never_loads_credentials(self):
        profile = {
            "version": 6,
            "pool": {
                "main": {
                    "base_url": "https://api.example/v1",
                    "model": "request-model",
                    "credential_ref": (
                        "TranslatorAI/API/"
                        "00000000000000000000000000000001"
                    ),
                    "protocol": "openai-compatible-chat",
                    "model_origin_class": "unknown",
                    "model_producer": "",
                    "model_origin_evidence": "",
                    "model_origin_verified_at": "",
                }
            },
            "assignments": {
                "ANNOTATION_MODEL": "main",
                "KNOWLEDGE_MODEL": "main",
                "INITIAL_MODEL": "main",
                "PROOFREAD_MODEL": "main",
                "REFLECTION_MODEL": "main",
                "STYLE_MODEL": "main",
            },
            "fallback": "",
            "grants": {
                "pool-main": ["book_knowledge", "source_text", "translation_text"]
            },
            "embedding": None,
        }
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_text(json.dumps(profile), encoding="utf-8")

            with (
                patch(
                    "scripts.configure_api_pool.default_profile_path",
                    return_value=profile_path,
                ),
                patch(
                    "scripts.configure_api_pool._manage_model_capabilities"
                ) as manage,
                patch("api_pool_store.read_secret") as read_secret,
                patch("api_pool_store.write_secret") as write_secret,
                patch("credential_store.read_secret") as credential_read_secret,
                patch("credential_store.write_secret") as credential_write_secret,
            ):
                result = main(["--manage-capabilities"])

        self.assertEqual(result, 0)
        settings = manage.call_args.args[1]
        self.assertEqual(set(settings[0]["main"]), {
            "base_url",
            "model",
            "protocol",
            "model_origin_class",
        })
        read_secret.assert_not_called()
        write_secret.assert_not_called()
        credential_read_secret.assert_not_called()
        credential_write_secret.assert_not_called()

    def _settings(self):
        pool = {
            "main": {
                "base_url": "https://api.example/v1",
                "model": "request-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        }
        return (
            pool,
            {"INITIAL_MODEL": "main"},
            "",
            {"pool-main": ["source_text", "book_knowledge"]},
            {"main": "KEY-SENTINEL"},
            None,
        )

    def test_registers_capability_without_changing_profile_or_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_bytes = b"existing-profile-sentinel"
            profile_path.write_bytes(profile_bytes)
            settings = self._settings()

            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=(
                        "main",
                        "manual",
                        "channel_docs",
                        "supported",
                        "documentation",
                    ),
                ),
                patch(
                    "builtins.input",
                    side_effect=(
                        "",
                        "",
                        "",
                        "2048",
                        "synthetic channel document",
                        "2026-11-23",
                        "low",
                        "medium",
                        "high",
                        "xhigh",
                        "yes",
                    ),
                ),
                patch("scripts.configure_api_pool.save_profile") as save_profile,
                patch("api_pool_store.read_secret") as read_secret,
                patch("api_pool_store.write_secret") as write_secret,
            ):
                _manage_model_capabilities(profile_path, settings)

            registry_path = capability_registry_path(profile_path)
            records = load_registry(registry_path)

            self.assertEqual(profile_path.read_bytes(), profile_bytes)
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["provider_id"], "pool-main")
            self.assertEqual(records[0]["request_model_id"], "request-model")
            self.assertEqual(
                records[0]["endpoint_sha256"],
                endpoint_fingerprint("https://api.example/v1"),
            )
            self.assertEqual(records[0]["context_window_tokens"], None)
            self.assertEqual(records[0]["max_output_tokens"], 2048)
            self.assertEqual(
                records[0]["reasoning"],
                {
                    "status": "supported",
                    "native_field": "reasoning_effort",
                    "intent_values": {
                        "light": "low",
                        "medium": "medium",
                        "high": "high",
                        "extra_high": "xhigh",
                    },
                    "evidence_level": "documentation",
                },
            )
            self.assertEqual(
                json.loads(registry_path.read_text(encoding="utf-8"))["version"],
                5,
            )
            self.assertNotIn("KEY-SENTINEL", registry_path.read_text(encoding="utf-8"))
            self.assertNotIn("credential_ref", registry_path.read_text(encoding="utf-8"))
            save_profile.assert_not_called()
            read_secret.assert_not_called()
            write_secret.assert_not_called()

    def test_catalog_alias_registration_uses_cached_public_docs_without_reading_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            settings = self._settings()
            settings[0]["main"]["model"] = "openai/gpt-4.1"
            public_model = {
                "provider": "openai",
                "model_id": "gpt-4.1",
                "display_name": "GPT-4.1",
                "description": "Synthetic public documentation entry",
                "docs_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                "source_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                "source_document_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                "source_document_fetched_at": "2026-11-29T08:00:00+00:00",
                "source_document_sha256": "f" * 64,
                "source_documents": [
                    {
                        "kind": "detail",
                        "url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                        "fetched_at": "2026-11-29T08:00:00+00:00",
                        "sha256": "f" * 64,
                    }
                ],
                "checked_at": "2026-11-29",
                "identity_verified": True,
                "aliases": [],
                "lifecycle": "active",
                "model_kind": "generation",
                "context_window_tokens": 1_047_576,
                "max_input_tokens": 1_000_000,
                "max_output_tokens": 32_768,
                "input_modalities": ["text", "image"],
                "output_modalities": ["text"],
                "supported_endpoints": ["Responses"],
                "supported_features": ["structured_outputs"],
                "output_dimension_min": None,
                "output_dimension_max": None,
                "detail_status": "parsed",
            }
            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("main", "cache"),
                ),
                patch("builtins.input", return_value="yes"),
                patch(
                    "official_model_catalog.load_catalog_cache",
                    return_value={
                        "refreshed_at": "2026-11-29T08:00:00+00:00",
                        "models": [public_model],
                    },
                ),
                patch(
                    "official_model_catalog.refresh_catalog"
                ) as refresh_catalog,
                patch("api_pool_store.read_secret") as read_secret,
                patch("api_pool_store.write_secret") as write_secret,
            ):
                _manage_model_capabilities(profile_path, settings)
            saved = load_registry(capability_registry_path(profile_path))[0]
            self.assertEqual(saved["request_model_id"], "openai/gpt-4.1")
            self.assertEqual(saved["official_model_id"], "gpt-4.1")
            self.assertEqual(saved["context_window_tokens"], 1_047_576)
            self.assertEqual(saved["max_input_tokens"], 1_000_000)
            self.assertEqual(saved["max_output_tokens"], 32_768)
            self.assertIsNone(saved["field_sources"]["tokenizer"])
            self.assertEqual(
                saved["field_sources"]["max_input_tokens"]["reference"],
                "https://developers.openai.com/api/docs/models/gpt-4.1.md",
            )
            self.assertEqual(profile_path.read_bytes(), b"profile-sentinel")
            refresh_catalog.assert_not_called()
            read_secret.assert_not_called()
            write_secret.assert_not_called()

    def test_scans_all_configured_routes_then_imports_selected_cached_model(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            settings = self._settings()
            settings[0]["main"]["model"] = "gpt-4.1"
            public_model = {
                "provider": "openai",
                "model_id": "gpt-4.1",
                "display_name": "GPT-4.1",
                "description": "Synthetic public documentation entry",
                "docs_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                "source_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                "source_document_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                "source_document_fetched_at": "2026-11-29T08:00:00+00:00",
                "source_document_sha256": "f" * 64,
                "source_documents": [
                    {
                        "kind": "detail",
                        "url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                        "fetched_at": "2026-11-29T08:00:00+00:00",
                        "sha256": "f" * 64,
                    }
                ],
                "checked_at": "2026-11-29",
                "identity_verified": True,
                "aliases": [],
                "lifecycle": "active",
                "model_kind": "generation",
                "context_window_tokens": 1_047_576,
                "max_input_tokens": 1_000_000,
                "max_output_tokens": 32_768,
                "input_modalities": ["text", "image"],
                "output_modalities": ["text"],
                "supported_endpoints": ["Responses"],
                "supported_features": ["structured_outputs"],
                "output_dimension_min": None,
                "output_dimension_max": None,
                "output_dimension_recommended": [],
                "detail_status": "parsed",
            }
            catalog = {
                "refreshed_at": "2026-11-29T08:00:00+00:00",
                "models": [public_model],
                "documents": [],
            }
            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=(
                        "__scan_public_model_catalog__",
                        "cache",
                        "all",
                    ),
                ),
                patch(
                    "official_model_catalog.load_catalog_cache",
                    return_value=catalog,
                ) as load_cache,
                patch(
                    "official_model_catalog.refresh_catalog_routes"
                ) as refresh_routes,
                patch("builtins.input", return_value="yes"),
                patch("api_pool_store.read_secret") as read_secret,
                patch("api_pool_store.write_secret") as write_secret,
            ):
                output = io.StringIO()
                with redirect_stdout(output):
                    _manage_model_capabilities(profile_path, settings)

            records = load_registry(capability_registry_path(profile_path))
            saved_profile = profile_path.read_bytes()

        self.assertEqual(len(records), 1, output.getvalue())
        self.assertEqual(records[0]["request_model_id"], "gpt-4.1")
        self.assertEqual(records[0]["official_model_id"], "gpt-4.1")
        self.assertEqual(saved_profile, b"profile-sentinel")
        self.assertIn("API 池模型 ID 匹配结果", output.getvalue())
        self.assertIn("main | gpt-4.1 | matched", output.getvalue())
        self.assertIn("全池登记结果：已登记 1", output.getvalue())
        self.assertEqual(load_cache.call_count, 1)
        load_cache.assert_called_with(profile_path)
        refresh_routes.assert_not_called()
        read_secret.assert_not_called()
        write_secret.assert_not_called()

    def test_batch_registers_generation_decision_and_embedding_routes(self):
        fetched_at = "2026-11-29T08:00:00+00:00"
        documents = [
            _public_doc(
                "openai",
                "index",
                "https://developers.openai.com/api/docs/models/all.md",
                "# All models\n## Flagship models\n"
                "- [GPT-4.1](/api/docs/models/gpt-4.1.md): Synthetic model.\n",
            ),
            _public_doc(
                "openai",
                "detail",
                "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                "# GPT-4.1\nModel ID: `gpt-4.1`\n\n## Model details\n"
                "- Input modalities: text, image\n"
                "- Output modalities: text\n"
                "- 1,047,576 context window\n"
                "- Maximum input tokens: 1,000,000\n"
                "- 32,768 max output tokens\n",
            ),
            _public_doc(
                "google",
                "index",
                "https://aistudio.google.com/docs/models.md",
                "# Gemini models\n"
                "* [Gemini Decision 1](/docs/models/gemini-decision-1)\n"
                "* Calibrated decisions.\n"
                "* `gemini-decision-1`\n"
                "* [Gemini Embedding 2](/docs/models/gemini-embedding-2)\n"
                "* Multimodal embeddings.\n"
                "* `gemini-embedding-2`\n",
            ),
            _public_doc(
                "google",
                "detail",
                "https://aistudio.google.com/docs/models/gemini-decision-1.md",
                "# Gemini Decision 1\n"
                "Returns calibrated outcomes with zero output tokens for "
                "shared input up to 262,144 tokens.\n\n"
                "## Model code\n`gemini-decision-1`\n",
            ),
            _public_doc(
                "google",
                "detail",
                "https://aistudio.google.com/docs/models/gemini-embedding-2.md",
                "# Gemini Embedding 2\n## gemini-embedding-2\n"
                "* **Model code**\n  `gemini-embedding-2`\n"
                "* **Inputs** Text, image, video, audio, PDF\n"
                "  **Output** Text embeddings\n"
                "* **Input token limit** 8,192\n"
                "* **Output dimension size** Flexible, supports: 128 - 3072, "
                "Recommended: 768, 1536, 3072\n",
            ),
        ]
        catalog = validate_catalog_cache(
            {
                "version": 1,
                "refreshed_at": fetched_at,
                "documents": documents,
            }
        )
        pool = {
            "main": {
                "base_url": "https://api.example/v1",
                "model": "gpt-4.1",
                "protocol": "openai-responses",
            }
        }
        dedicated_routes = {
            "@decision": {
                "route_id": "decision",
                "provider_id": "gemini-decision",
                "base_url": "https://generativelanguage.googleapis.com",
                "model": "gemini-decision-1",
                "protocol": "google-decisions",
            },
            "@embedding": {
                "route_id": "embedding",
                "provider_id": "gemini",
                "base_url": "https://generativelanguage.googleapis.com",
                "model": "gemini-embedding-2",
                "protocol": "google-genai",
            },
        }
        routes = {
            "main": {
                "request_model_id": pool["main"]["model"],
                "expected_kind": "generation",
            },
            "@decision": {
                "request_model_id": dedicated_routes["@decision"]["model"],
                "expected_kind": "decision",
            },
            "@embedding": {
                "request_model_id": dedicated_routes["@embedding"]["model"],
                "expected_kind": "embedding",
            },
        }
        matches = match_catalog_routes(routes, catalog["models"])

        with tempfile.TemporaryDirectory() as directory:
            declined_profile = Path(directory) / "api-pool.json"
            declined_profile.write_bytes(b"profile-sentinel")
            output = io.StringIO()
            with (
                patch("builtins.input", return_value="no") as decline_input,
                redirect_stdout(output),
            ):
                _register_scanned_catalog_routes(
                    declined_profile,
                    pool,
                    dedicated_routes,
                    matches,
                )
            self.assertFalse(
                capability_registry_path(declined_profile).exists()
            )
            self.assertFalse(
                public_model_bindings_path(declined_profile).exists()
            )
            self.assertEqual(decline_input.call_count, 1)
            self.assertIn("已登记 0，拒绝 3", output.getvalue())

        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "gpt-4.1",
                        "endpoint_sha256": endpoint_fingerprint(
                            "https://api.example/v1"
                        ),
                        "protocol": "openai-responses",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 2048,
                        "max_output_tokens": None,
                        "source_kind": "user_supplied",
                        "source_reference": "Synthetic manual baseline",
                        "source_checked_at": "2026-11-29",
                    }
                ],
                capability_registry_path(profile_path),
            )
            output = io.StringIO()
            with (
                patch("builtins.input", return_value="yes") as confirm_input,
                patch("api_pool_store.read_secret") as read_secret,
                patch("api_pool_store.write_secret") as write_secret,
                patch("credential_store.read_secret") as credential_read_secret,
                redirect_stdout(output),
            ):
                _register_scanned_catalog_routes(
                    profile_path,
                    pool,
                    dedicated_routes,
                    matches,
                )
            self.assertEqual(confirm_input.call_count, 1)

            generation_records = load_registry(
                capability_registry_path(profile_path)
            )
            public_records = load_public_model_bindings(
                public_model_bindings_path(profile_path)
            )

        self.assertEqual(len(generation_records), 1)
        self.assertEqual(
            generation_records[0].get("official_model_id"),
            "gpt-4.1",
            output.getvalue(),
        )
        self.assertEqual(generation_records[0]["protocol"], "openai-responses")
        self.assertEqual(generation_records[0]["context_window_tokens"], 2048)
        self.assertEqual(generation_records[0]["max_input_tokens"], 1_000_000)
        self.assertIsNone(generation_records[0]["max_output_tokens"])
        self.assertEqual(
            {record["route_id"] for record in public_records},
            {"main", "decision", "embedding"},
        )
        self.assertEqual(
            {
                record["route_id"]: record["official_model_id"]
                for record in public_records
            },
            {
                "main": "gpt-4.1",
                "decision": "gemini-decision-1",
                "embedding": "gemini-embedding-2",
            },
            output.getvalue(),
        )
        self.assertEqual(generation_records[0]["tokenizer_path"], "")
        dedicated_by_route = {
            record["route_id"]: record for record in public_records
        }
        self.assertEqual(
            dedicated_by_route["decision"]["model"]["max_output_tokens"],
            0,
        )
        self.assertIn("全池登记结果：已登记 3", output.getvalue())
        self.assertIn("已有非空能力值和 tokenizer 会保留", output.getvalue())
        self.assertIn("公开限制 max_output_tokens 超出", output.getvalue())
        self.assertNotIn("公开限制 max_input_tokens", output.getvalue())
        read_secret.assert_not_called()
        write_secret.assert_not_called()
        credential_read_secret.assert_not_called()

        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            output = io.StringIO()
            with (
                patch(
                    "builtins.input",
                    side_effect=AssertionError("automatic sync prompted"),
                ),
                redirect_stdout(output),
            ):
                first = _register_scanned_catalog_routes(
                    profile_path,
                    pool,
                    dedicated_routes,
                    matches,
                    confirm=False,
                )
                second = _register_scanned_catalog_routes(
                    profile_path,
                    pool,
                    dedicated_routes,
                    matches,
                    confirm=False,
                )
            generation_records = load_registry(
                capability_registry_path(profile_path)
            )
            public_records = load_public_model_bindings(
                public_model_bindings_path(profile_path)
            )

        self.assertEqual(first["registered"], 3)
        self.assertEqual(second["registered"], 3)
        self.assertEqual(first["failed"], 0)
        self.assertEqual(second["failed"], 0)
        self.assertEqual(len(generation_records), 1)
        self.assertEqual(len(public_records), 3)
        self.assertEqual(
            output.getvalue().count("自动登记以下唯一匹配"),
            2,
        )

    def test_public_catalog_sync_dry_run_uses_temporary_refresh_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            route = {
                "base_url": "https://api.example/v1",
                "model": "gpt-4.1",
                "protocol": "openai-responses",
            }
            route_matches = [
                {
                    "route_id": "main",
                    "request_model_id": "gpt-4.1",
                    "status": "matched",
                    "basis": "official_id",
                    "model": {
                        "provider": "openai",
                        "model_id": "gpt-4.1",
                        "model_kind": "generation",
                        "identity_verified": True,
                        "detail_status": "parsed",
                    },
                }
            ]
            refresh_calls = []

            def refresh(refresh_path, descriptors):
                refresh_calls.append((Path(refresh_path), descriptors))
                return {"route_matches": route_matches}

            output = io.StringIO()
            with (
                patch(
                    "scripts.configure_api_pool.default_profile_path",
                    return_value=profile_path,
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_routes",
                    return_value={"main": route},
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_dedicated_model_routes",
                    return_value={},
                ),
                patch(
                    "official_model_catalog.refresh_catalog_routes",
                    side_effect=refresh,
                ),
                redirect_stdout(output),
            ):
                exit_code = main(
                    ["--sync-public-model-catalog", "--dry-run"]
                )

            self.assertEqual(exit_code, 0)
            self.assertEqual(len(refresh_calls), 1)
            refresh_path, descriptors = refresh_calls[0]
            self.assertNotEqual(refresh_path, profile_path)
            self.assertFalse(refresh_path.parent.exists())
            self.assertEqual(
                descriptors,
                {
                    "main": {
                        "request_model_id": "gpt-4.1",
                        "expected_kind": "generation",
                    }
                },
            )
            self.assertEqual(profile_path.read_bytes(), b"profile-sentinel")
            self.assertFalse(
                capability_registry_path(profile_path).exists()
            )
            self.assertFalse(
                public_model_bindings_path(profile_path).exists()
            )
            self.assertEqual(profile_path.read_bytes(), b"profile-sentinel")

        self.assertIn("可登记 main | gpt-4.1 -> openai/gpt-4.1", output.getvalue())
        self.assertIn("未写入目录缓存或登记库", output.getvalue())
        self.assertIn("API profile 和持久登记库未修改", output.getvalue())

    def test_full_catalog_dry_run_flag_order_and_coverage_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            route = {
                "base_url": "https://api.example/v1",
                "model": "gpt-4.1",
                "protocol": "openai-responses",
            }
            refresh_calls = []

            def refresh(refresh_path, descriptors, **options):
                refresh_calls.append((Path(refresh_path), descriptors, options))
                return {
                    "route_matches": [],
                    "models": [
                        {"detail_status": "parsed"},
                        {"detail_status": "unrecognized"},
                        {"detail_status": "index only"},
                    ],
                    "documents": [
                        {"kind": "index"},
                        {"kind": "detail"},
                        {"kind": "pricing"},
                    ],
                }

            output = io.StringIO()
            with (
                patch(
                    "scripts.configure_api_pool.default_profile_path",
                    return_value=profile_path,
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_routes",
                    return_value={"main": route},
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_dedicated_model_routes",
                    return_value={},
                ),
                patch(
                    "official_model_catalog.refresh_catalog_routes",
                    side_effect=refresh,
                ),
                redirect_stdout(output),
            ):
                for arguments in (
                    [
                        "--sync-public-model-catalog",
                        "--all-model-details",
                        "--dry-run",
                    ],
                    [
                        "--sync-public-model-catalog",
                        "--dry-run",
                        "--all-model-details",
                    ],
                ):
                    self.assertEqual(main(arguments), 0)
            profile_unchanged = profile_path.read_bytes() == b"profile-sentinel"
            capability_registry_unchanged = not capability_registry_path(
                profile_path
            ).exists()
            public_bindings_unchanged = not public_model_bindings_path(
                profile_path
            ).exists()

        self.assertEqual(len(refresh_calls), 2)
        for refresh_path, descriptors, options in refresh_calls:
            self.assertNotEqual(refresh_path, profile_path)
            self.assertFalse(refresh_path.parent.exists())
            self.assertEqual(options, {"include_all_model_details": True})
            self.assertEqual(
                descriptors,
                {
                    "main": {
                        "request_model_id": "gpt-4.1",
                        "expected_kind": "generation",
                    }
                },
            )
        self.assertTrue(profile_unchanged)
        self.assertTrue(capability_registry_unchanged)
        self.assertTrue(public_bindings_unchanged)
        self.assertIn(
            "完整目录：3 个模型，详情状态 index only 1, parsed 1, unrecognized 1",
            output.getvalue(),
        )
        self.assertIn("文档 detail 1, index 1, pricing 1", output.getvalue())
        self.assertEqual(output.getvalue().count("临时目录已清理"), 2)

    def test_all_model_details_flag_requires_catalog_sync_and_rejects_duplicates(self):
        output = io.StringIO()
        with (
            patch(
                "scripts.configure_api_pool._sync_public_model_catalog"
            ) as sync,
            redirect_stdout(output),
        ):
            self.assertEqual(main(["--all-model-details"]), 2)
            self.assertEqual(
                main(
                    [
                        "--sync-public-model-catalog",
                        "--all-model-details",
                        "--all-model-details",
                    ]
                ),
                2,
            )

        sync.assert_not_called()
        self.assertIn(
            "--all-model-details 只能与 --sync-public-model-catalog 一起使用",
            output.getvalue(),
        )
        self.assertIn("且每个参数最多一次", output.getvalue())

    def test_public_catalog_sync_reports_safe_fetch_diagnostic_on_failure(self):
        from official_model_catalog import OfficialModelCatalogError

        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            output = io.StringIO()
            with (
                patch(
                    "scripts.configure_api_pool.default_profile_path",
                    return_value=profile_path,
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_routes",
                    return_value={
                        "main": {
                            "base_url": "https://api.example/v1",
                            "model": "gpt-4.1",
                            "protocol": "openai-responses",
                        }
                    },
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_dedicated_model_routes",
                    return_value={},
                ),
                patch(
                    "official_model_catalog.refresh_catalog_routes",
                    side_effect=OfficialModelCatalogError(
                        "Could not fetch OpenAI public documentation (HTTP 502)."
                    ),
                ),
                redirect_stdout(output),
            ):
                self.assertEqual(
                    main(
                        [
                            "--sync-public-model-catalog",
                            "--all-model-details",
                        ]
                    ),
                    1,
                )

            self.assertEqual(profile_path.read_bytes(), b"profile-sentinel")
            self.assertFalse(
                capability_registry_path(profile_path).exists()
            )
            self.assertFalse(
                public_model_bindings_path(profile_path).exists()
            )

        self.assertIn("OfficialModelCatalogError", output.getvalue())
        self.assertIn("OpenAI public documentation (HTTP 502)", output.getvalue())
        self.assertIn("未登记模型资料", output.getvalue())

    def test_public_catalog_sync_registers_without_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_path.write_bytes(b"profile-sentinel")
            pool = {
                "main": {
                    "base_url": "https://api.example/v1",
                    "model": "gpt-4.1",
                    "protocol": "openai-responses",
                }
            }
            matches = [
                {
                    "route_id": "main",
                    "request_model_id": "gpt-4.1",
                    "status": "matched",
                    "basis": "official_id",
                    "model": {
                        "provider": "openai",
                        "model_id": "gpt-4.1",
                        "model_kind": "generation",
                        "identity_verified": True,
                        "detail_status": "parsed",
                    },
                }
            ]
            output = io.StringIO()
            with (
                patch(
                    "scripts.configure_api_pool.default_profile_path",
                    return_value=profile_path,
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_routes",
                    return_value=pool,
                ),
                patch(
                    "scripts.configure_api_pool.load_api_profile_dedicated_model_routes",
                    return_value={},
                ),
                patch(
                    "official_model_catalog.refresh_catalog_routes",
                    return_value={"route_matches": matches},
                ) as refresh,
                patch(
                    "scripts.configure_api_pool._register_scanned_catalog_routes",
                    return_value={
                        "registered": 1,
                        "declined": 0,
                        "skipped": 0,
                        "failed": 0,
                    },
                ) as register,
                patch(
                    "builtins.input",
                    side_effect=AssertionError("automatic sync prompted"),
                ),
                redirect_stdout(output),
            ):
                exit_code = main(["--sync-public-model-catalog"])

        self.assertEqual(exit_code, 0)
        refresh.assert_called_once_with(
            profile_path,
            {
                "main": {
                    "request_model_id": "gpt-4.1",
                    "expected_kind": "generation",
                }
            },
        )
        register.assert_called_once_with(
            profile_path,
            pool,
            {},
            matches,
            confirm=False,
        )
        self.assertIn("不携带 API Key", output.getvalue())

    def test_generation_route_rejects_non_generation_or_unparsed_catalog_entries(self):
        cases = (
            ("decision", "parsed"),
            ("generation", "unrecognized"),
        )
        for model_kind, detail_status in cases:
            with self.subTest(
                model_kind=model_kind,
                detail_status=detail_status,
            ), tempfile.TemporaryDirectory() as directory:
                profile_path = Path(directory) / "api-pool.json"
                profile_path.write_bytes(b"profile-sentinel")
                settings = self._settings()
                settings[0]["main"]["model"] = "gpt-4.1"
                public_model = {
                    "provider": "openai",
                    "model_id": "gpt-4.1",
                    "display_name": "Synthetic model",
                    "description": "",
                    "docs_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                    "source_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                    "source_document_url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
                    "source_document_fetched_at": "2026-11-29T08:00:00+00:00",
                    "checked_at": "2026-11-29",
                    "identity_verified": True,
                    "aliases": [],
                    "lifecycle": "active",
                    "model_kind": model_kind,
                    "context_window_tokens": 1_000,
                    "max_input_tokens": 900,
                    "max_output_tokens": 100,
                    "input_modalities": ["text"],
                    "output_modalities": ["text"],
                    "supported_endpoints": [],
                    "supported_features": [],
                    "output_dimension_min": None,
                    "output_dimension_max": None,
                    "detail_status": detail_status,
                }
                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        side_effect=("main", "cache"),
                    ),
                    patch(
                        "official_model_catalog.load_catalog_cache",
                        return_value={
                            "refreshed_at": "2026-11-29T08:00:00+00:00",
                            "models": [public_model],
                        },
                    ),
                    patch("builtins.input") as input_call,
                    patch("api_pool_store.read_secret") as read_secret,
                    patch("api_pool_store.write_secret") as write_secret,
                ):
                    output = io.StringIO()
                    with redirect_stdout(output):
                        _manage_model_capabilities(profile_path, settings)

                self.assertFalse(
                    capability_registry_path(profile_path).exists()
                )
                self.assertEqual(profile_path.read_bytes(), b"profile-sentinel")
                self.assertNotIn("导入以上已核验公开字段", output.getvalue())
                input_call.assert_not_called()
                read_secret.assert_not_called()
                write_secret.assert_not_called()

    def test_dedicated_google_routes_import_cached_public_docs_separately(self):
        cases = (
            (
                "decision",
                "gemini-decision",
                "google-decisions",
                "gemini-decision-1",
                """# Gemini Decision 1
Returns calibrated outcomes with zero output tokens for shared input up to 262,144 tokens.

## Model code
`gemini-decision-1`
""",
            ),
            (
                "embedding",
                "gemini",
                "google-genai",
                "gemini-embedding-2",
                """# Gemini Embedding 2
## gemini-embedding-2
* **Model code**
  `gemini-embedding-2`
* **Inputs** Text, image, video, audio, PDF
  **Output** Text embeddings
* **Input token limit** 8,192
* **Output dimension size** Flexible, supports: 128 - 3072, Recommended: 768, 1536, 3072
""",
            ),
        )
        for route_id, provider_id, protocol, model_id, detail in cases:
            with self.subTest(route_id=route_id), tempfile.TemporaryDirectory() as directory:
                profile_path = Path(directory) / "api-pool.json"
                profile_bytes = b"profile-sentinel"
                profile_path.write_bytes(profile_bytes)
                index_url = "https://aistudio.google.com/docs/models.md"
                detail_url = (
                    f"https://aistudio.google.com/docs/models/{model_id}.md"
                )
                index = (
                    "# Gemini models\n"
                    "* [Gemini Decision 1](/docs/models/gemini-decision-1)\n"
                    "* Calibrated decisions.\n"
                    "* `gemini-decision-1`\n"
                    "* [Gemini Embedding 2](/docs/models/gemini-embedding-2)\n"
                    "* Multimodal embeddings.\n"
                    "* `gemini-embedding-2`\n"
                )
                cache_path = catalog_cache_path(profile_path)
                cache_path.write_text(
                    json.dumps(
                        {
                            "version": 1,
                            "refreshed_at": "2026-11-29T08:00:00+00:00",
                            "documents": [
                                _public_doc(
                                    "google",
                                    "index",
                                    index_url,
                                    index,
                                ),
                                _public_doc(
                                    "google",
                                    "detail",
                                    detail_url,
                                    detail,
                                ),
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                cache_bytes = cache_path.read_bytes()
                route = {
                    "route_id": route_id,
                    "provider_id": provider_id,
                    "base_url": "https://generativelanguage.googleapis.com",
                    "model": model_id,
                    "protocol": protocol,
                }
                settings = (*self._settings(), {f"@{route_id}": route})
                output = io.StringIO()
                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        side_effect=(f"@{route_id}", "cache"),
                    ),
                    patch("builtins.input", return_value="yes"),
                    patch("api_pool_store.read_secret") as read_secret,
                    patch("api_pool_store.write_secret") as write_secret,
                    patch("credential_store.read_secret") as credential_read_secret,
                    redirect_stdout(output),
                ):
                    _manage_model_capabilities(profile_path, settings)

                registry_path = public_model_bindings_path(profile_path)
                records = load_public_model_bindings(registry_path)
                self.assertEqual(profile_path.read_bytes(), profile_bytes)
                self.assertEqual(cache_path.read_bytes(), cache_bytes)
                self.assertEqual(len(records), 1)
                self.assertEqual(records[0]["route_id"], route_id)
                self.assertEqual(records[0]["request_model_id"], model_id)
                self.assertEqual(records[0]["official_model_id"], model_id)
                self.assertFalse(
                    capability_registry_path(profile_path).exists()
                )
                self.assertIn("官方详情来源", output.getvalue())
                self.assertIn("已登记", output.getvalue())
                read_secret.assert_not_called()
                write_secret.assert_not_called()
                credential_read_secret.assert_not_called()

    def test_openai_compatible_mistral_embedding_imports_partial_dimensions(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_bytes = b"profile-sentinel"
            profile_path.write_bytes(profile_bytes)
            index_content = "Codestral Embed official model ID."
            detail_content = "Codestral Embed model details."
            capability_content = (
                "Codestral Embed API default dimension 1536; maximum 3072."
            )
            index_url = "https://docs.mistral.ai/models"
            detail_url = (
                "https://docs.mistral.ai/models/codestral-embed-25-05"
            )
            capability_url = (
                "https://docs.mistral.ai/inference/embeddings/"
                "code-embeddings"
            )
            source_payloads = (
                ("index", index_url, index_content),
                ("detail", detail_url, detail_content),
                ("capability", capability_url, capability_content),
            )
            model = {
                "provider": "mistral",
                "model_id": "codestral-embed",
                "display_name": "Codestral Embed",
                "description": "Code embeddings.",
                "docs_url": detail_url,
                "source_url": detail_url,
                "source_document_url": detail_url,
                "source_document_fetched_at": "2026-11-29T08:00:00+00:00",
                "source_document_sha256": hashlib.sha256(
                    detail_content.encode("utf-8")
                ).hexdigest(),
                "source_documents": [
                    {
                        "kind": kind,
                        "url": url,
                        "fetched_at": "2026-11-29T08:00:00+00:00",
                        "sha256": hashlib.sha256(
                            content.encode("utf-8")
                        ).hexdigest(),
                    }
                    for kind, url, content in source_payloads
                ],
                "checked_at": "2026-11-29",
                "identity_verified": True,
                "aliases": [],
                "lifecycle": "unknown",
                "model_kind": "embedding",
                "context_window_tokens": None,
                "max_input_tokens": None,
                "max_output_tokens": None,
                "input_modalities": ["text"],
                "output_modalities": ["embedding"],
                "supported_endpoints": [],
                "supported_features": [],
                "output_dimension_min": None,
                "output_dimension_max": 3072,
                "output_dimension_recommended": [],
                "capability_status": "conflicting_default",
                "detail_status": "parsed",
            }
            model["field_coverage"] = build_catalog_field_coverage(
                model,
                [
                    {
                        "provider": "mistral",
                        "kind": kind,
                        "url": url,
                        "fetched_at": "2026-11-29T08:00:00+00:00",
                        "sha256": hashlib.sha256(
                            content.encode("utf-8")
                        ).hexdigest(),
                        "content": content,
                    }
                    for kind, url, content in source_payloads
                ],
            )
            catalog = {
                "refreshed_at": "2026-11-29T08:00:00+00:00",
                "models": [model],
            }
            route = {
                "route_id": "embedding",
                "provider_id": "mistral",
                "base_url": "https://api.mistral.ai/v1",
                "model": "codestral-embed",
                "protocol": "openai-compatible",
            }
            settings = (*self._settings(), {"@embedding": route})
            output = io.StringIO()
            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("@embedding", "cache"),
                ),
                patch(
                    "official_model_catalog.load_catalog_cache",
                    return_value=catalog,
                ),
                patch("builtins.input", return_value="yes"),
                patch("api_pool_store.read_secret") as read_secret,
                patch("api_pool_store.write_secret") as write_secret,
                patch("credential_store.read_secret") as credential_read_secret,
                redirect_stdout(output),
            ):
                _manage_model_capabilities(profile_path, settings)

            self.assertEqual(profile_path.read_bytes(), profile_bytes)
            records = load_public_model_bindings(
                public_model_bindings_path(profile_path)
            )

        self.assertEqual(len(records), 1, output.getvalue())
        self.assertEqual(records[0]["official_provider"], "mistral")
        self.assertIsNone(records[0]["model"]["output_dimension_min"])
        self.assertEqual(records[0]["model"]["output_dimension_max"], 3072)
        self.assertEqual(records[0]["model"]["output_dimension_recommended"], [])
        self.assertIn("Embedding 输出维度=unknown-3072", output.getvalue())
        self.assertIn("仅保留原文:", output.getvalue())
        self.assertIn("output_dimension_recommended", output.getvalue())
        self.assertIn("未知:", output.getvalue())
        self.assertIn("output_dimension_min", output.getvalue())
        self.assertIn("已缓存官方能力说明资料", output.getvalue())
        coverage = records[0]["field_coverage"]["fields"]
        self.assertEqual(coverage["output_dimension_max"]["status"], "parsed")
        self.assertEqual(
            coverage["output_dimension_recommended"]["status"],
            "source-only",
        )
        read_secret.assert_not_called()
        write_secret.assert_not_called()
        credential_read_secret.assert_not_called()

    def test_removes_only_selected_capability_record(self):
        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            profile_bytes = b"existing-profile-sentinel"
            profile_path.write_bytes(profile_bytes)
            registry_path = capability_registry_path(profile_path)
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "request-model",
                        "endpoint_sha256": endpoint_fingerprint(
                            "https://api.example/v1"
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": None,
                        "max_output_tokens": None,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    },
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "other-model",
                        "endpoint_sha256": endpoint_fingerprint(
                            "https://api.example/v1"
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": None,
                        "max_output_tokens": None,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    },
                ],
                registry_path,
            )

            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("main", "remove"),
                ),
                patch("builtins.input", side_effect=("yes",)),
            ):
                _manage_model_capabilities(profile_path, self._settings())

            remaining = load_registry(registry_path)
            self.assertEqual(profile_path.read_bytes(), profile_bytes)

        self.assertEqual([record["request_model_id"] for record in remaining], ["other-model"])
