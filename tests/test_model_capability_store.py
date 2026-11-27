import tempfile
import unittest
from pathlib import Path

from model_capability_store import (
    ModelCapabilityError,
    endpoint_fingerprint,
    find_capability,
    load_registry,
    save_registry,
    tokenizer_match_status,
    tokenizer_metadata,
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

        self.assertEqual(loaded, records)
        self.assertIs(
            find_capability(loaded, "pool-main", "model-a", "a" * 64),
            loaded[0],
        )
        self.assertIsNone(
            find_capability(loaded, "pool-main", "MODEL-A", "a" * 64)
        )
        self.assertIsNone(
            find_capability(loaded, "pool-other", "model-a", "a" * 64)
        )
        self.assertIsNone(
            find_capability(loaded, "pool-main", "model-a", "b" * 64)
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

    def test_registry_accepts_all_supported_generation_protocols(self):
        from api_protocols import SUPPORTED_GENERATION_PROTOCOLS

        for protocol in SUPPORTED_GENERATION_PROTOCOLS:
            with self.subTest(protocol=protocol):
                record = _record(protocol=protocol)
                self.assertEqual(
                    validate_registry({"version": 1, "records": [record]}),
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
