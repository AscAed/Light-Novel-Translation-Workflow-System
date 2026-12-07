import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from model_capability_store import (
    ModelCapabilityError,
    endpoint_fingerprint,
    find_capability,
    load_registry,
    save_registry,
    tokenizer_match_status,
    tokenizer_metadata,
    unknown_reasoning_capability,
    validate_registry,
)


def _record(**overrides):
    record = {
        "provider_id": "pool-main",
        "request_model_id": "model-a",
        "endpoint_sha256": "a" * 64,
        "protocol": "openai-compatible-chat",
        "tokenizer_path": "",
        "tokenizer_sha256": "",
        "context_window_tokens": None,
        "max_output_tokens": None,
        "source_kind": "unknown",
        "source_reference": "",
        "source_checked_at": "",
    }
    record.update(overrides)
    return record


class ModelCapabilityStoreTests(unittest.TestCase):
    def test_registry_round_trip_and_exact_binding_lookup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            records = [_record()]
            save_registry(records, path)

            loaded = load_registry(path)

        expected = {
            **records[0],
            "reasoning": unknown_reasoning_capability(),
            "official_model_id": "",
            "field_sources": {
                "tokenizer": None,
                "context_window_tokens": None,
                "max_output_tokens": None,
                "max_input_tokens": None,
            },
            "max_input_tokens": None,
            "tokenizer_source_model_id": "",
            "tokenizer_compatibility": "unknown",
            "tokenizer_artifact_id": "",
        }
        self.assertEqual(loaded, [expected])
        self.assertIs(
            find_capability(
                loaded,
                "pool-main",
                "model-a",
                "a" * 64,
                "openai-compatible-chat",
            ),
            loaded[0],
        )
        self.assertIsNone(
            find_capability(
                loaded,
                "pool-main",
                "MODEL-A",
                "a" * 64,
                "openai-compatible-chat",
            )
        )
        self.assertIsNone(
            find_capability(
                loaded,
                "pool-other",
                "model-a",
                "a" * 64,
                "openai-compatible-chat",
            )
        )
        self.assertIsNone(
            find_capability(
                loaded,
                "pool-main",
                "model-a",
                "b" * 64,
                "openai-compatible-chat",
            )
        )

    def test_v1_registry_remains_readable_and_is_upgraded_on_explicit_save(self):
        legacy_record = _record()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            path.write_text(
                json.dumps({"version": 1, "records": [legacy_record]}),
                encoding="utf-8",
            )

            self.assertEqual(load_registry(path), [legacy_record])
            save_registry(load_registry(path), path)
            encoded = json.loads(path.read_text(encoding="utf-8"))
            migrated = load_registry(path)

        self.assertEqual(encoded["version"], 5)
        self.assertEqual(
            migrated,
            [
                {
                    **legacy_record,
                    "reasoning": unknown_reasoning_capability(),
                    "official_model_id": "",
                    "field_sources": {
                        "tokenizer": None,
                        "context_window_tokens": None,
                        "max_output_tokens": None,
                        "max_input_tokens": None,
                    },
                    "max_input_tokens": None,
                    "tokenizer_source_model_id": "",
                    "tokenizer_compatibility": "unknown",
                    "tokenizer_artifact_id": "",
                }
            ],
        )

    def test_protocol_is_part_of_the_exact_binding_identity(self):
        chat = _record(protocol="openai-compatible-chat")
        responses = _record(protocol="openai-responses")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            save_registry([chat, responses], path)
            loaded = load_registry(path)

        self.assertEqual(len(loaded), 2)
        self.assertEqual(
            find_capability(
                loaded,
                "pool-main",
                "model-a",
                "a" * 64,
                "openai-responses",
            )["protocol"],
            "openai-responses",
        )
        self.assertIsNone(
            find_capability(
                loaded,
                "pool-main",
                "model-a",
                "a" * 64,
                "anthropic-messages",
            )
        )

    def test_missing_registry_is_an_empty_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            records = load_registry(Path(directory) / "missing.json")

        self.assertEqual(records, [])

    def test_endpoint_fingerprint_normalizes_default_port_and_trailing_slash(self):
        self.assertEqual(
            endpoint_fingerprint("https://API.example:443/v1/"),
            endpoint_fingerprint("https://api.example/v1"),
        )
        self.assertNotEqual(
            endpoint_fingerprint("https://api.example/v1"),
            endpoint_fingerprint("https://api.example/v2"),
        )
        with self.assertRaises(ModelCapabilityError):
            endpoint_fingerprint("https://user:password@api.example/v1")

    def test_optional_unknown_capabilities_are_valid_and_source_is_not_implied(self):
        record = _record()
        self.assertEqual(validate_registry({"version": 1, "records": [record]}), [record])

    def test_round_trip_keeps_distinct_published_context_and_input_limits(self):
        detail_url = (
            "https://aistudio.google.com/docs/models/gemini-3.6-flash.md"
        )
        card_url = (
            "https://deepmind.google/models/model-cards/gemini-3-6-flash/"
        )
        checked_at = "2026-11-30"
        record = _record(
            context_window_tokens=1_000_000,
            max_input_tokens=1_048_576,
            max_output_tokens=65_536,
            reasoning=unknown_reasoning_capability(),
            official_model_id="gemini-3.6-flash",
            field_sources={
                "tokenizer": None,
                "context_window_tokens": {
                    "kind": "model_card",
                    "reference": card_url,
                    "checked_at": checked_at,
                },
                "max_input_tokens": {
                    "kind": "official_docs",
                    "reference": detail_url,
                    "checked_at": checked_at,
                },
                "max_output_tokens": {
                    "kind": "official_docs",
                    "reference": detail_url,
                    "checked_at": checked_at,
                },
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            save_registry([record], path)
            loaded = load_registry(path)

        self.assertEqual(loaded[0]["context_window_tokens"], 1_000_000)
        self.assertEqual(loaded[0]["max_input_tokens"], 1_048_576)
        self.assertEqual(
            loaded[0]["field_sources"]["context_window_tokens"]["reference"],
            card_url,
        )
        self.assertEqual(
            loaded[0]["field_sources"]["max_input_tokens"]["reference"],
            detail_url,
        )

    def test_registry_accepts_all_supported_generation_protocols(self):
        from api_protocols import SUPPORTED_GENERATION_PROTOCOLS

        for protocol in SUPPORTED_GENERATION_PROTOCOLS:
            with self.subTest(protocol=protocol):
                record = _record(protocol=protocol)
                self.assertEqual(
                    validate_registry({"version": 1, "records": [record]}),
                    [record],
                )

    def test_supported_reasoning_mapping_requires_protocol_field_and_evidence(self):
        expected_fields = {
            "openai-compatible-chat": "reasoning_effort",
            "openai-responses": "reasoning.effort",
            "anthropic-messages": "output_config.effort",
            "google-interactions": "generation_config.thinking_level",
        }
        for protocol, native_field in expected_fields.items():
            record = _record(
                protocol=protocol,
                source_kind="official_docs",
                source_reference="https://example.com/model-capabilities",
                source_checked_at="2026-11-28",
                reasoning={
                    "status": "supported",
                    "native_field": native_field,
                    "intent_values": {
                        "light": "low",
                        "medium": "medium",
                        "high": "high",
                        "extra_high": (
                            "xhigh"
                            if protocol == "google-interactions"
                            else "high"
                        ),
                    },
                    "evidence_level": "documentation",
                },
            )
            with self.subTest(protocol=protocol):
                self.assertEqual(
                    validate_registry({"version": 2, "records": [record]}),
                    [record],
                )

    def test_reasoning_unknown_unsupported_and_invalid_claims_are_distinct(self):
        unknown = {
            **_record(),
            "reasoning": unknown_reasoning_capability(),
        }
        unsupported = {
            **_record(
                source_kind="provider_docs",
                source_reference="provider model documentation",
                source_checked_at="2026-11-28",
            ),
            "reasoning": {
                "status": "unsupported",
                "native_field": "",
                "intent_values": unknown_reasoning_capability()["intent_values"],
                "evidence_level": "documentation",
            },
        }
        self.assertEqual(
            validate_registry({"version": 2, "records": [unknown]}),
            [unknown],
        )
        self.assertEqual(
            validate_registry({"version": 2, "records": [unsupported]}),
            [unsupported],
        )
        invalid_claims = (
            {
                **_record(),
                "reasoning": {
                    **unknown_reasoning_capability(),
                    "status": "unsupported",
                },
            },
            {
                **unsupported,
                "reasoning": {
                    **unsupported["reasoning"],
                    "native_field": "reasoning.effort",
                },
            },
            {
                **unsupported,
                "reasoning": {
                    **unsupported["reasoning"],
                    "status": "supported",
                    "native_field": "reasoning.effort",
                    "intent_values": {
                        **unknown_reasoning_capability()["intent_values"],
                        "high": "high",
                    },
                },
            },
            {
                **unsupported,
                "source_kind": "unknown",
                "source_reference": "",
                "source_checked_at": "",
            },
        )
        for record in invalid_claims:
            with self.subTest(record=record), self.assertRaises(
                ModelCapabilityError
            ):
                validate_registry({"version": 2, "records": [record]})

    def test_reasoning_mapping_rejects_non_native_and_sensitive_values(self):
        record = _record(
            source_kind="channel_docs",
            source_reference="https://example.com/docs",
            source_checked_at="2026-11-28",
            reasoning={
                "status": "supported",
                "native_field": "reasoning_effort",
                "intent_values": {
                    "light": "low",
                    "medium": "medium",
                    "high": "sk-ABCDEFGHIJKLMNOPQ",
                    "extra_high": None,
                },
                "evidence_level": "documentation",
            },
        )
        with self.assertRaisesRegex(ModelCapabilityError, "value"):
            validate_registry({"version": 2, "records": [record]})

    def test_google_reasoning_mapping_rejects_invalid_native_level(self):
        record = _record(
            protocol="google-interactions",
            source_kind="official_docs",
            source_reference="https://example.com/google-model-capabilities",
            source_checked_at="2026-11-28",
            reasoning={
                "status": "supported",
                "native_field": "generation_config.thinking_level",
                "intent_values": {
                    "light": "low",
                    "medium": "medium",
                    "high": "high",
                    "extra_high": "extra_high",
                },
                "evidence_level": "documentation",
            },
        )
        with self.assertRaisesRegex(ModelCapabilityError, "invalid for Google"):
            validate_registry({"version": 2, "records": [record]})

    def test_google_reasoning_mapping_accepts_xhigh(self):
        record = _record(
            protocol="google-interactions",
            source_kind="official_docs",
            source_reference="https://example.com/google-model-capabilities",
            source_checked_at="2026-11-28",
            reasoning={
                "status": "supported",
                "native_field": "generation_config.thinking_level",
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
            validate_registry({"version": 2, "records": [record]}),
            [record],
        )

    def test_registry_rejects_unknown_generation_protocol(self):
        with self.assertRaisesRegex(ModelCapabilityError, "protocol"):
            validate_registry(
                {"version": 1, "records": [_record(protocol="unknown-protocol")]}
            )

    def test_registry_version_must_be_an_integer_not_a_float(self):
        with self.assertRaises(ModelCapabilityError):
            validate_registry({"version": 1.0, "records": []})

    def test_source_claim_requires_reference_and_exact_date(self):
        for record in (
            _record(source_kind="provider_docs"),
            _record(
                source_kind="provider_docs",
                source_reference="provider docs",
                source_checked_at="2026-W01-1",
            ),
        ):
            with self.subTest(record=record), self.assertRaises(ModelCapabilityError):
                validate_registry({"version": 1, "records": [record]})

    def test_source_reference_rejects_credentials_private_urls_and_local_paths(self):
        references = (
            "api_key=KEY-SENTINEL",
            "https://user:password@example.com/docs",
            "https://example.com/docs?access_token=TOKEN-SENTINEL",
            r"C:\Users\private\provider-docs.txt",
        )
        for reference in references:
            record = _record(
                source_kind="provider_docs",
                source_reference=reference,
                source_checked_at="2026-11-23",
            )
            with self.subTest(reference=reference), self.assertRaises(
                ModelCapabilityError
            ):
                validate_registry({"version": 1, "records": [record]})

    def test_invalid_fields_limits_and_duplicate_bindings_are_rejected(self):
        invalid_records = (
            [_record(context_window_tokens=True)],
            [_record(context_window_tokens=4096, max_output_tokens=8192)],
            [_record(request_model_id="model-\x1b")],
            [_record(tokenizer_path="C:/tokenizer.json")],
            [_record(endpoint_sha256="not-a-digest")],
            [_record(unknown_field="not-allowed")],
            [_record(), _record()],
        )
        for records in invalid_records:
            with self.subTest(records=records), self.assertRaises(ModelCapabilityError):
                validate_registry({"version": 1, "records": records})

    def test_registry_rejects_duplicate_json_keys_and_unknown_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            path.write_text(
                '{"version":1,"version":1,"records":[]}',
                encoding="utf-8",
            )
            with self.assertRaises(ModelCapabilityError):
                load_registry(path)
            path.write_text('{"version":99,"records":[]}', encoding="utf-8")
            with self.assertRaises(ModelCapabilityError):
                load_registry(path)

    def test_registry_size_limit_and_atomic_save_keep_existing_data_on_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            path.write_text('{"version":1,"records":[]}', encoding="utf-8")
            before = path.read_bytes()

            with (
                patch(
                    "model_capability_store.write_text_atomically",
                    side_effect=OSError("synthetic write failure"),
                ),
                self.assertRaises(ModelCapabilityError),
            ):
                save_registry([_record()], path)

            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ModelCapabilityError):
                save_registry([_record(), _record()], path)

            self.assertEqual(path.read_bytes(), before)
            path.write_bytes(b" " * (1024 * 1024 + 1))
            with self.assertRaises(ModelCapabilityError):
                load_registry(path)

    def test_tokenizer_registration_uses_bounded_existing_parser_and_digest(self):
        from tokenizers import Tokenizer, models, pre_tokenizers

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tokenizer.json"
            tokenizer = Tokenizer(
                models.WordLevel(
                    {"[UNK]": 0, "hello": 1},
                    unk_token="[UNK]",
                )
            )
            tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
            tokenizer.save(str(path))

            resolved, digest = tokenizer_metadata(path)
            record = _record(
                tokenizer_path=resolved,
                tokenizer_sha256=digest,
            )

            self.assertEqual(tokenizer_match_status(record), "match")
            changed = Tokenizer(
                models.WordLevel(
                    {"[UNK]": 0, "hello": 2, "world": 1},
                    unk_token="[UNK]",
                )
            )
            changed.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
            changed.save(str(path))
            self.assertEqual(tokenizer_match_status(record), "mismatch")

    def test_legacy_tokenizer_is_marked_unverified_on_v5_migration(self):
        legacy_record = {
            **_record(
                tokenizer_path=str(
                    Path(tempfile.gettempdir())
                    / "synthetic-tokenizers"
                    / "tokenizer.json"
                ),
                tokenizer_sha256="a" * 64,
            ),
            "reasoning": unknown_reasoning_capability(),
            "official_model_id": "",
            "field_sources": {
                "tokenizer": None,
                "context_window_tokens": None,
                "max_output_tokens": None,
                "max_input_tokens": None,
            },
            "max_input_tokens": None,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            path.write_text(
                json.dumps({"version": 4, "records": [legacy_record]}),
                encoding="utf-8",
            )

            save_registry(load_registry(path), path)
            encoded = json.loads(path.read_text(encoding="utf-8"))
            migrated = load_registry(path)[0]

        self.assertEqual(encoded["version"], 5)
        self.assertEqual(migrated["tokenizer_compatibility"], "legacy_unverified")
        self.assertEqual(migrated["tokenizer_source_model_id"], "")
        self.assertEqual(migrated["tokenizer_artifact_id"], "")

    def test_approximate_tokenizer_requires_distinct_model_and_artifact(self):
        record = {
            **_record(
                request_model_id="gemini-3.6-flash",
                tokenizer_path=str(
                    Path(tempfile.gettempdir())
                    / "synthetic-tokenizers"
                    / "tokenizer.json"
                ),
                tokenizer_sha256="a" * 64,
            ),
            "reasoning": unknown_reasoning_capability(),
            "official_model_id": "gemini-3.6-flash",
            "field_sources": {
                "tokenizer": None,
                "context_window_tokens": None,
                "max_output_tokens": None,
                "max_input_tokens": None,
            },
            "max_input_tokens": None,
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_compatibility": "approximate",
            "tokenizer_artifact_id": (
                "google/gemma-4-E4B-it@4ecc2ba63bcac23ba4a767fc87025b1450f84c9c/"
                "tokenizer.json#sha256=91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc"
            ),
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            save_registry([record], path)
            saved = load_registry(path)[0]

        self.assertEqual(saved["tokenizer_compatibility"], "approximate")
        self.assertEqual(saved["tokenizer_source_model_id"], "gemini-3.5-flash")
        self.assertIn("sha256=", saved["tokenizer_artifact_id"])
        with self.assertRaises(ModelCapabilityError):
            validate_registry(
                {
                    "version": 5,
                    "records": [
                        {
                            **record,
                            "tokenizer_source_model_id": "gemini-3.6-flash",
                        }
                    ],
                }
            )

    def test_missing_tokenizer_reports_missing_without_echoing_path(self):
        record = _record(
            tokenizer_path="missing-tokenizer-secret-path.json",
            tokenizer_sha256="a" * 64,
        )

        self.assertEqual(tokenizer_match_status(record), "missing_or_invalid")

    def test_no_source_or_key_material_is_added_to_the_registry(self):
        record = _record(
            source_kind="channel_docs",
            source_reference="synthetic channel documentation",
            source_checked_at="2026-11-23",
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model-capabilities.json"
            save_registry([record], path)
            encoded = path.read_text(encoding="utf-8")

        self.assertIn("synthetic channel documentation", encoded)
        self.assertNotIn("api_key", encoded.casefold())
        self.assertNotIn("credential_ref", encoded.casefold())
