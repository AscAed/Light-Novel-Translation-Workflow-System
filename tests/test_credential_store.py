import builtins
import contextlib
import io
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import credential_store
from api_pool_store import CURRENT_PROFILE_VERSION, default_profile_path
from pipeline import validate_provider_base_url
from scripts import configure_api_pool
from windows_credentials import CredentialStoreError


class _MemorySecretService:
    def __init__(self):
        self.values = {}

    def set_password(self, service, username, password):
        self.values[(service, username)] = password

    def get_password(self, service, username):
        return self.values.get((service, username))

    def delete_password(self, service, username):
        del self.values[(service, username)]


class CredentialStoreTests(unittest.TestCase):
    def test_linux_uses_only_secret_service_and_delete_is_idempotent(self):
        backend = _MemorySecretService()
        target = "TranslatorAI/API/" + "a" * 32

        with patch("credential_store.sys.platform", "linux"), patch.object(
            credential_store,
            "_linux_secret_service_backend",
            return_value=backend,
        ):
            credential_store.write_secret(target, "synthetic-key")
            self.assertEqual(
                credential_store.read_secret(target),
                "synthetic-key",
            )
            credential_store.delete_secret(target)
            credential_store.delete_secret(target)

        self.assertEqual(backend.values, {})

    def test_linux_secret_service_errors_do_not_echo_secret_or_backend_error(self):
        secret = "synthetic-private-key"
        backend = _MemorySecretService()

        def fail_write(_service, _username, _password):
            raise RuntimeError(f"backend rejected {secret}")

        backend.set_password = fail_write
        with patch("credential_store.sys.platform", "linux"), patch.object(
            credential_store,
            "_linux_secret_service_backend",
            return_value=backend,
        ):
            with self.assertRaises(CredentialStoreError) as raised:
                credential_store.write_secret(
                    "TranslatorAI/API/" + "b" * 32,
                    secret,
                )

        self.assertNotIn(secret, str(raised.exception))
        self.assertNotIn("backend rejected", str(raised.exception))

    def test_linux_unavailable_secret_service_fails_closed(self):
        original_import = builtins.__import__

        def import_without_keyring(name, *args, **kwargs):
            if name == "keyring.backends.SecretService":
                raise ImportError("synthetic keyring unavailable")
            return original_import(name, *args, **kwargs)

        with patch("credential_store.sys.platform", "linux"), patch(
            "builtins.__import__",
            side_effect=import_without_keyring,
        ):
            with self.assertRaisesRegex(CredentialStoreError, "Secret Service"):
                credential_store.write_secret(
                    "TranslatorAI/API/" + "c" * 32,
                    "synthetic-key",
                )

    def test_windows_delegates_to_credential_manager_adapter(self):
        with patch("credential_store.sys.platform", "win32"), patch.object(
            credential_store, "_write_windows_secret"
        ) as write, patch.object(
            credential_store, "_read_windows_secret", return_value="stored"
        ) as read, patch.object(
            credential_store, "_delete_windows_secret"
        ) as delete:
            credential_store.write_secret("target", "synthetic-key")
            self.assertEqual(credential_store.read_secret("target"), "stored")
            credential_store.delete_secret("target")

        write.assert_called_once_with("target", "synthetic-key")
        read.assert_called_once_with("target")
        delete.assert_called_once_with("target")

    def test_unsupported_platform_fails_closed(self):
        with patch("credential_store.sys.platform", "darwin"):
            with self.assertRaisesRegex(CredentialStoreError, "仅支持"):
                credential_store.write_secret("target", "synthetic-key")
            with self.assertRaisesRegex(CredentialStoreError, "仅支持"):
                credential_store.read_secret("target")
            with self.assertRaisesRegex(CredentialStoreError, "仅支持"):
                credential_store.delete_secret("target")


