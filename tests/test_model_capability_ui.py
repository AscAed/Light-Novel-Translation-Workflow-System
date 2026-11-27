import os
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
from scripts.configure_api_pool import _manage_model_capabilities, main


class ModelCapabilityUiTests(unittest.TestCase):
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
            answers = iter(("", "", "", "yes"))

            def read_input(prompt=""):
                prompts.append(prompt)
                return next(answers)

            with (
                patch(
                    "scripts.configure_api_pool.select_option",
                    side_effect=("main", "update", "unknown"),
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
                    "\n\n\n"
                    "4\n"
                    "Synthetic public docs\n"
                    "2026-11-23\n"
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
        self.assertIn("已保存 pool-main/request-model", result.stdout)
        self.assertEqual(saved_profile, profile_bytes)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["source_reference"], "Synthetic public docs")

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
                    side_effect=("main", "channel_docs"),
                ),
                patch(
                    "builtins.input",
                    side_effect=(
                        "",
                        "",
                        "2048",
                        "synthetic channel document",
                        "2026-11-23",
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
            self.assertNotIn("KEY-SENTINEL", registry_path.read_text(encoding="utf-8"))
            self.assertNotIn("credential_ref", registry_path.read_text(encoding="utf-8"))
            save_profile.assert_not_called()
            read_secret.assert_not_called()
            write_secret.assert_not_called()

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
