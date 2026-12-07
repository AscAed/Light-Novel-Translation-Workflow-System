import json
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api_pool import FALLBACK_ENV, POOL_ENV, resolve_pool_route
from api_pool_runtime import (
    ProfileActivationCancelled,
    build_provider_environment,
    get_runtime_pool_api_key,
    get_runtime_profile_credential,
    load_saved_decision_environment,
    load_saved_provider_configuration_environment,
    load_saved_provider_environment,
    load_saved_embedding_environment,
)
from api_pool_store import save_profile
from pipeline import validate_provider_base_url


class ApiPoolRuntimeTests(unittest.TestCase):
    def _save_profile(
        self,
        path,
        *,
        base_url="https://api.example/v1",
        decision=None,
        embedding=None,
        rework=False,
        knowledge_review=False,
        metadata_translation=False,
        complex_proofread=False,
        unused_api=False,
        unused_api_base_url="https://unused.example/v1",
        reasoning_intents=None,
    ):
        pool = {
            "main": {
                "base_url": base_url,
                "model": "model-a",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
                **(
                    {"allow_insecure_http": True}
                    if base_url.startswith("http://")
                    else {}
                ),
            }
        }
        if complex_proofread:
            pool["complex"] = {
                "base_url": "https://complex.example/v1",
                "model": "complex-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "overseas",
                "model_producer": "Synthetic overseas provider",
                "model_origin_evidence": "synthetic test fixture",
                "model_origin_verified_at": "2026-11-27",
            }
        if unused_api:
            pool["unused"] = {
                "base_url": unused_api_base_url,
                "model": "unused-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
                **(
                    {"allow_insecure_http": True}
                    if unused_api_base_url.startswith("http://")
                    else {}
                ),
            }
        roles = (
            "ANNOTATION_MODEL",
            "KNOWLEDGE_MODEL",
            "INITIAL_MODEL",
            "PROOFREAD_MODEL",
            "REFLECTION_MODEL",
            "STYLE_MODEL",
        )
        if rework or knowledge_review or metadata_translation or complex_proofread:
            roles += ("REWORK_MODEL",)
        if knowledge_review or metadata_translation or complex_proofread:
            roles += ("KNOWLEDGE_REVIEW_MODEL",)
        if metadata_translation or complex_proofread:
            roles += ("METADATA_TRANSLATION_MODEL",)
        if complex_proofread:
            roles += ("COMPLEX_PROOFREAD_MODEL",)
        assignments = {role: "main" for role in roles}
        if complex_proofread:
            assignments["COMPLEX_PROOFREAD_MODEL"] = "complex"
        grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        }
        if complex_proofread:
            grants["pool-complex"] = [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        keys = {
            "main": "synthetic-api-key",
            **(
                {"complex": "synthetic-complex-key"}
                if complex_proofread
                else {}
            ),
            **({"unused": "synthetic-unused-key"} if unused_api else {}),
        }
        vault = {}
        with patch(
            "api_pool_store.write_secret",
            side_effect=lambda ref, value: vault.update({ref: value}),
        ):
            save_profile(
                pool,
                assignments,
                "",
                grants,
                keys,
                validate_provider_base_url,
                embedding=embedding,
                decision=decision,
                path=path,
                profile_version=(
                    15
                    if reasoning_intents is not None
                    else 13
                    if complex_proofread
                    else 12
                    if metadata_translation
                    else 11
                    if knowledge_review
                    else 7 if decision is not None else 6
                ),
                reasoning_intents=reasoning_intents,
            )
        return vault

    def test_saved_provider_configuration_environment_never_loads_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            self._save_profile(path)
            with patch(
                "api_pool_store.read_secret",
                side_effect=AssertionError("credential access is forbidden"),
            ) as read_secret:
                environment = load_saved_provider_configuration_environment(
                    path=path,
                    base_environment={
                        "PATH": "C:\\Windows\\System32",
                        "OPENAI_API_KEY": "synthetic-direct-key",
                        "TRANSLATORAI_POOL_KEY_MAIN": "synthetic-pool-key",
                    },
                )

        read_secret.assert_not_called()
        self.assertEqual(environment["KNOWLEDGE_MODEL"], "pool:main")
        self.assertEqual(environment["PATH"], "C:\\Windows\\System32")
        self.assertNotIn("OPENAI_API_KEY", environment)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_MAIN", environment)
        self.assertNotIn("TRANSLATORAI_API_PROFILE_PATH", environment)
        self.assertNotIn("TRANSLATORAI_API_PROFILE_SHA256", environment)

    def test_saved_rework_role_is_loaded_into_child_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, rework=True)
            profile = json.loads(path.read_text(encoding="utf-8"))
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )

        self.assertEqual(profile["version"], 10)
        self.assertEqual(environment["REWORK_MODEL"], "pool:main")

    def test_saved_role_reasoning_intents_are_loaded_without_key_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(
                path,
                reasoning_intents={"INITIAL_MODEL": "high"},
            )
            profile_text = path.read_text(encoding="utf-8")
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )

        self.assertEqual(
            json.loads(
                environment["TRANSLATORAI_REASONING_INTENTS"]
            ),
            {"INITIAL_MODEL": "high"},
        )
        self.assertEqual(
            environment["INITIAL_MODEL"],
            "pool:main",
        )
        self.assertNotIn("synthetic-api-key", profile_text)

    def test_saved_knowledge_review_role_is_loaded_into_child_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, knowledge_review=True)
            profile = json.loads(path.read_text(encoding="utf-8"))
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )

        self.assertEqual(profile["version"], 11)
        self.assertEqual(
            environment["KNOWLEDGE_REVIEW_MODEL"],
            "pool:main",
        )

    def test_saved_metadata_translation_role_is_loaded_into_child_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(
                path,
                metadata_translation=True,
            )
            profile = json.loads(path.read_text(encoding="utf-8"))
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )

        self.assertEqual(profile["version"], 12)
        self.assertEqual(
            environment["METADATA_TRANSLATION_MODEL"],
            "pool:main",
        )
        policy = json.loads(environment["PROVIDER_DATA_POLICY"])
        self.assertEqual(policy["pool-main"], ["book_knowledge", "source_text", "translation_text"])

    def test_saved_complex_proofread_role_is_loaded_into_child_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, complex_proofread=True)
            profile = json.loads(path.read_text(encoding="utf-8"))
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )

        self.assertEqual(profile["version"], 13)
        self.assertEqual(
            environment["COMPLEX_PROOFREAD_MODEL"],
            "pool:complex",
        )
        self.assertEqual(
            json.loads(environment["PROVIDER_DATA_POLICY"])["pool-complex"],
            ["book_knowledge", "source_text", "translation_text"],
        )

    def test_saved_embedding_binding_survives_profile_v11(self):
        decision = {
            "provider": "gemini-decision",
            "protocol": "google-decisions",
            "model": "gemini-decision-1",
            "google_data_tier": "paid",
            "grants": ["source_text", "translation_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-decision-key",
        }
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "output_dimensionality": 768,
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-embedding-key",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(
                path,
                decision=decision,
                knowledge_review=True,
                embedding=embedding,
            )
            profile = json.loads(path.read_text(encoding="utf-8"))
            profile_text = path.read_text(encoding="utf-8")
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_embedding_environment(
                    path=path,
                    base_environment={},
                )
                provider_environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )
                embedding_key = get_runtime_profile_credential(
                    "embedding",
                    environment=environment,
                )
                decision_key = get_runtime_profile_credential(
                    "decision",
                    environment=provider_environment,
                )

        self.assertEqual(profile["version"], 11)
        self.assertEqual(
            json.loads(environment["TRANSLATORAI_EMBEDDING_CONFIG"]),
            {
                key: value
                for key, value in embedding.items()
                if key not in {"api_key", "grants"}
            },
        )
        self.assertNotIn("TRANSLATORAI_EMBEDDING_KEY", environment)
        self.assertNotIn("TRANSLATORAI_DECISION_KEY", provider_environment)
        self.assertEqual(embedding_key, "synthetic-embedding-key")
        self.assertEqual(decision_key, "synthetic-decision-key")
        decision_config = json.loads(
            provider_environment["TRANSLATORAI_DECISION_CONFIG"]
        )
        self.assertEqual(decision_config["model"], "gemini-decision-1")
        self.assertEqual(decision_config["protocol"], "google-decisions")
        self.assertNotIn("api_key", decision_config)
        self.assertNotIn("synthetic-decision-key", profile_text)
        self.assertNotIn("synthetic-embedding-key", profile_text)

    def test_profile_environment_replaces_stale_routes_without_mutating_parent(self):
        parent = {
            "PATH": "synthetic-path",
            "INITIAL_MODEL": "old-model",
            "REWORK_MODEL": "stale-rework-model",
            "TRANSLATORAI_POOL_KEY_OLD": "old-key",
            "TRANSLATORAI_EMBEDDING_CONFIG": '{"provider":"old"}',
            "PROVIDER_DATA_POLICY": '{"old":["source_text"]}',
        }
        pool = {
            "main": {
                "base_url": "https://api.example/v1",
                "model": "model-a",
                "protocol": "openai-compatible-chat",
                "api_key": "synthetic-api-key",
            },
            "backup": {
                "base_url": "https://backup.example/v1",
                "model": "backup-model",
                "protocol": "openai-compatible-chat",
                "api_key": "synthetic-backup-key",
            },
            "unused": {
                "base_url": "https://unused.example/v1",
                "model": "unused-model",
                "protocol": "openai-compatible-chat",
                "api_key": "synthetic-unused-key",
            },
        }
        embedding = {
            "provider": "embedder",
            "protocol": "openai-compatible",
            "base_url": "https://embed.example/v1",
            "model": "embedding-a",
            "api_key": "synthetic-embedding-key",
            "grants": ["source_text"],
        }

        environment = build_provider_environment(
            pool,
            {"INITIAL_MODEL": "main"},
            "backup",
            {
                "pool-main": {"source_text", "translation_text"},
                "pool-backup": {"source_text", "translation_text", "book_knowledge"},
                "pool-unused": {"source_text"},
            },
            {
                "main": "synthetic-api-key",
                "backup": "synthetic-backup-key",
                "unused": "synthetic-unused-key",
            },
            embedding,
            base_environment=parent,
        )

        self.assertEqual(environment["PATH"], "synthetic-path")
        self.assertEqual(environment["INITIAL_MODEL"], "pool:main")
        self.assertNotIn("REWORK_MODEL", environment)
        self.assertEqual(environment[POOL_ENV], json.dumps({
            "main": {
                "base_url": "https://api.example/v1",
                "model": "model-a",
                "protocol": "openai-compatible-chat",
            },
            "backup": {
                "base_url": "https://backup.example/v1",
                "model": "backup-model",
                "protocol": "openai-compatible-chat",
            }
        }, ensure_ascii=False))
        self.assertEqual(environment[FALLBACK_ENV], "pool:backup")
        self.assertEqual(
            environment["TRANSLATORAI_POOL_KEY_MAIN"],
            "synthetic-api-key",
        )
        self.assertEqual(
            environment["TRANSLATORAI_POOL_KEY_BACKUP"],
            "synthetic-backup-key",
        )
        self.assertNotIn("TRANSLATORAI_POOL_KEY_OLD", environment)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_UNUSED", environment)
        self.assertNotIn("unused", json.loads(environment[POOL_ENV]))
        self.assertNotIn("api_key", json.loads(environment[POOL_ENV])["main"])
        self.assertNotIn("old", environment["PROVIDER_DATA_POLICY"])
        self.assertEqual(
            environment["TRANSLATORAI_EMBEDDING_KEY"],
            "synthetic-embedding-key",
        )
        self.assertNotIn(
            "api_key",
            json.loads(environment["TRANSLATORAI_EMBEDDING_CONFIG"]),
        )
        self.assertEqual(parent["INITIAL_MODEL"], "old-model")
        self.assertEqual(parent["TRANSLATORAI_POOL_KEY_OLD"], "old-key")
        with patch.dict(os.environ, environment, clear=True):
            route = resolve_pool_route("pool:main")
            self.assertEqual(route["model"], "model-a")
            self.assertEqual(
                os.environ[route["key_env"]],
                "synthetic-api-key",
            )
            self.assertEqual(
                resolve_pool_route("pool:backup")["model"],
                "backup-model",
            )

    def test_saved_profile_defers_key_loading_until_route_resolution(self):
        read_refs = []

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path)

            def read_secret(ref):
                read_refs.append(ref)
                return vault[ref]

            with patch(
                "api_pool_store.read_secret",
                side_effect=read_secret,
            ):
                environment = load_saved_provider_environment(path=path)
                self.assertEqual(read_refs, [])
                key = get_runtime_pool_api_key(
                    "TRANSLATORAI_POOL_KEY_MAIN",
                    environment=environment,
                )

            profile_text = path.read_text(encoding="utf-8")
            self.assertNotIn("synthetic-api-key", profile_text)
            self.assertNotIn("TRANSLATORAI_POOL_KEY_MAIN", environment)
            self.assertEqual(key, "synthetic-api-key")
            self.assertEqual(len(read_refs), 1)
            self.assertEqual(
                environment["KNOWLEDGE_MODEL"],
                "pool:main",
            )

    def test_saved_decision_binding_loads_only_into_provider_environment(self):
        decision = {
            "provider": "gemini-decision",
            "protocol": "google-decisions",
            "model": "gemini-decision-1",
            "google_data_tier": "paid",
            "grants": ["source_text", "translation_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-decision-key",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, decision=decision)
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={
                        "TRANSLATORAI_DECISION_CONFIG": '{"provider":"stale"}',
                        "TRANSLATORAI_DECISION_KEY": "stale-key",
                    },
                )
                decision_key = get_runtime_profile_credential(
                    "decision",
                    environment=environment,
                )
            profile_text = path.read_text(encoding="utf-8")

        self.assertEqual(
            decision_key,
            "synthetic-decision-key",
        )
        runtime_config = json.loads(environment["TRANSLATORAI_DECISION_CONFIG"])
        self.assertEqual(runtime_config["model"], "gemini-decision-1")
        self.assertEqual(runtime_config["protocol"], "google-decisions")
        self.assertEqual(runtime_config["google_data_tier"], "paid")
        self.assertNotIn("api_key", runtime_config)
        self.assertNotIn("credential_ref", runtime_config)
        self.assertNotIn("grants", runtime_config)
        policy = json.loads(environment["PROVIDER_DATA_POLICY"])
        self.assertEqual(
            policy["gemini-decision"],
            ["source_text", "translation_text"],
        )
        self.assertNotIn("synthetic-decision-key", profile_text)

    def test_saved_decision_environment_reads_only_decision_credential(self):
        decision = {
            "provider": "gemini-decision",
            "protocol": "google-decisions",
            "model": "gemini-decision-1",
            "google_data_tier": "paid",
            "grants": ["source_text", "translation_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-decision-key",
        }
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "output_dimensionality": 768,
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-embedding-key",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(
                path,
                decision=decision,
                embedding=embedding,
            )
            profile = json.loads(path.read_text(encoding="utf-8"))
            decision_ref = profile["decision"]["credential_ref"]
            embedding_ref = profile["embedding"]["credential_ref"]
            read_refs = []

            def read_secret(ref):
                read_refs.append(ref)
                return vault[ref]

            with patch(
                "api_pool_store.read_secret",
                side_effect=read_secret,
            ):
                environment = load_saved_decision_environment(
                    path=path,
                    base_environment={
                        "INITIAL_MODEL": "stale-route",
                        "TRANSLATORAI_POOL_KEY_MAIN": "stale-key",
                        "TRANSLATORAI_EMBEDDING_KEY": "stale-embedding-key",
                    },
                )
                self.assertEqual(read_refs, [])
                decision_key = get_runtime_profile_credential(
                    "decision",
                    environment=environment,
                )

        self.assertEqual(read_refs, [decision_ref])
        self.assertNotEqual(decision_ref, embedding_ref)
        self.assertEqual(
            json.loads(environment["TRANSLATORAI_DECISION_CONFIG"])["model"],
            "gemini-decision-1",
        )
        self.assertNotIn("TRANSLATORAI_DECISION_KEY", environment)
        self.assertEqual(decision_key, "synthetic-decision-key")
        self.assertEqual(
            json.loads(environment["PROVIDER_DATA_POLICY"]),
            {
                "gemini-decision": [
                    "source_text",
                    "translation_text",
                ]
            },
        )
        self.assertNotIn("INITIAL_MODEL", environment)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_MAIN", environment)
        self.assertNotIn("TRANSLATORAI_EMBEDDING_KEY", environment)

    def test_saved_gemini_embedding_dimension_loads_into_provider_environment(self):
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "output_dimensionality": 768,
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-embedding-key",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, embedding=embedding)
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )

            profile = json.loads(path.read_text(encoding="utf-8"))
            runtime_config = json.loads(
                environment["TRANSLATORAI_EMBEDDING_CONFIG"]
            )
            profile_text = path.read_text(encoding="utf-8")

        self.assertEqual(profile["version"], 9)
        self.assertEqual(runtime_config["output_dimensionality"], 768)
        self.assertEqual(runtime_config["google_data_tier"], "paid")
        self.assertNotIn("api_key", runtime_config)
        self.assertNotIn("credential_ref", runtime_config)
        self.assertNotIn("synthetic-embedding-key", profile_text)

    def test_missing_profile_does_not_read_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.json"
            with patch("api_pool_store.read_secret") as read_secret:
                self.assertIsNone(
                    load_saved_provider_environment(path=missing)
                )
            read_secret.assert_not_called()

    def test_runtime_skips_credentials_for_unassigned_pool_slots(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, unused_api=True)
            profile = json.loads(path.read_text(encoding="utf-8"))
            main_ref = profile["pool"]["main"]["credential_ref"]
            unused_ref = profile["pool"]["unused"]["credential_ref"]
            read_refs = []

            def read_synthetic_secret(ref):
                read_refs.append(ref)
                return vault[ref]

            with patch(
                "api_pool_store.read_secret",
                side_effect=read_synthetic_secret,
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                )
                self.assertEqual(read_refs, [])
                main_key = get_runtime_pool_api_key(
                    "TRANSLATORAI_POOL_KEY_MAIN",
                    environment=environment,
                )

        self.assertEqual(read_refs, [main_ref])
        self.assertNotIn(unused_ref, read_refs)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_MAIN", environment)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_UNUSED", environment)
        self.assertEqual(main_key, "synthetic-api-key")
        self.assertEqual(read_refs, [main_ref])

    def test_runtime_can_skip_specialized_credentials_for_unrelated_actions(self):
        decision = {
            "provider": "gemini-decision",
            "protocol": "google-decisions",
            "model": "gemini-decision-1",
            "google_data_tier": "paid",
            "grants": ["source_text", "translation_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-decision-key",
        }
        embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-embedding-key",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(
                path,
                decision=decision,
                embedding=embedding,
            )
            profile = json.loads(path.read_text(encoding="utf-8"))
            generation_ref = profile["pool"]["main"]["credential_ref"]
            embedding_ref = profile["embedding"]["credential_ref"]
            decision_ref = profile["decision"]["credential_ref"]
            read_refs = []

            def read_synthetic_secret(ref):
                read_refs.append(ref)
                return vault[ref]

            with patch(
                "api_pool_store.read_secret",
                side_effect=read_synthetic_secret,
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                    include_embedding_credentials=False,
                    include_decision_credentials=False,
                )

        self.assertEqual(read_refs, [])
        self.assertNotIn(embedding_ref, read_refs)
        self.assertNotIn(decision_ref, read_refs)
        self.assertNotIn("TRANSLATORAI_POOL_KEY_MAIN", environment)
        self.assertNotIn("TRANSLATORAI_EMBEDDING_CONFIG", environment)
        self.assertNotIn("TRANSLATORAI_EMBEDDING_KEY", environment)
        self.assertNotIn("TRANSLATORAI_DECISION_CONFIG", environment)
        self.assertNotIn("TRANSLATORAI_DECISION_KEY", environment)

    def test_profile_change_fails_before_the_lazy_credential_is_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            self._save_profile(path)
            environment = load_saved_provider_environment(
                path=path,
                base_environment={},
            )
            profile = json.loads(path.read_text(encoding="utf-8"))
            profile["pool"]["main"]["model"] = "changed-model"
            path.write_text(json.dumps(profile), encoding="utf-8")

            with patch("api_pool_store.read_secret") as read_secret:
                with self.assertRaisesRegex(ValueError, "已更改"):
                    get_runtime_pool_api_key(
                        "TRANSLATORAI_POOL_KEY_MAIN",
                        environment=environment,
                    )
            read_secret.assert_not_called()

    def test_denied_decision_route_does_not_read_the_saved_credential(self):
        decision = {
            "provider": "gemini-decision",
            "protocol": "google-decisions",
            "model": "gemini-decision-1",
            "google_data_tier": "paid",
            "grants": ["source_text", "translation_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic test fixture",
            "model_origin_verified_at": "2026-11-26",
            "api_key": "synthetic-decision-key",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, decision=decision)
            environment = load_saved_provider_environment(
                path=path,
                base_environment={},
            )

            with patch.dict(os.environ, environment, clear=True):
                with patch(
                    "api_pool_store.read_secret",
                    side_effect=lambda ref: vault[ref],
                ) as read_secret:
                    from gemini_decision import rerank_translation_memory

                    with self.assertRaises(PermissionError):
                        rerank_translation_memory(
                            "synthetic query",
                            [
                                {"raw": "source a", "translated": "translation a"},
                                {"raw": "source b", "translated": "translation b"},
                            ],
                            provider_data_policy={},
                            api_timeout=1,
                        )
                    read_secret.assert_not_called()

    def test_public_http_consent_is_required_before_credentials_are_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            self._save_profile(path, base_url="http://api.example/v1")
            with patch("api_pool_store.read_secret") as read_secret:
                with self.assertRaises(ProfileActivationCancelled):
                    load_saved_provider_environment(
                        path=path,
                        input_fn=lambda _: "no",
                    )
            read_secret.assert_not_called()

    def test_active_public_http_route_requires_explicit_consent(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, base_url="http://api.example/v1")
            prompts = []
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ):
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                    input_fn=lambda prompt: prompts.append(prompt) or "yes",
                )

        self.assertEqual(len(prompts), 1)
        self.assertIn("API main", prompts[0])
        self.assertIn(
            "main",
            json.loads(environment[POOL_ENV]),
        )

    def test_unassigned_http_pool_route_does_not_require_consent_or_load_key(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(
                path,
                unused_api=True,
                unused_api_base_url="http://unused.example/v1",
            )
            profile = json.loads(path.read_text(encoding="utf-8"))
            unused_credential = profile["pool"]["unused"]["credential_ref"]
            prompts = []
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ) as read_secret:
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                    input_fn=lambda prompt: prompts.append(prompt) or "yes",
                )

        self.assertEqual(prompts, [])
        self.assertEqual(
            json.loads(environment[POOL_ENV]).keys(),
            {"main"},
        )
        self.assertNotIn("TRANSLATORAI_POOL_KEY_UNUSED", environment)
        self.assertNotIn(
            unused_credential,
            [call.args[0] for call in read_secret.call_args_list],
        )

    def test_omitted_http_embedding_route_does_not_require_consent(self):
        embedding = {
            "provider": "synthetic-embedding",
            "protocol": "openai-compatible",
            "base_url": "http://embedding.example/v1",
            "model": "embedding-model",
            "grants": ["source_text"],
            "model_origin_class": "unknown",
            "model_producer": "",
            "model_origin_evidence": "",
            "model_origin_verified_at": "",
            "api_key": "synthetic-embedding-key",
            "allow_insecure_http": True,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            vault = self._save_profile(path, embedding=embedding)
            profile = json.loads(path.read_text(encoding="utf-8"))
            embedding_credential = profile["embedding"]["credential_ref"]
            prompts = []
            with patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ) as read_secret:
                environment = load_saved_provider_environment(
                    path=path,
                    base_environment={},
                    include_embedding_credentials=False,
                    input_fn=lambda prompt: prompts.append(prompt) or "yes",
                )

        self.assertEqual(prompts, [])
        self.assertNotIn("TRANSLATORAI_EMBEDDING_CONFIG", environment)
        self.assertNotIn(
            embedding_credential,
            [call.args[0] for call in read_secret.call_args_list],
        )


if __name__ == "__main__":
    unittest.main()
