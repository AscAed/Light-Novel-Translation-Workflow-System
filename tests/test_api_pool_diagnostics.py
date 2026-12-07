import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from api_pool_diagnostics import (
    _MAX_PROFILE_BYTES,
    diagnose_api_pool,
    load_api_profile_metadata_routes,
    load_api_profile_dedicated_model_routes,
    load_api_profile_knowledge_capability,
    load_api_profile_role_capability,
    load_api_profile_routes,
)
from model_capability_store import (
    endpoint_fingerprint,
    save_registry,
    unknown_reasoning_capability,
)


_ROLES = (
    "ANNOTATION_MODEL",
    "KNOWLEDGE_MODEL",
    "INITIAL_MODEL",
    "PROOFREAD_MODEL",
    "REFLECTION_MODEL",
    "STYLE_MODEL",
)


def _current_profile():
    return {
        "version": 6,
        "pool": {
            "main": {
                "base_url": "https://api.example/private/path",
                "model": "model-sentinel",
                "credential_ref": "TranslatorAI/API/00000000000000000000000000000001",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        },
        "assignments": {role: "main" for role in _ROLES},
        "fallback": "",
        "grants": {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        },
        "embedding": None,
    }


def _current_gemini_profile():
    profile = _current_profile()
    profile["version"] = 9
    profile["decision"] = {
        "provider": "gemini-decision",
        "protocol": "google-decisions",
        "model": "gemini-decision-1",
        "credential_ref": (
            "TranslatorAI/Decision/00000000000000000000000000000002"
        ),
        "grants": ["source_text", "translation_text"],
        "google_data_tier": "paid",
        "model_origin_class": "unknown",
        "model_producer": "",
        "model_origin_evidence": "",
        "model_origin_verified_at": "",
    }
    profile["embedding"] = {
        "provider": "gemini",
        "protocol": "google-genai",
        "model": "gemini-embedding-2",
        "credential_ref": (
            "TranslatorAI/Embedding/00000000000000000000000000000003"
        ),
        "grants": ["source_text"],
        "google_data_tier": "paid",
        "output_dimensionality": 768,
        "model_origin_class": "unknown",
        "model_producer": "",
        "model_origin_evidence": "",
        "model_origin_verified_at": "",
    }
    return profile


def _current_v10_profile():
    profile = _current_profile()
    profile["version"] = 10
    profile["assignments"]["REWORK_MODEL"] = "main"
    profile["decision"] = None
    return profile


def _current_v11_profile():
    profile = _current_v10_profile()
    profile["version"] = 11
    profile["pool"]["review"] = {
        "base_url": "https://review.example/private/path",
        "model": "review-model",
        "credential_ref": (
            "TranslatorAI/API/00000000000000000000000000000004"
        ),
        "protocol": "openai-compatible-chat",
        "model_origin_class": "unknown",
        "model_producer": "",
        "model_origin_evidence": "",
        "model_origin_verified_at": "",
    }
    profile["assignments"]["KNOWLEDGE_REVIEW_MODEL"] = "review"
    profile["grants"]["pool-main"] = [
        "book_knowledge",
        "source_text",
        "translation_text",
    ]
    profile["grants"]["pool-review"] = [
        "book_knowledge",
        "source_text",
    ]
    return profile


def _current_v12_profile():
    profile = _current_v11_profile()
    profile["version"] = 12
    profile["pool"]["metadata"] = {
        "base_url": "https://metadata.example/private/path",
        "model": "metadata-model",
        "credential_ref": (
            "TranslatorAI/API/00000000000000000000000000000005"
        ),
        "protocol": "openai-compatible-chat",
        "model_origin_class": "unknown",
        "model_producer": "",
        "model_origin_evidence": "",
        "model_origin_verified_at": "",
    }
    profile["assignments"]["METADATA_TRANSLATION_MODEL"] = "metadata"
    profile["grants"]["pool-metadata"] = ["source_text"]
    return profile


def _current_v13_profile():
    profile = _current_v12_profile()
    profile["version"] = 13
    profile["pool"]["complex"] = {
        "base_url": "https://complex.example/private/path",
        "model": "complex-model",
        "credential_ref": (
            "TranslatorAI/API/00000000000000000000000000000006"
        ),
        "protocol": "openai-compatible-chat",
        "model_origin_class": "overseas",
        "model_producer": "Synthetic provider",
        "model_origin_evidence": "synthetic test fixture",
        "model_origin_verified_at": "2026-11-27",
    }
    profile["assignments"]["COMPLEX_PROOFREAD_MODEL"] = "complex"
    profile["grants"]["pool-complex"] = [
        "book_knowledge",
        "source_text",
        "translation_text",
    ]
    return profile


def _legacy_v2_profile():
    profile = _current_profile()
    profile["version"] = 2
    profile["pool"]["main"] = {
        key: profile["pool"]["main"][key]
        for key in ("base_url", "model", "credential_ref")
    }
    profile["assignments"] = {
        role: "main"
        for role in (
            "INITIAL_MODEL",
            "PROOFREAD_MODEL",
            "STYLE_MODEL",
        )
    }
    return profile


def _write_profile(path, profile):
    path.write_text(
        json.dumps(profile, ensure_ascii=False),
        encoding="utf-8",
    )


def _tokenizer_identity(
    model_id,
    *,
    tokenizer_path=None,
    tokenizer_sha256="a" * 64,
    max_input_tokens=None,
):
    return {
        "tokenizer_path": tokenizer_path
        or str(Path(tempfile.gettempdir()) / "synthetic-tokenizers" / f"{model_id}.json"),
        "tokenizer_sha256": tokenizer_sha256,
        "tokenizer_source_model_id": model_id,
        "tokenizer_compatibility": "exact",
        "tokenizer_artifact_id": f"synthetic:{model_id}:tokenizer.json",
        "reasoning": unknown_reasoning_capability(),
        "official_model_id": "",
        "field_sources": {
            "tokenizer": None,
            "context_window_tokens": None,
            "max_output_tokens": None,
            "max_input_tokens": None,
        },
        "max_input_tokens": max_input_tokens,
    }


def _v5_capability(record):
    model_id = record["request_model_id"]
    tokenizer_present = bool(record["tokenizer_path"])
    return {
        **record,
        "reasoning": record.get("reasoning", unknown_reasoning_capability()),
        "official_model_id": record.get("official_model_id", ""),
        "field_sources": record.get(
            "field_sources",
            {
                "tokenizer": None,
                "context_window_tokens": None,
                "max_output_tokens": None,
                "max_input_tokens": None,
            },
        ),
        "max_input_tokens": record.get("max_input_tokens"),
        "tokenizer_source_model_id": record.get(
            "tokenizer_source_model_id",
            model_id if tokenizer_present else "",
        ),
        "tokenizer_compatibility": record.get(
            "tokenizer_compatibility",
            "exact" if tokenizer_present else "unknown",
        ),
        "tokenizer_artifact_id": record.get(
            "tokenizer_artifact_id",
            f"synthetic:{model_id}:tokenizer.json" if tokenizer_present else "",
        ),
    }


class ApiPoolDiagnosticsTests(unittest.TestCase):
    def test_v10_profile_reports_rework_route_without_legacy_missing_role(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _current_v10_profile())

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_PROFILE_VALID", codes)
        self.assertIn("REWORK_MODEL: main -> model-sentinel", output)
        self.assertNotIn("API_DIAG_ROLE_MISSING", codes)

    def test_v10_rework_role_capability_resolves_assigned_route(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_v10_profile()
            _write_profile(path, profile)
            endpoint_sha256 = endpoint_fingerprint(
                profile["pool"]["main"]["base_url"]
            )
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_sha256,
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 64000,
                        "max_output_tokens": 4096,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                        **_tokenizer_identity("model-sentinel"),
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                capability = load_api_profile_role_capability(
                    path,
                    role="REWORK_MODEL",
                )

        self.assertEqual(capability["provider_id"], "pool-main")
        self.assertEqual(capability["model_id"], "model-sentinel")

    def test_v10_knowledge_review_capability_falls_back_to_proofread_route(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_v10_profile()
            _write_profile(path, profile)
            endpoint_sha256 = endpoint_fingerprint(
                profile["pool"]["main"]["base_url"]
            )
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_sha256,
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 64000,
                        "max_output_tokens": 4096,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                        **_tokenizer_identity("model-sentinel"),
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                capability = load_api_profile_role_capability(
                    path,
                    role="KNOWLEDGE_REVIEW_MODEL",
                )

        self.assertEqual(capability["provider_id"], "pool-main")
        self.assertEqual(capability["model_id"], "model-sentinel")

    def test_v11_profile_reports_and_resolves_dedicated_knowledge_review(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_v11_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-review",
                        "request_model_id": "review-model",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["review"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 64000,
                        "max_output_tokens": 4096,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                        **_tokenizer_identity("review-model"),
                    }
                ],
                path.with_name("model-capabilities.json"),
            )
            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                capability = load_api_profile_role_capability(
                    path,
                    role="KNOWLEDGE_REVIEW_MODEL",
                )
            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_PROFILE_VALID", codes)
        self.assertNotIn("API_DIAG_ROLE_MISSING", codes)
        self.assertIn("KNOWLEDGE_REVIEW_MODEL: review -> review-model", output)
        self.assertEqual(capability["provider_id"], "pool-review")
        self.assertEqual(capability["model_id"], "review-model")

    def test_v11_profile_does_not_gain_metadata_role_without_explicit_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_v11_profile()
            _write_profile(path, profile)
            findings = diagnose_api_pool(path)
            with self.assertRaisesRegex(
                ValueError,
                "API_DIAG_ROLE_ROUTE_MISSING",
            ):
                load_api_profile_role_capability(
                    path,
                    role="METADATA_TRANSLATION_MODEL",
                )

        codes = {finding.code for finding in findings}
        self.assertIn("API_DIAG_LEGACY_SCHEMA", codes)
        self.assertNotIn("API_DIAG_ROLE_MISSING", codes)

    def test_v12_profile_reports_and_resolves_dedicated_metadata_role(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_v12_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-metadata",
                        "request_model_id": "metadata-model",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["metadata"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 64000,
                        "max_output_tokens": 4096,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                        **_tokenizer_identity("metadata-model"),
                    }
                ],
                path.with_name("model-capabilities.json"),
            )
            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                capability = load_api_profile_role_capability(
                    path,
                    role="METADATA_TRANSLATION_MODEL",
                )
            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_PROFILE_VALID", codes)
        self.assertNotIn("API_DIAG_ROLE_MISSING", codes)
        self.assertIn("METADATA_TRANSLATION_MODEL: metadata -> metadata-model", output)
        self.assertEqual(capability["provider_id"], "pool-metadata")
        self.assertEqual(capability["model_id"], "metadata-model")

    def test_v13_complex_proofread_role_is_optional_and_diagnosable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_v13_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-complex",
                        "request_model_id": "complex-model",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["complex"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 64000,
                        "max_output_tokens": 4096,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                        **_tokenizer_identity("complex-model"),
                    }
                ],
                path.with_name("model-capabilities.json"),
            )
            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                capability = load_api_profile_role_capability(
                    path,
                    role="COMPLEX_PROOFREAD_MODEL",
                )
            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_PROFILE_VALID", codes)
        self.assertNotIn("API_DIAG_ROLE_MISSING", codes)
        self.assertIn(
            "COMPLEX_PROOFREAD_MODEL: complex -> complex-model",
            output,
        )
        self.assertEqual(capability["provider_id"], "pool-complex")
        self.assertEqual(capability["model_id"], "complex-model")

    def test_current_profile_version_accepts_decision_and_embedding_v9(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _current_gemini_profile())

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        self.assertIn("API_DIAG_PROFILE_VALID", codes)
        self.assertIn("API_DIAG_DECISION", codes)
        self.assertIn("API_DIAG_EMBEDDING", codes)
        self.assertNotIn("API_DIAG_SCHEMA_UNSUPPORTED", codes)
        self.assertIn("API_DIAG_LEGACY_SCHEMA", codes)

    def test_gemini_diagnostics_show_tier_and_dimension_without_sensitive_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_gemini_profile()
            for binding in (profile["decision"], profile["embedding"]):
                binding["model_origin_class"] = "overseas"
                binding["model_producer"] = "producer-sentinel"
                binding["model_origin_verified_at"] = "2026-11-28"
            profile["decision"]["model_origin_evidence"] = (
                "origin-evidence-sentinel"
            )
            profile["embedding"]["model_origin_evidence"] = (
                "embedding-evidence-sentinel"
            )
            _write_profile(path, profile)

            with (
                patch("api_pool_store.read_secret") as read_secret,
                patch("credential_store.read_secret") as credential_read_secret,
                patch(
                    "urllib.request.urlopen",
                    side_effect=AssertionError("network"),
                ),
            ):
                findings = diagnose_api_pool(path)

        output = "\n".join(finding.message for finding in findings)
        self.assertNotIn(
            "API_DIAG_GOOGLE_TIER_UNKNOWN",
            {finding.code for finding in findings},
        )
        read_secret.assert_not_called()
        credential_read_secret.assert_not_called()
        self.assertIn(
            "Google 数据层级声明(未远端核验)=paid",
            output,
        )
        self.assertIn("output_dimensionality=768", output)
        self.assertNotIn("TranslatorAI/Decision/", output)
        self.assertNotIn("TranslatorAI/Embedding/", output)
        self.assertNotIn("producer-sentinel", output)
        self.assertNotIn("origin-evidence-sentinel", output)
        self.assertNotIn("embedding-evidence-sentinel", output)

        profile["embedding"]["output_dimensionality"] = None
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, profile)
            findings = diagnose_api_pool(path)

        embedding_message = next(
            finding.message
            for finding in findings
            if finding.code == "API_DIAG_EMBEDDING"
        )
        self.assertIn("output_dimensionality=API 默认", embedding_message)

    def test_unknown_google_data_tier_is_reported_as_a_request_blocker(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_gemini_profile()
            profile["decision"]["google_data_tier"] = "unknown"
            profile["embedding"]["google_data_tier"] = "unknown"
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        tier_findings = [
            finding
            for finding in findings
            if finding.code == "API_DIAG_GOOGLE_TIER_UNKNOWN"
        ]
        self.assertEqual(len(tier_findings), 1)
        self.assertIn("Decision", tier_findings[0].message)
        self.assertIn("Embedding", tier_findings[0].message)
        self.assertIn("授权预检拒绝", tier_findings[0].message)

    def test_route_loader_returns_only_validated_non_secret_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _current_profile())

            with (
                patch("api_pool_store.read_secret") as read_secret,
                patch("credential_store.read_secret") as credential_read_secret,
            ):
                routes = load_api_profile_routes(path)

            read_secret.assert_not_called()
            credential_read_secret.assert_not_called()

        self.assertEqual(
            routes,
            {
                "main": {
                    "base_url": "https://api.example/private/path",
                    "model": "model-sentinel",
                    "protocol": "openai-compatible-chat",
                    "model_origin_class": "unknown",
                }
            },
        )
        self.assertNotIn("credential_ref", routes["main"])

    def test_route_loader_rejects_invalid_profile_with_safe_code(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text('{"version":6,"api_key":"KEY-SENTINEL"}', encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "API_DIAG_PROFILE_INVALID"):
                load_api_profile_routes(path)

    def test_dedicated_route_loader_returns_only_safe_gemini_bindings(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _current_gemini_profile())

            with (
                patch("api_pool_store.read_secret") as read_secret,
                patch("credential_store.read_secret") as credential_read_secret,
            ):
                routes = load_api_profile_dedicated_model_routes(path)

        read_secret.assert_not_called()
        credential_read_secret.assert_not_called()
        self.assertEqual(
            routes,
            {
                "@decision": {
                    "route_id": "decision",
                    "provider_id": "gemini-decision",
                    "base_url": "https://generativelanguage.googleapis.com",
                    "model": "gemini-decision-1",
                    "protocol": "google-decisions",
                    "model_origin_class": "unknown",
                },
                "@embedding": {
                    "route_id": "embedding",
                    "provider_id": "gemini",
                    "base_url": "https://generativelanguage.googleapis.com",
                    "model": "gemini-embedding-2",
                    "protocol": "google-genai",
                    "model_origin_class": "unknown",
                },
            },
        )
        self.assertNotIn("credential_ref", json.dumps(routes))

    def test_dedicated_embedding_route_uses_validated_openai_compatible_endpoint(self):
        profile = _current_gemini_profile()
        profile["embedding"] = {
            "provider": "embedder",
            "protocol": "openai-compatible",
            "base_url": "https://embed.example/private/v1",
            "model": "gemini-embedding-2",
            "credential_ref": (
                "TranslatorAI/Embedding/00000000000000000000000000000003"
            ),
            "grants": ["source_text"],
            "model_origin_class": "unknown",
            "model_producer": "",
            "model_origin_evidence": "",
            "model_origin_verified_at": "",
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, profile)
            routes = load_api_profile_dedicated_model_routes(path)

        self.assertEqual(
            routes["@embedding"]["base_url"],
            "https://embed.example/private/v1",
        )
        self.assertEqual(routes["@embedding"]["provider_id"], "embedder")

    def test_metadata_routes_are_active_granted_exact_and_secret_free(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["pool"]["secondary"] = {
                "base_url": "https://secondary.example/v1",
                "model": "secondary-model",
                "credential_ref": "TranslatorAI/API/00000000000000000000000000000002",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
            profile["assignments"] = {
                role: (
                    "main"
                    if role == "METADATA_TRANSLATION_MODEL"
                    else "secondary"
                )
                for role in (*_ROLES, "METADATA_TRANSLATION_MODEL")
            }
            profile["version"] = 12
            profile["decision"] = None
            profile["assignments"]["REWORK_MODEL"] = "secondary"
            profile["assignments"]["KNOWLEDGE_REVIEW_MODEL"] = "secondary"
            profile["grants"] = {
                "pool-main": ["source_text"],
                "pool-secondary": [
                    "book_knowledge",
                    "source_text",
                    "translation_text",
                ],
            }
            _write_profile(path, profile)

            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            "https://api.example/private/path"
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": str(Path(directory) / "main.json"),
                        "tokenizer_sha256": "a" * 64,
                        **_tokenizer_identity(
                            "model-sentinel",
                            tokenizer_path=str(Path(directory) / "main.json"),
                        ),
                        "context_window_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "channel_docs",
                        "source_reference": "synthetic main evidence",
                        "source_checked_at": "2026-11-24",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with (
                patch(
                    "api_pool_diagnostics.tokenizer_match_status",
                    return_value="match",
                ),
                patch("api_pool_store.read_secret") as read_secret,
                patch("credential_store.read_secret") as credential_read_secret,
            ):
                routes = load_api_profile_metadata_routes(path)

            read_secret.assert_not_called()
            credential_read_secret.assert_not_called()

        self.assertEqual(len(routes), 1)
        self.assertEqual(
            {
                key: routes[0][key]
                for key in (
                    "slot",
                    "provider_id",
                    "model_id",
                    "endpoint_sha256",
                    "endpoint_label",
                    "protocol",
                    "model_origin_class",
                    "roles",
                    "tokenizer_path",
                    "tokenizer_sha256",
                    "context_window_tokens",
                    "max_output_tokens",
                    "capability_source_kind",
                )
            },
            {
                "slot": "main",
                "provider_id": "pool-main",
                "model_id": "model-sentinel",
                "endpoint_sha256": endpoint_fingerprint(
                    "https://api.example/private/path"
                ),
                "endpoint_label": "https://api.example",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "roles": ("METADATA_TRANSLATION_MODEL",),
                "tokenizer_path": str(Path(directory) / "main.json"),
                "tokenizer_sha256": "a" * 64,
                "context_window_tokens": 8192,
                "max_output_tokens": 2048,
                "capability_source_kind": "channel_docs",
            },
        )
        self.assertRegex(routes[0]["capability_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotIn("credential_ref", routes[0])

    def test_knowledge_capability_resolves_exact_registered_route_without_secrets(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            _write_profile(path, profile)
            endpoint_sha256 = endpoint_fingerprint(
                profile["pool"]["main"]["base_url"]
            )
            tokenizer_path = str(Path(directory) / "tokenizer.json")
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_sha256,
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": tokenizer_path,
                        "tokenizer_sha256": "a" * 64,
                        **_tokenizer_identity(
                            "model-sentinel",
                            tokenizer_path=tokenizer_path,
                        ),
                        "context_window_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "channel_docs",
                        "source_reference": "synthetic evidence",
                        "source_checked_at": "2026-11-23",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with (
                patch(
                    "api_pool_diagnostics.tokenizer_match_status",
                    return_value="match",
                ),
                patch("api_pool_store.read_secret") as read_secret,
                patch("credential_store.read_secret") as credential_read_secret,
                patch(
                    "urllib.request.urlopen",
                    side_effect=AssertionError("network"),
                ),
            ):
                capability = load_api_profile_knowledge_capability(path)

        read_secret.assert_not_called()
        credential_read_secret.assert_not_called()
        self.assertEqual(capability["provider_id"], "pool-main")
        self.assertEqual(capability["model_id"], "model-sentinel")
        self.assertEqual(capability["endpoint_sha256"], endpoint_sha256)
        self.assertEqual(capability["tokenizer_path"], tokenizer_path)
        self.assertEqual(capability["tokenizer_sha256"], "a" * 64)
        self.assertEqual(capability["context_window_tokens"], 8192)
        self.assertEqual(capability["max_output_tokens"], 2048)
        self.assertRegex(capability["capability_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotIn("base_url", capability)
        self.assertNotIn("source_reference", capability)
        self.assertNotIn("credential_ref", capability)

    def test_approximate_tokenizer_requires_explicit_opt_in_and_is_returned(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["pool"]["main"]["model"] = "gemini-3.6-flash"
            _write_profile(path, profile)
            record = {
                "provider_id": "pool-main",
                "request_model_id": "gemini-3.6-flash",
                "endpoint_sha256": endpoint_fingerprint(
                    profile["pool"]["main"]["base_url"]
                ),
                "protocol": "openai-compatible-chat",
                "tokenizer_path": str(Path(directory) / "tokenizer.json"),
                "tokenizer_sha256": "a" * 64,
                "tokenizer_source_model_id": "gemini-3.5-flash",
                "tokenizer_compatibility": "approximate",
                "tokenizer_artifact_id": (
                    "google/gemma-4-E4B-it@4ecc2ba63bcac23ba4a767fc87025b1450f84c9c/"
                    "tokenizer.json#sha256=91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc"
                ),
                "context_window_tokens": 1_000_000,
                "max_input_tokens": 1_048_576,
                "max_output_tokens": 65_536,
                "source_kind": "unknown",
                "source_reference": "",
                "source_checked_at": "",
                "reasoning": unknown_reasoning_capability(),
                "official_model_id": "gemini-3.6-flash",
                "field_sources": {
                    "tokenizer": None,
                    "context_window_tokens": None,
                    "max_output_tokens": None,
                    "max_input_tokens": None,
                },
            }
            save_registry(
                [record],
                path.with_name("model-capabilities.json"),
            )
            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                with self.assertRaisesRegex(
                    ValueError,
                    "API_DIAG_TOKENIZER_APPROXIMATE",
                ):
                    load_api_profile_knowledge_capability(path)
                capability = load_api_profile_knowledge_capability(
                    path,
                    allow_approximate_tokenizer=True,
                )

        self.assertEqual(capability["tokenizer_compatibility"], "approximate")
        self.assertEqual(
            capability["tokenizer_source_model_id"],
            "gemini-3.5-flash",
        )
        self.assertIn("sha256=", capability["tokenizer_artifact_id"])

    def test_knowledge_capability_uses_legacy_proofread_route(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _legacy_v2_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["main"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": str(Path(directory) / "tokenizer.json"),
                        "tokenizer_sha256": "b" * 64,
                        **_tokenizer_identity("model-sentinel"),
                        "context_window_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                capability = load_api_profile_knowledge_capability(path)

        self.assertEqual(capability["provider_id"], "pool-main")
        self.assertEqual(capability["model_id"], "model-sentinel")

    def test_role_capability_resolves_proofread_route_independently(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            review_entry = dict(profile["pool"]["main"])
            review_entry.update(
                {
                    "base_url": "https://review.example/v1",
                    "model": "review-model",
                    "credential_ref": (
                        "TranslatorAI/API/"
                        "00000000000000000000000000000002"
                    ),
                }
            )
            profile["pool"]["review"] = review_entry
            profile["assignments"]["PROOFREAD_MODEL"] = "review"
            profile["grants"]["pool-review"] = [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
            _write_profile(path, profile)
            endpoint_sha256 = endpoint_fingerprint(
                review_entry["base_url"]
            )
            save_registry(
                [
                    {
                        "provider_id": "pool-review",
                        "request_model_id": "review-model",
                        "endpoint_sha256": endpoint_sha256,
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": str(Path(directory) / "review.json"),
                        "tokenizer_sha256": "e" * 64,
                        **_tokenizer_identity("review-model"),
                        "context_window_tokens": 64000,
                        "max_output_tokens": 4096,
                        "source_kind": "provider_docs",
                        "source_reference": "synthetic evidence",
                        "source_checked_at": "2026-11-24",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with (
                patch(
                    "api_pool_diagnostics.tokenizer_match_status",
                    return_value="match",
                ),
                patch("api_pool_store.read_secret") as read_secret,
                patch("credential_store.read_secret") as credential_read_secret,
                patch(
                    "urllib.request.urlopen",
                    side_effect=AssertionError("network"),
                ),
            ):
                capability = load_api_profile_role_capability(
                    path,
                    role="PROOFREAD_MODEL",
                )

        read_secret.assert_not_called()
        credential_read_secret.assert_not_called()
        self.assertEqual(capability["provider_id"], "pool-review")
        self.assertEqual(capability["model_id"], "review-model")
        self.assertEqual(capability["endpoint_sha256"], endpoint_sha256)
        self.assertEqual(capability["context_window_tokens"], 64000)
        self.assertEqual(capability["max_output_tokens"], 4096)
        self.assertNotIn("base_url", capability)
        self.assertNotIn("credential_ref", capability)

    def test_knowledge_capability_fails_closed_for_route_or_tokenizer_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _current_profile())
            with self.assertRaisesRegex(ValueError, "API_DIAG_CAPABILITY_UNKNOWN"):
                load_api_profile_knowledge_capability(path)

            profile = _current_profile()
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["main"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": str(Path(directory) / "tokenizer.json"),
                        "tokenizer_sha256": "c" * 64,
                        **_tokenizer_identity("model-sentinel"),
                        "context_window_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )
            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="mismatch",
            ):
                with self.assertRaisesRegex(
                    ValueError,
                    "API_DIAG_TOKENIZER_MISMATCH",
                ):
                    load_api_profile_knowledge_capability(path)

    def test_knowledge_capability_requires_a_verified_input_bound_and_output_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["main"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": str(Path(directory) / "tokenizer.json"),
                        "tokenizer_sha256": "d" * 64,
                        **_tokenizer_identity("model-sentinel"),
                        "context_window_tokens": None,
                        "max_output_tokens": 2048,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                with self.assertRaisesRegex(
                    ValueError,
                    "API_DIAG_CAPABILITY_LIMITS_INCOMPLETE",
                ):
                    load_api_profile_knowledge_capability(path)

    def test_knowledge_capability_accepts_published_max_input_without_context(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["main"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": str(Path(directory) / "tokenizer.json"),
                        "tokenizer_sha256": "d" * 64,
                        **_tokenizer_identity("model-sentinel"),
                        "context_window_tokens": None,
                        "max_input_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                        "reasoning": unknown_reasoning_capability(),
                        "official_model_id": "model-sentinel",
                        "field_sources": {
                            "tokenizer": None,
                            "context_window_tokens": None,
                            "max_output_tokens": None,
                            "max_input_tokens": None,
                        },
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            with patch(
                "api_pool_diagnostics.tokenizer_match_status",
                return_value="match",
            ):
                capability = load_api_profile_knowledge_capability(path)

        self.assertIsNone(capability["context_window_tokens"])
        self.assertEqual(capability["max_input_tokens"], 8192)
        self.assertEqual(capability["max_output_tokens"], 2048)

    def test_current_profile_reports_routes_without_secrets_or_sensitive_url_parts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _current_profile())

            with (
                patch("api_pool_store.read_secret") as read_secret,
                patch("credential_store.read_secret") as credential_read_secret,
                patch("urllib.request.urlopen", side_effect=AssertionError("network")),
                patch("socket.getaddrinfo", side_effect=AssertionError("DNS")),
                patch("socket.create_connection", side_effect=AssertionError("network")),
            ):
                findings = diagnose_api_pool(path)

            read_secret.assert_not_called()
            credential_read_secret.assert_not_called()
            codes = {finding.code for finding in findings}
            output = "\n".join(finding.message for finding in findings)
            self.assertIn("API_DIAG_PROFILE_VALID", codes)
            self.assertIn("API_DIAG_ROUTE", codes)
            self.assertIn("API_DIAG_LOCAL_PREFLIGHT_AVAILABLE", codes)
            self.assertIn("API_DIAG_ORIGIN_UNKNOWN", codes)
            self.assertIn("API_DIAG_CAPABILITIES_UNKNOWN", codes)
            self.assertIn("API_DIAG_EXTERNAL_UNVERIFIED", codes)
            self.assertIn("model-sentinel", output)
            self.assertIn("https://api.example", output)
            self.assertNotIn("/private/path", output)
            self.assertNotIn("TranslatorAI/API/", output)
            self.assertNotIn("Credential Manager", output)

            self.assertEqual(path.read_text(encoding="utf-8"), json.dumps(_current_profile(), ensure_ascii=False))
            self.assertEqual(
                sorted(item.name for item in path.parent.iterdir()),
                ["api-pool.json"],
            )

    def test_real_cli_line_mode_diagnoses_only_an_isolated_synthetic_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            profile_path = root / "TranslatorAI" / "api-pool.json"
            profile_path.parent.mkdir()
            profile = _current_gemini_profile()
            profile["decision"]["google_data_tier"] = "unknown"
            profile["embedding"]["google_data_tier"] = "unknown"
            _write_profile(profile_path, profile)
            environment = os.environ.copy()
            if sys.platform == "win32":
                environment["LOCALAPPDATA"] = directory
            else:
                environment["XDG_CONFIG_HOME"] = directory
            environment["PYTHONIOENCODING"] = "utf-8"

            result = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).resolve().parents[1] / "run_translator.py"),
                    "--line-mode",
                ],
                input="/api-diagnose\n/quit\n",
                capture_output=True,
                cwd=Path(__file__).resolve().parents[1],
                encoding="utf-8",
                env=environment,
                timeout=30,
                check=False,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("[API_DIAG_PROFILE_VALID]", result.stdout)
        self.assertIn("[API_DIAG_DECISION]", result.stdout)
        self.assertIn("[API_DIAG_EMBEDDING]", result.stdout)
        self.assertNotIn("[API_DIAG_SCHEMA_UNSUPPORTED]", result.stdout)
        self.assertIn("model-sentinel", result.stdout)
        self.assertIn("[API_DIAG_EXTERNAL_UNVERIFIED]", result.stdout)
        self.assertIn(
            "Google 数据层级声明(未远端核验)=unknown",
            result.stdout,
        )
        self.assertIn("[API_DIAG_GOOGLE_TIER_UNKNOWN]", result.stdout)
        self.assertIn("output_dimensionality=768", result.stdout)

    def test_legacy_profile_is_reported_and_missing_current_roles_are_named(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _legacy_v2_profile())

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_LEGACY_SCHEMA", codes)
        self.assertIn("API_DIAG_ROLE_MISSING", codes)
        self.assertIn("ANNOTATION_MODEL", output)
        self.assertIn("REFLECTION_MODEL", output)
        self.assertIn("openai-compatible-chat (legacy default)", output)

    def test_grant_mismatch_uses_safe_actionable_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["grants"]["pool-main"] = ["source_text"]
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].code, "API_DIAG_GRANT_MISMATCH")
        self.assertNotIn("private/path", findings[0].message)

    def test_http_endpoint_is_shown_without_path_and_requires_per_run_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["pool"]["main"]["base_url"] = "http://api.example/private/path"
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        output = "\n".join(finding.message for finding in findings)
        self.assertIn("http://api.example", output)
        self.assertIn("公网 HTTP 每次运行仍需单独确认", output)
        self.assertNotIn("/private/path", output)

    def test_unsupported_protocol_has_a_fixed_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["pool"]["main"]["protocol"] = "experimental-protocol"
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        self.assertEqual(findings[0].code, "API_DIAG_UNSUPPORTED_PROTOCOL")
        self.assertNotIn("experimental-protocol", findings[0].message)

    def test_anthropic_messages_is_not_reported_as_unsupported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["pool"]["main"]["protocol"] = "anthropic-messages"
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        self.assertNotIn(
            "API_DIAG_UNSUPPORTED_PROTOCOL",
            {finding.code for finding in findings},
        )

    def test_origin_evidence_is_not_printed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            entry = profile["pool"]["main"]
            entry.update(
                {
                    "model_origin_class": "overseas",
                    "model_producer": "Provider Sentinel",
                    "model_origin_evidence": "EVIDENCE-SENTINEL",
                    "model_origin_verified_at": "2026-11-23",
                }
            )
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        output = "\n".join(finding.message for finding in findings)
        self.assertIn("声明日期=2026-11-23", output)
        self.assertNotIn("Provider Sentinel", output)
        self.assertNotIn("EVIDENCE-SENTINEL", output)

    def test_embedding_diagnostic_uses_safe_fields_and_reports_unknown_origin(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["embedding"] = {
                "provider": "gemini",
                "protocol": "google-genai",
                "model": "embedding-sentinel",
                "credential_ref": (
                    "TranslatorAI/Embedding/"
                    "00000000000000000000000000000002"
                ),
                "grants": ["source_text"],
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_EMBEDDING", codes)
        self.assertIn("API_DIAG_ORIGIN_UNKNOWN", codes)
        self.assertIn("Embedding: gemini/embedding-sentinel", output)
        self.assertIn("endpoint=Google GenAI", output)
        self.assertNotIn("TranslatorAI/Embedding/", output)

    def test_decision_diagnostic_is_read_only_and_redacts_credential_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["version"] = 7
            profile["decision"] = {
                "provider": "gemini-decision",
                "protocol": "google-decisions",
                "model": "gemini-decision-1",
                "credential_ref": (
                    "TranslatorAI/Decision/"
                    "00000000000000000000000000000003"
                ),
                "grants": ["source_text", "translation_text"],
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
            _write_profile(path, profile)

            with patch("api_pool_store.read_secret") as read_secret:
                findings = diagnose_api_pool(path)

            read_secret.assert_not_called()

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_DECISION", codes)
        self.assertIn("API_DIAG_ORIGIN_UNKNOWN", codes)
        self.assertIn(
            "gemini-decision/gemini-decision-1",
            output,
        )
        self.assertNotIn("TranslatorAI/Decision/", output)

    def test_model_capability_is_exactly_matched_and_source_reference_is_redacted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["main"]["base_url"]
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "channel_docs",
                        "source_reference": "PRIVATE-SOURCE-REFERENCE-SENTINEL",
                        "source_checked_at": "2026-11-23",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_CAPABILITY_DECLARED", codes)
        self.assertIn("API_DIAG_CAPABILITY_INCOMPLETE", codes)
        self.assertIn("context=8192", output)
        self.assertIn("output=2048", output)
        self.assertIn("reasoning=unknown, evidence_claim=unknown", output)
        self.assertNotIn("PRIVATE-SOURCE-REFERENCE-SENTINEL", output)
        self.assertNotIn("TranslatorAI/API/", output)

    def test_capability_for_a_different_protocol_is_not_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            profile["pool"]["main"]["base_url"]
                        ),
                        "protocol": "openai-responses",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        self.assertIn("API_DIAG_CAPABILITY_UNKNOWN", codes)
        self.assertNotIn("API_DIAG_CAPABILITY_DECLARED", codes)

    def test_capability_for_a_different_endpoint_is_not_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            _write_profile(path, profile)
            save_registry(
                [
                    {
                        "provider_id": "pool-main",
                        "request_model_id": "model-sentinel",
                        "endpoint_sha256": endpoint_fingerprint(
                            "https://other.example/v1"
                        ),
                        "protocol": "openai-compatible-chat",
                        "tokenizer_path": "",
                        "tokenizer_sha256": "",
                        "context_window_tokens": 8192,
                        "max_output_tokens": 2048,
                        "source_kind": "unknown",
                        "source_reference": "",
                        "source_checked_at": "",
                    }
                ],
                path.with_name("model-capabilities.json"),
            )

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        self.assertIn("API_DIAG_CAPABILITY_UNKNOWN", codes)
        self.assertNotIn("API_DIAG_CAPABILITY_DECLARED", codes)

    def test_invalid_model_capability_registry_uses_fixed_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            _write_profile(path, _current_profile())
            registry_path = path.with_name("model-capabilities.json")
            registry_path.write_text(
                '{"version": 1, "records": [], "secret": "SECRET-SENTINEL"}',
                encoding="utf-8",
            )

            findings = diagnose_api_pool(path)

        codes = {finding.code for finding in findings}
        output = "\n".join(finding.message for finding in findings)
        self.assertIn("API_DIAG_CAPABILITY_REGISTRY_INVALID", codes)
        self.assertNotIn("SECRET-SENTINEL", output)
        self.assertNotIn(str(registry_path), output)

    def test_duplicate_json_keys_are_rejected_without_echoing_file_contents(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text(
                '{"version": 6, "version": 6, "api_key": "KEY-SENTINEL"}',
                encoding="utf-8",
            )

            findings = diagnose_api_pool(path)

        self.assertEqual(findings[0].code, "API_DIAG_DUPLICATE_JSON_KEY")
        self.assertNotIn("KEY-SENTINEL", findings[0].message)
        self.assertNotIn(str(path), findings[0].message)

    def test_invalid_profile_never_echoes_unknown_fields_or_credential_references(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            profile = _current_profile()
            profile["api_key"] = "KEY-SENTINEL"
            profile["pool"]["main"]["credential_ref"] = (
                "TranslatorAI/API/11111111111111111111111111111111"
            )
            _write_profile(path, profile)

            findings = diagnose_api_pool(path)

        self.assertEqual(findings[0].code, "API_DIAG_PROFILE_INVALID")
        self.assertNotIn("KEY-SENTINEL", findings[0].message)
        self.assertNotIn("TranslatorAI/API/", findings[0].message)

    def test_malformed_endpoint_is_reported_without_raising_or_echoing_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            for base_url in (None, "http://["):
                with self.subTest(base_url=base_url):
                    profile = _current_profile()
                    profile["pool"]["main"]["base_url"] = base_url
                    _write_profile(path, profile)

                    findings = diagnose_api_pool(path)

                    self.assertEqual(
                        findings[0].code,
                        "API_DIAG_PROFILE_INVALID",
                    )
                    self.assertNotIn("http://[", findings[0].message)
                    self.assertNotIn(str(path), findings[0].message)

    def test_missing_invalid_and_oversized_profiles_have_fixed_diagnostics(self):
        with tempfile.TemporaryDirectory() as directory:
            missing_path = Path(directory) / "missing.json"
            missing = diagnose_api_pool(missing_path)
            malformed_path = Path(directory) / "malformed.json"
            malformed_path.write_text("{", encoding="utf-8")
            malformed = diagnose_api_pool(malformed_path)
            oversized_path = Path(directory) / "oversized.json"
            oversized_path.write_bytes(b" " * (_MAX_PROFILE_BYTES + 1))
            oversized = diagnose_api_pool(oversized_path)

        self.assertEqual(missing[0].code, "API_DIAG_PROFILE_MISSING")
        self.assertEqual(malformed[0].code, "API_DIAG_INVALID_JSON")
        self.assertEqual(oversized[0].code, "API_DIAG_PROFILE_TOO_LARGE")

    def test_unknown_schema_is_reported_without_showing_its_value(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            path.write_text(
                '{"version": 999, "api_key": "KEY-SENTINEL"}',
                encoding="utf-8",
            )

            findings = diagnose_api_pool(path)

        self.assertEqual(findings[0].code, "API_DIAG_SCHEMA_UNSUPPORTED")
        self.assertNotIn("999", findings[0].message)
        self.assertNotIn("KEY-SENTINEL", findings[0].message)