class ApiPoolPlatformTests(unittest.TestCase):
    def test_linux_profile_path_uses_absolute_xdg_config_home(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "api_pool_store.sys.platform", "linux"
        ), patch.dict(os.environ, {"XDG_CONFIG_HOME": directory}):
            self.assertEqual(
                default_profile_path(),
                Path(directory) / "TranslatorAI" / "api-pool.json",
            )

    def test_linux_profile_path_rejects_relative_xdg_config_home(self):
        with patch("api_pool_store.sys.platform", "linux"), patch.dict(
            os.environ, {"XDG_CONFIG_HOME": "relative-config"}
        ):
            with self.assertRaisesRegex(ValueError, "必须是绝对路径"):
                default_profile_path()

    def test_linux_wizard_selects_persistent_profile_path(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "scripts.configure_api_pool.sys.platform", "linux"
        ), patch.dict(os.environ, {"XDG_CONFIG_HOME": directory}):
            self.assertEqual(
                configure_api_pool._persistent_profile_path(),
                Path(directory) / "TranslatorAI" / "api-pool.json",
            )

    def test_unsupported_platform_refuses_unified_persistent_wizard(self):
        output = io.StringIO()
        with patch(
            "scripts.configure_api_pool._persistent_profile_path",
            return_value=None,
        ), patch(
            "scripts.configure_api_pool.configure"
        ) as configure, contextlib.redirect_stdout(output):
            result = configure_api_pool.main([])

        self.assertEqual(result, 1)
        configure.assert_not_called()
        self.assertIn("Windows 或 Linux 系统密钥库", output.getvalue())

    @unittest.skipUnless(os.name == "posix", "POSIX directory modes required")
    def test_linux_default_profile_directory_is_private_and_existing_open_dir_fails(self):
        with tempfile.TemporaryDirectory() as directory, patch(
            "api_pool_store.sys.platform", "linux"
        ), patch.dict(os.environ, {"XDG_CONFIG_HOME": directory}):
            profile_path = default_profile_path()
            from api_pool_store import _ensure_profile_directory

            _ensure_profile_directory(profile_path)
            self.assertEqual(
                stat.S_IMODE(profile_path.parent.stat().st_mode),
                0o700,
            )
            profile_path.parent.chmod(0o755)
            with self.assertRaisesRegex(PermissionError, "权限必须"):
                _ensure_profile_directory(profile_path)

    @unittest.skipUnless(os.name == "posix", "Linux credential service required")
    def test_linux_wizard_saves_profile_to_xdg_path_without_key_material(self):
        pool = {
            "main": {
                "base_url": "https://main.example/v1",
                "model": "model-a",
                "protocol": "openai-compatible-chat",
                "model_origin_class": "unknown",
                "model_producer": "",
                "model_origin_evidence": "",
                "model_origin_verified_at": "",
            }
        }
        assignments = {
            role: "main"
            for role, _label, _description in configure_api_pool.ROLES
        }
        grants = {
            "pool-main": ["source_text", "translation_text", "book_knowledge"]
        }
        settings = (
            pool,
            assignments,
            "",
            grants,
            {"main": "synthetic-key"},
            None,
        )
        vault = {}
        output = io.StringIO()

        def save_secret(target, value):
            vault[target] = value

        with tempfile.TemporaryDirectory() as directory, patch(
            "scripts.configure_api_pool.sys.platform", "linux"
        ), patch.dict(os.environ, {"XDG_CONFIG_HOME": directory}), patch(
            "scripts.configure_api_pool.configure",
            return_value=settings,
        ), patch(
            "scripts.configure_api_pool._ask",
            return_value="yes",
        ), patch(
            "scripts.configure_api_pool.activate"
        ), patch(
            "api_pool_store.write_secret",
            side_effect=save_secret,
        ), patch(
            "api_pool_store.read_secret",
            side_effect=lambda target: vault[target],
        ), contextlib.redirect_stdout(output):
            result = configure_api_pool.main([])

            profile_path = default_profile_path()
            self.assertEqual(result, 0, output.getvalue())
            self.assertTrue(profile_path.is_file(), output.getvalue())
            profile_text = profile_path.read_text(encoding="utf-8")
            profile = json.loads(profile_text)
            profile_mode = stat.S_IMODE(profile_path.stat().st_mode)

        self.assertEqual(profile["version"], CURRENT_PROFILE_VERSION)
        self.assertNotIn("synthetic-key", profile_text)
        self.assertEqual(len(vault), 1)
        self.assertEqual(profile_mode, 0o600)
