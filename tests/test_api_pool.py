import hashlib
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from openai import APIConnectionError

from api_pool import (
    MODEL_ORIGINS_ENV,
    POOL_ENV,
    model_origin_class_for_provider,
    resolve_pool_route,
)
from pipeline import (
    Config,
    ContentBlockedError,
    UnifiedAgent,
    get_primary_provider_route,
    validate_final_review_provider_configuration,
    validate_provider_configuration,
)
from scripts.configure_api_pool import (
    ROLES,
    _configure_embedding,
    activate,
    configure,
    main as configure_api_pool_main,
)
from api_pool_store import (
    clear_profile,
    clear_profile_api,
    get_profile_http_consent_targets,
    load_profile,
    migrate_v1_profile,
    save_profile,
    upgrade_profile_model_origins,
    upgrade_profile_roles,
)
from pipeline import validate_provider_base_url
from windows_credentials import CredentialStoreError, delete_secret, read_secret, write_secret
from utils import parse_provider_data_policy, require_provider_data_authorized


def _write_v1_profile(path, vault):
    pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
    assignments = {
        role: "main"
        for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
    }
    grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
    profile = {
        "version": 1,
        "pool": {
            "main": {
                **pool["main"],
                "credential_ref": "TranslatorAI/API/" + uuid.uuid4().hex,
            }
        },
        "assignments": assignments,
        "fallback": "",
        "grants": grants,
    }
    digest = __import__("hashlib").sha256(
        json.dumps(
            profile,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    old_ref = profile["pool"]["main"]["credential_ref"]
    vault[old_ref] = json.dumps(
        {"profile_sha256": digest, "key": "legacy-synthetic-key"}
    )
    path.write_text(json.dumps(profile, ensure_ascii=False), encoding="utf-8")
    return profile, old_ref, pool, assignments, grants


class PoolTests(unittest.IsolatedAsyncioTestCase):
    def test_api_wizard_requires_http_consent_before_reading_key(self):
        answers = [
            "main",
            "http://provider.test/v1",
            "yes",
            "model-a",
            "",
            *("main" for _ in ROLES),
            "",
            "",
            "unknown",
            "yes",
            "no",
        ]
        with patch(
            "builtins.input",
            side_effect=answers,
        ), patch(
            "getpass.getpass",
            return_value="synthetic-key",
        ) as get_key:
            settings = configure()

        self.assertTrue(settings[0]["main"]["allow_insecure_http"])
        get_key.assert_called_once()

    def test_api_wizard_http_decline_does_not_read_key(self):
        with patch(
            "builtins.input",
            side_effect=["main", "http://provider.test/v1", "no"],
        ), patch("getpass.getpass") as get_key:
            with self.assertRaisesRegex(PermissionError, "未授权公网 HTTP"):
                configure()
        get_key.assert_not_called()

    def test_clear_all_removes_profile_and_referenced_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            refs = [
                "TranslatorAI/API/" + uuid.uuid4().hex,
                "TranslatorAI/Embedding/" + uuid.uuid4().hex,
            ]
            path.write_text(json.dumps({
                "pool": {"main": {"credential_ref": refs[0]}},
                "embedding": {"credential_ref": refs[1]},
            }), encoding="utf-8")
            with patch("api_pool_store.delete_secret") as delete:
                self.assertTrue(clear_profile(path=path))
            self.assertFalse(path.exists())
            self.assertEqual([call.args[0] for call in delete.call_args_list], refs)
            self.assertFalse(clear_profile(path=path))

    def test_clear_single_unused_api_keeps_remaining_profile_loadable(self):
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            pool = {
                "main": {"base_url": "https://main.test/v1", "model": "main-model"},
                "spare": {"base_url": "https://spare.test/v1", "model": "spare-model"},
            }
            assignments = {
                role: "main"
                for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
            }
            grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
            with patch("api_pool_store.write_secret",
                       side_effect=lambda ref, value: vault.update({ref: value})), \
                 patch("api_pool_store.read_secret", side_effect=lambda ref: vault[ref]), \
                 patch("api_pool_store.delete_secret", side_effect=lambda ref: vault.pop(ref, None)):
                save_profile(
                    pool, assignments, "", grants,
                    {"main": "main-key", "spare": "spare-key"},
                    validate_provider_base_url, path=path,
                )
                clear_profile_api(
                    "spare", "", set(),
                    validate_url=validate_provider_base_url, path=path,
                )
                loaded = load_profile(validate_provider_base_url, path=path)
            self.assertEqual(set(loaded[0]), {"main"})
            self.assertEqual(loaded[4], {"main": "main-key"})

    def test_rejects_missing_and_malformed_slots(self):
        with patch.dict(os.environ, {POOL_ENV: "{}"}, clear=True):
            for name in ("pool:missing", "pool:../bad", "pool:"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    resolve_pool_route(name)

    def test_api_slot_with_dot_is_valid_at_runtime(self):
        slot = "GPT-6.Luna.JojoCode_GPT_Pro" + "x" * 37
        self.assertEqual(len(slot), 64)
        pool = {slot: {"base_url": "https://example.test/v1", "model": "gpt-6-luna"}}
        with patch.dict(os.environ, {POOL_ENV: json.dumps(pool)}, clear=True):
            route = resolve_pool_route(f"pool:{slot}")
        self.assertEqual(route["provider_id"], f"pool-{slot}")
        self.assertEqual(route["model"], "gpt-6-luna")
        self.assertEqual(route["key_env"], f"TRANSLATORAI_POOL_KEY_{slot.upper()}")
        self.assertEqual(
            parse_provider_data_policy(
                {route["provider_id"]: ["source_text"]}
            ),
            {route["provider_id"].lower(): frozenset({"source_text"})},
        )

    def test_pool_origin_is_bound_to_the_configured_request_model(self):
        pool = {
            "main": {
                "base_url": "https://provider.test/v1",
                "model": "model-a",
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Provider",
                "model_origin_evidence": "synthetic fixture",
                "model_origin_verified_at": "2026-11-23",
            },
        }
        with patch.dict(
            os.environ,
            {POOL_ENV: json.dumps(pool)},
            clear=True,
        ):
            self.assertEqual(
                model_origin_class_for_provider("pool-main", "model-a"),
                "overseas",
            )
            self.assertEqual(
                model_origin_class_for_provider("pool-main", "model-b"),
                "unknown",
            )
            self.assertEqual(
                model_origin_class_for_provider("pool-main"),
                "unknown",
            )
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                require_provider_data_authorized(
                    "pool-main",
                    {"source_text"},
                    {"pool-main": frozenset({"source_text"})},
                    model_id="model-b",
                )

    def test_runtime_pool_rejects_duplicate_json_identifiers(self):
        duplicate_pool = (
            '{"main":{"base_url":"https://one.test/v1","model":"model-a"},'
            '"main":{"base_url":"https://two.test/v1","model":"model-b"}}'
        )
        with patch.dict(os.environ, {POOL_ENV: duplicate_pool}, clear=True):
            with self.assertRaisesRegex(ValueError, "Invalid API pool"):
                resolve_pool_route("pool:main")

    def test_pool_route_rejects_incomplete_origin_metadata(self):
        invalid_entries = (
            {
                "model_origin_class": "unknown",
                "model_producer": [],
            },
            {
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Provider",
                "model_origin_evidence": "synthetic fixture",
                "model_origin_verified_at": "2026-W01-1",
            },
            {"model_origin_class": []},
        )
        for origin in invalid_entries:
            with self.subTest(origin=origin), patch.dict(
                os.environ,
                {
                    POOL_ENV: json.dumps({
                        "main": {
                            "base_url": "https://provider.test/v1",
                            "model": "model-a",
                            **origin,
                        },
                    }),
                },
                clear=True,
            ):
                with self.assertRaises(ValueError):
                    resolve_pool_route("pool:main")

    def test_direct_provider_origin_registry_requires_explicit_valid_evidence(self):
        overseas_origin = {
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Provider",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-23",
        }
        with patch.dict(
            os.environ,
            {
                MODEL_ORIGINS_ENV: json.dumps({
                    "jojo": {"gpt-6-luna": overseas_origin},
                }),
            },
            clear=True,
        ):
            route = get_primary_provider_route("gpt-6-Luna")
            self.assertEqual(route.provider_id, "jojo")
            self.assertEqual(
                model_origin_class_for_provider(route.provider_id, "gpt-6-Luna"),
                "overseas",
            )
            self.assertEqual(
                model_origin_class_for_provider("jyqf", "deepseek-v4.1-flash"),
                "unknown",
            )
            policy = {
                "jojo": frozenset({"source_text"}),
                "jyqf": frozenset({"source_text"}),
            }
            require_provider_data_authorized(
                "jojo",
                {"source_text"},
                policy,
                model_id="gpt-6-Luna",
            )
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                require_provider_data_authorized(
                    "jyqf",
                    {"source_text"},
                    policy,
                    model_id="deepseek-v4.1-flash",
                )

        invalid_registries = (
            {"jojo": {"gpt-6-luna": {"model_origin_class": "overseas"}}},
            {
                "jojo": {"gpt-6-luna": overseas_origin},
                "JOJO": {"gpt-6-luna": overseas_origin},
            },
            {
                "jojo": {
                    "gpt-6-luna": overseas_origin,
                    "GPT-6-LUNA": overseas_origin,
                },
            },
            {
                "jojo": {
                    "gpt-6-luna": {
                        **overseas_origin,
                        "model_origin_verified_at": "2026-W01-1",
                    },
                },
            },
        )
        for registry in invalid_registries:
            with self.subTest(registry=registry), patch.dict(
                os.environ,
                {MODEL_ORIGINS_ENV: json.dumps(registry)},
                clear=True,
            ):
                with self.assertRaises(ValueError):
                    model_origin_class_for_provider("jojo", "gpt-6-luna")

        duplicate_origin = json.dumps(overseas_origin)
        duplicate_registry = (
            '{"jojo":{"gpt-6-luna":'
            + duplicate_origin
            + ',"gpt-6-luna":'
            + duplicate_origin
            + "}}"
        )
        with patch.dict(
            os.environ,
            {MODEL_ORIGINS_ENV: duplicate_registry},
            clear=True,
        ), self.assertRaisesRegex(ValueError, "Invalid model origin registry"):
            model_origin_class_for_provider("jojo", "gpt-6-luna")

    def test_direct_provider_origins_are_bound_to_provider_and_model(self):
        origins = {
            "model-a": {
                "model_origin_class": "overseas",
                "model_producer": "Synthetic A",
                "model_origin_evidence": "synthetic fixture",
                "model_origin_verified_at": "2026-11-23",
            },
            "model-b": {
                "model_origin_class": "domestic",
                "model_producer": "Synthetic B",
                "model_origin_evidence": "synthetic fixture",
                "model_origin_verified_at": "2026-11-23",
            },
        }
        with patch.dict(
            os.environ,
            {MODEL_ORIGINS_ENV: json.dumps({"sakura": origins})},
            clear=True,
        ):
            self.assertEqual(
                model_origin_class_for_provider("sakura", "model-a"),
                "overseas",
            )
            self.assertEqual(
                model_origin_class_for_provider("sakura", "model-b"),
                "domestic",
            )
            self.assertEqual(
                model_origin_class_for_provider("sakura", "unregistered-model"),
                "unknown",
            )
            with self.assertRaisesRegex(PermissionError, "origin is domestic"):
                require_provider_data_authorized(
                    "sakura",
                    {"source_text"},
                    {"sakura": frozenset({"source_text"})},
                    model_id="model-b",
                )

    def test_embedding_origin_does_not_apply_to_other_models_from_same_provider(self):
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Embedding Producer",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-23",
        }
        generation_origin = {
            "model_origin_class": "domestic",
            "model_producer": "Synthetic Generation Producer",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-23",
        }
        with patch.dict(
            os.environ,
            {
                "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(embedding),
                MODEL_ORIGINS_ENV: json.dumps({
                    "gemini": {
                        "gemini-3.1-flash-lite": generation_origin,
                    },
                }),
            },
            clear=True,
        ):
            self.assertEqual(
                model_origin_class_for_provider("gemini", "gemini-embedding-2"),
                "overseas",
            )
            self.assertEqual(
                model_origin_class_for_provider("gemini", "gemini-3.1-flash-lite"),
                "domestic",
            )
            self.assertEqual(
                model_origin_class_for_provider("gemini", "unregistered-model"),
                "unknown",
            )

    def test_pipeline_preflight_uses_the_model_bound_legacy_origin(self):
        categories = frozenset(
            {"source_text", "translation_text", "book_knowledge"}
        )
        overseas_origin = {
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Provider",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-23",
        }
        registry = {"sakura": {"sakura": overseas_origin}}
        with (
            patch.dict(
                os.environ,
                {MODEL_ORIGINS_ENV: json.dumps(registry)},
                clear=True,
            ),
            patch.object(Config, "INITIAL_MODEL", "sakura"),
            patch.object(Config, "ANNOTATION_MODEL", "sakura"),
            patch.object(Config, "PROOFREAD_MODEL", "sakura"),
            patch.object(Config, "STYLE_MODEL", "sakura"),
            patch.object(Config, "STRICT_REFLECTION_MODE", False),
            patch.object(Config, "JYQF_FALLBACK_ENABLED", False),
            patch.object(Config, "GEMINI_FALLBACK_ENABLED", False),
            patch.object(Config, "PROVIDER_DATA_POLICY", {"sakura": categories}),
            patch.object(Config, "SAKURA_BASE_URL", "https://sakura.test/v1"),
            patch("pipeline.get_base_url", side_effect=lambda url: url),
            patch("pipeline.get_api_key", return_value="synthetic-key"),
        ):
            validate_provider_configuration()
            with patch.object(Config, "INITIAL_MODEL", "qwen3.6-plus"):
                with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                    validate_provider_configuration()

    def test_direct_provider_origin_is_not_inferred_from_provider_id(self):
        with patch.dict(
            os.environ,
            {MODEL_ORIGINS_ENV: "{}"},
            clear=True,
        ):
            self.assertEqual(
                model_origin_class_for_provider("jojo", "gpt-6-luna"),
                "unknown",
            )
            self.assertEqual(
                model_origin_class_for_provider("deepseek", "deepseek-flash"),
                "unknown",
            )

    def test_api_slot_over_64_characters_is_rejected(self):
        slot = "A" + "x" * 64
        with patch.dict(os.environ, {POOL_ENV: json.dumps({slot: {}})}, clear=True):
            with self.assertRaisesRegex(ValueError, "Invalid API pool slot"):
                resolve_pool_route(f"pool:{slot}")

    def test_pool_route_carries_only_explicit_http_authorization(self):
        entries = {
            "default": {
                "base_url": "https://secure.test/v1",
                "model": "secure-model",
            },
            "opted-in": {
                "base_url": "http://provider.test/v1",
                "model": "http-model",
                "allow_insecure_http": True,
            },
        }
        with patch.dict(os.environ, {POOL_ENV: json.dumps(entries)}, clear=True):
            secure = resolve_pool_route("pool:default")
            opted_in = resolve_pool_route("pool:opted-in")
            route = get_primary_provider_route("pool:opted-in")

        self.assertNotIn("allow_insecure_http", secure)
        self.assertTrue(opted_in["allow_insecure_http"])
        self.assertTrue(route.allow_insecure_http)

    def test_saved_http_profile_requires_fresh_per_run_consent(self):
        pool = {
            "main": {
                "base_url": "http://provider.test/v1",
                "model": "model-a",
                "allow_insecure_http": True,
            }
        }
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        embedding = {
            "provider": "embedding",
            "protocol": "openai-compatible",
            "base_url": "http://embedding.test/v1",
            "model": "embedding-model",
            "grants": ["source_text"],
            "api_key": "synthetic-embedding-key",
            "allow_insecure_http": True,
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
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-key"},
                    validate_provider_base_url,
                    embedding=embedding,
                    path=path,
                )
                serialized = json.loads(path.read_text(encoding="utf-8"))
                self.assertNotIn(
                    "allow_insecure_http",
                    serialized["pool"]["main"],
                )
                self.assertNotIn(
                    "allow_insecure_http",
                    serialized["embedding"],
                )
                self.assertEqual(
                    get_profile_http_consent_targets(path=path),
                    (("main",), True),
                )
                with self.assertRaisesRegex(
                    ValueError,
                    "Non-loopback provider URLs must use HTTPS",
                ):
                    load_profile(validate_provider_base_url, path=path)
                with self.assertRaisesRegex(
                    ValueError,
                    "Non-loopback provider URLs must use HTTPS",
                ):
                    load_profile(
                        validate_provider_base_url,
                        path=path,
                        allow_insecure_http_slots={"main"},
                    )

                settings = load_profile(
                    validate_provider_base_url,
                    path=path,
                    allow_insecure_http_slots={"main"},
                    allow_insecure_http_embedding=True,
                )

        self.assertTrue(settings[0]["main"]["allow_insecure_http"])
        self.assertEqual(settings[4], {"main": "synthetic-key"})
        self.assertTrue(settings[5]["allow_insecure_http"])
        self.assertEqual(settings[5]["api_key"], "synthetic-embedding-key")

    def test_saved_http_profile_requires_per_run_consent_before_loading_keys(self):
        pool = {
            "main": {
                "base_url": "http://provider.test/v1",
                "model": "model-a",
                "allow_insecure_http": True,
            }
        }
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        vault = {}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-key"},
                    validate_provider_base_url,
                    path=path,
                )

            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ), patch(
                "scripts.configure_api_pool._persistent_profile_path",
                return_value=path,
            ), patch(
                "scripts.configure_api_pool.activate",
            ) as activate_pool, patch(
                "builtins.input",
                side_effect=["yes", "yes", "no"],
            ), patch.dict(os.environ, {}, clear=True):
                result = configure_api_pool_main([])

            self.assertEqual(result, 0)
            self.assertTrue(
                activate_pool.call_args.args[0]["main"]["allow_insecure_http"]
            )

            with patch(
                "api_pool_store.read_secret",
                side_effect=AssertionError("credentials must not be read"),
            ), patch(
                "scripts.configure_api_pool._persistent_profile_path",
                return_value=path,
            ), patch(
                "scripts.configure_api_pool.activate",
            ) as activate_pool, patch(
                "builtins.input",
                side_effect=["yes", "no"],
            ), patch.dict(os.environ, {}, clear=True):
                result = configure_api_pool_main([])

            self.assertEqual(result, 1)
            activate_pool.assert_not_called()

    async def test_request_sends_real_model_id(self):
        pool = {"primary": {"base_url": "https://example.test/v1", "model": "vendor-model"}}
        response = MagicMock()
        response.choices[0].finish_reason = "stop"
        response.choices[0].message.content = "ok"
        client = MagicMock()
        client.chat.completions.create = AsyncMock(return_value=response)
        with patch.dict(os.environ, {POOL_ENV: json.dumps(pool)}, clear=True):
            with patch("pipeline.get_openai_client", return_value=client):
                result = await UnifiedAgent("pool:primary", "instruction")._call_primary("x", "y")
        self.assertEqual(result, "ok")
        self.assertEqual(client.chat.completions.create.await_args.kwargs["model"], "vendor-model")

    def test_fallback_requires_its_own_authorization(self):
        pool = {
            "primary": {"base_url": "https://primary.test/v1", "model": "p"},
            "backup": {"base_url": "https://backup.test/v1", "model": "b"},
        }
        env = {
            POOL_ENV: json.dumps(pool),
            "TRANSLATORAI_POOL_FALLBACK": "pool:backup",
            "TRANSLATORAI_POOL_KEY_PRIMARY": "test",
            "TRANSLATORAI_POOL_KEY_BACKUP": "test",
        }
        with patch.dict(os.environ, env, clear=True):
            with patch.object(Config, "INITIAL_MODEL", "pool:primary"), \
                 patch.object(Config, "PROOFREAD_MODEL", "pool:primary"), \
                 patch.object(Config, "STYLE_MODEL", "pool:primary"), \
                 patch.object(Config, "JYQF_FALLBACK_ENABLED", False), \
                 patch.object(Config, "GEMINI_FALLBACK_ENABLED", False), \
                 patch.object(Config, "PROVIDER_DATA_POLICY", {
                     "pool-primary": frozenset({"source_text", "translation_text", "book_knowledge"})
                 }):
                with self.assertRaises(PermissionError):
                    validate_provider_configuration()

    async def test_temporary_error_falls_back_once_but_block_does_not(self):
        pool = {
            "primary": {"base_url": "https://primary.test/v1", "model": "p"},
            "backup": {"base_url": "https://backup.test/v1", "model": "b"},
        }
        env = {POOL_ENV: json.dumps(pool), "TRANSLATORAI_POOL_FALLBACK": "pool:backup"}
        agent = UnifiedAgent("pool:primary", "instruction")
        error = APIConnectionError(request=object())
        with patch.dict(os.environ, env, clear=True):
            with patch.object(agent, "_call_primary", new_callable=AsyncMock,
                              side_effect=[error, "recovered"]) as call:
                self.assertEqual(await agent.call("synthetic"), "recovered")
                self.assertEqual(call.await_count, 2)
                self.assertEqual(call.await_args.kwargs["route"].request_model, "b")
                self.assertEqual(call.await_args.kwargs["max_retries"], 0)
            with patch.object(agent, "_call_primary", new_callable=AsyncMock,
                              side_effect=ContentBlockedError("blocked")) as call:
                with self.assertRaises(ContentBlockedError):
                    await agent.call("synthetic")
                self.assertEqual(call.await_count, 1)

    def test_wizard_activates_only_assigned_slots_and_refreshes_runtime_config(self):
        config_fields = (
            "WORKSPACE_DIR", "RAW_DIR", "OUTPUT_DIR", "TRANSLATION_OUTPUT_MODE",
            "GLOSSARY_PATH", "GUIDELINES_PATH", "INFO_PATH", "STORY_SUMMARY_PATH",
            "TM_PATH", "TM_REVIEWED_PATH", "AI_EDITION_ROOT", "CHAPTER_MAP",
            "SOURCE_MANIFEST_PATH", "REQUIRE_REVIEWED_PUBLICATION",
            "TRANSLATION_RUN_ID", "REQUIRE_REVIEWED_STORY_SUMMARY",
            "EXPECTED_BOOK_BUNDLE", "REQUIRE_REVIEWED_CHAPTER_KNOWLEDGE",
            "REQUIRE_REVIEWED_GLOSSARY", "ALLOW_UNREVIEWED_TM",
            "INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL",
            "ANNOTATION_MODEL", "KNOWLEDGE_MODEL", "REFLECTION_MODEL",
            "FINAL_REVIEW_MODEL",
            "JYQF_FALLBACK_ENABLED", "GEMINI_FALLBACK_ENABLED",
            "API_TIMEOUT", "PROVIDER_DATA_POLICY",
        )
        previous_config = {name: getattr(Config, name) for name in config_fields}
        def restore_config():
            for name, value in previous_config.items():
                setattr(Config, name, value)

        self.addCleanup(restore_config)
        answers = iter([
            "main", "https://main.test/v1", "model-a",
            "backup", "https://backup.test/v1", "model-b",
            "unused", "https://unused.test/v1", "model-unused", "",
            "main", "main", "main", "main", "main", "main",
            "", "backup",
            "overseas", "Synthetic Main Provider", "synthetic fixture", "2026-11-22",
            "overseas", "Synthetic Backup Provider", "synthetic fixture", "2026-11-22",
            "yes", "yes",
            "no",
        ])
        with tempfile.TemporaryDirectory() as directory, \
             patch.dict(os.environ, {
                 "TEST_WORKSPACE_DIR": directory,
                 "TRANSLATORAI_POOL_KEY_UNUSED": "stale",
                 "ANNOTATION_MODEL": "pool:stale",
                 "KNOWLEDGE_MODEL": "pool:stale",
                 "REFLECTION_MODEL": "pool:stale",
                 "FINAL_REVIEW_MODEL": "pool:stale",
             }, clear=True), \
             patch("builtins.input", side_effect=lambda _: next(answers)), \
             patch("getpass.getpass", side_effect=["secret-a", "secret-b"]) as get_key:
            activate(*configure())
            Config.load_config()
            validate_provider_configuration()
            self.assertEqual(os.environ["INITIAL_MODEL"], "pool:main")
            self.assertEqual(Config.INITIAL_MODEL, "pool:main")
            self.assertEqual(Config.PROOFREAD_MODEL, "pool:main")
            self.assertEqual(Config.STYLE_MODEL, "pool:main")
            self.assertEqual(Config.ANNOTATION_MODEL, "pool:main")
            self.assertEqual(Config.KNOWLEDGE_MODEL, "pool:main")
            self.assertEqual(Config.REFLECTION_MODEL, "pool:main")
            self.assertIsNone(Config.FINAL_REVIEW_MODEL)
            self.assertNotIn("FINAL_REVIEW_MODEL", os.environ)
            self.assertEqual(get_primary_provider_route("pool:main").request_model, "model-a")
            self.assertNotIn("secret", os.environ[POOL_ENV])
            self.assertEqual(os.environ["TRANSLATORAI_POOL_FALLBACK"], "pool:backup")
            self.assertNotIn("TRANSLATORAI_POOL_KEY_UNUSED", os.environ)
            self.assertEqual(get_key.call_count, 2)
            self.assertNotIn("unused", json.loads(os.environ[POOL_ENV]))

    def test_optional_reviewer_is_configured_and_receives_full_data_grant(self):
        answers = iter([
            "main", "https://main.test/v1", "translation-model",
            "review", "https://review.test/v1", "review-model", "",
            "main", "main", "main", "main", "main", "main", "review", "",
            "unknown", "unknown", "yes", "yes", "no",
        ])
        with patch("builtins.input", side_effect=lambda _: next(answers)), \
             patch("getpass.getpass", side_effect=["translation-key", "review-key"]):
            _, assignments, fallback, grants, keys, embedding = configure()

        self.assertEqual(assignments["FINAL_REVIEW_MODEL"], "review")
        self.assertEqual(fallback, "")
        self.assertEqual(
            grants["pool-review"],
            ["book_knowledge", "source_text", "translation_text"],
        )
        self.assertEqual(set(keys), {"main", "review"})
        self.assertIsNone(embedding)

    def test_wizard_assigns_minimum_data_categories_per_role(self):
        slots = (
            "annotator",
            "knowledge",
            "translator",
            "proofreader",
            "reflector",
            "stylist",
        )
        answers = []
        for index, slot in enumerate(slots):
            answers.extend(
                [slot, f"https://{slot}.test/v1", f"model-{index}"]
            )
        answers.extend([
            "", *slots, "", "", *("unknown" for _ in slots),
            *("yes" for _ in slots), "no",
        ])
        answer_iter = iter(answers)
        with patch(
            "builtins.input",
            side_effect=lambda _: next(answer_iter),
        ), patch(
            "getpass.getpass",
            side_effect=[f"synthetic-{slot}-key" for slot in slots],
        ):
            _, assignments, fallback, grants, keys, embedding = configure()

        self.assertEqual(
            assignments,
            {
                "ANNOTATION_MODEL": "annotator",
                "KNOWLEDGE_MODEL": "knowledge",
                "INITIAL_MODEL": "translator",
                "PROOFREAD_MODEL": "proofreader",
                "REFLECTION_MODEL": "reflector",
                "STYLE_MODEL": "stylist",
            },
        )
        self.assertEqual(fallback, "")
        self.assertEqual(
            grants,
            {
                "pool-annotator": ["book_knowledge", "source_text"],
                "pool-knowledge": ["book_knowledge", "source_text"],
                "pool-translator": ["book_knowledge", "source_text"],
                "pool-proofreader": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
                "pool-reflector": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
                "pool-stylist": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
            },
        )
        self.assertEqual(set(keys), set(slots))
        self.assertIsNone(embedding)

    def test_wizard_rejects_reviewer_route_shared_with_rework_model(self):
        answers = iter([
            "main", "https://main.test/v1", "translation-model",
            "writer", "https://writer.test/v1", "writer-model", "",
            "main", "main", "main", "writer", "main", "main", "writer",
        ])
        with patch("builtins.input", side_effect=lambda _: next(answers)):
            with self.assertRaisesRegex(ValueError, "校对/返工模型"):
                configure()

    def test_v3_profile_round_trip_and_final_review_preflight(self):
        pool = {
            "translator": {
                "base_url": "https://translation.test/v1",
                "model": "translation-model",
            },
            "reviewer": {
                "base_url": "https://review.test/v1",
                "model": "review-model",
            },
        }
        assignments = {
            "INITIAL_MODEL": "translator",
            "PROOFREAD_MODEL": "translator",
            "STYLE_MODEL": "translator",
            "FINAL_REVIEW_MODEL": "reviewer",
        }
        grants = {
            "pool-translator": [
                "source_text",
                "translation_text",
                "book_knowledge",
            ],
            "pool-reviewer": [
                "source_text",
                "translation_text",
                "book_knowledge",
            ],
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
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"translator": "translation-key", "reviewer": "review-key"},
                    validate_provider_base_url,
                    path=path,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                settings = load_profile(validate_provider_base_url, path=path)

            self.assertEqual(profile["version"], 3)
            self.assertEqual(settings[1], assignments)
            self.assertNotIn("review-key", path.read_text(encoding="utf-8"))
            with patch.dict(os.environ, {}, clear=True):
                activate(*settings)
                self.assertEqual(
                    os.environ["FINAL_REVIEW_MODEL"],
                    "pool:reviewer",
                )
                self.assertEqual(
                    json.loads(os.environ["PROVIDER_DATA_POLICY"])["pool-reviewer"],
                    ["book_knowledge", "source_text", "translation_text"],
                )

        runtime_pool = {
            slot: {key: value for key, value in entry.items() if key != "credential_ref"}
            for slot, entry in profile["pool"].items()
        }
        policy = {provider: frozenset(values) for provider, values in grants.items()}
        with patch.dict(
            os.environ,
            {
                POOL_ENV: json.dumps(runtime_pool),
                "TRANSLATORAI_POOL_KEY_REVIEWER": "review-key",
            },
            clear=True,
        ), patch.object(Config, "INITIAL_MODEL", "pool:translator"), \
             patch.object(Config, "FINAL_REVIEW_MODEL", "pool:reviewer"), \
             patch.object(Config, "PROVIDER_DATA_POLICY", policy):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                validate_final_review_provider_configuration()

            for entry in runtime_pool.values():
                entry.update({
                    "model_origin_class": "overseas",
                    "model_producer": "Example Overseas Provider",
                    "model_origin_evidence": "synthetic test fixture",
                    "model_origin_verified_at": "2026-11-22",
                })
            with patch.dict(os.environ, {POOL_ENV: json.dumps(runtime_pool)}):
                validate_final_review_provider_configuration()

                with patch.object(
                    Config,
                    "PROVIDER_DATA_POLICY",
                    {"pool-reviewer": frozenset({"source_text", "book_knowledge"})},
                ), self.assertRaises(PermissionError):
                    validate_final_review_provider_configuration()

                with patch.object(Config, "INITIAL_MODEL", "pool:reviewer"), \
                     self.assertRaisesRegex(ValueError, "different endpoint"):
                    validate_final_review_provider_configuration()

    def test_v4_role_upgrade_keeps_backup_credentials_and_clears_them(self):
        pool = {
            "translator": {
                "base_url": "https://translation.test/v1",
                "model": "translation-model",
            },
            "writer": {
                "base_url": "https://writer.test/v1",
                "model": "writer-model",
            },
            "stylist": {
                "base_url": "https://style.test/v1",
                "model": "style-model",
            },
            "reviewer": {
                "base_url": "https://review.test/v1",
                "model": "review-model",
            },
        }
        legacy_assignments = {
            "INITIAL_MODEL": "translator",
            "PROOFREAD_MODEL": "writer",
            "STYLE_MODEL": "stylist",
            "FINAL_REVIEW_MODEL": "reviewer",
        }
        legacy_grants = {
            "pool-translator": ["source_text", "book_knowledge"],
            "pool-writer": [
                "source_text",
                "translation_text",
                "book_knowledge",
            ],
            "pool-stylist": [
                "source_text",
                "translation_text",
                "book_knowledge",
            ],
            "pool-reviewer": [
                "source_text",
                "translation_text",
                "book_knowledge",
            ],
        }
        assignments = {
            "ANNOTATION_MODEL": "writer",
            "KNOWLEDGE_MODEL": "writer",
            "INITIAL_MODEL": "translator",
            "PROOFREAD_MODEL": "writer",
            "REFLECTION_MODEL": "translator",
            "STYLE_MODEL": "stylist",
            "FINAL_REVIEW_MODEL": "reviewer",
        }
        keys = {
            "translator": "synthetic-translation-key",
            "writer": "synthetic-writer-key",
            "stylist": "synthetic-style-key",
            "reviewer": "synthetic-review-key",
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
                    legacy_assignments,
                    "",
                    legacy_grants,
                    keys,
                    validate_provider_base_url,
                    path=path,
                )
                old_profile = json.loads(path.read_text(encoding="utf-8"))
                authorizations = []

                def authorize(provider, categories):
                    authorizations.append((provider, categories))
                    return True

                settings, backup_path = upgrade_profile_roles(
                    assignments,
                    authorize,
                    validate_provider_base_url,
                    path=path,
                )

                upgraded = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(upgraded["version"], 5)
                self.assertEqual(
                    upgraded["pool"]["translator"]["model_origin_class"],
                    "unknown",
                )
                self.assertEqual(settings[1], assignments)
                self.assertEqual(
                    settings[3]["pool-translator"],
                    ["book_knowledge", "source_text", "translation_text"],
                )
                self.assertEqual(
                    authorizations,
                    [("pool-translator", ["translation_text"])],
                )
                self.assertEqual(json.loads(backup_path.read_text()), old_profile)
                self.assertEqual(
                    load_profile(
                        validate_provider_base_url,
                        path=backup_path,
                    )[1],
                    legacy_assignments,
                )
                self.assertEqual(len(vault), 8)

                with patch.dict(os.environ, {}, clear=True):
                    activate(*settings)
                    self.assertEqual(
                        os.environ["ANNOTATION_MODEL"],
                        "pool:writer",
                    )
                    self.assertEqual(
                        os.environ["KNOWLEDGE_MODEL"],
                        "pool:writer",
                    )
                    self.assertEqual(
                        os.environ["REFLECTION_MODEL"],
                        "pool:translator",
                    )

                self.assertTrue(clear_profile(path=path))
                self.assertFalse(path.exists())
                self.assertFalse(backup_path.exists())
                self.assertEqual(vault, {})

    def test_v4_role_upgrade_requires_new_data_authorization_before_backup(self):
        pool = {
            "translator": {
                "base_url": "https://translation.test/v1",
                "model": "translation-model",
            },
            "writer": {
                "base_url": "https://writer.test/v1",
                "model": "writer-model",
            },
        }
        legacy_assignments = {
            "INITIAL_MODEL": "translator",
            "PROOFREAD_MODEL": "writer",
            "STYLE_MODEL": "writer",
        }
        grants = {
            "pool-translator": ["source_text", "book_knowledge"],
            "pool-writer": [
                "source_text",
                "translation_text",
                "book_knowledge",
            ],
        }
        assignments = {
            "ANNOTATION_MODEL": "writer",
            "KNOWLEDGE_MODEL": "writer",
            "INITIAL_MODEL": "translator",
            "PROOFREAD_MODEL": "writer",
            "REFLECTION_MODEL": "translator",
            "STYLE_MODEL": "writer",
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
                    legacy_assignments,
                    "",
                    grants,
                    {"translator": "synthetic-translation-key", "writer": "synthetic-writer-key"},
                    validate_provider_base_url,
                    path=path,
                )
                old_bytes = path.read_bytes()
                with self.assertRaisesRegex(PermissionError, "未获明确授权"):
                    upgrade_profile_roles(
                        assignments,
                        lambda provider, categories: False,
                        validate_provider_base_url,
                        path=path,
                    )

                self.assertEqual(path.read_bytes(), old_bytes)
                self.assertEqual(list(Path(directory).glob("*.backup.json")), [])
                self.assertEqual(len(vault), 2)

    def test_v5_profile_persists_origin_evidence_and_enforces_it_for_pool_and_embedding(self):
        origin_fields = {
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Overseas Provider",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-22",
        }
        pool = {
            "main": {
                "base_url": "https://provider.test/v1",
                "model": "model-a",
                **origin_fields,
            },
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
            ],
        }
        embedding = {
            "provider": "embed_primary",
            "protocol": "openai-compatible",
            "base_url": "https://embed.test/v1",
            "model": "embedding-model",
            "grants": ["source_text"],
            "api_key": "synthetic-embedding-key",
            "model_origin_class": "domestic",
            "model_producer": "Synthetic Domestic Provider",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-22",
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
            ):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-generation-key"},
                    validate_provider_base_url,
                    embedding=embedding,
                    path=path,
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                settings = load_profile(validate_provider_base_url, path=path)

            self.assertEqual(profile["version"], 5)
            self.assertEqual(
                {
                    field: profile["pool"]["main"][field]
                    for field in origin_fields
                },
                origin_fields,
            )
            self.assertEqual(
                settings[0]["main"]["model_origin_class"],
                "overseas",
            )
            self.assertEqual(
                settings[5]["model_origin_class"],
                "domestic",
            )

            with patch.dict(os.environ, {}, clear=True):
                activate(*settings)
                self.assertEqual(
                    resolve_pool_route("pool:main")["model_origin_class"],
                    "overseas",
                )
                self.assertEqual(
                    model_origin_class_for_provider(
                        "embed_primary",
                        "embedding-model",
                    ),
                    "domestic",
                )
                policy = {
                    "pool-main": frozenset(
                        {"source_text", "translation_text", "book_knowledge"}
                    ),
                    "embed_primary": frozenset({"source_text"}),
                }
                require_provider_data_authorized(
                    "pool-main",
                    {"source_text", "translation_text", "book_knowledge"},
                    policy,
                    model_id="model-a",
                )
                with self.assertRaisesRegex(
                    PermissionError,
                    "origin is domestic",
                ):
                    require_provider_data_authorized(
                        "embed_primary",
                        {"source_text"},
                        policy,
                        model_id="embedding-model",
                    )

    def test_v4_origin_migration_backs_up_profile_and_preserves_existing_keys(self):
        pool = {
            "translator": {
                "base_url": "https://translation.test/v1",
                "model": "translation-model",
            },
            "reviewer": {
                "base_url": "https://review.test/v1",
                "model": "review-model",
            },
        }
        legacy_assignments = {
            "INITIAL_MODEL": "translator",
            "PROOFREAD_MODEL": "translator",
            "STYLE_MODEL": "translator",
            "FINAL_REVIEW_MODEL": "reviewer",
        }
        grants = {
            f"pool-{slot}": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
            for slot in pool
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
            ):
                save_profile(
                    pool,
                    legacy_assignments,
                    "",
                    grants,
                    {
                        "translator": "synthetic-translation-key",
                        "reviewer": "synthetic-review-key",
                    },
                    validate_provider_base_url,
                    path=path,
                )

                profile = json.loads(path.read_text(encoding="utf-8"))
                profile["version"] = 4
                profile["assignments"] = {
                    "ANNOTATION_MODEL": "translator",
                    "KNOWLEDGE_MODEL": "translator",
                    "INITIAL_MODEL": "translator",
                    "PROOFREAD_MODEL": "translator",
                    "REFLECTION_MODEL": "translator",
                    "STYLE_MODEL": "translator",
                    "FINAL_REVIEW_MODEL": "reviewer",
                }
                digest = hashlib.sha256(
                    json.dumps(
                        profile,
                        sort_keys=True,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode("utf-8")
                ).hexdigest()
                for entry in profile["pool"].values():
                    vault[entry["credential_ref"]] = json.dumps({
                        "profile_sha256": digest,
                        "key": json.loads(vault[entry["credential_ref"]])["key"],
                    })
                path.write_text(
                    json.dumps(profile, ensure_ascii=False),
                    encoding="utf-8",
                )
                original_profile = json.loads(path.read_text(encoding="utf-8"))
                origins = {
                    slot: {
                        "model_origin_class": "overseas",
                        "model_producer": f"Synthetic {slot} Provider",
                        "model_origin_evidence": "synthetic test fixture",
                        "model_origin_verified_at": "2026-11-22",
                    }
                    for slot in pool
                }
                origins["embedding"] = {
                    "model_origin_class": "unknown",
                    "model_producer": "",
                    "model_origin_evidence": "",
                    "model_origin_verified_at": "",
                }
                settings, backup_path = upgrade_profile_model_origins(
                    {slot: origin for slot, origin in origins.items() if slot != "embedding"},
                    validate_url=validate_provider_base_url,
                    path=path,
                )

            upgraded = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(upgraded["version"], 5)
            self.assertEqual(json.loads(backup_path.read_text()), original_profile)
            self.assertEqual(settings[4], {
                "translator": "synthetic-translation-key",
                "reviewer": "synthetic-review-key",
            })
            self.assertEqual(len(vault), 4)

    def test_saved_profile_wizard_offers_explicit_v4_role_upgrade(self):
        pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "main-model",
            },
            "reviewer": {
                "base_url": "https://review.test/v1",
                "model": "review-model",
            },
        }
        assignments = {
            "INITIAL_MODEL": "main",
            "PROOFREAD_MODEL": "main",
            "STYLE_MODEL": "main",
            "FINAL_REVIEW_MODEL": "reviewer",
        }
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
            "pool-reviewer": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ],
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
                    {"main": "synthetic-main-key", "reviewer": "synthetic-review-key"},
                    validate_provider_base_url,
                    path=path,
                )
                answer_iter = iter(
                    [
                        "yes", "yes", "", "", "", "", "", "", "", "yes",
                        "", "",
                    ]
                )
                with patch(
                    "scripts.configure_api_pool._persistent_profile_path",
                    return_value=path,
                ), patch(
                    "builtins.input",
                    side_effect=lambda _: next(answer_iter),
                ), patch(
                    "getpass.getpass",
                ) as get_key, patch.dict(os.environ, {}, clear=True):
                    result = configure_api_pool_main([])

                self.assertEqual(result, 0)
                get_key.assert_not_called()
                upgraded = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(upgraded["version"], 5)
                self.assertEqual(upgraded["assignments"]["ANNOTATION_MODEL"], "main")
                self.assertEqual(upgraded["assignments"]["KNOWLEDGE_MODEL"], "main")
                self.assertEqual(upgraded["assignments"]["REFLECTION_MODEL"], "main")
                self.assertEqual(
                    upgraded["assignments"]["FINAL_REVIEW_MODEL"],
                    "reviewer",
                )
                backup = next(Path(directory).glob("api-pool.v3-roles-*.backup.json"))
                self.assertEqual(
                    load_profile(
                        validate_provider_base_url,
                        path=backup,
                    )[1],
                    assignments,
                )

    def test_v3_profile_rejects_same_translator_and_reviewer_route(self):
        pool = {
            "translator": {
                "base_url": "https://same.test/v1",
                "model": "same-model",
            },
            "reviewer": {
                "base_url": "https://same.test:443/v1/",
                "model": "same-model",
            },
        }
        assignments = {
            "INITIAL_MODEL": "translator",
            "PROOFREAD_MODEL": "translator",
            "STYLE_MODEL": "translator",
            "FINAL_REVIEW_MODEL": "reviewer",
        }
        grants = {
            "pool-translator": ["source_text", "translation_text", "book_knowledge"],
            "pool-reviewer": ["source_text", "translation_text", "book_knowledge"],
        }
        with self.assertRaisesRegex(ValueError, "不同的端点和模型"):
            save_profile(
                pool,
                assignments,
                "",
                grants,
                {"translator": "synthetic-key", "reviewer": "synthetic-key"},
                validate_provider_base_url,
                path=Path("unused-profile.json"),
            )

    def test_saved_profile_keeps_secrets_in_credential_store(self):
        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {role: "main" for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")}
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pool.json"
            with patch("api_pool_store.write_secret", side_effect=lambda ref, key: vault.update({ref: key})), \
                 patch("api_pool_store.read_secret", side_effect=lambda ref: vault[ref]):
                save_profile(pool, assignments, "", grants, {"main": "secret-a"},
                             validate_provider_base_url, path=path)
                self.assertNotIn("secret-a", path.read_text(encoding="utf-8"))
                self.assertEqual(load_profile(validate_provider_base_url, path=path),
                                 (pool, assignments, "", grants, {"main": "secret-a"}, None))
                profile = json.loads(path.read_text(encoding="utf-8"))
                profile["pool"]["main"]["base_url"] = "https://other.test/v1"
                path.write_text(json.dumps(profile), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "绑定"):
                    load_profile(validate_provider_base_url, path=path)
                profile["pool"]["main"]["base_url"] = "http://remote.test/v1"
                path.write_text(json.dumps(profile), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_profile(validate_provider_base_url, path=path)

    def test_save_profile_rolls_back_new_secrets_if_credential_write_fails(self):
        pool = {
            "main": {"base_url": "https://main.test/v1", "model": "model-a"},
            "backup": {"base_url": "https://backup.test/v1", "model": "model-b"},
        }
        assignments = {role: "main" for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")}
        grants = {
            "pool-main": ["source_text", "translation_text", "book_knowledge"],
            "pool-backup": ["source_text", "translation_text", "book_knowledge"],
        }
        vault = {}

        def write_secret(ref, secret):
            if vault:
                raise OSError("synthetic credential write failure")
            vault[ref] = secret

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pool.json"
            with patch("api_pool_store.write_secret", side_effect=write_secret), \
                 patch("api_pool_store.delete_secret",
                       side_effect=lambda ref: vault.pop(ref, None)):
                with self.assertRaisesRegex(OSError, "synthetic"):
                    save_profile(pool, assignments, "backup", grants,
                                 {"main": "secret-a", "backup": "secret-b"},
                                 validate_provider_base_url, path=path)
            self.assertEqual(vault, {})
            self.assertFalse(path.exists())

    def test_save_profile_rolls_back_on_profile_replace_failure(self):
        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {role: "main" for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")}
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        vault = {}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pool.json"
            path.write_bytes(b"existing-profile")
            with patch("api_pool_store.write_secret",
                       side_effect=lambda ref, secret: vault.update({ref: secret})), \
                 patch("api_pool_store.delete_secret",
                       side_effect=lambda ref: vault.pop(ref, None)), \
                 patch("api_pool_store.os.replace", side_effect=OSError("synthetic replace failure")):
                with self.assertRaisesRegex(OSError, "synthetic"):
                    save_profile(pool, assignments, "", grants, {"main": "secret-a"},
                                 validate_provider_base_url, path=path)
            self.assertEqual(vault, {})
            self.assertEqual(path.read_bytes(), b"existing-profile")
            self.assertEqual(list(Path(directory).glob(".api-pool-*")), [])

    def test_save_profile_reports_failed_credential_cleanup(self):
        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {role: "main" for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")}
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pool.json"
            path.write_bytes(b"existing-profile")
            with patch("api_pool_store.write_secret"), \
                 patch("api_pool_store.delete_secret", side_effect=OSError("synthetic delete failure")), \
                 patch("api_pool_store.os.replace", side_effect=OSError("synthetic replace failure")):
                with self.assertRaisesRegex(CredentialStoreError, "未能清理"):
                    save_profile(pool, assignments, "", grants, {"main": "secret-a"},
                                 validate_provider_base_url, path=path)
            self.assertEqual(path.read_bytes(), b"existing-profile")
            self.assertEqual(list(Path(directory).glob(".api-pool-*")), [])

    def test_v2_save_rolls_back_generation_ref_if_embedding_credential_write_fails(self):
        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        embedding = {
            "provider": "embedding",
            "protocol": "openai-compatible",
            "base_url": "https://embed.test/v1",
            "model": "embed-model",
            "grants": ["source_text"],
            "api_key": "synthetic-embedding-key",
        }
        vault = {}
        writes = 0

        def write_secret(ref, value):
            nonlocal writes
            writes += 1
            if writes == 2:
                raise OSError("synthetic embedding credential write failure")
            vault[ref] = value

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            old_bytes = b"existing-profile"
            path.write_bytes(old_bytes)
            with patch(
                "api_pool_store.write_secret",
                side_effect=write_secret,
            ), patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ):
                with self.assertRaisesRegex(OSError, "embedding credential write failure"):
                    save_profile(
                        pool,
                        assignments,
                        "",
                        grants,
                        {"main": "synthetic-generation-key"},
                        validate_provider_base_url,
                        embedding=embedding,
                        path=path,
                    )

            self.assertEqual(vault, {})
            self.assertEqual(path.read_bytes(), old_bytes)
            self.assertEqual(list(Path(directory).glob(".api-pool-*")), [])

    def test_v1_migration_keeps_backup_old_credentials_and_equivalent_settings(self):
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            old_profile, old_ref, pool, assignments, grants = _write_v1_profile(
                path, vault
            )
            old_bytes = path.read_bytes()
            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ), patch("api_pool_store.read_secret", side_effect=lambda ref: vault[ref]), patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ):
                settings, backup_path = migrate_v1_profile(
                    validate_provider_base_url,
                    path=path,
                )
                self.assertEqual(
                    settings,
                    (pool, assignments, "", grants, {"main": "legacy-synthetic-key"}, None),
                )
                self.assertIn(old_ref, vault)
                self.assertEqual(backup_path.read_bytes(), old_bytes)
                migrated = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(migrated["version"], 2)
                self.assertIsNone(migrated["embedding"])
                self.assertNotEqual(
                    migrated["pool"]["main"]["credential_ref"], old_ref
                )
                self.assertEqual(json.loads(backup_path.read_text()) , old_profile)
                self.assertNotIn("legacy-synthetic-key", path.read_text(encoding="utf-8"))
                self.assertNotIn(
                    "legacy-synthetic-key",
                    backup_path.read_text(encoding="utf-8"),
                )
                stored = json.loads(
                    vault[migrated["pool"]["main"]["credential_ref"]]
                )
                from api_pool_store import _profile_digest
                self.assertEqual(stored["profile_sha256"], _profile_digest(migrated))

    def test_v1_migration_replace_failure_preserves_old_profile_and_credentials(self):
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            old_profile, old_ref, _, _, _ = _write_v1_profile(path, vault)
            old_bytes = path.read_bytes()
            real_replace = os.replace

            def fail_profile_replace(source, destination):
                if Path(destination) == path:
                    raise OSError("synthetic migration replace failure")
                return real_replace(source, destination)

            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ), patch("api_pool_store.read_secret", side_effect=lambda ref: vault[ref]), patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ), patch("api_pool_store.os.replace", side_effect=fail_profile_replace):
                with self.assertRaisesRegex(OSError, "migration replace failure"):
                    migrate_v1_profile(validate_provider_base_url, path=path)

            self.assertEqual(path.read_bytes(), old_bytes)
            self.assertEqual(json.loads(path.read_text()), old_profile)
            self.assertEqual(set(vault), {old_ref})
            backups = list(Path(directory).glob("api-pool.v1-*.backup.json"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(json.loads(backups[0].read_text()), old_profile)

    def test_v2_embedding_profile_round_trip_and_activation(self):
        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        embedding = {
            "provider": "embedding",
            "protocol": "openai-compatible",
            "base_url": "https://embed.test/v1",
            "model": "embed-model",
            "grants": ["source_text"],
            "api_key": "synthetic-embedding-key",
        }
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ), patch("api_pool_store.read_secret", side_effect=lambda ref: vault[ref]):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-generation-key"},
                    validate_provider_base_url,
                    embedding=embedding,
                    path=path,
                )
                serialized = path.read_text(encoding="utf-8")
                self.assertNotIn("synthetic-generation-key", serialized)
                self.assertNotIn("synthetic-embedding-key", serialized)
                settings = load_profile(validate_provider_base_url, path=path)

            self.assertEqual(settings[5], {
                "provider": "embedding",
                "protocol": "openai-compatible",
                "base_url": "https://embed.test/v1",
                "model": "embed-model",
                "grants": ["source_text"],
                "api_key": "synthetic-embedding-key",
            })
            with patch.dict(os.environ, {}, clear=True):
                activate(*settings)
                runtime = json.loads(os.environ["TRANSLATORAI_EMBEDDING_CONFIG"])
                self.assertNotIn("api_key", runtime)
                self.assertNotIn("synthetic-embedding-key", os.environ["TRANSLATORAI_EMBEDDING_CONFIG"])
                self.assertEqual(
                    json.loads(os.environ["PROVIDER_DATA_POLICY"]),
                    {
                        "pool-main": [
                            "book_knowledge",
                            "source_text",
                            "translation_text",
                        ],
                        "embedding": ["source_text"],
                    },
                )
                self.assertEqual(
                    os.environ["TRANSLATORAI_EMBEDDING_KEY"],
                    "synthetic-embedding-key",
                )

    def test_embedding_wizard_confirms_recipient_before_reading_key(self):
        with patch(
            "builtins.input",
            side_effect=[
                "yes",
                "2",
                "embed_primary",
                "https://embed.test/v1",
                "embed-model",
                "yes",
                 "unknown",
            ],
        ), patch("getpass.getpass", return_value="synthetic-embedding-key") as get_key:
            embedding = _configure_embedding()

        self.assertEqual(
            embedding,
            {
                "provider": "embed_primary",
                "protocol": "openai-compatible",
                "base_url": "https://embed.test/v1",
                "model": "embed-model",
                "grants": ["source_text"],
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
                "api_key": "synthetic-embedding-key",
            },
        )
        get_key.assert_called_once()

    def test_embedding_wizard_requires_per_run_http_consent_before_key(self):
        with patch(
            "builtins.input",
            side_effect=[
                "yes",
                "2",
                "embed_primary",
                "http://embed.test/v1",
                "yes",
                "embed-model",
                "yes",
                 "unknown",
            ],
        ), patch("getpass.getpass", return_value="synthetic-embedding-key") as get_key:
            embedding = _configure_embedding()

        self.assertTrue(embedding["allow_insecure_http"])
        self.assertEqual(embedding["base_url"], "http://embed.test/v1")
        get_key.assert_called_once()

    def test_embedding_wizard_http_decline_does_not_read_key(self):
        with patch(
            "builtins.input",
            side_effect=[
                "yes",
                "2",
                "embed_primary",
                "http://embed.test/v1",
                "no",
            ],
        ), patch("getpass.getpass") as get_key:
            with self.assertRaisesRegex(PermissionError, "未授权公网 HTTP"):
                _configure_embedding()
        get_key.assert_not_called()

    def test_embedding_wizard_does_not_read_key_without_authorization(self):
        with patch(
            "builtins.input",
            side_effect=[
                "yes",
                "1",
                "gemini-embedding-2",
                "no",
            ],
        ), patch("getpass.getpass") as get_key:
            with self.assertRaises(PermissionError):
                _configure_embedding()
        get_key.assert_not_called()

    def test_embedding_profile_rejects_generation_pool_provider_collision(self):
        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {
            role: "main"
            for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")
        }
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "Provider ID"):
                save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    {"main": "synthetic-generation-key"},
                    validate_provider_base_url,
                    embedding={
                        "provider": "pool-main",
                        "protocol": "openai-compatible",
                        "base_url": "https://embed.test/v1",
                        "model": "embed-model",
                        "grants": ["source_text"],
                        "api_key": "synthetic-embedding-key",
                    },
                    path=Path(directory) / "api-pool.json",
                )

    def test_api_pool_cli_dispatches_tm_rebuild_mode_after_activation(self):
        with (
            patch("scripts.configure_api_pool.default_profile_path", return_value=None),
            patch("scripts.configure_api_pool.configure", return_value=()),
            patch("scripts.configure_api_pool._ask", return_value="no"),
            patch("scripts.configure_api_pool.activate") as activate_pool,
            patch(
                "scripts.rebuild_tm_embeddings.main",
                return_value=0,
            ) as rebuild,
        ):
            result = configure_api_pool_main(
                [
                    "--rebuild-tm-embeddings",
                    "--",
                    "--project",
                    "synthetic-project",
                ]
            )

        self.assertEqual(result, 0)
        activate_pool.assert_called_once_with()
        rebuild.assert_called_once_with(
            ["--project", "synthetic-project"]
        )

    @unittest.skipUnless(os.name == "nt", "Windows Credential Manager required")
    def test_windows_credential_round_trip_with_synthetic_key(self):
        target = f"TranslatorAI/API/{uuid.uuid4().hex}"
        write_secret(target, "synthetic-test-key")
        try:
            self.assertEqual(read_secret(target), "synthetic-test-key")
        finally:
            delete_secret(target)

    @unittest.skipUnless(os.name == "nt", "Windows Credential Manager required")
    def test_persisted_profile_round_trip_with_windows_store(self):
        import ctypes
        from ctypes import wintypes

        pool = {"main": {"base_url": "https://main.test/v1", "model": "model-a"}}
        assignments = {role: "main" for role in ("INITIAL_MODEL", "PROOFREAD_MODEL", "STYLE_MODEL")}
        grants = {"pool-main": ["source_text", "translation_text", "book_knowledge"]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pool.json"
            save_profile(pool, assignments, "", grants, {"main": "synthetic-test-key"},
                         validate_provider_base_url, path=path)
            target = json.loads(path.read_text(encoding="utf-8"))["pool"]["main"]["credential_ref"]
            try:
                self.assertEqual(load_profile(validate_provider_base_url, path=path)[-1],
                                 None)
                self.assertEqual(load_profile(validate_provider_base_url, path=path)[4],
                                 {"main": "synthetic-test-key"})
                self.assertNotIn("synthetic-test-key", path.read_text(encoding="utf-8"))
            finally:
                advapi = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
                advapi.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
                advapi.CredDeleteW.restype = wintypes.BOOL
                self.assertTrue(advapi.CredDeleteW(target, 1, 0))


if __name__ == "__main__":
    unittest.main()
