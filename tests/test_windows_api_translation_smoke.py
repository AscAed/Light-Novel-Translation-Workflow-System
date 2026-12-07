import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import api_pool_store
from pipeline import validate_provider_base_url
from scripts.configure_api_pool import ROLES, _minimum_grants
from windows_credentials import CredentialStoreError
from tests import run_windows_temporary_api_translation_tui_smoke as smoke


class WindowsApiTranslationSmokeTests(unittest.TestCase):
    def test_saved_profile_verifies_routes_and_cleanup_is_scoped(self):
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        profile_path = root / "local-app-data" / "TranslatorAI" / "api-pool.json"
        profile_path.parent.mkdir(parents=True)
        endpoint = "http://127.0.0.1:43127/v1"
        pool = {
            "main": {
                "base_url": endpoint,
                "model": "synthetic-chat-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "overseas",
                "model_producer": "Synthetic Test Producer",
                "model_origin_evidence": "Synthetic fixture only",
                "model_origin_verified_at": "2026-11-24",
            }
        }
        assignments = {role: "main" for role, _, _ in ROLES}
        grants = _minimum_grants(assignments, "", version=12)
        secrets = {
            "main": "synthetic-unified-session-key",
        }
        embedding = {
            "provider": "synthetic-embedding",
            "protocol": "openai-compatible",
            "base_url": endpoint,
            "model": "synthetic-embedding-model",
            "api_key": "synthetic-embedding-key",
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Test Producer",
            "model_origin_evidence": "Synthetic fixture only",
            "model_origin_verified_at": "2026-11-24",
        }
        vault = {}
        deleted = []
        unrelated_reference = f"TranslatorAI/API/{uuid.uuid4().hex}"
        vault[unrelated_reference] = "unrelated-synthetic-secret"
        temporary_path = root

        def remove_secret(reference):
            deleted.append(reference)
            vault.pop(reference, None)

        def read_secret(reference):
            try:
                return vault[reference]
            except KeyError as exc:
                raise CredentialStoreError(
                    "synthetic target is absent"
                ) from exc

        try:
            with (
                patch(
                    "api_pool_store.write_secret",
                    side_effect=lambda reference, value: vault.update(
                        {reference: value}
                    ),
                ),
                patch(
                    "api_pool_store.read_secret",
                    side_effect=lambda reference: vault[reference],
                ),
                patch(
                    "api_pool_store.delete_secret",
                    side_effect=remove_secret,
                ),
                patch(
                    "tests.run_windows_temporary_api_translation_tui_smoke.read_secret",
                    side_effect=read_secret,
                ),
            ):
                api_pool_store.save_profile(
                    pool,
                    assignments,
                    "",
                    grants,
                    secrets,
                    validate_provider_base_url,
                    embedding=embedding,
                    path=profile_path,
                    profile_version=12,
                )

                smoke._verify_saved_profile(profile_path, endpoint)
                profile_bytes = profile_path.read_bytes()
                self.assertNotIn(
                    b"synthetic-unified-session-key",
                    profile_bytes,
                )
                self.assertNotIn(b"synthetic-embedding-key", profile_bytes)

                profile = json.loads(profile_bytes)
                expected_references = {
                    profile["pool"]["main"]["credential_ref"],
                    profile["embedding"]["credential_ref"],
                }
                smoke._cleanup_saved_credentials(profile_path)

            self.assertEqual(set(deleted), expected_references)
            self.assertEqual(
                vault,
                {unrelated_reference: "unrelated-synthetic-secret"},
            )
            self.assertFalse(profile_path.exists())
            self.assertFalse(list(profile_path.parent.glob(".api-pool.clear-*")))
        finally:
            temporary.cleanup()

        self.assertFalse(temporary_path.exists())


if __name__ == "__main__":
    unittest.main()
