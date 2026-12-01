import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from api_pool_runtime import (
    build_provider_environment,
    get_runtime_reasoning_intent,
)
from api_pool_store import (
    CURRENT_PROFILE_VERSION,
    get_profile_reasoning_intents,
    load_profile,
    replace_profile,
    save_profile,
)
from pipeline import validate_provider_base_url
from scripts.configure_api_pool import _manage_saved_reasoning_intents


class ApiPoolReasoningIntentTests(unittest.TestCase):
    def setUp(self):
        self.pool = {
            "main": {
                "base_url": "https://main.test/v1",
                "model": "synthetic-model",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        }
        self.assignments = {
            "INITIAL_MODEL": "main",
            "PROOFREAD_MODEL": "main",
            "STYLE_MODEL": "main",
        }
        self.grants = {
            "pool-main": [
                "book_knowledge",
                "source_text",
                "translation_text",
            ]
        }

    def _credential_patches(self, vault):
        return (
            patch(
                "api_pool_store.write_secret",
                side_effect=lambda ref, value: vault.update({ref: value}),
            ),
            patch(
                "api_pool_store.read_secret",
                side_effect=lambda ref: vault[ref],
            ),
            patch(
                "api_pool_store.delete_secret",
                side_effect=lambda ref: vault.pop(ref, None),
            ),
        )

    def _save(self, path, *, version=14, reasoning_intents=None):
        save_profile(
            self.pool,
            self.assignments,
            "",
            self.grants,
            {"main": "synthetic-api-key"},
            validate_provider_base_url,
            profile_version=version,
            reasoning_intents=reasoning_intents,
            path=path,
        )
        return load_profile(validate_provider_base_url, path=path)

    def test_v14_read_is_unchanged_and_does_not_read_credentials_for_intents(self):
        vault = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            write_patch, read_patch, delete_patch = self._credential_patches(vault)
            with write_patch, read_patch, delete_patch:
                self._save(path, version=14)

            with patch(
                "api_pool_store.read_secret",
                side_effect=AssertionError("intent lookup must not read secrets"),
            ):
                self.assertEqual(get_profile_reasoning_intents(path=path), {})
                loaded = load_profile(
                    validate_provider_base_url,
                    path=path,
                    load_pool_credentials=False,
                    include_embedding_credential=False,
                )
            self.assertEqual(len(loaded), 6)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["version"], 14)

    def test_v15_round_trip_and_replace_preserve_intents_and_credentials(self):
        vault = {}
        write_patch, read_patch, delete_patch = self._credential_patches(vault)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with write_patch, read_patch, delete_patch:
                self._save(
                    path,
                    version=15,
                    reasoning_intents={"PROOFREAD_MODEL": "high"},
                )
                profile = json.loads(path.read_text(encoding="utf-8"))
                old_ref = profile["pool"]["main"]["credential_ref"]
                self.assertEqual(profile["version"], CURRENT_PROFILE_VERSION)
                self.assertEqual(
                    get_profile_reasoning_intents(path=path),
                    {"PROOFREAD_MODEL": "high"},
                )

                loaded = load_profile(validate_provider_base_url, path=path)
                replace_profile(
                    *loaded[:5],
                    validate_provider_base_url,
                    embedding=loaded[5],
                    path=path,
                )

                updated = json.loads(path.read_text(encoding="utf-8"))
                new_ref = updated["pool"]["main"]["credential_ref"]
                self.assertNotEqual(old_ref, new_ref)
                self.assertNotIn(old_ref, vault)
                self.assertEqual(
                    get_profile_reasoning_intents(path=path),
                    {"PROOFREAD_MODEL": "high"},
                )
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-api-key"},
                )

    def test_generic_v14_edit_does_not_upgrade_profile(self):
        vault = {}
        write_patch, read_patch, delete_patch = self._credential_patches(vault)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with write_patch, read_patch, delete_patch:
                loaded = self._save(path, version=14)
                original_profile = json.loads(
                    path.read_text(encoding="utf-8")
                )
                original_ref = original_profile["pool"]["main"][
                    "credential_ref"
                ]

                replace_profile(
                    *loaded[:5],
                    validate_provider_base_url,
                    embedding=loaded[5],
                    path=path,
                )

                updated_profile = json.loads(
                    path.read_text(encoding="utf-8")
                )
                self.assertEqual(updated_profile["version"], 14)
                self.assertNotIn("reasoning_intents", updated_profile)
                self.assertNotEqual(
                    updated_profile["pool"]["main"]["credential_ref"],
                    original_ref,
                )
                self.assertEqual(
                    get_profile_reasoning_intents(path=path),
                    {},
                )
                self.assertEqual(
                    load_profile(validate_provider_base_url, path=path)[4],
                    {"main": "synthetic-api-key"},
                )

    def test_invalid_intent_is_rejected_before_credential_write(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with patch("api_pool_store.write_secret") as write_secret:
                with self.assertRaisesRegex(ValueError, "职责推理意图无效"):
                    self._save(
                        path,
                        version=15,
                        reasoning_intents={"UNASSIGNED_ROLE": "high"},
                    )
            write_secret.assert_not_called()
            self.assertFalse(path.exists())

    def test_failed_explicit_upgrade_preserves_profile_and_old_credentials(self):
        vault = {}
        write_patch, read_patch, delete_patch = self._credential_patches(vault)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with write_patch, read_patch, delete_patch:
                loaded = self._save(path, version=14)
                original_bytes = path.read_bytes()
                original_vault = dict(vault)
                with patch(
                    "api_pool_store.write_secret",
                    side_effect=OSError("synthetic credential write failure"),
                ):
                    with self.assertRaisesRegex(OSError, "synthetic"):
                        replace_profile(
                            *loaded[:5],
                            validate_provider_base_url,
                            embedding=loaded[5],
                            reasoning_intents={"INITIAL_MODEL": "medium"},
                            profile_version=15,
                            path=path,
                        )

                self.assertEqual(path.read_bytes(), original_bytes)
                self.assertEqual(vault, original_vault)

    def test_ui_saves_only_after_explicit_confirmation(self):
        vault = {}
        write_patch, read_patch, delete_patch = self._credential_patches(vault)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with write_patch, read_patch, delete_patch:
                settings = self._save(path, version=14)

                def choose_intent(prompt, options, default=None):
                    if prompt.startswith("忠实度校对"):
                        return "high"
                    return default

                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        side_effect=choose_intent,
                    ),
                    patch(
                        "scripts.configure_api_pool._ask",
                        return_value="yes",
                    ),
                ):
                    _manage_saved_reasoning_intents(path, settings)

                profile = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(profile["version"], 15)
                self.assertEqual(
                    profile["reasoning_intents"],
                    {"PROOFREAD_MODEL": "high"},
                )

    def test_ui_cancel_leaves_profile_and_credentials_unchanged(self):
        vault = {}
        write_patch, read_patch, delete_patch = self._credential_patches(vault)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with write_patch, read_patch, delete_patch:
                settings = self._save(path, version=14)
                original_bytes = path.read_bytes()
                original_vault = dict(vault)
                selections = iter(("high", None))

                with patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=lambda *_args, **_kwargs: next(selections),
                ):
                    returned = _manage_saved_reasoning_intents(path, settings)

                self.assertIs(returned, settings)
                self.assertEqual(path.read_bytes(), original_bytes)
                self.assertEqual(vault, original_vault)

    def test_declined_confirmation_leaves_profile_and_credentials_unchanged(self):
        vault = {}
        write_patch, read_patch, delete_patch = self._credential_patches(vault)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "api-pool.json"
            with write_patch, read_patch, delete_patch:
                settings = self._save(path, version=14)
                original_bytes = path.read_bytes()
                original_vault = dict(vault)

                with (
                    patch(
                        "scripts.configure_api_pool.select_option",
                        side_effect=lambda *_args, **_kwargs: "high",
                    ),
                    patch(
                        "scripts.configure_api_pool._ask",
                        return_value="no",
                    ),
                ):
                    returned = _manage_saved_reasoning_intents(path, settings)

                self.assertIs(returned, settings)
                self.assertEqual(path.read_bytes(), original_bytes)
                self.assertEqual(vault, original_vault)

    def test_intents_are_transferred_only_for_assigned_roles(self):
        environment = build_provider_environment(
            self.pool,
            self.assignments,
            "",
            self.grants,
            {"main": "synthetic-api-key"},
            base_environment={
                "TRANSLATORAI_REASONING_INTENTS": '{"OLD_ROLE":"high"}'
            },
            reasoning_intents={
                "INITIAL_MODEL": "high",
                "PROOFREAD_MODEL": "medium",
            },
        )

        self.assertEqual(
            json.loads(environment["TRANSLATORAI_REASONING_INTENTS"]),
            {
                "INITIAL_MODEL": "high",
                "PROOFREAD_MODEL": "medium",
            },
        )
        self.assertEqual(
            get_runtime_reasoning_intent(
                "INITIAL_MODEL",
                environment=environment,
            ),
            "high",
        )
        self.assertIsNone(
            get_runtime_reasoning_intent(
                "STYLE_MODEL",
                environment=environment,
            )
        )


if __name__ == "__main__":
    unittest.main()
